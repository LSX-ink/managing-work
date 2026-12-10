"""Medic and the keeper: HQ finds and fixes its own problems (owner, 10 Dec 2026)."""

import asyncio
from datetime import datetime
from types import SimpleNamespace

from hq import doctor
from hq.agents import Agent, roster
from hq.brain import Brain


def _agent(key="warden", every=15, hours=(0, 24)):
    return Agent(key, key.title(), "Tester", "x", "#000", "job", every=every, hours=hours, run=lambda ctx: None)


def _fail(b, key, result):
    b.run_finished(b.run_started(key), False, result)


def _ctx(b, agents):
    kicked = []
    ctx = SimpleNamespace(brain=b, settings=SimpleNamespace(phone_push=False), http=None, agents=agents,
                          kick=lambda key, reason="": kicked.append((key, reason)))
    return ctx, kicked


def test_medic_is_on_the_roster():
    medic = [a for a in roster() if a.key == "medic"]
    assert medic and medic[0].every == 5 and medic[0].run


def test_diagnose_names_the_cause_and_fix():
    assert doctor.diagnose("RuntimeError: Cannot send a request, as the client has been closed.")["fix"] == "fresh_http"
    assert doctor.diagnose("OperationalError: database is locked")["fix"] == "retry"
    assert doctor.diagnose("took longer than 40 minutes, so it was stopped (timed out)")["fix"] == "retry"
    assert doctor.diagnose("SMTPAuthenticationError: 535 login failed")["fix"] == "report"
    assert doctor.diagnose("ModuleNotFoundError: No module named 'x'")["fix"] == "report"
    assert doctor.diagnose("ZeroDivisionError: division by zero")["fix"] == "retry"


def test_a_failing_agent_is_fixed_and_run_again(tmp_path):
    b = Brain(tmp_path / "b.db")
    _fail(b, "warden", "OperationalError: database is locked")
    _fail(b, "warden", "OperationalError: database is locked")
    ctx, kicked = _ctx(b, {"warden": _agent()})
    said = asyncio.run(doctor.medic(ctx))
    assert kicked and kicked[0][0] == "warden" and "busy" in said
    kicked.clear()
    asyncio.run(doctor.medic(ctx))  # waits RETRY_GAP before trying the same agent again
    assert not kicked


def test_run_limit_follows_the_agents_own_limit():
    assert doctor.run_limit(_agent()) == 30 * 60
    scout = next(a for a in roster() if a.key == "scout")
    assert doctor.run_limit(scout) == 45 * 60


def test_the_third_failure_alert_says_what_fixes_it(tmp_path):
    from hq import watchdog
    b = Brain(tmp_path / "b.db")
    for _ in range(3):
        _fail(b, "warden", "SMTPAuthenticationError: (535, b'Username and Password not accepted')")
    note = watchdog.after_failure(b, "warden", "Vera", "SMTPAuthenticationError: 535")
    assert "log-in was refused" in note and "renew" in note


def test_a_closed_connection_gets_a_fresh_one(tmp_path):
    import httpx

    async def go():
        b = Brain(tmp_path / "b.db")
        for _ in range(2):
            _fail(b, "scout", "RuntimeError: Cannot send a request, as the client has been closed.")
        old = httpx.AsyncClient()
        ctx, kicked = _ctx(b, {"scout": _agent("scout")})
        ctx.http = old
        await doctor.medic(ctx)
        assert ctx.http is not old and kicked
        await ctx.http.aclose()
    asyncio.run(go())


def test_what_medic_cannot_fix_is_written_up_once_a_day(tmp_path):
    b = Brain(tmp_path / "b.db")
    for _ in range(2):
        _fail(b, "warden", "SMTPAuthenticationError: (535, b'Username and Password not accepted')")
    ctx, kicked = _ctx(b, {"warden": _agent()})
    said = asyncio.run(doctor.medic(ctx))
    assert "needs you" in said and not kicked  # a refused log-in won't fix itself by running again
    assert len(b.events(agent="medic")) == 1 and "log-in" in b.events(agent="medic")[0]["text"]
    b.set("medic.tried.warden", 0)
    asyncio.run(doctor.medic(ctx))
    assert len([e for e in b.events(agent="medic") if e["kind"] == "error"]) == 1


def test_one_good_run_ends_the_streak_and_restarts_dont_count(tmp_path):
    b = Brain(tmp_path / "b.db")
    _fail(b, "warden", "boom")
    b.run_finished(b.run_started("warden"), True, "sent 1")
    _fail(b, "warden", "boom")
    _fail(b, "warden", doctor.INTERRUPTED)
    assert len(doctor.failing_streak(b, "warden")) == 1


def test_an_overdue_agent_is_started(tmp_path):
    b = Brain(tmp_path / "b.db")
    rid = b.run_started("concierge")
    b.run_finished(rid, True, "ok")
    with b._db() as db:
        db.execute("UPDATE runs SET started = started - 3600")
    ctx, kicked = _ctx(b, {"concierge": _agent("concierge", every=2)})
    asyncio.run(doctor.medic(ctx))
    assert kicked == [("concierge", "Medic: overdue")]
    b.set("paused.concierge", True)
    kicked.clear()
    asyncio.run(doctor.medic(ctx))
    assert not kicked


def test_a_stuck_agent_is_freed(tmp_path):
    b = Brain(tmp_path / "b.db")
    b.run_started("designer")
    with b._db() as db:
        db.execute("UPDATE runs SET started = started - 7200")
    a = _agent("designer", every=60)
    a.running = True
    ctx, _ = _ctx(b, {"designer": a})
    said = asyncio.run(doctor.medic(ctx))
    assert not a.running and "stuck" in said and b.last_run("designer")["finished"]
