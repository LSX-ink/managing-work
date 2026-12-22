"""Instant price estimators: a "how much will it cost?" calculator that gives visitors a ballpark price on the spot.

make_price_estimator turns a starting price and 1 to 5 questions into a paste-in HTML block in the brand colour.
A question is either a choice ("What size is the job?" Small +£0 / Medium +£80 / Large +£150) or a count ("How many
rooms?" at £45 each, from 1 to 10). Visitors tap through the answers and the estimate updates straight away, shown
as a range (e.g. £420 to £480) so nobody feels tricked by a single number, with a line saying it's a guide and the
final price comes after a look at the job. The button takes them to the quote page with their answers and estimate
already in the link, so the quote form can show them. Screen readers hear the new estimate when it changes, every
colour pair passes WCAG AA, and with JavaScript off the prices beside each answer still let people work it out.
Saves estimate.html and estimate-preview.html in Kinetic Web Designs/<name>/web.
"""

import html
import json
import re

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on
from design_pricing import SIGNS

NAMES = {"make_price_estimator"}
LINK = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]*)$")


def cost(value, what: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"Give {what} as a number, e.g. 45.")
    try:
        n = float(str(value).replace(",", "").lstrip("£$€R") if isinstance(value, str) else value)
    except (TypeError, ValueError):
        raise ValueError(f"Give {what} as a number, e.g. 45.") from None
    if n < 0 or n > 1_000_000:
        raise ValueError(f"Give {what} between 0 and 1,000,000.")
    return n


def show(amount: float, sign: str) -> str:
    return sign + (f"{amount:,.0f}" if float(amount).is_integer() else f"{amount:,.2f}")


def field(q: dict, i: int, uid: str, sign: str) -> str:
    e = html.escape
    qid = f"{uid}-q{i}"
    if q["type"] == "count":
        each = f'{show(q["each"], sign)} each'
        return (f'  <div class="es-q">\n    <label for="{qid}">{e(q["label"])} <span class="es-each">({each})</span>'
                f'</label>\n    <input id="{qid}" type="number" inputmode="numeric" min="{q["min"]}" max="{q["max"]}" '
                f'step="1" value="{q["default"]}" data-each="{q["each"]}">\n  </div>')
    opts = []
    for j, (label, add) in enumerate(q["options"]):
        extra = "" if add == 0 else f' <span class="es-each">+{show(add, sign)}</span>'
        checked = " checked" if j == 0 else ""
        opts.append(f'      <label class="es-opt"><input type="radio" name="{qid}" value="{j}" data-add="{add}"'
                    f'{checked}><span>{e(label)}{extra}</span></label>')
    return (f'  <fieldset class="es-q">\n    <legend>{e(q["label"])}</legend>\n    <div class="es-opts">\n'
            + "\n".join(opts) + "\n    </div>\n  </fieldset>")


