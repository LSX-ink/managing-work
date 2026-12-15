"""Freeze recorder (11 Dec 2026: HQ stopped answering twice in one morning, both times during Hawk's run).

A small thread beside HQ's event loop asks the loop to answer every few seconds. When the loop hasn't answered for
FROZEN_AFTER seconds, something is blocking it (code that never gives the loop a turn), so the thread writes down
exactly what the loop thread is doing, and which agents are mid-run, in "HQ freeze log.md" next to the brain.
It only writes; it never stops or restarts anything (the outside watchdog does that).
"""

import asyncio
import sys
import threading
import time
import traceback
from datetime import datetime
from pathlib import Path

CHECK_EVERY = 5      # seconds between pings
FROZEN_AFTER = 60    # seconds without an answer before the loop counts as frozen
LOG_NAME = "HQ freeze log.md"
AGAIN_EVERY = 120    # 15 Dec 2026: still frozen this long after the last entry: write another (one snapshot can't
MAX_ENTRIES = 5      # tell a stuck line from a slow loop), at most this many per freeze


def stack_of(thread_id: int) -> str:
    frame = sys._current_frames().get(thread_id)
    return "".join(traceback.format_stack(frame)) if frame else "(no stack: the thread has ended)"


def other_stacks(loop_thread: int) -> str:
    """The other busy threads (work handed off with asyncio.to_thread): one of them can hold the loop up too."""
    names = {t.ident: t.name for t in threading.enumerate()}
    out = []
    for ident, frame in sys._current_frames().items():
        name = names.get(ident, "?")
        if ident in (loop_thread, threading.get_ident()) or frame is None:
            continue
        stack = traceback.format_stack(frame)
        if not stack or "threading.py" in stack[-1] and ("wait" in stack[-1] or "_worker" in stack[-1]):
            continue  # idle: waiting for work
        out.append(f"Thread {name}:\n\n```\n{''.join(stack[-12:])}```\n")
    return "\n".join(out)


def report(stack: str, seconds: float, running: list[str], when: datetime | None = None, others: str = "") -> str:
    when = when or datetime.now()
    agents = ", ".join(running) or "none"
    return (f"\n## {when:%Y-%m-%d %H:%M:%S}: HQ frozen for {seconds:.0f}s\n\n"
            f"Agents mid-run: {agents}\n\nWhat the loop was doing (most recent call last):\n\n```\n{stack}```\n"
            + (f"\nOther busy threads:\n\n{others}" if others else ""))


class FreezeRecorder:
    def __init__(self, loop: asyncio.AbstractEventLoop, log_dir: Path, running=lambda: [],
                 check_every: float = CHECK_EVERY, frozen_after: float = FROZEN_AFTER):
        self.loop, self.log_dir, self.running = loop, Path(log_dir), running
        self.check_every, self.frozen_after = check_every, frozen_after
        self.loop_thread = threading.get_ident()  # built on the loop's own thread
        self.last_answer = time.monotonic()
        self.recorded = False  # first entry of this freeze written
        self.entries, self.next_at = 0, 0.0
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._watch, name="hq-freeze-recorder", daemon=True)

    def start(self) -> "FreezeRecorder":
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()

    def _answer(self) -> None:
        self.last_answer = time.monotonic()
        self.recorded, self.entries = False, 0

    def check(self) -> str | None:
        """One check: the report written, if the loop has just been found frozen."""
        quiet = time.monotonic() - self.last_answer
        if quiet < self.frozen_after:
            return None
        if self.recorded and (self.entries >= MAX_ENTRIES or time.monotonic() < self.next_at):
            return None
        self.recorded, self.entries, self.next_at = True, self.entries + 1, time.monotonic() + AGAIN_EVERY
        try:
            running = list(self.running())
        except Exception:
            running = ["(couldn't read)"]
        try:
            others = other_stacks(self.loop_thread)
        except Exception:
            others = ""
        text = report(stack_of(self.loop_thread), quiet, running, others=others)
        try:
            self.log_dir.mkdir(parents=True, exist_ok=True)
            with open(self.log_dir / LOG_NAME, "a", encoding="utf-8") as f:
                f.write(text)
        except OSError:
            pass
        return text

    def _watch(self) -> None:
        while not self._stop.wait(self.check_every):
            try:
                self.loop.call_soon_threadsafe(self._answer)
            except RuntimeError:  # the loop has closed
                return
            self.check()
