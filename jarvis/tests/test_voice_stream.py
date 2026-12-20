"""Alfred starts speaking while his answer is still being written."""

from types import SimpleNamespace

from brain import Brain, SentenceSplitter
from config import Settings

SETTINGS = Settings(model="claude-opus-5", tasks_file="", enable_screen=False)


def test_first_sentence_goes_alone_then_bigger_pieces():
    s = SentenceSplitter()
    out = []
    for token in ["Right", ". Good ", "evening, sir. ", "It is 18 degrees", " and dry. Rain comes ", "later tonight. ",
                  "Bring a coat if you head out, and the trains are running normally this evening. Anything else?"]:
        out += s.feed(token)
    out += s.flush()
    assert out[0] == "Right. Good evening, sir."  # "Right." alone is too short to start with
    assert "".join(out).replace(" ", "") == ("Right. Good evening, sir. It is 18 degrees and dry. Rain comes later tonight. "
                                            "Bring a coat if you head out, and the trains are running normally this "
                                            "evening. Anything else?").replace(" ", "")
    assert all(len(p) >= 12 for p in out)
    assert len(out) <= 3  # not one voice call per phrase


def test_numbers_and_quotes_do_not_split_mid_sentence():
    s = SentenceSplitter()
    assert s.feed("It costs 3.50 pounds today") == []
    assert s.feed(" and he said \"Fine.\" Then") == ['It costs 3.50 pounds today and he said "Fine."']


class StreamingClient:
    """Streams scripted text in small pieces, like the real API, then returns the whole message."""

    def __init__(self, pieces):
        self.pieces = pieces
        self.beta = SimpleNamespace(messages=SimpleNamespace(stream=self._stream, create=None))

    def _stream(self, **kwargs):
        pieces = self.pieces

        class Stream:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *exc):
                return False

            def __aiter__(self):
                async def gen():
                    for p in pieces:
                        yield SimpleNamespace(type="text", text=p)
                    yield SimpleNamespace(type="content_block_stop")
                return gen()

            async def get_final_message(self):
                return SimpleNamespace(stop_reason="end_turn",
                                       content=[SimpleNamespace(type="text", text="".join(pieces))])

        return Stream()


async def test_streamed_answer_is_spoken_in_pieces_on_one_transcript_line():
    client = StreamingClient(["Good evening, sir. ", "The weather is mild ", "and dry all evening, with a light breeze ",
                              "from the west and clear skies after dark. ", "Enjoy it."])
    said = []

    async def speak(text, quiet=False, join=False):
        said.append((text, join))

    await Brain(SETTINGS, client, http=None).handle("How is the weather?", speak)
    assert said[0] == ("Good evening, sir.", False)
    assert len(said) >= 2 and all(join for _, join in said[1:])
    assert " ".join(t for t, _ in said).startswith("Good evening, sir. The weather is mild")


def test_live_replies_use_the_fastest_voice_model():
    import tts
    assert tts.live_model(Settings(speech_lang="en-GB", elevenlabs_model="")) == "eleven_flash_v2_5"
    assert tts.live_model(Settings(speech_lang="af-ZA", elevenlabs_model="")) == "eleven_v3"
    assert tts.live_model(Settings(speech_lang="en-GB", elevenlabs_model="mine")) == "mine"
    assert tts.elevenlabs_model(Settings(speech_lang="en-GB", elevenlabs_model="")) == "eleven_turbo_v2_5"  # videos unchanged


async def test_a_cancelled_turn_leaves_no_half_finished_history():
    import asyncio

    class SlowClient:
        def __init__(self):
            self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

        async def _create(self, **kwargs):
            await asyncio.sleep(30)

    b = Brain(SETTINGS, SlowClient(), http=None)
    before = len(b.messages)

    async def speak(text, quiet=False, join=False):
        pass

    task = asyncio.create_task(b.handle("Research everything", speak))
    await asyncio.sleep(0.05)
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    assert len(b.messages) == before


def test_saying_cancel_stops_a_long_turn(monkeypatch):
    import asyncio

    from fastapi.testclient import TestClient
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    import server

    async def slow(self, text, speak):
        await asyncio.sleep(30)

    monkeypatch.setattr(server.Brain, "handle", slow)
    with TestClient(server.app) as client:
        with client.websocket_connect("/ws", headers={"origin": "http://testserver"}) as ws:
            ws.receive_json()  # alerts
            ws.send_json({"text": "research everything"})
            ws.send_json({"type": "cancel"})
            assert ws.receive_json() == {"type": "note", "text": "Cancelled."}
            assert ws.receive_json() == {"type": "done"}


async def test_short_lines_are_voiced_once_then_replayed_from_memory():
    import httpx

    import tts
    tts._cache.clear()
    calls = []

    def answer(request):
        calls.append(request)
        return httpx.Response(200, content=b"MP3")

    settings = Settings(elevenlabs_api_key="key")
    async with httpx.AsyncClient(transport=httpx.MockTransport(answer)) as http:
        for _ in range(3):
            assert [p async for p in tts.stream(http, settings, "One moment, sir.")] == [("One moment, sir.", b"MP3")]
    assert len(calls) == 1


def test_the_page_is_told_what_alfred_is_doing():
    from brain import doing_line
    assert doing_line(["get_weather"]) == "Checking the weather…"
    assert doing_line(["check_inbox"]) == "Checking inbox…"
    assert doing_line(["add_reminder", "get_tasks"]) == "Saving reminder and checking tasks…"
    assert doing_line(["get_a", "get_b", "get_c"]) == "Checking a and 2 more…"
    assert doing_line(["listen_for_name"]) == "Working on listen for name…"


class ToolThenTextClient:
    """First asks for a tool, then answers."""

    def __init__(self):
        self.calls = 0
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    async def _create(self, **kwargs):
        self.calls += 1
        if self.calls == 1:
            return SimpleNamespace(stop_reason="tool_use", content=[
                SimpleNamespace(type="tool_use", id="t1", name="get_tasks", input={})])
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text="All done, sir.")])


async def test_a_running_tool_shows_on_the_status_line(monkeypatch):
    import tools
    sent = []

    async def page(msg):
        sent.append(msg)

    async def fake_tool(name, args, *rest):
        return "no tasks"

    monkeypatch.setattr(tools, "run_tool", fake_tool)

    async def speak(text, quiet=False, join=False):
        pass

    await Brain(SETTINGS, ToolThenTextClient(), http=None, page=page).handle("Any tasks?", speak)
    assert {"type": "status", "text": "Checking tasks…"} in sent


def test_the_time_and_date_are_answered_on_the_spot():
    import time

    from brain import instant_answer
    now = time.strptime("2026-10-05 21:07", "%Y-%m-%d %H:%M")
    en = Settings(speech_lang="en-GB")
    assert instant_answer("Alfred, what time is it?", en, now) == "It's 9:07 pm."
    assert instant_answer("What's the date?", en, now) == "It's Monday the 5th of October."
    assert instant_answer("what time is it in Narnia", en, now) is None  # Claude handles anything more
    assert instant_answer("what time does the shop close", en, now) is None
    assert instant_answer("what time is it", Settings(speech_lang="af-ZA"), now) is None


async def test_an_instant_answer_skips_claude_but_stays_in_the_conversation():
    class NoCalls:
        beta = SimpleNamespace(messages=SimpleNamespace(create=None, stream=None))

    said = []

    async def speak(text, quiet=False, join=False):
        said.append(text)

    b = Brain(Settings(model="claude-opus-5", tasks_file="", enable_screen=False, speech_lang="en-GB"),
              NoCalls(), http=None)
    await b.handle("What time is it?", speak)
    assert said and said[0].startswith("It's ")
    assert b.messages[-2:] == [{"role": "user", "content": "What time is it?"},
                               {"role": "assistant", "content": said[0]}]


async def test_what_did_you_hear_repeats_the_last_thing_said():
    class NoCalls:
        beta = SimpleNamespace(messages=SimpleNamespace(create=None, stream=None))

    said = []

    async def speak(text, quiet=False, join=False):
        said.append(text)

    b = Brain(Settings(model="claude-opus-5", tasks_file="", enable_screen=False, speech_lang="en-GB"),
              NoCalls(), http=None)
    await b.handle("Alfred, what did you hear?", speak)
    assert said[-1] == "I haven't heard anything from you yet."
    await b.handle("What time is it?", speak)
    await b.handle("what did I just say", speak)
    assert said[-1] == 'I heard: "What time is it?".'
    await b.handle("did you hear me right?", speak)  # asking twice doesn't overwrite it
    assert said[-1] == 'I heard: "What time is it?".'
    assert b.messages[-1] == {"role": "assistant", "content": said[1]}  # the check stays out of the history


async def test_plain_timers_are_set_checked_and_cancelled_on_the_spot():
    import timers
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    timers.timers.clear()
    try:
        assert instant_answer("Alfred, set a timer for ten minutes please", en) == "Timer set for 10 minutes."
        assert instant_answer("a five minute timer", en) == "Timer set for 5 minutes."  # replaces the first
        assert instant_answer("How long left on my timer?", en).endswith("left on the timer.")
        assert instant_answer("set a timer for half an hour", en) == "Timer set for 30 minutes."
        assert instant_answer("set a timer for 48 hours", en) == "Timers can run from 1 second to 24 hours."
        assert instant_answer("set a timer for pasta for 10 minutes", en) is None  # named timers go to Claude
        assert instant_answer("stop the timer and play music", en) is None
        assert instant_answer("cancel the timer", en) == "Cancelled the timer."
        assert not timers.timers
    finally:
        for t in timers.timers.values():
            t.task.cancel()
        timers.timers.clear()


def test_remind_me_in_a_few_minutes_is_set_on_the_spot(tmp_path):
    import reminders
    from brain import instant_answer
    en = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    said = instant_answer("Alfred, remind me in 20 minutes to check the oven please", en)
    assert said.startswith("I'll remind you today at ") or said.startswith("I'll remind you tomorrow at ")
    assert said.endswith(": check the oven.")
    assert instant_answer("in 5 minutes remind me to stretch", en).endswith(": stretch.")
    assert sorted(r["text"] for r in reminders.load(en)) == ["check the oven", "stretch"]
    assert instant_answer("remind me tomorrow at 9 to call the bank", en) is None  # Claude works out the time
    assert instant_answer("remind me in 20 minutes", en) is None  # no "what": Claude asks


def test_clock_reminders_and_listing_and_cancelling_are_instant(tmp_path):
    import datetime as dt
    import reminders
    from brain import instant_answer
    en = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    said = instant_answer("Alfred, remind me at 7 p.m. to call Mum", en)
    assert said.startswith("I'll remind you ") and said.endswith(" at 19:00: call Mum.")
    said = instant_answer("remind me tomorrow at 8:30am about the bins", en)
    tomorrow = (dt.date.today() + dt.timedelta(days=1)).isoformat()
    small_hours = dt.datetime.now().hour < 5  # then "tomorrow at 8:30" is the coming morning (30 Nov 2026)
    morning = dt.date.today().isoformat() if small_hours else tomorrow
    assert said == f"I'll remind you {'today' if small_hours else 'tomorrow'} at 08:30: the bins."
    assert instant_answer("remind me at 21:15 tomorrow to take my tablets", en).endswith("tomorrow at 21:15: take my tablets.")
    assert {r["at"] for r in reminders.load(en) if r["text"] != "call Mum"} == {f"{morning} 08:30", f"{tomorrow} 21:15"}
    assert instant_answer("remind me at 13 pm to eat", en) == "That isn't a time I recognise."
    assert instant_answer("remind me at 9 to call the bank", en) is None  # am or pm? Claude asks
    listed = instant_answer("What reminders do I have, Alfred?", en)
    assert listed.startswith("Reminders: ") and "call Mum" in listed and "the bins" in listed
    assert instant_answer("cancel the reminder about the bins", en) == 'Cancelled: the bins. Say "undo that" if you didn\'t mean it.'
    assert "the bins" not in instant_answer("any reminders?", en)
    assert instant_answer("cancel the reminder about the dentist", en).startswith("No reminder matches that.")


def test_the_shopping_list_is_handled_instantly(tmp_path):
    import shopping
    from brain import instant_answer
    en = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    assert instant_answer("what's on the shopping list?", en) == "The shopping list is empty."
    assert instant_answer("Alfred, add milk, eggs and some bread to the shopping list please", en) == \
        "Added milk, eggs, some bread. 3 items on the list."
    assert instant_answer("put milk on my shopping list", en) == "Those are already on the list. 3 items on the list."
    assert instant_answer("take eggs off the shopping list", en) == "Ticked off eggs. 2 left."
    assert instant_answer("remove the cheese from my shopping list", en) == "None of those were on the list. 2 left."
    assert instant_answer("What's on my shopping list, Alfred?", en) == "On the list: milk and some bread."
    assert shopping.items(en) == ["milk", "some bread"]
    assert instant_answer("add a meeting to my calendar", en) is None
    assert instant_answer("clear the shopping list", en).startswith("Cleared the shopping list. That was 2 items.")
    assert instant_answer("undo that", en) == "Put the shopping list back: milk and some bread."


def test_simple_sums_are_worked_out_instantly():
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    assert instant_answer("Alfred, what's 12 times 7?", en) == "That's 84."
    assert instant_answer("what is 15% of 80", en) == "That's 12."
    assert instant_answer("work out 100 divided by 3", en) == "That's 33.3333."
    assert instant_answer("what is the square root of 144", en) == "That's 12."
    assert instant_answer("how much is 1,200 plus 350 please", en) == "That's 1,550."
    assert instant_answer("what's 7 squared", en) == "That's 49."
    assert instant_answer("what's 5 divided by 0", en) == "You can't divide by zero."
    assert instant_answer("what is 5", en) is None
    assert instant_answer("what's 2 plus the weather", en) is None
    assert instant_answer("what is 2 plus 2 in French", en) is None


def test_sums_said_in_words_are_worked_out_instantly():
    from brain import instant_answer, spoken_numbers
    en = Settings(speech_lang="en-GB")
    assert spoken_numbers("two hundred and fifty") == "250"
    assert spoken_numbers("a thousand and one nights") == "1001 nights"
    assert instant_answer("what is twenty five times four", en) == "That's 100."
    assert instant_answer("what's two hundred and fifty divided by ten", en) == "That's 25."
    assert instant_answer("work out three point five plus one point two five", en) == "That's 4.75."
    assert instant_answer("what is twelve thousand three hundred and forty five plus five", en) == "That's 12,350."
    assert instant_answer("what's a hundred plus 7", en) == "That's 107."
    assert instant_answer("how many grams in three ounces", en) == "3 ounces is about 85 grams."
    assert instant_answer("what's seven and five", en) is None  # "and" only joins after hundred/thousand
    assert instant_answer("what is one", en) is None


