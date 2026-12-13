"""Quote request forms: a "Get a free quote" enquiry form for a business website, in the brand colour.

make_quote_form writes a paste-in HTML form that asks for what the business needs to price a job: name, email,
phone, an optional postcode, a "What do you need?" choice built from the business's own services (up to 10), an
optional budget range, how they'd like to be contacted, and a message box with a helpful hint. Every box has a visible
label, the right input type (so phones show the number or email keyboard and autofill fills them in), and a
friendly red hint that appears only after someone leaves a box wrongly filled (CSS :user-invalid, no JavaScript).
It posts straight to a free form service (Formspree, Web3Forms or Netlify Forms) or any https form address, with a
hidden spam trap and an optional thank-you page. A consent line links to the privacy page. Two columns on a laptop,
one on a phone, every colour pair passes WCAG AA. Saves quote.html and quote-preview.html in
Kinetic Web Designs/<name>/web.
"""

import html
import re

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on

NAMES = {"make_quote_form"}
MAX_SERVICES = 10
SERVICES = ("formspree", "web3forms", "netlify", "other")
LINK = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]*)$")
CONTACT = ("Phone", "Email", "WhatsApp")


def select(name: str, label: str, options: list[str], hint: str, required: bool) -> str:
    e = html.escape
    opts = "".join(f"\n          <option>{e(o)}</option>" for o in options)
    req = " required" if required else ""
    return f"""      <p class="qf-field">
        <label for="qf-{name}">{e(label)}{"" if required else ' <span class="qf-opt">(optional)</span>'}</label>
        <select id="qf-{name}" name="{name}"{req}>
          <option value="">{e(hint)}</option>{opts}
        </select>
      </p>"""


def field(name: str, label: str, kind: str, auto: str, required: bool, error: str, extra: str = "") -> str:
    e = html.escape
    req = " required" if required else ""
    opt = "" if required else ' <span class="qf-opt">(optional)</span>'
    return f"""      <p class="qf-field">
        <label for="qf-{name}">{e(label)}{opt}</label>
        <input id="qf-{name}" name="{name}" type="{kind}" autocomplete="{auto}"{req}{extra}
               aria-describedby="qf-{name}-err">
        <span class="qf-err" id="qf-{name}-err">{e(error)}</span>
      </p>"""


