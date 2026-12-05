"""New UK companies: a lead source for Hawk (owner's idea, 5 Dec 2026: "every day, find businesses newly incorporated on
Companies House in our target trades, find their contact details, and feed them into the existing pipeline").

Once each weekday morning Hawk reads the free public Companies House advanced search for ACTIVE companies incorporated
in the last 14 days in our customers' trades (by SIC code), skips holding, shell and dormant companies, and looks each
new one up on Google Places (the key Hawk already uses) for its website, then reads its email off that website.

- an email on their own domain (or their own Gmail and the like): a prospect Vera may email, through all her usual checks,
  limits and trade mix. It is pre-marked as a limited company (brain ch.<id> = company number), so the UK PECR check
  passes even when the trading name doesn't say Ltd.
- only an Instagram account: a prospect for the owner's Instagram DM list (sole_traders, marked dm_only).
- nothing: skipped. Nothing is ever taken from the registered office (often an accountant or a formation agent), and
  directors' names are never read, so no email can greet a director or go to their accountant.

Polite to Companies House: a few page reads a run, the same User-Agent and 502 retries as Vera's Ltd check, a pause
between reads.
"""

import asyncio
import csv
import html
import io
import re
from datetime import date, datetime, timedelta

import kinetic_find as kf
import kinetic_store as st
from hq import outbox

SOURCE = "companies_house_new"
SEARCH = outbox.CH + "/advanced-search/get-results"
DAYS = 14             # incorporated in the last two weeks
GROUPS_PER_RUN = 4    # (kept for settings that name it) see CORE_CODES / ROTATE_PER_RUN
# The search's SIC box takes ONE code ("43210,43220" is refused: "Enter a valid SIC code"; checked live 5 Dec 2026),
# so each code is its own read. The codes our customers mostly file under are read every run; the rest take turns.
CORE_CODES = ["43210", "43220", "43341", "43910", "43999", "81210", "81221", "96020", "96040", "56102"]
ROTATE_PER_RUN = 4    # other codes read each run, taking turns
PER_DAY = 20          # new companies looked up on Google Places a day (settings.new_companies_per_day); each costs a call
PAUSE = 4             # seconds between Companies House reads
SEEN_KEEP = 5000      # company numbers remembered as already looked up
# Brand-new companies are mostly not on Google yet, so one with nothing found is looked up again later.
RECHECK_DAYS = [21, 21]  # again 3 weeks after the first look, then 3 weeks after that (6 weeks), then dropped
RECHECK_SHARE = 2        # at most 1/RECHECK_SHARE of the day's lookups go to re-checks; new companies get the rest
RECHECK_KEEP = 3000      # companies waiting for a re-check

