"""Map sections: a "Find us" block with a privacy-friendly, click-to-load map for a business website.

make_map_section turns an address (and the spot's latitude and longitude) into a paste-in HTML block in the brand
colour: the address, up to 3 short "how to find us" notes (parking, which door, nearest station), one-tap Google Maps
and Apple Maps directions, and a map. Embedded Google maps load lots of code and set cookies before anyone looks at
them, so the map frame first shows a light drawn street-map picture with a brand-colour pin and a "Show the map"
button (the iframe "srcdoc" trick, no JavaScript); the real OpenStreetMap map, which needs no account or key, loads only
when pressed. Without a latitude and longitude the block still works with the drawn picture and the directions
buttons. Text and map sit side by side on a laptop and stack on a phone, and every colour pair passes WCAG AA. Saves
map.html and map-preview.html in Kinetic Web Designs/<name>/web.
"""

import html
import math
from urllib.parse import quote

import memory
from config import Settings
from design_contrast import AA, colour, fix, ratio
from design_extract import FOLDER
from design_palette import on

NAMES = {"make_map_section"}
MAX_NOTES = 3


def spot(lat, lon) -> tuple[float, float] | None:
    if lat in (None, "") and lon in (None, ""):
        return None
    try:
        la, lo = float(lat), float(lon)
    except (TypeError, ValueError):
        raise ValueError("Give the latitude and longitude as numbers, e.g. 52.4862 and -1.8904 (right-click the "
                         "spot in Google Maps to copy them).") from None
    if not (-85 <= la <= 85 and -180 <= lo <= 180) or (la == 0 and lo == 0):
        raise ValueError("That latitude and longitude isn't a real place; latitude is -85 to 85 and longitude "
                         "-180 to 180.")
    return round(la, 6), round(lo, 6)


def embed(la: float, lo: float, zoom: int) -> str:
    """OpenStreetMap's own embed address, with a box around the spot sized for the zoom and a marker on it."""
    dlat = 0.0035 * 2 ** (16 - zoom)
    dlon = dlat * 1.6 / max(math.cos(math.radians(la)), 0.2)
    box = ",".join(f"{v:.6f}" for v in (lo - dlon, la - dlat, lo + dlon, la + dlat))
    return f"https://www.openstreetmap.org/export/embed.html?bbox={box}&layer=mapnik&marker={la},{lo}"


def drawing(pin: str) -> str:
    """A light, made-up street map with a pin, used before the real map loads (and instead of it with no spot)."""
    return (
        '<svg viewBox="0 0 400 300" preserveAspectRatio="xMidYMid slice" aria-hidden="true">'
        '<rect width="400" height="300" fill="#eef2f0"/>'
        '<path d="M0 210C80 190 120 240 210 225S330 170 400 185V300H0Z" fill="#dbe7e0"/>'
        '<path d="M300 0h100v90c-40 10-70-10-100-30Z" fill="#cfe3f0"/>'
        '<g fill="none" stroke="#fff" stroke-linecap="round">'
        '<path d="M-10 120L410 95M150-10L185 310M-10 40L260 60M260 -10L300 310M40 310L90 -10" stroke-width="14"/>'
        '<path d="M-10 250L410 230M330 60L410 50M0 170L150 160" stroke-width="8"/></g>'
        '<g fill="none" stroke="#d4d4d8"><path d="M-10 120L410 95M150-10L185 310" stroke-width="1"/></g>'
        f'<g transform="translate(168 112)"><ellipse cx="0" cy="30" rx="12" ry="4" fill="rgb(0 0 0/.18)"/>'
        f'<path d="M0 30C-4 18-20 6-20-8a20 20 0 0 1 40 0c0 14-16 26-20 38Z" fill="{pin}"/>'
        f'<circle cx="0" cy="-8" r="7" fill="#fff"/></g></svg>')


def inner(d: dict, btn: str, btn_on: str) -> str:
    """The page shown inside the frame before the map loads: the drawing and a 'Show the map' button."""
    e = html.escape
    return (
        "<style>*{margin:0;padding:0}html,body{height:100%;overflow:hidden;font-family:system-ui,sans-serif}"
        "svg{position:absolute;inset:0;width:100%;height:100%}"
        "a{position:absolute;inset:0;display:grid;place-items:end center;padding-bottom:22px;text-decoration:none}"
        f"span{{position:relative;background:{btn};color:{btn_on};font-weight:700;font-size:15px;padding:12px 20px;"
        "border-radius:999px;box-shadow:0 8px 24px rgb(0 0 0/.2);transition:transform .2s}"
        "a:hover span,a:focus-visible span{transform:translateY(-2px)}"
        f"a:focus-visible{{outline:4px solid {btn};outline-offset:-8px}}</style>"
        f'<a href="{e(d["embed"])}" aria-label="Show the map of where {e(d["name"])} is">{drawing(btn)}'
        "<span>Show the map</span></a>")


