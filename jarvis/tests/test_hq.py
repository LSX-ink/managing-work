"""Kinetic HQ: the shared brain and the agents' schedules."""
from datetime import datetime, timedelta

from hq.agents import Agent, roster
from hq.brain import Brain


def test_brain_logs_facts_and_journal(tmp_path):
    b = Brain(tmp_path / "brain.db", journal_dir=tmp_path / "Journal")
    seen = []
    b.listen(seen.append)
    b.log("scout", "found 3 new leads", "win", {"new": 3})
    b.log("closer", "drafted", "nonsense-kind")
    b.set("leads.total", 3)
    assert b.get("leads.total") == 3 and b.get("missing", "x") == "x"
    ev = b.events()
    assert [e["agent"] for e in ev] == ["scout", "closer"] and ev[0]["data"] == {"new": 3}
    assert ev[1]["kind"] == "info"  # unknown kinds fall back to info
    assert b.count_today("scout", "win") == 1 and len(seen) == 2
    assert b.search("3 new")[0]["agent"] == "scout"
    journal = next((tmp_path / "Journal").glob("*.md")).read_text(encoding="utf-8")
    assert "**scout**: found 3 new leads" in journal


def test_runs_and_interval_schedule(tmp_path):
    b = Brain(tmp_path / "brain.db")
    a = Agent("guardian", "Sentinel", "Guardian", "x", "#fff", "job", every=5)
    now = datetime.now()
    assert a.due(b, now)
    rid = b.run_started("guardian")
    b.run_finished(rid, True, "ok")
    assert not a.due(b, now) and a.due(b, now + timedelta(minutes=6))
    assert b.runs_today("guardian") == 1 and b.last_run("guardian")["result"] == "ok"


def test_time_slots_run_once_per_slot(tmp_path):
    b = Brain(tmp_path / "brain.db")
    a = Agent("closer", "Blade", "Closer", "x", "#fff", "job", times=("09:05", "13:05"))
    day = datetime.now().replace(hour=8, minute=0, second=0, microsecond=0)
    assert not a.due(b, day)  # before the first slot
    nine = day.replace(hour=9, minute=10)
    assert a.due(b, nine)
    b.run_finished(b.run_started("closer"), True, "done")
    assert not a.due(b, datetime.now()) or datetime.now() >= day.replace(hour=13, minute=5)


def test_roster_has_nine_distinct_agents():
    keys = [a.key for a in roster()]
    assert len(keys) == len(set(keys)) == 15 and {"warden", "designer", "payments", "client_care", "reviews"} <= set(keys) and all(a.run for a in roster())


def test_vera_holds_back_bad_emails():
    from hq import outbox
    link = "https://kineticwebdesigns.co.uk/m/x/"
    good = ("Hi there,\n\nYour site doesn't work well on phones. So I made you this: a free example of a new home page. "
            f"You can open it on your phone here: {link}\n\nSee your design before you pay anything.\n\nWebsites start "
            "from £395, and you pay half when we start building and half once everything's complete.\n\nThanks,\n"
            "Alfred, Kinetic Web Designs\n\nDon't want emails from us? Reply STOP. I won't contact "
            "you again.")
    assert outbox.rule_check("I made this for X", good, link, True) == []
    bad = good.replace("See your design before you pay anything.", "Pay monthly with Klarna. [Your name]")
    problems = outbox.rule_check("I made this for X", bad, link, True)
    assert any("see your design" in p for p in problems) and any("Klarna" in p for p in problems)
    assert any("placeholder" in p for p in problems)
    assert outbox.pick_address(["noreply@shop.co.uk", "hello@shop.co.uk", "x@gmail.com"],
                               "https://www.shop.co.uk") == "hello@shop.co.uk"
    assert not outbox.good_address("logo@2x.png")


async def test_the_morning_list_uses_the_premium_designer(monkeypatch, tmp_path):
    import sys
    from config import ROOT
    from hq import outbox
    from hq.brain import Brain
    sys.path.insert(0, str(ROOT / "hq" / "premium"))
    import auto
    asked = []

    async def fake_make(business, settings, client, website="", instagram="", progress=print):
        asked.append((business, website, instagram))
        return {"link": "https://k.test/m/kamo-v3/", "issues": [], "audit": {"grade": "good", "score": 91}}
    monkeypatch.setattr(auto, "make", fake_make)

    class Ctx:
        settings = __import__("config").Settings()
        brain = Brain(tmp_path / "b.db", journal_dir=tmp_path / "j")
    p = {"id": 7, "name": "Kamo Barbers", "town": "Newcastle", "website": "https://kamo.test", "instagram": "@kamo"}
    assert await outbox.make_mockup(Ctx(), p) == "https://k.test/m/kamo-v3/"
    assert asked == [("Kamo Barbers, Newcastle", "https://kamo.test", "kamo")]
    assert Ctx.brain.get("strong_site.7") is True  # their own site already rates well: Blade puts them last


def test_an_instagram_profile_must_belong_to_the_business():
    from hq import outbox
    assert outbox.same_business("Fade Inn Salon (@fade_inn_salon) • Instagram", "fade_inn_salon", "FADE INN SALON")
    assert not outbox.same_business("Gabi (@gabi_6987) • Instagram photos and videos", "gabi_6987", "FADE INN SALON")
    assert outbox.same_business("KAMO (@kamo.barbersnewcastle)", "kamo.barbersnewcastle", "Kamo Barbers Newcastle")
    assert outbox.same_business("Capello Barbers (@capellobarbers)", "CAPELLOBARBERS", "Capello Barbershop Whitchurch Road")


def test_emails_keep_pace_with_the_daily_limit():
    from hq import outbox
    day = datetime(2026, 10, 28)
    assert outbox.on_pace(15, day.replace(hour=9, minute=0)) == 1
    assert outbox.on_pace(15, day.replace(hour=13, minute=0)) == 8  # halfway through the day, half the emails
    assert outbox.on_pace(15, day.replace(hour=17, minute=15)) == 15


def test_a_held_back_follow_up_no_longer_blocks_the_rest(tmp_path, monkeypatch):
    # 28 Oct 2026: one follow-up the editor kept holding back stopped every other email all day
    import asyncio
    from hq import agents, outbox
    b = Brain(tmp_path / "brain.db")
    ctx = agents.Ctx(None, b, None)
    rows = [{"name": "Stuck", "email": "a@stuck.com"}, {"name": "Fine", "email": "b@fine.com"},
            {"name": "Also", "email": "c@also.com"}]
    sent = []
    monkeypatch.setattr(outbox, "watch_replies", lambda c: [])
    monkeypatch.setattr(outbox, "in_hours", lambda now: True)
    monkeypatch.setattr(outbox, "uk_now", lambda: datetime(2026, 10, 31, 13, 0))  # a Saturday: follow-ups only (9 Nov)
    monkeypatch.setattr(outbox, "likeliest_first", lambda s, due: due)
    monkeypatch.setattr(outbox, "sent_today", lambda c: len(sent))
    monkeypatch.setattr(agents, "_due_by_email", lambda s: [r for r in rows if r["name"] not in sent])
    monkeypatch.setattr(outbox, "follow_up_email", lambda s, name, link, updated=False: ("Following up", "body " + name))

    async def no_mockup(c, row):
        return ""
    monkeypatch.setattr(outbox, "refresh_mockup", no_mockup)

    async def vet(c, p, name, to, subject, body, link, first, row=None, updated=False):
        if name == "Stuck":
            return f"held back {name}"
        sent.append(name)
        return f"sent the follow-up to {name}"
    monkeypatch.setattr(agents, "_vet_and_send", vet)

    async def no_leads(c):
        return None
    monkeypatch.setattr(outbox, "check_companies", no_leads)
    monkeypatch.setattr(outbox, "candidates", lambda s, ltd: [])
    monkeypatch.setattr(outbox, "limited_companies", lambda brain: set())
    out = asyncio.run(agents.warden(ctx))
    assert sent == ["Fine", "Also"] and "sent the follow-up to Fine" in out  # behind pace at 13:00: two in one run
    assert b.get("held.a@stuck.com") == "2026-10-31"  # held for today, tried again tomorrow



def test_a_follow_up_with_an_updated_mock_up_says_so(monkeypatch):
    from hq import outbox
    import kinetic_outreach as tracker
    body = ("Hi there,\n\nI'm just following up.\n\nThe free example home page I made for you is still yours to see, "
            "with no obligation.\n\nThanks")
    monkeypatch.setattr(tracker, "follow_up_draft", lambda s, a: {"body": "Subject: Following up\n\n" + body})
    parts = outbox.follow_up_email(None, "Joe's", "https://x/m/joes-v2/", updated=True)[1].split("\n\n")
    assert parts[2].startswith("Since my last email I've made you a new, updated design for Joe's")
    assert parts[2].endswith("https://x/m/joes-v2/")
    assert outbox.follow_up_email(None, "Joe's", "https://x/m/joes/")[1].count("https://x/m/joes/") == 1


