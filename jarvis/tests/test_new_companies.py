"""Hawk's new UK companies lead source (hq/new_companies): Companies House's newly incorporated businesses in our trades."""
import asyncio
from datetime import date, datetime
from pathlib import Path

from hq.brain import Brain

FIXTURE = Path(__file__).parent / "fixtures" / "ch_advanced_search.html"


def test_parser_reads_the_saved_results_page():
    from hq import new_companies as nc
    rows = nc.parse_results(FIXTURE.read_text(encoding="utf-8"))
    assert [r["number"] for r in rows] == ["16102345", "16103456", "16104567", "SC812345", "16105678", "16106789"]
    first = rows[0]
    assert first == {"number": "16102345", "name": "BRIGHTWIRE ELECTRICAL LTD", "status": "active",
                     "incorporated": "2026-12-02", "sic": ["43210"],
                     "address": "14 Station Road, Solihull, West Midlands, B91 3RT"}
    assert rows[1]["name"] == "GLOSS & GLOW BEAUTY LIMITED" and rows[1]["sic"] == ["96020"]
    assert rows[2]["sic"] == ["43220", "64209"]
    assert rows[3]["incorporated"] == "2026-11-28" and rows[3]["sic"] == ["43910"]  # dd/mm/yyyy dates too
    assert rows[5]["status"] == "dissolved"


def test_parser_reads_other_markup_and_the_csv_download():
    from hq import new_companies as nc
    listed = ('<ul><li><h2><a href="/company/15999999">ACE CAR REPAIRS LTD</a></h2><p>15999999 - Incorporated on '
              '3 December 2026</p><p>5 Mill Road, Coventry, CV1 2AB</p><p>SIC 45200</p></li></ul>')
    assert nc.parse_results(listed) == [{"number": "15999999", "name": "ACE CAR REPAIRS LTD", "status": "",
                                         "incorporated": "2026-12-03", "sic": ["45200"],
                                         "address": "5 Mill Road, Coventry, CV1 2AB"}]
    csv_text = ("company_name,company_number,company_status,company_type,incorporation_date,"
                "registered_office_address,nature_of_business\n"
                'KLEEN TEAM LTD,16000001,active,ltd,2026-12-01,"1 High St, Derby, DE1 1AA",81210\n')
    got = nc.parse_csv(csv_text)
    assert got[0]["number"] == "16000001" and got[0]["sic"] == ["81210"] and got[0]["incorporated"] == "2026-12-01"
    assert nc.parse_results(csv_text) == got
    assert nc.parse_results("<html><body>No results</body></html>") == []


def test_sic_filter_keeps_our_trades_and_skips_shells():
    from hq import new_companies as nc, outbox
    rows = nc.parse_results(FIXTURE.read_text(encoding="utf-8"))
    since = "2026-11-21"
    kinds = {r["number"]: nc.ours(r, "builder", since) for r in rows}
    assert kinds == {"16102345": "electrician", "16103456": "hair and beauty salon",
                     "16104567": "",      # a holding company SIC (and the name says HOLDINGS)
                     "SC812345": "roofer", "16105678": "",  # dormant
                     "16106789": ""}      # not active
    assert nc.sic_kind("43220") == "plumber and heating engineer" and nc.sic_kind("47599") == "shop"
    assert nc.sic_kind("81300") == "landscaper" and nc.sic_kind("55209") == "holiday let"
    assert nc.sic_kind("62012") == "" and nc.sic_kind("41100") == ""  # software, property development: not ours
    for name in ("ACME VENTURES LTD", "BLUE GROUP LIMITED", "KEY PROPERTIES LTD", "SUMMIT CAPITAL LTD",
                 "OAK INVESTMENTS LTD"):
        assert nc.ours({"name": name, "status": "active", "sic": ["43210"]}) == ""
    assert nc.ours({"name": "OLD ONE LTD", "status": "active", "sic": ["43210"], "incorporated": "2026-10-01"},
                   since=since) == ""
    assert nc.ours({"name": "NO SIC SHOWN LTD", "status": "active", "sic": []}, "cleaning company") == "cleaning company"
    # each kind lands in the trade the emails and DMs take turns between
    assert {outbox.trade_group({"kind": nc.sic_kind(c)}) for c in ("43210", "43910", "81300")} == {"trades"}
    assert outbox.trade_group({"kind": nc.sic_kind("96020")}) == "hair"
    assert outbox.trade_group({"kind": nc.sic_kind("81210")}) == "cleaners"
    assert outbox.trade_group({"kind": nc.sic_kind("45200")}) == "garage"


