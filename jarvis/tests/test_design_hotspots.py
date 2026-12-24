import asyncio
import re

import pytest

import design_hotspots as hs
import tools
from config import Settings
from design_contrast import AA, ratio

SPOTS = [{"x": 20, "y": 30, "title": "Hand-built oak counter", "text": "Made by a local joiner."},
         {"x": 75, "y": 40, "title": "Heated basins"},
         {"x": 50, "y": 80, "title": "Product wall", "text": "Every brand we use, to take home."}]


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def make(args, settings):
    base = {"name": "Glow Studio", "colour": "#7c3aed", "image": "https://example.com/salon.jpg",
            "alt": "Inside the salon", "hotspots": SPOTS}
    return hs.run(settings, {**base, **args})


def read(tmp_path, file="hotspots.html"):
    return (tmp_path / "Kinetic Web Designs" / "Glow Studio" / "web" / file).read_text(encoding="utf-8")


def test_full_block(s, tmp_path):
    out = make({"heading": "Take a look around"}, s)
    assert "3 tap-to-open hotspots" in out and "hotspots.html" in out and "Add a heading" not in out
    code = read(tmp_path)
    uid = "hotspots-take-a-look-around"
    assert f'<section class="hs" id="{uid}" aria-labelledby="{uid}-h">' in code
    assert '<img src="https://example.com/salon.jpg" alt="Inside the salon" loading="lazy"' in code
    assert (f'<button type="button" class="hs-dot" style="left:20.0%;top:30.0%" aria-expanded="false" '
            f'aria-controls="{uid}-n1" aria-label="1: Hand-built oak counter">1</button>') in code
    assert code.count('class="hs-dot"') == 3 and code.count("<li id=") == 3
    assert f'<div class="hs-card" id="{uid}-n1"' in code
    assert f'<div class="hs-card hs-left" id="{uid}-n2"' in code
    assert f'<div class="hs-card hs-up" id="{uid}-n3"' in code
    assert "<strong>Heated basins</strong></li>" in code
    assert (tmp_path / "Kinetic Web Designs" / "Glow Studio" / "web" / "hotspots-preview.html").exists()


def test_heading_missing_and_uid_from_alt(s, tmp_path):
    out = make({}, s)
    assert "Add a heading" in out
    code = read(tmp_path)
    assert 'id="hotspots-inside-the-salon"' in code and "aria-labelledby" not in code and "<h2" not in code


def test_bare_file_tip(s):
    out = make({"image": "salon.webp"}, s)
    assert "Put salon.webp next to the page" in out


def test_script_and_motion(s, tmp_path):
    make({}, s)
    code = read(tmp_path)
    assert 'ev.key !== "Escape"' in code and "open.focus()" in code and 'classList.add("hs-on")' in code
    assert "@media (prefers-reduced-motion:reduce)" in code and "animation:none" in code
    assert "@media (max-width:599px)" in code and "width:44px;height:44px" in code


def test_contrast_fixed_for_pale_brand(s, tmp_path):
    make({"colour": "#fde68a"}, s)
    code = read(tmp_path)
    dot, on, ink = re.search(r"--hs:(#[0-9a-f]{6});--hs-on:(#[0-9a-f]{6});--hs-ink:(#[0-9a-f]{6})", code).groups()
    assert ratio(dot, on) >= AA and ratio(ink, "#ffffff") >= AA


def test_escaping(s, tmp_path):
    make({"alt": 'a"><script>x</script>', "hotspots": [{"x": 10, "y": 10, "title": "<b>T</b>", "text": "<i>"}]}, s)
    code = read(tmp_path)
    assert "<script>x" not in code and "<b>T</b>" not in code and "<i>" not in code
    assert "&lt;b&gt;T&lt;/b&gt;" in code


@pytest.mark.parametrize("args,msg", [
    ({"name": ""}, "business name"),
    ({"image": "javascript:alert(1)"}, "photo"),
    ({"alt": ""}, "alt text"),
    ({"hotspots": []}, "1-8 hotspots"),
    ({"hotspots": [{"x": 5, "y": 5, "title": "a"}] * 9}, "8 hotspots or fewer"),
    ({"hotspots": ["x"]}, "x, y, a title"),
    ({"hotspots": [{"x": 5, "y": 5}]}, "needs a title"),
    ({"hotspots": [{"x": 150, "y": 5, "title": "a"}]}, "0 to 100"),
    ({"hotspots": [{"x": "left", "y": 5, "title": "a"}]}, "0 to 100"),
    ({"hotspots": [{"x": True, "y": 5, "title": "a"}]}, "0 to 100"),
    ({"hotspots": [{"x": 10, "y": 10, "title": "a"}, {"x": 12, "y": 13, "title": "b"}]}, "on top of each other"),
])
def test_errors(s, args, msg):
    with pytest.raises(ValueError, match=msg):
        make(args, s)


def test_run_tool_returns_message(s):
    out = asyncio.run(hs.run_tool("make_image_hotspots", {"name": "", "colour": "#000"}, s))
    assert "business name" in out


def test_registered():
    assert hs in tools.ABILITIES
    assert {t["name"] for t in hs.tool_definitions()} == hs.NAMES
