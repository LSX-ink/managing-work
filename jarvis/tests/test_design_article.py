import asyncio
import datetime
import json
import re

import pytest

import design_article as da
import tools
from config import Settings

TODAY = datetime.date(2026, 12, 17)
BODY = """Winter is the busiest time for boiler breakdowns. Here is how to spot trouble early and keep your home warm
without a big bill.

## Strange noises

Banging or **gurgling** often means air or limescale in the system.

## Low pressure

- Check the gauge reads about 1.5 bar
- Top it up using the filling loop

> A yearly service costs far less than an emergency call-out.

## When to call us

Read our [service guide](/services/boilers) or see the [Gas Safe register](https://www.gassaferegister.co.uk)."""


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def make(args, settings):
    base = {"name": "Warm Homes", "colour": "#0f766e", "title": "5 signs your boiler needs a service", "body": BODY}
    return da.run(settings, {**base, **args}, today=TODAY)


def read(tmp_path, file="5-signs-your-boiler-needs-a-service.html"):
    return (tmp_path / "Kinetic Web Designs" / "Warm Homes" / "web" / "blog" / file).read_text(encoding="utf-8")


def test_full_post(s, tmp_path):
    out = make({"date": "2026-12-10", "author": "Jo Smith", "url": "https://warmhomes.co.uk/blog/boiler-signs",
                "image": "/img/boiler.jpg", "alt": "Engineer servicing a boiler", "cta_link": "/book",
                "cta_text": "Book your service today.", "cta_button": "Book now"}, s)
    assert "min read with a 'Jump to' list" in out and "blog/5-signs-your-boiler-needs-a-service.html" in out
    assert "Give the post's web address" not in out and "cover photo" not in out and "button link" not in out
    code = read(tmp_path)
    assert code.startswith("<!doctype html>")
    assert "<title>5 signs your boiler needs a service | Warm Homes</title>" in code
    assert '<time datetime="2026-12-10">10 Dec 2026</time> · 1 min read · By Jo Smith' in code
    assert '<h2 id="strange-noises">Strange noises</h2>' in code and code.count("<h2 id=") == 3
    assert '<nav class="ar-toc" aria-label="Contents"><p>Jump to</p><ol><li><a href="#strange-noises">' in code
    assert "<strong>gurgling</strong>" in code
    assert "<ul><li>Check the gauge reads about 1.5 bar</li><li>Top it up using the filling loop</li></ul>" in code
    assert "<blockquote><p>A yearly service costs far less than an emergency call-out.</p></blockquote>" in code
    assert '<a href="/services/boilers">service guide</a>' in code
    assert '<a href="https://www.gassaferegister.co.uk" rel="noopener">Gas Safe register</a>' in code
    assert "Winter is the busiest time for boiler breakdowns. Here is how to spot trouble early" in code
    assert '<link rel="canonical" href="https://warmhomes.co.uk/blog/boiler-signs">' in code
    assert "https://wa.me/?text=5%20signs%20your%20boiler%20needs%20a%20service%20https%3A%2F%2Fwarmhomes" in code
    assert 'class="ar-copy" data-url="https://warmhomes.co.uk/blog/boiler-signs" hidden>Copy link' in code
    assert '<img class="ar-cover" src="/img/boiler.jpg" alt="Engineer servicing a boiler"' in code
    assert '<aside class="ar-cta"><p>Book your service today.</p><a href="/book">Book now</a></aside>' in code
    ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', code).group(1))
    assert ld["@type"] == "BlogPosting" and ld["datePublished"] == "2026-12-10"
    assert ld["author"]["name"] == "Jo Smith" and ld["image"] == "/img/boiler.jpg"
    assert ld["description"].startswith("Winter is the busiest")
    assert len(ld["description"]) <= 160


def test_minimal_post_tips(s, tmp_path):
    out = make({"title": "Hello", "body": "word " * 450}, s)
    assert "2 min read" in out and "Jump to" not in out
    assert "web address" in out and "cover photo" in out and "button link" in out and "headings" in out
    code = read(tmp_path, "hello.html")
    assert "ar-toc" not in code.split("</style>")[1] and "ar-share" not in code.split("</style>")[1]
    assert '<time datetime="2026-12-17">17 Dec 2026</time>' in code and "By " not in code
    assert '<a class="ar-back" href="/blog">' in code


def test_future_date_and_summary(s, tmp_path):
    out = make({"date": "2027-01-05", "summary": "How to spot boiler trouble."}, s)
    assert "in the future" in out
    assert '<meta name="description" content="How to spot boiler trouble.">' in read(tmp_path)


def test_escaping_and_script_safe(s, tmp_path):
    make({"title": "</script><b>Hi</b>", "body": BODY + "\n\nTom & <i>Jerry</i>"}, s)
    code = read(tmp_path, "script-b-hi-b.html")
    assert "<b>Hi" not in code and "Tom &amp; &lt;i&gt;Jerry&lt;/i&gt;" in code
    assert "</script><b>" not in code and "\\u003c/script>" in code


def test_duplicate_headings_get_own_ids(s, tmp_path):
    make({"body": BODY + "\n\n## Strange noises\n\nMore text here."}, s)
    assert 'id="strange-noises-2"' in read(tmp_path)


@pytest.mark.parametrize("args,msg", [
    ({"name": ""}, "business name"),
    ({"title": ""}, "title"),
    ({"body": "Too short."}, "at least a few sentences"),
    ({"date": "17/12/2026"}, "year-month-day"),
    ({"url": "warmhomes.co.uk/blog"}, "https://"),
    ({"image": "javascript:x"}, "cover photo"),
    ({"image": "/c.jpg"}, "alt"),
    ({"cta_link": "javascript:x"}, "button link"),
    ({"back": "javascript:x"}, "All posts"),
    ({"body": BODY + "\n\nSee [this](javascript:alert(1)) now."}, "should start with"),
    ({"body": BODY + "\n\nSome words\n## Joined heading"}, "blank line"),
    ({"colour": "nope"}, "colour"),
])
def test_errors(s, args, msg):
    with pytest.raises(ValueError) as e:
        make(args, s)
    assert msg in str(e.value)


def test_run_tool_returns_message(s):
    out = asyncio.run(da.run_tool("make_article_page", {"name": "X", "colour": "#000", "title": "T", "body": ""}, s))
    assert "at least a few sentences" in out


def test_registered():
    assert da in tools.ABILITIES and [t["name"] for t in da.tool_definitions()] == ["make_article_page"]


def test_slug_cuts_at_a_word():
    assert da.slug("5 signs your boiler needs a service before winter really bites") == (
        "5-signs-your-boiler-needs-a-service-before-winter-really")
    assert da.slug("Hello, World!") == "hello-world"
