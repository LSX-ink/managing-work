"""Voice timers ("set a timer for 5 minutes") and break mode ("take a break" until called by name).

Both are for the whole Jarvis server, not one page: a timer rings on every open page, and a break silences
Alfred everywhere. server.py registers the announce function with set_announcer at startup.
"""

import asyncio
import re
import time
from dataclasses import dataclass, field
from typing import Awaitable, Callable

from config import Settings

Announce = Callable[[str, str], Awaitable[None]]
_announce: Announce | None = None
MAX_SECONDS = 24 * 3600


@dataclass
class Timer:
    label: str
    ends: float
    task: asyncio.Task | None = field(default=None, repr=False)
    paused: float | None = None  # seconds left while paused ("pause the timer"); None while it runs


def left(timer: Timer, now: float | None = None) -> float:
    """Seconds still to go: frozen while the timer is paused."""
    return timer.paused if timer.paused is not None else timer.ends - (time.monotonic() if now is None else now)


timers: dict[str, Timer] = {}
on_break = False
stopwatch: dict = {}  # {"start": monotonic seconds, "laps": [lap times]} while one is running
last_laps: list[float] = []  # the laps of the stopwatch that was stopped last, for "what were my lap times?"


def set_announcer(announce: Announce) -> None:
    global _announce
    _announce = announce


def spoken(seconds: float) -> str:
    """90 -> '1 minute 30 seconds'."""
    seconds = max(0, round(seconds))
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    parts = [f"{n} {unit}{'' if n == 1 else 's'}" for n, unit in ((h, "hour"), (m, "minute"), (s, "second")) if n]
    return " ".join(parts) or "0 seconds"


async def _ring(settings: Settings, timer: Timer) -> None:
    await asyncio.sleep(max(0.0, timer.ends - time.monotonic()))
    timers.pop(timer.label.lower(), None)
    last_set.update(key=timer.label.lower(), at=time.monotonic())
    if _announce:
        name = "Your timer" if timer.label == "timer" else f"Your {timer.label} timer"
        await _announce(f"{settings.user_address.capitalize()}, {name[0].lower() + name[1:]} is done.", "timer")


lengths: dict[str, tuple[str, float]] = {}  # label key -> (label, seconds) as last set, for "same timer again"
last_set: dict = {"key": "", "at": float("-inf")}  # "at": when a timer was last set or rang


def set_timer(settings: Settings, seconds: float, label: str = "", remember: bool = True) -> str:
    seconds = float(seconds)
    if not 0 < seconds <= MAX_SECONDS:
        raise ValueError("Timers can run from 1 second to 24 hours.")
    label = re.sub(r"\s+", " ", str(label or "")).strip()[:40] or "timer"
    old = timers.pop(label.lower(), None)
    if old and old.task:
        old.task.cancel()
    timer = Timer(label, time.monotonic() + seconds)
    timer.task = asyncio.get_running_loop().create_task(_ring(settings, timer))
    timers[label.lower()] = timer
    if remember:
        lengths[label.lower()] = (label, seconds)
        last_set.update(key=label.lower(), at=time.monotonic())
    return "Timer set for " + spoken(seconds) + "." if label == "timer" else f"The {label} timer is set for {spoken(seconds)}."


def list_timers() -> str:
    if not timers:
        return "No timers are running."
    now = time.monotonic()
    return "Running timers: " + "; ".join(f"{t.label}: {spoken(left(t, now))} left{' (paused)' if t.paused is not None else ''}"
                                          for t in timers.values()) + "."


def cancel_timer(label: str = "") -> str:
    if not timers:
        return "No timers are running."
    key = str(label or "").strip().lower()
    if not key:
        if len(timers) > 1:
            return "More than one timer is running; say which: " + ", ".join(t.label for t in timers.values()) + "."
        key = next(iter(timers))
    timer = timers.pop(key, None) or timers.pop(key.removesuffix(" timer"), None)
    if not timer:
        return f"There's no {label} timer. " + list_timers()
    if timer.task:
        timer.task.cancel()
    return f"Cancelled the {timer.label} timer." if timer.label != "timer" else "Cancelled the timer."


def cancel_all() -> str:
    """'Cancel all my timers': stops every countdown at once (the stopwatch is left alone)."""
    if not timers:
        return "No timers are running."
    gone = list(timers.values())
    timers.clear()
    for t in gone:
        if t.task:
            t.task.cancel()
    if len(gone) == 1:
        return "Cancelled the timer." if gone[0].label == "timer" else f"Cancelled the {gone[0].label} timer."
    return f"Cancelled all {len(gone)} timers: " + ", ".join(t.label for t in gone) + "."