def test_towns_names_and_matching():
    from hq import new_companies as nc
    assert nc.town_of("14 Station Road, Solihull, West Midlands, B91 3RT") == "Solihull"
    assert nc.town_of("Kemp House, 152-160 City Road, London, EC1V 2NX") == ""  # a formation agent's address
    assert nc.town_of("C/O Smith & Co Accountants, 1 King St, Leeds, LS1 2HH") == ""
    assert nc.nice_name("BRIGHTWIRE ELECTRICAL LTD") == "Brightwire Electrical Ltd"
    assert nc.nice_name("J&K CAR REPAIRS AND MOT LTD") == "J&K Car Repairs and Mot Ltd"
    assert nc.same_name("Brightwire Electrical", "BRIGHTWIRE ELECTRICAL LTD")
    assert nc.same_name("Brightwire Electrical", "BRIGHTWIRE ELECTRICAL SERVICES LTD")
    assert not nc.same_name("Bright", "BRIGHTWIRE ELECTRICAL LTD")  # too short to be sure
    assert not nc.same_name("Brightwater Plumbing", "BRIGHTWIRE ELECTRICAL LTD")
    assert nc.own_email(["jo@webdesignerco.com", "info@brightwire.co.uk"], "https://www.brightwire.co.uk") == \
        "info@brightwire.co.uk"
    assert nc.own_email(["brightwire.sparks@gmail.com"], "https://brightwire.wixsite.com/home") == \
        "brightwire.sparks@gmail.com"
    assert nc.own_email(["hello@smithaccountants.co.uk"], "https://brightwire.co.uk") == ""


def test_search_asks_for_active_companies_in_the_last_two_weeks():
    from hq import new_companies as nc
    p = nc.search_params(["43210", "43220"], date(2026, 12, 5))
    assert p["status"] == "active" and p["sicCodes"] == "43210,43220"
    assert p["incorporationFromDate"] == "21/11/2026" and p["incorporationToDate"] == "05/12/2026"
    assert (p["incorporationFromDay"], p["incorporationFromMonth"], p["incorporationFromYear"]) == (21, 11, 2026)


def _ctx(tmp_path):
    from config import Settings
    from hq import agents
    return agents.Ctx(Settings(), Brain(tmp_path / "brain.db"), None)


def test_dedupe_against_existing_prospects(tmp_path):
    import kinetic_store as st
    from hq import new_companies as nc
    ctx = _ctx(tmp_path)
    st.save(ctx.settings, st.PROSPECTS, [
        {"id": 1, "name": "Brightwire Electrical", "kind": "electrician", "town": "Solihull", "status": "new"},
        {"id": 2, "name": "Someone Else Ltd", "company_number": "SC812345", "status": "new"}])
    rows = st.rows_of(ctx.settings, st.PROSPECTS)
    assert nc.known(rows, {"number": "16102345", "name": "BRIGHTWIRE ELECTRICAL LTD"})["id"] == 1  # by name
    assert nc.known(rows, {"number": "SC812345", "name": "THISTLE ROOFING LTD"})["id"] == 2  # by company number
    assert nc.known(rows, {"number": "16103456", "name": "GLOSS & GLOW BEAUTY LIMITED"}) is None


