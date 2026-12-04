"""Trust strips: the "Fully insured · Gas Safe registered · 5★ on Google · Free quotes" row on a trade website.

It answers "can I trust them?" before anyone has to ask.

make_trust_strip turns 2 to 6 short badges into a paste-in HTML block in the brand colour. Each badge has a small line
icon (picked from its words, e.g. a shield for "insured", a star for reviews, a clock for "same day"), a bold title and
an optional detail ("Reg. no. 123456"), and can link to the place people can check it (the Gas Safe register, the
Google reviews page). Optional member logos (e.g. trade body logos) sit in a calm grey row underneath, with alt text
required. Styles: "plain" (white), "tint" (pale brand tint) or "band" (brand colour). Badges sit in one row on a laptop
and wrap two by two on a phone, every colour pair passes WCAG AA and nothing needs JavaScript. Only show schemes the
business really belongs to. Saves trust.html and trust-preview.html in Kinetic Web Designs/<name>/web.
"""

import html
import re

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on
from design_services import ICONS, guess, svg
from design_social import mix

NAMES = {"make_trust_strip"}
STYLES = ("plain", "tint", "band")
MIN_BADGES, MAX_BADGES = 2, 6
MAX_LOGOS = 6
LINK = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]*|#[\w-]*)$")
SRC = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]+)$")
SCHEMES = ("gas safe", "niceic", "napit", "checkatrade", "trustmark", "which? trusted", "fensa", "federation of master",
           "rated people", "trustpilot", "feefo")


def colours(brand: str, style: str) -> dict:
    if style == "band":
        bg = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
        text = on(bg)
        return {"bg": bg, "text": text, "soft": text, "icon": text}
    bg = "#ffffff" if style == "plain" else "#%02x%02x%02x" % mix(brand, "#ffffff", 0.9)
    icon = brand if ratio(brand, bg) >= AA else fix(brand, bg, AA)
    return {"bg": bg, "text": "#18181b", "soft": "#3f3f46", "icon": icon}


def badge(b: dict) -> str:
    e = html.escape
    detail = f'<span class="tr-detail">{e(b["detail"])}</span>' if b["detail"] else ""
    words = f'<span class="tr-words"><strong>{e(b["title"])}</strong>{detail}</span>'
    if b["link"]:
        new_tab = ' target="_blank" rel="noopener"' if b["link"].startswith("https://") else ""
        words = f'<a href="{e(b["link"])}"{new_tab}>{words}</a>'
    return f'    <li><span class="tr-icon">{svg(b["icon"])}</span>{words}</li>'


def block(d: dict) -> str:
    e = html.escape
    c = colours(d["brand"], d["style"])
    n = len(d["badges"])
    mid = 2 if n == 4 else min(n, 3)
    badges = "\n".join(badge(b) for b in d["badges"])
    logos = ""
    if d["logos"]:
        imgs = "\n".join(f'    <li><img src="{e(g["src"])}" alt="{e(g["alt"])}" height="48" loading="lazy" '
                         'decoding="async"></li>' for g in d["logos"])
        logos = f'\n  <ul class="tr-logos" role="list" aria-label="Member of">\n{imgs}\n  </ul>'
    title = f'\n  <h2 class="tr-title">{e(d["title"])}</h2>' if d["title"] else ""
    label = 'aria-labelledby="tr-title"' if d["title"] else 'aria-label="Why you can trust us"'
    title = title.replace('class="tr-title"', 'class="tr-title" id="tr-title"')
    return f"""<!-- Trust strip for {e(d["name"])}: paste this just under the hero. Keep every badge true. -->
<section class="trust {d["style"]}" {label}
         style="--tr-bg:{c["bg"]};--tr-text:{c["text"]};--tr-soft:{c["soft"]};--tr-icon:{c["icon"]}">
  <style>
    .trust {{ font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; background: var(--tr-bg);
             color: var(--tr-text); padding: clamp(1.5rem, 4vw, 2.25rem) 1rem; }}
    .trust.plain {{ border-block: 1px solid #e4e4e7; }}
    .tr-title {{ margin: 0 auto 1.25rem; text-align: center; font-size: clamp(1.2rem, 3vw, 1.5rem); }}
    .tr-list {{ list-style: none; margin: 0 auto; padding: 0; max-width: {min(72, 17 * n)}rem; display: grid;
               gap: 1.25rem 1.5rem; grid-template-columns: repeat({n}, minmax(0, 1fr)); }}
    .tr-list li {{ display: flex; align-items: center; gap: .75rem; min-width: 0; }}
    .tr-icon {{ flex: 0 0 auto; display: grid; place-items: center; width: 2.75rem; height: 2.75rem;
               border-radius: 50%; color: var(--tr-icon); border: 2px solid currentColor; }}
    .tr-icon svg {{ width: 1.4rem; height: 1.4rem; }}
    .tr-words {{ display: flex; flex-direction: column; line-height: 1.3; min-width: 0; }}
    .tr-words strong {{ font-size: 1rem; }}
    .tr-detail {{ font-size: .85rem; color: var(--tr-soft); }}
    .tr-list a {{ color: inherit; text-decoration: none; }}
    .tr-list a strong {{ text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 3px; }}
    .tr-list a:focus-visible {{ outline: 3px solid var(--tr-icon); outline-offset: 3px; border-radius: 4px; }}
    .tr-logos {{ list-style: none; margin: 1.5rem auto 0; padding: 0; display: flex; flex-wrap: wrap;
                gap: 1rem 2rem; justify-content: center; align-items: center; }}
    .tr-logos img {{ display: block; height: 48px; width: auto; max-width: 9rem; object-fit: contain;
                    filter: grayscale(1); opacity: .85; }}
    @media (max-width: 52rem) {{ .tr-list {{ grid-template-columns: repeat({mid}, minmax(0, 1fr)); }} }}
    @media (max-width: 34rem) {{
      .tr-list {{ grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1rem; }}
      .tr-icon {{ width: 2.25rem; height: 2.25rem; }} .tr-words strong {{ font-size: .92rem; }}
    }}
  </style>{title}
  <ul class="tr-list" role="list">
{badges}
  </ul>{logos}
</section>
"""


