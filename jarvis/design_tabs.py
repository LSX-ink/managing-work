"""Tabbed feature sections: "Homes / Businesses / Emergencies" tabs that swap what the section shows.

make_tabs_section turns 2 to 6 tabs, each with a title, a short heading, a paragraph, up to 6 tick-list points, an
optional photo and an optional button, into a paste-in HTML block in the brand colour. It is a proper accessible
tab set: arrow keys, Home and End move between tabs, screen readers hear "tab 2 of 3", and the chosen tab is
remembered in the page address (#tab-name) so a link can open the right one. On a phone the tab buttons scroll
sideways in one row and the photo sits above the words; on a laptop the photo sits beside them. With JavaScript off
every panel simply shows one after another, so nothing is ever hidden for good. Every colour pair passes WCAG AA and
the fade is skipped for people who turn motion off. Saves tabs.html and tabs-preview.html in
Kinetic Web Designs/<name>/web.
"""

import html
import re

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on

NAMES = {"make_tabs_section"}
LINK = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]*|#[\w-]+)$")
IMAGE = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]+|[\w./-]+\.(?:jpe?g|png|webp|avif|svg))$", re.I)
TICK = ('<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.5" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="m5 12 5 5 9-10"/>'
        '</svg>')


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:30] or "tab"


def panel(t: dict, uid: str) -> str:
    e = html.escape
    pid = f"{uid}-{t['slug']}"
    points = "".join(f"<li>{TICK}<span>{e(p)}</span></li>" for p in t["points"])
    points = f'\n      <ul class="tb-points">{points}</ul>' if points else ""
    text = f'\n      <p>{e(t["text"])}</p>' if t["text"] else ""
    btn = f'\n      <p><a class="tb-btn" href="{e(t["link"])}">{e(t["button"])}</a></p>' if t["link"] else ""
    img = (f'\n    <img src="{e(t["image"])}" alt="{e(t["alt"])}" loading="lazy" width="640" height="480">'
           if t["image"] else "")
    return (f'  <div class="tb-panel{" tb-has-img" if t["image"] else ""}" id="{pid}" role="tabpanel" '
            f'aria-labelledby="{pid}-tab" tabindex="0">{img}\n    <div class="tb-copy">\n'
            f'      <h3>{e(t["heading"])}</h3>{text}{points}{btn}\n    </div>\n  </div>')


