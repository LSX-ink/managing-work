"""Expanding photo panels: a row of tall photo strips where the one you point at (or tap) opens up wide.

make_photo_panels turns 3-6 photos, each with a title, a short line and an optional link ("Cuts", "Colour",
"Beard care"), into a paste-in block in the brand colour. On a laptop the photos sit side by side as narrow strips; the
one under the mouse or keyboard focus grows wide and shows its line and link, which makes a services or rooms section
feel alive without a slider. On a phone the strips stack and the tapped one grows taller. The first panel starts
open, titles stay readable over any photo (a dark fade behind white text), each panel is a real link or a focusable
box so it works by keyboard, and the growing stops for people who prefer less motion. Every colour pair passes WCAG
AA. Saves photo-panels.html and photo-panels-preview.html in Kinetic Web Designs/<name>/web.
"""

import html
import re

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on

NAMES = {"make_photo_panels"}
IMAGE = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]+|[\w./-]+\.(?:jpe?g|png|webp|avif))$", re.I)
LINK = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]*|#[\w-]+)$")
MIN_PANELS, MAX_PANELS = 3, 6


def parse_panels(panels) -> list[dict]:
    if not isinstance(panels, list) or not MIN_PANELS <= len(panels) <= MAX_PANELS:
        raise ValueError(f"Give {MIN_PANELS}-{MAX_PANELS} panels, each with a photo and a title.")
    out = []
    for i, p in enumerate(panels, 1):
        if not isinstance(p, dict):
            raise ValueError("Give each panel as a photo, a title and an optional line and link.")
        clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
        image = clean(p.get("image"))
        if not IMAGE.match(image):
            raise ValueError(f"Panel {i} needs a photo: an https:// link, a site path or a file name like cut.jpg.")
        title = clean(p.get("title"))[:40]
        if not title:
            raise ValueError(f"Panel {i} needs a title, e.g. 'Colour'.")
        link = clean(p.get("link"))
        if link and not LINK.match(link):
            raise ValueError(f"Panel {i}'s link should be https://..., a site path like /colour, or #section.")
        out.append({"image": image, "title": title, "text": clean(p.get("text"))[:140], "link": link,
                    "alt": clean(p.get("alt"))[:120], "more": clean(p.get("link_text"))[:24] or "Find out more"})
    return out


def block(d: dict) -> str:
    e = html.escape
    brand = d["brand"]
    chip = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    uid = d["uid"]
    items = []
    for n, p in enumerate(d["panels"], 1):
        tag, attrs = ("a", f' href="{e(p["link"])}"') if p["link"] else ("div", ' tabindex="0"')
        start = " pp-open" if n == 1 else ""
        alt = f' alt="{e(p["alt"])}"' if p["alt"] else ' alt=""'
        text = f'<p>{e(p["text"])}</p>' if p["text"] else ""
        more = f'<span class="pp-more">{e(p["more"])} <span aria-hidden="true">→</span></span>' if p["link"] else ""
        items.append(f'    <li class="pp-item{start}"><{tag} class="pp-panel"{attrs}>'
                     f'<img src="{e(p["image"])}"{alt} loading="lazy" decoding="async">'
                     f'<span class="pp-body"><span class="pp-title">{e(p["title"])}</span>{text}{more}</span>'
                     f'</{tag}></li>')
    heading = f'  <h2 id="{uid}-h">{e(d["heading"])}</h2>\n' if d["heading"] else ""
    label = f' aria-labelledby="{uid}-h"' if d["heading"] else f' aria-label="{e(d["name"])}"'
    return f"""<section class="pp" id="{uid}"{label}>
<style>
#{uid}{{--pp:{chip};--pp-on:{on(chip)};box-sizing:border-box;max-width:72rem;margin:2rem auto;padding:0 1rem;
color:#18181b;font:1rem/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}}
#{uid} *{{box-sizing:border-box}}
#{uid} h2{{margin:0 0 1rem;font-size:clamp(1.5rem,3.2vw,2.2rem);line-height:1.2}}
#{uid} ul{{display:flex;flex-direction:column;gap:.6rem;margin:0;padding:0;list-style:none}}
#{uid} .pp-item{{flex:1 1 0;min-height:6rem;transition:flex-grow .5s ease,min-height .5s ease}}
#{uid} .pp-item.pp-open{{min-height:20rem}}
#{uid} .pp-panel{{position:relative;display:block;height:100%;min-height:inherit;border-radius:16px;
overflow:hidden;color:#fff;text-decoration:none;background:#27272a}}
#{uid} .pp-panel img{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;transition:transform .6s}}
#{uid} .pp-panel::after{{content:"";position:absolute;inset:0;
background:linear-gradient(to top,rgba(0,0,0,.82),rgba(0,0,0,.35) 55%,rgba(0,0,0,.1))}}
#{uid} .pp-body{{position:absolute;z-index:1;left:0;right:0;bottom:0;padding:1rem 1.1rem}}
#{uid} .pp-title{{display:inline-block;padding:.2rem .7rem;border-radius:999px;background:var(--pp);
color:var(--pp-on);font-weight:700;font-size:1.05rem;white-space:nowrap}}
#{uid} .pp-body p,#{uid} .pp-more{{display:none;margin:.5rem 0 0;max-width:32rem}}
#{uid} .pp-more{{font-weight:700;text-decoration:underline;text-underline-offset:3px}}
#{uid} .pp-open .pp-body p,#{uid} .pp-open .pp-more{{display:block}}
#{uid} .pp-panel:focus-visible{{outline:3px solid var(--pp);outline-offset:3px}}
@media (min-width:760px){{
#{uid} ul{{flex-direction:row;height:26rem}}
#{uid} .pp-item,#{uid} .pp-item.pp-open{{min-height:0}}
#{uid} .pp-item.pp-open{{flex-grow:4}}
#{uid} .pp-item:not(.pp-open) .pp-title{{writing-mode:vertical-rl;transform:rotate(180deg);padding:.7rem .2rem}}
#{uid} .pp-open .pp-panel img{{transform:scale(1.04)}}
}}
@media (prefers-reduced-motion:reduce){{#{uid} .pp-item,#{uid} .pp-panel img{{transition:none}}}}
</style>
{heading}  <ul>
{chr(10).join(items)}
  </ul>
<script>
(function () {{
  var box = document.getElementById("{uid}");
  if (!box) return;
  var items = box.querySelectorAll(".pp-item");
  function open(li) {{
    items.forEach(function (x) {{ x.classList.toggle("pp-open", x === li); }});
  }}
  items.forEach(function (li) {{
    var panel = li.querySelector(".pp-panel");
    var wasOpen = null;
    li.addEventListener("mouseenter", function () {{ open(li); }});
    panel.addEventListener("pointerdown", function (ev) {{
      wasOpen = ev.pointerType === "mouse" || li.classList.contains("pp-open");
    }});
    panel.addEventListener("focus", function () {{ open(li); }});
    panel.addEventListener("click", function (ev) {{
      var ok = wasOpen === null ? true : wasOpen;  // keyboard Enter has no pointerdown and follows the link
      wasOpen = null;
      if (!ok) {{ ev.preventDefault(); open(li); }}  // on a phone the first tap opens it, the second follows
    }});
  }});
}})();
</script>
</section>
"""


