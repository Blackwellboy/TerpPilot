import datetime as dt
import sys
import time
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from terp import when, words  # noqa: E402
from terp.core import Rect, Row  # noqa: E402


def rows(*all_):
    return [Row(i, k, n, frame=Rect(10, 30 * i, 80, 24), **(m[0] if m else {})) for i, (k, n, *m) in enumerate(all_, 1)]


@pytest.mark.parametrize("text,want", [("Café Résumé!", "cafe resume"), ("微信 東京", "微信 東京"), ("Größe, ÖFFNEN", "grosse offnen"), ("don’t — stop…", "don't stop"), ("", ""), ("7:30 p.m.", "7 30 p m"), ("がんばって", "がんばって"), ("한국어 테스트", "한국어 테스트"), ("हिन्दी में", "हिन्दी में"), ("a_b", "a b"), ("' '", "")])
def test_clean(text, want):
    assert words.clean(text) == want


def test_as_it_was_spelled():
    assert words.original("cafe zurich", "search for Café Zürich.") == "Café Zürich"
    assert words.original("nothing here", "search for Café") == "nothing here"


STOPS = ["stop", "Stop!", "okay stop", "stop it", "no, stop", "please stop", "wait stop", "never mind", "Nevermind.", "forget it", "cancel", "cancel that", "hold on", "stop right there", "oh my god stop", "stop stop stop", "whoa, stop", "stop now please", "yeah, stop", "can you stop",
         "I said stop", "abort", "stop talking"[:4], "terp stop", "halt", "stopp", "Hör auf!", "para", "detente", "arrête", "basta", "fermati", "cancela", "Nein, stopp!", "arrête tout", "para para para", "pare", "ça suffit"]
NO_STOPS = ["stop the timer in ten minutes and open mail", "don't stop believing", "nonstop flights", "stop the music", "how do I stop this", "the bus stop", "cancel the meeting with Ada", "cancel my subscription", "hold on to that thought and open Files", "stop scrolling", "no", "yes", "", "wait",
            "I can't stop", "where is the stop button", "forget the last note", "when does it stop?", "não para", "no para", "para mi hermana", "halt the presses", "what does stop mean", "click stop", "never stop", "stop button", "Haltestelle", "full stop"]


@pytest.mark.parametrize("t", STOPS)
def test_stops(t):
    assert words.is_stop(t)


@pytest.mark.parametrize("t", NO_STOPS)
def test_is_no_stop(t):
    assert not words.is_stop(t)


@pytest.mark.parametrize("text", ["停止。", "取消", "请停止！", "請取消。", "請，停 止", "取 消!"])
def test_mandarin_stop_is_never_approval(text):
    assert words.is_stop(text)
    assert words.verdict(text, "Should I send it?") != "yes"


@pytest.mark.parametrize("text", ["停止？", "取消?", "不要停止", "请不要取消", "取消订阅", "停止播放", "输入停止", "“停止”", "「取消」", '"detente"', "¿Detente?"])
def test_mentioning_stop_is_not_a_command(text):
    assert not words.is_stop(text)
    assert words.dictated(text) == text


YES = ["yes", "Yes, do it.", "yeah go ahead", "sure", "yep", "yes please", "please do", "go for it", "okay do it", "of course", "confirm", "Yes, that's right", "oh yes", "yes yes yes", "absolutely", "ja", "Ja, klar", "sí", "Sí, claro", "oui", "sim", "sì", "Ja genau", "vas-y", "fallo", "mach das", "yes, do it please", "hazlo"]
NO = ["no", "No, don't.", "don't send it", "wait", "yes no wait", "nope", "nah", "not now", "stop", "cancel", "leave it", "never", "please don't", "no no no", "actually no", "yes but not this one", "sure, but later", "no, send it to Ada and Brook with the other file instead please", "nein", "Nein danke", "não", "non", "non merci", "nee", "mejor no", "skip it"]
UNCLEAR = ["what is this about?", "the yesterday report", "you sure?", "are you sure", "yes?", "sure about that?", "is that right", "okay", "ok", "fine", "hm", "", "maybe", "I guess", "open Firefox", "yesterday", "the sure thing company", "si", "claro", "why not", "why not?", "uh huh", "good", "right", "no problem", "what", "who is it",
           "send", "yes minister is on tv tonight", "go", "alright", "yes that report from yesterday", "do it later", "he said yes", "sounds good"]


@pytest.mark.parametrize("t", YES)
def test_yes(t):
    assert words.verdict(t) == "yes"


@pytest.mark.parametrize("t", NO)
def test_no(t):
    assert words.verdict(t) == "no"


@pytest.mark.parametrize("t", UNCLEAR)
def test_unclear(t):
    assert words.verdict(t) is None


@pytest.mark.parametrize("t,q,ok", [("send it", "Delete 3 files", None), ("delete it", "Send: “Please delete it”", None), ("send it", "Send: “Hi”", "yes"), ("yes", "Delete 3 files", "yes"), ("yeah send it", "Post: “Hi”", "yes"), ("no don't send it", "Delete 3 files", "no"),
                                    ("schick es ab", "Delete 3 files?", None), ("ja", "Delete 3 files?", "yes"), ("envíalo", "Send this?", None), ("yes delete it", "Delete 3 files?", "yes"), ("yes buy it", "Send this?", None)])
