import asyncio
import json
import re

import pytest

import design_pricelist as pl
import tools
from config import Settings
from design_contrast import AA, ratio

GROUPS = [{"title": "Cuts", "intro": "All cuts include a wash.", "services": [
              {"name": "Skin fade", "price": 22, "minutes": 45, "book": "https://book.example.com/fade"},
              {"name": "Long hair", "price": "35", "from": True, "minutes": 90, "note": "Depends on length"}]},
          {"title": "Extras", "services": [{"name": "Hot towel", "price": 7.5},
                                           {"name": "Hair design", "price": "Ask us", "from": True}]}]


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def make(args, settings):
    return pl.run(settings, {"name": "Oak Barbers", "colour": "#7c3aed", "groups": GROUPS, **args})


def read(tmp_path, file="price-list.html"):
    return (tmp_path / "Kinetic Web Designs" / "Oak Barbers" / "web" / file).read_text(encoding="utf-8")


def test_price_list(s, tmp_path):
    out = make({"book_link": "/book", "note": "Prices may vary."}, s)
    assert "with 4 services in 2 groups" in out and "Hair design shows words instead of a price" in out
    code = read(tmp_path)
    assert code.count('class="pl-group"') == 2 and "All cuts include a wash." in code
    assert '<span class="pl-price">£22</span>' in code and '<span class="pl-price">from £35</span>' in code
    assert '<span class="pl-price">£7.50</span>' in code and '<span class="pl-price">Ask us</span>' in code
    assert "45 min" in code and "1 hr 30 min · Depends on length" in code
    assert 'href="https://book.example.com/fade">Book<span class="pl-sr"> Skin fade</span></a>' in code
    assert '<a href="/book">Book an appointment</a>' in code and "Prices may vary." in code
    data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', code).group(1))
    assert data["@type"] == "OfferCatalog" and len(data["itemListElement"]) == 3
    first, second = data["itemListElement"][:2]
    assert first["price"] == 22 and first["itemOffered"]["category"] == "Cuts"
    assert second["priceSpecification"]["minPrice"] == 35 and "price" not in second
    assert (tmp_path / "Kinetic Web Designs" / "Oak Barbers" / "web" / "price-list-preview.html").exists()


def test_no_extras(s, tmp_path):
    out = make({"groups": [{"title": "Cuts", "services": [{"name": "Trim", "price": 10}]}]}, s)
    assert "with 1 service in 1 group" in out and "words instead" not in out
    code = read(tmp_path)
    assert "pl-cta" not in code.split("</style>")[1] and "pl-meta" not in code.split("</style>")[1]


def test_currency_and_contrast(s, tmp_path):
    make({"currency": "usd", "colour": "#fde047"}, s)
    code = read(tmp_path)
    assert "$22" in code and '"priceCurrency": "USD"' in code
    btn, on, acc = re.search(r"--pl-brand:(#\w{6});--pl-on:(#\w{6});--pl-accent:(#\w{6})", code).groups()
    assert ratio(btn, on) >= AA and ratio(acc, "#ffffff") >= AA


def test_duration():
    assert pl.duration(60) == ("1 hr", "PT1H") and pl.duration("20") == ("20 min", "PT20M")
    assert pl.duration(None) == ("", "")


def test_escaping(s, tmp_path):
    make({"title": "<img src=x>", "groups": [{"title": "</script>", "services": [{"name": "<b>", "price": 1}]}]}, s)
    code = read(tmp_path)
    assert "<img src=x>" not in code and "<b>" not in code and code.count("</script>") == 1


@pytest.mark.parametrize("args,msg", [
    ({"name": ""}, "business name"),
    ({"currency": "XYZ"}, "currency"),
    ({"groups": []}, "1-8 groups"),
    ({"groups": [{"title": "", "services": [{"name": "a", "price": 1}]}]}, "needs a title"),
    ({"groups": [{"title": "A", "services": []}]}, "1-25 services"),
    ({"groups": [{"title": "A", "services": [{"price": 1}]}]}, "needs a name"),
    ({"groups": [{"title": "A", "services": [{"name": "Cut"}]}]}, "needs a price"),
    ({"groups": [{"title": "A", "services": [{"name": "Cut", "price": -1}]}]}, "0 or more"),
    ({"groups": [{"title": "A", "services": [{"name": "Cut", "price": 1, "minutes": "soon"}]}]}, "minutes"),
    ({"groups": [{"title": "A", "services": [{"name": "Cut", "price": 1, "minutes": 2}]}]}, "between 5"),
    ({"book_link": "javascript:x"}, "isn't a link"),
])
def test_errors(s, args, msg):
    with pytest.raises(ValueError, match=msg):
        make(args, s)


def test_run_tool_returns_message(s):
    assert "business name" in asyncio.run(pl.run_tool("make_price_list", {"name": "", "colour": "#000"}, s))


def test_registered():
    assert pl in tools.ABILITIES
    assert {t["name"] for t in pl.tool_definitions()} == pl.NAMES
