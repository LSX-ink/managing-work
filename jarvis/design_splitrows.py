"""Feature rows: photo-and-words sections that swap sides down the page (photo left, then right, then left...).

make_feature_rows turns 2 to 6 rows into a paste-in HTML block in the brand colour. Each row has a photo (with its
description for screen readers), a small label above the heading ("Kitchens"), a heading, a short paragraph, up to 5
tick-marked points and an optional button. On a laptop the photo and words sit side by side and swap sides every row,
which keeps a long page lively; on a phone each row stacks with the photo on top. Photos keep a steady shape (4:3,
square or 3:2) and crop neatly, the first one loads straight away and the rest load as people scroll. Every colour
pair passes WCAG AA, no JavaScript. Saves feature-rows.html and feature-rows-preview.html in
Kinetic Web Designs/<name>/web.
"""

import html
import re

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on
from design_pricing import safe_link

NAMES = {"make_feature_rows"}
IMAGE = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]+|[\w./-]+\.(?:jpe?g|png|webp|avif))$", re.I)
SHAPES = {"4:3": "4 / 3", "square": "1 / 1", "3:2": "3 / 2"}
MIN_ROWS, MAX_ROWS, MAX_POINTS = 2, 6, 5
TICK = '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5" ' \
       'fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg>'


def clean(v, n: int = 200) -> str:
    return " ".join(str(v or "").split())[:n]


def parse(rows) -> list[dict]:
    if not isinstance(rows, list) or not MIN_ROWS <= len(rows) <= MAX_ROWS:
        raise ValueError(f"Give {MIN_ROWS}-{MAX_ROWS} rows, each with a photo, a heading and a few words.")
    out = []
    for i, r in enumerate(rows, 1):
        if not isinstance(r, dict):
            raise ValueError(f"Row {i} needs a photo, a heading and some words.")
        heading = clean(r.get("heading"), 80)
        if not heading:
            raise ValueError(f"Row {i} needs a heading.")
        image = clean(r.get("image"), 400)
        if not IMAGE.match(image):
            raise ValueError(f"Row {i} needs a photo: an https:// link, a site path or a file like kitchen.jpg.")
        alt = clean(r.get("alt"), 160)
        if not alt:
            raise ValueError(f"Row {i} needs alt: a few words saying what the photo shows, for screen readers.")
        points = r.get("points") or []
        if not isinstance(points, list) or len(points) > MAX_POINTS:
            raise ValueError(f"Row {i} can have up to {MAX_POINTS} points.")
        button = clean(r.get("button"), 30)
        link = safe_link(str(r["link"])) if r.get("link") else ""
        if button and not link:
            raise ValueError(f"Row {i} has a button but no link; give link too.")
        out.append({"heading": heading, "label": clean(r.get("label"), 30), "text": clean(r.get("text"), 400),
                    "image": image, "alt": alt, "points": [p for p in (clean(x, 100) for x in points) if p],
                    "button": button or ("Find out more" if link else ""), "link": link})
    return out


def block(d: dict) -> str:
    e = html.escape
    brand = d["brand"]
    btn = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    parts = []
    for i, r in enumerate(d["rows"]):
        load = 'fetchpriority="high"' if i == 0 else 'loading="lazy"'
        points = ("<ul>" + "".join(f"<li>{TICK}<span>{e(p)}</span></li>" for p in r["points"]) + "</ul>"
                  if r["points"] else "")
        more = f'<a class="fr-btn" href="{e(r["link"])}">{e(r["button"])}</a>' if r["link"] else ""
        label = f'<p class="fr-label">{e(r["label"])}</p>' if r["label"] else ""
        text = f'<p class="fr-text">{e(r["text"])}</p>' if r["text"] else ""
        parts.append(f'<article class="fr-row{" fr-flip" if (i % 2) != d["start_right"] else ""}">'
                     f'<div class="fr-photo"><img src="{e(r["image"])}" alt="{e(r["alt"])}" {load} '
                     f'decoding="async"></div><div class="fr-words">{label}<h3>{e(r["heading"])}</h3>{text}'
                     f"{points}{more}</div></article>")
    head = (f'<h2 class="fr-title">{e(d["title"])}</h2>' if d["title"] else "") + \
        (f'<p class="fr-intro">{e(d["intro"])}</p>' if d["intro"] else "")
    return f"""<section class="fr"{' aria-label="' + e(d["title"]) + '"' if d["title"] else ""}>
<style>
.fr{{--fr-brand:{btn};--fr-on:{on(btn)};--fr-accent:{accent};box-sizing:border-box;max-width:72rem;margin:0 auto;
padding:3rem 1.25rem;color:#18181b;font:1rem/1.6 system-ui,-apple-system,"Segoe UI",sans-serif}}
.fr *{{box-sizing:border-box}}
.fr .fr-title{{margin:0 0 .5rem;text-align:center;font-size:clamp(1.7rem,4vw,2.5rem);line-height:1.15}}
.fr .fr-intro{{margin:0 auto 2.5rem;max-width:42rem;text-align:center;color:#52525b}}
.fr .fr-title:not(:has(+ .fr-intro)){{margin-bottom:2.5rem}}
.fr .fr-row{{display:grid;gap:1.5rem;align-items:center;margin:0 0 3.5rem}}
.fr .fr-row:last-child{{margin-bottom:0}}
.fr .fr-photo{{margin:0;border-radius:1.25rem;overflow:hidden;aspect-ratio:{SHAPES[d["shape"]]};background:#f4f4f5;
box-shadow:0 18px 40px -24px rgba(0,0,0,.45)}}
.fr .fr-photo img{{display:block;width:100%;height:100%;object-fit:cover}}
.fr .fr-label{{margin:0 0 .35rem;font-size:.8rem;font-weight:700;letter-spacing:.08em;text-transform:uppercase;
color:var(--fr-accent)}}
.fr h3{{margin:0 0 .6rem;font-size:clamp(1.4rem,3vw,1.9rem);line-height:1.2}}
.fr .fr-text{{margin:0 0 1rem;color:#3f3f46}}
.fr ul{{display:grid;gap:.5rem;margin:0 0 1.25rem;padding:0;list-style:none}}
.fr li{{display:flex;gap:.6rem;align-items:flex-start;font-weight:550}}
.fr li svg{{flex-shrink:0;margin-top:.15rem;color:var(--fr-accent)}}
.fr .fr-btn{{display:inline-flex;align-items:center;min-height:48px;padding:.7rem 1.6rem;border-radius:999px;
background:var(--fr-brand);color:var(--fr-on);font-weight:700;text-decoration:none}}
.fr .fr-btn:focus-visible{{outline:3px solid var(--fr-accent);outline-offset:3px}}
@media (min-width:820px){{
.fr .fr-row{{grid-template-columns:1fr 1fr;gap:3.5rem;margin-bottom:5rem}}
.fr .fr-flip .fr-photo{{order:2}}
}}
</style>
  {head}
  {"".join(parts)}
</section>
"""


