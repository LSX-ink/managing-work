"""Gift voucher section for a website: "Give the gift of a fresh cut", with amounts to pick and a button to buy.

make_gift_voucher_section turns 1-6 voucher amounts (each with its own payment link, such as a Stripe Payment Link)
into a paste-in block in the brand colour: a heading and a line, a voucher card drawn in CSS with the business name
and the amount picked, a row of amount buttons, an optional "Other amount" link, a Buy button that follows the
amount picked, three short "how it works" steps and a terms line ("Valid for 12 months"). Amounts are given as plain
numbers in the business's currency, or as words for a treat ("One free haircut"). It adds schema.org Product JSON-LD
with an Offer per priced amount so search engines know vouchers are on sale. The amounts are real radio buttons, so
they work by keyboard and screen reader; with JavaScript off every amount is still a plain link to its payment page.
Every colour pair passes WCAG AA. Saves gift-vouchers.html and gift-vouchers-preview.html in
Kinetic Web Designs/<name>/web. (For printed vouchers with codes, use make_gift_voucher.)
"""

import html
import json
import re

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on
from design_pricing import SIGNS, safe_link

NAMES = {"make_gift_voucher_section"}
MAX_AMOUNTS = 6
STEPS = ["Pick an amount", "Pay securely online", "We email the voucher to you or straight to them"]


def amount_of(value, currency: str) -> tuple[str, float | None]:
    """(what to show, the price as a number or None for a treat like 'One free haircut')."""
    if isinstance(value, bool):
        raise ValueError("Give each amount as a number like 25 or a treat like 'One free haircut'.")
    if isinstance(value, (int, float)):
        number = float(value)
    else:
        text = " ".join(str(value or "").split())
        if not text:
            raise ValueError("Each voucher needs an amount, like 25 or 'One free haircut'.")
        bare = text.lstrip("".join(set("".join(SIGNS.values())))).strip().replace(",", "")
        if not re.fullmatch(r"\d+(\.\d{1,2})?", bare):
            return text[:40], None
        number = float(bare)
    if not 1 <= number <= 10000:
        raise ValueError("Keep each voucher between 1 and 10,000.")
    shown = f"{number:,.0f}" if number.is_integer() else f"{number:,.2f}"
    return SIGNS[currency] + shown, number


def schema(d: dict) -> dict:
    offers = [{"@type": "Offer", "price": f"{p:.2f}", "priceCurrency": d["currency"], "url": a["link"],
               "availability": "https://schema.org/InStock"}
              for a in d["amounts"] if (p := a["price"]) is not None and a["link"].startswith("https://")]
    data = {"@context": "https://schema.org", "@type": "Product", "name": f"{d['name']} gift voucher",
            "brand": {"@type": "Brand", "name": d["name"]}}
    if offers:
        data["offers"] = offers
    return data


