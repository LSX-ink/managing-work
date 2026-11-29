import asyncio

import pytest

import design_cta as dc
import tools
from config import Settings
from design_contrast import AA, ratio


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def ask(args, settings):
    return asyncio.run(dc.run_tool("make_cta_band", {"name": "Lebo's Bakery", "colour": "#c2410c",
                                                     "headline": "Ready to order your cake?", **args}, settings))


def read(tmp_path, file="cta.html"):
    return (tmp_path / "Kinetic Web Designs" / "Lebo's Bakery" / "web" / file).read_text(encoding="utf-8")


def test_full_band(s, tmp_path):
    out = ask({"line": "Order in 2 minutes.", "button": "Order now", "link": "/order", "country": "GB",
               "phone": "0121 496 0000", "urgency": "Only 3 dates left"}, s)
    assert "solid call-to-action band" in out and "false urgency" in out and "Add a line" not in out
    code = read(tmp_path)
    assert 'class="cta-band solid"' in code and '<h2 id="cta-title">Ready to order your cake?</h2>' in code
    assert '<a class="cta-btn" href="/order">Order now</a>' in code
    assert '<a class="cta-alt" href="tel:+441214960000">Or call 0121 496 0000</a>' in code
    assert '<p class="cta-urgent">Only 3 dates left</p>' in code and "<script" not in code
    assert read(tmp_path, "cta-preview.html").startswith("<!doctype html>")


def test_defaults_whatsapp_and_styles(s, tmp_path):
    out = ask({"style": "card", "whatsapp": "+44 7700 900123"}, s)
    assert "card call-to-action" in out and "Add a line" in out
    code = read(tmp_path)
    assert 'href="#contact">Book now</a>' in code and 'href="https://wa.me/447700900123"' in code
    assert "border-radius: 1.75rem; box-shadow" in code and "cta-urgent\">" not in code
    ask({"style": "soft"}, s)
    code = read(tmp_path)
    assert 'class="cta-band soft"' in code and "cta-alt\"" not in code.split("</style>")[1]


@pytest.mark.parametrize("bad, msg", [
    ({"headline": ""}, "short headline"),
    ({"headline": "x" * 80}, "under 70"),
    ({"line": "x" * 200}, "under 160"),
    ({"button": "x" * 40}, "under 30"),
    ({"link": "javascript:x"}, "isn't one I can use"),
    ({"style": "neon"}, "Style can be"),
    ({"country": "XX"}, "Country can be"),
    ({"whatsapp": "07700 900123"}, "country code"),
])
def test_rejects(s, bad, msg):
    out = ask(bad, s)
    assert msg in out and "Made a" not in out


def test_escapes(s, tmp_path):
    ask({"headline": "<b>Hi</b>", "line": "<i>x</i>"}, s)
    code = read(tmp_path)
    assert "&lt;b&gt;Hi&lt;/b&gt;" in code and "<i>x" not in code


@pytest.mark.parametrize("brand", ["#fde047", "#c2410c", "#0b0b0f", "#ffffff", "#22c55e", "#1d4ed8"])
@pytest.mark.parametrize("style", dc.STYLES)
def test_colours(brand, style):
    c = dc.colours(brand, style)
    assert ratio(c["text"], c["bg"]) >= AA and ratio(c["soft"], c["bg"]) >= AA
    assert ratio(c["btn_text"], c["btn"]) >= AA and ratio(c["line"], c["bg"]) >= AA


def test_registered():
    assert dc in tools.ABILITIES and [t["name"] for t in dc.tool_definitions()] == ["make_cta_band"]
