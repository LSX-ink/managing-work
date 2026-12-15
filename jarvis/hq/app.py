"""LSX HQ server: the agents' scheduler plus the office screen on http://127.0.0.1:8341.

Run from the jarvis folder:  python -m hq.app
Only listens on this PC. Nothing here sends messages to anyone.
"""

import asyncio
import os
import sys
import time
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

import httpx  # noqa: E402
from fastapi import FastAPI, HTTPException  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse  # noqa: E402

import memory  # noqa: E402
from config import Settings  # noqa: E402
from hq.agents import Ctx, roster  # noqa: E402
from hq.brain import Brain  # noqa: E402
from hq import freeze, watchdog  # noqa: E402
import alerts  # noqa: E402

PORT = int(os.getenv("KINETIC_HQ_PORT", "8341"))
SETTINGS = Settings()
HQ_DIR = memory.root(SETTINGS) / "LSX HQ"
BRAIN = Brain(HQ_DIR / "brain.db", journal_dir=HQ_DIR / "Journal")
AGENTS = {a.key: a for a in roster()}
TICK = 20  # seconds between schedule checks


async def run_agent(ctx: Ctx, key: str, reason: str = "schedule") -> None:
    agent = AGENTS[key]
    if agent.running:
        return
    agent.running = True
    run_id = BRAIN.run_started(key)
    BRAIN.log(key, f"{agent.name} started ({reason})", "start")
    limit = getattr(agent, "max_minutes", watchdog.DEFAULT_LIMIT)
    try:
        # 10 Dec 2026: Hawk's 10:30 run never finished and held HQ all morning, so every run has a time limit
        result = await asyncio.wait_for(agent.run(ctx), timeout=limit * 60)
        BRAIN.run_finished(run_id, True, result)
        BRAIN.log(key, f"{agent.name}: {result}", "done")
    except Exception as e:  # one agent failing never stops the office
        if isinstance(e, asyncio.TimeoutError):
            msg = f"took longer than {limit} minutes, so HQ stopped it; it runs again at its next time"
        else:
            msg = f"{type(e).__name__}: {str(e)[:300]}"
        BRAIN.run_finished(run_id, False, msg)
        BRAIN.log(key, f"{agent.name} hit a problem: {msg}", "error")
        note = watchdog.after_failure(BRAIN, key, agent.name, msg)
        if note:
            asyncio.create_task(alerts.push(SETTINGS, note, "health"))
    finally:
        agent.running = False


async def scheduler(ctx: Ctx) -> None:
    BRAIN.log("hq", "LSX HQ is open. Agents reporting for duty.", "win")
    watchdog.close_stale_runs(BRAIN)
    while True:
        try:  # 10 Dec 2026: one bad check (a busy database) used to end the scheduler silently; now it waits a tick
            BRAIN.set(watchdog.HEARTBEAT_KEY, time.time())  # the watchdog outside HQ reads this to spot a frozen office
            now = datetime.now()
            for key, agent in AGENTS.items():
                if not BRAIN.get(f"paused.{key}", False) and agent.due(BRAIN, now):
                    asyncio.create_task(run_agent(ctx, key))
        except Exception as e:
            try:
                BRAIN.set("medic.scheduler_error", f"{type(e).__name__}: {str(e)[:200]}")
            except Exception:
                pass
        await asyncio.sleep(TICK)


async def keep_scheduler(ctx: Ctx) -> None:
    """Starts the scheduler again if it ever ends."""
    while True:
        try:
            await scheduler(ctx)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            BRAIN.log("medic", f"the scheduler stopped ({type(e).__name__}); started it again", "warn")
        await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    http = httpx.AsyncClient(timeout=60, follow_redirects=True)
    ctx = app.state.ctx = Ctx(SETTINGS, BRAIN, http)
    ctx.agents = AGENTS  # 10 Dec 2026: Medic looks after every agent and can run one again straight away
    ctx.kick = lambda key, reason="Medic": asyncio.get_running_loop().create_task(run_agent(ctx, key, reason))
    task = asyncio.create_task(keep_scheduler(ctx))
    # 11 Dec 2026: HQ froze twice in a morning; this writes down what the loop was stuck on when it happens
    recorder = freeze.FreezeRecorder(asyncio.get_running_loop(), HQ_DIR,
                                     lambda: [a.name for a in AGENTS.values() if a.running]).start()
    yield
    recorder.stop()
    task.cancel()
    await ctx.http.aclose()


app = FastAPI(lifespan=lifespan)


STATIC = Path(__file__).parent / "static"


@app.get("/")
async def page():
    """The design the owner picked (1 to 7); design 1 until they choose."""
    pick = int(BRAIN.get("settings.view", 1) or 1)
    chosen = STATIC / f"v{pick}.html"
    return FileResponse(chosen if chosen.exists() else STATIC / "hq.html")


