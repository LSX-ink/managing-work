"""Announcement bars: the thin strip across the very top of a website ("Free delivery over £30", "Closed 25-26 Dec").

make_announcement_bar turns 1 to 3 short messages into a paste-in HTML block in the brand colour. Each message can have
a link ("Order now"). With more than one message they take turns, fading every few seconds, and they pause while
someone points at or tabs into the bar (WCAG 2.2.2); with reduced motion turned on all the messages show together
instead. An optional close button hides the bar (a real, labelled checkbox, so it works with the keyboard and needs no
JavaScript). Styles: "brand" (brand colour strip), "dark" (near-black strip) or "soft" (pale brand tint). Text wraps
neatly on phones and every colour pair passes WCAG AA. Saves notice.html and notice-preview.html in
Kinetic Web Designs/<name>/web.
"""

import html
import re

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on
from design_social import mix

NAMES = {"make_announcement_bar"}
STYLES = ("brand", "dark", "soft")
MAX_MESSAGES = 3
SECONDS = 5
LINK = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]*|#[\w-]*|mailto:[^\s\"'<>]+|tel:[\d+ ()-]+)$")


def colours(brand: str, style: str) -> dict:
    if style == "brand":
        bg = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
        return {"bg": bg, "text": on(bg)}
    if style == "dark":
        return {"bg": "#18181b", "text": "#ffffff"}
    bg = "#%02x%02x%02x" % mix(brand, "#ffffff", 0.86)
    return {"bg": bg, "text": "#18181b"}


def keyframes(n: int) -> str:
    if n == 1:
        return ""
    share = 100 / n
    fade = min(4.0, share / 6)
    # start fully shown, so the first message is visible at once (even if the page loads under the pointer)
    return (f"@keyframes an-turn {{ 0%, {share - fade:.2f}% {{ opacity: 1; visibility: visible; }} "
            f"{share:.2f}%, {100 - fade:.2f}% {{ opacity: 0; visibility: hidden; }} "
            "100% { opacity: 1; visibility: visible; } }")


def block(d: dict) -> str:
    e = html.escape
    c = colours(d["brand"], d["style"])
    n = len(d["messages"])
    items = []
    for m in d["messages"]:
        link = f' <a href="{e(m["link"])}">{e(m["link_text"])}</a>' if m["link"] else ""
        items.append(f'      <p class="an-msg">{e(m["text"])}{link}</p>')
    msgs = "\n".join(items)
    turns = ""
    if n > 1:
        delays = " ".join(f".an-msg:nth-child({i + 1}) {{ animation-delay: {i * SECONDS}s; }}" for i in range(1, n))
        turns = f"""
    @media (prefers-reduced-motion: no-preference) {{
      .an-msgs {{ display: grid; }}
      .an-msg {{ grid-area: 1 / 1; opacity: 0; visibility: hidden;
                animation: an-turn {n * SECONDS}s linear infinite; }}
      {delays}
      .an-bar:hover .an-msg, .an-bar:focus-within .an-msg {{ animation-play-state: paused; }}
      {keyframes(n)}
    }}"""
    close_box = ('\n  <input class="an-box" type="checkbox" id="an-close" aria-label="Close announcement">'
                 if d["closable"] else "")
    close = ('\n    <label class="an-x" for="an-close" aria-hidden="true">&times;</label>' if d["closable"] else "")
    return f"""<!-- Announcement bar for {e(d["name"])}: paste this as the very first thing inside <body>. -->
<div class="announce" role="region" aria-label="Announcement"
     style="--an-bg:{c["bg"]};--an-text:{c["text"]}">
  <style>
    .announce {{ font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }}
    .an-bar {{ position: relative; display: flex; align-items: center; justify-content: center;
              background: var(--an-bg); color: var(--an-text); padding: .55rem 3rem; min-height: 44px;
              box-sizing: border-box; text-align: center; font-size: .95rem; line-height: 1.4; }}
    .an-msgs {{ display: flex; flex-wrap: wrap; justify-content: center; gap: .25rem 1.5rem; }}
    .an-msg {{ margin: 0; font-weight: 600; }}
    .an-msg a {{ color: inherit; font-weight: 800; text-underline-offset: 3px; margin-left: .35rem;
                white-space: nowrap; }}
    .an-box {{ position: absolute; opacity: 0; width: 1px; height: 1px; margin: 0; }}
    .an-box:checked ~ .an-bar {{ display: none; }}
    .an-x {{ position: absolute; right: .25rem; top: 50%; transform: translateY(-50%); display: grid;
            place-items: center; width: 44px; height: 44px; cursor: pointer; font-size: 1.5rem; line-height: 1; }}
    .an-msg a:focus-visible, .an-box:focus-visible ~ .an-bar .an-x {{ outline: 3px solid currentColor;
                                                                     outline-offset: 2px; border-radius: 4px; }}
    @media (max-width: 30rem) {{ .an-bar {{ font-size: .88rem; padding-left: 1rem; }} }}{turns}
  </style>{close_box}
  <div class="an-bar">
    <div class="an-msgs">
{msgs}
    </div>{close}
  </div>
</div>
"""


