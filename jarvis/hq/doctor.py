"""Medic: HQ works out why something broke and fixes it (owner, 10 Dec 2026: "Make HQ be able to debug itself and
solve its functionality if there's a problem").

hq/watchdog.py already stops runs that hang (time limits), closes runs left open by a restart, and restarts HQ from
outside when it crashes or freezes. Medic is the doctor inside the office, an agent of its own every 5 minutes:
- an agent that failed twice in a row gets its error read and the matching fix (a fresh internet connection, another
  go after the database was busy or a site timed out), then is run again straight away instead of waiting its turn;
- an agent that should have run but didn't (its schedule got stuck) is started;
- an agent still marked "working" long past its time limit is freed.
What it can't fix itself (a refused log-in, a missing download, a full disk) goes in the phone alert the watchdog
already sends after the third failure, now with the cause and what fixes it.
Medic never changes HQ's code, never pauses an agent and never sends anything to customers.
"""

from __future__ import annotations

import asyncio
import re
from datetime import datetime

FAILS_BEFORE_FIX = 2          # failed runs in a row before Medic steps in
RETRY_GAP = 15 * 60           # seconds between Medic's tries on the same agent
TRIES_BEFORE_ALERT = 3        # tries in a day before the owner's phone hears about it
INTERRUPTED = "HQ restarted before this run finished"  # what watchdog.close_stale_runs writes


def run_limit(agent) -> int:
    """Seconds one run of this agent may take before HQ stops it (its max_minutes)."""
    return int(getattr(agent, "max_minutes", 30)) * 60


# ---- what went wrong, and what fixes it ----
# (pattern in the error, short cause, fix Medic applies, what the owner needs to do if it keeps happening)
PROBLEMS = (
    (r"client has been closed|event loop is closed|connecterror|remoteprotocolerror|connection (reset|refused|aborted)"
     r"|readerror|writeerror|pooltimeout|getaddrinfo|name resolution|network is unreachable",
     "the internet connection dropped", "fresh_http",
     "check the PC's internet connection"),
    (r"database is locked|database table is locked|disk i/o error",
     "the HQ database was busy", "retry",
     "close any program that has the HQ brain file open"),
    (r"timed out|timeout|took longer than",
     "it took too long (a website or mailbox didn't answer)", "retry",
     "nothing yet: it usually clears by itself"),
    (r"429|rate.?limit|quota|too many requests|resource.?exhausted",
     "a service said slow down (too many requests)", "retry",
     "nothing: it waits and tries again"),
    (r"authenticat|invalid credentials|401|403|forbidden|unauthori[sz]ed|app password|login failed",
     "a log-in was refused", "report",
     "sign in again or renew the key/app password for that service"),
    (r"modulenotfounderror|no module named|importerror",
     "a download HQ needs is missing", "report",
     "update HQ (it reinstalls what's missing)"),
    (r"no space left|disk full|errno 28",
     "the PC's disk is full", "report",
     "free some disk space on the PC"),
    (r"permissionerror|access is denied|errno 13",
     "Windows blocked a file", "retry",
     "close the file if it's open in Excel or another program"),
    (r"filenotfounderror|no such file",
     "a file HQ expects is missing", "retry",
     "check the file wasn't moved or deleted"),
)


def diagnose(error: str) -> dict:
    """The likeliest cause of an agent's error and the fix for it, in plain words."""
    low = (error or "").lower()
    for pattern, cause, fix, owner in PROBLEMS:
        if re.search(pattern, low):
            return {"cause": cause, "fix": fix, "owner": owner}
    return {"cause": "an unexpected error", "fix": "retry", "owner": "nothing yet: the details are in the HQ feed"}


def failing_streak(brain, key: str, n: int = 6) -> list[dict]:
    """The agent's latest runs that failed one after another (newest first). Runs cut short by a restart don't count."""
    out = []
    for r in brain.recent_runs(key, n):
        if r.get("finished") is None:
            continue
        if r.get("ok"):
            break
        if str(r.get("result") or "").startswith(INTERRUPTED):
            continue
        out.append(r)
    return out


