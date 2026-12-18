import asyncio
import datetime as dt
from types import SimpleNamespace

import pytest

import thinking
import todo
from config import Settings

NOON = dt.datetime(2026, 12, 18, 12, 0)


class Model:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.asked = []
        self.messages = self

    async def create(self, **opts):
        self.asked.append(opts)
        return SimpleNamespace(content=[SimpleNamespace(text=self.replies.pop(0))])


def run(coro):
    return asyncio.run(coro)


def test_a_useful_thought_is_said_once_as_a_suggestion():
    s = Settings()
    todo.add(s, ["ring the bank"])
    model = Model("You've still got 'ring the bank' open and it's lunchtime. Shall I remind you at 2?",
                  "You've still got 'ring the bank' open, it's lunchtime. Shall I remind you at 2 then?")
    first = run(thinking.think_once(s, model, ["Sir, new email from Jo."], NOON))
    assert first.startswith("You've still got") and first.endswith("?")
    sent = model.asked[0]["messages"][0]["content"]
    assert "ring the bank" in sent and "new email from Jo" in sent and "leader" in model.asked[0]["system"]
    assert run(thinking.think_once(s, model, [], NOON + dt.timedelta(minutes=45))) == ""  # same idea: not again


def test_nothing_worth_saying_stays_quiet():
    s = Settings()
    assert run(thinking.think_once(s, Model("NOTHING"), [], NOON)) == ""
    assert "No thoughts" in thinking.run_tool("alfred_thinking", {"action": "recent"}, s)


def test_quiet_hours_off_switch_and_daily_limit():
    s = Settings()
    model = Model("Shall I book the alpha garage visit?", "Want me to draft notes for tomorrow's meeting?",
                  "Should the bins reminder move later tonight?")
    assert run(thinking.think_once(s, model, [], NOON.replace(hour=23))) == ""  # asleep: no model call
    assert model.asked == []
    thinking.run_tool("alfred_thinking", {"action": "off"}, s)
    assert run(thinking.think_once(s, model, [], NOON)) == ""
    thinking.run_tool("alfred_thinking", {"action": "on"}, s)
    assert "at most 2" in thinking.run_tool("alfred_thinking", {"action": "per_day", "per_day": 2}, s)
    said = [run(thinking.think_once(s, model, [], NOON + dt.timedelta(hours=i))) for i in range(3)]
    assert said[0] and said[1] and said[2] == ""
    assert len(model.asked) == 2  # the day's limit is checked before asking the model
    assert "alpha" in thinking.run_tool("alfred_thinking", {"action": "recent"}, s)


def test_a_failed_model_call_never_breaks_anything():
    class Broken:
        messages = None

        def __init__(self):
            self.messages = self

        async def create(self, **opts):
            raise RuntimeError("down")

    assert run(thinking.think_once(Settings(), Broken(), [], NOON)) == ""


def test_recent_thoughts_and_leadership_go_into_his_instructions():
    s = Settings()
    assert "leader" in thinking.prompt_section(s, NOON)
    run(thinking.think_once(s, Model("The bins go out tonight. Want a reminder at 8?"), [], NOON))
    section = thinking.prompt_section(s, NOON + dt.timedelta(hours=1))
    assert "bins go out tonight" in section
    assert "bins" not in thinking.prompt_section(s, NOON + dt.timedelta(hours=thinking.IN_PROMPT_HOURS + 1))


def test_clean_thought():
    assert thinking.clean_thought("  NOTHING.") == ""
    assert thinking.clean_thought('"Shall I?"') == "Shall I?"
    assert len(thinking.clean_thought("x" * 999)) == thinking.MAX_CHARS
