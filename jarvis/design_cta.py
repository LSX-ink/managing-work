"""Call-to-action bands: the "Ready to book?" strip near the bottom of a page that turns a reader into a customer.

make_cta_band writes a paste-in HTML block in the brand colour that follows what works on small-business sites: one
short headline that asks for the action ("Ready for your best cut yet?"), one supporting line that removes a worry
("Book online in 2 minutes. No deposit."), one big main button, and an optional second way in (a tap-to-call phone
number or a WhatsApp link) for people who would rather talk. Styles: "solid" (a full brand-colour band with a soft
pattern), "card" (a rounded brand-colour card floating on the page) or "soft" (a pale brand tint with brand
buttons). Words and buttons stack on phones and sit side by side on a laptop, buttons are at least 48px tall, the
optional urgency line ("Only 3 slots left this week") is shown only when given and must be true, every colour pair
passes WCAG AA and nothing needs JavaScript. Saves cta.html and cta-preview.html in Kinetic Web Designs/<name>/web.
"""

import html
import re

import memory
from config import Settings
from design_contact import CODES, phone_link
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on
from design_social import mix

NAMES = {"make_cta_band"}
STYLES = ("solid", "card", "soft")
LINK = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]*|#[\w-]*|mailto:[^\s\"'<>]+|tel:[\d+ ()-]+)$")


def colours(brand: str, style: str) -> dict:
    solid = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    if style in ("solid", "card"):
        text = on(solid)
        # the main button flips to the text colour so it stands out on the brand background
        return {"bg": solid, "text": text, "soft": text, "btn": text, "btn_text": solid, "line": text}
    bg = "#%02x%02x%02x" % mix(brand, "#ffffff", 0.9)
    btn = solid
    accent = brand if ratio(brand, bg) >= AA else fix(brand, bg, AA)
    return {"bg": bg, "text": "#18181b", "soft": "#3f3f46", "btn": btn, "btn_text": on(btn), "line": accent}


def block(d: dict) -> str:
    e = html.escape
    c = colours(d["brand"], d["style"])
    second = ""
    if d["phone"]:
        second = f'<a class="cta-alt" href="tel:{e(d["phone_link"])}">Or call {e(d["phone"])}</a>'
    elif d["whatsapp"]:
        second = f'<a class="cta-alt" href="https://wa.me/{e(d["whatsapp"].lstrip("+"))}">Or message us on WhatsApp</a>'
    line = f'\n      <p class="cta-line">{e(d["line"])}</p>' if d["line"] else ""
    urgent = f'\n      <p class="cta-urgent">{e(d["urgency"])}</p>' if d["urgency"] else ""
    wrap = ("max-width: 68rem; margin: 0 auto; border-radius: 1.75rem; box-shadow: 0 24px 60px rgb(0 0 0 / .16);"
            if d["style"] == "card" else "")
    pattern = ("background-image: radial-gradient(rgb(255 255 255 / .09) 1.5px, transparent 1.5px); "
               "background-size: 22px 22px;" if d["style"] != "soft" else "")
    return f"""<!-- Call to action for {e(d["name"])}: paste this block just above the footer. -->
<section class="cta-band {d["style"]}" aria-labelledby="cta-title"
         style="--cta-bg:{c["bg"]};--cta-text:{c["text"]};--cta-soft:{c["soft"]};--cta-btn:{c["btn"]};\
--cta-btn-text:{c["btn_text"]};--cta-line:{c["line"]}">
  <style>
    .cta-band {{ font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; padding: 0 1rem; }}
    .cta-inner {{ background: var(--cta-bg); color: var(--cta-text); {pattern} {wrap}
                 padding: clamp(2.5rem, 7vw, 4.5rem) clamp(1.25rem, 5vw, 4rem); display: flex; flex-wrap: wrap;
                 align-items: center; justify-content: space-between; gap: 1.75rem 3rem; }}
    .cta-band.solid {{ padding: 0; }}
    .cta-band.soft .cta-inner {{ max-width: 68rem; margin: 0 auto; border-radius: 1.75rem;
                                border: 1px solid var(--cta-line); }}
    .cta-words {{ flex: 1 1 22rem; max-width: 40rem; }}
    .cta-band h2 {{ margin: 0; font-size: clamp(1.8rem, 4.5vw, 2.75rem); line-height: 1.1; letter-spacing: -.02em;
                   text-wrap: balance; }}
    .cta-line {{ margin: .9rem 0 0; font-size: clamp(1.05rem, 2vw, 1.2rem); line-height: 1.5; color: var(--cta-soft); }}
    .cta-urgent {{ margin: .9rem 0 0; font-weight: 700; color: var(--cta-line); }}
    .cta-urgent::before {{ content: "● "; }}
    .cta-acts {{ display: flex; flex-direction: column; align-items: flex-start; gap: .6rem; }}
    .cta-btn {{ box-sizing: border-box; display: inline-flex; align-items: center; justify-content: center;
               min-height: 56px; padding: .9rem 1.9rem; border-radius: 1rem; background: var(--cta-btn);
               color: var(--cta-btn-text); font-weight: 800; font-size: 1.1rem; text-decoration: none;
               white-space: nowrap; box-shadow: 0 8px 24px rgb(0 0 0 / .14); }}
    .cta-alt {{ display: inline-flex; align-items: center; min-height: 48px; color: var(--cta-text);
               font-weight: 600; }}
    .cta-band a:focus-visible {{ outline: 3px solid var(--cta-line); outline-offset: 3px; border-radius: 6px; }}
    @media (max-width: 40rem) {{ .cta-acts {{ width: 100%; }} .cta-btn {{ width: 100%; white-space: normal; }} }}
    @media (prefers-reduced-motion: no-preference) {{
      .cta-btn {{ transition: transform .15s ease; }} .cta-btn:hover {{ transform: translateY(-2px); }}
    }}
  </style>
  <div class="cta-inner">
    <div class="cta-words">
      <h2 id="cta-title">{e(d["headline"])}</h2>{line}{urgent}
    </div>
    <p class="cta-acts">
      <a class="cta-btn" href="{e(d["link"])}">{e(d["button"])}</a>{second}
    </p>
  </div>
</section>
"""