def test_leads_take_turns_between_trades():
    from hq import outbox
    rows = [{"name": f"B{i}", "kind": "barber shop"} for i in range(4)] + [{"name": "C1", "kind": "cafe"},
            {"name": "N1", "kind": "nail salon"}, {"name": "P1", "kind": "plumber"}, {"name": "C2", "kind": "cafe"}]
    assert [r["name"] for r in outbox.mix_trades(rows)] == ["B0", "C1", "N1", "P1", "B1", "C2", "B2", "B3"]


def test_hawk_hunts_a_different_trade_each_run(tmp_path):
    from hq import agents
    b = Brain(tmp_path / "brain.db")
    seen = []
    for t in range(2 * len(agents.TRADES)):
        b.set("scout.trade_turn", t)
        seen.append(agents._trade(b))
    # owner, 13 Nov 2026: every other hunt is a real trade, a different one each time
    assert seen[1::2] == list(agents.TRADES)
    assert seen[0::2][:len(agents.TRADE_MIX)] == list(agents.TRADE_MIX)
    b.set("settings.trades_every_other", False)
    b.set("scout.trade_turn", 3)
    assert agents._trade(b) == agents.TRADE_MIX[3]
    b.set("settings.trades_only_until", "2999-01-01")
    assert all(agents._trade(b) in agents.TRADES for t in range(30) if not b.set("scout.trade_turn", t))
    b.set("settings.trades_only_until", "2000-01-01")
    b.set("scout.trade_turn", 3)
    assert agents._trade(b) == agents.TRADE_MIX[3]


def test_each_trade_is_its_own_search():
    import kinetic_find as kf
    from hq import agents
    for t in agents.TRADES:
        assert kf.kind_key(t) == t and t in kf.PLACES_WORDS and kf.KINDS[t]


def test_new_emails_and_follow_ups_have_their_own_daily_limits(tmp_path, monkeypatch):
    # 29 Oct 2026: 15 follow-ups filled the day's limit, so no new business got a first email
    import asyncio
    from hq import agents, outbox
    b = Brain(tmp_path / "brain.db")
    ctx = agents.Ctx(None, b, None)
    b.set("settings.send_per_day", 2)
    b.set("settings.followups_per_day", 2)
    for i in range(2):
        b.log("warden", f"checked and sent the follow-up to F{i}", "win", {"type": "follow-up"})
    monkeypatch.setattr(outbox, "watch_replies", lambda c: [])
    monkeypatch.setattr(outbox, "in_hours", lambda now: True)
    monkeypatch.setattr(outbox, "uk_now", lambda: datetime(2026, 10, 29, 16, 0))  # a Thursday
    tried = []

    async def first(c):
        tried.append("first")
        b.log("warden", "checked and sent the first email to N", "win", {"type": "first email"})
        return "sent the first email to N"

    async def follow(c):
        tried.append("follow")
        return "sent a follow-up"
    monkeypatch.setattr(agents, "_send_first", first)
    monkeypatch.setattr(agents, "_send_follow_up", follow)
    asyncio.run(agents.warden(ctx))
    assert tried == ["first", "first"] and outbox.sent_today_of(ctx, "first email") == 2  # follow-ups were full
    assert "limits reached" in asyncio.run(agents.warden(ctx))


def test_weekends_send_only_follow_ups_likeliest_first(tmp_path, monkeypatch):
    # owner, 29 Oct 2026: "15 new ones Monday-Friday, weekend the most likely to respond get a follow up"
    import asyncio
    from hq import agents, outbox
    b = Brain(tmp_path / "brain.db")
    ctx = agents.Ctx(None, b, None)
    rows = [{"name": "Quiet", "email": "q@x.com"}, {"name": "Busy", "email": "b@x.com"}]
    sent = []
    monkeypatch.setattr(outbox, "watch_replies", lambda c: [])
    monkeypatch.setattr(outbox, "uk_now", lambda: datetime(2026, 10, 31, 11, 0))  # a Saturday
    monkeypatch.setattr(agents, "_due_by_email", lambda s: [r for r in rows if r["name"] not in sent])
    monkeypatch.setattr(outbox, "likeliest_first", lambda s, due: sorted(due, key=lambda r: r["name"] != "Busy"))
    monkeypatch.setattr(outbox, "follow_up_email", lambda s, name, link, updated=False: ("Following up", "body"))

    async def no_mockup(c, row):
        return ""
    monkeypatch.setattr(outbox, "refresh_mockup", no_mockup)

    async def vet(c, p, name, to, subject, body, link, first, row=None, updated=False):
        sent.append(name)
        b.log("warden", f"sent the follow-up to {name}", "win", {"type": "follow-up"})
        return f"sent the follow-up to {name}"
    monkeypatch.setattr(agents, "_vet_and_send", vet)

    async def first(c):
        raise AssertionError("no new emails at the weekend")
    monkeypatch.setattr(agents, "_send_first", first)
    asyncio.run(agents.warden(ctx))
    assert sent[0] == "Busy" and outbox.in_hours(datetime(2026, 11, 1, 10, 0))  # Sundays send follow-ups too


def test_countries_take_turns_all_over_the_world():
    from hq import outbox
    rows = [{"name": f"UK{i}", "country": "GB"} for i in range(3)] + [{"name": "US0", "country": "US"},
            {"name": "ZA0", "country": "ZA"}, {"name": "US1", "country": "US"}]
    assert [r["name"] for r in outbox.mix_countries(rows)] == ["UK0", "US0", "ZA0", "UK1", "US1", "UK2"]


def test_new_email_cap_grows_five_a_week():
    from datetime import date
    from hq.agents import weekly_new_cap
    assert weekly_new_cap(15, date(2026, 11, 3)) == 15
    assert weekly_new_cap(15, date(2026, 11, 9)) == 20
    assert weekly_new_cap(15, date(2026, 11, 16)) == 25
    assert weekly_new_cap(15, date(2027, 6, 1)) == 50


def test_owner_fixed_new_email_cap_replaces_the_ramp():
    from datetime import date
    from hq.agents import new_email_cap

    class B(dict):
        def get(self, k, d=None):
            return super().get(k, d)

    assert new_email_cap(B({"settings.send_per_day": 15}), date(2026, 12, 3)) == 35  # the ramp, week 4
    assert new_email_cap(B({"settings.send_per_day": 15, "settings.new_per_day": 30}), date(2026, 12, 3)) == 30
    assert new_email_cap(B({"settings.new_per_day": 0}), date(2026, 12, 3)) == 0
    assert new_email_cap(B({"settings.new_per_day": 500}), date(2026, 12, 3)) == 50  # never past the spam guard


def test_emails_found_in_page_text_and_cloudflare():
    from hq import outbox
    hidden = "42" + "".join("%02x" % (ord(c) ^ 0x42) for c in "hi@shop.co.uk")
    html = f'<p>Email: bookings@cuts.co.uk</p><a data-cfemail="{hidden}">x</a> or bob [at] cuts [dot] com'
    assert {"bookings@cuts.co.uk", "hi@shop.co.uk", "bob@cuts.com"} <= set(outbox.emails_in(html))
    assert not outbox.good_address("press@linktr.ee") and not outbox.good_address("user@domain.com")
    assert outbox.good_address("info@clarksbarbers.com")


def test_barbers_one_in_twelve_first_emails():
    """Owner, 11 Nov 2026: at most one barbershop in every 12 first emails."""
    from hq import agents

    class B(dict):
        def get(self, k, d=None): return dict.get(self, k, d)
        def set(self, k, v): self[k] = v

    b = B()
    barber, cafe = {"kind": "barber shop", "name": "Fade Co"}, {"kind": "cafe", "name": "Beans"}
    assert agents.barber_allowed(b)
    agents.note_first_sent(b, barber)
    for _ in range(10):
        assert not agents.barber_allowed(b)
        agents.note_first_sent(b, cafe)
    assert not agents.barber_allowed(b)  # 10 non-barbers since: still blocked
    agents.note_first_sent(b, cafe)
    assert agents.barber_allowed(b)      # 11 non-barbers since: the 12th may be a barber
    assert agents.is_barber({"kind": "hair salon", "name": "Joe's Barbers"})


