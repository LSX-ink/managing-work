"""The outbox: first emails and email follow-ups that go out on their own, once Vera (quality control) passes them.

The owner asked for this (21 Oct 2026): emails shouldn't wait for their approval; an 8th agent double-checks every
email before it goes. DMs and WhatsApp still go by hand (Instagram doesn't allow apps to message first).

Guard rails, all enforced here, before anything is sent:
- only where a cold email is allowed: kinetic_world.cold_email_ok (UK PECR: limited companies only; never in the
  countries where cold email needs consent)
- never to anyone opted out, not interested, already talking to us, or already emailed today
- settings.send_per_day emails a day (default 15): one per run, more when behind the day's pace so the limit is
  always reached; leads with no email don't count; 09:00 to 17:30 UK; Monday to Friday 15 new emails a day, at the weekend only follow-ups
- every email: the business's real problem, the free mock-up as a link, "See your design before you pay anything",
  half when we start building and half once complete, signed Alfred, an opt-out line, no placeholders, no Klarna
- then the free AI reads it as a strict editor and must answer APPROVE
- replies are watched: an opt-out ("no thanks", "unsubscribe", "stop") marks them opted out for good; any other
  reply marks them replied (no more follow-ups) and puts them on the owner's list
Sent emails go from Alfred's own address and are recorded in the outreach tracker, so follow-ups come at days 3, 7, 14
and 21 (four, then stop; a reply or a no stops them sooner).
"""

import asyncio
import email.utils
import json
import math
import os
import re
import subprocess
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import alfred_mail
import kinetic_find as kf
import kinetic_outreach as tracker
import kinetic_sales as sales
import kinetic_store as st
import kinetic_world as world
from hq import mockup

SITE = "https://kineticwebdesigns.co.uk"
LIVE = Path(r"C:\Users\Thato\kinetic-repo\kinetic-live")
OPT_OUT_WORDS = re.compile(r"\b(no thanks|no thank you|unsubscribe|stop|remove me|not interested|don'?t contact)\b", re.I)
BAD_ADDRESS = re.compile(r"^(no-?reply|donotreply|do-not-reply|mailer-daemon|postmaster|abuse|privacy|gdpr)@|"
                         r"\.(png|jpe?g|gif|webp|svg)$|example\.(com|org)|sentry|wixpress|godaddy|"
                         # template and platform addresses, not the business's (4 Nov 2026: press@linktr.ee)
                         r"^(user|name|your-?name|youremail|email|test|press|legal)@|^localoria\b|"  # 16 Dec: a directory's inbox on many leads
                         r"@(domain|email|yourdomain|mysite|linktr\.ee|phorest|fresha|booksy|squareup|square|wix|"
                         r"canva|shopify|resurva|vagaro|mindbodyonline|setmore|acuityscheduling|treatwell)\.?\w*$",
                         re.I)
MUST = [
    ("See your design before you pay anything", "the 'see your design before you pay anything' line"),
    ("Alfred", "Alfred's signature"),
    ("Reply STOP", "the opt-out line"),
]
NEVER = [(re.compile(r"klarna|monthly payments?|pay monthly", re.I), "Klarna or monthly-payment wording"),
         (re.compile(r"\[[^\]]{2,40}\]"), "a [placeholder] left in"),
         (re.compile(r"thato|lesufi", re.I), "the owner's personal name"),
         (re.compile(r"(?<![/.])\bfree\b(?!/)", re.I), 'the word "free" (owner, 8 Dec 2026: never say free)'),
         (re.compile(r"\bit'?s attached\b|enclosed", re.I), "a claim that something is attached")]


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:48] or "your-business"


def uk_now() -> datetime:
    return datetime.now()  # the PC runs on UK time


NO_SEND_DAYS = ("12-25", "12-26", "01-01")  # owner, 7 Dec 2026: no emails on Christmas Day, Boxing Day, New Year's Day


NO_SEND_DATES = ("2026-12-28",)  # 24 Dec 2026: Mon 28 Dec is the substitute Boxing Day bank holiday; first emails resume Tue 29 Dec


def holiday(now: datetime) -> bool:
    return now.strftime("%m-%d") in NO_SEND_DAYS or now.strftime("%Y-%m-%d") in NO_SEND_DATES


def in_hours(now: datetime) -> bool:
    return not holiday(now) and (9, 0) <= (now.hour, now.minute) <= (17, 30)


def weekend(now: datetime) -> bool:
    """Owner, 29 Oct 2026: 15 new emails Monday to Friday; at the weekend only follow-ups, to the most likely to reply."""
    return now.weekday() >= 5


def likeliest_first(settings, rows: list[dict]) -> list[dict]:
    """Follow-ups, the businesses most likely to reply first: the busiest by Google reviews and rating."""
    prospects = st.rows_of(settings, st.PROSPECTS)
    def score(r):
        p = st.find_prospect(prospects, r.get("prospect") or r["name"]) or {}
        return busy_score(p)
    return sorted(rows, key=score, reverse=True)


def on_pace(cap: int, now: datetime) -> int:
    """How many emails should be out by now for the day's cap to be reached by 17:00, spread evenly from 9:00."""
    done = (now.hour * 60 + now.minute - 9 * 60) / (8 * 60)
    return max(1, math.ceil(cap * min(1.0, max(0.0, done))))


# ---- finding who to email ------------------------------------------------------------------------

def good_address(addr: str, website: str = "") -> bool:
    return bool(addr and alfred_mail.EMAIL_ADDR.match(addr) and not BAD_ADDRESS.search(addr))


# 20 Dec 2026: two bounces this week were addresses copied wrongly off a website: "%20office@kindredpest.com" (a
# URL-encoded space from a mailto: link) and "ninfo@grindnyc.com" (the "\n" of an escaped newline in the page's
# script glued to "info@"). clean_address undoes the first; COPY_SLIP catches the second before Vera sends.
_ESCAPED = re.compile(r"\\(?:[ntr]|u[0-9a-fA-F]{4}|x[0-9a-fA-F]{2})")
COPY_SLIP = re.compile(r"^(?:n|t|r|u00[0-9a-f]{2}|x[0-9a-f]{2}|20)(?:info|sales|hello|contact|enquir\w*|inquir\w*|office"
                       r"|admin|support|mail|service|booking|bookings|reservations?|team)@")


def clean_address(addr: str) -> str:
    """An address as it should be sent to: URL-encoding undone ("%20office@" -> "office@"), spaces and stray
    punctuation trimmed, lower case."""
    from urllib.parse import unquote
    a = unquote(addr or "").strip().strip("<>()[]\"'.,;:").strip().lower()
    return re.sub(r"\s+", "", a)


# Owner, 4 Dec 2026 (idea borrowed from Sellbird): check an address can really receive mail before Vera sends, for
# free: a public DNS lookup for the domain's mail server, no paid checker. A lookup that fails (no internet, a
# hiccup) never holds an email back; only a clear "no such domain" or "no mail server" does.
THROWAWAY = {"mailinator.com", "guerrillamail.com", "10minutemail.com", "tempmail.com", "temp-mail.org",
             "yopmail.com", "trashmail.com", "sharklasers.com", "getnada.com", "dispostable.com"}
_DNS = "https://cloudflare-dns.com/dns-query"
_domain_seen: dict[str, tuple[float, str]] = {}


def _dns(name: str, kind: str) -> dict | None:
    import httpx
    try:
        r = httpx.get(_DNS, params={"name": name, "type": kind}, headers={"accept": "application/dns-json"},
                      timeout=8)
        return r.json() if r.status_code == 200 else None
    except Exception:
        return None


def _domain_problem(domain: str) -> str:
    mx = _dns(domain, "MX")
    if mx is None:
        return ""  # couldn't check: let it through rather than drop a good lead
    if mx.get("Status") == 3:
        return f"{domain} doesn't exist"
    if any(a.get("type") == 15 for a in mx.get("Answer") or []):
        return ""
    a = _dns(domain, "A")  # no MX record: mail still goes to the domain itself if it has an address
    if a is None or any(x.get("type") == 1 for x in a.get("Answer") or []):
        return ""
    return f"{domain} has no mail server"


def address_problem(addr: str) -> str:
    """Why this address can't receive our email, or "" when it looks real (or couldn't be checked)."""
    addr = (addr or "").strip().lower()
    if not good_address(addr):
        return "not a usable email address"
    if "%" in addr or clean_address(addr) != addr:
        return "the address was copied wrongly (it still has URL-encoding or spaces in it)"
    if COPY_SLIP.match(addr):
        return "the address looks copied wrongly off their website (an escaped newline glued to the front)"
    domain = addr.rsplit("@", 1)[1]
    if domain in THROWAWAY:
        return "a throwaway inbox"
    if os.environ.get("JARVIS_EMAIL_DNS_CHECK", "true").lower() == "false":
        return ""
    now = time.time()
    hit = _domain_seen.get(domain)
    if hit and now - hit[0] < 86400:
        return hit[1]
    why = _domain_problem(domain)
    _domain_seen[domain] = (now, why)
    return why


def pick_address(emails: list[str], website: str) -> str:
    host = re.sub(r"^https?://(www\.)?", "", website or "").split("/")[0].lower()
    ok = [e.strip().lower() for e in emails if good_address(e.strip())]
    same = [e for e in ok if host and e.split("@")[1].endswith(host)]
    return (same or ok or [""])[0]


def closed_or_busy(row: dict | None) -> bool:
    return bool(row) and row.get("status") not in ("new", "drafted")


MIN_REVIEWS = 25    # fewer reviews than this: too small or too quiet to be making real money
MIN_RATING = 3.8    # customers like them: they're worth helping, and they'll care about how they look online
NEW_COMPANY_SCORE = 12.0  # a company Companies House registered in the last two weeks (hq/new_companies): after the
# busy, well-reviewed leads, but still in the trade mix


def new_company(p: dict) -> bool:
    """Found through Hawk's new UK companies search (hq/new_companies), so it has only just started."""
    return p.get("source") == "companies_house_new"


def busy_score(p: dict) -> float:
    """How likely this business is open, busy and making money, from what Google shows: lots of reviews (customers
    keep coming), a good rating, and (once Vera has read their site) online booking that people use. 0 = skip."""
    reviews, rating = int(p.get("reviews") or 0), float(p.get("rating") or 0)
    if new_company(p) and reviews < MIN_REVIEWS and str(p.get("status") or "").lower() not in ("closed", "dead"):
        return NEW_COMPANY_SCORE  # just started: no reviews yet, but a real, trading limited company
    if reviews < MIN_REVIEWS or rating < MIN_RATING or str(p.get("status") or "").lower() in ("closed", "dead"):
        return 0.0
    score = min(reviews, 1500) ** 0.5 * 2 + (rating - 3.5) * 10
    if p.get("_booking"):
        score += 15  # takes bookings online: a real, active business
    return score


def uk_only(settings) -> bool:
    """Owner, 22 Dec 2026: "Focus everything we are doing right now to UK". While settings.uk_only is on, only UK
    leads are emailed, followed up, DM'd or built for; overseas leads and pages stay as they are, just unsent."""
    import sqlite3
    import memory
    try:  # a short read-only look, so no connection is left holding the file open
        db = memory.root(settings) / "LSX HQ" / "brain.db"
        if not db.exists():
            return False
        con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True, timeout=5)
        try:
            row = con.execute("SELECT value FROM facts WHERE key = 'settings.uk_only'").fetchone()
        finally:
            con.close()
        return bool(row and json.loads(row[0]))
    except Exception:
        return False


_UK_POSTCODE = re.compile(r"\b[A-Z]{1,2}\d[A-Z\d]? ?\d[A-Z]{2}\b")


def uk_lead(p: dict) -> bool:
    """A lead that is surely in the UK: country GB, or no country but a .uk website or a UK address. 22 Dec 2026:
    most leads with no country were in New Zealand, the UAE or Singapore, so a blank country isn't taken as UK."""
    country = str(p.get("country") or "").upper()
    if country:
        return country in ("GB", "UK")
    site = str(p.get("website") or "").lower().split("//")[-1].split("/")[0].split("?")[0]
    addr = str(p.get("address") or "")
    return (site.endswith(".uk") or bool(re.search(r"\b(United Kingdom|UK|England|Scotland|Wales)\b", addr))
            or bool(_UK_POSTCODE.search(addr.upper())))


def _fresh_busy(settings) -> list[dict]:
    """Busy leads we haven't messaged yet, best first."""
    by_name = {r["name"].lower(): r for r in st.rows_of(settings, st.OUTREACH)}
    uk = uk_only(settings)
    out = [p for p in st.rows_of(settings, st.PROSPECTS)
           if not closed_or_busy(by_name.get(p["name"].lower())) and busy_score(p) > 0
           and (not uk or uk_lead(p))
           and not NOT_A_LEAD.search(str(p.get("kind") or ""))
           and (by_name.get(p["name"].lower()) or {}).get("draft_channel") != "dm"]  # on the owner's DM list already
    return mix_countries(mix_trades(sorted(out, key=busy_score, reverse=True)))


