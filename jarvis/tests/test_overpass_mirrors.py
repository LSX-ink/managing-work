import asyncio

import httpx
import pytest

import kinetic_find as kf


def run(handler):
    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            return await kf.nearby(http, 1.0, 2.0, 500, "trades", "Town", "GB")
    return asyncio.run(go())


def test_main_server_refusing_falls_back_to_a_mirror():
    seen = []

    def handler(request):
        seen.append(request.url.host)
        if request.url.host == "overpass-api.de":
            return httpx.Response(406, text="Not Acceptable")
        return httpx.Response(200, json={"elements": [
            {"type": "node", "id": 1, "tags": {"name": "Joe's Plumbing", "craft": "plumber"}}]})
    out = run(handler)
    assert seen[:2] == ["overpass-api.de", "overpass.kumi.systems"]
    assert [b["name"] for b in out] == ["Joe's Plumbing"]


def test_all_servers_down_says_busy():
    with pytest.raises(ValueError, match="busy"):
        run(lambda request: httpx.Response(503))
