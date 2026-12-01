"""'Areas we cover' sections: show a local trade's customers at a glance whether the business comes to them.

make_areas_section turns a home town and 2 to 40 towns, districts or postcodes into a paste-in HTML block in the brand
colour: a heading, a line like "Based in Moseley, covering 15 miles around Birmingham", the places as tidy rounded
tags (a real list, so screen readers count them), an optional note ("Further out? Ask us, small travel fee") and an
optional button. It also writes the places into schema.org LocalBusiness "areaServed" data, which helps the business
show up when people search "plumber near <town>". Optional link to the home town on OpenStreetMap. Tags wrap neatly on
phones, every colour pair passes WCAG AA and nothing needs JavaScript. Saves areas.html and areas-preview.html in
Kinetic Web Designs/<name>/web.
"""

import html
import json
import re
from urllib.parse import quote_plus

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on
from design_social import mix

NAMES = {"make_areas_section"}
MIN_AREAS, MAX_AREAS = 2, 40
LINK = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]*|#[\w-]*|mailto:[^\s\"'<>]+|tel:[\d+ ()-]+)$")
UNITS = ("miles", "km")


def schema(d: dict) -> str:
    data = {"@context": "https://schema.org", "@type": "LocalBusiness", "name": d["name"],
            "areaServed": [{"@type": "Place", "name": a} for a in d["areas"]]}
    if d["base"]:
        data["address"] = {"@type": "PostalAddress", "addressLocality": d["base"]}
    # write "<" as \u003c so a place name can never close the script tag early
    return json.dumps(data, ensure_ascii=False, indent=2).replace("<", "\\u003c")


def block(d: dict) -> str:
    e = html.escape
    brand = d["brand"]
    tint = "#%02x%02x%02x" % mix(brand, "#ffffff", 0.88)
    text = brand if ratio(brand, tint) >= AA else fix(brand, tint, AA)
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    button = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    tags = "\n".join(f'    <li>{e(a)}</li>' for a in d["areas"])
    lead = ""
    if d["base"] or d["radius"]:
        parts = []
        if d["base"]:
            where = e(d["base"])
            if d["map"]:
                url = "https://www.openstreetmap.org/search?query=" + quote_plus(d["base"])
                where = f'<a href="{e(url)}" target="_blank" rel="noopener">{where}</a>'
            parts.append(f"Based in {where}")
        if d["radius"]:
            around = f' around {e(d["centre"])}' if d["centre"] else ""
            parts.append(f'{"covering" if parts else "Covering"} {e(d["radius"])} {d["unit"]}{around}')
        lead = f'\n  <p class="ar-lead">{", ".join(parts)}.</p>'
    note = f'\n  <p class="ar-note">{e(d["note"])}</p>' if d["note"] else ""
    cta = f'\n  <p class="ar-cta"><a href="{e(d["link"])}">{e(d["button"])}</a></p>' if d["button"] else ""
    return f"""<!-- Areas we cover for {e(d["name"])}: paste this block on the home or contact page. -->
<section class="areas" aria-labelledby="ar-title"
         style="--ar-tint:{tint};--ar-text:{text};--ar-accent:{accent};--ar-btn:{button};--ar-on:{on(button)}">
  <style>
    .areas {{ font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: #18181b;
             max-width: 52rem; margin: 0 auto; padding: 0 1rem; text-align: center; }}
    .areas h2 {{ font-size: clamp(1.75rem, 4.5vw, 2.5rem); margin: 0 0 .6rem; text-wrap: balance; }}
    .ar-lead {{ margin: 0 auto; max-width: 38rem; color: #3f3f46; font-size: 1.1rem; line-height: 1.55; }}
    .ar-lead a {{ color: var(--ar-accent); font-weight: 700; }}
    .ar-list {{ list-style: none; margin: 1.75rem 0 0; padding: 0; display: flex; flex-wrap: wrap;
               justify-content: center; gap: .6rem; }}
    .ar-list li {{ padding: .5rem 1rem; border-radius: 99px; background: var(--ar-tint); color: var(--ar-text);
                  font-weight: 600; line-height: 1.3; }}
    .ar-list li::before {{ content: ""; display: inline-block; width: .5rem; height: .5rem; margin-right: .5rem;
                          border-radius: 50%; background: currentColor; vertical-align: .1em; }}
    .ar-note {{ margin: 1.5rem auto 0; max-width: 34rem; color: #3f3f46; }}
    .ar-cta {{ margin: 1.5rem 0 0; }}
    .ar-cta a {{ box-sizing: border-box; display: inline-flex; align-items: center; justify-content: center;
                min-height: 52px; padding: .8rem 1.6rem; border-radius: .9rem; background: var(--ar-btn);
                color: var(--ar-on); font-weight: 700; text-decoration: none; }}
    .areas a:focus-visible {{ outline: 3px solid var(--ar-accent); outline-offset: 3px; border-radius: 4px; }}
    @media (max-width: 30rem) {{ .ar-list li {{ font-size: .95rem; padding: .45rem .85rem; }} }}
  </style>
  <h2 id="ar-title">{e(d["title"])}</h2>{lead}
  <ul class="ar-list" role="list" aria-label="Places we cover">
{tags}
  </ul>{note}{cta}
  <script type="application/ld+json">
{schema(d)}
  </script>
</section>
"""