def test_time_until_and_time_in_are_worked_out_instantly():
    import time
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    now = time.strptime("2026-10-06 14:45", "%Y-%m-%d %H:%M")
    assert instant_answer("how long until 5 pm", en, now) == "2 hours and 15 minutes until 5 pm."
    assert instant_answer("Alfred, how many minutes until 3pm?", en, now) == "15 minutes until 3 pm."
    assert instant_answer("how long till 17:30", en, now) == "2 hours and 45 minutes until 5:30 pm."
    assert instant_answer("how long until 2:30 pm", en, now) == "23 hours and 45 minutes until 2:30 pm."
    assert instant_answer("what time will it be in 3 hours", en, now) == "It'll be 5:45 pm."
    assert instant_answer("what time will it be in an hour and a half", en, now) == "It'll be 4:15 pm."
    assert instant_answer("what's the time in 10 hours", en, now) == "It'll be 12:45 am tomorrow."
    assert instant_answer("how long until 13 pm", en, now) is None


def test_dates_ahead_and_weekdays_are_worked_out_instantly():
    import time
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    now = time.strptime("2026-10-06 14:45", "%Y-%m-%d %H:%M")
    assert instant_answer("what's the date in 2 weeks", en, now) == "It'll be Tuesday the 20th of October."
    assert instant_answer("what day will it be in ten days", en, now) == "It'll be Friday the 16th of October."
    assert instant_answer("what date is it 100 days from now", en, now) == "It'll be Thursday the 14th of January 2027."
    assert instant_answer("what day is the 25th of December", en, now) == "The 25th of December is a Friday."
    assert instant_answer("what day of the week is March 3rd", en, now) == "The 3rd of March 2027 is a Wednesday."
    assert instant_answer("what day was the 4th of July 1776", en, now) == "The 4th of July 1776 was a Thursday."
    assert instant_answer("what day does Christmas fall on", en, now) == "Christmas is on a Friday, the 25th of December."
    assert instant_answer("what day is the 30th of February", en, now) == "There's no 30th of February."
    assert instant_answer("what day is it", en, now) == "It's Tuesday the 6th of October."
    assert instant_answer("what day is Easter", en, now) == "Easter is on a Sunday, the 28th of March 2027."


def test_discounts_tips_and_bill_splits_are_instant():
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    assert instant_answer("what's 20% off £50", en) == "£10 off, so it's £40."
    assert instant_answer("what's twenty percent off forty dollars", en) == "8 dollars off, so it's 32 dollars."
    assert instant_answer("what's a 15% tip on £40", en) == "That adds £6, making £46 in total."
    assert instant_answer("how much is a 12.5% service charge on a £86.40 bill", en) == \
        "That adds £10.80, making £97.20 in total."
    assert instant_answer("split £60 between 4", en) == "That's £15 each."
    assert instant_answer("split the bill of 100 pounds between three people", en) == "That's 33.33 pounds each."
    assert instant_answer("divide 45 quid by 2", en) == "That's 22.50 pounds each."
    assert instant_answer("divide 100 by 4", en) is None  # plain division isn't a bill
    assert instant_answer("split £10 between 0", en) is None


def test_spelling_and_letter_counts_are_instant():
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    assert instant_answer("how do you spell necessary", en) == "Necessary: N, E, C, E, double S, A, R, Y."
    assert instant_answer("Alfred, how do you spell accommodation?", en) == \
        "Accommodation: A, double C, O, double M, O, D, A, T, I, O, N."
    assert instant_answer("how is Wednesday spelt", en) == "Wednesday: W, E, D, N, E, S, D, A, Y."
    assert instant_answer("what's the spelling of mother-in-law", en) == \
        "Mother-in-law: M, O, T, H, E, R, hyphen, I, N, hyphen, L, A, W."
    assert instant_answer("how many letters in banana", en) == "Banana has 6 letters."
    assert instant_answer("spell it", en) is None  # "it" means the last thing said: Claude
    assert instant_answer("how do you spell my name", en) is None


def test_a_voice_stopwatch_starts_laps_and_stops():
    import timers
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    timers.stopwatch.clear()
    assert instant_answer("what's the stopwatch at", en) == "There's no stopwatch running."
    assert instant_answer("Alfred, start a stopwatch please", en) == "Stopwatch started."
    timers.stopwatch["start"] -= 75  # 75 seconds later
    assert instant_answer("how long has the stopwatch been running", en) == "1 minute 15 seconds on the stopwatch."
    assert instant_answer("lap", en) == "Lap 1: 1 minute 15 seconds."
    timers.stopwatch["start"] -= 30
    assert instant_answer("lap", en) == "Lap 2: 30 seconds."
    assert instant_answer("stop the stopwatch", en) == "Stopped at 1 minute 45 seconds after 2 laps."
    assert not timers.stopwatch
    assert instant_answer("start a stopwatch and play music", en) is None


def test_days_since_and_ages_are_worked_out_instantly():
    import time
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    now = time.strptime("2026-10-06 14:45", "%Y-%m-%d %H:%M")
    assert instant_answer("how many days since the 1st of January", en, now) == "278 days since 1st January 2026."
    assert instant_answer("how many days has it been since Christmas", en, now) == "285 days since 25th December 2025."
    assert instant_answer("how many weeks since March 3rd 2025", en, now) == "83 weeks and 1 day since 3rd March 2025."
    assert instant_answer("how old is someone born in 1990", en, now) == "They'd be 35 or 36, depending on their birthday."
    assert instant_answer("how old is someone born on the 20th of December 1990", en, now) == "They'd be 35 today."
    assert instant_answer("how old is someone born on 1st October 1990", en, now) == "They'd be 36 today."
    assert instant_answer("how many days since my birthday", en, now) is None  # Claude may know it
    assert instant_answer("how old is someone born in 2030", en, now) is None


def test_leap_years_month_lengths_and_week_numbers_are_instant():
    import time
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    now = time.strptime("2026-10-06 14:45", "%Y-%m-%d %H:%M")
    assert instant_answer("is 2028 a leap year", en, now) == "2028 is a leap year."
    assert instant_answer("is it a leap year?", en, now) == "2026 isn't a leap year."
    assert instant_answer("is next year a leap year", en, now) == "Next year, 2027, isn't a leap year."
    assert instant_answer("how many days in February", en, now) == "February 2026 has 28 days."
    assert instant_answer("how many days are there in February 2028", en, now) == "February 2028 has 29 days."
    assert instant_answer("how many days in this month", en, now) == "October has 31 days."
    assert instant_answer("how many days left in the year", en, now) == "86 days left in the year, not counting today."
    assert instant_answer("how many weeks left in the year", en, now) == "12 weeks and 2 days left in the year, not counting today."
    assert instant_answer("what week number is it", en, now) == "It's week 41 of 2026."
    assert instant_answer("what day of the year is it", en, now) == "Today is day 279 of 365."
    assert instant_answer("how many days in my holiday", en, now) is None


def test_halves_primes_factorials_and_rounding_are_instant():
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    assert instant_answer("what is half of 90", en) == "That's 45."
    assert instant_answer("three quarters of 200", en) == "That's 150."
    assert instant_answer("Alfred, what's twice 12?", en) == "That's 24."
    assert instant_answer("is 97 a prime number", en) == "Yes, 97 is a prime number."
    assert instant_answer("is 91 prime", en) == "No, 91 isn't prime. It's 7 times 13."
    assert instant_answer("what's 7 factorial", en) == "That's 5,040."
    assert instant_answer("round 3.14159 to 2 decimal places", en) == "That's 3.14."
    assert instant_answer("round 1234 to the nearest hundred", en) == "That's 1,200."
    assert instant_answer("round 4.2 up", en) == "That's 5."
    assert instant_answer("half of my dinner", en) is None
    assert instant_answer("factorial of 25", en) is None  # too long to say: Claude explains


def test_time_differences_between_cities_are_instant(monkeypatch):
    import brain
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    offsets = {"london": 1, "tokyo": 9, "new york": -4, "paris": 2}
    monkeypatch.setattr(brain, "_offset_hours", lambda where: (0, "here") if where is None else
                        ((offsets[where.lower()], where.title()) if where.lower() in offsets else None))
    assert instant_answer("what's the time difference between London and Tokyo", en) == "Tokyo is 8 hours ahead of London."
    assert instant_answer("time difference between London and New York", en) == "New York is 5 hours behind London."
    assert instant_answer("how many hours ahead is Paris of London", en) == "Paris is 1 hour ahead of London."
    assert instant_answer("how far behind is New York", en) == "New York is 4 hours behind right now."
    assert instant_answer("time difference between London and Atlantis", en) is None


def test_dates_of_weekdays_and_yesterday_are_instant():
    import time
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    now = time.strptime("2026-10-06 14:45", "%Y-%m-%d %H:%M")  # a Tuesday
    assert instant_answer("what's the date next Friday", en, now) == "Friday is the 9th of October."
    assert instant_answer("what's the date on Tuesday", en, now) == "Tuesday is the 13th of October."
    assert instant_answer("when is Friday after next", en, now) == "Friday is the 16th of October."
    assert instant_answer("what was the date last Friday", en, now) == "Last Friday was the 2nd of October."
    assert instant_answer("what was the date on Friday", en, now) == "Last Friday was the 2nd of October."
    assert instant_answer("what was the date yesterday", en, now) == "Yesterday was Monday the 5th of October."
    assert instant_answer("when is my dentist", en, now) is None


def test_clock_formats_and_averages_are_instant():
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    assert instant_answer("what's 15:45 in 12 hour time", en) == "That's 3:45 pm."
    assert instant_answer("what is 3:45 pm in 24 hour time", en) == "That's 15:45."
    assert instant_answer("what's 12 am in 24 hour time", en) == "That's 00:00."
    assert instant_answer("what's 25:00 in 12 hour time", en) is None
    assert instant_answer("what's the average of 4, 8 and 12", en) == "The average is 8."
    assert instant_answer("what's the mean of ten, twenty and thirty", en) == "The average is 20."
    assert instant_answer("average of 1,000 and 2,000", en) == "The average is 1,500."
    assert instant_answer("what's the average of my scores", en) is None


def test_roman_numerals_and_binary_are_instant():
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    assert instant_answer("what's 1984 in roman numerals", en) == "1,984 is M, C, M, L, X, X, X, I, V."
    assert instant_answer("what is XIV in numbers", en) == "XIV is 14."
    assert instant_answer("what number is MMXXVI", en) == "MMXXVI is 2,026."
    assert instant_answer("what number is IIII", en) is None  # not a proper numeral
    assert instant_answer("what is MIX", en) is None  # could be the word "mix"
    assert instant_answer("what's 10 in binary", en) == "10 in binary is 1 0 1 0."
    assert instant_answer("what's 255 in hex", en) == "255 in hex is F F."
    assert instant_answer("what's 5000 in roman numerals", en) is None


def test_repeat_after_me_and_counting_are_instant():
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    assert instant_answer("repeat after me the quick brown fox", en) == "the quick brown fox"
    assert instant_answer("Alfred, repeat after me: what time is it?", en) == "what time is it?"
    assert instant_answer("count to five", en) == "1, 2, 3, 4, 5."
    assert instant_answer("count down from 5", en) == "5, 4, 3, 2, 1. Lift off!"
    assert instant_answer("count from 3 to 7", en) == "3, 4, 5, 6, 7."
    assert instant_answer("count down from 5 to 1", en) == "5, 4, 3, 2, 1."
    assert instant_answer("count to 100", en) is None
    assert instant_answer("count the words in this", en) is None


def test_countdowns_in_weeks_working_days_and_to_midnight_are_instant():
    import time

    from brain import instant_answer
    now = time.strptime("2026-10-16 09:00", "%Y-%m-%d %H:%M")  # a Friday
    en = Settings(speech_lang="en-GB")
    assert instant_answer("how many weeks until Christmas?", en, now) == "10 weeks until Christmas, on Friday the 25th of December."
    assert instant_answer("how many weeks until halloween?", en, now) == (
        "2 weeks and 1 day until Halloween, on Saturday the 31st of October.")
    assert instant_answer("Alfred, how many working days until Christmas?", en, now) == (
        "49 working days before Christmas, not counting today or bank holidays.")
    assert instant_answer("how many working days until Friday?", en, now) == (
        "4 working days before Friday, not counting today or bank holidays.")
    assert instant_answer("how many days until Monday?", en, now) == "3 days until Monday, the 19th of October."
    assert instant_answer("how many days until Friday?", en, now) == "7 days until Friday, the 23rd of October."
    assert instant_answer("how many days until the 30th of October?", en, now) == "14 days until Friday, the 30th of October."
    assert instant_answer("how many days until Christmas?", en, now) == (
        "70 days until Christmas, on Friday the 25th of December.")  # unchanged
    assert instant_answer("how long until midnight?", en, now) == "15 hours until midnight."
    assert instant_answer("how many hours until noon?", en, now) == "3 hours until noon."
    assert instant_answer("what's 3 hours 20 minutes in minutes?", en, now) == "That's 200 minutes."
    assert instant_answer("how long until my birthday?", en, now) is None  # Claude knows (or asks)
    assert instant_answer("how many days until the 30th of February?", en, now) is None


def test_alphabet_positions_are_instant():
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    assert instant_answer("what letter comes after G?", en) == "H comes after G."
    assert instant_answer("what letter is before m", en) == "L comes before M."
    assert instant_answer("what comes after Z?", en) == "Nothing, Z is the last letter of the alphabet."
    assert instant_answer("Alfred, what's the 5th letter of the alphabet?", en) == "The 5th letter is E."
    assert instant_answer("what's the 30th letter of the alphabet?", en) == "The alphabet only has 26 letters."
    assert instant_answer("what number letter is K?", en) == "K is the 11th letter of the alphabet."
    assert instant_answer("where does R come in the alphabet?", en) == "R is the 18th letter of the alphabet."
    assert instant_answer("what comes after the weekend?", en) is None


