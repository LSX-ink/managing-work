"""Bark scanners (owner, 9 Dec 2026: "have 2 more bots also scan bark for leads the best of the best", "scan every 30
minutes for new ones if real pays good start communication"). Iris and two scanner assistants read each new Bark lead
in the owner's Chrome and score it 0-10 through three lenses:
- Iris, fit: something we sell (website, shop, Shopify, logo) with a budget that reaches our prices
- Wynn, real: verified phone, a clear brief in their own words, a real business, no scam or job-hunting signs
- Vale, will they hire: budget, "ready/likely to hire", go-live soon, 0-2 pro replies, posted in the last 24 hours
A lead only counts as best of the best when all three score it 7 or more. Each one goes to the owner's phone with a
ready reply. Only leads from the last 24 hours are looked at, and each lead once.

python -m hq.bark seen ID            "new" (and remembers it) or "seen"
python -m hq.bark best NAME CREDITS "<what>" SCORES   records a 7+/7+/7+ lead and alerts the owner's phone
python -m hq.bark alert "<text>"      any other Bark heads-up to the owner's phone
python -m hq.bark today               leads seen and best-of-the-best today
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

SCANNERS = {"Iris": "fit", "Wynn": "real", "Vale": "will they hire"}
BEST = 7
MAX_CREDITS = 45
BARK_OFF = True  # owner, 10 Dec 2026: Bark left (refund asked); Wynn now builds mock-ups, Vale digs emails for Hawk


def day() -> str:
    return time.strftime("%Y-%m-%d")


def mark_seen(b, lead_id: str) -> bool:
    """True the first time a lead is seen."""
    key = f"bark.seen.{lead_id.strip().lower()}"
    if b.get(key):
        return False
    b.set(key, time.time())
    b.set(f"bark.day.{day()}.seen", (b.get(f"bark.day.{day()}.seen") or 0) + 1)
    return True


def parse_scores(text: str) -> dict:
    """"Iris 8, Wynn 9, Vale 7" → {"Iris": 8, ...}."""
    out = {}
    for part in text.replace(";", ",").split(","):
        bits = part.strip().split()
        if len(bits) == 2 and bits[0].title() in SCANNERS and bits[1].isdigit():
            out[bits[0].title()] = int(bits[1])
    return out


def is_best(scores: dict, credits: int) -> bool:
    return set(scores) == set(SCANNERS) and all(v >= BEST for v in scores.values()) and 0 < credits <= MAX_CREDITS


def best_note(name: str, credits: int, what: str, scores: dict) -> str:
    s = ", ".join(f"{k} {v}" for k, v in scores.items())
    return (f"BARK BEST LEAD: {name}, {what} ({credits} credits). Scores: {s}. Your reply is ready in "
            f"Desktop/Bark/replies. Tap Contact on Bark, paste it, then call them.")


def main(argv: list[str]) -> str:
    import asyncio
    import alerts
    import memory
    from config import Settings
    from hq.brain import Brain
    s = Settings()
    b = Brain(memory.root(s) / "LSX HQ" / "brain.db")
    cmd, a = (argv + [""])[0], argv[1:] + ["", "", "", ""]
    if cmd in ("best", "alert") and BARK_OFF:  # owner, 10 Dec 2026: left Bark, "don't give updates about bark"
        return "Bark is off (owner, 10 Dec 2026): no alerts. Iris, Wynn and Vale have moved to other teams."
    if cmd == "seen":
        return "new" if mark_seen(b, a[0]) else "seen"
    if cmd == "best":
        scores, credits = parse_scores(a[3]), int(a[1] or 0)
        if not is_best(scores, credits):
            return "not best of the best (needs Iris, Wynn and Vale all 7+, and 45 credits or fewer)"
        best = b.get(f"bark.day.{day()}.best") or []
        if any(x["name"] == a[0] for x in best):
            return "already alerted"
        best.append({"name": a[0], "credits": credits, "what": a[2][:200], "scores": scores, "at": time.time()})
        b.set(f"bark.day.{day()}.best", best)
        note = best_note(a[0], credits, a[2][:200], scores)
        b.log("designer", note, "win", {"type": "bark-best"})
        asyncio.run(alerts.push(s, note, "lead"))
        return "alerted"
    if cmd == "alert":
        b.log("designer", a[0][:500], "info")
        asyncio.run(alerts.push(s, a[0][:500], "lead"))
        return "alerted"
    if cmd == "today":
        return json.dumps({"seen": b.get(f"bark.day.{day()}.seen") or 0, "best": b.get(f"bark.day.{day()}.best") or []})
    return __doc__


if __name__ == "__main__":
    print(main(sys.argv[1:]))
