"""Our promise: a guarantee section with a round seal ("100% happy or we come back free") and the promises behind it.

make_promise_section turns a short seal line and 2 to 5 promises into a paste-in HTML block in the brand colour. On
the left (on top on a phone) is a crisp SVG seal drawn by Alfred: a scalloped rosette with the seal line curved round
the ring and a big word or number in the middle ("100%", "5 yr", "Free"). Beside it sit the heading, a short
paragraph and the promises, each with its own tick, a bold line and a sentence. An optional small-print line keeps
it honest ("Applies to work booked after 1 Jan") and an optional button leads to booking. The seal is also saved on
its own as promise-seal.svg for flyers, vans and social posts. Every colour pair passes WCAG AA, no JavaScript.
Saves promise.html, promise-preview.html and promise-seal.svg in Kinetic Web Designs/<name>/web.
"""

import html
import math
import re

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on
from design_pricing import safe_link

NAMES = {"make_promise_section"}
MIN_PROMISES, MAX_PROMISES = 2, 5
TICK = '<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><circle cx="12" cy="12" r="11" ' \
       'fill="currentColor"/><path d="M7 12.5l3.2 3.2L17 9" fill="none" stroke="#fff" stroke-width="2.4" ' \
       'stroke-linecap="round" stroke-linejoin="round"/></svg>'


def clean(v, n: int = 200) -> str:
    return " ".join(str(v or "").split())[:n]


def rosette(points: int = 24, outer: float = 96, inner: float = 88) -> str:
    """A scalloped seal edge as one SVG path, centred on 100,100."""
    out = []
    for i in range(points * 2):
        r = outer if i % 2 == 0 else inner
        a = math.pi * i / points - math.pi / 2
        out.append(f"{100 + r * math.cos(a):.2f},{100 + r * math.sin(a):.2f}")
    return "M" + " L".join(out) + "Z"


def seal(d: dict, uid: str, standalone: bool = False) -> str:
    e = html.escape
    fill, ink = d["seal_bg"], d["seal_ink"]
    ring = e(d["ring"].upper())
    size = 'width="600" height="600" ' if standalone else ""
    head = '<?xml version="1.0" encoding="UTF-8"?>\n' if standalone else ""
    label = e(f'{d["big"]} {d["ring"]}'.strip())
    fs = 30 if len(d["big"]) <= 4 else 24 if len(d["big"]) <= 6 else 19
    return (f'{head}<svg xmlns="http://www.w3.org/2000/svg" {size}viewBox="0 0 200 200" role="img" '
            f'aria-label="{label}"><defs><path id="{uid}-arc" d="M 100,162 a 62,62 0 1,1 0,-124 '
            f'a 62,62 0 1,1 0,124"/></defs>'
            f'<path d="{rosette()}" fill="{fill}"/>'
            f'<circle cx="100" cy="100" r="78" fill="none" stroke="{ink}" stroke-width="1.5" opacity=".55"/>'
            f'<circle cx="100" cy="100" r="47" fill="none" stroke="{ink}" stroke-width="1.5" opacity=".55"/>'
            f'<text fill="{ink}" font-family="system-ui,-apple-system,Segoe UI,sans-serif" font-size="12.5" '
            f'font-weight="700" letter-spacing="2.2"><textPath href="#{uid}-arc" startOffset="50%" '
            f'text-anchor="middle">\u2605 {ring} \u2605</textPath></text>'
            f'<text x="100" y="{100 + fs * 0.36:.1f}" text-anchor="middle" fill="{ink}" '
            f'font-family="system-ui,-apple-system,Segoe UI,sans-serif" font-size="{fs}" font-weight="800">'
            f'{e(d["big"])}</text></svg>')


def block(d: dict) -> str:
    e = html.escape
    items = "".join(f'<li>{TICK}<div><strong>{e(p["title"])}</strong>'
                    + (f"<span>{e(p['text'])}</span>" if p["text"] else "") + "</div></li>" for p in d["promises"])
    intro = f'<p class="pm-intro">{e(d["intro"])}</p>' if d["intro"] else ""
    btn = f'<a class="pm-btn" href="{e(d["link"])}">{e(d["button"])}</a>' if d["link"] else ""
    small = f'<p class="pm-small">{e(d["small"])}</p>' if d["small"] else ""
    return f"""<section class="pm" aria-labelledby="pm-title">
<style>
.pm{{--pm-brand:{d["btn"]};--pm-on:{on(d["btn"])};--pm-accent:{d["accent"]};box-sizing:border-box;max-width:68rem;
margin:0 auto;padding:3rem 1.25rem;color:#18181b;font:1rem/1.6 system-ui,-apple-system,"Segoe UI",sans-serif}}
.pm *{{box-sizing:border-box}}
.pm .pm-wrap{{display:grid;gap:2rem;align-items:center;justify-items:center;padding:2rem 1.5rem;border-radius:1.5rem;
background:color-mix(in srgb,var(--pm-brand) 6%,#fff);border:1px solid color-mix(in srgb,var(--pm-brand) 18%,#fff)}}
.pm .pm-seal{{width:min(15rem,70vw);filter:drop-shadow(0 14px 22px rgba(0,0,0,.18))}}
.pm .pm-seal svg{{display:block;width:100%;height:auto}}
.pm .pm-words{{width:100%}}
.pm h2{{margin:0 0 .5rem;font-size:clamp(1.6rem,4vw,2.3rem);line-height:1.15}}
.pm .pm-intro{{margin:0 0 1.25rem;color:#3f3f46}}
.pm ul{{display:grid;gap:.9rem;margin:0 0 1.5rem;padding:0;list-style:none}}
.pm li{{display:flex;gap:.75rem;align-items:flex-start}}
.pm li svg{{flex-shrink:0;margin-top:.15rem;color:var(--pm-accent)}}
.pm li strong{{display:block;line-height:1.35}}
.pm li span{{display:block;color:#52525b;font-size:.95rem}}
.pm .pm-btn{{display:inline-flex;align-items:center;min-height:48px;padding:.7rem 1.6rem;border-radius:999px;
background:var(--pm-brand);color:var(--pm-on);font-weight:700;text-decoration:none}}
.pm .pm-btn:focus-visible{{outline:3px solid var(--pm-accent);outline-offset:3px}}
.pm .pm-small{{margin:1rem 0 0;color:#52525b;font-size:.85rem}}
@media (min-width:780px){{.pm .pm-wrap{{grid-template-columns:auto 1fr;gap:3rem;padding:2.75rem 3rem}}}}
</style>
  <div class="pm-wrap">
    <div class="pm-seal">{seal(d, "pm-seal")}</div>
    <div class="pm-words">
      <h2 id="pm-title">{e(d["title"])}</h2>
      {intro}
      <ul>{items}</ul>
      {btn}{small}
    </div>
  </div>
</section>
"""


