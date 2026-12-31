"""Price lists: a clear service price list for a salon, barber, beauty room, groomer, cleaner or trade website.

make_price_list turns 1 to 8 groups (e.g. "Cuts", "Colour", "Treatments"), each with 1 to 25 services (name, price,
and optionally "from", how long it takes, and a one-line note), into a paste-in HTML block. Each line shows the
service name, a dotted leader and the price, with the time ("45 min", "1 hr 30 min") and note underneath, so it
reads like a printed salon board. Any service can have its own Book link, and the whole list can end with one big
booking button and a small line such as "Prices may vary with hair length". Two columns of groups on a laptop, one
on a phone, schema.org OfferCatalog for search engines, every colour pair passes WCAG AA, no JavaScript. Saves
price-list.html and price-list-preview.html in Kinetic Web Designs/<name>/web.
"""

import html
import json
import re

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on
from design_pricing import SIGNS, money, number, safe_link

NAMES = {"make_price_list"}
MAX_GROUPS, MAX_ITEMS = 8, 25


def clean(v, n: int = 200) -> str:
    return " ".join(str(v or "").split())[:n]


def duration(v) -> tuple[str, str]:
    """('1 hr 30 min', 'PT1H30M') from minutes, or ('', '') when not given."""
    if v in (None, ""):
        return "", ""
    if isinstance(v, bool) or not isinstance(v, (int, float, str)):
        raise ValueError("Give how long a service takes in minutes, like 45.")
    try:
        mins = int(float(str(v).strip()))
    except ValueError:
        raise ValueError(f"'{clean(v, 20)}' isn't a number of minutes; give how long it takes, like 45.") from None
    if not 5 <= mins <= 720:
        raise ValueError("Times must be between 5 minutes and 12 hours.")
    h, m = divmod(mins, 60)
    text = " ".join(p for p in (f"{h} hr" if h else "", f"{m} min" if m else "") if p)
    return text, f"PT{f'{h}H' if h else ''}{f'{m}M' if m else ''}"


def parse(groups, currency: str) -> list[dict]:
    if not isinstance(groups, list) or not 1 <= len(groups) <= MAX_GROUPS:
        raise ValueError(f"Give 1-{MAX_GROUPS} groups of services, like Cuts and Colour.")
    out = []
    for gi, g in enumerate(groups, 1):
        if not isinstance(g, dict):
            raise ValueError(f"Group {gi} needs a title and its services.")
        title = clean(g.get("title"), 50)
        if not title:
            raise ValueError(f"Group {gi} needs a title, like 'Cuts'.")
        items = g.get("services")
        if not isinstance(items, list) or not 1 <= len(items) <= MAX_ITEMS:
            raise ValueError(f"'{title}' needs 1-{MAX_ITEMS} services.")
        rows = []
        for ii, it in enumerate(items, 1):
            if not isinstance(it, dict) or not clean(it.get("name"), 70):
                raise ValueError(f"Service {ii} in '{title}' needs a name.")
            name = clean(it.get("name"), 70)
            if it.get("price") in (None, ""):
                raise ValueError(f"'{name}' needs a price (a number, or words like 'Ask us').")
            price = money(it.get("price"), currency)
            amount = number(it.get("price"))
            start = bool(it.get("from")) and amount is not None
            time_text, time_iso = duration(it.get("minutes"))
            link = safe_link(str(it["book"])) if it.get("book") else ""
            rows.append({"name": name, "price": ("from " if start else "") + price, "amount": amount, "from": start,
                         "time": time_text, "iso": time_iso, "note": clean(it.get("note"), 120), "book": link})
        out.append({"title": title, "intro": clean(g.get("intro"), 160), "items": rows})
    return out


def schema(d: dict) -> str:
    offers = []
    for g in d["groups"]:
        for it in g["items"]:
            if it["amount"] is None:
                continue
            offer = {"@type": "Offer", "itemOffered": {"@type": "Service", "name": it["name"],
                                                       "category": g["title"]}, "priceCurrency": d["currency"]}
            if it["from"]:
                offer["priceSpecification"] = {"@type": "PriceSpecification", "minPrice": it["amount"],
                                               "priceCurrency": d["currency"]}
            else:
                offer["price"] = it["amount"]
            offers.append(offer)
    data = {"@context": "https://schema.org", "@type": "OfferCatalog", "name": f"{d['name']} price list",
            "itemListElement": offers}
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