def block(d: dict) -> str:
    e = html.escape
    brand = d["brand"]
    btn = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    btn_on = on(btn)
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    uid = d["uid"]
    fields = "\n".join(field(q, i, uid, d["sign"]) for i, q in enumerate(d["questions"]))
    base = f"Prices start from {show(d['base'], d['sign'])}." if d["base"] else ""
    button = (f'\n  <p class="es-go"><a class="es-btn" href="{e(d["link"])}" data-href="{e(d["link"])}">'
              f'{e(d["button"])}</a></p>' if d["link"] else "")
    config = json.dumps({"base": d["base"], "spread": d["spread"], "sign": d["sign"]}).replace("<", "\\u003c")
    return f"""<!-- Instant price estimate for {e(d["name"])}: paste this block where the calculator should show. -->
<section class="estimate" id="{uid}" aria-labelledby="{uid}-title" data-cfg='{e(config)}'
         style="--es-btn:{btn};--es-btn-on:{btn_on};--es-accent:{accent}">
  <style>
    .estimate {{ max-width: 40rem; margin: 2.5rem auto; padding: 1.75rem 1.25rem; border-radius: 1.25rem;
                background: #fff; border: 1px solid #e4e4e7; box-shadow: 0 10px 30px rgb(0 0 0 / .06);
                box-sizing: border-box; color: #18181b;
                font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }}
    .estimate * {{ box-sizing: border-box; }}
    .estimate h2 {{ margin: 0 0 .35rem; font-size: clamp(1.5rem, 4vw, 2rem); }}
    .estimate .es-intro {{ margin: 0 0 1.25rem; color: #52525b; line-height: 1.55; }}
    .estimate .es-q {{ margin: 0 0 1.25rem; padding: 0; border: 0; min-width: 0; }}
    .estimate legend, .estimate .es-q > label {{ display: block; margin: 0 0 .5rem; padding: 0; font-weight: 700; }}
    .estimate .es-each {{ font-weight: 500; color: #52525b; }}
    .estimate .es-opts {{ display: flex; flex-wrap: wrap; gap: .5rem; }}
    .estimate .es-opt {{ position: relative; flex: 1 1 8rem; }}
    .estimate .es-opt input {{ position: absolute; opacity: 0; inset: 0; margin: 0; cursor: pointer; }}
    .estimate .es-opt > span {{ display: flex; flex-direction: column; justify-content: center; align-items: center;
                             min-height: 3.25rem; height: 100%; padding: .5rem .75rem; border: 2px solid #d4d4d8;
                             border-radius: .9rem; text-align: center; line-height: 1.3; font-weight: 600; }}
    .estimate .es-opt input:checked + span {{ border-color: var(--es-btn); background: var(--es-btn);
                                              color: var(--es-btn-on); }}
    .estimate .es-opt input:checked + span .es-each {{ color: inherit; }}
    .estimate .es-opt input:focus-visible + span {{ outline: 3px solid var(--es-accent); outline-offset: 3px; }}
    .estimate input[type="number"] {{ width: 7rem; min-height: 3rem; padding: 0 .75rem; border: 2px solid #d4d4d8;
                                     border-radius: .75rem; font: inherit; font-size: 1.1rem; }}
    .estimate input[type="number"]:focus-visible {{ outline: 3px solid var(--es-accent); outline-offset: 2px; }}
    .estimate .es-result {{ margin: 1.5rem 0 0; padding: 1.1rem 1.25rem; border-radius: 1rem; background: #f4f4f5;
                           text-align: center; }}
    .estimate .es-label {{ margin: 0; color: #52525b; font-size: .9rem; text-transform: uppercase;
                          letter-spacing: .06em; font-weight: 700; }}
    .estimate .es-price {{ margin: .2rem 0 .3rem; font-size: clamp(1.8rem, 7vw, 2.4rem); font-weight: 800;
                          color: var(--es-accent); font-variant-numeric: tabular-nums; }}
    .estimate .es-note {{ margin: 0; font-size: .9rem; color: #52525b; line-height: 1.5; }}
    .estimate .es-go {{ margin: 1.25rem 0 0; text-align: center; }}
    .estimate .es-btn {{ display: inline-flex; align-items: center; justify-content: center; min-height: 3rem;
                        padding: 0 1.6rem; border-radius: 999px; background: var(--es-btn); color: var(--es-btn-on);
                        font-weight: 700; text-decoration: none; }}
    .estimate .es-btn:focus-visible {{ outline: 3px solid var(--es-accent); outline-offset: 3px; }}
    .estimate:not(.es-on) .es-result {{ display: none; }}
    @media print {{ .estimate .es-go {{ display: none; }} }}
  </style>
  <h2 id="{uid}-title">{e(d["title"])}</h2>
  <p class="es-intro">{e(d["intro"] or base)}</p>
  <form class="es-form" onsubmit="return false">
{fields}
  </form>
  <div class="es-result">
    <p class="es-label">Your estimate</p>
    <p class="es-price" aria-live="polite" aria-atomic="true">--</p>
    <p class="es-note">{e(d["note"])}</p>
  </div>{button}
  <script>
  (() => {{
    const box = document.getElementById("{uid}");
    const cfg = JSON.parse(box.dataset.cfg), out = box.querySelector(".es-price");
    const btn = box.querySelector(".es-btn");
    const fmt = n => cfg.sign + Math.round(n).toLocaleString("en-GB");
    const update = () => {{
      let total = cfg.base; const picked = [];
      for (const q of box.querySelectorAll(".es-q")) {{
        const name = (q.querySelector("legend") || q.querySelector("label")).firstChild.textContent.trim();
        const num = q.querySelector('input[type="number"]');
        if (num) {{
          const n = Math.min(+num.max, Math.max(+num.min, Math.round(+num.value || 0)));
          total += n * +num.dataset.each; picked.push(`${{name}}: ${{n}}`);
        }} else {{
          const r = q.querySelector("input:checked");
          if (r) {{
            total += +r.dataset.add;
            picked.push(`${{name}}: ${{r.nextElementSibling.firstChild.textContent.trim()}}`);
          }}
        }}
      }}
      const low = total * (1 - cfg.spread / 100), high = total * (1 + cfg.spread / 100);
      const text = cfg.spread ? `${{fmt(low)}} to ${{fmt(high)}}` : fmt(total);
      out.textContent = text;
      if (btn) {{
        const url = new URL(btn.dataset.href, location.href);
        url.searchParams.set("estimate", text); url.searchParams.set("details", picked.join("; "));
        btn.href = url.href;
      }}
    }};
    box.classList.add("es-on");
    box.addEventListener("input", update); box.addEventListener("change", update);
    update();
  }})();
  </script>
</section>
"""


