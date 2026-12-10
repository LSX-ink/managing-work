"""Hawk's three assistant hunters (hq/hawk_assistants): Kite digs emails, Falcon audits sites, Owl checks Instagram.
All with fakes: nothing here touches the network."""
import asyncio
import time
from datetime import datetime
from types import SimpleNamespace

import pytest

from hq.brain import Brain


@pytest.fixture
def ctx(tmp_path):
    return SimpleNamespace(settings=SimpleNamespace(), brain=Brain(tmp_path / "b.db"), http=None)


def lead(i, name, site="", **kw):
    return {"id": i, "name": name, "website": site, "kind": kw.pop("kind", "barber shop"), "town": "Leeds", **kw}


def fake_pages(monkeypatch, pages: dict, seen: list | None = None):
    from hq import hawk_assistants as ha

    async def page(http, url):
        if seen is not None:
            seen.append(url)
        key = url.rstrip("/")
        if key not in pages:
            raise ValueError("The site answered 404")
        got = pages[key]
        return (got if isinstance(got, tuple) else (url, got))
    monkeypatch.setattr(ha, "page", page)


def test_kite_reads_hidden_addresses():
    from hq import hawk_assistants as ha
    hidden = "".join(f"{ord(c) ^ 0x2a:02x}" for c in "shop@brightcuts.co.uk")
    text = ('<p>Email: hello&#64;brightcuts.co.uk</p><span>bookings at brightcuts dot co dot uk</span>'
            f'<a href="/cdn-cgi/l/email-protection" data-cfemail="2a{hidden}">x</a>')
    got = ha.page_emails(text)
    assert {"hello@brightcuts.co.uk", "bookings@brightcuts.co.uk", "shop@brightcuts.co.uk"} <= set(got)
    assert ha.page_emails("Call us at 0113 496 0000 or find us at the market.") == []


async def test_kite_digs_own_domain_emails_for_vera(ctx, monkeypatch):
    from hq import hawk_assistants as ha, outbox
    b = ctx.brain
    leads = [lead(1, "Bright Cuts", "https://brightcuts.co.uk"),
             lead(2, "Agency Built", "https://agencybuilt.com"),
             lead(3, "Gmail Barbers", "https://gmailbarbers.com", facebook="https://www.facebook.com/gmailbarbers"),
             lead(4, "Has Email", "https://hasemail.com"),
             lead(5, "Skipped", "https://skipped.com"),
             lead(6, "No Mail Server", "https://nomx.com"),
             lead(7, "Dead Site", "https://dead.com", audit={"grade": "down"}),
             lead(8, "Over The Limit", "https://later.com")]
    b.set("skip.1", ha.NO_EMAIL)   # Vera dropped it for having no email
    b.set("email.4", "hi@hasemail.com")
    b.set("skip.5", "same inbox as someone, already emailed")
    fake_pages(monkeypatch, {
        "https://brightcuts.co.uk": '<a href="/contact-us">Contact</a><a href="https://other.com/contact">x</a>',
        "https://brightcuts.co.uk/contact-us": "Write to bookings [at] brightcuts [dot] co [dot] uk",
        "https://agencybuilt.com": "Site by <a href='mailto:jo@webdesignerco.com'>Jo</a>",
        "https://gmailbarbers.com": "<p>Follow us</p>",
        "https://www.facebook.com/gmailbarbers/about": "gmailbarbers.leeds@gmail.com",
        "https://nomx.com": "mailto:info@nomx.com",
    })
    monkeypatch.setattr(outbox, "candidates", lambda s, ltd=None: leads)
    monkeypatch.setattr(outbox, "limited_companies", lambda brain: set())
    monkeypatch.setattr(outbox, "already_emailed", lambda s, to: "")
    monkeypatch.setattr(outbox, "blocked", lambda s, to="", name="": "")
    monkeypatch.setattr(outbox, "address_problem", lambda a: "nomx.com has no mail server" if "nomx" in a else "")
    got = await ha.kite(ctx, 4)
    assert got["looked"] == 4 and got["found"] == 2 and got["names"] == ["Bright Cuts", "Gmail Barbers"]
    assert b.get("email.1") == "bookings@brightcuts.co.uk" and not b.get("skip.1")  # Vera's again
    assert b.get("email.3") == "gmailbarbers.leeds@gmail.com"
    assert not b.get("email.2") and not b.get("email.6")  # a web designer's inbox; a domain with no mail server
    assert b.get("skip.5") and not b.get("kite.tried.5") and not b.get("kite.tried.7")
    assert not b.get("kite.tried.8")  # bounded: four digs a run
    again = await ha.kite(ctx, 4)  # never the same site twice
    assert again["looked"] == 1 and b.get("kite.tried.8")