def test_relative_days_month_year_and_weekend_are_instant():
    import time

    from brain import instant_answer
    now = time.strptime("2026-10-16 09:00", "%Y-%m-%d %H:%M")  # a Friday
    en = Settings(speech_lang="en-GB")
    assert instant_answer("what's the day after tomorrow?", en, now) == "The day after tomorrow is Sunday the 18th of October."
    assert instant_answer("what was the date the day before yesterday?", en, now) == (
        "The day before yesterday was Wednesday the 14th of October.")
    assert instant_answer("what day was it 3 days ago?", en, now) == "3 days ago was Tuesday the 13th of October."
    assert instant_answer("what was the date a week ago?", en, now) == "A week ago was Friday the 9th of October."
    assert instant_answer("Alfred, what month is it?", en, now) == "It's October 2026."
    assert instant_answer("what year is it?", en, now) == "It's 2026."
    assert instant_answer("is it the weekend?", en, now) == "Not yet, it's Friday. The weekend starts tomorrow."
    assert instant_answer("is it the weekend?", en, time.strptime("2026-10-17 09:00", "%Y-%m-%d %H:%M")) == "Yes, it's Saturday."
    assert instant_answer("is it a weekday?", en, now) == "Yes, it's Friday."
    assert instant_answer("what's the last day of the month?", en, now) == "The last day of October is Saturday the 31st."
    assert instant_answer("what is the first day of next month?", en, now) == "The first day of November is Sunday the 1st."


def test_percentages_odd_even_roots_and_remainders_are_instant():
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    assert instant_answer("what percentage is 30 of 120?", en) == "30 is 25% of 120."
    assert instant_answer("what's 50 as a percentage of 200?", en) == "50 is 25% of 200."
    assert instant_answer("increase 80 by 10%", en) == "That's 88."
    assert instant_answer("decrease 250 by 20 percent", en) == "That's 200."
    assert instant_answer("is 12 even?", en) == "Yes, 12 is even."
    assert instant_answer("Alfred, is 7 even?", en) == "No, 7 is odd."
    assert instant_answer("what's the cube root of 27?", en) == "The cube root of 27 is 3."
    assert instant_answer("what's the square of 12?", en) == "12 squared is 144."
    assert instant_answer("how many times does 7 go into 50?", en) == "7 times, with 1 left over."
    assert instant_answer("how many times does 5 go into 20?", en) == "4 times exactly."
    assert instant_answer("what's the remainder of 17 divided by 5?", en) == "The remainder is 2. 17 divided by 5 is 3 remainder 2."


def test_heights_and_weights_the_british_way_are_instant():
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    assert instant_answer("what's 5 feet 10 in cm?", en) == "5 foot 10 is 178 cm, or 1.78 metres."
    assert instant_answer("what's five foot ten in centimetres?", en) == "5 foot 10 is 178 cm, or 1.78 metres."
    assert instant_answer("what is 6 foot in cm?", en) == "6 foot is 183 cm, or 1.83 metres."
    assert instant_answer("how tall is 180 cm in feet?", en) == "180 cm is 5 foot 11."
    assert instant_answer("Alfred, what's 70 kg in stone?", en) == "70 kg is 11 stone."
    assert instant_answer("what's 85 kilos in stone and pounds?", en) == "85 kg is 13 stone 5 pounds."
    assert instant_answer("what's 30 mph in km/h?", en) == "30 mph is about 48.3 km/h."


def test_word_tools_are_instant():
    from brain import instant_answer
    s = SimpleNamespace(speech_lang="en-GB")
    assert instant_answer("spell banana backwards", s) == "Banana backwards is A, N, A, N, A, B."
    assert instant_answer("what's hello backwards?", s) == "Hello backwards is O, double L, E, H."
    assert instant_answer("spell it backwards", s) is None
    assert instant_answer("Alfred, how many vowels in banana?", s) == "Banana has 3 vowels."
    assert instant_answer("how many consonants are there in strength", s) == "Strength has 7 consonants."
    assert instant_answer("is Racecar a palindrome", s) == "Yes, racecar reads the same backwards."
    assert instant_answer("is hello a palindrome?", s) == "No, hello does not read the same backwards."
    assert instant_answer("what's the first letter of Tuesday", s) == "The first letter of Tuesday is T."
    assert instant_answer("what is the last letter in apple", s) == "The last letter of apple is E."


def test_phonetic_spelling_and_anagrams_are_instant():
    from brain import instant_answer
    s = SimpleNamespace(speech_lang="en-GB")
    assert instant_answer("spell Smith phonetically", s) == "Smith: Sierra, Mike, India, Tango, Hotel."
    assert instant_answer("Alfred, how do you spell Thato in the phonetic alphabet?", s) == "Thato: Tango, Hotel, Alpha, Tango, Oscar."
    assert instant_answer("spell it phonetically", s) is None
    assert instant_answer("what's B in the NATO alphabet?", s) == "B is Bravo."
    assert instant_answer("are listen and silent anagrams?", s) == "Yes, listen and silent are anagrams."
    assert instant_answer("is listen an anagram of silent", s) == "Yes, listen and silent are anagrams."
    assert instant_answer("are cat and dog anagrams", s) == "No, cat and dog are not anagrams."
    assert instant_answer("are you and me free tonight", s) is None


def test_moveable_days_like_easter_are_instant():
    import time
    from brain import _easter, instant_answer
    s, now = SimpleNamespace(speech_lang="en-GB"), time.strptime("2026-10-16 09:00", "%Y-%m-%d %H:%M")
    assert [_easter(y).isoformat() for y in (2024, 2025, 2026, 2027)] == ["2024-03-31", "2025-04-20", "2026-04-05", "2027-03-28"]
    assert instant_answer("when is Easter", s, now) == "Easter is on Sunday the 28th of March 2027."
    assert instant_answer("when's Good Friday?", s, now) == "Good Friday is on Friday the 26th of March 2027."
    assert instant_answer("what date is pancake day", s, now) == "Pancake Day is on Tuesday the 9th of February 2027."
    assert instant_answer("when is mother's day", s, now) == "Mother's Day is on Sunday the 7th of March 2027."
    assert instant_answer("when is father's day", s, now) == "Father's Day is on Sunday the 20th of June 2027."
    assert instant_answer("when is Christmas", s, now) == "Christmas is on Friday the 25th of December."
    assert instant_answer("when is easter this year", s, now) == "Easter was on Sunday the 5th of April."
    assert instant_answer("how many days until easter", s, now) == "163 days until Easter, on Sunday the 28th of March 2027."
    assert instant_answer("what day is christmas 2030", s, now) == "Christmas 2030 is on a Wednesday, the 25th of December."
    assert instant_answer("when is my dentist appointment", s, now) is None


def test_fractions_decimals_and_percentages_are_instant():
    from brain import instant_answer
    s = SimpleNamespace(speech_lang="en-GB")
    assert instant_answer("what's 3/4 as a percentage", s) == "3/4 is 75%."
    assert instant_answer("what's 0.25 as a fraction?", s) == "0.25 is a quarter (1/4)."
    assert instant_answer("what's 1/3 as a decimal", s) == "1/3 is about 0.333 as a decimal."
    assert instant_answer("what is 75% as a fraction", s) == "75% is three quarters (3/4)."
    assert instant_answer("what's 40% as a decimal", s) == "40% is 0.4 as a decimal."
    assert instant_answer("what's a third as a percentage", s) == "A third is about 33.3%."
    assert instant_answer("what's three quarters as a decimal", s) == "Three quarters is 0.75 as a decimal."
    assert instant_answer("what's 12.5% as a fraction", s) == "12.5% is an eighth (1/8)."
    assert instant_answer("simplify 6/8", s) == "6/8 simplifies to 3/4."
    assert instant_answer("simplify 3/7", s) == "3/7 is already as simple as it goes."
    assert instant_answer("what's 15% of 80", s) == "That's 12."


def test_gas_marks_and_adding_a_percentage_are_instant():
    from brain import instant_answer
    s = SimpleNamespace(speech_lang="en-GB")
    assert instant_answer("what's gas mark 6 in celsius", s) == "Gas mark 6 is 200 degrees Celsius, or 180 in a fan oven."
    assert instant_answer("gas mark 4 in fahrenheit", s) == "Gas mark 4 is about 350 degrees Fahrenheit."
    assert instant_answer("what's 180 c in gas mark", s) == "180 Celsius is about gas mark 4."
    assert instant_answer("what is 160 fan in gas mark", s) == "160 Celsius fan is about gas mark 4."
    assert instant_answer("what's 350 fahrenheit in gas mark", s) == "350 Fahrenheit is about gas mark 4."
    assert instant_answer("what's 50 plus 10%", s) == "That's 55."
    assert instant_answer("what's 80 minus 25%", s) == "That's 60."
    assert instant_answer("what's 15% of 80", s) == "That's 12."


def test_times_before_and_after_and_adding_durations_are_instant():
    import time
    from brain import instant_answer
    s, now = SimpleNamespace(speech_lang="en-GB"), time.strptime("2026-10-16 09:00", "%Y-%m-%d %H:%M")
    assert instant_answer("what's 4 hours before 2 pm", s, now) == "That's 10 am."
    assert instant_answer("what's 9 am plus 8 hours", s, now) == "That's 5 pm."
    assert instant_answer("what time is 45 minutes after 10:50", s, now) == "That's 11:35 am."
    assert instant_answer("what time is an hour and a half after 9 am", s, now) == "That's 10:30 am."
    assert instant_answer("what's 3 hours after 11 pm", s, now) == "That's 2 am the next day."
    assert instant_answer("what is 2 hours before midnight", s, now) == "That's 10 pm."
    assert instant_answer("what time was it 3 hours ago", s, now) == "It was 6 am."
    assert instant_answer("what time was it 10 hours ago", s, now) == "It was 11 pm yesterday."
    assert instant_answer("what's 2 hours 30 minutes plus 45 minutes", s, now) == "That's 3 hours and 15 minutes."
    assert instant_answer("what's 2 hours minus 45 minutes", s, now) == "That's 1 hour and 15 minutes."
    assert instant_answer("what's 1 hour 20 in minutes", s, now) == "That's 80 minutes."
    assert instant_answer("what time will it be in 3 hours", s, now) == "It'll be midday."


def test_numbers_in_words_comparisons_and_millions_are_instant():
    from brain import instant_answer
    s = SimpleNamespace(speech_lang="en-GB")
    assert instant_answer("how do you say 1234 in words", s) == "1234 is one thousand, two hundred and thirty-four."
    assert instant_answer("what's 2050 in words", s) == "2050 is two thousand and fifty."
    assert instant_answer("write 1000005 out", s) == "1000005 is one million and five."
    assert instant_answer("which is bigger 3/4 or 2/3", s) == "3/4 is bigger."
    assert instant_answer("which is smaller, 0.3 or 0.25", s) == "0.25 is smaller."
    assert instant_answer("is 0.5 more than 0.45", s) == "Yes, 0.5 is more than 0.45."
    assert instant_answer("is 3 bigger than 7", s) == "No, 3 is less than 7."
    assert instant_answer("what's the next prime after 13", s) == "The next prime after 13 is 17."
    assert instant_answer("how many zeros in a billion", s) == "A billion has 9 zeros: 1,000,000,000."
    assert instant_answer("what's 1 million divided by 12", s) == "That's 83,333.3333."
    assert instant_answer("what's 2.5 million times 2", s) == "That's 5,000,000."


def test_clocks_seasons_and_nth_weekdays_are_instant():
    import time
    from brain import instant_answer
    s, now = SimpleNamespace(speech_lang="en-GB"), time.strptime("2026-10-16 09:00", "%Y-%m-%d %H:%M")
    assert instant_answer("when do the clocks go back", s, now) == "The clocks go back an hour on Sunday the 25th of October, at 2 am."
    assert instant_answer("when do the clocks go forward", s, now) == "The clocks go forward an hour on Sunday the 28th of March 2027, at 1 am."
    assert instant_answer("what season is it", s, now) == "It's autumn."
    assert instant_answer("what quarter is it", s, now) == "It's Q4, quarter 4 of 2026."
    assert instant_answer("what's the 100th day of the year", s, now) == "Day 100 of 2026 is Friday the 10th of April."
    assert instant_answer("what's the first Monday in December", s, now) == "The first Monday in December is the 7th."
    assert instant_answer("when is the second Tuesday in March", s, now) == "The second Tuesday in March 2027 is the 9th."
    assert instant_answer("how many Fridays are left this year", s, now) == "There are 10 Fridays left this year, not counting today."


def test_journeys_pace_and_powers_are_instant():
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    assert instant_answer("how long does it take to drive 100 miles at 50 mph", en) == "At 50 mph, 100 miles takes 2 hours."
    assert instant_answer("how long will it take to walk 5 km at 4 km/h", en) == "At 4 km/h, 5 km takes 1 hour and 15 minutes."
    assert instant_answer("Alfred, how long does it take to cycle twenty miles at ten miles per hour?", en) == "At 10 mph, 20 miles takes 2 hours."
    assert instant_answer("if I drive 120 miles in 2 hours how fast am I going", en) == "That's 60 mph."
    assert instant_answer("I ran 10k in 50 minutes, what's my average speed", en) == "That's 12 km/h."
    assert instant_answer("what speed is 30 miles in 45 minutes", en) == "That's 40 mph."
    assert instant_answer("how far can I drive in 3 hours at 60 mph", en) == "In 3 hours at 60 mph, you'd cover 180 miles."
    assert instant_answer("what's my pace if I run 5k in 25 minutes", en) == "That's 5 minutes per km, or 8 minutes 3 seconds per mile."
    assert instant_answer("what's 3 to the 4th", en) == "That's 81."
    assert instant_answer("what's 9 to the power 2", en) == "That's 81."
    assert instant_answer("how fast is a cheetah", en) is None  # facts go to Claude
    assert instant_answer("how long does it take", en) is None


def test_clock_in_another_zone_and_between_clocks_are_instant():
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    # Dubai, Tokyo and Delhi have no summer time, so these hold all year
    assert instant_answer("if it's 3 pm in Dubai what time is it in Tokyo", en) == "When it's 3 pm in Dubai, it's 8 pm in Tokyo."
    assert instant_answer("what's 9 pm Tokyo time in Dubai", en) == "When it's 9 pm in Tokyo, it's 4 pm in Dubai."
    assert instant_answer("what's 10 am Dubai time in Delhi", en) == "When it's 10 am in Dubai, it's 11:30 am in Delhi."
    assert instant_answer("when it's 11 pm in Dubai, what time is it in Tokyo?", en) == "When it's 11 pm in Dubai, it's 4 am the next day in Tokyo."
    assert instant_answer("how many hours between 9 am and 5 pm", en) == "From 9 am to 5 pm is 8 hours."
    assert instant_answer("how long is it from 9:30 to 17:15", en) == "From 9:30 am to 5:15 pm is 7 hours and 45 minutes."
    assert instant_answer("how long from 10 pm to 6 am", en) == "From 10 pm to 6 am is 8 hours."
    assert instant_answer("what's 5 pm in Narnia", en) is None  # unknown places go to Claude


