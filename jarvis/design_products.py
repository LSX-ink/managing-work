"""Product grids: a "Shop our favourites" section of 2 to 12 product cards for a small online shop or a café's treats.

make_product_grid turns products into a paste-in HTML block in the brand colour. Each card has a square photo (with alt
text, lazy-loaded with its size set), the product name, an optional short line, the price in the right currency
(with an optional was-price struck through and a "Sale" tag that is only shown when the was-price is really higher),
an optional "New" or "Sold out" tag, and a "Buy" or "View" button that links to the product page, a Stripe or
SumUp payment link or the shop. Sold-out items keep their card but the button is replaced by a quiet "Sold out" note.
Cards sit up to four across on a laptop and two across on a phone, the whole card is one tap target, prices use
tabular figures, every colour pair passes WCAG AA and nothing needs JavaScript. Saves products.html and
products-preview.html in Kinetic Web Designs/<name>/web.
"""

import html
import re

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on
from design_services import SIGNS
from design_social import mix

NAMES = {"make_product_grid"}
MIN_ITEMS, MAX_ITEMS = 2, 12
LINK = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]*|#[\w-]*|mailto:[^\s\"'<>]+)$")
SRC = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]+)$")
PRICE = re.compile(r"^\d{1,6}(\.\d{1,2})?$")
TAGS = ("new", "sold out", "")


def money(value: str, sign: str) -> str:
    amount = float(value)
    text = f"{amount:,.0f}" if amount == int(amount) else f"{amount:,.2f}"
    return f"{sign}{text}"


def card(p: dict, sign: str, button: str) -> str:
    e = html.escape
    tags = []
    if p["sale"]:
        tags.append('<span class="pg-tag pg-sale">Sale</span>')
    if p["tag"] == "new":
        tags.append('<span class="pg-tag">New</span>')
    if p["tag"] == "sold out":
        tags.append('<span class="pg-tag pg-out">Sold out</span>')
    tag_html = f'\n      <span class="pg-tags">{"".join(tags)}</span>' if tags else ""
    was = (f' <s class="pg-was"><span class="pg-sr">was </span>{money(p["was"], sign)}</s>' if p["sale"] else "")
    line = f'\n    <p class="pg-line">{e(p["line"])}</p>' if p["line"] else ""
    if p["tag"] == "sold out":
        action = '\n    <p class="pg-soldout">Sold out</p>'
        title = e(p["name"])
    else:
        new_tab = ' target="_blank" rel="noopener"' if p["link"].startswith("https://") else ""
        action = f'\n    <span class="pg-btn" aria-hidden="true">{e(button)}</span>'
        title = f'<a class="pg-link" href="{e(p["link"])}"{new_tab}>{e(p["name"])}</a>'
    return f"""  <li class="pg-card{' pg-is-out' if p['tag'] == 'sold out' else ''}">
    <div class="pg-media">
      <img src="{e(p["photo"])}" alt="{e(p["alt"])}" width="800" height="800" loading="lazy" decoding="async">\
{tag_html}
    </div>
    <h3>{title}</h3>{line}
    <p class="pg-price">{money(p["price"], sign)}{was}</p>{action}
  </li>"""


