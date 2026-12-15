"""Hawk's three assistant hunters (owner, 5 Dec 2026: "give hawk 3 assistants to help, will work faster, giving them
major capabilities that will help him"). They run alongside Hawk in each of his runs, each on leads already on the
prospect list, so Hawk keeps searching new cities and trades while they make the leads he found usable:

- Kite, Email Digger: email leads (Vera's candidates, so never Australia, and UK only when it's a limited company)
  with a website but no email yet. Digs the home page, contact/about/footer pages (privacy, terms, team) and the usual
  /contact and /about addresses, mailto links, Cloudflare-hidden and "name [at] site [dot] com" addresses, HTML-entity
  addresses, and the business's public Facebook "About" page. Keeps only an address on the business's own domain or
  their own free mailbox (new_companies.own_email), never an inbox we already emailed, and only when the domain can
  receive mail (outbox.address_problem: a free public DNS lookup). Found addresses go where Vera looks (email.<id>),
  so the lead is hers at her next run, through all her usual checks, limits and trade mix.
- Falcon, Site Auditor: audits email leads' websites that haven't been checked yet, four at a time, with the same
  audit and 45-second limit Vera uses, trades first like Vera's free offer. Results go where Vera looks (audit.<id>),
  so many more leads get a grade and a named problem, and the weak ones qualify for the free rebuild offer.
- Owl, Instagram Scout: the Instagram DM leads (sole traders and no-website leads). Finds their @name (their Google
  listing's Instagram link, else their website), checks with a free page read that the account has posted in the
  last six months where Instagram shows it, then that it's a live profile that belongs to the business (the same
  check Blade uses). Active accounts are saved for Blade's DM list (ig.handle.<id>); dead ones are marked
  (ig.none.<id>, ig.dead.<handle>) so they are never DM'd. Accounts we already DM'd are left alone.

Everything is free: plain page reads and a public DNS lookup, no paid API and no new key. Each assistant does a set
number of leads a run (settings.<name>_per_run) and can be switched off on its own (settings.hawk_assistant.<name>)
or all together (settings.hawk_assistants).
"""

import asyncio
import html as htmllib
import re
import time
from urllib.parse import urljoin, urlparse

import kinetic_find as kf
from hq import outbox

# Owner, 10 Dec 2026: Bark is left; its scanner Vale joins Hawk as a second Email Digger beside Kite (same digging,
# different leads: each lead is marked tried before it's dug, so the two never dig the same site).
ASSISTANTS = ("Kite", "Vale", "Falcon", "Owl")  # Hawk leads; Kite, Vale, Falcon and Owl are his assistant hunters
PER_RUN = {"kite": 8, "vale": 8, "falcon": 12, "owl": 4}     # leads each one works on a run (settings.<name>_per_run)
MAX_PER_RUN = {"kite": 25, "vale": 25, "falcon": 40, "owl": 12}
FALCON_AT_ONCE = 4         # websites Falcon audits at the same time
AUDIT_SECONDS = 45         # the same limit Vera gives an audit
KITE_PAGES = 7             # pages Kite reads per lead, Facebook included
KITE_SECONDS = 75          # all of one lead's pages
OWL_SECONDS = 120          # one lead: the @name, the activity read and the profile check
ACTIVE_DAYS = 183          # "posted in the last ~6 months"
NO_EMAIL = "no email address found"
PAGE_BYTES = 1_500_000
HEAD = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}


def enabled(b, key: str) -> bool:
    """settings.hawk_assistants (all three, default on) and settings.hawk_assistant.<key> (each one, default on)."""
    return bool(b.get("settings.hawk_assistants", True)) and bool(b.get(f"settings.hawk_assistant.{key}", True))


def per_run(b, key: str) -> int:
    asked = b.get(f"settings.{key}_per_run")
    try:
        n = PER_RUN[key] if asked in (None, "") else int(asked)
    except (TypeError, ValueError):
        n = PER_RUN[key]
    return max(0, min(MAX_PER_RUN[key], n))


async def page(http, url: str) -> tuple[str, str]:
    """(final address, text) of one public page; raises on any trouble. Re-checked as public after every redirect."""
    import design_extract
    final, kind, text = await design_extract.fetch(http, url, PAGE_BYTES)
    if kind and "html" not in kind and "text" not in kind:
        raise ValueError("not a web page")
    return final, text


# ---------------------------------------------------------------- Kite, Email Digger

