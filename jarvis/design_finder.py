"""Service finder: a short "Which service is right for me?" quiz that ends on the best match and a booking button.

make_service_finder turns 2-6 services and 1-4 multiple-choice questions into a paste-in block in the brand colour.
Visitors answer one question at a time (big tap-friendly choices, Back and Next, "Question 2 of 3"), then see the
service that fits them best with its short blurb and a button to book or find out more, plus "Start again". Each
answer names the service(s) it points to; the service with the most points wins, and a tie goes to the one listed
first. Without JavaScript the quiz stays hidden and every service is listed with its button, so nobody is stuck.
The result is announced to screen readers and keyboard focus moves to it. Every colour pair passes WCAG AA. Saves
service-finder.html and service-finder-preview.html in Kinetic Web Designs/<name>/web.
"""

import html
import json
import re

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on
from design_pricing import safe_link

NAMES = {"make_service_finder"}
MIN_SERVICES, MAX_SERVICES = 2, 6
MAX_QUESTIONS, MIN_ANSWERS, MAX_ANSWERS = 4, 2, 4


def clean(v, n: int = 200) -> str:
    return " ".join(str(v or "").split())[:n]


def parse(args: dict) -> tuple[list[dict], list[dict]]:
    services = args.get("services")
    if not isinstance(services, list) or not MIN_SERVICES <= len(services) <= MAX_SERVICES:
        raise ValueError(f"Give {MIN_SERVICES}-{MAX_SERVICES} services for the finder to choose between.")
    out_s, seen = [], {}
    for i, s in enumerate(services, 1):
        if not isinstance(s, dict) or not clean(s.get("name"), 60):
            raise ValueError(f"Service {i} needs a name.")
        name = clean(s.get("name"), 60)
        if name.lower() in seen:
            raise ValueError(f"'{name}' is listed twice; give each service once.")
        link = safe_link(str(s.get("link") or "#contact"))
        seen[name.lower()] = len(out_s)
        out_s.append({"name": name, "blurb": clean(s.get("blurb"), 220), "link": link,
                      "button": clean(s.get("button"), 30) or "Book this"})
    questions = args.get("questions")
    if not isinstance(questions, list) or not 1 <= len(questions) <= MAX_QUESTIONS:
        raise ValueError(f"Give 1-{MAX_QUESTIONS} questions.")
    out_q = []
    for qi, q in enumerate(questions, 1):
        if not isinstance(q, dict) or not clean(q.get("question"), 120):
            raise ValueError(f"Question {qi} needs its wording, like 'What's it for?'.")
        answers = q.get("answers")
        if not isinstance(answers, list) or not MIN_ANSWERS <= len(answers) <= MAX_ANSWERS:
            raise ValueError(f"Question {qi} needs {MIN_ANSWERS}-{MAX_ANSWERS} answers.")
        out_a = []
        for ai, a in enumerate(answers, 1):
            if not isinstance(a, dict) or not clean(a.get("text"), 80):
                raise ValueError(f"Answer {ai} of question {qi} needs its words.")
            picks = a.get("points_to")
            picks = [picks] if isinstance(picks, str) else picks
            if not isinstance(picks, list) or not picks:
                raise ValueError(f"Answer '{clean(a.get('text'), 40)}' needs points_to: the service(s) it suits.")
            idx = []
            for p in picks:
                key = clean(p, 60).lower()
                if key not in seen:
                    raise ValueError(f"Answer '{clean(a.get('text'), 40)}' points to '{clean(p, 40)}', which isn't "
                                     f"one of the services ({', '.join(s['name'] for s in out_s)}).")
                if seen[key] not in idx:
                    idx.append(seen[key])
            out_a.append({"text": clean(a.get("text"), 80), "to": idx})
        out_q.append({"question": clean(q.get("question"), 120), "answers": out_a})
    reached = {i for q in out_q for a in q["answers"] for i in a["to"]}
    missing = [s["name"] for i, s in enumerate(out_s) if i not in reached]
    if missing:
        raise ValueError(f"No answer points to {', '.join(missing)}, so it could never be the result.")
    return out_s, out_q


