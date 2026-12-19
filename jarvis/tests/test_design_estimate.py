import asyncio
import html
import json
import re

import pytest

import design_estimate as de
import tools
from config import Settings

QUESTIONS = [
    {"label": "How many rooms?", "each": 45, "min": 1, "max": 10, "default": 3},
    {"label": "Ceilings too?", "options": [{"label": "No"}, {"label": "Yes", "add": 60}]},
]


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def make(args, settings):
    return de.run(settings, {"name": "Fresh Coat", "colour": "#0369a1", "base": 150, "questions": QUESTIONS, **args})


def read(tmp_path, file="estimate.html"):
    return (tmp_path / "Kinetic Web Designs" / "Fresh Coat" / "web" / file).read_text(encoding="utf-8")


def test_full_calculator(s, tmp_path):
    out = make({"link": "/quote", "intro": "Painting prices in a few taps."}, s)
    assert "with 2 questions (starting answers come to £285)" in out and "quote page link" not in out
    code = read(tmp_path)
    assert ('<label for="estimate-q0">How many rooms? <span class="es-each">(£45 each)</span></label>' in code)
    assert 'type="number" inputmode="numeric" min="1" max="10" step="1" value="3" data-each="45.0"' in code
    assert '<legend>Ceilings too?</legend>' in code
    assert 'value="0" data-add="0.0" checked><span>No</span>' in code
    assert 'value="1" data-add="60.0"><span>Yes <span class="es-each">+£60</span></span>' in code
    assert '<a class="es-btn" href="/quote" data-href="/quote">Get my exact quote</a>' in code
    assert 'aria-live="polite"' in code and "Painting prices in a few taps." in code
    cfg = json.loads(html.unescape(re.search(r"data-cfg='([^']*)'", code).group(1)))
    assert cfg == {"base": 150.0, "spread": 10.0, "sign": "£"}
    assert "This is a guide." in code and '.estimate:not(.es-on) .es-result { display: none; }' in code
    prev = read(tmp_path, "estimate-preview.html")
    assert prev.startswith("<!doctype html>") and "<title>Fresh Coat | Get an instant estimate</title>" in prev


def test_defaults_currency_and_tips(s, tmp_path):
    out = make({"currency": "zar", "base": 0, "range_percent": 0, "questions": QUESTIONS[1:]}, s)
    assert "with 1 question (starting answers come to R0)" in out
    assert "quote page link" in out and "A range" in out
    code = read(tmp_path)
    assert "es-btn" not in code.split("</style>")[1].split("<script>")[0]
    assert "+R60" in code and '"spread": 0.0' in html.unescape(code)


def test_base_shown_when_no_intro(s, tmp_path):
    make({}, s)
    assert '<p class="es-intro">Prices start from £150.</p>' in read(tmp_path)


def test_default_clamped_and_price_text(s, tmp_path):
    make({"base": "£1,200", "questions": [{"label": "Doors", "each": "30", "min": 2, "max": 6, "default": 99}]}, s)
    code = read(tmp_path)
    assert 'value="6"' in code and "Prices start from £1,200." in code


def test_escaping(s, tmp_path):
    make({"title": "<b>Hi</b>", "questions": [{"label": "Tom & Jerry's?", "options": [{"label": "<i>A</i>"},
                                                                                     {"label": "B"}]}]}, s)
    code = read(tmp_path)
    assert "&lt;b&gt;Hi&lt;/b&gt;" in code and "Tom &amp; Jerry&#x27;s?" in code and "&lt;i&gt;A&lt;/i&gt;" in code
    assert "<b>Hi" not in code


def test_pale_brand_fixed(s, tmp_path):
    make({"colour": "#fde047"}, s)
    assert "--es-accent:#fde047" not in read(tmp_path)


@pytest.mark.parametrize("args,msg", [
    ({"name": ""}, "business name"),
    ({"currency": "XYZ"}, "currency"),
    ({"base": "lots"}, "starting price"),
    ({"base": -5}, "between 0"),
    ({"questions": []}, "1 to 5 questions"),
    ({"questions": QUESTIONS * 3}, "1 to 5 questions"),
    ({"questions": [{"each": 5}]}, "label"),
    ({"questions": [{"label": "Q", "options": [{"label": "A"}]}]}, "2 to 6 options"),
    ({"questions": [{"label": "Q", "options": [{"label": "A"}, {"add": 5}]}]}, "needs a label"),
    ({"questions": [{"label": "Q", "options": [{"label": "A"}, {"label": "B", "add": "x"}]}]}, "what 'B' adds"),
    ({"questions": [{"label": "Q", "each": 5, "min": 5, "max": 5}]}, "biggest number"),
    ({"questions": [{"label": "Q", "each": 5, "max": 900}]}, "biggest number"),
    ({"questions": [{"label": "Q", "each": True}]}, "price each"),
    ({"range_percent": 80}, "50% or less"),
    ({"link": "javascript:x"}, "quote page link"),
    ({"colour": "nope"}, "colour"),
])
def test_errors(s, args, msg):
    with pytest.raises(ValueError) as e:
        make(args, s)
    assert msg in str(e.value)


def test_run_tool_returns_message(s):
    out = asyncio.run(de.run_tool("make_price_estimator", {"name": "X", "colour": "#000", "questions": []}, s))
    assert "1 to 5 questions" in out


def test_registered():
    assert de in tools.ABILITIES and [t["name"] for t in de.tool_definitions()] == ["make_price_estimator"]