def test_blank_daily_limits_fall_back_to_default():
    """11 Nov 2026: settings.followups_per_day saved as null crashed Vera on every run."""
    import inspect
    from hq import agents
    src = inspect.getsource(agents.warden)
    assert 'b.get("settings.followups_per_day") or 15' in src
    assert "new_email_cap(b," in src
    assert 'b.get("settings.send_per_day") or 15' in inspect.getsource(agents.new_email_cap)


def test_free_offer_closes_after_ten_yes(tmp_path):
    """Owner, 24 Nov 2026: the free website offer stops after 10 say yes and Vera goes back to normal pricing."""
    from hq import outbox
    b = Brain(tmp_path / "brain.db")
    b.set("settings.free_offer", {"active": True, "target": 10})
    for i in range(9):
        assert "said yes" in outbox.note_free_yes(b, f"Shop {i}", f"s{i}@x.com")
    assert outbox.free_offer_on(b)
    assert outbox.note_free_yes(b, "Shop 0", "s0@x.com") == ""  # the same business twice counts once
    assert "FREE OFFER FULL" in outbox.note_free_yes(b, "Shop 9", "s9@x.com")
    assert not outbox.free_offer_on(b)


def test_free_offer_only_for_weak_websites_and_needs_its_lines():
    from hq import outbox
    weak = {"name": "Ace Plumbing", "website": "https://ace.example", "audit": {"grade": "needs work",
            "problems": [{"problem": "Not mobile friendly", "why": ""}]}}
    good = {**weak, "audit": {"grade": "good", "problems": []}}
    assert not outbox.weak_site(good)
    assert not outbox.weak_site({"name": "No Site"})
    body = ("Hi,\n\nWe'd rebuild it as part of our care plan, from £20 a month. No contract, cancel any time.\n\n"
            "Alfred\n\nDon't want emails from us? Reply STOP.")
    assert outbox.rule_check("A new website for Ace", body, "", True, free=True) == []
    assert "the care plan price" in outbox.rule_check("s", body.replace("£20", "£x"), "", True, free=True)
    assert outbox.YES_WORDS.search("Yes please!") and not outbox.YES_WORDS.search("No thanks, yes we have one")


def test_free_offer_also_takes_ok_sites_with_one_clear_problem():
    from hq import outbox
    base = {"name": "Tim Ho Wan", "website": "https://timhowan.com.hk", "kind": "restaurant"}
    booking = {**base, "audit": {"grade": "good", "score": 82, "booking": True,
                                 "problems": [{"problem": "No easy way to get in touch", "points": 10}]}}
    assert outbox.weak_site(booking)
    small = {**base, "audit": {"grade": "good", "score": 82, "booking": True,
                               "problems": [{"problem": "Phone number isn't tap-to-call", "points": 5}]}}
    assert not outbox.weak_site(small)
    great = {**booking, "audit": {**booking["audit"], "score": 95}}
    assert not outbox.weak_site(great)


def test_daily_send_watch_digs_deeper_asks_hawk_and_tells_the_owner(tmp_path, monkeypatch):
    """Owner, 30 Nov 2026: "Make sure emails get sent out everyday"."""
    import asyncio
    import alerts
    from hq import agents
    b = Brain(tmp_path / "brain.db")
    pushed, hawk = [], []
    async def push(settings, text, kind):
        pushed.append(text)
    async def scout(ctx):
        hawk.append(1)
        return "found leads"
    monkeypatch.setattr(alerts, "push", push)
    monkeypatch.setattr(agents, "scout", scout)
    ctx = agents.Ctx(None, b, None)

    async def run(hour, sent):
        r = await agents._daily_send_watch(ctx, datetime(2026, 11, 30, hour, 5), sent)
        await asyncio.sleep(0)
        return r
    assert asyncio.run(run(10, 0)) is False and not pushed  # too early to worry
    assert asyncio.run(run(12, 3)) is False and not pushed  # emails went: all good
    b.set("warden.why_none.2026-11-30", "no businesses with weak websites waiting")
    assert asyncio.run(run(12, 0)) is True
    assert b.get("warden.deep.2026-11-30") and hawk == [1] and len(pushed) == 1 and "weak websites" in pushed[0]
    asyncio.run(run(13, 0))
    assert len(pushed) == 1 and hawk == [1]  # told once per check, Hawk asked once a day
    asyncio.run(run(15, 0))
    assert len(pushed) == 2


class FakeCloud:
    """An in-memory stand-in for the vera-backup Worker's API."""
    def __init__(self):
        self.items, self.beats = {}, []

    async def call(self, ctx, path, body=None, method="POST"):
        body = body or {}
        if path == "/heartbeat":
            self.beats.append(body)
            return {"ok": True}
        if path == "/reserve":
            for it in body["items"]:
                self.items.setdefault(it["id"], {**it, "to_addr": it["to"], "state": "ready", "sent_by": None,
                                                 "recorded": 0})
            return {"added": len(body["items"])}
        if path == "/waiting":
            return {"items": [i for i in self.items.values() if i["state"] in ("ready", "claimed")]}
        if path == "/claim":
            it = self.items[body["id"]]
            ok = it["state"] == "ready"
            if ok:
                it["state"], it["claimed_by"] = "claimed", "pc"
            return {"ok": ok}
        if path == "/done":
            it = self.items[body["id"]]
            it["state"] = "sent" if body["ok"] else "ready"
            it["sent_by"] = "pc" if body["ok"] else None
            return {"ok": True}
        if path == "/cloud-sent":
            return {"items": [i for i in self.items.values() if i["sent_by"] == "cloud" and not i["recorded"]]}
        if path == "/recorded":
            for i in body["ids"]:
                self.items[i]["recorded"] = 1
            return {"ok": True}
        if path == "/cancel":
            self.items[body["id"]]["state"] = "cancelled"
            return {"cancelled": 1}
        raise AssertionError(path)


def test_cloud_backup_reserve_claim_and_no_double_sends(tmp_path, monkeypatch):
    """Owner, 30 Nov 2026: Vera's cloud backup. Checked emails wait in the cloud; whoever claims one sends it, once."""
    import asyncio
    from types import SimpleNamespace
    from hq import agents, cloud_backup, outbox
    cloud = FakeCloud()
    monkeypatch.setattr(cloud_backup, "call", cloud.call)
    cloud_backup._waiting.update(at=0.0, items=[])
    sent = []
    monkeypatch.setattr(outbox, "send", lambda s, to, subject, body: sent.append(to))
    monkeypatch.setattr(outbox, "record_sent", lambda *a, **k: None)
    monkeypatch.setattr(outbox, "emailed_recently", lambda s, to: False)
    monkeypatch.setattr(outbox, "rule_check", lambda *a, **k: [])

    async def passes(ctx, facts, subject, body):
        return True, ""
    monkeypatch.setattr(outbox, "ai_check", passes)
    b = Brain(tmp_path / "brain.db")
    ctx = agents.Ctx(SimpleNamespace(alfred_email_address="alfred@example.com", memory_dir=str(tmp_path)), b, None)
    today = outbox.uk_now().date().isoformat()

    async def go():
        # checked for the reserve: uploaded, not sent
        mark = cloud_backup.RESERVE.set({"day": today, "kind": "first email"})
        said = await agents._vet_and_send(ctx, {"id": 1, "name": "Ace"}, "Ace", "ace@ace.com", "Hi", "Hi Ace team", "",
                                          first=True, free=True)
        cloud_backup.RESERVE.reset(mark)
        assert said.startswith("sent") and sent == [] and len(cloud.items) == 1
        # the same address can't be emailed another way while it waits up there
        held = await agents._vet_and_send(ctx, {"id": 1, "name": "Ace"}, "Ace", "ace@ace.com", "Hi", "Hi Ace team", "",
                                          first=True)
        assert held.startswith("held back") and sent == []
        # the PC sends it from the reserve: claimed first, then sent, once
        said = await cloud_backup.send_from_reserve(ctx, ["first email"])
        assert said == "sent the first email to Ace" and sent == ["ace@ace.com"]
        assert list(cloud.items.values())[0]["state"] == "sent"
        assert await cloud_backup.send_from_reserve(ctx, ["first email"]) is None and sent == ["ace@ace.com"]
        # one the cloud sent while the PC was off is recorded when it's back, and counted today
        cloud.items["x"] = {"id": "x", "day": today, "kind": "first email", "to_addr": "bob@bob.com", "lead": "Bob",
                            "subject": "Hi Bob", "body": "B", "lead_json": "{}", "state": "sent", "sent_by": "cloud",
                            "sent_day": today, "sent_at": 1795999999000, "recorded": 0}
        notes = await cloud_backup.sync(ctx)
        assert len(notes) == 1 and cloud.items["x"]["recorded"] == 1 and outbox.sent_today_of(ctx, "first email") == 2
        assert await cloud_backup.sync(ctx) == []  # recorded once only
    asyncio.run(go())


