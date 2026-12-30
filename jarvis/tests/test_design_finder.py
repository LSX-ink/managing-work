import asyncio
import json
import re

import pytest

import design_finder as sf
import tools
from config import Settings
from design_contrast import AA, ratio

SERVICES = [{"name": "Full valet", "blurb": "Inside and out.", "link": "https://book.example.com/valet"},
            {"name": "Mini valet", "link": "/book"},
            {"name": "Ceramic coat", "button": "Get a quote"}]
QUESTIONS = [{"question": "How dirty is it?", "answers": [{"text": "Very", "points_to": ["Full valet"]},
                                                         {"text": "A bit", "points_to": "Mini valet"}]},
             {"question": "Want long-lasting shine?", "answers": [{"text": "Yes", "points_to": ["ceramic coat"]},
                                                                {"text": "No", "points_to": ["Mini valet",
                                                                                             "Full valet"]}]}]


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def make(args, settings):
    return sf.run(settings, {"name": "Shine Co", "colour": "#0f766e", "services": SERVICES,
                             "questions": QUESTIONS, **args})


def read(tmp_path, file="service-finder.html"):
    return (tmp_path / "Kinetic Web Designs" / "Shine Co" / "web" / file).read_text(encoding="utf-8")


def test_finder(s, tmp_path):
    out = make({}, s)
    assert "2 questions choosing between 3 services" in out and "simply lists every service" in out
    assert "Ceramic coat link to a spot on the page" in out
    code = read(tmp_path)
    assert code.count('class="sf-step"') == 2 and "Question 2 of 2" in code
    assert code.count('type="radio" name="finder-shine-co-q0"') == 2
    assert '<form class="sf-quiz" hidden novalidate>' in code
    assert code.count('class="sf-card"') == 3 and 'href="https://book.example.com/valet"' in code
    assert 'href="#contact">Get a quote</a>' in code and ">Book this</a>" in code
    points = json.loads(re.search(r"var points = (\[.*?\]\]\]);", code).group(1))
    assert points == [[[0], [1]], [[2], [1, 0]]]
    assert 'aria-live="polite"' in code and "Not sure which to choose?" in code
    assert "Answer 2 quick questions" in code
    assert (tmp_path / "Kinetic Web Designs" / "Shine Co" / "web" / "service-finder-preview.html").exists()


def test_contrast_fixed(s, tmp_path):
    make({"colour": "#fde047"}, s)
    code = read(tmp_path)
    btn, on, acc = re.search(r"--sf-brand:(#\w{6});--sf-on:(#\w{6});--sf-accent:(#\w{6})", code).groups()
    assert ratio(btn, on) >= AA and ratio(acc, "#ffffff") >= AA


def test_escaping(s, tmp_path):
    make({"heading": "<img src=x>", "services": [{"name": "<b>A</b>"}, {"name": "B"}],
          "questions": [{"question": "Q</script>", "answers": [{"text": "x", "points_to": ["<b>A</b>"]},
                                                               {"text": "y", "points_to": ["B"]}]}]}, s)
    code = read(tmp_path)
    assert "<img src=x>" not in code and "<b>A</b>" not in code and "Q</script>" not in code


@pytest.mark.parametrize("args,msg", [
    ({"name": ""}, "business name"),
    ({"services": [{"name": "A"}]}, "2-6 services"),
    ({"services": [{"name": "A"}, {"name": "a"}]}, "listed twice"),
    ({"services": [{"name": "A"}, {}]}, "Service 2 needs a name"),
    ({"services": [{"name": "A", "link": "javascript:x"}, {"name": "B"}]}, "isn't a link"),
    ({"questions": []}, "1-4 questions"),
    ({"questions": [{"question": "", "answers": []}]}, "needs its wording"),
    ({"questions": [{"question": "Q", "answers": [{"text": "a", "points_to": ["Full valet"]}]}]}, "2-4 answers"),
    ({"questions": [{"question": "Q", "answers": [{"text": "a", "points_to": []},
                                                  {"text": "b", "points_to": ["Full valet"]}]}]}, "needs points_to"),
    ({"questions": [{"question": "Q", "answers": [{"text": "a", "points_to": ["Wax"]},
                                                  {"text": "b", "points_to": ["Full valet"]}]}]}, "isn't one of"),
    ({"questions": [QUESTIONS[0]]}, "No answer points to Ceramic coat"),
])
def test_errors(s, args, msg):
    with pytest.raises(ValueError, match=msg):
        make(args, s)


def test_run_tool_returns_message(s):
    assert "business name" in asyncio.run(sf.run_tool("make_service_finder", {"name": "", "colour": "#000"}, s))


def test_registered():
    assert sf in tools.ABILITIES
    assert {t["name"] for t in sf.tool_definitions()} == sf.NAMES
