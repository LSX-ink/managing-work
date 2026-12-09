"""Instant first drafts (owner, 9 Dec 2026: "yes do it"): the moment a business says yes, Iris gets a brief built from
their Google Business Profile plus the short form, so a first site draft is ready almost at once.

1. A yes comes in: Wren's preview.request.<ig>, the "say yes" form on kineticwebdesigns.co.uk/free/, a Fiverr buyer
   (python -m hq.drafts add fiverr ...) or a card payment for a website build. request() records it once.
2. gather() finds them on Google (Places Text Search by name + town, then Place Details): name, category, address,
   phone, hours, website, rating and review count, up to 3 best reviews (first names only), up to 8 photos with their
   credits, and the map link. Results are cached in the brain and calls are capped per day (settings.drafts_places_per_day,
   default 20) so we stay inside Google's free monthly allowance. Anything Google doesn't have stays empty: never invented.
3. merge() adds the form answers (services and prices, logo, colours, what customers should do: call, book or buy) and
   Wren's notes, and the brief (brief.json + photos) lands in Desktop/Client drafts/<name>/.
4. The draft is queued for Iris's builders first in line (source "draft"); they build it with every design skill
   (kinetic-website-build), labelled as a preview.
5. Nothing goes to the client: when the builder finishes, the draft waits in HQ's preview queue (drafts.preview) and
   the owner's phone gets the link to approve.
The Places key only ever goes in a request header, never in a page, a file, a link or a log.
"""

import json
import re
import time
from pathlib import Path

SEARCH = "https://places.googleapis.com/v1/places:searchText"
PLACE = "https://places.googleapis.com/v1/places/{}"
PHOTO = "https://places.googleapis.com/v1/{}/media"
SEARCH_FIELDS = "places.id,places.displayName,places.formattedAddress"
DETAIL_FIELDS = ",".join((
    "id", "displayName", "primaryTypeDisplayName", "types", "formattedAddress", "nationalPhoneNumber",
    "internationalPhoneNumber", "regularOpeningHours.weekdayDescriptions", "websiteUri", "rating", "userRatingCount",
    "reviews", "photos", "googleMapsUri", "location"))
MAX_PHOTOS = 8
MAX_REVIEWS = 3
PER_DAY = 20  # Places calls a day for drafts unless settings.drafts_places_per_day says otherwise
SOURCES = ("wren", "free_form", "fiverr", "payment")
BUILD_ITEMS = ("starter", "business", "shop", "shopify_redesign", "shopify_setup")  # payments that mean "build a site"
GOALS = {"call": "call", "phone": "call", "ring": "call", "book": "book", "booking": "book", "appointment": "book",
         "buy": "buy", "shop": "buy", "order": "buy", "quote": "quote", "enquir": "quote", "message": "quote"}
FOLDER = Path.home() / "OneDrive" / "Desktop" / "Client drafts"


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")[:60] or "business"


def _words(s: str) -> set[str]:
    stop = {"the", "and", "ltd", "limited", "co", "uk", "&", "of"}
    return {w for w in re.findall(r"[a-z0-9]+", (s or "").lower()) if w not in stop}


def same_business(wanted: str, found: str) -> bool:
    """Google's top hit is only used when its name clearly matches the one we were given."""
    a, b = _words(wanted), _words(found)
    if not a or not b:
        return False
    return len(a & b) / min(len(a), len(b)) >= 0.6


# ---- 1. the yeses ---------------------------------------------------------------------------------------------------

def request(b, source: str, name: str, ref: str = "", town: str = "", form: dict | None = None,
            notes: list | None = None) -> bool:
    """Records a yes once. False if this business already has a draft request."""
    if source not in SOURCES:
        raise ValueError(f"unknown draft source {source!r}")
    name = (name or "").strip()
    if not name:
        return False
    key = f"{source}:{(ref or name).strip().lower()}"
    if b.get(f"drafts.req.{key}"):
        return False
    b.set(f"drafts.req.{key}", {"key": key, "source": source, "name": name, "ref": ref, "town": town.strip(),
                                "form": form or {}, "notes": list(notes or [])[:10], "asked": time.time(),
                                "state": "new"})
    return True


def collect_wren(b) -> int:
    """Wren's preview.request.<ig> entries become draft requests."""
    added = 0
    for k, v in (b.facts("preview.request.") or {}).items():
        if not isinstance(v, dict):
            continue
        ig = k.rsplit(".", 1)[-1]
        town = v.get("town") or v.get("city") or ""
        added += request(b, "wren", v.get("name") or ig, ig, town, {}, v.get("notes") or [])
    return added


