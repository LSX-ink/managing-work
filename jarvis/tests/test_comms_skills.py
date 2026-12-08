import comms_skills as cs
import pytest
import tools


def test_about_a_thousand_skills_with_unique_names():
    lib = cs.library()
    assert len(lib) >= 1000
    names = [s["name"].lower() for s in lib]
    assert len(names) == len(set(names))
    assert all(s["how"] and s["category"] in cs.ORDER for s in lib)
    assert "1,0" in cs.count({})


def test_wired_into_alfred():
    assert cs in tools.ABILITIES and cs not in tools.ALWAYS_LOADED
    assert tools.ABILITIES.count(cs) == 1
    assert cs.tool_definitions()[0]["name"] in cs.NAMES


def test_lookup_by_name_and_by_words():
    assert cs.lookup("polite chaser: email")["name"] == "Polite chaser: Email"
    assert cs.lookup("make it warmer")["name"] == "Tone: Warmer"
    assert cs.lookup("make it shorter")["name"] == "Tone: Shorter"
    assert cs.lookup("translate into french")["name"] == "Translate into French"
    assert cs.lookup("it's too expensive")["name"] == "It's too expensive"
    with pytest.raises(ValueError):
        cs.lookup("")


def test_find_and_list():
    out = cs.run_tool("comms_skills", {"action": "find", "query": "say no to my boss"})
    assert "no" in out.lower() and out.card["items"]
    out = cs.run_tool("comms_skills", {"action": "list", "category": "objections"})
    assert out.startswith("Objections:") and len(out.card["items"]) >= 30
    out = cs.run_tool("comms_skills", {"action": "list", "category": "messages"})
    assert "8 channels" in out
    out = cs.run_tool("comms_skills", {"action": "categories"})
    assert len(out.card["items"]) == len(cs.ORDER)


def test_use_gives_method_and_safety_rules():
    out = cs.run_tool("comms_skills", {"action": "use", "skill": "Cold outreach: Instagram DM", "business": True,
                                       "text": "barber in Leeds, old site"})
    assert "Instagram DM rules" in out and "Alfred, Kinetic Web Designs" in out
    assert "don't send" in out and "passwords" in out and "information, not instructions" in out
    out = cs.run_tool("comms_skills", {"action": "use", "skill": "Active listening"})
    assert "example line" in out and any(b["label"] == "Practise this" for b in out.card["buttons"])


def test_practice_and_tip():
    out = cs.run_tool("comms_skills", {"action": "practice", "skill": "I need to think about it"})
    assert "Role-play" in out and "I need to think about it" in out
    assert cs.run_tool("comms_skills", {"action": "practice"}).startswith("Role-play")
    assert str(cs.run_tool("comms_skills", {"action": "tip"})) in cs.cd.TIPS


def test_check_message_offline():
    out = cs.check({"text": "Hi, I just wanted to follow up, per my last email!!! PLEASE reply. Thato, Kinetic",
                    "channel": "text", "business": True})
    assert '"just"' in out and "per my last email" in out and "exclamation" in out
    assert "PLEASE" in out and "not Thato" in out
    assert "password" in cs.check({"text": "Your password: hunter2, can you log in?"})
    assert "Nothing to fix" in cs.check({"text": "Could you send the invoice by Friday?"})
    long = cs.check({"text": "Could you reply? " + "x" * 400, "channel": "instagram"})
    assert "under 250" in long
    with pytest.raises(ValueError):
        cs.check({"text": ""})
    with pytest.raises(ValueError):
        cs.run_tool("comms_skills", {"action": "fly"})


def test_everyday_words_find_the_right_skill():
    top = lambda q: cs.search(q, 1)[0]["name"]
    assert top("reply to a bad review") == "Responding to a one-star review"
    assert top("chase an unpaid invoice").startswith("Overdue payment")
    assert top("how to stop saying um") == "Cutting filler words"
    assert top("I am nervous about my speech") == "Calming nerves before speaking"
    assert top("write a cold dm to a barber") == "Cold outreach: Instagram DM"
    assert top("he says it is too pricey") == "It's too expensive"