def next_up(now: float | None = None) -> str:
    """'Which timer finishes next?': the running timer with the least time left; paused ones wait at the end."""
    if not timers:
        return "No timers are running."
    now = time.monotonic() if now is None else now
    running = sorted((t for t in timers.values() if t.paused is None), key=lambda t: left(t, now))
    if not running:
        return "All your timers are paused. " + list_timers()
    first = running[0]
    name = "The timer" if first.label == "timer" else f"The {first.label} timer"
    said = f"{name} is next, with {spoken(left(first, now))} left."
    if len(running) > 1:
        after = running[1]
        said += f" Then {'the timer' if after.label == 'timer' else 'the ' + after.label + ' timer'}, in {spoken(left(after, now))}."
    return said


def add_time(settings: Settings, seconds: float, label: str = "") -> str:
    """'Add 5 minutes to the timer': the running timer rings that much later (a negative amount takes time off)."""
    if not timers:
        return "No timers are running."
    key = str(label or "").strip().lower().removesuffix(" timer")
    if not key:
        if len(timers) > 1:
            return "More than one timer is running; say which: " + ", ".join(t.label for t in timers.values()) + "."
        key = next(iter(timers))
    timer = timers.get(key)
    if not timer:
        return f"There's no {label} timer. " + list_timers()
    remaining = left(timer) + float(seconds)
    if remaining <= 0:
        return cancel_timer(timer.label if timer.label != "timer" else "")
    what = "The timer" if timer.label == "timer" else f"The {timer.label} timer"
    if timer.paused is not None:
        timer.paused = min(remaining, MAX_SECONDS)
        return f"{what} now has {spoken(timer.paused)} left. It's still paused."
    set_timer(settings, remaining, timer.label if timer.label != "timer" else "", remember=False)
    return f"{what} now has {spoken(remaining)} left."


def repeat_timer(settings: Settings, label: str = "") -> str:
    """'Same timer again' / 'restart the pasta timer': start it over at the length it was last set to."""
    key = str(label or "").strip().lower().removesuffix(" timer") or last_set["key"]
    if key not in lengths:
        return (f"I haven't set {'an' if label.strip()[:1].lower() in 'aeiou' else 'a'} {label.strip()} timer yet." if label else "I haven't set a timer yet.") + " Say something like \"set a timer for 10 minutes\"."
    name, seconds = lengths[key]
    set_timer(settings, seconds, "" if name == "timer" else name)
    return f"Started the {'' if name == 'timer' else name + ' '}timer again for {spoken(seconds)}."


def _pick(label: str) -> Timer | str:
    """The timer a pause/resume means: the named one, or the only one running."""
    if not timers:
        return "No timers are running."
    key = str(label or "").strip().lower().removesuffix(" timer")
    if not key:
        if len(timers) > 1:
            return "More than one timer is running; say which: " + ", ".join(t.label for t in timers.values()) + "."
        key = next(iter(timers))
    return timers.get(key) or f"There's no {label} timer. " + list_timers()


def pause_timer(label: str = "") -> str:
    """'Pause the timer': it stops counting down until 'resume the timer'."""
    timer = _pick(label)
    if isinstance(timer, str):
        return timer
    what = "The timer" if timer.label == "timer" else f"The {timer.label} timer"
    if timer.paused is not None:
        return f"{what} is already paused, with {spoken(timer.paused)} left."
    timer.paused = max(1.0, timer.ends - time.monotonic())
    if timer.task:
        timer.task.cancel()
        timer.task = None
    return f"{what} is paused with {spoken(timer.paused)} left. Say \"resume the timer\" when you're ready."


def resume_timer(settings: Settings, label: str = "") -> str:
    timer = _pick(label)
    if isinstance(timer, str):
        return timer
    what = "The timer" if timer.label == "timer" else f"The {timer.label} timer"
    if timer.paused is None:
        return f"{what} isn't paused. It has {spoken(left(timer))} left."
    timer.ends, timer.paused = time.monotonic() + timer.paused, None
    timer.task = asyncio.get_running_loop().create_task(_ring(settings, timer))
    return f"{what} is running again, with {spoken(left(timer))} left."


# ---- break mode --------------------------------------------------------------------

def take_break() -> str:
    global on_break
    on_break = True
    return "On a break: say nothing more now. You'll ignore everything, announcements included, until called by name."


def wakes_from_break(settings: Settings, text: str) -> bool:
    """While on a break, only a message that uses Alfred's (or Jarvis's) name ends it."""
    global on_break
    if not on_break:
        return True
    if re.search(rf"\b{re.escape(settings.persona)}\b", text, re.I):
        on_break = False
        return True
    return False