def test_days_between_dates_and_dates_from_dates_are_instant():
    import time
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    now = time.struct_time((2026, 10, 16, 9, 0, 0, 4, 289, 0))  # Friday the 16th of October 2026
    ask = lambda q: instant_answer(q, en, now=now)
    assert ask("how many days between the 1st of March and the 25th of December") == "From Sunday the 1st of March to Friday the 25th of December is 299 days."
    assert ask("how many days from today to the 1st of January") == "From Friday the 16th of October to Friday the 1st of January 2027 is 77 days."
    assert ask("how many weeks between 1 March and 1 June") == "That's 13 weeks and 1 day."
    assert ask("how many nights from the 20th of December to the 2nd of January") == "From Sunday the 20th of December to Saturday the 2nd of January 2027 is 13 nights."
    assert ask("what date is 6 weeks from the 1st of December") == "That's Tuesday the 12th of January 2027."
    assert ask("what's 2 weeks before Christmas") == "That's Friday the 11th of December."
    assert ask("what's 100 days from today") == "That's Sunday the 24th of January 2027."
    assert ask("how many weekends until Christmas") == "There are 10 weekends before Friday the 25th of December."
    assert ask("how many Fridays until the 1st of December") == "There are 6 Fridays before Tuesday the 1st of December."
    assert ask("how old will I be in 2030 if I was born in 1990") == "You'll turn 40 in 2030."
    assert ask("how many days between now and then") is None


def test_vat_percentage_change_interest_and_pay_are_instant():
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    assert instant_answer("what's VAT on £100", en) == "VAT at 20% on £100 is £20, making £120."
    assert instant_answer("add VAT to £120", en) == "£120 plus VAT is £144."
    assert instant_answer("take VAT off £120", en) == "£120 with VAT is £100 before VAT, so the VAT is £20."
    assert instant_answer("how much VAT is in £60", en) == "£60 with VAT is £50 before VAT, so the VAT is £10."
    assert instant_answer("what's the percentage change from 50 to 75", en) == "From 50 to 75 is a 50% increase."
    assert instant_answer("what's the percentage decrease from 80 to 60", en) == "From 80 to 60 is a 25% decrease."
    assert instant_answer("what's the difference between 75 and 120", en) == "The difference is 45."
    assert instant_answer("what's £500 plus 20%", en) == "£500 plus 20% is £600."
    assert instant_answer("how much is 5% interest on £1000 for 3 years", en) == \
        "After 3 years at 5% a year, £1,000 grows to £1,157.63, so £157.63 in interest (paid yearly)."
    assert instant_answer("what is the hourly rate for £30000 a year", en) == "£30,000 a year is about £15.38 an hour, at 37.5 hours a week."
    assert instant_answer("what's £12 an hour a year", en) == "£12 an hour is £23,400 a year, at 37.5 hours a week."
    assert instant_answer("if I earn £12 an hour how much is 37.5 hours", en) == "37.5 hours at £12 an hour is £450."
    assert instant_answer("what's 50 plus 10%", en) == "That's 55."  # a plain sum stays a sum
    assert instant_answer("what's £120", en) is None


def test_bmi_roast_times_and_recipe_scaling_are_instant():
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    assert instant_answer("what's my BMI if I'm 70 kg and 175 cm", en) == "That's a BMI of 22.9, which is in the healthy range (18.5 to 24.9)."
    assert instant_answer("what's my BMI if I am 11 stone 7 pounds and 5 foot 9", en) == "That's a BMI of 23.8, which is in the healthy range (18.5 to 24.9)."
    assert instant_answer("work out my BMI 90 kg 1.8 m", en) == "That's a BMI of 27.8, which is in the overweight range (25 to 29.9)."
    assert instant_answer("how long do I roast a 1.5 kg chicken", en) == (
        "Roast it for about 1 hour and 20 minutes at 190 C (170 fan, gas mark 5), until the juices run clear. "
        "That's 20 minutes per 500 grams plus 20.")
    assert instant_answer("how long should I roast a 1 kg beef joint", en).startswith("Roast it for about 1 hour and 5 minutes for medium")
    assert instant_answer("double 250 g", en) == "That's 500 g."
    assert instant_answer("halve 300 ml", en) == "That's 150 ml."
    assert instant_answer("double 250", en) == "That's 500."
    assert instant_answer("what's my BMI", en) is None  # needs your height and weight: Claude asks


def test_fillers_and_stutters_mid_sentence_still_get_instant_answers():
    import time
    from brain import instant_answer, tidy_request
    en = Settings(speech_lang="en-GB")
    now = time.struct_time((2026, 10, 16, 9, 0, 0, 4, 289, 0))
    assert instant_answer("uh what's the uh time", en, now=now) == "It's 9:00 am."
    assert instant_answer("what's what's the time", en, now=now) == "It's 9:00 am."
    assert instant_answer("what is the the date", en, now=now) == "It's Friday the 16th of October."
    assert instant_answer("what's twelve times, uh, seven", en) == "That's 84."
    assert instant_answer("how many days until uh Christmas", en, now=now) == "70 days until Christmas, on Friday the 25th of December."
    assert instant_answer("what time is it now then", en, now=now) == "It's 9:00 am."
    assert tidy_request("um, could you tell me what's the, er, date please?") == "what's the date?"
    assert instant_answer("spell aardvark", en) == "Aardvark: double A, R, D, V, A, R, K."  # letters inside a word are left alone


def test_number_lists_factors_and_bases_are_instant():
    from brain import instant_answer
    s = Settings(speech_lang="en-GB")
    assert instant_answer("what's the median of 3, 9, 1 and 4", s) == "The median is 3.5."
    assert instant_answer("what's the sum of 4, 5 and 6", s) == "That adds up to 15."
    assert instant_answer("add up 4, 5 and 6", s) == "That adds up to 15."
    assert instant_answer("what's the biggest of 4, 9 and 2", s) == "The biggest is 9."
    assert instant_answer("sort 5, 2, 9 from biggest to smallest", s) == "In order: 9, 5, 2."
    assert instant_answer("what's the mode of 2, 3, 3, 5", s) == "The mode is 3, appearing twice."
    assert instant_answer("what's the range of 2, 8, 5", s) == "The range is 6, from 2 to 8."
    assert instant_answer("what are the factors of 12", s) == "The factors of 12 are 1, 2, 3, 4, 6 and 12."
    assert instant_answer("what's the lowest common multiple of 4 and 6", s) == "The lowest common multiple is 12."
    assert instant_answer("what's the highest common factor of 12 and 18", s) == "The highest common factor is 6."
    assert instant_answer("convert hex ff to decimal", s) == "Hex FF is 255."
    assert instant_answer("what's 1010 from binary", s) == "Binary 1010 is 10."
    assert instant_answer("what's 255 in binary", s) == "255 in binary is 1 1 1 1 1 1 1 1."
    assert instant_answer("what's the average of 3, 5 and 10", s) == "The average is 6."


def test_sleep_cycle_times_are_instant():
    import time
    from brain import instant_answer
    s = Settings(speech_lang="en-GB")
    now = time.struct_time((2026, 10, 16, 22, 0, 0, 4, 289, 0))
    assert instant_answer("if I go to bed at 11 when should I wake up", s, now=now) == (
        "Try waking at 8:15 am for six full sleep cycles, or 6:45 am for five. That allows 15 minutes to fall asleep.")
    assert instant_answer("if I go to bed now what time should I wake up", s, now=now).startswith("Try waking at 7:15 am")
    assert instant_answer("what time should I go to bed to wake up at 6:30", s, now=now) == (
        "Go to bed at 9:15 pm for six full sleep cycles, or 10:45 pm for five. That allows 15 minutes to fall asleep.")


def test_science_maths_billions_and_cup_weights_are_instant():
    from brain import instant_answer
    s = Settings(speech_lang="en-GB")
    assert instant_answer("what's pi", s) == "Pi is about 3.14159."
    assert instant_answer("what's sin 30", s) == "The sine of 30 degrees is 0.5."
    assert instant_answer("what's tan 90", s) == "The tangent of 90 degrees is undefined."
    assert instant_answer("what's log base 2 of 8", s) == "Log base 2 of 8 is 3."
    assert instant_answer("what's the natural log of 10", s) == "The natural log of 10 is 2.3026."
    assert instant_answer("what's 17 mod 5", s) == "That's 2."
    assert instant_answer("what's 45 degrees in radians", s) == "45 degrees is 0.7854 radians."
    assert instant_answer("what's 3 times pi", s) == "That's 9.4248."
    assert instant_answer("what's 2 to the 10", s) == "That's 1,024."
    assert instant_answer("what's one billion divided by 1000", s) == "That's 1,000,000."
    assert instant_answer("how many zeros in a billion", s) == "A billion has 9 zeros: 1,000,000,000."
    assert instant_answer("how many grams in a cup of flour", s) == "1 cup of flour is about 125 grams."
    assert instant_answer("how many grams in half a cup of butter", s) == "Half a cup of butter is about 114 grams."
    assert instant_answer("how many cups is 300 grams of flour", s) == "300 grams of flour is about 2 and a half cups."


def test_money_sums_savings_and_years_are_instant():
    import time
    from brain import instant_answer
    s = Settings(speech_lang="en-GB")
    now = time.struct_time((2026, 10, 16, 9, 0, 0, 4, 289, 0))
    assert instant_answer("what's £3.50 times 4", s) == "That's £14."
    assert instant_answer("how much is 3 pounds 50 times 4", s) == "That's £14."
    assert instant_answer("what's 20% of £50", s) == "That's £10."
    assert instant_answer("what's £12 plus £7.50", s) == "That's £19.50."
    assert instant_answer("what's £60 split between 4", s) == "That's £15 each."
    assert instant_answer("if I save £50 a week how much will I have in a year", s) == "That's £2,600 over a year."
    assert instant_answer("how much is £10 a day for a month", s) == "That's £300 over a month."
    assert instant_answer("how long will it take to save £1000 at £50 a week", s) == "20 weeks, about 4.6 months."
    assert instant_answer("how long ago was 1990", s, now=now) == "1990 was 36 years ago."
    assert instant_answer("what year will it be in 15 years", s, now=now) == "It'll be 2041."
    assert instant_answer("what century is it", s, now=now) == "It's the 21st century."
    assert instant_answer("what decade was 1985", s, now=now) == "That was the 1980s."
    assert instant_answer("what's 50 plus 10%", s) == "That's 55."


def test_spoken_clocks_bare_hours_days_and_journeys_are_instant():
    import time
    from brain import instant_answer, spoken_clocks
    s = Settings(speech_lang="en-GB")
    now = time.struct_time((2026, 10, 16, 9, 0, 0, 4, 289, 0))  # Friday, 9 am
    assert spoken_clocks("how long till half past five") == "how long till 5:30"
    assert spoken_clocks("meet at quarter to 1") == "meet at 12:45"
    assert spoken_clocks("it's twenty five to 7") == "it's 6:35"
    assert spoken_clocks("count from five to ten") == "count from five to ten"
    assert spoken_clocks("set a timer for 10 to 15 minutes") == "set a timer for 10 to 15 minutes"
    assert instant_answer("how long until 6", s, now=now) == "9 hours until 6 pm."
    assert instant_answer("how many minutes until quarter past 10", s, now=now) == "75 minutes until 10:15 am, that's 1 hour and 15 minutes."
    assert instant_answer("what's quarter to 6 in 24 hour time", s) == "That's 05:45 in the morning, or 17:45 in the evening."
    assert instant_answer("is it Friday", s, now=now) == "Yes, it's Friday."
    assert instant_answer("is today Monday", s, now=now) == "No, it's Friday."
    assert instant_answer("is it the evening", s, now=now) == "No, it's 9 am, so it's the morning."
    assert instant_answer("what time do I need to leave to arrive at 9 if it takes 40 minutes", s, now=now) == "Leave by 8:20."
    assert instant_answer("if I leave at half past 7 and it takes 20 minutes what time will I get there", s, now=now) == (
        "You'll arrive at 7:50.")
    assert instant_answer("count from five to ten", s, now=now) == "5, 6, 7, 8, 9, 10."


def test_shopping_checks_weekday_and_later_reminders_are_instant(tmp_path):
    import datetime as dt
    import reminders
    from brain import instant_answer
    en = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    assert instant_answer("add bread to my shopping list", en) == "Added bread. 1 item on the list."
    assert instant_answer("put bananas on the shopping list", en) == "Added bananas. 2 items on the list."
    assert instant_answer("are bananas on the shopping list", en) == "Yes, bananas are on the list."
    assert instant_answer("what's on my list", en) is None  # could be the to-do list: Claude decides
    assert instant_answer("is milk on the shopping list", en) == "No, milk isn't on the list."
    assert instant_answer("have I got bread on my shopping list", en) == "Yes, bread is on the list."
    assert instant_answer("how many things on my shopping list", en) == "There are 2 items on the list."
    assert instant_answer("clear the shopping list", en).endswith("Say \"undo that\" if you didn't mean it.")  # undoable for 10 minutes
    assert instant_answer("when is my next reminder", en) == "No reminders are set."
    said = instant_answer("remind me on Friday at 9 am to pay rent", en)
    assert said.startswith("I'll remind you ") and said.endswith("at 09:00: pay rent.")
    said = instant_answer("remind me in 2 days to renew the car tax", en)
    assert said.endswith(": renew the car tax.")
    found = {r["text"]: reminders.parse_when(r["at"]) for r in reminders.load(en)}
    assert found["pay rent"].weekday() == 4 and found["pay rent"].hour == 9
    assert found["pay rent"] > dt.datetime.now() and found["pay rent"] - dt.datetime.now() <= dt.timedelta(days=7)
    assert (found["renew the car tax"].date() - dt.date.today()).days == 2
    assert instant_answer("what's my next reminder", en).startswith("Your next reminder is ")
    assert instant_answer("remind me at 9 to call the bank", en) is None  # am or pm? Claude asks


