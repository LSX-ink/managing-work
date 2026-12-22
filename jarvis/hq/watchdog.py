"""HQ fixes itself (owner, 10 Dec 2026: "make HQ be able to debug itself and solve its functionality if there's a problem").

Two layers:
- Inside HQ (app.py): every agent run has a time limit, so one hung run (Hawk at 10:30 on 10 Dec) can't hold its agent
  forever; runs left open by a crash or restart are closed when HQ starts; HQ writes a heartbeat every tick; and an
  agent that fails three runs in a row is written up with its error and sent to the phone once.
- Outside HQ (this file, run every 5 minutes by Windows Task Scheduler): checks HQ answers on its port, that its
  heartbeat is fresh and that no run is stuck past its limit, and that Alfred answers. When something is wrong it looks
  twice (a PC waking from sleep is not a freeze), writes down what it saw, stops only the exact process that owns the
  port (and the launcher that started it), starts it again the normal way and checks it came back. At most 3 restarts
  an hour; after that it tells the owner once an hour instead of restarting in a loop.

Run from the jarvis folder:
  python -m hq.watchdog            one check (what the scheduled task runs)
  python -m hq.watchdog status     what it would do now, without fixing anything
  python -m hq.watchdog install    adds the 5-minute Windows task ("Kinetic HQ watchdog")
  python -m hq.watchdog uninstall  removes it
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

HQ_PORT = int(os.getenv("KINETIC_HQ_PORT", "8341"))
ALFRED_PORT = 8340
HEARTBEAT_KEY = "hq.heartbeat"
HEARTBEAT_STALE = 10 * 60      # seconds without a scheduler tick before HQ counts as frozen
DEFAULT_LIMIT = 30             # minutes an agent run may take before HQ stops it
STUCK_GRACE = 15               # minutes past its limit before a still-open run means the whole office is stuck
MAX_RESTARTS_PER_HOUR = 3
FAIL_STREAK_ALERT = 3
TASK_NAME = "Kinetic HQ watchdog"
STARTUP = Path(os.getenv("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
LAUNCHERS = {"hq": STARTUP / "Kinetic HQ (hidden).vbs", "alfred": STARTUP / "Alfred (hidden).vbs"}
PATTERNS = {"hq": re.compile(r"-m\s+hq\.app\b"), "alfred": re.compile(r"server\.py(\s+--serve)?\s*$")}
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


# ---------------------------------------------------------------- inside HQ
def close_stale_runs(brain) -> int:
    """Runs still open when HQ starts can never finish (their process is gone): close them as failed."""
    with brain._lock, brain._db() as db:
        n = db.execute("UPDATE runs SET finished = ?, ok = 0, result = ? WHERE finished IS NULL",
                       (time.time(), "HQ restarted before this run finished")).rowcount
    if n:
        brain.log("hq", f"closed {n} run(s) left open from before the restart", "info")
    return n


def fail_streak(brain, agent: str) -> int:
    """How many of the agent's latest finished runs failed in a row."""
    with brain._db() as db:
        rows = db.execute("SELECT ok FROM runs WHERE agent = ? AND finished IS NOT NULL ORDER BY id DESC LIMIT 20",
                          (agent,)).fetchall()
    n = 0
    for r in rows:
        if r[0]:
            break
        n += 1
    return n


def after_failure(brain, agent_key: str, agent_name: str, msg: str) -> str | None:
    """Third failure in a row: write it up and return the phone note (only once per streak)."""
    if fail_streak(brain, agent_key) != FAIL_STREAK_ALERT:
        return None
    from hq import doctor  # 10 Dec 2026: the alert says what's wrong and what fixes it, not just the error
    d = doctor.diagnose(msg)
    note = (f"{agent_name} has failed {FAIL_STREAK_ALERT} runs in a row: {d['cause']}. Medic is retrying it; "
            f"if it keeps failing: {d['owner']}. Last error: {msg[:200]}.")
    brain.log("hq", f"needs attention: {note}", "error", {"type": "self-repair", "agent": agent_key})
    return note


# ---------------------------------------------------------------- outside HQ
def _http_ok(port: int, timeout: float = 20) -> bool:
    import urllib.request
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=timeout) as r:
            return r.status < 500
    except Exception:
        return False


def port_owner(port: int) -> int | None:
    """PID listening on 127.0.0.1:<port>, read from netstat (no guessing by name)."""
    try:
        out = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True, timeout=30,
                             creationflags=NO_WINDOW).stdout
    except Exception:
        return None
    return parse_netstat(out, port)


def parse_netstat(out: str, port: int) -> int | None:
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[3].upper() == "LISTENING" and parts[1].endswith(f":{port}"):
            return int(parts[4])
    return None


