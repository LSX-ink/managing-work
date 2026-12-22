"""Holiday opening hours: a "Christmas & New Year hours" notice that shows up before the holidays and goes away after.

make_holiday_hours takes up to 14 special days ("2026-12-24": "9am-1pm", "2026-12-25": "closed") and makes a
paste-in notice in the brand colour: a heading, an optional line ("Back to normal hours on Fri 2 Jan"), and a list
of the days in plain words (Wed 24 Dec: 9am – 1pm). In the visitor's browser, worked out in the business's own time
zone, it only appears from a set number of days before the first special day (14 by default), days that have gone
are dropped, today's row is picked out, and the whole notice hides once the last day is over, so nobody has to
remember to take it down. It also carries the schema.org specialOpeningHoursSpecification JSON-LD that Google uses
to show holiday hours in search and Maps. Every colour pair passes WCAG AA; with JavaScript off the list still
shows. Saves holiday-hours.html and holiday-hours-preview.html in Kinetic Web Designs/<name>/web.
"""

import datetime as dt
import html
import json
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_hours import hhmm, spans_of, words
from design_palette import on

NAMES = {"make_holiday_hours"}
DATE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
URL = re.compile(r"^https://[^\s\"'<>]+$")
MAX_DAYS = 14


def day_words(day: dt.date) -> str:
    return f"{day:%a} {day.day} {day:%b}"


def parse_days(days) -> list[tuple[dt.date, list[tuple[int, int]], str]]:
    if isinstance(days, dict):
        days = [{"date": k, "hours": v} for k, v in days.items()]
    if not isinstance(days, list) or not days:
        raise ValueError("Give the special days, e.g. 2026-12-24: 9am-1pm, 2026-12-25: closed.")
    if len(days) > MAX_DAYS:
        raise ValueError(f"Keep it to {MAX_DAYS} special days or fewer; normal hours cover the rest.")
    out = []
    for item in days:
        if not isinstance(item, dict):
            raise ValueError("Give each special day as a date and its hours.")
        text = " ".join(str(item.get("date") or "").split())
        m = DATE.match(text)
        try:
            day = dt.date(*map(int, m.groups())) if m else None
        except ValueError:
            day = None
        if day is None:
            raise ValueError(f"I couldn't read the date '{text}'; write it as YYYY-MM-DD, e.g. 2026-12-24.")
        note = " ".join(str(item.get("note") or "").split())[:40]
        out.append((day, spans_of(str(item.get("hours") or "closed")), note))
    out.sort(key=lambda d: d[0])
    for a, b in zip(out, out[1:]):
        if a[0] == b[0]:
            raise ValueError(f"{day_words(a[0])} is given twice.")
    if (out[-1][0] - out[0][0]).days > 62:
        raise ValueError("Keep the special days within about two months of each other; make a second notice for "
                         "later holidays.")
    return out


def schema(name: str, days, url: str) -> dict:
    specs = []
    for day, spans, _ in days:
        when = day.isoformat()
        for a, b in spans or [(0, 0)]:  # Google reads opens = closes = 00:00 as closed all day
            specs.append({"@type": "OpeningHoursSpecification", "validFrom": when, "validThrough": when,
                          "opens": hhmm(a), "closes": hhmm(b)})
    data = {"@context": "https://schema.org", "@type": "LocalBusiness", "name": name,
            "specialOpeningHoursSpecification": specs}
    if url:
        data["url"] = url
    return data


def block(d: dict) -> str:
    e = html.escape
    brand = d["brand"]
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    chip = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    rows = []
    for day, spans, note in d["days"]:
        closed = " hh-closed" if not spans else ""
        extra = f' <span class="hh-note">{e(note)}</span>' if note else ""
        rows.append(f'    <li data-day="{day.isoformat()}"><span class="hh-day"><time datetime="{day.isoformat()}">'
                    f'{e(day_words(day))}</time>{extra}</span><span class="hh-time{closed}">{e(words(spans))}'
                    f'</span></li>')
    line = f'  <p class="hh-line">{e(d["line"])}</p>\n' if d["line"] else ""
    ld = json.dumps(schema(d["name"], d["days"], d["url"]), ensure_ascii=False).replace("<", "\\u003c")
    uid = d["uid"]
    return f"""<section class="hh" id="{uid}" aria-labelledby="{uid}-h" data-tz="{e(d['tz'])}" \
data-from="{d['show_from']}" data-to="{d['days'][-1][0].isoformat()}">
<style>
#{uid}{{--hh:{accent};--hh-chip:{chip};--hh-on:{on(chip)};box-sizing:border-box;max-width:40rem;margin:1.5rem auto;
padding:1.25rem 1.25rem 1rem;border:2px solid var(--hh);border-radius:14px;background:#fff;color:#18181b;
font:1rem/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}}
#{uid} *{{box-sizing:border-box}}
#{uid} h2{{margin:0 0 .25rem;font-size:1.25rem;line-height:1.25;color:var(--hh)}}
#{uid} .hh-line{{margin:0 0 .75rem;color:#3f3f46}}
#{uid} ul{{list-style:none;margin:0;padding:0}}
#{uid} li{{display:flex;flex-wrap:wrap;justify-content:space-between;gap:.25rem 1rem;padding:.55rem .6rem;
border-top:1px solid #e4e4e7;border-radius:8px}}
#{uid} li:first-child{{border-top:0}}
#{uid}[hidden],#{uid} li[hidden]{{display:none}}
#{uid} .hh-day{{font-weight:600}}
#{uid} .hh-note{{font-weight:400;color:#52525b}}
#{uid} .hh-closed{{color:#b91c1c;font-weight:600}}
#{uid} li.hh-today{{background:var(--hh-chip);color:var(--hh-on);border-top-color:transparent}}
#{uid} li.hh-today .hh-note,#{uid} li.hh-today .hh-closed{{color:inherit}}
#{uid} .hh-tag{{margin-left:.4rem;padding:0 .4rem;border-radius:99px;background:var(--hh-on);color:var(--hh-chip);
font-size:.75rem;font-weight:700;vertical-align:1px}}
</style>
  <h2 id="{uid}-h">{e(d['heading'])}</h2>
{line}  <ul>
{chr(10).join(rows)}
  </ul>
<script type="application/ld+json">{ld}</script>
<script>
(function () {{
  var box = document.getElementById("{uid}");
  if (!box) return;
  var today;
  try {{
    today = new Intl.DateTimeFormat("en-CA", {{timeZone: box.dataset.tz, year: "numeric", month: "2-digit",
      day: "2-digit"}}).format(new Date());
  }} catch (err) {{ return; }}
  if (today < box.dataset.from || today > box.dataset.to) {{ box.hidden = true; return; }}
  box.querySelectorAll("li[data-day]").forEach(function (li) {{
    if (li.dataset.day < today) li.hidden = true;
    if (li.dataset.day === today) {{
      li.classList.add("hh-today");
      var tag = document.createElement("span");
      tag.className = "hh-tag";
      tag.textContent = "Today";
      li.querySelector(".hh-day").appendChild(tag);
    }}
  }});
}})();
</script>
</section>
"""


