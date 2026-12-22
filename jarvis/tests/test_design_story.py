import asyncio

import pytest

import design_story as ds
import tools
from config import Settings

MILESTONES = [
    {"year": "2015", "title": "One van, one ladder", "text": "Sam starts out fixing roofs around Leeds."},
    {"year": "2019", "title": "Our first yard", "image": "/img/yard.jpg", "alt": "The new yard with three vans"},
    {"year": "2024", "title": "A team of 12", "text": "Now covering all of West Yorkshire."},
]


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def make(args, settings):
    return ds.run(settings, {"name": "Top Roofs", "colour": "#7c2d12", "milestones": MILESTONES, **args})


def read(tmp_path, file="story.html"):
    return (tmp_path / "Kinetic Web Designs" / "Top Roofs" / "web" / file).read_text(encoding="utf-8")


def test_full_timeline(s, tmp_path):
    out = make({"intro": "Ten years of keeping Leeds dry."}, s)
    assert "'Our story' timeline for Top Roofs with 3 milestones (2015 to 2024)" in out
    assert "backwards" not in out and "Add a photo" not in out
    code = read(tmp_path)
    assert '<h2 id="story-title">Our story</h2>' in code and "Ten years of keeping Leeds dry." in code
    assert code.count('<li class="st-item st-l">') == 2 and code.count('<li class="st-item st-r">') == 1
    assert '<p class="st-when">2024 <span class="st-now">Today</span></p>' in code
    assert code.count("st-now\">Today") == 1 and '<p class="st-when">2015</p>' in code
    assert '<img src="/img/yard.jpg" alt="The new yard with three vans" loading="lazy"' in code
    assert "<ol>" in code and "<script" not in code
    assert "animation-timeline: view()" in code and "prefers-reduced-motion: no-preference" in code
    prev = read(tmp_path, "story-preview.html")
    assert prev.startswith("<!doctype html>") and "<title>Top Roofs | Our story</title>" in prev


def test_tips_today_off_and_title(s, tmp_path):
    ms = [{"year": "2020", "title": "B"}, {"when": "May 2018", "title": "A"}]
    out = make({"milestones": ms, "today": False, "title": "How we grew"}, s)
    assert "backwards" in out and "Add a photo" in out and "(2020 to May 2018)" in out
    code = read(tmp_path)
    assert "st-now\">" not in code and '<h2 id="story-title">How we grew</h2>' in code
    assert "st-intro" not in code.split("</style>")[1]


def test_escaping(s, tmp_path):
    make({"milestones": [{"year": "<b>1</b>", "title": "Tom & Jerry's"}, {"year": "2", "title": "\"x\""}]}, s)
    code = read(tmp_path)
    assert "&lt;b&gt;1&lt;/b&gt;" in code and "Tom &amp; Jerry&#x27;s" in code and "<b>1" not in code


def test_pale_brand_fixed(s, tmp_path):
    make({"colour": "#fde047"}, s)
    assert "--st-accent:#fde047" not in read(tmp_path)


@pytest.mark.parametrize("args,msg", [
    ({"name": ""}, "business name"),
    ({"milestones": MILESTONES[:1]}, "2 to 12"),
    ({"milestones": MILESTONES * 5}, "2 to 12"),
    ({"milestones": "2015"}, "2 to 12"),
    ({"milestones": [MILESTONES[0], "x"]}, "Milestone 2"),
    ({"milestones": [MILESTONES[0], {"title": "x"}]}, "year"),
    ({"milestones": [MILESTONES[0], {"year": "2020"}]}, "title"),
    ({"milestones": [MILESTONES[0], {"year": "2020", "title": "x", "image": "javascript:x"}]}, "photo"),
    ({"milestones": [MILESTONES[0], {"year": "2020", "title": "x", "image": "/a.jpg"}]}, "alt"),
    ({"colour": "nope"}, "colour"),
])
def test_errors(s, args, msg):
    with pytest.raises(ValueError) as e:
        make(args, s)
    assert msg in str(e.value)


def test_run_tool_returns_message(s):
    out = asyncio.run(ds.run_tool("make_story_timeline", {"name": "X", "colour": "#000", "milestones": []}, s))
    assert "2 to 12" in out


def test_registered():
    assert ds in tools.ABILITIES and [t["name"] for t in ds.tool_definitions()] == ["make_story_timeline"]
