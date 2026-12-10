"""Event sections: an "Upcoming events" block for a business website (workshops, open days, classes, launches).

make_events_section turns 1 to 8 events (title, date, and optionally start and end time, place, short summary and a
booking link) into a paste-in HTML block in the brand colour. Events are sorted soonest first and ones already over
are left out, each card has a big date badge ("12 DEC"), the time and place, and an "Add to calendar" link: a small
calendar file built into the link itself (a data: address), so it works with Google, Apple and Outlook calendars with
no server or account. Each event is also described for search engines (schema.org Event), which can show it in
Google's event listings. Cards sit side by side on a laptop and stack on a phone, every colour pair passes WCAG AA,
and there's no JavaScript. Saves events.html and events-preview.html in Kinetic Web Designs/<name>/web.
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

NAMES = {"make_events_section"}
MAX_EVENTS = 8
LINK = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]*)$")
CLOCK = re.compile(r"^([01]?\d|2[0-3])[:.]([0-5]\d)$")
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
DAYS = "Mon Tue Wed Thu Fri Sat Sun".split()


def clock(text: str, what: str, i: int) -> datetime.time | None:
    if not text:
        return None
    m = CLOCK.match(text)
    if not m:
        raise ValueError(f"Give event {i}'s {what} time as 24-hour hours:minutes, e.g. 18:30.")
    return datetime.time(int(m.group(1)), int(m.group(2)))


def shown(t: datetime.time) -> str:
    h = t.hour % 12 or 12
    return f"{h}{':%02d' % t.minute if t.minute else ''}{'am' if t.hour < 12 else 'pm'}"


def ics_text(s: str) -> str:
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")


def calendar(ev: dict, name: str) -> str:
    """A one-event calendar file as a data: link (floating local time, so it shows at the time written)."""
    day = ev["date"].strftime("%Y%m%d")
    if ev["start"]:
        start = f"DTSTART:{day}T{ev['start'].strftime('%H%M')}00"
        end_t = ev["end"] or (datetime.datetime.combine(ev["date"], ev["start"]) + datetime.timedelta(hours=1)).time()
        end = f"DTEND:{day}T{end_t.strftime('%H%M')}00"
    else:
        start = f"DTSTART;VALUE=DATE:{day}"
        end = f"DTEND;VALUE=DATE:{(ev['date'] + datetime.timedelta(days=1)).strftime('%Y%m%d')}"
    uid = re.sub(r"[^a-z0-9]+", "-", f"{day}-{ev['title']}-{name}".lower()).strip("-")[:80]
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Kinetic Web Designs//Alfred//EN", "BEGIN:VEVENT",
             f"UID:{uid}@alfred", "DTSTAMP:20260101T000000Z", start, end,
             f"SUMMARY:{ics_text(ev['title'])} ({ics_text(name)})"]
    if ev["place"]:
        lines.append(f"LOCATION:{ics_text(ev['place'])}")
    if ev["summary"]:
        lines.append(f"DESCRIPTION:{ics_text(ev['summary'])}")
    lines += ["END:VEVENT", "END:VCALENDAR"]
    return "data:text/calendar;charset=utf-8," + quote("\r\n".join(lines) + "\r\n")


def card(ev: dict, name: str) -> str:
    e = html.escape
    d = ev["date"]
    when = f"{DAYS[d.weekday()]} {d.day} {MONTHS[d.month - 1]}"
    if ev["start"]:
        when += f", {shown(ev['start'])}" + (f" to {shown(ev['end'])}" if ev["end"] else "")
    place = f'\n        <p class="ev-place">{e(ev["place"])}</p>' if ev["place"] else ""
    summary = f'\n        <p class="ev-sum">{e(ev["summary"])}</p>' if ev["summary"] else ""
    book = (f'\n          <a class="ev-book" href="{e(ev["link"])}">{e(ev["button"])}'
            f'<span class="ev-sr"> for {e(ev["title"])}</span></a>' if ev["link"] else "")
    file = re.sub(r"[^a-z0-9]+", "-", ev["title"].lower()).strip("-")[:40] or "event"
    stamp = d.isoformat() + ("T" + ev["start"].strftime("%H:%M") if ev["start"] else "")
    cal = f'<a class="ev-cal" href="{e(calendar(ev, name))}" download="{file}.ics">Add to calendar'
    return f"""  <article class="ev-card">
    <p class="ev-badge" aria-hidden="true"><span>{d.day}</span>{MONTHS[d.month - 1].upper()}</p>
    <div class="ev-body">
        <h3>{e(ev["title"])}</h3>
        <p class="ev-when"><time datetime="{stamp}">{e(when)}</time></p>{place}{summary}
        <p class="ev-actions">{book}
          {cal}<span class="ev-sr">: {e(ev["title"])}</span></a>
        </p>
    </div>
  </article>"""


def schema(d: dict) -> str:
    items = []
    for ev in d["events"]:
        start = ev["date"].isoformat() + (f"T{ev['start'].strftime('%H:%M')}" if ev["start"] else "")
        item = {"@context": "https://schema.org", "@type": "Event", "name": ev["title"], "startDate": start,
                "eventStatus": "https://schema.org/EventScheduled",
                "organizer": {"@type": "Organization", "name": d["name"]}}
        if ev["end"]:
            item["endDate"] = ev["date"].isoformat() + f"T{ev['end'].strftime('%H:%M')}"
        if ev["place"]:
            item["eventAttendanceMode"] = "https://schema.org/OfflineEventAttendanceMode"
            item["location"] = {"@type": "Place", "name": ev["place"], "address": ev["place"]}
        if ev["summary"]:
            item["description"] = ev["summary"]
        if ev["link"].startswith("https://"):
            item["url"] = ev["link"]
        items.append(item)
    return json.dumps(items, ensure_ascii=False).replace("<", "\\u003c")


def block(d: dict) -> str:
    e = html.escape
    brand = d["brand"]
    btn = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    btn_on = on(btn)
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    cards = "\n".join(card(ev, d["name"]) for ev in d["events"])
    intro = f'\n  <p class="ev-intro">{e(d["intro"])}</p>' if d["intro"] else ""
    return f"""<!-- Events for {e(d["name"])}: paste this block where upcoming events should show. -->
