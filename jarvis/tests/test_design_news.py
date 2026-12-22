import asyncio
import datetime
import re

import pytest

import design_news as dn
import tools
from config import Settings

TODAY = datetime.date(2026, 12, 7)


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def ask(args, settings):
    base = {"name": "Sipho Kitchens", "colour": "#0f766e",
            "posts": [{"title": "Five worktop ideas", "link": "/blog/worktops", "date": "2026-11-20"}]}
    return asyncio.run(dn.run_tool("make_news_section", {**base, **args}, settings))


def read(tmp_path, file="news.html"):
    return (tmp_path / "Kinetic Web Designs" / "Sipho Kitchens" / "web" / file).read_text(encoding="utf-8")


def test_one_post(s, tmp_path):
    out = ask({}, s)
    assert "with 1 post, newest first" in out and "Add a photo" in out
    code = read(tmp_path)
    assert '<h2 id="nw-title">Latest news</h2>' in code
    assert '<h3><a href="/blog/worktops">Five worktop ideas</a></h3>' in code
    assert '<time datetime="2026-11-20">20 Nov 2026</time>' in code
    assert "<script" not in code and "nw-more" not in code.split("</style>")[1]
    assert read(tmp_path, "news-preview.html").startswith("<!doctype html>")


def test_sorted_newest_first_with_extras(s, tmp_path):
    posts = [
        {"title": "Old", "link": "https://x.com/old", "date": "2026-01-02"},
        {"title": "No date", "link": "/nd"},
        {"title": "New <b>", "link": "/new", "date": "2026-12-01", "summary": "Fresh & tasty.",
         "image": "/img/new.webp", "tag": "Tips", "minutes": 4},
    ]
    out = ask({"posts": posts, "all_link": "/blog", "title": "From the blog", "intro": "Ideas."}, s)
    assert "3 posts" in out and "Add a photo" not in out
    code = read(tmp_path)
    order = re.findall(r"<h3><a [^>]*>([^<]*)</a>", code)
    assert order == ["New &lt;b&gt;", "Old", "No date"]
    assert '<span class="nw-tag">Tips</span><time datetime="2026-12-01">1 Dec 2026</time> · 4 min read' in code
    assert 'src="/img/new.webp" alt="" loading="lazy"' in code and "Fresh &amp; tasty." in code
    assert '<a href="/blog">See all posts</a>' in code and "From the blog" in code and "Ideas." in code


def test_stale_warning(s):
    out = dn.run(s, {"name": "Sipho Kitchens", "colour": "#0f766e",
                     "posts": [{"title": "A", "link": "/a", "date": "2026-03-01"}]}, today=TODAY)
    assert "newest post is from 1 Mar 2026" in out
    out = dn.run(s, {"name": "Sipho Kitchens", "colour": "#0f766e",
                     "posts": [{"title": "A", "link": "/a", "date": "2026-11-01"}]}, today=TODAY)
    assert "newest post" not in out


@pytest.mark.parametrize("args,msg", [
    ({"name": ""}, "business name"),
    ({"posts": []}, "1 to 6 posts"),
    ({"posts": [{"title": "A", "link": "/a"}] * 7}, "1 to 6 posts"),
    ({"posts": ["just text"]}, "title and a link"),
    ({"posts": [{"title": "", "link": "/a"}]}, "a title"),
    ({"posts": [{"title": "A", "link": "javascript:alert(1)"}]}, "link as https"),
    ({"posts": [{"title": "A", "link": "http://x.com"}]}, "link as https"),
    ({"posts": [{"title": "A", "link": "/a", "image": "data:x"}]}, "photo as"),
    ({"posts": [{"title": "A", "link": "/a", "date": "7/12/2026"}]}, "year-month-day"),
    ({"posts": [{"title": "A", "link": "/a", "minutes": "five"}]}, "whole minutes"),
    ({"posts": [{"title": "A", "link": "/a", "summary": "x" * 221}]}, "under 220"),
    ({"all_link": "ftp://x"}, "see all posts"),
    ({"colour": "not a colour"}, ""),
])
def test_bad_input(s, args, msg):
    out = ask(args, s)
    assert msg in out and not out.startswith("Made")


@pytest.mark.parametrize("brand", ["#fde047", "#0f766e", "#111111", "#ffffff"])
def test_contrast(s, tmp_path, brand):
    from design_contrast import AA, ratio
    ask({"colour": brand}, s)
    code = read(tmp_path)
    accent = re.search(r"--nw-accent:(#[0-9a-fA-F]{6})", code).group(1)
    tag, tag_on = re.search(r"--nw-tag:(#[0-9a-fA-F]{6});--nw-tag-on:(#[0-9a-fA-F]{6})", code).groups()
    assert ratio(accent, "#ffffff") >= AA and ratio(tag, tag_on) >= AA


def test_registered():
    assert dn in tools.ABILITIES and [t["name"] for t in dn.tool_definitions()] == ["make_news_section"]
