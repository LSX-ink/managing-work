"""Limited-time offer bands: a "20% off until Friday" section with a live countdown to when the offer ends.

make_offer_section turns a headline, a short deal line, an end date (and time) and an optional discount code and
button into a paste-in HTML block in the brand colour. It shows the end date in plain words ("Ends Fri 19 Dec at
11:59pm"), a days / hours / minutes / seconds countdown that ticks by itself, the code in a box with a Copy button,
the button, and a small terms line. The end time is fixed in the business's own time zone, so the countdown is right
wherever the visitor is. When the time is up the countdown and code disappear and an "offer has ended" line shows
instead (or the whole band hides). Screen readers hear the end date, not every tick; every colour pair passes WCAG
AA; with JavaScript off the date and code still show. Saves offer.html and offer-preview.html in
Kinetic Web Designs/<name>/web.
"""

import datetime as dt
import html
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on

NAMES = {"make_offer_section"}
LINK = re.compile(r"^(https://[^\s\"'<>]+|/[^\s\"'<>]*|#[\w-]+)$")
CODE = re.compile(r"^[A-Za-z0-9_-]{2,24}$")
WHEN = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{1,2}):(\d{2}))?$")


def end_words(end: dt.datetime) -> str:
    hour = end.strftime("%I").lstrip("0")
    mins = "" if end.minute == 0 else f":{end:%M}"
    clock = "midnight" if (end.hour, end.minute) == (0, 0) else f"{hour}{mins}{end:%p}".lower()
    return f"{end:%a} {end.day} {end:%b} at {clock}"


