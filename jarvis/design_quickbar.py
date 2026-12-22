"""Quick contact bars: a sticky "Call / WhatsApp / Book" bar that stays on screen as visitors scroll.

make_quick_bar turns a phone number, a WhatsApp number (with an optional message already typed in), a booking link
and/or an email address (1 to 3 of them) into a paste-in HTML block in the brand colour. On a phone it's a bar fixed
to the bottom of the screen with big, thumb-sized buttons side by side (clear of the iPhone home bar), plus a spacer
so it never covers the page's last lines; on a laptop it becomes small rounded buttons floating in the bottom-right
corner, or can be hidden there. The first action is the main brand-colour button and the others are outlined. Each
button has an icon and a word, every colour pair passes WCAG AA, it slides in gently (not for people who turn motion
off), it's left off printed pages, and there's no JavaScript. Saves quickbar.html and quickbar-preview.html in
Kinetic Web Designs/<name>/web.
"""

import html
import re
from urllib.parse import quote

import memory
from config import Settings
from design_contact import CODES, phone_link
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on

NAMES = {"make_quick_bar"}
LINK = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]*)$")
EMAIL = re.compile(r"^[^@\s\"'<>]+@[^@\s\"'<>]+\.[A-Za-z]{2,}$")
ICONS = {
    "call": '<path d="M5 4h3l2 5-2.5 1.5a11 11 0 0 0 6 6L15 14l5 2v3a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2"/>',
    "whatsapp": '<path d="M3 21l1.6-4.8A8.5 8.5 0 1 1 8 19.6Z"/><path d="M9 10c.5 2 2.5 4 4.5 4.6l1.2-1.2 2 .9'
                '-.4 1.6c-3.5.3-8-4-7.7-7.5l1.6-.4.9 2Z"/>',
    "book": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4M9 15l2 2 4-4"/>',
    "email": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/>',
}


def icon(kind: str) -> str:
    return ('<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">{ICONS[kind]}</svg>')


def block(d: dict) -> str:
    e = html.escape
    brand = d["brand"]
    btn = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    btn_on = on(btn)
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    links = []
    for i, (kind, label, href, sr) in enumerate(d["actions"]):
        cls = "qb-main" if i == 0 else "qb-alt"
        links.append(f'    <a class="{cls}" href="{e(href)}">{icon(kind)}<span>{e(label)}</span>'
                     f'<span class="qb-sr"> {e(sr)}</span></a>')
    desk = ("    .quickbar { display: none; }\n      .qb-space { display: none; }" if not d["laptop"] else
            """    .quickbar { left: auto; right: 1.25rem; bottom: 1.25rem; flex-direction: column;
                  align-items: flex-end; gap: .6rem; padding: 0; background: none; border: 0; box-shadow: none; }
      .quickbar a, .quickbar.qb-3 a { flex: none; flex-direction: row; gap: .45rem; min-height: 3rem;
                    padding: 0 1.2rem; border-radius: 999px; font-size: 1rem;
                    box-shadow: 0 10px 30px rgb(0 0 0 / .18); }
      .quickbar a.qb-alt { background: #fff; }
      .qb-space { display: none; }""")
    return f"""<!-- Quick contact bar for {e(d["name"])}: paste this block just before </body> on every page. -->
<div class="qb-space" aria-hidden="true"></div>
<nav class="quickbar{' qb-3' if len(d['actions']) == 3 else ''}" aria-label="Quick contact"
     style="--qb-btn:{btn};--qb-btn-on:{btn_on};--qb-accent:{accent}">
  <style>
    .quickbar {{ position: fixed; z-index: 9990; left: 0; right: 0; bottom: 0; display: flex; gap: .5rem;
                padding: .6rem .75rem calc(.6rem + env(safe-area-inset-bottom)); background: #fff;
                border-top: 1px solid #e4e4e7; box-shadow: 0 -8px 24px rgb(0 0 0 / .08);
                font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
                animation: qb-in .5s ease-out both .4s; }}
    .quickbar a {{ flex: 1 1 0; min-width: 0; display: inline-flex; align-items: center; justify-content: center;
                  gap: .45rem; min-height: 3rem; border-radius: 999px; font-weight: 700; font-size: 1rem;
                  text-decoration: none; white-space: nowrap; }}
    .quickbar svg {{ flex: none; }}
    .quickbar.qb-3 a {{ flex-direction: column; gap: .15rem; min-height: 3.4rem; border-radius: 1rem;
                       font-size: .85rem; }}
    .quickbar a.qb-main {{ background: var(--qb-btn); color: var(--qb-btn-on); }}
    .quickbar a.qb-alt {{ border: 2px solid var(--qb-accent); color: var(--qb-accent); }}
    .quickbar a:focus-visible {{ outline: 3px solid var(--qb-accent); outline-offset: 3px; }}
    .qb-sr {{ position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%);
             white-space: nowrap; }}
    .qb-space {{ height: calc(5.25rem + env(safe-area-inset-bottom)); }}
    @keyframes qb-in {{ from {{ transform: translateY(120%); }} to {{ transform: none; }} }}
    @media (min-width: 48rem) {{
  {desk}
    }}
    @media (prefers-reduced-motion: reduce) {{ .quickbar {{ animation: none; }} }}
    @media print {{ .quickbar, .qb-space {{ display: none; }} }}
  </style>
{chr(10).join(links)}
</nav>
"""


