import asyncio

import pytest

import design
import tools
from config import Settings


def ask(args):
    return asyncio.run(design.run_tool("design_advice", args, Settings()))


def test_design_system_plan():
    out = ask({"query": "bakery website warm cosy", "design_system": True, "project": "Lebo's Bakery"})
    assert "Design System" in out and "Colors" in out and "Typography" in out
    assert "#" in out  # hex colours


def test_domain_search():
    out = ask({"query": "focus outline keyboard", "domain": "ux", "max_results": 2})
    assert "Domain:** ux" in out and "Result 1" in out


def test_stack_search():
    assert "Stack" in ask({"query": "responsive grid", "stack": "html-tailwind"})


def test_bad_input():
    with pytest.raises(ValueError):
        design.command({"query": " "})
    with pytest.raises(ValueError):
        design.command({"query": "x", "domain": "nope"})


def test_registered_and_deferred():
    assert design in tools.ABILITIES and design not in tools.ALWAYS_LOADED
    assert design.SCRIPTS.joinpath("search.py").exists()


def guide(args):
    return asyncio.run(design.run_tool("design_guide", args, Settings()))


def test_guide_list_and_read():
    listing = guide({})
    assert "emil-design-eng:" in listing and "review-animations:" in listing and len(design.guides()) == 174
    assert "Taste Skill guides:" in listing and "taste-skill:" in listing
    assert guide({"guide": "taste-skill"}).startswith("taste-skill/SKILL.md")
    out = guide({"guide": "animate", "file": "RECIPES.md"})
    assert out.startswith("animate/RECIPES.md")
    assert "Anime prompt guides:" in listing and "anime-mj:" in listing and "higgsfield-anime:" in listing
    assert "Niji" in guide({"guide": "anime-mj", "file": "sref-library.md"})
    assert "Example 2" in guide({"guide": "higgsfield-anime"}) or "EXAMPLE 2" in guide({"guide": "higgsfield-anime"})
    assert "Anthropic guides:" in listing and "frontend-design:" in listing
    assert "Frontend Design" in guide({"guide": "frontend-design"})
    assert "#1a2332" in guide({"guide": "theme-factory", "file": "ocean-depths.md"})
    assert "Business guides:" in listing and "pricing-strategy:" in listing
    assert "Van Westendorp" in guide({"guide": "pricing-strategy"})
    assert "client-websites:" in listing and "21st.dev" in guide({"guide": "client-websites"})
    long = guide({"guide": "write-swift"})
    assert "call again with offset 20000" in long
    assert "offset" not in guide({"guide": "write-swift", "offset": 40000}).split("\n\n", 1)[1][-60:]


def test_guide_bad_names():
    with pytest.raises(ValueError):
        design.guide({"guide": "nope"})
    with pytest.raises(ValueError):
        design.guide({"guide": "animate", "file": "../../config.py"})


def test_marketing_skills_are_readable_with_their_reference_files():
    import design
    text = design.guide({"guide": "copywriting", "file": "references/copy-frameworks.md"})
    assert "references/copy-frameworks.md" in text and "cold-email" in design.guides()


def test_the_website_playbook_lists_every_website_skill_installed():
    import design
    listing = design.guide({"guide": "website"})
    assert "use ALL of these" in listing and "[not installed]" not in listing
    assert "impeccable" in listing and "web-design-guidelines" in listing and "copywriting" in listing
    assert "threejs-webgl" in listing and "lightweight-3d-effects" in listing  # 3D too


def test_website_kit_covers_every_listed_guide():
    found = design.guides()
    assert [n for n in design.WEBSITE_KIT if n not in found] == []
    kit = design.website_kit(found)
    assert "apply EVERY guide" in kit
    for name in ("frontend-design", "taste-skill", "impeccable", "baseline-ui"):
        assert f"## {name} (" in kit


def test_website_kit_pages_on():
    first = design.website_kit(offset=0)
    assert "offset" in first or len(first) <= design.GUIDE_CHARS
    assert design.website_kit(offset=10**9) == ""


def test_new_web_libraries_listed():
    listing = guide({})
    assert "Impeccable guides:" in listing and "UI Skills guides:" in listing and "Web engineering guides:" in listing
    assert "3D web guides:" in listing and "threejs-r3f:" in listing
    assert guide({"guide": "impeccable", "file": "reference-layout.md"}).startswith("impeccable/reference-layout.md")


def test_video_content_and_animation_libraries_listed():
    found = design.guides()
    for name in ("viral-hooks", "retention-editing", "thumbnail-design", "video-editing", "caption-qa", "ffmpeg",
                 "expo-router", "progressive-web-app", "humanizer", "gsap-core", "motion-design", "churn-prevention"):
        assert name in found
    assert design.summary(found["humanizer"] / "SKILL.md").startswith("Rewrite AI-sounding text")  # YAML block
