import asyncio
import json
import re

import pytest

import design_casestudy as dc
import tools
from config import Settings

BASE = {"name": "Oak & Co", "colour": "#15803d", "client": "The Patel family",
        "title": "A new kitchen in a weekend",
        "challenge": "Their old kitchen was falling apart and they had a newborn on the way.",
        "did": ["Stripped out the old units on Friday", "Fitted oak worktops and new units", "Tiled and cleaned up"]}


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def make(args, settings):
    return dc.run(settings, {**BASE, **args})


def read(tmp_path, file="a-new-kitchen-in-a-weekend.html"):
    return (tmp_path / "Kinetic Web Designs" / "Oak & Co" / "web" / "work" / file).read_text(encoding="utf-8")


def test_full_case_study(s, tmp_path):
    out = make({"summary": "Fitted in 3 days, on budget.", "location": "Leicester",
                "results": [{"value": "3 days", "label": "start to finish"}, {"value": "£0", "label": "over budget"}],
                "hero": {"src": "/img/kitchen.jpg", "alt": "The finished oak kitchen"},
                "photos": [{"src": "/img/a.jpg", "alt": "Worktop close up", "caption": "Solid oak worktops"}],
                "quote": "They were tidy, fast and friendly.", "quote_by": "Priya Patel",
                "services": ["Kitchens", "Tiling"], "cta_link": "/contact"}, s)
    assert "case study 'A new kitchen in a weekend' for Oak & Co (client: The Patel family)" in out
    assert "work/a-new-kitchen-in-a-weekend.html" in out
    assert "Add a result" not in out and "quote" not in out and "photos" not in out and "button link" not in out
    code = read(tmp_path)
    assert code.startswith("<!doctype html>")
    assert "<title>A new kitchen in a weekend | Oak &amp; Co</title>" in code
    assert '<p class="cs-kicker">The Patel family · Leicester</p>' in code
    assert ('<img src="/img/kitchen.jpg" alt="The finished oak kitchen" width="1200" height="800" '
            'fetchpriority="high">') in code
    assert '<li><strong>3 days</strong><span>start to finish</span></li>' in code
    assert code.count("<li><svg") == 3 and "<h2 id=\"cs-challenge\">The challenge</h2>" in code
    assert 'loading="lazy"><figcaption>Solid oak worktops</figcaption>' in code
    assert ("<blockquote><p>They were tidy, fast and friendly.</p></blockquote>"
            "<figcaption>Priya Patel</figcaption>") in code
    assert "<span>Kitchens</span><span>Tiling</span>" in code
    assert '<a href="/contact">Start your project</a>' in code and "Got a project like this?" in code
    assert '<meta name="description" content="Fitted in 3 days, on budget.">' in code
    assert '<meta property="og:image" content="/img/kitchen.jpg">' in code
    ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', code).group(1))
    assert ld["@type"] == "Review" and ld["author"]["name"] == "Priya Patel"
    assert ld["itemReviewed"]["name"] == "Oak & Co" and "<script>" not in code.split("</head>")[1]


def test_minimal_tips(s, tmp_path):
    out = make({}, s)
    assert "Add a result" in out and "client's own words" in out and "real photos" in out and "button link" in out
    code = read(tmp_path)
    body = code.split("<body>")[1]
    assert "cs-stats" not in body and "cs-quote" not in body and "cs-cta" not in body and "cs-gallery" not in body
    assert '<meta name="description" content="How Oak &amp; Co helped The Patel family.">' in code
    assert "application/ld+json" not in code and '<a class="cs-back" href="/work">' in code


def test_photo_strings_and_escaping(s, tmp_path):
    make({"title": "<b>Big</b> job", "quote": "</script> wow & more", "photos": [{"src": "b.webp", "alt": "x"}]}, s)
    code = read(tmp_path, "b-big-b-job.html")
    assert "&lt;b&gt;Big&lt;/b&gt; job" in code and "<b>Big" not in code
    assert "\\u003c/script> wow & more" in code and "&lt;/script&gt; wow &amp; more" in code
    assert '<img src="b.webp" alt="x"' in code


def test_pale_brand_fixed(s, tmp_path):
    make({"colour": "#fde047"}, s)
    assert "--cs-accent: #fde047" not in read(tmp_path)


@pytest.mark.parametrize("args,msg", [
    ({"name": ""}, "business name"),
    ({"client": ""}, "client's name"),
    ({"title": ""}, "project title"),
    ({"challenge": ""}, "challenge"),
    ({"did": []}, "1 to 8 things"),
    ({"did": ["x"] * 9}, "1 to 8 things"),
    ({"results": [{"value": "3x"}]}, "value and a label"),
    ({"results": [{"value": "1", "label": "a"}] * 5}, "up to 4"),
    ({"hero": {"src": "javascript:x", "alt": "a"}}, "main photo"),
    ({"hero": "/a.jpg"}, "alt"),
    ({"photos": [{"src": "/a.jpg", "alt": "a"}] * 7}, "up to 6"),
    ({"photos": [5]}, "photo 1"),
    ({"cta_link": "javascript:x"}, "button link"),
    ({"back": "javascript:x"}, "All our work"),
    ({"colour": "nope"}, "colour"),
])
def test_errors(s, args, msg):
    with pytest.raises(ValueError) as e:
        make(args, s)
    assert msg in str(e.value)


def test_run_tool_returns_message(s):
    out = asyncio.run(dc.run_tool("make_case_study", {"name": "X", "colour": "#000"}, s))
    assert "client's name" in out


def test_registered():
    assert dc in tools.ABILITIES and [t["name"] for t in dc.tool_definitions()] == ["make_case_study"]