def test_fits_the_question(t, q, ok):
    assert words.verdict(t, q) == ok


@pytest.mark.parametrize("t,ok", [("no", True), ("no don't", True), ("yes please", True), ("leave it alone", True), ("nein", True), ("no, delete the lamp order instead", False), ("no open Firefox", False), ("", False), ("sí", True)])
def test_only_answer(t, ok):
    assert words.only_answer(t) is ok


@pytest.mark.parametrize("t", ["goodbye", "Bye!", "okay thanks, bye", "hang up", "end the call", "turn yourself off", "stop listening", "go to sleep", "good night", "that's all for now, goodbye", "tschüss", "adiós"[:0] or "bye bye", "au revoir", "arrivederci"])
def test_goodbye(t):
    assert words.is_goodbye(t)


@pytest.mark.parametrize("t", ["turn it off", "turn off the lights", "say goodbye to Ada", "put the computer to sleep", "write goodbye", "hang up the coat on the page", "end the recording", "thanks", "okay", "is it bye or buy?", "goodbye lenin on netflix", "by the way", " ".join(["thank you"] * 30)])
def test_no_goodbye(t):
    assert not words.is_goodbye(t)


@pytest.mark.parametrize("t,want", [("quiet mode", "hush"), ("be quiet", "hush"), ("stop talking", "hush"), ("please shut up", "hush"), ("you can talk again", "loud"), ("turn off quiet mode", "loud"), ("start dictation", "dictate"), ("type everything I say", "dictate"), ("Can you take dictation?", "dictate"),
                                    ("sei still", "hush"), ("dictation off", None), ("don't talk about the war", None), ("open the quiet mode settings", None), ("what is dictation?", None), ("write a letter", None), ("silence", "hush")])
def test_mode(t, want):
    assert words.mode(t) == want


def test_dictation():
    assert words.ends_dictation("Okay, done.") and words.ends_dictation("stop dictation") and words.ends_dictation("fertig")
    assert not words.ends_dictation("the work is done") and not words.ends_dictation("done and dusted")
    assert words.dictated("scratch that") is None and words.dictated("no, delete the last sentence") is None
    assert words.dictated("Um, hello there new line see you uh soon") == "hello there\nsee you soon"
    assert words.dictated("One. New paragraph. Two.") == "One\n\nTwo."
    assert words.dictated("delete the last row of the table") == "delete the last row of the table"


@pytest.mark.parametrize("t", ["that's good", "stop scrolling", "there", "right there", "okay that's enough", "stop", "genug", "good"])
def test_enough(t):
    assert words.is_enough(t)


@pytest.mark.parametrize("t", ["is there more", "good luck", "open Files", "there is a dog", "faster", "wait for it to load"])
def test_not_enough(t):
    assert not words.is_enough(t)


@pytest.mark.parametrize("t,q", [("Open", "Open what?"), ("Click on", "Click on what?"), ("Open the...", "Open what?"), ("please go to", "Go to what?"), ("um", "Say that again?"), ("and the", "Say that again?"), ("Sc", "I only caught “Sc”. Say it again?"), ("Search for", "Search for what?")])
def test_stumps(t, q):
    assert words.stump(t) == q
    assert words.settles(t) > 1.5


@pytest.mark.parametrize("t", ["open Files", "no", "hi", "scroll down", "7", "stop", "go on Ada", "微", "ok", "undo", "what"])
def test_is_no_stump(t):
    assert words.stump(t) is None


def test_whole():
    assert words.whole("Open", "the browser") == "Open the browser" and words.whole("Go to...", "Hacker News") == "Go to Hacker News"
    assert words.whole("Open", "Open Brave") == "Open Brave" and words.whole("Open", "never mind") == "never mind" and words.whole("Homepage", "the browser") == "the browser"


def test_commands_as_search_terms():
    lead = "Are you able to find"
    for text in ("copy shops near me", "print shops near me", "open source editor", "download speeds"):
        assert words.whole(lead, text) == lead + " " + text
    more = words.whole(lead, "copy")
    assert more == lead + " copy" and words.continuable(more) and words.stump(more)
    assert words.whole(more, "shops near me") == lead + " copy shops near me"
    for order in ("Actually, copy the selection", "Open Files", "Stop."):
        assert words.whole(lead, order) == order


def test_paused_type_keeps_command_words_literal():
    for prefix in ("Type", "Please type in", "Write", "Can you type"):
        for text in ("Close the window", "Open", "Press enter", "Can you", "Delete the file."):
            assert words.whole(prefix, text) == prefix + " " + text
        for stop in ("Stop.", "Cancel!", "never mind", "hang up"):
            assert words.whole(prefix, stop) == stop
    assert words.whole("Open", "Close the window") == "Close the window"


@pytest.mark.parametrize("lead", ["I want", "I need…", "I'd like", "I’d like", "I would like.", "I need to", "I'd like to..."])
def test_pause_before_the_object(lead):
    assert words.settles(lead) > 1.5 and words.continuable(lead)
    assert words.whole(lead, "coffee").endswith(" coffee")
    assert words.whole(lead, "cancel") == "cancel"
    assert not words.starter('"' + lead + '"')
    assert not words.starter(lead + " coffee")