def from_free_form(b, row_id, data: dict) -> bool:
    """A "say yes" form on /free/: what they do, hours, notes and their uploads are the form answers."""
    form = {k: data.get(k) for k in ("what", "hours", "notes", "website", "phone", "files", "email") if data.get(k)}
    return request(b, "free_form", data.get("business") or "", str(row_id), data.get("town") or "", form)


def from_payment(b, item: str, who: str, email: str, ref: str) -> bool:
    """A card payment for a website build (full or deposit, not the final payment) asks for a draft."""
    if not any(item.startswith(x + "_") for x in BUILD_ITEMS) or item.endswith("_final"):
        return False
    return request(b, "payment", who, ref, "", {"email": email, "package": item})


def pending(b) -> list[dict]:
    return sorted((v for v in (b.facts("drafts.req.") or {}).values() if isinstance(v, dict) and v.get("state") == "new"),
                  key=lambda r: r.get("asked") or 0)


# ---- 2. Google Business Profile -------------------------------------------------------------------------------------

def calls_left(b, s) -> int:
    day = time.strftime("%Y-%m-%d")
    used = b.get(f"drafts.places.{day}") or 0
    return max(0, int(getattr(s, "drafts_places_per_day", 0) or b.get("settings.drafts_places_per_day") or PER_DAY) - used)


def _spend(b) -> None:
    day = time.strftime("%Y-%m-%d")
    b.set(f"drafts.places.{day}", (b.get(f"drafts.places.{day}") or 0) + 1)


def profile_from_place(d: dict) -> dict:
    """Place Details → the profile we build from. Only what Google has; missing stays empty."""
    reviews = sorted((r for r in d.get("reviews") or [] if (r.get("rating") or 0) >= 4
                      and ((r.get("originalText") or r.get("text") or {}).get("text") or "").strip()),
                     key=lambda r: (-(r.get("rating") or 0), -len((r.get("originalText") or r.get("text") or {}).get("text") or "")))
    loc = d.get("location") or {}
    return {
        "name": (d.get("displayName") or {}).get("text") or "",
        "category": (d.get("primaryTypeDisplayName") or {}).get("text") or "",
        "address": d.get("formattedAddress") or "",
        "phone": d.get("nationalPhoneNumber") or d.get("internationalPhoneNumber") or "",
        "hours": (d.get("regularOpeningHours") or {}).get("weekdayDescriptions") or [],
        "website": d.get("websiteUri") or "",
        "rating": d.get("rating"),
        "review_count": d.get("userRatingCount"),
        "reviews": [{"name": ((r.get("authorAttribution") or {}).get("displayName") or "").split(" ")[0],
                     "rating": r.get("rating"),
                     "text": ((r.get("originalText") or r.get("text") or {}).get("text") or "").strip()}
                    for r in reviews[:MAX_REVIEWS]],
        "photos": [{"ref": p["name"], "width": p.get("widthPx"), "height": p.get("heightPx"),
                    "credit": [{"name": a.get("displayName") or "", "uri": a.get("uri") or ""}
                               for a in p.get("authorAttributions") or []]}
                   for p in (d.get("photos") or [])[:MAX_PHOTOS] if p.get("name")],
        "map": d.get("googleMapsUri") or "",
        "lat": loc.get("latitude"), "lng": loc.get("longitude"),
        "place_id": d.get("id") or "",
    }


async def find_profile(ctx, name: str, town: str = "", hint: str = "") -> dict:
    """Search then details, cached in the brain by name+town. {} when Google has no clear match or calls ran out."""
    b, s, http = ctx.brain, ctx.settings, ctx.http
    cache = f"drafts.gbp.{slug(name)}.{slug(town or hint or 'any')}"
    have = b.get(cache)
    if have is not None:
        return have
    key = getattr(s, "google_places_key", "")
    if not key or calls_left(b, s) < 2:
        return {}
    query = " ".join(x for x in (name, town or hint) if x)
    _spend(b)
    r = await http.post(SEARCH, json={"textQuery": query, "pageSize": 3}, timeout=30,
                        headers={"X-Goog-Api-Key": key, "X-Goog-FieldMask": SEARCH_FIELDS})
    r.raise_for_status()
    hits = [p for p in r.json().get("places") or [] if same_business(name, (p.get("displayName") or {}).get("text"))]
    if not hits:
        b.set(cache, {})
        return {}
    _spend(b)
    r = await http.get(PLACE.format(hits[0]["id"]), timeout=30,
                       headers={"X-Goog-Api-Key": key, "X-Goog-FieldMask": DETAIL_FIELDS})
    r.raise_for_status()
    prof = profile_from_place(r.json())
    b.set(cache, prof)
    return prof


