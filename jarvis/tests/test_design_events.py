import datetime
import html
import json
import re
from urllib.parse import unquote

import pytest

import design_events as de
import tools
from config import Settings

TODAY = datetime.date(2026, 12, 10)
EV = {"title": "Kitchen open evening", "date": "2026-12-12", "start": "18:00", "end": "20:30",
      "place": "Our showroom, 21 High St", "summary": "Mince pies, and 10% off, design chats.", "link": "/book"}


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def ask(args, settings, today=TODAY):
    base = {"name": "Sipho Kitchens", "colour": "#0f766e", "events": [EV]}
    try:
        return de.run(settings, {**base, **args}, today=today)
    except (TypeError, ValueError) as e:
        return str(e)


def read(tmp_path, file="events.html"):
    return (tmp_path / "Kinetic Web Designs" / "Sipho Kitchens" / "web" / file).read_text(encoding="utf-8")


def test_one_event(s, tmp_path):
    out = ask({}, s)
    assert "with 1 event, soonest first" in out and "Remake it after 12 Dec 2026" in out
    code = read(tmp_path)
    assert '<h2 id="ev-title">Upcoming events</h2>' in code and "<h3>Kitchen open evening</h3>" in code
    assert '<span>12</span>DEC' in code
    assert '<time datetime="2026-12-12T18:00">Sat 12 Dec, 6pm to 8:30pm</time>' in code
    assert '<a class="ev-book" href="/book">Book a place<span class="ev-sr"> for Kitchen open evening</span>' in code
    assert 'download="kitchen-open-evening.ics"' in code
    cal = unquote(html.unescape(re.search(r'class="ev-cal" href="([^"]+)"', code).group(1)))
    assert cal.startswith("data:text/calendar;charset=utf-8,BEGIN:VCALENDAR\r\n")
    assert "DTSTART:20261212T180000\r\n" in cal and "DTEND:20261212T203000\r\n" in cal
    assert "SUMMARY:Kitchen open evening (Sipho Kitchens)" in cal and "LOCATION:Our showroom\\, 21 High St" in cal
    data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', code, re.S).group(1))
    assert data[0]["@type"] == "Event" and data[0]["startDate"] == "2026-12-12T18:00"
    assert data[0]["endDate"] == "2026-12-12T20:30" and data[0]["location"]["name"] == EV["place"]
    assert "url" not in data[0]
    assert read(tmp_path, "events-preview.html").startswith("<!doctype html>")


def test_sorting_past_and_all_day(s, tmp_path):
    events = [{"title": "Later <b>", "date": "2027-01-20"},
              {"title": "Old", "date": "2026-11-01"},
              {"title": "Soon", "date": "2026-12-10", "start": "9:15", "link": "https://x.com/t",
               "button": "Get tickets"}]
    out = ask({"events": events, "title": "What's on", "intro": "Come along."}, s)
    assert "with 2 events" in out and "Left out 1 event that is already over" in out
    code = read(tmp_path)
    assert re.findall(r"<h3>([^<]*)</h3>", code) == ["Soon", "Later &lt;b&gt;"]
    assert "Thu 10 Dec, 9:15am</time>" in code and "Wed 20 Jan</time>" in code and "Get tickets" in code
    assert "<b>" not in code.split("</style>")[1] and "\\u003cb>" in code
    cal = unquote(html.unescape(re.findall(r'class="ev-cal" href="([^"]+)"', code)[1]))
    assert "DTSTART;VALUE=DATE:20270120" in cal and "DTEND;VALUE=DATE:20270121" in cal
    first = unquote(html.unescape(re.findall(r'class="ev-cal" href="([^"]+)"', code)[0]))
    assert "DTEND:20261210T101500" in first
    data = json.loads(re.search(r'ld\+json">(.*?)</script>', code, re.S).group(1))
    assert data[0]["url"] == "https://x.com/t" and "location" not in data[1]


@pytest.mark.parametrize("args,msg", [
    ({"name": ""}, "business name"),
    ({"events": []}, "1 to 8 events"),
    ({"events": [EV] * 9}, "1 to 8 events"),
    ({"events": ["x"]}, "title and a date"),
    ({"events": [{**EV, "title": ""}]}, "a title"),
    ({"events": [{**EV, "date": "12/12/2026"}]}, "year-month-day"),
    ({"events": [{**EV, "start": "6pm"}]}, "24-hour"),
    ({"events": [{**EV, "start": "", "end": "20:00"}]}, "start time as well"),
    ({"events": [{**EV, "end": "17:00"}]}, "ends before it starts"),
    ({"events": [{**EV, "link": "javascript:x"}]}, "booking link"),
    ({"events": [{**EV, "summary": "x" * 201}]}, "under 200"),
    ({"events": [{**EV, "date": "2026-01-01"}]}, "already over"),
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
        r"--ev-btn:(#[0-9a-fA-F]{6});--ev-btn-on:(#[0-9a-fA-F]{6});--ev-accent:(#[0-9a-fA-F]{6})", code).groups()
    assert ratio(btn, btn_on) >= AA and ratio(accent, "#ffffff") >= AA


def test_run_tool_and_registered(s):
    import asyncio
    out = asyncio.run(de.run_tool("make_events_section", {"name": "A", "colour": "#000", "events": [
        {"title": "T", "date": "2099-01-01"}]}, s))
    assert out.startswith("Made an events section for A")
    assert de in tools.ABILITIES and [t["name"] for t in de.tool_definitions()] == ["make_events_section"]
