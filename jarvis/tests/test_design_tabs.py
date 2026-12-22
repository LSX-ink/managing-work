import asyncio

import pytest

import design_tabs as dt
import tools
from config import Settings

TABS = [
    {"title": "Homes", "heading": "Rewires and repairs", "text": "Safe, tidy work in your home.",
     "points": ["Free quotes", "NICEIC approved"], "image": "/img/home.jpg", "alt": "Electrician at a fuse box",
     "link": "/book", "button": "Book a visit"},
    {"title": "Businesses", "text": "Shops, offices and units.", "points": ["Out-of-hours work"]},
    {"title": "Emergencies", "points": ["24/7 call-outs", "Within 2 hours"]},
]


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def make(args, settings):
    return dt.run(settings, {"name": "Volt Bros", "colour": "#1d4ed8", "tabs": TABS, **args})


def read(tmp_path, file="tabs.html"):
    return (tmp_path / "Kinetic Web Designs" / "Volt Bros" / "web" / file).read_text(encoding="utf-8")


def test_full_section(s, tmp_path):
    out = make({"title": "How we help", "intro": "Pick what fits you."}, s)
    assert "(Homes, Businesses, Emergencies)" in out and "#tabs-how-we-help-businesses opens 'Businesses'" in out
    assert "Add a real photo" not in out and "button" not in out
    code = read(tmp_path)
    assert code.count('role="tab" ') == 3 and code.count('role="tabpanel"') == 3
    assert ('<button type="button" role="tab" id="tabs-how-we-help-homes-tab" aria-controls="tabs-how-we-help-homes" '
            'aria-selected="true">Homes</button>') in code
    assert 'aria-controls="tabs-how-we-help-businesses" aria-selected="false" tabindex="-1">Businesses' in code
    assert 'role="tablist" aria-label="How we help"' in code and "Pick what fits you." in code
    assert '<img src="/img/home.jpg" alt="Electrician at a fuse box" loading="lazy"' in code
    assert '<a class="tb-btn" href="/book">Book a visit</a>' in code
    assert code.count("<li><svg") == 5 and "<h3>Businesses</h3>" in code
    assert " hidden" not in code.split("<script>")[0].split("</style>")[1]
    assert "ArrowRight" in code and "location.hash" in code and "prefers-reduced-motion" in code
    prev = read(tmp_path, "tabs-preview.html")
    assert prev.startswith("<!doctype html>") and "<title>Volt Bros | How we help</title>" in prev


def test_tips_and_default_title(s, tmp_path):
    tabs = [{"title": "Cuts", "text": "Any style."}, {"title": "Colour", "text": "Balayage and more."}]
    out = make({"tabs": tabs}, s)
    assert "Add a real photo" in out and "Give each tab a button" in out
    code = read(tmp_path)
    assert '<h2 id="tabs-what-we-do-title">What we do</h2>' in code and "tb-intro" not in code.split("</style>")[1]


def test_escaping(s, tmp_path):
    tabs = [{"title": "<i>A</i>", "text": "Tom & Jerry's"}, {"title": "B", "points": ["\"x\" < y"]}]
    make({"tabs": tabs}, s)
    code = read(tmp_path)
    assert "&lt;i&gt;A&lt;/i&gt;" in code and "Tom &amp; Jerry&#x27;s" in code and "&quot;x&quot; &lt; y" in code
    assert "<i>A" not in code


def test_pale_brand_fixed(s, tmp_path):
    make({"colour": "#fde047"}, s)
    assert "--tb-accent:#fde047" not in read(tmp_path)


@pytest.mark.parametrize("args,msg", [
    ({"name": ""}, "business name"),
    ({"tabs": TABS[:1]}, "2 to 6 tabs"),
    ({"tabs": TABS * 3}, "2 to 6 tabs"),
    ({"tabs": "Homes"}, "2 to 6 tabs"),
    ({"tabs": [TABS[0], "x"]}, "Tab 2"),
    ({"tabs": [TABS[0], {"text": "x"}]}, "short title"),
    ({"tabs": [TABS[0], {"title": "B"}]}, "some words"),
    ({"tabs": [TABS[0], {"title": "B", "points": list("abcdefg")}]}, "6 points"),
    ({"tabs": [TABS[0], {"title": "B", "text": "x", "image": "javascript:x"}]}, "photo"),
    ({"tabs": [TABS[0], {"title": "B", "text": "x", "image": "/a.jpg"}]}, "alt"),
    ({"tabs": [TABS[0], {"title": "B", "text": "x", "link": "javascript:x"}]}, "button link"),
    ({"tabs": [TABS[0], {"title": "homes!", "text": "x"}]}, "both called"),
    ({"colour": "nope"}, "colour"),
])
def test_errors(s, args, msg):
    with pytest.raises(ValueError) as e:
        make(args, s)
    assert msg in str(e.value)


def test_run_tool_returns_message(s):
    out = asyncio.run(dt.run_tool("make_tabs_section", {"name": "X", "colour": "#000", "tabs": []}, s))
    assert "2 to 6 tabs" in out


def test_registered():
    assert dt in tools.ABILITIES and [t["name"] for t in dt.tool_definitions()] == ["make_tabs_section"]
