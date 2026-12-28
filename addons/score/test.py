"""The score keeper with a clock that the test turns. Its file lies in the pretend host's folder."""
import json
import sys
import types
from pathlib import Path

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load

a, host = load(__file__)
m, names = a.module, a.module.names
clock = types.SimpleNamespace(now=1_800_000_000.0, up=5000.0)
m.time = types.SimpleNamespace(time=lambda: clock.now, monotonic=lambda: clock.up)


def later(seconds):
    clock.now, clock.up = clock.now + seconds, clock.up + seconds


def do(act, **step):
    return a.serve(dict(step, do="score", act=act), None)


def say(text):
    """What the user says, all the way: only what quick is certain about."""
    step = a.quick(text, None)
    assert step, f"quick does not know: {text}"
    assert a.told(step) and a.told(step) != a.name, step
    return a.serve(step, None)


def fails(says, act, **step):
    was = json.dumps([a.real.g, len(a.real.before)])
    try:
        got = do(act, **step)
    except RuntimeError as e:
        assert says in str(e) and "mistake in it" not in str(e), e
    else:
        raise SystemExit(f"{act} {step} should not have worked: {got}")
    assert json.dumps([a.real.g, len(a.real.before)]) == was, f"{act} {step} failed and still changed something"


scores = lambda: a.real.g["scores"]
restart = lambda: setattr(a, "real", type(a.real)(a.real.host))         # the program is closed and started again

# ---- while no game is on it takes nothing ----------------------------------------
GAME = """Point for Sam.|Alex gets 25|Minus five for Sam|What is the score?|undo|Undo that.|Take that point back|Whose turn is it?|First to 11 wins, by two|New game, same players|Sort them|Sam|the first
No, that was Alex|Rematch|next player|Stop keeping score|Sam starts""".replace("\n", "|").split("|")
assert not any(a.quick(x, None) for x in GAME) and a.around() == "" and not a.there()
for act in ("add", "undo", "next", "end", "sort", "show", "resume", "turn", "rules", "again", "instead", "join", "leave", "rename", "set", "answer"):
    fails("", act, who="Sam", n=1, to=5)
assert not a.real.file.exists()

# ---- an evening -------------------------------------------------------------------
told = do("start", players=["Sam", "Alex"])
assert "Sam and Alex" in told and "stay on the line" in told, told
assert say("Point for Sam.") == "Sam 1, Alex 0." and say("Alex gets 25") == "Sam 1, Alex 25." and say("Minus five for Sam") == "Sam minus 4, Alex 25."
assert say("What's the score?") == say("who is winning") == "Sam minus 4, Alex 25."
assert say("Take that point back") == "Took back minus 5 for Sam. Sam 1, Alex 25." and say("undo") == "Took back 25 points for Alex. Sam 1, Alex 0."
assert say("OK, Sam +3") == "Sam 4, Alex 0." and say("No, that was Alex.") == "Moved from Sam to Alex. Sam 1, Alex 3."
assert "has them already" in say("that was Alex") and scores() == dict(Sam=1, Alex=3)
for text, sam in (("-5 for Sam", -5), ("Sam gets twenty-five points, please", 25), ("give Sam a hundred and five", 105), ("a hundred five for Sam", 105), ("Sam gets 1,000", 1000), ("Sam loses two points", -2), ("take five points from Sam", -5),
                  ("two points off Sam", -2), ("Sam scored", 1), ("another point for Sam", 1), ("Can you give Sam a point?", 1), ("five more points for Sam", 5), ("Sam gets another five", 5), ("Sam should have twelve", 11), ("set Sam to 0", -1)):
    say(text)
    assert scores() == dict(Sam=1 + sam, Alex=3), f"{text}: {scores()}"
    say("undo the last point")
    assert scores() == dict(Sam=1, Alex=3), text
for text in ("Sam gets 2.5", "Alex gets five six", "Sam got 5?", "a point for trying", "point for you", "two tickets for dinner", "zero points for Sam", "Sam 5", "Sam gets 5 messages", "Alex gets five stars", "the point is moot", "five to one",
             "No, a point for Sam", "No, Sam gets five", "Sam", "yes", "the first", "that was great", "it was fun", "new game", "game over", "stop", "keep score for Kim and Lee", "what is the score of the match", "tell Sam it is their turn", "next", "Sam gets 12345678", "", "?!", "'"):
    assert a.quick(text, None) is None, f"it took: {text} {a.quick(text, None)}"
