"""Alfred's bots: every bot we build, in one place, so Alfred can list them, show them on the HUD and run them.

The owner (31 Oct 2026): "all bots made also be put into Alfred ... and the HUD". The BOTS chip on the HUD (or
"show my bots") opens a window with every bot: the LSX HQ agents (hq/agents.py), the lowkey.lore video quality
checker on the PC, the Higgsfield guide (higgsfield_guide.py) and Alfred's own studio bots. New bots go in EXTRA_BOTS
(or the HQ roster), and they appear here on their own.

Running a bot:
- an HQ agent: asks the HQ office (http://127.0.0.1:8341, JARVIS_HQ_URL) to run it now, same as its RUN button
- video_qc: runs the lowkey.lore checker (pipeline/qc.py, and the Blender scene lint when asked) on the PC
  (JARVIS_LORE_PROJECT, the lowkey-lore-ref folder) and reports pass or fail with the checker's own findings
- the lowkey.lore pipeline bots (video maker, narrator, mixer, editor, follow pause, publisher, render queue, asset
  fetcher): make.py / queue.sh / fetch_assets.py on the PC, started in the background with a log in out/alfred-*.log.
  Publishing only runs for a video that passed QC and was approved for that exact file (same rule as qc.gate)
- the rest: Alfred's own tools, so the window's button just asks Alfred
"""

import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import httpx

import screen
from config import Settings

NAMES = {"alfred_bots"}
ACTIONS = ["list", "run", "status", "pause", "resume", "activity", "settings", "check_video", "make_video",
           "render_queue", "log"]
HQ_SETTINGS = ["trade", "drafts_per_day", "videos", "send_per_day", "free_offer", "free_offer_target"]
KIND = "showme"
screen.EXTRA_KINDS.add(KIND)
HQ_URL = os.getenv("JARVIS_HQ_URL", "http://127.0.0.1:8341").rstrip("/")
QC_SECONDS = 1800  # the checker reads every frame of a 75-second 1080x1920 video
LINT_SECONDS = 1200
MAX_OUT = 3000

