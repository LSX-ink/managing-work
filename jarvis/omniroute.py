"""A second route through OmniRoute (a local AI gateway, https://github.com/diegosouzapw/OmniRoute).

Two ways round, picked by JARVIS_OMNIROUTE_FIRST:
- off (backup): Alfred talks to Claude directly. When that fails because the API key hit its limit, ran out of
  credit, was refused, or Anthropic is down or busy, the same request goes once more through OmniRoute.
- on (free first): Alfred asks OmniRoute first (point it at free AIs to save Claude tokens). When that fails for
  any reason, Claude answers directly.
After the first route fails, Alfred skips it for a few minutes rather than waiting on it each time.

When Claude's credit has run out and OmniRoute fails too, the error says so (NoThinkingCredit), so Alfred can tell
the user the fix (connect the free AI) instead of a vague error each turn.

OmniRoute's AIs don't share Claude's built-in extras (its own web search, tool search, extended thinking), so
the request is trimmed to plain text, pictures and Alfred's own loaded tools before it goes there.
"""

import asyncio
import contextlib
import re
import time

import anthropic

from config import Settings

# Alfred's own free web tools (claudetools.py): the free AI always gets them
FREE_ROUTE_TOOLS = ("free_web_search", "free_web_fetch", "deep_research")
COOLDOWN = 300  # seconds Alfred skips the first route after it failed
ROUND_LIMIT = 45.0  # seconds one free-AI reply may take in all before Claude takes over
_NOT_WORDS = {"message_start", "ping"}  # what a busy gateway sends while it is still waiting on its AI
_GATEWAY_KEEP = {"model", "max_tokens", "system", "messages", "tools", "tool_choice", "temperature",
                 "stop_sequences", "metadata"}
_BLOCKS_KEPT = {"text", "image", "tool_use", "tool_result"}
_TOOL_KEYS = ("name", "description", "input_schema")


def make_client(settings: Settings, **kwargs):
    """The Claude client the rest of Jarvis uses: plain, or with the OmniRoute backup when it is set up."""
    direct = anthropic.AsyncAnthropic(**kwargs)
    if not settings.omniroute_url:
        return direct
    # A free AI that is overloaded can sit for a minute before its first word; give it a few seconds (each wait for
    # the next bit of the answer, the first one included), then hand the turn to Claude instead of leaving you waiting.
    wait = max(2.0, float(getattr(settings, "omniroute_wait", 8) or 8))
    gateway = anthropic.AsyncAnthropic(base_url=settings.omniroute_url.rstrip("/").removesuffix("/v1"),
                                       api_key=settings.omniroute_key or "omniroute", max_retries=0,
                                       timeout=anthropic.Timeout(wait, connect=3.0))
    return BackupClient(direct, gateway, settings.omniroute_model or "auto", settings.omniroute_first, first_word=wait)


class NoThinkingCredit(Exception):
    """Claude's credit has run out and OmniRoute (the free route) failed as well."""


def out_of_credit(exc: BaseException | None) -> bool:
    """True when Claude turned the request down because the account has no credit left."""
    if exc is None:
        return False
    if isinstance(exc, anthropic.APIStatusError) and exc.status_code == 402:
        return True
    return "credit balance" in str(exc).lower()


def should_switch(exc: BaseException) -> bool:
    """True for Claude failures the backup can help with: limits, credit, a refused key, Anthropic down or busy."""
    if isinstance(exc, (anthropic.RateLimitError, anthropic.AuthenticationError, anthropic.PermissionDeniedError,
                        anthropic.APIConnectionError, anthropic.InternalServerError)):
        return True
    if isinstance(exc, anthropic.APIStatusError):
        if exc.status_code in (402, 429, 529) or exc.status_code >= 500:
            return True
        return "credit balance" in str(exc).lower() or "usage limit" in str(exc).lower()
    return False


def _plain(block):
    return block.model_dump(exclude_none=True) if hasattr(block, "model_dump") else block


def _trim_content(content):
    if isinstance(content, str):
        return content
    kept = []
    for block in map(_plain, content or []):
        kind = block.get("type") if isinstance(block, dict) else None
        if kind not in _BLOCKS_KEPT:
            continue
        block = {k: v for k, v in block.items() if k not in ("cache_control", "citations", "caller")}
        if kind == "tool_result" and isinstance(block.get("content"), list):
            block["content"] = _trim_content(block["content"]) or "(done)"
        kept.append(block)
    return kept


def _trim_messages(messages) -> list[dict]:
    """Drop what only Claude understands (thinking, its own web search results, tool references)."""
    trimmed = []
    for message in messages:
        content = _trim_content(message["content"])
        if not content:
            continue
        if isinstance(content, str):
            content = [{"type": "text", "text": content}]
        if trimmed and trimmed[-1]["role"] == message["role"]:  # a dropped message left two from one side
            trimmed[-1]["content"] += content
        else:
            trimmed.append({"role": message["role"], "content": content})
    return trimmed