def run(settings: Settings, args: dict) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))[:60]
    if not name:
        raise ValueError("Give the business name for the quick contact bar.")
    brand = colour(args.get("colour") or "")
    country = clean(args.get("country")).upper() or "GB"
    if country not in CODES:
        raise ValueError(f"Give the country as one of: {', '.join(CODES)}.")
    order = [clean(o).lower() for o in (args.get("order") or [])] if isinstance(args.get("order"), list) else []
    phone = clean(args.get("phone"))
    whatsapp = args.get("whatsapp")
    actions = {}
    if phone:
        actions["call"] = ("call", "Call", f"tel:{phone_link(phone, country)}", f"{name} on {phone}")
    if whatsapp:
        same = whatsapp is True or clean(whatsapp).lower() in {"yes", "same", "true", "same as phone"}
        number = phone if same else clean(whatsapp)
        if not number:
            raise ValueError("Give the WhatsApp number (or a phone number to use for WhatsApp too).")
        link = f"https://wa.me/{phone_link(number, country).lstrip('+')}"
        message = clean(args.get("whatsapp_message"))[:160]
        if message:
            link += f"?text={quote(message)}"
        actions["whatsapp"] = ("whatsapp", "WhatsApp", link, f"{name} (opens WhatsApp)")
    book = clean(args.get("book"))
    if book:
        if not LINK.match(book):
            raise ValueError("Give the booking link as https://... or a site path like /book.")
        label = clean(args.get("book_label"))[:14] or "Book"
        actions["book"] = ("book", label, book, f"with {name}")
    email = clean(args.get("email"))
    if email:
        if not EMAIL.match(email):
            raise ValueError("That email address doesn't look right, e.g. hello@business.co.uk.")
        actions["email"] = ("email", "Email", f"mailto:{email}", f"{name} at {email}")
    if not 1 <= len(actions) <= 3:
        raise ValueError("Give 1 to 3 ways to get in touch: phone, whatsapp, book and/or email.")
    bad = [o for o in order if o not in actions]
    if bad:
        raise ValueError(f"The order can only use the ways you gave: {', '.join(actions)}.")
    keys = order + [k for k in actions if k not in order]
    laptop = args.get("laptop") is not False
    d = {"name": name, "brand": brand, "actions": [actions[k] for k in keys], "laptop": laptop}
    code = block(d)
    filler = "".join(f"<p style=\"max-width:40rem;margin:1rem auto;padding:0 1rem;line-height:1.7;color:#3f3f46\">"
                     f"Sample page text {i} so you can scroll and see the bar stay put.</p>" for i in range(1, 25))
    preview = (f"<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               "content=\"width=device-width, initial-scale=1, viewport-fit=cover\">\n"
               f"<title>{html.escape(name)} | Quick contact bar</title>\n</head>\n<body style=\"margin:0;"
               f"font-family:system-ui,sans-serif;background:#fafafa\">\n<h1 style=\"text-align:center\">"
               f"{html.escape(name)}</h1>\n{filler}\n{code}</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "quickbar.html").write_text(code, encoding="utf-8")
    (path / "quickbar-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    first = d["actions"][0][1]
    tips = [f"'{first}' is the main button; put the way you most want people to reach you first."]
    if "whatsapp" in actions and not clean(args.get("whatsapp_message")):
        tips.append("Add a WhatsApp starter message like 'Hi, I'd like a quote for...' so people know what to say.")
    where_shown = "a bottom bar on phones and floating buttons on laptops" if laptop else "a bottom bar on phones only"
    return (f"Made a quick contact bar for {name} ({', '.join(a[1] for a in d['actions'])}) in {where}: quickbar.html "
            f"to paste just before </body> on every page and quickbar-preview.html to check it. It shows as "
            f"{where_shown}. " + " ".join(tips)).strip()


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_quick_bar",
        "description": "Make a paste-in sticky 'Call / WhatsApp / Book' contact bar for a website in the brand "
                       "colour from 1-3 of: phone, WhatsApp (optional starter message), booking link, email. A "
                       "thumb-sized bar fixed to the bottom on phones (clear of the iPhone home bar, never covers "
                       "the page end) and floating buttons bottom-right on laptops (or hidden there). No JavaScript. "
                       "Saves quickbar.html and a preview in Kinetic Web Designs/<name>/web. Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#c2410c'."},
                "country": {"type": "string", "description": "Two-letter code for local numbers (default GB)."},
                "phone": {"type": "string"},
                "whatsapp": {"type": "string", "description": "WhatsApp number, or 'same' to use the phone number."},
                "whatsapp_message": {"type": "string", "description": "Starter message typed in for them."},
                "book": {"type": "string", "description": "Booking link (https:// or /book)."},
                "book_label": {"type": "string", "description": "Button word (default 'Book')."},
                "email": {"type": "string"},
                "order": {"type": "array", "items": {"type": "string", "enum": ["call", "whatsapp", "book", "email"]},
                          "description": "Button order; the first is the main button."},
                "laptop": {"type": "boolean", "description": "Show on laptops too (default true)."},
            },
            "required": ["name", "colour"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
