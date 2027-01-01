import asyncio
import re

import pytest

import design_splitrows as fr
import tools
from config import Settings
from design_contrast import AA, ratio

ROWS = [{"heading": "Kitchens", "label": "Fitted", "text": "Made to measure.", "image": "https://x.com/k.jpg",
         "alt": "A white kitchen", "points": ["Free design visit", "10-year guarantee"], "link": "/kitchens"},
        {"heading": "Bathrooms", "image": "bath.webp", "alt": "A tiled bathroom"},
        {"heading": "Extensions", "image": "/img/ext.jpg", "alt": "A rear extension", "button": "See ours",
         "link": "https://x.com/ext"}]


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def make(args, settings):
    return fr.run(settings, {"name": "Oak Builds", "colour": "#1d4ed8", "rows": ROWS, **args})


def read(tmp_path, file="feature-rows.html"):
    return (tmp_path / "Kinetic Web Designs" / "Oak Builds" / "web" / file).read_text(encoding="utf-8")


def test_rows(s, tmp_path):
    out = make({"title": "What we build"}, s)
    assert "Made 3 feature rows" in out and "start on the left" in out and "Put bath.webp next to the page" in out
    code = read(tmp_path)
    classes = re.findall(r'<article class="([^"]+)"', code)
    assert classes == ["fr-row", "fr-row fr-flip", "fr-row"]
    assert code.count('fetchpriority="high"') == 1 and code.count('loading="lazy"') == 2
    assert 'alt="A white kitchen"' in code and '<p class="fr-label">Fitted</p>' in code
    assert code.count("<li><svg") == 2 and "10-year guarantee" in code
    assert '<a class="fr-btn" href="/kitchens">Find out more</a>' in code
    assert '<a class="fr-btn" href="https://x.com/ext">See ours</a>' in code
    assert code.count('class="fr-btn"') == 2 and "aspect-ratio:4 / 3" in code
    assert 'aria-label="What we build"' in code and '<h2 class="fr-title">What we build</h2>' in code
    assert (tmp_path / "Kinetic Web Designs" / "Oak Builds" / "web" / "feature-rows-preview.html").exists()


def test_start_right_and_shape(s, tmp_path):
    out = make({"first_photo": "right", "shape": "square"}, s)
    assert "start on the right" in out
    code = read(tmp_path)
    assert re.findall(r'<article class="([^"]+)"', code) == ["fr-row fr-flip", "fr-row", "fr-row fr-flip"]
    assert "aspect-ratio:1 / 1" in code and "fr-title" not in code.split("</style>")[1]


def test_contrast_fixed(s, tmp_path):
    make({"colour": "#fde047"}, s)
    code = read(tmp_path)
    btn, on, acc = re.search(r"--fr-brand:(#\w{6});--fr-on:(#\w{6});--fr-accent:(#\w{6})", code).groups()
    assert ratio(btn, on) >= AA and ratio(acc, "#ffffff") >= AA


def test_escaping(s, tmp_path):
    rows = [dict(ROWS[0], heading="<script>x</script>", alt='"><b>'), ROWS[1]]
    make({"rows": rows, "intro": "<i>hi</i>"}, s)
    code = read(tmp_path)
    assert "<script>x" not in code and '"><b>' not in code and "<i>hi</i>" not in code


@pytest.mark.parametrize("args,msg", [
    ({"name": ""}, "business name"),
    ({"rows": [ROWS[0]]}, "2-6 rows"),
    ({"rows": [ROWS[0], dict(ROWS[1], heading="")]}, "Row 2 needs a heading"),
    ({"rows": [ROWS[0], dict(ROWS[1], image="javascript:x")]}, "needs a photo"),
    ({"rows": [ROWS[0], dict(ROWS[1], alt="")]}, "needs alt"),
    ({"rows": [ROWS[0], dict(ROWS[1], points=["a"] * 6)]}, "up to 5 points"),
    ({"rows": [ROWS[0], dict(ROWS[1], button="Go")]}, "no link"),
    ({"rows": [ROWS[0], dict(ROWS[1], link="javascript:x")]}, "isn't a link"),
    ({"shape": "circle"}, "shape"),
    ({"first_photo": "up"}, "first_photo"),
])
def test_errors(s, args, msg):
    with pytest.raises(ValueError, match=msg):
        make(args, s)


def test_run_tool_returns_message(s):
    assert "business name" in asyncio.run(fr.run_tool("make_feature_rows", {"name": "", "colour": "#000"}, s))


def test_registered():
    assert fr in tools.ABILITIES
    assert {t["name"] for t in fr.tool_definitions()} == fr.NAMES