async def save_photos(ctx, prof: dict, folder: Path) -> list[dict]:
    """Downloads the profile photos next to the brief, keeping each one's credit (Google requires it on the page)."""
    s, http = ctx.settings, ctx.http
    out = []
    folder.mkdir(parents=True, exist_ok=True)
    for i, p in enumerate(prof.get("photos") or []):
        file = folder / f"gbp-{i + 1}.jpg"
        if not file.exists():
            try:
                r = await http.get(PHOTO.format(p["ref"]), params={"maxWidthPx": 1600}, timeout=40,
                                   headers={"X-Goog-Api-Key": s.google_places_key})
                if r.status_code != 200 or not r.headers.get("content-type", "").startswith("image/"):
                    continue
                file.write_bytes(r.content)
            except Exception:
                continue
        out.append({"file": file.name, "credit": p.get("credit") or []})
    return out


# ---- 3. the brief ---------------------------------------------------------------------------------------------------

def goal_of(text: str) -> str:
    t = (text or "").lower()
    for word, goal in GOALS.items():
        if word in t:
            return goal
    return ""


def merge(req: dict, prof: dict, photos: list[dict] | None = None) -> dict:
    """Google profile + form answers + Wren's notes → the brief the builder works from. The form wins where the
    business told us something directly (their hours, their phone); Google fills the rest."""
    f = req.get("form") or {}
    goal = goal_of(" ".join(str(f.get(k) or "") for k in ("goal", "what", "notes"))) or ("call" if (f.get("phone") or prof.get("phone")) else "")
    if goal == "call" and re.search(r"\bbook|appointment", " ".join(prof.get("hours") or []) + str(f.get("what") or ""), re.I):
        goal = "book"
    name = prof.get("name") or req["name"]
    phone = f.get("phone") or prof.get("phone") or ""
    hours = [h for h in re.split(r"[\n;]+", f["hours"]) if h.strip()] if f.get("hours") else prof.get("hours") or []
    brief = {
        "business": name,
        "source": req["source"],
        "category": prof.get("category") or "",
        "what_they_do": f.get("what") or "",
        "services": f.get("services") or [],
        "prices": f.get("prices") or [],
        "address": prof.get("address") or "",
        "phone": phone,
        "hours": hours,
        "website": f.get("website") or prof.get("website") or "",
        "rating": prof.get("rating"),
        "review_count": prof.get("review_count"),
        "reviews": prof.get("reviews") or [],
        "photos": photos if photos is not None else [],
        "their_uploads": f.get("files") or "",
        "logo": f.get("logo") or "",
        "colours": f.get("colours") or [],
        "goal": goal,  # call, book, buy or quote: what the page pushes customers to do
        "map": prof.get("map") or "",
        "lat": prof.get("lat"), "lng": prof.get("lng"),
        "notes": [str(n) for n in (req.get("notes") or [])] + ([f["notes"]] if f.get("notes") else []),
        "google_found": bool(prof),
        "missing": [k for k, v in (("phone", phone), ("hours", hours), ("address", prof.get("address")),
                                   ("reviews", prof.get("reviews")), ("photos", photos)) if not v],
    }
    brief["schema"] = schema(brief)
    return brief


def schema(brief: dict) -> dict:
    """LocalBusiness JSON-LD from what we actually know (Google + form); keys with no value are left out."""
    days = {"Monday": "Mo", "Tuesday": "Tu", "Wednesday": "We", "Thursday": "Th", "Friday": "Fr", "Saturday": "Sa", "Sunday": "Su"}
    def hhmm(t: str, ampm: str) -> str:
        h, m = (int(x) for x in t.split(":"))
        if ampm.upper() == "PM" and h < 12:
            h += 12
        if ampm.upper() == "AM" and h == 12:
            h = 0
        return f"{h:02d}:{m:02d}"

    hours = []
    for h in brief.get("hours") or []:
        m = re.match(r"\s*(\w+day):\s*(\d{1,2}:\d\d)\s*([AP]M)?\s*[–-]\s*(\d{1,2}:\d\d)\s*([AP]M)?", h.replace(" ", " "), re.I)
        if m and m.group(1).title() in days:
            hours.append(f"{days[m.group(1).title()]} {hhmm(m.group(2), m.group(3) or '')}-{hhmm(m.group(4), m.group(5) or '')}")
    out = {"@context": "https://schema.org", "@type": "LocalBusiness", "name": brief["business"],
           "telephone": brief.get("phone"), "address": brief.get("address"), "url": brief.get("website"),
           "hasMap": brief.get("map"), "openingHours": hours or None}
    if brief.get("lat") is not None and brief.get("lng") is not None:
        out["geo"] = {"@type": "GeoCoordinates", "latitude": brief["lat"], "longitude": brief["lng"]}
    if brief.get("rating") and brief.get("review_count"):
        out["aggregateRating"] = {"@type": "AggregateRating", "ratingValue": brief["rating"],
                                  "reviewCount": brief["review_count"]}
    return {k: v for k, v in out.items() if v not in (None, "", [])}