# Bots that aren't HQ agents. say: the line the window's button sends to Alfred.
EXTRA_BOTS = [
    {"key": "video_qc", "name": "Video quality checker", "emoji": "🎞️", "group": "lowkey.lore",
     "job": "Lints the Blender scene, then checks every frame of a finished lowkey.lore video for glitches "
            "(clipping, popping, camera snaps, things spinning on the spot, sound levels). Failures go back to be remade.",
     "say": "Run the video quality checker on the latest lowkey.lore video"},
    {"key": "video_maker", "name": "Video maker", "emoji": "🏭", "group": "lowkey.lore",
     "job": "Runs every step for one video in order (voice, audio, lint, render, encode, pause, phone, sheet, caption, "
            "qc). Won't render if the lint fails, and won't publish unless QC passed and that exact file is approved.",
     "say": "What lowkey.lore videos can the video maker make?", "steps": "all"},
    {"key": "render_queue", "name": "Render queue", "emoji": "📼", "group": "lowkey.lore",
     "job": "Renders a list of videos one after another in 600-frame chunks, retries a crash, and encodes and QCs "
            "in the background. Logs to out/queue_log.txt.",
     "say": "Show the lowkey.lore render queue log"},
    {"key": "narrator", "name": "Narrator", "emoji": "🎙️", "group": "lowkey.lore",
     "job": "Kokoro voice am_michael at 1.2x reads the script and adds the \"Follow for more insight\" outro.",
     "say": "Re-voice the newest lowkey.lore video", "steps": "voice"},
    {"key": "mixer", "name": "Sound mixer", "emoji": "🎚️", "group": "lowkey.lore",
     "job": "Music and effects under a louder narrator, mastered to -14 LUFS with a -1 dBTP ceiling.",
     "say": "Remix the sound on the newest lowkey.lore video", "steps": "audio"},
    {"key": "editor", "name": "Editor", "emoji": "✂️", "group": "lowkey.lore",
     "job": "Labels, arrows, captions and the warm grade; splices in the Higgsfield intro; makes the phone copy "
            "(under 30 MB) and the contact sheet.",
     "say": "Re-encode the newest lowkey.lore video", "steps": "encode phone sheet"},
    {"key": "follow_pause", "name": "Follow pause", "emoji": "⏸️", "group": "lowkey.lore",
     "job": "The mid-video freeze: a cheeky line, banter, a 3 s hold, \"Thank you\", then it carries on.",
     "say": "Redo the follow pause on the newest lowkey.lore video", "steps": "pause"},
    {"key": "publisher", "name": "Publisher", "emoji": "🚀", "group": "lowkey.lore",
     "job": "Pushes the phone copy and contact sheet to the download page and copies the video and caption to the "
            "Desktop. Only for a video that passed QC and was visually approved.",
     "say": "Publish the newest approved lowkey.lore video", "steps": "push"},
    {"key": "model_kits", "name": "3D model kits", "emoji": "🚂", "group": "lowkey.lore",
     "job": "Real machines with correct physics (rollers roll, never spin in place): steam and vibratory rollers, cars, "
            "pump set, generator, vacuum truck, Rocket locomotive, coal wagon, high-speed train. Used by every scene.",
     "say": "What machines are in the lowkey.lore 3D kits?"},
    {"key": "asset_fetcher", "name": "Asset fetcher", "emoji": "📦", "group": "lowkey.lore",
     "job": "Downloads the Poly Haven textures, HDRIs and models the scenes use.",
     "say": "Run the lowkey.lore asset fetcher"},
    {"key": "higgsfield", "name": "Higgsfield guide", "emoji": "✨", "group": "Videos and websites",
     "job": "Knows every Higgsfield feature and plans how to use it for the lore videos, Kinetic reels and websites, "
            "with credit costs checked first.",
     "say": "Show the Higgsfield features"},
    {"key": "tiktok_studio", "name": "TikTok studio", "emoji": "🎬", "group": "lowkey.lore",
     "job": "Writes, voices and builds TikTok videos, and learns from every rejection.",
     "say": "Open the TikTok studio"},
    {"key": "design_audit", "name": "Design checker", "emoji": "📐", "group": "Kinetic Web Designs",
     "job": "Audits a website's design, contrast and speed with every design skill.",
     "say": "Audit the design of a website"},
    {"key": "instagram_dms", "name": "Instagram replies", "emoji": "📨", "group": "Kinetic Web Designs",
     "job": "Answers Instagram DMs from people who message Kinetic first.",
     "say": "How are the Instagram DM replies going?"},
    {"key": "claude_tools", "name": "Claude's free tools", "emoji": "🧰", "group": "Alfred",
     "job": "Every free tool Claude has, in Alfred: free web search and page reading (even when the free AI answers), "
            "Word, Excel and PowerPoint files, and reading PDFs and Office files.",
     "say": "Show me Claude's free tools"},
]


def hq_bots() -> list[dict]:
    """The LSX HQ agents, straight from the roster, so a new agent shows up here too."""
    try:
        from hq.agents import roster
    except Exception:  # noqa: BLE001 - HQ is optional on a fresh install
        return []
    return [{"key": a.key, "name": f"{a.name} ({a.title})", "emoji": a.emoji, "group": f"LSX HQ · {a.division}",
             "job": a.job, "say": f"Run the HQ agent {a.key}", "hq": True} for a in roster()]


def all_bots() -> list[dict]:
    return EXTRA_BOTS + hq_bots()


def find(name: str) -> dict:
    q = (name or "").strip().lower()
    if not q:
        raise ValueError("Which bot?")
    bots = all_bots()
    for b in bots:
        if q == b["key"] or q == b["name"].lower():
            return b
    for b in bots:
        if q in b["name"].lower() or q in b["key"]:
            return b
    raise ValueError(f"I haven't got a bot called {name}. I have: " + ", ".join(b["name"] for b in bots))


