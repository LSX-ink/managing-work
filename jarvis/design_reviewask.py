"""Ask for reviews: a "Enjoyed your visit? Leave us a review" section with review buttons and a scan-me QR code.

make_review_request turns the business's review links (Google, Facebook, Tripadvisor, Trustpilot, Yell or Checkatrade)
into a paste-in block in the brand colour: five gold stars, a heading and a line, one big button per review site
(the first is the main one), and on a laptop a QR code so people on the shop's computer or a menu screen can switch to
their phone. It also saves the QR code as a crisp SVG and a 1200px PNG for a counter card, receipt or invoice. Every
customer gets the same buttons whatever they thought: asking only happy customers ("review gating") is against
Google's rules, so Alfred never filters. The QR code is drawn by Alfred himself, every colour pair passes WCAG AA and
nothing needs JavaScript. Saves review-us.html, review-us-preview.html, review-qr.svg and review-qr.png in
Kinetic Web Designs/<name>/web.
"""

import html
import re

import artstudio_qr
import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on

NAMES = {"make_review_request"}
SITES = {"google": "Google", "facebook": "Facebook", "tripadvisor": "Tripadvisor", "trustpilot": "Trustpilot",
         "yell": "Yell", "checkatrade": "Checkatrade"}
LINK = re.compile(r"^https://[^\s\"'<>]+$")
STAR = "M12 2.5l2.9 6.1 6.6.8-4.9 4.6 1.3 6.6L12 17.3l-5.9 3.3 1.3-6.6-4.9-4.6 6.6-.8z"


def qr_svg(text: str, label: str) -> str:
    """The QR code as one SVG path (with the 4-module quiet zone scanners need)."""
    matrix = artstudio_qr.encode(text)
    n = len(matrix) + 8
    cells = "".join(f"M{x + 4} {y + 4}h1v1h-1z" for y, row in enumerate(matrix) for x, dark in enumerate(row) if dark)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" shape-rendering="crispEdges" role="img" '
            f'aria-label="{html.escape(label)}"><rect width="{n}" height="{n}" fill="#fff"/>'
            f'<path fill="#000" d="{cells}"/></svg>')


def block(d: dict) -> str:
    e = html.escape
    brand = d["brand"]
    btn = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    uid = d["uid"]
    stars = "".join(f'<svg viewBox="0 0 24 24" width="28" height="28"><path d="{STAR}"/></svg>' for _ in range(5))
    buttons = []
    for i, (site, link) in enumerate(d["links"]):
        kind = "rq-main" if i == 0 else "rq-alt"
        buttons.append(f'      <a class="{kind}" href="{e(link)}" target="_blank" rel="noopener">'
                       f'Review us on {e(SITES[site])}</a>')
    line = f'    <p class="rq-line">{e(d["line"])}</p>\n' if d["line"] else ""
    qr = (f'  <figure class="rq-qr">{d["qr"]}<figcaption>Scan to review on your phone</figcaption></figure>\n'
          if d["show_qr"] else "")
    return f"""<section class="rq" id="{uid}" aria-labelledby="{uid}-h">
<style>
#{uid}{{--rq:{btn};--rq-on:{on(btn)};--rq-ink:{accent};box-sizing:border-box;max-width:56rem;margin:2rem auto;
padding:1.75rem 1.25rem;display:grid;gap:1.5rem;align-items:center;border-radius:20px;background:#fff;
border:1px solid #e4e4e7;color:#18181b;text-align:center;font:1rem/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}}
#{uid} *{{box-sizing:border-box}}
#{uid} .rq-stars{{display:flex;justify-content:center;gap:.2rem;fill:#f5a300}}
#{uid} h2{{margin:.5rem 0 .25rem;font-size:clamp(1.4rem,3vw,1.9rem);line-height:1.2}}
#{uid} .rq-line{{margin:0 auto;max-width:34rem;color:#3f3f46}}
#{uid} .rq-btns{{display:flex;flex-wrap:wrap;justify-content:center;gap:.6rem;margin-top:1.1rem}}
#{uid} .rq-btns a{{display:inline-flex;align-items:center;min-height:48px;padding:.7rem 1.3rem;border-radius:999px;
font-weight:700;text-decoration:none}}
#{uid} .rq-main{{background:var(--rq);color:var(--rq-on)}}
#{uid} .rq-alt{{border:2px solid var(--rq-ink);color:var(--rq-ink)}}
#{uid} .rq-btns a:focus-visible{{outline:3px solid var(--rq-ink);outline-offset:3px}}
#{uid} .rq-qr{{display:none;margin:0}}
#{uid} .rq-qr svg{{display:block;width:9rem;height:9rem;margin:auto}}
#{uid} .rq-qr figcaption{{margin-top:.4rem;font-size:.85rem;color:#52525b}}
@media (min-width:720px) and (hover:hover){{#{uid}{{grid-template-columns:1fr auto;text-align:left;
padding:2rem 2.25rem}}#{uid} .rq-stars,#{uid} .rq-btns{{justify-content:flex-start}}#{uid} .rq-line{{margin:0}}
#{uid} .rq-qr{{display:block}}}}
</style>
  <div>
    <div class="rq-stars" aria-hidden="true">{stars}</div>
    <h2 id="{uid}-h">{e(d['heading'])}</h2>
{line}    <div class="rq-btns">
{chr(10).join(buttons)}
    </div>
  </div>
{qr}</section>
"""


