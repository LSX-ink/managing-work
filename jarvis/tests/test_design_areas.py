import asyncio
import json
import re

import pytest

import design_areas as da
import tools
from config import Settings
from design_contrast import AA, ratio

AREAS = ["Moseley", "Kings Heath", "B13", "Hall Green"]


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def ask(args, settings):
    return asyncio.run(da.run_tool("make_areas_section", {"name": "Sipho Plumbing", "colour": "#0f766e",
                                                          "areas": AREAS, **args}, settings))


def read(tmp_path, file="areas.html"):
    return (tmp_path / "Kinetic Web Designs" / "Sipho Plumbing" / "web" / file).read_text(encoding="utf-8")


def data(code):
    return json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', code, re.S).group(1))


def test_full_section(s, tmp_path):
    out = ask({"base": "Moseley", "radius": "15", "centre": "Birmingham", "note": "Further out? Ask us.",
               "button": "Get a quote", "link": "/quote"}, s)
    assert "with 4 places" in out and "tells Google" in out and "home town" not in out
    code = read(tmp_path)
    assert '<h2 id="ar-title">Areas we cover</h2>' in code
    assert "Based in <a href=\"https://www.openstreetmap.org/search?query=Moseley\"" in code
    assert ", covering 15 miles around Birmingham.</p>" in code
    assert code.count("<li>") == 4 and "<li>Kings Heath</li>" in code
    assert '<p class="ar-note">Further out? Ask us.</p>' in code and '<a href="/quote">Get a quote</a>' in code
    j = data(code)
    assert j["@type"] == "LocalBusiness" and j["name"] == "Sipho Plumbing"
    assert [p["name"] for p in j["areaServed"]] == AREAS and j["address"]["addressLocality"] == "Moseley"
    assert read(tmp_path, "areas-preview.html").startswith("<!doctype html>")


def test_minimal_and_string_list(s, tmp_path):
    out = ask({"areas": "Moseley, moseley, , B13", "radius": "20", "unit": "km", "map": False}, s)
    assert "with 2 places" in out and "home town" in out
    code = read(tmp_path)
    assert "<p class=\"ar-lead\">Covering 20 km.</p>" in code and "openstreetmap" not in code
    assert "ar-cta" not in code.split("</style>")[1] and "address" not in data(code)


@pytest.mark.parametrize("bad,msg", [
    ({"name": ""}, "business name"),
    ({"areas": ["Moseley"]}, "2 to 40"),
    ({"areas": [f"Town {i}" for i in range(41)]}, "2 to 40"),
    ({"areas": {"a": 1}}, "as a list"),
    ({"areas": ["x" * 41, "B13"]}, "40 letters"),
    ({"radius": "lots"}, "as a number"),
    ({"unit": "leagues"}, "miles or km"),
    ({"button": "Go", "link": "javascript:alert(1)"}, "isn't one I can use"),
])
def test_rejects(s, tmp_path, bad, msg):
    assert msg in ask(bad, s) and not (tmp_path / "Kinetic Web Designs" / "Sipho Plumbing").exists()


def test_escapes(s, tmp_path):
    ask({"areas": ["<b>Hall</b>", 'Kings "Heath"', "</script><x>"], "base": "A & B"}, s)
    code = read(tmp_path)
    assert "<b>" not in code and "&lt;b&gt;Hall&lt;/b&gt;" in code and "Based in" in code
    body = code.split("</style>")[1]
    assert body.count("</script>") == 1 and "<x>" not in body
    assert "</script><x>" in [p["name"] for p in data(code)["areaServed"]]


def test_many_places_tip(s):
    assert "a lot to scan" in ask({"areas": [f"Town {i}" for i in range(25)]}, s)


@pytest.mark.parametrize("brand", ["#fde047", "#0f766e", "#111111", "#ffffff"])
def test_contrast(s, tmp_path, brand):
    ask({"colour": brand}, s)
    v = dict(re.findall(r"--ar-([a-z]+):(#[0-9a-f]{6})", read(tmp_path)))
    assert ratio(v["text"], v["tint"]) >= AA and ratio(v["accent"], "#ffffff") >= AA
    assert ratio(v["on"], v["btn"]) >= AA


def test_registered():
    assert da in tools.ABILITIES and [t["name"] for t in da.tool_definitions()] == ["make_areas_section"]
