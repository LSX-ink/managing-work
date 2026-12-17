import asyncio
from dataclasses import replace
import json

import httpx
import pytest

import alerts
import tools
from brain import Brain, request_options
from config import Settings
from tests.test_brain import FakeClient, reply, run, text

SETTINGS = Settings(model="claude-opus-5", tasks_file="", enable_screen=False, user_address="sir",
                    email_address="me@gmail.com", email_app_password="abcd efgh", email_check_seconds=0)


@pytest.mark.parametrize(
    "sender, subject, service",
    [
        ("Deliveroo <noreply@t.deliveroo.com>", "Your order is on its way", "Deliveroo"),
        ("Just Eat <orders@just-eat.co.uk>", "Order confirmed: Pizza Palace", "Just Eat"),
        ("Uber Receipts <noreply@uber.com>", "Your Friday evening order with Uber Eats", "Uber Eats"),
        ("Amazon.co.uk <shipment-tracking@amazon.co.uk>", "Dispatched: 2 items", "Amazon"),
        ("Evri <noreply@evri.com>", "Your parcel is out for delivery today", "Evri"),
        ("Deliveroo <noreply@t.deliveroo.com>", "50% off your next order", None),  # advert
        ("Just Eat <news@just-eat.co.uk>", "Free delivery this weekend", None),  # advert
        ("Uber Receipts <noreply@uber.com>", "Your Friday trip with Uber", None),  # a ride, not food
        ("Mum <mum@example.com>", "Did your order arrive?", None),  # not a delivery company
    ],
)
def test_delivery_service(sender, subject, service):
    assert alerts.delivery_service(sender, subject) == service


def test_email_line():
    mail = alerts.Mail(1, "Deliveroo <noreply@deliveroo.com>", "Your rider is nearby.", None)
    assert alerts.email_line(SETTINGS, mail) == "Sir, an email from Deliveroo: Your rider is nearby."


@pytest.mark.parametrize(
    "app, texts, said",
    [
        ("Phone Link", ["Mum", "Incoming call"], "Sir, incoming call from Mum."),
        ("Phone Link", ["Incoming call", "+44 7700 900123"], "Sir, incoming call from +44 7700 900123."),
        ("Phone Link", ["Incoming call"], "Sir, you have an incoming call."),
        ("Phone Link", ["Deliveroo", "Your rider is 2 minutes away"], "Sir, Deliveroo: Your rider is 2 minutes away."),
        ("Phone Link", ["Uber Eats", "Your order has arrived."], "Sir, Uber Eats: Your order has arrived."),
        ("Phone Link", ["WhatsApp", "Dan: hi"], None),
        ("Teams", ["Incoming call", "Boss"], None),  # only calls from the phone
    ],
)
def test_call_line(app, texts, said):
    assert alerts.call_line(SETTINGS, app, texts) == said


class FakeIMAP:
    """Stands in for imaplib.IMAP4_SSL with a fixed inbox of (uid, from, subject)."""

    inbox: list = []
    readonly = None

    def __init__(self, host):
        self.host = host

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def login(self, user, password):
        assert password == "abcdefgh"  # spaces from Google's display are removed

    def select(self, box, readonly=False):
        FakeIMAP.readonly = readonly

    def status(self, box, what):
        unseen = len(self.inbox) - 1
        return "OK", [f'"{box}" (UNSEEN {unseen})'.encode()]

    def uid(self, command, *args):
        if command == "search":
            return "OK", [" ".join(str(u) for u, *_ in self.inbox).encode()]
        wanted = {int(u) for u in args[0].split(",")}
        data = []
        for u, sender, subject in self.inbox:
            if u in wanted:
                head = f"From: {sender}\r\nSubject: {subject}\r\nDate: Sun, 27 Sep 2026 13:00:00 +0100\r\n\r\n"
                data += [(f"{u} (UID {u} BODY[HEADER.FIELDS (FROM SUBJECT DATE)] {{99}}".encode(), head.encode()), b")"]
        return "OK", data


@pytest.fixture
def inbox(monkeypatch):
    FakeIMAP.inbox = [
        (5, "Evri <noreply@evri.com>", "Your parcel is out for delivery"),
        (6, "Mum <mum@example.com>", "Sunday lunch"),
    ]
    monkeypatch.setattr(alerts.imaplib, "IMAP4_SSL", FakeIMAP)
    return FakeIMAP.inbox


