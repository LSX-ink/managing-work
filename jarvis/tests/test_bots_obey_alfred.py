"""Owner, 22 Dec 2026: "make sure every bot listens to alfred's commands"."""
import asyncio

import httpx
import pytest

import bots
import hq_control
from hq import wren
from hq.brain import Brain

ALL = [b["key"] for b in bots.hq_bots()]


def _client(calls):
    def handle(req):
        calls.append((req.method, req.url.path, dict(req.url.params)))
        if req.url.path == "/api/state":
            return httpx.Response(200, json={"agents": [{"key": k, "name": k, "title": k, "status": "idle"} for k in ALL],
                                             "brain": {"settings": {}}})
        return httpx.Response(200, json={"ok": True, "paused": req.url.params.get("paused") == "true"})
    return httpx.AsyncClient(transport=httpx.MockTransport(handle))


def test_all_fifteen_bots_are_reachable_by_name():
    assert {"ceo", "scout", "closer", "concierge", "analyst", "studio", "guardian", "warden", "designer", "payments",
            "client_care", "reviews", "wren", "medic", "tidy"} <= set(ALL)
    for b in bots.hq_bots():
        assert [x["key"] for x in bots.hq_named(b["name"].split(" (")[0])] == [b["key"]]


@pytest.mark.parametrize("key", ALL)
def test_each_bot_takes_pause_resume_run_and_status(key):
    name = next(b["name"].split(" (")[0] for b in bots.hq_bots() if b["key"] == key)
    calls = []

    async def go():
        async with _client(calls) as http:
            await bots.run_tool("alfred_bots", {"action": "pause", "bot": name}, None, http)
            await bots.run_tool("alfred_bots", {"action": "resume", "bot": name}, None, http)
            await bots.run_tool("alfred_bots", {"action": "status", "bot": name}, None, http)
            await bots.run_hq(key, http)
    asyncio.run(go())
    assert ("POST", f"/api/pause/{key}", {"paused": "true"}) in calls
    assert ("POST", f"/api/pause/{key}", {"paused": "false"}) in calls
    assert ("GET", "/api/state", {}) in calls
    assert ("POST", f"/api/run/{key}", {}) in calls


def test_hq_pause_endpoint_obeys_and_logs(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from hq import app as hq_app
    b = Brain(tmp_path / "brain.db")
    monkeypatch.setattr(hq_app, "BRAIN", b)
    c = TestClient(hq_app.app)
    for key in hq_app.AGENTS:
        assert c.post(f"/api/pause/{key}", params={"paused": "true"}).json() == {"paused": True}
        assert b.get(f"paused.{key}") is True
        assert c.post(f"/api/pause/{key}", params={"paused": "false"}).json() == {"paused": False}
        assert b.get(f"paused.{key}") is False
    assert len(b.events(limit=300)) >= 2 * len(hq_app.AGENTS)


def test_wren_helpers_switch_on_and_off(tmp_path, monkeypatch):
    import memory
    monkeypatch.setattr(memory, "root", lambda s: tmp_path)
    (tmp_path / "LSX HQ").mkdir()
    b = Brain(tmp_path / "LSX HQ" / "brain.db")
    run = lambda a: asyncio.run(hq_control.run_tool("hq_control", a, None))
    for n in wren.ASSISTANTS:
        assert "off" in run({"action": "helper", "name": n, "value": "off"})
        assert b.get(f"settings.wren.{n}.off") is True
        assert wren.gate({"accounts": [], "log": []}, b)["assistants_off"][n] is True
        assert "on" in run({"action": "helper", "name": n, "value": "on"})
        assert b.get(f"settings.wren.{n}.off") is False
    assert "Robin on" in run({"action": "helper"})