# The searches, each one SIC group with the kind a company in it is filed under when its row shows no SIC code.
# SIC 2007 codes. 41100 (development of building projects) is left out: property developers, not trades.
GROUPS = [
    ("trades", "builder", ["41201", "41202", "42110", "42120", "42130", "42210", "42220", "42910", "42990", "43110",
                           "43120", "43130", "43210", "43220", "43290", "43310", "43320", "43330", "43341", "43342",
                           "43390", "43910", "43991", "43999"]),
    ("cleaning", "cleaning company", ["81210", "81221", "81222", "81223", "81229", "81291", "81299", "81300"]),
    ("hair and beauty", "hair and beauty salon", ["96020", "96040"]),
    ("food", "restaurant", ["56101", "56102", "56103", "56210", "56290", "56301", "56302"]),
    ("shops", "shop", ["47110", "47190", "47210", "47220", "47230", "47240", "47250", "47260", "47290", "47410",
                       "47421", "47430", "47510", "47520", "47530", "47540", "47591", "47599", "47610", "47620",
                       "47630", "47640", "47650", "47710", "47721", "47722", "47741", "47749", "47750", "47760",
                       "47770", "47781", "47782", "47789", "47791", "47799", "47810", "47820", "47890", "47910",
                       "47990"]),
    ("garages", "car repair garage", ["45200"]),
    ("fitness", "gym", ["85510", "93130"]),
    ("stays", "guest house", ["55100", "55201", "55202", "55209", "55300", "55900"]),
]
# Kinds worded so outbox.trade_group and the mock-up maker file them under the right trade.
SIC_KIND = {
    "43210": "electrician", "43220": "plumber and heating engineer", "43290": "heating and insulation installer",
    "43310": "plasterer", "43320": "joiner", "43330": "floor and wall tiler", "43341": "painter and decorator",
    "43342": "glazier", "43390": "builder", "43910": "roofer", "43991": "scaffolder", "43999": "builder",
    "43110": "demolition contractor", "43120": "groundworks contractor", "43130": "contractor",
    "41201": "builder", "41202": "builder",
    "81210": "cleaning company", "81221": "window cleaning company", "81222": "specialist cleaning company",
    "81223": "chimney cleaning company", "81229": "cleaning company", "81291": "pest control",
    "81299": "cleaning company", "81300": "landscaper",
    "96020": "hair and beauty salon", "96040": "beauty spa", "85510": "fitness coach", "93130": "gym",
    "56101": "restaurant", "56102": "cafe", "56103": "takeaway", "56210": "event caterer", "56290": "caterer",
    "56301": "bar", "56302": "pub",
    "47220": "butcher shop", "47240": "bakery", "47710": "clothing boutique", "47760": "florist", "47770": "jeweller",
    "45200": "car repair garage",
    "55100": "boutique hotel", "55201": "holiday cottage", "55202": "hostel", "55209": "holiday let",
    "55300": "campsite", "55900": "guest house",
}
PREFIX_KIND = (("42", "contractor"), ("43", "builder"), ("47", "shop"), ("55", "guest house"), ("56", "restaurant"))
OURS = {c for _, _, codes in GROUPS for c in codes}
ALL_CODES = [c for _, _, codes in GROUPS for c in codes]
KIND_OF_CODE = {c: kind for _, kind, codes in GROUPS for c in codes}
SHELL_SIC = {"64209", "68209", "70100", "99999", "74990"}  # holding, letting own property, head office, dormant, other
SHELL_NAME = re.compile(r"\b(holdings?|investments?|properties|property holdings|ventures|group|capital)\b", re.I)
# A registered office at a formation agent or an accountant: the town there says nothing about where they trade
AGENT_ADDRESS = re.compile(r"kemp house|160 city road|wenlock road|shelton street|old gloucester street|"
                           r"66 paul street|\bc/o\b|care of|accountan|chartered|formations?\b|company secretar|registered office|"
                           r"virtual office|mail ?box|\bp\.?o\.? box", re.I)
AGENT_NAME = re.compile(r"accountan|bookkeep|chartered|formations?\b|company secretar|tax advis|payroll|"
                        r"virtual office|business centre|registered office", re.I)
POSTCODE = re.compile(r"\b[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}\b", re.I)
NOT_TOWN = re.compile(r"^(united kingdom|uk|england|wales|scotland|northern ireland|great britain|"
                      r"greater london|greater manchester|west midlands|merseyside|tyne and wear|.*shire|"
                      r"(west|south|north|east) (yorkshire|sussex|lothian)|kent|essex|surrey|cornwall|devon|norfolk|"
                      r"suffolk|cumbria|middlesex|county \w+)$", re.I)
MONTHS = {m: i for i, m in enumerate(("january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"), 1)}
DATE_WORDS = re.compile(r"\b(\d{1,2}) (" + "|".join(MONTHS) + r") (\d{4})\b", re.I)
DATE_NUMS = re.compile(r"\b(\d{2})/(\d{2})/(\d{4})\b")
# The live page writes the link unquoted (href=/company/17594513), so quotes are optional (5 Dec 2026)
COMPANY_LINK = re.compile(r'<a\b[^>]*href=["\']?/company/([A-Z0-9]{8})["\']?(?=[\s>])[^>]*>(.*?)</a>', re.S | re.I)
HIDDEN = re.compile(r'<span[^>]*govuk-visually-hidden[^>]*>.*?</span>', re.S | re.I)  # "(link opens a new window)"
BREAKS = re.compile(r"<br\s*/?>|</(?:td|th|p|div|li|dd|dt|span|h\d)>", re.I)


# ---- reading the results -----------------------------------------------------------------------------

