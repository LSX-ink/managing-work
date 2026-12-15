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


def test_page_checks_stay_fast_on_long_runs():
    """15 Dec 2026: HQ froze during Hawk's run on pages with long runs of digits or spaces."""
    from hq import hawk_assistants as h
    from hq import outbox
    for junk in (" " * 200_000, "1," * 100_000, "1" * 200_000, "\n\t " * 60_000):
        start = time.monotonic()
        h.POSTS.search(junk)
        h.page_emails(junk + " hello [at] cafe [dot] co.uk ")
        outbox.emails_in(junk)
        assert time.monotonic() - start < 5, repr(junk[:5])


def test_worded_addresses_still_found():
    from hq import hawk_assistants as h
    assert "hello@cafe.co.uk" in h.page_emails("<p>hello [at] cafe [dot] co [dot] uk</p>")
    assert "jo@shop.com" in h.page_emails("<p>Email jo at shop dot com</p>")
    assert h.POSTS.search("1,234 Posts").groups() == ("1,234", "")
    assert h.POSTS.search("12.5K Posts").groups() == ("12.5", "K")


def test_long_freeze_gets_more_entries_up_to_a_cap(tmp_path):
    loop = asyncio.new_event_loop()
    try:
        rec = freeze.FreezeRecorder(loop, tmp_path, frozen_after=0)
        rec.last_answer -= 5
        assert rec.check() is not None
        assert rec.check() is None  # too soon for another
        for _ in range(10):
            rec.next_at = 0  # as if AGAIN_EVERY had passed
            rec.check()
        assert rec.entries == freeze.MAX_ENTRIES
        log = (tmp_path / freeze.LOG_NAME).read_text(encoding="utf-8")
        assert log.count("HQ frozen") == freeze.MAX_ENTRIES
    finally:
        loop.close()


def test_report_shows_busy_worker_threads(tmp_path):
    stop = threading.Event()

    def busy_worker():
        while not stop.is_set():
            sum(range(1000))

    t = threading.Thread(target=busy_worker, name="page-check")
    t.start()
    try:
        time.sleep(0.05)
        others = freeze.other_stacks(threading.get_ident())
    finally:
        stop.set()
        t.join()
    assert "Thread page-check" in others and "busy_worker" in others
    assert "Other busy threads" in freeze.report("s\n", 61, [], others=others)


def test_brain_uses_wal_so_other_processes_dont_block_reads(tmp_path):
    import sqlite3
    from hq.brain import Brain
    b = Brain(tmp_path / "brain.db")
    b.set("ch.12", True)
    b.set("other", 1)
    db = sqlite3.connect(tmp_path / "brain.db")
    assert db.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
    db.execute("BEGIN EXCLUSIVE")  # another process mid-write: in the old mode this locked readers out
    db.execute("INSERT INTO facts (key, value, ts) VALUES ('x', '1', 0)")
    start = time.monotonic()
    assert b.get("other") == 1  # read straight away, not after the writer's 10 s
    assert time.monotonic() - start < 1
    db.rollback()
    db.close()
    from hq import outbox
    assert outbox.limited_companies(b) == {12}
