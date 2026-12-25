import asyncio
import json
import re

import pytest

import design_giftcard as gc
import tools
from config import Settings
from design_contrast import AA, ratio

AMOUNTS = [{"amount": 25, "link": "https://buy.stripe.com/a25"},
           {"amount": "50", "link": "https://buy.stripe.com/a50"},
           {"amount": "£100", "link": "https://buy.stripe.com/a100"}]


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def make(args, settings):
    return gc.run(settings, {"name": "Oak Barbers", "colour": "#be123c", "amounts": AMOUNTS, **args})


def read(tmp_path, file="gift-vouchers.html"):
    return (tmp_path / "Kinetic Web Designs" / "Oak Barbers" / "web" / file).read_text(encoding="utf-8")


def ld(code):
    return json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', code, re.S).group(1))


def test_full_section(s, tmp_path):
    out = make({"other_amount_link": "/vouchers/custom", "message": "Perfect for birthdays."}, s)
    assert "3 amounts (£25, £50, £100)" in out and "It starts on £50." in out and "Other amount" not in out
    code = read(tmp_path)
    assert '<h2 id="gift-oak-barbers-h">Give the gift of Oak Barbers</h2>' in code
    assert '<p class="gv-line">Perfect for birthdays.</p>' in code
    assert ('<input type="radio" name="gift-oak-barbers-amt" value="1" data-show="£50" '
            'data-link="https://buy.stripe.com/a50" checked><a href="https://buy.stripe.com/a50">£50</a>') in code
    assert code.count('<input type="radio"') == 3 and code.count(" checked>") == 1
    assert '<output>£50</output>' in code and "<b>Oak Barbers</b>" in code
    assert '<a class="gv-buy" href="https://buy.stripe.com/a50">Buy voucher <span>£50</span></a>' in code
    assert '<a href="/vouchers/custom">Other amount</a>' in code
    assert "<li>Pick an amount</li>" in code and "Valid for 12 months from purchase." in code
    assert (tmp_path / "Kinetic Web Designs" / "Oak Barbers" / "web" / "gift-vouchers-preview.html").exists()


def test_schema(s, tmp_path):
    make({}, s)
    data = ld(read(tmp_path))
    assert data["@type"] == "Product" and data["name"] == "Oak Barbers gift voucher"
    assert [o["price"] for o in data["offers"]] == ["25.00", "50.00", "100.00"]
    assert {o["priceCurrency"] for o in data["offers"]} == {"GBP"}


def test_treat_and_currency(s, tmp_path):
    out = make({"currency": "zar", "amounts": [{"amount": "One free haircut", "link": "/pay/cut"},
                                               {"amount": 300.5, "link": "/pay/300"}]}, s)
    assert "One free haircut, R300.50" in out and "full https://" in out and "Other amount" in out
    code = read(tmp_path)
    assert 'data-show="R300.50"' in code and "offers" not in ld(code)


def test_no_js_and_script(s, tmp_path):
    make({}, s)
    code = read(tmp_path)
    assert "#gift-oak-barbers .gv-amts input{display:none}" in code
    assert "#gift-oak-barbers.gv-js .gv-buy{display:inline-block}" in code
    assert 'box.classList.add("gv-js")' in code and "buy.href = r.dataset.link" in code


def test_options(s, tmp_path):
    make({"heading": "Christmas vouchers", "button": "Get it", "steps": ["Pick", "Pay", ""], "valid_months": 0}, s)
    code = read(tmp_path)
    assert "Christmas vouchers</h2>" in code and ">Get it <span>" in code
    assert "<ol><li>Pick</li><li>Pay</li></ol>" in code and "Valid for" not in code and "gv-terms" not in code[-800:]


def test_contrast_fixed_for_pale_brand(s, tmp_path):
    make({"colour": "#fde68a"}, s)
    code = read(tmp_path)
    card, on, ink = re.search(r"--gv:(#[0-9a-f]{6});--gv-on:(#[0-9a-f]{6});--gv-ink:(#[0-9a-f]{6})", code).groups()
    assert ratio(card, on) >= AA and ratio(ink, "#ffffff") >= AA


def test_escaping(s, tmp_path):
    make({"name": "Oak Barbers", "message": "<script>x</script>",
          "amounts": [{"amount": '<b>"Treat"</b>', "link": "/pay"}]}, s)
    code = read(tmp_path)
    assert "<script>x" not in code and '<b>"Treat' not in code and "&lt;b&gt;&quot;Treat&quot;" in code


@pytest.mark.parametrize("args,msg", [
    ({"name": ""}, "business name"),
    ({"currency": "XYZ"}, "currency"),
    ({"amounts": []}, "1-6 voucher amounts"),
    ({"amounts": AMOUNTS * 3}, "6 amounts or fewer"),
    ({"amounts": ["25"]}, "amount and a link"),
    ({"amounts": [{"amount": 25}]}, "payment link"),
    ({"amounts": [{"amount": 25, "link": "javascript:alert(1)"}]}, "isn't a link"),
    ({"amounts": [{"amount": 0, "link": "/p"}]}, "between 1 and 10,000"),
    ({"amounts": [{"amount": True, "link": "/p"}]}, "number like 25"),
    ({"amounts": [{"amount": "", "link": "/p"}]}, "needs an amount"),
    ({"amounts": [{"amount": 25, "link": "/a"}, {"amount": "25", "link": "/b"}]}, "same amount"),
    ({"other_amount_link": "nope"}, "isn't a link"),
    ({"valid_months": 99}, "1 to 60"),
])
def test_errors(s, args, msg):
    with pytest.raises(ValueError, match=msg):
        make(args, s)


def test_run_tool_returns_message(s):
    out = asyncio.run(gc.run_tool("make_gift_voucher_section", {"name": "", "colour": "#000"}, s))
    assert "business name" in out


def test_registered():
    assert gc in tools.ABILITIES
    assert {t["name"] for t in gc.tool_definitions()} == gc.NAMES
