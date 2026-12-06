import asyncio
import html
import re

import pytest

import design_video as dv
import tools
from config import Settings

YT = "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=10s"


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def ask(args, settings):
    base = {"name": "Sipho Kitchens", "colour": "#0f766e", "videos": [{"url": YT, "title": "A kitchen in a day"}]}
    return asyncio.run(dv.run_tool("make_video_section", {**base, **args}, settings))


def read(tmp_path, file="video.html"):
    return (tmp_path / "Kinetic Web Designs" / "Sipho Kitchens" / "web" / file).read_text(encoding="utf-8")


@pytest.mark.parametrize("url,vid,upright", [
    ("https://youtu.be/dQw4w9WgXcQ", "dQw4w9WgXcQ", False),
    ("https://www.youtube.com/shorts/abcdefghijk", "abcdefghijk", True),
    ("https://m.youtube.com/watch?feature=share&v=dQw4w9WgXcQ", "dQw4w9WgXcQ", False),
    ("https://youtube.com/embed/dQw4w9WgXcQ?si=x", "dQw4w9WgXcQ", False),
])
def test_parse_youtube(url, vid, upright):
    v = dv.parse(url)
    assert v["service"] == "youtube" and v["id"] == vid and v["upright"] is upright
    assert v["player"] == f"https://www.youtube-nocookie.com/embed/{vid}?autoplay=1&rel=0"


def test_parse_vimeo_and_bad():
    v = dv.parse("https://vimeo.com/123456789")
    assert v["player"] == "https://player.vimeo.com/video/123456789?autoplay=1&dnt=1" and v["thumb"] == ""
    for bad in ("http://youtu.be/dQw4w9WgXcQ", "https://evil.com/watch?v=dQw4w9WgXcQ", "javascript:alert(1)"):
        with pytest.raises(ValueError):
            dv.parse(bad)


def test_one_youtube(s, tmp_path):
    out = ask({"intro": "Watch a full fit."}, s)
    assert "with 1 video" in out and "no YouTube cookies" in out and "transcript" in out
    code = read(tmp_path)
    assert '<h2 id="vd-title">See us at work</h2>' in code and "Watch a full fit." in code
    player = "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ?autoplay=1&amp;rel=0"
    assert f'<iframe title="A kitchen in a day" src="{player}"' in code
    assert 'loading="lazy"' in code and "aspect-ratio:16 / 9" in code and "<script" not in code
    doc = html.unescape(re.search(r'srcdoc="([^"]*)"', code).group(1))
    assert '<img src="https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg" alt="">' in doc
    assert 'aria-label="Play video: A kitchen in a day"' in doc and "youtube-nocookie.com/embed/dQw4w9WgXcQ" in doc
    assert "<script" not in doc and read(tmp_path, "video-preview.html").startswith("<!doctype html>")


def test_mixed_videos(s, tmp_path):
    vids = [{"url": "https://www.youtube.com/shorts/abcdefghijk", "title": "Quick tip", "caption": "60 seconds"},
            {"url": "https://vimeo.com/123456789", "title": "Showreel", "poster": "/img/reel.webp",
             "transcript": "/transcript"}]
    out = ask({"videos": vids, "title": "Watch"}, s)
    assert "with 2 videos" in out and "transcript link" not in out
    code = read(tmp_path)
    assert 'class="vd-item vd-upright"' in code and "aspect-ratio:9 / 16" in code
    assert "<figcaption>60 seconds</figcaption>" in code
    assert '<figcaption><a href="/transcript">Read the transcript</a></figcaption>' in code
    assert "player.vimeo.com/video/123456789?autoplay=1&amp;dnt=1" in code and "/img/reel.webp" in code


@pytest.mark.parametrize("bad,msg", [
    ({"name": ""}, "business name"),
    ({"videos": []}, "1 to 3"),
    ({"videos": [{"url": YT, "title": "x"}] * 4}, "1 to 3"),
    ({"videos": [{"url": "https://tiktok.com/x", "title": "x"}]}, "YouTube or Vimeo"),
    ({"videos": [{"url": YT}]}, "short title"),
    ({"videos": [{"url": "https://vimeo.com/123456789", "title": "x"}]}, "poster"),
    ({"videos": [{"url": YT, "title": "x", "poster": "javascript:x"}]}, "poster as"),
    ({"videos": [{"url": YT, "title": "x", "transcript": "ftp://x"}]}, "transcript as"),
    ({"videos": [{"url": YT, "title": "x", "caption": "x" * 121}]}, "120 letters"),
])
def test_rejects(s, tmp_path, bad, msg):
    assert msg in ask(bad, s) and not (tmp_path / "Kinetic Web Designs" / "Sipho Kitchens").exists()


def test_escapes(s, tmp_path):
    ask({"videos": [{"url": YT, "title": '"><script>x</script>', "caption": "A & B"}], "intro": "<b>hi</b>"}, s)
    code = read(tmp_path)
    assert "<script>" not in code and "<b>" not in code and "A &amp; B" in code
    doc = html.unescape(re.search(r'srcdoc="([^"]*)"', code).group(1))
    assert "<script>" not in doc and "&lt;script&gt;" in doc


def test_string_video(s, tmp_path):
    assert "Give video 1 a short title" in ask({"videos": YT}, s)


def test_registered():
    assert dv in tools.ABILITIES and [t["name"] for t in dv.tool_definitions()] == ["make_video_section"]