async def test_kite_never_takes_an_inbox_already_emailed(ctx, monkeypatch):
    from hq import hawk_assistants as ha, outbox
    fake_pages(monkeypatch, {"https://twin.co.uk": "mailto:info@twin.co.uk"})
    monkeypatch.setattr(outbox, "candidates", lambda s, ltd=None: [lead(1, "Twin Branch", "https://twin.co.uk")])
    monkeypatch.setattr(outbox, "limited_companies", lambda brain: set())
    monkeypatch.setattr(outbox, "already_emailed", lambda s, to: "Twin Main")
    monkeypatch.setattr(outbox, "blocked", lambda s, to="", name="": "")
    monkeypatch.setattr(outbox, "address_problem", lambda a: "")
    assert (await ha.kite(ctx, 5))["found"] == 0 and not ctx.brain.get("email.1")


async def test_falcon_audits_four_at_a_time_for_the_free_offer(ctx, monkeypatch):
    import kinetic_find as kf
    from hq import hawk_assistants as ha, outbox
    b = ctx.brain
    leads = [lead(i, f"Shop {i}", f"https://shop{i}.com") for i in range(1, 9)]
    leads.append(lead(9, "Branch of 1", "https://www.shop1.com/leeds"))  # same website as lead 1
    leads.append(lead(10, "Plumb Co", "https://plumbco.com", kind="plumber"))
    leads[1]["audit"] = {"grade": "weak"}  # already audited by Hawk's own search
    b.set("audit.3", {"grade": "good"})
    b.set("audit_failed.4", 2)
    monkeypatch.setattr(outbox, "candidates", lambda s, ltd=None: leads)
    monkeypatch.setattr(outbox, "limited_companies", lambda brain: set())
    monkeypatch.setattr(outbox, "weak_site", lambda p: p["audit"]["score"] < 50)
    now, most, order = {"n": 0}, {"n": 0}, []

    async def audit(http, url):
        order.append(url)
        now["n"] += 1
        most["n"] = max(most["n"], now["n"])
        await asyncio.sleep(0.01)
        now["n"] -= 1
        if "shop5" in url:
            raise ValueError("didn't load")
        return {"url": url, "grade": "weak" if "shop6" in url or "plumbco" in url else "good",
                "score": 40 if "shop6" in url or "plumbco" in url else 80}
    monkeypatch.setattr(kf, "audit_url", audit)
    got = await ha.falcon(ctx, 6)
    assert order[0] == "https://plumbco.com"  # trades first, like Vera's free offer
    assert len(order) == 6 and "https://www.shop1.com/leeds" not in order and most["n"] <= ha.FALCON_AT_ONCE
    assert got == {"audited": 5, "weak": 2, "failed": 1}
    assert b.get("audit.6")["grade"] == "weak" and b.get("audit_failed.5") == 1 and not b.get("audit.5")
    assert not any(u in order for u in ("https://shop2.com", "https://shop3.com", "https://shop4.com"))


async def test_instagram_activity_read_from_the_public_page(monkeypatch):
    from hq import hawk_assistants as ha
    now = time.time()
    fresh, old = int(now - 20 * 86400), int(now - 400 * 86400)
    fake_pages(monkeypatch, {
        "https://www.instagram.com/fresh": f'{{"taken_at_timestamp":{old}}}{{"taken_at_timestamp":{fresh}}}',
        "https://www.instagram.com/stale": f'{{"taken_at":{old}}}',
        "https://www.instagram.com/empty": '<meta content="12 Followers, 3 Following, 0 Posts - See photos">',
        "https://www.instagram.com/walled": ("https://www.instagram.com/accounts/login/?next=/walled/", "Log in"),
        "https://www.instagram.com/many": '<meta content="1,200 Followers, 1.2K Posts">',
    })
    assert await ha.instagram_recent(None, "fresh", now) is True
    assert await ha.instagram_recent(None, "stale", now) is False
    assert await ha.instagram_recent(None, "empty", now) is False
    assert await ha.instagram_recent(None, "walled", now) is None  # can't tell: not held against them
    assert await ha.instagram_recent(None, "many", now) is None
    assert await ha.instagram_recent(None, "gone", now) is None
    assert ha.handle_of("https://www.instagram.com/brightcuts./") == "brightcuts"
    assert ha.handle_of("@bright_cuts") == "bright_cuts" and ha.handle_of("https://instagram.com/p/") == ""


