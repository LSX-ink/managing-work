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
        "follow": 1, "like": 2, "comment": 1, "dm": 0, "nudge": 0}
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


def test_after_hours_only_when_told_and_today_only():
    d = mk()
    assert not wren.gate(d, FakeBrain(), at(22))["ok"]
    b = FakeBrain({"wren.after_hours.2026-12-07": True})
    assert wren.gate(d, b, at(22))["ok"] and wren.gate(d, b, at(6))["ok"]
    assert not wren.gate(d, b, at(22, day=8))["ok"]
    assert not wren.gate(d, FakeBrain({"wren.after_hours.2026-12-07": True, "wren.stopped": "x"}), at(22))["ok"]


def test_outbound_checks():
    a = {"name": "Acme Plumbing"}
    short, story, full = wren.finch_texts("Acme Plumbing", "your website takes a while to load on a phone")
    assert wren.problems("dm", short, a=a) == [] and wren.problems("story_reply", story) == []
    assert wren.problems("full_offer", full) == []
    assert "has a link" in wren.problems("dm", short.replace("Quick one", "See www.x.com"), a=a)
    assert "mentions a price" in wren.problems("dm", short.replace("Quick one", "From £20"), a=a)
    assert "comment is a pitch" in wren.problems("comment", "Great job, we could build you a website")
    assert wren.problems("comment", "That copper pipework is beautifully neat") == []
    assert any("words" in p for p in wren.problems("comment", " ".join(["word"] * 16)))
    assert "banned phrase: just checking in" in wren.problems("dm", "Hi Acme Plumbing, just checking in? Kinetic Web Designs")


def test_comment_never_reused():
    d = mk()
    wren.record(d, "robin", "comment", "acc0", "Lovely clean finish on that bathroom", at(10))
    assert "near-duplicate of one already sent" in wren.problems("comment", "Lovely clean finish on this bathroom!", d)


def test_half_caps_kill_and_failed_action():
    d = mk()
    b = FakeBrain({"wren.half_until": "2026-12-09"})
    assert wren.gate(d, b, at(10))["left"] == {"follow": 10, "like": 20, "comment": 7, "dm": 10, "nudge": 4}
    assert wren.gate(d, b, at(10, day=10))["left"]["follow"] == 20
    assert not wren.gate(d, FakeBrain({"wren.kill": True}), at(10))["ok"]
    g = wren.gate(d, FakeBrain({"wren.off.comment.2026-12-07": "no tick"}), at(10))
    assert g["left"]["comment"] == 0 and wren.next_actions(d, FakeBrain({"wren.off.comment.2026-12-07": 1}), at(10)) == []


def test_two_follow_ups_then_closed():
    d = mk(1)
    d["accounts"][0].update(stage="dm_sent", dm_at="2026-12-01T10:00:00+00:00")
    assert wren.next_actions(d, None, at(10, day=5))[0]["number"] == 1
    wren.record(d, "finch", "dm", "acc0", "x", at(10, day=5))
    assert wren.next_actions(d, None, at(10, day=6)) == []          # 3 days apart
    wren.record(d, "finch", "dm", "acc0", "y", at(10, day=12))
    assert wren.next_actions(d, None, at(10, day=19)) == []          # two is the most
    assert wren.close_stale(d, at(10, day=19)) == 1 and d["accounts"][0]["stage"] == "closed_no_reply"


def test_any_reply_stops_and_no_goes_on_shared_list():
    d, b = mk(1), FakeBrain()
    wren.record_reply(d, "acc0", "no", "no thanks", b, at(10))
    assert d["accounts"][0]["stage"] == "replied" and b["dnc.biz 0"]
    d2, b2 = mk(1), FakeBrain()
    wren.record_reply(d2, "acc0", "yes", "yes please", b2, at(10))
    assert b2["preview.request.acc0"]["name"] == "Biz 0"


