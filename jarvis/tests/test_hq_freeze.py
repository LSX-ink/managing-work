import asyncio
import threading
import time

from hq import freeze


def test_report_names_agents_and_stack():
    text = freeze.report("  File x.py, line 1\n", 75, ["Hawk"])
    assert "frozen for 75s" in text and "Agents mid-run: Hawk" in text and "x.py" in text


def test_report_with_nobody_running():
    assert "Agents mid-run: none" in freeze.report("s\n", 61, [])


def test_records_a_blocked_loop_once(tmp_path):
    async def main():
        loop = asyncio.get_running_loop()
        rec = freeze.FreezeRecorder(loop, tmp_path, lambda: ["Hawk"], check_every=0.05, frozen_after=0.3).start()
        await asyncio.sleep(0.2)  # answering: nothing written
        assert not (tmp_path / freeze.LOG_NAME).exists()
        time.sleep(0.8)  # blocks the loop, like a long piece of code that never gives it a turn
        await asyncio.sleep(0.2)
        rec.stop()
    asyncio.run(main())
    log = (tmp_path / freeze.LOG_NAME).read_text(encoding="utf-8")
    assert log.count("HQ frozen") == 1
    assert "Agents mid-run: Hawk" in log and "time.sleep(0.8)" in log


def test_answering_loop_resets_after_a_freeze(tmp_path):
    loop = asyncio.new_event_loop()
    try:
        rec = freeze.FreezeRecorder(loop, tmp_path, frozen_after=0)
        rec.last_answer -= 5
        assert rec.check() is not None
        assert rec.check() is None  # same freeze, written once
        rec._answer()
        rec.last_answer -= 5
        assert rec.check() is not None  # a new freeze gets its own entry
    finally:
        loop.close()


def test_recorder_thread_is_a_daemon(tmp_path):
    loop = asyncio.new_event_loop()
    try:
        rec = freeze.FreezeRecorder(loop, tmp_path)
        assert rec._thread.daemon and rec.loop_thread == threading.get_ident()
    finally:
        loop.close()


def test_email_search_stays_fast_on_embedded_pictures():
    from hq import outbox
    page = '<img src="data:image/png;base64,' + "A" * 2_000_000 + '"><p>Email us: hello@cafe.co.uk</p>'
    start = time.monotonic()
    assert outbox.emails_in(page) == ["hello@cafe.co.uk"]
    assert time.monotonic() - start < 5  # it took minutes before 11 Dec 2026


def test_email_search_finds_the_same_addresses():
    from hq import outbox
    text = "info@cafe.co.uk or sales@my-shop.com; jo.b+1@x.ie (a@b.c) Bob@X.com"
    assert outbox.TEXT_EMAIL.findall(text) == ["info@cafe.co.uk", "sales@my-shop.com", "jo.b+1@x.ie", "Bob@X.com"]