def block(d: dict) -> str:
    e = html.escape
    brand = d["brand"]
    btn = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    btn_on = on(btn)
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    uid = d["uid"]
    code = ""
    if d["code"]:
        code = (f'\n    <p class="of-code">Use code <strong id="{uid}-code">{e(d["code"])}</strong>'
                f'<button type="button" class="of-copy" data-copy="{e(d["code"])}" hidden>Copy</button></p>')
    button = (f'\n    <p><a class="of-btn" href="{e(d["link"])}">{e(d["button"])}</a></p>' if d["link"] else "")
    terms = f'\n    <p class="of-terms">{e(d["terms"])}</p>' if d["terms"] else ""
    units = "".join(f'<span><b data-u="{u}">--</b><small>{w}</small></span>'
                    for u, w in (("d", "days"), ("h", "hours"), ("m", "mins"), ("s", "secs")))
    ended = e(d["ended"])
    return f"""<!-- Limited-time offer for {e(d["name"])}: paste this block where the offer should show. -->
<section class="offer" id="{uid}" data-end="{d["end_iso"]}" data-hide="{'1' if d["hide"] else '0'}"
         aria-labelledby="{uid}-title" style="--of-btn:{btn};--of-btn-on:{btn_on};--of-accent:{accent}">
  <style>
    .offer {{ margin: 2rem auto; max-width: 56rem; padding: 2rem 1.25rem; border-radius: 1.25rem; text-align: center;
             background: #fff; border: 2px solid var(--of-accent); box-sizing: border-box;
             font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: #18181b; }}
    .offer * {{ box-sizing: border-box; }}
    .offer .of-tag {{ display: inline-block; margin: 0; padding: .3rem .8rem; border-radius: 999px;
                     background: var(--of-btn); color: var(--of-btn-on); font-weight: 700; font-size: .8rem;
                     letter-spacing: .06em; text-transform: uppercase; }}
    .offer h2 {{ margin: .8rem 0 .4rem; font-size: clamp(1.6rem, 5vw, 2.4rem); line-height: 1.15; }}
    .offer .of-deal {{ margin: 0 auto; max-width: 36rem; color: #3f3f46; font-size: 1.1rem; line-height: 1.5; }}
    .offer .of-ends {{ margin: 1rem 0 .5rem; font-weight: 600; color: var(--of-accent); }}
    .offer .of-clock {{ display: flex; justify-content: center; gap: .5rem; margin: 0 0 1rem; }}
    .offer .of-clock span {{ flex: 0 1 5rem; min-width: 0; padding: .6rem .25rem; border-radius: .75rem;
                            background: #f4f4f5; }}
    .offer .of-clock b {{ display: block; font-size: clamp(1.5rem, 6vw, 2.2rem); line-height: 1.1;
                         font-variant-numeric: tabular-nums; }}
    .offer .of-clock small {{ font-size: .75rem; color: #52525b; text-transform: uppercase; letter-spacing: .05em; }}
    .offer .of-code {{ display: inline-flex; flex-wrap: wrap; align-items: center; justify-content: center;
                      gap: .5rem; margin: 0 0 1rem; padding: .5rem .75rem; border: 2px dashed #a1a1aa;
                      border-radius: .75rem; }}
    .offer .of-code strong {{ font-family: ui-monospace, Menlo, Consolas, monospace; font-size: 1.15rem;
                             letter-spacing: .08em; }}
    .offer .of-copy {{ min-height: 2.25rem; padding: 0 .9rem; border: 2px solid var(--of-accent); border-radius: 999px;
                      background: #fff; color: var(--of-accent); font: inherit; font-weight: 700; cursor: pointer; }}
    .offer .of-btn {{ display: inline-flex; align-items: center; justify-content: center; min-height: 3rem;
                     padding: 0 1.6rem; border-radius: 999px; background: var(--of-btn); color: var(--of-btn-on);
                     font-weight: 700; text-decoration: none; }}
    .offer a:focus-visible, .offer button:focus-visible {{ outline: 3px solid var(--of-accent);
                                                          outline-offset: 3px; }}
    .offer .of-terms {{ margin: 1rem 0 0; font-size: .85rem; color: #52525b; }}
    .offer .of-over {{ margin: 1rem 0 0; font-weight: 600; color: #3f3f46; }}
    .offer.of-done .of-clock, .offer.of-done .of-code, .offer.of-done .of-btn, .offer.of-done .of-ends {{
      display: none; }}
    @media (max-width: 22.5rem) {{ .offer .of-clock {{ gap: .3rem; }} }}
    @media print {{ .offer .of-clock, .offer .of-copy {{ display: none; }} }}
  </style>
  <p class="of-tag">{e(d["tag"])}</p>
  <h2 id="{uid}-title">{e(d["headline"])}</h2>
  <p class="of-deal">{e(d["deal"])}</p>
  <p class="of-ends">Ends <time datetime="{d["end_iso"]}">{e(d["end_words"])}</time></p>
  <div class="of-clock" aria-hidden="true" hidden>{units}</div>{code}{button}{terms}
  <p class="of-over" hidden>{ended}</p>
  <script>
  (() => {{
    const box = document.getElementById("{uid}");
    const end = Date.parse(box.dataset.end), clock = box.querySelector(".of-clock");
    const done = () => {{
      if (box.dataset.hide === "1") {{ box.hidden = true; return; }}
      box.classList.add("of-done"); box.querySelector(".of-over").hidden = false;
    }};
    const tick = () => {{
      let left = Math.floor((end - Date.now()) / 1000);
      if (left <= 0) {{ done(); return false; }}
      const parts = {{ d: Math.floor(left / 86400), h: Math.floor(left / 3600) % 24,
                      m: Math.floor(left / 60) % 60, s: left % 60 }};
      for (const [u, v] of Object.entries(parts)) clock.querySelector(`[data-u="${{u}}"]`).textContent =
        String(v).padStart(2, "0");
      return true;
    }};
    if (tick()) {{ clock.hidden = false; const t = setInterval(() => tick() || clearInterval(t), 1000); }}
    const copy = box.querySelector(".of-copy");
    if (copy && navigator.clipboard) {{
      copy.hidden = false;
      copy.addEventListener("click", () => navigator.clipboard.writeText(copy.dataset.copy).then(() => {{
        copy.textContent = "Copied"; setTimeout(() => {{ copy.textContent = "Copy"; }}, 2000);
      }}));
    }}
  }})();
  </script>
</section>
"""


def parse_end(text: str, zone: ZoneInfo) -> dt.datetime:
    m = WHEN.match(text)
    if not m:
        raise ValueError("Give the end as YYYY-MM-DD, or YYYY-MM-DD HH:MM for a time (24-hour clock).")
    y, mo, day, hh, mm = m.groups()
    try:
        if hh is None:
            return dt.datetime(int(y), int(mo), int(day), 23, 59, tzinfo=zone)
        return dt.datetime(int(y), int(mo), int(day), int(hh), int(mm), tzinfo=zone)
    except ValueError:
        raise ValueError("That end date or time doesn't exist; check the day, month and time.") from None


