"""Jobs sections: a "We're hiring" block for a business website, in the brand colour.

make_jobs_section turns 1 to 6 job openings (title, short summary, how to apply, and optionally the hours, where, pay
and closing date) into a paste-in HTML block: a card per job with small labels (Full time, Moseley or Remote, £12.50
an hour), a two-line summary and an Apply button that opens an application page or an email with the job title
already in the subject line. Up to 4 shared perks ("Paid training", "Free parking") sit above the cards. Every job is
also described for search engines (schema.org JobPosting), which is what lets Google show it in its free job search.
Jobs whose closing date has passed are left out. Cards sit side by side on a laptop and stack on a phone, every colour
pair passes WCAG AA, and there's no JavaScript. Saves jobs.html and jobs-preview.html in
Kinetic Web Designs/<name>/web.
"""

import datetime
import html
import json
import re
from urllib.parse import quote

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on

NAMES = {"make_jobs_section"}
MAX_JOBS = 6
MAX_PERKS = 4
LINK = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]*)$")
EMAIL = re.compile(r"^[^@\s\"'<>]+@[^@\s\"'<>]+\.[A-Za-z]{2,}$")
HOURS = {"full time": ("Full time", "FULL_TIME"), "part time": ("Part time", "PART_TIME"),
         "contract": ("Contract", "CONTRACTOR"), "temporary": ("Temporary", "TEMPORARY"),
         "apprenticeship": ("Apprenticeship", "INTERN"), "weekend": ("Weekends", "PART_TIME")}
PER = {"hour": "HOUR", "day": "DAY", "week": "WEEK", "month": "MONTH", "year": "YEAR"}
SIGNS = {"GBP": "£", "USD": "$", "EUR": "€", "ZAR": "R", "AUD": "A$", "CAD": "C$", "NZD": "NZ$"}
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def money(n: float, sign: str) -> str:
    return f"{sign}{n:,.2f}".replace(".00", "") if n < 1000 else f"{sign}{n:,.0f}"


def pay_text(job: dict) -> str:
    if not job["pay_from"]:
        return ""
    sign = SIGNS[job["currency"]]
    amount = money(job["pay_from"], sign)
    if job["pay_to"]:
        amount += f" to {money(job['pay_to'], sign)}"
    return f"{amount} a{'n' if job['per'] == 'hour' else ''} {job['per']}"


def apply_href(job: dict, name: str) -> str:
    if "@" in job["apply"]:
        subject = quote(f"Application: {job['title']} at {name}")
        return f"mailto:{job['apply']}?subject={subject}"
    return job["apply"]


def card(job: dict, name: str) -> str:
    e = html.escape
    tags = [job["hours"][0] if job["hours"] else "", "Remote" if job["remote"] else job["place"], pay_text(job)]
    tag_html = "".join(f'<li>{e(t)}</li>' for t in tags if t)
    tag_list = f'\n      <ul class="jb-tags">{tag_html}</ul>' if tag_html else ""
    closes = ""
    if job["closes"]:
        c = job["closes"]
        closes = (f'\n      <p class="jb-close">Closes <time datetime="{c.isoformat()}">'
                  f"{c.day} {MONTHS[c.month - 1]}</time></p>")
    apply = f'<a href="{e(apply_href(job, name))}">Apply<span class="jb-sr"> for {e(job["title"])}</span></a>'
    return f"""  <article class="jb-card">
      <h3>{e(job["title"])}</h3>{tag_list}
      <p class="jb-sum">{e(job["summary"])}</p>{closes}
      <p class="jb-act">{apply}</p>
  </article>"""