# Claude's tool search runs on Anthropic's side, so the free route gets its own: find_tool loads tools by key words.
FIND_TOOL = "find_tool"
_FIND_TOOL_DEF = {"name": FIND_TOOL, "description": "Load more of your tools by a few plain key words (e.g. 'bins', "
                  "'quiz', 'brightness'). The matching tools are ready to call straight after.",
                  "input_schema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}}
_LOADED = re.compile(r"^Loaded: (.+?)\. ", re.M)


def find_tools(query: str, every: list[dict], limit: int = 5) -> str:
    """The free route's tool search: the deferred tools whose name and description share most words with the query."""
    words = {w for w in re.findall(r"[a-z0-9]+", query.lower()) if len(w) > 2}
    scored = []
    for t in every:
        if not t.get("defer_loading"):
            continue
        name = t["name"].lower()
        text = set(re.findall(r"[a-z0-9]+", f"{name.replace('_', ' ')} {t.get('description', '')}".lower()))
        score = sum(3 if w in name else 1 for w in words if w in text or w in name)
        if score:
            scored.append((-score, t["name"]))
    names = [n for _, n in sorted(scored)[:limit]]
    if not names:
        return "No tool matched those words. Try one or two different words, or answer without a tool."
    return f"Loaded: {', '.join(names)}. Call the one that fits now."


def _found(messages: list[dict]) -> set[str]:
    """Tool names find_tool has loaded earlier in this conversation."""
    found = set()
    for message in messages:
        for block in message["content"] if isinstance(message["content"], list) else []:
            if block.get("type") == "tool_result":
                content = block.get("content")
                text = content if isinstance(content, str) else " ".join(
                    b.get("text", "") for b in content or [] if isinstance(b, dict))
                for m in _LOADED.finditer(text or ""):
                    found.update(n.strip() for n in m.group(1).split(","))
    return found


def gateway_request(opts: dict, model: str) -> dict:
    """The request as it goes to OmniRoute: Alfred's own tools that are already loaded (plus find_tool and whatever
    it has loaded, in place of Claude's tool search), no Claude-only extras."""
    request = {k: v for k, v in opts.items() if k in _GATEWAY_KEEP}
    request["model"] = model
    request["messages"] = _trim_messages(request.get("messages", []))
    every = [t for t in request.pop("tools", None) or [] if isinstance(t, dict) and "input_schema" in t]
    found = _found(request["messages"])
    found |= set(FREE_ROUTE_TOOLS)  # Claude's web_search/web_fetch don't come along, so the free web tools always do
    tools = [{k: t[k] for k in _TOOL_KEYS if k in t} for t in every if not t.get("defer_loading") or t["name"] in found]
    if any(t.get("defer_loading") for t in every):
        tools.append(_FIND_TOOL_DEF)
    if tools:
        request["tools"] = tools
    else:
        request.pop("tool_choice", None)
    if isinstance(request.get("system"), list):
        request["system"] = "\n\n".join(b.get("text", "") for b in map(_plain, request["system"]) if b.get("text"))
    if isinstance(request.get("system"), str):
        request["system"] = request["system"].replace("tool_search_tool_bm25", FIND_TOOL)
    return request


class FreeAISlow(Exception):
    """The free AI sent no real words in time (a busy gateway keeps the line alive with pings meanwhile)."""


class _Watched:
    """The free route's stream, with the events read while waiting for its first words put back in front, and a
    limit on the whole reply: past it, the turn fails over to Claude instead of hanging."""

    def __init__(self, stream, iterator, early: list, deadline: float):
        self._stream, self._iterator, self._early, self._deadline = stream, iterator, early, deadline

    def __getattr__(self, name):
        return getattr(self._stream, name)

    async def __aiter__(self):
        for event in self._early:
            yield event
        while True:
            left = self._deadline - time.monotonic()
            if left <= 0:
                raise FreeAISlow("The free AI's reply took too long.")
            try:
                event = await asyncio.wait_for(self._iterator.__anext__(), left)
            except StopAsyncIteration:
                return
            except asyncio.TimeoutError:
                raise FreeAISlow("The free AI's reply took too long.") from None
            yield event

    async def get_final_message(self):
        async for _ in self:  # anything not read yet, under the same limit
            pass
        return await self._stream.get_final_message()


async def first_words(stream, wait: float, limit: float) -> "_Watched":
    """Wait up to `wait` seconds for the free AI's first real words (pings and the empty message start don't
    count), so an overloaded AI hands the turn to Claude quickly."""
    started = time.monotonic()
    iterator = stream.__aiter__()
    early = []
    while True:
        left = wait - (time.monotonic() - started)
        if left <= 0:
            raise FreeAISlow(f"No words from the free AI within {wait:g} seconds.")
        try:
            event = await asyncio.wait_for(iterator.__anext__(), left)
        except asyncio.TimeoutError:
            raise FreeAISlow(f"No words from the free AI within {wait:g} seconds.") from None
        except StopAsyncIteration:
            break
        early.append(event)
        if getattr(event, "type", "") not in _NOT_WORDS:
            break
    return _Watched(stream, iterator, early, started + limit)


class _Messages:
    def __init__(self, owner: "BackupClient", direct, gateway):
        self._owner, self._direct, self._gateway = owner, direct, gateway

    def _routes(self, opts: dict) -> list:
        """(name, the call's API, its request) in the order to try them."""
        direct = ("Claude", self._direct, opts)
        gateway = ("OmniRoute", self._gateway, gateway_request(opts, self._owner.model))
        routes = [gateway, direct] if self._owner.free_first else [direct, gateway]
        return routes[1:] if self._owner.resting() else routes

    def _move_on(self, exc: BaseException, name: str) -> bool:
        """After the first route failed: True to try the other one (and skip this one for a while)."""
        if name == "Claude" and not should_switch(exc):
            return False
        # the free route failing in ANY way (busy, timeout, a bad reply) hands the turn to Claude: Alfred has credit
        # for exactly this (owner, 24 Oct 2026: "even if his free AI is failing he has credits")
        self._owner.rest(name, exc)
        return True

    def _gave_up(self, exc: Exception) -> Exception:
        """The last route failed too. When an empty Claude account is part of why, say so plainly."""
        earlier = self._owner.rest_error if self._owner.resting() else None
        if out_of_credit(exc) or out_of_credit(earlier):
            if earlier is not None and earlier is not exc:
                self._owner.last_route = ""
                return NoThinkingCredit("Claude's credit has run out and OmniRoute failed too "
                                        f"({type(earlier).__name__}, {type(exc).__name__}).")
        return exc

    async def create(self, **opts):
        *first, (last, api, request) = self._routes(opts)
        for name, first_api, first_request in first:
            try:
                answer = await first_api.create(**first_request)
                self._owner.last_route = name
                return answer
            except Exception as exc:
                if not self._move_on(exc, name):
                    raise
        try:
            answer = await api.create(**request)
        except Exception as exc:
            if (gave_up := self._gave_up(exc)) is not exc:
                raise gave_up from exc
            raise
        self._owner.last_route = last
        return answer

    @contextlib.asynccontextmanager
    async def stream(self, **opts):
        *first, (last, api, request) = self._routes(opts)
        for name, first_api, first_request in first:
            manager = first_api.stream(**first_request)
            try:
                stream = await manager.__aenter__()  # limits and outages show up here, before any words
            except Exception as exc:
                if not self._move_on(exc, name):
                    raise
                continue
            if name == "OmniRoute":
                try:
                    stream = await first_words(stream, self._owner.first_word, self._owner.round_limit)
                except (FreeAISlow, Exception) as exc:
                    with contextlib.suppress(Exception):
                        await manager.__aexit__(type(exc), exc, exc.__traceback__)
                    self._move_on(exc, name)
                    continue
            self._owner.last_route = name
            try:
                yield stream
            except BaseException as exc:
                if not await manager.__aexit__(type(exc), exc, exc.__traceback__):
                    raise
            else:
                await manager.__aexit__(None, None, None)
            return
        manager = api.stream(**request)
        try:
            stream = await manager.__aenter__()
        except Exception as exc:
            if (gave_up := self._gave_up(exc)) is not exc:
                raise gave_up from exc
            raise
        self._owner.last_route = last
        try:
            yield stream
        except BaseException as exc:
            if not await manager.__aexit__(type(exc), exc, exc.__traceback__):
                raise
        else:
            await manager.__aexit__(None, None, None)


class _Beta:
    def __init__(self, owner: "BackupClient"):
        self.messages = _Messages(owner, owner.direct.beta.messages, owner.gateway.messages)


class BackupClient:
    """Looks like anthropic.AsyncAnthropic for what Jarvis uses: messages and beta.messages, create and stream."""

    def __init__(self, direct, gateway, model: str, free_first: bool = False, first_word: float = 8.0,
                 round_limit: float = ROUND_LIMIT):
        self.direct, self.gateway, self.model, self.free_first = direct, gateway, model, free_first
        self.first_word, self.round_limit = first_word, round_limit
        self.rest_until = 0.0
        self.rest_error: BaseException | None = None  # why the first route is being skipped
        self.last_route = ""  # "Claude" or "OmniRoute": which one answered last, for the HUD
        self.messages = _Messages(self, direct.messages, gateway.messages)
        self.beta = _Beta(self)

    def resting(self) -> bool:
        return time.monotonic() < self.rest_until

    def rest(self, name: str, exc: BaseException) -> None:
        other = "Claude" if name == "OmniRoute" else "OmniRoute"
        print(f"[jarvis] {name} failed ({type(exc).__name__}); answering through {other} for "
              f"{COOLDOWN // 60} minutes.", flush=True)
        self.rest_until = time.monotonic() + COOLDOWN
        self.rest_error = exc

    async def close(self) -> None:
        await self.direct.close()
        await self.gateway.close()