def mix_countries(rows: list[dict]) -> list[dict]:
    """Countries take turns, each in its own best-first order (owner, 3 Nov 2026: "DM list and emails all over the
    world"), so the UK is one country among many rather than most of the list."""
    groups: dict[str, list[dict]] = {}
    for r in rows:
        groups.setdefault(r.get("country") or world.HOME, []).append(r)
    out, lists = [], list(groups.values())
    while lists:
        out += [g.pop(0) for g in lists]
        lists = [g for g in lists if g]
    return out


def mix_trades(rows: list[dict]) -> list[dict]:
    """Best first within each trade, taking turns between trades (owner, 29 Oct 2026: "just trade mix", for the DMs
    and the emails), so a day's list isn't all barbers."""
    groups: dict[str, list[dict]] = {}
    for r in rows:
        groups.setdefault(trade_group(r), []).append(r)
    out, lists = [], list(groups.values())
    while lists:
        out += [g.pop(0) for g in lists]
        lists = [g for g in lists if g]
    return out


TRADE_GROUPS = (  # the trades that take turns on the DM list and in the emails (owner, 29 Oct 2026: "just trade mix")
    ("barber", r"barber"), ("hair", r"hair"), ("beauty", r"beauty|nail|lash|brow|spa|skin|tann|makeup|massage|cosmetic"),
    ("cafe", r"cafe|café|coffee|bakery|tea room"), ("restaurant", r"restaurant|steak|grill|pizza|bistro|diner|takeaway|bar|pub"),
    ("garage", r"garage|car |auto|mechanic|tyre|mot"), ("fitness", r"gym|fitness|yoga|pilates|martial|boxing"),
    ("health", r"clinic|dent|physio|doctor|medical|chiro|vet|optic|pharma"), ("cleaners", r"laundr|dry clean|clean"),
    ("trades", r"plumb|electric|build|contractor|roof|paint|carpent|landscap|garden|tiler|plaster|locksmith|hvac|"
               r"heating|air condition|pest|fenc|glaz|scaffold|drain|handyman|remov|skip hire|joiner|decorat|floor"),
    ("shop", r"store|shop|boutique|tailor|florist|butcher|jewel"))
NOT_A_LEAD = re.compile(r"landmark|mall|museum|park|church|mosque|temple|school|attraction|institution|association|"
                        r"government|university|venue|hotel chain", re.I)


def trade_group(p: dict) -> str:
    k = str(p.get("kind") or "").lower() + " "
    return next((g for g, rx in TRADE_GROUPS if re.search(rx, k)), "other")


# owner, 16 Nov 2026: "stop vera making australian leads": no first emails to Australian businesses
NO_EMAIL_COUNTRIES = {"AU"}
AU_TOWNS = re.compile(r"\b(sydney|melbourne|brisbane|adelaide|gold coast|canberra|hobart|darwin)\b|australia", re.I)


def no_email_country(p: dict) -> bool:
    if str(p.get("country") or "").upper() in NO_EMAIL_COUNTRIES:
        return True
    where = f"{p.get('town') or ''} {p.get('address') or ''}"
    return "AU" in NO_EMAIL_COUNTRIES and not p.get("country") and bool(AU_TOWNS.search(where))


def candidates(settings, ltd: set | None = None) -> list[dict]:
    """Fresh, busy, money-making leads with a website where a cold email is allowed: most likely to reply first.
    Quiet businesses (few reviews, low rating) are left out entirely. ltd: UK leads Companies House shows are
    limited companies (PECR allows a cold email to them even when the name doesn't say Ltd)."""
    out = []
    for p in _fresh_busy(settings):
        if not p.get("website") or kf.social_only(p) or no_email_country(p) or p.get("dm_only"):
            continue
        country = p.get("country") or world.HOME
        if not (world.cold_email_ok(country, p["name"]) or (ltd and p["id"] in ltd)):
            continue
        out.append(p)
    return out


def is_uk(p: dict) -> bool:
    return world.rules_of(p.get("country") or world.HOME) == "uk"


def sole_traders(settings, ltd: set) -> list[dict]:
    """Busy leads we can't cold-email (UK sole traders and partnerships under PECR, and countries where a sales
    email needs consent first): the owner DMs these by hand."""
    return [p for p in _fresh_busy(settings) if (not world.cold_email_ok(p.get("country") or world.HOME, p["name"])
            and p["id"] not in ltd) or not p.get("website") or kf.social_only(p) or p.get("dm_only")]  # no site to email from: a DM, anywhere


# ---- Companies House: is a UK lead a limited company? -------------------------------------------------

CH = "https://find-and-update.company-information.service.gov.uk"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Kinetic Web Designs lead check"}
CH_ITEM = re.compile(r'<li class="type-company">.*?href="/company/(\w+)".*?>\s*(.*?)\s*</a>.*?'
                     r'<p class="meta crumbtrail">(.*?)</p>\s*<p>(.*?)</p>', re.S)


def _norm(name: str) -> str:
    name = re.sub(r"\b(limited|ltd|the|uk)\b", " ", name.lower().replace("&", " and "))
    return re.sub(r"[^a-z0-9]+", "", name)


def _outcode(text: str) -> str:
    m = re.search(r"\b([A-Z]{1,2}\d[A-Z\d]?)\s*\d[A-Z]{2}\b", text.upper())
    return m.group(1) if m else ""


def _base_name(p: dict) -> str:
    """The trading name without a branch or town tag: "Ted's Grooming Room | Soho" -> "Ted's Grooming Room"."""
    name = re.split(r"\s+[|\-–]\s+|\s*\|\s*", p["name"])[0]
    town = str(p.get("town") or "").strip()
    if town and name.lower().endswith(" " + town.lower()):
        short = name[: -len(town) - 1]
        # "Quigley Heating & Air Conditioning of Dallas" keeps its town: cutting it would leave "... of" (17 Nov 2026)
        if not re.search(r"\s(of|in|at|the|and|&|on|by|for)$", short.strip(), re.I):
            name = short
    return name.strip()


async def companies_house(http, p: dict) -> str:
    """The company number when Companies House lists an active limited company with this exact name in the same
    town or postcode area; "" otherwise. Strict on purpose: when in doubt it counts as a sole trader (no email)."""
    name = _base_name(p)
    for attempt in range(3):  # the public search often answers 502 when busy
        r = await http.get(f"{CH}/search", params={"q": name}, headers=UA, timeout=25)
        if r.status_code != 502:
            break
        await asyncio.sleep(4 * (attempt + 1))
    r.raise_for_status()
    town, area = str(p.get("town") or "").lower(), _outcode(p.get("address") or "")
    for number, title, meta, address in CH_ITEM.findall(r.text):
        if "dissolved" in meta.lower() or _norm(title) != _norm(name) or not re.search(r"\b(limited|ltd)\b", title, re.I):
            continue
        if (town and town in address.lower()) or (area and _outcode(address) == area):
            return number
    return ""


async def check_companies(ctx, limit: int = 8) -> int:
    """Look up the next few busy UK leads with a website on Companies House (cached in the brain as ch.<id>)."""
    b, done = ctx.brain, 0
    for p in _fresh_busy(ctx.settings):
        if done >= limit:
            break
        if not is_uk(p) or not p.get("website") or world.cold_email_ok(world.HOME, p["name"]) or \
                b.get(f"ch.{p['id']}") is not None:
            continue
        try:
            number = await companies_house(ctx.http, p)
        except Exception:
            break  # Companies House is busy or down: try again next run
        b.set(f"ch.{p['id']}", number)
        if number:
            b.log("warden", f"{p['name']} is a limited company (Companies House {number}), so it can be emailed", "info")
        done += 1
        await asyncio.sleep(3)
    return done


def limited_companies(brain) -> set:
    return {int(k[3:]) for k, v in brain.facts("ch.").items() if v and k[3:].isdigit()}  # only the ch. facts: 15 Dec


async def email_for(ctx, p: dict) -> str:
    """The lead's email: from the listing, else read off their website (cached in the brain)."""
    b = ctx.brain
    key = f"email.{p['id']}"
    known = b.get(key)
    if known is not None and (not known or (clean_address(known) == known and not COPY_SLIP.match(known))):
        return known  # 20 Dec 2026: a cached address copied wrongly is read off their site again instead
    addr = clean_address(p.get("email") or "")
    addr = addr if good_address(addr) and not COPY_SLIP.match(addr) else ""
    if not addr and p.get("website"):
        try:
            audit = await asyncio.wait_for(kf.audit_url(ctx.http, p["website"]), 45)
            if audit.get("grade") == "down":
                b.set(key, "")  # a dead site: not a business we email
                return ""
            addr = pick_address(audit.get("emails") or [], p["website"])
            b.set(f"booking.{p['id']}", bool(audit.get("booking")))
            if not addr:  # 4 Nov 2026: 638 leads were dropped because only homepage mailto: links were read
                addr = pick_address(await asyncio.wait_for(site_emails(ctx.http, audit.get("url") or p["website"]), 60),
                                    p["website"])
        except Exception:
            addr = ""
    b.set(key, addr)
    return addr


# 11 Dec 2026: without the look-behind a match was tried from every letter of a long run with no "@" (a picture
# embedded in a page as base64), which took minutes on one page and froze HQ twice; now each run is read once
TEXT_EMAIL = re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,24}")
CONTACT_LINK = re.compile(r'href=["\']([^"\'#]*(?:contact|about|get-in-touch|enquir|find-us|visit|location)[^"\'#]*)["\']',
                          re.I)


def _cf_email(hexed: str) -> str:
    """Cloudflare hides addresses as data-cfemail="<hex>": the first byte is the key the rest is XORed with."""
    try:
        k = int(hexed[:2], 16)
        return "".join(chr(int(hexed[i:i + 2], 16) ^ k) for i in range(2, len(hexed), 2))
    except ValueError:
        return ""


def emails_in(html: str) -> list[str]:
    """Every address on a page: mailto: links, plain text (also written "name [at] site.com") and Cloudflare's."""
    html = _ESCAPED.sub(" ", html)  # 20 Dec 2026: "\\ninfo@x.com" in a page's script must read as "info@x.com"
    text = re.sub(r"\s{0,3}[\[(]\s{0,3}at\s{0,3}[\])]\s{0,3}", "@", html, flags=re.I)  # spaces capped: see WORDY_AT
    text = re.sub(r"\s{0,3}[\[(]\s{0,3}dot\s{0,3}[\])]\s{0,3}", ".", text, flags=re.I)
    found = [m.split("?")[0] for m in re.findall(r'mailto:([^"\'>\s]+)', text, re.I)]
    found += [_cf_email(h) for h in re.findall(r'data-cfemail=["\']([0-9a-f]+)', html, re.I)]
    # 16 Dec 2026: inline tags inside an address ("<strong>cre</strong><strong>ativecity@...") are joined, not split
    joined = re.sub(r"</?(?:strong|b|em|i|span|font|u)\b[^>]*>", "", text, flags=re.I)
    found += TEXT_EMAIL.findall(re.sub(r"<[^>]+>", " ", joined))
    return list(dict.fromkeys(clean_address(e) for e in found if e))


async def site_emails(http, url: str) -> list[str]:
    """The addresses on their home page and on up to four contact/about pages of the same site. Free: plain web
    reads, no AI."""
    from urllib.parse import urljoin, urlparse
    head = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}
    try:
        home = await http.get(url, headers=head, timeout=20, follow_redirects=True)
    except Exception:
        return []
    found, host = emails_in(home.text), urlparse(str(home.url)).netloc
    links = [urljoin(str(home.url), h) for h in CONTACT_LINK.findall(home.text)]
    links = [u for u in dict.fromkeys(links) if urlparse(u).netloc == host and u != str(home.url)]
    for u in sorted(links, key=lambda u: ("contact" not in u.lower(), len(u)))[:4]:
        if any(good_address(e) for e in found):
            break
        try:
            found += emails_in((await http.get(u, headers=head, timeout=20, follow_redirects=True)).text)
        except Exception:
            continue
    return found


# ---- the mock-up, online -------------------------------------------------------------------------

def publish_mockup(settings, p: dict, deploy: bool = True) -> str:
    """Make the lead's mock-up and put it online at kineticwebdesigns.co.uk/m/<name>/ (hidden from Google).
    deploy=False only writes it into the site, for a batch that deploys once at the end (deploy_site)."""
    if mockup.trade_for(p) != "business" or not sales.store_lead(p):  # the premium concept (23 Oct 2026)
        html = mockup.html_for(p, st.business(settings)["name"])
        st.write(settings, ("Mockups", p["name"]), "index.html", html, replace=True)
    else:  # Shopify stores keep their store makeover
        sales.outreach_mockup(settings, {"client": p["id"]})
        html = (st.folder(settings, "Mockups", p["name"]) / "index.html").read_text(encoding="utf-8")
    if "noindex" not in html:
        html = html.replace("<head>", '<head><meta name="robots" content="noindex, nofollow">', 1)
    out = LIVE / "m" / slug(p["name"])
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(html, encoding="utf-8")
    if deploy:
        deploy_site()
    return f"{SITE}/m/{slug(p['name'])}/"


