import asyncio

import httpx

import claudetools as ct
import comms_skills
import research
import tools
from config import Settings

ARTICLE = """<html><head><title>Boiler prices UK 2026</title>
<meta name="date" content="2026-11-02"><meta name="author" content="Sam Price"></head><body>
<nav>Home | About | Contact</nav><div class="cookie-banner">We use cookies. Accept all cookies</div>
<article><h1>Boiler prices UK 2026</h1>
<p>A new combi boiler in the UK costs between £1,800 and £3,000 fitted, depending on the size of the home.</p>
<p>Installers in London usually charge more than those in the north of England for the same boiler model.</p>
<p>Most fitters offer a warranty of between five and ten years when the boiler is registered with the maker.</p>
</article><footer>All rights reserved</footer></body></html>"""


def fake_search(results_by_query):
    async def search(http, query, limit=5):
        return results_by_query.get(query, [])
    return search


def transport(pages):
    def handler(request):
        body = pages.get(str(request.url))
        if body is None:
            return httpx.Response(404)
        return httpx.Response(200, text=body, headers={"content-type": "text/html"})
    return httpx.MockTransport(handler)


def run(coro):
    return asyncio.run(coro)


def test_queries_add_angles_and_a_latest_search_for_news():
    assert research.queries("boiler prices 2026", ["combi boiler cost UK"]) == [
        "boiler prices 2026", "combi boiler cost UK", "boiler prices 2026 latest"]
    assert research.queries("what is a combi boiler") == ["what is a combi boiler"]
    assert len(research.queries("x", ["a", "b", "c", "d", "e"])) == 4


def test_pick_takes_one_page_per_site_and_skips_social_video():
    found = [[{"url": "https://www.youtube.com/watch?v=1"}, {"url": "https://a.co.uk/1"}, {"url": "https://a.co.uk/2"}],
             [{"url": "https://b.com/x"}, {"url": "https://instagram.com/p"}, {"url": "https://c.org/y"}]]
    assert [r["url"] for r in research.pick(found, 5)] == ["https://b.com/x", "https://a.co.uk/1", "https://c.org/y"]


def test_extract_drops_menus_and_cookie_banners_and_finds_the_date():
    got = research.extract(ARTICLE, "https://example.co.uk/boilers")
    assert got and "£1,800" in got["text"]
    assert "cookies" not in got["text"].lower() and "Home | About" not in got["text"]
    assert got["date"].startswith("2026-11")


def test_deep_research_reads_pages_and_numbers_the_sources(monkeypatch):
    monkeypatch.setattr(research.claudetools, "search", fake_search({
        "boiler prices uk": [{"title": "Boilers", "url": "https://example.co.uk/boilers", "snippet": "prices"},
                             {"title": "Broken", "url": "https://broken.example/none", "snippet": "a snippet"}]}))

    async def go():
        async with httpx.AsyncClient(transport=transport({"https://example.co.uk/boilers": ARTICLE})) as http:
            monkeypatch.setattr(research.web.memory, "check_public", _public)
            return await research.deep_research(http, {"question": "boiler prices uk"})
    out = run(go())
    assert "[1]" in out and "https://example.co.uk/boilers" in out and "£1,800" in out
    assert "[2]" in out and "a snippet" in out  # a page that can't be read still shows its search snippet
    assert "read 1 of 2 pages" in out and "cite each fact" in out


async def _public(url):
    return None


def test_deep_research_says_so_when_nothing_is_found(monkeypatch):
    monkeypatch.setattr(research.claudetools, "search", fake_search({}))
    out = run(research.deep_research(None, {"question": "nothing at all here"}))
    assert "found nothing" in out


def test_best_part_keeps_the_paragraphs_about_the_question():
    text = "\n".join(["Unrelated words about gardens."] * 40 + ["Boiler prices start at £1,800 fitted."])
    part = research.best_part(text, "boiler prices", size=200)
    assert "£1,800" in part and len(part) <= 200


def test_research_is_an_ability_and_on_the_free_route():
    assert research in tools.ABILITIES
    names = {t["name"] for t in tools.client_tool_definitions(Settings())}
    assert "deep_research" in names and "deep_research" in ct.FREE_ROUTE_TOOLS


def test_message_check_flags_free_in_business_messages_and_spam_words():
    shown = comms_skills.check({"text": "Hi Tom, act now for a free website from Kinetic. Can we talk?",
                                "business": True})
    said = str(shown)
    assert '"free"' in said and "act now" in said


def test_reading_ease_scores_plain_writing_higher():
    easy = comms_skills.reading_ease("We made you a new page. Take a look. Do you like it?")
    hard = comms_skills.reading_ease("Notwithstanding considerable organisational complexity, comprehensive "
                                     "implementation necessitates multidisciplinary collaboration.")
    assert easy > hard