def _text(fragment: str) -> list[str]:
    """The visible lines of an HTML fragment."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", BREAKS.sub("\n", fragment)))
    return [re.sub(r"\s+", " ", line).strip() for line in text.split("\n") if line.strip()]


def _date(text: str) -> str:
    m = DATE_WORDS.search(text)
    if m:
        return date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1))).isoformat()
    m = DATE_NUMS.search(text)
    if m:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1))).isoformat()
    m = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", text)
    return m.group(0) if m else ""


def _status(text: str) -> str:
    m = re.search(r"\b(active|dissolved|liquidation|administration|receivership|converted|closed|removed)\b", text, re.I)
    return m.group(1).lower() if m else ""


def parse_results(text: str) -> list[dict]:
    """The companies on an advanced-search results page: [{number, name, status, incorporated, sic, address}].
    Read defensively (the page's markup isn't promised): every link to /company/<number> starts a company, and what
    follows it up to the next one (or the end of its table row or list item) is its details. The CSV download, if
    that's what came back, is read too."""
    if text.lstrip().lower().startswith("company_name"):
        return parse_csv(text)
    text = HIDDEN.sub("", text)
    links = list(COMPANY_LINK.finditer(text))
    out, seen = [], set()
    for i, m in enumerate(links):
        number = m.group(1).upper()
        if number in seen:
            continue
        seen.add(number)
        block = text[m.end(): links[i + 1].start() if i + 1 < len(links) else len(text)]
        # a row or card ends the company; </li> only when there's no row: the live page lists each company's
        # details as several <li> lines (type, number, address, SIC), so the first </li> isn't the end (5 Dec 2026)
        end = re.search(r"</tr>|</article>", block, re.I) or re.search(r"</ul>", block, re.I) or \
            re.search(r"</li>", block, re.I)
        block = block[: end.start()] if end else block[:4000]
        lines = _text(block)
        joined = " | ".join(lines)
        sic_text = " ".join(x for x in lines if not POSTCODE.search(x))  # a postcode's digits are never a SIC code
        out.append({"number": number, "name": " ".join(_text(m.group(2))) or "",
                    "status": _status(joined), "incorporated": _date(joined),
                    "sic": list(dict.fromkeys(re.findall(r"(?<![\d/-])(\d{5})(?![\d/-])", sic_text))),
                    "address": next((x for x in lines if POSTCODE.search(x)), "")})
    return [c for c in out if c["name"]]


def parse_csv(text: str) -> list[dict]:
    out = []
    for row in csv.DictReader(io.StringIO(text)):
        row = {str(k or "").strip().lower(): str(v or "").strip() for k, v in row.items()}
        if not row.get("company_number") or not row.get("company_name"):
            continue
        out.append({"number": row["company_number"].upper(), "name": row["company_name"],
                    "status": row.get("company_status", "").lower(), "incorporated": _date(row.get("incorporation_date", "")),
                    "sic": re.findall(r"\b(\d{5})\b", row.get("nature_of_business", "") or row.get("sic_codes", "")),
                    "address": row.get("registered_office_address", "")})
    return out


# ---- which ones are ours ---------------------------------------------------------------------------------

def sic_kind(code: str) -> str:
    """The kind of business for one of our SIC codes; "" when the code isn't one of our customers' trades."""
    if code not in OURS:
        return ""
    return SIC_KIND.get(code) or next((k for pre, k in PREFIX_KIND if code.startswith(pre)), "business")


def shell(c: dict) -> bool:
    """A holding, shell or dormant company, or a name that says it isn't a trading business."""
    return bool(set(c.get("sic") or []) & SHELL_SIC) or bool(SHELL_NAME.search(c.get("name") or ""))


def ours(c: dict, default_kind: str = "", since: str = "") -> str:
    """The kind to file a new company under, or "" to skip it: not active, too old, a shell, or not in our trades.
    default_kind: for a row that shows no SIC code, the kind of the SIC group it was searched under."""
    if c.get("status") and c["status"] != "active":
        return ""
    if since and c.get("incorporated") and c["incorporated"] < since:
        return ""
    if shell(c):
        return ""
    kinds = [k for k in (sic_kind(code) for code in c.get("sic") or []) if k]
    if c.get("sic"):
        return kinds[0] if kinds else ""
    return default_kind


def town_of(address: str) -> str:
    """The town from a registered office ("Unit 3, 12 High Street, Leeds, West Yorkshire, LS1 1AA" -> "Leeds");
    "" for a formation agent's or accountant's address, which says nothing about where they trade."""
    if not address or AGENT_ADDRESS.search(address):
        return ""
    parts = [p.strip() for p in POSTCODE.sub("", address).split(",")]
    parts = [p for p in parts if p and not NOT_TOWN.match(p) and not re.search(r"\d", p)]
    return parts[-1].title() if parts else ""


