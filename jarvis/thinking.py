"""Alfred thinks for himself between requests, while the user stays in charge.

Every so often during the day (JARVIS_THINK_MINUTES, 08:00 to 21:59), Alfred looks over what he knows right now:
the time, reminders, open to-dos, recent heads-ups and what he's learned about the user. A quick model call decides
whether anything is worth raising (a clash, something forgotten, a good moment for a job). If so, he says one short
line, always as an offer or a question ("Shall I...?"). He never acts on a thought by himself: the user decides.

His latest thoughts also go into his instructions for the next replies, so when the user speaks he already knows
what's going on and can answer quicker and sharper.

The user controls it by voice: "stop thinking out loud", "start thinking again", "think less" (fewer a day),
"what have you been thinking about?". The log lives in thoughts.json in his memory folder.
"""

import asyncio
import datetime as dt
import re
from typing import Awaitable, Callable

import aboutyou
import homestore as hs
import reminders
import todo
from config import Settings

FILE = "thoughts.json"
NAMES = {"alfred_thinking"}
FIRST_LOOK = 300  # seconds after start-up before the first think
AWAKE = (8, 22)  # thinks out loud only between these hours
KEEP = 40  # thoughts kept in the log
IN_PROMPT_HOURS = 6  # thoughts this recent go into his instructions
MAX_CHARS = 220

PROMPT = """You are the quiet background mind of Alfred, a voice assistant. The user is Alfred's leader: Alfred \
suggests, the user decides. Look at the situation below and decide if there is ONE thing truly worth raising with \
the user right now: a clash, something due soon they may have forgotten, a to-do that fits this moment, or a helpful \
next step. Use only the facts given; never invent anything.
If there is, reply with one short spoken sentence (under 30 words), phrased as an offer or a question for the user \
to decide, e.g. "Your dentist reminder is at 3 and you've got the call at 2:45. Shall I move the reminder to 4?"
Never say you have done something. Never suggest sending, buying, paying, posting or deleting without asking.
If nothing is clearly worth interrupting for, or it repeats a recent thought, reply exactly: NOTHING"""


def _state(settings: Settings) -> dict:
    found = hs.load(settings, FILE, {})
    found.setdefault("on", True)
    found.setdefault("per_day", settings.think_per_day)
    found.setdefault("log", [])
    return found


def _now() -> dt.datetime:
    return dt.datetime.now()


def said_today(state: dict, now: dt.datetime) -> int:
    day = now.strftime("%Y-%m-%d")
    return sum(1 for t in state["log"] if t.get("at", "").startswith(day) and t.get("said"))


def situation(settings: Settings, recent_alerts: list[str], now: dt.datetime | None = None) -> str:
    """Everything Alfred looks over when he thinks, as plain lines."""
    now = now or _now()
    parts = [f"Now: {now.strftime('%A %d %B %Y, %H:%M')}."]
    for label, get in (("Reminders", lambda: reminders.listing(settings, now)),
                       ("Open to-dos", lambda: "; ".join(todo.open_items(settings)[:15]) or "none"),
                       ("About the user", lambda: "; ".join(aboutyou.facts(settings)[-15:]) or "nothing yet")):
        try:
            parts.append(f"{label}: {get()}")
        except Exception as exc:  # noqa: BLE001 - one unreadable file mustn't stop him thinking
            parts.append(f"{label}: (couldn't read: {exc.__class__.__name__})")
    if recent_alerts:
        parts.append("Recent heads-ups: " + " | ".join(a[:160] for a in recent_alerts[-8:]))
    return "\n".join(parts)


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9']+", text.lower()) if len(w) > 3}


def repeats(thought: str, log: list[dict], now: dt.datetime) -> bool:
    """True when much the same thought was had in the last day."""
    new = _words(thought)
    since = (now - dt.timedelta(days=1)).strftime("%Y-%m-%d %H:%M")
    for old in log:
        if old.get("at", "") < since:
            continue
        seen = _words(old.get("text", ""))
        if new and seen and len(new & seen) / len(new | seen) >= 0.6:
            return True
    return False


def clean_thought(text: str) -> str:
    text = re.sub(r"\s+", " ", (text or "").strip().strip('"'))
    if not text or text.upper().startswith("NOTHING"):
        return ""
    return text[:MAX_CHARS]