def block(d: dict) -> str:
    e = html.escape
    brand = d["brand"]
    btn = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    parts = []
    for g in d["groups"]:
        rows = []
        for it in g["items"]:
            meta = " · ".join(e(x) for x in (it["time"], it["note"]) if x)
            book = (f' <a class="pl-book" href="{e(it["book"])}">Book<span class="pl-sr"> {e(it["name"])}</span></a>'
                    if it["book"] else "")
            rows.append(f'<li><div class="pl-line"><span class="pl-name">{e(it["name"])}</span>'
                        f'<span class="pl-dots" aria-hidden="true"></span><span class="pl-price">{e(it["price"])}'
                        f"</span></div>" + (f'<p class="pl-meta">{meta}{book}</p>' if meta or book else "")
                        + "</li>")
        intro = f'<p class="pl-intro">{e(g["intro"])}</p>' if g["intro"] else ""
        parts.append(f'<div class="pl-group"><h3>{e(g["title"])}</h3>{intro}<ul>{"".join(rows)}</ul></div>')
    cta = f'<p class="pl-cta"><a href="{e(d["book"])}">{e(d["button"])}</a></p>' if d["book"] else ""
    note = f'<p class="pl-note">{e(d["note"])}</p>' if d["note"] else ""
    return f"""<section class="pl" aria-labelledby="pl-title">
<style>
.pl{{--pl-brand:{btn};--pl-on:{on(btn)};--pl-accent:{accent};box-sizing:border-box;max-width:72rem;margin:0 auto;
padding:3rem 1.25rem;color:#18181b;font:1rem/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}}
.pl *{{box-sizing:border-box}}
.pl h2{{margin:0 0 .5rem;text-align:center;font-size:clamp(1.6rem,4vw,2.3rem);line-height:1.2}}
.pl .pl-lead{{margin:0 auto 2.25rem;max-width:40rem;text-align:center;color:#52525b}}
.pl .pl-groups{{display:grid;gap:1.5rem 3rem}}
@media (min-width:820px){{.pl .pl-groups{{grid-template-columns:1fr 1fr}}}}
.pl .pl-group{{break-inside:avoid}}
.pl h3{{margin:0 0 .25rem;padding-bottom:.4rem;border-bottom:3px solid var(--pl-brand);font-size:1.3rem;
color:var(--pl-accent)}}
.pl .pl-intro{{margin:.4rem 0 0;color:#52525b;font-size:.95rem}}
.pl ul{{margin:0;padding:0;list-style:none}}
.pl li{{padding:.8rem 0;border-bottom:1px solid #f0f0f1}}
.pl .pl-line{{display:flex;align-items:baseline;gap:.5rem;font-weight:650}}
.pl .pl-name{{min-width:0;overflow-wrap:anywhere}}
.pl .pl-dots{{flex:1;min-width:1rem;border-bottom:2px dotted #c4c4c8;transform:translateY(-.3em)}}
.pl .pl-price{{flex-shrink:0;white-space:nowrap;font-variant-numeric:tabular-nums}}
.pl .pl-meta{{margin:.2rem 0 0;color:#52525b;font-size:.9rem}}
.pl .pl-book{{margin-left:.5rem;font-weight:700;color:var(--pl-accent);text-underline-offset:3px}}
.pl .pl-book:focus-visible,.pl .pl-cta a:focus-visible{{outline:3px solid var(--pl-accent);outline-offset:3px;
border-radius:4px}}
.pl .pl-sr{{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}}
.pl .pl-cta{{margin:2.5rem 0 0;text-align:center}}
.pl .pl-cta a{{display:inline-flex;align-items:center;min-height:48px;padding:.75rem 2rem;border-radius:999px;
background:var(--pl-brand);color:var(--pl-on);font-weight:700;text-decoration:none}}
.pl .pl-note{{margin:1rem 0 0;text-align:center;color:#52525b;font-size:.9rem}}
</style>
<script type="application/ld+json">{schema(d)}</script>
  <h2 id="pl-title">{e(d["title"])}</h2>
  {f'<p class="pl-lead">{e(d["intro"])}</p>' if d["intro"] else ""}
  <div class="pl-groups">{"".join(parts)}</div>
  {cta}{note}
</section>
"""