PLACEHOLDERS = re.compile(r"your price|£\s*—|Store makeover concept|lorem ipsum|\[(?:name|price|photo)\]", re.I)


def placeholder_page(link: str) -> bool:
    """True when our page at this link still has template filler instead of the business's own content."""
    page = LIVE / "m" / link.rstrip("/").rsplit("/", 1)[-1] / "index.html"
    try:
        return bool(PLACEHOLDERS.search(page.read_text(encoding="utf-8", errors="replace")))
    except OSError:
        return False


async def make_mockup(ctx, p: dict) -> str:
    """Iris (hq/designer.py) builds and checks the lead's mock-up in the site folder; its link, or "" when it was held
    back. Call deploy_site() afterwards to put it online. Shopify stores keep their store makeover."""
    from hq import designer
    # owner, 3 Nov 2026: the old "store makeover" was a template with "£— your price" and blank shapes, none of the
    # shop's own products or photos. Every lead, shops included, now gets the premium build from their own content.
    if ctx.brain.get("settings.premium_mockups", True):  # owner, 27-28 Oct 2026: every mock-up uses all the skills
        link = await premium_mockup(ctx, p)
        if link and placeholder_page(link):
            ctx.brain.log("designer", f"held back {p['name']}: the page still has placeholder text", "warn")
            return ""
        return link
    ok, _ = await designer.build(ctx, p, LIVE / "m" / slug(p["name"]), st.business(ctx.settings)["name"])
    if ok:
        ctx.brain.set(f"iris.{p['id']}", mockup.VERSION)
    return f"{SITE}/m/{slug(p['name'])}/" if ok else ""


async def premium_mockup(ctx, p: dict) -> str:
    """The premium designer (hq/premium/auto.py) for the morning list: research, every design skill and the website kit,
    the design review, 3D, before/after, online and checked. Its link, or "" when a check failed. A lead whose own site
    already rates well is marked strong_site, as Iris did, so Blade puts them last."""
    import sys
    import omniroute
    sys.path.insert(0, str(Path(__file__).parent / "premium"))
    import auto
    base = auto.slugify(re.split(r",| in ", p["name"])[0])
    site = p.get("website") or ""
    if site and "instagram.com" not in site and ctx.brain.get("settings.compare_sites", False):  # paid check: off (owner,
        # 3 Nov 2026: "if that costs credit don't"). When on: "their existing website looks better than what we
        looks = ctx.brain.get(f"looks.{p['id']}")  # created... why would they want to switch?" Judge theirs first,
        if looks is None:  # before paying to build anything
            client = omniroute.make_client(ctx.settings)
            looks = await auto.their_site_looks(getattr(client, "direct", client), ctx.settings.mockup_model, site)
            ctx.brain.set(f"looks.{p['id']}", looks)
        if isinstance(looks, dict) and int(looks.get("score") or 0) >= auto.STRONG_SITE:
            ctx.brain.set(f"strong_site.{p['id']}", True)
            ctx.brain.log("designer", f"skipped {p['name']}: their site already looks good ({looks.get('score')}/10, "
                                      f"{looks.get('why', '')})"[:300], "info")
            return ""
    ready = LIVE / "m" / base / "index.html"
    if ready.exists() and not placeholder_page(f"{SITE}/m/{base}/") and not ctx.brain.get(f"mockup.{p['name'].lower()}") and             time.time() - ready.stat().st_mtime < 3 * 86400:  # built in the last 3 days and never sent (3 Nov 2026:
        issues = [i for i in await auto.check_live(base) if not auto.their_link_issue(i)]  # ~45 were built while
        if not issues:  # uploads were failing): use it once it passes the same checks, don't pay to build it again
            return f"{SITE}/m/{base}/"
    auto.COMPARE = bool(ctx.brain.get("settings.compare_sites", False))
    r = await auto.make(f"{p['name']}, {p.get('town') or p.get('address') or ''}".strip(", "), ctx.settings,
                        omniroute.make_client(ctx.settings), p.get("website") or "", (p.get("instagram") or "").lstrip("@"))
    if (r.get("audit") or {}).get("grade") == "good":
        ctx.brain.set(f"strong_site.{p['id']}", True)
    if r["issues"]:
        ctx.brain.log("closer", f"{p['name']}: mock-up held back, checks found {'; '.join(r['issues'][:3])}", "warn")
        return ""
    return r["link"]


# ---- where mock-ups are hosted (owner, 9 Dec 2026) ----------------------------------------------------------------
# Every mock-up used to go into the main website's folder (kinetic-live/m/<slug>/) and the WHOLE folder was uploaded to
# the "kinetic" Cloudflare Pages project. Pages refuses an upload of more than 20,000 files, so on 16 Nov 2026 the
# uploads (and with them the builds) stopped. settings.mockup_host can point new mock-ups at a second, mock-ups-only
# Pages project instead: {"url": "https://<its address>", "project": "<its Pages project name>",
# "folder": "<its folder on the PC>"}. Pages already online keep working at their old links.
MOCKUP_FILE_BUDGET = 25  # files one mock-up may add: index.html (CSS and JS inside), its photos and a logo


def mockup_host(brain=None) -> dict:
    """Where new mock-ups go: url (the /m/<slug>/ links start with it), project (Cloudflare Pages) and folder (on the
    PC). The main website unless settings.mockup_host names a second site and all three parts are filled in."""
    host = {"url": SITE, "project": "kinetic", "folder": str(LIVE)}
    other = (brain.get("settings.mockup_host") if brain is not None else None) or {}
    if isinstance(other, dict) and all(str(other.get(k) or "").strip() for k in host):
        host = {k: str(other[k]).strip() for k in host}
        host["url"] = host["url"].rstrip("/")
    return host


def deploy_command(host: dict) -> list[str]:
    return ["npx.cmd", "--yes", "wrangler@4.156.2", "pages", "deploy", ".", "--cwd", host["folder"], "--project-name",
            host["project"], "--branch", "main", "--commit-dirty=true"]


def deploy_site(host: dict | None = None) -> None:
    host = host or mockup_host()
    r = subprocess.run(deploy_command(host), capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=300)
    if r.returncode != 0:
        raise RuntimeError("couldn't put the mock-up online: " + (r.stderr or r.stdout)[-200:])


IG_LINK = re.compile(r"instagram\.com/([A-Za-z0-9_.]{2,30})", re.I)
IG_NOT_A_NAME = {"p", "reel", "reels", "explore", "accounts", "stories", "tv", "about", "developer", "legal",
                 "sharer", "share", "invites", "direct", "web", "embed"}


def same_business(title: str, handle: str, name: str) -> bool:
    """The profile belongs to the business: its display name or @handle shares a real word with the business's name.
    Owner, 28 Oct 2026: Fade Inn Salon's website linked a staff member's own account (@gabi_6987), not @fade_inn_salon."""
    stop = {"the", "and", "barber", "barbers", "barbershop", "shop", "salon", "hair", "beauty", "studio", "of", "ltd", "co"}
    words = {w for w in re.findall(r"[a-z0-9]+", name.lower()) if len(w) > 2 and w not in stop}
    seen = re.sub(r"[^a-z0-9]+", " ", f"{title} {handle}".lower())
    squashed = seen.replace(" ", "")
    return not words or any(w in seen.split() or w in squashed for w in words)


async def instagram_exists(handle: str, name: str = "") -> bool | None:
    """True only when instagram.com/<handle> is a real, live profile (owner, 26 Oct 2026: a dead @name went on the DM
    list; "you should have checked this before sending it to me"). Logged-out Instagram says "Profile isn't available"
    for names that don't exist; a real one shows "<Name> (@handle)" in the title. With the business's name, the profile
    must also be theirs (same_business), not someone else's account their website happens to link."""
    from playwright.async_api import async_playwright
    for attempt in range(2):
        try:
            async with async_playwright() as pw:
                b = await pw.chromium.launch(channel="msedge")
                pg = await (await b.new_context(locale="en-GB")).new_page()
                await pg.goto(f"https://www.instagram.com/{handle.strip('@')}/", wait_until="domcontentloaded", timeout=45000)
                await pg.wait_for_timeout(3000)
                title, url = await pg.title(), pg.url
                await b.close()
        except Exception:  # 3 Nov 2026: a busy PC timed out and real profiles (@lacolombect) were thrown away as dead
            continue
        if "/accounts/login" in url:  # Instagram wants a log-in before it shows anything (30 Oct 2026): can't tell
            return None
        if not title.strip():  # page didn't finish loading: try again rather than call it dead
            continue
        live = f"(@{handle.strip('@').lower()})" in title.lower()
        return live and (not name or same_business(title, handle, name))
    return None  # couldn't load it: unknown, not dead


async def instagram_handle(http, p: dict) -> str:
    """The business's Instagram name, read off the Instagram link on their website ("" when there isn't one)."""
    site = p.get("website") or ""
    if not site:
        return ""
    for url in (site, site.rstrip("/") + "/contact", site.rstrip("/") + "/contact-us"):
        try:
            r = await http.get(url, headers=UA, timeout=20)
        except Exception:
            continue
        names = [h.rstrip(".") for h in IG_LINK.findall(r.text) if h.lower() not in IG_NOT_A_NAME]
        if names:
            return names[0]
    return ""


PLAIN = [  # our audit's short labels, said the way a shop owner would understand them
    (r"tap", "customers can't tap your number to ring you from their phone"),
    (r"google can't read|business details|structured", "Google can't read your business details, so you show up less in searches"),
    (r"title|description|meta", "it doesn't tell Google what you do, so you show up less in searches"),
    (r"share preview|preview", "your link shows no preview picture when it's shared on WhatsApp or Instagram"),
    (r"slow|speed", "your site is slow to open on phones"),
    (r"secure|https", "browsers warn people your site isn't secure"),
    (r"book", "there's no easy way to book online"),
]


def plain(problem: str) -> str:
    for pattern, said in PLAIN:
        if re.search(pattern, problem, re.I):
            return said
    text = re.sub(r"\bgoogle\b", "Google", problem.strip().rstrip("."))
    return text[0].lower() + text[1:] if text[:1].isupper() and not text.startswith("Google") else text


BUSY = 150  # Google reviews: past this a shop is usually fully booked, so "more customers" isn't the pitch


STAY = re.compile(r"guest ?house|lodge|\bvillas?\b|\bstay|apartment|b&b|bed and breakfast|cottage|self.catering|airbnb|holiday|retreat|"
                  r"wine estate|wine farm|safari|game reserve|boutique hotel|manor house", re.I)


def stay(p: dict) -> bool:
    """A short-let host (guesthouse, lodge, villa, Airbnb): their pitch is direct bookings, not more customers."""
    return bool(STAY.search(f"{p.get('kind', '')} {p.get('name', '')}"))


def books(p: dict) -> bool:
    """Trades whose customers book appointments (owner, 3 Nov 2026: the pitch must fit the trade)."""
    return trade_group(p) in ("barber", "hair", "beauty", "fitness", "health")


def busy(p: dict) -> bool:
    return int(p.get("reviews") or 0) >= BUSY and float(p.get("rating") or 0) >= 4.6


def praise_and_gap(p: dict, brain=None) -> tuple[str, str]:
    """About them first (their real Google rating), then their one biggest website problem, said plainly. A busy,
    well-rated shop hears what a site saves them (no-shows, phone time, cheap prices) instead of "more customers":
    Exposure Men Studio replied "fully booked, no need" to the old pitch (24 Oct 2026)."""
    rating, reviews = p.get("rating"), int(p.get("reviews") or 0)
    praise = (f"{float(rating):.1f}★ from {reviews:,} Google reviews is seriously impressive, your customers clearly "
              "love you." if rating and reviews >= 25 else "your customers clearly rate you.")
    extra = (brain.get(f"design.{p['id']}") if brain else None) or {}  # what Iris found on their site
    speed = extra.get("speed")
    found = [a for a, _ in extra.get("fixes") or [] if p.get("website")]
    problem = kf.biggest_problem({**p, "name": p["name"]}).get("short") or ""
    problem = re.sub(r"^I had a look at your website \(([^)]+)\):\s*", r"on \1, ", problem.strip())
    problem = re.sub(r"\bgoogle\b", "Google", problem)
    if found and not problem:
        problem = f"on your website, {plain(found[0])}"
    if problem and not problem.endswith("."):
        problem += "."
    if problem.startswith("Your "):
        problem = "y" + problem[1:]
    if isinstance(speed, int) and speed < 50:
        problem = (problem + " " if problem else "") + f"Google also scores your site just {speed}/100 for speed on phones."
    if stay(p) and p.get("website") and not re.search(r"airbnb|booking\.com|facebook|instagram", p["website"], re.I):
        # they already have a site (owner, 25 Oct 2026: show the before and after): sell the upgrade, not "get a website"
        gap = ("A lot of your guests probably still book through Booking.com and the like, and they take a big cut of "
               "every stay. Your website is the one place guests book you directly, so it should sell the stay as well "
               "as you do: every room, the views and the real layout, synced with your calendars.")
        if problem:
            gap = f"One thing I spotted: {problem} " + gap
    elif stay(p):
        gap = ("Right now most of your guests probably book through Airbnb or Booking.com, and they take a big cut of "
               "every stay. Your own website, synced with those calendars, lets guests book you directly, see every "
               "room before they choose, and come back without the middleman.")
        if problem:
            gap = f"One thing I spotted: {problem} " + gap
    elif busy(p) and books(p):
        doing = "cutting" if trade_group(p) in ("barber", "hair") else "working"
        gap = ("A business this busy doesn't need more walk-ins. What a great website does for you is take bookings "
               f"and deposits while you're {doing}, so no-shows stop costing you and the phone stops interrupting, "
               "and it lets your work and reviews justify premium prices.")
    elif busy(p):  # 3 Nov 2026: a gift shop was told about haircuts and deposits; every trade gets its own pitch
        gap = ("A business this busy doesn't need more passers-by. What a great website does for you is answer the "
               "questions that tie up your phone, let people order or enquire any time, and let your reviews and "
               "work justify your prices.")
        if problem:
            gap = f"One thing I spotted: {problem} " + gap
    else:
        gap = (f"One thing I spotted: {problem}" if problem else
               ("Your website doesn't show off how good you are yet." if p.get("website") else
                "You don't have a website yet, so people who find you on Google can't see your work or book easily."))
    return praise, gap