KITE_LINK = re.compile(r'href=["\']([^"\'#]*(?:contact|about|get-in-touch|enquir|find-us|privacy|terms|legal|'
                       r'impressum|imprint|team|meet-us|our-story|book)[^"\'#]*)["\']', re.I)
COMMON_PATHS = ("/contact", "/contact-us", "/about", "/about-us")
FB_LINK = re.compile(r"(?:facebook|fb)\.com/(?!sharer|share|dialog|plugins|tr\b|events|groups|photo|watch)"
                     r"([A-Za-z0-9.\-]{3,80})", re.I)
# 15 Dec 2026: spaces are capped at 3 ({0,3}): with open-ended \s* runs a page with a long stretch of spaces took
# minutes, holding HQ frozen (the same for POSTS and outbox.emails_in)
WORDY_AT = re.compile(r"\s{0,3}[\[({]?\s{0,3}\b(?:at)\b\s{0,3}[\])}]?\s{0,3}"
                      r"(?=[a-z0-9-]+\s{0,3}[\[({]?\s{0,3}(?:dot|\.)\b)", re.I)
WORDY_DOT = re.compile(r"\s{0,3}[\[({]?\s{0,3}\bdot\b\s{0,3}[\])}]?\s{0,3}", re.I)


def page_emails(text: str) -> list[str]:
    """Every address on a page, hidden ones too: mailto links, Cloudflare's, HTML entities (&#64;), and words
    ("hello at shop dot co dot uk", "hello [at] shop [dot] com")."""
    plain = htmllib.unescape(text)
    found = outbox.emails_in(text) + outbox.emails_in(plain)
    visible = re.sub(r"<[^>]+>", " ", plain)
    worded = WORDY_DOT.sub(".", WORDY_AT.sub("@", visible))
    found += outbox.TEXT_EMAIL.findall(worded)
    return list(dict.fromkeys(e.strip(" .").lower() for e in found if e))


def facebook_page(p: dict, pages: list[str]) -> str:
    """The business's Facebook page name: their Google listing's Facebook link, else one on their website."""
    for text in [str(p.get("facebook") or "")] + pages:
        m = FB_LINK.search(text)
        if m and m.group(1).lower() not in ("home.php", "profile.php", "pages", "people"):
            return m.group(1).rstrip("./")
    return ""


async def dig(http, p: dict) -> list[str]:
    """The addresses Kite can find for one lead, own-domain ones looked for first. Stops as soon as one turns up."""
    from hq import new_companies
    site = p["website"]
    final, home = await page(http, site)
    found, texts, host, reads = page_emails(home), [home], urlparse(final).netloc, 1
    if new_companies.own_email(found, site):
        return found
    links = [urljoin(final, h) for h in KITE_LINK.findall(home)] + [urljoin(final, x) for x in COMMON_PATHS]
    links = [u for u in dict.fromkeys(links) if urlparse(u).netloc == host and u.rstrip("/") != final.rstrip("/")]
    links.sort(key=lambda u: (not re.search(r"contact|enquir|get-in-touch", u, re.I),
                              not re.search(r"about|team|story", u, re.I), len(u)))
    for u in links:
        if reads >= KITE_PAGES - 1:  # one read kept for Facebook
            break
        reads += 1
        try:
            _, text = await page(http, u)
        except Exception:
            continue
        texts.append(text)
        found += page_emails(text)
        if new_companies.own_email(found, site):
            return found
    fb = facebook_page(p, texts)
    if fb:  # their public "About" page: often the only place a small business puts its address
        try:
            _, text = await page(http, f"https://www.facebook.com/{fb}/about")
            found += page_emails(text)
        except Exception:
            pass
    return list(dict.fromkeys(found))


async def kite(ctx, limit: int) -> dict:
    """Kite's run: email leads with a website but no email yet. Returns {"looked", "found", "names"}."""
    from hq import new_companies
    s, b = ctx.settings, ctx.brain
    looked, found, names = 0, 0, []
    for p in outbox.candidates(s, outbox.limited_companies(b)):
        if looked >= limit:
            break
        await asyncio.sleep(0)  # 15 Dec 2026: hundreds of leads are skipped before one is dug; let HQ answer meanwhile
        pid, site = p["id"], p.get("website") or ""
        skip = b.get(f"skip.{pid}")
        if not site or b.get(f"email.{pid}") or b.get(f"kite.tried.{pid}") or (skip and skip != NO_EMAIL) or \
                outbox.good_address(p.get("email") or ""):
            continue
        audit = p.get("audit") or b.get(f"audit.{pid}") or {}
        if audit.get("grade") == "down":  # a dead site: not a business we email
            continue
        looked += 1
        b.set(f"kite.tried.{pid}", time.strftime("%Y-%m-%d"))  # one dig per lead: never the same site twice
        try:
            emails = await asyncio.wait_for(dig(ctx.http, p), KITE_SECONDS)
        except Exception:
            continue
        addr = new_companies.own_email(emails, site)
        if not addr or outbox.already_emailed(s, addr) or outbox.blocked(s, addr, p["name"]):
            continue
        if await asyncio.to_thread(outbox.address_problem, addr):  # the domain can't take mail
            continue
        b.set(f"email.{pid}", addr)
        if skip == NO_EMAIL:
            b.set(f"skip.{pid}", None)  # Vera dropped it for having no email: it's hers again
        found += 1
        names.append(p["name"])
    return {"looked": looked, "found": found, "names": names}


