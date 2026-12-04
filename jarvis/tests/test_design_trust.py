import asyncio
import re

import pytest

import design_trust as dt
import tools
from config import Settings
from design_contrast import AA, ratio

BADGES = [{"title": "Gas Safe registered", "detail": "Reg. no. 123456",
           "link": "https://www.gassaferegister.co.uk/"}, "Fully insured", "5★ on Google", "Same day call-outs"]


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def ask(args, settings):
    return asyncio.run(dt.run_tool("make_trust_strip", {"name": "Sipho Plumbing", "colour": "#0f766e",
                                                        "badges": BADGES, **args}, settings))


def read(tmp_path, file="trust.html"):
    return (tmp_path / "Kinetic Web Designs" / "Sipho Plumbing" / "web" / file).read_text(encoding="utf-8")


def icons(code):
    return re.findall(r'<li><span class="tr-icon">(<svg.*?</svg>)', code)


def test_full_strip(s, tmp_path):
    out = ask({"title": "Why choose us", "logos": [{"src": "/img/gas-safe.svg", "alt": "Gas Safe Register"}]}, s)
    assert "with 4 badges" in out and "UK advertising rules" in out and "Link scheme badges" not in out
    code = read(tmp_path)
    assert '<h2 class="tr-title" id="tr-title">Why choose us</h2>' in code and 'aria-labelledby="tr-title"' in code
    assert ('<a href="https://www.gassaferegister.co.uk/" target="_blank" rel="noopener"><span class="tr-words">'
            '<strong>Gas Safe registered</strong><span class="tr-detail">Reg. no. 123456</span></span></a>') in code
    assert "<strong>Fully insured</strong></span></li>" in code
    assert '<img src="/img/gas-safe.svg" alt="Gas Safe Register" height="48"' in code
    assert "repeat(4, minmax(0, 1fr))" in code and "repeat(2, minmax(0, 1fr))" in code and "<script" not in code
    ic = icons(code)
    assert len(ic) == 4 and ic[0] == dt.svg("shield") and ic[1] == dt.svg("shield") and ic[2] == dt.svg("star")
    assert ic[3] == dt.svg("clock")
    assert read(tmp_path, "trust-preview.html").startswith("<!doctype html>")


def test_unlinked_scheme_tip_and_icon_override(s, tmp_path):
    out = ask({"badges": [{"title": "Checkatrade approved"}, {"title": "Free quotes", "icon": "heart"}],
               "style": "band"}, s)
    assert "Link scheme badges" in out
    code = read(tmp_path)
    assert 'aria-label="Why you can trust us"' in code and "tr-logos" not in code.split("</style>")[1]
    assert icons(code)[1] == dt.svg("heart") and 'class="trust band"' in code


@pytest.mark.parametrize("bad,msg", [
    ({"name": ""}, "business name"),
    ({"badges": ["One"]}, "2 to 6"),
    ({"badges": ["x"] * 7}, "2 to 6"),
    ({"badges": [{"title": ""}, "B"]}, "needs a title"),
    ({"badges": ["x" * 33, "B"]}, "32 letters"),
    ({"badges": [{"title": "A", "detail": "x" * 41}, "B"]}, "40 letters"),
    ({"badges": [{"title": "A", "link": "javascript:x"}, "B"]}, "isn't one I can use"),
    ({"badges": [{"title": "A", "icon": "rocket"}, "B"]}, "Icon can be"),
    ({"style": "neon"}, "Style can be"),
    ({"logos": [{"src": "/a.svg"}]}, "alt text"),
    ({"logos": ["nope"]}, "https://"),
    ({"logos": [{"src": "/a.svg", "alt": "A"}] * 7}, "up to 6"),
])
def test_rejects(s, tmp_path, bad, msg):
    assert msg in ask(bad, s) and not (tmp_path / "Kinetic Web Designs" / "Sipho Plumbing").exists()


def test_escapes(s, tmp_path):
    ask({"badges": ["<b>Safe</b>", {"title": "A & B", "detail": '"x"'}]}, s)
    code = read(tmp_path)
    assert "<b>" not in code and "&lt;b&gt;Safe&lt;/b&gt;" in code and "A &amp; B" in code and "&quot;x&quot;" in code


@pytest.mark.parametrize("brand", ["#fde047", "#0f766e", "#111111", "#ffffff"])
@pytest.mark.parametrize("style", ["plain", "tint", "band"])
def test_contrast(brand, style):
    c = dt.colours(brand, style)
    assert ratio(c["text"], c["bg"]) >= AA and ratio(c["soft"], c["bg"]) >= AA and ratio(c["icon"], c["bg"]) >= AA


def test_registered():
    assert dt in tools.ABILITIES and [t["name"] for t in dt.tool_definitions()] == ["make_trust_strip"]
