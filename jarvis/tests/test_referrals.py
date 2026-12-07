"""Referrals (hq/referrals): who referred whom, when a referral earns a free care-plan month."""
import asyncio
import json
import time
from types import SimpleNamespace

from hq import referrals as r


def test_norm_and_find_referrer():
    subs = [{"email": "a@x.com", "name": "Acme Plumbing", "website": "https://www.acme-plumbing.co.uk/"},
            {"email": "b@y.com", "name": "Bo", "website": ""}]
    assert r.norm("https://www.Acme-Plumbing.co.uk/") == "acmeplumbing"
    assert r.find_referrer("acme-plumbing.co.uk", subs)["email"] == "a@x.com"
    assert r.find_referrer("Acme Plumbing", subs)["email"] == "a@x.com"
    assert r.find_referrer("zz", subs) is None and r.find_referrer("Nobody Ltd", subs) is None


def test_qualified():
    now = int(time.time() * 1000)
    pay = [{"email": "c@z.com", "item": "starter_deposit"}]
    assert r.qualified("c@z.com", pay, [], now) == ""
    assert r.qualified("c@z.com", pay + [{"email": "C@z.com", "item": "starter_final"}], [], now) == "paid for their website"
    sub_new = [{"email": "d@z.com", "status": "active", "created": now - 5 * 86400000}]
    sub_old = [{"email": "d@z.com", "status": "active", "created": now - 31 * 86400000}]
    assert r.qualified("d@z.com", [], sub_new, now) == ""
    assert r.qualified("d@z.com", [], sub_old, now) == "finished their first month on a care plan"
    assert r.qualified("d@z.com", [], [{**sub_old[0], "status": "canceled"}], now) == ""


class FakeBrain(dict):
    def get(self, k, d=None):
        return super().get(k, d)

    def set(self, k, v):
        self[k] = json.loads(json.dumps(v))

    def log(self, *a, **k):
        self.setdefault("_log", []).append(a)

    def facts(self, prefix=""):
        return {k: v for k, v in self.items() if k.startswith(prefix)}


def test_check_notes_then_alerts_once(monkeypatch):
    now = int(time.time() * 1000)
    tables = {
        "briefs": [{"id": 7, "business": "New Co", "email": "new@co.com", "data": json.dumps({"referredBy": "acme-plumbing.co.uk"})},
                   {"id": 8, "business": "Solo", "email": "s@o.com", "data": "{}"}],
        "card_payments": [{"email": "new@co.com", "item": "business_full", "created": now}],
        "subscriptions": [{"email": "a@x.com", "name": "Acme Plumbing", "website": "acme-plumbing.co.uk", "status": "active", "created": now}],
    }
    import kinetic_site, alerts
    monkeypatch.setattr(kinetic_site, "wrangler", lambda sql: tables[sql.split(" FROM ")[1].split()[0]])
    pushed = []

    async def push(s, text, kind):
        pushed.append(text)
    monkeypatch.setattr(alerts, "push", push)
    b = FakeBrain()
    ctx = SimpleNamespace(brain=b, settings=None)
    notes = asyncio.run(r.check(ctx))
    assert b["referrals.last_brief"] == 8 and b["referral.7"]["qualified"] and "referral.8" not in b
    assert len(pushed) == 1 and "a@x.com" in pushed[0] and r.COUPON in pushed[0]
    asyncio.run(r.check(ctx))
    assert len(pushed) == 1  # once only


def test_report_mentions_referral():
    from hq.agents import report_email
    _, body = report_email("Sam", "acme.co.uk", "November 2026", None, None, [])
    assert "your next month is free" in body