def block(d: dict) -> str:
    e = html.escape
    brand, uid = d["brand"], d["uid"]
    btn = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    steps = []
    n = len(d["questions"])
    for qi, q in enumerate(d["questions"]):
        choices = "".join(
            f'<label class="sf-choice"><input type="radio" name="{uid}-q{qi}" value="{ai}" required> '
            f"<span>{e(a['text'])}</span></label>" for ai, a in enumerate(q["answers"]))
        steps.append(f'<fieldset class="sf-step" data-step="{qi}"{"" if qi == 0 else " hidden"}>'
                     f'<legend><span class="sf-count">Question {qi + 1} of {n}</span>'
                     f'<span class="sf-q">{e(q["question"])}</span></legend>'
                     f'<div class="sf-choices">{choices}</div></fieldset>')
    cards = "".join(
        f'<li class="sf-card" data-service="{i}"><h3>{e(s["name"])}</h3>'
        + (f"<p>{e(s['blurb'])}</p>" if s["blurb"] else "")
        + f'<a class="sf-btn" href="{e(s["link"])}">{e(s["button"])}</a></li>' for i, s in enumerate(d["services"]))
    data = json.dumps([[a["to"] for a in q["answers"]] for q in d["questions"]]).replace("<", "\\u003c")
    return f"""<section class="sf" id="{uid}" aria-labelledby="{uid}-h">
<style>
#{uid}{{--sf-brand:{btn};--sf-on:{on(btn)};--sf-accent:{accent};box-sizing:border-box;max-width:40rem;
margin:0 auto;padding:2rem 1.25rem;color:#18181b;font:1rem/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}}
#{uid} *{{box-sizing:border-box}}
#{uid} h2{{margin:0 0 .4rem;font-size:clamp(1.5rem,4vw,2rem);line-height:1.2;text-align:center}}
#{uid} .sf-intro{{margin:0 0 1.5rem;text-align:center;color:#52525b}}
#{uid} form{{border:1px solid #e4e4e7;border-radius:1rem;padding:1.25rem;background:#fff;
box-shadow:0 10px 30px -18px rgba(0,0,0,.25)}}
#{uid} [hidden]{{display:none!important}}
#{uid} fieldset{{border:0;margin:0;padding:0;min-width:0}}
#{uid} legend{{display:block;width:100%;padding:0;margin-bottom:1rem}}
#{uid} .sf-count{{display:block;font-size:.85rem;font-weight:600;color:var(--sf-accent)}}
#{uid} .sf-q{{display:block;font-size:1.25rem;font-weight:700;line-height:1.3}}
#{uid} .sf-bar{{height:6px;border-radius:99px;background:#f4f4f5;margin-bottom:1.25rem;overflow:hidden}}
#{uid} .sf-bar span{{display:block;height:100%;width:0;background:var(--sf-brand);transition:width .3s}}
#{uid} .sf-choices{{display:grid;gap:.6rem}}
#{uid} .sf-choice{{position:relative;display:flex;align-items:center;gap:.75rem;min-height:52px;padding:.75rem 1rem;
border:2px solid #e4e4e7;border-radius:.75rem;cursor:pointer;font-weight:600}}
#{uid} .sf-choice input{{width:1.2rem;height:1.2rem;margin:0;accent-color:var(--sf-brand);flex-shrink:0}}
#{uid} .sf-choice:has(input:checked){{border-color:var(--sf-brand);
background:color-mix(in srgb,var(--sf-brand) 7%,#fff)}}
#{uid} .sf-choice:has(input:focus-visible){{outline:3px solid var(--sf-accent);outline-offset:2px}}
#{uid} .sf-nav{{display:flex;justify-content:space-between;gap:.75rem;margin-top:1.25rem}}
#{uid} button,#{uid} .sf-btn{{display:inline-flex;align-items:center;justify-content:center;min-height:44px;
padding:.6rem 1.4rem;border-radius:999px;font:inherit;font-weight:700;text-decoration:none;cursor:pointer}}
#{uid} .sf-next,#{uid} .sf-btn{{border:0;background:var(--sf-brand);color:var(--sf-on)}}
#{uid} .sf-back,#{uid} .sf-again{{border:2px solid #d4d4d8;background:#fff;color:#18181b}}
#{uid} .sf-back:disabled{{visibility:hidden}}
#{uid} button:focus-visible,#{uid} .sf-btn:focus-visible{{outline:3px solid var(--sf-accent);outline-offset:2px}}
#{uid} .sf-msg{{min-height:1.4em;margin:.75rem 0 0;color:#b91c1c;font-size:.9rem;font-weight:600}}
#{uid} .sf-cards{{display:grid;gap:1rem;margin:0;padding:0;list-style:none}}
#{uid} .sf-card{{border:1px solid #e4e4e7;border-radius:1rem;padding:1.25rem;background:#fff}}
#{uid} .sf-card h3{{margin:0 0 .35rem;font-size:1.2rem}}
#{uid} .sf-card p{{margin:0 0 1rem;color:#3f3f46}}
#{uid} .sf-result{{text-align:center}}
#{uid} .sf-result .sf-card{{border:2px solid var(--sf-brand);box-shadow:0 14px 34px -20px rgba(0,0,0,.35)}}
#{uid} .sf-label{{margin:0 0 .75rem;font-weight:600;color:var(--sf-accent)}}
#{uid} .sf-result h3{{font-size:1.5rem}}
#{uid} .sf-again{{margin-top:1rem}}
@media (prefers-reduced-motion:reduce){{#{uid} .sf-bar span{{transition:none}}}}
</style>
  <h2 id="{uid}-h">{e(d["heading"])}</h2>
  <p class="sf-intro">{e(d["intro"])}</p>
  <form class="sf-quiz" hidden novalidate>
    <div class="sf-bar" aria-hidden="true"><span></span></div>
    {''.join(steps)}
    <p class="sf-msg" role="alert"></p>
    <div class="sf-nav"><button type="button" class="sf-back" disabled>Back</button>\
<button type="submit" class="sf-next">Next</button></div>
  </form>
  <div class="sf-result" aria-live="polite" hidden>
    <p class="sf-label" tabindex="-1">Our pick for you</p>
    <div class="sf-picked"></div>
    <button type="button" class="sf-again">Start again</button>
  </div>
  <ul class="sf-cards sf-all">{cards}</ul>
<script>
(function () {{
  var box = document.getElementById("{uid}");
  if (!box) return;
  var points = {data};
  var form = box.querySelector(".sf-quiz"), steps = box.querySelectorAll(".sf-step");
  var back = box.querySelector(".sf-back"), next = box.querySelector(".sf-next"), msg = box.querySelector(".sf-msg");
  var bar = box.querySelector(".sf-bar span"), result = box.querySelector(".sf-result");
  var all = box.querySelector(".sf-all"), at = 0;
  function show(i) {{
    at = i;
    steps.forEach(function (s, k) {{ s.hidden = k !== i; }});
    back.disabled = i === 0;
    next.textContent = i === steps.length - 1 ? "See my match" : "Next";
    bar.style.width = (i / steps.length * 100) + "%";
    msg.textContent = "";
  }}
  function picked(i) {{ return box.querySelector('input[name="{uid}-q' + i + '"]:checked'); }}
  form.hidden = false;
  all.hidden = true;
  show(0);
  back.addEventListener("click", function () {{ if (at > 0) show(at - 1); }});
  form.addEventListener("submit", function (ev) {{
    ev.preventDefault();
    if (!picked(at)) {{ msg.textContent = "Please pick an answer."; return; }}
    if (at < steps.length - 1) {{ show(at + 1); steps[at].querySelector("input").focus(); return; }}
    var score = [];
    all.querySelectorAll(".sf-card").forEach(function () {{ score.push(0); }});
    points.forEach(function (q, i) {{ q[+picked(i).value].forEach(function (s) {{ score[s] += 1; }}); }});
    var best = 0;
    score.forEach(function (v, k) {{ if (v > score[best]) best = k; }});
    var card = all.querySelector('[data-service="' + best + '"]').cloneNode(true);
    var holder = box.querySelector(".sf-picked");
    holder.innerHTML = "";
    var list = document.createElement("ul");
    list.className = "sf-cards";
    list.appendChild(card);
    holder.appendChild(list);
    bar.style.width = "100%";
    form.hidden = true;
    result.hidden = false;
    result.querySelector(".sf-label").focus();
  }});
  box.querySelector(".sf-again").addEventListener("click", function () {{
    form.reset();
    result.hidden = true;
    form.hidden = false;
    show(0);
    steps[0].querySelector("input").focus();
  }});
}})();
</script>
</section>
"""