def nice_name(name: str) -> str:
    """'ACME PLUMBING & HEATING LTD' -> 'Acme Plumbing & Heating Ltd'."""
    if name != name.upper():
        return name.strip()
    small = {"and", "of", "the", "in", "on", "at", "for", "by"}
    words = name.strip().split()
    return " ".join(w.lower() if i and w.lower() in small else
                    w if re.fullmatch(r"[A-Z]{1,2}|\w*\d\w*|[A-Z]&[A-Z]", w) else
                    w.capitalize() for i, w in enumerate(words)).replace("Ltd.", "Ltd")


def _words(name: str) -> list[str]:
    name = re.sub(r"\b(limited|ltd|the|uk)\b", " ", name.lower().replace("&", " and "))
    return re.findall(r"[a-z0-9]+", name)


def same_name(found: str, company: str) -> bool:
    """A Google listing is this company: the same name once Ltd, 'the' and punctuation are gone, or one is the other
    with words added at the end and at least two words in common ("Acme Plumbing" for "Acme Plumbing Services Ltd")."""
    a, b = _words(found), _words(company)
    if not a or not b:
        return False
    short, long_ = sorted((a, b), key=len)
    if a == b or "".join(a) == "".join(b):
        return True
    # one is the other with only generic words added ("Acme Plumbing" / "Acme Plumbing Services Ltd"); not with
    # words that name somewhere or something else ("Cleaning Solutions UK" / "Cleaning Solutions North West")
    extra = long_[len(short):]
    return len(short) >= 2 and long_[:len(short)] == short and all(w in GENERIC_WORDS for w in extra)


def exact_name(found: str, company: str) -> bool:
    a, b = _words(found), _words(company)
    return bool(a) and (a == b or "".join(a) == "".join(b))


GENERIC_WORDS = {"services", "service", "solutions", "and", "co", "company", "group", "contractors", "contracting",
                 "specialists", "specialist", "trading", "enterprises", "plc", "llp"}


def known(rows: list[dict], c: dict) -> dict | None:
    """The prospect we already have for this company: by company number, else by name."""
    key = outbox._norm(c["name"])
    return next((r for r in rows if r.get("company_number") == c["number"]), None) or \
        next((r for r in rows if key and outbox._norm(outbox._base_name(r)) == key), None)


# ---- reading Companies House -------------------------------------------------------------------------------

def search_params(codes: list[str], today: date, page: int = 1) -> dict:
    """The advanced search's query: active companies incorporated in the last DAYS days with these SIC codes. The
    dates go both as dd/mm/yyyy and as the form's day, month and year boxes, so either way of reading them works."""
    start = today - timedelta(days=DAYS)
    params = {"status": "active", "sicCodes": codes[0] if len(codes) == 1 else ",".join(codes),
              "incorporationFromDate": start.strftime("%d/%m/%Y"), "incorporationToDate": today.strftime("%d/%m/%Y")}
    for side, d in (("From", start), ("To", today)):
        params.update({f"incorporation{side}Day": d.day, f"incorporation{side}Month": d.month,
                       f"incorporation{side}Year": d.year})
    if page > 1:
        params["page"] = page
    return params


async def fetch(http, codes: list[str], today: date, page: int = 1) -> list[dict]:
    r = None
    for attempt in range(3):  # the public search often answers 502 when busy
        r = await http.get(SEARCH, params=search_params(codes, today, page), headers=outbox.UA, timeout=30)
        if r.status_code != 502:
            break
        await asyncio.sleep(4 * (attempt + 1))
    r.raise_for_status()
    return parse_results(r.text)


# ---- contact details -----------------------------------------------------------------------------------------

NO_LOOKUP = object()  # Google Places couldn't be asked (no key, the call limit reached, an error): try another day


