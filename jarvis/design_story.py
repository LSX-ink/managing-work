"""Our-story timelines: the "2015 started with one van, 2019 opened the shop, 2024 team of 12" section of an About page.

make_story_timeline turns 2 to 12 milestones (a year or short date, a title, a line or two, and an optional photo)
into a paste-in HTML block in the brand colour. On a laptop the milestones sit either side of a centre line, taking
turns left and right, each with a brand-colour dot and year badge; on a phone they stack down a line on the left. In
browsers that support it each milestone fades up gently as it scrolls into view (pure CSS, nothing for people who turn
motion off), and the newest milestone can be marked "Today". It's an ordered list, so screen readers hear "list, 5
items" and the right order; every colour pair passes WCAG AA and there's no JavaScript. If the years go backwards
Alfred says so. Saves story.html and story-preview.html in Kinetic Web Designs/<name>/web.
"""

import html
import re

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on

NAMES = {"make_story_timeline"}
IMAGE = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]+|[\w./-]+\.(?:jpe?g|png|webp|avif))$", re.I)
YEAR = re.compile(r"\b(1[89]\d\d|20\d\d)\b")


def item(m: dict, i: int) -> str:
    e = html.escape
    side = "st-l" if i % 2 == 0 else "st-r"
    img = (f'\n      <img src="{e(m["image"])}" alt="{e(m["alt"])}" loading="lazy" width="480" height="300">'
           if m["image"] else "")
    text = f'\n      <p>{e(m["text"])}</p>' if m["text"] else ""
    now = ' <span class="st-now">Today</span>' if m["now"] else ""
    return (f'  <li class="st-item {side}">\n    <div class="st-card">\n      <p class="st-when">{e(m["when"])}{now}'
            f'</p>\n      <h3>{e(m["title"])}</h3>{text}{img}\n    </div>\n  </li>')


def block(d: dict) -> str:
    e = html.escape
    brand = d["brand"]
    btn = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    btn_on = on(btn)
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    items = "\n".join(item(m, i) for i, m in enumerate(d["items"]))
    intro = f'\n  <p class="st-intro">{e(d["intro"])}</p>' if d["intro"] else ""
    return f"""<!-- Our story timeline for {e(d["name"])}: paste this block into the About page. -->
<section class="story" aria-labelledby="story-title" style="--st-btn:{btn};--st-btn-on:{btn_on};--st-accent:{accent}">
  <style>
    .story {{ max-width: 64rem; margin: 3rem auto; padding: 0 1rem; box-sizing: border-box; color: #18181b;
             font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }}
    .story * {{ box-sizing: border-box; }}
    .story > h2 {{ margin: 0 0 .5rem; text-align: center; font-size: clamp(1.6rem, 4vw, 2.2rem); }}
    .story .st-intro {{ margin: 0 auto 2rem; max-width: 40rem; text-align: center; color: #52525b;
                       line-height: 1.6; }}
    .story ol {{ position: relative; margin: 0; padding: 0 0 0 2rem; list-style: none; }}
    .story ol::before {{ content: ""; position: absolute; top: .5rem; bottom: .5rem; left: .55rem; width: 3px;
                        border-radius: 3px; background: #e4e4e7; }}
    .story .st-item {{ position: relative; margin: 0 0 1.5rem; }}
    .story .st-item::before {{ content: ""; position: absolute; top: 1.35rem; left: -1.85rem; width: 1rem;
                              height: 1rem; border-radius: 50%; background: var(--st-btn);
                              box-shadow: 0 0 0 4px #fff; }}
    .story .st-card {{ padding: 1.1rem 1.25rem; border: 1px solid #e4e4e7; border-radius: 1rem; background: #fff; }}
    .story .st-when {{ display: flex; flex-wrap: wrap; gap: .4rem; align-items: center; margin: 0 0 .4rem;
                      font-weight: 800; font-size: 1.05rem; color: var(--st-accent); }}
    .story .st-now {{ padding: .1rem .55rem; border-radius: 999px; background: var(--st-btn); color: var(--st-btn-on);
                     font-size: .75rem; letter-spacing: .04em; text-transform: uppercase; }}
    .story h3 {{ margin: 0 0 .4rem; font-size: 1.2rem; line-height: 1.3; }}
    .story .st-card p:not(.st-when) {{ margin: 0; line-height: 1.6; color: #3f3f46; }}
    .story img {{ display: block; width: 100%; height: auto; aspect-ratio: 16 / 10; object-fit: cover;
                 margin-top: .9rem; border-radius: .75rem; }}
    @media (min-width: 48rem) {{
      .story ol {{ padding: 0; }}
      .story ol::before {{ left: 50%; transform: translateX(-50%); }}
      .story .st-item {{ width: 50%; margin: 0; padding: 0 2.25rem 2rem 0; }}
      .story .st-item.st-r {{ margin-left: 50%; padding: 0 0 2rem 2.25rem; }}
      .story .st-item.st-l {{ text-align: right; }}
      .story .st-item.st-l .st-when {{ justify-content: flex-end; }}
      .story .st-item::before {{ left: auto; right: -.5rem; }}
      .story .st-item.st-r::before {{ right: auto; left: -.5rem; }}
      .story .st-item + .st-item {{ margin-top: -3rem; }}
    }}
    @supports (animation-timeline: view()) {{
      @media (prefers-reduced-motion: no-preference) {{
        .story .st-card {{ animation: st-up linear both; animation-timeline: view();
                          animation-range: entry 0% entry 60%; }}
      }}
    }}
    @keyframes st-up {{ from {{ opacity: 0; transform: translateY(24px); }} to {{ opacity: 1; transform: none; }} }}
    @media print {{ .story .st-card {{ animation: none; break-inside: avoid; }} }}
  </style>
  <h2 id="story-title">{e(d["title"])}</h2>{intro}
  <ol>
{items}
  </ol>
</section>
"""


