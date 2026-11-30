"""Vera's cloud backup, the PC side (owner, 30 Nov 2026: "Build the cloud backup for Vera: a free Cloudflare job that
sends that day's Vera-checked emails from Alfred's Gmail whenever the PC has been offline for 2+ hours. Same daily
limits, weekday new emails, weekend-only follow-ups, no double sends when the PC comes back").

The Worker is in cloud/vera_backup. Here:
- heartbeat(): every few minutes (Sentinel's run), today's sent counts and limits go up, so the Worker knows the PC is
  alive and how many have gone.
- build_reserve(): during Vera's runs, emails she has fully checked (house rules and the AI editor) for today and the
  next sending day go up to the Worker instead of being sent at once. Each is sent once, by whoever claims it first.
- send_from_reserve(): Vera sends from the reserve herself while the PC is on (claim, send, done).
- in_reserve(): an address with an email waiting up there is never emailed another way.
- sync(): emails the Worker sent while the PC was away are written into HQ's records (sent mail, the lead tracker,
  today's count), and anything waiting for someone who replied or opted out is cancelled.
"""

import asyncio
import contextvars
import json
import secrets
import uuid
from datetime import datetime, timedelta
from pathlib import Path

import httpx

URL = "https://vera-backup.alfredw-lsx.workers.dev"
RESERVE = contextvars.ContextVar("cloud_reserve", default=None)  # set while Vera checks emails for the reserve
PER_RUN = 3  # emails checked for the reserve per Vera run, so a run stays short
_waiting: dict = {"at": 0.0, "items": []}


def token_file(settings) -> Path:
    return Path(settings.memory_dir) / "LSX HQ" / ".cloud-backup-token"


def token(settings) -> str:
    """HQ's key for the Worker, made on first use. The owner copies it to Cloudflare once (see setup-cloud-backup.ps1)."""
    p = token_file(settings)
    try:
        return p.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        p.parent.mkdir(parents=True, exist_ok=True)
        value = secrets.token_urlsafe(32)
        p.write_text(value + "\n", encoding="utf-8")
        return value


def enabled(b) -> bool:
    return bool(b.get("settings.cloud_backup", True))


async def call(ctx, path: str, body: dict | None = None, method: str = "POST") -> dict:
    headers = {"authorization": f"Bearer {token(ctx.settings)}"}
    http = ctx.http or httpx.AsyncClient()
    try:
        r = await http.request(method, URL + path, json=body if method == "POST" else None, headers=headers, timeout=15)
    finally:
        if ctx.http is None:
            await http.aclose()
    r.raise_for_status()
    return r.json()


def caps_today(b, now) -> dict:
    return b.get(f"warden.caps.{now.date().isoformat()}") or {}


# ---- heartbeat and sync ------------------------------------------------------------------------------------------

async def heartbeat(ctx) -> str:
    from hq import outbox
    b = ctx.brain
    if not enabled(b):
        return "off"
    now = outbox.uk_now()
    sent = {k: outbox.sent_today_of(ctx, k) for k in ("first email", "follow-up")}
    await call(ctx, "/heartbeat", {"date": now.date().isoformat(), "sent": sent, "caps": caps_today(b, now)})
    b.set("cloud.last_beat", now.isoformat(timespec="seconds"))
    return "ok"


def _record_mail(settings, to: str, subject: str, body: str, when: datetime) -> None:
    """Write an email the Worker sent into Alfred's sent mail, so 'emailed recently' and follow-up counts see it."""
    import alfred_mail
    rows = alfred_mail._load_drafts(settings)
    rows.append({"id": max((r.get("id", 0) for r in rows), default=0) + 1, "to": to, "subject": subject, "body": body,
                 "status": "sent", "sent": when.isoformat(timespec="seconds"), "via": "cloud backup"})
    alfred_mail._save_drafts(settings, rows)


async def sync(ctx) -> list[str]:
    """Record what the Worker sent while the PC was away; cancel what's waiting for anyone who replied."""
    from hq import outbox
    import kinetic_store as st
    b, s = ctx.brain, ctx.settings
    if not enabled(b):
        return []
    notes = []
    today = outbox.uk_now().date().isoformat()
    done = []
    for it in (await call(ctx, "/cloud-sent", method="GET")).get("items", []):
        when = datetime.fromtimestamp(it["sent_at"] / 1000)
        lead = json.loads(it.get("lead_json") or "{}") or None
        first = it["kind"] == "first email"
        await asyncio.to_thread(_record_mail, s, it["to_addr"], it["subject"], it["body"], when)
        await asyncio.to_thread(outbox.record_sent, s, lead, it["lead"], it["to_addr"], first)
        if lead and lead.get("free_offer"):
            b.set(f"free_offer.sent.{it['to_addr'].lower().strip()}", it.get("sent_day") or today)
        note = (f"the cloud backup sent the {it['kind']} to {it['lead']} ({it['to_addr'].split('@')[1]}) at "
                f"{when.strftime('%d %b %H:%M')} while the PC was off: \"{it['subject']}\"")
        # counted in today's limit only if it went today
        b.log("warden", note, "win" if it.get("sent_day") == today else "info",
              {"lead": it["lead"], "type": it["kind"], "via": "cloud"} if it.get("sent_day") == today else {"via": "cloud"})
        notes.append(note)
        done.append(it["id"])
    if done:
        await call(ctx, "/recorded", {"ids": done})
    # replies and opt-outs: nothing more goes to them from the reserve
    stopped = {str(r.get("email", "")).lower() for r in st.rows_of(s, st.OUTREACH)
               if r.get("email") and r.get("status") in ("replied", "opted out", "won", "lost", "paid")}
    for it in await waiting(ctx, fresh=True):
        if it["to_addr"].lower() in stopped or outbox.blocked(s, it["to_addr"], it.get("lead") or ""):
            await call(ctx, "/cancel", {"id": it["id"]})
    return notes


