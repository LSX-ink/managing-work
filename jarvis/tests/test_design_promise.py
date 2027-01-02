import asyncio
import re
import xml.dom.minidom

import pytest

import design_promise as pm
import tools
from config import Settings
from design_contrast import AA, ratio

PROMISES = [{"title": "Fixed price before we start", "text": "No surprises on the bill."},
            "We tidy up every day", {"title": "12-month guarantee on all work"}]


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def make(args, settings):
    return pm.run(settings, {"name": "Oak Builds", "colour": "#15803d", "promises": PROMISES, **args})


def web(tmp_path):
    return tmp_path / "Kinetic Web Designs" / "Oak Builds" / "web"


def test_section(s, tmp_path):
    out = make({"link": "/book"}, s)
    assert "with 3 promises and a '100%' seal" in out and "Add small_print" in out
    code = (web(tmp_path) / "promise.html").read_text(encoding="utf-8")
    assert code.count("<li><svg") == 3 and "<strong>We tidy up every day</strong>" in code
    assert "<span>No surprises on the bill.</span>" in code and "Our promise to you" in code
    assert '<a class="pm-btn" href="/book">Book now</a>' in code
    assert 'aria-label="100% Satisfaction guaranteed"' in code and "SATISFACTION GUARANTEED" in code
    assert 'href="#pm-seal-arc"' in code and 'startOffset="50%"' in code
    svg = (web(tmp_path) / "promise-seal.svg").read_text(encoding="utf-8")
    doc = xml.dom.minidom.parseString(svg)
    assert doc.documentElement.getAttribute("width") == "600"
    assert (web(tmp_path) / "promise-preview.html").exists()


def test_custom_seal_and_small_print(s, tmp_path):
    out = make({"seal_big": "5 yr", "seal_ring": "Workmanship cover", "small_print": "Covers labour only.",
                "promises": ["A", "B"]}, s)
    assert "Add small_print" not in out and "'5 yr' seal" in out
    code = (web(tmp_path) / "promise.html").read_text(encoding="utf-8")
    assert ">5 yr</text>" in code and "WORKMANSHIP COVER" in code and "Covers labour only." in code
    assert "pm-btn" not in code.split("</style>")[1]


def test_contrast(s, tmp_path):
    make({"colour": "#fde047"}, s)
    code = (web(tmp_path) / "promise.html").read_text(encoding="utf-8")
    btn, on, acc = re.search(r"--pm-brand:(#\w{6});--pm-on:(#\w{6});--pm-accent:(#\w{6})", code).groups()
    assert ratio(btn, on) >= AA and ratio(acc, "#ffffff") >= AA
    fill = re.search(r'Z" fill="(#\w{6})"', code).group(1)
    ink = re.search(r'<text x="100" y="[\d.]+" text-anchor="middle" fill="(#\w{6})"', code).group(1)
    assert ratio(fill, ink) >= AA


def test_rosette_points():
    path = pm.rosette(points=12)
    assert path.startswith("M") and path.endswith("Z") and path.count(" L") == 23


def test_escaping(s, tmp_path):
    make({"seal_big": "<b>", "seal_ring": "</text>", "title": "<i>x</i>", "promises": ["<script>", "b"]}, s)
    code = (web(tmp_path) / "promise.html").read_text(encoding="utf-8")
    assert "<b>" not in code and "<i>x</i>" not in code and "<script>" not in code
    xml.dom.minidom.parseString((web(tmp_path) / "promise-seal.svg").read_text(encoding="utf-8"))


@pytest.mark.parametrize("args,msg", [
    ({"name": ""}, "business name"),
    ({"promises": ["a"]}, "2-5 promises"),
    ({"promises": ["a"] * 6}, "2-5 promises"),
    ({"promises": ["a", ""]}, "Promise 2 is empty"),
    ({"promises": ["a", {"text": "x"}]}, "Promise 2 is empty"),
    ({"link": "javascript:x"}, "isn't a link"),
])
def test_errors(s, args, msg):
    with pytest.raises(ValueError, match=msg):
        make(args, s)


def test_run_tool_returns_message(s):
    assert "business name" in asyncio.run(pm.run_tool("make_promise_section", {"name": "", "colour": "#000"}, s))


def test_registered():
    assert pm in tools.ABILITIES
    assert {t["name"] for t in pm.tool_definitions()} == pm.NAMES