def block(d: dict) -> str:
    e = html.escape
    brand = d["brand"]
    btn = brand if ratio(on(brand), brand) >= AA else fix(brand, on(brand), AA)
    btn_on = on(btn)
    accent = brand if ratio(brand, "#ffffff") >= AA else fix(brand, "#ffffff", AA)
    where = quote(f"{d['name']}, {', '.join(d['address'])}")
    google = f"https://www.google.com/maps/dir/?api=1&destination={where}"
    apple = f"https://maps.apple.com/?daddr={where}"
    if d["spot"]:
        la, lo = d["spot"]
        google = f"https://www.google.com/maps/dir/?api=1&destination={la},{lo}"
        apple = f"https://maps.apple.com/?daddr={la},{lo}&q={quote(d['name'])}"
        frame = (f'<iframe title="Map showing where {e(d["name"])} is" src="{e(d["embed"])}" '
                 f'srcdoc="{e(inner(d, btn, btn_on))}"\n              loading="lazy" '
                 'referrerpolicy="strict-origin-when-cross-origin"></iframe>')
        credit = ('\n    <p class="mp-credit">Map © <a href="https://www.openstreetmap.org/copyright">'
                  "OpenStreetMap</a> contributors</p>")
    else:
        frame = drawing(btn).replace("<svg ", '<svg class="mp-draw" ', 1)
        credit = ""
    lines = "<br>".join(e(x) for x in d["address"])
    notes = ""
    if d["notes"]:
        items = "".join(f"\n        <li>{e(n)}</li>" for n in d["notes"])
        notes = f'\n      <ul class="mp-notes">{items}\n      </ul>'
    intro = f'\n  <p class="mp-intro">{e(d["intro"])}</p>' if d["intro"] else ""
    return f"""<!-- Map for {e(d["name"])}: paste this block where "Find us" should show. -->
<section class="findus" aria-labelledby="mp-title"
         style="--mp-btn:{btn};--mp-btn-on:{btn_on};--mp-accent:{accent}">
  <style>
    .findus {{ font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: #18181b;
              max-width: 68rem; margin: 0 auto; padding: 0 1rem; }}
    .findus h2 {{ text-align: center; font-size: clamp(1.75rem, 4.5vw, 2.5rem); margin: 0 0 .5rem;
                 text-wrap: balance; }}
    .mp-intro {{ text-align: center; color: #52525b; margin: 0 auto; max-width: 40rem; line-height: 1.6; }}
    .mp-grid {{ margin-top: 2rem; display: grid; gap: 1.5rem; align-items: stretch;
               grid-template-columns: repeat(auto-fit, minmax(min(100%, 20rem), 1fr)); }}
    .mp-card {{ background: #fff; border: 1px solid #e4e4e7; border-radius: 1.25rem; padding: 1.75rem;
               box-shadow: 0 10px 30px rgb(0 0 0 / .06); }}
    .mp-card address {{ font-style: normal; font-size: 1.1rem; line-height: 1.6; }}
    .mp-notes {{ margin: 1.25rem 0 0; padding: 0; list-style: none; color: #3f3f46; line-height: 1.5; }}
    .mp-notes li {{ padding-left: 1.4rem; position: relative; margin-top: .5rem; }}
    .mp-notes li::before {{ content: ""; position: absolute; left: .2rem; top: .5em; width: .5rem; height: .5rem;
                           border-radius: 50%; background: var(--mp-accent); }}
    .mp-buttons {{ margin-top: 1.5rem; display: flex; flex-wrap: wrap; gap: .75rem; }}
    .mp-buttons a {{ display: inline-flex; align-items: center; min-height: 2.75rem; padding: 0 1.2rem;
                    border-radius: 999px; font-weight: 700; text-decoration: none; }}
    .mp-go {{ background: var(--mp-btn); color: var(--mp-btn-on); }}
    .mp-alt {{ border: 2px solid var(--mp-accent); color: var(--mp-accent); }}
    .mp-buttons a:focus-visible, .mp-credit a:focus-visible {{ outline: 3px solid var(--mp-accent);
                                                             outline-offset: 3px; }}
    .mp-map {{ display: flex; flex-direction: column; }}
    .mp-frame {{ position: relative; flex: 1; min-height: 18rem; border-radius: 1.25rem; overflow: hidden;
                background: #eef2f0; box-shadow: 0 10px 30px rgb(0 0 0 / .08); }}
    .mp-frame iframe, .mp-frame .mp-draw {{ position: absolute; inset: 0; width: 100%; height: 100%; border: 0; }}
    .mp-credit {{ margin: .5rem 0 0; font-size: .8rem; color: #52525b; text-align: right; }}
    .mp-credit a {{ color: inherit; }}
  </style>
  <h2 id="mp-title">{e(d["title"])}</h2>{intro}
  <div class="mp-grid">
    <div class="mp-card">
      <address><strong>{e(d["name"])}</strong><br>{lines}</address>{notes}
      <p class="mp-buttons">
        <a class="mp-go" href="{e(google)}">Directions in Google Maps</a>
        <a class="mp-alt" href="{e(apple)}">Apple Maps</a>
      </p>
    </div>
    <div class="mp-map">
      <div class="mp-frame">
        {frame}
      </div>{credit}
    </div>
  </div>
</section>
"""


