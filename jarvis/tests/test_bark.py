from hq import bark
from hq.brain import Brain


def test_each_lead_is_new_once(tmp_path):
    b = Brain(tmp_path / "brain.db")
    assert bark.mark_seen(b, "ABC123") and not bark.mark_seen(b, "abc123")


def test_best_of_the_best_needs_all_three_at_7_and_45_credits_or_less():
    good = bark.parse_scores("Iris 8, Wynn 9, Vale 7")
    assert good == {"Iris": 8, "Wynn": 9, "Vale": 7} and bark.is_best(good, 41)
    assert not bark.is_best(good, 46)
    assert not bark.is_best(bark.parse_scores("Iris 8, Wynn 6, Vale 9"), 20)
    assert not bark.is_best(bark.parse_scores("Iris 8, Wynn 9"), 20)
    assert "Tap Contact" in bark.best_note("Robyn", 41, "shop website with booking", good)