def test_cloud_backup_sending_days():
    from hq import cloud_backup
    friday = datetime(2026, 12, 4, 10, 0)
    assert cloud_backup.sending_days(friday) == [("2026-12-04", "first email"), ("2026-12-05", "follow-up")]
    assert cloud_backup.sending_days(friday.replace(hour=18)) == [("2026-12-05", "follow-up")]



def test_change_request_alarms_new_soon_late_and_approved(tmp_path):
    """Owner, 30 Nov 2026: client changes are done within 2 hours; the phone is told at each step, once."""
    from hq import agents
    b = Brain(tmp_path / "brain.db")
    t0 = 1_800_000_000_000
    row = {"id": 7, "website": "ace.example", "kind": "Wording", "status": "received", "due_at": t0 + 2 * 3600000}
    first = agents.change_alarms([row], b, t0)
    assert len(first) == 1 and "New change request #7" in first[0]
    assert agents.change_alarms([row], b, t0 + 60000) == []  # told once
    soon = agents.change_alarms([row], b, t0 + 95 * 60000)
    assert len(soon) == 1 and "30 minutes left" in soon[0]
    late = agents.change_alarms([row], b, t0 + 125 * 60000)
    assert len(late) == 1 and "past its 2 hours" in late[0]
    again = agents.change_alarms([{**row, "status": "revise", "due_at": t0 + 5 * 3600000}], b, t0 + 3 * 3600000)
    assert len(again) == 1 and "More changes asked" in again[0]
    ok = agents.change_alarms([{**row, "status": "approved"}], b, t0 + 6 * 3600000)
    assert len(ok) == 1 and "APPROVED" in ok[0]



def test_monthly_report_uses_only_real_numbers():
    """Owner, 30 Nov 2026: visitors, speed score, changes made that month."""
    from hq import agents
    subject, body = agents.report_email("Kgomotso Maja", "chefmotso.com", "November 2026",
                                        {"views": 1204, "visitors": 388},
                                        {"ok": True, "score": 92, "seconds": 0.4, "problems": [{"line": "No Google description."}]},
                                        [{"kind": "Pictures", "details": "New Mix 0.5kg photo"}])
    assert subject == "Your website in November 2026: chefmotso.com"
    assert "388 people looked at 1,204 pages" in body and "92 out of 100" in body and "New Mix 0.5kg photo" in body
    assert body.startswith("Hi Kgomotso,")
    _, empty = agents.report_email("", "x.example", "November 2026", None, None, [])
    assert "once our visit counter is on your website" in empty and "couldn't open your website" in empty
    assert "none this month" in empty


def test_no_follow_ups_on_weekdays_even_as_a_backup():
    """Owner, 30 Nov 2026: "Never send follow-ups Monday to Friday, even as a backup"."""
    from hq import agents
    assert not hasattr(agents, "weekday_backup")
    import inspect
    src = inspect.getsource(agents.warden)
    assert 'caps["follow-up"] = 0' in src and "weekday_backup" not in src



def test_vera_blocks_not_interested_declined_and_opted_out(tmp_path, monkeypatch):
    """Owner, 30 Nov 2026: never email any lead marked not interested, declined or opted out, one-offs included."""
    import asyncio
    from types import SimpleNamespace
    import kinetic_store as st
    from hq import agents, outbox
    rows = {st.OUTREACH: [{"name": "Grand Barbers", "email": "info@grandbarbers.ie", "status": "not interested"},
                          {"name": "Exposure Men", "email": "x@gmail.com", "status": "opted out"},
                          {"name": "Ace", "email": "ace@ace.com", "status": "contacted"}],
            st.PROSPECTS: [], st.QUOTES: [{"client": "Bob's Cafe", "status": "declined"}]}
    monkeypatch.setattr(st, "rows_of", lambda s, name: rows.get(name, []))
    assert "not interested" in outbox.blocked(None, "info@grandbarbers.ie", "")
    assert "not interested" in outbox.blocked(None, "owner@grandbarbers.ie", "")  # same business, another inbox
    assert "opted out" in outbox.blocked(None, "", "Exposure Men")
    assert "declined" in outbox.blocked(None, "bob@bobs.cafe", "Bob's Cafe")
    assert outbox.blocked(None, "ace@ace.com", "Ace") == ""
    assert outbox.blocked(None, "someone@gmail.com", "Someone") == ""  # a shared free-mail domain blocks nobody else
    sent = []
    monkeypatch.setattr(outbox, "send", lambda *a: sent.append(a))
    b = Brain(tmp_path / "brain.db")
    ctx = agents.Ctx(SimpleNamespace(), b, None)
    said = asyncio.run(agents._vet_and_send(ctx, None, "Grand Barbers", "info@grandbarbers.ie", "Hi", "Body", "", first=False))
    assert said.startswith("held back") and sent == []
    b.set("warden.manual", [{"name": "Grand Barbers", "to": "info@grandbarbers.ie", "subject": "s", "body": "b"}])
    notes = asyncio.run(agents._send_manual(ctx))
    assert sent == [] and "blocked" in notes[0]


def test_penny_tells_deposit_final_and_unknown_once(tmp_path):
    from hq.agents import payment_notes
    b = Brain(tmp_path / "brain.db")
    rows = [{"id": "cs_1", "item": "logo_deposit", "email": "v@x.com", "name": "Victoria", "amount": 7500},
            {"id": "cs_2", "item": "business_final", "email": "a@x.com", "name": "Al", "amount": 44750},
            {"id": "cs_3", "item": None, "email": "c@x.com", "name": "", "amount": 18000}]
    notes = payment_notes(rows, b)
    assert notes[0].startswith("DEPOSIT PAID £75: Victoria") and "buy.stripe.com/14AcN6dYZ8bl797b5U7wA0k" in notes[0]
    assert notes[1].startswith("FINAL PAYMENT £447.50") and "Business website" in notes[1]
    assert "Copywriting" in notes[2] and "Extra pages" in notes[2]
    assert payment_notes(rows, b) == []  # each payment told once


def test_star_review_request_is_ours():
    from hq.agents import review_request
    subject, body = review_request("Victoria Gilmour", "Logo design")
    assert body.startswith("Hi Victoria,") and "your logo design" in body and "Kinetic Web Designs" in body
    assert "Claude" not in body and "Alfred" not in body


def test_iris_builds_four_at_once_bark_first(tmp_path):
    from hq import agents
    from hq.brain import Brain
    b = Brain(tmp_path / "b.db")
    for src, name in (("dm", "Dee Barbers"), ("email", "Eve Plumbing"), ("dm", "Dan Cuts"),
                      ("bark", "Gilmour Glass"), ("email", "Ed Roofing"), ("lead_site", "Upwork job 1")):
        assert agents.queue_build(b, src, name)
    assert not agents.queue_build(b, "bark", "gilmour glass")  # already queued
    first = agents.next_builds(b)
    assert [i["name"] for i in first] == ["Gilmour Glass", "Upwork job 1", "Eve Plumbing", "Ed Roofing", "Dee Barbers"]
    assert [i["builder"] for i in first] == list(agents.BUILDERS)
    assert agents.next_builds(b) == []  # all 5 builders busy
    agents.build_done(b, first[0]["key"], "https://kineticwebdesigns.co.uk/m/gilmour-glass/")
    nxt = agents.next_builds(b)
    assert [(i["name"], i["builder"]) for i in nxt] == [("Dan Cuts", "Iris")]
    assert not agents.queue_build(b, "bark", "Gilmour Glass")  # built already
    assert "Waiting: nothing" in agents.build_line(b)  # 5 builders: Wynn joined from Bark (10 Dec 2026)


