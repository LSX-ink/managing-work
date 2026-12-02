"""Email sign-up boxes: "Get 10% off your first order" forms that grow a small business's own mailing list.

make_signup_section writes a paste-in HTML block in the brand colour with a short headline, a line saying what people
get and how often ("One email a month with new cakes and offers"), a labelled email box (and an optional first-name
box), a big button, a clear consent line linking to the privacy page and an "Unsubscribe any time" promise, which UK
GDPR and PECR expect for marketing emails. The form posts straight to the business's email service (Mailchimp,
Brevo, Buttondown, MailerLite or any https form address), uses the right input types so phones show the email
keyboard and autofill works, and has a hidden spam trap field. Styles: "band" (brand colour) or "card" (white card
with a brand button). Fields stack on phones and sit in one row on a laptop, every colour pair passes WCAG AA and
nothing needs JavaScript. Saves signup.html and signup-preview.html in Kinetic Web Designs/<name>/web.
"""

import html
import re

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on

NAMES = {"make_signup_section"}
STYLES = ("band", "card")
ACTION = re.compile(r"^https://[^\s\"'<>]+$")
PAGE = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]*)$")
FIELD = re.compile(r"^[A-Za-z][\w\[\]-]{0,39}$")
SERVICES = {"mailchimp": ("EMAIL", "FNAME"), "brevo": ("EMAIL", "FIRSTNAME"), "mailerlite": ("fields[email]",
            "fields[name]"), "buttondown": ("email", "metadata__first_name"), "other": ("email", "first_name")}


def colours(brand: str, style: str) -> dict:
    solid = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    if style == "band":
        text = on(solid)
        return {"bg": solid, "text": text, "soft": text, "btn": text, "btn_text": solid, "ring": text}
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    return {"bg": "#ffffff", "text": "#18181b", "soft": "#3f3f46", "btn": solid, "btn_text": on(solid),
            "ring": accent}


def block(d: dict) -> str:
    e = html.escape
    c = colours(d["brand"], d["style"])
    line = f'\n      <p class="su-line">{e(d["line"])}</p>' if d["line"] else ""
    first = ""
    if d["ask_name"]:
        first = (f'\n      <label class="su-field"><span>First name</span>\n        <input type="text" '
                 f'name="{e(d["name_field"])}" autocomplete="given-name" maxlength="60"></label>')
    privacy = f' See our <a href="{e(d["privacy"])}">privacy policy</a>.' if d["privacy"] else ""
    card = ("border-radius: 1.75rem; box-shadow: 0 20px 50px rgb(0 0 0 / .1); border: 1px solid #e4e4e7;"
            if d["style"] == "card" else "")
    return f"""<!-- Email sign-up for {e(d["name"])}: paste this block above the footer. -->
<section class="signup {d["style"]}" aria-labelledby="su-title"
         style="--su-bg:{c["bg"]};--su-text:{c["text"]};--su-soft:{c["soft"]};--su-btn:{c["btn"]};\
--su-btn-text:{c["btn_text"]};--su-ring:{c["ring"]}">
  <style>
    .signup {{ font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; padding: 0 1rem; }}
    .su-inner {{ max-width: 46rem; margin: 0 auto; background: var(--su-bg); color: var(--su-text); {card}
                padding: clamp(2rem, 6vw, 3.5rem) clamp(1.25rem, 5vw, 3rem); text-align: center; }}
    .signup.band {{ padding: 0; background: var(--su-bg); }}
    .signup h2 {{ margin: 0; font-size: clamp(1.6rem, 4vw, 2.3rem); line-height: 1.15; text-wrap: balance; }}
    .su-line {{ margin: .75rem auto 0; max-width: 34rem; color: var(--su-soft); font-size: 1.08rem;
               line-height: 1.55; }}
    .su-form {{ margin: 1.75rem 0 0; display: flex; flex-wrap: wrap; gap: .75rem; justify-content: center;
               align-items: flex-end; text-align: left; }}
    .su-field {{ flex: 1 1 13rem; display: flex; flex-direction: column; gap: .35rem; font-weight: 600;
                font-size: .95rem; }}
    .su-field input {{ box-sizing: border-box; width: 100%; min-height: 52px; padding: .75rem 1rem;
                      border: 2px solid #71717a; border-radius: .9rem; background: #fff; color: #18181b;
                      font: inherit; font-weight: 400; font-size: 1rem; }}
    .su-btn {{ box-sizing: border-box; flex: 0 0 auto; min-height: 52px; padding: .8rem 1.6rem; border: 0;
              border-radius: .9rem; background: var(--su-btn); color: var(--su-btn-text); font: inherit;
              font-weight: 800; font-size: 1.05rem; cursor: pointer; }}
    .su-trap {{ position: absolute; left: -9999px; width: 1px; height: 1px; overflow: hidden; }}
    .su-consent {{ margin: 1rem auto 0; max-width: 34rem; font-size: .88rem; line-height: 1.5;
                  color: var(--su-soft); }}
    .su-consent a {{ color: inherit; font-weight: 700; }}
    .signup input:focus-visible, .signup button:focus-visible, .signup a:focus-visible {{
      outline: 3px solid var(--su-ring); outline-offset: 3px; }}
    @media (max-width: 36rem) {{ .su-btn {{ flex-basis: 100%; }} }}
  </style>
  <div class="su-inner">
    <h2 id="su-title">{e(d["headline"])}</h2>{line}
    <form class="su-form" action="{e(d["action"])}" method="post" target="_blank">{first}
      <label class="su-field"><span>Email address</span>
        <input type="email" name="{e(d["email_field"])}" autocomplete="email" inputmode="email" required
               maxlength="120"></label>
      <div class="su-trap" aria-hidden="true"><input type="text" name="{e(d["trap"])}" tabindex="-1"
           autocomplete="off" value=""></div>
      <button class="su-btn" type="submit">{e(d["button"])}</button>
    </form>
    <p class="su-consent">By signing up you agree to get emails from {e(d["name"])}. Unsubscribe any time.{privacy}</p>
  </div>
</section>
"""