def schema(d: dict, today: datetime.date) -> str:
    items = []
    for job in d["jobs"]:
        item = {"@context": "https://schema.org", "@type": "JobPosting", "title": job["title"],
                "description": f"<p>{html.escape(job['summary'])}</p>", "datePosted": today.isoformat(),
                "hiringOrganization": {"@type": "Organization", "name": d["name"]},
                "directApply": True}
        if d["site"]:
            item["hiringOrganization"]["sameAs"] = d["site"]
        if job["hours"]:
            item["employmentType"] = job["hours"][1]
        if job["closes"]:
            item["validThrough"] = job["closes"].isoformat() + "T23:59"
        if job["remote"]:
            item["jobLocationType"] = "TELECOMMUTE"
            item["applicantLocationRequirements"] = {"@type": "Country", "name": d["country"]}
        else:
            item["jobLocation"] = {"@type": "Place", "address": {
                "@type": "PostalAddress", "addressLocality": job["place"], "addressCountry": d["country"]}}
        if job["pay_from"]:
            value = {"@type": "QuantitativeValue", "unitText": PER[job["per"]]}
            if job["pay_to"]:
                value.update(minValue=job["pay_from"], maxValue=job["pay_to"])
            else:
                value["value"] = job["pay_from"]
            item["baseSalary"] = {"@type": "MonetaryAmount", "currency": job["currency"], "value": value}
        items.append(item)
    return json.dumps(items, ensure_ascii=False).replace("<", "\\u003c")


def block(d: dict, today: datetime.date) -> str:
    e = html.escape
    brand = d["brand"]
    btn = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    btn_on = on(btn)
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    cards = "\n".join(card(j, d["name"]) for j in d["jobs"])
    intro = f'\n  <p class="jb-intro">{e(d["intro"])}</p>' if d["intro"] else ""
    perks = ""
    if d["perks"]:
        items = "".join(f"<li>{e(p)}</li>" for p in d["perks"])
        perks = f'\n  <ul class="jb-perks" aria-label="Why work with us">{items}</ul>'
    return f"""<!-- Jobs for {e(d["name"])}: paste this block on the careers or "work with us" page. -->
<section class="jobs" aria-labelledby="jb-title"
         style="--jb-btn:{btn};--jb-btn-on:{btn_on};--jb-accent:{accent}">
  <style>
    .jobs {{ font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: #18181b;
            max-width: 72rem; margin: 0 auto; padding: 0 1rem; }}
    .jobs h2 {{ text-align: center; font-size: clamp(1.75rem, 4.5vw, 2.5rem); margin: 0 0 .5rem; text-wrap: balance; }}
    .jb-intro {{ text-align: center; color: #52525b; margin: 0 auto; max-width: 40rem; line-height: 1.6; }}
    .jb-perks {{ list-style: none; margin: 1.5rem auto 0; padding: 0; display: flex; flex-wrap: wrap; gap: .6rem;
                justify-content: center; }}
    .jb-perks li {{ padding: .45rem .9rem; border-radius: 999px; background: #fff; border: 1px solid #e4e4e7;
                   font-weight: 600; font-size: .9rem; }}
    .jb-perks li::before {{ content: "✓ "; color: var(--jb-accent); font-weight: 800; }}
    .jb-grid {{ margin-top: 2rem; display: grid; gap: 1.25rem;
               grid-template-columns: repeat(auto-fit, minmax(min(100%, 19rem), 1fr)); }}
    .jb-card {{ position: relative; display: flex; flex-direction: column; background: #fff; border: 1px solid #e4e4e7;
               border-top: 4px solid var(--jb-btn); border-radius: 1.25rem; padding: 1.5rem;
               box-shadow: 0 10px 30px rgb(0 0 0 / .06); }}
    .jb-card h3 {{ margin: 0; font-size: 1.25rem; line-height: 1.3; }}
    .jb-tags {{ list-style: none; margin: .75rem 0 0; padding: 0; display: flex; flex-wrap: wrap; gap: .4rem; }}
    .jb-tags li {{ font-size: .8rem; font-weight: 700; padding: .25rem .6rem; border-radius: .5rem;
                  background: #f4f4f5; color: #3f3f46; }}
    .jb-sum {{ margin: .9rem 0 0; color: #3f3f46; line-height: 1.6; flex: 1; }}
    .jb-close {{ margin: .75rem 0 0; font-size: .875rem; color: #52525b; }}
    .jb-act {{ margin: 1.1rem 0 0; }}
    .jb-act a {{ display: inline-flex; align-items: center; min-height: 2.75rem; padding: 0 1.4rem;
                border-radius: 999px; font-weight: 700; text-decoration: none; background: var(--jb-btn);
                color: var(--jb-btn-on); }}
    .jb-act a:focus-visible {{ outline: 3px solid var(--jb-accent); outline-offset: 3px; }}
    .jb-sr {{ position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%);
             white-space: nowrap; }}
  </style>
  <script type="application/ld+json">{schema(d, today)}</script>
  <h2 id="jb-title">{e(d["title"])}</h2>{intro}{perks}
  <div class="jb-grid">
{cards}
  </div>
</section>
"""