DM_LIMIT = 1000  # owner, 30 Nov 2026: one Instagram message under 1,000 characters
CHANGES_SHORT = ("Happy with your current site? We can look after it from £20 a month: changes made within 2 hours, "
                 "with a preview first.")


def dm_text(settings, p: dict, link: str, brain=None) -> str:
    """The DM, kept under DM_LIMIT: when the full version runs over (4 Dec 2026: 1,003 to 1,041 characters), the
    care-plan paragraph is said in one short line instead."""
    text = _dm_text(settings, p, link, brain)
    if len(text) >= DM_LIMIT:
        text = text.replace(CHANGES_OFFER, CHANGES_SHORT)
    return text


def _dm_text(settings, p: dict, link: str, brain=None) -> str:
    """The Instagram DM the owner sends by hand. Short (owner, 26 Oct 2026: "the message as an integrity can't be long"):
    their rating, the concept in their own colours, that it's only a mock-up, our website, an easy reply. Stays also say
    the model and drone flight are representative and more photos make it exactly their place."""
    name = _base_name(p)
    rating, reviews = p.get("rating"), int(p.get("reviews") or 0)
    hello = (f"{float(rating):.1f}★ from {reviews:,} Google reviews, that's seriously impressive. " if rating and reviews >= 25 else "")
    if stay(p):
        made = (f"We made you a free concept website from your own photos and reviews (the model and drone flight are "
                f"representative):\n{link}\n\nIt's only a mock-up. Send us more photos and we'll make it exactly your place, "
                "even better. Our work: kineticwebdesigns.co.uk")
    else:
        made = (f"We made you a free concept website in your own colours, with your own photos and reviews:\n{link}\n\n"
                "It's only a quick mock-up. Have a look at kineticwebdesigns.co.uk and we'll have your full site looking like that.")
    made += "\n\n" + CHANGES_OFFER   # owner, 15 Nov 2026
    # yes or no, ask for a follow (owner, 26 Oct 2026: "so that if they change their mind they can always come back")
    return (f"Hi {name} team \U0001F44B\n\n{hello}{made}\n\nInterested? Just reply here and give us a follow so we can stay in "
            "touch. Not for you right now? No problem at all, give us a follow anyway, so you can always come back if you "
            "change your mind.\n\nKinetic Web Designs")


def dm_text_long(settings, p: dict, link: str, brain=None) -> str:
    """The older long DM (kept for reference; owner asked for short ones on 26 Oct 2026): warm, about
    them first, their one biggest website problem, then the mock-up made from their own photos and reviews, the
    no-risk terms, and an easy way to say no."""
    name = _base_name(p)
    praise, gap = praise_and_gap(p, brain)
    return (f"Hi {name} team! \U0001F44B\n\nI came across you on Google, and {praise}\n\n{gap} So I put together a free "
            f"concept of what your website could look like, using your own photos and reviews:\n{link}\n\n"
            + ("Your current homepage and the new design are side by side on the page, so you can compare.\n\n"
               if stay(p) and (Path(LIVE) / "m" / link.rstrip("/").rsplit("/", 1)[-1] / "before.jpg").exists() else "")
            # owner, 26 Oct 2026: say the concept uses representative imagery, and more photos make it exactly their place
            + ("We built it from the photos you already have online, plus some representative imagery (like the model "
               "and the drone fly-in) to show what's possible. If you send us more photos of your place, we'll make the "
               "site look exactly like it, and even better, all done professionally.\n\n" if stay(p) else "")
            + "It's yours to look at, no catch. If you love it, we can make it real, and you only pay half when we "
            "start and half once it's finished.\n\nWould love to hear what you think!\nKinetic Web Designs\n\n"
            "(If it's not for you, just say and I won't message again.)")


def dm_text_short(settings, p: dict, link: str) -> str:
    """The older, shorter DM (kept for reference): Alfred's first message with the mock-up as a link."""
    body = sales.outreach_draft(settings, {"client": p["id"]}, "dm")["body"]
    body = re.sub(r" \([^()]*mock-up[^()]*\.html\)", "", body)
    body = re.sub(r"\bgoogle\b", "Google", body).replace(p["name"], _base_name(p))  # "Ted's Grooming Room", not "... | Soho"
    return re.sub(r"(a free (?:home page|store makeover) mock-up)", rf"\1: {link}", body, count=1) \
        if link not in body else body


# ---- writing ----------------------------------------------------------------------------------------

def split_subject(body: str) -> tuple[str, str]:
    m = re.match(r"Subject: (.+?)\n\n", body)
    return (m.group(1).strip(), body[m.end():]) if m else ("", body)


FOLLOW_US = "You can see more of our work, and follow us, on Instagram: https://www.instagram.com/kineticwebdesigns/"
# owner, 30 Nov 2026: "make sure your email states what we do but in bold if you don't like our services you can
# unsubscribe to our website maintenance list however I believe we can build a long lasting relationship making sure
# your website matches your evolving business". ** marks the bold (alfred_mail sends it as bold).
WHAT_WE_DO = ("What we do: we design and build websites, online shops and Shopify stores for small businesses, and "
              "then look after them with monthly care plans.")  # owner, 30 Nov 2026: smoother than "Designs designs"
# owner, 30 Nov 2026: "How can they unsubscribe to something they aren't subscribed to". People we contact get the
# opt-out (it also stands in for the usual opt-out line, so it isn't said twice); paying subscribers can cancel.
# owner, 30 Nov 2026 (third wording): the bold line, and "Don't want emails from us? Reply STOP." at the bottom
STAY_LINE = ("**If you join our website maintenance plan and it's not for you, you can cancel any time. We believe we can "
             "build a long-lasting relationship, making sure your website keeps up with your business as it grows.**")
SUBSCRIBER_LINE = ("**If our website maintenance plan is ever not for you, you can cancel any time. We believe we can build "
                   "a long-lasting relationship, making sure your website keeps up with your business as it grows.**")


def one_opt_out(body: str) -> str:
    """Every email ends with the one opt-out line (owner, 30 Nov 2026: "Don't want emails from us? Reply STOP.")."""
    body = body.replace("\n\n" + world.OPT_OUT, "")
    return body if world.EMAIL_OPT_OUT in body else body.rstrip() + "\n\n" + world.EMAIL_OPT_OUT


# owner, 15 Nov 2026: "if you already have a website and wish to make monthly changes wording design and adding
# pictures in a professional setting we do that too for 20 pounds a month", in every email and DM
CHANGES_OFFER = ("Already have a website you're happy with? We can look after it instead: monthly changes to the "
                 "wording and design, and adding new pictures, all done professionally. It's £20 a month if your "
                 "website is a single page, £25 for up to 5 pages and £30 for more than 5 pages. Just email us the "
                 "changes you want and we'll make them within 2 hours. We'll send you a preview first, and the "
                 "changes only go live once you're happy with them.")
# owner, 30 Nov 2026: "the preview will be sent to you so you can confirm you're happy with the changes; once you've
# agreed, the changes go live"
# owner, 30 Nov 2026: "Add that to our daily emails: within 2 hours"
# owner, 16 Nov 2026: single page £20, up to 5 pages £25, more than 5 pages £30


def with_follow_us(body: str) -> str:
    """Every email invites them to follow us on Instagram (owner, 2 Nov 2026), just before the sign-off, after the
    £20-a-month changes offer (owner, 15 Nov 2026)."""
    extra = "".join(t + "\n\n" for t in (WHAT_WE_DO, CHANGES_OFFER, FOLLOW_US, STAY_LINE) if t not in body)
    if not extra:
        return one_opt_out(body)
    i = body.find("Thanks,")
    return one_opt_out(body[:i] + extra + body[i:] if i >= 0 else body + "\n\n" + extra.rstrip())


def possessive(text: str, name: str) -> str:
    """'Grand Barbers's' reads wrong (9 Nov 2026, in a sent follow-up): a name ending in s takes just the apostrophe."""
    return text.replace(f"{name}'s", f"{name}'") if name.lower().endswith("s") else text


# owner, 9 Nov 2026: "let them know in the email this is only a mock up please visit our website to see what we do"
MOCKUP_NOTE = f"This is only a mock-up. Please visit {SITE.replace('https://', '')} to see what we do."


# Owner, 10 Dec 2026: "we charge 200 for a website revamp", in the country's own currency, "even in your follow-ups";
# then the membership so they stay: we take care of their website, "maintenance and everything that requires
# changes", 1 page / up to 5 / more than 5 pages; and what their site lacks we still offer, charged as add-ons.
REVAMP_GBP = 200
CARE_TIERS = (("1 page", 20), ("up to 5 pages", 25), ("more than 5 pages", 30))
PRICE_SENTENCE = re.compile(r"(Websites start from [^\n]+?\.|A Shopify store redesign is [^\n]+?plan\.)")


def revamp_offer(settings, p: dict | None) -> str:
    """The price paragraph for Vera's emails: the £200 revamp, the care plan tiers and add-ons for what's missing."""
    p = p or {}
    cur = world.currency_of(p.get("country") or world.HOME)
    lp = lambda gbp: world.local_price(gbp, cur)  # noqa: E731
    pr = sales.prices(settings) if settings is not None else sales.DEFAULT_PRICES
    terms = world.payment_terms(pr["deposit_percent"])
    tiers = ", ".join(f"{lp(g)} a month for {t}" for t, g in CARE_TIERS)
    add = pr["addons"]
    extra = (f"The revamp doesn't include a logo or your Google Business Profile: we can add a new logo for "
             f"{lp(add['logo']['price'])} and set up your Google Business Profile for {lp(add['seo']['price'])}"
             + (f", and online booking for {lp(add['booking']['price'])}" if books(p) else "") + ".")
    return (f"If you like it, we'll revamp your website for {lp(REVAMP_GBP)}, and you pay {terms}. After that, our "
            f"care plan takes care of your website, maintenance and every change you need, made within 2 hours "
            f"with a preview first: {tiers}. Cancel any time. {extra}")


def first_email(settings, p: dict, link: str, brain=None) -> tuple[str, str]:
    """Vera's first email, written like the DM: about them first, their one problem (or, for a busy shop, what a
    site saves them), the concept link, the price and terms, then an easy yes. Price, sign-off, contact
    details and opt-out come from the sales draft, so the country rules still apply."""
    d = sales.outreach_draft(settings, {"client": p["id"]}, "email")
    _, old = split_subject(d["body"])
    name = _base_name(p)
    praise, gap = praise_and_gap(p, brain)
    price = re.search(r"(Websites start from [^\n]+?\.|A Shopify store redesign is [^\n]+)", old)
    tail = old[old.index("Thanks,"):] if "Thanks," in old else ""
    rating, reviews = p.get("rating"), int(p.get("reviews") or 0)
    # owner, 9 Dec 2026: every first email carries its concept again, and none of our new wording says "free"
    subject = (f"A website idea for {name} ({float(rating):.1f}★ on Google)" if rating and reviews >= 25
               else f"A website idea for {name}")
    ask = ("Would it help if I showed you how online booking with deposits would work for you? Just reply 'yes' "
           "and I'll send it over." if busy(p) and books(p) else
           "Just reply 'yes' if you'd like to talk it through, it only takes 10 minutes.")
    # a business Companies House registered days ago (hq/new_companies) has no reviews to praise. Not
    # "Congratulations": that's spam-filter wording (SPAMMY), so it would fail Vera's own check.
    hello = (f"I saw you've just started {name}, and wanted to wish you all the best with it."
             if new_company(p) and reviews < 25 else f"I came across you on Google, and {praise}")
    body = (f"Hi {name} team,\n\n{hello}\n\n{gap}\n\n"
            "So I put together a concept of what your website could look like, using your own photos and "
            f"reviews. You can open it on your phone here: {link}\n\n{MOCKUP_NOTE}\n\n{st.PREVIEW}\n\n"
            + f"{revamp_offer(settings, p)} If not, no problem at all.\n\n"
            + f"{ask}\n\n{tail}")
    return possessive(subject, name), possessive(with_follow_us(body), name)