def show_list() -> screen.Shown:
    bots = all_bots()
    groups: dict[str, list] = {}
    for b in bots:
        groups.setdefault(b["group"], []).append(
            {"label": f"{b['emoji']} {b['name']}", "note": b["job"], "say": b["say"], "action": "Run"})
    sections = [{"type": "list", "title": g, "items": items} for g, items in groups.items()]
    text = f"I have {len(bots)} bots:\n" + "\n".join(f"- {b['name']}: {b['job']}" for b in bots)
    return screen.Shown(text, screen.card(KIND, "Alfred's bots", "alfred-bots", data={"sections": sections}, buttons=[
        {"label": "Check a video", "say": "Run the video quality checker on the latest lowkey.lore video"},
        {"label": "Higgsfield", "say": "Show the Higgsfield features"},
        {"label": "HQ", "say": "Show me the LSX HQ dashboard"},
    ]))


# The video quality checker -------------------------------------------------------------------------------------
# lowkey-lore-ref (on the PC Desktop): videos\NN-slug\ holds each video; pipeline\qc.py checks the finished mp4
# (exit 0 pass, 1 fail, anything else an error) and writes videos\NN-slug\qc\result.json and report.md. The scene
# lint runs inside Blender (scene.py ... --lint) and writes qc\lint.json; it passes when no item has severity "fail"
# (Blender exits 0 either way). Never lint while a render is running: two Blenders have crashed EEVEE.

def project_dir() -> Path:
    return Path(os.getenv("JARVIS_LORE_PROJECT", "").strip()
                or Path.home() / "OneDrive" / "Desktop" / "lowkey-lore-ref")


def blender_exe() -> str:
    return os.getenv("JARVIS_BLENDER", "").strip() or r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"


def project_python(root: Path) -> str:
    """The project's own venv Python (it has numpy, scipy, soundfile, imageio-ffmpeg), else this one."""
    for exe in (root / ".venv" / "Scripts" / "python.exe", root / ".venv" / "bin" / "python"):
        if exe.exists():
            return str(exe)
    return sys.executable


def find_video(root: Path, name: str = "") -> Path:
    """A video's folder (videos/NN-slug) by number, slug or path; the newest finished one when no name is given."""
    videos = root / "videos"
    if name:
        p = Path(name).expanduser()
        if p.is_file():
            p = p.parent
        if p.is_dir():
            return p
        q = name.strip().lower().replace(" ", "-")
        for d in sorted(videos.glob("*")) if videos.is_dir() else []:
            if d.is_dir() and (d.name.lower() == q or d.name.lower().startswith(q + "-") or q in d.name.lower()):
                return d
        raise ValueError(f"I couldn't find a lowkey.lore video called {name}.")
    done = [(max(m.stat().st_mtime for m in d.glob("*.mp4")), d) for d in (videos.glob("*") if videos.is_dir() else [])
            if d.is_dir() and any(d.glob("*.mp4"))]
    if not done:
        raise ValueError("I couldn't find a finished lowkey.lore video.")
    return max(done)[1]


def blender_running() -> bool:
    try:
        if os.name == "nt":
            out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq blender.exe"], capture_output=True, text=True,
                                 timeout=15).stdout
        else:
            out = subprocess.run(["pgrep", "-l", "blender"], capture_output=True, text=True, timeout=15).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return "blender" in out.lower()


def _run(cmd: list[str], cwd: Path, seconds: int) -> tuple[int, str]:
    try:
        done = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=seconds,
                              encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        return 124, f"It took longer than {seconds // 60} minutes, so I stopped it."
    except OSError as exc:
        return 127, f"I couldn't start it: {exc}"
    return done.returncode, ((done.stdout or "") + (done.stderr or "")).strip()


def _tail(text: str) -> str:
    return text if len(text) <= MAX_OUT else "…" + text[-MAX_OUT:]


