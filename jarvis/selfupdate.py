"""Alfred restarts himself after an update.

When his code on disk changes (a git pull, by you or by Claude on the PC), the running server would keep the old
version until someone pressed Ctrl+C and started it again. Instead, `python server.py` runs the server as a child
(supervise); this watcher notices the change, waits until he isn't in the middle of answering, and the child exits
with RESTART_CODE so the first copy starts a fresh one in the same window. Open pages reconnect on their
own (and reload when the page itself changed), so nothing needs doing by hand.

It also keeps him going on his own: if the server crashes, or freezes and stops answering for a few minutes,
the first copy starts a fresh one (waiting a little longer each time, and giving up after too many crashes in a
row so a real fault can't loop forever). The new copy then tells you on the HUD and your phone that it happened.

JARVIS_AUTO_RESTART=false turns it off. JARVIS_FREEZE_MINUTES=0 turns off only the freeze check.
"""

import asyncio
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Callable

CHECK_EVERY = 20  # seconds between looks at the code on disk
SETTLE = 10  # seconds the files must stay unchanged first (a git pull writes many files)
IDLE_FOR = 5  # seconds with no answer in progress before restarting
WATCHED = ("*.py", "requirements.txt", ".env")


def fingerprint(root: Path) -> tuple:
    """When each of Alfred's own files was last changed (not his memory, data or the page's files)."""
    found = []
    for pattern in WATCHED:
        for path in sorted(root.glob(pattern)):
            try:
                found.append((path.name, path.stat().st_mtime_ns))
            except OSError:
                pass
    return tuple(found)


RESTART_CODE = 75  # the server's exit code that asks the window's first copy to start it again (uvicorn uses 3)
STARTUP_FAILURE = 3  # uvicorn's exit code when it couldn't start, e.g. the port is taken
CHILD_FLAG = "--serve"


def restart() -> None:
    """Stop this copy of the server; the first copy in the window (supervise) starts a fresh one at once."""
    print("[jarvis] New version on disk: restarting to load it…", flush=True)
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(RESTART_CODE)