def follow_up_email(settings, name: str, link: str, updated: bool = False) -> tuple[str, str] | None:
    """updated: the link is a fresh mock-up made with the new designer, so the email says so (owner, 29 Oct 2026)."""
    d = tracker.follow_up_draft(settings, {"business": name, "channel": "email"})
    if d.get("stop"):
        return None
    subject, body = split_subject(d["body"])
    p = (st.find_prospect(st.rows_of(settings, st.PROSPECTS), name) or {}) if settings is not None else {}
    offer = revamp_offer(settings, p)
    if PRICE_SENTENCE.search(body):
        body = PRICE_SENTENCE.sub(lambda _m: offer, body, count=1)
    else:  # the last follow-up has no price line of its own: the offer goes in before the sign-off
        parts = body.split("\n\n")
        at = next((i for i, x in enumerate(parts) if x.startswith(("Thanks", "Best", "Kind regards"))), len(parts))
        parts.insert(at, offer)
        body = "\n\n".join(parts)
    if link and updated:
        parts = body.split("\n\n")
        parts.insert(2, f"Since my last email I've made you a new, updated design for {name}, with no "
                        f"obligation: {link}")
        body = "\n\n".join(parts)
    elif link:
        body = body.replace("is still yours to see, with no obligation.", f"is still yours to see, with no obligation: {link}")
    if link and MOCKUP_NOTE not in body:
        parts = body.split("\n\n")
        at = next((i + 1 for i, x in enumerate(parts) if link in x), 2)
        parts.insert(at, MOCKUP_NOTE)
        body = "\n\n".join(parts)
    return possessive(subject, name), possessive(with_follow_us(body), name)


async def refresh_mockup(ctx, row: dict) -> str:
    """A follow-up's lead gets one new mock-up from the premium designer (a new -v2 link; the sent one never changes),
    made only when their follow-up is about to go, so credit is spent on emails that are sent. "" when it can't."""
    b = ctx.brain
    key = f"mockup_updated.{row['name'].lower()}"
    if b.get(key):
        return b.get(key)
    p = st.find_prospect(st.rows_of(ctx.settings, st.PROSPECTS), row.get("prospect") or row["name"]) or {}
    p = {**p, "name": row["name"]}
    link = await premium_mockup(ctx, p)
    if link:
        b.set(key, link)
    return link


# ---- Vera's checks ----------------------------------------------------------------------------------

# owner, 30 Nov 2026: to people who replied and already have a website, an offer to look after it, changes made
# within 2 hours. No mock-up, so it has its own must-haves.
CARE_MUST = [("Alfred", "Alfred's signature"), ("Reply STOP", "the opt-out line"),
             ("within 2 hours", "the 2-hour promise"), ("£25 a month", "the care plan price")]


def rating_problem(subject: str, body: str, p: dict | None) -> str:
    """7 Dec 2026: a star rating in the email must be the business's real Google rating (to one decimal place)."""
    if not p or p.get("rating") in (None, ""):
        return ""
    real = round(float(p["rating"]), 1)
    for m in re.finditer(r"(\d(?:\.\d)?)\s*★", f"{subject}\n{body}"):
        if abs(float(m.group(1)) - real) > 0.05:
            return f"the email says {m.group(1)}★ but their Google rating is {real}★"
    return ""


def name_problem(body: str, name: str, town: str = "") -> str:
    """4 Dec 2026: the email must be about the business it's going to. Its name (without a branch or town tag) has to
    appear; a free AI rewrite or a mixed-up lead would otherwise greet the wrong shop."""
    if not name:
        return ""
    base = _base_name({"name": name}).lower()
    short = _short_name({"name": name}).lower()  # 16 Dec 2026: "(Head Office)" and ", HQ" tags aren't the name
    if town:  # 19 Dec 2026: the email greets "My Locksmith" (town dropped), so the town needn't be in it
        short = _short_name({"name": name, "town": town}).lower() or short
    words = [w for w in re.findall(r"[a-z0-9]+", short) if len(w) > 2 and w not in ("the", "and", "ltd", "limited")]
    text = re.sub(r"[^a-z0-9]+", " ", body.lower())
    if base in body.lower() or short in body.lower() or not words or all(w in text.split() for w in words):
        return ""
    return f"the business name ({_base_name({'name': name})}) isn't in the email"


def rule_check(subject: str, body: str, link: str, first: bool, free: bool = False, care: bool = False,
               name: str = "") -> list[str]:
    must = CARE_MUST if care else FREE_MUST if free else MUST  # free offer and care offer: no mock-up or payment terms
    problems = [why for text, why in must if text.lower() not in body.lower()]
    problems += [why for rx, why in NEVER if rx.search(body) or rx.search(subject)]
    if first and link and link not in body:
        problems.append("the mock-up link is missing")
    if "half" not in body.lower() and first and not free:
        problems.append("the payment terms (half when we start, half once complete)")
    if not subject or len(subject) > 120:
        problems.append("a missing or overlong subject")
    if len(body) > 3000:
        problems.append("it's too long")
    return problems + spam_problems(subject, body, name)


# 4 Dec 2026 ("make Vera better"): words and habits that send a cold email to the spam folder, which would hurt Alfred's
# Gmail for every email after it. Our own templates never use them; a free AI rewrite or a stray edit might.
SPAMMY = [
    (re.compile(r"\b(act now|click here|100% free|risk[- ]free|buy now|order now|limited time|winner|"
                r"congratulations|cash bonus|no credit check|this is not spam|this isn'?t spam|dear friend)\b", re.I),
     "spam-filter wording"),
    (re.compile(r"!{2,}|\${2,}|£{2,}"), "repeated !!, $$ or ££"),
    (re.compile(r"https?://(?:www\.)?(?:bit\.ly|tinyurl\.com|t\.co|goo\.gl|ow\.ly|is\.gd|cutt\.ly)/", re.I),
     "a shortened link"),
]
MAX_LINKS = 6


def spam_problems(subject: str, body: str, name: str = "") -> list[str]:
    """Why this email would look like spam to Gmail or Outlook, or [] when it reads like a real person wrote it."""
    out = []
    for rx, why in SPAMMY:
        m = rx.search(subject) or rx.search(body)
        if m:
            out.append(f"{why} (\"{m.group(0).strip()}\")")
    own = subject  # the business's own name doesn't count as shouting (4 Dec 2026: "FIDELITY FENCE AND PAVERS L.L.C.")
    for n in {name, _base_name({"name": name}) if name else ""} - {""}:
        own = re.sub(re.escape(n), " ", own, flags=re.I)
    letters = [c for c in own if c.isalpha()]
    if len(letters) >= 12 and sum(c.isupper() for c in letters) / len(letters) > 0.6:
        out.append("a SHOUTING subject in capitals")
    if len(re.findall(r"https?://", body)) > MAX_LINKS:
        out.append(f"more than {MAX_LINKS} links")
    return out


async def link_problem(http, link: str) -> str:
    """Why the mock-up link in an email wouldn't open for them, or "" when it loads (or couldn't be checked: no internet
    never holds an email back). 4 Dec 2026: a lead who taps a dead link is a lead lost for good."""
    if not link or http is None:
        return ""
    try:
        r = await http.get(link, timeout=20, follow_redirects=True)
    except Exception:
        return ""
    if r.status_code in (404, 410) or r.status_code >= 500:
        return f"the mock-up link isn't loading (it answers {r.status_code})"
    return ""


async def ai_check(ctx, p: dict, subject: str, body: str) -> tuple[bool, str]:
    prompt = ("You are Vera, the strict quality-control editor at Kinetic Web Designs, a UK web design agency. "
              "Check this cold email before it is sent to a real small business. Approve only if ALL are true: "
              "it is addressed to the right business; every claim about their website is plausible from the facts; "
              "it is polite, professional, honest and specific; British English; no made-up facts, prices or "
              "promises beyond: a website revamp for £200 (or the local equivalent, owner 10 Dec 2026, real), care plans of £20 a month for 1 page, £25 for up to 5 pages and £30 for more than 5 pages covering maintenance and every change (real), add-ons such as online booking £200, Google Business Profile setup £150 and logo design £150 (real, or local equivalents), websites from £395 (or the local equivalent), half when we start building and half "
              "once complete (a Shopify store redesign is from £595 or the local equivalent), a free home page mock-up we really made for them (its link is in the facts as free_mockup_we_made), 'see your design before you pay anything', anything about their current website taken from site_check (our automated check of it, which is real), the offer to look after a website they already have (monthly changes to the wording, design and pictures for £20 a month for a single page, £25 for up to 5 pages, £30 for more than 5 pages: our real hosting-and-care plans, owner 15-16 Nov 2026), the rebuild offer (owner, 3 Dec 2026, real: we rebuild the website of a business that has a weak one as part of our monthly care plan, £20 a month for one page, £25 for up to 5 pages, £30 for more, picked at checkout, no contract, cancel any time, with a free preview first; when the facts say free_offer is true, the email offers this instead of a mock-up and the website price, and needs no mock-up link), the care plan line 'business websites starting at £25 a month' (our real plan for a website of up to 5 pages), our free-offer form at kineticwebdesigns.co.uk/free/ (real, owner 30 Nov 2026), a 'What we do' line describing our websites, online shops, Shopify stores and monthly care plans, the bold line saying that if they join our website maintenance plan and it's not for them they can cancel any time, and that we believe we can build a long-lasting relationship (owner, 30 Nov 2026, real; ** marks bold text), the opt-out line 'Don't want emails from us? Reply STOP.' (real), that we make the changes a business asks for within 2 hours of them emailing us, send them a preview first, and only put the changes live once they're happy (owner, 30 Nov 2026, real), when the facts include incorporated (the date Companies House registered the company, real), wishing them well on just starting their business, an invitation to follow "
              "Kinetic Web Designs on Instagram (instagram.com/kineticwebdesigns, our real account); it is signed by "
              "Alfred; it has an opt-out line. (30 Nov 2026: everything in the list above is ALLOWED, not required: never hold an email because one of those things is missing. What is required is only the right business, honest claims, signed by Alfred and an opt-out line.) Our own phone number and website in the signature are real (8 Nov 2026: "
              "follow-ups were held for them); our own postal address in the signature is real and allowed (US and Canadian law require one, so emails to the US and Canada carry it; 17 Nov 2026: one was wrongly held for it), and 'from about £395' or its local equivalent is fine. A price in the business's own currency (e.g. $499 or €459) is the "
              "local equivalent of £395 and is fine. For a follow-up, the date of our first email is in the facts "
              "(first_email_sent) and is real, and when made_them_an_updated_mockup is true the new design and its link are real. Reply with ONLY JSON: {\"approve\": true|false, \"reason\": \"...\"}.\n\n"
              f"Business facts: {json.dumps({k: p.get(k) for k in ('name', 'kind', 'town', 'country', 'website', 'rating', 'reviews', 'first_email_sent', 'messages_so_far', 'made_them_an_updated_mockup', 'site_check', 'free_mockup_we_made', 'free_offer', 'incorporated') if p.get(k) not in (None, '')})}\n\n"
              f"Subject: {subject}\n\n{body}")
    try:
        text = await ctx.ask_ai(prompt, 2500)
        m = re.search(r"\{.*\}", text, re.S)
        try:
            verdict = json.loads(m.group(0)) if m else {}
        except ValueError:
            verdict = {}
        if "approve" not in verdict:  # a cut-off or fenced answer: read the verdict itself
            flag = re.search(r'"approve"\s*:\s*(true|false)', text, re.I)
            why = re.search(r'"reason"\s*:\s*"([^"]*)', text)
            verdict = {"approve": bool(flag and flag.group(1).lower() == "true"), "reason": why.group(1) if why else text[:200]}
        return bool(verdict.get("approve")), str(verdict.get("reason") or text[:200])
    except Exception as e:
        return False, f"the AI check couldn't run ({type(e).__name__}), so it waits"


# ---- sending and recording --------------------------------------------------------------------------

def send(settings, to: str, subject: str, body: str) -> str:
    alfred_mail.draft(settings, {"to": to, "subject": subject, "body": body})
    rows = alfred_mail._load_drafts(settings)
    d = max((r for r in rows if r.get("status") == "draft" and r.get("to") == to), key=lambda r: r["id"])
    return alfred_mail.send(settings, {"draft_id": d["id"], "confirmed": True})


BLOCKED_STATUSES = ("not interested", "opted out", "declined")