def run(settings: Settings, args: dict) -> str:
    name = clean(args.get("name"), 60)
    if not name:
        raise ValueError("Give the business name for the promise section.")
    brand = colour(args.get("colour") or "")
    big = clean(args.get("seal_big"), 8) or "100%"
    ring = clean(args.get("seal_ring"), 26) or "Satisfaction guaranteed"
    promises = args.get("promises")
    if not isinstance(promises, list) or not MIN_PROMISES <= len(promises) <= MAX_PROMISES:
        raise ValueError(f"Give {MIN_PROMISES}-{MAX_PROMISES} promises, like 'Fixed price before we start'.")
    out = []
    for i, p in enumerate(promises, 1):
        title = clean(p.get("title") if isinstance(p, dict) else p, 80)
        if not title:
            raise ValueError(f"Promise {i} is empty; give a short line like 'We tidy up every day'.")
        out.append({"title": title, "text": clean(p.get("text"), 200) if isinstance(p, dict) else ""})
    link = safe_link(str(args["link"])) if args.get("link") else ""
    btn = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    d = {"brand": brand, "btn": btn, "accent": accent, "seal_bg": btn, "seal_ink": on(btn), "big": big, "ring": ring,
         "promises": out, "title": clean(args.get("title"), 80) or "Our promise to you",
         "intro": clean(args.get("intro"), 240), "link": link, "button": clean(args.get("button"), 30) or "Book now",
         "small": clean(args.get("small_print"), 200)}
    if re.search(r"\b(guarantee|guaranteed)\b", " ".join([ring, d["title"]] + [p["title"] for p in out]), re.I) \
            and not d["small"]:
        tip = " Add small_print saying what the guarantee covers, so nobody can say it was unclear."
    else:
        tip = ""
    html_block = block(d)
    preview = ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               "content=\"width=device-width, initial-scale=1\">\n"
               f"<title>{html.escape(name)} | Our promise</title>\n</head>\n<body style=\"margin:0\">\n{html_block}"
               "</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "promise.html").write_text(html_block, encoding="utf-8")
    (path / "promise-preview.html").write_text(preview, encoding="utf-8")
    (path / "promise-seal.svg").write_text(seal(d, "seal", standalone=True), encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    return (f"Made a promise section for {name} with {len(out)} promises and a '{big}' seal in {where}: promise.html "
            f"to paste into the page, promise-preview.html to look at it, and promise-seal.svg on its own for "
            f"flyers, vans and posts.{tip}")


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_promise_section",
        "description": "Make a paste-in 'Our promise' guarantee section for a website in the brand colour: a round "
                       "SVG seal (big word like '100%' in the middle, a line curved round the ring), a heading, "
                       "2-5 promises with ticks, optional small print and a booking button. Also saves the seal "
                       "alone as promise-seal.svg for flyers and posts. WCAG AA, no JavaScript. Saves promise.html "
                       "and a preview in Kinetic Web Designs/<name>/web. Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#15803d'."},
                "seal_big": {"type": "string", "description": "Up to 8 characters in the middle (default '100%')."},
                "seal_ring": {"type": "string", "description": "Line round the seal (default 'Satisfaction "
                                                               "guaranteed')."},
                "promises": {"type": "array", "description": "2-5 promises.", "items": {"anyOf": [
                    {"type": "string"}, {"type": "object", "properties": {"title": {"type": "string"},
                                                                          "text": {"type": "string"}}}]}},
                "title": {"type": "string", "description": "Heading (default 'Our promise to you')."},
                "intro": {"type": "string"},
                "link": {"type": "string", "description": "Booking link for the button."},
                "button": {"type": "string", "description": "Button words (default 'Book now')."},
                "small_print": {"type": "string", "description": "What the promise covers."},
            },
            "required": ["name", "colour", "promises"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
