"""The morning Instagram DM list while Wren is stuck (owner, 15 Dec 2026: "send me todays dm list", "wheres the 30 new").

    python -m hq.dm_daily [count]

Writes Desktop\\Instagram DMs\\<date>.md with up to 30 first DMs for leads we can't email and have never contacted:
about 18 UK and 12 rest of the world, trades first, at most 1 barber, no chains, a live Instagram that Owl checked
(posted in the last 6 months). Each DM is under 250 characters, one real thing about them, a question, no link, no
price, never "free", signed Kinetic Web Designs. Owl checks more handles (UK trades first) when there aren't enough.
Sends nothing: the owner sends these by hand.
"""
from __future__ import annotations

import asyncio
import collections
import json
import re
import sys
from datetime import date
from pathlib import Path

import kinetic_find as kf
import kinetic_store as st
import memory
from config import Settings
from hq import outbox
from hq.brain import Brain
from hq.premium import prescreen

FOLDER = Path.home() / "OneDrive" / "Desktop" / "Instagram DMs"
TRACKER = FOLDER / "ig_tracker.json"
QUOTA = {"GB": 18, "CA": 3, "ZA": 3, "AU": 2, "US": 2, "IE": 2, "GH": 2, "NG": 1, "IN": 1, "KE": 1}
TRADES = ["plumb", "electric", "roof", "builder", "general contractor", "decorat", "paint", "clean", "car repair",
          "mechanic", "locksmith", "tire", "garage", "landscap", "garden", "handyman", "pest", "service", "laundry",
          "tailor", "pet", "beauty", "nail", "spa", "skin", "hair", "barber", "cafe", "coffee", "restaurant"]
CHAIN = re.compile(r"david lloyd|bannatyne|th[eé]rapie|laser clinics|puregym|nuffield|everyone active|anytime fitness|"
                   r"dishoom|boston tea party|swat wildlife|\bclubs?\b|\bgroup\b|franchise", re.I)
TAIL = re.compile(r"\s+(in|of)\s+[A-Z][\w' ]+$|\s+(carpet cleaners?|cleaning services?|hair salon.*|& extensions.*|"
                  r"city centre|ltd|limited|inc)\b.*$", re.I)


def short_name(p: dict) -> str:
    """What a person calls the business: "Squeak and Bubbles", not "Squeak and Bubbles Carpet Cleaners Otley"."""
    name = re.sub(r"\s*\(.*?\)", "", outbox._short_name(p)).strip()
    town = str(p.get("town") or "").split(",")[0].strip()
    cut = name
    for _ in range(2):  # "Cafe Andaluz Glasgow City Centre" -> "Cafe Andaluz Glasgow" -> "Cafe Andaluz"
        cut = TAIL.sub("", cut).strip(" ,.-&")
        if town and cut.lower().endswith(" " + town.lower()):
            cut = cut[: -len(town) - 1].strip()
    cut = re.split(r"\s+and\s+(?=[A-Z])|\s*\|\s*", cut)[0] if len(cut) > 24 else cut  # "Guvner Motorsport and Guv's Garage"
    if cut.isupper() and len(cut) > 5:  # "MOHAN KEY MAKER CHABHI WALA" -> "Mohan Key Maker Chabhi Wala"
        cut = cut.title()
    return cut if len(cut) >= 3 else name


def praise(p: dict) -> str:
    """Their real Google rating, said honestly: only a 4.7 or higher is "brilliant"."""
    r, n = float(p.get("rating") or 0), int(p.get("reviews") or 0)
    town = str(p.get("town") or "").split(",")[0].strip()
    where = f" in {town}" if town and len(town) < 18 else ""
    if r >= 4.7 and n >= 10:
        return f"{r:.1f}★ from {n:,} Google reviews{where}, that's brilliant."
    if r >= 4.3 and n >= 10:
        return f"{n:,} Google reviews{where} and a {r:.1f}★ rating, people clearly rate you."
    return f"Came across you on Google{where}."


def problem(p: dict) -> str:
    """One real thing our check found on their website, in plain words, or ""."""
    line = re.sub(r"\s*\([^)]*\)", "", kf.biggest_problem(p).get("short") or "").strip()
    if not line or line.startswith("I had a look") or ":" in line:  # odd audit wording ("no main heading"): skip
        return ""
    return re.sub(r"\bgoogle\b", "Google", line)


