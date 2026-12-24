"""The short cold emails (owner, 15 Dec 2026): off until the owner says go, and every version passes Vera's checks."""
from hq import outbox


class B(dict):
    def get(self, k, d=None):
        return super().get(k, d)

    def set(self, k, v):
        self[k] = v


def lead(**kw):
    return {"id": "e1", "name": "Bright Sparks Electrical", "country": "GB", "rating": 4.8, "reviews": 212,
            "website": "https://brightsparks.example", **kw}


LINK = "https://kineticwebdesigns.co.uk/m/bright-sparks/"


def test_off_until_the_owner_says_go():
    assert not outbox.new_emails(B())
    assert outbox.new_emails(B({outbox.NEW_EMAILS_KEY: True}))


def test_first_email_passes_the_checks_and_has_the_approved_parts():
    b = B()
    subject, body = outbox.first_email_v2(None, lead(), LINK, b, "info@brightsparks.example")
    assert subject in ("Bright Sparks Electrical's website", "quick idea for Bright Sparks Electrical")
    assert body.startswith("Hi there,") and "4.8★ from 212 reviews is great, but" in body
    assert LINK in body and "£200" in body and "from £20 a month" in body and "Worth a look?" in body
    assert "Alfred, Kinetic Web Designs" in body and body.rstrip().endswith("Reply STOP.")
    assert outbox.rule_check_v2(subject, body, LINK, True, name="Bright Sparks Electrical") == []


def test_abroad_the_price_is_also_in_their_currency():
    _, body = outbox.first_email_v2(None, lead(country="US"), LINK, B(), "a@b.example")
    assert "£200 (about $" in body and "[your postal address]" in body


def test_subjects_alternate_and_are_remembered():
    b = B()
    s1 = outbox.pick_subject(b, "a@x.example", "Acme")
    outbox.note_subject(b, "a@x.example", s1)
    s2 = outbox.pick_subject(b, "b@x.example", "Acme")
    assert {s1, s2} == {"Acme's website", "quick idea for Acme"}
    assert outbox.pick_subject(b, "a@x.example", "Acme") == s1


def test_the_word_free_is_caught():
    assert "the word free" in outbox.rule_check_v2("x", f"free {LINK} £200 Alfred Reply STOP", LINK, True)


def test_editor_sees_the_problem_the_email_names(monkeypatch):
    """23 Dec 2026: busy shops' emails were held back because site_check left out the problem the email names."""
    from hq import outbox
    p = {"id": 1, "name": "Lagom Clinic", "kind": "beauty salon", "rating": 5.0, "reviews": 321,
         "website": "https://lagom.test", "country": "GB"}
    monkeypatch.setattr(outbox, "_noticed", lambda p, b=None: "Google can't read your business details")
    fact = outbox.site_check_fact(p)
    assert "Google can't read your business details" in fact


def test_substitute_boxing_day_is_a_no_send_day():
    from datetime import datetime
    from hq import outbox
    assert outbox.holiday(datetime(2026, 12, 28, 10, 0))
    assert not outbox.in_hours(datetime(2026, 12, 28, 10, 0))
    assert outbox.in_hours(datetime(2026, 12, 29, 10, 0))