async def think_once(settings: Settings, client, recent_alerts: list[str], now: dt.datetime | None = None) -> str:
    """Think once. Returns the line to say, or '' (nothing worth it, off, quiet hours, or the day's limit reached)."""
    now = now or _now()
    state = await asyncio.to_thread(_state, settings)
    if not state["on"] or not (AWAKE[0] <= now.hour < AWAKE[1]) or said_today(state, now) >= state["per_day"]:
        return ""
    recent = "\n".join(f"- {t['at'][11:]} {t['text']}" for t in state["log"][-5:]) or "(none)"
    facts = await asyncio.to_thread(situation, settings, recent_alerts, now)
    try:
        answer = await client.messages.create(
            model=settings.cheap_model or settings.big_model, max_tokens=150, system=PROMPT,
            messages=[{"role": "user", "content": f"{facts}\n\nYour recent thoughts:\n{recent}"}])
        thought = clean_thought("".join(getattr(b, "text", "") for b in answer.content))
    except Exception as exc:  # noqa: BLE001 - thinking is a bonus; a failed call never matters
        print(f"[jarvis] Thinking: {exc!r}", flush=True)
        return ""
    if not thought or repeats(thought, state["log"], now):
        return ""
    state = await asyncio.to_thread(_state, settings)  # read again: the user may have changed a setting meanwhile
    state["log"] = [*state["log"], {"at": now.strftime("%Y-%m-%d %H:%M"), "text": thought, "said": True}][-KEEP:]
    await asyncio.to_thread(hs.save, settings, FILE, state)
    return thought


async def watch(settings: Settings, client, announce: Callable[[str, str], Awaitable[None]],
                recent_alerts: Callable[[], list[str]], someone_there: Callable[[], bool]) -> None:
    """Think every JARVIS_THINK_MINUTES and say what's worth saying."""
    await asyncio.sleep(FIRST_LOOK)
    while True:
        try:
            if someone_there() and (thought := await think_once(settings, client, recent_alerts())):
                await announce(thought, "thought")
        except Exception as exc:  # noqa: BLE001 - must never stop the watcher
            print(f"[jarvis] Thinking: {exc!r}", flush=True)
        await asyncio.sleep(max(5, settings.think_minutes) * 60)


def prompt_section(settings: Settings, now: dt.datetime | None = None) -> str:
    """His latest thoughts, so his next replies already take them into account."""
    now = now or _now()
    since = (now - dt.timedelta(hours=IN_PROMPT_HOURS)).strftime("%Y-%m-%d %H:%M")
    recent = [t for t in _state(settings)["log"] if t.get("at", "") >= since][-3:]
    rules = ("\n\nThe user is your leader. You may think ahead and suggest, but they decide: ask before acting on "
             "your own ideas, and when they give an order, that order wins over your own plans.")
    if not recent:
        return rules
    return rules + ("\n\nWhat you've been thinking about lately (already said to the user; use it to answer quicker, "
                    "don't repeat it unless asked):\n" + "\n".join(f"- {t['at'][11:]} {t['text']}" for t in recent))


def tool_definitions() -> list[dict]:
    return [{
        "name": "alfred_thinking",
        "description": "Your own background thinking (you raise a useful thought now and then, as a suggestion). "
                       "Use when the user asks what you've been thinking about, tells you to stop or start thinking "
                       "out loud, or to think out loud more or less often.",
        "input_schema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["recent", "on", "off", "per_day"]},
                "per_day": {"type": "integer", "description": "For per_day: how many thoughts a day at most (1-12)."},
            },
            "required": ["action"],
            "additionalProperties": False,
        },
    }]


def run_tool(name: str, args: dict, settings: Settings, http=None) -> str:
    state = _state(settings)
    action = args.get("action")
    if action == "recent":
        if not state["log"]:
            return "No thoughts logged yet."
        return "Recent thoughts: " + "; ".join(f"{t['at'][5:]} {t['text']}" for t in state["log"][-6:])
    if action in ("on", "off"):
        state["on"] = action == "on"
        hs.save(settings, FILE, state)
        return ("Thinking out loud is on again." if state["on"] else
                "I'll keep my thoughts to myself until you say otherwise.")
    if action == "per_day":
        state["per_day"] = min(max(int(args.get("per_day") or 4), 1), 12)
        hs.save(settings, FILE, state)
        return f"I'll raise at most {state['per_day']} thoughts a day."
    raise ValueError("Unknown thinking action.")