def dm(p: dict) -> str:
    name, q = short_name(p), "Would you like to see what a new home page could look like?"
    gap = problem(p)
    for text in ([f"Hi {name}! {praise(p)} Quick one: {gap} {q}\nKinetic Web Designs"] if gap else []) + \
            [f"Hi {name}! {praise(p)} {q}\nKinetic Web Designs"]:
        if len(text) <= 250 and not re.search(r"\bfree\b", text, re.I):
            return text
    return ""


def _handle(p: dict, b) -> str:
    h = (p.get("instagram") or b.get(f"ig.handle.{p['id']}") or "").lstrip("@")
    m = re.search(r"instagram\.com/([A-Za-z0-9_.]{2,30})", h)
    return (m.group(1) if m else h).rstrip(".")


def rank(p: dict) -> tuple:
    kind = str(p.get("kind") or "").lower()
    return (next((i for i, t in enumerate(TRADES) if t in kind), 99), -int(p.get("reviews") or 0))


async def build(count: int = 30) -> list[dict]:
    s = Settings()
    b = Brain(memory.root(s) / "LSX HQ" / "brain.db")
    contacted = {r.get("name", "").lower() for r in st.rows_of(s, st.OUTREACH)}
    wren = set()
    if TRACKER.exists():
        wren = {a.get("ig", "").lower() for a in json.loads(TRACKER.read_text(encoding="utf-8")).get("accounts", [])}
    for old in FOLDER.glob("*.md"):  # never put a handle from an earlier day's list on today's again
        if old.stem != date.today().isoformat():
            wren |= {m.lower() for m in re.findall(r"^@([A-Za-z0-9_.]+)", old.read_text(encoding="utf-8"), re.M)}
    leads = [p for p in outbox.sole_traders(s, outbox.limited_companies(b)) if p["name"].lower() not in contacted]
    handles = collections.Counter(_handle(p, b).lower() for p in leads if _handle(p, b))
    picked, per_country, per_kind, seen, owl_checks = [], collections.Counter(), collections.Counter(), set(), 0
    for p in sorted(leads, key=lambda p: (p.get("country") != "GB", rank(p))):
        if len(picked) >= count:
            break
        co, kind, h = p.get("country") or "", str(p.get("kind") or "").lower(), _handle(p, b)
        hl = h.lower()
        if not h or co not in QUOTA or per_country[co] >= QUOTA[co] or hl in seen or hl in wren or handles[hl] > 1:
            continue
        if b.get(f"ig.dm.{hl}") or b.get(f"ig.dead.{hl}") or b.get(f"ig.none.{p['id']}"):
            continue
        if any(w in kind for w in ("car dealer", "department", "store")) or CHAIN.search(p["name"]) or CHAIN.search(h):
            continue
        if any(re.search(pat, p["name"].lower()) for pat in prescreen.NAME_HOLD):
            continue
        if "barber" in kind and any("barber" in k for k in per_kind):
            continue
        if per_kind[kind] >= (4 if co == "GB" else 2) or int(p.get("reviews") or 0) < 10:
            continue
        ok = b.get(f"ig.ok.{hl}")
        if ok is None and owl_checks < 120:  # Owl's check: a real, live profile that is theirs
            owl_checks += 1
            ok = await outbox.instagram_exists(h, p["name"])
            if ok is not None:
                b.set(f"ig.ok.{hl}", ok)
        if ok is not True:
            continue
        text = dm(p)
        if not text:
            continue
        picked.append({"handle": "@" + h, "name": short_name(p), "country": co, "trade": p.get("kind") or "",
                       "dm": text})
        per_country[co] += 1
        per_kind[kind] += 1
        seen.add(hl)
    return picked


def write(items: list[dict], day: date) -> Path:
    FOLDER.mkdir(parents=True, exist_ok=True)
    out = FOLDER / f"{day.isoformat()}.md"
    lines = [f"# Instagram DMs for {day.strftime('%A %d %B %Y')}", "",
             f"{len(items)} DMs. Search the @name on Instagram, paste the message, send. Nothing has been sent yet.", ""]
    for i, o in enumerate(items, 1):
        lines += [f"## {i}. {o['name']} ({o['country']}, {o['trade']})", "", o["handle"], "", "```", o["dm"], "```", ""]
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


def main(argv: list[str]) -> int:
    count = int(argv[1]) if len(argv) > 1 else 30
    items = asyncio.run(build(count))
    path = write(items, date.today())
    print(json.dumps({"file": str(path), "count": len(items)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