def _json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def lint_scene(root: Path, vdir: Path) -> tuple[str, list[str]]:
    """("pass" | "fail" | "error", lines) from the Blender scene lint."""
    if blender_running():
        return "error", ["Blender is already running (a render?), so I didn't lint: two Blenders crash EEVEE."]
    scene = vdir / "scene.py"
    if not scene.exists():
        return "error", [f"There's no scene.py in {vdir.name}."]
    before = time.time()
    rel = vdir.relative_to(root) if vdir.is_relative_to(root) else vdir
    code, out = _run([blender_exe(), "-b", "-P", str(rel / "scene.py"), "--", "--video", str(rel), "--lint"],
                     root, LINT_SECONDS)
    report = vdir / "qc" / "lint.json"
    items = _json(report) if report.exists() and report.stat().st_mtime >= before - 1 else None
    if code != 0 or items is None:
        return "error", ["The scene lint crashed or wrote no lint.json."] + _tail(out).splitlines()[-15:]
    fails = [i for i in items if i.get("severity") == "fail"]
    lines = [f"{i.get('severity', '').upper()} {i.get('kind', '')}: {i.get('note', '')}"
             f" ({i.get('t0', '?')}s-{i.get('t1', '?')}s)" for i in items]
    return ("fail" if fails else "pass"), lines


def qc_video(root: Path, vdir: Path) -> tuple[str, list[str], dict]:
    """("pass" | "fail" | "error", lines, result.json) from qc.py."""
    qc = root / "pipeline" / "qc.py"
    if not qc.exists():
        raise ValueError(f"I can't find the video checker at {qc}. Set JARVIS_LORE_PROJECT to the lowkey-lore-ref folder.")
    code, out = _run([project_python(root), str(qc), str(vdir)], root, QC_SECONDS)
    result = _json(vdir / "qc" / "result.json") or {}
    if code not in (0, 1):
        return "error", ["The checker hit an error (a missing mp4, mix.wav or pause.json, or ffmpeg failed)."] + \
            _tail(out).splitlines()[-15:], result
    lines = [f"FAIL {f}" for f in result.get("fails", [])] + [f"WARN {w}" for w in result.get("warnings", [])] + \
        [f"REVIEW {r}" for r in result.get("review", [])]
    if not lines:
        lines = [ln for ln in out.splitlines() if ln.startswith("QC ")][-3:]
    return ("pass" if code == 0 else "fail"), lines, result


def approved(vdir: Path, result: dict) -> bool:
    """Same rule as qc.gate: the automatic QC passed and the visual approval is for this exact file."""
    ok = _json(vdir / "qc" / "approval.json") or {}
    return bool(result.get("passed_automatic")) and bool(result.get("sha")) and ok.get("sha") == result.get("sha")


def check_video(video: str = "", lint: bool = False) -> screen.Shown:
    root = project_dir()
    if not (root / "pipeline" / "qc.py").exists():
        raise ValueError(f"I can't find the video checker in {root}. Set JARVIS_LORE_PROJECT to the lowkey-lore-ref folder.")
    vdir = find_video(root, video)
    sections, steps = [], []
    if lint:
        state, lines = lint_scene(root, vdir)
        steps.append(("Scene lint", state))
        sections.append({"type": "list", "title": f"Scene lint · {state.upper()}",
                         "items": [{"label": ln} for ln in lines[:40]] or [{"label": "Nothing found."}]})
    state, lines, result = qc_video(root, vdir)
    steps.append(("Quality check", state))
    sections.append({"type": "list", "title": f"Quality check · {state.upper()}",
                     "items": [{"label": ln} for ln in lines[:40]] or [{"label": "No problems found."}]})
    facts = [[k, str(result[k])] for k in ("duration", "loudness", "true_peak") if k in result]
    if facts:
        sections.append({"type": "table", "title": "Numbers", "columns": ["", ""], "rows": facts})
    passed = all(s == "pass" for _, s in steps)
    signed = approved(vdir, result)
    verdict = "PASSED" if passed else ("ERROR" if any(s == "error" for _, s in steps) else "FAILED")
    head = f"{vdir.name}: {verdict}" + (" and visually approved, ready to send." if passed and signed else
                                        ", waiting for the visual review (qc.py --approve)." if passed else ".")
    sections.insert(0, {"type": "text", "text": head})
    text = head + "\n" + "\n".join(f"{n}: {s}" for n, s in steps)
    if not passed:
        text += "\nIt goes back to be remade; nothing that failed is sent.\n" + "\n".join(lines[:10])
    return screen.Shown(text, screen.card(KIND, f"Video check: {verdict}", "alfred-bots-qc",
                                          data={"sections": sections}, buttons=[
                                              {"label": "Lint + check", "say": f"Lint and check the lowkey.lore video {vdir.name}"}]))