def run(settings: Settings, args: dict) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))
    if not name:
        raise ValueError("Give the business name for the sign-up box.")
    brand = colour(args.get("colour") or "")
    style = clean(args.get("style")) or "band"
    if style not in STYLES:
        raise ValueError("Style can be band (brand-colour strip) or card (white card with a brand button).")
    action = clean(args.get("action"))
    if not ACTION.match(action):
        raise ValueError("Give the sign-up form address from the email service (it starts https://), e.g. the "
                         "form action from Mailchimp's embedded form.")
    service = clean(args.get("service")).lower() or "other"
    if service not in SERVICES:
        raise ValueError(f"Service can be {', '.join(SERVICES)}.")
    email_field, name_field = SERVICES[service]
    email_field = clean(args.get("email_field")) or email_field
    if not FIELD.match(email_field):
        raise ValueError("The email field name can only use letters, numbers, _ - and [ ].")
    headline = clean(args.get("headline")) or "Join our mailing list"
    if len(headline) > 70:
        raise ValueError("Keep the headline under 70 letters.")
    line = clean(args.get("line"))
    if len(line) > 160:
        raise ValueError("Keep the line under 160 letters.")
    privacy = clean(args.get("privacy"))
    if privacy and not PAGE.match(privacy):
        raise ValueError("Give the privacy page as https://... or a site path like /privacy.")
    # Mailchimp names its spam trap after the list; others accept any unused field name
    trap = clean(args.get("trap_field")) or "website"
    if not FIELD.match(trap):
        raise ValueError("The spam trap field name can only use letters, numbers, _ - and [ ].")
    d = {"name": name, "brand": brand, "style": style, "action": action, "email_field": email_field,
         "name_field": name_field, "ask_name": bool(args.get("ask_name")), "headline": headline, "line": line,
         "button": clean(args.get("button"))[:30] or "Sign me up", "privacy": privacy, "trap": trap}
    code = block(d)
    preview = (f"<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               f"content=\"width=device-width, initial-scale=1\">\n<title>{html.escape(name)} | Sign up</title>\n"
               "</head>\n<body style=\"margin:0;padding:56px 0;background:#fafafa\">\n" + code + "</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "signup.html").write_text(code, encoding="utf-8")
    (path / "signup-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    tips = []
    if not privacy:
        tips.append("Add the privacy page link; UK GDPR expects people to see how their email is used.")
    if not line:
        tips.append("Add a line saying what people get and how often (e.g. 'One email a month, 10% off your "
                    "first order').")
    if service == "mailchimp" and not clean(args.get("trap_field")):
        tips.append("For Mailchimp, copy the b_... spam trap name from its embedded form into trap_field.")
    return (f"Made a {style} email sign-up box for {name} in {where}: signup.html to paste above the footer and "
            "signup-preview.html to check it. Send a test sign-up to make sure it reaches the list. "
            + " ".join(tips)).strip()


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_signup_section",
        "description": "Make a paste-in email sign-up box for a website in the brand colour: headline, a line "
                       "saying what people get, email box (optional first name), button, and a consent line with "
                       "'Unsubscribe any time' and the privacy link. Posts to the business's email service "
                       "(Mailchimp, Brevo, MailerLite, Buttondown or any https form address). Band or card style, "
                       "AA contrast, spam trap, no JavaScript. Saves signup.html and a preview in "
                       "Kinetic Web Designs/<name>/web. Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#c2410c'."},
                "action": {"type": "string", "description": "The email service's form address (https://...)."},
                "service": {"type": "string", "enum": list(SERVICES), "description": "Sets the field names."},
                "style": {"type": "string", "enum": list(STYLES), "description": "Default band."},
                "headline": {"type": "string", "description": "e.g. 'Get 10% off your first order'."},
                "line": {"type": "string", "description": "What people get and how often."},
                "button": {"type": "string", "description": "Default 'Sign me up'."},
                "ask_name": {"type": "boolean", "description": "Also ask for a first name."},
                "privacy": {"type": "string", "description": "Privacy page link, e.g. /privacy."},
                "email_field": {"type": "string", "description": "Override the email field name."},
                "trap_field": {"type": "string", "description": "Spam trap field name (Mailchimp's b_...)."},
            },
            "required": ["name", "colour", "action"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
