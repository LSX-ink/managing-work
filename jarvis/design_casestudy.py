"""Case study pages: a "how we helped" project page that turns one finished job into proof for the next customer.

make_case_study turns a project (who it was for, what they needed, what was done, what changed) into one finished
HTML page in the brand colour. It opens with the project title, the client and a one-line summary over an optional
hero photo, then a strip of 1 to 4 big result numbers ("3x more enquiries", "2 days to fit"), then "The challenge",
"What we did" (a tick list) and an optional gallery of up to 6 photos with captions, the client's own words in a
pull-quote, the services used as small tags, and a button to start their own project. Google gets the page
description, social preview tags and the client's quote as a schema.org Review of the business. Photos load lazily
(except the first), every colour pair passes WCAG AA, and there's no JavaScript. Saves
work/<project-name>.html in Kinetic Web Designs/<name>/web.
"""

import html
import json
import re

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on

NAMES = {"make_case_study"}
LINK = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]*|#[\w-]+)$")
IMAGE = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]+|[\w./-]+\.(?:jpe?g|png|webp|avif))$", re.I)
TICK = ('<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.5" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="m5 12 5 5 9-10"/>'
        '</svg>')


def slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s if len(s) <= 60 else s[:61].rsplit("-", 1)[0]


def photo(p: dict, eager: bool = False) -> str:
    e = html.escape
    load = 'fetchpriority="high"' if eager else 'loading="lazy"'
    cap = f"<figcaption>{e(p['caption'])}</figcaption>" if p["caption"] else ""
    return f'<figure><img src="{e(p["src"])}" alt="{e(p["alt"])}" width="1200" height="800" {load}>{cap}</figure>'