@pytest.mark.parametrize("lead,expected", [("I want you…", "I want you to"), ("Can you?", "Can you"), ("How about,", "How about")])
def test_a_pause_before_the_verb(lead, expected):
    assert words.starter(lead) and words.stump(lead) and words.settles(lead) > 1.5
    assert words.whole(lead, "open Notes") == expected + " open Notes"
    verb = words.whole(lead, "open")
    assert words.stump(verb) == "Open what?"
    assert words.whole(verb, "Notes") == expected + " open Notes"
    assert words.stump(expected + " open Notes") is None


@pytest.mark.parametrize("lead", ["Play a song by", "HEY, Terp, could you play music BY", "Would you mind", "Remind me tomorrow"])
def test_unfinished_requests_keep_listening(lead):
    assert words.continuable(lead + "?") and words.stump(lead) and words.settles(lead) > 1.5
    assert words.is_stop(lead + ". Stop!")
    for rest in ("Stop!", "never mind", "hang up", "yes", "No, open Files", "Actually, pause", "I meant open Notes", "What time is it?"):
        assert words.whole(lead, rest) == rest
    assert words.whole("Type", lead) == "Type " + lead
    assert words.dictated(lead) == lead and not words.continuable("Type " + lead)
    assert not words.continuable(f"“{lead}”")


@pytest.mark.parametrize("action", ["call Ada", "send the invoice", "delete the draft", "write the report", "lock the PC",
                                    "send it", "Please send it.", "delete it", "Please just delete it.", "pay the bill", "cancel my subscription", "shut it down"])
def test_a_reminder_does_not_become_an_immediate_command(action):
    assert words.whole("Remind me tomorrow.", action) == "Remind me tomorrow to " + action
    assert words.whole("Remind me tomorrow.", "Actually, " + action) == "Actually, " + action


@pytest.mark.parametrize("schedule", ["at 6:30 PM", "tomorrow at five", "in ten minutes", "on Monday", "every Friday"])
def test_schedule_alone_cannot_turn_the_followup_into_an_immediate_order(schedule):
    lead = "Remind me " + schedule
    assert words.stump(lead) and words.continuable(lead)
    for suffix in ("", " to"):
        assert words.whole(lead + suffix + ".", "open Notes") == lead + " to open Notes"
    assert not words.continuable(lead + " to open Notes")
    assert not words.continuable('"' + lead + '"')
    assert words.whole(lead, "Cancel that. Open Notes") == "Cancel that. Open Notes"
    assert words.whole(lead, "cancel my subscription") == lead + " to cancel my subscription"


def test_a_reminder_still_accepts_resets_and_distinct_answers():
    for rest in ("Please stop!", "Cancel that.", "Never mind.", "No, send it", "Don't send it", "yes", "What time is it?"):
        assert words.whole("Remind me tomorrow", rest) == rest
    for action in ("to send it", "to cancel the order", "to not send it"):
        assert words.whole("Remind me tonight", action) == "Remind me tonight " + action
    assert words.whole("Type", "send it") == "Type send it"
    assert words.verdict("send it", "Send this message?") == "yes"


@pytest.mark.parametrize("action", [
    "Please type hello", "Please just write the report", "Type “Stop”", "write don't forget",
    "Stop the timer", "Please stop the music.", "stop by the store", "Stop at the next stop.", "Cancel the alarm",
    "send it", "Please delete it",
])
def test_reminder_content_takes_precedence_over_command_words(action):
    assert words.whole("Remind me tomorrow.", action) == "Remind me tomorrow to " + action
    assert words.whole("Remind me tonight", "to " + action) == "Remind me tonight to " + action
    assert words.whole("Remind me tomorrow", "Actually, " + action) == "Actually, " + action


@pytest.mark.parametrize("rest", [
    "Stop", "Please stop!", "Stop it.", "Stop listening", "Please cancel that", "Never mind",
    "Stop. Open Files", "Cancel, open Notes", "No, type hello", "Can you write hello?",
    "Instead, stop the music", "What time is it?", "yes",
])
def test_reminder_still_allows_stop_and_a_fresh_request(rest):
    assert words.whole("Remind me tomorrow", rest) == rest
    assert words.whole("Remind me tomorrow to", rest) == rest


@pytest.mark.parametrize("day", ["today", "tomorrow", "tonight"])
def test_a_pause_after_to_still_needs_the_reminder_action(day):
    when = words.whole("Remind me", day)
    assert words.reminder_start(when)
    prefix = words.whole(when + ".", "to")
    assert prefix == f"Remind me {day} to"
    assert words.reminder_start(prefix) and words.continuable(prefix)
    assert words.stump(prefix) and words.settles(prefix) > 1.5
    assert words.whole(prefix, "um") == prefix
    assert words.is_stop(prefix + ". Stop!")
    assert not words.reminder_start("Type " + prefix) and not words.reminder_start(f"“{prefix}”")
    for action in ("call Ada", "send it", "stop talking", "open Notes", "Please type hello"):
        goal = prefix + " " + action
        assert words.whole(prefix + "…", action) == words.whole(prefix, "to " + action) == goal
        assert not words.reminder_start(goal) and not words.continuable(goal)
    for change in ("Not now", "No thanks", "I don't want that", "Actually, open Files", "Cancel. Open Notes"):
        assert words.whole(prefix, change) == change