def run(settings: Settings, args: dict) -> str:
    name = clean(args.get("name"), 60)
    if not name:
        raise ValueError("Give the business name for the price list.")
    brand = colour(args.get("colour") or "")
    currency = clean(args.get("currency"), 3).upper() or "GBP"
    if currency not in SIGNS:
        raise ValueError(f"Give currency as one of {', '.join(SIGNS)}.")
    groups = parse(args.get("groups"), currency)
    book = safe_link(str(args["book_link"])) if args.get("book_link") else ""
    d = {"name": name, "brand": brand, "currency": currency, "groups": groups, "book": book,
         "title": clean(args.get("title"), 80) or "Prices", "intro": clean(args.get("intro"), 200),
         "button": clean(args.get("button"), 30) or "Book an appointment", "note": clean(args.get("note"), 200)}
    html_block = block(d)
    preview = ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               "content=\"width=device-width, initial-scale=1\">\n"
               f"<title>{html.escape(name)} | Price list</title>\n</head>\n<body style=\"margin:0\">\n{html_block}"
               "</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "price-list.html").write_text(html_block, encoding="utf-8")
    (path / "price-list-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    count = sum(len(g["items"]) for g in groups)
    words = [it["name"] for g in groups for it in g["items"] if it["amount"] is None]
    tip = (f" {', '.join(words[:3])} show{'s' if len(words) == 1 else ''} words instead of a price, so search "
           f"engines skip {'it' if len(words) == 1 else 'them'}." if words else "")
    return (f"Made a price list for {name} with {count} service{'s' if count != 1 else ''} in {len(groups)} "
            f"group{'s' if len(groups) != 1 else ''} in {where}: price-list.html to paste into the page and "
            f"price-list-preview.html to look at it.{tip}")


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_price_list",
        "description": "Make a paste-in service price list for a salon, barber, beauty, groomer, cleaner or trade "
                       "website in the brand colour: 1-8 groups (e.g. Cuts, Colour) of 1-25 services with name, "
                       "dotted leader and price ('from' allowed), how long it takes, a note and an optional Book "
                       "link each, plus a booking button and small print. Two columns on a laptop, schema.org "
                       "OfferCatalog, WCAG AA, no JavaScript. Saves price-list.html and a preview in "
                       "Kinetic Web Designs/<name>/web. Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#7c3aed'."},
                "currency": {"type": "string", "description": "GBP (default), USD, EUR, ZAR, ..."},
                "groups": {"type": "array", "description": "1-8 groups.", "items": {
                    "type": "object", "properties": {
                        "title": {"type": "string"}, "intro": {"type": "string"},
                        "services": {"type": "array", "items": {"type": "object", "properties": {
                            "name": {"type": "string"},
                            "price": {"type": ["number", "string"], "description": "e.g. 25 or 'Ask us'."},
                            "from": {"type": "boolean", "description": "Show 'from' before the price."},
                            "minutes": {"type": "number", "description": "How long it takes."},
                            "note": {"type": "string"}, "book": {"type": "string", "description": "Booking link."}},
                            "required": ["name", "price"]}}},
                    "required": ["title", "services"]}},
                "title": {"type": "string", "description": "Heading (default 'Prices')."},
                "intro": {"type": "string"},
                "book_link": {"type": "string", "description": "Link for the big booking button."},
                "button": {"type": "string", "description": "Button words (default 'Book an appointment')."},
                "note": {"type": "string", "description": "Small print, e.g. 'Prices may vary with hair length'."},
            },
            "required": ["name", "colour", "groups"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
