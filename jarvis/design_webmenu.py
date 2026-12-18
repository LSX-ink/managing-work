"""Web menus: a food and drink menu section for a café, restaurant, takeaway or caterer's website, in the brand colour.

make_menu_section turns 1 to 8 menu sections (e.g. "Breakfast", "Mains", "Drinks"), each with 1 to 20 dishes (name,
price, and optionally a one-line description and dietary labels), into a paste-in HTML block. A row of section
buttons at the top jumps straight to each part of the menu (it slides sideways in its own strip on a phone, so the
page never does). Dishes show name and price on one line with the description under it, and small labelled badges:
V (vegetarian), VG (vegan), GF (gluten free), DF (dairy free), Spicy, New and Popular, with a key underneath that
spells each one out so the meaning never relies on colour or letters alone. A clear allergy line ("Please tell us
about any allergies before you order") is always shown, as UK food rules expect. The menu is also described for
search engines (schema.org Menu). Two columns of dishes on a laptop, one on a phone, every colour pair passes WCAG AA,
no JavaScript. Saves menu.html and menu-preview.html in Kinetic Web Designs/<name>/web.
"""

import html
import json
import re

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on

NAMES = {"make_menu_section"}
MAX_SECTIONS = 8
MAX_ITEMS = 20
SIGNS = {"GBP": "£", "USD": "$", "EUR": "€", "ZAR": "R", "AUD": "A$", "CAD": "C$", "NZD": "NZ$"}
TAGS = {"v": ("V", "Vegetarian", "VegetarianDiet"), "vg": ("VG", "Vegan", "VeganDiet"),
        "gf": ("GF", "Gluten free", "GlutenFreeDiet"), "df": ("DF", "Dairy free", ""),
        "spicy": ("🌶", "Spicy", ""), "new": ("New", "New on the menu", ""), "popular": ("★", "Popular", "")}
ALIASES = {"vegetarian": "v", "vegan": "vg", "gluten free": "gf", "gluten-free": "gf", "dairy free": "df",
           "dairy-free": "df", "hot": "spicy", "chilli": "spicy", "best seller": "popular", "favourite": "popular"}


def price_text(value, sign: str) -> str:
    """12 -> '£12', 12.5 -> '£12.50', '£12.50' -> '£12.50', 'Market price' kept as words."""
    if isinstance(value, bool):
        raise ValueError("Give prices as numbers like 8.5, or short words like 'Market price'.")
    if isinstance(value, (int, float)):
        if value < 0 or value > 100000:
            raise ValueError("A price looks wrong; give it as a plain number like 8.5.")
        return f"{sign}{value:,.0f}" if float(value).is_integer() else f"{sign}{value:,.2f}"
    text = " ".join(str(value or "").split())
    if not text:
        raise ValueError("Every dish needs a price (a number like 8.5, or words like 'Market price').")
    m = re.fullmatch(r"(?:[A-Z]{0,3}\$|£|€|R)?\s?(\d+(?:\.\d{1,2})?)", text)
    if m:
        return price_text(float(m.group(1)), sign)
    if len(text) > 20:
        raise ValueError(f"Keep the price '{text[:20]}...' short, under 20 letters.")
    return text


def slug(text: str, used: set) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:30] or "section"
    s, n = base, 2
    while s in used:
        s, n = f"{base}-{n}", n + 1
    used.add(s)
    return s


def item_html(it: dict) -> str:
    e = html.escape
    badges = "".join(f'<abbr class="mn-tag mn-{t}" title="{e(TAGS[t][1])}">{e(TAGS[t][0])}'
                     f'<span class="mn-sr"> ({e(TAGS[t][1])})</span></abbr>' for t in it["tags"])
    badge_html = f'<span class="mn-tags">{badges}</span>' if badges else ""
    desc = f'\n          <p class="mn-desc">{e(it["desc"])}</p>' if it["desc"] else ""
    line = (f'<span class="mn-name">{e(it["name"])}</span>{badge_html}<span class="mn-dots" aria-hidden="true">'
            f'</span><span class="mn-price">{e(it["price"])}</span>')
    return f"""        <li class="mn-item">
          <p class="mn-line">{line}</p>{desc}
        </li>"""