def run(settings: Settings, args: dict) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))
    if not name:
        raise ValueError("Give the business name for the trust strip.")
    brand = colour(args.get("colour") or "")
    style = clean(args.get("style")) or "tint"
    if style not in STYLES:
        raise ValueError("Style can be plain (white), tint (pale brand tint) or band (brand colour).")
    raw = args.get("badges") or []
    if not isinstance(raw, list) or not MIN_BADGES <= len(raw) <= MAX_BADGES:
        raise ValueError(f"Give {MIN_BADGES} to {MAX_BADGES} badges; 3 or 4 reads best.")
    badges = []
    for i, item in enumerate(raw, 1):
        item = item if isinstance(item, dict) else {"title": item}
        title = clean(item.get("title"))
        if not title:
            raise ValueError(f"Badge {i} needs a title, e.g. 'Fully insured'.")
        if len(title) > 32:
            raise ValueError(f"Keep '{title[:24]}...' under 32 letters; 2 to 4 words reads best.")
        detail = clean(item.get("detail"))
        if len(detail) > 40:
            raise ValueError(f"Keep the detail for '{title}' under 40 letters.")
        link = clean(item.get("link"))
        if link and not LINK.match(link):
            raise ValueError(f"The link for '{title}' isn't one I can use; give https://..., /page or #section.")
        icon = clean(item.get("icon")).lower()
        if icon and icon not in ICONS:
            raise ValueError(f"Icon can be {', '.join(sorted(ICONS))}.")
        if not icon:
            low = title.lower()
            icon = "star" if ("★" in title or "review" in low or "rated" in low) else guess(f"{title} {detail}")
        badges.append({"title": title, "detail": detail, "link": link, "icon": icon})
    logos = []
    raw_logos = args.get("logos") or []
    if not isinstance(raw_logos, list) or len(raw_logos) > MAX_LOGOS:
        raise ValueError(f"Give up to {MAX_LOGOS} member logos.")
    for item in raw_logos:
        item = item if isinstance(item, dict) else {}
        src, alt = clean(item.get("src")), clean(item.get("alt"))
        if not SRC.match(src):
            raise ValueError("Give each logo as a https:// address or a site path like /img/gas-safe.svg.")
        if not alt:
            raise ValueError("Each logo needs alt text naming the scheme, e.g. 'Gas Safe Register'.")
        logos.append({"src": src, "alt": alt[:80]})
    d = {"name": name, "brand": brand, "style": style, "badges": badges, "logos": logos,
         "title": clean(args.get("title"))[:60]}
    code = block(d)
    preview = (f"<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               f"content=\"width=device-width, initial-scale=1\">\n<title>{html.escape(name)} | Trust strip</title>\n"
               "</head>\n<body style=\"margin:0;padding:48px 0;background:#fff\">\n" + code + "</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "trust.html").write_text(code, encoding="utf-8")
    (path / "trust-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    text = " ".join([f'{b["title"]} {b["detail"]}' for b in badges] + [g["alt"] for g in logos]).lower()
    named = [s for s in SCHEMES if s in text]
    tips = []
    if named and not any(b["link"] for b in badges):
        tips.append("Link scheme badges to the public register so people can check them.")
    return (f"Made a trust strip for {name} with {len(badges)} badges in {where}: trust.html to paste just under the "
            "hero and trust-preview.html to check it. Only show schemes and ratings the business really has; using a "
            "scheme's name or logo without being a member breaks UK advertising rules and the scheme's terms. "
            + " ".join(tips)).strip()


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_trust_strip",
        "description": "Make a paste-in trust strip for a website in the brand colour: 2-6 badges like 'Fully "
                       "insured', 'Gas Safe registered' (with reg. no.), '5★ on Google', 'Free quotes', each with a "
                       "matching line icon and an optional link to check it, plus optional member logos. Plain, tint "
                       "or band style, one row on laptops, two by two on phones, AA contrast, no JavaScript. Saves "
                       "trust.html and a preview in Kinetic Web Designs/<name>/web. Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#c2410c'."},
                "badges": {"type": "array", "description": "2-6 true badges.", "items": {
                    "type": "object", "properties": {
                        "title": {"type": "string", "description": "e.g. 'Gas Safe registered'."},
                        "detail": {"type": "string", "description": "e.g. 'Reg. no. 123456'."},
                        "link": {"type": "string", "description": "Where to check it (https://...)."},
                        "icon": {"type": "string", "enum": sorted(ICONS),
                                 "description": "Default: picked from the words."}},
                    "required": ["title"]}},
                "style": {"type": "string", "enum": list(STYLES), "description": "Default tint."},
                "title": {"type": "string", "description": "Optional heading, e.g. 'Why choose us'."},
                "logos": {"type": "array", "description": "Up to 6 member logos.", "items": {
                    "type": "object", "properties": {"src": {"type": "string"}, "alt": {"type": "string"}},
                    "required": ["src", "alt"]}},
            },
            "required": ["name", "colour", "badges"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
