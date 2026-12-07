"""Wren, Instagram outreach (hq/wren): hours, caps, the warm-up then DM order, replies and stops."""
from datetime import datetime

from hq import wren

UK = wren.UK


def mk(n=3):
    return {"rules": {}, "counts": {}, "log": [], "accounts": [
        {"ig": f"acc{i}", "name": f"Biz {i}", "stage": "warmup_due", "short": "s", "story": "st", "full": "f"}
        for i in range(n)]}


class FakeBrain(dict):
    def get(self, k, d=None):
        return super().get(k, d)

    def set(self, k, v):
        self[k] = v


def at(h, m=0, day=7):
    return datetime(2026, 12, day, h, m, tzinfo=UK)


def test_gate_hours_pause_stop():
    d = mk()
    assert not wren.gate(d, None, at(8, 59))["ok"] and wren.gate(d, None, at(9))["ok"]
    assert not wren.gate(d, None, at(19))["ok"]
    assert wren.gate(d, FakeBrain({"paused.wren": True}), at(10))["reason"] == "paused in HQ"
    assert wren.gate(d, FakeBrain({"wren.stopped": "action blocked"}), at(10))["reason"].startswith("stopped")
    assert wren.next_actions(d, None, at(7)) == []


def test_warmup_then_dm_next_day_and_caps():
    d = mk(2)
    acts = wren.next_actions(d, None, at(10))
    assert [a["do"] for a in acts] == ["warmup", "warmup"]
    for a in ("follow", "like", "like", "comment"):
        wren.record(d, "robin", a, "acc0", "Lovely finish on that bathroom" if a == "comment" else "", at(10))
    assert d["accounts"][0]["stage"] == "dm_due" and wren.counts_today(d, at(10)) == {
        "follow": 1, "like": 2, "comment": 1, "dm": 0}
    assert all(a["do"] != "dm" for a in wren.next_actions(d, None, at(11)))  # not the same day
    nxt = wren.next_actions(d, None, at(10, day=8))
    assert nxt[0]["do"] == "dm" and nxt[0]["ig"] == "acc0"
    wren.record(d, "finch", "dm", "acc0", "s", at(10, day=8))
    assert d["accounts"][0]["stage"] == "dm_sent"
    d["counts"]["2026-12-08"] = {"follow": 20, "like": 40, "comment": 15, "dm": 20}
    assert wren.next_actions(d, None, at(12, day=8)) == []


def test_gap_wait():
    d = mk()
    wren.record(d, "robin", "follow", "acc0", "", at(10))
    assert wren.gate(d, None, at(10, 1))["wait_minutes"] == 2.0
    assert wren.gate(d, None, at(10, 5))["wait_minutes"] == 0


def test_replies_auto_no_yes():
    d, b = mk(), FakeBrain()
    wren.record_reply(d, "acc0", "auto", "Thanks for your message!", b, at(10))
    assert not d["accounts"][0].get("reply_at")
    wren.record_reply(d, "acc1", "no", "not interested", b, at(10))
    assert d["accounts"][1]["outcome"] == "declined" and b["ig.declined.acc1"]
    assert all(a["ig"] != "acc1" for a in wren.next_actions(d, b, at(10)))
    a = wren.record_reply(d, "acc2", "yes", "yes please", b, at(10))
    assert wren.ready_answer(a, "yes", True) == "f"


def test_weekend_follow_up_only():
    d = mk(1)
    d["accounts"][0].update(stage="dm_sent", dm_at="2026-12-07T10:00:00+00:00")
    assert wren.next_actions(d, None, at(10, day=10)) == []          # Thursday: none
    assert wren.next_actions(d, None, at(10, day=12))[0]["do"] == "follow_up"  # Saturday


def test_status_line():
    assert "Warm-ups waiting 3" in wren.status_line(mk(), None, at(10))


def test_start_now_is_today_only():
    d = mk()
    b = FakeBrain({"wren.start_now.2026-12-07": True})
    assert wren.gate(d, b, at(2))["ok"] and not wren.gate(d, b, at(2, day=8))["ok"]
    assert not wren.gate(d, b, at(19))["ok"]
