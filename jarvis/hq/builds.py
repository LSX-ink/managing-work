"""Command line for the mock-up builder run (owner, 30 Nov 2026: Iris and 3 assistant builders, 4 at once).

python -m hq.builds next             the next up-to-4 leads to build, as JSON, each with its builder
python -m hq.builds add SOURCE NAME [REF] [NOTE]   queue a lead (bark, lead_site, email, dm)
python -m hq.builds done KEY [LINK]  a builder finished (with the live link) or held it back (no link)
python -m hq.builds status           who's building what and what's waiting
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def main(argv: list[str]) -> str:
    import memory
    from config import Settings
    from hq import agents
    from hq.brain import Brain
    b = Brain(memory.root(Settings()) / "LSX HQ" / "brain.db")
    cmd, a = (argv + [""])[0], argv[1:] + ["", "", ""]
    if cmd == "next":
        return json.dumps(agents.next_builds(b), indent=1)
    if cmd == "add":
        return "queued" if agents.queue_build(b, a[0], a[1], a[2], a[3]) else "already queued or built"
    if cmd == "done":
        agents.build_done(b, a[0], a[1])
        if b.get("drafts.alert"):  # a yes's first draft is ready: the owner's phone gets the link to approve
            import asyncio
            import alerts
            try:
                asyncio.run(alerts.push(Settings(), b.get("drafts.alert"), "lead"))
                b.set("drafts.alert", "")
            except Exception:
                pass  # Iris's next run sends it instead
        return "ok"
    if cmd == "status":
        return agents.build_line(b)
    return __doc__


if __name__ == "__main__":
    print(main(sys.argv[1:]))