# The rest of the lowkey.lore pipeline (make.py and friends), started in the background: renders take hours.
MAKE_STEPS = ["voice", "audio", "lint", "render", "encode", "pause", "phone", "sheet", "caption", "qc", "push"]
ALL_STEPS = MAKE_STEPS[:-1]  # "all" never publishes: push is its own, gated step


def _log(root: Path, name: str) -> Path:
    out = root / "out"
    out.mkdir(parents=True, exist_ok=True)
    return out / f"alfred-{name}.log"


def _start(cmd: list[str], cwd: Path, log: Path) -> None:
    with open(log, "a", encoding="utf-8") as f:
        f.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M')} {' '.join(cmd)}\n")
        f.flush()
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.Popen(cmd, cwd=cwd, stdout=f, stderr=subprocess.STDOUT, creationflags=flags)


def make_video(video: str = "", steps: str = "all") -> str:
    """Run make.py steps for one video in the background."""
    root = project_dir()
    make = root / "pipeline" / "make.py"
    if not make.exists():
        raise ValueError(f"I can't find the video maker at {make}. Set JARVIS_LORE_PROJECT to the lowkey-lore-ref folder.")
    wanted = (steps or "all").replace(",", " ").lower().split()
    chosen = ALL_STEPS if wanted in (["all"], []) else wanted
    bad = [w for w in chosen if w not in MAKE_STEPS]
    if bad:
        raise ValueError(f"I don't know the step {bad[0]}. Steps: {', '.join(MAKE_STEPS)}.")
    vdir = find_video(root, video)
    if {"render", "lint"} & set(chosen) and blender_running():
        return "Blender is already running (a render?), so I won't start another one: two Blenders crash EEVEE."
    if "push" in chosen:
        result = _json(vdir / "qc" / "result.json") or {}
        if not approved(vdir, result):
            return (f"I won't publish {vdir.name}: it hasn't passed QC and been visually approved for this exact file. "
                    "Check it first.")
    log = _log(root, vdir.name)
    _start([project_python(root), str(make), str(vdir)] + chosen, root, log)
    return f"Started {' '.join(chosen)} for {vdir.name}. Progress goes to {log}; ask me how it's going."


def bash_exe() -> str:
    for exe in (os.getenv("JARVIS_BASH", "").strip(), shutil.which("bash") or "",
                r"C:\Program Files\Git\bin\bash.exe"):
        if exe and Path(exe).exists():
            return exe
    raise ValueError("The render queue needs Git Bash, and I can't find it. Set JARVIS_BASH to bash.exe.")


def render_queue(videos: str) -> str:
    root = project_dir()
    names = (videos or "").replace(",", " ").split()
    if not names:
        raise ValueError("Which videos? For example: 06-hydro-dam 09-footpath-to-highway.")
    if blender_running():
        return "Blender is already running, so I won't start the queue on top of it."
    names = [n if n.endswith(":resume") else find_video(root, n).name for n in names]
    _start([bash_exe(), "pipeline/queue.sh"] + names, root, _log(root, "queue"))
    return f"The render queue started: {', '.join(names)}. It logs to out/queue_log.txt."


def fetch_assets() -> str:
    root = project_dir()
    script = root / "pipeline" / "fetch_assets.py"
    if not script.exists():
        raise ValueError(f"I can't find the asset fetcher at {script}.")
    _start([project_python(root), str(script)], root / "pipeline", _log(root, "assets"))
    return "The asset fetcher is downloading the Poly Haven textures, HDRIs and models."