def test_stored_prospects_are_pre_marked_limited_and_reach_vera_or_the_dm_list(tmp_path):
    import kinetic_store as st
    from hq import new_companies as nc, outbox
    ctx = _ctx(tmp_path)
    emailable = {"name": "Brightwire Electrical", "kind": "electrician", "town": "Solihull", "country": "GB",
                 "website": "https://brightwire.co.uk", "phone": "", "email": "info@brightwire.co.uk",
                 "address": "14 Station Road, Solihull B91 3RT", "facebook": "", "instagram": "", "osm": "",
                 "google": "g-1", "maps": "", "rating": None, "reviews": None, "source": nc.SOURCE,
                 "incorporated": "2026-12-02", "company_number": "16102345"}
    dm = {**emailable, "name": "Gloss and Glow", "kind": "hair and beauty salon", "website": "https://glossglow.co.uk",
          "email": "", "instagram": "glossandglow", "dm_only": True, "google": "g-2", "company_number": "16103456"}
    rows = nc.store(ctx.settings, ctx.brain, [emailable, dm])
    ids = {r["name"]: r["id"] for r in rows}
    assert ctx.brain.get(f"ch.{ids['Brightwire Electrical']}") == "16102345"
    assert ctx.brain.get(f"ch.{ids['Gloss and Glow']}") == "16103456"
    ltd = outbox.limited_companies(ctx.brain)
    assert ltd == set(ids.values())
    saved = st.rows_of(ctx.settings, st.PROSPECTS)
    assert all(r["country"] == "GB" and r["source"] == nc.SOURCE and r["status"] == "new" for r in saved)
    # no "Ltd" in the trading name: only the ch.<id> mark lets Vera email it (UK PECR)
    assert [p["name"] for p in outbox.candidates(ctx.settings, ltd)] == ["Brightwire Electrical"]
    assert outbox.candidates(ctx.settings, set()) == []
    assert [p["name"] for p in outbox.sole_traders(ctx.settings, ltd)] == ["Gloss and Glow"]


def test_new_company_first_email_wishes_them_well_and_passes_vera(tmp_path, monkeypatch):
    import kinetic_sales as sales
    from hq import outbox
    p = {"id": 5, "name": "Brightwire Electrical", "kind": "electrician", "town": "Solihull", "country": "GB",
         "website": "https://brightwire.co.uk", "source": "companies_house_new", "incorporated": "2026-12-02"}
    tail = "Thanks,\nAlfred, Kinetic Web Designs\n\nDon't want emails from us? Reply STOP."
    monkeypatch.setattr(sales, "outreach_draft", lambda s, a, ch: {
        "body": f"Subject: x\n\nHi.\n\nWebsites start from £395, half when we start and half once complete.\n\n{tail}"})
    link = "https://kineticwebdesigns.co.uk/m/brightwire-electrical/"
    subject, body = outbox.first_email(None, p, link)
    assert "I saw you've just started Brightwire Electrical, and wanted to wish you all the best with it." in body
    assert "Google reviews" not in body and "Congratulations" not in body  # spam-filter wording
    assert outbox.rule_check(subject, body, link, True, name=p["name"]) == []
    p["audit"] = {"grade": "weak", "score": 40, "problems": [{"problem": "Not made for phones", "why": "It's hard to use."}]}
    subject, body = outbox.free_offer_email(None, p)
    assert body.startswith("Hi Brightwire Electrical team,\n\nI saw you've just started Brightwire Electrical")
    assert outbox.rule_check(subject, body, "", True, free=True, name=p["name"]) == []
    assert outbox.busy_score(p) == outbox.NEW_COMPANY_SCORE  # no reviews yet, still a lead
    assert outbox.busy_score({**p, "source": ""}) == 0