def blocked(settings, to: str = "", name: str = "") -> str:
    """Why this lead must never be emailed, or "" (owner, 30 Nov 2026: "Never email any lead marked not interested,
    declined or opted out, including one-off emails. Vera blocks them."). Checked by address and by business name,
    in the outreach tracker, the lead finder and quotes."""
    to, nm = (to or "").lower().strip(), (name or "").lower().strip()
    dom = to.split("@")[-1] if "@" in to else ""
    for r in st.rows_of(settings, st.OUTREACH):
        status = str(r.get("status") or "").lower()
        if to and r.get("bounced") and str(r.get("email") or "").lower().strip() == to:
            return f"{r.get('name')}'s address {to} bounced on {r['bounced']}"
        if status not in BLOCKED_STATUSES:
            continue
        email = str(r.get("email") or "").lower().strip()
        if (to and email == to) or (nm and str(r.get("name") or "").lower().strip() == nm):
            return f"{r.get('name')} is marked {status}"
        if dom and email.endswith("@" + dom) and dom not in FREE_MAIL:
            return f"{r.get('name')} ({dom}) is marked {status}"
    for p in st.rows_of(settings, st.PROSPECTS):
        if str(p.get("status") or "").lower() in BLOCKED_STATUSES and nm and str(p.get("name") or "").lower().strip() == nm:
            return f"{p.get('name')} is marked {p.get('status')}"
    for q in st.rows_of(settings, st.QUOTES):
        if str(q.get("status") or "").lower() == "declined" and nm and str(q.get("client") or "").lower().strip() == nm:
            return f"{q.get('client')} declined our quote"
    return ""


def emailed_recently(settings, to: str, days: int = 2) -> bool:
    """We already emailed this address in the last few days: never a second email so soon, whichever lead or branch
    it's for (31 Oct 2026: two branches sharing one inbox, and one lead three times in a day)."""
    from datetime import timedelta
    since = (datetime.now() - timedelta(days=days)).isoformat(timespec="seconds")
    to = to.lower().strip()
    return any(str(r.get("to", "")).lower().strip() == to and str(r.get("sent") or "") >= since
               for r in alfred_mail._load_drafts(settings) if r.get("status") == "sent")


def record_sent(settings, p: dict | None, name: str, to: str, first: bool) -> None:
    if first:
        tracker.drafted(settings, name, p, "email", (p or {}).get("country") or world.HOME, mockup=True)
    before = next((r.get("messages", 0) for r in st.rows_of(settings, st.OUTREACH) if r.get("name", "").lower() == name.lower()), 0)
    row, _ = tracker.track(settings, name, p, "contacted", "email")
    row["email"] = to
    rows = st.rows_of(settings, st.OUTREACH)
    for r in rows:
        if r.get("name", "").lower() == name.lower():
            r["email"] = to
            # every email Vera sends is a new message. The tracker treats a second "I emailed them" on the same day
            # as the same message, which on 31 Oct left a lead due again and it got 3 follow-ups in one day
            if not first and r.get("messages", 0) <= before:
                r["messages"] = before + 1
    st.save(settings, st.OUTREACH, rows)
    tracker.sync_prospect(settings, row)


FREE_MAIL = {"gmail.com", "googlemail.com", "hotmail.com", "hotmail.co.uk", "outlook.com", "live.com", "live.co.uk",
             "yahoo.com", "yahoo.co.uk", "icloud.com", "me.com", "aol.com", "btinternet.com", "sky.com", "proton.me"}


def already_emailed(settings, to: str) -> str:
    """The business we already emailed at this address (or, for a company domain, anyone at it): branches of one
    business share an inbox, and nobody should get the same pitch twice."""
    to = to.lower().strip()
    domain = to.split("@")[-1]
    for r in st.rows_of(settings, st.OUTREACH):
        e = str(r.get("email") or "").lower().strip()
        if e and (e == to or (domain not in FREE_MAIL and e.split("@")[-1] == domain)):
            return r.get("name", "")
    return ""


def sent_today(ctx) -> int:
    return ctx.brain.count_today("warden", "win")


def sent_today_of(ctx, kind: str) -> int:
    """Emails of one kind ("first email" or "follow-up") Vera sent today."""
    return sum(1 for e in ctx.brain.events_today("warden", "win") if (e.get("data") or {}).get("type") == kind)


def watch_replies(ctx) -> list[str]:
    """Replies from anyone we emailed: opt-outs are honoured for good, other replies stop the follow-ups."""
    s = ctx.settings
    rows = st.rows_of(s, st.OUTREACH)
    emailed = {r["email"].lower(): r for r in rows if r.get("email") and r.get("status") == "contacted"}
    if not emailed:
        return []
    notes = []
    for msg in alfred_mail._messages(s, 14, 60, True):
        sender = email.utils.parseaddr(str(msg["From"] or ""))[1].lower()
        row = emailed.get(sender)
        if not row:
            continue
        text = alfred_mail.body_text(msg)[:1500]
        if auto_reply(msg, text):  # 4 Dec 2026: an out-of-office isn't a reply; the follow-ups carry on
            uid = getattr(msg, "uid", 0)
            seen = set(ctx.brain.get("ooo.seen") or [])
            if uid not in seen:
                ctx.brain.set("ooo.seen", sorted(seen | {uid})[-300:])
                notes.append(f"{row['name']} sent an automatic reply (out of office), so it doesn't count as a reply: "
                             "their follow-ups carry on")
            continue
        status = "opted out" if OPT_OUT_WORDS.search(text.split("On ")[0][:400]) else "replied"
        tracker.track(s, row["name"], None, status)
        tracker.sync_prospect(s, next(r for r in st.rows_of(s, st.OUTREACH) if r["name"] == row["name"]))
        emailed.pop(sender, None)
        said = " ".join(text.split("On ")[0].split())[:240]  # owner, 13 Nov 2026: alert me on replies, with what they said
        if status == "replied" and free_offer_lead(ctx.brain, sender) and YES_WORDS.search(said):
            counted = note_free_yes(ctx.brain, row["name"], sender)
            if counted:
                notes.append(counted + " REPLIED")
        note = (f"{row['name']} {'opted out (never contacted again)' if status == 'opted out' else 'REPLIED, answer them'}"
                + (f" ({sender}): \"{said}\"" if status != 'opted out' else ""))
        if status == "replied":
            kind = reply_kind(said)
            draft = reply_draft(kind, row["name"])
            note += f" [{kind}]" + (f" Suggested answer: {draft}" if draft else "")
        notes.append(note)
    return notes


AUTO_SUBJECT = re.compile(r"^\s*(automatic reply|auto[- ]?reply|autoreply|out of (?:the )?office|away from (?:the )?office|"
                          r"on (?:annual )?leave|on holiday|auto[- ]?response|automated response)\b|"
                          r"\bout of (?:the )?office\b", re.I)
AUTO_BODY = re.compile(r"this is an auto(?:mated|matic)[- ](?:reply|response|message)|"
                       r"\bauto[- ]?reply\b|i am (?:currently )?out of (?:the )?office|i'?m (?:currently )?out of (?:the )?office|"
                       # 18 Dec 2026: "Thanks for your message! We've received it and will follow up..." (Zendrian)
                       r"^\W*thanks? (?:you )?for (?:your|the) (?:message|email|enquiry|inquiry|contacting)[^.!]{0,40}[.!]?\s*"
                       r"we(?:'ve| have) received (?:it|your)|"
                       r"^\W*we(?:'ve| have) received your (?:message|email|enquiry|inquiry)[^.!]{0,40}"
                       r"(?:get back|respond|reply|follow up|be in touch)",
                       re.I)


def auto_reply(msg, text: str = "") -> bool:
    """An out-of-office or other automatic answer, not a person replying (the mail headers say so, or the subject or
    first lines do). Before 4 Dec 2026 these stopped a lead's follow-ups as if they had answered."""
    auto = str(msg.get("Auto-Submitted") or "").strip().lower()
    if auto and auto != "no":
        return True
    if msg.get("X-Autoreply") or msg.get("X-Autorespond") or \
            str(msg.get("Precedence") or "").strip().lower() in ("auto_reply", "auto-reply"):
        return True
    return bool(AUTO_SUBJECT.search(str(msg.get("Subject") or "")) or AUTO_BODY.search((text or "")[:400]))


# ---- bounces (4 Dec 2026, "make Vera better") ------------------------------------------------------------------
# A "Delivery failed" email from Gmail's mailer-daemon means that address doesn't exist. Every follow-up to it would
# bounce again, and too many bounces get a Gmail account flagged as a spammer, so the lead is marked bounced (no more
# emails to that address, ever) and Vera counts the day's bounces: past settings.bounce_brake (3) she stops first emails
# for the rest of the day.
BOUNCE_FROM = re.compile(r"mailer-daemon|postmaster|mail delivery", re.I)
BOUNCE_SUBJECT = re.compile(r"delivery status notification|undeliver|delivery (?:has )?failed|delivery failure|"
                            r"returned mail|failure notice|address not found|message not delivered", re.I)
_FAILED_TO = (re.compile(r"^X-Failed-Recipients:\s*<?([^\s<>;,]+@[^\s<>;,]+?)>?\s*$", re.I | re.M),
              re.compile(r"Final-Recipient:\s*rfc822;\s*<?([^\s<>;,]+@[^\s<>;,]+?)>?\s*$", re.I | re.M),
              re.compile(r"(?:wasn'?t|was not|couldn'?t be|could not be) delivered to\s+<?([^\s<>;,]+@[^\s<>;,]+?)>?[\s.,]",
                         re.I))


def is_bounce(sender: str, subject: str) -> bool:
    return bool(BOUNCE_FROM.search(sender or "") and BOUNCE_SUBJECT.search(subject or ""))


def bounced_to(raw: str) -> str:
    """The address a bounce notice says couldn't be reached, or "" when it doesn't say."""
    for rx in _FAILED_TO:
        m = rx.search(raw or "")
        if m:
            return m.group(1).strip().rstrip(".").lower()
    return ""


def mark_bounced(settings, to: str, on: str = "") -> str:
    """Marks every lead row with this address as bounced; the first business's name, or "" when it isn't one of ours."""
    to, on = to.lower().strip(), on or uk_now().date().isoformat()
    rows, name = st.rows_of(settings, st.OUTREACH), ""
    for r in rows:
        if str(r.get("email") or "").lower().strip() == to:
            r["bounced"] = r.get("bounced") or on
            name = name or r.get("name", "")
    if name:
        st.save(settings, st.OUTREACH, rows)
    return name


def watch_bounces(ctx) -> list[str]:
    """New bounce notices in Alfred's inbox: each bounced lead is marked and noted. Headers first, so only the bounce
    notices themselves are downloaded in full."""
    s, b = ctx.settings, ctx.brain
    try:
        heads = alfred_mail._messages(s, 3, 60, False)
    except Exception:
        return []  # Gmail unreachable: next run
    seen, notes = set(b.get("bounce.seen") or []), []
    day = uk_now().date().isoformat()
    done: set[str] = set()
    for h in heads:
        uid = getattr(h, "uid", 0)
        if uid in seen or not is_bounce(str(h["From"] or ""), str(h["Subject"] or "")):
            continue
        seen.add(uid)
        try:
            full = alfred_mail._messages(s, 3, 1, True, only=uid)
            raw = full[0].as_string() if full else ""
        except Exception:
            raw = ""
        to = bounced_to(raw)
        if not to:
            continue
        if to in done:
            continue  # a second notice for the same address (4 Dec 2026: Zenith was counted twice)
        done.add(to)
        name = mark_bounced(s, to, day)
        if not name:
            continue  # not one of Vera's leads (one of the owner's own emails)
        when = alfred_mail._when(h)
        # 18 Dec 2026: each address counts once, on the day it first bounced (Gmail's final notice for a Wednesday
        # bounce arrived on Friday and tripped Friday's brake)
        if (when is None or when.date() == uk_now().date()) and not bounced_before(b, to, day):
            today = set(b.get(f"bounced.{day}") or [])  # 4 Dec 2026: older notices filled the first day's count
            b.set(f"bounced.{day}", sorted(today | {to}))
        notes.append(f"{name}'s email {to} bounced (the address doesn't exist), so they won't be emailed there again")
    b.set("bounce.seen", sorted(seen)[-300:])
    return notes


def bounced_before(brain, to: str, day: str, days: int = 30) -> bool:
    """True when this address was already counted as a bounce on an earlier day."""
    start = date.fromisoformat(day)
    return any(to in (brain.get(f"bounced.{(start - timedelta(days=n)).isoformat()}") or []) for n in range(1, days + 1))


def bounces_on(brain, day: str) -> int:
    """Different addresses whose bounce notice arrived that day."""
    return len(brain.get(f"bounced.{day}") or [])


def bounce_brake(brain, day: str) -> int:
    """How many bounces stop first emails for the day (settings.bounce_brake, 3; 0 turns the brake off)."""
    v = brain.get("settings.bounce_brake")
    return 3 if v in (None, "") else int(v)


