"""The LSX HQ agents (Kinetic Web Designs division). Each has one job, a schedule, and writes what it did to the shared brain.

They reuse Alfred's own Kinetic tools (lead finder, outreach drafts, follow-ups, briefing, content calendar,
Instagram replies), so nothing new talks to the outside world. Hard rules, same as Alfred's:
- nothing is ever SENT to a lead: Closer only drafts; the owner sends (Instagram replies to people who messaged
  first are Alfred's own job, and Concierge only watches them)
- keys and tokens are never logged
- writing is done by the free AI route (OmniRoute's alfred-free combo); nothing here spends Claude credit
"""

import asyncio
import json
import re
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import quote_plus

import httpx

from config import Settings
from hq.brain import Brain

UK_CITIES = ["Birmingham", "Manchester", "Leeds", "London", "Liverpool", "Bristol", "Sheffield", "Nottingham",
             "Leicester", "Croydon", "Glasgow", "Cardiff", "Newcastle", "Coventry", "Bradford", "Brighton"]
# The owner (23 Oct 2026): "we aren't limited to the UK". Half of Hawk's searches go abroad, to English-speaking
# places; kinetic_world still decides per country whether Vera may email or it goes on the DM list.
# owner, 16 Nov 2026: "stop vera making australian leads": no Australian cities
WORLD_CITIES = ["Dublin, Ireland", "New York, USA", "Lagos, Nigeria", "Houston, USA",
                "Cork, Ireland", "Atlanta, USA", "Johannesburg, South Africa", "Chicago, USA",
                "Auckland, New Zealand", "Galway, Ireland", "Los Angeles, USA", "Accra, Ghana", 
                "Dallas, USA", "Nairobi, Kenya", "Miami, USA", "Dubai, UAE", "Cape Town, South Africa",
                "Wellington, New Zealand", "Singapore", "Phoenix, USA", "Durban, South Africa",
                "Abu Dhabi, UAE", "Seattle, USA", "Pretoria, South Africa", "Limerick, Ireland",
                # owner, 3 Nov 2026: "South African, American, Asia, everywhere" (English-speaking Asian cities)
                "Mumbai, India", "Kuala Lumpur, Malaysia", "Manila, Philippines", "Hong Kong", "Bangalore, India",
                "Bangkok, Thailand", "Gqeberha, South Africa", "Bloemfontein, South Africa", "San Diego, USA",
                "Austin, USA", "Toronto, Canada", "Delhi, India", "Cebu, Philippines", "Penang, Malaysia"]


@dataclass
class Agent:
    key: str
    name: str
    title: str
    emoji: str
    colour: str
    job: str
    every: int = 0                      # minutes between runs (0: use times)
    times: tuple = ()                   # ("09:05", "13:05"): once after each of these each day
    hours: tuple = (0, 24)              # only between these hours
    max_minutes: int = 30               # a run longer than this is stopped (10 Dec 2026, HQ fixes itself)
    division: str = "Kinetic Web Designs"  # which LSX business this agent works for
    running: bool = field(default=False, compare=False)
    run: object = None                  # async fn(ctx) -> str

    def due(self, brain: Brain, now: datetime) -> bool:
        if self.running or not (self.hours[0] <= now.hour < self.hours[1]):
            return False
        last = brain.last_run(self.key)
        started = datetime.fromtimestamp(last["started"]) if last else None
        if self.every:
            return not started or now - started >= timedelta(minutes=self.every)
        today = now.date()
        slots = [datetime.combine(today, datetime.strptime(t, "%H:%M").time()) for t in self.times]
        passed = [s for s in slots if s <= now]
        return bool(passed) and (not started or started < passed[-1])

    def next_text(self, brain: Brain, now: datetime) -> str:
        if self.every:
            last = brain.last_run(self.key)
            if not last:
                return "now"
            nxt = datetime.fromtimestamp(last["started"]) + timedelta(minutes=self.every)
            return "now" if nxt <= now else f"{nxt:%H:%M}"
        future = [t for t in self.times if datetime.combine(now.date(), datetime.strptime(t, "%H:%M").time()) > now]
        return future[0] if future else f"tomorrow {self.times[0]}"


class Ctx:
    def __init__(self, settings: Settings, brain: Brain, http: httpx.AsyncClient):
        self.settings, self.brain, self.http = settings, brain, http

    async def ask_ai(self, prompt: str, max_tokens: int = 500) -> str:
        """One answer from the free AI route (OmniRoute); when that fails (24 Nov 2026: it rate-limited Vera's checks
        all afternoon, so 9 free-offer emails waited), Claude Code on this PC answers instead. Raises if both fail."""
        try:
            return await self._ask_free_ai(prompt, max_tokens)
        except Exception as first:
            try:
                return await asyncio.to_thread(ask_claude_cli, prompt)
            except Exception:
                raise first

    async def _ask_free_ai(self, prompt: str, max_tokens: int = 500) -> str:
        s = self.settings
        if not s.omniroute_url:
            raise RuntimeError("OmniRoute isn't set up")
        base = s.omniroute_url.rstrip("/")
        base = base if base.endswith("/v1") else base + "/v1"
        for tokens in (max_tokens, max_tokens * 3):  # thinking models can spend the budget before answering: retry once
            r = await self.http.post(f"{base}/chat/completions", timeout=120,
                                     headers={"Authorization": f"Bearer {s.omniroute_key or 'omniroute'}"},
                                     json={"model": s.omniroute_model or "auto", "max_tokens": tokens,
                                           "messages": [{"role": "user", "content": prompt}]})
            r.raise_for_status()
            text = ((r.json().get("choices") or [{}])[0].get("message") or {}).get("content") or ""
            if text.strip():
                return text.strip()
        raise RuntimeError("the free AI gave an empty answer")