@pytest.mark.parametrize("start", ["Are you able to find?", "Please find me a specific…", "Could you look up a particular",
                                   "Can you find a printer instead of just doing a basic"])
def test_search_missing_a_noun(start):
    assert words.continuable(start) and words.stump(start)
    assert words.is_stop(start + ". Stop!")
    for rest in ("Stop!", "Open Files", "Actually, play music", "What time is it?", "Are you able to find a book?"):
        assert words.whole(start, rest) == rest
    assert words.whole("Type", start) == "Type " + start and words.dictated(start) == start
    assert not words.continuable("Type " + start)


@pytest.mark.parametrize("text", ["Are you able to find it?", "Can you find me a specific GPU?", "Find a basic recipe",
                                 "Look up a particular word", "Find vitamin A", "Play a specific", "Type a basic", "What can you find?"])
def test_finished_or_unrelated_search(text):
    assert not words.continuable(text) and not words.stump(text)


def test_search_continuations_are_distinct_from_new_orders():
    for lead in ("Find a specific", "Can you find"):
        for description in ('“Open Files”', '"What is Love?"', '“What is Love?”', 'Open-source GPU driver', 'GPU instead of a laptop'):
            assert words.whole(lead, description) == lead + " " + description
        for order in ("Search for tickets", "Open Files", "Stop", "No, open Notes instead of Files", "Are you there?", "Hey, are you still there?", "Shut it down"):
            assert words.whole(lead, order) == order
    for title in ("Find a file named The Basic.", "Find a book called A Simple", "Look up the article titled The Specific"):
        assert not words.continuable(title)


@pytest.mark.parametrize("description", [
    "GPU that is not too expensive", "GPU that's not too expensive", "GPU which isn't too expensive",
    "GPU with no fan", "GPU but not a laptop",
])
def test_a_negative_search_qualifier_is_not_a_refusal(description):
    lead = words.whole("Find", "a specific")
    assert lead == "Find a specific" and words.continuable(lead)
    assert words.verdict(description) == "no"  # approval rules stay conservative
    goal = words.whole(lead, description)
    assert goal == lead + " " + description and not words.continuable(goal)


@pytest.mark.parametrize("hour", range(24))
def test_a_reminder_with_a_pause_is_joined_at_any_hour(hour, monkeypatch):
    class Clock(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2027, 3, 10, hour, 40)

    for module in (words, when):
        monkeypatch.setattr(module, "dt", types.SimpleNamespace(datetime=Clock, date=dt.date, time=dt.time, timedelta=dt.timedelta))
    tomorrow = words.whole("Remind me tomorrow.", "feed the cat at noon")
    assert tomorrow == "Remind me tomorrow to feed the cat at noon"
    step = when.asked(words.clean(tomorrow))
    if hour < 4:
        assert step is None  # the date is still ambiguous when scheduling
    else:
        assert (step["on"], step["at"]) == ("2027-03-11", "12:00")
    if hour < 12:
        today = words.whole("Remind me today.", "feed the cat at noon")
        assert today == "Remind me today to feed the cat at noon"
        step = when.asked(words.clean(today))
        assert (step["on"], step["at"]) == ("2027-03-10", "12:00")


def test_a_search_still_accepts_a_separate_refusal_or_new_command():
    for rest in ("Not now", "No thanks", "I don't want that", "Stop!", "Never mind", "Actually, open Files",
                 "Open Files", "Search for tickets", "Can you find a GPU that is not too expensive?"):
        assert words.whole("Find a specific", rest) == rest


@pytest.mark.parametrize("tail", [
    "Can opener with a soft grip", "Will Smith movies",
    '“Do It with Madonna”', '"No Time to Die"', '“Thanks, but Not Now”', '"Open Files"',
    "Do It with Madonna", "GPU with no fan", "All Right Now with no vocals",
    "Do It with no vocals", "Right Now without lyrics", "Today with no ads",
    "laptop but not a tablet", "a book but not a new one", '“Yeah, but Not Now”',
])
def test_a_search_title_is_not_an_answer(tail):
    assert words.whole("Find a specific", tail) == "Find a specific " + tail


@pytest.mark.parametrize("tail", [
    "Thanks, but not now.", "Thank you but not today", "OK, but not now", "No, not that one",
    "Okay thanks, but not now", "Well, thank you, but not today", "Sure, but not now",
    "Yeah, but not now", "Yup, but not this time.", "Absolutely, but not that one",
    "Thank you for asking, but not right now", "Sounds good, but not today thanks",
    "Yes, do it", "Don't do that", "No thanks, I'd rather not", "Stop!",
])
def test_a_polite_answer_still_ends_the_search(tail):
    assert words.whole("Find a specific", tail) == tail


@pytest.mark.parametrize("tail", [
    "restaurant open tomorrow but not tonight", "hotel with rooms available on Friday, but not today.",
    "movie showing tomorrow afternoon but not right now", "store that's open today but not tonight",
    "trains from Miami leaving tomorrow but not tonight", "restaurants that are open tomorrow but not today",
])
def test_a_time_exclusion_can_narrow_a_search(tail):
    goal = words.whole("Find a specific", tail)
    assert goal == "Find a specific " + tail and not words.continuable(goal)