def run(settings: Settings, args: dict) -> str:
    name = clean(args.get("name"), 60)
    if not name:
        raise ValueError("Give the business name for the service finder.")
    brand = colour(args.get("colour") or "")
    services, questions = parse(args)
    uid = "finder-" + (re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:24] or "quiz")
    d = {"brand": brand, "uid": uid, "services": services, "questions": questions,
         "heading": clean(args.get("heading"), 80) or "Not sure which to choose?",
         "intro": clean(args.get("intro"), 200) or (f"Answer {len(questions)} quick question"
                                                    f"{'s' if len(questions) > 1 else ''} and we'll point you to "
                                                    f"the right one.")}
    html_block = block(d)
    preview = ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               "content=\"width=device-width, initial-scale=1\">\n"
               f"<title>{html.escape(name)} | Service finder</title>\n</head>\n<body style=\"margin:0;"
               f"background:#fafafa\">\n{html_block}</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "service-finder.html").write_text(html_block, encoding="utf-8")
    (path / "service-finder-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    hash_links = [s["name"] for s in services if s["link"].startswith("#")]
    tip = (f" {', '.join(hash_links[:3])} link{'s' if len(hash_links) > 1 else ''} to a spot on the page; give a "
           f"booking link to send people straight there." if hash_links else "")
    return (f"Made a service finder for {name} in {where}: {len(questions)} question"
            f"{'s' if len(questions) > 1 else ''} choosing between {len(services)} services. Paste "
            f"service-finder.html into the page and open service-finder-preview.html to try it. Without JavaScript "
            f"it simply lists every service.{tip}")


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_service_finder",
        "description": "Make a paste-in 'Which service is right for me?' quiz for a website in the brand colour: "
                       "1-4 multiple-choice questions, one at a time, ending on the best of 2-6 services with its "
                       "blurb and a booking button. Each answer names the service(s) it points to; most points wins. "
                       "Lists every service when JavaScript is off; accessible and WCAG AA. Saves "
                       "service-finder.html and a preview in Kinetic Web Designs/<name>/web. Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#0f766e'."},
                "services": {"type": "array", "description": "2-6 services.", "items": {
                    "type": "object", "properties": {
                        "name": {"type": "string"}, "blurb": {"type": "string"},
                        "link": {"type": "string", "description": "Booking or info link (default #contact)."},
                        "button": {"type": "string", "description": "Button words (default 'Book this')."}},
                    "required": ["name"]}},
                "questions": {"type": "array", "description": "1-4 questions.", "items": {
                    "type": "object", "properties": {
                        "question": {"type": "string"},
                        "answers": {"type": "array", "description": "2-4 answers.", "items": {
                            "type": "object", "properties": {
                                "text": {"type": "string"},
                                "points_to": {"type": "array", "items": {"type": "string"},
                                              "description": "Service name(s) this answer suits."}},
                            "required": ["text", "points_to"]}}},
                    "required": ["question", "answers"]}},
                "heading": {"type": "string", "description": "Default 'Not sure which to choose?'."},
                "intro": {"type": "string", "description": "Line under the heading."},
            },
            "required": ["name", "colour", "services", "questions"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