BUILD_NOTE = ("First draft for a business that said yes. Read brief.json in {folder}. Use every design skill "
              "(kinetic-website-build), phone-first, sections right for their trade, tap-to-call, map, hours, real "
              "reviews with first names, booking only if they take bookings, title + meta + the brief's LocalBusiness "
              "schema, photo credits under each Google photo. Label it a preview with the usual owner log-in menu. "
              "Never invent anything the brief leaves empty. Don't send it to anyone: the owner approves it first.")


# ---- 4 and 5. queue for Iris, then the owner approves ---------------------------------------------------------------

async def prepare(ctx, req: dict) -> str:
    """One request → brief on disk → queued first in line for Iris's builders. Returns a one-line note."""
    from hq import agents
    b = ctx.brain
    folder = FOLDER / slug(req["name"])
    hint = re.sub(r"^https?://(www\.)?", "", (req.get("form") or {}).get("website") or "").split("/")[0]
    try:
        prof = await find_profile(ctx, req["name"], req.get("town") or "", hint)
    except Exception as e:
        b.log("designer", f"Google search for {req['name']} failed ({type(e).__name__}); drafting from the form only", "info")
        prof = {}
    photos = await save_photos(ctx, prof, folder) if prof else []
    brief = merge(req, prof, photos)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "brief.json").write_text(json.dumps(brief, indent=1, ensure_ascii=False), encoding="utf-8")
    agents.queue_build(b, "draft", brief["business"], req["key"], BUILD_NOTE.format(folder=folder))
    b.set(f"drafts.req.{req['key']}", {**req, "state": "building", "folder": str(folder)})
    found = "Google profile found" if prof else "no clear Google match, form only"
    return f"{brief['business']}: {found}, {len(photos)} photos, {len(brief['reviews'])} reviews"


def finished(b, key: str, link: str) -> str:
    """A builder finished a draft: it waits in the preview queue for the owner. Returns the phone alert text."""
    req_key = key.split(":", 1)[1]
    req = b.get(f"drafts.req.{req_key}") or {"name": req_key}
    q = [x for x in b.get("drafts.preview") or [] if x.get("key") != req_key]
    q.append({"key": req_key, "name": req.get("name"), "source": req.get("source"), "link": link,
              "ready": time.time(), "approved": False})
    b.set("drafts.preview", q)
    b.set(f"drafts.req.{req_key}", {**req, "state": "waiting for approval", "link": link})
    return (f"DRAFT READY: {req.get('name')} said yes ({req.get('source')}). First draft: {link} . Check it and approve "
            f"in HQ (Iris, preview queue) before anything goes to them.")


def approve(b, req_key: str) -> bool:
    q = b.get("drafts.preview") or []
    hit = False
    for x in q:
        if x.get("key") == req_key:
            x["approved"], hit = time.time(), True
    b.set("drafts.preview", q)
    if hit:
        req = b.get(f"drafts.req.{req_key}") or {}
        b.set(f"drafts.req.{req_key}", {**req, "state": "approved"})
    return hit


async def run(ctx) -> str:
    """The designer's draft step: pick up new yeses and prepare their briefs."""
    b = ctx.brain
    collect_wren(b)
    notes = []
    for req in pending(b)[:5]:
        try:
            notes.append(await prepare(ctx, req))
        except Exception as e:
            b.log("designer", f"couldn't prepare the draft for {req['name']} ({type(e).__name__})", "warn")
    if notes:
        b.log("designer", "instant drafts queued: " + "; ".join(notes), "win")
    return f"{len(notes)} instant draft{'s' if len(notes) != 1 else ''} queued" if notes else ""


def main(argv: list[str]) -> str:
    """python -m hq.drafts add fiverr NAME [TOWN] [NOTE]   a Fiverr buyer (or any yes) gets a first draft
    python -m hq.drafts list                             drafts waiting for the owner's approval
    python -m hq.drafts approve KEY                      the owner approved a draft (nothing is sent from here)"""
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import memory
    from config import Settings
    from hq.brain import Brain
    b = Brain(memory.root(Settings()) / "LSX HQ" / "brain.db")
    cmd, a = (argv + [""])[0], argv[1:] + ["", "", "", ""]
    if cmd == "add":
        ok = request(b, a[0], a[1], "", a[2], {"notes": a[3]} if a[3] else {})
        return "queued for a first draft" if ok else "already asked for"
    if cmd == "list":
        return json.dumps(b.get("drafts.preview") or [], indent=1)
    if cmd == "approve":
        return "approved" if approve(b, a[0]) else "no draft with that key"
    return main.__doc__


if __name__ == "__main__":
    import sys
    print(main(sys.argv[1:]))
