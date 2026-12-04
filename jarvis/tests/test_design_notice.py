import asyncio

import pytest

import design_notice as dn
import tools
from config import Settings
from design_contrast import AA, ratio

MSG = {"text": "Free delivery on orders over £30", "link": "/shop", "link_text": "Shop now"}


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def ask(args, settings):
    return asyncio.run(dn.run_tool("make_announcement_bar", {"name": "Lebo's Bakery", "colour": "#c2410c",
                                                             "messages": [MSG], **args}, settings))


def read(tmp_path, file="notice.html"):
    return (tmp_path / "Kinetic Web Designs" / "Lebo's Bakery" / "web" / file).read_text(encoding="utf-8")


def test_one_message(s, tmp_path):
    out = ask({}, s)
    assert "brand announcement bar" in out and "take turns" not in out and "Take it down" in out
    code = read(tmp_path)
    assert '<p class="an-msg">Free delivery on orders over £30 <a href="/shop">Shop now</a></p>' in code
    assert 'role="region" aria-label="Announcement"' in code and "an-turn" not in code
    assert 'type="checkbox" id="an-close" aria-label="Close announcement"' in code
    assert '<label class="an-x" for="an-close"' in code and "<script" not in code
    assert read(tmp_path, "notice-preview.html").startswith("<!doctype html>")


def test_rotating_messages(s, tmp_path):
    msgs = [MSG, "Closed 25-26 December", {"text": "New winter menu", "link": "https://x.com/menu"}]
    out = ask({"messages": msgs, "style": "dark", "closable": False}, s)
    assert "3 messages take turns every 5 seconds" in out
    code = read(tmp_path)
    assert "animation: an-turn 15s linear infinite" in code and "animation-delay: 10s" in code
    assert "prefers-reduced-motion: no-preference" in code and "animation-play-state: paused" in code
    assert "Find out more</a>" in code and "an-close" not in code and "--an-bg:#18181b" in code


def test_single_string(s, tmp_path):
    ask({"messages": "Open late on Fridays", "style": "soft"}, s)
    assert '<p class="an-msg">Open late on Fridays</p>' in read(tmp_path)


@pytest.mark.parametrize("bad,msg", [
    ({"name": ""}, "business name"),
    ({"messages": []}, "1 to 3"),
    ({"messages": [MSG] * 4}, "1 to 3"),
    ({"messages": [{"text": ""}]}, "no words"),
    ({"messages": ["x" * 91]}, "90 letters"),
    ({"messages": [{"text": "Hi", "link": "javascript:alert(1)"}]}, "isn't one I can use"),
    ({"style": "neon"}, "Style can be"),
])
def test_rejects(s, tmp_path, bad, msg):
    assert msg in ask(bad, s) and not (tmp_path / "Kinetic Web Designs" / "Lebo's Bakery").exists()


def test_escapes(s, tmp_path):
    ask({"messages": [{"text": "<b>Sale</b> & more", "link": "/a?b=1&c=2", "link_text": '"Go"'}]}, s)
    code = read(tmp_path)
    assert "<b>" not in code and "&lt;b&gt;Sale&lt;/b&gt; &amp; more" in code
    assert 'href="/a?b=1&amp;c=2">&quot;Go&quot;</a>' in code


@pytest.mark.parametrize("brand", ["#fde047", "#c2410c", "#111111", "#ffffff"])
@pytest.mark.parametrize("style", ["brand", "dark", "soft"])
def test_contrast(brand, style):
    c = dn.colours(brand, style)
    assert ratio(c["text"], c["bg"]) >= AA


def test_keyframes_shares():
    assert dn.keyframes(1) == "" and "50.00%, 96.00%" in dn.keyframes(2) and "33.33%, 96.00%" in dn.keyframes(3)


def test_registered():
    assert dn in tools.ABILITIES and [t["name"] for t in dn.tool_definitions()] == ["make_announcement_bar"]