def block(d: dict) -> str:
    e = html.escape
    brand = d["brand"]
    btn = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    btn_on = on(btn)
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    service, action = d["service"], d["action"]
    hidden = ['<input type="text" name="_gotcha" class="qf-trap" tabindex="-1" autocomplete="off" '
              'aria-hidden="true">']
    form_attrs = f'action="{e(action)}" method="POST"'
    if service == "web3forms":
        hidden.append(f'<input type="hidden" name="access_key" value="{e(d["key"])}">')
        hidden.append(f'<input type="hidden" name="subject" value="New quote request for {e(d["name"])}">')
        hidden[0] = hidden[0].replace('name="_gotcha"', 'name="botcheck"')
        if d["thanks"]:
            hidden.append(f'<input type="hidden" name="redirect" value="{e(d["thanks"])}">')
    elif service == "netlify":
        thanks_attr = f' action="{e(d["thanks"])}"' if d["thanks"] else ""
        form_attrs = f'name="quote" method="POST" data-netlify="true" netlify-honeypot="_gotcha"{thanks_attr}'
        hidden.append('<input type="hidden" name="form-name" value="quote">')
    elif service == "formspree":
        hidden.append(f'<input type="hidden" name="_subject" value="New quote request for {e(d["name"])}">')
    rows = [
        field("name", "Your name", "text", "name", True, "Please tell us your name."),
        field("email", "Email", "email", "email", True, "Please enter an email like name@example.com."),
        field("phone", "Phone", "tel", "tel", d["phone_required"], "Please enter a phone number.",
              ' inputmode="tel" pattern="[0-9 +()-]{7,20}"'),
    ]
    if d["postcode"]:
        rows.append(field("postcode", d["postcode_label"], "text", "postal-code", False,
                          "Please check the postcode.", ' maxlength="10"'))
    if d["services"]:
        rows.append(select("service", "What do you need?", d["services"], "Choose one", True))
    if d["budgets"]:
        rows.append(select("budget", "Rough budget", d["budgets"], "Not sure yet", False))
    radios = "".join(f'\n          <label><input type="radio" name="contact_by" value="{c}"'
                     f'{" checked" if i == 0 else ""}> {c}</label>' for i, c in enumerate(d["contact_by"]))
    privacy = (f' We use your details only to reply about this request. See our <a href="{e(d["privacy"])}">'
               "privacy notice</a>." if d["privacy"] else " We use your details only to reply about this request.")
    intro = f'\n  <p class="qf-intro">{e(d["intro"])}</p>' if d["intro"] else ""
    return f"""<!-- Quote form for {e(d["name"])}: paste this block where the enquiry form should show. -->
<section class="quote" aria-labelledby="qf-title"
         style="--qf-btn:{btn};--qf-btn-on:{btn_on};--qf-accent:{accent}">
  <style>
    .quote {{ font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: #18181b;
             max-width: 46rem; margin: 0 auto; padding: 0 1rem; }}
    .quote h2 {{ text-align: center; font-size: clamp(1.75rem, 4.5vw, 2.5rem); margin: 0 0 .5rem; text-wrap: balance; }}
    .qf-intro {{ text-align: center; color: #52525b; margin: 0 auto; max-width: 36rem; line-height: 1.6; }}
    .quote form {{ margin-top: 1.75rem; background: #fff; border: 1px solid #e4e4e7; border-radius: 1.25rem;
                  padding: clamp(1.25rem, 4vw, 2rem); box-shadow: 0 10px 30px rgb(0 0 0 / .06);
                  display: grid; gap: 1rem 1.25rem; grid-template-columns: 1fr; }}
    @media (min-width: 40rem) {{ .quote form {{ grid-template-columns: 1fr 1fr; }} }}
    .qf-field {{ margin: 0; display: flex; flex-direction: column; gap: .35rem; }}
    .qf-wide {{ grid-column: 1 / -1; }}
    .quote label, .quote legend {{ font-weight: 600; font-size: .95rem; }}
    .qf-opt {{ font-weight: 400; color: #52525b; }}
    .quote input:not([type=radio]), .quote select, .quote textarea {{ font: inherit; font-size: 1rem; color: inherit;
        padding: .75rem .85rem; border: 1.5px solid #71717a; border-radius: .75rem; background: #fff; width: 100%;
        box-sizing: border-box; }}
    .quote textarea {{ min-height: 8rem; resize: vertical; }}
    .quote input:focus-visible, .quote select:focus-visible, .quote textarea:focus-visible,
    .quote button:focus-visible, .quote a:focus-visible {{ outline: 3px solid var(--qf-accent); outline-offset: 2px; }}
    .qf-err {{ display: none; color: #b91c1c; font-size: .875rem; }}
    .quote input:user-invalid {{ border-color: #b91c1c; }}
    .quote input:user-invalid + .qf-err {{ display: block; }}
    .quote fieldset {{ border: 0; margin: 0; padding: 0; }}
    .quote fieldset div {{ display: flex; flex-wrap: wrap; gap: .5rem 1.25rem; margin-top: .4rem; }}
    .quote fieldset label {{ font-weight: 400; display: inline-flex; align-items: center; gap: .4rem;
                            min-height: 2.75rem; }}
    .quote input[type=radio] {{ width: 1.2rem; height: 1.2rem; accent-color: var(--qf-btn); }}
    .qf-hint {{ color: #52525b; font-size: .875rem; margin: 0; }}
    .qf-consent {{ margin: 0; color: #52525b; font-size: .875rem; line-height: 1.5; }}
    .qf-consent a {{ color: var(--qf-accent); }}
    .quote button {{ justify-self: start; font: inherit; font-weight: 700; font-size: 1.05rem; border: 0;
                    cursor: pointer; min-height: 3rem; padding: 0 1.75rem; border-radius: 999px;
                    background: var(--qf-btn); color: var(--qf-btn-on); }}
    .qf-trap {{ position: absolute; left: -9999px; width: 1px; height: 1px; opacity: 0; }}
  </style>
  <h2 id="qf-title">{e(d["title"])}</h2>{intro}
  <form {form_attrs}>
    {chr(10).join("    " + h for h in hidden).strip()}
{chr(10).join(rows)}
      <fieldset class="qf-wide">
        <legend>Best way to reach you</legend>
        <div>{radios}
        </div>
      </fieldset>
      <p class="qf-field qf-wide">
        <label for="qf-message">Tell us about the job</label>
        <span class="qf-hint" id="qf-message-hint">{e(d["hint"])}</span>
        <textarea id="qf-message" name="message" required minlength="10" maxlength="3000"
                  aria-describedby="qf-message-hint"></textarea>
      </p>
      <p class="qf-consent qf-wide">{privacy.strip()}</p>
      <button type="submit" class="qf-wide">{e(d["button"])}</button>
  </form>
</section>
"""