@pytest.mark.parametrize("tail", [
    "Maybe tomorrow but not tonight", "Do it tomorrow but not today", "Let's search tomorrow but not now",
    "I'll be available tomorrow but not tonight", "Let's open tomorrow but not tonight",
    "Are there any restaurants open tomorrow but not tonight?",
    "Can the restaurant be open tomorrow but not tonight?",
    "The search can wait until I'm available tomorrow but not tonight",
    "The search can wait until the shop is open tomorrow but not tonight",
    "Only when we're available tomorrow but not tonight", "My coworkers are available tomorrow but not tonight",
    "Is the restaurant open tomorrow?", "Are any restaurants open tomorrow",
    "Open Notes tomorrow but not tonight", "Restaurant. Open tomorrow but not tonight",
    "Actually, find a restaurant open tomorrow but not tonight", "Cancel that", "Stop!",
])
def test_a_postponement_or_new_order_is_not_a_time_qualifier(tail):
    assert words.whole("Find a specific", tail) == tail


def test_a_comparison_in_a_search_is_not_a_correction():
    before = "Could you find me a particular"
    assert words.whole(before, "book instead of a magazine") == before + " book instead of a magazine"
    more = words.whole(before, "book instead of doing a basic")
    assert words.whole(more, "search on the web") == more + " search on the web"
    assert words.whole(more, "Actually, search for notes") == "Actually, search for notes"
    for correction in ("Instead, open Files", "No, open Files instead of Notes", "Wait, don't do that"):
        assert words.whole(before, correction) == correction


def test_by_needs_an_artist_only_in_a_request():
    assert words.whole("PlAy MUSIC by…", "Björk.") == "PlAy MUSIC by Björk."
    for order in ("Open Files", "Please send the email", "Lock my PC", "Take a screenshot", "Save this file", "Next"):
        assert words.whole("Play a song by", order) == order
    for text in ("Who is this song by?", "Who’s it by?", "When is it due by?", "Play a song by Adele.", "Play As Time Goes By", "Play.", "Remind me tomorrow to call Ada."):
        assert not words.continuable(text) and not words.stump(text)


@pytest.mark.parametrize("lead", ["Play me a song by", "Play us some music by", "Could you play me a track by"])
def test_pause_before_a_requested_artist(lead):
    assert words.stump(lead) and words.continuable(lead)
    assert words.whole(lead, "Björk") == lead + " Björk"
    assert words.whole(lead, "Stop") == "Stop"
    assert not words.continuable(lead + " Björk")
    assert not words.continuable("Type " + lead)


def test_want_you_to_across_pauses():
    assert words.whole("I want you", "to open Notes") == "I want you to open Notes"
    assert words.whole("I want", "open Notes") == "I want to open Notes"
    assert words.whole("I need", "a new keyboard") == "I need a new keyboard"
    assert words.whole("I need", "open source software") == "I need open source software"
    assert words.whole("I want you", "open source code") == "I want you to open source code"
    assert words.whole("I need you", "open source code") == "I need you to open source code"
    assert words.whole("I want", "Will you close the window") == "Will you close the window"
    assert words.whole("I want you", "um") == "I want you"
    more = words.whole("I want you", "to")
    assert words.starter(more) and words.whole(more, "open Notes") == "I want you to open Notes"
    assert words.whole("I want you to open", "don't open Notes") == "don't open Notes"


@pytest.mark.parametrize("lead", ["Are you able to find?", "Can you find a specific.", "A particular…",
                                  "Look for a different", "12 gig GPU instead of just doing a basic",
                                  "12 gig GPU instead of just doing a", "Find a card rather than doing an"])
def test_search_lacks_an_object(lead):
    assert words.continuable(lead) and words.stump(lead)
    assert words.whole(lead, "graphics card") == lead.rstrip("?.…") + " graphics card"
    for other in ("Stop", "Cancel", "Actually, open Notes", "Remind me tomorrow to call Ada", "What time is it?", "yes"):
        assert words.whole(lead, other) == other
    assert not words.continuable("Type " + lead) and not words.continuable(f"“{lead}”")


@pytest.mark.parametrize("rest", ["Stop.", "Cancel!", "never mind", "hang up", "yes", "no", "don't open Notes", "What time is it?", "Could you open Files?", "Type “Stop.”"])
def test_new_words_replace_the_lead_in(rest):
    assert words.whole("I want you", rest) == rest


@pytest.mark.parametrize("lead", ["Can you find uh", "Can you find a, um", "Find a specific uh…", "Look for umm.",
                                  "Are you able to find A specific twelve gig GPU instead of doing just a",
                                  "Find a card rather than doing just", "Find a card instead of doing", "Find a card instead of doing just a basic, uh"])
def test_a_search_heard_with_a_hum_or_in_another_order_waits(lead):
    """From a real microphone: "find a", said slowly, came back as "find uh"."""
    from terp.voice.ears import patience
    assert words.continuable(lead) and words.stump(lead) and patience(lead) == 2.0
    first = lead.rstrip(".…")
    assert words.whole(lead, "good pancake recipe.") == first + " good pancake recipe."
    for other in ("Stop", "Cancel", "Open Files", "Actually, go back", "What time is it?", "no"):
        assert words.whole(lead, other) == other
    for complete in ("Type " + lead, first + " pancake recipe", f"“{lead}”"):
        assert not words.continuable(complete)