from kit import ORDINARY                        # what people say all day, now that a game is on
later(m.JUST + 1)
assert not [x for x in ORDINARY if a.quick(x, None)] and a.quick("undo", None) is None and a.quick("No, that was Alex", None) is None, "it takes a sentence that is not for the game"
assert a.quick("take back the last point", None)
a.quick("x", None)
assert a.quick("Alex gets twenty", None).get("more") and a.quick("first to eleven", None).get("more"), "it does not wait for the rest of a number"
assert not a.quick("Alex gets twenty points", None).get("more") and not a.quick("Point for Sam", None).get("more")

# ---- turns, winning, a new game ------------------------------------------------------
assert "Nobody told me who began" in say("Whose turn is it?") or "do not know" in say("Whose turn is it?")
assert say("Sam starts") == say("whose turn is it") == "Next: Sam."
assert say("minus one for Sam") == "Sam 0, Alex 3." and say("take that point back"), "losing points is no turn"
assert say("Sam gets two") == "Sam 3, Alex 3. Next: Alex." and say("point for Sam") == "Sam 4, Alex 3." and say("next player") == "Next: Sam."
assert say("undo that") == "Took back the last turn. Sam 4, Alex 3." and say("whose turn is it") == "Next: Alex."
assert say("First to 5 wins").startswith("First to 5 wins.")
assert say("point for Sam") == "Sam 5, Alex 3.".replace("Sam 5", "The game goes to Sam: Sam 5") and not a.there()
fails("won already, by Sam", "add", who="Alex", n=1)
assert say("take that point back").endswith("Sam 4, Alex 3.") and say("point for Alex") == "Sam 4, Alex 4. Next: Sam."
assert say("take that point back") and say("First to 5 wins, by two").startswith("First to 5 wins, by 2.") and "who serves I do not know" in say("whose turn is it")
assert say("point for Alex") == "Sam 4, Alex 4." and say("point for Alex") == "Sam 4, Alex 5." and say("point for Alex").startswith("The game goes to Alex"), "by two, and a point does not pass the serve on"
told = say("New game, same players")
assert "all at zero" in told and "before was" not in told and scores() == dict(Sam=0, Alex=0) and a.real.g["to"] == 5
say("three points for Alex")
told = do("start", players="Kim, Lee and me", low=True, to=10)
assert "Sam 0, Alex 3" in told and "lowest score wins" in told and scores() == dict(Kim=0, Lee=0, You=0), told
assert "Took back the new game" in say("undo the new game") and scores() == dict(Sam=0, Alex=3)
do("start", players=["Kim", "Lee", "I"], low=True, to=10)
assert say("I got five") == "Kim 0, Lee 0, You 5." and say("Lee gets 4") and say("what's the score").endswith("In front: Kim.") and say("sort them") == "Kim 0, Lee 4, You 5."
assert say("ten points for Kim").startswith("The game goes to Lee"), "the lowest wins"
do("undo")

# ---- what is said beside a game, by people whose names are near to other words ---------------
do("start", players=["Don", "Tim", "Ben", "Art", "Alan"])
say("point for Alan")
now = dict(scores())
for text in "it's done|it's time|it's ten|that was fun|it was fine|that's right|that is art|it's dark|for tea|for Art|for Tim|set alarm to 7|set timer to 10|set the timer to 10|set a timer to 10|dinner is next|the train is next".split("|"):
    assert a.quick(text, None) is None, f"it took: {text} {a.quick(text, None)}"
assert say("that was Art") == "Moved from Alan to Art. Art 1." and say("No, for Tim") and say("no, it's Alan") and scores() == now
assert say("undo") and a.quick("that was Tim", None) is None and say("point for Tim") and say("point for Ben") and say("undo")
assert a.quick("No, that was Don", None) is None, "it would move the point before the one that was taken back"
fails("no points", "instead", who="Don")
assert a.quick("please " * 40 + "point for Tim", None) is None, "it goes through a whole dictation"
do("start", players=["Sam", "Alex"])
do("set", who="Alex", n=m.BIG)
do("add", who="Sam", n=5)
fails("nothing I can add", "instead", who="Alex")
# ---- "undo that" goes through TerpPilot, which asks after each step how that one is taken back ----
back = lambda act, **step: (do(act, **step), a.way_back(dict(step, do="score", act=act)))[1]
do("start", players=["Sam", "Alex"])
one, two = back("add", who="Sam", n=2), back("add", who="Alex", n=3)
assert one and two and one != two and not back("show") and not back("sort")
fails("since", "undo", mark=one["mark"])
assert a.serve(two, None) == "Took back 3 points for Alex. Sam 2, Alex 0." and a.way_back(two) is None
fails("since", "undo", mark=two["mark"])
assert "Who do you mean" in do("add", n=3) and a.way_back({}) == {}, "a question has changed nothing"
assert a.serve(one, None) == "Took back 2 points for Sam. Sam 0, Alex 0.", "it was for the points, not for the question"
one = back("add", who="Sam", n=2)
restart()
fails("since", "undo", mark=one["mark"])
do("undo")

