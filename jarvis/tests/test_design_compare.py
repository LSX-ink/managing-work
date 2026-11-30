import asyncio

import pytest

import design_compare as dc
import tools
from config import Settings

PAIR = {"before": "/img/hall-before.webp", "after": "/img/hall-after.webp", "alt": "the hallway",
        "caption": "Hallway repaint"}


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def ask(args, settings):
    return asyncio.run(dc.run_tool("make_before_after", {"name": "Sipho Decorating", "colour": "#0f766e",
                                                         "pairs": [PAIR], **args}, settings))


def read(tmp_path, file="compare.html"):
    return (tmp_path / "Kinetic Web Designs" / "Sipho Decorating" / "web" / file).read_text(encoding="utf-8")


def test_one_pair(s, tmp_path):
    out = ask({"intro": "Real jobs from this year."}, s)
    assert "before and after section for Sipho Decorating with 1 pair" in out and "same spot" in out
    code = read(tmp_path)
    assert '<h2 id="ba-title">Before and after</h2>' in code and "Real jobs from this year." in code
    assert 'alt="Before: the hallway"' in code and 'alt="After: the hallway"' in code
    assert 'type="range" min="0" max="100" value="50"' in code
    assert 'aria-label="Show more of the before photo (Hallway repaint)"' in code
    assert "<figcaption>Hallway repaint</figcaption>" in code and 'width="1200" height="900"' in code
    assert "repeat(1, minmax(0, 1fr))" in code and "<script" not in code
    # before photo is drawn on top so the slider uncovers the after photo
    assert code.index('class="ba-after"') < code.index('class="ba-before"')
    assert read(tmp_path, "compare-preview.html").startswith("<!doctype html>")


@pytest.mark.parametrize("n,cols", [(2, 2), (3, 3), (4, 2), (6, 3)])
def test_columns(s, tmp_path, n, cols):
    pairs = [{**PAIR, "before": f"/b{i}.jpg", "after": f"/a{i}.jpg", "caption": ""} for i in range(n)]
    assert f"with {n} pairs" in ask({"pairs": pairs, "shape": "square"}, s)
    code = read(tmp_path)
    assert f"repeat({cols}, minmax(0, 1fr))" in code and code.count('class="ba-range"') == n
    assert 'id="ba-1"' in code and f'id="ba-{n}"' in code and "aspect-ratio: 1 / 1" in code
    assert "<figcaption>" not in code


@pytest.mark.parametrize("bad,msg", [
    ({"name": ""}, "business name"),
    ({"pairs": []}, "1 to 6"),
    ({"pairs": [PAIR] * 7}, "1 to 6"),
    ({"pairs": ["x"]}, "before photo and an after photo"),
    ({"pairs": [{"before": "/a.jpg"}]}, "both"),
    ({"pairs": [{**PAIR, "before": "javascript:alert(1)"}]}, "https://"),
    ({"pairs": [{**PAIR, "after": PAIR["before"]}]}, "same photo twice"),
    ({"pairs": [{"before": "/a.jpg", "after": "/b.jpg"}]}, "alt"),
    ({"pairs": [{**PAIR, "caption": "x" * 81}]}, "80 letters"),
    ({"shape": "round"}, "Shape can be"),
    ({"colour": "nope"}, ""),
])
def test_rejects(s, tmp_path, bad, msg):
    out = ask(bad, s)
    assert msg in out and not (tmp_path / "Kinetic Web Designs" / "Sipho Decorating").exists()


def test_escapes(s, tmp_path):
    ask({"title": '<b>"Wow"</b>', "pairs": [{**PAIR, "alt": 'hall "old" <x>', "caption": "A & B"}]}, s)
    code = read(tmp_path)
    assert "<b>" not in code and "&lt;b&gt;" in code and 'hall &quot;old&quot; &lt;x&gt;' in code
    assert "A &amp; B" in code


def test_light_brand_line_contrast(s, tmp_path):
    ask({"colour": "#fde047"}, s)
    assert "--ba-line:" in read(tmp_path)


def test_registered():
    assert dc in tools.ABILITIES and [t["name"] for t in dc.tool_definitions()] == ["make_before_after"]