def pipeline_log(video: str = "") -> str:
    root = project_dir()
    if video in ("queue", "render_queue"):
        logs = [root / "out" / "queue_log.txt", _log(root, "queue")]
    else:
        logs = [_log(root, find_video(root, video).name)] if video else sorted(
            (root / "out").glob("alfred-*.log"), key=lambda p: p.stat().st_mtime)[-1:]
    for log in logs:
        if log.exists():
            return f"{log.name}:\n" + _tail(log.read_text(encoding="utf-8", errors="replace"))[-1500:]
    return "Nothing has run yet."


async def run_hq(key: str, http: httpx.AsyncClient | None) -> str:
    client = http or httpx.AsyncClient()
    try:
        r = await client.post(f"{HQ_URL}/api/run/{key}", timeout=15)
    except httpx.HTTPError:
        return "The LSX HQ office isn't running on this PC, so I couldn't start that agent."
    finally:
        if http is None:
            await client.aclose()
    if r.status_code >= 400:
        return f"HQ said no ({r.status_code}): {r.text[:200]}"
    return "Started. Its result shows in the HQ feed."


# ---- full control of the HQ agents (owner, 30 Nov 2026: "Give Alfred full access and control of all bots") ---------

async def _hq(method: str, path: str, http: httpx.AsyncClient | None, **kw):
    client = http or httpx.AsyncClient()
    try:
        r = await client.request(method, f"{HQ_URL}{path}", timeout=20, **kw)
    except httpx.HTTPError:
        raise ValueError("The LSX HQ office isn't running on this PC.") from None
    finally:
        if http is None:
            await client.aclose()
    if r.status_code >= 400:
        raise ValueError(f"HQ said no ({r.status_code}): {r.text[:200]}")
    return r.json()


def hq_named(name: str) -> list[dict]:
    """The HQ agents a name means: one, or all of them for 'all' / 'everyone'."""
    if (name or "").strip().lower() in ("all", "every", "everyone", "all bots", "all of them", "everybody"):
        return [b for b in all_bots() if b.get("hq")]
    bot = find(name)
    if not bot.get("hq"):
        raise ValueError(f"{bot['name']} isn't an HQ agent, so it has no pause switch. {bot.get('job', '')}".strip())
    return [bot]


def status_lines(state: dict, key: str = "") -> str:
    agents = [a for a in state.get("agents", []) if not key or a["key"] == key]
    rows = []
    for a in agents:
        last = a.get("last") or {}
        rows.append(f"{a['name']} ({a['title']}): {a['status']}"
                    + (f", last ran {last['when']}: {last['result'][:160]}" if last else ", hasn't run yet")
                    + (f"; next {a['next']}" if a.get("next") else "")
                    + f"; today {a.get('runs_today', 0)} runs, {a.get('wins_today', 0)} wins")
    if not key:
        box = state.get("outbox") or {}
        offer = ((state.get("brain") or {}).get("settings") or {}).get("free_offer") or {}
        rows.append(f"Emails sent today: {box.get('sent_today', 0)} of {box.get('cap', '?')}.")
        if offer:
            rows.append(f"Free website offer: {'on' if offer.get('active') else 'off'}, "
                        f"{len(offer.get('yes') or [])} of {offer.get('target', 100)} said yes.")
    return "\n".join(rows) or "No HQ agents found."


def settings_value(setting: str, value: str):
    """'15' -> 15, 'on'/'off' -> True/False, for the HQ settings."""
    v = str(value or "").strip()
    if setting in ("drafts_per_day", "send_per_day", "free_offer_target"):
        if not v.isdigit():
            raise ValueError(f"{setting} needs a number.")
        return int(v)
    if setting in ("videos", "free_offer"):
        low = v.lower()
        if low in ("on", "yes", "true", "start", "1", "enable", "enabled"):
            return True
        if low in ("off", "no", "false", "stop", "0", "disable", "disabled"):
            return False
        raise ValueError(f"{setting} is on or off.")
    if not v:
        raise ValueError(f"What should {setting} be?")
    return v[:40]