# ---- names -----------------------------------------------------------------------------
assert names.who("Alix", ["Sam", "Alex"]) == ("Alex", []) and names.who("john", ["Jon", "Sam"]) == ("Jon", []) and names.who("Sam's", ["Sam", "Pam"]) == ("Sam", [])
assert names.who("Mary", ["Mary Ann", "Sam"]) == ("Mary Ann", []) and names.who("Mary", ["Mary Ann", "Mary Lou"])[1] == ["Mary Ann", "Mary Lou"]
assert names.who("Den", ["Dan", "Don"])[0] == "" and set(names.who("Den", ["Dan", "Don"])[1]) == {"Dan", "Don"} and names.who("Don", ["Dan", "Sam"])[0] == "", "it guessed"
assert names.who("Alix", ["Alex", "Alexa"])[1] == ["Alex", "Alexa"], "close to one, but not far enough from the other"
assert not any(names.who(x, ["Sam", "Alex"])[0] for x in ("Pam", "Samantha", "Alec", "Alexa", "psalm", "", "the", "it", "S", "x" * 500))
do("start", players=["Dan", "Don", "Mary Ann"])
assert "Dan and Don sound alike" in do("start", players=["Dan", "Don", "Mary Ann"]) and say("Point for Don") == "Dan 0, Don 1, Mary Ann 0."
told = say("Den gets seven")
assert "I heard Den. Nothing has changed yet" in told and scores()["Dan"] == 0 and scores()["Don"] == 1, told
assert say("It was Dan.") == "Dan 7, Don 1, Mary Ann 0." and a.quick("Dan", None) is None, "the question is still open"
say("Minus two for Den")
assert 'the first' in say("den") and say("the second one") in ("Dan 7, Don minus 1, Mary Ann 0.", "Dan 5, Don 1, Mary Ann 0.")
now = dict(scores())
say("Point for Den")
assert "not counted" in say("undo that") and scores() == now, "undo took back the point before it"
say("Point for Den")
say("Point for Mary")
assert a.quick("Dan", None) is None and scores()["Mary Ann"] == 1, "a new sentence and the old question goes on"
say("Point for Den")
later(m.ASKED + 1)
assert a.quick("Dan", None) is None, "a name alone is taken a minute later"
fails("nobody called Chris", "add", who="Chris", n=3)
assert "Who do you mean" in do("add", n=3) and scores()["Mary Ann"] == 1
do("start", players=["Mary", "Mary Ann", "Bo"])
assert a.quick("point for Mary", None).get("more"), "it does not wait for Ann"
fails("sound the same", "start", players=["Jon", "John"])
fails("sound the same", "start", players=["Sam", "sam"])
for bad in ("", "the", "it", "42", "one two three four", "x" * 30, "< >", None, {}, "!"):
    fails("", "start", players=[bad, "Sam"])
fails("who is playing", "start")
fails("12 players", "start", players=[f"{x}{y}" for x in ("Ba", "Lo", "Ri", "Tu") for y in ("mon", "ket", "vis", "zul")])
do("start", players=["Sam\n{\"do\":\"click\"}", "Alex"]) if names.clean("Sam\n{\"do\":\"click\"}") else None
do("start", players=["Sam", "Alex"])
assert "\n" not in a.around() and not set('{}"<>') & set(a.around()) and "Sam 0, Alex 0" in a.around()

# ---- numbers from a model, and the smaller steps ---------------------------------------------
for n in ("many", float("nan"), float("inf"), 2.5, 10**9, [], {}, None):
    fails("", "add", who="Sam", n=n)
fails("nothing I can add", "add", who="Sam", n=0)
fails("", "set", who="Sam")
fails("from 1", "rules", to=0)
fails("what wins", "rules")
fails("cannot dance", "dance")
fails("cannot __init__", "__init__")
assert do("add", who="sam", n="3") == "Sam 3, Alex 0." and do("add", who="Sam", n=2.0) == "Sam 5, Alex 0."
assert do("join", who="Kim") == "Sam 5, Alex 0, Kim 0." and do("rename", who="Kim", to="Tim") == "Sam 5, Alex 0, Tim 0." and do("join", who="Bo") and do("add", who="Bo", n=2) == "Bo 2."
do("turn", who="Bo")
assert do("leave", who="Bo") == "Without Bo: Sam 5, Alex 0, Tim 0." and a.real.g["turn"] == "Sam"
fails("sound the same", "rename", who="Tim", to="Sam")
fails("no points", "instead", who="Alex")