def block(d: dict) -> str:
    e = html.escape
    brand = d["brand"]
    btn = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    tint = "#%02x%02x%02x" % mix(brand, "#ffffff", 0.9)
    n = len(d["products"])
    cols = 2 if n in (2, 4) else 3 if n in (3, 5, 6, 9) else 4
    cards = "\n".join(card(p, d["sign"], d["button"]) for p in d["products"])
    intro = f'\n  <p class="pg-intro">{e(d["intro"])}</p>' if d["intro"] else ""
    more = ""
    if d["more_url"]:
        more = f'\n  <p class="pg-more"><a href="{e(d["more_url"])}">{e(d["more_text"])}</a></p>'
    return f"""<!-- Products for {e(d["name"])}: paste this block where the shop items should show. -->
<section class="products" aria-labelledby="pg-title"
         style="--pg-btn:{btn};--pg-on:{on(btn)};--pg-accent:{accent};--pg-tint:{tint}">
  <style>
    .products {{ font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: #18181b;
                max-width: {cols * 17 + 4}rem; margin: 0 auto; padding: 0 1rem; }}
    .products h2 {{ text-align: center; font-size: clamp(1.75rem, 4.5vw, 2.5rem); margin: 0 0 .5rem;
                   text-wrap: balance; }}
    .pg-intro {{ text-align: center; color: #52525b; margin: 0 auto; max-width: 40rem; line-height: 1.6; }}
    .pg-grid {{ list-style: none; margin: 2rem 0 0; padding: 0; display: grid; gap: 1.75rem 1.25rem;
               grid-template-columns: repeat({cols}, minmax(0, 1fr)); }}
    .pg-card {{ position: relative; display: flex; flex-direction: column; }}
    .pg-media {{ position: relative; border-radius: 1rem; overflow: hidden; background: var(--pg-tint); }}
    .pg-media img {{ display: block; width: 100%; height: auto; aspect-ratio: 1; object-fit: cover; }}
    .pg-tags {{ position: absolute; top: .6rem; left: .6rem; display: flex; gap: .35rem; }}
    .pg-tag {{ padding: .25rem .6rem; border-radius: 99px; background: #18181b; color: #fff; font-size: .78rem;
              font-weight: 700; letter-spacing: .02em; }}
    .pg-sale {{ background: var(--pg-btn); color: var(--pg-on); }}
    .pg-out {{ background: #52525b; }}
    .pg-is-out img {{ filter: grayscale(.8); opacity: .75; }}
    .pg-card h3 {{ margin: .85rem 0 .2rem; font-size: 1.05rem; line-height: 1.3; }}
    .pg-link {{ color: inherit; text-decoration: none; }}
    .pg-link::after {{ content: ""; position: absolute; inset: 0; border-radius: 1rem; }}
    .pg-link:focus-visible::after {{ outline: 3px solid var(--pg-accent); outline-offset: 4px; }}
    .pg-line {{ margin: 0 0 .3rem; color: #52525b; font-size: .92rem; line-height: 1.45; }}
    .pg-price {{ margin: .2rem 0 .75rem; font-weight: 800; font-size: 1.1rem; font-variant-numeric: tabular-nums; }}
    .pg-was {{ margin-left: .4rem; color: #52525b; font-weight: 500; font-size: .95rem; }}
    .pg-sr {{ position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%);
             white-space: nowrap; }}
    .pg-btn {{ box-sizing: border-box; margin-top: auto; display: inline-flex; align-items: center;
              justify-content: center; min-height: 48px; padding: .7rem 1.2rem; border-radius: .8rem;
              background: var(--pg-btn); color: var(--pg-on); font-weight: 700; }}
    .pg-soldout {{ margin: auto 0 0; min-height: 48px; display: flex; align-items: center; justify-content: center;
                  border: 2px dashed #a1a1aa; border-radius: .8rem; color: #52525b; font-weight: 600; }}
    .pg-more {{ text-align: center; margin: 2rem 0 0; }}
    .pg-more a {{ color: var(--pg-accent); font-weight: 700; }}
    @media (hover: hover) and (prefers-reduced-motion: no-preference) {{
      .pg-media img {{ transition: transform .35s ease; }}
      .pg-card:hover .pg-media img {{ transform: scale(1.04); }}
    }}
    @media (max-width: 52rem) {{ .pg-grid {{ grid-template-columns: repeat({min(cols, 3)}, minmax(0, 1fr)); }} }}
    @media (max-width: 40rem) {{ .pg-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1.25rem .85rem; }}
                                .pg-card h3 {{ font-size: .98rem; }} .pg-btn {{ padding: .6rem .8rem; }} }}
  </style>
  <h2 id="pg-title">{e(d["title"])}</h2>{intro}
  <ul class="pg-grid" role="list">
{cards}
  </ul>{more}
</section>
"""


