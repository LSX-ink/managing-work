import asyncio
import re

import pytest

import design_versus as dv
import tools
from config import Settings

ROWS = [{"label": "Changes live in 2 hours", "values": ["yes", "no"]},
        {"label": "Monthly price", "values": ["£20", "£45"]},
        {"label": "Contract", "values": [False, True]}]


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def ask(args, settings):
    base = {"name": "Kinetic", "colour": "#0f766e", "others": ["Big agencies"], "rows": ROWS}
    return asyncio.run(dv.run_tool("make_comparison_table", {**base, **args}, settings))


def read(tmp_path, file="comparison.html"):
    return (tmp_path / "Kinetic Web Designs" / "Kinetic" / "web" / file).read_text(encoding="utf-8")


def test_value():
    assert dv.value("Yes") is True and dv.value("✓") is True and dv.value(True) is True
    assert dv.value("no") is False and dv.value("") is False and dv.value(None) is False
    assert dv.value(" 2  hours ") == "2 hours"
    with pytest.raises(ValueError):
        dv.value("x" * 41)


def test_basic(s, tmp_path):
    out = ask({}, s)
    assert "against Big agencies with 3 rows" in out and "Add a short note" in out and "Careful" not in out
    code = read(tmp_path)
    assert '<h2 id="cp-title">Why choose Kinetic?</h2>' in code
    assert '<th scope="col" class="cp-us">Kinetic</th>' in code and '<th scope="col">Big agencies</th>' in code
    assert '<th scope="row">Changes live in 2 hours</th>' in code
    assert code.count('<span class="cp-sr">Yes</span>') == 2 and code.count('<span class="cp-sr">No</span>') == 2
    assert '<td class="cp-us">£20</td><td>£45</td>' in code
    assert "<caption>Why choose Kinetic?: Kinetic compared with Big agencies</caption>" in code
    assert 'role="region"' in code and 'tabindex="0"' in code and "<script" not in code
    assert read(tmp_path, "comparison-preview.html").startswith("<!doctype html>")


def test_two_others_and_warning(s, tmp_path):
    rows = [{"label": "A <b>", "values": ["yes", "yes", "no"]}, {"label": "B", "values": ["yes", "yes", "no"]}]
    out = ask({"others": ["Agencies", "DIY"], "rows": rows, "note": "Typical UK prices.", "title": "Us vs them"}, s)
    assert "against Agencies and DIY with 2 rows" in out and "Careful" not in out
    rows[1]["values"] = ["no", "yes", "no"]
    out = ask({"others": ["Agencies", "DIY"], "rows": rows}, s)
    assert "Careful: Agencies gets more ticks than Kinetic" in out
    code = read(tmp_path)
    assert "A &lt;b&gt;" in code and "<b>" not in code.split("</style>")[1]


@pytest.mark.parametrize("args,msg", [
    ({"name": ""}, "business name"),
    ({"others": []}, "1 or 2 things"),
    ({"others": ["a", "b", "c"]}, "1 or 2 things"),
    ({"rows": ROWS[:1]}, "2 to 10 rows"),
    ({"rows": ROWS * 4}, "2 to 10 rows"),
    ({"rows": ["x", "y"]}, "a label and a value"),
    ({"rows": [{"label": "", "values": ["yes", "no"]}] * 2}, "a label, e.g."),
    ({"rows": [{"label": "A", "values": ["yes"]}] * 2}, "needs 2 values"),
    ({"rows": [{"label": "A", "values": ["y" * 50, "no"]}] * 2}, "under 40"),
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
    head, head_on, accent = re.search(
        r"--cp-head:(#[0-9a-fA-F]{6});--cp-head-on:(#[0-9a-fA-F]{6});--cp-accent:(#[0-9a-fA-F]{6})", code).groups()
    assert ratio(head, head_on) >= AA and ratio(accent, "#ffffff") >= AA


def test_registered():
    assert dv in tools.ABILITIES and [t["name"] for t in dv.tool_definitions()] == ["make_comparison_table"]