def test_fetch_mail_is_read_only_and_skips_seen(inbox):
    mails = alerts.fetch_mail(SETTINGS, after_uid=5)
    assert FakeIMAP.readonly is True
    assert [(m.uid, m.subject) for m in mails] == [(6, "Sunday lunch")]
    assert mails[0].date is not None


def test_recent_deliveries_lists_only_deliveries(inbox):
    out = alerts.recent_deliveries(SETTINGS)
    assert "Evri: Your parcel is out for delivery" in out
    assert "Sunday lunch" not in out


async def test_watch_email_announces_only_new_deliveries(inbox):
    said = []

    async def announce(t, kind=None):
        said.append(t)
        if len(said) == 1:
            raise asyncio.CancelledError  # stop the loop after the first announcement

    task = asyncio.create_task(alerts.watch_email(SETTINGS, announce))
    await asyncio.sleep(0.05)  # first look: existing mail is not read out
    assert said == []
    inbox.append((7, "Deliveroo <noreply@deliveroo.com>", "Your order is on its way"))
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(task, 2)
    assert said == ["Sir, an email from Deliveroo: Your order is on its way."]


def test_check_deliveries_tool_only_with_email():
    names = lambda s: [t["name"] for t in tools.client_tool_definitions(s)]
    assert "check_deliveries" in names(SETTINGS)
    assert "check_deliveries" not in names(Settings(email_address="", email_app_password=""))
    assert "check_deliveries" in request_options(SETTINGS)["system"][0]["text"]


async def test_announcements_reach_the_next_turn():
    client = FakeClient(reply("end_turn", text("That was your mother, sir.")))
    b = Brain(SETTINGS, client, http=None)
    b.note("Sir, incoming call from Mum.")

    await run(b, "Who was that?")

    first = client.requests[0]["messages"][0]["content"]
    assert "incoming call from Mum" in first and first.endswith("Who was that?")
    assert b._notes == []