def page(d: dict) -> str:
    e = html.escape
    brand = d["brand"]
    btn = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    btn_on = on(btn)
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    hero = f'\n  <div class="cs-hero">{photo(d["hero"], eager=True)}</div>' if d["hero"] else ""
    stats = ""
    if d["results"]:
        cells = "".join(f'<li><strong>{e(v)}</strong><span>{e(lab)}</span></li>' for v, lab in d["results"])
        stats = f'\n  <ul class="cs-stats" aria-label="Results">{cells}</ul>'
    did = "".join(f"<li>{TICK}<span>{e(x)}</span></li>" for x in d["did"])
    gallery = ""
    if d["photos"]:
        gallery = ('\n  <section class="cs-gallery" aria-labelledby="cs-photos">'
                   '<h2 id="cs-photos">The finished job</h2>'
                   f'<div class="cs-grid">{"".join(photo(p) for p in d["photos"])}</div></section>')
    quote = ""
    if d["quote"]:
        who = e(d["quote_by"] or d["client"])
        quote = (f'\n  <figure class="cs-quote"><blockquote><p>{e(d["quote"])}</p></blockquote>'
                 f"<figcaption>{who}</figcaption></figure>")
    tags = ""
    if d["services"]:
        tags = ('\n  <p class="cs-tags"><span class="cs-sr">Services: </span>'
                + "".join(f"<span>{e(t)}</span>" for t in d["services"]) + "</p>")
    cta = (f'\n  <aside class="cs-cta"><h2>{e(d["cta_text"])}</h2><a href="{e(d["cta_link"])}">{e(d["cta_button"])}</a>'
           "</aside>" if d["cta_link"] else "")
    meta = [f'<meta name="description" content="{e(d["summary"])}">',
            '<meta property="og:type" content="article">',
            f'<meta property="og:title" content="{e(d["title"])}">',
            f'<meta property="og:description" content="{e(d["summary"])}">',
            '<meta name="twitter:card" content="summary_large_image">']
    if d["hero"]:
        meta.append(f'<meta property="og:image" content="{e(d["hero"]["src"])}">')
    ld = ""
    if d["quote"]:
        data = {"@context": "https://schema.org", "@type": "Review", "reviewBody": d["quote"],
                "author": {"@type": "Person", "name": d["quote_by"] or d["client"]},
                "itemReviewed": {"@type": "LocalBusiness", "name": d["name"]}}
        text = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
        ld = f'\n<script type="application/ld+json">{text}</script>'
    location = f" · {e(d['location'])}" if d["location"] else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(d["title"])} | {e(d["name"])}</title>
{chr(10).join(meta)}{ld}
<style>
  :root {{ --cs-btn: {btn}; --cs-btn-on: {btn_on}; --cs-accent: {accent}; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: #fff; color: #27272a;
         font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }}
  .case {{ max-width: 60rem; margin: 0 auto; padding: 2.5rem 1.25rem 4rem; line-height: 1.65;
          overflow-wrap: anywhere; }}
  .cs-back {{ display: inline-block; margin-bottom: 1.25rem; color: var(--cs-accent); font-weight: 600; }}
  .cs-kicker {{ margin: 0 0 .5rem; color: var(--cs-accent); font-weight: 700; letter-spacing: .06em;
               text-transform: uppercase; font-size: .85rem; }}
  .case h1 {{ margin: 0 0 .75rem; font-size: clamp(2rem, 6vw, 3rem); line-height: 1.1; color: #18181b;
             text-wrap: balance; }}
  .cs-summary {{ margin: 0 0 1.75rem; max-width: 42rem; font-size: 1.2rem; color: #3f3f46; }}
  .case figure {{ margin: 0; }}
  .case img {{ display: block; width: 100%; height: auto; aspect-ratio: 3 / 2; object-fit: cover;
              border-radius: 1rem; background: #f4f4f5; }}
  .cs-hero {{ margin: 0 0 2rem; }}
  .case figcaption {{ margin-top: .5rem; font-size: .9rem; color: #52525b; }}
  .cs-stats {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(9rem, 1fr)); gap: 1rem;
              margin: 0 0 2.5rem; padding: 0; list-style: none; }}
  .cs-stats li {{ padding: 1.25rem; border-radius: 1rem; background: var(--cs-btn); color: var(--cs-btn-on); }}
  .cs-stats strong {{ display: block; font-size: clamp(1.8rem, 5vw, 2.4rem); line-height: 1.1; }}
  .cs-stats span {{ display: block; margin-top: .3rem; font-weight: 600; }}
  .cs-cols {{ display: grid; gap: 2rem; margin: 0 0 2.5rem; }}
  .case h2 {{ margin: 0 0 .75rem; font-size: 1.5rem; line-height: 1.25; color: #18181b; }}
  .case p {{ margin: 0 0 1rem; }}
  .cs-did {{ margin: 0; padding: 0; list-style: none; display: grid; gap: .6rem; }}
  .cs-did li {{ display: flex; gap: .55rem; align-items: flex-start; }}
  .cs-did svg {{ flex: none; margin-top: .2rem; color: var(--cs-accent); }}
  .cs-gallery {{ margin: 0 0 2.5rem; }}
  .cs-grid {{ display: grid; gap: 1rem; grid-template-columns: repeat(auto-fill, minmax(16rem, 1fr)); }}
  .case .cs-quote {{ margin: 0 0 2.5rem; padding: 1.75rem; border-radius: 1.25rem; background: #f4f4f5; }}
  .cs-quote blockquote {{ margin: 0; font-size: clamp(1.2rem, 3vw, 1.5rem); line-height: 1.5; color: #18181b; }}
  .cs-quote blockquote p {{ margin: 0; }}
  .cs-quote blockquote p::before {{ content: "\\201C"; color: var(--cs-accent); }}
  .cs-quote blockquote p::after {{ content: "\\201D"; color: var(--cs-accent); }}
  .cs-quote figcaption {{ margin-top: .75rem; font-weight: 700; color: #3f3f46; font-size: 1rem; }}
  .cs-tags {{ display: flex; flex-wrap: wrap; gap: .5rem; margin: 0 0 2.5rem; }}
  .cs-tags span:not(.cs-sr) {{ padding: .35rem .8rem; border: 1px solid #d4d4d8; border-radius: 999px;
                              font-size: .9rem; font-weight: 600; color: #3f3f46; }}
  .cs-sr {{ position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%);
           white-space: nowrap; }}
  .cs-cta {{ padding: 2rem 1.5rem; border-radius: 1.25rem; text-align: center; border: 2px solid var(--cs-accent); }}
  .cs-cta h2 {{ margin-bottom: 1rem; }}
  .cs-cta a {{ display: inline-flex; align-items: center; min-height: 3rem; padding: 0 1.6rem; border-radius: 999px;
              background: var(--cs-btn); color: var(--cs-btn-on); font-weight: 700; text-decoration: none; }}
  .case a:focus-visible {{ outline: 3px solid var(--cs-accent); outline-offset: 3px; }}
  @media (min-width: 48rem) {{ .cs-cols {{ grid-template-columns: 1fr 1fr; gap: 3rem; }} }}
  @media print {{ .cs-cta, .cs-back {{ display: none; }} }}
</style>
</head>
<body>
<main>
<article class="case">
  <a class="cs-back" href="{e(d["back"])}">&larr; All our work</a>
  <p class="cs-kicker">{e(d["client"])}{location}</p>
  <h1>{e(d["title"])}</h1>
  <p class="cs-summary">{e(d["summary"])}</p>{hero}{stats}
  <div class="cs-cols">
    <section aria-labelledby="cs-challenge"><h2 id="cs-challenge">The challenge</h2><p>{e(d["challenge"])}</p></section>
    <section aria-labelledby="cs-did"><h2 id="cs-did">What we did</h2><ul class="cs-did">{did}</ul></section>
  </div>{gallery}{quote}{tags}{cta}
</article>
</main>
</body>
</html>
"""


def run(settings: Settings, args: dict) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))[:60]
    if not name:
        raise ValueError("Give the business name for the case study.")
    brand = colour(args.get("colour") or "")
    client = clean(args.get("client"))[:60]
    title = clean(args.get("title"))[:100]
    if not client or not title:
        raise ValueError("Give the client's name and a project title, e.g. 'A new kitchen in a weekend'.")
    challenge = clean(args.get("challenge"))[:800]
    if not challenge:
        raise ValueError("Say what the client needed in 'challenge' (a sentence or two).")
    did = [clean(x)[:160] for x in (args.get("did") or []) if clean(x)] if isinstance(args.get("did"), list) else []
    if not 1 <= len(did) <= 8:
        raise ValueError("List 1 to 8 things you did in 'did', e.g. 'Fitted a new boiler in one day'.")
    summary = clean(args.get("summary"))[:200] or f"How {name} helped {client}."
    results = []
    raw = args.get("results") or []
    if not isinstance(raw, list) or len(raw) > 4:
        raise ValueError("Give up to 4 results, each a number and what it means, e.g. {'value': '3x', "
                         "'label': 'more enquiries'}.")
    for r in raw:
        if not isinstance(r, dict) or not clean(r.get("value")) or not clean(r.get("label")):
            raise ValueError("Each result needs a value and a label, e.g. {'value': '2 days', 'label': 'to fit'}.")
        results.append((clean(r.get("value"))[:16], clean(r.get("label"))[:50]))

    def pic(p, what: str) -> dict:
        if isinstance(p, str):
            p = {"src": p}
        if not isinstance(p, dict):
            raise ValueError(f"Give {what} as a photo address with alt text.")
        src, alt = clean(p.get("src") or p.get("image")), clean(p.get("alt"))[:140]
        if not IMAGE.match(src):
            raise ValueError(f"Give {what} as https://..., /images/... or a file name like kitchen.jpg.")
        if not alt:
            raise ValueError(f"Describe {what} in 'alt' for people who can't see it.")
        return {"src": src, "alt": alt, "caption": clean(p.get("caption"))[:120]}

    hero = pic(args["hero"], "the main photo") if args.get("hero") else None
    photos_raw = args.get("photos") or []
    if not isinstance(photos_raw, list) or len(photos_raw) > 6:
        raise ValueError("Give up to 6 gallery photos.")
    photos = [pic(p, f"photo {i}") for i, p in enumerate(photos_raw, 1)]
    cta_link = clean(args.get("cta_link"))
    if cta_link and not LINK.match(cta_link):
        raise ValueError("Give the button link as https://..., /page or #section.")
    back = clean(args.get("back")) or "/work"
    if not LINK.match(back):
        raise ValueError("Give the 'All our work' link as https://... or /work.")
    services = [clean(s)[:30] for s in (args.get("services") or []) if clean(s)][:8] if isinstance(
        args.get("services"), list) else []
    d = {"name": name, "brand": brand, "client": client, "title": title, "summary": summary,
         "location": clean(args.get("location"))[:40], "challenge": challenge, "did": did, "results": results,
         "hero": hero, "photos": photos, "quote": clean(args.get("quote"))[:500],
         "quote_by": clean(args.get("quote_by"))[:60], "services": services, "cta_link": cta_link, "back": back,
         "cta_text": clean(args.get("cta_text"))[:100] or "Got a project like this?",
         "cta_button": clean(args.get("cta_button"))[:30] or "Start your project"}
    code = page(d)
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web/work", create=True)
    file = f"{slug(title) or 'project'}.html"
    (path / file).write_text(code, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    tips = []
    if not results:
        tips.append("Add a result or two with numbers (e.g. '3x more enquiries'); numbers persuade more than words.")
    if not d["quote"]:
        tips.append("Add the client's own words as a quote; it's the strongest proof on the page.")
    if not hero and not photos:
        tips.append("Add real photos of the finished job.")
    if not cta_link:
        tips.append("Add a button link (cta_link, like /contact) so readers can start their own project.")
    return (f"Made the case study '{title}' for {name} (client: {client}) as {where}/{file}, ready to upload. "
            + " ".join(tips)).strip()


def tool_definitions() -> list[dict]:
    pic = {"type": "object", "properties": {
        "src": {"type": "string", "description": "https://, /images/x.jpg or a file name."},
        "alt": {"type": "string", "description": "What the photo shows."},
        "caption": {"type": "string"}}, "required": ["src", "alt"]}
    return [{
        "name": "make_case_study",
        "description": "Make a finished 'how we helped' case study page for a business website in the brand "
                       "colour: client, project title, summary, main photo, 1-4 big result numbers, 'The "
                       "challenge', 'What we did' tick list, up to 6 gallery photos, the client's quote (also as "
                       "Google review data), service tags and a 'Start your project' button. No JavaScript. Saves "
                       "work/<project>.html in Kinetic Web Designs/<name>/web. Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#15803d'."},
                "client": {"type": "string", "description": "Who the job was for."},
                "title": {"type": "string", "description": "e.g. 'A new kitchen in a weekend'."},
                "summary": {"type": "string", "description": "One line under the title."},
                "location": {"type": "string"},
                "challenge": {"type": "string", "description": "What they needed or what was wrong."},
                "did": {"type": "array", "items": {"type": "string"}, "description": "1-8 things done."},
                "results": {"type": "array", "description": "Up to 4.", "items": {"type": "object", "properties": {
                    "value": {"type": "string"}, "label": {"type": "string"}}, "required": ["value", "label"]}},
                "hero": pic,
                "photos": {"type": "array", "items": pic, "description": "Up to 6."},
                "quote": {"type": "string", "description": "The client's own words."},
                "quote_by": {"type": "string", "description": "Who said it (default the client)."},
                "services": {"type": "array", "items": {"type": "string"}},
                "cta_text": {"type": "string"},
                "cta_link": {"type": "string", "description": "Button link (https://, /page or #section)."},
                "cta_button": {"type": "string"},
                "back": {"type": "string", "description": "'All our work' link (default /work)."},
            },
            "required": ["name", "colour", "client", "title", "challenge", "did"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