def run(settings: Settings, args: dict) -> str:
    name = clean(args.get("name"), 60)
    if not name:
        raise ValueError("Give the business name for the feature rows.")
    brand = colour(args.get("colour") or "")
    rows = parse(args.get("rows"))
    shape = clean(args.get("shape")).lower() or "4:3"
    if shape not in SHAPES:
        raise ValueError(f"Give shape as {', '.join(SHAPES)}.")
    side = clean(args.get("first_photo")).lower() or "left"
    if side not in ("left", "right"):
        raise ValueError("Give first_photo as 'left' (default) or 'right'.")
    d = {"brand": brand, "rows": rows, "shape": shape, "start_right": side == "right",
         "title": clean(args.get("title"), 80), "intro": clean(args.get("intro"), 240)}
    html_block = block(d)
    preview = ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               "content=\"width=device-width, initial-scale=1\">\n"
               f"<title>{html.escape(name)} | Feature rows</title>\n</head>\n<body style=\"margin:0\">\n{html_block}"
               "</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "feature-rows.html").write_text(html_block, encoding="utf-8")
    (path / "feature-rows-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    local = [r["image"] for r in rows if not r["image"].startswith(("https://", "/"))]
    tip = (f" Put {', '.join(local[:3])}{'...' if len(local) > 3 else ''} next to the page so the photos show."
           if local else "")
    return (f"Made {len(rows)} feature rows for {name} in {where}: feature-rows.html to paste into the page and "
            f"feature-rows-preview.html to look at it. Photos start on the {side} and swap sides each row on a "
            f"laptop, and stack on top on a phone.{tip}")


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_feature_rows",
        "description": "Make paste-in zig-zag feature rows for a website in the brand colour: 2-6 rows, each a photo "
                       "beside a label, heading, short paragraph, up to 5 tick points and an optional button. Photos "
                       "swap sides each row on a laptop and stack on a phone; steady photo shape (4:3, square, 3:2), "
                       "lazy loading, WCAG AA, no JavaScript. Saves feature-rows.html and a preview in "
                       "Kinetic Web Designs/<name>/web. Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#1d4ed8'."},
                "rows": {"type": "array", "description": "2-6 rows.", "items": {
                    "type": "object", "properties": {
                        "heading": {"type": "string"}, "label": {"type": "string"}, "text": {"type": "string"},
                        "image": {"type": "string", "description": "https:// link, site path or file name."},
                        "alt": {"type": "string", "description": "What the photo shows."},
                        "points": {"type": "array", "items": {"type": "string"}},
                        "button": {"type": "string"}, "link": {"type": "string"}},
                    "required": ["heading", "image", "alt"]}},
                "title": {"type": "string", "description": "Optional heading above the rows."},
                "intro": {"type": "string"},
                "shape": {"type": "string", "description": "Photo shape: 4:3 (default), square or 3:2."},
                "first_photo": {"type": "string", "description": "'left' (default) or 'right'."},
            },
            "required": ["name", "colour", "rows"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