async def test_owl_feeds_active_accounts_to_blade_and_marks_dead_ones(ctx, monkeypatch):
    from hq import hawk_assistants as ha, outbox
    b = ctx.brain
    leads = [lead(1, "Fresh Cuts", instagram="https://www.instagram.com/freshcuts/"),
             lead(2, "Stale Cuts", "https://stale.com"),
             lead(3, "No Gram", "https://nogram.com"),
             lead(4, "Twin Fresh", instagram="@freshcuts"),
             lead(5, "Fake Cuts", instagram="@someoneelse"),
             lead(6, "Walled", instagram="@walled"),
             lead(7, "Old None", instagram="@oldnone")]
    b.set("ig.none.7", True)
    monkeypatch.setattr(outbox, "sole_traders", lambda s, ltd: leads)
    monkeypatch.setattr(outbox, "limited_companies", lambda brain: set())

    async def handle(http, p):
        return {"https://stale.com": "stalecuts"}.get(p.get("website"), "")
    monkeypatch.setattr(outbox, "instagram_handle", handle)

    async def recent(http, h, now=None):
        return {"freshcuts": True, "stalecuts": False}.get(h)
    monkeypatch.setattr(ha, "instagram_recent", recent)
    checked = []

    async def exists(h, name=""):
        checked.append(h)
        return {"freshcuts": True, "someoneelse": False}.get(h)
    monkeypatch.setattr(outbox, "instagram_exists", exists)
    got = await ha.owl(ctx, 10)
    assert got == {"looked": 6, "active": 2, "dead": 2, "none": 1}
    assert b.get("ig.handle.1") == "freshcuts" and b.get("ig.ok.freshcuts") is True
    assert b.get("ig.none.2") and b.get("ig.dead.stalecuts") and not b.get("ig.handle.2")
    assert b.get("ig.none.3") and not b.get("ig.handle.3")
    assert b.get("ig.handle.4") == "freshcuts"  # same account: Blade's one-DM-per-inbox rule still applies
    assert b.get("ig.none.5") and b.get("ig.dead.someoneelse")
    assert b.get("ig.handle.6") == "walled" and b.get("ig.ok.walled") is None  # unknown: Blade marks it "check first"
    assert "stalecuts" not in checked  # no post in six months: not worth opening a browser for
    assert (await ha.owl(ctx, 10))["looked"] == 0  # each lead once


async def test_owl_leaves_accounts_we_already_dmd(ctx, monkeypatch):
    from hq import hawk_assistants as ha, outbox
    ctx.brain.set("ig.dm.freshcuts", "Fresh Cuts Leeds")
    monkeypatch.setattr(outbox, "sole_traders", lambda s, ltd: [lead(1, "Fresh Cuts Bradford", instagram="@freshcuts")])
    monkeypatch.setattr(outbox, "limited_companies", lambda brain: set())

    async def never(*a, **k):
        raise AssertionError("no need to check an account we already messaged")
    monkeypatch.setattr(ha, "instagram_recent", never)
    monkeypatch.setattr(outbox, "instagram_exists", never)
    got = await ha.owl(ctx, 5)
    assert got["looked"] == 1 and got["active"] == 0 and not ctx.brain.get("ig.handle.1")


async def test_switches_limits_and_their_own_lines(ctx, monkeypatch):
    from hq import hawk_assistants as ha
    b = ctx.brain
    calls = {}

    def fake(name, result):
        async def run(c, n):
            calls[name] = n
            return result
        return run
    monkeypatch.setattr(ha, "kite", fake("kite", {"looked": 8, "found": 6, "names": ["A", "B"]}))
    monkeypatch.setattr(ha, "falcon", fake("falcon", {"audited": 12, "weak": 5, "failed": 0}))

    async def broken(c, n):
        raise RuntimeError("Edge isn't installed")
    monkeypatch.setattr(ha, "owl", broken)
    b.set("settings.hawk_assistant.vale", False)  # Vale digs like Kite (own test below)
    b.set("settings.kite_per_run", 99)  # held to the most a run
    lines = await ha.run_all(ctx)
    assert calls == {"kite": ha.MAX_PER_RUN["kite"], "falcon": ha.PER_RUN["falcon"]}
    assert lines[0] == "Kite found 6 emails for Vera (dug 8 websites): A, B"
    assert lines[1] == "Falcon audited 12 websites: 5 weak enough for the free rebuild offer"
    assert lines[2].startswith("Owl hit a problem: RuntimeError")
    logged = [e["text"] for e in b.events(agent="scout")]
    assert logged == lines and [e["kind"] for e in b.events(agent="scout")] == ["win", "win", "warn"]
    calls.clear()
    b.set("settings.hawk_assistant.falcon", False)
    b.set("settings.hawk_assistant.owl", False)
    b.set("settings.kite_per_run", 0)  # 0 a run: off too
    assert await ha.run_all(ctx) == [] and calls == {}
    b.set("settings.kite_per_run", 3)
    b.set("settings.hawk_assistants", False)  # all three off
    assert await ha.run_all(ctx) == [] and calls == {}


