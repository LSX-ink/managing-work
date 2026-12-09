"""Instant first drafts from a Google Business Profile + the short form (hq.drafts). No network: Places is faked."""
import asyncio
import json
from types import SimpleNamespace

from hq import agents, drafts
from hq.brain import Brain

DETAILS = {
    "id": "pl_1", "displayName": {"text": "Oak & Ember Barbers"}, "primaryTypeDisplayName": {"text": "Barber shop"},
    "formattedAddress": "12 Mill Lane, Leeds LS1 2AB, UK", "nationalPhoneNumber": "0113 496 0000",
    "regularOpeningHours": {"weekdayDescriptions": ["Monday: 9:00 AM – 5:30 PM", "Tuesday: Closed"]},
    "websiteUri": "https://oakember.example", "rating": 4.8, "userRatingCount": 132,
    "googleMapsUri": "https://maps.google.com/?cid=1", "location": {"latitude": 53.79, "longitude": -1.54},
    "reviews": [
        {"rating": 5, "authorAttribution": {"displayName": "Sam Patel"}, "originalText": {"text": "Best fade in Leeds, every time."}},
        {"rating": 2, "authorAttribution": {"displayName": "Grumpy Person"}, "text": {"text": "Too busy."}},
        {"rating": 4, "authorAttribution": {"displayName": "Ana Lopes"}, "text": {"text": "Friendly and quick."}},
        {"rating": 5, "authorAttribution": {"displayName": "Joe"}, "text": {"text": ""}},
    ],
    "photos": [{"name": f"places/pl_1/photos/p{i}", "widthPx": 1200, "heightPx": 800,
                "authorAttributions": [{"displayName": "Oak & Ember", "uri": "https://maps.google.com/u/1"}]}
               for i in range(10)],
}


class Resp:
    def __init__(self, data=None, content=b"", ctype="application/json", status=200):
        self._d, self.content, self.status_code, self.headers = data, content, status, {"content-type": ctype}

    def json(self):
        return self._d

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


class FakeHttp:
    def __init__(self, hits):
        self.hits, self.calls = hits, []

    async def post(self, url, json=None, headers=None, timeout=None):
        self.calls.append(("search", json["textQuery"], headers))
        return Resp({"places": self.hits})

    async def get(self, url, params=None, headers=None, timeout=None):
        if url.endswith("/media"):
            self.calls.append(("photo", url, headers))
            return Resp(content=b"\xff\xd8" + b"0" * 6000, ctype="image/jpeg")
        self.calls.append(("details", url, headers))
        return Resp(DETAILS)


def ctx_for(tmp_path, hits, key="test-key"):
    b = Brain(tmp_path / "brain.db")
    http = FakeHttp(hits)
    return agents.Ctx(SimpleNamespace(google_places_key=key), b, http), http


def test_profile_maps_google_fields_and_never_invents():
    p = drafts.profile_from_place(DETAILS)
    assert p["name"] == "Oak & Ember Barbers" and p["category"] == "Barber shop"
    assert p["phone"] == "0113 496 0000" and p["address"].startswith("12 Mill Lane")
    assert p["rating"] == 4.8 and p["review_count"] == 132 and p["map"].startswith("https://maps.google.com")
    assert [r["name"] for r in p["reviews"]] == ["Sam", "Ana"]  # 4+ stars with words, first names only, best first
    assert len(p["photos"]) == 8 and p["photos"][0]["credit"][0]["name"] == "Oak & Ember"
    empty = drafts.profile_from_place({"id": "x", "displayName": {"text": "Bare"}})
    assert empty["phone"] == "" and empty["hours"] == [] and empty["reviews"] == [] and empty["rating"] is None


def test_same_business_needs_a_real_name_match():
    assert drafts.same_business("Oak and Ember Barbers", "Oak & Ember Barbers")
    assert not drafts.same_business("Oak and Ember Barbers", "Leeds Kebab House")


def test_merge_form_wins_and_schema_only_has_known_facts():
    req = {"key": "free_form:7", "source": "free_form", "name": "Oak & Ember",
           "form": {"what": "Barbers, walk-ins and booking online", "phone": "07700 900123", "notes": "Logo attached"},
           "notes": ["pain point: no booking"]}
    brief = drafts.merge(req, drafts.profile_from_place(DETAILS), [{"file": "gbp-1.jpg", "credit": []}])
    assert brief["phone"] == "07700 900123"  # what the business told us beats Google
    assert brief["hours"][0].startswith("Monday") and brief["goal"] == "book"
    assert brief["notes"] == ["pain point: no booking", "Logo attached"]
    s = brief["schema"]
    assert s["@type"] == "LocalBusiness" and s["telephone"] == "07700 900123"
    assert s["openingHours"] == ["Mo 09:00-17:30"]  # Google's 12-hour line, closed days left out
    assert s["aggregateRating"] == {"@type": "AggregateRating", "ratingValue": 4.8, "reviewCount": 132}
    bare = drafts.merge({"key": "fiverr:x", "source": "fiverr", "name": "New Biz", "form": {}}, {}, [])
    assert bare["google_found"] is False and bare["reviews"] == [] and bare["phone"] == ""
    assert set(bare["missing"]) == {"phone", "hours", "address", "reviews", "photos"}
    assert "aggregateRating" not in bare["schema"] and "telephone" not in bare["schema"]