def block(d: dict) -> str:
    e = html.escape
    brand = d["brand"]
    card = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    uid = d["uid"]
    picks = []
    for i, a in enumerate(d["amounts"]):
        checked = " checked" if i == d["start"] else ""
        picks.append(f'      <label><input type="radio" name="{uid}-amt" value="{i}" data-show="{e(a["shown"])}" '
                     f'data-link="{e(a["link"])}"{checked}><a href="{e(a["link"])}">{e(a["shown"])}</a></label>')
    first = d["amounts"][d["start"]]
    other = (f'\n    <p class="gv-other"><a href="{e(d["other"])}">Other amount</a></p>' if d["other"] else "")
    line = f'    <p class="gv-line">{e(d["line"])}</p>\n' if d["line"] else ""
    steps = "".join(f"<li>{e(s)}</li>" for s in d["steps"])
    terms = f'\n    <p class="gv-terms">{e(d["terms"])}</p>' if d["terms"] else ""
    ld = json.dumps(schema(d), ensure_ascii=False).replace("<", "\\u003c")
    return f"""<section class="gv" id="{uid}" aria-labelledby="{uid}-h">
<style>
#{uid}{{--gv:{card};--gv-on:{on(card)};--gv-ink:{accent};box-sizing:border-box;max-width:62rem;margin:2rem auto;
padding:1.5rem 1rem;display:grid;gap:1.75rem;align-items:center;color:#18181b;
font:1rem/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}}
#{uid} *{{box-sizing:border-box}}
@media (min-width:760px){{#{uid}{{grid-template-columns:1fr 1.1fr}}}}
#{uid} .gv-card{{position:relative;aspect-ratio:1.6;max-width:26rem;width:100%;margin:auto;padding:1.4rem;
border-radius:18px;background:linear-gradient(135deg,var(--gv),color-mix(in srgb,var(--gv) 70%,#000));
color:var(--gv-on);box-shadow:0 18px 40px color-mix(in srgb,var(--gv) 35%,transparent);display:flex;
flex-direction:column;justify-content:space-between;overflow:hidden;transform:rotate(-2deg)}}
#{uid} .gv-card::after{{content:"";position:absolute;right:-30%;top:-40%;width:80%;height:120%;border-radius:50%;
background:color-mix(in srgb,var(--gv-on) 10%,transparent)}}
#{uid} .gv-card small{{font-size:.8rem;letter-spacing:.12em;text-transform:uppercase;opacity:.9}}
#{uid} .gv-card b{{font-size:1.15rem}}
#{uid} .gv-card output{{font-size:clamp(1.8rem,6vw,2.6rem);font-weight:800;line-height:1.1}}
#{uid} h2{{margin:0 0 .4rem;font-size:clamp(1.5rem,3.2vw,2.1rem);line-height:1.2}}
#{uid} .gv-line{{margin:0 0 1rem;color:#3f3f46}}
#{uid} fieldset{{border:0;margin:0;padding:0}}
#{uid} legend{{margin-bottom:.5rem;font-weight:600}}
#{uid} .gv-amts{{display:flex;flex-wrap:wrap;gap:.5rem}}
#{uid} .gv-amts label{{position:relative}}
#{uid} .gv-amts input{{display:none}}
#{uid}.gv-js .gv-amts input{{display:block;position:absolute;opacity:0;inset:0;margin:0}}
#{uid} .gv-amts a{{display:inline-block;min-width:4.5rem;min-height:44px;padding:.6rem 1rem;border:2px solid #d4d4d8;
border-radius:999px;color:#18181b;text-align:center;font-weight:700;text-decoration:none}}
#{uid}.gv-js .gv-amts a{{pointer-events:none}}
#{uid}.gv-js .gv-amts input:checked+a{{border-color:var(--gv);background:var(--gv);color:var(--gv-on)}}
#{uid} .gv-amts input:focus-visible+a{{outline:3px solid var(--gv-ink);outline-offset:2px}}
#{uid} .gv-buy{{display:none;margin-top:1rem;min-height:48px;padding:.75rem 1.5rem;border-radius:999px;
background:var(--gv);color:var(--gv-on);font-weight:700;text-decoration:none}}
#{uid}.gv-js .gv-buy{{display:inline-block}}
#{uid} .gv-other{{margin:.6rem 0 0}}
#{uid} .gv-other a{{color:var(--gv-ink);font-weight:600}}
#{uid} ol{{display:flex;flex-wrap:wrap;gap:.5rem 1.25rem;margin:1.25rem 0 0;padding:0;list-style:none;
counter-reset:gv;font-size:.95rem;color:#3f3f46}}
#{uid} ol li{{counter-increment:gv}}
#{uid} ol li::before{{content:counter(gv);display:inline-grid;place-items:center;width:1.5rem;height:1.5rem;
margin-right:.4rem;border-radius:50%;background:var(--gv);color:var(--gv-on);font-size:.8rem;font-weight:700}}
#{uid} .gv-terms{{margin:1rem 0 0;font-size:.85rem;color:#52525b}}
@media (prefers-reduced-motion:no-preference){{#{uid} .gv-card{{transition:transform .4s}}
#{uid} .gv-card:hover{{transform:rotate(0) scale(1.02)}}}}
</style>
  <div class="gv-card" aria-hidden="true">
    <small>Gift voucher</small>
    <output>{e(first['shown'])}</output>
    <b>{e(d['name'])}</b>
  </div>
  <div>
    <h2 id="{uid}-h">{e(d['heading'])}</h2>
{line}    <fieldset>
      <legend>Choose an amount</legend>
      <div class="gv-amts">
{chr(10).join(picks)}
      </div>
    </fieldset>
    <a class="gv-buy" href="{e(first['link'])}">{e(d['button'])} <span>{e(first['shown'])}</span></a>{other}
    <ol>{steps}</ol>{terms}
  </div>
<script type="application/ld+json">{ld}</script>
<script>
(function () {{
  var box = document.getElementById("{uid}");
  if (!box) return;
  box.classList.add("gv-js");
  var shown = box.querySelector(".gv-card output"), buy = box.querySelector(".gv-buy");
  box.querySelectorAll('input[type="radio"]').forEach(function (r) {{
    r.addEventListener("change", function () {{
      shown.textContent = r.dataset.show;
      buy.href = r.dataset.link;
      buy.querySelector("span").textContent = r.dataset.show;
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
        raise ValueError("Give the business name for the gift vouchers.")
    brand = colour(args.get("colour") or "")
    currency = clean(args.get("currency")).upper() or "GBP"
    if currency not in SIGNS:
        raise ValueError(f"Give the currency as one of {', '.join(SIGNS)}.")
    raw = args.get("amounts")
    if not isinstance(raw, list) or not raw:
        raise ValueError("Give 1-6 voucher amounts, each with its payment link.")
    if len(raw) > MAX_AMOUNTS:
        raise ValueError(f"Keep it to {MAX_AMOUNTS} amounts or fewer; too many choices slows people down.")
    amounts = []
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError("Give each voucher as an amount and a link.")
        shown, price = amount_of(item.get("amount"), currency)
        link = clean(item.get("link"))
        if not link:
            raise ValueError(f"The {shown} voucher needs a payment link (like a Stripe Payment Link).")
        amounts.append({"shown": shown, "price": price, "link": safe_link(link)})
    if len({a["shown"] for a in amounts}) != len(amounts):
        raise ValueError("Two vouchers have the same amount; give each one once.")
    other = clean(args.get("other_amount_link"))
    other = safe_link(other) if other else ""
    months = args.get("valid_months", 12)
    if isinstance(months, bool) or not isinstance(months, int) or not 0 <= months <= 60:
        raise ValueError("Give valid_months as a whole number from 1 to 60 (or 0 to leave it out).")
    terms = clean(args.get("terms"))[:200]
    if months and not terms:
        terms = f"Valid for {months} months from purchase. Can't be exchanged for cash."
    priced = [i for i, a in enumerate(amounts) if a["price"] is not None]
    start = priced[len(priced) // 2] if priced else 0  # start on a middle amount, a gentle nudge up
    heading = clean(args.get("heading"))[:80] or f"Give the gift of {name}"
    steps = [clean(s)[:60] for s in (args.get("steps") or []) if clean(s)][:3] or STEPS
    uid = "gift-" + (re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:24] or "vouchers")
    d = {"name": name, "brand": brand, "currency": currency, "amounts": amounts, "other": other, "terms": terms,
         "start": start, "heading": heading, "line": clean(args.get("message"))[:200], "steps": steps,
         "button": clean(args.get("button"))[:30] or "Buy voucher", "uid": uid}
    html_block = block(d)
    preview = ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               "content=\"width=device-width, initial-scale=1\">\n"
               f"<title>{html.escape(name)} | Gift vouchers</title>\n</head>\n<body style=\"margin:0;padding:1rem 0;"
               f"background:#fafafa\">\n{html_block}</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "gift-vouchers.html").write_text(html_block, encoding="utf-8")
    (path / "gift-vouchers-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    tips = []
    if not any(a["link"].startswith("https://") for a in amounts):
        tips.append("Use full https:// payment links (like Stripe Payment Links) so Google can show the prices.")
    if not other:
        tips.append("Add an 'Other amount' link so people can choose their own amount.")
    return (f"Made a gift voucher section for {name} with {len(amounts)} amount{'s' if len(amounts) != 1 else ''} "
            f"({', '.join(a['shown'] for a in amounts)}) in {where}: gift-vouchers.html to paste into the page and "
            f"gift-vouchers-preview.html to try it. It starts on {amounts[start]['shown']}. "
            + " ".join(tips)).strip()


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_gift_voucher_section",
        "description": "Make a paste-in 'buy a gift voucher' section for a website in the brand colour: heading, a "
                       "CSS-drawn voucher card showing the amount picked, 1-6 amount buttons each with its own "
                       "payment link (e.g. Stripe Payment Links), optional 'Other amount' link, a Buy button, three "
                       "how-it-works steps and a terms line, plus Product/Offer JSON-LD. Works by keyboard and "
                       "without JavaScript. Saves gift-vouchers.html and a preview in Kinetic Web Designs/<name>/web. "
                       "For printed vouchers with codes use make_gift_voucher. Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder and the card)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#be123c'."},
                "currency": {"type": "string", "description": "e.g. GBP (default), USD, EUR, ZAR."},
                "amounts": {
                    "type": "array",
                    "description": "1-6 vouchers.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "amount": {"type": ["number", "string"],
                                       "description": "e.g. 25, or a treat like 'One free haircut'."},
                            "link": {"type": "string", "description": "Payment link (https://...)."},
                        },
                        "required": ["amount", "link"],
                    },
                },
                "other_amount_link": {"type": "string", "description": "Link for choosing their own amount."},
                "heading": {"type": "string", "description": "Default 'Give the gift of <name>'."},
                "message": {"type": "string", "description": "One line under the heading."},
                "button": {"type": "string", "description": "Buy button words (default 'Buy voucher')."},
                "steps": {"type": "array", "items": {"type": "string"}, "description": "Up to 3 short steps."},
                "valid_months": {"type": "integer", "description": "Months valid (default 12; 0 leaves it out)."},
                "terms": {"type": "string", "description": "Own terms line (replaces the valid-for line)."},
            },
            "required": ["name", "colour", "amounts"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