async def waiting(ctx, fresh: bool = False) -> list[dict]:
    loop_time = asyncio.get_running_loop().time()
    if fresh or loop_time - _waiting["at"] > 120:
        _waiting["items"] = (await call(ctx, "/waiting", method="GET")).get("items", [])
        _waiting["at"] = loop_time
    return _waiting["items"]


async def in_reserve(ctx, to: str) -> bool:
    """An email to this address is waiting in the cloud: only a claim may send it. Unreachable cloud: the last list."""
    try:
        items = await waiting(ctx)
    except Exception:
        items = _waiting["items"]
    return any(i["to_addr"].lower() == (to or "").lower().strip() for i in items)


# ---- building the reserve ------------------------------------------------------------------------------------------

def sending_days(now) -> list[tuple[str, str]]:
    """(UK date, kind) for today, if there's still time to send, and the next day: new emails on weekdays, follow-ups
    at weekends (owner, 29 Oct and 9 Nov 2026)."""
    out = []
    for add in (0, 1):
        day = (now + timedelta(days=add)).date()
        if add == 0 and (now.hour, now.minute) > (17, 30):
            continue
        out.append((day.isoformat(), "follow-up" if day.weekday() >= 5 else "first email"))
    return out


async def upload(ctx, item: dict) -> None:
    await call(ctx, "/reserve", {"items": [item]})
    _waiting["items"].append({"id": item["id"], "day": item["day"], "kind": item["kind"], "to_addr": item["to"],
                              "lead": item["lead"]})


def make_item(ctx, day: str, kind: str, name: str, to: str, subject: str, body: str, facts: dict | None) -> dict:
    keep = {k: (facts or {}).get(k) for k in ("id", "name", "country", "website", "kind", "town", "free_offer")
            if (facts or {}).get(k) is not None}
    return {"id": uuid.uuid4().hex, "day": day, "kind": kind, "to": to.strip(), "from": ctx.settings.alfred_email_address,
            "from_name": "", "subject": subject, "body": body, "lead": name, "lead_json": json.dumps(keep)}


async def build_reserve(ctx) -> str:
    """Check up to PER_RUN more emails for the reserve, so the cloud has the day's emails if the PC goes off."""
    from hq import agents, outbox
    b = ctx.brain
    if not enabled(b):
        return ""
    now = outbox.uk_now()
    items = await waiting(ctx, fresh=True)
    made = 0
    for day, kind in sending_days(now):
        cap = int(b.get("settings.send_per_day") or 15) if kind == "first email" else int(b.get("settings.followups_per_day") or 15)
        have = sum(1 for i in items if i["day"] == day and i["kind"] == kind)
        if day == now.date().isoformat():
            have += outbox.sent_today_of(ctx, kind)
        while have < cap and made < PER_RUN:
            mark = RESERVE.set({"day": day, "kind": kind})
            try:
                said = await (agents._send_first(ctx) if kind == "first email" else agents._send_follow_up(ctx))
            finally:
                RESERVE.reset(mark)
            if not said.startswith("sent"):
                break
            have += 1
            made += 1
        if made >= PER_RUN:
            break
    return f"{made} more checked and ready in the cloud" if made else ""


# ---- sending from the reserve --------------------------------------------------------------------------------------

async def send_from_reserve(ctx, kinds: list[str]) -> str | None:
    """While the PC is on, Vera sends the reserve's emails herself: claim, send, done. None if there's nothing."""
    from hq import outbox
    b, s = ctx.brain, ctx.settings
    if not enabled(b):
        return None
    today = outbox.uk_now().date().isoformat()
    for it in sorted(await waiting(ctx, fresh=True), key=lambda i: i["kind"] != kinds[0]):
        if it["day"] != today or it["kind"] not in kinds:
            continue
        if outbox.blocked(s, it["to_addr"], it.get("lead") or ""):  # owner, 30 Nov 2026: never, even from the reserve
            await call(ctx, "/cancel", {"id": it["id"]})
            continue
        if not (await call(ctx, "/claim", {"id": it["id"]})).get("ok"):
            continue
        local = b.get(f"cloud.item.{it['id']}")
        if not local:  # made on another run of this PC: we keep a copy of every item we upload
            await call(ctx, "/done", {"id": it["id"], "ok": False})
            continue
        try:
            await asyncio.to_thread(outbox.send, s, local["to"], local["subject"], local["body"])
        except Exception as exc:
            await call(ctx, "/done", {"id": it["id"], "ok": False})
            return f"held back {local['lead']} (couldn't send: {exc})"
        await call(ctx, "/done", {"id": it["id"], "ok": True})
        lead = json.loads(local.get("lead_json") or "{}") or None
        first = local["kind"] == "first email"
        await asyncio.to_thread(outbox.record_sent, s, lead, local["lead"], local["to"], first)
        if lead and lead.get("free_offer"):
            b.set(f"free_offer.sent.{local['to'].lower().strip()}", today)
        b.log("warden", f"checked and sent the {local['kind']} to {local['lead']} ({local['to'].split('@')[1]}): "
                        f"\"{local['subject']}\"", "win", {"lead": local["lead"], "type": local["kind"]})
        b.set(f"cloud.item.{it['id']}", None)
        return f"sent the {local['kind']} to {local['lead']}"
    return None