def run(settings: Settings, args: dict) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))[:60]
    if not name:
        raise ValueError("Give the business name for the timeline.")
    brand = colour(args.get("colour") or "")
    title = clean(args.get("title"))[:80] or "Our story"
    intro = clean(args.get("intro"))[:240]
    raw = args.get("milestones")
    if not isinstance(raw, list) or not 2 <= len(raw) <= 12:
        raise ValueError("Give 2 to 12 milestones, each with a year (or date) and a title.")
    items = []
    for n, m in enumerate(raw, 1):
        if not isinstance(m, dict):
            raise ValueError(f"Milestone {n} should have a year and a title.")
        when = clean(m.get("year") or m.get("when"))[:20]
        heading = clean(m.get("title"))[:80]
        if not when or not heading:
            raise ValueError(f"Give milestone {n} a year (or short date) and a title.")
        image = clean(m.get("image"))
        alt = clean(m.get("alt"))[:140]
        if image and not IMAGE.match(image):
            raise ValueError(f"Give milestone {n}'s photo as https://..., /images/... or a file name like shop.jpg.")
        if image and not alt:
            raise ValueError(f"Describe milestone {n}'s photo in 'alt' for people who can't see it.")
        items.append({"when": when, "title": heading, "text": clean(m.get("text"))[:300], "image": image,
                      "alt": alt, "now": False})
    if args.get("today") is not False:
        items[-1]["now"] = True
    d = {"name": name, "brand": brand, "title": title, "intro": intro, "items": items}
    code = block(d)
    preview = ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               "content=\"width=device-width, initial-scale=1\">\n"
               f"<title>{html.escape(name)} | {html.escape(title)}</title>\n</head>\n<body style=\"margin:0;"
               f"background:#fafafa\">\n{code}</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "story.html").write_text(code, encoding="utf-8")
    (path / "story-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    tips = []
    years = [int(y.group(1)) for y in (YEAR.search(m["when"]) for m in items) if y]
    if any(b < a for a, b in zip(years, years[1:])):
        tips.append("The years go backwards somewhere; put the milestones oldest first so the story reads in order.")
    if not any(m["image"] for m in items):
        tips.append("Add a photo or two (the first van, the shop opening); real photos make the story believable.")
    return (f"Made an '{title}' timeline for {name} with {len(items)} milestones ({items[0]['when']} to "
            f"{items[-1]['when']}) in {where}: story.html to paste into the About page and story-preview.html to "
            "check it. " + " ".join(tips)).strip()


def tool_definitions() -> list[dict]:
    milestone = {"type": "object", "properties": {
        "year": {"type": "string", "description": "Year or short date, e.g. '2019' or 'May 2021'."},
        "title": {"type": "string"},
        "text": {"type": "string", "description": "A line or two."},
        "image": {"type": "string", "description": "Photo (https://, /images/x.jpg or a file name)."},
        "alt": {"type": "string", "description": "What the photo shows (needed with a photo)."},
    }, "required": ["year", "title"]}
    return [{
        "name": "make_story_timeline",
        "description": "Make a paste-in 'Our story' timeline for a business About page in the brand colour: 2-12 "
                       "milestones (year, title, a line or two, optional photo), alternating either side of a centre "
                       "line on laptops and stacked down a line on phones, gentle fade-in on scroll (CSS only), "
                       "newest marked 'Today'. Saves story.html and a preview in Kinetic Web Designs/<name>/web. "
                       "Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#7c2d12'."},
                "title": {"type": "string", "description": "Heading (default 'Our story')."},
                "intro": {"type": "string", "description": "One line under the heading."},
                "milestones": {"type": "array", "items": milestone, "description": "2 to 12, oldest first."},
                "today": {"type": "boolean", "description": "Mark the last milestone 'Today' (default true)."},
            },
            "required": ["name", "colour", "milestones"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