def day_tally(brain, caps: dict, day: str) -> dict:
    """Vera's day in numbers, for the HQ feed and for Atlas's morning: sent of each kind against its limit, how many
    were held back and the three commonest reasons, and bounces."""
    sent = {k: 0 for k in caps}
    reasons: dict[str, int] = {}
    held = 0
    for e in brain.events_today("warden"):
        t = e.get("text") or ""
        if e.get("kind") == "win" and (e.get("data") or {}).get("type") in sent:
            sent[e["data"]["type"]] += 1
        elif t.startswith("held back the email to") or t.startswith("blocked the email to"):
            held += 1
            for why in hold_reasons(t):
                reasons[why] = reasons.get(why, 0) + 1
    top = sorted(reasons.items(), key=lambda kv: -kv[1])[:3]
    notes = [e.get("text") or "" for e in brain.events_today("warden")]
    return {"day": day, "sent": sent, "caps": dict(caps), "held": held, "top_reasons": top,
            "bounces": bounces_on(brain, day),
            "replies": sum(1 for t in notes if "REPLIED, answer them" in t),
            "opt_outs": sum(1 for t in notes if "opted out (never contacted again)" in t)}


def week_health(brain, today) -> dict | None:
    """The last 7 days of Vera's tallies added up, with bounces, replies and opt-outs per 100 emails: the numbers
    Gmail itself watches. Bounces over 2 in 100 or opt-outs over 3 in 100 mean the lead list or the wording needs a
    look before the account gets flagged."""
    from datetime import timedelta
    days = [brain.get(f"warden.tally.{(today - timedelta(days=i)).isoformat()}") for i in range(7)]
    days = [d for d in days if d]
    if not days:
        return None
    sent = sum(sum(d["sent"].values()) for d in days)
    out = {"days": len(days), "sent": sent}
    for k in ("bounces", "replies", "opt_outs"):
        n = sum(int(d.get(k) or 0) for d in days)
        out[k] = n
        out[f"{k}_per_100"] = round(100 * n / sent, 1) if sent else 0.0
    out["warning"] = sent >= 20 and (out["bounces_per_100"] > 2 or out["opt_outs_per_100"] > 3)
    return out


def week_line(w: dict) -> str:
    line = (f"Vera's week: {w['sent']} emails sent; per 100 emails, {w['replies_per_100']} replies, "
            f"{w['bounces_per_100']} bounces and {w['opt_outs_per_100']} opt-outs.")
    if w["warning"]:
        line += (" That's high enough for Gmail to start treating Alfred's emails as spam: worth checking the "
                 "newest leads and the wording.")
    return line


def hold_reasons(text: str) -> list[str]:
    if "Editor's note" in text:
        return ["the AI editor said no"]
    if text.startswith("blocked"):
        return ["lead marked no, opted out or bounced"]
    if "undeliverable" in text:
        return ["the address can't receive mail"]
    if "isn't loading" in text:
        return ["the mock-up link wasn't loading"]
    if "in the last 2 days" in text:
        return ["already emailed in the last 2 days"]
    rest = text.split(": ", 1)[1] if ": " in text else ""
    return [re.sub(r"\s*\(.*$", "", r).strip() for r in rest.split(", ") if r.strip()] or ["other"]


def tally_line(t: dict) -> str:
    parts = [f"{t['sent'].get(k, 0)} of {t['caps'].get(k, 0)} {k}s" for k in t["caps"] if t["caps"].get(k)]
    line = "Vera's day: " + (", ".join(parts) if parts else "no sending today") + f"; {t['held']} held back"
    if t["top_reasons"]:
        line += " (mostly: " + "; ".join(f"{why} x{n}" for why, n in t["top_reasons"]) + ")"
    if t["bounces"]:
        line += f"; {t['bounces']} bounced"
    return line + "."


# ---- answering replies (owner, 4 Dec 2026: the useful part of Sellbird, written for Vera) ------------------
# Sort each reply into what the business is really saying, and suggest an answer the owner can send, so a price
# worry or a "not now" gets a good reply instead of going cold. Suggestions only: nothing is sent from here.

REPLY_KINDS = [
    ("interested", re.compile(r"\b(yes|yeah|interested|sounds good|go ahead|let'?s do it|tell me more|how do we start|"
                              r"send (it|me)|keen|love (it|to))\b", re.I)),
    ("price", re.compile(r"\b(too (expensive|much)|price|cost|budget|afford|cheaper|how much)\b", re.I)),
    ("timing", re.compile(r"\b(not (right )?now|maybe later|next (month|year)|in the new year|busy|after (christmas|"
                          r"the holidays)|get back to you|bad time)\b", re.I)),
    ("has someone", re.compile(r"\b(already (have|got|use)|our (own )?(web )?(designer|developer|agency)|someone who does|"
                               r"happy with (our|my|the) (site|website))\b", re.I)),
    ("question", re.compile(r"\?")),
]


def reply_kind(text: str) -> str:
    """What a reply is mostly saying: interested, price, timing, has someone, question or other."""
    for kind, words in REPLY_KINDS:
        if words.search(text or ""):
            return kind
    return "other"


def reply_draft(kind: str, name: str) -> str:
    """A short answer the owner can send, in the house style; "" when the owner should write it themselves."""
    hi = f"Hi {name} team,"
    sign = "Thanks,\nAlfred, Kinetic Web Designs"
    drafts = {
        "interested": "Great to hear. I'll put together your preview first, so you can see it before you decide "
                      "anything. Could you reply with the best email or number to send it to?",
        "price": "Completely understand. The rebuild comes inside our monthly care plan, from £20 a month depending on "
                 "the size of your site, with no big upfront cost, and you can cancel any time. You'll see a "
                 "preview first, so there's nothing to lose by looking.",
        "timing": "No problem at all, thanks for letting me know. Would it be all right if I checked back in a couple "
                  "of months? Your preview will still be there whenever you're ready.",
        "has someone": "That's great that you're looked after. If it's ever useful, small changes (wording, photos, "
                       "prices) are guaranteed live within 2 hours with us, with a preview first. I'll leave it there.",
    }
    body = drafts.get(kind)
    return f"{hi}\n\n{body}\n\n{sign}" if body else ""


# ---- the free-website offer (owner, 24 Nov 2026) ------------------------------------------------------
# "Start the free website offer: email businesses that have weak websites (Vera checks, legal email countries only,
# daily limit, weekdays only, follow-ups weekends only). No mock-up page needed. Stop after 10 say yes, then go back
# to normal paid pricing and tell me. Keep the £20 single-page care plan everywhere else."

FREE_TARGET = 100  # owner, 24 Nov 2026 13:42: "First 100 people" (was 10)
# owner, 3 Dec 2026: no more "free rebuild". We rebuild their site as part of the monthly care plan (£20 one page,
# £25 up to 5, £30 more), they pick the plan at checkout, no contract, cancel any time; a free preview first.
FREE_MUST = [("Alfred", "Alfred's signature"), ("Reply STOP", "the opt-out line"),
             ("care plan", "the care plan"), ("£20", "the care plan price"),  # "£20 (about $25) a month" abroad, 20 Dec
             ("cancel any time", "the cancel-any-time line")]
YES_WORDS = re.compile(r"^\W*(yes|yeah|yep|yh|ya|interested|i'?m interested|sounds good|go ahead|sure|please do)\b", re.I)


def free_offer(brain) -> dict:
    return brain.get("settings.free_offer") or {}


def free_offer_on(brain) -> bool:
    return bool(free_offer(brain).get("active"))


def free_offer_lead(brain, to: str) -> bool:
    return bool(to and brain.get(f"free_offer.sent.{to.lower().strip()}"))


def weak_site(p: dict) -> bool:
    """A website our audit marked weak or needing work, with one specific problem to name. No website, a site that
    wouldn't load (often only blocking robots) and good sites don't count."""
    a = p.get("audit") or {}
    if not p.get("website") or kf.social_only(p):
        return False
    problem = kf.biggest_problem(p)
    if a.get("grade") in ("needs work", "weak"):
        return bool(problem.get("line"))
    # owner, 30 Nov 2026 ("You do it", on widening it): an OK site (under 90) with one clear problem that costs
    # them customers counts too. Small ones (tap-to-call, a missing Google description) don't.
    return (a.get("grade") == "good" and (a.get("score") or 100) < 90 and problem.get("key") in CLEAR_PROBLEMS
            and bool(problem.get("line")))


CLEAR_PROBLEMS = {"Footer says", "No easy way to get in touch", "No online booking", "Not made for phones",
                  "Slow to load", "shopify_reviews"}


def free_issue(p: dict) -> str:
    """The specific issue, worded to follow "Your website isn't doing you justice yet:"."""
    line = (kf.biggest_problem(p).get("line") or "").strip()
    line = re.sub(r"^I had a look at your website \([^)]+\):\s*", "", line)
    line = re.sub(r"^Your website \([^)]+\)\s+", "it ", line)
    line = re.sub(r"^Your\b", "your", line)
    if line[:1].isupper() and not line.startswith(("Google", "Shopify", "I ")):
        line = line[:1].lower() + line[1:]
    return line if line.endswith(".") else line + "."


def free_form_link(name: str) -> str:
    """The 'say yes' page (owner, 30 Nov 2026), with their business name filled in."""
    from urllib.parse import quote
    return "https://kineticwebdesigns.co.uk/free/?b=" + quote(name or "", safe="")


def free_offer_email(settings, p: dict, contact: str = "") -> tuple[str, str]:
    """The owner's email, word for word, with their details filled in. Contact details, the postal address where the
    law asks for one, and the opt-out line come from the sales draft, so the country rules still apply."""
    d = sales.outreach_draft(settings, {"client": p["id"]}, "email")
    _, old = split_subject(d["body"])
    tail = old[old.index("Thanks,"):] if "Thanks," in old else "Alfred, Kinetic Web Designs"
    name = _base_name(p)
    rating, reviews = p.get("rating"), int(p.get("reviews") or 0)
    stood = (f"{float(rating):.1f}★ rating from {reviews:,} Google reviews" if rating and reviews >= 25
             else "Google reviews")
    body = (f"Hi {contact or name + ' team'},\n\n"
            + (f"I saw you've just started {name}, and wanted to wish you all the best with it. " if new_company(p) and reviews < 25
               else f"I came across {name} and your {stood} stood out. ")
            + f"Your website isn't doing you justice yet: {free_issue(p)}\n\n"
            # owner, 30 Nov 2026: we know they have a site; developers often build one and move on; we'll look
            # after theirs and they just email what they need
            "We know you already have a website, and I'm sure there are changes you'd like to make. Often the "
            "developer who built a site moves on once it's live, so let us take care of yours: whatever changes you "
            "want, just email us and we'll make them for you within 2 hours. We'll send you a preview first, and "
            "the changes only go live once you're happy with them.\n\n"
            # owner, 3 Dec 2026: the rebuild comes as part of the monthly care plan, not free
            "We're Kinetic Web Designs, and we'd like to rebuild your website for you as part of our monthly care "
            f"plan: {_plan_price(p)} a month for a one-page site, {_plan_price(p, 25)} for up to 5 pages and "
            f"{_plan_price(p, 30)} for more. You pick the plan that "
            "fits you at checkout, there's no contract and you can cancel any time. We'll make you a preview "
            "first, so you can see your new website before you pay anything.\n\n"
            "If you're interested, just reply \"yes\", or tell us about your business in two minutes here: "
            f"{free_form_link(name)}\n\nYou can see our work at kineticwebdesigns.co.uk and on Instagram "
            f"@kineticwebdesigns.\n\n{WHAT_WE_DO}\n\n{STAY_LINE}\n\n{tail}")
    return possessive(f"A new website for {name}", name), possessive(one_opt_out(body), name)


def free_offer_follow_up(settings, row: dict) -> tuple[str, str] | None:
    """A short weekend follow-up for a free-offer lead, or None when their follow-ups are done."""
    d = tracker.follow_up_draft(settings, {"business": row["name"], "channel": "email"})
    if d.get("stop"):
        return None
    _, old = split_subject(d["body"])
    tail = old[old.index("Thanks,"):] if "Thanks," in old else "Alfred, Kinetic Web Designs"
    p = st.find_prospect(st.rows_of(settings, st.PROSPECTS), row.get("prospect") or row["name"]) or {}
    name = _base_name({**p, "name": row["name"]})
    body = (f"Hi {row.get('contact_name') or name + ' team'},\n\n"
            f"Just following up on my email about rebuilding the {name} website as part of our monthly care plan, "
            f"from {_plan_price(p)} a month depending on the size of your site. There's no contract, you can cancel "
            "any time, and we'll make you a preview first.\n\n"
            "Whatever you decide, we're happy to look after your website for you: anything you need changed, just "
            "email us and we'll make the changes within 2 hours. We'll send you a preview first, and they only go "
            "live once you're happy.\n\n"
            "If you're interested, just reply \"yes\", or tell us about your business in two minutes here: "
            f"{free_form_link(name)}\n\nYou can see our work at kineticwebdesigns.co.uk and on Instagram "
            f"@kineticwebdesigns.\n\n{WHAT_WE_DO}\n\n{STAY_LINE}\n\n{tail}")
    return possessive(f"Re: A new website for {name}", name), possessive(one_opt_out(body), name)