def run(settings: Settings, args: dict) -> str:
    clean = lambda v: " ".join(str(v or "").split())  # noqa: E731
    name = clean(args.get("name"))[:60]
    if not name:
        raise ValueError("Give the business name for the map section.")
    brand = colour(args.get("colour") or "")
    raw = args.get("address") or ""
    parts = raw if isinstance(raw, list) else str(raw).replace("\n", ",").split(",")
    address = [clean(p)[:60] for p in parts if clean(p)][:6]
    if not address:
        raise ValueError("Give the address, e.g. '21 High Street, Birmingham, B1 1AA'.")
    place = spot(args.get("lat"), args.get("lon"))
    zoom = args.get("zoom") or 16
    if isinstance(zoom, bool) or not isinstance(zoom, int) or not 12 <= zoom <= 18:
        raise ValueError("Give the zoom as a whole number from 12 (whole town) to 18 (single street).")
    notes = args.get("notes") or []
    if isinstance(notes, str):
        notes = [notes]
    notes = [clean(n) for n in notes if clean(n)] if isinstance(notes, list) else []
    if len(notes) > MAX_NOTES or any(len(n) > 100 for n in notes):
        raise ValueError(f"Give up to {MAX_NOTES} short notes (under 100 letters each), e.g. 'Free parking behind "
                         "the shop'.")
    d = {"name": name, "brand": brand, "address": address, "spot": place, "notes": notes,
         "embed": embed(*place, zoom) if place else "",
         "title": clean(args.get("title"))[:80] or "Find us", "intro": clean(args.get("intro"))[:240]}
    code = block(d)
    preview = (f"<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" "
               f"content=\"width=device-width, initial-scale=1\">\n<title>{html.escape(name)} | Find us</title>\n"
               "</head>\n<body style=\"margin:0;padding:56px 0;background:#fafafa\">\n" + code + "</body>\n</html>\n")
    (memory.root(settings) / FOLDER).mkdir(parents=True, exist_ok=True)
    path = memory.folder(settings, f"{FOLDER}/{memory.safe_name(name, 'folder name')}/web", create=True)
    (path / "map.html").write_text(code, encoding="utf-8")
    (path / "map-preview.html").write_text(preview, encoding="utf-8")
    where = path.relative_to(memory.root(settings)).as_posix()
    tips = []
    if not place:
        tips.append("I had no latitude and longitude, so it shows a drawn map with directions buttons; right-click "
                    "the spot in Google Maps to copy them and ask again for a real map.")
    else:
        tips.append("The real map only loads when someone presses 'Show the map', so the page stays fast and no "
                    "map cookies are set before then.")
    if not notes:
        tips.append("Add a note or two, like where to park or which door to use; it saves a lot of phone calls.")
    return (f"Made a 'Find us' map section for {name} in {where}: map.html to paste into the page and "
            "map-preview.html to check it. " + " ".join(tips)).strip()


def tool_definitions() -> list[dict]:
    return [{
        "name": "make_map_section",
        "description": "Make a paste-in 'Find us' section for a website in the brand colour: the address, up to 3 "
                       "short notes (parking, which door), Google Maps and Apple Maps directions buttons, and a "
                       "click-to-load OpenStreetMap map (a drawn map with a pin shows until pressed, so the page "
                       "stays fast with no map cookies; no key needed, no JavaScript). Side by side on laptops, "
                       "stacked on phones. Saves map.html and a preview in Kinetic Web Designs/<name>/web. Answer "
                       "in plain words.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Business name (the folder)."},
                "colour": {"type": "string", "description": "Brand colour, e.g. '#c2410c'."},
                "address": {"type": "string", "description": "Full address, lines separated by commas."},
                "lat": {"type": "number", "description": "Latitude of the spot (for the real map)."},
                "lon": {"type": "number", "description": "Longitude of the spot."},
                "zoom": {"type": "integer", "description": "12 (town) to 18 (street); default 16."},
                "notes": {"type": "array", "items": {"type": "string"},
                          "description": "Up to 3 short 'how to find us' notes."},
                "title": {"type": "string", "description": "Heading (default 'Find us')."},
                "intro": {"type": "string"},
            },
            "required": ["name", "colour", "address"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    try:
        return run(settings, args)
    except (TypeError, ValueError) as e:
        return str(e)
