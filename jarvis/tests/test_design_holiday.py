import asyncio
import datetime as dt
import json
import re

import pytest

import design_holiday as dh
import tools
from config import Settings
from design_contrast import AA, ratio

NOW = dt.datetime(2026, 12, 22, 12, 0, tzinfo=dt.timezone.utc)
DAYS = [{"date": "2026-12-24", "hours": "9am-1pm", "note": "Christmas Eve"},
        {"date": "2026-12-25", "hours": "closed"},
        {"date": "2026-12-26", "hours": "closed"},
        {"date": "2026-12-31", "hours": "10-4"}]


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def make(args, settings, now=NOW):
    base = {"name": "Oak Barbers", "colour": "#166534", "days": DAYS}
    return dh.run(settings, {**base, **args}, now=now)


def read(tmp_path, file="holiday-hours.html"):
    return (tmp_path / "Kinetic Web Designs" / "Oak Barbers" / "web" / file).read_text(encoding="utf-8")


def ld(code):
    return json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', code, re.S).group(1))


def test_full_notice(s, tmp_path):
    out = make({"heading": "Christmas & New Year hours", "message": "Back to normal on Fri 2 Jan.",
                "url": "https://oakbarbers.co.uk"}, s)
    assert "4 special days, 2 closed" in out and "holiday-hours.html" in out
    assert "It shows straight away and hides itself after Thu 31 Dec, Europe/London time." in out
    assert "Add a line" not in out and "website address" not in out
    code = read(tmp_path)
    assert '<h2 id="holiday-christmas-new-year-hours-h">Christmas &amp; New Year hours</h2>' in code
    assert '<p class="hh-line">Back to normal on Fri 2 Jan.</p>' in code
    assert ('<time datetime="2026-12-24">Thu 24 Dec</time> <span class="hh-note">Christmas Eve</span>' in code)
    assert '<span class="hh-time">9am – 1pm</span>' in code and '<span class="hh-time">10am – 4pm</span>' in code
    assert code.count('<span class="hh-time hh-closed">Closed</span>') == 2
    assert 'data-tz="Europe/London" data-from="2026-12-10" data-to="2026-12-31"' in code
    assert code.count("<li data-day=") == 4
    assert (tmp_path / "Kinetic Web Designs" / "Oak Barbers" / "web" / "holiday-hours-preview.html").exists()


def test_schema(s, tmp_path):
    make({"url": "https://oakbarbers.co.uk"}, s)
    data = ld(read(tmp_path))
    assert data["@type"] == "LocalBusiness" and data["url"] == "https://oakbarbers.co.uk"
    specs = data["specialOpeningHoursSpecification"]
    assert specs[0] == {"@type": "OpeningHoursSpecification", "validFrom": "2026-12-24",
                        "validThrough": "2026-12-24", "opens": "09:00", "closes": "13:00"}
    assert specs[1]["opens"] == specs[1]["closes"] == "00:00" and specs[1]["validFrom"] == "2026-12-25"
    assert len(specs) == 4


def test_split_day_gives_two_specs(s, tmp_path):
    make({"days": [{"date": "2026-12-24", "hours": "9-12, 1-5"}]}, s)
    code = read(tmp_path)
    assert len(ld(code)["specialOpeningHoursSpecification"]) == 2
    assert "9am – noon, 1pm – 5pm" in code


def test_days_as_dict_and_sorted(s, tmp_path):
    out = make({"days": {"2026-12-31": "closed", "2026-12-24": "10-2"}}, s)
    code = read(tmp_path)
    assert code.index('data-day="2026-12-24"') < code.index('data-day="2026-12-31"')
    assert "2 special days, 1 closed" in out


def test_tips_and_future_start(s):
    out = make({"days": [{"date": "2027-01-20", "hours": "closed"}], "show_days_before": 7}, s)
    assert "It appears on Wed 13 Jan" in out and "1 special day," in out
    assert "Back to normal hours on Thu 21 Jan" in out and "website address" in out