@app.get("/v/{n}")
async def design(n: int):
    f = STATIC / f"v{n}.html"
    if not f.exists():
        raise HTTPException(404, "No such design")
    return FileResponse(f)


@app.get("/static/{name}")
async def static_file(name: str):
    f = (STATIC / name).resolve()
    if f.parent != STATIC.resolve() or not f.exists():
        raise HTTPException(404, "Not found")
    return FileResponse(f)


@app.post("/api/view/{n}")
async def choose(n: int):
    if not (STATIC / f"v{n}.html").exists():
        raise HTTPException(404, "No such design")
    BRAIN.set("settings.view", n)
    BRAIN.log("hq", f"design {n} chosen for LSX HQ", "info")
    return {"view": n}


@app.get("/api/state")
async def state():
    now = datetime.now()
    agents = []
    for a in AGENTS.values():
        last = BRAIN.last_run(a.key)
        agents.append({
            "key": a.key, "division": a.division, "name": a.name, "title": a.title, "emoji": a.emoji, "colour": a.colour, "job": a.job,
            "status": "working" if a.running else ("paused" if BRAIN.get(f"paused.{a.key}", False) else
                                                    ("error" if last and last.get("ok") == 0 else "idle")),
            "last": last and {"when": datetime.fromtimestamp(last["started"]).strftime("%H:%M"),
                              "result": last.get("result") or ""},
            "next": a.next_text(BRAIN, now),
            "wins_today": BRAIN.count_today(a.key, "win"),
            "runs_today": BRAIN.runs_today(a.key),
        })
    facts = BRAIN.facts()
    pipeline, cities = {}, {}
    try:
        import kinetic_store as st
        for r in st.rows_of(SETTINGS, st.OUTREACH):
            pipeline[r.get("status", "new")] = pipeline.get(r.get("status", "new"), 0) + 1
        prospects = st.rows_of(SETTINGS, st.PROSPECTS)
        pipeline["leads"] = len(prospects)
        for p in prospects:
            town = str(p.get("town") or "").split(",")[0].strip().lower()
            if town:
                cities[town] = cities.get(town, 0) + 1
    except Exception:
        pass
    return JSONResponse({
        "pipeline": pipeline, "cities": cities,
        "outbox": {"sent_today": BRAIN.count_today("warden", "win"), "cap": facts.get("settings.send_per_day", 15)},
        "time": now.strftime("%H:%M"), "hour": now.hour, "agents": agents, "view": int(BRAIN.get("settings.view", 1) or 1),
        "divisions": sorted({a.division for a in AGENTS.values()}),
        "brain": {
            "priorities": facts.get("ceo.priorities"), "numbers": facts.get("numbers.briefing"),
            "leads_total": facts.get("leads.total"), "instagram": facts.get("ig.counts"),
            "needs_you": facts.get("ig.needs_you"), "studio": facts.get("studio.today"),
            "health": {k[7:]: v for k, v in facts.items() if k.startswith("health.") and isinstance(v, bool)},
            "settings": {"trade": facts.get("settings.trade", "barbers"),
                         "drafts_per_day": facts.get("settings.drafts_per_day", 20),
                         "videos": facts.get("settings.videos", False),
                         "send_per_day": facts.get("settings.send_per_day", 15),
                         "free_offer": facts.get("settings.free_offer") or {},
                         "concept_first": facts.get("settings.concept_first", True),
                         "mockup_host": facts.get("settings.mockup_host") or {}},
            "memories": BRAIN.events(limit=1)[0]["id"] if BRAIN.events(limit=1) else 0,
        },
    })


@app.get("/api/events")
async def events(after: int = 0, agent: str | None = None, limit: int = 80):
    return BRAIN.events(agent=agent, limit=min(limit, 300), after=after)


@app.get("/api/search")
async def search(q: str):
    return BRAIN.search(q[:80])


@app.post("/api/run/{key}")
async def run_now(key: str):
    if key not in AGENTS:
        raise HTTPException(404, "No such agent")
    asyncio.create_task(run_agent(app.state.ctx, key, "you asked"))
    return {"ok": True}


@app.post("/api/pause/{key}")
async def pause(key: str, paused: bool | None = None):
    """Toggle, or set it: ?paused=true / false (Alfred, owner 30 Nov 2026: "full access and control of all bots")."""
    if key not in AGENTS:
        raise HTTPException(404, "No such agent")
    if paused is not None and bool(BRAIN.get(f"paused.{key}", False)) == paused:
        return {"paused": paused}
    paused = not BRAIN.get(f"paused.{key}", False)
    BRAIN.set(f"paused.{key}", paused)
    BRAIN.log(key, f"{AGENTS[key].name} {'paused' if paused else 'back to work'}", "info")
    return {"paused": paused}