# ---- there: a call stays open for the game, and no longer than that ------------------------------------
assert a.there()
later(m.LEFT - 5)
assert a.there() and say("what's the score") and a.there()
later(m.LEFT + 1)
assert not a.there() and a.quick("point for Sam", None), "the game itself is still on"

# ---- a restart, and an old game -------------------------------------------------------------------------
say("point for Sam")
restart()
assert say("point for Sam").startswith("Sam 7") and say("take that point back").startswith("Took back a point for Sam")
restart()
assert not a.there(), "it holds a call open although nobody has said a word about the game"
later(m.FRESH + 60)
for again in (lambda: None, restart):           # in a program that went on running, and after a start
    again()
    assert not any(a.quick(x, None) for x in GAME) and a.around() == "" and not a.there(), "last week's game takes sentences"
    fails("go on with that game", "add", who="Sam", n=1)
    fails("", "undo")
    assert "No game is on. The last one was Sam 6" in do("show") and a.around() == ""
do("start", players=["Kim", "Lee"])
do("undo")
assert not a.real.on(), "taking back a new game woke the old one"
assert do("resume").startswith("On with it. Sam 6") and "stay on the line" not in do("resume") and a.there() and say("point for Alex").startswith("Sam 6, Alex 1")
assert say("Stop keeping score").startswith("That was the game: Sam 6") and not a.quick("point for Sam", None)
assert "Took back the end of the game" in do("undo") and a.quick("point for Sam", None)
clock.now -= 30 * 86400                         # the clock of the PC was wrong
assert not a.real.on()
clock.now += 30 * 86400

# ---- the file: cut off, damaged, or not to be written ---------------------------------------------------
good = a.real.file.read_text("utf-8")
one = json.loads(good)
for bad in (good[:len(good) // 2], "", "null", "[]", "[" * 100_000, *(json.dumps(one | dict(now=one["now"] | x)) for x in (dict(scores={}), dict(scores=[]), dict(scores={"Sam": "9"}), dict(scores={"open youtube\nand": 1}), dict(turn="Eve"), dict(to=None), dict(on=1))),
            json.dumps(one | dict(at="now")), json.dumps({k: v for k, v in one.items() if k != "now"})):
    a.real.file.write_text(bad, "utf-8")
    restart()
    assert a.quick("point for Sam", None) is None and a.around() == "", bad[:80]
    fails("cannot be read", "show")
for bad in ([7], [dict(what="x", was=one["now"], add=[])], 7, None):         # only what could be taken back is damaged
    a.real.file.write_text(json.dumps(one | dict(before=bad)), "utf-8")
    restart()
    assert "Sam 6" in do("show") and a.real.before == []
a.real.file.write_text(good, "utf-8")
restart()
assert say("point for Sam").startswith("Sam 7")
a.real.file.unlink()
a.real.file.mkdir()                             # a folder of that name: nothing can be written there
assert "could not write" in say("point for Sam") and scores()["Sam"] == 8
a.real.file.rmdir()
for _ in range(80):
    say("point for Sam")
assert len(a.real.before) == m.BACK and a.real.file.stat().st_size < 50_000 and [p.name for p in host.data.rglob("*") if p.is_file()] == ["game.json"]

# ---- quick enough to be asked while somebody talks: the longest names, and words it has not seen -----------------
from time import perf_counter
do("start", players=["Bartholomew Winters", "Christabel Monroe", "Maximilian Fischer", "Wilhelmina Tucker", "Alessandro Bianco", "Persephone Drake", "Konstantin Popov", "Guadalupe Herrera", "Fitzgerald Jones", "Rosalind Parker", "Theodora Quimby", "Ignatius Vaughn"])
took = []
for word in ("Bartolomeo Vinters", "Krystabelle Munro", "Aleksandra Bianca", "Constantine Popoff", "Phitzgerald Johns"):
    t = perf_counter()
    a.quick(f"twenty five points for {word}", None)
    took.append(perf_counter() - t)
assert sorted(took)[2] < .005 and a.late == 0, f"{1000 * max(took):.1f} ms"
assert not host.asked and not host.aloud and not host.shown
print("ok", f"{1000 * max(took):.1f} ms at most for a new name")