def test_builders_top_up_email_then_dm(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from hq import agents, outbox
    from hq.brain import Brain
    b = Brain(tmp_path / "b.db")
    monkeypatch.setattr(outbox, "limited_companies", lambda brain: set())
    monkeypatch.setattr(outbox, "candidates", lambda s, ltd: [{"id": 1, "name": "A Ltd"}, {"id": 2, "name": "B Ltd"}])
    monkeypatch.setattr(outbox, "sole_traders", lambda s, ltd: [{"id": 3, "name": "C Cuts"}, {"id": 4, "name": "D Nails"}])
    b.set("ready.2", "https://x/")
    agents.queue_build(b, "bark", "Gilmour Glass")
    assert agents.top_up_builds(SimpleNamespace(brain=b, settings=None), waiting=3) == 2
    got = agents.next_builds(b)
    assert [i["name"] for i in got] == ["Gilmour Glass", "A Ltd", "C Cuts"]
    agents.build_done(b, got[1]["key"], "https://kineticwebdesigns.co.uk/m/a-ltd/")
    assert b.get("ready.1") == "https://kineticwebdesigns.co.uk/m/a-ltd/"


def test_lead_site_tally_and_report(tmp_path):
    from hq import agents
    from hq.brain import Brain
    b = Brain(tmp_path / "b.db")
    agents.lead_tally(b, "Bark", seen=5, free_replied=2, paid_skipped=3)
    agents.lead_tally(b, "bark", seen=1, au_skipped=1)
    agents.lead_tally(b, "Upwork", seen=2)
    r = agents.lead_report(b)
    assert "Bark: 6 leads seen, 2 free ones replied to, 3 paid skipped, 1 Australian skipped" in r
    assert "Upwork: 2 leads seen" in r and "No credits" in r
    assert agents.SKIP_COUNTRIES == {"AU"}


def test_care_plan_line_asks_them_to_pick_the_plan_that_fits_at_checkout():
    from hq.agents import CARE_PLAN_LINE as line
    assert "let us take care of it" in line and "care plan" in line
    assert "When you check out" in line and "fits the website" in line
    assert "£20" in line and "£25" in line and "£30" in line and "under 2 hours" in line
    assert "Claude" not in line


def test_lead_fit_matches_our_services_and_prices():
    from hq.agents import lead_fit
    assert lead_fit("Health & fitness small business, new website", "£250 - £999")[0]
    assert not lead_fit("New website for my cafe", "Under £250")[0]
    assert not lead_fit("New website", "£100 - £249")[0]
    assert not lead_fit("New website", "£500 - £750")[0]  # owner: budgets reaching £900 (Business website)
    assert lead_fit("New website", "£600 - £900")[0]
    assert lead_fit("Logo design", "£150 - £300")[0]
    assert not lead_fit("Logo design", "£20 - £50")[0]
    assert lead_fit("Shopify store setup", "£1,000 - £2,000")[0]
    assert not lead_fit("Shopify store setup", "£250 - £500")[0]
    assert lead_fit("Website redesign")[0]  # no budget given: we can still quote
    assert not lead_fit("iOS app development", "£5,000")[0]
    assert not lead_fit("Wedding photography", "£800")[0]


def test_tidy_deletes_shorts_and_thumbnails_after_24_hours_only(tmp_path):
    import os, time
    from hq import tidy
    od = tmp_path / "OneDrive"
    files = {
        "Videos/TikTok/TikTok_Joker.mp4": True,
        "Videos/TikTok/TikTok_3_cover.png": True,
        "Videos/YouTube/YouTube_1_Stash_Short.mp4": True,
        "Videos/YouTube/GTA6_thumbnail.jpg": True,
        "Videos/YouTube/Elgato Studio (2026-11-26).mp4": False,  # raw recording: never
        "Videos/YouTube/Finding Area 51 (YouTube).mp4": False,  # long video: never
        "Pictures/GTA6_Part9_thumbnail.jpg": True,
        "Pictures/holiday.jpg": False,
        "Desktop/.playwright-mcp/GTA6-100K-TIKTOK.mp4": True,
        "Desktop/.playwright-mcp/x-2.mp4": False,
    }
    old = time.time() - 30 * 3600
    for rel in files:
        p = od / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"x")
        os.utime(p, (old, old))
    fresh = od / "Videos/TikTok/TikTok_new.mp4"
    fresh.write_bytes(b"x")  # made just now: kept for 24 hours
    n, _ = tidy.run(tmp_path)
    assert n == sum(files.values())
    for rel, gone in files.items():
        assert (od / rel).exists() != gone, rel
    assert fresh.exists()


def test_star_thank_you_has_the_google_review_link():
    from hq.agents import GOOGLE_REVIEW_LINK, review_request
    subject, body = review_request("Motso Smith", "Business website")
    assert GOOGLE_REVIEW_LINK == "https://g.page/r/CQ-BeXIc0BHTEBM/review" and GOOGLE_REVIEW_LINK in body
    assert body.startswith("Hi Motso,") and "Kinetic Web Designs" in body


def test_bark_is_stopped_on_the_owners_word():
    from hq.agents import BARK_STOPPED
    assert BARK_STOPPED is True


def test_undeliverable_addresses_are_held_back(monkeypatch):
    from hq import outbox
    monkeypatch.setenv("JARVIS_EMAIL_DNS_CHECK", "true")
    outbox._domain_seen.clear()
    answers = {
        ("good.co.uk", "MX"): {"Status": 0, "Answer": [{"type": 15, "data": "10 mx.good.co.uk."}]},
        ("gone.co.uk", "MX"): {"Status": 3},
        ("nomail.co.uk", "MX"): {"Status": 0},
        ("nomail.co.uk", "A"): {"Status": 0},
        ("aonly.co.uk", "MX"): {"Status": 0},
        ("aonly.co.uk", "A"): {"Status": 0, "Answer": [{"type": 1, "data": "1.2.3.4"}]},
    }
    monkeypatch.setattr(outbox, "_dns", lambda name, kind: answers.get((name, kind)))
    assert outbox.address_problem("info@good.co.uk") == ""
    assert "doesn't exist" in outbox.address_problem("info@gone.co.uk")
    assert "no mail server" in outbox.address_problem("info@nomail.co.uk")
    assert outbox.address_problem("info@aonly.co.uk") == ""  # mail goes to the domain itself
    assert outbox.address_problem("info@offline.co.uk") == ""  # couldn't check: never drop a good lead
    assert outbox.address_problem("bob@mailinator.com") == "a throwaway inbox"
    assert outbox.address_problem("not-an-email") == "not a usable email address"


# ---- 4 Dec 2026: "make Vera better" batch 1 -----------------------------------------------------------------

def test_vera_spots_spammy_emails():
    from hq import outbox
    link = "https://kineticwebdesigns.co.uk/m/x/"
    good = ("Hi there,\n\nYour site doesn't work well on phones. So I made you this: a free example of a new home page. "
            f"You can open it on your phone here: {link}\n\nSee your design before you pay anything.\n\nWebsites start "
            "from £395, and you pay half when we start building and half once everything's complete.\n\nThanks,\n"
            "Alfred, Kinetic Web Designs\n\nDon't want emails from us? Reply STOP. I won't contact you again.")
    assert outbox.spam_problems("A free website idea for Joe's (4.8★ on Google)", good) == []
    assert any("click here" in p.lower() for p in outbox.spam_problems("Hi", good + "\nClick here"))
    assert any("!!" in p for p in outbox.spam_problems("Your new site!!", good))
    assert any("SHOUTING" in p for p in outbox.spam_problems("A FREE WEBSITE FOR YOU NOW", good))
    shop = "FIDELITY FENCE AND PAVERS L.L.C."  # a business that writes its own name in capitals isn't shouting
    assert outbox.spam_problems(f"A free new website for {shop}", good, shop) == []
    assert outbox.spam_problems("A FREE NEW WEBSITE FOR YOU", good, shop) != []
    assert any("shortened" in p for p in outbox.spam_problems("Hi", good + " https://bit.ly/abc"))
    assert any("links" in p for p in outbox.spam_problems("Hi", good + " https://a.com" * 7))
    assert "spam-filter wording" in ", ".join(outbox.rule_check("Hi", good + " Act now", link, True))


