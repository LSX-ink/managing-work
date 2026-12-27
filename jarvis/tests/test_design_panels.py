import asyncio
import re

import pytest

import design_panels as dp
import tools
from config import Settings
from design_contrast import AA, ratio

PANELS = [{"image": "https://example.com/cut.jpg", "title": "Cuts", "text": "Skin fades to scissor cuts.",
           "link": "/cuts", "alt": "A fresh skin fade"},
          {"image": "/img/beard.jpg", "title": "Beard care", "link": "/beards", "link_text": "Book a trim"},
          {"image": "colour.webp", "title": "Colour"}]


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def make(args, settings):
    return dp.run(settings, {"name": "Oak Barbers", "colour": "#0f766e", "panels": PANELS, **args})


def read(tmp_path, file="photo-panels.html"):
    return (tmp_path / "Kinetic Web Designs" / "Oak Barbers" / "web" / file).read_text(encoding="utf-8")


def test_full_block(s, tmp_path):
    out = make({"heading": "What we do"}, s)
    assert "3 expanding photo panels for Oak Barbers (Cuts, Beard care, Colour)" in out
    assert "Add a heading" not in out and "Add a link" not in out and "Put colour.webp next to the page" in out
    code = read(tmp_path)
    assert '<section class="pp" id="panels-what-we-do" aria-labelledby="panels-what-we-do-h">' in code
    assert ('<li class="pp-item pp-open"><a class="pp-panel" href="/cuts"><img src="https://example.com/cut.jpg" '
            'alt="A fresh skin fade" loading="lazy"') in code
    assert '<span class="pp-title">Cuts</span><p>Skin fades to scissor cuts.</p>' in code
    assert '<span class="pp-more">Book a trim <span aria-hidden="true">→</span></span>' in code
    assert '<li class="pp-item"><div class="pp-panel" tabindex="0"><img src="colour.webp" alt=""' in code
    assert code.count('class="pp-item') == 3 and code.count('pp-item pp-open"') == 1
    assert (tmp_path / "Kinetic Web Designs" / "Oak Barbers" / "web" / "photo-panels-preview.html").exists()


def test_tips_and_label(s, tmp_path):
    out = make({"panels": [{"image": "/a.jpg", "title": t} for t in ("A", "B", "C", "D")]}, s)
    assert "Add a heading" in out and "Add a link" in out and "next to the page" not in out
    code = read(tmp_path)
    assert 'id="panels-oak-barbers" aria-label="Oak Barbers"' in code and "<h2" not in code


def test_css_and_script(s, tmp_path):
    make({}, s)
    code = read(tmp_path)
    assert "@media (min-width:760px)" in code and ".pp-item.pp-open{flex-grow:4}" in code
    assert "writing-mode:vertical-rl" in code and "rgba(0,0,0,.82)" in code
    assert "@media (prefers-reduced-motion:reduce)" in code
    assert 'addEventListener("mouseenter"' in code and 'ev.pointerType === "mouse"' in code
    assert "ev.preventDefault(); open(li);" in code


def test_contrast_fixed_for_pale_brand(s, tmp_path):
    make({"colour": "#fde68a"}, s)
    chip, ink = re.search(r"--pp:(#[0-9a-f]{6});--pp-on:(#[0-9a-f]{6})", read(tmp_path)).groups()
    assert ratio(chip, ink) >= AA


def test_escaping(s, tmp_path):
    make({"heading": "<b>Hi</b>", "panels": [{"image": "/a.jpg", "title": "<i>x</i>", "text": "<script>y</script>",
                                             "alt": '"><b>'}] * 3}, s)
    code = read(tmp_path)
    assert "<b>Hi" not in code and "<i>x" not in code and "<script>y" not in code and 'alt=""><b>' not in code
    assert "&lt;b&gt;Hi&lt;/b&gt;" in code


@pytest.mark.parametrize("args,msg", [
    ({"name": ""}, "business name"),
    ({"panels": PANELS[:2]}, "3-6 panels"),
    ({"panels": PANELS * 3}, "3-6 panels"),
    ({"panels": "x"}, "3-6 panels"),
    ({"panels": ["a", "b", "c"]}, "photo, a title"),
    ({"panels": [{"image": "javascript:x", "title": "A"}] * 3}, "needs a photo"),
    ({"panels": [{"image": "/a.jpg"}] * 3}, "needs a title"),
    ({"panels": [{"image": "/a.jpg", "title": "A", "link": "mailto:x"}] * 3}, "link should be"),
])
def test_errors(s, args, msg):
    with pytest.raises(ValueError, match=msg):
        make(args, s)


def test_run_tool_returns_message(s):
    out = asyncio.run(dp.run_tool("make_photo_panels", {"name": "", "colour": "#000"}, s))
    assert "business name" in out


def test_registered():
    assert dp in tools.ABILITIES
    assert {t["name"] for t in dp.tool_definitions()} == dp.NAMES