@app.post("/api/settings")
async def settings(body: dict):
    if "trade" in body:
        BRAIN.set("settings.trade", str(body["trade"])[:40].strip() or "barbers")
    if "drafts_per_day" in body:
        BRAIN.set("settings.drafts_per_day", max(0, min(int(body["drafts_per_day"]), 40)))
    if "videos" in body:
        BRAIN.set("settings.videos", bool(body["videos"]))
    if "send_per_day" in body:  # Vera's daily cap on first emails
        BRAIN.set("settings.send_per_day", max(0, min(int(body["send_per_day"]), 40)))
    if "hawk_assistants" in body:  # Hawk's assistants Kite, Falcon and Owl, all together (owner, 5 Dec 2026)
        BRAIN.set("settings.hawk_assistants", bool(body["hawk_assistants"]))
    if "hawk_two_searches" in body:
        BRAIN.set("settings.hawk_two_searches", bool(body["hawk_two_searches"]))
    for name in ("kite", "falcon", "owl"):  # each on its own: on/off and leads a run
        if name in body:
            BRAIN.set(f"settings.hawk_assistant.{name}", bool(body[name]))
        if f"{name}_per_run" in body:
            from hq import hawk_assistants
            BRAIN.set(f"settings.{name}_per_run", max(0, min(int(body[f"{name}_per_run"]),
                                                             hawk_assistants.MAX_PER_RUN[name])))
    if "free_offer" in body or "free_offer_target" in body:  # the free website offer (owner, 24 Nov 2026)
        offer = dict(BRAIN.get("settings.free_offer") or {})
        if "free_offer" in body:
            offer["active"] = bool(body["free_offer"])
        if "free_offer_target" in body:
            offer["target"] = max(1, min(int(body["free_offer_target"]), 1000))
        BRAIN.set("settings.free_offer", offer)
    if "concept_first" in body:  # owner, 9 Dec 2026: first emails wait for their concept; the offer email is the fallback
        BRAIN.set("settings.concept_first", bool(body["concept_first"]))
    if "email_builds_waiting" in body:  # email leads kept queued for the night's builders
        BRAIN.set("settings.email_builds_waiting", max(1, min(int(body["email_builds_waiting"]), 60)))
    if "mockup_host" in body:  # where new mock-ups go: {"url", "project", "folder"}; empty goes back to the main site
        host = body["mockup_host"] if isinstance(body["mockup_host"], dict) else {}
        BRAIN.set("settings.mockup_host", {k: str(host.get(k) or "").strip()[:300] for k in ("url", "project", "folder")}
                  if host else {})
    BRAIN.log("hq", f"settings changed: {body}", "info")
    return {"ok": True}


@app.get("/dashboard")
async def dashboard_page():
    """The dashboard: Business and Claude tabs (also on the phone through Alfred's link at /hq/dashboard)."""
    return FileResponse(STATIC / "dashboard.html")


@app.get("/api/dashboard")
async def dashboard_data():
    from hq import dashboard
    biz = await asyncio.to_thread(dashboard.business, SETTINGS)
    return JSONResponse({"business": biz, "claude": dashboard.load_work(HQ_DIR), "time": datetime.now().strftime("%H:%M")},
                        headers={"Cache-Control": "no-store"})


@app.post("/api/dm/sent")
async def dm_sent(body: dict):
    """The dashboard's Sent button: marks the lead as messaged by DM today (nothing is sent from here)."""
    from hq import dashboard
    name = str(body.get("name") or "").strip()[:120]
    if not name:
        raise HTTPException(400, "Which business?")
    try:
        note = await asyncio.to_thread(dashboard.mark_sent, SETTINGS, name)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    BRAIN.log("closer", f"you sent the DM to {name}", "win", {"lead": name, "type": "dm-sent"})
    return {"ok": True, "note": note}



@app.get("/api/drafts")
async def drafts_list():
    """HQ's preview queue: first drafts for businesses that said yes, waiting for the owner (hq.drafts)."""
    return JSONResponse({"preview": BRAIN.get("drafts.preview") or []}, headers={"Cache-Control": "no-store"})


@app.post("/api/drafts/approve")
async def drafts_approve(body: dict):
    """The owner approves a first draft. Approving only marks it; nothing is sent to the business from here."""
    from hq import drafts
    key = str(body.get("key") or "").strip()[:200]
    if not key or not drafts.approve(BRAIN, key):
        raise HTTPException(400, "Which draft?")
    BRAIN.log("designer", f"you approved the first draft for {key}", "win", {"type": "draft-approved"})
    return {"ok": True}

def port_taken(port: int = PORT) -> bool:
    """Another HQ already answers on this port (30 Nov 2026: HQ now starts at boot and at log-on, so the second one
    must step aside before its agents start, or Vera could send twice)."""
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(1)
        return sock.connect_ex(("127.0.0.1", port)) == 0


if __name__ == "__main__":
    import sys
    if port_taken():
        print(f"LSX HQ is already running on port {PORT}; this copy stops.", flush=True)
        sys.exit(0)
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")