def test_bounce_notices_mark_the_lead_and_block_it(tmp_path, monkeypatch):
    import email
    import email.policy
    from types import SimpleNamespace
    import alfred_mail
    import kinetic_store as st
    from hq import agents, outbox
    gmail = ("From: Mail Delivery Subsystem <mailer-daemon@googlemail.com>\nSubject: Delivery Status Notification "
             "(Failure)\nX-Failed-Recipients: info@gone-barbers.co.uk\n\nAddress not found\n\nYour message wasn't "
             "delivered to info@gone-barbers.co.uk because the address couldn't be found.\n")
    outlook = "Subject: Undeliverable: hi\n\nFinal-Recipient: rfc822; Owner@Shop.com\nAction: failed\n"
    assert outbox.bounced_to(gmail) == "info@gone-barbers.co.uk" and outbox.bounced_to(outlook) == "owner@shop.com"
    assert outbox.is_bounce("Mail Delivery Subsystem <mailer-daemon@googlemail.com>", "Delivery Status Notification (Failure)")
    assert not outbox.is_bounce("joe@shop.com", "Re: Delivery failed?")  # a person, not the mail system
    rows = {st.OUTREACH: [{"name": "Gone Barbers", "email": "info@gone-barbers.co.uk", "status": "contacted",
                           "channel": "email"}]}
    monkeypatch.setattr(st, "rows_of", lambda s, name: rows.get(name, []))
    monkeypatch.setattr(st, "save", lambda s, name, r: rows.__setitem__(name, r))

    def messages(s, days, limit, whole, after_uid=0, only=None):
        m = email.message_from_string(gmail)
        m.uid = 7
        return [m]
    monkeypatch.setattr(alfred_mail, "_messages", messages)
    b = Brain(tmp_path / "brain.db")
    ctx = agents.Ctx(SimpleNamespace(), b, None)
    notes = outbox.watch_bounces(ctx)
    assert len(notes) == 1 and "Gone Barbers" in notes[0] and rows[st.OUTREACH][0]["bounced"]
    assert outbox.watch_bounces(ctx) == []  # the same notice isn't counted twice
    assert outbox.bounces_on(b, outbox.uk_now().date().isoformat()) == 1
    assert "bounced" in outbox.blocked(None, "info@gone-barbers.co.uk", "Gone Barbers")
    monkeypatch.setattr("kinetic_outreach.due_rows", lambda s: rows[st.OUTREACH])
    assert agents._due_by_email(None) == []  # no follow-up to a dead address
    assert outbox.bounce_brake(b, "x") == 3
    b.set("settings.bounce_brake", 0)
    assert outbox.bounce_brake(b, "x") == 0


def test_dead_mockup_link_holds_the_email():
    import asyncio
    from hq import outbox

    class Http:
        def __init__(self, code=None):
            self.code = code

        async def get(self, url, **kw):
            if self.code is None:
                raise OSError("offline")
            return type("R", (), {"status_code": self.code})()
    link = "https://kineticwebdesigns.co.uk/m/x/"
    assert "404" in asyncio.run(outbox.link_problem(Http(404), link))
    assert asyncio.run(outbox.link_problem(Http(200), link)) == ""
    assert asyncio.run(outbox.link_problem(Http(None), link)) == ""  # no internet never holds an email back
    assert asyncio.run(outbox.link_problem(None, link)) == "" and asyncio.run(outbox.link_problem(Http(404), "")) == ""


def test_vera_day_tally_for_atlas(tmp_path):
    from hq import agents, outbox
    b = Brain(tmp_path / "brain.db")
    day = outbox.uk_now().date().isoformat()
    b.log("warden", "checked and sent the first email to A (a.com): \"Hi\"", "win", {"type": "first email"})
    b.log("warden", "checked and sent the first email to B (b.com): \"Hi\"", "win", {"type": "first email"})
    b.log("warden", "held back the email to C. Editor's note: wrong town", "warn")
    b.log("warden", "held back the email to D. Editor's note: odd claim", "warn")
    b.log("warden", "held back the email to E: the opt-out line, spam-filter wording (\"click here\")", "warn")
    b.set(f"bounced.{day}", ["x@y.com"])
    t = outbox.day_tally(b, {"first email": 30, "follow-up": 0}, day)
    assert t["sent"] == {"first email": 2, "follow-up": 0} and t["held"] == 3 and t["bounces"] == 1
    assert t["top_reasons"][0] == ("the AI editor said no", 2)
    line = outbox.tally_line(t)
    assert line.startswith("Vera's day: 2 of 30 first emails") and "1 bounced" in line and "follow-up" not in line
    from datetime import datetime
    ctx = agents.Ctx(None, b, None)
    assert agents.tally_day(ctx, datetime.now()) is None  # no limits saved today: Vera didn't run
    b.set(f"warden.caps.{day}", {"first email": 30, "follow-up": 0})
    assert agents.tally_day(ctx, datetime.now())["held"] == 3
    assert agents.tally_day(ctx, datetime.now()) is None  # once a day


def test_sentinel_watches_disk_and_site_size(tmp_path, monkeypatch):
    from hq import agents
    b = Brain(tmp_path / "brain.db")
    live = tmp_path / "live"
    (live / "m" / "a").mkdir(parents=True)
    for i in range(3):
        (live / "m" / "a" / f"{i}.html").write_text("x")
    out = agents.pc_checks(b, tmp_path, live)
    assert out["website_size"] is True and b.get("health.site_files") == 3 and "disk_space" in out
    monkeypatch.setattr(agents, "SITE_FILE_WARN", 2)
    b.set("health.site_files_checked", 0)
    assert agents.pc_checks(b, tmp_path, live)["website_size"] is False
    assert "Cloudflare" in agents.health_note("website_size", False, b)
    assert "website_size" not in agents.pc_checks(b, tmp_path, tmp_path / "nowhere")  # not on this machine


def test_replies_are_sorted_with_a_suggested_answer():
    from hq import outbox
    assert outbox.reply_kind("Yes please, tell me more") == "interested"
    assert outbox.reply_kind("Sounds nice but it's too expensive for us") == "price"
    assert outbox.reply_kind("We're busy until after Christmas") == "timing"
    assert outbox.reply_kind("We already have a web designer") == "has someone"
    assert outbox.reply_kind("Who are you?") == "question"
    assert outbox.reply_kind("ok") == "other"
    draft = outbox.reply_draft("price", "Ace Roofing")
    assert draft.startswith("Hi Ace Roofing team,") and "£20 a month" in draft and draft.endswith("Kinetic Web Designs")
    assert outbox.reply_draft("question", "Ace") == "" and outbox.reply_draft("other", "Ace") == ""


# ---- 4 Dec 2026: batch 2 ------------------------------------------------------------------------------------

def test_out_of_office_is_not_a_reply(tmp_path, monkeypatch):
    import email
    import email.policy
    from types import SimpleNamespace
    import alfred_mail
    import kinetic_outreach as tracker
    import kinetic_store as st
    from hq import agents, outbox
    ooo = email.message_from_string(policy=email.policy.default, s="From: Joe <joe@joes.com>\nSubject: Automatic reply: A free website idea\n"
                                    "Auto-Submitted: auto-replied\n\nI'm out of the office until Monday.\n")
    real = email.message_from_string("From: Joe <joe@joes.com>\nSubject: Re: A free website idea\n\n"
                                     "I'm out of office today but yes, interested!\n")
    assert outbox.auto_reply(ooo, "I'm out of the office until Monday.")
    assert outbox.auto_reply(email.message_from_string("Subject: Out of Office: back 9 Dec\n\nhi"), "hi")
    assert not outbox.auto_reply(real, "Sounds good, call me")
    rows = {st.OUTREACH: [{"name": "Joe's", "email": "joe@joes.com", "status": "contacted"}]}
    monkeypatch.setattr(st, "rows_of", lambda s, name: rows.get(name, []))
    ooo.uid = 5
    monkeypatch.setattr(alfred_mail, "_messages", lambda *a, **k: [ooo])
    tracked = []
    monkeypatch.setattr(tracker, "track", lambda *a, **k: tracked.append(a))
    ctx = agents.Ctx(SimpleNamespace(), Brain(tmp_path / "brain.db"), None)
    notes = outbox.watch_replies(ctx)
    assert tracked == [] and "automatic reply" in notes[0]
    assert outbox.watch_replies(ctx) == []  # noted once


def test_vera_week_health(tmp_path):
    from datetime import date, timedelta
    from hq import outbox
    b = Brain(tmp_path / "brain.db")
    today = date(2026, 12, 6)
    assert outbox.week_health(b, today) is None
    for i in range(5):
        b.set(f"warden.tally.{(today - timedelta(days=i)).isoformat()}",
              {"sent": {"first email": 20, "follow-up": 0}, "bounces": 1 if i < 3 else 0, "replies": 1, "opt_outs": 0})
    w = outbox.week_health(b, today)
    assert w["sent"] == 100 and w["bounces_per_100"] == 3.0 and w["replies_per_100"] == 5.0 and w["warning"]
    assert "spam" in outbox.week_line(w)


def test_sentinel_gmail_note():
    from hq import agents
    assert "app password" in agents.health_note("gmail_login", False, None)


