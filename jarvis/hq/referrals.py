"""Referrals: refer a business, get a month of the care plan free (owner, 7 Dec 2026: "a good incentive is free 1
month care plan for refferals").

A client's referral link (their account page, https://kineticwebdesigns.co.uk/?ref=<their site or name>) fills in
"Recommended by" on the brief form. Haven reads new briefs every few hours and notes who referred whom (brain key
referral.<brief id>). A referral QUALIFIES once the business they sent:
  - has paid for its build in full (a "_full" card payment, or a "_final" one after the deposit), or
  - has been on a care plan for its first month (a live subscription at least 30 days old).
Then the owner's phone gets one alert saying whose next month to make free. One free month per referral, and they
stack. Nothing changes in Stripe by itself: the owner applies the 100%-off-once coupon on the referrer's subscription
(checking billing changes with the owner first, coordinator 7 Dec 2026).
"""

import asyncio
import json
import re
import time

QUALIFY_DAYS = 30
LIVE_PLANS = ("active", "trialing", "past_due")
COUPON = "REFERRAL-1-MONTH"  # 100% off, once, on the referrer's care plan (set up in Stripe by the owner)
REPORT_LINE = ("Know a business that needs a website? Share your referral link from your account "
               "(https://kineticwebdesigns.co.uk/account/#refer). When they pay for their website, or finish their first "
               "month on a care plan, your next month is free. No limit: five referrals, five free months.")


def norm(text: str) -> str:
    """A site or name, reduced so "https://www.Acme-Plumbing.co.uk/" and "acme plumbing" can be compared."""
    t = str(text or "").lower().strip()
    t = re.sub(r"^https?://", "", t).replace("www.", "").split("/")[0]
    t = re.sub(r"\.(co\.uk|com|uk|net|org|co|io|ca|us)$", "", t)
    return re.sub(r"[^a-z0-9]", "", t)


def referred_by(brief: dict) -> str:
    try:
        data = json.loads(brief.get("data") or "{}")
    except (TypeError, ValueError):
        return ""
    return str(data.get("referredBy") or "").strip()[:160]


def find_referrer(ref: str, subs: list[dict]) -> dict | None:
    """The subscriber whose site or name matches the "Recommended by" text, if any."""
    key = norm(ref)
    if len(key) < 3:
        return None
    for s in subs:
        for field in ("website", "name"):
            v = norm(s.get(field) or "")
            if v and (v == key or (len(v) >= 5 and (v in key or key in v))):
                return s
    return None


def qualified(email: str, payments: list[dict], subs: list[dict], now_ms: int) -> str:
    """Why this referred business now counts, or "" if it doesn't yet."""
    email = (email or "").lower().strip()
    if not email:
        return ""
    mine = [p for p in payments if str(p.get("email") or "").lower() == email]
    if any(str(p.get("item") or "").endswith(("_full", "_final")) for p in mine):
        return "paid for their website"
    for s in subs:
        if str(s.get("email") or "").lower() == email and s.get("status") in LIVE_PLANS and \
                int(s.get("created") or now_ms) <= now_ms - QUALIFY_DAYS * 86400 * 1000:
            return "finished their first month on a care plan"
    return ""


async def check(ctx) -> list[str]:
    """Haven: new referrals noted; qualified ones alerted once. Returns lines for the feed."""
    import kinetic_site
    b = ctx.brain
    q = lambda sql: asyncio.to_thread(kinetic_site.wrangler, sql)
    last_id = int(b.get("referrals.last_brief") or 0)
    briefs = await q(f"SELECT id, created_at, business, name, email, data FROM briefs WHERE id > {last_id}")
    notes = []
    for r in briefs:
        last_id = max(last_id, int(r.get("id") or 0))
        ref = referred_by(r)
        if ref and not b.get(f"referral.{r['id']}"):  # noted once: never reset a qualified one
            b.set(f"referral.{r['id']}", {"by": ref, "business": r.get("business") or r.get("name") or "",
                                          "email": str(r.get("email") or "").lower(), "noted": time.strftime("%Y-%m-%d"),
                                          "qualified": ""})
            notes.append(f"referral noted: {r.get('business') or r.get('name')} was recommended by {ref}")
    b.set("referrals.last_brief", last_id)
    open_refs = [(k, v) for k, v in _all_referrals(b) if not v.get("qualified")]
    if not open_refs:
        return notes
    payments = await q("SELECT email, item, created FROM card_payments")
    subs = await q("SELECT id, email, name, website, status, created FROM subscriptions")
    now_ms = int(time.time() * 1000)
    for key, v in open_refs:
        why = qualified(v.get("email", ""), payments, subs, now_ms)
        if not why:
            continue
        who = find_referrer(v.get("by", ""), [s for s in subs if s.get("status") in LIVE_PLANS])
        v["qualified"], v["why"] = time.strftime("%Y-%m-%d"), why
        v["referrer_email"] = (who or {}).get("email", "")
        b.set(key, v)
        whom = f"{who.get('name') or who.get('website')} ({who.get('email')})" if who else \
            f"\"{v['by']}\" (no live care plan matches that name: check who it is)"
        text = (f"Referral earned a free month: {v['business']} {why}. They were recommended by {whom}. "
                f"Make their next care-plan month free: Stripe > Customers > {who.get('email') if who else 'the referrer'} "
                f"> subscription > Add coupon {COUPON} (100% off, once).")
        b.log("client_care", text, "win", {"referral": key})
        notes.append(text)
        import alerts
        await alerts.push(ctx.settings, text, "lead")
    return notes


def _all_referrals(b) -> list[tuple[str, dict]]:
    return [(k, v) for k, v in b.facts("referral.").items() if k[9:].isdigit() and isinstance(v, dict)]