@pytest.mark.parametrize("title", ["um", "A specific uh", "Instead of doing", "Instead of doing just a"])
def test_a_song_title_can_end_like_a_pause(title):
    assert not words.continuable("Find a song called " + title)


def test_search_as_a_noun_after_doing_just_a():
    for lead in ("Find a GPU instead of doing just a basic", "Find a GPU instead of doing just a basic uh"):
        assert words.whole(lead, "search") == lead + " search"
        assert words.whole(lead, "search on the web") == lead + " search on the web"


def test_a_hesitation_does_not_hide_a_new_order():
    lead = "Find a GPU instead of doing just a basic uh"
    for rest in ("Stop", "Cancel", "Open Files", "Actually, search for cats", "Um, stop"):
        assert words.whole(lead, rest) == rest
    assert words.whole("A specific uh", "laptop") == "A specific uh laptop"


def test_search_comparison_pause():
    for lead in ("Search for a laptop faster than a", "Find a keyboard cheaper than", "Look for a monitor larger than the"):
        assert words.stump(lead) and words.continuable(lead)
        assert words.whole(lead, "Chromebook") == lead + " Chromebook"
        assert words.whole(lead, "Open Files") == "Open Files"
        assert not words.continuable("Type " + lead)
        assert not words.continuable(lead + " Chromebook")
    assert not words.continuable("Find a song called Better Than")
    for literal in ("Type than", "Write than", "Say than", "Enter than", "Type faster than", "Search for a song named Better Than"):
        assert not words.search_fragment(literal)


@pytest.mark.parametrize("clause,rest", [("instead of", "just doing a basic search?"),
                                         ("instead of just", "doing a basic search?"),
                                         ("instead of just doing", "a basic search?"),
                                         ("instead of doing", "just a basic search?"),
                                         ("instead of doing just", "a basic search?")])
def test_search_waits_for_the_alternative_at_capture_time(monkeypatch, clause, rest):
    from types import SimpleNamespace
    from terp import app

    clock = 100.0
    monkeypatch.setattr(app, "time", SimpleNamespace(monotonic=lambda: clock, time=lambda: clock + 50000))
    requests = []
    a = app.Assistant(SimpleNamespace(settings={}, pilot=None, voice=None, services=None, routine=lambda t: None))
    a.open, a.phase, a._request = True, "listening", requests.append
    parts = ("Are you able to find", "A specific", "12 gig GPU " + clause)
    for fragment, gap in zip(parts, (0, 9, 5)):
        clock += gap
        a._captured(fragment, True, clock - .25)
        assert a.begun and not requests
    clock += 4
    a._captured(rest, True, clock - .25)
    assert not a.begun and [q.goal for q in requests] == [" ".join((*parts, rest))]

    lead = " ".join(parts)
    for new in ("Stop", "Cancel", "Actually, open Notes", "What time is it?"):
        assert words.whole(lead, new) == new
    for complete in ("Type " + lead, "Find a song called " + clause, "Find a GPU instead of a laptop", f"“{lead}”"):
        assert not words.continuable(complete)


@pytest.mark.parametrize("lead,rest", [
    ("Can you find uh", "good pancake recipe"),
    ("Could you look up, umm?", "a recipe for pancakes"),
    ("Find me a, uh", "pancake recipe"),
    ("Are you able to find a specific twelve gig GPU instead of doing just a", "basic search"),
    ("Look for a laptop rather than doing just an", "online search"),
    ("Find a GPU instead of doing just a basic", "search online"),
    ("What is the difference between a lake and a", "pond"),
    ("What's the difference between a lake and an", "ocean?"),
    ("Can you explain the difference between a lake and the", "sea?"),
])
def test_thinking_gap_between_final_reads(monkeypatch, lead, rest):
    from types import SimpleNamespace
    from terp import app

    now = 100.
    monkeypatch.setattr(app, "time", SimpleNamespace(monotonic=lambda: now, time=lambda: now + 50000))
    sent = []
    a = app.Assistant(SimpleNamespace(settings={}, pilot=None, voice=None, services=None, routine=lambda _: None))
    a.open, a.phase, a._request = True, "listening", sent.append
    a._captured(lead, True, now - .25)
    assert a.begun and not sent
    now += 5
    a._captured(rest, True, now - .25)
    assert not a.begun and [n.goal for n in sent] == [lead.rstrip("?.") + " " + rest]
    assert words.is_stop(lead + ". Stop.")
    for change in ("Stop", "Cancel", "No thanks", "Yes", "Actually, open Notes", "What time is it?", "Open Files", "Um, open Files"):
        assert words.whole(lead, change) == change
    assert not words.continuable("Type " + lead) and not words.continuable(f'“{lead}”')


@pytest.mark.parametrize("text", [
    "What time is it?", "Can you find a good pancake recipe?", "Can you find it, uh?",
    "Find the ER", "Find vitamin A", "Find a track called Uh", 'Search for "Uh"', "Find a GPU instead of doing just a basic search",
    "What is the difference between a lake and a pond?", "What's the difference between vitamin B and A?",
    "What is the difference between B and A?", "Explain vitamin A", "Type what is the difference between a lake and a",
    "Remind me tomorrow to find uh", "Type can you find uh", "No, don't find uh", "Stop", "Yes, cancel that",
])
def test_a_complete_question_or_literal_is_not_a_thinking_gap(text):
    assert not words.waiting_for_more(text) and not words.continuable(text)


