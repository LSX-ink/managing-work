import asyncio
import html
import re

import pytest

import design_map as dm
import tools
from config import Settings

ADDR = "21 High Street, Moseley, Birmingham, B13 8AA"


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def ask(args, settings):
    base = {"name": "Sipho Kitchens", "colour": "#0f766e", "address": ADDR, "lat": 52.4457, "lon": -1.8875}
    return asyncio.run(dm.run_tool("make_map_section", {**base, **args}, settings))


def read(tmp_path, file="map.html"):
    return (tmp_path / "Kinetic Web Designs" / "Sipho Kitchens" / "web" / file).read_text(encoding="utf-8")


def test_spot_and_embed():
    assert dm.spot(None, None) is None and dm.spot("52.1", "-1.5") == (52.1, -1.5)
    for bad in (("x", "1"), (95, 1), (10, 200), (0, 0), (52, None)):
        with pytest.raises(ValueError):
            dm.spot(*bad)
    url = dm.embed(52.4457, -1.8875, 16)
    assert url.startswith("https://www.openstreetmap.org/export/embed.html?bbox=")
    assert url.endswith("&layer=mapnik&marker=52.4457,-1.8875")
    box = [float(v) for v in re.search(r"bbox=([^&]+)", url).group(1).split(",")]
    assert box[0] < -1.8875 < box[2] and box[1] < 52.4457 < box[3]
    wide = [float(v) for v in re.search(r"bbox=([^&]+)", dm.embed(52.4457, -1.8875, 12)).group(1).split(",")]
    assert wide[2] - wide[0] > box[2] - box[0]


def test_with_map(s, tmp_path):
    out = ask({"notes": ["Free parking behind the shop", "Ring the side door"]}, s)
    assert "only loads when someone presses" in out and "Add a note" not in out
    code = read(tmp_path)
    assert '<h2 id="mp-title">Find us</h2>' in code
    assert "<address><strong>Sipho Kitchens</strong><br>21 High Street<br>Moseley<br>Birmingham<br>B13 8AA" in code
    assert "<li>Free parking behind the shop</li>" in code and "<li>Ring the side door</li>" in code
    assert 'href="https://www.google.com/maps/dir/?api=1&amp;destination=52.4457,-1.8875"' in code
    assert "https://maps.apple.com/?daddr=52.4457,-1.8875&amp;q=Sipho%20Kitchens" in code
    assert '<iframe title="Map showing where Sipho Kitchens is" src="https://www.openstreetmap.org/' in code
    assert 'loading="lazy"' in code and "OpenStreetMap</a> contributors" in code and "<script" not in code
    doc = html.unescape(re.search(r'srcdoc="([^"]*)"', code).group(1))
    assert "<span>Show the map</span>" in doc and "openstreetmap.org/export/embed.html" in doc and "<svg" in doc
    assert read(tmp_path, "map-preview.html").startswith("<!doctype html>")


def test_without_spot(s, tmp_path):
    out = ask({"lat": None, "lon": None, "address": ["Unit 4", "Trade Park"], "title": "Visit <us>"}, s)
    assert "no latitude and longitude" in out and "Add a note" in out
    code = read(tmp_path)
    assert "<iframe" not in code and 'class="mp-draw"' in code and "contributors" not in code
    assert "destination=Sipho%20Kitchens%2C%20Unit%204%2C%20Trade%20Park" in code and "Visit &lt;us&gt;" in code


@pytest.mark.parametrize("args,msg", [
    ({"name": ""}, "business name"),
    ({"address": ""}, "Give the address"),
    ({"lat": "north"}, "as numbers"),
    ({"lat": 120}, "isn't a real place"),
    ({"zoom": 20}, "zoom"),
    ({"zoom": "16"}, "zoom"),
    ({"notes": ["a", "b", "c", "d"]}, "up to 3"),
    ({"notes": ["x" * 101]}, "up to 3"),
    ({"colour": "nope"}, ""),
])
def test_bad_input(s, args, msg):
    out = ask(args, s)
    assert msg in out and not out.startswith("Made")


@pytest.mark.parametrize("brand", ["#fde047", "#0f766e", "#111111", "#ffffff"])
def test_contrast(s, tmp_path, brand):
    from design_contrast import AA, ratio
    ask({"colour": brand}, s)
    code = read(tmp_path)
    btn, btn_on, accent = re.search(
        r"--mp-btn:(#[0-9a-fA-F]{6});--mp-btn-on:(#[0-9a-fA-F]{6});--mp-accent:(#[0-9a-fA-F]{6})", code).groups()
    assert ratio(btn, btn_on) >= AA and ratio(accent, "#ffffff") >= AA


def test_registered():
    assert dm in tools.ABILITIES and [t["name"] for t in dm.tool_definitions()] == ["make_map_section"]
