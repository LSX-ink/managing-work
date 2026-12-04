import asyncio
import re

import pytest

import design_signup as ds
import tools
from config import Settings
from design_contrast import AA, ratio

ACTION = "https://lebo.us1.list-manage.com/subscribe/post?u=abc&id=123"


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def ask(args, settings):
    return asyncio.run(ds.run_tool("make_signup_section", {"name": "Lebo's Bakery", "colour": "#c2410c",
                                                           "action": ACTION, **args}, settings))


def read(tmp_path, file="signup.html"):
    return (tmp_path / "Kinetic Web Designs" / "Lebo's Bakery" / "web" / file).read_text(encoding="utf-8")


def test_full_mailchimp(s, tmp_path):
    out = ask({"service": "mailchimp", "headline": "Get 10% off your first cake", "line": "One email a month.",
               "ask_name": True, "privacy": "/privacy", "trap_field": "b_abc_123", "button": "Join"}, s)
    assert "band email sign-up box" in out and "privacy" not in out.split("check it.")[1]
    code = read(tmp_path)
    assert 'action="https://lebo.us1.list-manage.com/subscribe/post?u=abc&amp;id=123" method="post"' in code
    assert 'type="email" name="EMAIL" autocomplete="email"' in code and "required" in code
    assert 'name="FNAME" autocomplete="given-name"' in code and 'name="b_abc_123" tabindex="-1"' in code
    assert '<h2 id="su-title">Get 10% off your first cake</h2>' in code and "One email a month." in code
    assert "Unsubscribe any time." in code and '<a href="/privacy">privacy policy</a>' in code
    assert '<button class="su-btn" type="submit">Join</button>' in code and "<script" not in code
    assert read(tmp_path, "signup-preview.html").startswith("<!doctype html>")


def test_defaults_and_tips(s, tmp_path):
    out = ask({"service": "mailchimp"}, s)
    assert "privacy page link" in out and "what people get" in out and "b_..." in out
    code = read(tmp_path)
    assert "Join our mailing list" in code and "Sign me up" in code and 'name="website"' in code
    assert "given-name" not in code and "privacy policy" not in code


@pytest.mark.parametrize("service,field", [("brevo", "EMAIL"), ("mailerlite", "fields[email]"),
                                           ("buttondown", "email"), ("other", "email")])
def test_services(s, tmp_path, service, field):
    ask({"service": service, "style": "card"}, s)
    assert f'type="email" name="{field}"' in read(tmp_path) and 'class="signup card"' in read(tmp_path)


@pytest.mark.parametrize("bad,msg", [
    ({"name": ""}, "business name"),
    ({"action": "http://x.com"}, "https://"),
    ({"action": "javascript:alert(1)"}, "https://"),
    ({"style": "huge"}, "band"),
    ({"service": "aweber"}, "Service can be"),
    ({"email_field": 'x" onfocus="y'}, "email field"),
    ({"trap_field": "<b>"}, "spam trap"),
    ({"headline": "x" * 71}, "70 letters"),
    ({"line": "x" * 161}, "160 letters"),
    ({"privacy": "javascript:x"}, "privacy page"),
])
def test_rejects(s, tmp_path, bad, msg):
    assert msg in ask(bad, s) and not (tmp_path / "Kinetic Web Designs" / "Lebo's Bakery").exists()


def test_escapes(s, tmp_path):
    ask({"headline": "<b>Hi</b>", "line": 'A "B" & C'}, s)
    code = read(tmp_path)
    assert "<b>" not in code and "&lt;b&gt;Hi" in code and "A &quot;B&quot; &amp; C" in code
    assert "emails from Lebo&#x27;s Bakery" in code


@pytest.mark.parametrize("brand", ["#fde047", "#c2410c", "#111111", "#ffffff"])
@pytest.mark.parametrize("style", ["band", "card"])
def test_contrast(brand, style):
    c = ds.colours(brand, style)
    assert ratio(c["text"], c["bg"]) >= AA and ratio(c["soft"], c["bg"]) >= AA
    assert ratio(c["btn_text"], c["btn"]) >= AA


def test_registered():
    assert ds in tools.ABILITIES and [t["name"] for t in ds.tool_definitions()] == ["make_signup_section"]