def process_info(pid: int) -> dict | None:
    cmd = (f"Get-CimInstance Win32_Process -Filter 'ProcessId={int(pid)}' | "
           "Select-Object ProcessId,ParentProcessId,CommandLine,CreationDate | ConvertTo-Json -Compress")
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True,
                             timeout=60, creationflags=NO_WINDOW).stdout.strip()
        return json.loads(out) if out else None
    except Exception:
        return None


def pids_to_stop(service: str, owner: dict | None, parent: dict | None) -> list[int]:
    """The process holding the port, plus its launcher when that is the same program. Nothing else."""
    pat = PATTERNS[service]
    pids = []
    for p in (owner, parent):
        if p and pat.search(p.get("CommandLine") or ""):
            pids.append(int(p["ProcessId"]))
    return pids


def _stop(pids: list[int]) -> None:
    for pid in pids:
        subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True, timeout=30, creationflags=NO_WINDOW)


def _start(service: str) -> None:
    subprocess.Popen(["wscript.exe", str(LAUNCHERS[service])], creationflags=NO_WINDOW)


def stuck_runs(brain, limits: dict[str, int], now: float | None = None) -> list[tuple[str, float]]:
    """Open runs past their own limit plus grace: HQ's own time limit didn't fire, so its loop is blocked."""
    now = now or time.time()
    with brain._db() as db:
        rows = db.execute("SELECT agent, started FROM runs WHERE finished IS NULL AND started > ?",
                          (now - 86400,)).fetchall()
    out = []
    for agent, started in rows:
        if now - started > (limits.get(agent, DEFAULT_LIMIT) + STUCK_GRACE) * 60:
            out.append((agent, started))
    return out


def diagnose(brain, limits: dict[str, int], http_ok=_http_ok, now: float | None = None) -> list[str]:
    """What's wrong with HQ right now, in plain words (empty list: all fine)."""
    now = now or time.time()
    problems = []
    if not http_ok(HQ_PORT):
        problems.append(f"HQ's screen on port {HQ_PORT} didn't answer")
    beat = brain.get(HEARTBEAT_KEY)
    if beat and now - float(beat) > HEARTBEAT_STALE:
        problems.append(f"HQ's scheduler last ticked {int((now - float(beat)) / 60)} min ago")
    for agent, started in stuck_runs(brain, limits, now):
        problems.append(f"{agent} run started {datetime.fromtimestamp(started):%H:%M} is still going")
    crashed = wrangler_crashing(brain, now)
    if crashed:
        problems.append(crashed)
    return problems


CRASH_MARK = "wrangler exit 3221226505"
CRASH_WINDOW = 30 * 60


def wrangler_crashing(brain, now: float | None = None) -> str:
    """20 Dec 2026: Node crashing inside HQ (Windows 0xC0000409) after the PC restarted made Penny and Star fail every
    run until a person restarted HQ (10 and 20 Dec). Two such failures in 30 minutes, none fine since: restart HQ."""
    now = now or time.time()
    with brain._db() as db:
        rows = db.execute("SELECT ts, kind, text FROM events WHERE agent IN ('payments', 'reviews') AND ts > ? "
                          "ORDER BY ts", (now - CRASH_WINDOW,)).fetchall()
    crashes, last_ok = [], 0.0
    for ts, kind, text in rows:
        if kind == "error" and CRASH_MARK in (text or ""):
            crashes.append(ts)
        elif kind == "done":
            last_ok = ts
    recent = [t for t in crashes if t > last_ok]
    if len(recent) >= 2:
        return f"Penny/Star can't run wrangler inside HQ ({len(recent)} crashes since {datetime.fromtimestamp(recent[0]):%H:%M})"
    return ""


def _state_path(hq_dir: Path) -> Path:
    return hq_dir / "watchdog.json"