def overdue(agent, brain, now: datetime) -> bool:
    """An every-N-minutes agent that should have run well before now but hasn't (its schedule got stuck)."""
    if not agent.every or agent.running or not (agent.hours[0] <= now.hour < agent.hours[1]):
        return False
    if brain.get(f"paused.{agent.key}", False):
        return False
    last = brain.last_run(agent.key)
    if not last:
        return False
    late_after = max(3 * agent.every, agent.every + 20) * 60
    return now.timestamp() - float(last["started"]) > late_after


def fresh_http(ctx) -> None:
    """Swap HQ's internet connection for a new one (the old one may have been closed or left in a bad state)."""
    import httpx
    old = ctx.http
    ctx.http = httpx.AsyncClient(timeout=60, follow_redirects=True)
    try:
        asyncio.get_running_loop().create_task(old.aclose())
    except Exception:
        pass


async def medic(ctx) -> str:
    """Checks every agent; fixes and re-runs the ones that keep failing or got stuck; reports what it couldn't fix."""
    b = ctx.brain
    agents = getattr(ctx, "agents", None) or {}
    kick = getattr(ctx, "kick", None)
    now = datetime.now()
    day = now.date().isoformat()
    fixed, told, notes = [], [], []
    for key, agent in agents.items():
        if key == "medic":
            continue
        last = b.last_run(key)
        if agent.running and last and last.get("finished") is None and \
                now.timestamp() - float(last["started"]) > run_limit(agent) + 300:
            agent.running = False  # the time limit should have freed it; this is the belt to those braces
            b.run_finished(last["id"], False, "stopped by Medic: stuck past its time limit")
            fixed.append(f"{agent.name} was stuck, so I freed them up")
            continue
        streak = failing_streak(b, key)
        if len(streak) >= FAILS_BEFORE_FIX and not agent.running:
            if now.timestamp() - float(b.get(f"medic.tried.{key}") or 0) < RETRY_GAP:
                continue
            error = str(streak[0].get("result") or "")
            d = diagnose(error)
            tries = int(b.get(f"medic.tries.{day}.{key}") or 0) + 1
            b.set(f"medic.tries.{day}.{key}", tries)
            b.set(f"medic.tried.{key}", now.timestamp())
            if d["fix"] == "fresh_http":
                fresh_http(ctx)
            in_hours = agent.hours[0] <= now.hour < agent.hours[1]
            if d["fix"] != "report" and kick and in_hours:
                kick(key, f"Medic: {d['cause']}")
                fixed.append(f"{agent.name} failed {len(streak)} times in a row ({d['cause']}); "
                             f"{'gave HQ a fresh connection and ' if d['fix'] == 'fresh_http' else ''}ran it again")
            if (d["fix"] == "report" or tries >= TRIES_BEFORE_ALERT) and not b.get(f"medic.told.{day}.{key}"):
                b.set(f"medic.told.{day}.{key}", True)
                told.append(f"{agent.name} ({agent.title}) keeps failing: {d['cause']}. "
                            f"What fixes it: {d['owner']}. Last error: {error[:160]}")
            continue
        if overdue(agent, b, now) and kick:
            kick(key, "Medic: overdue")
            fixed.append(f"{agent.name} was overdue, so I started them")
    for note in told:  # the phone hears about it once, from the watchdog's third-failure alert
        b.log("medic", note, "error")
    for note in fixed:
        b.log("medic", note, "warn")
    b.set("medic.last", {"at": now.strftime("%H:%M"), "fixed": fixed, "told": told})
    if fixed or told:
        notes = fixed + [f"needs you: {t.split(':')[0]}" for t in told]
        return "; ".join(notes)[:480]
    return "all agents healthy"