def run(settings: Settings, args: dict, now: dt.datetime | None = None) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))[:60]
    if not name:
        raise ValueError("Give the business name for the offer.")
    brand = colour(args.get("colour") or "")
    headline = clean(args.get("headline"))[:80]
    if not headline:
        raise ValueError("Give the offer headline, e.g. '20% off all bookings this week'.")
    deal = clean(args.get("deal"))[:240]
    zone_name = clean(args.get("timezone")) or "Europe/London"
    try:
        zone = ZoneInfo(zone_name)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError("Give the time zone like 'Europe/London' or 'Africa/Johannesburg'.") from None
    end = parse_end(clean(args.get("ends")), zone)
    now = now or dt.datetime.now(dt.timezone.utc)
    if end <= now:
        raise ValueError("The end date has already passed; give a date in the future.")
    if end - now > dt.timedelta(days=366):
        raise ValueError("Keep the offer to under a year; a countdown that long won't feel urgent.")
    code = clean(args.get("code"))
    if code and not CODE.match(code):
        raise ValueError("Give the code as 2-24 letters, numbers, - or _, e.g. SPRING20.")
    link = clean(args.get("link"))
    if link and not LINK.match(link):
        raise ValueError("Give the button link as https://..., a site path like /book, or #section.")
    button = clean(args.get("button"))[:30] or ("Claim the offer" if link else "")
    terms = clean(args.get("terms"))[:200]
    tag = clean(args.get("tag"))[:24] or "Limited-time offer"
    ended = clean(args.get("ended_text"))[:120] or "This offer has ended. Keep an eye out for the next one."
    hide = args.get("hide_when_over") is True
    uid = "offer-" + (re.sub(r"[^a-z0-9]+", "-", headline.lower()).strip("-")[:24] or "deal")
    d = {"name": name, "brand": brand, "headline": headline, "deal": deal, "end_iso": end.isoformat(),
         "end_words": end_words(end), "code": code.upper(), "link": link, "button": button, "terms": terms,
         "tag": tag, "ended": ended, "hide": hide, "uid": uid}
    html_block = block(d)
    preview = ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               "content=\"width=device-width, initial-scale=1\">\n"
               f"<title>{html.escape(name)} | Offer</title>\n</head>\n<body style=\"margin:0;padding:1rem;"
               f"background:#fafafa\">\n{html_block}</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "offer.html").write_text(html_block, encoding="utf-8")
    (path / "offer-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    tips = []
    if not link:
        tips.append("Add a button link (like /book) so people can act on the offer straight away.")
    if not terms:
        tips.append("Add a short terms line, e.g. 'New customers only. One per booking.'")
    after = "the band hides itself" if hide else "it says the offer has ended"
    return (f"Made a limited-time offer for {name} ('{headline}', ends {d['end_words']} {zone_name} time) in "
            f"{where}: offer.html to paste into the page and offer-preview.html to check it. The countdown ticks "
            f"by itself and when time is up {after}. " + " ".join(tips)).strip()


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_offer_section",
        "description": "Make a paste-in limited-time offer band for a website in the brand colour: tag, headline, "
                       "deal line, 'Ends Fri 19 Dec at 11:59pm', a live days/hours/mins/secs countdown, optional "
                       "discount code with a Copy button, a button and a terms line. Fixed to the business's time "
                       "zone; when it ends it shows 'offer has ended' or hides. Saves offer.html and a preview in "
                       "Kinetic Web Designs/<name>/web. Answer in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#be123c'."},
                "headline": {"type": "string", "description": "e.g. '20% off all bookings this week'."},
                "deal": {"type": "string", "description": "One or two lines on what they get."},
                "ends": {"type": "string", "description": "YYYY-MM-DD (ends 11:59pm) or YYYY-MM-DD HH:MM."},
                "timezone": {"type": "string", "description": "e.g. Europe/London (default)."},
                "code": {"type": "string", "description": "Discount code, e.g. SPRING20."},
                "link": {"type": "string", "description": "Button link (https://, /book or #section)."},
                "button": {"type": "string", "description": "Button words (default 'Claim the offer')."},
                "terms": {"type": "string", "description": "Small print line."},
                "tag": {"type": "string", "description": "Small label above (default 'Limited-time offer')."},
                "ended_text": {"type": "string", "description": "Line shown once the offer is over."},
                "hide_when_over": {"type": "boolean", "description": "Hide the whole band when over."},
            },
            "required": ["name", "colour", "headline", "ends"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