def test_polite_wish_pause():
    for lead in ("I'd like you to", "I’d like you to", "I would like you to"):
        assert words.continuable(lead) and words.stump(lead)
        assert words.whole(lead, "open Notes") == lead + " open Notes"
        assert words.whole(lead, "Cancel") == "Cancel"
        assert not words.continuable('"' + lead + '"')
        assert not words.continuable(lead + " open Notes")


@pytest.mark.parametrize("lead,expected", [("I need to…", "I need to"), ("I'd like to", "I'd like to"), ("I would like you to", "I would like you to"), ("Let me", "Let me"), ("We should", "We should")])
def test_thinking_pauses_keep_an_unfinished_request_together(lead, expected):
    assert words.continuable(lead) and words.stump(lead) and words.settles(lead) > 1.5
    verb = words.whole(lead, "open")
    assert verb == expected + " open" and words.stump(verb) == "Open what?" and words.settles(verb) > 1.5
    assert words.whole(verb, "the browser") == expected + " open the browser"
    assert not words.continuable(expected + " open the browser")


def test_a_thinking_pause_after_an_auxiliary_keeps_waiting():
    for lead in ("What is", "How do", "Why did", "When are"):
        assert words.continuable(lead) and words.stump(lead) and words.settles(lead) > 1.5
        assert words.whole(lead, "the report") == lead + " the report"
        assert not words.continuable(lead + " the report")


@pytest.mark.parametrize("text", ["I need to open umm", "What is uhh", "Let me hmm"])
def test_a_thinking_filler_still_waits(text):
    assert words.settles(text) > 1.5


def test_contracted_comparison_pause():
    for lead in ("I’d like a 12 gig GPU instead of just doing a basic", "I'd like a laptop rather than doing a simple"):
        assert words.continuable(lead) and words.stump(lead)
        assert words.whole(lead, "search") == lead + " search"
        assert not words.continuable("Type " + lead)
        assert not words.continuable("“" + lead + "”")
        assert words.whole(lead, "Stop") == "Stop"


def test_stop_can_be_heard_with_the_lead_in():
    for t in ("I want you. Stop.", "How about… cancel!", "Can you? Never mind."):
        assert words.is_stop(t)
    for t in ("How about stop the music?", "I want you to type stop", "Can you cancel", "Can you cancel the meeting?", "How about 'stop'?", "How about “stop”"):
        assert not words.is_stop(t)


@pytest.mark.parametrize("lead", ["Find a specific", "Play a song by", "Remind me tomorrow", "Would you mind"])
def test_explicit_stop_after_a_pause(lead):
    for end in ("Please stop!", "Cancel that.", "Please cancel it!"):
        assert words.is_stop(f"{lead}. {end}")
        assert not words.is_stop(f'Type {lead}. {end}')
        assert not words.is_stop(f'{lead}. "{end}"')
    assert not words.is_stop(f"{lead}. Cancel that meeting.")


@pytest.mark.parametrize("t", ["Can you", "I want you", "How about"])
def test_lead_in_as_literal_text(t):
    assert words.dictated(t) == t and words.stump("Type " + t) is None
    assert not words.starter(f"“{t}”")
    assert words.whole("Type", t) == "Type " + t


def test_settles():
    assert words.settles("is it done?") < 1 < words.settles("I was thinking about this") < words.settles("open Files and")


def test_mend():
    assert words.mend("hey turp, open fire fogs") == "Hey Terp, open Firefox" and words.mend("turb pilot") == "TerpPilot" and words.mend("start O B S") == "start OBS" and words.mend("open a tarp") == "open a tarp"


def test_being_there_is_all_of_it():
    assert words.only_goes("Could you get Notes up for me?")
    assert words.only_goes("Show me my calculator.", "Calculator")
    assert not words.only_goes("Show me the total due", "Invoice")
    assert words.wants_front("I need my contacts in front", "Contacts")
    assert not words.wants_front("I need my contacts in front", "Tasks")
    for t in ("switch to my contacts", "Okay, go back to the letter.", "could you bring up the delivery note", "show me the other window", "could you switch over to my contacts", "back to the letter", "return to Contacts", "take me back to Notes"):
        assert words.only_goes(t)
    for t in ("Fill in this claim from the insurance letter and save it.", "take his number from the contacts", "go to the contacts and copy his number", "open the contacts, copy his number",
              "Show me Sam's phone number in Contacts", "Show me the total from the invoice", "Go to the contacts to get Sam's number", "Switch to Contacts to check his email", "Switch to Contacts to get his email",
              "Back up my files", "Return the item", "Show me the total on the invoice", "Open the file with the bill", "Show me the price of the lamp", "Open the form for Sam",
              "Show me the mail about the trip", "Go to the form into which his number belongs"):
        assert not words.only_goes(t)


def test_what_is_asked():
    assert words.wants_words("what is this?") and words.wants_words("read me the headline") and not words.wants_words("can you open Files?") and not words.wants_words("close this")
    for t in ("open Paint and draw me a mouse", "open notepad, then type hello", "no wait, type meeting at noon and save it"):
        assert words.goes_on(t)
    for t in ("open Paint", "open the drag and drop folder", "open Paint and Notepad", "No, just open the zed folder", "and then save it"):
        assert not words.goes_on(t)