# ---------------------------------------------------------------- Falcon, Site Auditor

def _trade_first(rows: list[dict]) -> list[dict]:
    trades = dict(outbox.TRADE_GROUPS)["trades"]
    return sorted(rows, key=lambda p: not re.search(trades, f"{p.get('kind', '')} {p.get('name', '')}", re.I))


async def falcon(ctx, limit: int) -> dict:
    """Falcon's run: email leads whose websites haven't been audited, FALCON_AT_ONCE at a time.
    Returns {"audited", "weak", "failed"}."""
    s, b = ctx.settings, ctx.brain
    todo, domains = [], set()
    for p in _trade_first(outbox.candidates(s, outbox.limited_companies(b))):
        if len(todo) >= limit:
            break
        pid, site = p["id"], p.get("website") or ""
        if not site or kf.social_only(p) or p.get("audit") or b.get(f"audit.{pid}") or b.get(f"skip.{pid}") or \
                b.get(f"strong_site.{pid}") or (b.get(f"audit_failed.{pid}") or 0) >= 2:
            continue
        d = kf.st.domain(site)
        if d in domains:  # branches sharing one website: audited once
            continue
        domains.add(d)
        todo.append(p)
    gate = asyncio.Semaphore(FALCON_AT_ONCE)

    async def one(p) -> str:
        async with gate:
            try:
                a = await asyncio.wait_for(kf.audit_url(ctx.http, p["website"]), AUDIT_SECONDS)
            except Exception:  # a site that won't load is tried once more later, then left (as Vera does)
                b.set(f"audit_failed.{p['id']}", (b.get(f"audit_failed.{p['id']}") or 0) + 1)
                return "failed"
            b.set(f"audit.{p['id']}", a)
            return "weak" if outbox.weak_site({**p, "audit": a}) else "ok"

    done = await asyncio.gather(*(one(p) for p in todo))
    return {"audited": sum(x != "failed" for x in done), "weak": done.count("weak"), "failed": done.count("failed")}


# ---------------------------------------------------------------- Owl, Instagram Scout

TAKEN_AT = re.compile(r'"taken_at(?:_timestamp)?"\s*:\s*(\d{9,11})')
POSTS = re.compile(r'(?<![\d.,])([\d.,]{1,15})\s*([KkMm]?)\s+Posts\b')  # one try per number, not per digit


def handle_of(text: str) -> str:
    """The @name in an Instagram link or a bare @name; "" for a post, reel or other non-profile link."""
    text = str(text or "").strip()
    m = outbox.IG_LINK.search(text)
    name = m.group(1) if m else text.lstrip("@") if re.fullmatch(r"@?[A-Za-z0-9_.]{2,30}", text) else ""
    name = name.rstrip(".")
    return "" if name.lower() in outbox.IG_NOT_A_NAME else name


async def instagram_recent(http, handle: str, now: float | None = None) -> bool | None:
    """True when the account's public page shows a post in the last ACTIVE_DAYS, False when it shows no posts at all
    or only older ones, None when Instagram doesn't show it (a log-in wall, no answer): then it isn't held against them."""
    now = now or time.time()
    try:
        final, text = await page(http, f"https://www.instagram.com/{handle}/")
    except Exception:
        return None
    if "/accounts/login" in final:
        return None
    stamps = [int(x) for x in TAKEN_AT.findall(text)]
    if stamps:
        return max(stamps) >= now - ACTIVE_DAYS * 86400
    m = POSTS.search(htmllib.unescape(text))
    if m and m.group(1).replace(",", "").replace(".", "") == "0" and not m.group(2):
        return False  # "0 Posts": nothing to show a customer
    return None


