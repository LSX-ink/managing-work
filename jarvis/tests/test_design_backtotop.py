import asyncio
import re

import pytest

import design_backtotop as bt
import tools
from config import Settings
from design_contrast import AA, ratio


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def make(args, settings):
    return bt.run(settings, {"name": "Oak Barbers", "colour": "#1d4ed8", **args})


def read(tmp_path, file="back-to-top.html"):
    return (tmp_path / "Kinetic Web Designs" / "Oak Barbers" / "web" / file).read_text(encoding="utf-8")


def test_default_button(s, tmp_path):
    out = make({}, s)
    assert "with a reading-progress ring" in out and "bottom-right after 600px" in out
    assert "back-to-top.html" in out and "clear the sticky" not in out
    code = read(tmp_path)
    assert '<span id="top" class="btt-top" tabindex="-1"></span>' in code
    assert '<a class="btt" href="#top" aria-label="Back to top" data-after="600">' in code
    assert 'class="btt-ring"' in code and "stroke-dasharray:131.9" in code
    assert "right:1rem" in code and "bottom:calc(1rem + env(safe-area-inset-bottom))" in code
    assert "width:48px;height:48px" in code
    assert (tmp_path / "Kinetic Web Designs" / "Oak Barbers" / "web" / "back-to-top-preview.html").exists()


def test_script(s, tmp_path):
    make({}, s)
    code = read(tmp_path)
    assert 'btn.classList.add("btt-off")' in code  # hidden only once JS runs
    assert '"(prefers-reduced-motion: reduce)"' in code and 'calm ? "auto" : "smooth"' in code
    assert "top.focus({preventScroll: true})" in code and "{passive: true}" in code
    assert "requestAnimationFrame(update)" in code
    assert "@media (prefers-reduced-motion:reduce){.btt{transition:none}}" in code
    assert "@media print{.btt{display:none}}" in code


def test_options(s, tmp_path):
    out = make({"side": "Left", "show_after": 1200, "label": "Top of page", "progress_ring": False,
                "above_contact_bar": True}, s)
    assert "bottom-left after 1200px" in out and "clear the sticky contact bar" in out and "ring" not in out
    code = read(tmp_path)
    assert 'aria-label="Top of page" data-after="1200"' in code
    assert "left:1rem" in code and "bottom:calc(5.5rem" in code and "left:1.5rem" in code
    assert 'class="btt-ring"' not in code


def test_contrast_fixed_for_pale_brand(s, tmp_path):
    make({"colour": "#fde68a"}, s)
    code = read(tmp_path)
    btn, ink = re.search(r"--btt:(#[0-9a-f]{6});--btt-on:(#[0-9a-f]{6})", code).groups()
    assert ratio(btn, ink) >= AA


def test_label_escaped(s, tmp_path):
    make({"label": '"><script>x</script>'}, s)
    code = read(tmp_path)
    assert "<script>x" not in code and "&quot;&gt;&lt;script&gt;" in code


def test_preview_has_long_page(s, tmp_path):
    make({}, s)
    page = read(tmp_path, "back-to-top-preview.html")
    assert page.count("<h2>Section") == 8 and "<h1>Oak Barbers</h1>" in page


@pytest.mark.parametrize("args,msg", [
    ({"name": ""}, "business name"),
    ({"side": "middle"}, "'right'"),
    ({"show_after": -5}, "0 to 5000"),
    ({"show_after": "lots"}, "0 to 5000"),
    ({"show_after": True}, "0 to 5000"),
])
def test_errors(s, args, msg):
    with pytest.raises(ValueError, match=msg):
        make(args, s)


def test_run_tool_returns_message(s):
    out = asyncio.run(bt.run_tool("make_back_to_top", {"name": "", "colour": "#000"}, s))
    assert "business name" in out


def test_registered():
    assert bt in tools.ABILITIES
    assert {t["name"] for t in bt.tool_definitions()} == bt.NAMES