def test_quick_facts_are_instant():
    from brain import instant_answer
    s = Settings(speech_lang="en-GB")
    assert instant_answer("how many sides has an octagon got", s) == "An octagon has 8 sides."
    assert instant_answer("what's a baker's dozen", s) == "A baker's dozen is 13."
    assert instant_answer("how many legs do spiders have", s) == "A spider has 8 legs."
    assert instant_answer("how many letters are there in the alphabet", s) == "There are 26 letters in the alphabet."
    assert instant_answer("how many weeks in a year", s) == "A year has 52 weeks and 1 day, or 2 days in a leap year."
    assert instant_answer("what's the boiling point of water", s) == "Water boils at 100 degrees Celsius, 212 Fahrenheit, at sea level."
    assert instant_answer("what's the plural of mouse", s) == "The plural of mouse is mice."
    assert instant_answer("what's the capital of France", s) == "The capital of France is Paris."
    assert instant_answer("what's the capital of the usa", s) == "The capital of the USA is Washington, D.C."
    assert instant_answer("what's Australia's capital", s) == "The capital of Australia is Canberra."


def test_opposites_and_other_words_are_instant():
    from brain import instant_answer
    s = Settings(speech_lang="en-GB")
    assert instant_answer("what's the opposite of hot", s) == "The opposite of hot is cold."
    assert instant_answer("what is the opposite of short", s) == "The opposite of short is tall or long."
    assert instant_answer("Alfred, what's an antonym for brave?", s) == "The opposite of brave is cowardly."
    assert instant_answer("what's another word for happy", s) == "Another word for happy is glad, cheerful or delighted."
    assert instant_answer("synonym for tired", s) == "Another word for tired is sleepy, worn out or exhausted."
    assert instant_answer("what's a word that means angry", s) == "Another word for angry is cross, annoyed or furious."
    assert instant_answer("what's the opposite of banana", s) is None


def test_conversions_are_rounded_and_said_in_full():
    from brain import instant_answer
    s = Settings(speech_lang="en-GB")
    assert instant_answer("how many pints in a litre", s) == "1 litre is about 1.76 pints."
    assert instant_answer("how many grams in an ounce", s) == "1 ounce is about 28.3 grams."
    assert instant_answer("what's 1 acre in square metres", s) == "1 acre is about 4,047 square metres."
    assert instant_answer("what's 1 inch in cm", s) == "1 inch is 2.54 cm."
    assert instant_answer("how many teaspoons in a tablespoon", s) == "1 tablespoon is 3 teaspoons."
    assert instant_answer("what's 100 f in celsius", s) == "100 degrees Fahrenheit is about 37.8 degrees Celsius."


def test_more_spoken_sums_are_instant():
    from brain import instant_answer
    s = Settings(speech_lang="en-GB")
    assert instant_answer("what's 2 to the power of 0.5", s) == "That's 1.4142."
    assert instant_answer("what's 12 point 5 times 4", s) == "That's 50."
    assert instant_answer("what's negative 5 plus 3", s) == "That's minus 2."
    assert instant_answer("what's minus 5 times 2", s) == "That's minus 10."
    assert instant_answer("what's 100 minus 15 percent", s) == "That's 85."
    assert instant_answer("what's 6 lots of 7", s) == "That's 42."
    assert instant_answer("what's 4 times ( 2", s) is None  # a sum he can't read goes to Claude


def test_minutes_until_days_old_and_fortnights():
    import datetime as dt
    from brain import instant_answer
    s = Settings(speech_lang="en-GB")
    now = dt.datetime(2026, 10, 16, 9, 0).timetuple()
    assert instant_answer("how many minutes until 3 pm", s, now) == "360 minutes until 3 pm, that's 6 hours."
    assert instant_answer("how many hours until tomorrow", s, now) == "15 hours until midnight."
    assert instant_answer("how long until 3 pm", s, now) == "6 hours until 3 pm."
    assert instant_answer("what's a fortnight from today", s, now) == "That's Friday the 30th of October."
    assert instant_answer("what's the date in a fortnight", s, now) == "It'll be Friday the 30th of October."
    assert instant_answer("how many days old am I if I was born on 1 May 1990", s, now) == "13,317 days old."
    assert instant_answer("how many weeks old is someone born on the 3rd of March 2026", s, now) == "32 weeks old, that's 227 days."
    assert instant_answer("what's 2 hours after 10 pm", s, now) == "That's midnight the next day."


def test_named_timers_hours_and_minutes_and_times_tables():
    import asyncio
    from brain import instant_answer
    import timers
    s = Settings(speech_lang="en-GB")

    async def run():
        timers.timers.clear()
        try:
            assert instant_answer("set a pasta timer for 10 minutes", s) == "The pasta timer is set for 10 minutes."
            assert instant_answer("set a timer for 5 minutes called eggs", s) == "The eggs timer is set for 5 minutes."
            assert instant_answer("how long left on the pasta timer", s) == "10 minutes left on the pasta timer."
            assert instant_answer("add 5 minutes to the pasta timer", s) == "The pasta timer now has 15 minutes left."
            assert instant_answer("take 2 minutes off the eggs timer", s) == "The eggs timer now has 3 minutes left."
            assert instant_answer("how many timers do I have", s).startswith("2 timers are running.")
            assert instant_answer("cancel the eggs timer", s) == "Cancelled the eggs timer."
        finally:
            for t in list(timers.timers.values()):
                t.task and t.task.cancel()
            timers.timers.clear()
    asyncio.run(run())
    assert instant_answer("what's 200 minutes in hours", s) == "200 minutes is 3 hours and 20 minutes."
    assert instant_answer("how long is 100 minutes", s) == "100 minutes is 1 hour and 40 minutes."
    assert instant_answer("what's 2.75 hours in hours and minutes", s) == "2.75 hours is 2 hours and 45 minutes."
    assert instant_answer("what's 0.75 of an hour", s) == "That's 45 minutes."
    assert instant_answer("what's 7 eights", s) == "7 eights are 56."


def test_birthdays_by_voice_and_place_names(tmp_path):
    import datetime as dt
    from brain import instant_answer
    s = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    now = dt.datetime(2026, 10, 16, 9, 0).timetuple()
    assert instant_answer("whose birthday is next", s, now).startswith("I haven't got any birthdays saved yet.")
    assert instant_answer("my birthday is the 3rd of May", s, now) == "Got it, your birthday is the 3rd of May."
    assert instant_answer("Lebo's birthday is 12 April 1990", s, now) == "Got it, Lebo's birthday is the 12th of April."
    assert instant_answer("my sister Kgomotso's birthday is on October 16th", s, now) == "Got it, Kgomotso's birthday is the 16th of October."
    assert instant_answer("when's my birthday", s, now) == "Your birthday is Monday the 3rd of May, in 199 days."
    assert instant_answer("how many days until Lebo's birthday", s, now) == "Lebo's birthday is Monday the 12th of April, in 178 days, and they turn 37."
    assert instant_answer("when is Kgomotso's birthday", s, now) == "Kgomotso's birthday is today!"
    assert instant_answer("whose birthday is next", s, now).startswith("Next up: Kgomotso's today; then Lebo's")
    assert instant_answer("when is Bob's birthday", s, now) is None
    from brain import _place_name
    assert _place_name("la") == "LA" and _place_name("cape town") == "Cape Town" and _place_name("the uk") == "the UK"


def test_countdowns_by_voice(tmp_path):
    import datetime as dt
    from brain import instant_answer
    s = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    now = dt.datetime(2026, 10, 16, 9, 0).timetuple()
    assert instant_answer("what countdowns have I got", s, now).startswith("You haven't got any countdowns.")
    assert instant_answer("count down to my holiday on the 20th of December", s, now) == \
        "Counting down to your holiday: Sunday the 20th of December, in 65 days."
    assert instant_answer("start a countdown to the wedding on 5 June 2027", s, now) == \
        "Counting down to the wedding: Saturday the 5th of June 2027, in 232 days."
    assert instant_answer("how many days until my holiday", s, now) == "65 days until your holiday, on Sunday the 20th of December."
    assert instant_answer("how many weeks until the wedding", s, now) == "33 weeks and 1 day until the wedding, on Saturday the 5th of June 2027."
    assert instant_answer("how many sleeps until my holiday", s, now) == "65 sleeps until your holiday, on Sunday the 20th of December."
    assert instant_answer("what countdowns have I got", s, now) == "Coming up: holiday in 65 days; wedding in 232 days."
    assert instant_answer("cancel the countdown to the wedding", s, now) == "Cancelled the countdown to the wedding."
    assert instant_answer("how long until the wedding", s, now) is None
    assert instant_answer("how many days until christmas", s, now) == "70 days until Christmas, on Friday the 25th of December."
    assert instant_answer("what's another word for banana", s) is None
    assert instant_answer("what's the capital of Narnia", s) is None
    assert instant_answer("how many seconds in an hour", s) == "1 hour is 3,600 seconds."


def test_unit_conversions_are_instant():
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    assert instant_answer("What's 10 miles in km?", en) == "10 miles is about 16.1 km."
    assert instant_answer("how many grams in 3 ounces", en) == "3 ounces is about 85 grams."
    assert instant_answer("Alfred, what is 20 degrees in Fahrenheit", en) == "20 degrees Celsius is 68 degrees Fahrenheit."
    assert instant_answer("how many feet in a mile", en) == "1 mile is 5,280 feet."
    assert instant_answer("what is 75 kilos in stone", en) == "75 kg is 11 stone 11 pounds."
    assert instant_answer("what is 3 cups in grams", en) is None  # needs the ingredient: Claude asks
    assert instant_answer("what is 10 pounds in euros", en) is None  # money goes to Claude
    assert instant_answer("how many people in London", en) is None


def test_world_times_days_until_and_tomorrow_are_instant():
    import re
    import time
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    now = time.strptime("2026-10-06 21:07", "%Y-%m-%d %H:%M")
    assert re.fullmatch(r"It's \d{1,2}:\d\d [ap]m(?: tomorrow| yesterday)? in Tokyo\.",
                        instant_answer("What's the time in Tokyo?", en, now))
    assert instant_answer("what time is it in Narnia", en, now) is None  # Claude looks it up
    assert instant_answer("how many days until Christmas?", en, now) == \
        "80 days until Christmas, on Friday the 25th of December."
    assert instant_answer("how long till new year's eve", en, now) == \
        "86 days until New Year's Eve, on Thursday the 31st of December."
    assert instant_answer("how many days until Valentine's Day", en, now).startswith("131 days until Valentine's Day, on Sunday")
    assert instant_answer("how many days until my birthday", en, now) is None
    assert instant_answer("what's the date tomorrow", en, now) == "Tomorrow is Wednesday the 7th of October."
    christmas = time.strptime("2026-12-25 09:00", "%Y-%m-%d %H:%M")
    assert instant_answer("how many days until Christmas", en, christmas) == "Christmas is today!"


def test_coins_dice_numbers_and_jokes_are_instant():
    import re
    import fun
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    assert instant_answer("Alfred, flip a coin", en) in ("Heads.", "Tails.")
    assert re.fullmatch(r"You rolled a [1-6]\.", instant_answer("roll a dice", en))
    two = instant_answer("roll two dice please", en)
    a, b, total = map(int, re.fullmatch(r"You rolled ([1-6]) and ([1-6]), (\d+) in total\.", two).groups())
    assert a + b == total
    for _ in range(20):
        assert 1 <= int(re.fullmatch(r"I pick (\d+)\.", instant_answer("pick a number between 10 and 1", en))[1]) <= 10
    assert instant_answer("tell me a joke", en) in fun.JOKES
    assert instant_answer("tell me a joke about cats", en) is None  # Claude writes a cat joke
    assert instant_answer("another one", en) is None  # could mean anything: Claude decides


def test_fillers_and_polite_wording_still_get_instant_answers():
    import time
    from brain import instant_answer, tidy_request
    en = Settings(speech_lang="en-GB")
    now = time.strptime("2026-10-07 04:19", "%Y-%m-%d %H:%M")
    assert tidy_request("Um, Alfred, could you please tell me what time it is, mate?") == "what time is it?"
    assert instant_answer("um what time is it", en, now) == "It's 4:19 am."
    assert instant_answer("Alfred, can you tell me what time it is", en, now) == "It's 4:19 am."
    assert instant_answer("do you know what the date is", en, now) == "It's Wednesday the 7th of October."
    assert instant_answer("tell me the date please", en, now) == "It's Wednesday the 7th of October."
    assert instant_answer("could you tell me the date", en, now) == "It's Wednesday the 7th of October."
    assert instant_answer("okay so what's 12 times 7, thanks", en, now) == "That's 84."
    assert instant_answer("so how many days until Christmas", en, now).startswith("79 days until Christmas")
    assert instant_answer("uh, flip a coin", en, now) in ("Heads.", "Tails.")
    assert instant_answer("can you tell me a joke", en, now)
    assert instant_answer("well I want to know about the weather", en, now) is None


def test_spoken_durations_become_plain_numbers():
    from brain import spoken_durations, tidy_request
    assert spoken_durations("set a timer for twenty five minutes") == "set a timer for 25 minutes"
    assert spoken_durations("set a timer for an hour and a half") == "set a timer for 90 minutes"
    assert spoken_durations("set a timer for two and a half hours") == "set a timer for 2.5 hours"
    assert spoken_durations("set a timer for 1 hour 30 minutes") == "set a timer for 90 minutes"
    assert spoken_durations("2 hours and 15 minutes") == "135 minutes"
    assert spoken_durations("a quarter of an hour") == "15 minutes"
    assert tidy_request("Alfred, remind me in half an hour to stretch") == "remind me in 30 minutes to stretch"


async def test_natural_durations_set_timers_and_reminders(tmp_path):
    import timers
    import reminders
    from brain import instant_answer
    en = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    try:
        assert instant_answer("set a timer for twenty five minutes", en) == "Timer set for 25 minutes."
        assert instant_answer("set a timer for an hour and a half", en).startswith("Timer set for 1 hour")
        assert instant_answer("remind me in forty five minutes to check the oven", en).endswith(": check the oven.")
        assert [r["text"] for r in reminders.load(en)] == ["check the oven"]
    finally:
        for t in list(timers.timers.values()):
            t.task.cancel()
        timers.timers.clear()