def run(settings: Settings, args: dict) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))
    if not name:
        raise ValueError("Give the business name for the areas section.")
    brand = colour(args.get("colour") or "")
    raw = args.get("areas") or []
    if isinstance(raw, str):
        raw = raw.split(",")
    if not isinstance(raw, list):
        raise ValueError("Give the places as a list, e.g. ['Moseley', 'Kings Heath', 'B13'].")
    areas, seen = [], set()
    for item in raw:
        place = clean(item)
        if not place or place.lower() in seen:
            continue
        if len(place) > 40:
            raise ValueError(f"Keep '{place[:30]}...' under 40 letters; one town or postcode per item.")
        seen.add(place.lower())
        areas.append(place)
    if not MIN_AREAS <= len(areas) <= MAX_AREAS:
        raise ValueError(f"Give {MIN_AREAS} to {MAX_AREAS} different places; 8 to 15 reads best.")
    radius = clean(args.get("radius"))
    if radius and not re.fullmatch(r"\d{1,3}(\.\d)?", radius):
        raise ValueError("Give the radius as a number, e.g. 15.")
    unit = clean(args.get("unit")) or "miles"
    if unit not in UNITS:
        raise ValueError("Unit can be miles or km.")
    button = clean(args.get("button"))[:30]
    link = clean(args.get("link")) or "#contact"
    if button and not LINK.match(link):
        raise ValueError(f"The button link '{link[:60]}' isn't one I can use; give https://..., /page, #section, "
                         "mailto: or tel:.")
    base = clean(args.get("base"))[:60]
    d = {"name": name, "brand": brand, "areas": areas, "title": clean(args.get("title"))[:80] or "Areas we cover",
         "base": base, "centre": clean(args.get("centre"))[:60], "radius": radius, "unit": unit,
         "note": clean(args.get("note"))[:160], "button": button, "link": link if button else "",
         "map": bool(args.get("map", True)) and bool(base)}
    code = block(d)
    preview = (f"<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               f"content=\"width=device-width, initial-scale=1\">\n<title>{html.escape(name)} | Areas we cover</title>"
               "\n</head>\n<body style=\"margin:0;padding:56px 0;background:#fff\">\n" + code + "</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "areas.html").write_text(code, encoding="utf-8")
    (path / "areas-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    tips = []
    if len(areas) > 20:
        tips.append(f"{len(areas)} places is a lot to scan; the 10 to 15 biggest towns usually work best.")
    if not base:
        tips.append("Add the home town (base) so people know where the business is.")
    return (f"Made an 'Areas we cover' section for {name} with {len(areas)} places in {where}: areas.html to paste on "
            "the home or contact page and areas-preview.html to check it. It also tells Google which places the "
            "business covers. " + " ".join(tips)).strip()


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_areas_section",
        "description": "Make a paste-in 'Areas we cover' section for a local business website in the brand colour: "
                       "heading, a 'Based in X, covering 15 miles' line, 2-40 towns or postcodes as tags, optional "
                       "note and button, plus Google-readable areaServed data for local search. AA contrast, no "
                       "JavaScript. Saves areas.html and a preview in Kinetic Web Designs/<name>/web. Answer in plain "
                       "words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#c2410c'."},
                "areas": {"type": "array", "items": {"type": "string"},
                          "description": "2-40 towns, districts or postcodes, e.g. ['Moseley', 'B13']."},
                "base": {"type": "string", "description": "Home town, e.g. 'Moseley'."},
                "radius": {"type": "string", "description": "Optional radius number, e.g. '15'."},
                "unit": {"type": "string", "enum": list(UNITS), "description": "Default miles."},
                "centre": {"type": "string", "description": "What the radius is around, e.g. 'Birmingham'."},
                "title": {"type": "string", "description": "Heading (default 'Areas we cover')."},
                "note": {"type": "string", "description": "e.g. 'Further out? Ask us, small travel fee.'"},
                "button": {"type": "string", "description": "Optional button, e.g. 'Get a quote'."},
                "link": {"type": "string", "description": "Button link (default #contact)."},
                "map": {"type": "boolean", "description": "Link the home town to OpenStreetMap (default true)."},
            },
            "required": ["name", "colour", "areas"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