def run(settings: Settings, args: dict) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))
    if not name:
        raise ValueError("Give the business name for the call to action.")
    brand = colour(args.get("colour") or "")
    style = clean(args.get("style")) or "solid"
    if style not in STYLES:
        raise ValueError("Style can be solid (full brand band), card (rounded brand card) or soft (pale tint).")
    headline = clean(args.get("headline"))
    if not headline:
        raise ValueError("Give a short headline that asks for the action, e.g. 'Ready for your best cut yet?'.")
    if len(headline) > 70:
        raise ValueError("Keep the headline under 70 letters; one short line works best.")
    line = clean(args.get("line"))
    if len(line) > 160:
        raise ValueError("Keep the supporting line under 160 letters.")
    button = clean(args.get("button")) or "Book now"
    if len(button) > 30:
        raise ValueError("Keep the button under 30 letters, e.g. 'Book your visit'.")
    link = clean(args.get("link")) or "#contact"
    if not LINK.match(link):
        raise ValueError(f"The button link '{link[:60]}' isn't one I can use; give https://..., /page, #section, "
                         "mailto: or tel:.")
    country = clean(args.get("country")).upper()
    if country and country not in CODES:
        raise ValueError(f"Country can be {', '.join(CODES)} (it sets the phone code).")
    phone = clean(args.get("phone"))
    whatsapp = clean(args.get("whatsapp"))
    wa = phone_link(whatsapp, country) if whatsapp else ""
    if wa and not wa.startswith("+"):
        raise ValueError("Give the WhatsApp number with its country code (or set the country).")
    d = {"name": name, "brand": brand, "style": style, "headline": headline, "line": line, "button": button,
         "link": link, "phone": phone, "phone_link": phone_link(phone, country) if phone else "", "whatsapp": wa,
         "urgency": clean(args.get("urgency"))[:60]}
    code = block(d)
    preview = (f"<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               f"content=\"width=device-width, initial-scale=1\">\n<title>{html.escape(name)} | Call to action</title>"
               "\n</head>\n<body style=\"margin:0;padding:56px 0;background:#fafafa\">\n" + code + "</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "cta.html").write_text(code, encoding="utf-8")
    (path / "cta-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    tips = []
    if not line:
        tips.append("Add a line that removes a worry (e.g. 'Book online in 2 minutes. No deposit.').")
    if d["urgency"]:
        tips.append("Only keep the urgency line while it's true; UK advertising rules ban false urgency.")
    return (f"Made a {style} call-to-action band for {name} in {where}: cta.html to paste near the bottom of the page "
            "and cta-preview.html to check it. " + " ".join(tips)).strip()


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_cta_band",
        "description": "Make a paste-in 'Ready to book?' call-to-action band for a website in the brand colour: "
                       "short headline, a line that removes a worry, one big button and an optional tap-to-call or "
                       "WhatsApp link, plus an optional true urgency line. Styles: solid band, floating card or soft "
                       "tint. Stacks on phones, AA contrast, no JavaScript. Saves cta.html and a preview in "
                       "Kinetic Web Designs/<name>/web. Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#c2410c'."},
                "style": {"type": "string", "enum": list(STYLES), "description": "Default solid."},
                "headline": {"type": "string", "description": "e.g. 'Ready for your best cut yet?'"},
                "line": {"type": "string", "description": "e.g. 'Book online in 2 minutes. No deposit.'"},
                "button": {"type": "string", "description": "Default 'Book now'."},
                "link": {"type": "string", "description": "Button link (default #contact)."},
                "country": {"type": "string", "enum": list(CODES), "description": "Sets the phone code, e.g. GB."},
                "phone": {"type": "string", "description": "Optional 'Or call ...' number."},
                "whatsapp": {"type": "string", "description": "Optional WhatsApp number (used if no phone)."},
                "urgency": {"type": "string", "description": "Optional true line, e.g. 'Only 3 slots left this week'."},
            },
            "required": ["name", "colour", "headline"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