async def hq_control(action: str, args: dict, http) -> str:
    if action == "status":
        state = await _hq("GET", "/api/state", http)
        key = hq_named(args["bot"])[0]["key"] if args.get("bot") and args["bot"].lower() not in ("all", "everyone") else ""
        return status_lines(state, key)
    if action in ("pause", "resume"):
        done = []
        for bot in hq_named(args.get("bot") or ""):
            await _hq("POST", f"/api/pause/{bot['key']}", http, params={"paused": str(action == "pause").lower()})
            done.append(bot["name"])
        return f"{'Paused' if action == 'pause' else 'Back to work'}: {', '.join(done)}."
    if action == "activity":
        if args.get("search"):
            found = await _hq("GET", "/api/search", http, params={"q": args["search"][:80]})
        else:
            params = {"limit": 15}
            if args.get("bot"):
                params["agent"] = hq_named(args["bot"])[0]["key"]
            found = await _hq("GET", "/api/events", http, params=params)
        lines = [f"{time.strftime('%a %H:%M', time.localtime(e.get('ts', 0)))} {e.get('agent', '')}: {e.get('text', '')[:220]}"
                 for e in (found or [])[:15]]
        return "\n".join(lines) or "Nothing in the HQ feed for that."
    # settings
    setting = (args.get("setting") or "").strip()
    if not setting:
        state = await _hq("GET", "/api/state", http)
        return "HQ settings: " + json.dumps(((state.get("brain") or {}).get("settings") or {}), default=str)
    if setting not in HQ_SETTINGS:
        raise ValueError(f"I can change: {', '.join(HQ_SETTINGS)}.")
    value = settings_value(setting, args.get("value"))
    await _hq("POST", "/api/settings", http, json={setting: value})
    return f"HQ setting {setting} is now {value}."


def bot_first_names() -> list[str]:
    return [b["name"].split(" (")[0].lower() for b in hq_bots()]


_SPOKEN_BOT = re.compile(r"^(?:(?:alfred|alfie|jarvis|please|can you|could you)[,]?\s+)*"
                         r"(?P<verb>pause|unpause|resume|stop|start|restart|wake up|run|turn on|turn off)\s+"
                         r"(?:the\s+)?(?P<who>[a-z]+(?:\s+(?:the\s+)?bots?)?|all(?:\s+(?:the|my))?\s+bots|"
                         r"every\s+bot|all\s+of\s+them)(?:\s+(?:again|now|please|for me))*[.!]?$", re.I)


def spoken_bot_command(said: str) -> tuple[str, str] | None:
    """'pause Reel' -> ('pause', 'reel'); 'start Vera again' -> ('resume', 'vera'); 'pause all bots' -> ('pause',
    'all'). Only for the user's own bot names, so 'pause' alone (the music) never lands here (30 Nov 2026: 'pause
    Reel' pressed the PC's media key instead)."""
    m = _SPOKEN_BOT.match((said or "").strip())
    if not m:
        return None
    who = re.sub(r"\s+(?:the\s+)?bots?$", "", m.group("who").lower()).strip()
    if who.startswith(("all", "every")):
        who = "all"
    elif who not in bot_first_names():
        return None
    verb = m.group("verb").lower()
    if verb in ("pause", "stop", "turn off"):
        return "pause", who
    if verb == "run":
        return "run", who
    return "resume", who


async def instant(said: str, http=None) -> str | None:
    """Run a spoken bot command at once (see spoken_bot_command), or None."""
    found = spoken_bot_command(said)
    if not found:
        return None
    action, who = found
    try:
        if action == "run":
            if who == "all":
                return "\n".join(f"{b['name']}: " + await run_hq(b["key"], http) for b in hq_named("all"))
            return f"{find(who)['name']}: " + await run_hq(find(who)["key"], http)
        return await hq_control(action, {"bot": who}, http)
    except ValueError as exc:
        return str(exc)