def test_run_looks_up_contacts_and_logs_once_a_weekday_morning(tmp_path, monkeypatch):
    import kinetic_store as st
    from hq import agents, new_companies as nc, outbox
    ctx = _ctx(tmp_path)
    page = FIXTURE.read_text(encoding="utf-8")
    reads = []

    async def fake_fetch(http, codes, today, page_no=1):
        reads.append(codes)
        return nc.parse_results(page) if len(reads) == 1 else []

    async def fake_contact(ctx_, c, kind):
        if c["number"] == "16102345":
            return {"name": "Brightwire Electrical", "kind": kind, "town": "Solihull", "country": "GB",
                    "website": "https://brightwire.co.uk", "email": "info@brightwire.co.uk", "google": "g-1",
                    "source": nc.SOURCE, "incorporated": c["incorporated"], "company_number": c["number"]}
        return None  # nothing found: skipped
    monkeypatch.setattr(nc, "fetch", fake_fetch)
    monkeypatch.setattr(nc, "contact_of", fake_contact)
    monkeypatch.setattr(nc, "PAUSE", 0)
    monday = datetime(2026, 12, 7, 7, 30)
    monkeypatch.setattr(outbox, "uk_now", lambda: monday)
    said = asyncio.run(agents.new_companies_once(ctx))
    assert said == "found 3 new companies, 1 with contact details"  # electrician, beauty salon, roofer
    assert len(reads) == len(nc.CORE_CODES) + nc.ROTATE_PER_RUN
    assert all(len(codes) == 1 for codes in reads)  # the search takes one SIC code at a time
    assert any(e["text"] == said for e in ctx.brain.events())
    rows = st.rows_of(ctx.settings, st.PROSPECTS)
    assert [r["name"] for r in rows] == ["Brightwire Electrical"]
    assert ctx.brain.get(f"ch.{rows[0]['id']}") == "16102345"
    assert asyncio.run(agents.new_companies_once(ctx)) == ""  # once a day
    assert set(ctx.brain.get("new_companies.seen")) == {"16102345", "16103456", "SC812345"}
    monkeypatch.setattr(outbox, "uk_now", lambda: datetime(2026, 12, 12, 7, 30))  # Saturday
    assert asyncio.run(agents.new_companies_once(ctx)) == ""


def test_contact_finding_email_instagram_or_skip(tmp_path, monkeypatch):
    import kinetic_find as kf
    from hq import new_companies as nc, outbox
    import dataclasses
    ctx = _ctx(tmp_path)
    ctx.settings = dataclasses.replace(ctx.settings, google_places_key="test-key", places_max_calls=100)
    monkeypatch.setattr(kf, "places_used", {"calls": 0})
    listings = {
        "Brightwire Electrical Solihull": [
            {"id": "acc", "displayName": {"text": "Smith & Co Accountants"}, "formattedAddress": "1 King St, Solihull B91 1AA, UK"},
            {"id": "g-1", "displayName": {"text": "Brightwire Electrical"}, "websiteUri": "https://brightwire.co.uk",
             "formattedAddress": "14 Station Rd, Solihull B91 3RT, UK", "types": ["electrician"]}],
        "Gloss & Glow Beauty UK": [
            {"id": "g-2", "displayName": {"text": "Gloss & Glow Beauty"},
             "websiteUri": "https://www.instagram.com/glossandglowbeauty/", "formattedAddress": "5 High St, Walsall WS1 1AA, UK"}],
    }

    class Resp:
        def __init__(self, places):
            self.status_code, self._places = 200, places

        def json(self):
            return {"places": self._places}

    class Http:
        async def post(self, url, json=None, headers=None, timeout=None):
            assert headers["X-Goog-Api-Key"] == "test-key"
            return Resp(listings.get(json["textQuery"], []))
    ctx.http = Http()

    async def fake_audit(http, url):
        return {"grade": "weak", "url": url, "emails": ["jo@webdesignerco.com", "info@brightwire.co.uk"], "problems": []}
    monkeypatch.setattr(kf, "audit_url", fake_audit)
    c1 = {"number": "16102345", "name": "BRIGHTWIRE ELECTRICAL LTD", "incorporated": "2026-12-02", "sic": ["43210"],
          "address": "14 Station Road, Solihull, West Midlands, B91 3RT"}
    p = asyncio.run(nc.contact_of(ctx, c1, "electrician"))
    assert p["google"] == "g-1" and p["email"] == "info@brightwire.co.uk" and not p.get("dm_only")
    assert (p["country"], p["town"], p["source"], p["company_number"]) == ("GB", "Solihull", nc.SOURCE, "16102345")
    # registered at a formation agent: searched by name across the UK, never at the agent's address
    c2 = {"number": "16103456", "name": "GLOSS & GLOW BEAUTY LIMITED", "incorporated": "2026-12-01", "sic": ["96020"],
          "address": "Kemp House, 152-160 City Road, London, EC1V 2NX"}
    p = asyncio.run(nc.contact_of(ctx, c2, "hair and beauty salon"))
    assert p["instagram"] == "glossandglowbeauty" and p["dm_only"] and p["website"] == "" and p["town"] == "Walsall"
    assert "Kemp House" not in str(p)
    c3 = {**c1, "number": "16000009", "name": "NOWHERE TO BE FOUND LTD"}
    assert asyncio.run(nc.contact_of(ctx, c3, "builder")) is None  # nothing found: skipped
    ctx.settings = dataclasses.replace(ctx.settings, google_places_key="")
    assert asyncio.run(nc.contact_of(ctx, c1, "electrician")) is nc.NO_LOOKUP  # tried again another day
    assert outbox.sole_traders  # the DM path is the existing one