def test_timezone_decides_today(s):
    late = dt.datetime(2026, 12, 23, 23, 30, tzinfo=dt.timezone.utc)
    one = {"days": [{"date": "2026-12-23", "hours": "closed"}]}
    assert "Europe/London time" in make(one, s, now=late)
    with pytest.raises(ValueError, match="already gone"):
        make({**one, "timezone": "Asia/Tokyo"}, s, now=late)


def test_script_behaviour(s, tmp_path):
    make({}, s)
    code = read(tmp_path)
    assert 'new Intl.DateTimeFormat("en-CA", {timeZone: box.dataset.tz' in code
    assert "li[hidden]{display:none}" in code and "box.hidden = true" in code and "li.hidden = true" in code and '"Today"' in code


def test_contrast_fixed_for_pale_brand(s, tmp_path):
    make({"colour": "#fde68a"}, s)
    code = read(tmp_path)
    accent = re.search(r"--hh:(#[0-9a-f]{6})", code).group(1)
    chip = re.search(r"--hh-chip:(#[0-9a-f]{6})", code).group(1)
    on = re.search(r"--hh-on:(#[0-9a-f]{6})", code).group(1)
    assert ratio(accent, "#ffffff") >= AA and ratio(chip, on) >= AA


def test_escaping(s, tmp_path):
    make({"name": "Oak Barbers", "heading": "<b>Hours</b>", "message": "<script>x</script>",
          "days": [{"date": "2026-12-24", "hours": "closed", "note": "</script><i>"}]}, s)
    code = read(tmp_path)
    assert "<b>Hours</b>" not in code and "<script>x" not in code and "<i>" not in code
    assert "&lt;b&gt;Hours&lt;/b&gt;" in code
    assert "</script><i>" not in ld(code)["name"]


def test_schema_escapes_angle_brackets(s, tmp_path):
    dh.run(s, {"name": "A</script>B", "colour": "#166534", "days": DAYS}, now=NOW)
    folder = next((tmp_path / "Kinetic Web Designs").iterdir())
    code = (folder / "web" / "holiday-hours.html").read_text(encoding="utf-8")
    assert "A</script>B" not in code and "A\\u003c/script>B" in code


@pytest.mark.parametrize("args,msg", [
    ({"name": ""}, "business name"),
    ({"days": []}, "special days"),
    ({"days": "soon"}, "special days"),
    ({"days": [{"date": "24/12", "hours": "closed"}]}, "YYYY-MM-DD"),
    ({"days": [{"date": "2026-02-30", "hours": "closed"}]}, "YYYY-MM-DD"),
    ({"days": [{"date": "2026-12-24", "hours": "x"}, {"date": "2026-12-24", "hours": "closed"}]}, "hours"),
    ({"days": [{"date": "2026-12-24", "hours": "closed"}, {"date": "2026-12-24", "hours": "closed"}]}, "twice"),
    ({"days": [{"date": "2026-12-24", "hours": "closed"}, {"date": "2027-03-24", "hours": "closed"}]}, "two months"),
    ({"days": [{"date": "2026-12-01", "hours": "closed"}]}, "already gone"),
    ({"days": [{"date": f"2026-12-{d:02d}", "hours": "closed"} for d in range(23, 31)] * 2}, "14 special"),
    ({"days": ["2026-12-24"]}, "date and its hours"),
    ({"show_days_before": 90}, "0 to 60"),
    ({"show_days_before": True}, "0 to 60"),
    ({"url": "oak.co.uk"}, "https://"),
    ({"timezone": "Mars/Base"}, "time zone"),
])
def test_errors(s, args, msg):
    with pytest.raises(ValueError, match=msg):
        make(args, s)


def test_run_tool_returns_message(s):
    out = asyncio.run(dh.run_tool("make_holiday_hours", {"name": "X", "colour": "#000", "days": []}, s))
    assert "special days" in out


def test_registered():
    assert dh in tools.ABILITIES
    names = {t["name"] for t in dh.tool_definitions()}
    assert names == dh.NAMES