async def run_bot(name: str, settings: Settings, http) -> str | screen.Shown:
    bot = find(name)
    if bot["key"] == "video_qc":
        return await asyncio.to_thread(check_video, "")
    if bot.get("steps"):
        return await asyncio.to_thread(make_video, "", bot["steps"])
    if bot["key"] == "render_queue":
        return await asyncio.to_thread(pipeline_log, "queue")
    if bot["key"] == "asset_fetcher":
        return await asyncio.to_thread(fetch_assets)
    if bot["key"] == "higgsfield":
        import higgsfield_guide
        return higgsfield_guide.show_features()
    if bot.get("hq"):
        return f"{bot['name']}: " + await run_hq(bot["key"], http)
    return f"{bot['name']} is one of my own tools. {bot['job']} Just ask: \"{bot['say']}\"."


def tool_definitions() -> list[dict]:
    return [{
        "name": "alfred_bots",
        "description": "Every bot the user has (the LSX HQ agents like Hawk, Vera and Iris, the lowkey.lore video "
                       "quality checker, the Higgsfield guide, the TikTok studio and more), shown as a window on the "
                       "HUD, and full control of the LSX HQ agents. 'show my bots', 'what bots have I got', 'run Hawk', "
                       "'what's Vera doing', 'pause Hawk', 'pause all bots', 'start Vera again', 'what did Hawk do "
                       "today', 'turn the free offer off', 'set Vera's daily emails to 20', 'check this video'. "
                       "list: all bots; run (bot, or all): run now; status (optional bot): what each is doing, last "
                       "result, next run; pause / resume (bot, or all); activity (optional bot, or search words): "
                       "the HQ feed; settings (setting + value, or nothing to read them): " + ", ".join(HQ_SETTINGS)
                       + ". Vera still checks every email she sends. check_video (optional video, else the newest; lint true to lint the "
                       "Blender scene first): quality-check a lowkey.lore video on the PC. make_video (video, steps "
                       "e.g. 'voice audio' or 'all'; 'push' publishes and only works for an approved video): runs the "
                       "lowkey.lore pipeline in the background; render_queue (videos): renders several in turn; log "
                       "(optional video, or 'queue'): how a run is going. Renders take hours: say so. A failed video "
                       "must not be sent or posted.",
        "input_schema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ACTIONS},
                "bot": {"type": "string", "description": "The bot's name or key, e.g. hawk, vera, video_qc, or all."},
                "search": {"type": "string", "description": "activity: words to find in the HQ feed."},
                "setting": {"type": "string", "enum": HQ_SETTINGS},
                "value": {"type": "string", "description": "settings: the new value, e.g. 20, on, off, plumbers."},
                "video": {"type": "string", "description": "check_video: the video's number, name or folder "
                                                           "(e.g. 03 or dam); leave out for the newest."},
                "steps": {"type": "string", "description": "make_video: steps from " + ", ".join(MAKE_STEPS) + ", or all."},
                "videos": {"type": "string", "description": "render_queue: video names, space separated (name:resume keeps frames)."},
                "lint": {"type": "boolean", "description": "check_video: also run the Blender scene lint first "
                                                           "(not while a render is running)."},
            },
            "required": ["action"],
            "additionalProperties": False,
        },
    }]


async def run_tool(name: str, args: dict, settings: Settings, http=None):
    action = args.get("action")
    if action == "list":
        return show_list()
    if action == "run":
        if (args.get("bot") or "").strip().lower() in ("all", "everyone", "every", "all bots"):
            said = [f"{b['name']}: " + await run_hq(b["key"], http) for b in hq_named("all")]
            return "\n".join(said)
        return await run_bot(args.get("bot") or "", settings, http)
    if action in ("status", "pause", "resume", "activity", "settings"):
        return await hq_control(action, args, http)
    if action == "check_video":
        return await asyncio.to_thread(check_video, args.get("video") or "", bool(args.get("lint")))
    if action == "make_video":
        return await asyncio.to_thread(make_video, args.get("video") or "", args.get("steps") or "all")
    if action == "render_queue":
        return await asyncio.to_thread(render_queue, args.get("videos") or "")
    if action == "log":
        return await asyncio.to_thread(pipeline_log, args.get("video") or "")
    raise ValueError(f"Pick one of: {', '.join(ACTIONS)}.")