def test_where_things_are_and_parking_by_voice(tmp_path):
    from brain import instant_answer
    s = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    assert instant_answer("where did I park?", s) == "You haven't told me where you parked."
    assert instant_answer("I parked on level 3, bay 42", s) == "Got it, you parked on level 3, bay 42."
    assert instant_answer("Alfred, where's the car?", s).startswith("You parked at level 3, bay 42, under a minute ago")
    assert instant_answer("I've got the car", s) == "Cleared where you parked."
    assert instant_answer("what have I put away?", s).startswith("You haven't told me where you've put anything.")
    assert instant_answer("I put my passport in my bag", s) == "Got it, your passport is in your bag."
    assert instant_answer("where's my passport?", s) == "You said your passport is in your bag."
    assert instant_answer("my spare keys are in the blue bowl", s) == "Got it, your spare keys are in the blue bowl."
    assert instant_answer("where did I leave my spare key?", s) == "You said your spare keys are in the blue bowl."
    assert instant_answer("I keep the remote behind the sofa cushion", s) == "Got it, the remote is behind the sofa cushion."
    assert instant_answer("what have I put away?", s) == ("Here's where things are: your passport is in your bag; "
                                                          "your spare keys are in the blue bowl; the remote is behind the sofa cushion.")
    assert instant_answer("I've found my spare keys", s) == "Good, I've forgotten where your spare keys were."
    assert instant_answer("where did I put my spare keys?", s) == "You haven't told me where you put your spare keys."
    for other in ("where's my order?", "where is the nearest Tesco", "I put the kettle on", "I put my name down for the trip"):
        assert instant_answer(other, s) is None, other


def test_to_do_list_by_voice(tmp_path):
    from brain import instant_answer
    s = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    assert instant_answer("what's on my to-do list?", s) == "Your to-do list is clear."
    assert instant_answer("add call the bank to my to-do list", s) == "Added call the bank to your to-do list. That's 1 job."
    assert instant_answer("put email Lebo, book the MOT on my to do list", s) == \
        "Added email Lebo and book the MOT to your to-do list. That's 3 jobs."
    assert instant_answer("add call the bank to my todo list", s) == "Call the bank is already on your to-do list."
    assert instant_answer("what's on my to-do list", s) == "You've got 3 jobs: call the bank, email Lebo and book the MOT."
    assert instant_answer("how many jobs have I got?", s) == "You've got 3 jobs on your to-do list."
    assert instant_answer("what should I do next?", s) == "Next on your to-do list: call the bank."
    assert instant_answer("is the MOT on my to-do list?", s) == "Yes, book the MOT is on your to-do list."
    assert instant_answer("tick off call the bank", s) == "Ticked off call the bank. 2 jobs left."
    assert instant_answer("I've done the MOT", s) == "Ticked off book the MOT. 1 job left."
    assert instant_answer("tick off the dishes on my to-do list", s) == "The dishes aren't on your to-do list."
    assert instant_answer("mark email Lebo as done", s) == "Ticked off email Lebo. That's everything done!"
    for other in ("I've done my homework", "tick off the dishes", "I've done it"):
        assert instant_answer(other, s) is None, other
    assert instant_answer("add milk to the shopping list", s) == "Added milk. 1 item on the list."
    assert instant_answer("tick off milk on my shopping list", s).startswith("Ticked off milk")


def test_hello_and_small_talk_are_instant(tmp_path):
    import datetime as dt
    from brain import instant_answer
    s = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    morning = dt.datetime(2026, 10, 16, 9, 0).timetuple()
    afternoon = dt.datetime(2026, 10, 16, 14, 0).timetuple()
    for hi in ("hello", "Hello.", "hi Alfred", "Alfred, hello", "hey", "hi there"):
        assert instant_answer(hi, s, morning) == "Hello. What can I do for you?", hi
    assert instant_answer("good morning", s, morning) == "Good morning. What can I do for you?"
    assert instant_answer("good morning", s, afternoon) == "Good afternoon, it's the afternoon actually. What can I do for you?"
    assert instant_answer("how are you?", s, morning) == "I'm very well, thank you. What can I do for you?"
    assert instant_answer("can you hear me?", s, morning) == "Yes, I can hear you. Go ahead."
    assert instant_answer("thanks Alfred", s, morning) == "You're welcome."
    assert instant_answer("goodnight", s, morning) == "Goodnight. Sleep well."
    assert instant_answer("hello, what's the time", s, morning) == "It's 9:00 am."
    assert instant_answer("hi Alfred, what's 2 plus 2", s, morning) == "That's 4."
    assert instant_answer("hey, can you email Lebo", s, morning) is None
    named = Settings(speech_lang="en-GB", memory_dir=str(tmp_path), user_name="Thato")
    assert instant_answer("hello", named, morning) == "Hello, Thato. What can I do for you?"


def test_what_can_you_do_and_how_do_i_get_instant_examples(tmp_path):
    from brain import instant_answer
    s = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    for ask in ("what can you do?", "Alfred, what can I ask you?", "help", "what are your skills", "hello, what can you do"):
        assert instant_answer(ask, s).startswith("Quite a lot."), ask
    assert "remind me in 20 minutes" in instant_answer("how do I set a reminder?", s)
    assert "pasta timer" in instant_answer("how do I use the timer", s)
    assert "every weekday" in instant_answer("how do I set an alarm?", s)
    assert "shopping list" in instant_answer("what can you do with the shopping list?", s)
    assert "to-do list" in instant_answer("how do I add to my to-do list", s)
    assert "where did I park" in instant_answer("help me with parking", s)
    assert "12 times 7" in instant_answer("what can you do with sums", s)
    assert instant_answer("help me write an email to Sam", s) is None
    assert instant_answer("how do I use Photoshop", s) is None


def test_alarms_are_set_listed_and_cancelled_instantly(tmp_path):
    import datetime as dt
    import reminders
    from brain import _alarm_answer, instant_answer, tidy_request
    en = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    night = dt.datetime(2026, 11, 26, 22, 30)  # a Thursday night
    assert _alarm_answer("set an alarm for 7 am", en, night) == "Alarm set for tomorrow at 07:00."
    assert _alarm_answer(tidy_request("wake me up at half past 6 on Saturday"), en, night) == "Alarm set for Saturday 28 November at 06:30."
    assert _alarm_answer("set an alarm for 6 every weekday", en, night) == "Alarm set for tomorrow at 06:00, and every weekday after."
    assert _alarm_answer("set an alarm for 8 pm today for the gym", en, dt.datetime(2026, 11, 26, 9, 0)) == "Alarm set for today at 20:00."
    assert "Your alarm: the gym" in [r["text"] for r in reminders.load(en)]
    assert _alarm_answer("set an alarm for 25:00", en, night) == "That isn't a time I recognise."
    listed = _alarm_answer("what alarms have I got?", en, night)
    assert listed.startswith("Your alarms: ") and "repeating weekdays" in listed
    reminders.add(en, "2026-11-27 12:00", "call Mum", now=night)
    assert instant_answer("cancel my alarms", en) == "All 4 alarms cancelled."
    assert [r["text"] for r in reminders.load(en)] == ["call Mum"]  # other reminders are kept
    assert instant_answer("when is my alarm?", en) == "You haven't got any alarms set."
    assert instant_answer("when should I wake up if I go to bed at 11?", en) != "You haven't got any alarms set."


def test_snooze_and_im_up_after_a_reminder_or_alarm_goes_off(tmp_path):
    import datetime as dt
    import reminders
    from brain import _snooze_answer, instant_answer
    en = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    reminders.LAST_RANG.update(texts=[], at=None)
    assert instant_answer("snooze", en) == "There's nothing to snooze right now."
    evening = dt.datetime(2026, 11, 27, 18, 0)
    reminders.add(en, "2026-11-27 18:00", "call Mum", now=evening - dt.timedelta(minutes=5))
    assert reminders.due(en, evening) == ["call Mum"]
    assert _snooze_answer("snooze for 5 minutes", en, evening) == "Snoozed. I'll do the reminder again in 5 minutes, at 18:05."
    assert [(r["at"], r["text"]) for r in reminders.load(en)] == [("2026-11-27 18:05", "call Mum")]
    assert _snooze_answer("snooze", en, evening) == "There's nothing to snooze right now."  # already snoozed
    # a weekday alarm rings: "I'm up" ends it and keeps tomorrow's alarm
    morning = dt.datetime(2026, 11, 27, 6, 0)
    reminders.save(en, [])
    reminders.add(en, "2026-11-27 06:00", "Your alarm", repeat="weekdays", now=morning - dt.timedelta(hours=8))
    assert reminders.due(en, morning) == ["Your alarm"]
    assert _snooze_answer("ten more minutes", en, morning).startswith("Snoozed. I'll do the alarm again in 10 minutes")
    assert reminders.due(en, morning + dt.timedelta(minutes=10)) == ["Your alarm"]
    assert _snooze_answer("stop the alarm", en, morning + dt.timedelta(minutes=11)) == "Alarm off. Good morning."
    assert [r["at"] for r in reminders.load(en)] == ["2026-11-30 06:00"]  # Monday's alarm is still set
    # long after it rang, "turn off the alarm" cancels alarms as before
    reminders.LAST_RANG.update(at=morning - dt.timedelta(hours=2), texts=["Your alarm"])
    assert instant_answer("turn off the alarm", en) == "Alarm cancelled."


def test_how_long_until_my_alarm_and_skipping_tomorrows_alarm(tmp_path):
    import datetime as dt
    import reminders
    from brain import _alarm_more, instant_answer
    en = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    night = dt.datetime(2026, 11, 26, 22, 40)  # Thursday night
    assert _alarm_more("how long until my alarm?", en, night) == "You haven't got any alarms set."
    reminders.add(en, "2026-11-27 06:00", "Your alarm", repeat="weekdays", now=night)
    reminders.add(en, "2026-11-27 12:00", "call Mum", now=night)
    assert _alarm_more("how long until my alarm", en, night) == "Your alarm goes off in 7 hours and 20 minutes, tomorrow at 06:00."
    assert _alarm_more("how much sleep will I get if I go to bed now?", en, night) == \
        "You can get 7 hours and 20 minutes of sleep, until your alarm tomorrow at 06:00."
    assert _alarm_more("skip tomorrow's alarm", en, night) == \
        "No alarm tomorrow, enjoy the lie-in. It's back on Monday 30 November at 06:00."
    assert sorted(r["at"] for r in reminders.load(en)) == ["2026-11-27 12:00", "2026-11-30 06:00"]
    assert _alarm_more("no alarm tomorrow", en, night).startswith("You haven't got an alarm tomorrow. Your next one is Monday")
    reminders.add(en, "2026-11-27 07:30", "Your alarm", now=night)  # a one-off alarm is simply cancelled
    assert _alarm_more("I don't need an alarm tomorrow", en, night) == "No alarm tomorrow, enjoy the lie-in."
    assert len(reminders.load(en)) == 2
    assert instant_answer("how long until my alarm?", en) is not None


def test_tomorrow_in_the_small_hours_means_the_coming_morning(tmp_path):
    import datetime as dt
    from brain import _alarm_answer, small_hours_morning
    en = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    late = dt.datetime(2026, 11, 30, 0, 42)  # Monday, just after midnight
    assert small_hours_morning(late, late.replace(hour=7, minute=0))
    assert not small_hours_morning(late, late.replace(hour=19, minute=0))
    assert not small_hours_morning(dt.datetime(2026, 11, 29, 22, 0), dt.datetime(2026, 11, 29, 23, 0))
    said = _alarm_answer("set an alarm for 7 am tomorrow", en, late)
    assert "Monday" in said or "today" in said, said


def test_reminders_for_today_or_tomorrow_and_clearing_them(tmp_path):
    import datetime as dt
    import reminders
    from brain import _reminders_by_day, instant_answer
    en = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    morning = dt.datetime(2026, 11, 30, 8, 0)
    for at, text in (("2026-11-30 12:00", "call Mum"), ("2026-11-30 19:30", "bins out"),
                     ("2026-12-01 09:00", "pay rent"), ("2026-12-01 06:00", "Your alarm")):
        reminders.add(en, at, text, now=morning)
    assert _reminders_by_day("what reminders have I got today?", en, morning) == "2 reminders today: 12:00 call Mum; 19:30 bins out."
    assert _reminders_by_day("any reminders tonight", en, morning) == "1 reminder tonight: 19:30 bins out."
    assert _reminders_by_day("what are my reminders tomorrow", en, morning) == "2 reminders tomorrow: 06:00 alarm; 09:00 pay rent."
    assert _reminders_by_day("what reminders do I have this morning", en, morning) == "No reminders this morning."
    assert _reminders_by_day("cancel all my reminders tomorrow", en, morning) == "Cancelled 1 reminder tomorrow. Your alarms are still set."
    assert _reminders_by_day("clear all reminders", en, morning) == "Cancelled 2 reminders. Your alarms are still set."
    assert [r["text"] for r in reminders.load(en)] == ["Your alarm"]
    assert _reminders_by_day("delete all my reminders", en, morning) == "You haven't got any reminders to cancel."
    assert _reminders_by_day("what reminders do I have?", en, morning) is None  # the full list answers that
    assert instant_answer("what reminders have I got tomorrow?", en) is not None


def test_moving_a_reminder_to_a_new_time_or_by_an_amount(tmp_path):
    import datetime as dt
    import reminders
    from brain import _move_reminder, instant_answer, tidy_request
    en = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    now = dt.datetime(2026, 11, 30, 15, 0)
    for at, text in (("2026-11-30 19:30", "put the bins out"), ("2026-12-01 09:00", "ring the dentist"),
                     ("2026-12-01 06:00", "Your alarm"), ("2026-11-30 17:00", "check the oven")):
        reminders.add(en, at, text, now=now)
    at = lambda words: next(r["at"] for r in reminders.load(en) if words in r["text"])
    assert _move_reminder("move my reminder about the bins to 8 pm", en, now) == "Moved it to today at 20:00: put the bins out."
    assert at("bins") == "2026-11-30 20:00"
    assert _move_reminder("change the dentist reminder to tomorrow at 10:30 am", en, now) == "Moved it to tomorrow at 10:30: ring the dentist."
    assert _move_reminder("push my reminder about the oven back 10 minutes", en, now) == "Moved it to today at 17:10: check the oven."
    assert _move_reminder("bring the oven reminder forward an hour", en, now) == "Moved it to today at 16:10: check the oven."
    assert _move_reminder("move the bins reminder to 9", en, now) == "Moved it to today at 21:00: put the bins out."
    assert _move_reminder("move the bins reminder to tomorrow", en, now) == "Moved it to tomorrow at 21:00: put the bins out."
    assert _move_reminder("push the oven reminder back by half an hour", en, now) == "Moved it to today at 16:40: check the oven."
    assert _move_reminder("bring the oven reminder forward 5 hours", en, now) == "That time has already passed, so I've left it as it was."
    assert _move_reminder("move my reminder about the cat to 8 pm", en, now) == "I can't find a reminder about the cat."
    assert _move_reminder("move the alarm reminder to 7 am", en, now) == "I can't find a reminder about alarm."
    assert at("alarm") == "2026-12-01 06:00"  # alarms are never moved by this
    assert _move_reminder("move the car to the garage", en, now) is None
    assert instant_answer(tidy_request("Alfred, could you push my reminder about the bins back an hour?"), en) is not None