def test_best_row():
    all_ = rows(("button", "Save"), ("button", "Save as…"), ("link", "Notifications (3 unread)"), ("row", "Robin (direct message), Offline"), ("button", "Follow"), ("text", "Refund policy"), ("button", "Export", dict(enabled=False)), ("button", "7"), ("button", "New"), ("link", "Shorts"), ("button", "Shorts"), ("button", "Subscribed"), ("button", "Calendar"))
    name = lambda n, **k: (r.id if (r := words.best_row(n, all_, **k)) else None)
    assert name("save") == 1 and name("save as") == 2 and name("notifications") == 3 and name("alerts") == 3 and name("robin") == 4 and name("7") == 8 and name("new") == 9
    assert name("unfollow") is None and name("subscribe") is None and name("export") is None and name("refund policy") is None and name("refund policy", any=True) == 6 and name("") is None and name("nothing") is None
    assert name("shorts") is None and name("shorts", going=True) == 10 and len(words.rows_named("shorts", all_)) == 2 and name("calender") == 13
    same = rows(("link", "Home", dict(url="https://x.com/home")), ("link", "Home", dict(url="https://x.com/home")))
    assert words.best_row("home", same).id == 1             # the same place twice is one


def test_alike():
    assert words.alike("robin", "robin") == 1 and words.alike("abc", "xyz") == 0 and words.alike("calendar", "calender") > .8


@pytest.mark.parametrize("t,want", [("Öffne bitte Firefox", "open Firefox"), ("abre YouTube", "open YouTube"), ("ouvre-moi Spotify", "open Spotify"), ("abra o Firefox", "open Firefox"), ("apri Firefox", "open Firefox"), ("cierra la ventana", "close it"), ("ferme cet onglet", "close this tab"),
                                    ("Lautstärke auf dreißig", "volume to 30"), ("nach unten scrollen", "scroll down"), ("clique em Salvar", "click Salvar"), ("drück auf Speichern", "click Speichern"), ("vai alla pagina Impostazioni"[:0] or "chiudi Spotify", "close Spotify"), ("ouvre le navigateur", "open browser"),
                                    ("pon un temporizador de diez minutos", "set a timer for 10 minutes"), ("capture d'écran", "take a screenshot")])
def test_other_languages(t, want):
    assert words.english(t) == want


@pytest.mark.parametrize("t", ["ich habe gestern die Tür geöffnet", "öffne nicht", "abre la", "warum ist das offen?", "was ist das", "mein Fenster ist kaputt", "la ventana está abierta", "je ferme la porte demain matin", "how are you", "open Firefox", "ouvre ça", "no abras Firefox", "¿puedes explicar esto?", "él abre la puerta", "", "suche"])
def test_other_languages_left_alone(t):
    assert words.english(t) is None


def test_quick_even_when_it_is_long():
    words.warm()
    for t in ("thank you " * 60, "stop no wait " * 40, "ok " * 200, "und " * 200, "a " * 500, "hold on " * 70 + "x", "right well okay no yeah " * 30, "por favor " * 60):
        s = time.perf_counter()
        words.is_stop(t), words.is_goodbye(t), words.verdict(t), words.mode(t), words.stump(t), words.english(t), words.settles(t), words.is_enough(t), words.ends_dictation(t)
        assert time.perf_counter() - s < .05, t[:30]


@pytest.mark.parametrize("tail", ["instead of, um", "versus", "versus, uh", "rather than, hmm", "instead of the", "vs."])
def test_a_thinking_pause_before_the_other_search_subject(tail):
    from terp.voice.ears import patience
    lead = "Find coffee " + tail
    assert words.continuable(lead) and patience(lead) == 2.0
    assert words.whole(lead, "tea") == lead.rstrip(".") + " tea"
    for order in ("Stop", "Cancel", "Open Files", "Actually, go back"):
        assert words.whole(lead, order) == order
    for complete in ("Type " + lead, "Find a song called " + tail, lead + " tea", f'Find "{lead}"'):
        assert not words.continuable(complete)


@pytest.mark.parametrize("lead,order", [
    ("Find", "Um, open Files."), ("Play a song by", "Uh, what time is it?"),
    ("Find a specific", "Erm, is the meeting over?"), ("Find", "Hmm, actually, play music."),
])
def test_a_filler_cannot_make_a_new_order_a_search_term(lead, order):
    assert words.whole(lead, order) == order
    assert words.whole("Type", order) == "Type " + order
    assert words.whole(lead, "Um.") == lead
    assert words.whole(lead, "Um, Adele") == lead + " Um, Adele"


@pytest.mark.parametrize("order", ["Well, open Files.", "Oh, um, open Files.", "Uh, well, what time is it?"])
def test_conversation_before_a_fresh_order_is_not_a_search(order):
    assert words.whole("Find", order) == order
    assert words.whole("Type", order) == "Type " + order
    assert words.whole("Find", "Well, open source tools") == "Find Well, open source tools"
    assert words.whole("Find", '"Well, open Files"') == 'Find "Well, open Files"'
    assert words.whole("Find", "Well Tempered Clavier") == "Find Well Tempered Clavier"
    assert words.whole("Find", "Just Dance") == "Find Just Dance"
