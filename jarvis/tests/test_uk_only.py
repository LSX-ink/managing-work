"""Owner, 22 Dec 2026: "Focus everything we are doing right now to UK"."""
from hq import outbox


def _prospects(monkeypatch, on):
    rows = [{"id": 1, "name": "Brum Plumbing Ltd", "country": "GB", "website": "https://brum.test", "reviews": 80,
             "rating": 4.8, "kind": "plumber"},
            {"id": 2, "name": "Dublin Roofing Ltd", "country": "IE", "website": "https://dub.test", "reviews": 80,
             "rating": 4.8, "kind": "roofer"},
            {"id": 3, "name": "KL Aircond Sdn Bhd", "country": "MY", "website": "https://kl.test", "reviews": 80,
             "rating": 4.8, "kind": "hvac"}]
    monkeypatch.setattr(outbox.st, "rows_of", lambda s, which: rows if which == outbox.st.PROSPECTS else [])
    monkeypatch.setattr(outbox, "uk_only", lambda s: on)


def test_uk_only_keeps_only_uk_leads(monkeypatch):
    _prospects(monkeypatch, True)
    assert [p["id"] for p in outbox._fresh_busy(None)] == [1]


def test_uk_only_off_keeps_the_world(monkeypatch):
    _prospects(monkeypatch, False)
    assert sorted(p["id"] for p in outbox._fresh_busy(None)) == [1, 2, 3]


def test_uk_only_setting_reads_the_brain(tmp_path, monkeypatch):
    import memory
    from hq.brain import Brain
    monkeypatch.setattr(memory, "root", lambda s: tmp_path)
    (tmp_path / "LSX HQ").mkdir()
    assert outbox.uk_only(None) is False
    Brain(tmp_path / "LSX HQ" / "brain.db").set("settings.uk_only", True)
    assert outbox.uk_only(None) is True


def test_blank_country_counts_as_uk_only_with_uk_signs():
    assert outbox.uk_lead({"country": "GB"})
    assert not outbox.uk_lead({"country": "SG", "website": "https://x.co.uk"})
    assert outbox.uk_lead({"website": "https://brum.co.uk/"})
    assert outbox.uk_lead({"address": "21 Hockley Hill, Birmingham B18 5BW"})
    assert not outbox.uk_lead({"name": "Casa Interior Design Pte Ltd", "website": "http://www.casaid.com.sg/"})
    assert not outbox.uk_lead({"website": "https://www.jennyflowers.com/", "address": "Dubai, UAE"})
    assert not outbox.uk_lead({"website": "http://maloneys.co.nz/", "address": "Auckland CBD, Auckland 1010, New Zealand"})


class _B(dict):
    def get(self, k, d=None):
        return dict.get(self, k, d)


def test_wren_skips_overseas_accounts_when_uk_only():
    from hq import wren
    b = _B({"settings.uk_only": True})
    assert wren.blocked_contact({"ig": "ukbarber", "name": "UK Barber", "country": "GB"}, b) == ""
    assert "outside the UK" in wren.blocked_contact({"ig": "zabarber", "name": "ZA Barber", "country": "ZA"}, b)
    assert wren.blocked_contact({"ig": "zabarber", "name": "ZA Barber", "country": "ZA"}, _B()) == ""


def test_wren_comments_skip_overseas_names_when_uk_only(monkeypatch):
    from hq import wren
    monkeypatch.setattr(wren, "uk_name", lambda name: name == "Brum Cuts")
    data = {"accounts": [], "nudges": []}
    b = _B({"settings.uk_only": True})
    assert wren.nudge_blocked({"id": "a", "name": "Brum Cuts", "status": "sent"}, data, b) == ""
    assert "outside the UK" in wren.nudge_blocked({"id": "b", "name": "Cape Fades", "status": "sent"}, data, b)