def test_clearing_the_shopping_list_and_swapping_an_item(tmp_path):
    import shopping
    from brain import instant_answer, tidy_request
    en = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    ask = lambda said: instant_answer(tidy_request(said), en)
    shopping.add(en, ["milk", "eggs", "bread"])
    assert ask("swap milk for oat milk on the shopping list") == "Swapped milk for oat milk on the shopping list."
    assert shopping.items(en) == ["oat milk", "eggs", "bread"]
    assert ask("on the shopping list, change eggs to free range eggs") == "Swapped eggs for free range eggs on the shopping list."
    assert ask("replace butter with marge on the shopping list") == "Butter isn't on the list."
    assert ask("swap bread for oat milk on my shopping list") == "Took bread off. Oat milk was already on the list."
    assert shopping.items(en) == ["oat milk", "free range eggs"]
    assert ask("Alfred, I've done the shopping") == 'Cleared the shopping list. That was 2 items. Say "undo that" if you didn\'t mean it.'
    assert ask("put it back") == "Put the shopping list back: oat milk and free range eggs."
    assert ask("I've got everything on the shopping list").startswith("Cleared the shopping list. That was 2 items.")
    assert shopping.items(en) == []
    assert ask("clear the shopping list please") == "The shopping list is already empty."
    shopping.add(en, ["tea"])
    assert ask("empty my shopping list").startswith("Cleared the shopping list. That was 1 item.")
    shopping.add(en, ["tea"])
    assert ask("start a new shopping list").startswith("Cleared the shopping list. That was 1 item.")
    assert ask("undo that") == "Put the shopping list back: tea."
    assert ask("undo that") is None  # nothing left to bring back


def test_to_do_untick_undo_and_move_to_the_top(tmp_path):
    import shopping
    import todo
    from brain import instant_answer, tidy_request
    en = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    ask = lambda said: instant_answer(tidy_request(said), en)
    todo.add(en, ["call the bank", "book the MOT", "pay the window cleaner"])
    assert ask("tick off call the bank").startswith("Ticked off call the bank.")
    assert ask("undo that") == "Put call the bank back on your to-do list."
    assert todo.open_items(en) == ["call the bank", "book the MOT", "pay the window cleaner"]
    assert ask("I've done the MOT").startswith("Ticked off book the MOT.")
    assert ask("Alfred, I haven't done the MOT yet") == "Put book the MOT back on your to-do list."
    assert ask("I haven't done the bank") == "Call the bank is still on your to-do list."
    assert ask("untick the dentist") == "I can't find the dentist on your to-do list."
    assert ask("move pay the window cleaner to the top of my to-do list") == "Pay the window cleaner is now first on your to-do list."
    assert todo.open_items(en)[0] == "pay the window cleaner"
    assert ask("what's next on my to-do list") == "Next on your to-do list: pay the window cleaner."
    assert ask("make the MOT the top priority") == "Book the MOT is now first on your to-do list."
    assert ask("move the dentist to the top of my to-do list") == "I can't find the dentist on your to-do list."
    # "undo that" goes to whichever was done last: the shopping list here
    ask("tick off call the bank")
    shopping.add(en, ["milk"])
    assert ask("clear the shopping list").startswith("Cleared the shopping list.")
    assert ask("undo that") == "Put the shopping list back: milk."
    assert "call the bank" not in todo.open_items(en)


def test_when_did_i_last_do_something(tmp_path):
    import datetime as dt
    from brain import _done_last_answer, instant_answer, tidy_request
    en = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    mon = dt.datetime(2026, 11, 30, 8, 15)
    assert _done_last_answer("I've just fed the cat", en, mon) == "Noted, you fed the cat at 08:15."
    assert _done_last_answer("log that I took my tablets", en, mon) == "Noted, you took your tablets at 08:15."
    later = mon + dt.timedelta(hours=3)
    assert _done_last_answer("when did I last feed the cat", en, later) == "You last fed the cat today at 08:15, 3 hours ago."
    assert _done_last_answer("have I taken my tablets today?", en, later) == "Yes, you took your tablets today at 08:15, 3 hours ago."
    tue = mon + dt.timedelta(days=1, hours=1)
    assert _done_last_answer("did I take my tablets today", en, tue) == "Not today. You last took your tablets yesterday at 08:15, 25 hours ago."
    assert _done_last_answer("have I taken my tablets this week", en, tue).startswith("Yes, you took your tablets yesterday")
    assert _done_last_answer("how long since I watered the plants", en, tue) == \
        "I haven't got a note of that. Next time, say \"I've just watered the plants\" and I'll remember when."
    assert _done_last_answer("I just watered the plants", en, tue) == "Noted, you watered the plants at 09:15."
    fri = mon + dt.timedelta(days=4)
    assert _done_last_answer("when was the last time I watered the plants?", en, fri) == "You last watered the plants on Tuesday at 09:15, 3 days ago."
    assert _done_last_answer("I've just fed the cat", en, fri) == "Noted, you fed the cat at 08:15."
    assert _done_last_answer("when did I feed the cat", en, fri + dt.timedelta(minutes=20)) == "You last fed the cat today at 08:15, 20 minutes ago."
    assert _done_last_answer("I've just sent you an email", en, fri) is None
    assert _done_last_answer("when did I last go to the gym", en, fri) is None
    assert instant_answer(tidy_request("Alfred, I've just changed the bed sheets"), en).startswith("Noted, you changed the bed sheets at ")
    assert instant_answer("when did I last change the sheets?", en).startswith("You last changed the bed sheets today at ")


def test_done_log_counts_today_list_and_forgetting(tmp_path):
    import datetime as dt
    from brain import _done_last_answer
    en = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    mon = dt.datetime(2026, 11, 30, 8, 0)  # a Monday
    for hours in (0, 10, 24, 34):
        _done_last_answer("I've just fed the cat", en, mon + dt.timedelta(hours=hours))
    tue = mon + dt.timedelta(hours=35)
    assert _done_last_answer("how many times have I fed the cat this week?", en, tue) == "4 times this week. You last fed the cat today at 18:00, 1 hour ago."
    assert _done_last_answer("how many times did I feed the cat today", en, tue) == "Twice today. You last fed the cat today at 18:00, 1 hour ago."
    assert _done_last_answer("how many times have I watered the plants today", en, tue) == "I haven't got a note of that today."
    _done_last_answer("I just took my tablets", en, tue)
    assert _done_last_answer("what have I done today?", en, tue) == \
        "Today you fed the cat at 18:00 and took your tablets at 19:00."
    assert _done_last_answer("I didn't actually take my tablets", en, tue) == "Okay, I've taken that off."
    assert _done_last_answer("forget that I fed the cat", en, tue) == "Okay, I've taken that off. You last fed the cat today at 08:00, 11 hours ago."
    assert _done_last_answer("how many times did I feed the cat today", en, tue).startswith("Once today.")
    assert _done_last_answer("forget that I watered the plants", en, tue) == "I didn't have a note of that anyway."
    assert _done_last_answer("I didn't feed the dog", en, tue) is None
    assert _done_last_answer("what have I done today", en, mon - dt.timedelta(days=1)).startswith("Nothing logged yet today.")


def test_pause_and_resume_timers_by_voice():
    import asyncio
    import time
    from brain import instant_answer
    import timers
    s = Settings(speech_lang="en-GB")

    async def run():
        timers.timers.clear()
        try:
            assert instant_answer("pause the timer", s) == "No timers are running."
            instant_answer("set a timer for 10 minutes", s)
            assert instant_answer("Alfred, pause the timer please", s) == \
                'The timer is paused with 10 minutes left. Say "resume the timer" when you\'re ready.'
            timer = timers.timers["timer"]
            assert timer.task is None and timer.paused is not None
            timer.ends -= 120  # time passing doesn't count while paused
            assert instant_answer("how long left on my timer?", s) == "10 minutes left on the timer. It's paused."
            assert instant_answer("hold the timer", s) == "The timer is already paused, with 10 minutes left."
            assert instant_answer("add 5 minutes to the timer", s) == "The timer now has 15 minutes left. It's still paused."
            assert "(paused)" in timers.list_timers()
            assert instant_answer("start the timer again", s) == "The timer is running again, with 15 minutes left."
            assert timers.timers["timer"].task is not None and timers.timers["timer"].paused is None
            assert instant_answer("resume the timer", s) == "The timer isn't paused. It has 15 minutes left."
            instant_answer("set a pasta timer for 8 minutes", s)
            assert instant_answer("pause the timer", s).startswith("More than one timer is running; say which")
            assert instant_answer("pause the pasta timer", s).startswith("The pasta timer is paused with 8 minutes left.")
            assert instant_answer("pause the eggs timer", s).startswith("There's no eggs timer.")
            assert instant_answer("carry on with the pasta timer", s) == "The pasta timer is running again, with 8 minutes left."
            assert instant_answer("pause the music", s) is None
            assert timers.timers["pasta"].ends > time.monotonic()
        finally:
            for t in list(timers.timers.values()):
                t.task and t.task.cancel()
            timers.timers.clear()
    asyncio.run(run())


def test_lap_times_fastest_and_average_by_voice():
    import timers
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    timers.stopwatch.clear()
    timers.last_laps.clear()
    assert instant_answer("what were my lap times?", en) == 'There are no laps yet. Say "lap" while the stopwatch is running.'
    instant_answer("start a stopwatch", en)
    timers.stopwatch["laps"] = [62.4, 58.31, 60.0]
    assert instant_answer("Alfred, what were my lap times?", en) == "Lap 1: 1 minute 2 seconds, lap 2: 58.3 seconds, lap 3: 1 minute."
    assert instant_answer("what was my fastest lap?", en) == "Your fastest lap was lap 2, at 58.3 seconds."
    assert instant_answer("which was the slowest lap", en) == "Your slowest lap was lap 1, at 1 minute 2 seconds."
    assert instant_answer("what was my average lap time", en) == "Your average lap was 1 minute, over 3 laps."
    assert instant_answer("what was the last lap", en) == "Lap 3 was 1 minute."
    instant_answer("stop the stopwatch", en)
    assert instant_answer("read out my splits", en).startswith("Lap 1: 1 minute 2 seconds")  # still there once stopped
    instant_answer("start a stopwatch", en)
    timers.stopwatch["laps"] = [12.0, 14.6]
    assert instant_answer("what was my average lap", en) == "Your average lap was 13.3 seconds, over 2 laps."
    timers.stopwatch.clear()
    timers.last_laps.clear()


def test_pause_and_resume_the_stopwatch_by_voice():
    import timers
    from brain import instant_answer
    en = Settings(speech_lang="en-GB")
    timers.stopwatch.clear()
    assert instant_answer("pause the stopwatch", en) == "There's no stopwatch running."
    instant_answer("start a stopwatch", en)
    timers.stopwatch["start"] -= 90
    assert instant_answer("Alfred, pause the stopwatch", en) == \
        'Stopwatch paused at 1 minute 30 seconds. Say "resume the stopwatch" to carry on.'
    timers.stopwatch["start"] -= 600  # ten minutes pass while paused...
    timers.stopwatch["paused_at"] -= 600  # ...which don't count
    assert instant_answer("what's the stopwatch at", en) == "1 minute 30 seconds on the stopwatch. It's paused."
    assert instant_answer("hold the stopwatch", en) == "The stopwatch is already paused at 1 minute 30 seconds."
    assert instant_answer("start the stopwatch again", en) == "Stopwatch running again from 1 minute 30 seconds."
    assert "paused_at" not in timers.stopwatch
    assert instant_answer("resume the stopwatch", en) == "The stopwatch isn't paused. It's on 1 minute 30 seconds."
    assert instant_answer("stop the stopwatch", en) == "Stopped at 1 minute 30 seconds."
    assert not timers.stopwatch


def test_and_eggs_adds_to_the_shopping_list_just_after_adding(tmp_path):
    import brain
    import shopping
    from brain import instant_answer
    en = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    brain._LAST_SHOP_ADD["at"] = float("-inf")
    assert instant_answer("and eggs", en) is None  # nothing was just added, so it means nothing yet
    assert instant_answer("add milk to the shopping list", en) == "Added milk. 1 item on the list."
    assert instant_answer("and eggs", en) == "Added eggs. 2 items on the list."
    assert instant_answer("oh, and some bread and butter too", en) == "Added bread, butter. 4 items on the list."
    assert instant_answer("also add washing up liquid", en) == "Added washing up liquid. 5 items on the list."
    assert instant_answer("get crisps as well", en) == "Added crisps. 6 items on the list."
    assert instant_answer("and what time is it", en) is None
    assert instant_answer("and call the bank to my to-do list", en) is None
    assert instant_answer("and remind me to call Mum", en) is None
    assert shopping.items(en) == ["milk", "eggs", "bread", "butter", "washing up liquid", "crisps"]
    brain._LAST_SHOP_ADD["at"] -= 121  # two minutes later it no longer counts
    assert instant_answer("and cheese", en) is None
    brain._LAST_SHOP_ADD["at"] = float("-inf")


def test_and_call_the_bank_adds_to_the_to_do_list_just_after_adding(tmp_path):
    import brain
    import shopping
    import todo
    from brain import instant_answer
    en = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    brain._LAST_SHOP_ADD.update(at=float("-inf"), list="shopping")
    assert instant_answer("add renew the car tax to my to-do list", en) == "Added renew the car tax to your to-do list. That's 1 job."
    assert instant_answer("and call the bank", en) == "Added call the bank to your to-do list. That's 2 jobs."
    assert instant_answer("oh, and email Lebo about the invoice too", en) == "Added email Lebo about the invoice to your to-do list. That's 3 jobs."
    assert instant_answer("and pick up mum and dad", en) == "Added pick up mum and dad to your to-do list. That's 4 jobs."  # one job
    assert "to-do" not in (instant_answer("and what's the time", en) or "")
    assert len(todo.open_items(en)) == 4 and not shopping.items(en)
    assert instant_answer("add milk to the shopping list", en) == "Added milk. 1 item on the list."
    assert instant_answer("and eggs", en) == "Added eggs. 2 items on the list."  # now it follows the shopping list
    assert len(todo.open_items(en)) == 4
    brain._LAST_SHOP_ADD.update(at=float("-inf"), list="shopping")