def test_bounce_brake_counts_only_todays_different_addresses(tmp_path, monkeypatch):
    import email
    import email.policy
    from datetime import datetime, timedelta
    from types import SimpleNamespace
    import alfred_mail
    import kinetic_store as st
    from hq import agents, outbox
    rows = {st.OUTREACH: [{"name": n, "email": f"info@{n}.com", "status": "contacted"} for n in ("a", "b", "c")]}
    monkeypatch.setattr(st, "rows_of", lambda s, name: rows.get(name, []))
    monkeypatch.setattr(st, "save", lambda s, name, r: None)
    now = datetime.now().astimezone()

    def notice(uid, to, when):
        m = email.message_from_string(
            f"From: mailer-daemon@googlemail.com\nSubject: Delivery Status Notification (Failure)\n"
            f"Date: {email.utils.format_datetime(when)}\nX-Failed-Recipients: {to}\n\nfailed\n",
            policy=email.policy.default)
        m.uid = uid
        return m
    msgs = [notice(1, "info@a.com", now), notice(2, "info@a.com", now),  # the same address twice
            notice(3, "info@b.com", now - timedelta(days=2)),            # an older bounce
            notice(4, "info@c.com", now)]
    monkeypatch.setattr(alfred_mail, "_messages",
                        lambda s, d, l, w, after_uid=0, only=None: [m for m in msgs if not only or m.uid == only])
    b = Brain(tmp_path / "brain.db")
    notes = outbox.watch_bounces(agents.Ctx(SimpleNamespace(), b, None))
    assert len(notes) == 3  # a, b and c each marked once
    assert outbox.bounces_on(b, outbox.uk_now().date().isoformat()) == 2  # only today's: a and c


# ---- 4 Dec 2026: batch 3 ------------------------------------------------------------------------------------

def test_dms_stay_under_1000_characters():
    from hq import outbox
    link = "https://kineticwebdesigns.co.uk/m/teds-grooming-room-soho/"
    for kind in ("barber", "guest house"):
        p = {"name": "Ted's Grooming Room | Soho", "rating": 4.9, "reviews": 1234, "kind": kind}
        text = outbox.dm_text(None, p, link)
        assert len(text) < outbox.DM_LIMIT and link in text and "£20 a month" in text and "within 2 hours" in text


def test_email_must_name_the_business():
    from hq import outbox
    assert outbox.name_problem("Hi Ted's Grooming Room team,", "Ted's Grooming Room | Soho") == ""
    assert outbox.name_problem("Hi Fade Inn team, ...", "The Fade Inn Ltd") == ""
    assert "isn't in the email" in outbox.name_problem("Hi Bob's Barbers team,", "Ted's Grooming Room")
    assert outbox.name_problem("Hi there", "") == ""


def test_certificate_check(monkeypatch):
    from hq import agents
    assert agents.cert_days_left("no-such-host.invalid") is None
    assert "certificate" in agents.health_note("website_certificate", False, type("B", (), {"get": lambda s, k: 5})())


# ---- 7 Dec 2026: batch 4 ------------------------------------------------------------------------------------

def test_no_emails_on_christmas_boxing_day_and_new_year():
    from datetime import datetime
    from hq import outbox
    assert not outbox.in_hours(datetime(2026, 12, 25, 10, 0)) and not outbox.in_hours(datetime(2026, 12, 26, 10, 0))
    assert not outbox.in_hours(datetime(2027, 1, 1, 10, 0))
    assert outbox.in_hours(datetime(2026, 12, 24, 10, 0)) and outbox.in_hours(datetime(2027, 1, 2, 10, 0))


def test_rating_in_email_must_match_google():
    from hq import outbox
    p = {"name": "Joe's", "rating": 4.8}
    assert outbox.rating_problem("A free website idea for Joe's (4.8★ on Google)", "", p) == ""
    assert "4.6★" in outbox.rating_problem("Hi", "4.6★ from 300 Google reviews", p)
    assert outbox.rating_problem("Hi", "5★", {"name": "x"}) == ""


def test_hawk_skips_cities_that_found_nothing_twice(tmp_path, monkeypatch):
    import asyncio
    from types import SimpleNamespace
    import kinetic_find as kf
    import kinetic_store as st
    from hq import agents
    b = Brain(tmp_path / "brain.db")
    b.set("settings.trade_mix", False)
    b.set("settings.trade", "barbers")
    city0 = agents.UK_CITIES[0]
    b.set(f"scout.empty.{city0.lower()}.barbers", 2)
    seen = []

    async def find(s, args, http):
        seen.append(args["town"])
    monkeypatch.setattr(kf, "find", find)
    monkeypatch.setattr(st, "rows_of", lambda s, name: [])
    asyncio.run(agents._hunt(agents.Ctx(SimpleNamespace(), b, None)))
    assert seen and seen[0] != city0
    assert b.get(f"scout.empty.{seen[0].lower()}.barbers") == 1  # nothing new there either: one strike


def test_sentinel_instagram_token(monkeypatch):
    import asyncio
    from types import SimpleNamespace
    import instagram_dms as ig
    from hq import agents
    monkeypatch.setattr(ig, "current_token", lambda s: "t")

    class Http:
        def __init__(self, code, body):
            self.code, self.body = code, body

        async def get(self, url, **kw):
            return SimpleNamespace(status_code=self.code, json=lambda: self.body)
    s = SimpleNamespace()
    assert asyncio.run(agents.instagram_token_ok(s, Http(200, {"id": "1"}))) is True
    assert asyncio.run(agents.instagram_token_ok(s, Http(400, {"error": {"code": 190}}))) is False
    assert asyncio.run(agents.instagram_token_ok(s, Http(500, {}))) is None
    assert "expired" in agents.health_note("instagram_token", False, None)


def _concept_setup(tmp_path, monkeypatch, leads):
    import asyncio
    from hq import agents, outbox
    b = Brain(tmp_path / "b.db")
    ctx = agents.Ctx(None, b, None)
    sent = []

    async def nothing(c):
        return None

    async def email_for(c, p):
        return f"hi@{p['id']}.co.uk"

    async def vet(c, p, name, to, subject, body, link, first, row=None, updated=False, free=False):
        sent.append(("offer" if free else "concept", name, link))
        return f"sent the first email to {name}"

    async def offer(c):
        sent.append(("offer", "", ""))
        return "sent the offer email"
    monkeypatch.setattr(outbox, "check_companies", nothing)
    monkeypatch.setattr(outbox, "limited_companies", lambda brain: set())
    monkeypatch.setattr(outbox, "candidates", lambda s, ltd: leads)
    monkeypatch.setattr(outbox, "email_for", email_for)
    monkeypatch.setattr(outbox, "already_emailed", lambda s, to: "")
    monkeypatch.setattr(outbox, "first_email", lambda s, p, link, brain=None: ("A website idea", f"Hi {link}"))
    monkeypatch.setattr(outbox, "praise_and_gap", lambda p, brain=None: ("", ""))
    monkeypatch.setattr(agents, "_vet_and_send", vet)
    monkeypatch.setattr(agents, "_send_free_first", offer)
    return b, ctx, sent, lambda: asyncio.run(agents._send_first(ctx))


def test_first_email_waits_for_its_concept_and_the_offer_is_only_the_fallback(tmp_path, monkeypatch):
    # owner, 9 Dec 2026: "all emails get a concept, even if that means fewer emails per day"
    leads = [{"id": 1, "name": "A Ltd"}, {"id": 2, "name": "B Ltd"}]
    b, ctx, sent, run = _concept_setup(tmp_path, monkeypatch, leads)
    b.set("settings.free_offer", {"active": True})
    b.set("ready.2", "https://kineticwebdesigns.co.uk/m/b-ltd/")
    assert run().startswith("sent") and sent == [("concept", "B Ltd", "https://kineticwebdesigns.co.uk/m/b-ltd/")]
    sent.clear()
    b.set("ready.2", "")
    assert run() == "sent the offer email" and sent == [("offer", "", "")]  # no concept ready: emails never stop
    sent.clear()
    b.set("settings.free_offer", {"active": False})
    assert not run().startswith("sent") and sent == []  # the offer switched off: concept emails only
    b.set("settings.free_offer", {"active": True})
    b.set("settings.concept_first", False)  # the old order: the offer email first
    b.set("ready.2", "https://kineticwebdesigns.co.uk/m/b-ltd/")
    run()
    assert sent == [("offer", "", "")]


def test_leads_waiting_for_a_concept_skip_the_offer_email(tmp_path):
    from hq import agents
    b = Brain(tmp_path / "b.db")
    agents.queue_build(b, "email", "A Ltd", "7")
    assert agents.being_built(b, 7) and not agents.being_built(b, 8)
    agents.next_builds(b)  # now with a builder
    assert agents.being_built(b, 7)