def run(settings: Settings, args: dict, now: dt.datetime | None = None) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))[:60]
    if not name:
        raise ValueError("Give the business name for the holiday hours.")
    brand = colour(args.get("colour") or "")
    tz = clean(args.get("timezone")) or "Europe/London"
    try:
        zone = ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError("Give the time zone like 'Europe/London' or 'Africa/Johannesburg'.") from None
    days = parse_days(args.get("days"))
    today = (now or dt.datetime.now(dt.timezone.utc)).astimezone(zone).date()
    if days[-1][0] < today:
        raise ValueError("All of those days have already gone; give holiday dates that are still to come.")
    lead = args.get("show_days_before", 14)
    if isinstance(lead, bool) or not isinstance(lead, int) or not 0 <= lead <= 60:
        raise ValueError("Give show_days_before as a whole number of days from 0 to 60.")
    url = clean(args.get("url"))
    if url and not URL.match(url):
        raise ValueError("Give the website as a full https:// address.")
    heading = clean(args.get("heading"))[:70] or "Holiday opening hours"
    line = clean(args.get("message"))[:200]
    show_from = days[0][0] - dt.timedelta(days=lead)
    uid = "holiday-" + (re.sub(r"[^a-z0-9]+", "-", heading.lower()).strip("-")[:24] or "hours")
    d = {"name": name, "brand": brand, "tz": tz, "days": days, "url": url, "heading": heading, "line": line,
         "show_from": show_from.isoformat(), "uid": uid}
    html_block = block(d)
    preview = ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               "content=\"width=device-width, initial-scale=1\">\n"
               f"<title>{html.escape(name)} | Holiday hours</title>\n</head>\n<body style=\"margin:0;padding:1rem;"
               f"background:#fafafa\">\n{html_block}</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "holiday-hours.html").write_text(html_block, encoding="utf-8")
    (path / "holiday-hours-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    closed = sum(1 for _, s, _ in days if not s)
    tips = []
    if not line:
        tips.append(f"Add a line like 'Back to normal hours on {day_words(days[-1][0] + dt.timedelta(days=1))}'.")
    if not url:
        tips.append("Add the website address so Google ties the holiday hours to the right business.")
    if show_from <= today:
        when = "It shows straight away"
    else:
        when = f"It appears on {day_words(show_from)}"
    return (f"Made holiday opening hours for {name} ({len(days)} special day{'s' if len(days) != 1 else ''}, "
            f"{closed} closed) in {where}: holiday-hours.html to paste into the page and holiday-hours-preview.html "
            f"to check it. {when} and hides itself after {day_words(days[-1][0])}, {tz} time. "
            + " ".join(tips)).strip()


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_holiday_hours",
        "description": "Make a paste-in holiday opening hours notice for a website in the brand colour (e.g. "
                       "Christmas & New Year hours): heading, a line like 'Back to normal on Fri 2 Jan', and up to 14 "
                       "special days with their hours or Closed. It appears a set number of days before, drops days "
                       "that have gone, marks today, and hides after the last day, in the business's time zone. "
                       "Includes the specialOpeningHoursSpecification JSON-LD Google uses. Saves holiday-hours.html "
                       "and a preview in Kinetic Web Designs/<name>/web. Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#166534'."},
                "days": {
                    "type": "array",
                    "description": "Special days, 1-14.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "date": {"type": "string", "description": "YYYY-MM-DD."},
                            "hours": {"type": "string", "description": "e.g. '9am-1pm' or 'closed'."},
                            "note": {"type": "string", "description": "Short label, e.g. 'Christmas Eve'."},
                        },
                        "required": ["date", "hours"],
                    },
                },
                "heading": {"type": "string", "description": "Default 'Holiday opening hours'."},
                "message": {"type": "string", "description": "One line, e.g. 'Back to normal on Fri 2 Jan'."},
                "show_days_before": {"type": "integer", "description": "Days before the first date to show it "
                                                                       "(default 14)."},
                "timezone": {"type": "string", "description": "e.g. Europe/London (default)."},
                "url": {"type": "string", "description": "The business website (https://)."},
            },
            "required": ["name", "colour", "days"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