def test_scratch_that_takes_the_last_add_back_off_the_list(tmp_path):
    import brain
    import shopping
    import todo
    from brain import instant_answer
    en = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    brain._LAST_SHOP_ADD.update(at=float("-inf"), list="shopping", added=[])
    assert instant_answer("scratch that", en) is None  # nothing was just added
    instant_answer("add oat milk to the shopping list", en)
    assert instant_answer("add milk and eggs to the shopping list", en) == "Added milk, eggs. 3 items on the list."
    assert instant_answer("no, scratch that", en) == "Okay, I've taken milk and eggs off the shopping list."
    assert shopping.items(en) == ["oat milk"]  # only what that add put on, not "oat milk"
    assert instant_answer("scratch that", en) is None  # once only
    instant_answer("add bread to the shopping list", en)
    instant_answer("and cheese", en)
    assert instant_answer("oops, take that back off", en) == "Okay, I've taken cheese off the shopping list."
    assert shopping.items(en) == ["oat milk", "bread"]
    assert instant_answer("add call the bank to my to-do list", en) == "Added call the bank to your to-do list. That's 1 job."
    assert instant_answer("add call the bank to my to-do list", en).endswith("already on your to-do list.")
    assert instant_answer("I didn't say that", en) is None  # that add put nothing new on
    instant_answer("add email Lebo to my to-do list", en)
    assert instant_answer("actually, remove that", en) == "Okay, I've taken email Lebo off your to-do list."
    assert todo.open_items(en) == ["call the bank"]
    instant_answer("add mow the lawn to my to-do list", en)
    brain._LAST_SHOP_ADD["at"] -= 121
    assert instant_answer("scratch that", en) is None  # too long ago
    brain._LAST_SHOP_ADD.update(at=float("-inf"), list="shopping", added=[])


def test_parking_ticket_runs_out_reminder_and_time_left(tmp_path):
    import datetime as dt
    import re
    import reminders
    from brain import instant_answer
    s = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    assert instant_answer("how long have I got left on my parking?", s).startswith("You haven't told me when your parking runs out.")
    instant_answer("I parked on level 3, bay 42", s)
    answer = instant_answer("I've paid for 2 hours parking", s)
    until = re.search(r"runs out at (\d\d:\d\d)", answer).group(1)
    warn = re.search(r"remind you at (\d\d:\d\d)", answer).group(1)
    assert answer == f"Okay, your parking runs out at {until}. I'll remind you at {warn}."
    assert [r["text"] for r in reminders.load(s)] == [f"your parking runs out at {until}"]
    left = instant_answer("how long is left on the parking ticket", s)
    assert left.endswith(f"left on your parking. It runs out at {until}.") and left.startswith(("2 hours", "1 hour 59 minutes"))
    assert instant_answer("where did I park?", s).startswith("You parked at level 3, bay 42")  # the spot is kept
    later = (dt.datetime.now() + dt.timedelta(hours=3)).replace(second=0, microsecond=0)
    clock = later.strftime("%H:%M")
    assert instant_answer(f"my parking runs out at {clock}", s).startswith(f"Okay, your parking runs out at {clock}.")
    assert [r["text"] for r in reminders.load(s)] == [f"your parking runs out at {clock}"]  # the old one is replaced
    assert instant_answer("when does my parking run out?", s).endswith(f"It runs out at {clock}.")
    instant_answer("I've got the car", s)
    assert reminders.load(s) == []  # picking the car up cancels the parking reminder
    assert instant_answer("my parking runs out at 13 pm", s) == "That isn't a time I recognise."


def test_same_timer_again_restarts_the_last_length():
    import asyncio
    import time
    from brain import instant_answer
    import timers
    s = Settings(speech_lang="en-GB")

    async def run():
        timers.timers.clear()
        timers.lengths.clear()
        timers.last_set.update(key="", at=float("-inf"))
        try:
            assert instant_answer("same again", s) is None  # no timer lately: not about timers
            assert instant_answer("restart the timer", s).startswith("I haven't set a timer yet.")
            instant_answer("set a pasta timer for 12 minutes", s)
            instant_answer("add 5 minutes to the pasta timer", s)  # changes this run, not the length to repeat
            timers.cancel_timer("pasta")
            assert instant_answer("same timer again", s) == "Started the pasta timer again for 12 minutes."
            assert "pasta" in timers.timers
            instant_answer("set a timer for 4 minutes", s)
            timers.cancel_timer()
            assert instant_answer("Alfred, same again please", s) == "Started the timer again for 4 minutes."
            assert instant_answer("restart the pasta timer", s) == "Started the pasta timer again for 12 minutes."
            assert instant_answer("redo the eggs timer", s).startswith("I haven't set an eggs timer yet.")
            timers.last_set["at"] = time.monotonic() - 3600
            assert instant_answer("same again", s) is None  # an hour later it means something else
            assert instant_answer("restart the timer", s).startswith("Started the pasta timer again")  # the last one set
        finally:
            for t in list(timers.timers.values()):
                t.task and t.task.cancel()
            timers.timers.clear()
            timers.lengths.clear()
    asyncio.run(run())


def test_repeating_reminders_by_voice(tmp_path):
    import datetime as dt
    import brain
    import reminders
    from brain import instant_answer
    s = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    said = instant_answer("Alfred, remind me every day at 8 am to take my tablets", s)
    assert said.startswith("I'll remind you ") and said.endswith("at 08:00, and every day after: take my tablets.")
    assert instant_answer("remind me to put the bins out every Monday at 7 pm", s).endswith(", and every Monday after: put the bins out.")
    assert instant_answer("remind me to check the post at 9:30 am every weekday", s).endswith("at 09:30, and every weekday after: check the post.")
    assert instant_answer("every morning at 7 am, remind me to stretch", s).endswith("at 07:00, and every day after: stretch.")
    assert instant_answer("remind me on Sundays at 18:00 to plan the week", s).endswith(", and every Sunday after: plan the week.")
    assert instant_answer("remind me every day at 13 pm to eat", s) == "That isn't a time I recognise."
    found = {r["text"]: r for r in reminders.load(s)}
    assert {r["repeat"] for r in found.values()} == {"daily", "weekly", "weekdays"}
    assert reminders.parse_when(found["put the bins out"]["at"]).weekday() == 0
    assert reminders.parse_when(found["plan the week"]["at"]).weekday() == 6
    assert reminders.parse_when(found["check the post"]["at"]).weekday() < 5
    # the first time is the next one to come: Saturday evening, a weekday reminder starts on Monday
    sat = dt.datetime(2026, 12, 19, 20, 0)
    assert "Monday 21 December at 09:30, and every weekday after" in brain._repeating_reminder("remind me every weekday at 9:30 am to work", s, sat)
    assert "tomorrow at 08:00, and every day after" in brain._repeating_reminder("remind me every day at 8 am to walk", s, sat)


def test_finding_one_reminder_by_what_it_is_for(tmp_path):
    import datetime as dt
    import reminders
    from brain import _find_reminder, instant_answer
    s = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    now = dt.datetime(2026, 12, 17, 9, 0)
    reminders.add(s, "2026-12-17 19:30", "put the bins out", repeat="weekly", now=now)
    reminders.add(s, "2026-12-18 10:00", "call Mum", now=now)
    reminders.add(s, "2026-12-21 15:00", "dentist appointment", now=now)
    reminders.add(s, "2026-12-18 07:00", "Your alarm", now=now)
    assert _find_reminder("Alfred, when's my reminder about the bins?", s, now) == "put the bins out, today at 19:30, repeating weekly."
    assert _find_reminder("what time is the dentist reminder", s, now) == "dentist appointment, Monday 21 December at 15:00."
    assert _find_reminder("have I got a reminder to call Mum?", s, now) == "Yes: call Mum, tomorrow at 10:00."
    assert _find_reminder("did I set a reminder for the vet", s, now) == "No, there's no reminder about the vet."
    assert _find_reminder("when is my reminder about the cat", s, now) == "I can't find a reminder about the cat."
    assert _find_reminder("do I have a reminder about alarm", s, now) == "No, there's no reminder about alarm."
    reminders.add(s, "2026-12-17 12:00", "call the bank", now=now)
    assert _find_reminder("do I have any reminders to call", s, now) == "Yes: 2 reminders match: call the bank, today at 12:00; call Mum, tomorrow at 10:00."
    assert _find_reminder("when's my next reminder", s, now) is None
    assert _find_reminder("remind me at 7 pm to call Mum", s, now) is None
    assert instant_answer("when's the bins reminder?", s).startswith("put the bins out, ")
    assert instant_answer("when's my next reminder?", s).startswith("Your next reminder is ")


def test_cancel_a_reminder_by_name_and_undo_it(tmp_path):
    import datetime as dt
    import brain
    import reminders
    import shopping
    from brain import instant_answer
    s = Settings(speech_lang="en-GB", memory_dir=str(tmp_path))
    now = dt.datetime.now()
    soon = (now + dt.timedelta(hours=3)).strftime("%Y-%m-%d %H:%M")
    reminders.add(s, soon, "put the bins out", repeat="weekly", now=now)
    reminders.add(s, soon, "dentist appointment", now=now)
    try:
        assert instant_answer("Alfred, cancel the bins reminder", s) == 'Cancelled: put the bins out. Say "undo that" if you didn\'t mean it.'
        assert [r["text"] for r in reminders.load(s)] == ["dentist appointment"]
        back = instant_answer("undo that", s)
        assert back.startswith("Put back: put the bins out, ") and "repeat" not in back
        assert {r["text"]: r["repeat"] for r in reminders.load(s)} == {"dentist appointment": "once", "put the bins out": "weekly"}
        assert instant_answer("undo that", s) is None  # only once
        assert instant_answer("I don't need the dentist reminder any more", s).startswith("Cancelled: dentist appointment.")
        assert instant_answer("bring it back", s).startswith("Put back: dentist appointment, ")
        assert instant_answer("get rid of the reminder about the vet", s).startswith("No reminder matches that.")
        # a one-off whose time has passed while it was cancelled stays gone
        brain._CANCELLED_REMINDERS.update(items=[{"at": "2020-01-01 09:00", "text": "old thing", "repeat": "once"}], at=brain.time.monotonic())
        assert brain._uncancel_reminder(s) == "Its time has already passed, so I didn't put back: old thing."
        # a later shopping-list clear owns the next "undo that"
        instant_answer("cancel the dentist reminder", s)
        shopping.add(s, ["milk"])
        assert instant_answer("clear the shopping list", s).startswith("Cleared the shopping list.")
        assert instant_answer("undo that", s) == "Put the shopping list back: milk."
        assert "dentist appointment" not in [r["text"] for r in reminders.load(s)]
    finally:
        brain._CANCELLED_REMINDERS.update(items=[], at=float("-inf"))


def test_cancel_all_timers_and_which_finishes_next():
    import asyncio
    from brain import instant_answer
    import timers
    s = Settings(speech_lang="en-GB")

    async def run():
        timers.timers.clear()
        try:
            assert instant_answer("which timer finishes next?", s) == "No timers are running."
            assert instant_answer("cancel all my timers", s) == "No timers are running."
            instant_answer("set a pasta timer for 10 minutes", s)
            instant_answer("set a timer for 4 minutes called eggs", s)
            instant_answer("set a rice timer for 20 minutes", s)
            assert instant_answer("Alfred, which timer goes off next?", s) == "The eggs timer is next, with 4 minutes left. Then the pasta timer, in 10 minutes."
            instant_answer("pause the eggs timer", s)
            assert instant_answer("what's the next timer", s) == "The pasta timer is next, with 10 minutes left. Then the rice timer, in 20 minutes."
            tasks = [t.task for t in timers.timers.values() if t.task]
            assert instant_answer("cancel all the timers", s) == "Cancelled all 3 timers: pasta, eggs, rice."
            await asyncio.sleep(0)
            assert not timers.timers and all(t.cancelled() for t in tasks)
            instant_answer("set a timer for 5 minutes", s)
            assert instant_answer("which timer is next", s) == "The timer is next, with 5 minutes left."
            assert instant_answer("stop all timers", s) == "Cancelled the timer."
            instant_answer("set a pasta timer for 8 minutes", s)
            instant_answer("pause the pasta timer", s)
            assert instant_answer("which timer finishes first", s).startswith("All your timers are paused.")
            assert instant_answer("get rid of both timers", s) == "Cancelled the pasta timer."
        finally:
            for t in list(timers.timers.values()):
                t.task and t.task.cancel()
            timers.timers.clear()
    asyncio.run(run())


def test_timers_to_a_clock_time_and_when_they_go_off():
    import asyncio
    import datetime as dt
    import brain
    import timers
    from brain import instant_answer
    s = Settings(speech_lang="en-GB")
    now = dt.datetime(2026, 12, 20, 14, 10, 0)

    async def run():
        timers.timers.clear()
        try:
            assert brain._timer_until("Alfred, set a timer until 3 pm", s, now) == "The timer goes off at 15:00, in 50 minutes."
            assert abs(timers.left(timers.timers["timer"]) - 3000) < 2
            assert brain._timer_until("set a pasta timer till half past 5", s, now) == "The pasta timer goes off at 17:30, in 3 hours 20 minutes."
            assert brain._timer_until("set a timer for 6:15", s, now) == "The timer goes off at 18:15, in 4 hours 5 minutes."
            assert brain._timer_until("timer until 2 pm", s, now) == "The timer goes off at 14:00 tomorrow, in 23 hours 50 minutes."
            assert brain._timer_until("set a timer until 9 tonight", s, now) == "The timer goes off at 21:00, in 6 hours 50 minutes."
            assert brain._timer_until("set a timer for 10", s, now) is None  # minutes or a clock? Claude asks
            assert brain._timer_until("set a timer until 13 pm", s, now) == "That isn't a time I recognise."
            timers.timers.clear()
            assert instant_answer("when will my timer go off?", s) == "No timers are running."
            timers.set_timer(s, 600, "eggs")
            timers.set_timer(s, 300)
            soon = (dt.datetime.now() + dt.timedelta(seconds=300)).strftime("%H:%M")
            later = (dt.datetime.now() + dt.timedelta(seconds=600)).strftime("%H:%M")
            assert instant_answer("what time will the timers go off", s) == f"The timer goes off at {soon}; the eggs timer goes off at {later}."
            assert instant_answer("when does the eggs timer finish?", s) == f"The eggs timer goes off at {later}."
            assert instant_answer("when does the rice timer finish", s).startswith("There's no rice timer.")
            assert instant_answer("set a timer for 10 minutes", s) == "Timer set for 10 minutes."  # still minutes
        finally:
            for t in list(timers.timers.values()):
                t.task and t.task.cancel()
            timers.timers.clear()
    asyncio.run(run())