def run(settings: Settings, args: dict) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))[:60]
    if not name:
        raise ValueError("Give the business name for the quote form.")
    brand = colour(args.get("colour") or "")
    service = clean(args.get("service")).lower() or "formspree"
    if service not in SERVICES:
        raise ValueError(f"Give the form service as one of: {', '.join(SERVICES)}.")
    action, key = clean(args.get("action")), clean(args.get("key"))
    if service == "formspree":
        if not re.fullmatch(r"https://formspree\.io/f/[A-Za-z0-9]{6,12}", action):
            raise ValueError("Give the Formspree form address, like https://formspree.io/f/abcdwxyz (free at "
                             "formspree.io, New form).")
    elif service == "web3forms":
        if not re.fullmatch(r"[0-9a-fA-F-]{36}", key):
            raise ValueError("Give the Web3Forms access key (the long code from web3forms.com, sent to your email).")
        action = "https://api.web3forms.com/submit"
    elif service == "other":
        if not action.startswith("https://") or not LINK.match(action):
            raise ValueError("Give the form address the replies should go to, starting https://.")
    thanks = clean(args.get("thanks"))
    if thanks and not LINK.match(thanks):
        raise ValueError("Give the thank-you page as https://... or a site path like /thanks.")
    privacy = clean(args.get("privacy"))
    if privacy and not LINK.match(privacy):
        raise ValueError("Give the privacy page as https://... or a site path like /privacy.")
    raw = args.get("services") or []
    if isinstance(raw, str):
        raw = raw.split(",")
    services = list(dict.fromkeys(clean(s)[:50] for s in raw if clean(s))) if isinstance(raw, list) else []
    if len(services) > MAX_SERVICES:
        raise ValueError(f"Give up to {MAX_SERVICES} services for the 'What do you need?' list.")
    if len(services) == 1:
        raise ValueError("Give at least 2 services for the 'What do you need?' list, or leave it out.")
    budgets = args.get("budgets") or []
    budgets = [clean(b)[:30] for b in budgets if clean(b)] if isinstance(budgets, list) else []
    if len(budgets) > 6:
        raise ValueError("Give up to 6 budget ranges, e.g. 'Under £1,000'.")
    contact_by = args.get("contact_by") or ["Phone", "Email"]
    contact_by = [clean(c).title().replace("Whatsapp", "WhatsApp") for c in contact_by]
    if not 1 <= len(contact_by) <= 3 or any(c not in CONTACT for c in contact_by):
        raise ValueError(f"Give 1 to 3 ways to be contacted from: {', '.join(CONTACT)}.")
    d = {"name": name, "brand": brand, "service": service, "action": action, "key": key, "thanks": thanks,
         "privacy": privacy, "services": services, "budgets": budgets, "contact_by": contact_by,
         "phone_required": args.get("phone_required") is True, "postcode": args.get("postcode") is not False,
         "postcode_label": "Postcode" if clean(args.get("country")).upper() in ("", "GB", "UK") else "Postal code",
         "title": clean(args.get("title"))[:80] or "Get a free quote",
         "intro": clean(args.get("intro"))[:240] or "Tell us a little about the job and we'll get back to you.",
         "hint": clean(args.get("hint"))[:160] or "What needs doing, roughly how big, and when you'd like it done.",
         "button": clean(args.get("button"))[:30] or "Send my request"}
    code = block(d)
    preview = (f"<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               f"content=\"width=device-width, initial-scale=1\">\n<title>{html.escape(name)} | Quote</title>\n"
               "</head>\n<body style=\"margin:0;padding:56px 0;background:#fafafa\">\n" + code + "</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "quote.html").write_text(code, encoding="utf-8")
    (path / "quote-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    how = {"formspree": "Replies go to the email on your Formspree account.",
           "web3forms": "Replies go to the email your Web3Forms key was sent to.",
           "netlify": "Replies show under Forms in Netlify once the site is published there.",
           "other": "Replies go to the form address you gave."}[service]
    tips = [how]
    if not privacy:
        tips.append("Add a privacy page link; UK GDPR expects you to say how you use people's details.")
    if not services:
        tips.append("Add the business's services so people can pick what they need; it makes quoting quicker.")
    return (f"Made a quote request form for {name} in {where}: quote.html to paste into the page and "
            "quote-preview.html to check it. Send a test request after publishing. " + " ".join(tips)).strip()


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_quote_form",
        "description": "Make a paste-in 'Get a free quote' enquiry form for a website in the brand colour: name, "
                       "email, phone, optional postcode, a 'What do you need?' list from the business's services, "
                       "optional budget ranges, best way to reach them, and a message box, with labels, phone "
                       "keyboards, autofill, friendly error hints and a spam trap. Posts to Formspree, Web3Forms, "
                       "Netlify Forms or any https form address; no JavaScript. Two columns on laptops, one on "
                       "phones. Saves quote.html and a preview in Kinetic Web Designs/<name>/web. Answer in plain "
                       "words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#c2410c'."},
                "service": {"type": "string", "enum": list(SERVICES), "description": "Form service."},
                "action": {"type": "string", "description": "Formspree or other form address (https://...)."},
                "key": {"type": "string", "description": "Web3Forms access key."},
                "services": {"type": "array", "items": {"type": "string"}, "description": "2-10 services."},
                "budgets": {"type": "array", "items": {"type": "string"}, "description": "Up to 6 ranges."},
                "contact_by": {"type": "array", "items": {"type": "string", "enum": list(CONTACT)}},
                "phone_required": {"type": "boolean"},
                "postcode": {"type": "boolean", "description": "Ask for a postcode (default true)."},
                "country": {"type": "string", "description": "Two-letter code (default GB)."},
                "thanks": {"type": "string", "description": "Thank-you page (https:// or /thanks)."},
                "privacy": {"type": "string", "description": "Privacy page (https:// or /privacy)."},
                "title": {"type": "string"},
                "intro": {"type": "string"},
                "hint": {"type": "string", "description": "Hint above the message box."},
                "button": {"type": "string", "description": "Button words (default 'Send my request')."},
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