def tool_definitions() -> list[dict]:
    return [
        {
            "name": "set_timer",
            "description": "Start a countdown timer that announces itself (with a chime) when it ends. Setting a "
                           "timer with the same label replaces it.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "seconds": {"type": "number", "description": "Length in seconds, e.g. 90 for a minute and a half."},
                    "label": {"type": "string", "description": "Optional name, e.g. 'pasta'."},
                },
                "required": ["seconds"],
                "additionalProperties": False,
            },
        },
        {
            "name": "check_timers",
            "description": "How long is left on each running timer.",
            "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
        },
        {
            "name": "cancel_timer",
            "description": "Stop a running timer.",
            "input_schema": {
                "type": "object",
                "properties": {"label": {"type": "string", "description": "Which timer; leave out if only one runs."}},
                "additionalProperties": False,
            },
        },
        {
            "name": "take_a_break",
            "description": "Go quiet when the user says 'take a break' (or similar): ignore everything, including "
                           "your own announcements, until they say your name. Reply with a very short goodbye.",
            "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    ]


NAMES = {t["name"] for t in tool_definitions()}


def run_tool(name: str, args: dict, settings: Settings) -> str:
    if name == "set_timer":
        return set_timer(settings, args["seconds"], args.get("label") or "")
    if name == "check_timers":
        return list_timers()
    if name == "cancel_timer":
        return cancel_timer(args.get("label") or "")
    return take_break()


def start_stopwatch(now: float | None = None) -> str:
    restarted = bool(stopwatch)
    stopwatch.clear()
    stopwatch.update(start=time.monotonic() if now is None else now, laps=[])
    return "Stopwatch restarted." if restarted else "Stopwatch started."


def _elapsed(now: float | None = None) -> float:
    """Stopwatch time so far; it stands still while paused."""
    end = stopwatch.get("paused_at") or (time.monotonic() if now is None else now)
    return end - stopwatch["start"]


def check_stopwatch(now: float | None = None) -> str:
    if not stopwatch:
        return "There's no stopwatch running."
    return f"{spoken(_elapsed(now))} on the stopwatch." + (" It's paused." if stopwatch.get("paused_at") else "")


def pause_stopwatch(now: float | None = None) -> str:
    """'Pause the stopwatch': the time stops counting but is kept, unlike 'stop the stopwatch'."""
    if not stopwatch:
        return "There's no stopwatch running."
    if stopwatch.get("paused_at"):
        return f"The stopwatch is already paused at {spoken(_elapsed(now))}."
    stopwatch["paused_at"] = time.monotonic() if now is None else now
    return f"Stopwatch paused at {spoken(_elapsed(now))}. Say \"resume the stopwatch\" to carry on."


def resume_stopwatch(now: float | None = None) -> str:
    if not stopwatch:
        return "There's no stopwatch running."
    if not stopwatch.get("paused_at"):
        return f"The stopwatch isn't paused. It's on {spoken(_elapsed(now))}."
    stopwatch["start"] += (time.monotonic() if now is None else now) - stopwatch.pop("paused_at")
    return f"Stopwatch running again from {spoken(_elapsed(now))}."


def lap_stopwatch(now: float | None = None) -> str:
    if not stopwatch:
        return "There's no stopwatch running."
    total = _elapsed(now)
    lap = total - sum(stopwatch["laps"])
    stopwatch["laps"].append(lap)
    return f"Lap {len(stopwatch['laps'])}: {spoken(lap)}."


def stop_stopwatch(now: float | None = None) -> str:
    if not stopwatch:
        return "There's no stopwatch running."
    total = _elapsed(now)
    laps = len(stopwatch["laps"])
    last_laps[:] = stopwatch["laps"]
    stopwatch.clear()
    return f"Stopped at {spoken(total)}{f' after {laps} lap' + ('s' if laps != 1 else '') if laps else ''}."


def _lap_said(seconds: float) -> str:
    """Laps under a minute keep a tenth of a second (12.3 seconds); longer ones are said like any time."""
    return f"{seconds:.1f} seconds".replace(".0 seconds", " seconds") if seconds < 59.95 else spoken(seconds)


def lap_report(which: str = "all") -> str:
    """'What were my lap times?', 'what was my fastest lap?' (also 'slowest', 'average'), from the running
    stopwatch or, once stopped, the last one."""
    laps = stopwatch.get("laps") or last_laps
    if not laps:
        return "There are no laps yet. Say \"lap\" while the stopwatch is running."
    if which in ("fastest", "quickest", "best"):
        i = min(range(len(laps)), key=laps.__getitem__)
        return f"Your fastest lap was lap {i + 1}, at {_lap_said(laps[i])}."
    if which in ("slowest", "worst"):
        i = max(range(len(laps)), key=laps.__getitem__)
        return f"Your slowest lap was lap {i + 1}, at {_lap_said(laps[i])}."
    if which == "average":
        return f"Your average lap was {_lap_said(sum(laps) / len(laps))}, over {len(laps)} lap{'s' if len(laps) != 1 else ''}."
    if which == "last":
        return f"Lap {len(laps)} was {_lap_said(laps[-1])}."
    return ", ".join(f"lap {i}: {_lap_said(t)}" for i, t in enumerate(laps, 1)).capitalize() + "."
