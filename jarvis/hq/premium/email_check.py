"""Does a lead have an email address Vera can use? Run before a builder starts (16 Dec 2026: no email,
no email concept; the lead stays open for the Instagram DM list instead).

    python -m hq.premium.email_check <lead id> [<lead id> ...]

Prints one JSON line per lead: {"id": ..., "email": "<address or empty>", "dm_only": bool, "instagram": "<handle>"}
Uses the same lookup as Vera (listing, then their website and contact pages) and caches it in the brain as
email.<id>, so Vera does not look it up again. Plain web reads, no AI.
"""
from __future__ import annotations

import asyncio
import json
import sys

sys.path.insert(0, ".")

import httpx  # noqa: E402

import kinetic_store as k  # noqa: E402
import memory  # noqa: E402
from config import Settings  # noqa: E402
from hq import outbox  # noqa: E402
from hq.brain import Brain  # noqa: E402


class _Ctx:
    def __init__(self, brain, http):
        self.brain, self.http = brain, http


async def check(ids: list[str]) -> list[dict]:
    s = Settings()
    b = Brain(memory.root(s) / "LSX HQ" / "brain.db")
    rows = {str(x.get("id")): x for x in k.rows_of(s, k.PROSPECTS)}
    out = []
    async with httpx.AsyncClient(follow_redirects=True) as http:
        ctx = _Ctx(b, http)
        for pid in ids:
            p = rows.get(str(pid))
            if not p:
                out.append({"id": pid, "email": "", "dm_only": False, "instagram": "", "error": "lead not found"})
                continue
            try:
                addr = await asyncio.wait_for(outbox.email_for(ctx, p), 150)
            except Exception:
                addr = ""
            out.append({"id": pid, "email": addr or "", "dm_only": bool(p.get("dm_only")),
                        "instagram": p.get("instagram") or b.get(f"ig.handle.{pid}") or ""})
    return out


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    for r in asyncio.run(check(argv[1:])):
        print(json.dumps(r, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