<section class="events" aria-labelledby="ev-title"
         style="--ev-btn:{btn};--ev-btn-on:{btn_on};--ev-accent:{accent}">
  <style>
    .events {{ font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: #18181b;
              max-width: 72rem; margin: 0 auto; padding: 0 1rem; }}
    .events h2 {{ text-align: center; font-size: clamp(1.75rem, 4.5vw, 2.5rem); margin: 0 0 .5rem;
                 text-wrap: balance; }}
    .ev-intro {{ text-align: center; color: #52525b; margin: 0 auto; max-width: 40rem; line-height: 1.6; }}
    .ev-grid {{ margin-top: 2rem; display: grid; gap: 1.25rem;
               grid-template-columns: repeat(auto-fit, minmax(min(100%, 22rem), 1fr)); }}
    .ev-card {{ display: flex; gap: 1.1rem; background: #fff; border: 1px solid #e4e4e7; border-radius: 1.25rem;
               padding: 1.4rem; box-shadow: 0 10px 30px rgb(0 0 0 / .06); }}
    .ev-badge {{ flex: none; margin: 0; width: 4.25rem; height: 4.5rem; border-radius: 1rem; display: grid;
                place-content: center; text-align: center; background: var(--ev-btn); color: var(--ev-btn-on);
                font-weight: 700; font-size: .8rem; letter-spacing: .08em; line-height: 1.1; }}
    .ev-badge span {{ display: block; font-size: 1.75rem; letter-spacing: 0; }}
    .ev-body {{ min-width: 0; }}
    .ev-card h3 {{ margin: 0; font-size: 1.2rem; line-height: 1.35; }}
    .ev-when {{ margin: .35rem 0 0; font-weight: 600; color: var(--ev-accent); }}
    .ev-place {{ margin: .2rem 0 0; color: #52525b; }}
    .ev-sum {{ margin: .6rem 0 0; color: #3f3f46; line-height: 1.6; }}
    .ev-actions {{ margin: 1rem 0 0; display: flex; flex-wrap: wrap; gap: .6rem; }}
    .ev-actions a {{ display: inline-flex; align-items: center; min-height: 2.75rem; padding: 0 1.1rem;
                    border-radius: 999px; font-weight: 700; text-decoration: none; }}
    .ev-book {{ background: var(--ev-btn); color: var(--ev-btn-on); }}
    .ev-cal {{ border: 2px solid var(--ev-accent); color: var(--ev-accent); }}
    .ev-actions a:focus-visible {{ outline: 3px solid var(--ev-accent); outline-offset: 3px; }}
    .ev-sr {{ position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%);
             white-space: nowrap; }}
    .ev-card {{ position: relative; }}
  </style>
  <script type="application/ld+json">{schema(d)}</script>
  <h2 id="ev-title">{e(d["title"])}</h2>{intro}
  <div class="ev-grid">
{cards}
  </div>
</section>
"""


def run(settings: Settings, args: dict, today: datetime.date | None = None) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))[:60]
    if not name:
        raise ValueError("Give the business name for the events section.")
    brand = colour(args.get("colour") or "")
    raw = args.get("events") or []
    if isinstance(raw, dict):
        raw = [raw]
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_EVENTS:
        raise ValueError(f"Give 1 to {MAX_EVENTS} events.")
    today = today or datetime.date.today()
    events, past = [], 0
    for i, item in enumerate(raw, 1):
        if not isinstance(item, dict):
            raise ValueError(f"Give event {i} as a title and a date.")
        title = clean(item.get("title"))[:80]
        if not title:
            raise ValueError(f"Give event {i} a title, e.g. 'Kitchen design open evening'.")
        try:
            date = datetime.date.fromisoformat(clean(item.get("date"))[:10])
        except ValueError:
            raise ValueError(f"Give event {i}'s date as year-month-day, e.g. 2026-12-12.") from None
        start = clock(clean(item.get("start")), "start", i)
        end = clock(clean(item.get("end")), "end", i)
        if end and not start:
            raise ValueError(f"Give event {i} a start time as well as an end time.")
        if start and end and end <= start:
            raise ValueError(f"Event {i} ends before it starts; check the times (24-hour, e.g. 18:00 to 20:30).")
        link = clean(item.get("link"))
        if link and not LINK.match(link):
            raise ValueError(f"Give event {i}'s booking link as https://... or a site path like /book.")
        summary = clean(item.get("summary"))
        if len(summary) > 200:
            raise ValueError(f"Keep event {i}'s summary under 200 letters.")
        if date < today:
            past += 1
            continue
        events.append({"title": title, "date": date, "start": start, "end": end, "link": link, "summary": summary,
                       "place": clean(item.get("place"))[:100],
                       "button": clean(item.get("button"))[:24] or "Book a place"})
    if not events:
        raise ValueError("All of those events are already over; give at least one that's today or later.")
    events.sort(key=lambda ev: (ev["date"], ev["start"] or datetime.time(0)))
    d = {"name": name, "brand": brand, "events": events,
         "title": clean(args.get("title"))[:80] or "Upcoming events", "intro": clean(args.get("intro"))[:240]}
    code = block(d)
    preview = (f"<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               f"content=\"width=device-width, initial-scale=1\">\n<title>{html.escape(name)} | Events</title>\n"
               "</head>\n<body style=\"margin:0;padding:56px 0;background:#fafafa\">\n" + code + "</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "events.html").write_text(code, encoding="utf-8")
    (path / "events-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    tips = []
    if past:
        tips.append(f"Left out {past} event{'s' if past > 1 else ''} that {'are' if past > 1 else 'is'} already over.")
    tips.append(f"Remake it after {nice(events[-1]['date'])} so old events don't stay on the site.")
    word = "event" if len(events) == 1 else "events"
    return (f"Made an events section for {name} with {len(events)} {word}, soonest first, in {where}: events.html to "
            "paste into the page and events-preview.html to check it. Each has an 'Add to calendar' button and is "
            "described for Google's event listings. " + " ".join(tips)).strip()


def nice(d: datetime.date) -> str:
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_events_section",
        "description": "Make a paste-in 'Upcoming events' section for a website in the brand colour from 1-8 events "
                       "(workshops, open days, classes): date badge, time, place, summary, booking button and an "
                       "'Add to calendar' file link that works with Google, Apple and Outlook. Soonest first, past "
                       "events left out, schema.org Event data for Google. Side by side on laptops, stacked on "
                       "phones, no JavaScript. Saves events.html and a preview in Kinetic Web Designs/<name>/web. "
                       "Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#c2410c'."},
                "title": {"type": "string", "description": "Heading (default 'Upcoming events')."},
                "intro": {"type": "string"},
                "events": {"type": "array", "description": "1-8 events.", "items": {
                    "type": "object", "properties": {
                        "title": {"type": "string"},
                        "date": {"type": "string", "description": "YYYY-MM-DD."},
                        "start": {"type": "string", "description": "24-hour, e.g. 18:30."},
                        "end": {"type": "string", "description": "24-hour, e.g. 20:00."},
                        "place": {"type": "string", "description": "Where, e.g. 'Our showroom, 21 High St'."},
                        "summary": {"type": "string", "description": "One or two sentences."},
                        "link": {"type": "string", "description": "Booking link (https:// or /book)."},
                        "button": {"type": "string", "description": "Button words (default 'Book a place')."}},
                    "required": ["title", "date"]}},
            },
            "required": ["name", "colour", "events"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
