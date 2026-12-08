import asyncio

import pytest

import design_products as dp
import tools
from config import Settings
from design_contrast import AA, ratio


def item(i, **kw):
    return {"name": f"Cake {i}", "price": "12.50", "photo": f"/img/c{i}.webp", **kw}


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def ask(args, settings):
    base = {"name": "Lebo's Bakery", "colour": "#c2410c", "products": [item(1), item(2)]}
    return asyncio.run(dp.run_tool("make_product_grid", {**base, **args}, settings))


def read(tmp_path, file="products.html"):
    return (tmp_path / "Kinetic Web Designs" / "Lebo's Bakery" / "web" / file).read_text(encoding="utf-8")


def test_full_grid(s, tmp_path):
    products = [item(1, was="£15", line="Moist red velvet", link="https://buy.stripe.com/abc", alt="Red velvet slice"),
                item(2, tag="new", price="£1,200"), item(3, tag="sold out"), item(4, was="10")]
    out = ask({"products": products, "intro": "Baked fresh daily.", "more_url": "/shop", "button": "Add"}, s)
    assert "with 4 products" in out and "made-up discounts" in out and "old price for Cake 4" in out
    code = read(tmp_path)
    assert '<h2 id="pg-title">Shop our favourites</h2>' in code and "Baked fresh daily." in code
    assert ('<a class="pg-link" href="https://buy.stripe.com/abc" target="_blank" rel="noopener">Cake 1</a>' in code)
    assert '£12.50 <s class="pg-was"><span class="pg-sr">was </span>£15</s>' in code
    assert code.count('class="pg-tag pg-sale"') == 1 and '<span class="pg-tag">New</span>' in code
    assert "£1,200" in code and 'alt="Red velvet slice"' in code and 'alt="Cake 2"' in code
    out_card = code.split('pg-card pg-is-out')[1].split("</li>")[0]
    assert "pg-soldout" in out_card and "<a " not in out_card and "pg-btn" not in out_card
    assert '<span class="pg-btn" aria-hidden="true">Add</span>' in code and 'href="#shop">Cake 2</a>' in code
    assert '<a href="/shop">See everything in the shop</a>' in code and "repeat(2, minmax(0, 1fr))" in code
    assert "<script" not in code and read(tmp_path, "products-preview.html").startswith("<!doctype html>")


@pytest.mark.parametrize("currency,text", [("ZAR", "R12.50"), ("USD", "$12.50"), ("AUD", "A$12.50")])
def test_currency(s, tmp_path, currency, text):
    ask({"currency": currency}, s)
    assert f'<p class="pg-price">{text}</p>' in read(tmp_path)


@pytest.mark.parametrize("n,cols", [(3, 3), (4, 2), (6, 3), (8, 4), (12, 4)])
def test_columns(s, tmp_path, n, cols):
    ask({"products": [item(i) for i in range(n)]}, s)
    assert f"repeat({cols}, minmax(0, 1fr))" in read(tmp_path)


@pytest.mark.parametrize("bad,msg", [
    ({"name": ""}, "business name"),
    ({"products": [item(1)]}, "2 to 12"),
    ({"products": [item(i) for i in range(13)]}, "2 to 12"),
    ({"products": [{"price": "1", "photo": "/a.jpg"}, item(2)]}, "needs a name"),
    ({"products": [item(1, price="lots"), item(2)]}, "as a number"),
    ({"products": [item(1, was="soon"), item(2)]}, "old price"),
    ({"products": [item(1, photo="javascript:x"), item(2)]}, "https://"),
    ({"products": [item(1, link="javascript:x"), item(2)]}, "isn't one I can use"),
    ({"products": [item(1, tag="hot"), item(2)]}, "Tag can be"),
    ({"products": [item(1, line="x" * 91), item(2)]}, "90 letters"),
    ({"currency": "JPY"}, "Currency can be"),
    ({"more_url": "ftp://x"}, "see all"),
])
def test_rejects(s, tmp_path, bad, msg):
    assert msg in ask(bad, s) and not (tmp_path / "Kinetic Web Designs" / "Lebo's Bakery").exists()


def test_escapes(s, tmp_path):
    ask({"products": [item(1, name="<b>Pie</b> & mash", line='"Hot"'), item(2)], "title": "<i>x</i>"}, s)
    code = read(tmp_path)
    assert "<b>" not in code and "<i>" not in code and "&lt;b&gt;Pie&lt;/b&gt; &amp; mash" in code
    assert "&quot;Hot&quot;" in code


@pytest.mark.parametrize("brand", ["#fde047", "#c2410c", "#111111", "#ffffff"])
def test_contrast(s, tmp_path, brand):
    ask({"colour": brand}, s)
    import re
    v = dict(re.findall(r"--pg-([a-z]+):(#[0-9a-f]{6})", read(tmp_path)))
    assert ratio(v["on"], v["btn"]) >= AA and ratio(v["accent"], "#ffffff") >= AA


def test_registered():
    assert dp in tools.ABILITIES and [t["name"] for t in dp.tool_definitions()] == ["make_product_grid"]