def test_live_markup_unquoted_links_and_hidden_text():
    """5 Dec 2026, the live page: unquoted hrefs and a hidden "(link opens a new window)" in every name."""
    from hq import new_companies as nc
    page = ('<table><tr><td><a class="govuk-link" href=/company/17594513 target="_blank">PRECISE ELECTRICAL '
            'SOLUTIONS LIMITED<span class="govuk-visually-hidden">(link opens a new window)</span></a></td>'
            '<td>Active</td><td>1 December 2026</td><td>12 High Street, Dudley, DY1 1AA</td><td>43210</td></tr></table>')
    got = nc.parse_results(page)
    assert [c["number"] for c in got] == ["17594513"]
    assert got[0]["name"] == "PRECISE ELECTRICAL SOLUTIONS LIMITED"
    assert got[0]["sic"] == ["43210"]
    assert nc.search_params(["43210"], __import__("datetime").date(2026, 12, 5))["sicCodes"] == "43210"


def test_live_row_markup_with_list_lines():
    """5 Dec 2026, the live results: a heading link, then a list of lines. The first </li> isn't the company's end."""
    from hq import new_companies as nc
    page = ('<li class="type-company"><h2><a class="govuk-link" href=/company/17594513 target="_blank">PRECISE '
            'ELECTRICAL SOLUTIONS LIMITED<span class="govuk-visually-hidden">(link opens a new window)</span></a></h2>'
            '<ul><li>Private limited company</li><li>17594513 - Incorporated on 22 November 2026</li>'
            '<li>121 Brownswall Road, Dudley, England DY3 3NS</li><li>SIC codes - 43210</li></ul></li>')
    c = nc.parse_results(page)[0]
    assert c["incorporated"] == "2026-11-22" and c["sic"] == ["43210"]
    assert nc.town_of(c["address"]) == "Dudley"
    assert nc.town_of("66 Paul Street, London, England EC2A 4NE") == ""  # a formation agent's address


def test_same_name_needs_only_generic_extra_words():
    from hq import new_companies as nc
    assert nc.same_name("Precise Electrical", "Precise Electrical Solutions Ltd")
    assert not nc.same_name("Cleaning Solutions UK", "Cleaning Solutions North West Ltd")