def run(settings: Settings, args: dict) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))[:60]
    if not name:
        raise ValueError("Give the business name for the estimate calculator.")
    brand = colour(args.get("colour") or "")
    currency = clean(args.get("currency")).upper() or "GBP"
    if currency not in SIGNS:
        raise ValueError(f"Give the currency as one of: {', '.join(SIGNS)}.")
    sign = SIGNS[currency]
    base = cost(args.get("base", 0) or 0, "the starting price")
    raw = args.get("questions")
    if not isinstance(raw, list) or not 1 <= len(raw) <= 5:
        raise ValueError("Give 1 to 5 questions: choices (with what each adds) or counts (with a price each).")
    questions = []
    for n, q in enumerate(raw, 1):
        if not isinstance(q, dict) or not clean(q.get("label")):
            raise ValueError(f"Give question {n} a label, e.g. 'How many rooms?'.")
        label = clean(q.get("label"))[:80]
        if q.get("each") is not None:
            each = cost(q.get("each"), f"the price each for question {n}")
            lo = int(cost(q.get("min", 1), f"question {n}'s smallest number"))
            hi = int(cost(q.get("max", 10), f"question {n}'s biggest number"))
            if hi <= lo or hi > 500:
                raise ValueError(f"Question {n}'s biggest number must be more than its smallest (and at most 500).")
            default = int(cost(q.get("default", lo), f"question {n}'s starting number"))
            questions.append({"type": "count", "label": label, "each": each, "min": lo, "max": hi,
                              "default": min(hi, max(lo, default))})
            continue
        options = q.get("options")
        if not isinstance(options, list) or not 2 <= len(options) <= 6:
            raise ValueError(f"Give question {n} ('{label}') 2 to 6 options, or a price 'each' to make it a count.")
        opts = []
        for o in options:
            if not isinstance(o, dict) or not clean(o.get("label")):
                raise ValueError(f"Each option in question {n} needs a label and what it adds, e.g. "
                                 "{'label': 'Large', 'add': 150}.")
            opt = clean(o.get("label"))[:40]
            opts.append((opt, cost(o.get("add", 0) or 0, f"what '{opt}' adds")))
        questions.append({"type": "choice", "label": label, "options": opts})
    spread = cost(args.get("range_percent", 10), "the range percent")
    if spread > 50:
        raise ValueError("Keep the range at 50% or less, or the estimate won't mean much.")
    link = clean(args.get("link"))
    if link and not LINK.match(link):
        raise ValueError("Give the quote page link as https://... or a site path like /quote.")
    title = clean(args.get("title"))[:80] or "Get an instant estimate"
    note = (clean(args.get("note"))[:200]
            or "This is a guide. We'll confirm the exact price after a quick look at the job, with no obligation.")
    d = {"name": name, "brand": brand, "sign": sign, "base": base, "questions": questions, "spread": spread,
         "link": link, "button": clean(args.get("button"))[:30] or "Get my exact quote", "title": title,
         "intro": clean(args.get("intro"))[:200], "note": note, "uid": "estimate"}
    code = block(d)
    preview = ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               "content=\"width=device-width, initial-scale=1\">\n"
               f"<title>{html.escape(name)} | {html.escape(title)}</title>\n</head>\n<body style=\"margin:0;"
               f"padding:0 1rem;background:#fafafa\">\n{code}</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "estimate.html").write_text(code, encoding="utf-8")
    (path / "estimate-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    low = base + sum(q["default"] * q["each"] if q["type"] == "count" else q["options"][0][1] for q in questions)
    tips = []
    if not link:
        tips.append("Add the quote page link so people can turn the estimate into a booking.")
    if not spread:
        tips.append("A range (range_percent, e.g. 10) feels more honest than one exact number.")
    return (f"Made an instant estimate calculator for {name} with {len(questions)} question"
            f"{'s' if len(questions) != 1 else ''} (starting answers come to {show(low, sign)}) in {where}: "
            "estimate.html to paste into the page and estimate-preview.html to try it. "
            + " ".join(tips)).strip()


def tool_definitions() -> list[dict]:
    question = {"type": "object", "properties": {
        "label": {"type": "string", "description": "e.g. 'How many rooms?' or 'What size is the job?'"},
        "options": {"type": "array", "description": "For a choice: 2-6 options.",
                    "items": {"type": "object", "properties": {
                        "label": {"type": "string"}, "add": {"type": "number", "description": "Amount it adds."}},
                        "required": ["label"]}},
        "each": {"type": "number", "description": "For a count: price per one (e.g. per room)."},
        "min": {"type": "number"}, "max": {"type": "number"}, "default": {"type": "number"},
    }, "required": ["label"]}
    return [{
        "name": "make_price_estimator",
        "description": "Make a paste-in 'Get an instant estimate' price calculator for a website in the brand "
                       "colour: a starting price plus 1-5 questions, each a choice (options that add an amount) or "
                       "a count (price each). Shows a live estimate range, a 'guide price' note and a button to the "
                       "quote page carrying the answers in the link. Saves estimate.html and a preview in Kinetic "
                       "Web Designs/<name>/web. Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#0369a1'."},
                "currency": {"type": "string", "description": "GBP (default), USD, EUR, ZAR, ..."},
                "base": {"type": "number", "description": "Starting price before any answers."},
                "questions": {"type": "array", "items": question, "description": "1 to 5 questions."},
                "range_percent": {"type": "number", "description": "Show a range ± this % (default 10, 0 = exact)."},
                "link": {"type": "string", "description": "Quote page link (https:// or /quote)."},
                "button": {"type": "string", "description": "Button words (default 'Get my exact quote')."},
                "title": {"type": "string"},
                "intro": {"type": "string"},
                "note": {"type": "string", "description": "Small print under the estimate."},
            },
            "required": ["name", "colour", "questions"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
