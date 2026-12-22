"""20 Dec 2026: two bounces came from addresses copied wrongly off a website: a URL-encoded space ("%20office@")
and an escaped newline glued to the front ("ninfo@" where the site says "info@")."""
import asyncio

from hq import outbox


def test_mailto_url_encoding_is_undone():
    assert outbox.emails_in('<a href="mailto:%20office@kindredpest.com">Email</a>') == ["office@kindredpest.com"]


def test_escaped_newline_in_page_script_is_not_glued_on():
    html = '<script>var c = {"text":"Email us\\ninfo@grindnyc.com"};</script>'
    assert outbox.emails_in(html) == ["info@grindnyc.com"]


def test_clean_address():
    assert outbox.clean_address(" %20Office@Kindredpest.com ") == "office@kindredpest.com"


def test_presend_check_holds_url_encoded_address():
    assert "copied wrongly" in outbox.address_problem("%20office@kindredpest.com")


def test_presend_check_holds_escape_slip():
    assert "copied wrongly" in outbox.address_problem("ninfo@grindnyc.com")
    assert "copied wrongly" in outbox.address_problem("u003einfo@shop.com")


def test_real_names_starting_with_n_are_not_flagged():
    assert not outbox.COPY_SLIP.match("nina@salon.com")
    assert not outbox.COPY_SLIP.match("info@grindnyc.com")


class _Brain:
    def __init__(self, d):
        self.d = d

    def get(self, k, default=None):
        return self.d.get(k, default)

    def set(self, k, v):
        self.d[k] = v


class _Ctx:
    def __init__(self, d):
        self.brain, self.http = _Brain(d), None


def test_cached_slip_is_read_again(monkeypatch):
    async def audit(http, url):
        return {"grade": "ok", "emails": ["info@grindnyc.com"], "url": url}
    monkeypatch.setattr(outbox.kf, "audit_url", audit)
    ctx = _Ctx({"email.7": "ninfo@grindnyc.com"})
    assert asyncio.run(outbox.email_for(ctx, {"id": 7, "website": "https://grindnyc.com"})) == "info@grindnyc.com"


def test_listing_address_is_cleaned():
    ctx = _Ctx({})
    assert asyncio.run(outbox.email_for(ctx, {"id": 8, "email": "%20office@kindredpest.com"})) == "office@kindredpest.com"