def run(settings: Settings, args: dict) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))
    if not name:
        raise ValueError("Give the business name for the product grid.")
    brand = colour(args.get("colour") or "")
    currency = clean(args.get("currency")).upper() or "GBP"
    if currency not in SIGNS:
        raise ValueError(f"Currency can be {', '.join(SIGNS)}.")
    raw = args.get("products") or []
    if not isinstance(raw, list) or not MIN_ITEMS <= len(raw) <= MAX_ITEMS:
        raise ValueError(f"Give {MIN_ITEMS} to {MAX_ITEMS} products; 4 or 8 fill the rows best.")
    default_link = clean(args.get("link")) or "#shop"
    products = []
    for i, item in enumerate(raw, 1):
        if not isinstance(item, dict) or not clean(item.get("name")):
            raise ValueError(f"Product {i} needs a name.")
        pname = clean(item["name"])
        if len(pname) > 60:
            raise ValueError(f"Keep '{pname[:40]}...' under 60 letters.")
        price = re.sub(r"^(?:[A-Z]{0,3}\$|£|€|R) ?", "", clean(item.get("price"))).replace(",", "")
        if not PRICE.match(price):
            raise ValueError(f"Give {pname}'s price as a number, e.g. 12.50.")
        was = re.sub(r"^(?:[A-Z]{0,3}\$|£|€|R) ?", "", clean(item.get("was"))).replace(",", "")
        if was and not PRICE.match(was):
            raise ValueError(f"Give {pname}'s old price as a number, e.g. 15.")
        photo = clean(item.get("photo"))
        if not SRC.match(photo):
            raise ValueError(f"Give {pname}'s photo as a https:// address or a site path like /img/cake.webp.")
        link = clean(item.get("link")) or default_link
        if not LINK.match(link):
            raise ValueError(f"{pname}'s link '{link[:60]}' isn't one I can use; give https://..., /page or #section.")
        tag = clean(item.get("tag")).lower()
        if tag not in TAGS:
            raise ValueError("Tag can be 'new' or 'sold out'.")
        line = clean(item.get("line"))
        if len(line) > 90:
            raise ValueError(f"Keep {pname}'s line under 90 letters.")
        products.append({"name": pname, "price": price, "was": was, "sale": bool(was) and float(was) > float(price),
                         "photo": photo, "alt": clean(item.get("alt"))[:150] or pname, "link": link, "tag": tag,
                         "line": line})
    more_url = clean(args.get("more_url"))
    if more_url and not LINK.match(more_url):
        raise ValueError("Give the 'see all' link as https://... or a site path like /shop.")
    d = {"name": name, "brand": brand, "sign": SIGNS[currency], "products": products,
         "title": clean(args.get("title"))[:80] or "Shop our favourites", "intro": clean(args.get("intro"))[:240],
         "button": clean(args.get("button"))[:20] or "Buy now", "more_url": more_url,
         "more_text": clean(args.get("more_text"))[:40] or "See everything in the shop"}
    code = block(d)
    preview = (f"<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               f"content=\"width=device-width, initial-scale=1\">\n<title>{html.escape(name)} | Shop</title>\n"
               "</head>\n<body style=\"margin:0;padding:56px 0;background:#fff\">\n" + code + "</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "products.html").write_text(code, encoding="utf-8")
    (path / "products-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    tips = []
    ignored = [p["name"] for p in products if p["was"] and not p["sale"]]
    if ignored:
        tips.append(f"I left off the old price for {', '.join(ignored)} because it isn't higher than the new one.")
    if any(p["sale"] for p in products):
        tips.append("Only show a 'was' price the item really sold at; UK pricing rules ban made-up discounts.")
    return (f"Made a product grid for {name} with {len(products)} products in {where}: products.html to paste into "
            "the page and products-preview.html to check it. " + " ".join(tips)).strip()


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_product_grid",
        "description": "Make a paste-in 'Shop our favourites' product grid for a website in the brand colour: 2-12 "
                       "cards with square photo, name, short line, price (with optional was-price and Sale tag), "
                       "optional New or Sold out tag, and a Buy button linking to the product page or a Stripe/SumUp "
                       "link. 4 across on laptops, 2 on phones, AA contrast, no JavaScript. Saves products.html and "
                       "a preview in Kinetic Web Designs/<name>/web. Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#c2410c'."},
                "currency": {"type": "string", "enum": list(SIGNS), "description": "Default GBP."},
                "products": {"type": "array", "description": "2-12 products.", "items": {
                    "type": "object", "properties": {
                        "name": {"type": "string"}, "price": {"type": "string", "description": "e.g. '12.50'."},
                        "was": {"type": "string", "description": "Optional old price, e.g. '15'."},
                        "photo": {"type": "string", "description": "Square photo (https or /img/...)."},
                        "alt": {"type": "string"}, "line": {"type": "string", "description": "Short line."},
                        "link": {"type": "string", "description": "Product page or payment link."},
                        "tag": {"type": "string", "enum": ["new", "sold out"]}},
                    "required": ["name", "price", "photo"]}},
                "title": {"type": "string", "description": "Heading (default 'Shop our favourites')."},
                "intro": {"type": "string"},
                "button": {"type": "string", "description": "Button words (default 'Buy now')."},
                "link": {"type": "string", "description": "Default link for products without one (#shop)."},
                "more_url": {"type": "string", "description": "Optional 'see everything' link, e.g. /shop."},
                "more_text": {"type": "string"},
            },
            "required": ["name", "colour", "products"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