def run(settings: Settings, args: dict) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))[:60]
    if not name:
        raise ValueError("Give the business name for the photo panels.")
    brand = colour(args.get("colour") or "")
    panels = parse_panels(args.get("panels"))
    heading = clean(args.get("heading"))[:80]
    uid = "panels-" + (re.sub(r"[^a-z0-9]+", "-", (heading or name).lower()).strip("-")[:24] or "photos")
    d = {"name": name, "brand": brand, "panels": panels, "heading": heading, "uid": uid}
    html_block = block(d)
    preview = ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               "content=\"width=device-width, initial-scale=1\">\n"
               f"<title>{html.escape(name)} | Photo panels</title>\n</head>\n<body style=\"margin:0;padding:1rem 0;"
               f"background:#fafafa\">\n{html_block}</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "photo-panels.html").write_text(html_block, encoding="utf-8")
    (path / "photo-panels-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    tips = []
    if not heading:
        tips.append("Add a heading like 'What we do' above the panels.")
    if not any(p["link"] for p in panels):
        tips.append("Add a link to each panel (like /colour) so people can go straight to that service.")
    local = [p["image"] for p in panels if not p["image"].startswith(("https://", "/"))]
    if local:
        tips.append(f"Put {', '.join(local)} next to the page (or give full links) so the photos show.")
    return (f"Made {len(panels)} expanding photo panels for {name} ({', '.join(p['title'] for p in panels)}) in "
            f"{where}: photo-panels.html to paste into the page and photo-panels-preview.html to try it. On a laptop "
            f"the one you point at opens wide; on a phone they stack and the tapped one grows. "
            + " ".join(tips)).strip()


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_photo_panels",
        "description": "Make a paste-in row of expanding photo panels for a website in the brand colour (services, "
                       "rooms, treatments): 3-6 tall photo strips side by side on a laptop where the one pointed at "
                       "or focused opens wide to show its line and link; stacked on phones, where the tapped one "
                       "grows. Readable titles over any photo, works by keyboard, still with reduced motion. Saves "
                       "photo-panels.html and a preview in Kinetic Web Designs/<name>/web. Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#0f766e'."},
                "heading": {"type": "string", "description": "Optional heading, e.g. 'What we do'."},
                "panels": {
                    "type": "array",
                    "description": "3-6 panels.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "image": {"type": "string", "description": "Photo: https://, /path.jpg or file name."},
                            "title": {"type": "string", "description": "Short title, e.g. 'Colour'."},
                            "text": {"type": "string", "description": "One short line."},
                            "link": {"type": "string", "description": "https://, /page or #section."},
                            "link_text": {"type": "string", "description": "Default 'Find out more'."},
                            "alt": {"type": "string", "description": "Photo description (blank if decorative)."},
                        },
                        "required": ["image", "title"],
                    },
                },
            },
            "required": ["name", "colour", "panels"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