def port_taken(host: str, port: int) -> bool:
    """True when something (usually another Alfred) is already answering on this address."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1" if host in ("", "0.0.0.0") else host, port)) == 0


ALREADY = ("[jarvis] Alfred is already running on port {port} (in another window), so this one stops here. "
           "Use that one at http://localhost:{port}, or close it first and start this again.")


FROZEN = -75  # not a real exit code: the watchdog stopped a server that had stopped answering
CRASH_WAITS = (5, 15, 30, 60, 120)  # seconds before each fresh start after a crash, longer each time
CRASH_WINDOW = 15 * 60  # crashes this close together count as "in a row"
MAX_CRASHES = len(CRASH_WAITS)  # more than this in a row: something is really broken, so stop and say so
STARTUP_GRACE = 90  # seconds a fresh server gets to load before the freeze check starts
LOOK_EVERY = 30  # seconds between freeze checks
NOTE_FILE = ".alfred-restarted"  # left by the first copy after a crash; the new server reads it out once


def answers(host: str, port: int, timeout: float = 10) -> bool:
    """True when the server answers a web request at all (a 'log in first' reply still proves it's alive)."""
    target = "127.0.0.1" if host in ("", "0.0.0.0") else host
    try:
        with urllib.request.urlopen(f"http://{target}:{port}/login", timeout=timeout):
            return True
    except urllib.error.HTTPError:
        return True
    except Exception:
        return False


def wait_or_unfreeze(child, host: str, port: int, freeze_after: float, every: float = LOOK_EVERY,
                     grace: float = STARTUP_GRACE, alive=answers) -> int:
    """Wait for the server to stop. If it stops answering for freeze_after seconds (after its start-up grace),
    stop it and return FROZEN so it gets started again. freeze_after 0 only waits."""
    if freeze_after <= 0:
        return child.wait()
    started, silent_since = time.monotonic(), None
    while True:
        try:
            return child.wait(timeout=every)
        except subprocess.TimeoutExpired:
            pass
        if time.monotonic() - started < grace:
            continue
        if alive(host, port):
            silent_since = None
            continue
        silent_since = silent_since or time.monotonic()
        if time.monotonic() - silent_since >= freeze_after:
            print(f"[jarvis] Alfred stopped answering for {round(freeze_after / 60, 1):g} minutes: "
                  "starting him again…", flush=True)
            child.kill()
            child.wait()
            return FROZEN


def leave_note(root: Path, frozen: bool) -> None:
    """Tell the next copy what happened, so it can let the user know."""
    what = "froze" if frozen else "crashed"
    try:
        (root / NOTE_FILE).write_text(f"{what} {datetime.now().strftime('%H:%M')}\n", encoding="utf-8")
    except OSError:
        pass


def take_note(root: Path) -> str:
    """The heads-up to give after a crash or freeze restart ('' when there wasn't one). Read once, then removed."""
    path = root / NOTE_FILE
    try:
        what, _, at = path.read_text(encoding="utf-8").strip().partition(" ")
        path.unlink()
    except (OSError, ValueError):
        return ""
    why = "stopped answering" if what == "froze" else "crashed"
    return f"Heads-up: I {why} at {at or 'some point'} and restarted myself. Everything's running again."


def supervise(script: str, host: str = "127.0.0.1", port: int = 8340, freeze_after: float = 0) -> int:
    """Run the server as a child and start it again whenever it asks to (after an update), crashes, or freezes
    (freeze_after seconds without answering; 0 turns that off). Ctrl+C stops both. Returns the exit code to leave
    with. Never loops forever: a taken port or a failed start stops at once, and so do too many crashes in a row."""
    if port_taken(host, port):
        print(ALREADY.format(port=port), flush=True)
        return 1
    crashes: list[float] = []
    while True:
        child = subprocess.Popen([sys.executable, script, CHILD_FLAG, *sys.argv[1:]])
        try:
            code = wait_or_unfreeze(child, host, port, freeze_after)
        except KeyboardInterrupt:
            try:
                code = child.wait(timeout=10)
            except (subprocess.TimeoutExpired, KeyboardInterrupt):
                child.kill()
                code = 1
            return code
        if code == RESTART_CODE:
            time.sleep(1)
            continue
        if code == STARTUP_FAILURE and port_taken(host, port):
            print(ALREADY.format(port=port), flush=True)
        if code in (0, STARTUP_FAILURE):  # stopped on purpose, or couldn't start: starting again won't help
            return code
        now = time.monotonic()
        crashes = [t for t in crashes if now - t < CRASH_WINDOW] + [now]
        if len(crashes) > MAX_CRASHES:
            print(f"[jarvis] Alfred crashed {len(crashes)} times in a row, so he's staying stopped. "
                  "Scroll up for the error, or ask Claude to look at it.", flush=True)
            return code if code != FROZEN else 1
        wait = CRASH_WAITS[len(crashes) - 1]
        leave_note(Path(script).resolve().parent, code == FROZEN)
        if code != FROZEN:
            print(f"[jarvis] Alfred crashed (exit code {code}): starting him again in {wait} seconds…", flush=True)
        time.sleep(wait)


async def watch(root: Path, busy: Callable[[], bool], restart_now: Callable[[], None] = restart,
                every: float = CHECK_EVERY, settle: float = SETTLE, idle_for: float = IDLE_FOR) -> None:
    """Restart once the code has changed, the change has settled and no answer is in progress."""
    start = fingerprint(root)
    while True:
        await asyncio.sleep(every)
        now = fingerprint(root)
        if now == start:
            continue
        await asyncio.sleep(settle)
        if fingerprint(root) != now:
            continue  # still being written: look again next time
        quiet_since = None
        while True:
            if busy():
                quiet_since = None
            elif quiet_since is None:
                quiet_since = time.monotonic()
            elif time.monotonic() - quiet_since >= idle_for:
                break
            await asyncio.sleep(1)
        restart_now()
        return