def test_companies_with_nothing_found_are_looked_up_again_at_3_and_6_weeks(tmp_path, monkeypatch):
    import kinetic_store as st
    from datetime import date
    from hq import new_companies as nc
    ctx = _ctx(tmp_path)
    page = FIXTURE.read_text(encoding="utf-8")
    listed = {"now": True}
    on_google = set()
    looked = []

    async def fake_fetch(http, codes, today, page_no=1):
        return nc.parse_results(page) if listed["now"] else []

    async def fake_contact(ctx_, c, kind):
        looked.append(c["number"])
        if c["number"] in on_google:
            return {"name": "Brightwire Electrical", "kind": kind, "town": "Solihull", "country": "GB",
                    "email": "info@brightwire.co.uk", "google": "g-1", "source": nc.SOURCE,
                    "company_number": c["number"]}
        return None
    monkeypatch.setattr(nc, "fetch", fake_fetch)
    monkeypatch.setattr(nc, "contact_of", fake_contact)
    monkeypatch.setattr(nc, "PAUSE", 0)
    day0 = date(2026, 12, 7)
    assert asyncio.run(nc.run(ctx, day0)) == (3, 0)
    waiting = ctx.brain.get("new_companies.recheck")
    assert {r["number"] for r in waiting} == {"16102345", "16103456", "SC812345"}
    assert all(r["due"] == "2026-12-28" and r["tries"] == 0 and r["kind"] for r in waiting)

    listed["now"] = False
    looked.clear()
    assert asyncio.run(nc.run(ctx, date(2026, 12, 27))) == (0, 0)  # not due yet
    assert looked == []

    on_google.add("16102345")  # three weeks on, one has a Google listing
    assert asyncio.run(nc.run(ctx, date(2026, 12, 28))) == (0, 1)
    assert sorted(looked) == ["16102345", "16103456", "SC812345"]
    assert [r["name"] for r in st.rows_of(ctx.settings, st.PROSPECTS)] == ["Brightwire Electrical"]
    waiting = ctx.brain.get("new_companies.recheck")
    assert {r["number"] for r in waiting} == {"16103456", "SC812345"}
    assert all(r["due"] == "2027-01-18" and r["tries"] == 1 for r in waiting)

    looked.clear()
    assert asyncio.run(nc.run(ctx, date(2027, 1, 18))) == (0, 0)  # six weeks: last look, then dropped
    assert sorted(looked) == ["16103456", "SC812345"]
    assert ctx.brain.get("new_companies.recheck") == []


def test_rechecks_take_at_most_half_the_day_when_new_companies_are_waiting(tmp_path, monkeypatch):
    from datetime import date
    from hq import new_companies as nc
    ctx = _ctx(tmp_path)
    ctx.brain.set("settings.new_companies_per_day", 4)
    ctx.brain.set("new_companies.recheck", [
        {"number": f"1600000{i}", "name": f"OLD FIRM {i} LTD", "address": "", "kind": "builder", "tries": 0,
         "due": "2026-12-01"} for i in range(5)])
    page = FIXTURE.read_text(encoding="utf-8")
    looked = []

    async def fake_fetch(http, codes, today, page_no=1):
        return nc.parse_results(page)

    async def fake_contact(ctx_, c, kind):
        looked.append(c["number"])
        return None
    monkeypatch.setattr(nc, "fetch", fake_fetch)
    monkeypatch.setattr(nc, "contact_of", fake_contact)
    monkeypatch.setattr(nc, "PAUSE", 0)
    asyncio.run(nc.run(ctx, date(2026, 12, 7)))
    assert len(looked) == 4
    assert sum(n.startswith("1600000") for n in looked) == 2  # half re-checks, half new companies
    waiting = ctx.brain.get("new_companies.recheck")
    assert sum(r["tries"] == 0 and r["number"].startswith("1600000") for r in waiting) == 3  # still due, kept
