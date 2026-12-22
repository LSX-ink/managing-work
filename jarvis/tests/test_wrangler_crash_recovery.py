"""20 Dec 2026: after the PC restarted, Node crashed (Windows 0xC0000409) on every wrangler call inside HQ, so Penny
failed each run until a person restarted HQ (10 and 20 Dec). Now the retry runs fresh, and the watchdog restarts HQ."""
import subprocess
import time

import kinetic_site as ksite
from hq import watchdog
from hq.brain import Brain

CRASH = 3221226505


def test_crash_is_retried_in_a_fresh_console(monkeypatch):
    seen = []

    def run(cmd, **kw):
        seen.append(kw)
        if len(seen) == 1:
            return subprocess.CompletedProcess(cmd, CRASH, stdout="", stderr="")
        return subprocess.CompletedProcess(cmd, 0, stdout='[{"results": [{"one": 1}], "success": true}]', stderr="")
    monkeypatch.setattr(ksite.subprocess, "run", run)
    monkeypatch.setattr(ksite, "RETRY_WAIT", 0)
    assert ksite.wrangler("SELECT 1 AS one") == [{"one": 1}]
    assert seen[0].get("env") is None
    if ksite.sys.platform == "win32":
        assert seen[1]["env"] and seen[1]["creationflags"] == subprocess.CREATE_NEW_CONSOLE


def test_ordinary_failure_retries_the_normal_way(monkeypatch):
    seen = []

    def run(cmd, **kw):
        seen.append(kw)
        return subprocess.CompletedProcess(cmd, 1 if len(seen) == 1 else 0,
                                           stdout="" if len(seen) == 1 else '[{"results": [], "success": true}]',
                                           stderr="")
    monkeypatch.setattr(ksite.subprocess, "run", run)
    monkeypatch.setattr(ksite, "RETRY_WAIT", 0)
    ksite.wrangler("SELECT 1 AS one")
    assert seen[1].get("env") is None


def _brain(tmp_path):
    return Brain(tmp_path / "brain.db")


def test_watchdog_restarts_hq_after_two_crashes(tmp_path):
    b = _brain(tmp_path)
    msg = "Penny hit a problem: ValueError: I couldn't read ... (wrangler exit 3221226505)"
    b.log("payments", msg, "error")
    b.log("payments", msg, "error")
    assert "wrangler" in watchdog.wrangler_crashing(b)


def test_watchdog_leaves_hq_alone_once_penny_works_again(tmp_path):
    b = _brain(tmp_path)
    msg = "Penny hit a problem: ValueError: I couldn't read ... (wrangler exit 3221226505)"
    b.log("payments", msg, "error")
    b.log("payments", msg, "error")
    time.sleep(0.01)
    b.log("payments", "Penny: no new card payments", "done")
    assert watchdog.wrangler_crashing(b) == ""


def test_one_crash_is_not_enough(tmp_path):
    b = _brain(tmp_path)
    b.log("payments", "Penny hit a problem: (wrangler exit 3221226505)", "error")
    assert watchdog.wrangler_crashing(b) == ""
