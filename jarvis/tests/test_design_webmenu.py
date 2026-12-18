import asyncio
import json
import re

import pytest

import design_webmenu as dw
import tools
from config import Settings

SECS = [{"title": "Breakfast", "note": "Served until 11:30am", "items": [
            {"name": "Full English", "price": 9.5, "description": "Eggs, bacon, beans & toast.", "tags": ["popular"]},
            {"name": "Avocado toast", "price": "£7", "tags": ["vegan", "v", "gf"]}]},
        {"title": "Drinks", "items": [{"name": "Flat white", "price": 3.2}, {"name": "Fish", "price": "Market price",
                                                                            "tags": ["spicy"]}]}]


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def ask(args, settings):
    base = {"name": "Mama's Kitchen", "colour": "#c2410c", "sections": SECS}
    return asyncio.run(dw.run_tool("make_menu_section", {**base, **args}, settings))


def read(tmp_path, file="menu.html"):
    return (tmp_path / "Kinetic Web Designs" / "Mama's Kitchen" / "web" / file).read_text(encoding="utf-8")


def test_price_text():
    assert dw.price_text(9.5, "£") == "£9.50" and dw.price_text(12, "£") == "£12"
    assert dw.price_text("£7", "£") == "£7" and dw.price_text("R 45.5", "R") == "R45.50"
    assert dw.price_text("Market price", "£") == "Market price"
    for bad in (True, -1, "", "x" * 21):
        with pytest.raises(ValueError):
            dw.price_text(bad, "£")


def test_full_menu(s, tmp_path):
    out = ask({"intro": "Home cooking."}, s)
    assert "2 sections and 4 dishes" in out and "Check every price" in out and "Add labels" not in out
    code = read(tmp_path)
    assert '<a href="#mn-breakfast">Breakfast</a>' in code and 'id="mn-drinks"' in code
    assert '<span class="mn-name">Full English</span>' in code and '<span class="mn-price">£9.50</span>' in code
    assert "Eggs, bacon, beans &amp; toast." in code and "Served until 11:30am" in code
    assert 'title="Vegan">VG<span class="mn-sr"> (Vegan)</span>' in code and 'title="Vegetarian"' not in code
    assert '<span class="mn-price">Market price</span>' in code
    assert "<strong>Allergies:</strong> Please tell us about any allergies" in code
    assert "</span> Gluten free</li>" in code and "Dairy free" not in code
    data = json.loads(re.search(r'ld\+json">(.*?)</script>', code, re.S).group(1))
    first = data["hasMenuSection"][0]["hasMenuItem"]
    assert first[0]["offers"] == {"@type": "Offer", "price": "9.50", "priceCurrency": "GBP"}
    assert first[1]["suitableForDiet"] == ["https://schema.org/VeganDiet", "https://schema.org/GlutenFreeDiet"]
    assert "offers" not in data["hasMenuSection"][1]["hasMenuItem"][1] and "<script" in code
    assert read(tmp_path, "menu-preview.html").startswith("<!doctype html>")


def test_one_section_no_nav_and_dupe_titles(s, tmp_path):
    out = ask({"sections": [{"title": "Mains", "items": [{"name": "Stew <b>", "price": 12}]}], "currency": "ZAR",
               "allergy": "Ask us about allergens."}, s)
    assert "1 section and 1 dish" in out and "Add labels" in out
    code = read(tmp_path)
    assert "mn-nav" not in code.split("</style>")[1] and "R12" in code and "Stew &lt;b&gt;" in code
    assert "Ask us about allergens." in code and "\\u003cb>" in code
    ask({"sections": [{"title": "Mains", "items": [{"name": "A", "price": 1}]},
                      {"title": "Mains", "items": [{"name": "B", "price": 2}]}]}, s)
    code = read(tmp_path)
    assert 'id="mn-mains"' in code and 'id="mn-mains-2"' in code


@pytest.mark.parametrize("args,msg", [
    ({"name": ""}, "business name"),
    ({"sections": []}, "1 to 8 menu sections"),
    ({"sections": [{"title": "A", "items": [{"name": "x", "price": 1}]}] * 9}, "1 to 8 menu sections"),
    ({"sections": ["x"]}, "title and its dishes"),
    ({"sections": [{"title": "", "items": [{"name": "x", "price": 1}]}]}, "a title"),
    ({"sections": [{"title": "A", "items": []}]}, "1 to 20 dishes"),
    ({"sections": [{"title": "A", "items": [{"name": "", "price": 1}]}]}, "a name and a price"),
    ({"sections": [{"title": "A", "items": [{"name": "x", "price": ""}]}]}, "needs a price"),
    ({"sections": [{"title": "A", "items": [{"name": "x", "price": 1, "tags": ["keto"]}]}]}, "label I know"),
    ({"sections": [{"title": "A", "items": [{"name": "x", "price": 1, "description": "d" * 141}]}]}, "under 140"),
    ({"currency": "BTC"}, "currency"),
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
        r"--mn-btn:(#[0-9a-fA-F]{6});--mn-btn-on:(#[0-9a-fA-F]{6});--mn-accent:(#[0-9a-fA-F]{6})", code).groups()
    assert ratio(btn, btn_on) >= AA and ratio(accent, "#ffffff") >= AA
    for fg, bg in (("#166534", "#dcfce7"), ("#92400e", "#fef3c7"), ("#991b1b", "#fee2e2"), ("#3f3f46", "#f4f4f5")):
        assert ratio(fg, bg) >= AA


def test_registered():
    assert dw in tools.ABILITIES and [t["name"] for t in dw.tool_definitions()] == ["make_menu_section"]
