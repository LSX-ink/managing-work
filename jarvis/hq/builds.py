"""Command line for the mock-up builder run (owner, 30 Nov 2026: Iris and 3 assistant builders, 4 at once).

python -m hq.builds next             the next up-to-4 leads to build, as JSON, each with its builder
python -m hq.builds add SOURCE NAME [REF] [NOTE]   queue a lead (bark, lead_site, email, dm)
python -m hq.builds done KEY [LINK]  a builder finished (with the live link) or held it back (no link)
python -m hq.builds status           who's building what and what's waiting
python -m hq.builds host             where new mock-ups go (folder, Pages project, link) and how full that site is

Each lead from "next" also says where its page goes: site_folder (write the page at <site_folder>/m/<slug>/index.html),
link_base (its link is <link_base>/m/<slug>/) and deploy (the command that puts it online). When the site holds too
many files for Cloudflare Pages, "next" hands out nothing and says why on the error stream (owner, 9 Dec 2026).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def where(host: dict) -> dict:
    from hq import outbox
    return {"site_folder": host["folder"], "link_base": host["url"], "deploy": " ".join(outbox.deploy_command(host))}


def files_in(host: dict) -> int | None:
    from hq import agents
    folder = Path(host["folder"])
    return agents.site_files(folder) if folder.is_dir() else None


def site_full(host: dict) -> str:
    """Why no more mock-ups can go on this site, or "": near Cloudflare Pages' 20,000-file limit an upload is refused,
    so a build would only waste the night and the API credit (what stopped the builds on 16 Nov 2026)."""
    from hq import agents
    n = files_in(host)
    if n is not None and n >= agents.SITE_FILE_WARN:
        return (f"no mock-ups built: {host['folder']} holds {n:,} files and Cloudflare Pages refuses more than "
                f"{agents.SITE_FILE_LIMIT:,}. Point settings.mockup_host at the second mock-ups site (or remove old "
                "mock-ups), then the builders carry on.")
    return ""


def page_too_big(host: dict, link: str) -> str:
    """A warning when one finished page adds more files than MOCKUP_FILE_BUDGET (the site fills up too fast)."""
    from hq import outbox
    if not link or not link.startswith(host["url"] + "/m/"):
        return ""
    page = Path(host["folder"]) / "m" / link[len(host["url"]) + 3:].strip("/")
    if not page.is_dir():
        return ""
    n = sum(1 for f in page.rglob("*") if f.is_file())
    if n > outbox.MOCKUP_FILE_BUDGET:
        return (f"{link} adds {n} files (the budget is {outbox.MOCKUP_FILE_BUDGET}): put CSS and JS inside index.html, "
                "use fewer photos, and load shared libraries from a CDN, not copies in the page folder")
    return ""


def main(argv: list[str]) -> str:
    import memory
    from config import Settings
    from hq import agents
    from hq import outbox
    from hq.brain import Brain
    b = Brain(memory.root(Settings()) / "LSX HQ" / "brain.db")
    cmd, a = (argv + [""])[0], argv[1:] + ["", "", ""]
    if cmd == "next":
        host = outbox.mockup_host(b)
        full = site_full(host)
        if full:
            b.log("designer", full, "warn")
            print(full, file=sys.stderr)
            return "[]"
        return json.dumps([{**i, **where(host)} for i in agents.next_builds(b)], indent=1)
    if cmd == "host":
        host = outbox.mockup_host(b)
        return json.dumps({**where(host), "files": files_in(host), "limit": agents.SITE_FILE_LIMIT,
                           "stop_at": agents.SITE_FILE_WARN, "full": site_full(host) or ""}, indent=1)
    if cmd == "add":
        return "queued" if agents.queue_build(b, a[0], a[1], a[2], a[3]) else "already queued or built"
    if cmd == "done":
        agents.build_done(b, a[0], a[1])
        heavy = page_too_big(outbox.mockup_host(b), a[1])
        if heavy:
            b.log("designer", heavy, "warn")
        if b.get("drafts.alert"):  # a yes's first draft is ready: the owner's phone gets the link to approve
            import asyncio
            import alerts
            try:
                asyncio.run(alerts.push(Settings(), b.get("drafts.alert"), "lead"))
                b.set("drafts.alert", "")
            except Exception:
                pass  # Iris's next run sends it instead
        return f"ok. {heavy}" if heavy else "ok"
    if cmd == "status":
        return agents.build_line(b)
    return __doc__


if __name__ == "__main__":
    print(main(sys.argv[1:]))