def note_free_yes(brain, name: str, sender: str) -> str:
    """Counts a "yes" to the free offer; at the 100th the offer closes and Vera goes back to normal pricing."""
    o = free_offer(brain)
    yes = list(o.get("yes") or [])
    if sender in [y.get("email") for y in yes]:
        return ""
    yes.append({"name": name, "email": sender, "date": uk_now().date().isoformat()})
    o["yes"] = yes
    target = int(o.get("target") or FREE_TARGET)
    if len(yes) >= target:
        o["active"] = False
        o["closed"] = uk_now().date().isoformat()
        brain.set("settings.free_offer", o)
        return (f"FREE OFFER FULL: {name} is yes number {len(yes)}. The free website offer is now closed and Vera is "
                "back to normal paid pricing. The 100: " + ", ".join(y["name"] for y in yes))
    brain.set("settings.free_offer", o)
    return f"FREE OFFER: {name} said yes ({len(yes)} of {target})"


# ---- the short cold emails (owner, 15 Dec 2026, approved 20:36: "do it", then "no test it") ------------------
# Off until the owner says go: brain settings.new_cold_emails = True switches Vera to them. Half the first emails get
# each subject, and the subject each lead got is kept (brain subject.<email>) so replies can be compared.
NEW_EMAILS_KEY = "settings.new_cold_emails"
SUBJECTS = ("{business}'s website", "quick idea for {business}")
SIGN = "Alfred, Kinetic Web Designs"
NEXT_IDEA = "a tap-to-call button so phone visitors can ring you in one tap"


def _short_name(p: dict) -> str:
    """The name a person would say: Google names carry keyword tails in another script or after a dash
    ("B.P. Floor จำหน่าย พร้อมติดตั้ง ...", "STONARTS.D - India's Largest Tiles Store")."""
    name = _base_name(p)
    latin = re.match(r"[\x00-\u024f\u2018-\u201f]+", name)
    if latin and latin.group(0).strip() and len(latin.group(0).strip()) < len(name):
        name = latin.group(0).strip()
    elif not (latin and latin.group(0).strip()):
        # 18 Dec 2026: "ร้านกล้องฟิล์ม UNIT Film Cameras" -> "UNIT Film Cameras" (a Thai prefix went into the subject)
        tail = re.search(r"[A-Za-z0-9][\x00-\u024f\u2018-\u201f]*$", name)
        if tail and len(re.findall(r"[A-Za-z]", tail.group(0))) >= 3:
            name = tail.group(0).strip()
    name = re.split(r"\s+[-|–—:]\s+", name)[0].strip(" ,.-|")
    # 18 Dec 2026: "GM Cleaning Services Company Nairobi. House, Office, Mattress, Sofa Set, ..." -> the part before the
    # keyword list, then without its town and a bare "Company" tail -> "GM Cleaning Services"
    if name.count(",") >= 2:
        name = re.split(r"\.\s+|,", name)[0].strip(" ,.") or name
        name = re.sub(r"\s+company(\s+\w+)?$", "", name, flags=re.I).strip() or name
    town = str(p.get("town") or "").strip()
    if town and name.lower().endswith(" " + town.lower()) and len(name) > len(town) + 3:
        cut = name[: -len(town) - 1].strip()
        if not re.search(r"\s(of|in|at|the|and|&|on|by|for)$", cut, re.I):
            name = cut
    name = re.sub(r"\s*\([^)]*\)\s*$", "", name).strip() or name  # "Swat Aircond (Store)" -> "Swat Aircond"
    # "Solex Motors Ltd, HQ (Head Office)" -> "Solex Motors" (16 Dec 2026: a branch tag after a comma held the email)
    name = re.sub(r",\s*(hq|head office|main (office|branch)|headquarters)\.?$", "", name, flags=re.I).strip() or name
    # "THE ISLAND GARAGE LTD" -> "The Island Garage" (16 Dec 2026: the first new email used the shouty company name)
    name = re.sub(r"(?<!&)(?<! and)[\s,]+(ltd|limited|llc|inc|plc|pvt|pty|sdn bhd|co)\.?$", "", name, flags=re.I).strip(" ,.")
    name = re.sub(r"\s*\((m|s|pte|pvt)\)$", "", name, flags=re.I).strip() or name  # "Gold House (M) Sdn Bhd" -> "Gold House"
    if name.isupper() and len(name) > 4:
        small = {"AND": "and", "OF": "of", "THE": "The"}
        name = " ".join(small.get(w) or (w if len(w) <= 3 or "." in w else w.capitalize()) for w in name.split())
    return name or _base_name(p)


def new_emails(brain) -> bool:
    return bool(brain is not None and brain.get(NEW_EMAILS_KEY, False))


def pick_subject(brain, to: str, name: str) -> str:
    """The A/B subject for this lead: the one it already has, or the one fewer leads have had so far."""
    key = f"subject.{(to or name).lower()}"
    had = brain.get(key) if brain is not None else None
    if had:
        return had
    counts = (brain.get("subject_ab.counts") if brain is not None else None) or {"A": 0, "B": 0}
    which = "A" if counts.get("A", 0) <= counts.get("B", 0) else "B"
    return SUBJECTS[0 if which == "A" else 1].format(business=name)


def note_subject(brain, to: str, subject: str) -> None:
    """After a first email goes: remember its subject, and which half (A or B) it was in."""
    if brain is None or not to:
        return
    key = f"subject.{to.lower()}"
    if brain.get(key):
        return
    brain.set(key, subject)
    counts = brain.get("subject_ab.counts") or {"A": 0, "B": 0}
    which = "B" if subject.lower().startswith("quick idea for") else "A"
    counts[which] = counts.get(which, 0) + 1
    brain.set("subject_ab.counts", counts)


def _plan_price(p: dict | None, gbp: int = 20) -> str:
    """'£20' at home, '£20 (about $25)' abroad: the care plan price with its local equivalent (20 Dec 2026)."""
    cur = world.currency_of((p or {}).get("country") or world.HOME)
    local = world.local_price(gbp, cur)
    if local == f"£{gbp}":
        return local
    return f"£{gbp} ({local.split(' (')[0]})"


def _revamp_price(p: dict | None) -> str:
    """'£200' at home, '£200 (about $253)' abroad: the approved wording, from the real exchange rates."""
    cur = world.currency_of((p or {}).get("country") or world.HOME)
    local = world.local_price(REVAMP_GBP, cur)
    if local == f"£{REVAMP_GBP}":
        return local
    about = local.split(" (")[0]
    return f"£{REVAMP_GBP} ({about})"


def _noticed(p: dict, brain=None) -> str:
    """The one real thing we noticed about their website, said after "but", from our own check of it."""
    problem = (kf.biggest_problem(p).get("short") or "").strip()
    if not problem:
        extra = (brain.get(f"design.{p.get('id')}") if brain is not None else None) or {}
        found = [a for a, _ in extra.get("fixes") or []]
        problem = plain(found[0]) if found and p.get("website") else ""
    if not problem:
        return ("your website doesn't show that off yet" if p.get("website") else
                "you don't have a website yet, so people who find you on Google can't see your work")
    problem = re.sub(r"^I had a look at your website \(([^)]+)\):\s*", r"on your website (\1), ", problem)
    problem = re.sub(r"\bgoogle\b", "Google", problem).rstrip(".")
    return problem[:1].lower() + problem[1:] if problem[:2] in ("Yo", "Th", "It") else problem


def _second_idea(p: dict) -> str:
    """A second real improvement for follow-up 2: the next problem our check found, or the tap-to-call idea (every
    concept page has a tap-to-call button on the first phone screen, so 'here's how it could look' is true)."""
    a = p.get("audit") or {}
    names = [x.get("problem", "") for x in a.get("problems") or []]
    first = kf.biggest_problem(p).get("key")
    for start, words, _brief, _label in kf.PLAIN:
        if start != first and any(n.startswith(start) for n in names):
            return f"your website {words}".replace("{year}", "")
    return NEXT_IDEA


def _who(p: dict | None, row: dict | None = None) -> str:
    return st.clean((row or {}).get("contact_name") or (p or {}).get("contact_name") or "", 40) or "there"


def _postal(p: dict | None) -> str:
    """US and Canadian law (CAN-SPAM, CASL) need our postal address in every sales email."""
    country = (p or {}).get("country") or world.HOME
    return "\n[your postal address]" if world.rules_of(world.country_code(country) or country) in ("us", "ca") else ""


def site_check_fact(p: dict, brain=None) -> str:
    """What Vera's editor reads as our website check: the real problem the email names (_noticed, from our own check)
    plus the pitch. 23 Dec 2026: busy, well-rated leads got only the pitch, so the editor held back true emails
    ("Google can't read the business details" ... "not supported by the site_check")."""
    gap = praise_and_gap(p, brain)[1]
    return f"Our check of their website found: {_noticed(p, brain)}. {gap}"


def first_email_v2(settings, p: dict, link: str, brain=None, to: str = "") -> tuple[str, str]:
    name = _short_name(p)
    rating, reviews = p.get("rating"), int(p.get("reviews") or 0)
    if new_company(p) and reviews < 25:
        hello = f"I saw you've just started {name}. All the best with it, but {_noticed(p, brain)}."
    elif rating and reviews >= 25:
        hello = (f"I came across {name} on Google. {float(rating):.1f}★ from {reviews:,} reviews is great, but "
                 f"{_noticed(p, brain)}.")
    else:
        hello = f"I came across {name} on Google. Your customers clearly rate you, but {_noticed(p, brain)}."
    body = (f"Hi {_who(p)},\n\n{hello}\n\n"
            f"So I made a new version of your homepage to show what it could look like:\n{link}\n\n"
            f"If you like it, we can make it live for {_revamp_price(p)}, then look after it from {_plan_price(p)} a month. "
            "No contract, cancel any time.\n\nWorth a look?\n\n"
            f"{SIGN}{_postal(p)}\n\n{world.EMAIL_OPT_OUT}")
    return possessive(pick_subject(brain, to, name), name), possessive(body, name)


def follow_up_email_v2(settings, row: dict, link: str, brain=None) -> tuple[str, str] | None:
    """Weekend follow-ups 1 to 3 (the 3rd is the last), as a reply to the first email. None when they're done."""
    d = tracker.follow_up_draft(settings, {"business": row["name"], "channel": "email"})
    if d.get("stop"):
        return None
    step = int(row.get("messages") or 1)
    if step >= 4:
        return None
    p = (st.find_prospect(st.rows_of(settings, st.PROSPECTS), row.get("prospect") or row["name"]) or {}) \
        if settings is not None else {}
    p = {**p, "name": row["name"]}
    name = _short_name(p)
    who = _who(p, row)
    first = (brain.get(f"subject.{(row.get('email') or '').lower()}") if brain is not None else None) or f"{name}'s website"
    subject = first if first.lower().startswith("re:") else f"Re: {first}"
    price = _revamp_price(p)
    if step == 1:
        body = (f"Hi {who}, did you get a chance to see the homepage I made for {name}?\n{link}\n\n"
                f"Happy to change anything on it: colours, photos, wording. Making it live is {price}.")
    elif step == 2:
        body = (f"Hi {who}, one more idea: {_second_idea(p)}. Here's how it could look:\n{link}\n\n"
                f"Still {price} to make it live. Should I keep it up for you?")
    else:
        body = (f"Hi {who}, I'll take your page down soon so I don't keep filling your inbox. If you'd like it, just "
                f"reply \"yes\" and it's yours for {price}.\n\nEither way, all the best with {name}.")
    body += f"\n\n{SIGN}{_postal(p)}\n\n{world.EMAIL_OPT_OUT}"
    return possessive(subject, name), possessive(body, name)


V2_MUST = [("Alfred", "Alfred's signature"), ("Reply STOP", "the opt-out line"), (f"£{REVAMP_GBP}", "the £200 price")]


def rule_check_v2(subject: str, body: str, link: str, first: bool, name: str = "") -> list[str]:
    """Vera's checks for the short emails: the same never-list, spam checks and link check; the must-haves are the
    signature, the opt-out, the £200 price and (first email) the concept link."""
    problems = [why for text, why in V2_MUST if text.lower() not in body.lower()]
    problems += [why for rx, why in NEVER if rx.search(body) or rx.search(subject)]
    if re.search(r"\bfree\b", f"{subject}\n{body}", re.I):
        problems.append("the word free")
    # 20 Dec 2026: only the first email must carry the link; the 3rd (last) follow-up is written without it
    if first and link and link not in body:
        problems.append("the mock-up link is missing")
    if not subject or len(subject) > 120:
        problems.append("a missing or overlong subject")
    if len(body) > 1500:
        problems.append("it's too long for the short email")
    return problems + spam_problems(subject, body, name)