def schema(d: dict) -> str:
    sections = []
    for sec in d["sections"]:
        items = []
        for it in sec["items"]:
            item = {"@type": "MenuItem", "name": it["name"]}
            if it["desc"]:
                item["description"] = it["desc"]
            if it["amount"] is not None:
                item["offers"] = {"@type": "Offer", "price": f"{it['amount']:.2f}", "priceCurrency": d["currency"]}
            diets = [f"https://schema.org/{TAGS[t][2]}" for t in it["tags"] if TAGS[t][2]]
            if diets:
                item["suitableForDiet"] = diets
            items.append(item)
        sections.append({"@type": "MenuSection", "name": sec["title"], "hasMenuItem": items})
    data = {"@context": "https://schema.org", "@type": "Menu", "name": f"{d['name']} menu",
            "hasMenuSection": sections}
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


def block(d: dict) -> str:
    e = html.escape
    brand = d["brand"]
    btn = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    btn_on = on(btn)
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    nav = ""
    if len(d["sections"]) > 1:
        links = "".join(f'<li><a href="#mn-{s["id"]}">{e(s["title"])}</a></li>' for s in d["sections"])
        nav = f'\n  <nav class="mn-nav" aria-label="Menu sections"><ul>{links}</ul></nav>'
    parts = []
    for s in d["sections"]:
        note = f'\n      <p class="mn-note">{e(s["note"])}</p>' if s["note"] else ""
        items = "\n".join(item_html(it) for it in s["items"])
        parts.append(f"""    <section class="mn-sec" id="mn-{s["id"]}" aria-labelledby="mn-{s["id"]}-h">
      <h3 id="mn-{s["id"]}-h">{e(s["title"])}</h3>{note}
      <ul class="mn-list">
{items}
      </ul>
    </section>""")
    used = [t for t in TAGS if any(t in it["tags"] for s in d["sections"] for it in s["items"])]
    key = ""
    if used:
        bits = "".join(f'<li><span class="mn-tag mn-{t}" aria-hidden="true">{e(TAGS[t][0])}</span> {e(TAGS[t][1])}'
                       "</li>" for t in used)
        key = f'\n  <ul class="mn-key" aria-label="Key">{bits}</ul>'
    intro = f'\n  <p class="mn-intro">{e(d["intro"])}</p>' if d["intro"] else ""
    return f"""<!-- Menu for {e(d["name"])}: paste this block where the menu should show. -->
<section class="menu" aria-labelledby="mn-title"
         style="--mn-btn:{btn};--mn-btn-on:{btn_on};--mn-accent:{accent}">
  <style>
    .menu {{ font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: #18181b;
            max-width: 64rem; margin: 0 auto; padding: 0 1rem; }}
    .menu h2 {{ text-align: center; font-size: clamp(1.75rem, 4.5vw, 2.5rem); margin: 0 0 .5rem; text-wrap: balance; }}
    .mn-intro {{ text-align: center; color: #52525b; margin: 0 auto; max-width: 40rem; line-height: 1.6; }}
    .mn-nav {{ margin: 1.5rem 0 0; overflow-x: auto; }}
    .mn-nav ul {{ list-style: none; margin: 0 auto; padding: .25rem; display: flex; gap: .5rem; width: max-content; }}
    .mn-nav a {{ display: inline-flex; align-items: center; min-height: 2.75rem; padding: 0 1.1rem;
                border-radius: 999px; border: 2px solid var(--mn-accent); color: var(--mn-accent);
                font-weight: 700; text-decoration: none; white-space: nowrap; }}
    .mn-nav a:hover {{ background: var(--mn-btn); border-color: var(--mn-btn); color: var(--mn-btn-on); }}
    .menu a:focus-visible {{ outline: 3px solid var(--mn-accent); outline-offset: 3px; }}
    .mn-sec {{ margin-top: 2.25rem; scroll-margin-top: 1rem; }}
    .mn-sec h3 {{ margin: 0; font-size: 1.5rem; padding-bottom: .5rem; border-bottom: 3px solid var(--mn-btn); }}
    .mn-note {{ margin: .6rem 0 0; color: #52525b; font-style: italic; }}
    .mn-list {{ list-style: none; margin: 1rem 0 0; padding: 0; display: grid; gap: 1.1rem 2.5rem;
               grid-template-columns: repeat(auto-fit, minmax(min(100%, 24rem), 1fr)); }}
    .mn-line {{ margin: 0; display: flex; align-items: baseline; gap: .5rem; }}
    .mn-name {{ font-weight: 700; font-size: 1.05rem; }}
    .mn-dots {{ flex: 1; min-width: 1rem; border-bottom: 2px dotted #a1a1aa; transform: translateY(-.25em); }}
    .mn-price {{ font-weight: 700; color: var(--mn-accent); white-space: nowrap; }}
    .mn-desc {{ margin: .25rem 0 0; color: #52525b; line-height: 1.5; font-size: .95rem; }}
    .mn-tags {{ display: inline-flex; gap: .25rem; flex-wrap: wrap; }}
    .mn-tag {{ display: inline-block; text-decoration: none; font-size: .7rem; font-weight: 800; padding: .1rem .4rem;
              border-radius: .35rem; background: #f4f4f5; color: #3f3f46; line-height: 1.4; }}
    .mn-v, .mn-vg {{ background: #dcfce7; color: #166534; }}
    .mn-gf, .mn-df {{ background: #fef3c7; color: #92400e; }}
    .mn-spicy {{ background: #fee2e2; color: #991b1b; }}
    .mn-new, .mn-popular {{ background: var(--mn-btn); color: var(--mn-btn-on); }}
    .mn-sr {{ position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%);
             white-space: nowrap; }}
    .mn-key {{ list-style: none; margin: 2.25rem 0 0; padding: 0; display: flex; flex-wrap: wrap; gap: .5rem 1.25rem;
              justify-content: center; color: #3f3f46; font-size: .9rem; }}
    .mn-allergy {{ margin: 1.25rem auto 0; max-width: 40rem; text-align: center; color: #3f3f46; font-size: .95rem;
                  padding: .9rem 1.1rem; border-radius: 1rem; background: #f4f4f5; line-height: 1.5; }}
  </style>
  <script type="application/ld+json">{schema(d)}</script>
  <h2 id="mn-title">{e(d["title"])}</h2>{intro}{nav}
{chr(10).join(parts)}{key}
  <p class="mn-allergy"><strong>Allergies:</strong> {e(d["allergy"])}</p>
</section>
"""


