import asyncio
import re

import pytest

import design_quickbar as dq
import tools
from config import Settings


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def ask(args, settings):
    base = {"name": "Sipho Kitchens", "colour": "#0f766e", "phone": "0121 496 0000"}
    return asyncio.run(dq.run_tool("make_quick_bar", {**base, **args}, settings))


def read(tmp_path, file="quickbar.html"):
    return (tmp_path / "Kinetic Web Designs" / "Sipho Kitchens" / "web" / file).read_text(encoding="utf-8")


def test_three_buttons(s, tmp_path):
    out = ask({"whatsapp": "same", "whatsapp_message": "Hi, I'd like a quote", "book": "/book"}, s)
    assert "(Call, WhatsApp, Book)" in out and "floating buttons on laptops" in out and "starter" not in out
    code = read(tmp_path)
    assert '<a class="qb-main" href="tel:+441214960000">' in code
    assert 'href="https://wa.me/441214960000?text=Hi%2C%20I%27d%20like%20a%20quote"' in code
    assert '<a class="qb-alt" href="/book">' in code and code.count("<svg") == 3
    assert '<nav class="quickbar qb-3" aria-label="Quick contact"' in code and "<script" not in code
    assert "env(safe-area-inset-bottom)" in code and "prefers-reduced-motion" in code and "@media print" in code
    assert ".quickbar { left: auto; right: 1.25rem" in code
    prev = read(tmp_path, "quickbar-preview.html")
    assert prev.startswith("<!doctype html>") and "viewport-fit=cover" in prev


def test_order_email_and_phone_only(s, tmp_path):
    out = ask({"email": "hi@sipho.co.uk", "book": "https://cal.com/sipho", "book_label": "Get a quote",
               "order": ["book"], "laptop": False}, s)
    assert "(Get a quote, Call, Email)" in out and "bottom bar on phones only" in out
    code = read(tmp_path)
    assert code.index("Get a quote") < code.index("tel:") < code.index("mailto:hi@sipho.co.uk")
    assert '<a class="qb-main" href="https://cal.com/sipho">' in code
    assert ".quickbar { display: none; }" in code and 'class="quickbar qb-3"' in code
    out = ask({"whatsapp": "+27 82 555 1234", "phone": "", "country": "ZA"}, s)
    assert "(WhatsApp)" in out and "starter message" in out
    assert 'href="https://wa.me/27825551234"' in read(tmp_path)


@pytest.mark.parametrize("args,msg", [
    ({"name": ""}, "business name"),
    ({"phone": ""}, "1 to 3 ways"),
    ({"whatsapp": "same", "book": "/b", "email": "a@b.co"}, "1 to 3 ways"),
    ({"phone": "", "whatsapp": "same"}, "WhatsApp number"),
    ({"phone": "12"}, "too short"),
    ({"book": "javascript:x"}, "booking link"),
    ({"email": "nope"}, "email address"),
    ({"order": ["email"]}, "only use the ways"),
    ({"country": "XX"}, "country"),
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
        r"--qb-btn:(#[0-9a-fA-F]{6});--qb-btn-on:(#[0-9a-fA-F]{6});--qb-accent:(#[0-9a-fA-F]{6})", code).groups()
    assert ratio(btn, btn_on) >= AA and ratio(accent, "#ffffff") >= AA


def test_registered():
    assert dq in tools.ABILITIES and [t["name"] for t in dq.tool_definitions()] == ["make_quick_bar"]