def ask_claude_cli(prompt: str) -> str:
    """One answer from Claude Code on this PC (no tools, quick model). Used when the free AI is down or rate-limited."""
    import shutil
    import subprocess
    exe = shutil.which("claude") or str(Path.home() / ".local" / "bin" / "claude.exe")
    done = subprocess.run([exe, "-p", prompt, "--output-format", "text", "--model", "claude-sonnet-5-5",
                           "--disallowedTools", "Bash,PowerShell,Edit,Write,Read,Grep,Glob,WebSearch,WebFetch,Agent,Task"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    text = (done.stdout or "").strip()
    if done.returncode != 0 or not text:
        raise RuntimeError("Claude Code didn't answer: " + ((done.stderr or "").strip()[-160:] or "no answer"))
    return text


# ---------------------------------------------------------------- the agents' work

MIN_FREE_GB = 10          # under this the PC struggles (30 Nov 2026: a test failed for low disk space)
SITE_FILE_LIMIT = 20000   # Cloudflare Pages refuses a deploy with more files than this
SITE_FILE_WARN = 18000


def site_files(folder: Path) -> int:
    import os
    return sum(len(files) for _, _, files in os.walk(folder))


def pc_checks(b: Brain, home: Path | None = None, live: Path | None = None) -> dict:
    """Disk space every run; the website folder's file count once an hour (it's a big folder). Only the checks that
    apply on this machine are returned."""
    import shutil
    from hq import outbox
    out = {}
    try:
        free = shutil.disk_usage(home or Path.home()).free / 1e9
        b.set("health.disk_free_gb", round(free, 1))
        out["disk_space"] = free >= float(b.get("settings.min_free_gb") or MIN_FREE_GB)
    except OSError:
        pass
    live = live or Path(outbox.mockup_host(b)["folder"])  # the folder new mock-ups go into (owner, 9 Dec 2026)
    if live.exists():
        if time.time() - float(b.get("health.site_files_checked") or 0) > 3600:
            b.set("health.site_files", site_files(live))
            b.set("health.site_files_checked", time.time())
        out["website_size"] = int(b.get("health.site_files") or 0) < SITE_FILE_WARN
    return out


def cert_days_left(host: str) -> int | None:
    """Days until the website's security certificate runs out (browsers then show a big warning), or None when it
    couldn't be checked. Cloudflare renews it by itself; this catches the day it doesn't."""
    import socket
    import ssl
    try:
        with socket.create_connection((host, 443), timeout=10) as sock:
            with ssl.create_default_context().wrap_socket(sock, server_hostname=host) as tls:
                ends = ssl.cert_time_to_seconds(tls.getpeercert()["notAfter"])
        return int((ends - time.time()) // 86400)
    except Exception:
        return None


async def instagram_token_ok(s, http) -> bool | None:
    """False only when Instagram says the token is no longer valid (expired or revoked); None when it couldn't tell."""
    import instagram_dms as ig
    try:
        r = await http.get(f"{ig.GRAPH}/me", params={"fields": "id", "access_token": ig.current_token(s)}, timeout=20)
        if r.status_code == 200:
            return True
        err = (r.json() or {}).get("error") or {}
        return False if err.get("code") == 190 or err.get("type") == "OAuthException" else None
    except Exception:
        return None


def gmail_ok(s) -> bool:
    import alfred_mail
    try:
        alfred_mail._unread(s)
        return True
    except Exception:
        return False


def health_note(k: str, ok: bool, b: Brain) -> str:
    if k == "website_certificate":
        return ("the website's security certificate is renewed" if ok else
                f"the website's security certificate runs out in {b.get('health.ssl_days_left')} days: browsers will "
                "warn visitors the site isn't safe unless Cloudflare renews it")
    if k == "instagram_token":
        return ("Instagram is connected again" if ok else
                "Alfred's Instagram token has expired, so Echo can't read or answer DMs: it needs a new token in the .env")
    if k == "gmail_login":
        return ("Alfred's Gmail log-in works again" if ok else
                "Alfred's Gmail won't log in, so Vera can't send or read replies: the app password may need renewing")
    if k == "disk_space":
        return ("the PC has room again" if ok else
                f"the PC is low on disk space: {b.get('health.disk_free_gb')} GB free (under {MIN_FREE_GB} GB slows "
                "renders and can stop the tests)")
    if k == "website_size":
        return ("the website is back under the file warning" if ok else
                f"the website has {b.get('health.site_files'):,} files, close to Cloudflare's {SITE_FILE_LIMIT:,} limit: "
                "new mock-ups will soon fail to go online")
    return f"{k.replace('_', ' ')} is {'back up' if ok else 'DOWN'}"


async def guardian(ctx: Ctx) -> str:
    """Checks every part of the machine is up and says when something changes."""
    s, b, http = ctx.settings, ctx.brain, ctx.http
    try:  # (change-request alarms moved to Haven, 30 Nov 2026)
        for note in await free_form_yeses(ctx):
            b.log("warden", note, "win")
    except Exception as exc:
        b.set("changes.last_error", repr(exc)[:200])
    try:  # Vera's cloud backup: the PC is alive, and what the cloud sent while it was off gets recorded
        from hq import cloud_backup
        await cloud_backup.heartbeat(ctx)
        await cloud_backup.sync(ctx)
    except Exception as exc:
        b.set("cloud.last_error", repr(exc)[:200])

    async def up(url: str) -> bool:
        try:
            r = await http.get(url, timeout=15, follow_redirects=False)
            return r.status_code < 500
        except httpx.HTTPError:
            return False

    checks = {
        "alfred": await up(f"http://127.0.0.1:{s.port}/"),
        "omniroute": await up((s.omniroute_url or "http://localhost:20128").replace("/v1", "") + "/login") if s.omniroute_url else False,
        "website": await up("https://kineticwebdesigns.co.uk/"),
        "google_places": bool(s.google_places_key),
        "instagram": bool(s.instagram_token),
        "alfred_email": bool(s.alfred_email_app_password),
    }
    checks.update(await asyncio.to_thread(pc_checks, b))  # 4 Dec 2026: disk space and the website's file count
    if time.time() - float(b.get("health.ssl_checked") or 0) > 43200:  # twice a day: the website's certificate
        days = await asyncio.to_thread(cert_days_left, "kineticwebdesigns.co.uk")
        if days is not None:
            b.set("health.ssl_days_left", days)
        b.set("health.ssl_checked", time.time())
    if b.get("health.ssl_days_left") is not None:
        checks["website_certificate"] = int(b.get("health.ssl_days_left")) >= 14
    if s.instagram_token:  # 7 Dec 2026: an expired Instagram token stops Echo's replies without a word
        if time.time() - float(b.get("health.ig_token_checked") or 0) > 21600:
            alive = await instagram_token_ok(s, http)
            if alive is not None:
                b.set("health.ig_token_alive", alive)
            b.set("health.ig_token_checked", time.time())
        if b.get("health.ig_token_alive") is not None:
            checks["instagram_token"] = bool(b.get("health.ig_token_alive"))
    if s.alfred_email_app_password:  # 4 Dec 2026: a broken Gmail log-in stops Vera silently, so try it every 30 minutes
        if time.time() - float(b.get("health.gmail_checked") or 0) > 1800:
            checks["gmail_login"] = await asyncio.to_thread(gmail_ok, s)
            b.set("health.gmail_checked", time.time())
        else:
            checks["gmail_login"] = b.get("health.gmail_login", True)
    last_ai = b.get("health.ai_checked", 0)
    if time.time() - last_ai > 1800:  # the free AI itself, every 30 minutes
        try:
            await ctx.ask_ai("Reply with the single word OK.", 5)
            checks["free_ai"] = True
        except Exception:
            checks["free_ai"] = False
        b.set("health.ai_checked", time.time())
    else:
        checks["free_ai"] = b.get("health.free_ai", True)
    for k, ok in checks.items():
        before = b.get(f"health.{k}")
        b.set(f"health.{k}", ok)
        if before is not None and before != ok:
            b.log("guardian", health_note(k, ok, b), "win" if ok else "error")
    down = [k for k, ok in checks.items() if not ok]
    return "all systems go" if not down else "needs attention: " + ", ".join(down)


async def concierge(ctx: Ctx) -> str:
    """Watches Alfred's Instagram inbox and comment replies and reports what happened."""
    import kinetic_store as st
    s, b = ctx.settings, ctx.brain
    state = st.load(s, "instagram-dms.json", {})
    if not state:
        return "no Instagram activity yet"
    counts = state.get("counts", {})
    needs = state.get("needs_you", [])
    before = b.get("ig.counts", {})
    for k, label, kind in (("replied", "answered {n} Instagram message(s)", "win"),
                           ("handed_off", "passed {n} Instagram message(s) to you", "warn")):
        n = counts.get(k, 0) - before.get(k, 0)
        if before and n > 0:
            b.log("concierge", label.format(n=n), kind)
    b.set("ig.counts", counts)
    b.set("ig.needs_you", [{"who": n.get("username"), "text": str(n.get("text", ""))[:120], "why": n.get("reason")}
                           for n in needs][-10:])
    return f"{counts.get('replied', 0)} answered, {len(needs)} waiting for you"


async def analyst(ctx: Ctx) -> str:
    """The money and the numbers: site sign-ups, briefs, payments and this week's five numbers."""
    import kinetic_briefing as kb
    s, b = ctx.settings, ctx.brain
    data = await asyncio.to_thread(kb.gather, s)
    text = kb.short_text(s, data)
    b.set("numbers.briefing", text)
    try:
        b.set("numbers.week", data.get("numbers"))
    except AttributeError:
        pass
    prev = b.get("numbers.last_text")
    if prev != text:
        b.log("analyst", text, "info")
        b.set("numbers.last_text", text)
    # owner, 15 Nov 2026: track who cancels their hosting-and-care plan, so we stop making changes for them
    from hq import care
    try:
        plans = await care.check(s, b)
    except Exception as e:  # never let the plans check stop the numbers
        plans = f"care plans not checked: {e}"
    return f"numbers updated; {plans}"


# owner, 29 Oct 2026: "just trade mix", for the DMs and the emails alike. Hawk hunts a different trade each run.
TRADE_MIX = ("barbers", "beauty", "cafes", "trades", "restaurants", "garages", "fitness", "shops", "health", "cleaners")


# owner, 13 Nov 2026: "contact a lot more trades companies to which we haven't": every other hunt is a real trade,
# a different one each time, so trades fill much more of the DM list and the emails
TRADES = ("plumbers", "electricians", "roofers", "builders", "landscapers", "painters", "locksmiths", "hvac",
          "carpenters", "tilers", "fencing", "pest control", "cleaners")  # 19 Dec 2026: no "garages", most were brand dealers


def _trade(b: Brain) -> str:
    mix = b.get("settings.trades") or TRADE_MIX
    if b.get("settings.trade_mix", True):
        turn = b.get("scout.trade_turn", 0)  # its own count, so UK and world runs both get every trade
        # owner, 13 Nov 2026: "let the next batch all be trades and we will pick up the mix the following week"
        if str(date.today()) < str(b.get("settings.trades_only_until") or ""):
            return TRADES[turn % len(TRADES)]
        if b.get("settings.trades_every_other", True):
            if turn % 2:
                return TRADES[(turn // 2) % len(TRADES)]
            turn //= 2
        return mix[turn % len(mix)]
    return b.get("settings.trade", "barbers")


SCOUT_TIMES = tuple(f"{h:02d}:30" for h in range(7, 18))  # 4 Nov 2026: every hour of the working day


async def scout(ctx: Ctx) -> str:
    """Finds fresh independent businesses with weak or no websites, round the UK and the world. His three assistant
    hunters (owner, 5 Dec 2026: Kite, Falcon and Owl, hq/hawk_assistants) work alongside him in the same run."""
    from hq import hawk_assistants
    new_note = await new_companies_once(ctx)
    hunt, helpers = await asyncio.gather(_hunts(ctx), hawk_assistants.run_all(ctx), return_exceptions=True)
    if isinstance(hunt, BaseException):
        raise hunt  # Hawk's own search failing is still his problem to report (the assistants have logged theirs)
    if isinstance(helpers, BaseException):
        ctx.brain.log("scout", f"his assistants hit a problem: {helpers}"[:300], "warn")
        helpers = []
    return "; ".join([hunt] + ([new_note] if new_note else []) + list(helpers))


async def _hunts(ctx: Ctx) -> str:
    """Hawk's searches this run: one city and trade, and a second one when it fits the Google Places limit."""
    said = [await _hunt(ctx)]
    if second_search_ok(ctx.settings, ctx.brain, datetime.now()):
        try:
            said.append(await _hunt(ctx))
        except Exception as e:  # the second search is a bonus: never lose the first one's report over it
            ctx.brain.log("scout", f"the second search didn't work: {e}"[:300], "warn")
    return "; ".join(said)


def second_search_ok(s: Settings, b: Brain, now: datetime) -> bool:
    """Hawk searches two city/trade combos a run instead of one (owner, 5 Dec 2026) only inside the existing Google
    Places limit (JARVIS_PLACES_MAX_CALLS): after the second search, the calls left must still cover a full search
    at every one of Hawk's remaining runs today, plus the morning's new-companies lookups while they're still to come,
    so the second search never takes a call his usual searches would need, and the limit itself is never raised.
    Without a Places key, searches use OpenStreetMap, which is free. Off with settings.hawk_two_searches = False."""
    import kinetic_find as kf
    from hq import new_companies, outbox
    if not b.get("settings.hawk_two_searches", True):
        return False
    if not getattr(s, "google_places_key", ""):
        return True
    later = sum(1 for t in SCOUT_TIMES if t > now.strftime("%H:%M"))
    reserve = kf.PLACES_PAGES * later  # a full search at each of today's runs still to come
    uk = outbox.uk_now()
    if b.get("settings.new_companies", True) and uk.hour < 12 and not outbox.weekend(uk) and \
            not b.get(f"scout.new_companies.{uk.date().isoformat()}"):
        reserve += int(b.get("settings.new_companies_per_day") or new_companies.PER_DAY)
    left = s.places_max_calls - kf.places_used["calls"]
    return left >= kf.PLACES_PAGES + reserve


async def _hunt(ctx: Ctx) -> str:
    """One search: the next city (three world runs to every UK one) and the next trade in the mix."""
    import kinetic_find as kf
    import kinetic_store as st
    s, b = ctx.settings, ctx.brain
    turn = b.get("scout.turn", 0)
    # owner, 3 Nov 2026: "focus on other countries, not just UK": three world runs to every UK one
    city = UK_CITIES[(turn // 4) % len(UK_CITIES)] if turn % 4 == 0 else WORLD_CITIES[(turn - turn // 4 - 1) % len(WORLD_CITIES)]
    trade = _trade(b)
    for _ in range(len(WORLD_CITIES) + len(UK_CITIES)):  # 7 Dec 2026: skip a city and trade that found nothing twice
        if int(b.get(f"scout.empty.{city.lower()}.{trade}") or 0) < 2:
            break
        turn += 1
        city = UK_CITIES[(turn // 4) % len(UK_CITIES)] if turn % 4 == 0 else WORLD_CITIES[(turn - turn // 4 - 1) % len(WORLD_CITIES)]
    if b.get("settings.uk_only"):  # owner, 22 Dec 2026: "Focus everything we are doing right now to UK"
        city = UK_CITIES[turn % len(UK_CITIES)]
        for _ in range(len(UK_CITIES)):
            if int(b.get(f"scout.empty.{city.lower()}.{trade}") or 0) < 2:
                break
            turn += 1
            city = UK_CITIES[turn % len(UK_CITIES)]
    b.set("scout.turn", turn + 1)
    b.set("scout.trade_turn", b.get("scout.trade_turn", 0) + 1)
    before = {r.get("id") for r in st.rows_of(s, st.PROSPECTS)}
    await kf.find(s, {"town": city, "kind": trade, "audit_limit": 8}, ctx.http)
    rows = st.rows_of(s, st.PROSPECTS)
    added = [r for r in rows if r.get("id") not in before]  # the list is full, so old ones make room: count by id
    new, no_site = len(added), sum(1 for r in added if not r.get("website"))
    key = f"scout.empty.{city.lower()}.{trade}"
    b.set(key, 0 if new else int(b.get(key) or 0) + 1)
    b.log("scout", f"found {new} new {trade} leads in {city} ({no_site} with no website)", "win" if new else "info",
          {"city": city, "new": new})
    b.set("leads.total", len(rows))
    return f"{new} new leads in {city}"


async def new_companies_once(ctx: Ctx) -> str:
    """Once each weekday morning (Hawk's first run that day, before noon): businesses Companies House registered in
    the last two weeks in our trades, with their contact details, go on the prospect list (hq/new_companies). A run
    Companies House or Google couldn't answer is tried again at Hawk's next run, up to three times a morning."""
    from hq import new_companies, outbox
    b = ctx.brain
    now = outbox.uk_now()
    day = now.date().isoformat()
    if outbox.weekend(now) or now.hour >= 12 or not b.get("settings.new_companies", True) or \
            b.get(f"scout.new_companies.{day}") or (b.get(f"scout.new_companies.tries.{day}") or 0) >= 3:
        return ""
    b.set(f"scout.new_companies.tries.{day}", (b.get(f"scout.new_companies.tries.{day}") or 0) + 1)
    try:
        found, stored = await new_companies.run(ctx, now.date())
    except Exception as e:
        b.log("scout", f"couldn't check Companies House for new companies: {e}"[:300], "warn")
        return ""
    b.set(f"scout.new_companies.{day}", {"found": found, "stored": stored})
    text = f"found {found} new companies, {stored} with contact details"
    b.log("scout", text, "win" if stored else "info", {"new_companies": found, "with_contact": stored})
    return text


async def closer(ctx: Ctx) -> str:
    """Writes today's first messages (with mock-ups) and the follow-ups that are due. Drafts only, never sends."""
    import kinetic_outreach as tracker
    import kinetic_sales as sales
    s, b = ctx.settings, ctx.brain
    per_run = int(b.get("settings.drafts_per_run", 10))
    daily = int(b.get("settings.drafts_per_day", 20))
    done_today = b.count_today("closer", "win")
    made, notes = 0, []
    for row in tracker.due_rows(s):
        if row.get("channel") == "email" and row.get("email"):
            continue  # Vera checks and sends email follow-ups herself
        try:
            out = await tracker.follow_up(s, {"business": row["name"]})
            b.log("closer", f"follow-up drafted for {row['name']}", "win", {"lead": row["name"], "type": "follow-up"})
            notes.append(str(out)[:300])
        except Exception as e:
            b.log("closer", f"couldn't draft the follow-up for {row['name']}: {e}", "warn")
    made = 0
    if not b.get(f"closer.dms.{datetime.now().date()}"):  # one list a day, at Blade's first run
        made = await dm_list(ctx, min(per_run, max(0, daily - done_today)))
    b.set("closer.last", datetime.now().isoformat(timespec="minutes"))
    return f"{made} Instagram DMs ready for you and {len(notes)} follow-ups drafted"


RAMP_START, RAMP_STEP, RAMP_MAX = date(2026, 11, 2), 5, 50


def weekly_new_cap(base: int, today: date) -> int:
    """New first emails a day: 15 the week of 2 Nov 2026, then 5 more each week (owner, 3 Nov 2026), topped at 50
    so a sudden jump doesn't push our emails into spam folders."""
    weeks = max(0, (today - RAMP_START).days // 7)
    return min(RAMP_MAX, base + RAMP_STEP * weeks)


def new_email_cap(b, today: date) -> int:
    """New first emails a weekday. Owner, 2 Dec 2026: "30 new free-offer emails": a fixed number set by the owner
    (settings.new_per_day) replaces the weekly ramp; without one, the ramp below still applies."""
    fixed = b.get("settings.new_per_day")
    if fixed not in (None, ""):
        return max(0, min(RAMP_MAX, int(fixed)))
    return weekly_new_cap(int(b.get("settings.send_per_day") or 15), today)


DM_FOLDER = Path.home() / "OneDrive" / "Desktop" / "Instagram DMs"


async def dm_list(ctx: Ctx, n: int) -> int:
    """The owner's morning list (asked for 23 Oct 2026): the best UK sole-trader leads, which the law doesn't let us
    cold-email, each with a free mock-up online and a ready-to-send DM. The owner sends them by hand on Instagram."""
    import kinetic_outreach as tracker
    import kinetic_world as world
    from hq import outbox
    s, b = ctx.settings, ctx.brain
    items = []
    looked, unchecked, failed = 0, set(), 0
    for p in outbox.sole_traders(s, outbox.limited_companies(b)):
        if len(items) >= n or looked >= n * 6:
            break
        if b.get(f"ig.none.{p['id']}"):
            continue
        looked += 1
        handle = p.get("instagram", "").lstrip("@") or b.get(f"ig.handle.{p['id']}") or \
            await outbox.instagram_handle(ctx.http, p)  # ig.handle: found and checked by Owl, Hawk's assistant
        if m := re.search(r"instagram\.com/([A-Za-z0-9_.]{2,30})", handle):  # saved as a full link: just the name
            handle = m.group(1).rstrip(".")
        if not handle:  # the owner needs an @name to find them (asked 23 Oct 2026): only shops that give one
            b.set(f"ig.none.{p['id']}", True)
            continue
        if b.get(f"ig.dead.{handle.lower()}"):  # Owl found no post in six months, or no live profile: never DM'd
            b.set(f"ig.none.{p['id']}", True)
            continue
        ok = b.get(f"ig.ok.{handle.lower()}")
        if ok is None:  # never put a dead @name on the owner's list (26 Oct 2026): check it's a real, live profile
            ok = await outbox.instagram_exists(handle, p["name"])   # live AND theirs
            if ok is None:  # Instagram asked for a log-in, so it can't be checked now: nothing is cached, the @name
                unchecked.add(p["id"])  # (read off their own website) goes on the list marked "check before sending"
            else:
                b.set(f"ig.ok.{handle.lower()}", ok)
        if ok is False:
            b.log("closer", f"skipped {p['name']}: @{handle} isn't a live Instagram profile", "warn")
            b.set(f"ig.none.{p['id']}", True)
            continue
        if b.get(f"ig.dm.{handle.lower()}"):
            await asyncio.to_thread(tracker.drafted, s, p["name"], p, "dm", p.get("country") or world.HOME, mockup=False)
            continue  # another branch already got a DM on this account: one message per inbox
        try:
            link = await outbox.make_mockup(ctx, p)  # Iris builds and checks it
            if not link:
                continue
            if b.get(f"strong_site.{p['id']}"):  # their site is already good: not an easy win (owner, 23 Oct)
                b.set(f"ig.none.{p['id']}", True)
                continue
            items.append((p, handle, link, outbox.dm_text(s, p, link, b)))
            if handle:
                b.set(f"ig.dm.{handle.lower()}", p["name"])
        except Exception as e:
            b.log("closer", f"couldn't make the mock-up for {p['name']}: {e}", "warn")
            failed += 1  # 3 Nov 2026: every build failed the same way and the list kept spending credit
            if failed >= 3 and not items:
                b.log("closer", "Three mock-ups in a row couldn't be made, so I stopped the list to save credit.", "warn")
                break
    if not items:
        return 0
    await asyncio.to_thread(outbox.deploy_site)
    today = datetime.now().date()
    file = DM_FOLDER / f"Instagram DMs {today.isoformat()}.md"
    old = file.read_text(encoding="utf-8") if file.exists() else ""
    start = old.count("\n## ") + 1
    lines = [] if old else [f"# Instagram DMs for {today.strftime('%A %d %B')}", "",
                            "Busy barbers and salons we can't email (UK sole traders, and countries where a sales "
                            "email needs consent). Search the @name on Instagram, paste the message, send, then tell "
                            "Alfred \"sent to <name>\" so the follow-ups are tracked.", ""]
    for i, (p, handle, link, text) in enumerate(items, start):
        where = f"@{handle}" if handle else "not on their website: search \"" + p["name"] + "\" on Instagram"
        if p["id"] in unchecked:  # 30 Oct 2026: Instagram showed a log-in page instead of the profile
            where += " (taken from their website; Instagram wouldn't let me check it, so open it before sending)"
        lines += [f"## {i}. {p['name']} ({p.get('town', '')})", f"Instagram: {where}",
                  (f"new company, registered {p.get('incorporated')} · " if outbox.new_company(p) and
                   int(p.get("reviews") or 0) < outbox.MIN_REVIEWS else
                   f"{p.get('rating')}★ from {p.get('reviews')} Google reviews · ")
                  + (f"website: {p['website']}" if p.get("website") else "no website"),
                  f"Mock-up: {link}",
                  f"Video to attach (open on your phone, save, then add it to the DM): {link}preview.mp4"
                  if b.get("settings.mockup_video", False) and
                  (outbox.LIVE / "m" / outbox.slug(p["name"]) / "preview.mp4").exists() else "",
                  "", "```", text, "```", ""]
        await asyncio.to_thread(tracker.drafted, s, p["name"], p, "dm", p.get("country") or world.HOME, mockup=True)
        b.log("closer", f"DM ready for {p['name']} ({where}): mock-up {link}", "win", {"lead": p["name"], "type": "dm"})
    DM_FOLDER.mkdir(parents=True, exist_ok=True)
    text_all = (old.rstrip("\n") + "\n\n" if old else "") + "\n".join(lines)
    file.write_text(text_all, encoding="utf-8")
    b.set(f"closer.dms.{today}", str(file))
    b.set("closer.dms.latest", text_all)
    await push_dms(s, items)
    return len(items)


async def push_dms(s: Settings, items: list) -> None:
    """The day's DMs on the owner's phone, so the list never sits unseen on the Desktop (owner, 27 Oct 2026: "you didnt
    send me a notification"): one heads-up with the names, then one notification per DM to copy and send."""
    import alerts
    names = ", ".join(p["name"] for p, *_ in items)
    await alerts.push(s, f"{len(items)} Instagram DMs are ready to send today: {names}. Each one follows as its own "
                         "notification: copy it, find the @name on Instagram, paste and send.", "dms")
    for p, handle, link, text in items:
        where = f"@{handle}" if handle else f"search \"{p['name']}\" on Instagram"
        await alerts.push(s, f"Send to {where} ({p['name']}):\n\n{text}", "dm")


# Owner, 2 Dec 2026: "leave bark as it has terrible reviews". The Bark profile stays up; no scans, no credits, no
# missed-scan warnings. A customer who messages us on Bark first can still be answered (that is free).
BARK_STOPPED = True


async def designer(ctx: Ctx) -> str:
    """Iris, Bark assistant (owner, 30 Nov 2026: "make iris an assistant", "scan and respond everyday"; "the leads that
    want something create a mock up for them and send it alongside"; expired or hired leads hear about the care plan).
    Bark has no API, so the daily scan runs in the owner's Chrome (the "Bark daily" task) and reports here with
    bark_report(); Iris shows where it's up to and warns when a day is missed."""
    b = ctx.brain
    try:  # owner, 9 Dec 2026: a yes gets a first draft from their Google Business Profile + the short form
        from hq import drafts
        await drafts.run(ctx)
    except Exception as exc:
        b.set("drafts.error", repr(exc)[:200])
    if b.get("drafts.alert"):
        import alerts
        await alerts.push(ctx.settings, b.get("drafts.alert"), "lead")
        b.set("drafts.alert", "")
    try:
        await asyncio.to_thread(top_up_builds, ctx)
    except Exception as exc:
        b.set("builds.topup_error", repr(exc)[:200])
    from hq import outbox as _ob
    if _ob.uk_now().strftime("%Y-%m-%d") >= FREE_ONLY_UNTIL and not b.get("leadsites.reported"):
        b.set("leadsites.reported", True)
        import alerts
        await alerts.push(ctx.settings, "Iris: " + lead_report(b), "lead")
        b.log("designer", lead_report(b), "info")
    if BARK_STOPPED:  # owner, 2 Dec 2026: "leave bark as it has terrible reviews"
        return "Building mock-ups for the daily emails (Bark left 10 Dec). " + build_line(b)
    last = b.get("bark.last") or {}
    if not last:
        return "waiting to start: Bark sign-in on Claude's Chrome tab. " + build_line(b)
    from hq import outbox
    now = outbox.uk_now()
    today = now.strftime("%Y-%m-%d")
    if last.get("day") != today and now.hour >= 12 and b.get("bark.missed") != today:
        b.set("bark.missed", today)
        import alerts
        await alerts.push(ctx.settings, "Iris: Bark hasn't been scanned yet today. Is Chrome open and signed in to Bark?", "lead")
    return (f"Bark {last.get('day')}: {last.get('replied', 0)} replied with mock-ups, {last.get('care', 0)} care-plan "
            f"messages, {last.get('skipped', 0)} skipped" + (f". {last['note']}" if last.get("note") else "")
            + ". " + build_line(b))


# Owner, 30 Nov 2026: "give Iris 3 assistant builders so 4 mock-ups are built at once. Bark and lead-site mock-ups
# first, then email leads, then Instagram DM leads." Leads wait in one queue; the builder run takes the top 4.
# Owner, 10 Dec 2026: Bark is left; its scanner Wynn joins the builders (5 mock-ups at once) so every daily email
# gets its own mock-up.
BUILDERS = ("Iris", "Ivy", "Isla", "Indie", "Wynn")  # Iris leads; Ivy, Isla, Indie and Wynn are her assistant builders
BUILD_ORDER = {"draft": -1, "bark": 0, "lead_site": 0, "email": 1, "dm": 2}  # draft: a business that said yes (hq.drafts)


def queue_build(b, source: str, name: str, ref: str = "", note: str = "") -> bool:
    """Puts a lead in the mock-up queue. source: draft, bark, lead_site, email or dm. False if it's already queued or built."""
    if source not in BUILD_ORDER:
        raise ValueError(f"unknown mock-up source {source!r}")
    import time as _time
    key = f"{source}:{(ref or name).strip().lower()}"
    q = b.get("builds.queue") or []
    if any(i["key"] == key for i in q) or b.get(f"builds.done.{key}"):
        return False
    q.append({"key": key, "source": source, "name": name, "ref": ref, "note": note[:300], "added": _time.time()})
    b.set("builds.queue", q)
    return True


def next_builds(b, n: int = len(BUILDERS)) -> list[dict]:
    """The next n leads to build, one per builder: Bark and lead-site first, then email, then Instagram DM; oldest
    first within each. Each comes back with the builder it's given to and is marked as being built."""
    q = sorted(b.get("builds.queue") or [], key=lambda i: (BUILD_ORDER[i["source"]], i["added"]))
    busy = b.get("builds.active") or {}
    free = [w for w in BUILDERS if w not in busy]
    picked = [i for i in q if i["key"] not in {a["key"] for a in busy.values()}][:min(n, len(free))]
    for w, i in zip(free, picked):
        busy[w] = {**i, "builder": w}
    b.set("builds.active", busy)
    return [busy[w] for w in free[:len(picked)]]


def build_done(b, key: str, link: str = "") -> None:
    """A builder finished (link) or gave up (no link): the lead leaves the queue and its builder is free again."""
    b.set("builds.queue", [i for i in b.get("builds.queue") or [] if i["key"] != key])
    busy = b.get("builds.active") or {}
    who = next((w for w, i in busy.items() if i["key"] == key), "")
    busy.pop(who, None)
    b.set("builds.active", busy)
    if not link and key.split(":", 1)[0] in ("email", "dm"):
        # 10 Dec 2026: a held-back lead (no real business, nothing to build) was re-queued by the next top-up
        b.set(f"skip.{key.split(':', 1)[1]}", "held back by a builder")
    if link:
        b.set(f"builds.done.{key}", link)
        src, ref = key.split(":", 1)
        if src in ("email", "dm") and ref.isdigit():  # where Vera (emails) and Blade (DMs) look for a finished page
            b.set(f"ready.{ref}", link)
        if src == "draft":  # a yes's first draft waits for the owner's approval (hq.drafts); never sent automatically
            from hq import drafts
            b.set("drafts.alert", drafts.finished(b, key, link))
    b.log("designer", f"{who or 'A builder'} {'built' if link else 'held back'} {key.split(':', 1)[1]}"
                      + (f": {link}" if link else ""), "win" if link else "warn")


def top_up_builds(ctx: Ctx, waiting: int = 8) -> int:
    """Keeps the builders fed when Bark and the lead sites are quiet: email leads (Vera's candidates with no page yet),
    then Instagram DM leads. Bark and lead-site leads are queued by the scan as they come in and still go first.
    Owner, 9 Dec 2026 (every email carries a concept): email leads are counted on their own, so queued DM leads never
    leave the night's builders without settings.email_builds_waiting (default: waiting) email leads to build."""
    from hq import outbox
    b, s = ctx.brain, ctx.settings
    q = b.get("builds.queue") or []
    have, emails = len(q), sum(i.get("source") == "email" for i in q)
    want = int(b.get("settings.email_builds_waiting") or waiting)
    added = 0
    ltd = outbox.limited_companies(b)
    for src, leads in (("email", outbox.candidates(s, ltd)), ("dm", outbox.sole_traders(s, ltd))):
        for lead in leads:
            if (emails >= want) if src == "email" else (have + added >= waiting):
                break
            if b.get(f"ready.{lead['id']}") or b.get(f"skip.{lead['id']}") or b.get(f"ig.none.{lead['id']}"):
                continue
            if src == "email" and outbox.free_offer_lead(b, lead.get("email") or ""):
                continue  # already had the offer email: no concept to build for a first email
            if queue_build(b, src, lead["name"], str(lead["id"])):
                added += 1
                emails += src == "email"
    return added


def build_line(b) -> str:
    """Iris's status: who's building what, and how many are waiting, by kind."""
    busy = b.get("builds.active") or {}
    q = [i for i in b.get("builds.queue") or [] if i["key"] not in {a["key"] for a in busy.values()}]
    waits = {k: sum(i["source"] in ks for i in q) for k, ks in
             (("yes draft", ("draft",)), ("Bark/lead-site", ("bark", "lead_site")), ("email", ("email",)), ("DM", ("dm",)))}
    now = "; ".join(f"{w}: {i['name']}" for w, i in busy.items()) or "all 4 builders free"
    left = ", ".join(f"{v} {k}" for k, v in waits.items() if v) or "nothing"
    return f"Building: {now}. Waiting: {left}."


# Owner, 30 Nov 2026: "On all lead sites: skip Australian jobs only, South African jobs are welcome. Free only for 2 weeks
# across every site (no Bark credits, Upwork Connects or Thumbtack fees), then report the numbers to me."
# Owner, 2 Dec 2026: "when using bark we will aim for the people who are around our business model and pricing".
# Owner, 2 Dec 2026: "we reply to budgets that go up to 900 as that fits our business websites" (Business website
# £895), and every reply offers the care plan. A lead fits when it asks for something we sell and its budget reaches
# the level below. A lead with no budget given still fits (we can quote).
LEAD_MIN_PRICE = (  # (words in the job, our lowest price in pounds), checked in order
    (("shopify",), 595),
    (("online shop", "ecommerce", "e-commerce", "webshop", "web shop", "sell online"), 995),
    (("website", "web site", "web design", "landing page", "redesign", "wordpress", "wix", "squarespace"), 895),
    (("logo", "branding", "brand identity"), 150),
    (("booking",), 200),
    (("google business", "google my business", "google profile"), 150),
    (("copywriting", "website copy", "website content"), 60),
)
LEAD_NOT_OURS = ("mobile app", "app development", "ios app", "android app", "software", "social media management",
                 "ppc", "google ads", "facebook ads", "video production", "photography", "printing", "game")


# owner, 2 Dec 2026: every Bark/lead-site reply asks them to pick the care plan that fits their site at checkout
CARE_PLAN_LINE = ("Once your website is live, let us take care of it for you with our care plan. It covers hosting, "
                  "security and backups, and small changes like wording, pictures or design tweaks are guaranteed "
                  "live in under 2 hours. When you check out, simply choose the care plan that fits the website "
                  "you have or want: £20 a month for a one-page website, £25 for up to 5 pages, or £30 for more "
                  "than 5 pages. There's no contract, so you can cancel any time.")


def lead_fit(job: str, budget: str = "") -> tuple[bool, str]:
    """Does a Bark or lead-site job fit our services and prices? Returns (fits, reason)."""
    t = (job or "").lower()
    if any(w in t for w in LEAD_NOT_OURS) and not any(w in t for w in ("website", "web design", "logo")):
        return False, "not a service we sell"
    need = next((price for words, price in LEAD_MIN_PRICE if any(w in t for w in words)), None)
    if need is None:
        return False, "not a service we sell"
    amounts = [float(a.replace(",", "")) for a in re.findall(r"£\s*([0-9][0-9,]*(?:\.[0-9]+)?)", budget or "")]
    if not amounts:
        return True, f"no budget given; ours starts at £{need}"
    top = max(amounts)
    if top >= need:
        return True, f"budget up to £{top:g} covers our £{need}"
    return False, f"budget up to £{top:g} is below our £{need}"


FREE_ONLY_UNTIL = "2026-12-14"
SKIP_COUNTRIES = {"AU"}  # lead sites only; cold email still skips ZA and AU
TALLY = ("seen", "free_replied", "paid_skipped", "au_skipped", "replies_back", "won")


def lead_tally(b, site: str, **counts: int) -> None:
    """Each lead-site run adds what it saw and did, per site (bark, upwork, fiverr, freelancer, thumbtack, ...)."""
    t = b.get("leadsites.tally") or {}
    row = t.setdefault(site.lower(), dict.fromkeys(TALLY, 0))
    for k, v in counts.items():
        if k not in TALLY:
            raise ValueError(f"unknown tally {k!r}")
        row[k] = row.get(k, 0) + int(v)
    b.set("leadsites.tally", t)


def lead_report(b) -> str:
    """The 2-week free-only numbers, per site."""
    t = b.get("leadsites.tally") or {}
    if not t:
        return "Lead sites, 2 weeks free only: no leads were recorded (were the sites signed in?)."
    lines = [f"{site.title()}: {r['seen']} leads seen, {r['free_replied']} free ones replied to, {r['paid_skipped']} paid "
             f"skipped, {r['au_skipped']} Australian skipped, {r['replies_back']} replied back, {r['won']} won"
             for site, r in sorted(t.items())]
    return ("Lead sites, 2 weeks free only (30 Nov to 14 Dec):\n" + "\n".join(lines)
            + "\nNo credits, Connects or fees were spent. Say whether to start spending on any site.")


def bark_report(b, replied: int, care: int, skipped: int, note: str = "") -> None:
    """The daily Bark run records what it did, for Iris and the owner."""
    from hq import outbox
    b.set("bark.last", {"day": outbox.uk_now().strftime("%Y-%m-%d"), "replied": replied, "care": care,
                        "skipped": skipped, "note": note[:300]})
    b.log("designer", f"Bark: {replied} replied with mock-ups, {care} care-plan messages, {skipped} skipped"
                      + (f". {note}" if note else ""), "win" if replied or care else "info")


def _money(pence: int) -> str:
    return f"£{pence / 100:,.2f}".replace(".00", "")


def payment_notes(rows: list[dict], b) -> list[str]:
    """Penny: what to tell the owner about each new card payment, once each (owner, 30 Nov 2026: every service
    payable in full, or as a deposit then a final payment)."""
    from hq import payitems
    names = {i[0]: i for i in payitems.ITEMS}
    out = []
    for r in rows:
        pid = r.get("id")
        if not pid or b.get(f"penny.seen.{pid}"):
            continue
        b.set(f"penny.seen.{pid}", True)
        who = r.get("name") or r.get("email") or "Someone"
        email = r.get("email") or "no email"
        it = names.get(r.get("item") or "")
        if it:  # a website build paid for (full or deposit): Iris starts the first draft (hq.drafts)
            from hq import drafts
            drafts.from_payment(b, it[0], r.get("name") or r.get("email") or "", r.get("email") or "", str(pid))
        pence = int(r.get("amount") or 0)
        amount = _money(pence)
        if not it:
            guess = ", ".join(sorted({f"{i[1]} ({i[2]})" for i in payitems.matches(pence)})) or "not one of our prices"
            out.append(f"PAID {amount} by card: {who} ({email}). Could be: {guess}. Check Stripe.")
        elif it[2] == "deposit":
            out.append(f"DEPOSIT PAID {amount}: {who} ({email}) for {it[1]}. Start their project. "
                       f"When it's finished, send them the final payment link: {payitems.final_link(it[0])}")
        elif it[2] == "final":
            out.append(f"FINAL PAYMENT {amount}: {who} ({email}) has paid off {it[1]}. Star will draft their review request.")
        elif it[2] == "monthly":
            out.append(f"NEW MONTHLY {amount}: {who} ({email}) added {it[1]}.")
        else:
            out.append(f"PAID IN FULL {amount}: {who} ({email}) for {it[1]}. Start their project.")
    return out


async def payments(ctx: Ctx) -> str:
    """Penny: watches card payments on the website and tells the owner's phone about each one."""
    import time as _time
    import alerts
    import kinetic_site
    since = int(_time.time() * 1000) - 14 * 86400000
    rows = await asyncio.to_thread(kinetic_site.wrangler,
                                   "SELECT id, item, email, name, amount, created FROM card_payments "
                                   f"WHERE created > {since} AND livemode = 1 ORDER BY created")
    notes = payment_notes(rows, ctx.brain)
    for n in notes:
        await alerts.push(ctx.settings, n, "lead")
        ctx.brain.log("payments", n, "win")
    return f"{len(notes)} new payment{'s' if len(notes) != 1 else ''}" if notes else "no new card payments"


async def client_care(ctx: Ctx) -> str:
    """Haven: client change requests done within 2 hours (alarms to the phone), and on the 1st each subscriber's
    monthly report (owner, 30 Nov 2026)."""
    b, notes = ctx.brain, []
    try:
        for note in await change_alarm(ctx):
            b.log("client_care", note, "warn")
            notes.append(note)
    except Exception as exc:
        b.set("changes.last_error", repr(exc)[:200])
    try:
        for note in await monthly_reports(ctx):
            b.log("client_care", note, "win")
    except Exception as exc:
        b.log("client_care", f"couldn't send the monthly reports: {exc!r}"[:300], "warn")
    if time.time() - float(b.get("referrals.checked") or 0) >= REFERRAL_CHECK_SECONDS:
        b.set("referrals.checked", time.time())  # owner, 7 Dec 2026: refer a business, a free care-plan month
        try:
            from hq import referrals
            for note in await referrals.check(ctx):
                if note.startswith("referral noted"):
                    b.log("client_care", note, "info")
        except Exception as exc:
            b.log("client_care", f"couldn't check referrals: {exc!r}"[:300], "warn")
    return f"{len(notes)} change-request alerts" if notes else "no change requests need you"


REFERRAL_CHECK_SECONDS = 3 * 3600  # each check is three website-database reads


# Owner, 2 Dec 2026: Kinetic's verified Google Business Profile; its review link goes on the website, Bark and here.
GOOGLE_REVIEW_LINK = "https://g.page/r/CQ-BeXIc0BHTEBM/review"


def review_request(name: str, item: str) -> tuple[str, str]:
    """Star: the thank-you and review request a client gets once their work is paid off. The owner sends it."""
    first = name.split()[0] if name and name.split() else ""
    return ("Thank you, and a quick favour", "\n".join([
        f"Hi{' ' + first if first else ''},", "",
        f"Thank you for choosing us for your {item[:1].lower() + item[1:]}. It was a pleasure working with you.", "",
        "If you're happy with it, would you leave us a quick Google review? It takes a minute and helps other "
        f"small businesses find us: {GOOGLE_REVIEW_LINK}", "",
        "Whatever you'd like changed later, send it from your account: https://kineticwebdesigns.co.uk/account/", "",
        "Thanks,", "Kinetic Web Designs", "https://kineticwebdesigns.co.uk"]))


async def reviews(ctx: Ctx) -> str:
    """Star: when a client pays off their work (a final payment or pay in full), drafts the thank-you and review
    request and puts it on the owner's phone. Client emails only go when the owner says send."""
    import time as _time
    import alerts
    import kinetic_site
    from hq import payitems
    b = ctx.brain
    since = int(_time.time() * 1000) - 14 * 86400000
    rows = await asyncio.to_thread(kinetic_site.wrangler,
                                   "SELECT id, item, email, name, created FROM card_payments "
                                   f"WHERE created > {since} AND livemode = 1")  # no quotes reach the shell
    rows = [r for r in rows if str(r.get("item") or "").endswith(("_final", "_full"))]
    names = {i[0]: i[1] for i in payitems.ITEMS}
    n = 0
    for r in rows:
        if b.get(f"star.drafted.{r['id']}") or not r.get("email"):
            continue
        b.set(f"star.drafted.{r['id']}", True)
        subject, body = review_request(r.get("name") or "", names.get(r.get("item"), "website"))
        b.set(f"star.draft.{r['id']}", {"to": r["email"], "subject": subject, "body": body})
        await alerts.push(ctx.settings, f"Star: review request ready for {r.get('name') or r['email']} ({r['email']}). "
                                        f"Say send and it goes.\n\nSubject: {subject}\n\n{body}", "lead")
        n += 1
    return f"{n} review request{'s' if n != 1 else ''} drafted for you to send" if n else "no finished projects to ask yet"
    import kinetic_store as st
    from hq import mockup, outbox
    s, b = ctx.settings, ctx.brain
    ps = {p["name"]: p for p in st.rows_of(s, st.PROSPECTS)}
    done, held = 0, 0
    for r in st.rows_of(s, st.OUTREACH):
        p = ps.get(r["name"])
        if done + held >= 3 or not p or b.get(f"iris.{p['id']}") == mockup.VERSION:
            continue
        if not (outbox.LIVE / "m" / outbox.slug(p["name"])).exists():
            continue
        link = await outbox.make_mockup(ctx, p)
        b.set(f"iris.{p['id']}", mockup.VERSION if link else 0)
        done, held = done + bool(link), held + (not link)
    if done:
        await asyncio.to_thread(outbox.deploy_site)
    return f"{done} mock-ups upgraded and checked" + (f", {held} held back" if held else "") if done or held else \
        "every mock-up is up to date"


async def studio(ctx: Ctx) -> str:
    """Today's posts: what goes out and when, with the caption."""
    import kinetic_calendar as cal
    s, b = ctx.settings, ctx.brain
    line = await asyncio.to_thread(cal.reminder_line, s)
    text = line or "Today: post 2 videos at 6pm UK with the caption ending 'Comment SITE for a free home page mock-up'."
    b.log("studio", text, "info")
    b.set("studio.today", text)
    return "posting plan ready"


async def ceo(ctx: Ctx) -> str:
    """Reads the whole brain each morning and sets the day's three priorities."""
    b = ctx.brain
    snapshot = {
        "numbers": b.get("numbers.briefing"),
        "health": b.facts("health."),
        "instagram": b.get("ig.counts"),
        "waiting_for_owner": len(b.get("ig.needs_you", []) or []),
        "leads_total": b.get("leads.total"),
        "yesterday": [e["text"] for e in b.events(limit=40) if e["kind"] in ("win", "warn", "error")][-20:],
        "trade_of_the_week": _trade(b),
        # 4 Dec 2026: yesterday's emails in numbers, and the PC's own health warnings
        "vera_yesterday": b.get(f"warden.tally.{(date.today() - timedelta(days=1)).isoformat()}"),
        "pc_disk_free_gb": b.get("health.disk_free_gb"),
        "website_files": b.get("health.site_files"),
    }
    prompt = ("You are the CEO agent of Kinetic Web Designs, a small UK web design agency selling websites "
              "(Starter £395, Business £895, Online shop £1,595, Shopify redesign £595, setup £995) worldwide. "
              "Vera (quality control) checks and sends the cold emails: new ones Monday to Friday, follow-ups only at "
              "the weekend; the owner sends about 25 Instagram DMs a day by hand and posts videos at 6pm. "
              "From this snapshot of the business brain, write exactly 3 short, concrete priorities for today "
              "(one line each, numbered, plain English, most money-making first), then one line on the biggest risk. "
              "No preamble.\n\nSnapshot:\n" + json.dumps(snapshot, default=str)[:6000])
    try:
        plan = await ctx.ask_ai(prompt, 2000)
    except Exception as e:
        plan = ("1. Send today's outreach drafts (10–20). 2. Post the 2 videos at 6pm. "
                "3. Answer anything on the Instagram 'needs you' list.") + f" (AI unavailable: {type(e).__name__})"
    b.set("ceo.priorities", plan)
    b.log("ceo", "Today's priorities:\n" + plan, "win")
    return "priorities set"


async def tidy(ctx: Ctx) -> str:
    """Owner, 2 Dec 2026: TikToks, Shorts and thumbnails don't stay on the PC; deleted after 24 hours."""
    from hq import tidy as _tidy
    n, freed = await asyncio.to_thread(_tidy.run)
    if n:
        ctx.brain.log("tidy", f"Deleted {n} finished video file{'s' if n != 1 else ''} older than 24 hours "
                              f"({freed / 1e9:.1f} GB freed)", "info")
    return f"deleted {n} old video files ({freed / 1e9:.1f} GB)" if n else "nothing older than 24 hours"


async def warden(ctx: Ctx) -> str:
    """Vera, quality control: checks every outreach email and, as the owner asked (22 Oct 2026), sends the ones that
    pass without waiting for them, one per run, within the limits in hq/outbox.py."""
    from hq import outbox
    s, b = ctx.settings, ctx.brain
    if not b.get("settings.autosend", True):
        return "auto-send is off"
    for note in await asyncio.to_thread(outbox.watch_replies, ctx):
        b.log("warden", note, "warn" if "REPLIED" in note else "info")
        if "REPLIED" in note:  # owner, 13 Nov 2026: "Alert me on replies" - every email reply reaches the phone
            import alerts
            await alerts.push(s, f"Email reply: {note}", "lead")
    for note in await asyncio.to_thread(outbox.watch_bounces, ctx):  # 4 Dec 2026: dead addresses never again
        b.log("warden", note, "warn")
    from hq import cloud_backup
    try:  # what the cloud sent while the PC was away is counted before anything else goes
        await cloud_backup.sync(ctx)
        await cloud_backup.heartbeat(ctx)
    except Exception as exc:
        b.set("cloud.last_error", repr(exc)[:200])
    now = outbox.uk_now()
    catch_up = b.get(f"warden.catchup.{now.date().isoformat()}") and now.hour < 21  # owner, 3 Nov 2026: credit ran
    if outbox.in_hours(now):
        for note in await _send_manual(ctx):
            b.log("warden", note, "win" if note.startswith("checked and sent") else "info")
    if not outbox.in_hours(now) and now.hour >= 17:
        tally_day(ctx, now)
    if not outbox.in_hours(now) and not catch_up:  # out mid-day, "carry on": finish the day's limit this evening
        if 17 <= now.hour < 21:  # the evening: tomorrow's emails are checked and put in the cloud reserve
            try:
                ready = await cloud_backup.build_reserve(ctx)
                if ready:
                    return f"outside sending hours; {ready} for tomorrow"
            except Exception as exc:
                b.set("cloud.last_error", repr(exc)[:200])
        return "outside sending hours (9:00 to 17:30)"
    # owner, 29 Oct 2026: follow-ups had filled the whole day's limit, so no new business got a first email. New first
    # emails and follow-ups now each have their own daily limit, and the two take turns.
    # 11 Nov 2026: a blank setting (saved as null on 9 Nov) crashed every run, so no email went all morning
    caps = {"first email": new_email_cap(b, outbox.uk_now().date()),
            "follow-up": int(b.get("settings.followups_per_day") or 15)}
    if outbox.weekend(outbox.uk_now()):  # owner, 29 Oct 2026: new emails Monday to Friday; weekends are for follow-ups
        caps["first email"] = 0
    else:  # owner, 9 Nov 2026: "you don't send follow ups during weekday, only weekend"
        caps["follow-up"] = 0
    day = now.date().isoformat()
    brake, bounces = outbox.bounce_brake(b, day), outbox.bounces_on(b, day)
    if brake and bounces >= brake and caps["first email"]:  # 4 Dec 2026: protect Alfred's Gmail from a bad batch
        caps["first email"] = 0
        if not b.get(f"warden.braked.{day}"):
            b.set(f"warden.braked.{day}", True)
            note = (f"{bounces} emails bounced today, so I've stopped new emails until tomorrow to protect Alfred's "
                    "Gmail. Follow-ups and replies carry on as normal.")
            b.log("warden", note, "warn")
            try:
                import alerts
                await alerts.push(s, note, "lead")
            except Exception:
                pass
    sent ={k: outbox.sent_today_of(ctx, k) for k in caps}
    await _daily_send_watch(ctx, now, sum(sent.values()))  # any email today counts
    # owner, 30 Nov 2026: "Never send follow-ups Monday to Friday, even as a backup" (the 12:00 backup was removed)
    b.set(f"warden.caps.{now.date().isoformat()}", caps)  # the cloud backup keeps to the same limits
    if all(sent[k] >= caps[k] for k in caps):
        return f"today's limits reached ({caps['first email']} new emails, {caps['follow-up']} follow-ups)"
    total, done_n = sum(caps.values()), sum(min(sent[k], caps[k]) for k in caps)
    # always hit the daily limits: one email a run, more when behind the day's pace; a held-back email never blocks
    want = min(total - done_n, max(1, min(3, outbox.on_pace(total, outbox.uk_now()) - done_n)))
    done = []
    while len(done) < want:
        open_ = [k for k in caps if outbox.sent_today_of(ctx, k) < caps[k]]
        if not open_:
            break
        said = None
        try:  # the emails already checked and waiting in the cloud reserve go first
            said = await cloud_backup.send_from_reserve(ctx, open_)
        except Exception as exc:
            b.set("cloud.last_error", repr(exc)[:200])
        said = said or await _send_one(ctx, open_)
        if not said.startswith("sent"):
            b.set(f"warden.why_none.{now.date().isoformat()}", said)
            done.append(said)
            break
        done.append(said)
    try:
        ready = await cloud_backup.build_reserve(ctx)
        if ready:
            done.append(ready)
    except Exception as exc:
        b.set("cloud.last_error", repr(exc)[:200])
    return "; ".join(done)


def tally_day(ctx: Ctx, now) -> dict | None:
    """Once, after sending hours: Vera's day in numbers (sent against limits, holds and why, bounces), in the HQ feed and
    kept for Atlas's morning priorities (4 Dec 2026)."""
    from hq import outbox
    b, day = ctx.brain, now.date().isoformat()
    if b.get(f"warden.tally.{day}"):
        return None
    caps = b.get(f"warden.caps.{day}") or {}
    if not caps:
        return None  # Vera didn't send today (auto-send off, or the PC was off): nothing to sum up
    t = outbox.day_tally(b, caps, day)
    b.set(f"warden.tally.{day}", t)
    b.log("warden", outbox.tally_line(t), "info", {"type": "tally"})
    if now.weekday() == 6:  # Sunday evening: the week's sender health (4 Dec 2026)
        w = outbox.week_health(b, now.date())
        if w:
            b.set("warden.week", w)
            b.log("warden", outbox.week_line(w), "warn" if w["warning"] else "info", {"type": "week"})
    return t


async def _send_manual(ctx: Ctx) -> list[str]:
    """One-off emails the owner asked for, already checked by Vera's rules and editor (brain key warden.manual), sent
    at her first run in sending hours. Not counted against the day's new-email or follow-up limits. 30 Nov 2026: the
    care offer to people who replied and already have a website."""
    from hq import outbox
    import kinetic_store as st
    b, s = ctx.brain, ctx.settings
    waiting = list(b.get("warden.manual") or [])
    if not waiting:
        return []
    notes = []
    for item in waiting:
        to = item["to"].lower().strip()
        why = await asyncio.to_thread(outbox.blocked, s, to, item["name"])
        if why:  # owner, 30 Nov 2026: one-off emails too
            notes.append(f"blocked the one-off email to {item['name']}: {why}")
        elif await asyncio.to_thread(outbox.emailed_recently, s, to):
            notes.append(f"held back the one-off email to {item['name']}: emailed in the last 2 days")
        else:
            await asyncio.to_thread(outbox.send, s, item["to"], item["subject"], item["body"])
            await asyncio.to_thread(outbox.record_sent, s, None, item["name"], item["to"], False)
            notes.append(f"checked and sent the one-off email to {item['name']} ({item['to'].split('@')[1]}): "
                         f"\"{item['subject']}\"")
    b.set("warden.manual", [])
    return notes


async def _daily_send_watch(ctx: Ctx, now, sent_today: int) -> bool:
    """Owner, 30 Nov 2026: "Make sure emails get sent out everyday". From 25 to 27 Nov Vera sent nothing for three
    weekdays and no one was told. Now, when nothing has gone by 11:00, she looks much harder for businesses (more
    websites checked per run) and asks Hawk for fresh leads; at 12:00 and again at 15:00 with still nothing sent,
    the owner's phone gets told why. Returns True while the day is stalled."""
    from hq import outbox
    b = ctx.brain
    day = now.date().isoformat()
    if sent_today or now.hour < 11:
        return False
    b.set(f"warden.deep.{day}", True)  # _send_free_first checks far more websites while this is set
    if not b.get(f"warden.hawk_nudged.{day}"):
        b.set(f"warden.hawk_nudged.{day}", True)
        try:
            asyncio.get_running_loop().create_task(scout(ctx))
            b.log("warden", "no emails sent yet today, so I asked Hawk for fresh leads", "warn")
        except Exception:
            pass
    for hour in (11, 15):  # owner, 30 Nov 2026: "an 11am alert to my phone if no emails have gone out"
        if now.hour >= hour and not b.get(f"warden.alerted.{day}.{hour}"):
            b.set(f"warden.alerted.{day}.{hour}", True)
            why = b.get(f"warden.why_none.{day}") or "nothing passed the checks"
            kind = "follow-ups" if outbox.weekend(now) else "new emails"
            note = f"No {kind} have gone out yet today ({now.strftime('%H:%M')}). Vera's last answer: {why}."
            b.log("warden", note, "warn")
            try:
                import alerts
                await alerts.push(ctx.settings, note, "lead")
            except Exception:
                pass
    return True


async def _send_one(ctx: Ctx, open_: list[str] | None = None) -> str:
    """The next email that passes, from the kinds still under today's limit ("first email", "follow-up"), whichever
    has had fewer today going first. Held-back ones are noted and passed over, so the next lead gets its turn."""
    from hq import outbox
    open_ = open_ or ["follow-up", "first email"]
    said = ""
    for kind in sorted(open_, key=lambda k: outbox.sent_today_of(ctx, k)):
        said = await (_send_follow_up(ctx) if kind == "follow-up" else _send_first(ctx))
        if said.startswith("sent"):
            return said
    return said


async def _send_follow_up(ctx: Ctx) -> str:
    from hq import outbox
    s, b = ctx.settings, ctx.brain
    today = outbox.uk_now().date().isoformat()
    due = _due_by_email(s)
    if outbox.weekend(outbox.uk_now()):  # at the weekend the likeliest to reply go first
        due = outbox.likeliest_first(s, due)
    uk = b.get("settings.uk_only")  # owner, 22 Dec 2026: UK leads only
    for row in due:  # an email follow-up that's due
        if uk and not outbox.uk_lead(row):
            continue
        if b.get(f"held.{row['email'].lower()}") == today:  # held back today: try again tomorrow
            continue
        if outbox.free_offer_lead(b, row["email"]):  # owner, 24 Nov 2026: free-offer leads hear about the free offer
            made = outbox.free_offer_follow_up(s, row)
            if made:
                said = await _vet_and_send(ctx, None, row["name"], row["email"], *made, "", first=False, row=row,
                                           free=True)
                if said.startswith("sent"):
                    return said
                b.set(f"held.{row['email'].lower()}", today)
            continue
        fresh = ""
        if handmade_only(b):  # 11 Nov 2026: no old-style rebuilds; the follow-up carries the mock-up they already have
            pass
        elif b.get(f"held_mockup.{row['email'].lower()}") != today:
            try:  # owner, 29 Oct 2026: follow-ups carry a mock-up made with the new designer
                fresh = await outbox.refresh_mockup(ctx, row)
            except Exception as e:  # e.g. the API credit ran out: the follow-up goes with the mock-up they had
                b.log("warden", f"couldn't make {row['name']} an updated mock-up: {e}"[:300], "warn")
            if not fresh:
                b.set(f"held_mockup.{row['email'].lower()}", today)
        link = fresh or b.get(f"mockup.{row['name'].lower()}", "")
        v2 = outbox.new_emails(b) and bool(link)  # the short follow-ups need the concept link
        made = (outbox.follow_up_email_v2(s, row, link, b) if v2 else
                outbox.follow_up_email(s, row["name"], link, updated=bool(fresh)))
        if made:
            said = await _vet_and_send(ctx, None, row["name"], row["email"], *made, link, first=False, row=row,
                                       updated=bool(fresh), **({"v2": True} if v2 else {}))
            if said.startswith("sent"):
                return said
            b.set(f"held.{row['email'].lower()}", today)
    return "no follow-ups due right now"


def handmade_only(b) -> bool:
    """Owner, 9-11 Nov 2026: mock-ups are bespoke 3D pages built to the raised standard, not the old auto-built ones.
    While this is on, Vera emails only leads whose page is ready (brain key ready.<lead id> = its link) and never
    builds or rebuilds a mock-up herself."""
    return bool(b.get("settings.handmade_mockups", True))


BARBER_EVERY = 12  # owner, 11 Nov 2026: "Make the ones to barbershops be 1/12 ration too many barbers are being emailed"


def is_barber(p: dict) -> bool:
    return bool(re.search(r"barber", f"{p.get('kind', '')} {p.get('name', '')}", re.I))


def barber_allowed(b) -> bool:
    """At most one barbershop in any BARBER_EVERY first emails in a row."""
    recent = b.get("warden.first_kinds", []) or []
    return not any(recent[-(BARBER_EVERY - 1):])


def change_alarms(rows: list[dict], b, now_ms: int) -> list[str]:
    """What to tell the owner about clients' change requests (owner, 30 Nov 2026: "any changes you want we will be able
    to make the changes for you within 2 hours"): a new one, 30 minutes left, late, and approved (put it live). Each
    once; a request sent back for more changes gets a fresh 2 hours."""
    from datetime import datetime
    out = []
    when = lambda ms: datetime.fromtimestamp(ms / 1000).strftime("%H:%M")
    for r in rows:
        rid, status, due = r.get("id"), r.get("status"), r.get("due_at") or 0
        what = f"#{rid} ({r.get('kind') or 'change'} for {r.get('website') or 'a client'})"
        if status in ("received", "in progress", "revise") and due:
            if b.get(f"changes.new.{rid}.{due}") is None:
                b.set(f"changes.new.{rid}.{due}", True)
                again = "More changes asked on" if status == "revise" else "New change request"
                out.append(f"{again} {what}. Send the preview by {when(due)}: owner area, Change requests.")
            elif 0 < due - now_ms <= 30 * 60000 and not b.get(f"changes.soon.{rid}.{due}"):
                b.set(f"changes.soon.{rid}.{due}", True)
                out.append(f"30 minutes left on {what}: the preview is due at {when(due)}.")
            elif due < now_ms and not b.get(f"changes.late.{rid}.{due}"):
                b.set(f"changes.late.{rid}.{due}", True)
                out.append(f"{what} is past its 2 hours (due {when(due)}). Send the preview as soon as you can.")
        if status == "approved" and not b.get(f"changes.approved.{rid}"):
            b.set(f"changes.approved.{rid}", True)
            out.append(f"{what} was APPROVED by the client: put it live, then press \"It's live\" in the owner area.")
    return out


async def change_alarm(ctx: Ctx) -> list[str]:
    """Reads open change requests from the website's database and pushes each alarm to the owner's phone."""
    import time as _time
    import alerts
    import kinetic_site
    since = int(_time.time() * 1000) - 3 * 86400000
    rows = await asyncio.to_thread(kinetic_site.wrangler,
                                   "SELECT id, website, kind, status, created_at, due_at, approved_at FROM change_requests "
                                   f"WHERE live_at IS NULL AND created_at > {since}")
    notes = change_alarms(rows, ctx.brain, int(_time.time() * 1000))
    for note in notes:
        await alerts.push(ctx.settings, note, "lead")
    return notes


async def free_form_yeses(ctx: Ctx) -> list[str]:
    """Businesses that said yes to the free website offer on kineticwebdesigns.co.uk/free/ count towards the 100, and
    the owner's phone is told (owner, 30 Nov 2026)."""
    import json as _json
    import time as _time
    import alerts
    import kinetic_site
    from hq import outbox
    b = ctx.brain
    since = int(_time.time() * 1000) - 7 * 86400000
    rows = await asyncio.to_thread(kinetic_site.wrangler,
                                   f"SELECT id, business, email, data, created_at FROM briefs WHERE created_at > {since}")
    notes = []
    for r in rows:
        try:
            data = _json.loads(r.get("data") or "{}")
        except ValueError:
            continue
        if not data.get("freeOffer") or b.get(f"free_form.seen.{r['id']}"):
            continue
        b.set(f"free_form.seen.{r['id']}", True)
        from hq import drafts  # owner, 9 Dec 2026: their first draft starts from Google + this form
        drafts.from_free_form(b, r["id"], {**data, "business": data.get("business") or r.get("business") or ""})
        closed = outbox.note_free_yes(b, r.get("business") or "", (r.get("email") or "").lower())
        note = f"FREE OFFER YES: {r.get('business')} filled in the form ({r.get('email')}). Their details and photos are in your email."
        notes.append(note + (f" {closed}" if closed.startswith("FREE OFFER FULL") else ""))
        await alerts.push(ctx.settings, note, "lead")
    return notes


LIVE_PLANS = ("active", "trialing", "past_due")


def report_email(name: str, site: str, month: str, visits: dict | None, speed: dict | None, changes: list[dict]) -> tuple[str, str]:
    """A subscriber's monthly report (owner, 30 Nov 2026: "visitors, speed score, changes made that month"). Only real
    numbers: anything we don't have yet is said plainly instead of guessed."""
    lines = [f"Hi{' ' + name.split()[0] if name else ''},", "",
             f"Here's how {site or 'your website'} did in {month}.", ""]
    if visits and visits.get("views"):
        lines.append(f"Visitors: {visits['visitors']:,} people looked at {visits['views']:,} pages.")
    else:
        lines.append("Visitors: we'll show these from next month, once our visit counter is on your website.")
    if speed and speed.get("ok"):
        probs = [x.get("line") for x in speed.get("problems") or [] if x.get("line")]
        lines.append(f"Website check: {speed['score']} out of 100, and it answered in {speed['seconds']} seconds."
                     + (f" Worth fixing: {probs[0]}" if probs else " No big problems found."))
    else:
        lines.append("Website check: we couldn't open your website when we checked. We're looking into it.")
    if changes:
        lines += ["", f"Changes we made for you ({len(changes)}):"]
        lines += [f"- {c.get('kind') or 'Change'}: {str(c.get('details') or '').strip()[:140]}" for c in changes]
    else:
        lines += ["", "Changes: none this month. Whatever you'd like changed, send it from your account and we'll send "
                      "you a preview within 2 hours."]
    from hq import outbox
    from hq import referrals
    lines += ["", outbox.WHAT_WE_DO, "", referrals.REPORT_LINE,  # owner, 7 Dec 2026: a free month per referral
              "", outbox.SUBSCRIBER_LINE]  # owner, 30 Nov 2026: subscribers can cancel
    lines += ["", "Your account: https://kineticwebdesigns.co.uk/account/", "", "Thanks,", "Alfred, Kinetic Web Designs",
              "07769 789011", "https://kineticwebdesigns.co.uk"]
    return f"Your website in {month}: {site or 'monthly report'}", "\n".join(lines)


async def monthly_reports(ctx: Ctx) -> list[str]:
    """On the 1st (from 9:00), every subscriber with a live plan gets last month's report, once."""
    import time as _time
    from datetime import datetime, timedelta
    import kinetic_site
    from hq import outbox
    b, s = ctx.brain, ctx.settings
    now = outbox.uk_now()
    if now.day != 1 or now.hour < 9:
        return []
    last = (now.replace(day=1) - timedelta(days=1))
    key = f"reports.sent.{last.strftime('%Y-%m')}"
    if b.get(key):
        return []
    start = datetime(last.year, last.month, 1)
    end = datetime(now.year, now.month, 1)
    ms = lambda d: int(_time.mktime(d.timetuple()) * 1000)
    q = lambda sql: asyncio.to_thread(kinetic_site.wrangler, sql)
    subs = [r for r in await q("SELECT id, email, name, website, status FROM subscriptions") if r.get("status") in LIVE_PLANS]
    visits = {r["site"]: r for r in await q(
        f"SELECT site, SUM(views) AS views, SUM(visitors) AS visitors FROM site_visits WHERE day >= {int(start.strftime('%Y%m%d'))} "
        f"AND day < {int(end.strftime('%Y%m%d'))} GROUP BY site")}
    changes = await q(f"SELECT email, kind, details, live_at FROM change_requests WHERE live_at >= {ms(start)} AND live_at < {ms(end)}")
    notes, month = [], last.strftime("%B %Y")
    for sub in subs:
        email = str(sub.get("email") or "").strip()
        if not email:
            continue
        site = str(sub.get("website") or "").replace("https://", "").replace("http://", "").strip("/").replace("www.", "")
        speed = None
        if site:
            try:
                r = await ctx.http.get("https://kineticwebdesigns.co.uk/api/site-check", params={"url": site}, timeout=30)
                speed = r.json()
            except Exception:
                speed = None
        mine = [c for c in changes if str(c.get("email") or "").lower() == email.lower()]
        subject, body = report_email(str(sub.get("name") or ""), site, month, visits.get(site), speed, mine)
        await asyncio.to_thread(outbox.send, s, email, subject, body)
        notes.append(f"sent {site or email} their {month} report")
    b.set(key, True)
    if notes:
        import alerts
        await alerts.push(s, f"Monthly reports sent to {len(notes)} subscribers for {month}.", "lead")
    return notes or [f"no subscribers with a live plan to send a {month} report to"]


def note_first_sent(b, p: dict) -> None:
    recent = (b.get("warden.first_kinds", []) or []) + [is_barber(p)]
    b.set("warden.first_kinds", recent[-50:])


async def _send_first(ctx: Ctx) -> str:
    from hq import outbox
    s, b = ctx.settings, ctx.brain
    looked = 0
    await outbox.check_companies(ctx)  # UK leads that are limited companies can be emailed too (PECR)
    handmade = handmade_only(b)
    free_said = ""
    if outbox.free_offer_on(b) and not (handmade and concept_first(b)):  # owner, 24 Nov 2026: the offer email first
        said = await _send_free_first(ctx)
        if said.startswith("sent") or not handmade:
            return said
        free_said = said
    for p in outbox.candidates(s, outbox.limited_companies(b)):  # 2. a first email to the best fresh lead we can email
        await asyncio.sleep(0)  # 15 Dec 2026: thousands of leads are skipped before one is sent; let HQ answer meanwhile
        if b.get(f"skip.{p['id']}"):
            continue
        if is_barber(p) and not barber_allowed(b):  # not skipped for good: their turn comes after 11 non-barbers
            continue
        if handmade:  # owner, 11 Nov 2026: emails go only with the new bespoke 3D mock-ups ("This standard ok you can
            ready = b.get(f"ready.{p['id']}")  # start making emails to send out"); old-style pages aren't built
            if not ready:
                continue
            to = b.get(f"ready_email.{p['id']}") or await outbox.email_for(ctx, p)
            if not to or outbox.already_emailed(s, to):
                b.set(f"skip.{p['id']}", "no email address, or that inbox was already emailed")
                continue
            b.set(f"mockup.{p['name'].lower()}", ready)
            v2 = outbox.new_emails(b)  # owner, 15 Dec 2026: the short emails, once the owner says go
            subject, body = (outbox.first_email_v2(s, p, ready, b, to) if v2 else outbox.first_email(s, p, ready, b))
            facts = {**p, "site_check": outbox.praise_and_gap(p, b)[1], "free_mockup_we_made": ready}
            said = await _vet_and_send(ctx, facts, p["name"], to, subject, body, ready, first=True, **({"v2": True} if v2 else {}))
            if said.startswith("sent"):
                note_first_sent(b, p)
                return said
            continue
        looked += 1
        if looked > 40:  # leads with no email don't count towards the limit: keep looking, next run carries on
            break
        to = await outbox.email_for(ctx, p)
        if not to:
            b.set(f"skip.{p['id']}", "no email address found")
            continue
        twin = outbox.already_emailed(s, to)
        if twin:
            b.set(f"skip.{p['id']}", f"same inbox as {twin}, already emailed")
            continue
        try:
            link = await outbox.make_mockup(ctx, p)  # Iris builds and checks it
        except Exception as e:  # e.g. the API credit ran out (30 Oct 2026): follow-ups still go, the lead keeps its turn
            b.log("warden", f"couldn't build a mock-up for {p['name']}, so no new email this round: {e}"[:300], "warn")
            if "credit balance" not in str(e):  # anything else (2 Nov: a crashing page): the next lead gets its turn,
                tries = b.get(f"build_fails.{p['id']}", 0) + 1  # and after a second failure this one is dropped
                b.set(f"build_fails.{p['id']}", tries)
                if tries >= 2:
                    b.set(f"skip.{p['id']}", f"the mock-up build failed twice: {str(e)[:120]}")
                return f"no new email this round: the mock-up for {p['name']} failed"  # one failed build per round, at most
            return "no new email: the mock-up builder isn't available"
        if not link:
            b.set(f"skip.{p['id']}", "the mock-up didn't pass Iris's checks")
            continue
        if b.get(f"strong_site.{p['id']}"):
            b.set(f"skip.{p['id']}", "their website is already strong: not an easy win")
            continue
        await asyncio.to_thread(outbox.deploy_site)
        b.set(f"mockup.{p['name'].lower()}", link)
        v2 = outbox.new_emails(b)
        subject, body = (outbox.first_email_v2(s, p, link, b, to) if v2 else outbox.first_email(s, p, link, b))
        # what our check of their site found goes to the editor as a fact (2 Nov: '© 2023' was held as made up)
        facts = {**p, "site_check": outbox.praise_and_gap(p, b)[1], "free_mockup_we_made": link}
        said = await _vet_and_send(ctx, facts, p["name"], to, subject, body, link, first=True, **({"v2": True} if v2 else {}))
        if said.startswith("sent"):
            note_first_sent(b, p)
            return said
    if handmade and concept_first(b) and outbox.free_offer_on(b):
        # owner, 9 Dec 2026: no concept ready to send (the builders work 3am to 6am), so the offer email goes instead,
        # and the day's emails never drop to zero while the builders catch up. Turning the offer off in HQ stops it.
        said = await _send_free_first(ctx)
        if said.startswith("sent"):
            return said
        free_said = said
    if handmade:
        return (f"free offer: {free_said}; " if free_said else "") + "no hand-built 3D mock-ups waiting to be emailed"
    return "no fresh leads with an email address right now (Hawk will find more)"


def concept_first(b) -> bool:
    """Owner, 9 Dec 2026: "all emails get a concept, even if that means fewer emails per day". A lead's first email
    waits for its concept (built and checked by Iris's builders, brain ready.<id>); the offer email with no concept
    goes only when no concept is ready to send, and only while the offer is switched on (settings.free_offer)."""
    return bool(b.get("settings.concept_first", True))


def being_built(b, lead_id) -> bool:
    """The lead is queued for (or getting) its concept, so it waits for that instead of the offer email."""
    key = f"email:{str(lead_id).strip().lower()}"
    return any(i.get("key") == key for i in [*(b.get("builds.queue") or []), *(b.get("builds.active") or {}).values()])


async def _send_free_first(ctx: Ctx) -> str:
    """The free website offer (owner, 24 Nov 2026): the owner's email to a business whose website our audit marked
    weak, in a country where a cold email is legal. No mock-up. Stops by itself after 100 say yes (owner, 24 Nov: "First 100 people")."""
    from hq import outbox
    s, b = ctx.settings, ctx.brain
    today = outbox.uk_now().date().isoformat()
    looked = 0
    leads = outbox.candidates(s, outbox.limited_companies(b))
    is_trade = lambda p: bool(re.search(dict(outbox.TRADE_GROUPS)["trades"], f"{p.get('kind', '')} {p.get('name', '')}", re.I))
    leads = sorted(leads, key=lambda p: not is_trade(p))  # owner, 24 Nov 2026: "make sure its trades first"
    audits = 0
    for p in leads:
        if b.get(f"skip.{p['id']}") or b.get(f"strong_site.{p['id']}"):
            continue
        if concept_first(b) and (b.get(f"ready.{p['id']}") or being_built(b, p["id"])):
            continue  # owner, 9 Dec 2026: its concept is built or on the way, so it gets the concept email instead
        if not p.get("audit") and b.get(f"audit.{p['id']}"):
            p["audit"] = b.get(f"audit.{p['id']}")
        # Leads whose website hasn't been checked yet are checked now, trades first (they're sorted first). 30 Nov
        # 2026: only trades were checked, so from 25 Nov the offer ran dry with 370 other leads never looked at.
        if not p.get("audit") and p.get("website") and audits < (25 if b.get(f"warden.deep.{today}") else 8) and (b.get(f"audit_failed.{p['id']}") or 0) < 2:
            audits += 1
            import kinetic_find as kf
            try:
                p["audit"] = await asyncio.wait_for(kf.audit_url(ctx.http, p["website"]), 45)
                b.set(f"audit.{p['id']}", p["audit"])
            except Exception:  # a site that won't load is tried once more on a later run, then left
                b.set(f"audit_failed.{p['id']}", (b.get(f"audit_failed.{p['id']}") or 0) + 1)
                continue
        if not outbox.weak_site(p):
            continue
        if is_barber(p) and not barber_allowed(b):
            continue
        looked += 1
        if looked > 25:  # leads with no email address: the next run carries on
            break
        to = await outbox.email_for(ctx, p)
        if not to:
            b.set(f"skip.{p['id']}", "no email address found")
            continue
        twin = outbox.already_emailed(s, to)
        if twin:
            b.set(f"skip.{p['id']}", f"same inbox as {twin}, already emailed")
            continue
        site = (p.get("website") or "").lower()
        if (not re.search(r"[A-Za-z]{3}", outbox._base_name(p))  # 24 Nov 2026: a Thai-script name went in the subject
                or (to.split("@")[-1] not in outbox.FREE_MAIL and to.split("@")[-1].split(".")[-2] not in site)):
            # ...and a Rentokil address for a local branch: the inbox must be the business's own (or a free mail box)
            b.set(f"skip.{p['id']}", "free offer: name not in English letters, or the email isn't the business's own")
            continue
        subject, body = outbox.free_offer_email(s, p)
        facts = {**p, "site_check": kf_line(p), "free_offer": True}
        said = await _vet_and_send(ctx, facts, p["name"], to, subject, body, "", first=True, free=True)
        if said.startswith("sent"):
            b.set(f"free_offer.sent.{to.lower().strip()}", today)
            note_first_sent(b, p)
            return said
    return "no businesses with weak websites waiting for the free offer (Hawk will find more)"


def kf_line(p: dict) -> str:
    import kinetic_find as kf
    return kf.biggest_problem(p).get("line") or ""


def _due_by_email(s) -> list[dict]:
    import kinetic_outreach as tracker
    rows, seen = [], set()
    for r in tracker.due_rows(s):  # one follow-up per inbox, even when two branches share it
        if r.get("channel") == "email" and r.get("email") and r["email"].lower() not in seen and not r.get("bounced"):
            seen.add(r["email"].lower())
            rows.append(r)
    return rows


def _town_of(ctx: Ctx, p: dict | None, row: dict | None, name: str) -> str:
    """19 Dec 2026: the lead's town, so the name check accepts "My Locksmith" for "My Locksmith Miami". Follow-ups
    come with only their outreach row, so the prospect is looked up from it."""
    if p and p.get("town"):
        return p["town"]
    try:
        import kinetic_store as st
        found = st.find_prospect(st.rows_of(ctx.settings, st.PROSPECTS), (row or {}).get("prospect") or name) or {}
        return found.get("town") or ""
    except Exception:
        return ""


async def _vet_and_send(ctx: Ctx, p: dict | None, name: str, to: str, subject: str, body: str, link: str,
                        first: bool, row: dict | None = None, updated: bool = False, free: bool = False,
                        v2: bool = False) -> str:
    from hq import outbox
    b = ctx.brain
    # US and Canadian law (CAN-SPAM, CASL) need a postal address; Alfred's template only asks for it there
    postal = b.get("settings.postal_address", "")
    if postal:
        body = body.replace("[your postal address]", postal)
    why = await asyncio.to_thread(outbox.blocked, ctx.settings, to, name)
    if why:  # owner, 30 Nov 2026: never email anyone marked not interested, declined or opted out
        if p:
            b.set(f"skip.{p['id']}", "blocked: " + why)
        b.log("warden", f"blocked the email to {name}: {why}", "info")
        return f"held back {name} (blocked: {why})"
    bad = await asyncio.to_thread(outbox.address_problem, to)
    if bad:  # owner, 4 Dec 2026: don't send to an address that can't receive mail (bounces hurt Alfred's Gmail)
        if p:
            b.set(f"skip.{p['id']}", "bad address: " + bad)
        b.log("warden", f"held back the email to {name}: {to} looks undeliverable ({bad})", "warn")
        return f"held back {name} (bad address: {bad})"
    if await asyncio.to_thread(outbox.emailed_recently, ctx.settings, to):
        b.log("warden", f"held back the email to {name}: {to} already had an email from us in the last 2 days", "info")
        return f"held back {name}"
    from hq import cloud_backup
    if cloud_backup.enabled(b) and await cloud_backup.in_reserve(ctx, to):  # only its claim may send it: never twice
        return f"held back {name} (already checked and waiting in the cloud reserve)"
    problems = (outbox.rule_check_v2(subject, body, link, first, name=name) if v2 else
                outbox.rule_check(subject, body, link, first, free, name=name))
    for wrong in (outbox.name_problem(f"{subject}\n{body}", name, _town_of(ctx, p, row, name)),
                  outbox.rating_problem(subject, body, p)):  # 19 Dec 2026: short follow-ups name them in the subject
        if wrong:
            problems.append(wrong)
    if problems:
        if p:
            b.set(f"skip.{p['id']}", "failed checks: " + ", ".join(problems))
        b.log("warden", f"held back the email to {name}: " + ", ".join(problems), "warn")
        return f"held back {name}"
    dead = await outbox.link_problem(ctx.http, link)
    if dead:  # 4 Dec 2026: not skipped for good; it's tried again once the page is back
        today = outbox.uk_now().date().isoformat()
        if b.get(f"deadlink.{to.lower()}") != today:
            b.set(f"deadlink.{to.lower()}", today)
            b.log("warden", f"held back the email to {name}: {dead}", "warn")
        return f"held back {name} ({dead})"
    facts = p or {"name": name, "country": (row or {}).get("country", ""),
                  "first_email_sent": (row or {}).get("contacted", ""), "messages_so_far": (row or {}).get("messages", 0),
                  **({"made_them_an_updated_mockup": True} if updated else {}),
                  **({"free_offer": True} if free else {}),
                  # 8 Nov 2026: without this the editor held 40 follow-ups as "mock-up link not in the facts"
                  **({"free_mockup_we_made": link} if link else {})}
    ok, why = await outbox.ai_check(ctx, facts, subject, body)
    if not ok:
        # 16 Nov 2026: an API hiccup ("the AI check couldn't run") dropped ready leads for good; they wait instead
        if p and not why.startswith("the AI check couldn't run"):
            b.set(f"skip.{p['id']}", "editor said no: " + why)
        b.log("warden", f"held back the email to {name}. Editor's note: {why}", "warn")
        return f"held back {name}"
    reserve = cloud_backup.RESERVE.get()
    if reserve:  # checked for the cloud reserve: it waits there, and the PC or the cloud sends it (once) on the day
        item = cloud_backup.make_item(ctx, reserve["day"], reserve["kind"], name, to, subject, body,
                                      {**(p or {}), **({"free_offer": True} if free else {})})
        b.set(f"cloud.item.{item['id']}", item)
        await cloud_backup.upload(ctx, item)
        b.log("warden", f"checked the {reserve['kind']} to {name} and put it in the cloud reserve for {reserve['day']}",
              "info")
        return f"sent to the reserve: {name}"
    await asyncio.to_thread(outbox.send, ctx.settings, to, subject, body)
    await asyncio.to_thread(outbox.record_sent, ctx.settings, p, name, to, first)
    if v2 and first:  # the A/B subject this lead got, to compare replies later
        outbox.note_subject(b, to, subject)
    kind = "first email" if first else "follow-up"
    b.log("warden", f"checked and sent the {kind} to {name} ({to.split('@')[1]}): \"{subject}\"", "win",
          {"lead": name, "type": kind, "link": link})
    return f"sent the {kind} to {name}"


async def wren_status(ctx: Ctx) -> str:
    """Wren, Instagram outreach (owner, 7 Dec 2026): her numbers and the evening count (hq/wren)."""
    from hq import wren
    return await wren.run(ctx)


async def _medic(ctx: Ctx) -> str:
    from hq import doctor
    return await doctor.medic(ctx)


def roster() -> list[Agent]:
    return [
        Agent("ceo", "Atlas", "CEO", "👑", "#f5c84c", "Reads the brain each morning and sets the day's 3 priorities.",
              times=("07:55",), run=ceo),
        Agent("scout", "Hawk", "Lead Hunter", "🦅", "#4cc9f0",
              "Finds fresh businesses with weak or no websites, UK and worldwide, two cities a run when the Google "
              "limit allows. With his 4 assistants Kite, Vale, Falcon and Owl working alongside him: Kite and Vale "
              "dig out email addresses for Vera, Falcon audits websites four at a time for the free rebuild offer, and Owl checks "
              "Instagram accounts are active before they go on the DM list.",
              # 4 Nov 2026: four runs a day ran Vera out of leads by 1pm; now every hour of the working day
              times=SCOUT_TIMES, max_minutes=45, run=scout),
        Agent("closer", "Blade", "Closer", "🗡️", "#f72585", "Each morning: your Instagram DM list (with @names and mock-ups), plus follow-ups due. Drafts only.",
              times=("09:05", "13:05"), run=closer),
        Agent("concierge", "Echo", "Concierge", "💬", "#b5179e", "Watches Instagram DMs and comments Alfred answers; flags what needs you.",
              every=2, run=concierge),
        Agent("analyst", "Ledger", "Analyst", "📊", "#4ade80", "Sign-ups, briefs, payments and the five weekly numbers.",
              times=("07:45",), run=analyst),
        Agent("studio", "Reel", "Studio", "🎬", "#fb923c", "Today's posts, times and captions.",
              times=("08:40", "17:40"), run=studio),
        Agent("guardian", "Sentinel", "Guardian", "🛡️", "#94a3b8", "Keeps Alfred, the free AI, the website and every connection up.",
              every=5, run=guardian),
        Agent("warden", "Vera", "Quality Control", "🔍", "#a78bfa",
              "Double-checks every email (house rules plus a strict AI editor) and sends the ones that pass, within safe daily limits.",
              every=15, hours=(9, 18), max_minutes=45, run=warden),
        Agent("designer", "Iris", "Concept Builder", "🎨", "#f4a261",
              "Builds each business its own mock-up before Vera emails it, and on weekends for businesses already "
              "emailed without one. With her 4 assistant builders (Ivy, Isla, Indie, Wynn) she builds 5 mock-ups at "
              "once: yes-drafts first, then email leads, then Instagram DMs. (Bark left 10 Dec.)",
              every=60, hours=(8, 20), run=designer),
        Agent("payments", "Penny", "Payments", "💷", "#22c55e",
              "Watches card payments: deposit paid, start the project; finished, send the final payment link.",
              every=10, hours=(7, 23), run=payments),
        Agent("client_care", "Haven", "Client Care", "🤝", "#38bdf8",
              "Client change requests done within 2 hours, and each subscriber's monthly report on the 1st.",
              every=5, run=client_care),
        Agent("reviews", "Star", "Reviews", "⭐", "#facc15",
              "When a client pays off their work, drafts their thank-you and review request for you to send.",
              every=30, hours=(9, 20), run=reviews),
        Agent("wren", "Wren", "Instagram Outreach", "🐦", "#e1306c",
              "Runs our Instagram outreach on @kineticwebdesigns at a human pace (9am-7pm, 3-10 minutes between "
              "actions, safe daily caps). With her 3 assistants: Robin warms each account up (follow, likes, one real "
              "comment), Finch writes the short first DM, story replies and comments, and Jay reads replies, sorts "
              "yes / no, tells you with a ready answer, compares reply rates and stops everything at any Instagram "
              "warning. The browser work is the wren-instagram scheduled task in Chrome.",
              every=30, run=wren_status),
        Agent("medic", "Medic", "HQ Doctor", "🩺", "#f87171",
              "Checks the whole office every 5 minutes: works out why an agent keeps failing and fixes it (fresh "
              "connection, another go), runs it again straight away, starts any that missed their turn and frees any "
              "stuck one. What it can't fix goes to your phone with the cause and what to do. The watchdog restarts "
              "HQ itself if it ever crashes or freezes.",
              every=5, run=_medic),
        Agent("tidy", "Tidy", "PC Tidy", "🧹", "#94a3b8",
              "Deletes finished TikToks, YouTube Shorts, covers and thumbnails from the PC 24 hours after they're made "
              "(they go to your phone). Never touches your recordings or long YouTube videos.",
              times=("10:20",), run=tidy),
    ]
