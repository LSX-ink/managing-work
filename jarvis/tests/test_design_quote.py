import asyncio
import re

import pytest

import design_quote as dq
import tools
from config import Settings

FS = "https://formspree.io/f/abcdwxyz"
KEY = "12345678-1234-1234-1234-123456789abc"


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def ask(args, settings):
    base = {"name": "Sipho Kitchens", "colour": "#0f766e", "action": FS}
    return asyncio.run(dq.run_tool("make_quote_form", {**base, **args}, settings))


def read(tmp_path, file="quote.html"):
    return (tmp_path / "Kinetic Web Designs" / "Sipho Kitchens" / "web" / file).read_text(encoding="utf-8")


def test_formspree_full(s, tmp_path):
    out = ask({"services": ["New kitchen", "Worktops", "New kitchen"], "budgets": ["Under £5,000", "£5,000+"],
               "privacy": "/privacy", "contact_by": ["phone", "whatsapp"], "phone_required": True}, s)
    assert "Formspree account" in out and "privacy page" not in out and "Add the business's services" not in out
    code = read(tmp_path)
    assert f'<form action="{FS}" method="POST">' in code
    assert 'name="_gotcha" class="qf-trap"' in code and 'name="_subject" value="New quote request for Sipho' in code
    assert 'type="email" autocomplete="email" required' in code
    assert 'id="qf-phone" name="phone" type="tel" autocomplete="tel" required inputmode="tel"' in code
    assert 'autocomplete="postal-code"' in code and "<label for=\"qf-postcode\">Postcode <span" in code
    assert code.count("<option>New kitchen</option>") == 1 and "<option>Worktops</option>" in code
    assert '<select id="qf-service" name="service" required>' in code
    assert '<select id="qf-budget" name="budget">' in code
    assert 'value="Phone" checked> Phone' in code and 'value="WhatsApp"> WhatsApp' in code
    assert '<a href="/privacy">privacy notice</a>' in code and ":user-invalid" in code and "<script" not in code
    assert '<textarea id="qf-message" name="message" required' in code
    assert read(tmp_path, "quote-preview.html").startswith("<!doctype html>")


def test_web3forms_netlify_other(s, tmp_path):
    out = ask({"service": "web3forms", "key": KEY, "action": "", "thanks": "/thanks", "postcode": False}, s)
    assert "Web3Forms key" in out and "privacy page link" in out and "Add the business's services" in out
    code = read(tmp_path)
    assert 'action="https://api.web3forms.com/submit"' in code and f'name="access_key" value="{KEY}"' in code
    assert 'name="botcheck"' in code and 'name="redirect" value="/thanks"' in code and "postal-code" not in code
    ask({"service": "netlify", "action": "", "thanks": "/thanks", "title": "Ask <us>"}, s)
    code = read(tmp_path)
    assert '<form name="quote" method="POST" data-netlify="true" netlify-honeypot="_gotcha" action="/thanks">' in code
    assert 'name="form-name" value="quote"' in code and "Ask &lt;us&gt;" in code
    ask({"service": "other", "action": "https://example.com/hook", "country": "ZA"}, s)
    code = read(tmp_path)
    assert '<form action="https://example.com/hook" method="POST">' in code and ">Postal code <span" in code


@pytest.mark.parametrize("args,msg", [
    ({"name": ""}, "business name"),
    ({"service": "google"}, "form service"),
    ({"action": "https://formspree.io/x"}, "Formspree form address"),
    ({"service": "web3forms", "key": "abc"}, "access key"),
    ({"service": "other", "action": "http://x.com"}, "starting https"),
    ({"thanks": "javascript:x"}, "thank-you page"),
    ({"privacy": "ftp://x"}, "privacy page"),
    ({"services": ["Only one"]}, "at least 2"),
    ({"services": [str(i) for i in range(11)]}, "up to 10"),
    ({"budgets": ["a"] * 7}, "up to 6"),
    ({"contact_by": ["Pigeon"]}, "ways to be contacted"),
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
        r"--qf-btn:(#[0-9a-fA-F]{6});--qf-btn-on:(#[0-9a-fA-F]{6});--qf-accent:(#[0-9a-fA-F]{6})", code).groups()
    assert ratio(btn, btn_on) >= AA and ratio(accent, "#ffffff") >= AA


def test_registered():
    assert dq in tools.ABILITIES and [t["name"] for t in dq.tool_definitions()] == ["make_quote_form"]
