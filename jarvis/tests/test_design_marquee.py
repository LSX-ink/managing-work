import asyncio
import re

import pytest

import design_marquee as mq
import tools
from config import Settings
from design_contrast import AA, ratio

WORDS = ["Skin fades", "Beard trims", "Hot towel shaves", "Kids cuts"]
LOGOS = [{"image": "https://example.com/a.svg", "name": "Acme Ltd"}, {"image": "/img/b.png", "name": "Bolt & Co"},
         {"image": "c.webp", "name": "Crate"}]


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def make(args, settings):
    return mq.run(settings, {"name": "Oak Barbers", "colour": "#b45309", "items": WORDS, **args})


def read(tmp_path, file="scrolling-strip.html"):
    return (tmp_path / "Kinetic Web Designs" / "Oak Barbers" / "web" / file).read_text(encoding="utf-8")


def test_words_strip(s, tmp_path):
    out = make({}, s)
    assert "with 4 items" in out and "glides left (normal, 80s a loop)" in out and "Pause button" in out
    code = read(tmp_path)
    first = re.search(r'<ul class="ms-words">(.*?)</ul>', code).group(1)
    assert first.count("<li>") == 4 and first.count('<li aria-hidden="true">') == 12
    copy = re.search(r'<ul class="ms-copy ms-words" aria-hidden="true">(.*?)</ul>', code).group(1)
    assert copy.count('<li aria-hidden="true">') == 16
    assert "animation:strip-oak-barbers-go 80s linear infinite normal" in code
    assert "to{transform:translateX(-50%)}" in code
    assert ":hover .ms-track,#strip-oak-barbers:focus-within .ms-track" in code
    assert 'aria-pressed="false" aria-label="Pause the scrolling strip"' in code
    assert "@media (prefers-reduced-motion:reduce)" in code and "li[aria-hidden]{display:none}" in code
    assert (tmp_path / "Kinetic Web Designs" / "Oak Barbers" / "web" / "scrolling-strip-preview.html").exists()


def test_long_list_not_repeated_and_speed(s, tmp_path):
    out = make({"items": [f"Item {i}" for i in range(16)], "speed": "fast", "direction": "right"}, s)
    assert "with 16 items" in out and "glides right (fast, 50s a loop)" in out
    code = read(tmp_path)
    first = re.search(r'<ul class="ms-words">(.*?)</ul>', code).group(1)
    assert first.count("<li>") == 16 and "aria-hidden" not in first
    assert "infinite reverse" in code


def test_logos(s, tmp_path):
    out = make({"kind": "logos", "items": LOGOS}, s)
    assert "with 3 logos" in out and "happy to be named" in out and "Put c.webp next to the page" in out
    code = read(tmp_path)
    assert 'aria-label="Some of the people we work with"' in code
    assert '<li><img src="/img/b.png" alt="Bolt &amp; Co" loading="lazy"' in code
    assert code.count('alt="Acme Ltd"') == 1 and "filter:grayscale(1)" in code
    assert "background:var(--ms-bg)" in code and "--ms-bg:#ffffff" in code


def test_band_contrast_fixed(s, tmp_path):
    make({"colour": "#fde68a"}, s)
    code = read(tmp_path)
    bg, ink = re.search(r"--ms-bg:(#[0-9a-f]{6});--ms-ink:(#[0-9a-f]{6})", code).groups()
    assert ratio(bg, ink) >= AA


def test_light_dot_contrast(s, tmp_path):
    make({"style": "light", "colour": "#fde68a"}, s)
    code = read(tmp_path)
    dot = re.search(r"--ms-dot:(#[0-9a-f]{6})", code).group(1)
    assert ratio(dot, "#ffffff") >= 3 and "--ms-bg:#ffffff;--ms-ink:#18181b" in code


def test_escaping(s, tmp_path):
    make({"items": ["<b>x</b>", "a", "b"], "label": '"><script>'}, s)
    code = read(tmp_path)
    assert "<b>x</b>" not in code and '"><script>' not in code and "&lt;b&gt;x&lt;/b&gt;" in code


@pytest.mark.parametrize("args,msg", [
    ({"name": ""}, "business name"),
    ({"kind": "pictures"}, "'words'"),
    ({"items": ["a", "b"]}, "3-20 items"),
    ({"items": ["a"] * 21}, "3-20 items"),
    ({"items": ["a", "", "c"]}, "Item 2 is empty"),
    ({"kind": "logos", "items": ["a", "b", "c"]}, "image and the company name"),
    ({"kind": "logos", "items": [{"image": "javascript:x", "name": "A"}] * 3}, "needs an image"),
    ({"kind": "logos", "items": [{"image": "/a.svg"}] * 3}, "company name"),
    ({"speed": "zoom"}, "speed"),
    ({"direction": "up"}, "direction"),
    ({"style": "neon"}, "style"),
])
def test_errors(s, args, msg):
    with pytest.raises(ValueError, match=msg):
        make(args, s)


def test_run_tool_returns_message(s):
    out = asyncio.run(mq.run_tool("make_scrolling_strip", {"name": "", "colour": "#000"}, s))
    assert "business name" in out


def test_registered():
    assert mq in tools.ABILITIES
    assert {t["name"] for t in mq.tool_definitions()} == mq.NAMES