def run(settings: Settings, args: dict) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))[:60]
    if not name:
        raise ValueError("Give the business name for the review request.")
    brand = colour(args.get("colour") or "")
    raw = args.get("links")
    if not isinstance(raw, dict) or not raw:
        raise ValueError("Give at least one review link, e.g. google: https://g.page/r/.../review.")
    links = []
    for key, value in raw.items():
        site = clean(key).lower()
        if site not in SITES:
            raise ValueError(f"Review sites can be {', '.join(SITES.values())}.")
        link = clean(value)
        if not LINK.match(link):
            raise ValueError(f"Give the {SITES[site]} review link as a full https:// address.")
        links.append((site, link))
    if len(links) > 3:
        raise ValueError("Pick up to 3 review sites; one or two works best (Google first).")
    main = clean(args.get("main")).lower()
    if main:
        if main not in dict(links):
            raise ValueError(f"The main site '{main}' isn't one of the links given.")
        links.sort(key=lambda sl: sl[0] != main)
    heading = clean(args.get("heading"))[:80] or "Enjoyed your visit? Leave us a review"
    line = clean(args.get("message"))[:200] or (f"It takes a minute and really helps other people find {name}. "
                                                "Thank you!")
    show_qr = args.get("qr", True) is not False
    first = SITES[links[0][0]]
    svg = qr_svg(links[0][1], f"QR code to review {name} on {first}")
    uid = "review-us-" + (re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:24] or "business")
    d = {"brand": brand, "links": links, "heading": heading, "line": line, "show_qr": show_qr, "qr": svg, "uid": uid}
    html_block = block(d)
    preview = ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               "content=\"width=device-width, initial-scale=1\">\n"
               f"<title>{html.escape(name)} | Review us</title>\n</head>\n<body style=\"margin:0;padding:1rem;"
               f"background:#fafafa\">\n{html_block}</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "review-us.html").write_text(html_block, encoding="utf-8")
    (path / "review-us-preview.html").write_text(preview, encoding="utf-8")
    (path / "review-qr.svg").write_text(svg + "\n", encoding="utf-8")
    matrix = artstudio_qr.encode(links[0][1])
    artstudio_qr.image(matrix, scale=max(1, 1200 // (len(matrix) + 8)), border=4).save(path / "review-qr.png")
    where = path.relative_to(memory.root(settings)).as_posix()
    sites = ", ".join(SITES[s] for s, _ in links)
    tip = "" if links[0][0] == "google" or "google" not in dict(links) else (
        " Tip: put Google first; those reviews help most in Maps and search.")
    return (f"Made a 'review us' section for {name} ({sites}) in {where}: review-us.html to paste into the page, "
            f"review-us-preview.html to check it, and review-qr.svg / review-qr.png (a QR code to the {first} review "
            f"page) for a counter card, receipt or invoice. Everyone sees the same buttons, as Google requires; "
            f"never offer anything in return for a review.{tip}")


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_review_request",
        "description": "Make a paste-in 'Enjoyed your visit? Leave us a review' section for a website in the brand "
                       "colour: five stars, heading, a line, a button per review site (Google, Facebook, "
                       "Tripadvisor, Trustpilot, Yell, Checkatrade; up to 3, main one first) and on laptops a QR "
                       "code to switch to a phone. Also saves the QR code as SVG and PNG for counter cards or "
                       "receipts. Never filters unhappy customers (Google's rules). No JavaScript. Saves in "
                       "Kinetic Web Designs/<name>/web. Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#1d4ed8'."},
                "links": {"type": "object", "description": "Site -> review link, e.g. {google: https://g.page/r/"
                                                           ".../review}.",
                          "additionalProperties": {"type": "string"}},
                "main": {"type": "string", "description": "Which site gets the big button and QR (default first)."},
                "heading": {"type": "string", "description": "Default 'Enjoyed your visit? Leave us a review'."},
                "message": {"type": "string", "description": "One line under the heading."},
                "qr": {"type": "boolean", "description": "Show the QR code on laptops (default on)."},
            },
            "required": ["name", "colour", "links"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
