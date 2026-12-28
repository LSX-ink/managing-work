import asyncio
import re

import pytest
from PIL import Image

import artstudio_qr
import design_reviewask as rq
import tools
from config import Settings
from design_contrast import AA, ratio

GOOGLE = "https://g.page/r/abc123/review"
LINKS = {"google": GOOGLE, "facebook": "https://facebook.com/oakbarbers/reviews"}


@pytest.fixture
def s(tmp_path):
    return Settings(memory_dir=str(tmp_path))


def make(args, settings):
    return rq.run(settings, {"name": "Oak Barbers", "colour": "#1d4ed8", "links": LINKS, **args})


def web(tmp_path):
    return tmp_path / "Kinetic Web Designs" / "Oak Barbers" / "web"


def test_full_section(s, tmp_path):
    out = make({}, s)
    assert "(Google, Facebook)" in out and "review-qr.svg / review-qr.png" in out and "Google requires" in out
    assert "Tip:" not in out
    code = (web(tmp_path) / "review-us.html").read_text(encoding="utf-8")
    assert '<h2 id="review-us-oak-barbers-h">Enjoyed your visit? Leave us a review</h2>' in code
    assert "really helps other people find Oak Barbers" in code
    assert (f'<a class="rq-main" href="{GOOGLE}" target="_blank" rel="noopener">Review us on Google</a>') in code
    assert '<a class="rq-alt" href="https://facebook.com/oakbarbers/reviews"' in code
    assert code.count('<svg viewBox="0 0 24 24"') == 5 and 'aria-hidden="true"' in code
    assert 'aria-label="QR code to review Oak Barbers on Google"' in code and "Scan to review on your phone" in code
    assert "@media (min-width:720px) and (hover:hover)" in code and "<script" not in code
    assert (web(tmp_path) / "review-us-preview.html").exists()


def test_qr_files_match_link(s, tmp_path):
    make({}, s)
    svg = (web(tmp_path) / "review-qr.svg").read_text(encoding="utf-8")
    matrix = artstudio_qr.encode(GOOGLE)
    n = len(matrix) + 8
    assert f'viewBox="0 0 {n} {n}"' in svg
    assert svg.count("h1v1h-1z") == sum(map(sum, matrix))
    png = Image.open(web(tmp_path) / "review-qr.png")
    assert png.size[0] >= 1000 and png.size[0] == png.size[1]


def test_main_site_moves_first_and_tip(s, tmp_path):
    out = make({"main": "facebook"}, s)
    assert "(Facebook, Google)" in out and "Tip: put Google first" in out and "Facebook review" in out
    code = (web(tmp_path) / "review-us.html").read_text(encoding="utf-8")
    assert '<a class="rq-main" href="https://facebook.com/oakbarbers/reviews"' in code


def test_no_qr_and_wording(s, tmp_path):
    make({"qr": False, "heading": "Happy with your cut?", "message": "Tell people!",
          "links": {"Checkatrade": "https://www.checkatrade.com/x"}}, s)
    code = (web(tmp_path) / "review-us.html").read_text(encoding="utf-8")
    assert '<figure class="rq-qr">' not in code and "Happy with your cut?" in code and "Tell people!" in code
    assert "Review us on Checkatrade" in code


def test_contrast_fixed_for_pale_brand(s, tmp_path):
    make({"colour": "#fde68a"}, s)
    code = (web(tmp_path) / "review-us.html").read_text(encoding="utf-8")
    btn, ink, acc = re.search(r"--rq:(#[0-9a-f]{6});--rq-on:(#[0-9a-f]{6});--rq-ink:(#[0-9a-f]{6})", code).groups()
    assert ratio(btn, ink) >= AA and ratio(acc, "#ffffff") >= AA


def test_escaping(s, tmp_path):
    make({"heading": "<b>Hi</b>", "message": "<script>x</script>"}, s)
    code = (web(tmp_path) / "review-us.html").read_text(encoding="utf-8")
    assert "<b>Hi" not in code and "<script>x" not in code and "&lt;b&gt;Hi&lt;/b&gt;" in code


@pytest.mark.parametrize("args,msg", [
    ({"name": ""}, "business name"),
    ({"links": {}}, "at least one review link"),
    ({"links": "https://g.page"}, "at least one review link"),
    ({"links": {"myspace": "https://x.com"}}, "Review sites can be"),
    ({"links": {"google": "g.page/r/x"}}, "full https://"),
    ({"links": {"google": "javascript:alert(1)"}}, "full https://"),
    ({"links": {k: "https://x.com" for k in ("google", "facebook", "yell", "trustpilot")}}, "up to 3"),
    ({"main": "yell"}, "isn't one of the links"),
])
def test_errors(s, args, msg):
    with pytest.raises(ValueError, match=msg):
        make(args, s)


def test_run_tool_returns_message(s):
    out = asyncio.run(rq.run_tool("make_review_request", {"name": "", "colour": "#000"}, s))
    assert "business name" in out


def test_registered():
    assert rq in tools.ABILITIES
    assert {t["name"] for t in rq.tool_definitions()} == rq.NAMES