def block(d: dict) -> str:
    e = html.escape
    brand = d["brand"]
    btn = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    btn_on = on(btn)
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    uid = d["uid"]
    tabs = "\n".join(
        f'    <button type="button" role="tab" id="{uid}-{t["slug"]}-tab" aria-controls="{uid}-{t["slug"]}" '
        f'aria-selected="{"true" if i == 0 else "false"}"{"" if i == 0 else " tabindex=\"-1\""}>{e(t["title"])}'
        "</button>" for i, t in enumerate(d["tabs"]))
    panels = "\n".join(panel(t, uid) for t in d["tabs"])
    intro = f'\n  <p class="tb-intro">{e(d["intro"])}</p>' if d["intro"] else ""
    return f"""<!-- Tabbed section for {e(d["name"])}: paste this block where the section should show. -->
<section class="tabset" id="{uid}" aria-labelledby="{uid}-title"
         style="--tb-btn:{btn};--tb-btn-on:{btn_on};--tb-accent:{accent}">
  <style>
    .tabset {{ max-width: 64rem; margin: 3rem auto; padding: 0 1rem; box-sizing: border-box; color: #18181b;
              font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }}
    .tabset * {{ box-sizing: border-box; }}
    .tabset > h2 {{ margin: 0 0 .5rem; text-align: center; font-size: clamp(1.6rem, 4vw, 2.2rem); }}
    .tabset .tb-intro {{ margin: 0 auto 1.5rem; max-width: 40rem; text-align: center; color: #52525b;
                        line-height: 1.6; }}
    .tabset .tb-list {{ display: none; }}
    .tabset.tb-on .tb-list {{ display: flex; gap: .5rem; margin: 0 0 1.5rem; padding: .25rem; overflow-x: auto;
                             scrollbar-width: none; justify-content: safe center; }}
    .tabset .tb-list::-webkit-scrollbar {{ display: none; }}
    .tabset [role="tab"] {{ flex: none; min-height: 2.75rem; padding: 0 1.2rem; border: 2px solid #e4e4e7;
                           border-radius: 999px; background: #fff; color: #3f3f46; font: inherit; font-weight: 600;
                           cursor: pointer; white-space: nowrap; }}
    .tabset [role="tab"][aria-selected="true"] {{ background: var(--tb-btn); border-color: var(--tb-btn);
                                                  color: var(--tb-btn-on); }}
    .tabset [role="tab"]:focus-visible, .tabset .tb-panel:focus-visible, .tabset .tb-btn:focus-visible {{
      outline: 3px solid var(--tb-accent); outline-offset: 3px; }}
    .tabset .tb-panel {{ display: grid; gap: 1.5rem; align-items: center; margin: 0 0 2rem; padding: 1.5rem;
                        border-radius: 1.25rem; background: #fff; border: 1px solid #e4e4e7; }}
    .tabset.tb-on .tb-panel {{ margin: 0; animation: tb-fade .3s ease-out; }}
    .tabset.tb-on .tb-panel[hidden] {{ display: none; }}
    .tabset .tb-panel img {{ width: 100%; height: auto; aspect-ratio: 4 / 3; object-fit: cover;
                            border-radius: .9rem; }}
    .tabset h3 {{ margin: 0 0 .6rem; font-size: 1.4rem; }}
    .tabset .tb-copy p {{ margin: 0 0 1rem; line-height: 1.6; color: #3f3f46; }}
    .tabset .tb-points {{ margin: 0 0 1.25rem; padding: 0; list-style: none; display: grid; gap: .55rem; }}
    .tabset .tb-points li {{ display: flex; gap: .5rem; align-items: flex-start; line-height: 1.45; }}
    .tabset .tb-points svg {{ flex: none; margin-top: .15rem; color: var(--tb-accent); }}
    .tabset .tb-btn {{ display: inline-flex; align-items: center; min-height: 3rem; padding: 0 1.5rem;
                      border-radius: 999px; background: var(--tb-btn); color: var(--tb-btn-on); font-weight: 700;
                      text-decoration: none; }}
    @media (min-width: 48rem) {{
      .tabset .tb-panel.tb-has-img {{ grid-template-columns: 1fr 1fr; padding: 2rem; }}
    }}
    @keyframes tb-fade {{ from {{ opacity: 0; transform: translateY(6px); }} to {{ opacity: 1; transform: none; }} }}
    @media (prefers-reduced-motion: reduce) {{ .tabset.tb-on .tb-panel {{ animation: none; }} }}
    @media print {{ .tabset .tb-list {{ display: none; }} .tabset .tb-panel[hidden] {{ display: grid; }} }}
  </style>
  <h2 id="{uid}-title">{e(d["title"])}</h2>{intro}
  <div class="tb-list" role="tablist" aria-label="{e(d["title"])}">
{tabs}
  </div>
{panels}
  <script>
  (() => {{
    const box = document.getElementById("{uid}");
    const tabs = [...box.querySelectorAll('[role="tab"]')];
    const show = (tab, focus) => {{
      for (const t of tabs) {{
        const on = t === tab;
        t.setAttribute("aria-selected", on); t.tabIndex = on ? 0 : -1;
        document.getElementById(t.getAttribute("aria-controls")).hidden = !on;
      }}
      if (focus) {{ tab.focus(); tab.scrollIntoView({{ block: "nearest", inline: "nearest" }}); }}
    }};
    box.classList.add("tb-on");
    const start = tabs.find(t => "#" + t.getAttribute("aria-controls") === location.hash) || tabs[0];
    show(start, false);
    for (const t of tabs) {{
      t.addEventListener("click", () => {{
        show(t, false); history.replaceState(null, "", "#" + t.getAttribute("aria-controls"));
      }});
      t.addEventListener("keydown", ev => {{
        const i = tabs.indexOf(t), last = tabs.length - 1;
        const to = {{ ArrowRight: i === last ? 0 : i + 1, ArrowLeft: i === 0 ? last : i - 1, Home: 0, End: last }};
        if (ev.key in to) {{ ev.preventDefault(); show(tabs[to[ev.key]], true); }}
      }});
    }}
  }})();
  </script>
</section>
"""