def _load_state(hq_dir: Path) -> dict:
    try:
        return json.loads(_state_path(hq_dir).read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_state(hq_dir: Path, state: dict) -> None:
    try:
        _state_path(hq_dir).write_text(json.dumps(state), encoding="utf-8")
    except Exception:
        pass


def restarts_allowed(state: dict, service: str, now: float) -> bool:
    recent = [t for t in state.get(f"{service}.restarts", []) if now - t < 3600]
    state[f"{service}.restarts"] = recent
    return len(recent) < MAX_RESTARTS_PER_HOUR


def _write_log(hq_dir: Path, text: str) -> None:
    try:
        with open(hq_dir / "Self-repair log.md", "a", encoding="utf-8") as f:
            f.write(f"\n## {datetime.now():%Y-%m-%d %H:%M}\n{text}\n")
    except Exception:
        pass


def _snapshot(brain) -> str:
    """What HQ was doing when it broke: open runs and the last events, for the log."""
    lines = []
    try:
        with brain._db() as db:
            for agent, started in db.execute("SELECT agent, started FROM runs WHERE finished IS NULL "
                                             "AND started > ?", (time.time() - 86400,)).fetchall():
                lines.append(f"- open run: {agent} since {datetime.fromtimestamp(started):%H:%M}")
        for e in brain.events(limit=8):
            lines.append(f"- {datetime.fromtimestamp(e['ts']):%H:%M} {e['agent']} {e['kind']}: {e['text'][:160]}")
    except Exception as exc:
        lines.append(f"- couldn't read the brain: {exc!r}"[:200])
    return "\n".join(lines)


def restart(service: str, port: int, wait: int = 45) -> tuple[bool, list[int]]:
    """Stop the exact process on the port (and its launcher), start it the normal way, check it answers."""
    pid = port_owner(port)
    stopped: list[int] = []
    if pid:
        owner = process_info(pid)
        parent = process_info(int(owner["ParentProcessId"])) if owner and owner.get("ParentProcessId") else None
        stopped = pids_to_stop(service, owner, parent)
        _stop(stopped)
        time.sleep(3)
    _start(service)
    for _ in range(wait // 5):
        time.sleep(5)
        if _http_ok(port, timeout=5):
            return True, stopped
    return False, stopped


def _push(text: str) -> None:
    try:
        import asyncio

        import alerts
        from config import Settings
        asyncio.run(alerts.push(Settings(), text, "health"))
    except Exception:
        pass


def agent_limits() -> dict[str, int]:
    try:
        from hq.agents import roster
        return {a.key: getattr(a, "max_minutes", DEFAULT_LIMIT) for a in roster()}
    except Exception:
        return {}


def check_once(fix: bool = True, recheck_after: int = 60) -> str:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    import memory
    from config import Settings
    from hq.brain import Brain
    hq_dir = memory.root(Settings()) / "LSX HQ"
    brain = Brain(hq_dir / "brain.db")
    limits = agent_limits()
    now = time.time()
    state = _load_state(hq_dir)
    report = []

    for service, port, look in (("hq", HQ_PORT, lambda: diagnose(brain, limits)),
                                ("alfred", ALFRED_PORT,
                                 lambda: [] if _http_ok(ALFRED_PORT) else [f"Alfred on port {ALFRED_PORT} didn't answer"])):
        problems = look()
        if problems and fix and recheck_after:
            time.sleep(recheck_after)  # a PC just back from sleep catches up within a tick: look again first
            problems = look()
        if not problems:
            report.append(f"{service}: ok")
            continue
        what = "; ".join(problems)
        if not fix:
            report.append(f"{service}: {what} (would restart)")
            continue
        if not restarts_allowed(state, service, now):
            if now - float(state.get(f"{service}.gave_up_alert", 0)) > 3600:
                note = (f"{'HQ' if service == 'hq' else 'Alfred'} keeps breaking: {what}. It restarted itself "
                        f"{MAX_RESTARTS_PER_HOUR} times this hour and it's still wrong, so it needs a person.")
                _push(note)
                brain.log("hq", f"needs attention: {note}", "error", {"type": "self-repair"})
                state[f"{service}.gave_up_alert"] = now
            report.append(f"{service}: {what} (restart limit reached)")
            continue
        snap = _snapshot(brain) if service == "hq" else ""
        ok, stopped = restart(service, port)
        state.setdefault(f"{service}.restarts", []).append(now)
        name = "HQ" if service == "hq" else "Alfred"
        result = "it's back up" if ok else "it hasn't come back yet, will try again in 5 minutes"
        line = f"{name} fixed itself: {what}. Stopped process(es) {stopped or 'none'}, started it again, {result}."
        _write_log(hq_dir, f"{line}\n{snap}")
        brain.log("hq", line, "win" if ok else "error", {"type": "self-repair", "service": service})
        _push(line)
        report.append(f"{service}: {line}")

    state["last_check"] = now
    _save_state(hq_dir, state)
    return "\n".join(report)


def install() -> str:
    pyw = Path(sys.executable).with_name("pythonw.exe")
    exe = pyw if pyw.exists() else Path(sys.executable)
    tr = f'"{exe}" "{Path(__file__).resolve()}"'
    r = subprocess.run(["schtasks", "/Create", "/TN", TASK_NAME, "/SC", "MINUTE", "/MO", "5", "/TR", tr, "/F"],
                       capture_output=True, text=True, creationflags=NO_WINDOW)
    return (r.stdout or r.stderr).strip()


def uninstall() -> str:
    r = subprocess.run(["schtasks", "/Delete", "/TN", TASK_NAME, "/F"], capture_output=True, text=True,
                       creationflags=NO_WINDOW)
    return (r.stdout or r.stderr).strip()


if __name__ == "__main__":
    os.chdir(ROOT)
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd == "install":
        print(install())
    elif cmd == "uninstall":
        print(uninstall())
    elif cmd == "status":
        print(check_once(fix=False))
    else:
        out = check_once()
        if sys.stdout:
            print(out)