async def owl(ctx, limit: int) -> dict:
    """Owl's run: the DM leads' Instagram accounts. Returns {"looked", "active", "dead", "none"}."""
    s, b = ctx.settings, ctx.brain
    out = {"looked": 0, "active": 0, "dead": 0, "none": 0}
    for p in outbox.sole_traders(s, outbox.limited_companies(b)):
        if out["looked"] >= limit:
            break
        pid = p["id"]
        if b.get(f"ig.none.{pid}") or b.get(f"ig.handle.{pid}") or b.get(f"owl.tried.{pid}"):
            continue
        out["looked"] += 1
        b.set(f"owl.tried.{pid}", time.strftime("%Y-%m-%d"))
        try:
            said = await asyncio.wait_for(_owl_one(ctx, p), OWL_SECONDS)
        except Exception:
            said = "unknown"
        if said in out:
            out[said] += 1
    return out


async def _owl_one(ctx, p: dict) -> str:
    b = ctx.brain
    handle = handle_of(p.get("instagram") or "") or handle_of(await outbox.instagram_handle(ctx.http, p))
    if not handle:
        b.set(f"ig.none.{p['id']}", True)  # Blade needs an @name: no account, no DM (as Blade marks it)
        return "none"
    key = handle.lower()
    if b.get(f"ig.dm.{key}"):  # already DM'd (another branch, or an earlier list): one message per inbox
        return "contacted"
    if b.get(f"ig.dead.{key}"):
        b.set(f"ig.none.{p['id']}", True)
        return "dead"
    recent = await instagram_recent(ctx.http, handle)
    if recent is False:
        b.set(f"ig.dead.{key}", f"no post in the last {ACTIVE_DAYS // 30} months")
        b.set(f"ig.none.{p['id']}", True)
        return "dead"
    ok = b.get(f"ig.ok.{key}")
    if ok is None:
        try:
            ok = await outbox.instagram_exists(handle, p["name"])  # live AND theirs (Blade's own check)
        except Exception:
            ok = None
        if ok is not None:
            b.set(f"ig.ok.{key}", ok)
    if ok is False:
        b.set(f"ig.dead.{key}", "not a live profile of theirs")
        b.set(f"ig.none.{p['id']}", True)
        return "dead"
    b.set(f"ig.handle.{p['id']}", handle)  # Blade's DM list takes it from here
    return "active" if ok else "unknown"


# ---------------------------------------------------------------- all three, alongside Hawk

async def run_all(ctx) -> list[str]:
    """Each assistant that's switched on, all at once. Returns their lines for Hawk's report; each also logs its own."""
    b = ctx.brain
    jobs = [(name, fn, per_run(b, name.lower())) for name, fn in
            (("Kite", kite), ("Vale", kite), ("Falcon", falcon), ("Owl", owl)) if enabled(b, name.lower())]
    jobs = [(name, fn, n) for name, fn, n in jobs if n > 0]
    results = await asyncio.gather(*(fn(ctx, n) for _, fn, n in jobs), return_exceptions=True)
    lines = []
    for (name, _, _), r in zip(jobs, results):
        if isinstance(r, BaseException):
            text, kind = f"{name} hit a problem: {type(r).__name__}: {str(r)[:200]}", "warn"
        else:
            text, kind = line(name, r), "win" if wins(name, r) else "info"
        b.log("scout", text, kind, {"assistant": name, **({} if isinstance(r, BaseException) else
                                                         {k: v for k, v in r.items() if k != "names"})})
        lines.append(text)
    return lines


def wins(name: str, r: dict) -> bool:
    return bool(r.get({"Kite": "found", "Vale": "found", "Falcon": "weak", "Owl": "active"}[name]))


def line(name: str, r: dict) -> str:
    if name in ("Kite", "Vale"):
        who = f": {', '.join(r['names'][:4])}" if r.get("names") else ""
        return f"{name} found {r['found']} email{'s' if r['found'] != 1 else ''} for Vera (dug {r['looked']} websites){who}"
    if name == "Falcon":
        return (f"Falcon audited {r['audited']} website{'s' if r['audited'] != 1 else ''}: {r['weak']} weak enough "
                f"for the free rebuild offer" + (f", {r['failed']} wouldn't load" if r.get("failed") else ""))
    return (f"Owl checked {r['looked']} Instagram lead{'s' if r['looked'] != 1 else ''}: {r['active']} active for "
            f"Blade's DM list, {r['dead']} dead (never DM'd), {r['none']} with no account")