def run(settings: Settings, args: dict) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))[:60]
    if not name:
        raise ValueError("Give the business name for the tabbed section.")
    brand = colour(args.get("colour") or "")
    title = clean(args.get("title"))[:80] or "What we do"
    intro = clean(args.get("intro"))[:240]
    raw = args.get("tabs")
    if not isinstance(raw, list) or not 2 <= len(raw) <= 6:
        raise ValueError("Give 2 to 6 tabs, each with a title and a heading or some words.")
    tabs, seen = [], set()
    for n, t in enumerate(raw, 1):
        if not isinstance(t, dict):
            raise ValueError(f"Tab {n} should have a title, heading and text.")
        tab_title = clean(t.get("title"))[:28]
        if not tab_title:
            raise ValueError(f"Give tab {n} a short title, e.g. 'Homes'.")
        heading = clean(t.get("heading"))[:80] or tab_title
        text = clean(t.get("text"))[:500]
        points = [clean(p)[:120] for p in (t.get("points") or []) if clean(p)] if isinstance(
            t.get("points"), list) else []
        if len(points) > 6:
            raise ValueError(f"Keep tab {n} ('{tab_title}') to 6 points or fewer.")
        if not text and not points:
            raise ValueError(f"Give tab {n} ('{tab_title}') some words or a few points.")
        image = clean(t.get("image"))
        alt = clean(t.get("alt"))[:140]
        if image and not IMAGE.match(image):
            raise ValueError(f"Give tab {n}'s photo as https://..., /images/... or a file name like van.jpg.")
        if image and not alt:
            raise ValueError(f"Describe tab {n}'s photo in 'alt' for people who can't see it.")
        link = clean(t.get("link"))
        if link and not LINK.match(link):
            raise ValueError(f"Give tab {n}'s button link as https://..., /page or #section.")
        s = slug(tab_title)
        if s in seen:
            raise ValueError(f"Two tabs are both called '{tab_title}'; give each a different title.")
        seen.add(s)
        tabs.append({"title": tab_title, "heading": heading, "text": text, "points": points, "image": image,
                     "alt": alt, "link": link, "button": clean(t.get("button"))[:30] or "Find out more", "slug": s})
    uid = "tabs-" + slug(title)[:20]
    d = {"name": name, "brand": brand, "title": title, "intro": intro, "tabs": tabs, "uid": uid}
    code = block(d)
    preview = ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               "content=\"width=device-width, initial-scale=1\">\n"
               f"<title>{html.escape(name)} | {html.escape(title)}</title>\n</head>\n<body style=\"margin:0;"
               f"background:#fafafa\">\n{code}</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "tabs.html").write_text(code, encoding="utf-8")
    (path / "tabs-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    tips = []
    if not any(t["image"] for t in tabs):
        tips.append("Add a real photo to each tab; it makes the switch feel worth clicking.")
    if not any(t["link"] for t in tabs):
        tips.append("Give each tab a button (like /book) so people can act on what they just read.")
    first = f"#{uid}-{tabs[1]['slug']}"
    return (f"Made a tabbed section for {name} ({', '.join(t['title'] for t in tabs)}) in {where}: tabs.html to "
            f"paste into the page and tabs-preview.html to check it. Link to a tab with its address, e.g. "
            f"{first} opens '{tabs[1]['title']}'. " + " ".join(tips)).strip()


def tool_definitions() -> list[dict]:
    tab = {"type": "object", "properties": {
        "title": {"type": "string", "description": "Short tab word(s), e.g. 'Homes'."},
        "heading": {"type": "string"},
        "text": {"type": "string"},
        "points": {"type": "array", "items": {"type": "string"}, "description": "Up to 6 tick-list points."},
        "image": {"type": "string", "description": "Photo (https://, /images/x.jpg or a file name)."},
        "alt": {"type": "string", "description": "What the photo shows (needed with a photo)."},
        "link": {"type": "string", "description": "Button link (https://, /page or #section)."},
        "button": {"type": "string", "description": "Button words (default 'Find out more')."},
    }, "required": ["title"]}
    return [{
        "name": "make_tabs_section",
        "description": "Make a paste-in tabbed features section for a website in the brand colour: 2-6 tabs (e.g. "
                       "Homes / Businesses / Emergencies), each with a heading, words, tick-list points, an "
                       "optional photo and button. Accessible tabs (arrow keys, screen readers, link to a tab with "
                       "#address); sideways-scrolling tab row on phones; every panel shows if JavaScript is off. "
                       "Saves tabs.html and a preview in Kinetic Web Designs/<name>/web. Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#1d4ed8'."},
                "title": {"type": "string", "description": "Section heading (default 'What we do')."},
                "intro": {"type": "string", "description": "One line under the heading."},
                "tabs": {"type": "array", "items": tab, "description": "2 to 6 tabs."},
            },
            "required": ["name", "colour", "tabs"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