def test_server_says_announcements_on_open_pages(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    from fastapi.testclient import TestClient

    import server

    with TestClient(server.app) as client:
        with client.websocket_connect("/ws", headers={"origin": "http://testserver"}) as ws:
            assert ws.receive_json() == {"type": "alerts", "items": [], "build": server.BUILD}
            client.portal.call(server.announce, server.app, "Sir, incoming call from Mum.", "call")
            alert = ws.receive_json()
            assert alert["type"] == "alert" and alert["kind"] == "call" and alert["text"] == "Sir, incoming call from Mum."
            say = ws.receive_json()
            assert say["type"] == "say" and say["quiet"] is True  # shown as a notification, not in the transcript

        # A page opened later still sees it, and removing it removes it everywhere.
        with client.websocket_connect("/ws", headers={"origin": "http://testserver"}) as ws:
            items = ws.receive_json()["items"]
            assert [a["text"] for a in items] == ["Sir, incoming call from Mum."]
            ws.send_json({"type": "dismiss", "id": items[0]["id"]})
            assert ws.receive_json() == {"type": "dismissed", "id": items[0]["id"]}
        assert server.app.state.alerts == []
        assert server.app.state.pages == {}


@pytest.mark.parametrize(
    "event, said",
    [
        ({"event": "message", "message": "Incoming call from Mum"}, "Sir, incoming call from Mum."),
        ({"event": "message", "title": "Deliveroo", "message": "Your rider is nearby."}, "Sir, Deliveroo: Your rider is nearby."),
        ({"event": "keepalive"}, None),
        ({"event": "message", "message": "  "}, None),
    ],
)
def test_relay_line(event, said):
    assert alerts.relay_line(SETTINGS, event) == said


async def test_watch_relay_announces_posted_calls(tmp_path):
    import httpx

    settings = Settings(user_address="sir", phone_relay=True, ntfy_topic="jarvis-secret",
                        ntfy_server="https://ntfy.example/")
    seen_urls = []

    def handler(request):
        seen_urls.append(str(request.url))
        lines = [{"event": "open"}, {"event": "message", "message": "Incoming call from +44 7700 900123"}]
        return httpx.Response(200, text="\n".join(json.dumps(x) for x in lines) + "\n")

    said = []

    async def announce(t, kind=None):
        said.append(t)
        raise asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(alerts.watch_relay(settings, announce, transport=httpx.MockTransport(handler),
                                                  linked_file=tmp_path / "linked"), 2)
    assert (tmp_path / "linked").exists()
    assert seen_urls == ["https://ntfy.example/jarvis-secret/json"]
    assert said == ["Sir, incoming call from +44 7700 900123."]


def test_relay_url_is_made_up_once_and_kept(tmp_path):
    settings = Settings(phone_relay=True, ntfy_topic="", ntfy_server="https://ntfy.sh")
    topic_file = tmp_path / ".phone-topic"
    url = alerts.relay_url(settings, topic_file)
    assert url.startswith("https://ntfy.sh/jarvis-") and len(url) > len("https://ntfy.sh/jarvis-") + 20
    assert alerts.relay_url(settings, topic_file) == url
    assert alerts.relay_url(Settings(phone_relay=False), topic_file) == ""


def test_setup_note_until_phone_is_linked(tmp_path, monkeypatch):
    monkeypatch.setattr(alerts, "TOPIC_FILE", tmp_path / "topic")
    monkeypatch.setattr(alerts, "LINKED_FILE", tmp_path / "linked")
    settings = Settings(phone_relay=True, ntfy_topic="")
    assert "https://ntfy.sh/jarvis-" in alerts.setup_note(settings)
    (tmp_path / "linked").touch()
    assert alerts.setup_note(settings) == ""
    assert alerts.setup_note(Settings(phone_relay=False)) == ""


def test_unread_count(inbox):
    assert alerts.unread_count(SETTINGS) == 1


def test_emails_endpoint(monkeypatch, inbox):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    from fastapi.testclient import TestClient

    import server

    monkeypatch.setattr(server, "_emails", {"at": 0.0, "unread": None})
    with TestClient(server.app) as client:
        monkeypatch.setattr(server, "settings", Settings(email_address="", email_app_password=""))
        assert client.get("/emails").json() == {"unread": None}
        monkeypatch.setattr(server, "settings", SETTINGS)
        assert client.get("/emails").json() == {"unread": 1}


@pytest.mark.parametrize(
    "exc, short",
    [
        (alerts.imaplib.IMAP4.error("b'[AUTHENTICATIONFAILED] Invalid credentials (Failure)'"), "WRONG PASSWORD"),
        (alerts.imaplib.IMAP4.error("b'[ALERT] Application-specific password required'"), "NEEDS APP PASSWORD"),
        (alerts.imaplib.IMAP4.error("b'[ALERT] Your account is not enabled for IMAP use.'"), "IMAP IS OFF"),
        (alerts.imaplib.IMAP4.error("b'[ALERT] Please log in via your web browser'"), "SIGN IN ON THE WEB"),
        (OSError("[Errno 11001] getaddrinfo failed"), "NO CONNECTION"),
        (ValueError("odd reply"), "CHECK FAILED"),
    ],
)
def test_email_problem_in_plain_words(exc, short):
    label, fix = alerts.email_problem(SETTINGS, exc)
    assert label == short
    assert "abcd" not in fix  # never shows the password


def test_email_problem_outlook_login():
    outlook = Settings(email_address="me@hotmail.co.uk", email_app_password="x", email_imap_host="")
    assert "Outlook" in alerts.email_problem(outlook, alerts.imaplib.IMAP4.error("LOGIN failed."))[1]


def test_emails_endpoint_explains_failure_and_waits(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    from fastapi.testclient import TestClient

    import server

    logins = []

    def refuse(settings):
        logins.append(1)
        raise alerts.imaplib.IMAP4.error("b'[AUTHENTICATIONFAILED] Invalid credentials (Failure)'")

    monkeypatch.setattr(alerts, "unread_count", refuse)
    monkeypatch.setattr(server, "_emails", {"at": 0.0, "unread": None, "problem": None})
    with TestClient(server.app) as client:
        monkeypatch.setattr(server, "settings", SETTINGS)
        data = client.get("/emails").json()
        assert data["error"] == "WRONG PASSWORD" and "apppasswords" in data["fix"]
        client.get("/emails")
    assert len(logins) == 1  # a refused login isn't retried on every refresh


async def test_watch_email_says_a_problem_once(monkeypatch, capsys):
    calls = []

    def refuse(settings, days, after):
        calls.append(1)
        if len(calls) == 3:
            raise asyncio.CancelledError
        raise alerts.imaplib.IMAP4.error("b'[AUTHENTICATIONFAILED] Invalid credentials (Failure)'")

    monkeypatch.setattr(alerts, "fetch_mail", refuse)
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(alerts.watch_email(SETTINGS, None), 2)
    assert capsys.readouterr().out.count("Email check failed") == 1


async def test_phone_push_sends_what_matters_to_a_private_address(tmp_path):
    sent = []

    def handler(request):
        sent.append((str(request.url), request.headers["Title"], request.content.decode()))
        return httpx.Response(200)

    s = replace(Settings(), phone_push=True, ntfy_server="https://ntfy.example")
    topic = tmp_path / "push"
    assert alerts.pushes(s, "briefing") and alerts.pushes(s, "instagram") and not alerts.pushes(s, "timer")
    assert not alerts.pushes(replace(s, phone_push=False), "briefing")
    assert await alerts.push(s, "Good morning, sir.", "briefing", transport=httpx.MockTransport(handler), topic_file=topic)
    url, title, body = sent[0]
    assert url.startswith("https://ntfy.example/alfred-") and len(url) > 40 and url.endswith(topic.read_text().strip())
    assert (title, body) == ("Morning briefing", "Good morning, sir.")
    down = httpx.MockTransport(lambda r: httpx.Response(500))
    assert not await alerts.push(s, "x", "health", transport=down, topic_file=topic)  # never raises


async def test_the_days_dms_reach_the_phone_one_by_one(monkeypatch):
    from hq import agents
    sent = []

    async def fake_push(settings, text, kind, **kw):
        sent.append((kind, text))
        return True
    monkeypatch.setattr(alerts, "push", fake_push)
    items = [({"name": "Kamo Barbers"}, "kamo", "https://k/m/kamo/", "Hi Kamo team"),
             ({"name": "No Handle Cuts"}, "", "https://k/m/nh/", "Hi team")]
    await agents.push_dms(Settings(), items)
    assert sent[0][0] == "dms" and "2 Instagram DMs" in sent[0][1] and "Kamo Barbers, No Handle Cuts" in sent[0][1]
    assert sent[1] == ("dm", "Send to @kamo (Kamo Barbers):\n\nHi Kamo team")
    assert sent[2][1].startswith('Send to search "No Handle Cuts" on Instagram')


def test_away_from_the_hud_heads_ups_go_to_the_phone(monkeypatch):
    on = Settings(phone_push=True, away_push=True)
    assert alerts.away_pushes(on, "timer") and alerts.away_pushes(on, "content")
    assert not alerts.away_pushes(on, "phone")  # call alerts came from the phone
    assert not alerts.away_pushes(Settings(phone_push=True, away_push=False), "timer")
    assert not alerts.away_pushes(Settings(phone_push=False, away_push=True), "timer")


def test_server_counts_away_only_after_a_while_with_no_page(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    from fastapi.testclient import TestClient

    import server

    monkeypatch.setattr(server.alerts, "away_pushes", lambda settings, kind="": kind != "phone")
    pushed = []

    async def fake_push(settings, text, kind, *a, **k):
        pushed.append((kind, text))
        return True

    monkeypatch.setattr(server.alerts, "push", fake_push)
    with TestClient(server.app) as client:
        assert not server.away(server.app) and not server.reachable(server.app)  # just started: HUD may be opening
        server.app.state.last_page -= server.AWAY_AFTER + 1
        assert server.away(server.app) and server.reachable(server.app)
        client.portal.call(server.announce, server.app, "Sir, a reminder: bins.", "timer")
        client.portal.call(server.asyncio.sleep, 0.05)
        assert ("timer", "Sir, a reminder: bins.") in pushed
        with client.websocket_connect("/ws", headers={"origin": "http://testserver"}) as ws:
            ws.receive_json()
            assert not server.away(server.app) and server.reachable(server.app)
        assert not server.away(server.app)  # the page only just closed
