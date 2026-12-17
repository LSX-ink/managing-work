import asyncio
import os
import sys

import selfupdate


def test_changed_code_restarts_only_once_settled_and_idle(tmp_path):
    (tmp_path / "brain.py").write_text("a")
    busy = {"now": True}
    restarted = []

    async def scenario():
        task = asyncio.create_task(selfupdate.watch(tmp_path, lambda: busy["now"], lambda: restarted.append(1),
                                                    every=0.05, settle=0.05, idle_for=0.05))
        await asyncio.sleep(0.2)
        assert not restarted  # nothing changed yet
        (tmp_path / "brain.py").write_text("b")
        os.utime(tmp_path / "brain.py", ns=(1, 10 ** 18))
        await asyncio.sleep(0.4)
        assert not restarted  # still answering: it waits
        busy["now"] = False
        await asyncio.wait_for(task, 5)

    asyncio.run(scenario())
    assert restarted == [1]


def test_memory_and_data_files_do_not_count(tmp_path):
    (tmp_path / "brain.py").write_text("a")
    before = selfupdate.fingerprint(tmp_path)
    (tmp_path / "notes.json").write_text("{}")
    (tmp_path / "memory").mkdir()
    (tmp_path / "memory" / "x.py").write_text("")
    assert selfupdate.fingerprint(tmp_path) == before
    (tmp_path / ".env").write_text("JARVIS_X=1")
    assert selfupdate.fingerprint(tmp_path) != before


def test_supervise_starts_the_server_again_after_an_update(tmp_path, monkeypatch):
    runs = tmp_path / "runs.txt"
    script = tmp_path / "fake_server.py"
    script.write_text(
        "import sys, pathlib\n"
        f"p = pathlib.Path({str(runs)!r})\n"
        "n = len(p.read_text().splitlines()) if p.exists() else 0\n"
        "p.write_text(p.read_text() + ' '.join(sys.argv[1:]) + '\\n' if p.exists() else ' '.join(sys.argv[1:]) + '\\n')\n"
        f"sys.exit({selfupdate.RESTART_CODE} if n < 2 else 0)\n")
    monkeypatch.setattr(sys, "argv", ["server.py"])
    monkeypatch.setattr(selfupdate.time, "sleep", lambda s: None)
    monkeypatch.setattr(selfupdate, "port_taken", lambda h, p: False)
    assert selfupdate.supervise(str(script)) == 0
    assert runs.read_text().splitlines() == [selfupdate.CHILD_FLAG] * 3


def test_a_taken_port_or_a_failed_start_never_loops(tmp_path, monkeypatch, capsys):
    import socket
    with socket.socket() as busy:
        busy.bind(("127.0.0.1", 0))
        busy.listen()
        port = busy.getsockname()[1]
        assert selfupdate.supervise(str(tmp_path / "never_run.py"), "127.0.0.1", port) == 1
        assert "already running" in capsys.readouterr().out
    script = tmp_path / "fails.py"
    runs = tmp_path / "runs.txt"
    script.write_text(f"import pathlib, sys\np = pathlib.Path({str(runs)!r})\np.write_text((p.read_text() if p.exists() else '') + 'x')\nsys.exit(3)\n")
    monkeypatch.setattr(sys, "argv", ["server.py"])
    assert selfupdate.supervise(str(script), "127.0.0.1", port) == 3  # uvicorn's "couldn't start": no restart
    assert runs.read_text() == "x"


def _fake(tmp_path, codes):
    """A fake server that exits with each code in turn, recording each run."""
    runs = tmp_path / "runs.txt"
    script = tmp_path / "fake_server.py"
    script.write_text(
        "import sys, pathlib\n"
        f"p = pathlib.Path({str(runs)!r})\n"
        "n = len(p.read_text()) if p.exists() else 0\n"
        "p.write_text((p.read_text() if p.exists() else '') + 'x')\n"
        f"sys.exit({list(codes)!r}[n])\n")
    return script, runs


def test_a_crash_starts_alfred_again_and_leaves_a_note(tmp_path, monkeypatch):
    script, runs = _fake(tmp_path, [1, 0])
    waits = []
    monkeypatch.setattr(sys, "argv", ["server.py"])
    monkeypatch.setattr(selfupdate.time, "sleep", waits.append)
    monkeypatch.setattr(selfupdate, "port_taken", lambda h, p: False)
    assert selfupdate.supervise(str(script)) == 0
    assert runs.read_text() == "xx" and waits == [selfupdate.CRASH_WAITS[0]]
    note = selfupdate.take_note(tmp_path)
    assert "crashed at" in note and "restarted myself" in note
    assert selfupdate.take_note(tmp_path) == ""  # said once only


def test_too_many_crashes_in_a_row_stop_for_good(tmp_path, monkeypatch, capsys):
    script, runs = _fake(tmp_path, [1] * 20)
    monkeypatch.setattr(sys, "argv", ["server.py"])
    monkeypatch.setattr(selfupdate.time, "sleep", lambda s: None)
    monkeypatch.setattr(selfupdate, "port_taken", lambda h, p: False)
    assert selfupdate.supervise(str(script)) == 1
    assert len(runs.read_text()) == selfupdate.MAX_CRASHES + 1
    assert "staying stopped" in capsys.readouterr().out


class _Stuck:
    """A child process that never exits by itself."""

    def __init__(self):
        self.killed = False

    def wait(self, timeout=None):
        if self.killed:
            return -9
        if timeout is None:
            raise AssertionError("would wait forever")
        raise selfupdate.subprocess.TimeoutExpired("server", timeout)

    def kill(self):
        self.killed = True


def test_a_frozen_server_is_stopped_so_it_can_start_again(monkeypatch):
    clock = {"now": 0.0}
    monkeypatch.setattr(selfupdate.time, "monotonic", lambda: clock["now"])
    child = _Stuck()
    answers = iter([True, True, False, False, False, False, False])

    def alive(host, port):
        clock["now"] += 30
        return next(answers)

    def wait(timeout=None):
        clock["now"] += 0
        return _Stuck.wait(child, timeout)

    child.wait = wait
    code = selfupdate.wait_or_unfreeze(child, "127.0.0.1", 8340, freeze_after=60, every=0, grace=0, alive=alive)
    assert code == selfupdate.FROZEN and child.killed


def test_answers_counts_any_reply_as_alive():
    import socket
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    assert selfupdate.answers("127.0.0.1", port, timeout=1) is False  # nothing listening
    assert selfupdate.wait_or_unfreeze(type("C", (), {"wait": lambda self, timeout=None: 0})(), "h", 1, 0) == 0


def test_freeze_note_says_he_stopped_answering(tmp_path):
    selfupdate.leave_note(tmp_path, frozen=True)
    assert selfupdate.take_note(tmp_path).startswith("Heads-up: I stopped answering at ")