def run(settings: Settings, args: dict) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))[:60]
    if not name:
        raise ValueError("Give the business name for the menu.")
    brand = colour(args.get("colour") or "")
    currency = clean(args.get("currency")).upper() or "GBP"
    if currency not in SIGNS:
        raise ValueError(f"Give the currency as one of: {', '.join(SIGNS)}.")
    raw = args.get("sections") or []
    if isinstance(raw, dict):
        raw = [raw]
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_SECTIONS:
        raise ValueError(f"Give 1 to {MAX_SECTIONS} menu sections, e.g. 'Breakfast' and 'Drinks'.")
    used, sections, total = set(), [], 0
    for i, sec in enumerate(raw, 1):
        if not isinstance(sec, dict):
            raise ValueError(f"Give section {i} as a title and its dishes.")
        title = clean(sec.get("title"))[:40]
        if not title:
            raise ValueError(f"Give section {i} a title, e.g. 'Mains'.")
        items_raw = sec.get("items") or []
        if not isinstance(items_raw, list) or not 1 <= len(items_raw) <= MAX_ITEMS:
            raise ValueError(f"Give '{title}' 1 to {MAX_ITEMS} dishes.")
        items = []
        for j, it in enumerate(items_raw, 1):
            if not isinstance(it, dict) or not clean(it.get("name")):
                raise ValueError(f"Give dish {j} in '{title}' a name and a price.")
            price = price_text(it.get("price"), SIGNS[currency])
            amount = None
            m = re.fullmatch(r"\D{0,3}([\d,]+(?:\.\d{1,2})?)", price)
            if m:
                amount = float(m.group(1).replace(",", ""))
            tags = []
            for t in it.get("tags") or []:
                key = ALIASES.get(clean(t).lower(), clean(t).lower())
                if key not in TAGS:
                    raise ValueError(f"'{clean(t)}' isn't a label I know; use: {', '.join(TAGS)}.")
                if key not in tags:
                    tags.append(key)
            if "vg" in tags and "v" in tags:
                tags.remove("v")
            desc = clean(it.get("description"))
            if len(desc) > 140:
                raise ValueError(f"Keep the description for '{clean(it.get('name'))}' under 140 letters.")
            items.append({"name": clean(it.get("name"))[:60], "price": price, "amount": amount, "tags": tags,
                          "desc": desc})
        total += len(items)
        sections.append({"title": title, "id": slug(title, used), "items": items,
                         "note": clean(sec.get("note"))[:120]})
    allergy = clean(args.get("allergy"))[:240] or ("Please tell us about any allergies or intolerances before you "
                                                   "order. Full allergen information is available on request.")
    d = {"name": name, "brand": brand, "currency": currency, "sections": sections, "allergy": allergy,
         "title": clean(args.get("title"))[:80] or "Our menu", "intro": clean(args.get("intro"))[:240]}
    code = block(d)
    preview = (f"<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               f"content=\"width=device-width, initial-scale=1\">\n<title>{html.escape(name)} | Menu</title>\n"
               "<style>html{scroll-behavior:smooth}@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}}"
               "</style>\n</head>\n<body style=\"margin:0;padding:56px 0;background:#fafafa\">\n" + code
               + "</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "menu.html").write_text(code, encoding="utf-8")
    (path / "menu-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    tips = ["Check every price and allergen label with the owner before it goes live."]
    if not any(it["tags"] for s in sections for it in s["items"]):
        tips.append("Add labels like vegan or gluten free where they apply; people filter by them.")
    word = "dish" if total == 1 else "dishes"
    return (f"Made a menu for {name} with {len(sections)} section{'s' if len(sections) > 1 else ''} and {total} "
            f"{word} in {where}: menu.html to paste into the page and menu-preview.html to check it. "
            + " ".join(tips)).strip()


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_menu_section",
        "description": "Make a paste-in food and drink menu for a café, restaurant or takeaway website in the brand "
                       "colour: 1-8 sections of 1-20 dishes each (name, price, optional description and labels: "
                       "v, vg, gf, df, spicy, new, popular), jump buttons to each section, a labels key, an allergy "
                       "line and schema.org Menu data. Two columns on laptops, one on phones, no JavaScript. Saves "
                       "menu.html and a preview in Kinetic Web Designs/<name>/web. (For a printed A4 price list use "
                       "make_price_list.) Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#c2410c'."},
                "currency": {"type": "string", "enum": list(SIGNS), "description": "Default GBP."},
                "title": {"type": "string", "description": "Heading (default 'Our menu')."},
                "intro": {"type": "string"},
                "allergy": {"type": "string", "description": "Own allergy wording (a default is used)."},
                "sections": {"type": "array", "description": "1-8 sections.", "items": {
                    "type": "object", "properties": {
                        "title": {"type": "string"},
                        "note": {"type": "string", "description": "e.g. 'Served 8am to 11:30am'."},
                        "items": {"type": "array", "items": {"type": "object", "properties": {
                            "name": {"type": "string"},
                            "price": {"type": ["number", "string"], "description": "e.g. 8.5, or 'Market price'."},
                            "description": {"type": "string"},
                            "tags": {"type": "array", "items": {"type": "string", "enum": list(TAGS)}}},
                            "required": ["name", "price"]}}},
                    "required": ["title", "items"]}},
            },
            "required": ["name", "colour", "sections"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
