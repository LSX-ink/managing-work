import asyncio
import datetime
import json
import re

import pytest

import design_jobs as dj
import tools
from config import Settings

TODAY = datetime.date(2026, 12, 11)
JOB = {"title": "Kitchen fitter", "summary": "Fit kitchens across Birmingham with a friendly team of four.",
       "apply": "jobs@siphokitchens.co.uk", "hours": "Full time", "place": "Moseley, Birmingham",
       "pay_from": 14.5, "pay_to": 18, "per": "hour"}


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def ask(args, settings, today=TODAY):
    base = {"name": "Sipho Kitchens", "colour": "#0f766e", "jobs": [JOB]}
    try:
        return dj.run(settings, {**base, **args}, today=today)
    except (TypeError, ValueError) as e:
        return str(e)


def read(tmp_path, file="jobs.html"):
    return (tmp_path / "Kinetic Web Designs" / "Sipho Kitchens" / "web" / file).read_text(encoding="utf-8")


def ld(code):
    return json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', code, re.S).group(1))


def test_money_and_pay():
    assert dj.money(12.5, "£") == "£12.50" and dj.money(12, "£") == "£12" and dj.money(25000, "£") == "£25,000"
    assert dj.pay_text({**JOB, "currency": "GBP"}) == "£14.50 to £18 an hour"
    assert dj.pay_text({"pay_from": 28000, "pay_to": 0, "per": "year", "currency": "ZAR"}) == "R28,000 a year"


def test_one_job(s, tmp_path):
    out = ask({"perks": ["Paid training", "Van provided"], "site": "https://siphokitchens.co.uk"}, s)
    assert "with 1 job" in out and "Google's free job search" in out and "Add the pay" not in out
    code = read(tmp_path)
    assert '<h2 id="jb-title">We&#x27;re hiring</h2>' in code and "<h3>Kitchen fitter</h3>" in code
    assert "<li>Full time</li><li>Moseley, Birmingham</li><li>£14.50 to £18 an hour</li>" in code
    assert "<li>Paid training</li><li>Van provided</li>" in code
    assert ('href="mailto:jobs@siphokitchens.co.uk?subject=Application%3A%20Kitchen%20fitter%20at%20Sipho%20'
            'Kitchens"') in code
    data = ld(code)[0]
    assert data["@type"] == "JobPosting" and data["datePosted"] == "2026-12-11"
    assert data["employmentType"] == "FULL_TIME" and data["jobLocation"]["address"]["addressCountry"] == "GB"
    assert data["baseSalary"]["value"] == {"@type": "QuantitativeValue", "unitText": "HOUR", "minValue": 14.5,
                                           "maxValue": 18}
    assert data["hiringOrganization"]["sameAs"] == "https://siphokitchens.co.uk" and "<script" in code
    assert read(tmp_path, "jobs-preview.html").startswith("<!doctype html>")


def test_remote_closed_and_no_pay(s, tmp_path):
    jobs = [{"title": "Designer <b>", "summary": "Draw lovely kitchens from home for our clients.",
             "apply": "/apply", "remote": True, "closes": "2027-01-15"},
            {**JOB, "title": "Old", "closes": "2026-12-01"}]
    out = ask({"jobs": jobs, "country": "za"}, s)
    assert "with 1 job" in out and "Left out 1 job" in out and "Add the pay" in out
    code = read(tmp_path)
    assert "Designer &lt;b&gt;" in code and "<li>Remote</li>" in code and 'href="/apply"' in code
    assert '<time datetime="2027-01-15">15 Jan</time>' in code and "<h3>Old</h3>" not in code
    data = ld(code)[0]
    assert data["jobLocationType"] == "TELECOMMUTE" and data["applicantLocationRequirements"]["name"] == "ZA"
    assert data["validThrough"] == "2027-01-15T23:59" and "baseSalary" not in data and "\\u003cb>" in code


@pytest.mark.parametrize("args,msg", [
    ({"name": ""}, "business name"),
    ({"jobs": []}, "1 to 6 jobs"),
    ({"jobs": [JOB] * 7}, "1 to 6 jobs"),
    ({"jobs": ["x"]}, "title, a summary"),
    ({"jobs": [{**JOB, "title": ""}]}, "a title"),
    ({"jobs": [{**JOB, "summary": "short"}]}, "20 to 300"),
    ({"jobs": [{**JOB, "apply": "call us"}]}, "email address"),
    ({"jobs": [{**JOB, "hours": "sometimes"}]}, "hours as one of"),
    ({"jobs": [{**JOB, "place": ""}]}, "Say where"),
    ({"jobs": [{**JOB, "pay_from": "lots"}]}, "plain numbers"),
    ({"jobs": [{**JOB, "pay_to": 10}]}, "more than its starting"),
    ({"jobs": [{**JOB, "per": "fortnight"}]}, "pay period"),
    ({"jobs": [{**JOB, "currency": "BTC"}]}, "currency"),
    ({"jobs": [{**JOB, "closes": "soon"}]}, "year-month-day"),
    ({"jobs": [{**JOB, "closes": "2026-01-01"}]}, "already closed"),
    ({"perks": ["a", "b", "c", "d", "e"]}, "up to 4"),
    ({"country": "England"}, "two-letter"),
    ({"site": "http://x.com"}, "https://"),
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
        r"--jb-btn:(#[0-9a-fA-F]{6});--jb-btn-on:(#[0-9a-fA-F]{6});--jb-accent:(#[0-9a-fA-F]{6})", code).groups()
    assert ratio(btn, btn_on) >= AA and ratio(accent, "#ffffff") >= AA


def test_run_tool_and_registered(s):
    out = asyncio.run(dj.run_tool("make_jobs_section", {"name": "A", "colour": "#000", "jobs": [
        {**JOB, "pay_from": 25000, "pay_to": 0, "per": ""}]}, s))
    assert out.startswith("Made a jobs section for A")
    assert dj in tools.ABILITIES and [t["name"] for t in dj.tool_definitions()] == ["make_jobs_section"]