async def test_hawk_runs_with_his_assistants_and_two_searches(ctx, monkeypatch):
    from hq import agents, hawk_assistants as ha
    hunts, order = [], []

    async def hunt(c):
        order.append("hunt")
        hunts.append(1)
        await asyncio.sleep(0.01)
        return f"{len(hunts)} new leads in Leeds"

    async def helpers(c):
        order.append("assistants")
        return ["Kite found 1 email for Vera (dug 2 websites)"]

    async def no_new(c):
        return ""
    monkeypatch.setattr(agents, "_hunt", hunt)
    monkeypatch.setattr(ha, "run_all", helpers)
    monkeypatch.setattr(agents, "new_companies_once", no_new)
    monkeypatch.setattr(agents, "second_search_ok", lambda s, b, now: True)
    said = await agents.scout(ctx)
    assert said == "1 new leads in Leeds; 2 new leads in Leeds; Kite found 1 email for Vera (dug 2 websites)"
    assert order[:2] == ["hunt", "assistants"]  # alongside him, not after him
    monkeypatch.setattr(agents, "second_search_ok", lambda s, b, now: False)
    hunts.clear()
    assert (await agents.scout(ctx)).startswith("1 new leads in Leeds; Kite")


def test_second_search_only_inside_the_places_limit(ctx, monkeypatch):
    import kinetic_find as kf
    from hq import agents, outbox
    b = ctx.brain
    monkeypatch.setattr(outbox, "uk_now", lambda: datetime(2026, 12, 7, 15, 0))  # a Monday afternoon
    s = SimpleNamespace(google_places_key="k", places_max_calls=100)
    three = datetime(2026, 12, 7, 15, 31)  # after the 15:30 run: 16:30 and 17:30 still to come
    monkeypatch.setitem(kf.places_used, "calls", 40)
    assert agents.second_search_ok(s, b, three)  # 60 left: 3 now and 6 kept back for later
    monkeypatch.setitem(kf.places_used, "calls", 92)
    assert not agents.second_search_ok(s, b, three)  # 8 left: 6 are for 16:30 and 17:30
    monkeypatch.setitem(kf.places_used, "calls", 91)
    assert agents.second_search_ok(s, b, three)
    monkeypatch.setattr(outbox, "uk_now", lambda: datetime(2026, 12, 7, 9, 0))  # new companies still to come today
    assert not agents.second_search_ok(s, b, three)
    b.set("scout.new_companies.2026-12-07", {"found": 3, "stored": 1})
    assert agents.second_search_ok(s, b, three)
    b.set("settings.hawk_two_searches", False)
    assert not agents.second_search_ok(s, b, three)
    b.set("settings.hawk_two_searches", True)
    assert agents.second_search_ok(SimpleNamespace(google_places_key="", places_max_calls=0), b, three)  # free map


def test_hawks_assistants_show_in_the_roster():
    from hq import agents, hawk_assistants as ha
    hawk = next(a for a in agents.roster() if a.key == "scout")
    assert "his 4 assistants Kite, Vale, Falcon and Owl" in hawk.job and hawk.times == agents.SCOUT_TIMES
    assert ha.ASSISTANTS == ("Kite", "Vale", "Falcon", "Owl") and all(n in hawk.job for n in ha.ASSISTANTS)
    assert len(agents.roster()) == 15  # (13 + Wren + Medic) helpers of Hawk's, not agents of their own


async def test_vale_digs_emails_beside_kite(ctx, monkeypatch):
    from hq import hawk_assistants as ha
    calls = []

    async def dig(c, n):
        calls.append(n)
        return {"looked": n, "found": 1, "names": ["A"]}
    monkeypatch.setattr(ha, "kite", dig)
    for name in ("falcon", "owl"):
        ctx.brain.set(f"settings.hawk_assistant.{name}", False)
    lines = await ha.run_all(ctx)
    assert calls == [ha.PER_RUN["kite"], ha.PER_RUN["vale"]]
    assert lines == ["Kite found 1 email for Vera (dug 8 websites): A", "Vale found 1 email for Vera (dug 8 websites): A"]