def run(settings: Settings, args: dict, today: datetime.date | None = None) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))[:60]
    if not name:
        raise ValueError("Give the business name for the jobs section.")
    brand = colour(args.get("colour") or "")
    country = clean(args.get("country")).upper() or "GB"
    if not re.fullmatch(r"[A-Z]{2}", country):
        raise ValueError("Give the country as a two-letter code, e.g. GB, ZA or US.")
    site = clean(args.get("site"))
    if site and not site.startswith("https://"):
        raise ValueError("Give the website as https://...")
    raw = args.get("jobs") or []
    if isinstance(raw, dict):
        raw = [raw]
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_JOBS:
        raise ValueError(f"Give 1 to {MAX_JOBS} jobs.")
    today = today or datetime.date.today()
    jobs, closed = [], 0
    for i, item in enumerate(raw, 1):
        if not isinstance(item, dict):
            raise ValueError(f"Give job {i} as a title, a summary and how to apply.")
        title = clean(item.get("title"))[:70]
        if not title:
            raise ValueError(f"Give job {i} a title, e.g. 'Kitchen fitter'.")
        summary = clean(item.get("summary"))
        if not 20 <= len(summary) <= 300:
            raise ValueError(f"Give job {i} a summary of 20 to 300 letters: what the job is and who'd suit it.")
        apply = clean(item.get("apply"))
        if not (LINK.match(apply) or EMAIL.match(apply)):
            raise ValueError(f"Give job {i}'s 'apply' as an email address, https://... or a site path like /apply.")
        hours_key = clean(item.get("hours")).lower().replace("-", " ")
        if hours_key and hours_key not in HOURS:
            raise ValueError(f"Give job {i}'s hours as one of: {', '.join(HOURS)}.")
        remote = item.get("remote") is True
        place = clean(item.get("place"))[:40]
        if not remote and not place:
            raise ValueError(f"Say where job {i} is (a town, e.g. 'Moseley, Birmingham'), or set remote.")
        pay_from, pay_to = item.get("pay_from") or 0, item.get("pay_to") or 0
        for v in (pay_from, pay_to):
            if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
                raise ValueError(f"Give job {i}'s pay as plain numbers, e.g. pay_from 12.5 and per 'hour'.")
        if pay_to and (not pay_from or pay_to <= pay_from):
            raise ValueError(f"Job {i}'s top pay should be more than its starting pay.")
        per = clean(item.get("per")).lower() or ("hour" if pay_from and pay_from < 200 else "year")
        if per not in PER:
            raise ValueError(f"Give job {i}'s pay period as one of: {', '.join(PER)}.")
        currency = clean(item.get("currency")).upper() or "GBP"
        if currency not in SIGNS:
            raise ValueError(f"Give job {i}'s currency as one of: {', '.join(SIGNS)}.")
        closes = None
        if clean(item.get("closes")):
            try:
                closes = datetime.date.fromisoformat(clean(item.get("closes"))[:10])
            except ValueError:
                raise ValueError(f"Give job {i}'s closing date as year-month-day, e.g. 2027-01-15.") from None
            if closes < today:
                closed += 1
                continue
        jobs.append({"title": title, "summary": summary, "apply": apply, "hours": HOURS.get(hours_key),
                     "remote": remote, "place": place, "pay_from": pay_from, "pay_to": pay_to, "per": per,
                     "currency": currency, "closes": closes})
    if not jobs:
        raise ValueError("All of those jobs have already closed; give at least one that's still open.")
    perks = args.get("perks") or []
    if isinstance(perks, str):
        perks = [perks]
    perks = [clean(p) for p in perks if clean(p)] if isinstance(perks, list) else []
    if len(perks) > MAX_PERKS or any(len(p) > 40 for p in perks):
        raise ValueError(f"Give up to {MAX_PERKS} short perks (under 40 letters each), e.g. 'Paid training'.")
    d = {"name": name, "brand": brand, "jobs": jobs, "perks": perks, "country": country, "site": site,
         "title": clean(args.get("title"))[:80] or "We're hiring", "intro": clean(args.get("intro"))[:240]}
    code = block(d, today)
    preview = (f"<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               f"content=\"width=device-width, initial-scale=1\">\n<title>{html.escape(name)} | Jobs</title>\n"
               "</head>\n<body style=\"margin:0;padding:56px 0;background:#fafafa\">\n" + code + "</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "jobs.html").write_text(code, encoding="utf-8")
    (path / "jobs-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    tips = []
    if closed:
        tips.append(f"Left out {closed} job{'s' if closed > 1 else ''} whose closing date has passed.")
    if not all(j["pay_from"] for j in jobs):
        tips.append("Add the pay to every job; adverts that show pay get far more applicants, and Google's job "
                    "search favours them.")
    tips.append("Take a job off as soon as it's filled, so people don't apply for it.")
    word = "job" if len(jobs) == 1 else "jobs"
    return (f"Made a jobs section for {name} with {len(jobs)} {word} in {where}: jobs.html to paste into the page and "
            "jobs-preview.html to check it. Each job is described for Google's free job search. "
            + " ".join(tips)).strip()


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_jobs_section",
        "description": "Make a paste-in 'We're hiring' section for a website in the brand colour from 1-6 jobs: a "
                       "card per job with hours, place or remote, pay, a short summary, closing date and an Apply "
                       "button (application page, or an email with the job title in the subject), plus up to 4 "
                       "shared perks. Adds schema.org JobPosting data so jobs can show in Google's free job search; "
                       "closed jobs are left out. Side by side on laptops, stacked on phones, no JavaScript. Saves "
                       "jobs.html and a preview in Kinetic Web Designs/<name>/web. Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#c2410c'."},
                "country": {"type": "string", "description": "Two-letter country code (default GB)."},
                "site": {"type": "string", "description": "Business website, https://..."},
                "title": {"type": "string", "description": "Heading (default 'We're hiring')."},
                "intro": {"type": "string"},
                "perks": {"type": "array", "items": {"type": "string"}, "description": "Up to 4 short perks."},
                "jobs": {"type": "array", "description": "1-6 jobs.", "items": {
                    "type": "object", "properties": {
                        "title": {"type": "string"},
                        "summary": {"type": "string", "description": "20-300 letters."},
                        "apply": {"type": "string", "description": "Email address, https://... or /apply."},
                        "hours": {"type": "string", "enum": list(HOURS)},
                        "place": {"type": "string", "description": "Town, e.g. 'Moseley, Birmingham'."},
                        "remote": {"type": "boolean"},
                        "pay_from": {"type": "number"},
                        "pay_to": {"type": "number"},
                        "per": {"type": "string", "enum": list(PER)},
                        "currency": {"type": "string", "enum": list(SIGNS)},
                        "closes": {"type": "string", "description": "Closing date, YYYY-MM-DD."}},
                    "required": ["title", "summary", "apply"]}},
            },
            "required": ["name", "colour", "jobs"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