def test_yes_to_brief_to_builder_queue(tmp_path, monkeypatch):
    monkeypatch.setattr(drafts, "FOLDER", tmp_path / "drafts")
    ctx, http = ctx_for(tmp_path, [{"id": "pl_1", "displayName": {"text": "Oak & Ember Barbers"}}])
    b = ctx.brain
    b.set("preview.request.oakember", {"name": "Oak & Ember Barbers", "ig": "oakember", "notes": ["fades"]})
    agents.queue_build(b, "dm", "Someone Else", "99")
    assert "1 instant draft queued" in asyncio.run(drafts.run(ctx))
    brief = json.loads((tmp_path / "drafts" / "oak-ember-barbers" / "brief.json").read_text(encoding="utf-8"))
    assert brief["google_found"] and len(brief["photos"]) == 8 and brief["reviews"][0]["name"] == "Sam"
    assert all(c[2]["X-Goog-Api-Key"] == "test-key" for c in http.calls)  # the key only ever rides in a header
    assert "test-key" not in json.dumps(brief)
    first = agents.next_builds(b, 1)[0]
    assert first["source"] == "draft" and "brief.json" in first["note"]  # a yes jumps the queue
    assert asyncio.run(drafts.run(ctx)) == ""  # asked once only
    n = len(http.calls)
    asyncio.run(drafts.find_profile(ctx, "Oak & Ember Barbers", "", ""))
    assert len(http.calls) == n  # cached


def test_no_clear_match_drafts_from_the_form_only(tmp_path, monkeypatch):
    monkeypatch.setattr(drafts, "FOLDER", tmp_path / "drafts")
    ctx, http = ctx_for(tmp_path, [{"id": "zz", "displayName": {"text": "Totally Different Ltd"}}])
    drafts.from_free_form(ctx.brain, 5, {"business": "Kiln Cafe", "what": "coffee", "email": "a@b.c"})
    asyncio.run(drafts.run(ctx))
    brief = json.loads((tmp_path / "drafts" / "kiln-cafe" / "brief.json").read_text(encoding="utf-8"))
    assert brief["google_found"] is False and brief["photos"] == [] and brief["what_they_do"] == "coffee"
    assert [c[0] for c in http.calls] == ["search"]  # no details call for a business we didn't find


def test_daily_cap_and_no_key_mean_no_calls(tmp_path):
    ctx, http = ctx_for(tmp_path, [], key="")
    assert asyncio.run(drafts.find_profile(ctx, "A", "B")) == {} and http.calls == []
    ctx, http = ctx_for(tmp_path / "x", [])
    ctx.brain.set("settings.drafts_places_per_day", 1)
    assert asyncio.run(drafts.find_profile(ctx, "A", "B")) == {} and http.calls == []


def test_payments_and_finish_go_to_owner_approval(tmp_path):
    b = Brain(tmp_path / "brain.db")
    assert drafts.from_payment(b, "business_deposit", "Jo Smith", "jo@x.com", "pay1")
    assert not drafts.from_payment(b, "business_final", "Jo Smith", "jo@x.com", "pay2")
    assert not drafts.from_payment(b, "logo_full", "Jo Smith", "jo@x.com", "pay3")
    agents.queue_build(b, "draft", "Jo Smith", "payment:pay1")
    agents.build_done(b, "draft:payment:pay1", "https://preview.example/jo")
    q = b.get("drafts.preview")
    assert q[0]["link"] == "https://preview.example/jo" and q[0]["approved"] is False
    assert "approve" in b.get("drafts.alert") and b.get("drafts.req.payment:pay1")["state"] == "waiting for approval"
    assert drafts.approve(b, "payment:pay1") and b.get("drafts.preview")[0]["approved"]


def test_payment_notes_ask_for_a_draft(tmp_path):
    b = Brain(tmp_path / "brain.db")
    agents.payment_notes([{"id": "p9", "item": "starter_full", "email": "x@y.z", "name": "Kay", "amount": 39500}], b)
    assert b.get("drafts.req.payment:p9")["name"] == "Kay"