def test_email_leads_stay_queued_for_the_builders_even_with_dms_waiting(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from hq import agents, outbox
    b = Brain(tmp_path / "b.db")
    monkeypatch.setattr(outbox, "limited_companies", lambda brain: set())
    monkeypatch.setattr(outbox, "candidates", lambda s, ltd: [{"id": i, "name": f"E{i} Ltd"} for i in range(1, 6)])
    monkeypatch.setattr(outbox, "sole_traders", lambda s, ltd: [{"id": 9, "name": "D Cuts"}])
    for i in range(10, 14):
        agents.queue_build(b, "dm", f"Dm {i}", str(i))
    b.set("settings.email_builds_waiting", 3)
    assert agents.top_up_builds(SimpleNamespace(brain=b, settings=None), waiting=4) == 3
    assert [i["name"] for i in agents.next_builds(b)] == ["E1 Ltd", "E2 Ltd", "E3 Ltd", "Dm 10", "Dm 11"]


def test_concept_email_has_the_link_and_no_free_wording(monkeypatch):
    import kinetic_sales as sales
    from hq import outbox
    tail = "Thanks,\nAlfred, Kinetic Web Designs\n\nDon't want emails from us? Reply STOP."
    monkeypatch.setattr(sales, "outreach_draft", lambda s, a, ch: {
        "body": f"Subject: x\n\nHi.\n\nWebsites start from £395, and you pay half when we start and half once complete.\n\n{tail}"})
    p = {"id": 3, "name": "Clark Plumbing", "kind": "plumber", "town": "Leeds", "country": "GB", "rating": 4.8,
         "reviews": 60, "website": "https://clarkplumbing.co.uk"}
    link = "https://kineticwebdesigns.co.uk/m/clark-plumbing/"
    subject, body = outbox.first_email(None, p, link)
    assert link in body and "free" not in f"{subject}\n{body}".lower()
    assert "Alfred, Kinetic Web Designs" in body and outbox.CHANGES_OFFER in body
    assert outbox.rule_check(subject, body, link, True, name=p["name"]) == []


def test_mockup_host_and_the_file_limit_guard(tmp_path):
    from hq import agents, builds, outbox
    b = Brain(tmp_path / "b.db")
    assert outbox.mockup_host(b) == {"url": outbox.SITE, "project": "kinetic", "folder": str(outbox.LIVE)}
    b.set("settings.mockup_host", {"url": "https://concepts.example/", "project": "kinetic-concepts", "folder": ""})
    assert outbox.mockup_host(b)["project"] == "kinetic"  # half filled in: stays on the main site
    b.set("settings.mockup_host", {"url": "https://concepts.example/", "project": "kinetic-concepts",
                                   "folder": str(tmp_path / "site")})
    host = outbox.mockup_host(b)
    assert host["url"] == "https://concepts.example" and "kinetic-concepts" in builds.where(host)["deploy"]
    page = tmp_path / "site" / "m" / "a-ltd"
    page.mkdir(parents=True)
    for i in range(outbox.MOCKUP_FILE_BUDGET + 1):
        (page / f"{i}.jpg").write_text("x")
    assert "adds 26 files" in builds.page_too_big(host, "https://concepts.example/m/a-ltd/")
    assert builds.page_too_big(host, "https://other.example/m/a-ltd/") == ""
    assert builds.site_full(host) == ""
    old = agents.SITE_FILE_WARN
    agents.SITE_FILE_WARN = 10
    try:
        assert "Cloudflare Pages refuses" in builds.site_full(host)
    finally:
        agents.SITE_FILE_WARN = old


# ---- 10 Dec 2026: HQ fixes itself (hq/watchdog.py) ----
def test_stale_runs_are_closed_and_fail_streak_alerts_once(tmp_path):
    from hq import watchdog
    b = Brain(tmp_path / "brain.db")
    b.run_started("scout")  # left open by a crash
    assert watchdog.close_stale_runs(b) == 1
    assert b.last_run("scout")["finished"] and not b.last_run("scout")["ok"]
    notes = []
    for _ in range(4):
        rid = b.run_started("warden")
        b.run_finished(rid, False, "boom")
        notes.append(watchdog.after_failure(b, "warden", "Vera", "boom"))
    assert notes[0] is None and notes[1] is None and "3 runs in a row" in notes[2] and notes[3] is None
    rid = b.run_started("warden")
    b.run_finished(rid, True, "ok")
    assert watchdog.fail_streak(b, "warden") == 0


def test_watchdog_spots_a_frozen_office(tmp_path):
    import time as _t
    from hq import watchdog
    b = Brain(tmp_path / "brain.db")
    now = _t.time()
    b.set(watchdog.HEARTBEAT_KEY, now - 30)
    assert watchdog.diagnose(b, {}, http_ok=lambda port: True, now=now) == []
    b.set(watchdog.HEARTBEAT_KEY, now - 3600)
    with b._db() as db:
        db.execute("INSERT INTO runs (agent, started) VALUES ('scout', ?)", (now - 3 * 3600,))
    problems = watchdog.diagnose(b, {"scout": 45}, http_ok=lambda port: False, now=now)
    assert len(problems) == 3 and "didn't answer" in problems[0] and "60 min ago" in problems[1]
    assert "scout run" in problems[2]
    # a run inside its limit is not stuck
    assert watchdog.stuck_runs(b, {"scout": 500}, now) == []


def test_watchdog_stops_only_the_exact_hq_processes():
    from hq import watchdog
    net = ("  Proto  Local Address          Foreign Address        State           PID\n"
           "  TCP    127.0.0.1:8340         0.0.0.0:0              LISTENING       111\n"
           "  TCP    127.0.0.1:8341         0.0.0.0:0              LISTENING       222\n"
           "  TCP    127.0.0.1:83411        0.0.0.0:0              LISTENING       333\n")
    assert watchdog.parse_netstat(net, 8341) == 222 and watchdog.parse_netstat(net, 9999) is None
    owner = {"ProcessId": 222, "ParentProcessId": 5, "CommandLine": '"C:/py/python.exe" -m hq.app'}
    launcher = {"ProcessId": 5, "CommandLine": '"C:/venv/python.exe"  -m hq.app'}
    other = {"ProcessId": 5, "CommandLine": "explorer.exe"}
    assert watchdog.pids_to_stop("hq", owner, launcher) == [222, 5]
    assert watchdog.pids_to_stop("hq", owner, other) == [222]
    assert watchdog.pids_to_stop("hq", {"ProcessId": 9, "CommandLine": "python -m hq.watchdog"}, None) == []
    alfred = {"ProcessId": 7, "CommandLine": "C:/venv/python.exe C:/jarvis/server.py --serve"}
    assert watchdog.pids_to_stop("alfred", alfred, None) == [7]


def test_restart_limit_per_hour():
    from hq import watchdog
    now = 10_000.0
    state = {"hq.restarts": [now - 4000, now - 100, now - 50, now - 10]}
    assert not watchdog.restarts_allowed(state, "hq", now) and len(state["hq.restarts"]) == 3
    assert watchdog.restarts_allowed({"hq.restarts": [now - 4000]}, "hq", now)


def test_every_agent_has_a_time_limit():
    assert all(a.max_minutes >= 30 for a in roster())
    assert {a.key: a.max_minutes for a in roster()}["scout"] == 45


def test_a_held_back_lead_is_not_queued_again(tmp_path):
    from hq import agents
    b = Brain(tmp_path / "brain.db")
    agents.queue_build(b, "email", "Goldfish Street", "3621")
    agents.build_done(b, "email:3621")
    assert b.get("skip.3621") and not b.get("ready.3621")
    agents.queue_build(b, "email", "Teko", "4808")
    agents.build_done(b, "email:4808", "https://kineticwebdesigns.co.uk/m/teko-ph/")
    assert not b.get("skip.4808") and b.get("ready.4808")


def test_emails_carry_the_200_revamp_care_plan_and_add_ons(tmp_path):
    # owner, 10 Dec 2026: £200 revamp in their own currency, the care plan tiers so they stay, logo and Google profile extra
    from hq import outbox
    s = __import__("config").Settings()
    us = outbox.revamp_offer(s, {"country": "US", "name": "D & J Electric"})
    assert "$249 (£200)" in us and "(£20) a month for 1 page" in us and "(£30) a month for more than 5 pages" in us
    assert "logo" in us and "Google Business Profile" in us and "Cancel any time" in us
    uk = outbox.revamp_offer(s, {"country": "GB", "name": "Sauchiehall Barbers"})
    assert "revamp your website for £200," in uk and "£25 a month for up to 5 pages" in uk
    assert "free" not in (us + uk).lower()