async def places_lookup(settings, http, name: str, town: str):
    """The company's own Google listing as a prospect dict, None when Google doesn't list it, or NO_LOOKUP. Same key,
    field mask and call limit as Hawk's searches; the key goes only in the header."""
    if not getattr(settings, "google_places_key", "") or kf.places_used["calls"] >= settings.places_max_calls:
        return NO_LOOKUP
    kf.places_used["calls"] += 1
    headers = {"X-Goog-Api-Key": settings.google_places_key, "X-Goog-FieldMask": kf.PLACES_FIELDS,
               "Content-Type": "application/json"}
    trading = re.sub(r"\s+(ltd|limited)\.?$", "", outbox._base_name({"name": name}), flags=re.I)  # as Google shows it
    query = f"{trading} {town or 'UK'}"
    try:
        r = await http.post(kf.PLACES, json={"textQuery": query, "pageSize": 5, "regionCode": "GB"},
                            headers=headers, timeout=20)
        places = r.json().get("places") or [] if r.status_code == 200 else None
    except Exception:
        places = None
    if places is None:
        return NO_LOOKUP
    for x in places:
        b = kf.business_of_place(x, town, "GB") if isinstance(x, dict) else None
        # no town to check against (a formation agent's address): only the exact same name will do (5 Dec 2026)
        if not b or not (same_name(b["name"], name) if town else exact_name(b["name"], name)) or \
                AGENT_NAME.search(f"{b['name']} {b['kind']}"):
            continue  # someone else, or the accountant or formation agent at their registered office
        if b.get("address") and not POSTCODE.search(b["address"]):
            continue  # not a UK address
        if town and b.get("address") and town.lower() not in b["address"].lower():
            continue  # same name, another town: likely a different business (5 Dec 2026: Dudley company, Bristol listing)
        return b
    return None


def own_email(emails: list[str], website: str) -> str:
    """An address on the business's own domain, or their own free mailbox (Gmail and the like); never one on
    someone else's domain (their web designer's, accountant's or formation agent's)."""
    host = st.domain(website)
    for e in (x.strip().lower() for x in emails):
        if not outbox.good_address(e):
            continue
        d = e.split("@")[1]
        if (host and (d == host or d.endswith("." + host) or host.endswith("." + d))) or d in outbox.FREE_MAIL:
            if not AGENT_NAME.search(e):
                return e
    return ""


async def contact_of(ctx, c: dict, kind: str):
    """The prospect for one new company, with its contact details, or None (nothing found) or NO_LOOKUP."""
    name, town = nice_name(c["name"]), town_of(c.get("address") or "")
    found = await places_lookup(ctx.settings, ctx.http, name, town)
    if found is None or found is NO_LOOKUP:
        return found
    p = {**found, "kind": kind, "country": "GB", "town": town or _town_from_places(found.get("address", "")),
         "source": SOURCE, "incorporated": c.get("incorporated") or "", "company_number": c["number"],
         "company_name": name, "sic": c.get("sic") or []}
    if not same_name(p["name"], name):
        p["name"] = name
    email = ""
    if p.get("website"):
        try:
            audit = await asyncio.wait_for(kf.audit_url(ctx.http, p["website"]), 45)
        except Exception:
            audit = None
        if audit and audit.get("grade") != "down":
            p["audit"] = audit
            email = own_email(audit.get("emails") or [], p["website"])
            if not email:
                try:
                    email = own_email(await asyncio.wait_for(outbox.site_emails(ctx.http, audit.get("url") or p["website"]),
                                                             60), p["website"])
                except Exception:
                    email = ""
    if email:
        p["email"] = email
        return p
    handle = str(p.get("instagram") or "")
    if not handle and p.get("website"):
        try:
            handle = await outbox.instagram_handle(ctx.http, p)
        except Exception:
            handle = ""
    if m := outbox.IG_LINK.search(handle):
        handle = m.group(1)
    handle = handle.lstrip("@").rstrip(".")
    if handle and outbox.same_business(handle, handle, name):
        p["instagram"] = handle
        p["dm_only"] = True  # no email of their own: the owner's Instagram DM list, not Vera
        return p
    return None


def _town_from_places(address: str) -> str:
    parts = [x.strip() for x in address.split(",")]
    for x in reversed(parts):
        x = POSTCODE.sub("", x).strip()
        if x and not NOT_TOWN.match(x) and not re.search(r"\d", x):
            return x
    return ""


# ---- storing --------------------------------------------------------------------------------------------------

def store(settings, brain, found: list[dict]) -> list[dict]:
    """Add the new companies as prospects (the same rows Hawk's finder makes) and pre-mark each as a limited company
    (ch.<id> = company number), so Vera's UK PECR check passes."""
    if not found:
        return []
    rows = kf.merge(settings, found)
    for p in rows:
        if p.get("company_number"):
            brain.set(f"ch.{p['id']}", p["company_number"])
    return rows


