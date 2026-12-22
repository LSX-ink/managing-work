import asyncio
import datetime as dt

import pytest

import design_offer as do
import tools
from config import Settings

NOW = dt.datetime(2026, 12, 15, 12, 0, tzinfo=dt.timezone.utc)


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def make(args, settings):
    base = {"name": "Glow Studio", "colour": "#be123c", "headline": "20% off facials this week",
            "ends": "2026-12-19"}
    return do.run(settings, {**base, **args}, now=NOW)


def read(tmp_path, file="offer.html"):
    return (tmp_path / "Kinetic Web Designs" / "Glow Studio" / "web" / file).read_text(encoding="utf-8")


def test_full_offer(s, tmp_path):
    out = make({"deal": "Any facial, any day.", "code": "glow20", "link": "/book", "button": "Book now",
                "terms": "New clients only."}, s)
    assert "ends Sat 19 Dec at 11:59pm Europe/London time" in out and "offer.html" in out
    assert "Add a button" not in out and "terms line" not in out
    code = read(tmp_path)
    assert 'data-end="2026-12-19T23:59:00+00:00"' in code
    assert '<time datetime="2026-12-19T23:59:00+00:00">Sat 19 Dec at 11:59pm</time>' in code
    assert '<strong id="offer-20-off-facials-this-week-code">GLOW20</strong>' in code
    assert 'data-copy="GLOW20" hidden>Copy</button>' in code
    assert '<a class="of-btn" href="/book">Book now</a>' in code and "New clients only." in code
    assert 'class="of-clock" aria-hidden="true" hidden' in code and code.count("<b data-u=") == 4
    assert 'data-hide="0"' in code and "This offer has ended" in code
    assert 'aria-labelledby="offer-20-off-facials-this-week-title"' in code
    prev = read(tmp_path, "offer-preview.html")
    assert prev.startswith("<!doctype html>") and 'name="viewport"' in prev


def test_time_zone_and_time(s, tmp_path):
    out = make({"ends": "2026-12-20 18:30", "timezone": "Africa/Johannesburg", "hide_when_over": True}, s)
    assert "ends Sun 20 Dec at 6:30pm Africa/Johannesburg" in out
    assert "Add a button" in out and "terms line" in out
    code = read(tmp_path)
    assert 'data-end="2026-12-20T18:30:00+02:00"' in code and 'data-hide="1"' in code
    assert "of-code" not in code.split("</style>")[1] and "of-btn" not in code.split("</style>")[1]


def test_end_words():
    z = dt.timezone.utc
    assert do.end_words(dt.datetime(2026, 12, 21, 0, 0, tzinfo=z)) == "Mon 21 Dec at midnight"
    assert do.end_words(dt.datetime(2026, 12, 21, 9, 0, tzinfo=z)) == "Mon 21 Dec at 9am"
    assert do.end_words(dt.datetime(2026, 12, 21, 12, 5, tzinfo=z)) == "Mon 21 Dec at 12:05pm"


def test_summer_time(s, tmp_path):
    make({"ends": "2027-07-01 09:00"}, s)
    assert 'data-end="2027-07-01T09:00:00+01:00"' in read(tmp_path)


def test_contrast_fixed_for_pale_brand(s, tmp_path):
    make({"colour": "#fde047"}, s)
    code = read(tmp_path)
    assert "--of-accent:#fde047" not in code


def test_escaping(s, tmp_path):
    make({"headline": "<b>Half</b> price", "deal": "Tom & Jerry's", "terms": "\"T&Cs\""}, s)
    code = read(tmp_path)
    assert "&lt;b&gt;Half&lt;/b&gt; price" in code and "Tom &amp; Jerry&#x27;s" in code and "<b>Half" not in code


@pytest.mark.parametrize("args,msg", [
    ({"name": ""}, "business name"),
    ({"headline": ""}, "headline"),
    ({"ends": "next friday"}, "YYYY-MM-DD"),
    ({"ends": "2026-02-30"}, "doesn't exist"),
    ({"ends": "2026-12-19 25:00"}, "doesn't exist"),
    ({"ends": "2026-12-14"}, "already passed"),
    ({"ends": "2028-06-01"}, "under a year"),
    ({"timezone": "Mars/Base"}, "time zone"),
    ({"code": "20% OFF"}, "code"),
    ({"link": "javascript:alert(1)"}, "button link"),
    ({"colour": "nope"}, "colour"),
])
def test_errors(s, args, msg):
    with pytest.raises(ValueError) as e:
        make(args, s)
    assert msg in str(e.value)


def test_run_tool_returns_message(s):
    out = asyncio.run(do.run_tool("make_offer_section", {"name": "X", "colour": "#000", "headline": "Hi",
                                                          "ends": "bad"}, s))
    assert "YYYY-MM-DD" in out


def test_registered():
    assert do in tools.ABILITIES
    names = {t["name"] for t in do.tool_definitions()}
    assert names == do.NAMES