def run(settings: Settings, args: dict) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))
    if not name:
        raise ValueError("Give the business name for the announcement bar.")
    brand = colour(args.get("colour") or "")
    style = clean(args.get("style")) or "brand"
    if style not in STYLES:
        raise ValueError("Style can be brand (brand-colour strip), dark (near-black) or soft (pale tint).")
    raw = args.get("messages") or []
    if isinstance(raw, (str, dict)):
        raw = [raw]
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_MESSAGES:
        raise ValueError(f"Give 1 to {MAX_MESSAGES} short messages; one is often enough.")
    messages = []
    for i, item in enumerate(raw, 1):
        item = item if isinstance(item, dict) else {"text": item}
        text = clean(item.get("text"))
        if not text:
            raise ValueError(f"Message {i} has no words.")
        if len(text) > 90:
            raise ValueError(f"Keep message {i} under 90 letters so it fits on one line on a laptop.")
        link = clean(item.get("link"))
        if link and not LINK.match(link):
            raise ValueError(f"Message {i}'s link '{link[:60]}' isn't one I can use; give https://..., /page, "
                             "#section, mailto: or tel:.")
        messages.append({"text": text, "link": link, "link_text": clean(item.get("link_text"))[:24] or "Find out more"})
    d = {"name": name, "brand": brand, "style": style, "messages": messages,
         "closable": bool(args.get("closable", True))}
    code = block(d)
    preview = (f"<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               f"content=\"width=device-width, initial-scale=1\">\n<title>{html.escape(name)} | Announcement</title>\n"
               "</head>\n<body style=\"margin:0;background:#fafafa\">\n" + code
               + "<p style=\"font-family:system-ui;padding:2rem;color:#52525b\">The rest of the page goes here.</p>\n"
               "</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "notice.html").write_text(code, encoding="utf-8")
    (path / "notice-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    turns = (f" The {len(messages)} messages take turns every {SECONDS} seconds and pause when someone points at "
             "them." if len(messages) > 1 else "")
    return (f"Made a {style} announcement bar for {name} in {where}: notice.html to paste as the first thing inside "
            f"<body> and notice-preview.html to check it.{turns} Take it down when the offer or notice ends.")


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_announcement_bar",
        "description": "Make a paste-in announcement bar for the very top of a website in the brand colour: 1-3 "
                       "short messages (e.g. 'Free delivery over £30', 'Closed 25-26 December'), each with an "
                       "optional link, taking turns if more than one (pauses on hover, all shown with reduced "
                       "motion), and an optional close button. Brand, dark or soft style, AA contrast, no "
                       "JavaScript. Saves notice.html and a preview in Kinetic Web Designs/<name>/web. Answer in "
                       "plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#c2410c'."},
                "messages": {"type": "array", "description": "1-3 messages.", "items": {
                    "type": "object", "properties": {
                        "text": {"type": "string", "description": "e.g. 'Free delivery on orders over £30'."},
                        "link": {"type": "string", "description": "Optional link, e.g. /shop."},
                        "link_text": {"type": "string", "description": "Link words (default 'Find out more')."}},
                    "required": ["text"]}},
                "style": {"type": "string", "enum": list(STYLES), "description": "Default brand."},
                "closable": {"type": "boolean", "description": "Show a close button (default true)."},
            },
            "required": ["name", "colour", "messages"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