def _seen(brain) -> list[str]:
    return list(brain.get("new_companies.seen") or [])


def _remember(brain, numbers: list[str]) -> None:
    if numbers:
        brain.set("new_companies.seen", (_seen(brain) + numbers)[-SEEN_KEEP:])


def _rechecks(brain) -> list[dict]:
    return [r for r in (brain.get("new_companies.recheck") or []) if isinstance(r, dict) and r.get("number")]


def _schedule(waiting: list[dict], c: dict, kind: str, today: date, tries: int) -> None:
    """Put a company with nothing found back on the list for another look, or drop it after its last one."""
    if tries >= len(RECHECK_DAYS):
        return
    waiting.append({"number": c["number"], "name": c.get("name", ""), "address": c.get("address", ""),
                    "incorporated": c.get("incorporated", ""), "sic": c.get("sic") or [], "kind": kind,
                    "tries": tries, "due": (today + timedelta(days=RECHECK_DAYS[tries])).isoformat()})


async def run(ctx, today: date | None = None) -> tuple[int, int]:
    """One morning's run: (new companies found in our trades, how many had contact details and were stored)."""
    s, b = ctx.settings, ctx.brain
    today = today or outbox.uk_now().date()
    since = (today - timedelta(days=DAYS)).isoformat()
    turn = int(b.get("new_companies.turn") or 0)
    others = [c for c in ALL_CODES if c not in CORE_CODES]
    rotate = [others[(turn + i) % len(others)] for i in range(min(ROTATE_PER_RUN, len(others)))] if others else []
    b.set("new_companies.turn", turn + len(rotate))
    rows = st.rows_of(s, st.PROSPECTS)
    seen = set(_seen(b))
    fresh, read = [], 0
    for code in CORE_CODES + rotate:
        default_kind = sic_kind(code) or KIND_OF_CODE.get(code, "")
        page = int(b.get(f"new_companies.page.{code}") or 1)
        if read:
            await asyncio.sleep(PAUSE)
        read += 1
        try:
            got = await fetch(ctx.http, [code], today, page)
        except Exception as e:
            b.log("scout", f"Companies House didn't answer the SIC {code} search: {e}"[:200], "warn")
            continue
        new_here = 0
        for c in got:
            kind = ours(c, default_kind, since)
            if not kind or c["number"] in seen or known(rows, c):
                continue
            seen.add(c["number"])
            fresh.append((c, kind))
            new_here += 1
        # a page with new companies on it: read the next page next time; none: back to the newest
        b.set(f"new_companies.page.{code}", page + 1 if new_here and len(got) >= 10 else 1)
    fresh.sort(key=lambda ck: ck[0].get("incorporated") or "", reverse=True)
    mixed = outbox.mix_trades([{"kind": k, "_c": c} for c, k in fresh])
    limit = int(b.get("settings.new_companies_per_day") or PER_DAY)
    # companies looked up before with nothing found, whose next look is due (oldest due first)
    waiting = _rechecks(b)
    due = sorted((r for r in waiting if str(r.get("due") or "") <= today.isoformat()), key=lambda r: r["due"])
    due = [r for r in due if not known(rows, r)]
    again = due[:max(limit // RECHECK_SHARE, limit - len(mixed))]
    due_numbers = {r["number"] for r in due}
    waiting = [r for r in waiting if r["number"] not in due_numbers]
    waiting += [r for r in due[len(again):]]  # due but not reached today: kept for the next run
    todo = [(r, r.get("kind") or "", int(r.get("tries") or 0) + 1) for r in again] + \
           [(item["_c"], item["kind"], 0) for item in mixed[:max(0, limit - len(again))]]
    found, looked = [], []
    for c, kind, tries in todo:
        p = await contact_of(ctx, c, kind)
        if p is NO_LOOKUP:
            if tries:
                waiting.append(next(r for r in again if r["number"] == c["number"]))
            continue  # not remembered: it's looked up on another day
        if not tries:
            looked.append(c["number"])
        if p and not known(rows, {"number": c["number"], "name": p["name"]}) and \
                not any(r.get("google") and r.get("google") == p.get("google") for r in rows):
            found.append(p)
        elif not p:
            _schedule(waiting, c, kind, today, tries)
    _remember(b, looked)
    b.set("new_companies.recheck", waiting[-RECHECK_KEEP:])
    stored = store(s, b, found)
    return len(fresh), len(stored)