def test_check_your_dm_comments():
    d, b = mk(0), FakeBrain()
    assert wren.nudges_add(d, ["281 Hair|sent", "Gym|auto", "Akkad|replied", "Roof|cant_receive", "281 Hair|sent"]) == 4
    b["wren.nudge_clean_from"] = "2026-12-09"
    acts = wren.next_actions(d, b, at(10, day=9))
    assert [a["id"] for a in acts] == ["281-hair", "gym"] and [a["style"] for a in acts] == ["A", "B"]
    good = "That caramel balayage is gorgeous, the blend through the waves is so seamless 🤎 Sent you a quick DM"
    assert wren.problems("nudge", good, d) == []
    assert "has a link" in wren.problems("nudge", good + " www.x.com", d)
    assert "more than 1 emoji" in wren.problems("nudge", good + " ✨", d)
    assert "comment is a pitch" in wren.problems("nudge", "Lovely work, your website could be better, sent a DM", d)
    wren.nudge_done(d, "281-hair", "281hair", good, at(10, day=9))
    assert "near-duplicate of one already sent" in wren.problems("nudge", good.replace("gorgeous", "stunning"), d)
    assert wren.counts_today(d, at(11, day=9))["nudge"] == 1
    try:
        wren.nudge_done(d, "281-hair", "281hair", "Another lovely one, dropped you a DM", at(11, day=9))
        assert False
    except ValueError:
        pass
    assert wren.caps(b, at(10, day=9))["nudge"] == 8 and wren.caps(b, at(10, day=16))["nudge"] == 20
    b["wren.half_until"] = "2026-12-16"
    assert wren.caps(b, at(10, day=16))["nudge"] == 10
    b["dnc.gym"] = "said no"
    assert wren.nudge_blocked(d["nudges"][1], d, b)


def test_owner_dms_join_weekend_follow_ups():
    d, b = mk(0), FakeBrain({"ig.declined.nope": True})
    added, skipped = wren.followups_add(d, ["@first|First Co|1|2026-12-01|GB", "second|Second Co|2|2026-12-02|GH",
                                            "done|Done Co|3|2026-12-01|GB", "nope|Nope Co|1|2026-12-01|GB",
                                            "first|First Co|1|2026-12-01|GB", "(not saved)|", "bad line"], b)
    assert added == 2 and len(skipped) == 3
    assert [a["ig"] for a in d["accounts"]] == ["first", "second"] and len(d["accounts"][1]["follow_ups"]) == 1
    assert wren.next_actions(d, b, at(10, day=8)) == []  # weekdays: no follow-ups
    acts = wren.next_actions(d, b, at(10, day=12))
    assert [(a["do"], a["ig"], a["number"]) for a in acts] == [("follow_up", "first", 1), ("follow_up", "second", 2)]
    wren.record(d, "finch", "dm", "second", "x", at(11, day=12))
    assert [a["ig"] for a in wren.next_actions(d, b, at(10, day=19))] == ["first"]  # second has had its 2


def test_one_barber_per_batch():
    assert wren.BARBER_MAX == 1
    assert wren.is_barber({"kind": "Barber shop", "name": "X"}) and wren.is_barber({"kind": "", "name": "Ras Barbers"})
    assert not wren.is_barber({"kind": "plumber", "name": "Flow"})


def test_plan_takes_one_barber_and_keeps_trades(monkeypatch):
    from hq import outbox
    leads = [{"id": i, "name": f"Barber {i}", "kind": "barber", "country": "GB", "rating": 5, "reviews": 200}
             for i in range(5)] + [{"id": 10 + i, "name": f"Plumb {i}", "kind": "plumber", "country": "GB"}
                                   for i in range(3)]
    monkeypatch.setattr(outbox, "limited_companies", lambda b: set(), raising=False)
    monkeypatch.setattr(outbox, "sole_traders", lambda s, ltd: leads, raising=False)
    monkeypatch.setattr(outbox, "_base_name", lambda p: p["name"], raising=False)
    b = FakeBrain({f"ig.handle.{p['id']}": f"h{p['id']}" for p in leads})
    d = mk(0)
    added = wren.plan(None, b, d, 6, 0)
    kinds = [a["kind"] for a in added]
    assert kinds.count("barber") == 1 and kinds.count("plumber") == 3
