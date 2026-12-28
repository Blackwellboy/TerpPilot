"""What is done at once, without a model: never on half a sentence, and in loose words as well. No window, no model.

    python lab/instant_test.py
"""
import sys, time
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT), str(ROOT / "lab")]; sys.stdout.reconfigure(encoding="utf-8")
import threading
import app, byname, draw, effects, pilot, reflex, words
from horizon_script import Script
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    if not ok: print("FAIL", name, f"| {seen!r}"[:400], flush=True)


game = app.LiveTask(0)
game.adjust("keep playing fair and pick up the pace")
check("keep playing fair and pick up the pace", game.fast and "Play fairly" in game.hints[0], game.hints)
check("a new request is not a game direction", not game.directions("keep playing fair and open my mail"))


def game_handoff(text, heard=None):
    live, events = app.Session.__new__(app.Session), []
    live.sure_of = lambda: None
    live.log = lambda *a, **k: None
    live.without = lambda x: x
    live.played = live.rung = live.quoting = lambda *_: False
    live.stop = lambda: events.append("STOP")
    live.steer = lambda x, *a, **k: events.append(x.lower()) or True
    live.turned, live.silenced, live.lined, live.answered = 0, (-1e9, None), -1e9, -1e9
    live.pending, live.active, live.going = None, "Win this game of chess", None
    live.raw = heard or text
    live.since, live.taken, live.turn, live.handed = [], 0, words.clean(live.raw), []
    live.terppilot = Fake(live_task=None)
    live.sort_out(dict(text=text, talk=[]))
    return events


handoff = game_handoff("Stop playing chess and open YouTube")
check("stop the game before handing over the next request", handoff == ["STOP", "open youtube"], handoff)
check("quoted query belongs to the next request",
      game_handoff("Stop playing chess and search for Python tutorials", 'Stop playing chess and search for "Python tutorials"')
      == ["STOP", 'search for "python tutorials"'])
check("stop playing music leaves chess alone", game_handoff("Stop playing music") == ["stop playing music"])
for line in ("Stop playing the game of chess", "Stop playing the chess game", "Stop this chess game"):
    check(line, game_handoff(line) == ["STOP"])
check("stop chess and open Notes", game_handoff("Stop chess and open Notes") == ["STOP", "open notes"])
check("a shortened media request cannot stop chess", "STOP" not in game_handoff("Stop playing", "Stop playing music"))
check("a title remains quoted even if the handoff dropped its quotes",
      "STOP" not in game_handoff("Stop playing Chess", "Stop playing “Chess”"))


def row(i, role, label, value=None): return dict(id=i, role=role, label=label, value=value, web=True, enabled=True, selected=None, at=[0, 0, 9, 9])
def tab(i, label, on=False): return dict(id=i, label=label, selected=on, role="TabItem")


class Page:
    """A video page with a search box, some tabs, and one whose title ends in a very common word."""
    at, url = dict(window_id=1), "https://www.youtube.com/watch?v=abcdefg"
    tabs = [tab(20, "A song - YouTube", True), tab(21, "Tool: talk to your PC, it works with you."), tab(22, "Home / X"), tab(23, "Things to look up")]
    body = [row(1, "Edit", "Search"), row(2, "Button", "Share"), row(3, "Hyperlink", "Row 2", "https://a.example/")]
    def tap(self): pass


class Elsewhere(Page):
    tabs = [tab(20, "A song - YouTube"), tab(22, "Home / X", True)]; url = "https://x.com/home"


class Desktop:
    seen = {}
    def has(self, name): return name in ("discord", "calculator")
    def running(self, name): return None
    def elsewhere(self, pick, here=None): return None


def drawing(*kinds, ago=5, batches=1):
    """The drawing add-on, with something of ours on the screen, drawn a few seconds ago."""
    d = object.__new__(draw.Draw); d.host = Fake(terppilot=None); d.drawn_at = time.time() - ago
    d.made = [dict(id=str(n), k=k, name=k, words="", raw=None, batch=n % batches) for n, k in enumerate(kinds)]; return d


def at_once(text, page=Page, d=None):
    """What the instant path does with these words, asked the same way as in the app: each part on its own, the add-ons first."""
    out = []
    for piece in reflex.parts(text):
        step = d.quick(reflex.plain(piece), None) if d else None
        out.append(("draw", "undo" if step.get("undo") else "clear" if step.get("clear") else step) if step else (r := reflex.find(piece, page(), desktop=Desktop())) and (r.kind, r.value if isinstance(r.value, str) else r.name))
    return out


# ---- never on half a sentence ------------------------------------------------------------
for text in ("Can you search on the search bar for some...", "Search on YouTube.", "Can you search on YouTube?", "Search for some", "Search for something", "Search for something like", "Look up a", "Look up like a", "Search a", "Search up",
             "Search the", "Search YouTube", "Search on here", "Search it", "search that up", "Can you search this song?", "search bar", "search on", "search him up"):
    check("no search for a leftover: " + text, at_once(text) == [None], at_once(text))
check("the other half of the sentence is done", at_once("Get rid of that and then search on YouTube.", d=drawing("ring")) == [("draw", "undo"), None], at_once("Get rid of that and then search on YouTube.", d=drawing("ring")))
for text in ("Search YouTube", "Search on YouTube.", "Can you search on YouTube?"):
    check("the site he named comes up: " + text, at_once(text, Elsewhere) == [("tab", "A song - YouTube")], at_once(text, Elsewhere))
    check("  and there is a little time for the rest", words.trails(text) and not reflex.shaped(text), text)
check("Search by itself is no half sentence", not words.trails("Search.") and not words.trails("Click on search"))
check("a place that begins with Google is no search", at_once("Google Maps") == [("go", reflex.HOMES["google maps"])], at_once("Google Maps"))
for text, what in {"search for lofi hip hop": "lofi hip hop", "search YouTube for lofi": "lofi", "search up lofi": "lofi", "search lofi on YouTube": "lofi", "google best pizza in miami": "best pizza in miami", "look for youtube": "youtube", "search for up the hill": "up the hill", "search for this is america": "this is america"}.items():
    got = at_once(text); check("a real search is still one: " + text, got[0] and got[0][0] in ("search", "site") and got[0][1].endswith("results for " + what), got)
for text in ("search for a timeout in the logs", "search for retry tokens in the terminal", "search for RetryPolicy in our codebase", "search for the build number in my terminal output", "search for RetryPolicy in VS Code",
             "search my files for the lease", "Search my computer for the lease.", 'Search my computer for "Budget" on Google', "Search this PC for lease on YouTube",
             'Search all of my files for "Budget" on YouTube', 'Search for "Budget" on my computer on Google', 'Look for the Markdown note "Budget" in my Work vault on Google',
             'Search through my downloads for "Invoice" on YouTube', 'Search for "Budget" in my files on Google.com', 'Look for "plan" in my documents on YouTube',
             'Search my Documents folder for "Rent" on Google', 'Search my local files for "Rent" on Google', 'Search for "Tax" in my Downloads folder on Google',
             'Search my downloads folder for "Budget" on YouTube', 'Search my Obsidian vault for "Plan" on Google', 'Search my Obsidian vault for "Plan"',
             'Search for my Obsidian note "Schedule" on Google', 'Search for "Budget" in Obsidian on Google',
             'Search my Work Obsidian vault for "Tax" on Google', 'Search for "Plan" in my Work Team Alpha folder on Google',
             'Search my Work vault for "Roadmap 42"', 'Search my Work vault for Budget on Bing', 'Search my Work vault for "Budget" via example.com',
             "search all my files for lease", "search through my downloads for the invoice", "search the code for todo", "search our chat for the address", "search downloads for the invoice",
             "search my bank statements for rent", "search my medical records for allergies", "search for my saved passwords", "search for my passport number", "search for my credit card number", "search for my account number", "search for our routing number", "look for rent in my statements",
             "look for my tax return", "look for my lease in my documents", "search for the photo from Rome in my pictures", "search for a file called lease", "search for emails from Ana", "search for my favorite band", "search my name"):
    check("his own things are not put into the search box of a website: " + text, at_once(text) == [None], at_once(text))
for topic in ("Tax in my Downloads folder", "my Obsidian vault for Plan", "my Work vault for Budget", "my local files for Rent",
              "saved notes for Project Canary", "the log for Project Canary"):
    got = at_once(f'Search for "{topic}" on Google')
    check("a quoted web topic is not a local request: " + topic, got == [("site", "google results for " + topic)], got)
check("history can be a topic", at_once("Search for great moments in history") == [("search", "results for great moments in history")])
check("Google is the named destination", at_once("Search Google for folder for receipts") == [("site", "google results for folder for receipts")])
check("history on Google", at_once("Search Google for history of Rome") == [("site", "google results for history of rome")])
import tongue
for code, text, want in (("de", "Such nach meinem Mietvertrag", None), ("de", "Suche nach einer Datei namens Mietvertrag", None), ("de", "Suche nach Flügen nach Oslo", "results for flügen nach oslo"), ("es", "Busca en mis archivos el contrato", None),
                         ("de", "Such nach Mails von der Hausverwaltung", None), ("de", "Such nach E-Mails vom Steuerbüro", None), ("de", "Such nach Nachrichten von der Kita", None),
                         ("de", "Such nach Lohnzettel im Posteingang", None), ("de", "Such nach Befund in den Mails", None), ("de", "Such nach Verträgen in den Downloads", None),
                         ("de", "Such nach Kundennummer im Chat", None), ("de", "Such nach Diagnose in den Dokumenten", None), ("de", "Such nach Nachrichten aus Wien", "results for nachrichten aus wien"),
                         ("de", "Such nach Mietvertrag auf OneDrive", None), ("de", "Such nach Anna Schmidt in den Kontakten", None), ("de", "Such nach Mietvertrag auf dem Computer", None), ("de", "Such nach Laptops mit großer Festplatte", "results for laptops mit grosser festplatte"),
                         ("es", "Busca al médico en los contactos", None), ("pt", "Busca resultados no Gmail", None),
                         ("es", "Busca en internet un fontanero", "google results for un fontanero"), ("fr", "Cherche des vols pour Oslo", "results for des vols pour oslo"), ("it", "Cerca voli per Oslo", "results for voli per oslo")):
    tongue.use(code); got = reflex.find(tongue.en(text), Page(), desktop=Desktop()); check("and in the other languages: " + text, (got and got.name) == want, got)
tongue.use("en")
for code, text in (("es", "Busca vuelos baratos en internet"), ("fr", "Cherche des vols pas chers sur internet"), ("pt", "Pesquisa voos baratos na internet"), ("it", "Cerca voli economici su internet"),
                    ("es", 'Busca "vuelos baratos en internet"'), ("es", "Busca mi número de cuenta en internet")):
    tongue.use(code); got = reflex.find(tongue.en(text), Page(), desktop=Desktop()); check("the web is not this site: " + text, got is None, got)
tongue.use("en")
class Has(Desktop):
    def has(s, name): return name in ("discord", "outlook", "in touch")
for text in ("search in Outlook for the address", "search on Outlook for the meeting", "search through Outlook for the invite", "search In Touch for the invoice", "search through In Touch for the invoice"):
    check("he said where to search: " + text, reflex.find(text, Page(), desktop=Has()) is None)
for text, what in (("search for Outlook for Mac", "outlook for mac"), ("look for Discord for Mac", "discord for mac"), ('search for "In Touch for iOS"', "In Touch for iOS")):
    got = reflex.find(text, Page(), desktop=Has())
    check("the app is part of his search: " + text, got and got.kind == "search" and got.name == "results for " + what, got)
check("nor is what he wants looked up in a program he has", reflex.find("search discord for the address", Page(), desktop=Has()) is None and reflex.find("search gifts for dad", Page(), desktop=Has()).name == "results for gifts for dad")
for text, what in {"search the web for lease": "lease", "search the internet for lease law": "lease law"}.items():
    got = at_once(text); check("the web is the web, and not this site: " + text, got == [("site", "google results for " + what)], got)
for text in ("search for retry patterns in Python", "search the best recipe for lasagna", "search for jobs in computer science", "search for videos of cats", "search for documents about the moon landing", "search for a way to clean the drive", "search windows for sale", "search table for two", "search my heart will go on"):
    got = at_once(text); check("and all else is searched where he is: " + text, got[0] and got[0][0] == "search", got)
class Wiki(Page):
    tabs = [tab(20, "Cat - Wikipedia", True), tab(22, "Home / X")]; url = "https://en.wikipedia.org/wiki/Cat"
for page_, name in ((Page, "YouTube"), (Wiki, "Wikipedia")):
    got = at_once("Look up Alan Turing.", page_); check("look up searches on " + name, got[0] and got[0] == ("search", "results for alan turing"), got)
for text in ("Look up Alan Turing.", "look up what a tide is"): check("elsewhere it can be a question: " + text, at_once(text, Elsewhere) == [None], at_once(text, Elsewhere))
class Results(Page):
    tabs = [tab(20, "Wikipedia - Google Search", True), tab(22, "YouTube tips")]; url = "https://www.google.com/search?q=wikipedia"
class Fan(Results):
    tabs = [tab(20, "How I left YouTube", True), tab(22, "Home / X")]; url = "https://youtube.com.example.org/a"
for page_ in (Results, Fan): check("a tab that only has the word in its name is not that site: " + page_.tabs[0]["label"], at_once("Look up Alan Turing.", page_) == [None], at_once("Look up Alan Turing.", page_))
class Low(Wiki): body = [row(2, "Hyperlink", "Purring", "https://en.wikipedia.org/wiki/Purr")]
got = reflex.find("Look up Alan Turing.", Low(), desktop=Desktop()); check("far down an article, where its search box is out of sight", got and got.kind == "search" and got.value == (None, "alan turing", "https://en.wikipedia.org/w/index.php?search=alan+turing"), got)
class Boxed(Wiki): body = [row(1, "Edit", "Search Wikipedia"), row(2, "Hyperlink", "Purring", "https://en.wikipedia.org/wiki/Purr")]
for text in ("Look up Alan Turing on Wikipedia.", "search for Alan Turing on Wikipedia", "Search Alan Turing in Wikipedia"):
    for page_ in (Low, Boxed): got = reflex.find(text, page_(), desktop=Desktop()); check("on Wikipedia already, so it is searched there and only for the name: " + text, got and got.kind == "search" and got.value == (None, "alan turing", "https://en.wikipedia.org/w/index.php?search=alan+turing"), got)
    check("anywhere else the model goes there first: " + text, at_once(text, Elsewhere) == [None], at_once(text, Elsewhere))
class Unread(Wiki):                             # which page it is, is only known once it has been read
    def __init__(s): s.url = "https://x.com/home"
    def look(s): s.url = Wiki.url; return s.body
p = Unread(); got = reflex.find("search for Alan Turing on Wikipedia", p, p.look, Desktop()); check("the page is read before its address is believed", got and got.value and got.value[2] == "https://en.wikipedia.org/w/index.php?search=alan+turing", got)
for text in ("Scroll to the comments.", "scroll down so I can see the comments", "Show me the comments", "go down to the comment section"): check("the comments of a video: " + text, at_once(text) == [("down to", "Comments")], at_once(text))
check("elsewhere the model looks for them", at_once("Scroll to the comments.", Elsewhere) == [None], at_once("Scroll to the comments.", Elsewhere))
class Hub(Wiki): url, tabs, body = "https://fr.wikipedia.org/wiki/GitHub", [tab(1, "GitHub \u2014 Wikip\u00e9dia", True)], [row(2, "Hyperlink", "Git", "https://fr.wikipedia.org/wiki/Git")]
for text in ("Look up Alan Turing.", "search for Alan Turing"): got = reflex.find(text, Hub(), desktop=Desktop()); check("an article about GitHub is not GitHub: " + text, got and got.kind == "search" and got.value == (None, "alan turing", "https://fr.wikipedia.org/w/index.php?search=alan+turing"), got)
for name, part in (("1,204 Comments", True), ("Comments", True), ("22,284 comments ", True), ("1.2K Comments", True), ("Comments are turned off. Learn more", True), ("Reading Your Comments", False), ("Comments that made us laugh", False), ("7 comments that changed chess", False)): check(f"is that the heading of the comments? {name}", bool(reflex.SECTION.fullmatch(name)) == part)
class Tags(Page):
    body = [row(1, "Hyperlink", "C++", "https://a.example/cpp"), row(2, "Hyperlink", "C", "https://a.example/c"), row(3, "Hyperlink", "C#", "https://a.example/cs"), row(4, "Button", "Notepad++ (free)")]
for text, name in (("Click C++.", "C++"), ("click on C plus plus", "C++"), ("click Notepad++", "Notepad++ (free)")): check("names with a plus on a page: " + text, at_once(text, Tags) == [("click", name)], at_once(text, Tags))
for text in ("look up what a tide is", "look it up"): check("no search on YouTube: " + text, at_once(text) == [None], at_once(text))
for text in ("Skip.", "skip it", "Skip this", "skip that one"): check("on a video an advert goes first: " + text, at_once(text) == [("pc", "skipped")], at_once(text))
check("skip the ad", at_once("Skip the ad.") == [("pc", "skipped the ad")], at_once("Skip the ad."))
for text in ("skip this video", "next video"): check("the next video, advert or not: " + text, at_once(text) == [("pc", "next")], at_once(text))
for text in ("Skip.", "skip this"): check("anywhere else the next song: " + text, at_once(text, Elsewhere) == [("pc", "next")], at_once(text, Elsewhere))
for text in ("go to you", "Thanks. Can you go to You", "go to up", "open it", "switch to that", "go to look"):
    check("no tab for a common word: " + text, at_once(text, d=None)[0] is None, at_once(text))
check("a tab by its real name", at_once("go to the Things to look up tab") == [("tab", "Things to look up")], at_once("go to the Things to look up tab"))
for text in ("go to You", "go to Red", "open Git", "open Disc", "click on Notif", "get rid of that", "close this"): check("may go on: " + text, reflex.half(text))
for text in ("go to YouTube", "go home", "scroll down", "pause the video", "open Discord", "mute", "go back", "refresh the page", "click on settings", "do that for me"): check("is all of it: " + text, not reflex.half(text))
for text in ("scroll", "scroll down to the", "scroll the", "scroll down just", "pause the", "put it on", "refresh the", "give it a", "go down a", "stop the", "scroll a"):
    check("half of it is not taken for more: " + text, text == "scroll" or not reflex.shaped(text), reflex.plain(text))


# ---- loose words ---------------------------------------------------------------------------
UP = drawing("ring")
LOOSE = {
    ("scroll", "down"): ["You can scroll down a bit more now", "scroll it down for me a tiny bit", "just scroll a little bit further down please", "Could you maybe scroll the page down some more?", "scroll down one more time", "go down a tad", "move the page down a little",
                         "would you mind scrolling down a bit", "scroll me down a page", "a little further down please", "yo scroll down some more real quick"],
    ("scroll", "up"): ["scroll it back up a bit", "you can go back up a little", "bring me back up a bit", "Can you scroll this page up just a little?", "scroll up again for me would you"],
    ("scroll", "top"): ["scroll all the way back up", "just scroll all the way up to the top please"], ("scroll", "bottom"): ["scroll all the way down", "Okay, scroll down to the very end of the page"],
    ("draw", "undo"): ["you can take that off my screen now", "just get rid of that please", "alright take it down", "you can hide that now thanks", "make that go away", "get that off my screen", "could you wipe that off the screen", "take this off for me"],
    ("draw", "clear"): ["you can get rid of the drawing now", "take all of that off my screen", "please make those drawings disappear", "get rid of the circle you drew", "I'm done with the drawing", "clear all of that away", "you can remove everything you drew"],
    ("pc", "pause"): ["pause that for a second", "can you put the video on pause", "stop the music for me", "hit pause real quick", "just pause whatever's playing", "stop playing that please", "kill the music", "would you mind pausing it for a sec"],
    ("page", "reload"): ["give the page a quick refresh", "can you refresh this thing one more time", "just refresh my page real fast", "hit refresh for me", "reload the whole page again please", "you can reload it now"]}
# ---- and what only sounds like it --------------------------------------------------------------
ALIKE = ["get rid of the second row", "scroll through the reasons why", "scroll down to the reviews", "scroll until you see a cat", "scroll the list on the left", "scroll down and up", "scroll down two pages", "don't scroll down", "why did you scroll down",
         "what happens when I scroll down", "scroll back", "scroll way down", "get rid of the second drawing", "get rid of the ads", "take that down in my notes", "take the trash out", "clear my schedule", "clear the table", "close the account",
         "remove the picture", "remove my drawing", "hide the taskbar", "make that bigger", "take it easy", "take it home", "get that done", "wipe the slate clean", "make it up", "make it out", "clean this up", "take it up", "I'm done with the report", "erase the second paragraph",
         "pause the download", "pause my subscription", "put it on my calendar", "stop the recording", "stop the timer", "cut the video in half", "kill the process", "turn off the video", "stop sharing my screen", "pause and think about it", "keep playing with the numbers",
         "refresh my memory", "give it a try", "give the page a title", "reload the ammo", "press the button", "refresh the data in the table", "move that down", "go up to the third one", "take me up on that", "bring me a coffee", "hit the gym"]
done = [(text, want, at_once(text, d=UP)) for want, texts in LOOSE.items() for text in texts]
for text, want, got in done: check("at once: " + text, got == [want], got)
for text in ALIKE:
    got = at_once(text, d=UP); check("left to the brain: " + text, not any(got), got)
for want, texts in LOOSE.items():
    if want[0] != "draw":
        for text in texts: check("known as finished: " + text, reflex.shaped(text), reflex.plain(text))
print(f"     {sum(got == [want] for _, want, got in done)} of {len(done)} loose ones at once, {sum(any(at_once(x, d=UP)) for x in ALIKE)} of {len(ALIKE)} lookalikes")

# ---- an accent, the way the ears write it --------------------------------------------------------
ACCENTS = {"close dis tap": "close this tab", "clothes this tab": "close this tab", "Can you scroll don a bit?": "scroll down", "scrawl down": "scroll down", "scroll op": "scroll up", "scroll to ze bottom of ze page": "scroll to the bottom",
           "Pose the video, please.": "pause", "paws it": "pause", "pause eat": "pause", "mood it": "mute", "un mute": "unmute", "Wolume up.": "volume up", "turn the wolume don": "volume down", "turn it op": "volume up", "set de wolume to forty": "volume to 40",
           "Go to the next tap.": "next tab", "neck tab": "next tab", "prewious tab": "previous tab", "go beck": "go back", "re fresh dis page": "refresh", "exit full scream": "exit full screen"}
for text, meant in ACCENTS.items():
    got = at_once(text, Elsewhere); check(f"meant as {meant!r}: " + text, any(got) and got == at_once(meant, Elsewhere) and reflex.shaped(text), got)
for text in ("close this tap", "close the tap", "close the clothes tab", "on mute", "mood", "it's moot", "mood music", "pose", "pose this question", "boss it", "tone it down", "go pack", "go town", "go done", "page done", "I need a valium", "lost tab", "go to the previews tab",
             "last tap dance", "scroll to the button", "scroll town hall", "volume app", "turn dis on", "don't mood it", "did you pose the video", "foreword", "scrawl", "da vinci", "neck pain", "go to the Nest tab", "nest tab", "rezoom"):
    check("no accent, or not certain: " + text, not any(at_once(text, Elsewhere)), at_once(text, Elsewhere))
for text in ("delete dis", "erase dat", "clear dis", "send dis", "send dat message", "buy dis", "post dis", "undo dat", "yes dis", "do dat", "close dis"):
    check("nothing that erases, sends or answers is mended: " + text, not any(at_once(text, Elsewhere)) and reflex.plain(text).split()[-1] != "this" and words.verdict(text) == words.verdict(reflex.plain(text)), reflex.plain(text))
check("more may come after it: mute dis(cord)", reflex.half("mute dis") and reflex.half("refresh dat"))

# ---- everyday words for sound, songs and pages, and scrolling by itself -----------------------------
EVERYDAY = {
    ("scroll", "down"): ["Scroll down slightly.", "scroll downwards a bit", "scroll down just a touch"], ("scroll", "bottom"): ["Go to the end of the page", "Go all the way to the bottom of the page."],
    ("page", "back"): ["Go back again.", "go one page back", "back to the page before"], ("page", "reload"): ["refresh the web page"],
    ("pc", "pause"): ["Just pause it for now.", "turn the music off", "would you mind turning that song off"], ("pc", "play"): ["Un-pause it.", "press play again", "resume playback"],
    ("pc", "next"): ["skip the current song", "Move on to the next track"], ("pc", "previous"): ["go back to the last song", "play the previous track"],
    ("pc", "mute"): ["Turn the sound off.", "mute this video", "put it on mute"], ("pc", "unmute"): ["Un-mute it.", "take it off mute"],
    ("pc", "louder"): ["Could you make it a little louder, please?", "turn it up a notch", "raise the volume a bit", "turn it back up", "crank it up"], ("pc", "quieter"): ["A bit quieter.", "lower the volume", "turn that down a touch", "turn it down slightly"],
    ("full", "full screen"): ["enter full screen", "make this video full screen"], ("unfull", "normal size"): ["come out of full screen", "take it out of full screen"],
    ("roll", "until you say stop"): ["Keep scrolling until I tell you to stop", "start scrolling through my feed slowly", "Keep scrolling, I'm not there yet", "scroll down slowly while I read", "auto scroll please"]}
for want, texts in EVERYDAY.items():
    for text in texts: check("everyday words: " + text, at_once(text) == [want], at_once(text)); check("known as finished: " + text, reflex.shaped(text), reflex.plain(text))
for text in ("Go back to the drawing board.", "Turn it up to the editor.", "Pause for a second, I'm thinking.", "Go back again to the pricing table", "Go down the list and tell me the names", "Go to the end of the document", "Make it louder than the vocals", "A bit louder than yesterday",
             "Lower the volume of emails", "Raise the price a bit", "Bring it up", "Lower it", "Turn the sound off for notifications", "Turn the lights off", "Turn the video off", "Mute the group chat", "Take it back", "Take it off", "Play the last song on the list", "Skip the current step", "Skip the intro",
             "Don't make it louder", "Don't turn the music off", "Is it a bit louder?", "Scroll slightly", "scroll down a couple of times", "Hit the back button", "Enter full name", "Exit the meeting",
             "Keep in mind that scrolling is broken", "Keep the scroll position", "Continue without scrolling", "Go stop the auto scroll", "Keep the page from scrolling", "Start a note about slow scrolling", "Continue working on the scroll feature", "Scroll wheel is slowly dying", "Continue to stop scrolling",
             "Keep the header fixed while scrolling", "Keep scrolling to the pricing part"):
    check("only sounds like it: " + text, not any(at_once(text)), at_once(text))
now = time.perf_counter(); [f((x * 3000)[:3000] + "zz") for f in (reflex.plain, reflex.rolls) for x in ("scroll down a bit ", "turn it up a bit ", "keep scrolling through ", "until i ", "a")]
check("long talk is looked at quickly", time.perf_counter() - now < 2, time.perf_counter() - now)
# ---- he takes a word back: what he no longer wants is not done ---------------------------------------
class Handy(Desktop):
    def has(self, name): return name in ("discord", "calculator", "spotify")
    def running(self, name): return dict(window_id=7) if self.has(name) else None
def does_first(text):
    """What is done before the brain is asked, by its kind and name."""
    out = []
    for piece in tongue.parts(text):
        if not (r := reflex.find(piece, Page(), desktop=Handy())): return out + ["brain"]
        out.append(f"{r.kind} {r.name}")
    return out
for text in ("Open Spotify. Um, my mistake, open Discord.", "Open Spotify. Open Discord instead.", "Close Spotify. Hang on, don't close it.",
             "Open Discord and close Spotify. Don't close Spotify.", "Open Spotify and open Discord. Actually, never mind the first part.", "Pause it. Wait, don't pause it.", "Set the volume to 50. Hmm, make it 30.", "Open Spotify, no wait, Discord",
             "Search for cats, no wait, dogs", "search for cats I mean dogs", "Search YouTube for cats. Sorry, dogs.", "Look for a hotel in Leeds, or rather Bath", "Search for cats. Search for dogs instead.", "Open Discord and then search for cats, no, dogs",
             "Remind me in ten minutes to call Sam, no, Anna", "Remind me to call Sam, I mean Anna, in ten minutes", "Remind me at nine to call Sam, sorry, Anna", "Set a timer for 5 minutes for the pasta, sorry, the rice", "Remind me in ten minutes to call Sam. Actually, never mind.", "Open Spotify. Scratch that. Open Discord."):
    got = does_first(text); check("taken back, so the brain hears all of it: " + text, got == ["brain"], got)
for text in ("Open Discord, open Spotify.", "Can you open Discord, can you open Spotify", "Search for cats, search for dogs"):
    got = does_first(text); check("two wishes, and none is dropped: " + text, got == ["brain"], got)
got = does_first("Open Discord. Right, now open Spotify."); check("the second of two wishes is not dropped either", got in (["brain"], ["app discord", "brain"], ["app discord", "app spotify"]), got)
for text in ("Search for running shoes and then close the other tab", "Search for shoes on Amazon and show me the cheapest one", "Search for Adele and turn it up", "Search for solana and turn down the volume"):
    got = does_first(text); check("a search and something else: neither searched for as one, nor done too early: " + text, got == ["brain"], got)
for text, want in {"Close Spotify, sorry, close Discord": ["close discord"], "Open Spotify. Well, actually, open Discord.": ["app discord"], "Open Spot, open Spotify": ["app spotify"], "Can you open the, can you open Discord?": ["app discord"], "Go back, go back": ["page back"], "Open Discord. Okay, now open Spotify.": ["app discord", "app spotify"],
                   "Sorry, open Discord.": ["app discord"], "No, open Discord.": ["app discord"], "Search for sorry by Justin Bieber": ["search results for sorry by justin bieber"], "Search for love actually": ["search results for love actually"],
                   "Search for no country for old men": ["search results for no country for old men"], 'Search for "Yes, no, maybe"': ["search results for Yes, no, maybe"], "Search for Paris, Texas": ["search results for paris texas"],
                   "Remind me in ten minutes to say sorry to Anna": ["timer 10 minutes, to say sorry to Anna"], "Scratch that.": ["erase erase"]}.items():
    got = does_first(text); check("what he means is clear, so it is done at once: " + text, got == want, got)
FORM = "Put 5 in the quantity of the lamp and save it"
for text in ("Never mind the last part.", "Actually, never mind the saving.", "Sorry, put 6.", "I mean six.", "I meant open the second one.", "I mean click that one.", "Not the lamp, the desk."): check("a change to what is being done: " + text, words.goes_on(FORM, text))
for text in ("Never mind.", "Never mind the last part, stop.", "Stop.", "Open Spotify.", "Thanks."): check("  and this is none: " + text, not words.goes_on(FORM, text))

# ---- talk that ends in the name of a button ----------------------------------------------------
class Buttons(Page): body = [row(n, "Button", x) for n, x in enumerate("Like Follow Share Subscribe Save Post Reply Delete Home".split(), 1)]
for text in ("Do you like it?", "do you like", "do you follow", "maybe like", "you should follow", "you can share", "can we post", "you could subscribe", "maybe delete", "like or whatever", "why don't you reply", "feel free to share", "do you close Discord", "do you pause"):
    check("no button for talk: " + text, not any(at_once(text, Buttons)), at_once(text, Buttons))
for text, name in {"follow": "Follow", "can you subscribe": "Subscribe", "please click on follow": "Follow", "go home": "Home"}.items():
    check("an order presses it: " + text, at_once(text, Buttons) == [("click", name)], at_once(text, Buttons))

for text in ("You can look at Chase again", "you should run my morning routine", "maybe remind me", "we can write that down"):
    check("the add-ons get every word: " + text, reflex.plain(text) == " ".join(words.clean(text)), reflex.plain(text))

# ---- a part of it is not the whole, and some of it is not the opposite ----------------------------
class Shop(Page):
    url, tabs = "https://shop.example/", [tab(20, "Lamps - Shop", True), tab(22, "Home / X")]
    body = [row(1, "Edit", "Search"), row(2, "Hyperlink", "New", "https://shop.example/new"), row(3, "Button", "Like"), row(4, "Button", "Save"), row(5, "Hyperlink", "Orders", "https://shop.example/orders")]
LOCAL_SEARCHES = (
    "Search the notes I took yesterday for Project Canary",
    "Search the files I downloaded for budget",
    "Search the files on my desktop for budget",
    "Search the documents that we saved last week for budget on Google",
    "Search Project Atlas logs I copied for rent",
    "Search for tips on Notion in my notes",
    "Search my Desktop for Project Canary",
    "Search Desktop for Project Canary",
    "Search for Project Canary in Finder",
    "Search for Project Canary on the desktop",
    "Search for Project Canary in File Explorer",
    "Search for Project Canary in my OneDrive folder",
    "Search for rent in my notes on Google",
    "Search in the search box for Project Canary in my notebooks",
    "Search for songs from my notebook on YouTube",
    "Search for songs from the Project Canary notebook on YouTube",
    "Search for 'Project Canary' in my notes",
    "Search for ‘Project Canary’ in Finder on Google",
    "Search for rent in our databases on YouTube",
    "Search for rent in saved notes in databases on YouTube",
    'Search saved notes for "Project Canary"', 'Search the log for "Project Canary" on Google',
    "Search for Project Canary in my logs from yesterday", "Search for rent in Chrome history",
    "Search for budget in the files I downloaded", "Search for rent in the notes I took yesterday",
    "Search for Apollo in the Project Atlas logs", "Search for rent in Apple Notes",
    "Search for Project Canary on Apple Notes", "Search meeting notes from yesterday for Project Canary",
    "Search in my handwritten meeting notes for Project Canary",
    "Search yesterday's logs for Apollo", "Search yesterday’s logs for Apollo", "Search for rent in Safari history on Google")
NOTES_TIPS = "Search for tips on Apple Notes on YouTube"
NOTES_TEMPLATES = "Search for meeting notes templates"
for page_, name in ((Results, "Google"), (Page, "YouTube"), (Shop, "Shop")):
    for text in (*LOCAL_SEARCHES, "Search the log", "Search saved notes", "Search history", "Search the log for how to render all 12 layers",
                 "Search that log for rent", "Search for rent in my chat history",
                 "Search here for logs for rent", "Search here for my notes for rent",
                 "Search logs for Project Canary", "Search history for Project Canary",
                 "Search for rent in saved notes", "Search for Project Canary in browser history",
                 "Search for Project Canary in my app logs",
                 'Search OneNote notes for "Project Canary" without using Obsidian', 'Search my OneNote notes for "Project Canary" on Google',
                 "Search my crash logs for Project Canary", "Search for deployment errors in my Project Atlas logs",
                 "Search my saved notes for Project Canary on Google", "Search the log for X on YouTube"):
        got = at_once(text, page_)
        check(f"local search stays off {name}: {text}", got == [None], got)
    check(f"a topic on {name}", at_once("Search for log cabins", page_) == [("search", "results for log cabins")])
    check(f"templates on {name}", at_once(NOTES_TEMPLATES, page_) == [("search", "results for meeting notes templates")])
    tips = ("search", "results for tips on apple notes") if page_ is Page else ("site", "youtube results for tips on apple notes")
    check(f"Apple Notes tips on YouTube from {name}", at_once(NOTES_TIPS, page_) == [tips])


def search_run(text, planned=None):
    """Exercise both the page's search box and direct navigation before the scripted planner."""
    sent = []
    class Browser(Shop):
        app, title, text, blind, snapshot = "chrome.exe", "Shop", "Search", False, True
        at, rows = dict(pid=1, window_id=7), {r["id"]: r.copy() for r in Shop.body}
        def read(self): return self
        steady = glance = filled = read
        def describe(self): return "[1] Edit Search"
        def cursor(self): return None
        def links(self): return []
        def which(self): return 20
        def arrived(self, before): pass
        def seek(self, box, query):
            sent.append(query)
            self.title = "Results"
            return True
        def visit(self, address): return sent.append(address) or True
    w, desk = Browser(), Desktop()
    desk.current, desk.describe, desk.windows = lambda: w, lambda _: "", list
    desk.go = lambda address, *a: sent.append(address) or w
    brain = Script(lambda _: [planned or dict(do="ask", say="Where should I look?")])
    with patch.object(pilot.gaming, "closed", return_value=None), patch.object(pilot.native, "kind", return_value=""), patch.object(pilot.sent, "veiled", return_value=False):
        result = pilot.TerpPilot(None, brain, lambda *a: False).run(text, w, 2, desk)
    return result["status"], sent, len(brain.prompts)


for source in ("this tab", "my notes", "saved notes in databases", "the PDFs I downloaded"):
    planned = dict(do="go", url="https://www.google.com/search?q=amber+finch")
    status, sent, calls = search_run("Search Google for Amber Finch in " + source, planned)
    check("a planner cannot redirect a private lookup from " + source,
          status == "ask" and calls == 1 and not sent, (status, sent, calls))

for text in LOCAL_SEARCHES:
    got = search_run(text)
    check("asks before any web search: " + text, got == ("ask", [], 1), got)
check("the box receives a web topic", search_run("Search for log cabins") == ("done", ["log cabins"], 0))
for topic in ("courses in history of art", "paintings in art history"):
    check("a public academic subject: " + topic, search_run("Search for " + topic) == ("done", [topic], 0))
check("the box receives tutorials on Apple Notes for beginners", search_run("Search for tutorials on Apple Notes for beginners") == ("done", ["tutorials on apple notes for beginners"], 0))
check("the box receives tips on Notion", search_run("Search for tips on Notion") == ("done", ["tips on notion"], 0))
check("keep the article in a public tutorial query", search_run("Search for a tutorial on Notion") == ("done", ["a tutorial on notion"], 0))
check("the same topic in a notebook stays local", not search_run("Search for a tutorial on Notion in my notes")[1])
check("a notebook as the source wins over a tutorial topic", not search_run("Search Obsidian notes for a tutorial on Obsidian")[1])
check("the box receives tips on Obsidian", search_run("Search for tips on Obsidian") == ("done", ["tips on obsidian"], 0))
check("a private Obsidian search stays local", not search_run("Search for tips on Obsidian in my notes")[1])
check("an explicit source still wins over the topic", not search_run("Search Obsidian notes for tips on Obsidian")[1])
check("the box receives tutorials on OneNote", search_run("Search for tutorials on OneNote for beginners") == ("done", ["tutorials on onenote for beginners"], 0))
check("the named site receives a web topic", search_run("Search Google for history of Rome") == ("done", ["https://www.google.com/search?q=history+of+rome"], 0))
check("a media title can name a notebook", search_run("Search for songs from The Notebook on YouTube") ==
      ("done", ["https://www.youtube.com/results?search_query=songs+from+the+notebook"], 0))
check("a bare category can go in the requested box", search_run("Search in the search box for notebooks") == ("done", ["notebooks"], 0))
class WithoutBox(Results):
    body = [row(1, "Text", "Draft")]


check("a named box is required for a bare category", at_once("Search in the search box for notebooks", WithoutBox) == [None])
check("Search for indexing in databases on YouTube", search_run("Search for indexing in databases on YouTube") ==
      ("done", ["https://www.youtube.com/results?search_query=indexing+in+databases"], 0))
check("Search for 'indexing in databases'", search_run("Search for 'indexing in databases'") ==
      ("done", ["indexing in databases"], 0))
check("Search for ‘rent in saved notes’", search_run("Search for ‘rent in saved notes’") ==
      ("done", ["rent in saved notes"], 0))
check("Search for 'rent in my notes' on YouTube", search_run("Search for 'rent in my notes' on YouTube") ==
      ("done", ["https://www.youtube.com/results?search_query=rent+in+my+notes"], 0))
check("databases can be a lecture topic", search_run("Search for lectures on databases on YouTube") ==
      ("done", ["https://www.youtube.com/results?search_query=lectures+on+databases"], 0))
check("piano notes can be a web topic", search_run("Search for piano notes for beginners on YouTube") ==
      ("done", ["https://www.youtube.com/results?search_query=piano+notes+for+beginners"], 0))
check("meeting notes templates are a web topic", search_run(NOTES_TEMPLATES) == ("done", ["meeting notes templates"], 0))
for topic in ("mi amor", "piano notes for beginners", "my favorite movies", "file formats"):
    check("an ordinary Google topic: " + topic, search_run("Google " + topic) ==
          ("done", ["https://www.google.com/search?q=" + topic.replace(" ", "+")], 0))
check("a quoted title stays a Google topic", search_run('Google "Project Canary in my notes"')[1] ==
      ["https://www.google.com/search?q=Project+Canary+in+my+notes"])
for query in ("Search Google for the notes I took yesterday for Project Canary",
              "Google Amber Finch in this conversation", "Search Google for Amber Finch in this chat",
              "Search Google for Amber Finch in the current tab", "Search Google for Amber Finch in this tab",
              "Search Google for Amber Finch in the downloaded PDFs", "Google Amber Finch in my invoice archive",
              "Google Amber Finch in my OneDrive", "Google Amber Finch in the notes I jotted down",
              "Google Amber Finch in Apple Notes", "Google Amber Finch in Apple Mail", "Google Amber Finch in Gmail",
              "Google Amber Finch in this page", "Google Amber Finch in saved notes in relational databases",
              "Google Amber Finch in private notes",
              "Google Amber Finch in yesterday s logs", "Search Google for Amber Finch in meeting notes from yesterday",
              "Google Amber Finch in Monday notes", "Google Amber Finch in notes from last week",
              "Google Amber Finch in Chrome history", "Search Google for Amber Finch in browser history",
              "Search for Amber Finch in my art history", "Search YouTube for Amber Finch in yesterday's logs",
              "Search for Amber Finch in saved notes in databases on YouTube",
              "Search YouTube for Amber Finch in this conversation", "Search Google for Amber Finch in our conversations",
              "Google the notes I recently wrote for Orchid 618", "Search Google for Orchid 618 in the notes we've taken",
              "Google Orchid 618 in the files I have just downloaded", "Google the files I recently downloaded for Orchid 618",
              "Search Google for Orchid 618 in the PDFs I downloaded yesterday",
              "Search Google for the files I downloaded for budget",
              "Search Google for rent in the files I downloaded",
              "Search Google for rent in the notes I took yesterday",
              "Search Google for Project Canary on Finder", "Search Google for Project Canary in Downloads",
              "Search for Project Canary in my shared drive", "Search Google for Project Canary in Finder",
              "Search Google for Project Canary on the desktop", "Search YouTube for rent in our notes from yesterday",
              "Search for Project Canary using Finder", "Search for Project Canary with File Explorer",
              "Search for Project Canary via the file manager", "Search for Project Canary in Nautilus",
              "Search for Project Canary in Dolphin", "Search Thunar for Project Canary",
              "Search for Project Canary in my home directory", "Search for Project Canary in my Pictures",
              "Search Google for rent in my Pictures", "Google rent in my shared drive",
              "Google my home directory for rent", "Google my Pictures for rent", "Search Google for our shared drive for costs",
              'Search Google for "Canary" in File Explorer', "Search Google for the files I've saved for rent"):
    found = search_run(query)
    check("do not send a personal source or file manager search: " + query, not found[1], found)
    if "Amber Finch" in query:
        check("keep the same scope during planning: " + query, reflex.local_search(query))
for topic in ("tips on Finder", "photos from the moon", "indexing in databases", "file formats", "mi amor",
              "tips on starting a conversation",
              "tips on Apple Mail", "tutorials on Gmail", "indexing in relational databases",
              "NASA photos from yesterday", "courses in history of art", "paintings in art history",
              "history of Rome", "downloads for Windows", "notes for project alpha", "tutorials on OneNote for beginners",
              "hotels in Dolphin Bay", "Finding Nemo", "photos with Nemo", "notes I can play on piano",
              "files you need for installing Linux", "tools for annotating PDFs", "notes I have to play on piano"):
    found = search_run("Search Google for " + topic)
    check("public topic stays public: " + topic, not reflex.local_search("Search Google for " + topic))
    check("a public search topic: " + topic, found[1] == ["https://www.google.com/search?q=" + topic.lower().replace(" ", "+")], found)
for topic in ("Project Canary in my personal notes", "the files I downloaded for budget", "Project Canary in Finder",
              "Amber Finch in this conversation",
              "the notes I recently wrote for Orchid 618"):
    found = search_run('Search Google for "' + topic + '"')
    check("the entire web topic was quoted: " + topic, found[1] == ["https://www.google.com/search?q=" + topic.replace(" ", "+")], found)
for query in ("Google my personal notes for Project Canary", "Google my downloaded files for the invoice",
              'Google my "Project Canary" notes for the lease', 'Google our "2027" files for expenses',
              'Google mis "Proyecto" notas del alquiler', 'Google mes "Projet" notes pour le loyer',
              "Google all my notes for Project Canary", "Google through my notes for Project Canary",
              "Google in our downloaded files for the invoice", "Google Project Canary in my personal notes",
              "Google in my folders for Project Canary", "Search Google for all my files for Canary",
              "Search Google for mis archivos de la renta", "Search Google for meinen Dateien für den Mietvertrag",
              "Search Google for mes fichiers de test", "Search Google for meus arquivos de teste",
              "Search Google for i miei file di prova", "Google from all of my notes for canary"):
    found = search_run(query)
    check("private sources stay out of direct Google requests: " + query, not found[1], found)
check("Apple Notes tips go to YouTube", search_run(NOTES_TIPS) ==
      ("done", ["https://www.youtube.com/results?search_query=tips+on+apple+notes"], 0))

for text in ("Volume up 10.", "turn the volume down 10", "turn volume up ten percent", "volume down 20"): check("ten more is not ten: " + text, len(at_once(text)) == 1 and at_once(text)[0] and at_once(text)[0][1].split()[1:] in (["louder"], ["quieter"]), at_once(text))
for text, to in {"turn the volume up to 40": 40, "volume down to ten": 10, "volume up max": 100, "volume 25": 25, "turn the volume back to 30": 30}.items(): check("a volume he names: " + text, at_once(text) == [("pc", f"volume {to}")], at_once(text))
for text in ("Open Discord, open Calculator.", "Can you open Discord, can you open the calculator?", "Click like, click save.", "Search for cats, search for dogs.", "Go to X, go to orders."):
    check("two things are not only one of them: " + text, not any(at_once(text, Shop)), at_once(text, Shop))
for text in ("Close Word. Save it first.", "Refresh the page. Copy the text before you do that."): check("what has to be done before is not left for later: " + text, len(reflex.parts(text)) == 1, reflex.parts(text))
check("and the first one is only the first one", len(reflex.parts("Open Gmail. Open the first.")) == 2, reflex.parts("Open Gmail. Open the first."))
for text, got in {"Open the, um, open Discord.": ("app", "discord"), "open Disc, open Discord": ("app", "discord"), "Click like, no, click save.": ("click", "Save"), "Can you open, uh, can you open Discord?": ("app", "discord"), "scroll down, scroll down": ("scroll", "down")}.items():
    check("he only began again: " + text, at_once(text, Shop) == [got], at_once(text, Shop))
for text in ("open a new tab", "Open new tab.", "go to a new tab"): check("a new tab is not the link called New: " + text, at_once(text, Shop) == [None], at_once(text, Shop))
check("which is still pressed by its name", at_once("click new", Shop) == [("click", "New")] == at_once("go to new", Shop), at_once("go to new", Shop))
for text in ("search my emails for the invoice", "search this document for total", "search Spotify for drake", "search for drake on Spotify", "search Google Drive for the report", "search for a job on LinkedIn", "search for Anna in my contacts",
             "search downloads for the pdf", "search for cats on Google and YouTube", "search for shoes on Amazon under fifty dollars", "search for cats but not on YouTube", "search for headphones and buy the cheapest one", "search for spam and delete it", "search for cats in a new tab",
             "Search for cats. Never mind.", "Search for cats. Actually, dogs.", "search for cats never mind", "Search for cats, no wait.", "Search for shoes. Copy the link first.", "Google cats. Close this tab first.", "Search for cats. Not yet.", "search again", "search for the same thing on YouTube", "Google Meet", "search for Anna in Discord", "search for cats in the other window", "search this site for lamps"):
    check("not only the words for the box in front: " + text, not any(at_once(text, Shop)), at_once(text, Shop))
for text, what in {"search for search engines": "search engines", "search for iced tea and lemonade": "iced tea and lemonade", "search for hotels in paris for two people": "hotels in paris for two people", "search YouTube for the best apps on my phone": "the best apps on my phone", "google pizza": "pizza", "search the web for cats": "cats", "search the web for news": "news", "search Google for photos from the moon": "photos from the moon",
                   "search for lo-fi on YouTube": "lo fi", "search for the man in the window": "the man in the window", "search for food on the table": "food on the table", "search for songs in my head": "songs in my head", "search for to be or not": "to be or not", "search for tribes in Amazon rainforest": "tribes in amazon rainforest",
                   "search for YouTube for kids": "youtube for kids", "look for Discord for Mac": "discord for mac", "search for everything but the girl": "everything but the girl", "search for Adam and the Ants": "adam and the ants", "search for job search sites": "job search sites", "Could you please search for word search puzzles": "word search puzzles", "search for the one who came first": "the one who came first"}.items():
    got = at_once(text, Shop); check("and these are words to search for: " + text, got[0] and got[0][1].endswith("results for " + what), got)
check("five minutes in is a place in the video, and not five minutes further", at_once("skip five minutes in") == [None] and at_once("skip five minutes") == [("pc", "ahead 300 seconds")], at_once("skip five minutes in"))

class Tabs(Shop): tabs = [tab(20, "Lamps - Shop", True), tab(21, "A song - YouTube"), tab(22, "Pull requests - GitHub")]
for text in ("Click like in the YouTube tab.", "go back in the GitHub tab", "refresh it in the other tab", "scroll down in the first tab", "search for cats in the YouTube tab"): check("nothing is done in the tab in front when he names another: " + text, at_once(text, Tabs) == [None], at_once(text, Tabs))
for text, got in {"go back in the YouTube tab": ("page", "back"), "scroll down in that tab": ("scroll", "down"), "refresh the current tab": None}.items(): check("the one in front is this one: " + text, at_once(text) == [got], at_once(text))
for text, got in {"Open Discord in my browser.": ("go", reflex.HOMES["discord"]), "open the Discord website": ("go", reflex.HOMES["discord"]), "open Calculator in Chrome": None, "open Discord": ("app", "discord"), "open Discord for me please": ("app", "discord")}.items(): check("in the browser is not the app: " + text, at_once(text) == [got], at_once(text))
for text in ("turn it up at five", "turn the volume down at ten"): check("that can be a time: " + text, at_once(text) == [None], at_once(text))
for text in ("keep scrolling in five minutes", "start scrolling at five", "keep scrolling when I say so", "start scrolling after this", "keep scrolling, never mind", "keep scrolling didn't work", "keep scrolling unless it's an ad", "start scrolling? No.", "keep scrolling until the comments"):
    check("no page starts to move for this: " + text, not any(at_once(text)), at_once(text))
for text in ("keep scrolling", "Can you continue scrolling, like continuously, until I say stop?", "keep scrolling until I say it's enough", "start scrolling slowly", "scroll slowly by itself", "keep scrolling to the bottom", "keep scrolling until you reach the end", "scroll slowly at a nice pace"):
    check("and for this it does: " + text, at_once(text) == [("roll", "until you say stop")], at_once(text))
# ---- stutters_and_restarts: "o-o-open the, uh, the YouTube tab" ----------------------------------------------------
class Shelf(Page): body = [row(1, "Edit", "Search"), row(2, "Button", "Settings"), row(3, "Button", "Go"), row(4, "Button", "Like")]
for text, same in {"o-o-open YouTube": "open YouTube", "Sc- scroll down": "scroll down", "p, p, pause it": "pause it", "R... r... refresh the page": "refresh the page", "scroll, uh, down a, um, bit": "scroll down a bit", "go to the, uh, the YouTube tab": "go to the YouTube tab",
                   "can you can you go to the go to the YouTube tab": "go to the YouTube tab", "scroll, like, down": "scroll down", "click on s-s-settings": "click on settings", "Set a timer for um ten minutes": "set a timer for ten minutes", "Remind, uh, me in ten minutes to call Sam": "remind me in ten minutes to call Sam",
                   "Google, uh, best pizza": "google best pizza", "I'm b... b... back": "I'm back", "click Settings": "Settings"}.items():
    check("the same as without the stutter: " + text, at_once(reflex.gist(text), Shelf) == at_once(reflex.gist(same), Shelf), at_once(reflex.gist(text), Shelf))
for text in ("search for New York New York", "search for t-t-today", "search for you know who", "write to Sam that that is, like, fine", "remind me to buy yo-yo strings strings", 'click "the the"', "play the the", "play like like that", "click Go Go", "open Duran Duran",
             "click like", "click like on the first post", "open the e-mail", "run the t-test", "re-read it", "Bora-Bora", "press p, pause it", "open the ER chart", "uh huh", "scroll down um", "twenty twenty", "next, next", "open Twitter, I mean, YouTube", "No\u2014 notifications are off"):
    check("nothing is taken out: " + text, reflex.once(reflex.smooth(reflex.SOUNDS.sub("", text) if not reflex.HIS_WORDS.search(text) else text)) == text, reflex.once(reflex.smooth(text)))
for text, expected in (("p-p-pause", "pause"), ("volume TO, to thirty", "volume to thirty"),
                       ("set an set an alarm", "set an alarm"), ("top of of page", "top of page"),
                       ("type set an set an alarm", "type set an set an alarm"), ("search for the the", "search for the the")):
    check("stutter or literal: " + text, reflex.once(text) == expected, reflex.once(text))
check("\"click Go Go\" does not press Go", at_once("click Go Go", Shelf) == [None], at_once("click Go Go", Shelf))
for text in ("s-s-stop", "St- stop", "s... s... stop", "st stop", "c-cancel that", "n-never mind", "stop, um, stop it"): check("a stop that is hard to say is one: " + text, words.is_stop(text))
for text in ("s-stop and think", "stop um the music", "don't, uh, stop", "s, settings", "Uh, hold on."): check("no stop: " + text, not words.is_stop(text))
for text in ("y-yes", "y-y-yes", "um, s- sure, s- send", "yes yes yeah no"): check("a yes gets no easier: " + text, words.verdict(text) is not True, words.verdict(text))
check("a way of listening: h-hold on a second", words.mode("h-hold on a second") == "hold", words.mode("h-hold on a second"))

# ---- a drawing of ours, and something of his -----------------------------------------------------
q = lambda text, d: (d.quick(reflex.plain(text), None) or {})
check("nothing of ours is up: these words are about something else", not any(q(x, drawing()) for x in ("get rid of that", "take it off my screen", "hide that", "close it", "get rid of the arrow", "make it go away", "delete everything")))
check("much later, \"that\" is about something else", not q("hide that", drawing("ring", ago=200)) and q("get rid of the drawing", drawing("ring", ago=200)).get("clear"))
late = drawing("ring", ago=20); late.host.terppilot = Fake(past=Fake(done=[Fake(at=time.time() - 5)]))
check("and so it is when something else was done since", not q("close it", late) and not q("hide that", late) and q("get rid of the drawing", late).get("clear"))
check("the kind of shape has to be one that is up", q("get rid of the arrow", drawing("point")).get("clear") and not q("get rid of the arrow", drawing("ring")) and not q("get rid of the chart", drawing("ring")))
check("a part of a bigger drawing is not all of it", not q("get rid of the arrow", drawing("box", "arrow", "text")) and q("get rid of the writing", drawing("board", "text", "arrow")).get("clear"))
check("a circle goes and the diagram stays: not decided here", not q("hide the arrow", drawing("ring", "arrow", batches=2)))
for text, kind in (("remove the circle", "ring"), ("erase the lines", "line")):
    check(f"{text} clears only a drawing of its own kind", q(text, drawing(kind)).get("clear") and not q(text, drawing(kind, "mark")) and not q(text, drawing("mark")))
check("the line is not the arrow or the underline", not q("remove the line", drawing("line", "arrow")) and not q("erase the lines", drawing("line", "underline")))
check("the circle is not the oval or both circles", not q("remove the circle", drawing("ring", "ellipse")) and not q("remove the circle", drawing("ring", "ring")) and q("remove the circles", drawing("ring", "ring")).get("clear"))
d = UP; d.host.terppilot = None; t = time.perf_counter(); [at_once(x, d=d) for x in ALIKE]; ms = 1000 * (time.perf_counter() - t) / len(ALIKE)
check("deciding takes next to nothing", ms < 5, ms); print(f"     {ms:.2f} ms for one sentence")

# ---- spoken addresses, and which site is meant -------------------------------------------------
def titled(*labels): return lambda: Fake(at=dict(window_id=1), url=Page.url, tabs=[tab(20, "A song - YouTube", True)] + [tab(30 + i, x) for i, x in enumerate(labels)], body=Page.body, tap=lambda: None)


for text, address in {"Go to news dot y combinator dot com slash newest": "news.ycombinator.com/newest", "Go to News.YCombinator.com.": "news.ycombinator.com/", "go to w w w dot bbc dot co dot uk": "www.bbc.co.uk/", "Go to B.B.C. dot co dot uk": "bbc.co.uk/",
                      "open stack overflow dot com": "stackoverflow.com/", "So, um, go to github.com, thanks.": "github.com/", "Open https://github.com/OnlyTerp/TerpPilot": "github.com/OnlyTerp/TerpPilot", "go to reddit dot com forward slash r slash programming": "reddit.com/r/programming"}.items():
    check("the address he said: " + text, at_once(text) == [("go", "https://" + address)], at_once(text))
for text in ("go to hacker news dot com", "go to my bank dot com", "go to reddit dot com slash r slash world news", "go to example.com/logout", "go to example dot com slash account slash delete", "go to example.com/setup.exe", "go to example.com?q=1", "open sam@example.com", "don't open example.com",
             "I was on example.com yesterday", "go to github dot com slash", "google.com", "search eBay for shoes", "search for shoes on eBay", "search google drive for taxes", "search for boots on amazon.co.uk", "search my inbox for invoices", "search for lamps on bestbuy.com"):
    check("no other site than the one he said: " + text, at_once(text) == [None], at_once(text))
for text, name in {"search youtube.com for cats": ("search", "results for cats"), "look up boots on Amazon.com": ("site", "amazon results for boots"), "search notion templates for students": ("search", "results for notion templates for students"), 'search for "cats on ebay"': ("search", "results for cats on ebay"),
                   "open the discord website": ("go", reflex.HOMES["discord"]), "open discord in the browser": ("go", reflex.HOMES["discord"]), "open discord": ("app", "discord")}.items():
    check("searched and opened where he said: " + text, at_once(text) == [name], at_once(text))
for name, talk, own in (("amazon", "Amazon rainforest - Wikipedia", "Amazon.com. Spend less. Smile more."), ("github", "How I use GitHub at work - Example Blog", "Issues \u00b7 a/b \u00b7 GitHub"), ("facebook", "Facebook shares fall - Example News", "(20+) Facebook"), ("notion", "The notion of time - Example", "Notion"),
                        ("reddit", "My Reddit story - Example Blog", "Cats in boxes : r/cats"), ("gemini", "Gemini horoscope today - Example", "Google Gemini"), ("wikipedia", "Why Wikipedia works - Example", "Wikipedia, the free encyclopedia")):
    check(f"a tab that only speaks of {name} is not {name}", at_once("go to " + name, titled(talk)) == [("go", reflex.HOMES[name])] and at_once("go to " + name, titled(talk, own)) == [("tab", own)], at_once("go to " + name, titled(talk, own)))
check("the app, where he says the app", at_once("open the discord app", titled("Discord | Friends")) == [("app", "discord")] and at_once("open discord", titled("Discord | Friends")) == [("tab", "Discord | Friends")])
check("an address is not finished while more of it can come", not any(map(reflex.shaped, ("go to bbc dot co", "go to news dot y combinator", "go to github dot com slash", "go to reddit dot com slash r"))) and reflex.shaped("go to github dot com") and reflex.shaped("click the dot"))
t = time.perf_counter(); [(reflex.find(x, Page(), desktop=Desktop()), reflex.shaped(x)) for x in ("go to " + "a dot " * 500, "go to a.com" + "/a" * 1500 + "?", "search " + "a on ebay " * 300, "search " + "a." * 1500)]
check("a very long text holds nothing up", time.perf_counter() - t < 1, time.perf_counter() - t)

# ---- the right button, tab or site for a name that is slightly off (aim) ---------------------------
def aimed(text, labels, tabs=("Start page",), roles={}):
    """What these words would press, among buttons and tabs with these names."""
    class There(Page): url, tabs, body = "https://a.example/", [], [row(n, roles.get(x, "Button"), x) for n, x in enumerate(labels, 1)]
    There.tabs = [tab(100 + n, x, not n) for n, x in enumerate(tabs)]; r = reflex.find(text, There(), desktop=Desktop())
    return r and (r.kind, r.value["label"] if isinstance(r.value, dict) else r.name)
for text, name in {"Click on Kristen.": "Kristin", "click Robin Hale": "Robyn Hale", "um, click on Micheal": "Michael", "Open Beyonce, please.": "Beyonc\u00e9", "click Theos list": "Theo's list", "Click Login.": "Log in", "press wifi": "Wi-Fi", "Open episode three.": "Episode 3"}.items():
    check("another spelling of the same name: " + text, aimed(text, [name, "Cancel"]) == ("click", name), aimed(text, [name, "Cancel"]))
for said, there in {"contact": "Contract", "conversions": "Conversations", "changes": "Charges", "shopping": "Shipping", "spending": "Sending", "unlock": "Unblock", "training": "Trailing", "inactive": "Interactive", "message": "Massage", "Marina": "Martina", "Fernanda": "Fernando",
                    "Alexander": "Alexandra", "Daniel": "Danielle", "retired": "Retried", "order 1234567": "Order 1234568", "subscribe": "Subscribed", "follow": "Unfollow", "step four": "Step 3"}.items():
    check(f"{said} is not {there}", aimed("click on " + said, [there, "Cancel"]) is None, aimed("click on " + said, [there, "Cancel"]))
for text, labels, want in (("Show more.", ["More", "Show more"], ("click", "Show more")), ("show more", ["More", "Show more", "Show more"], None), ("show me more", ["More"], None), ("click more", ["More"], ("click", "More")), ("select all", ["All"], None), ("show all", ["All"], ("click", "All")),
                           ("go on", ["On", "Off"], None), ("click on", ["On", "Off"], None), ("go live", ["Live"], None), ("go to the next page", ["Next page", "Next page", "Next"], None), ("go to my inbox", ["Chat", "Meet"], None), ("check my messages", ["Chat", "Meet"], ("click", "Chat"))):
    check(f"{text!r} among {labels}", aimed(text, labels) == want, aimed(text, labels))
about = ("Start page", "Linear algebra - Wikipedia", "The notion of time - Blog", "How I left Discord - YouTube", "Spotify stock falls | CNBC")
for text, want in {"go to linear": ("go", "linear"), "open Notion": ("go", "notion"), "open discord": ("app", "discord"), "go to spotify": ("go", "spotify"), "go to the linear tab": ("tab", about[1]), "go to wikipedia": ("tab", about[1])}.items():
    check("a tab about it is not the site: " + text, aimed(text, [], about) == want, aimed(text, [], about))
real = ("Start page", "(2) WhatsApp", "Untitled \u2013 Figma", "Amazon.com: desk lamp", "Feed | LinkedIn", "ada/lamps: small lamps \u00b7 GitHub", "ChatGPT", "\u2022 Discord | Friends", "Best lamps? : r/lamps", "(3) Reports - Northbank")
for text, n in {"open what's app": 1, "go to figma": 2, "go back to Amazon": 3, "Go to Linked In.": 4, "open git hub": 5, "open Chat GPT": 6, "switch to discord": 7, "go to reddit": 8, "go to reports": 9}.items():
    check("the site's own tab: " + text, aimed(text, [], real) == ("tab", real[n]), aimed(text, [], real))
strip = ("Start page", "New York Times", "First Bank - Login", "lofi - YouTube")
for text, want in {"open a new tab": None, "go to the first tab": ("tab", strip[0]), "switch to the third tab": ("tab", strip[2]), "go to the ninth tab": None, "close the first tab": None, "close the new tab": None, "click on the YouTube tab please": ("tab", strip[3]), "close the YouTube tab": ("close tab", strip[3])}.items():
    check("which tab: " + text, aimed(text, ["YouTube", "New"], strip) == want, aimed(text, ["YouTube", "New"], strip))
two = ("Start page", "a - YouTube", "b - YouTube"); check("one of two is not closed by guessing, the one he is in is", aimed("close the YouTube tab", [], two) is None and aimed("close the YouTube tab", [], two[1:]) == ("close tab", two[1]))
check("the page's own Code tab, not a tab with that word in its title", aimed("go to the code tab", ["Code"], ("Start page", "Claude Code docs")) == ("click", "Code"))
t = time.perf_counter(); [f(x) for x in ("a" * 3000, "click " + "ab " * 1000, "th" * 1500) for f in (reflex.sound, reflex.written, reflex.plain)]; ms = 1000 * (time.perf_counter() - t); check("a very long name is no trouble", ms < 200, ms)

# ---- what a yes was for ----------------------------------------------------------------------
me = pilot.TerpPilot(None, None, lambda *a: False)
for called, says in {"the blue one at the bottom right": "Send", "the big round one": "Delete account", "the first of the three": "Buy now", "the green box": "Place order", "the one under the text": "Post", "the left one": "Publish", "the last one": "Remove all",
                     "the small one with the arrow": "Send to all", "the middle one": "Pay $40", "the grey one": "Uninstall"}.items():
    row = dict(id=3, role="Text", label=says, value=None, seen=True, box=(0, 0, 9, 9)); view = Fake(at=dict(window_id=0), app="x.exe", rows={3: row}, painted={3: row}, labels=[], title="")
    check(f"asked about {says}, whatever the brain calls it", me.risk(dict(do="point", target=called, id=3), view), called)
for before, now, alone, same in [("Theo", "Theo", False, True), ("Theo", "Priya", False, False), ("Theo", "Theo\nMaya", False, False), ("Theo\n5 min ago\n12 likes", "Theo\n6 min ago\n13 likes", False, True), ("Bill\n$12", "Bill\n$1,200", True, False), ("To Ada", "To Ada\nDraft saved", True, True),
                                 ("To Ada", "To everyone", True, False), ("", "Theo", False, False), ("Lamp x3", "Lamp x30", False, False), ("Room at 9:00", "Room at 10:00", False, False), ("Mail\n9:59", "Mail\n10:00", False, True), ("Clip\n1:02 / 3:45", "Clip\n1:03 / 3:45", False, True), ("Delete it?\nCloses in 9 seconds", "Delete it?\nCloses in 8 seconds", True, True),
                                 ("Home\nLive viewers\n19823", "Home\nLive viewers\n19870", True, True), ("Watching now: 9", "Watching now: 10", False, True), ("Views: 1,000", "Views: 10,000", True, False), ("Unread\n5", "Unread\n12", True, False), ("Theo online\n3", "Theo online\n4", True, False), ("Live viewers\n12\nTheo", "Live viewers\n13\nPriya", True, False), ("Quantity\n3", "Quantity\n4", True, False), ("Viewers\n$12", "Viewers\n$1,200", True, False)]:
    check(f"beside it was {before!r}, now {now!r}: {'the same' if same else 'something else'}", effects.same_place(before, now, alone) == same)


check("other words in the place of some are a swap, and what only came or was saved is not", effects.swapped("To: Priya\nNew mail", "To: Theo\nNew mail") and not effects.swapped("New mail", "Draft saved") and not effects.swapped("To: Priya", "To: Priya\n3 files"))


def native(rows, title="Orders", labels=("Total 3",)): return Fake(rows={i: dict(dict(enabled=True, selected=False, value=None), **r) for i, r in enumerate(rows)}, title=title, labels=list(labels))
base = [dict(role="Edit", label="To"), dict(role="List", label="Orders"), dict(role="ListItem", label="Ada", parent_index=1), dict(role="Button", label="Delete")]
more = lambda rows, **k: pilot.only_more(pilot.as_it_was(native(base)), pilot.as_it_was(native(rows, **k)))
check("a normal window: a new line in the list is no reason to forget his yes", more(base[:3] + [dict(role="ListItem", label="Theo", parent_index=1)] + base[3:]))
check("a list that fills up is another list", not more(base[:3] + [dict(role="ListItem", label=x, parent_index=1) for x in ("Theo", "Maya", "Ana", "Zoe")] + base[3:]) and not pilot.only_more(pilot.as_it_was(native(base[:2])), pilot.as_it_was(native(base[:3]))))
check("but a line that is gone, other words, another title, one that is selected or a filled box are", not any((more(base[:2] + base[3:]), more(base, labels=["Total 4"]), more(base, title="Mail"), more(base[:3] + [dict(role="Button", label="OK")] + base[3:]),
      pilot.only_more(pilot.as_it_was(native(base)), pilot.as_it_was(Fake(rows={**native(base).rows, 9: dict(role="ListItem", label="Theo", parent_index=1, selected=True, enabled=True, value=None)}, title="Orders", labels=["Total 3"]))),
      pilot.only_more(pilot.as_it_was(native(base)), pilot.as_it_was(Fake(rows={**native(base).rows, 0: dict(role="Edit", label="To", value="Bob", selected=False, enabled=True)}, title="Orders", labels=["Total 3"]))))))
def table(*lines, extra=(), labels=("Total 3",)):
    """Lines that all say the same, "Invoice", and are told apart by what stands in their cells. Each has a button of the same name."""
    rows = [*extra, dict(role="List", label="Orders")]; top = len(rows) - 1
    for who, much, on in lines:
        n = len(rows); rows += [dict(role="DataItem", label="Invoice", selected=on, parent_index=top), dict(role="Button", label="Open", parent_index=n), dict(role="Edit", label="Name", value=who, parent_index=n), dict(role="Edit", label="Amount", value=much, parent_index=n)]
    return native(rows + [dict(role="Button", label="Delete")], labels=labels)
ana, bob, zoe = ("Ana", "10", True), ("Bob", "20", False), ("Zoe", "5", False); held = lambda now, was=table(ana, bob): pilot.only_more(pilot.as_it_was(was), pilot.as_it_was(now))
off, on = lambda x: (*x[:2], False), lambda x: (*x[:2], True)
check("nothing changed, or a line with nothing but its name came: his yes holds", held(table(ana, bob)) and more([*base[:2], dict(role="ListItem", label="Theo", parent_index=1), *base[2:]]))
check("another line of the same name is selected: his yes was for the first", not held(table(off(ana), on(bob))))
check("the same, and a clock went on or a line came", not held(table(off(ana), on(bob), labels=["Total 3", "10:41"])) and not held(native([dict(role="List", label="Mail"), *(dict(role="ListItem", label=x, selected=s, parent_index=0) for x, s in (("Theo", False), ("Ana", False), ("Theo", True)))]),
      native([dict(role="List", label="Mail"), *(dict(role="ListItem", label=x, selected=s, parent_index=0) for x, s in (("Theo", True), ("Theo", False)))])))
check("two amounts in a list changed places", not held(table(("Ana", "20", True), ("Bob", "10", False))))
check("two words changed places", not held(table(ana, labels=["From", "Checking", "To", "Savings"]), table(ana, labels=["From", "Savings", "To", "Checking"])))
check("a line that was there has one more cell", not more([*base[:3], dict(role="Text", label="Paid", parent_index=2), *base[3:]]))

class Mails(pilot.Window):
    """A window full of lines, more than the brain is told. The key is only noted."""
    def __init__(self, count, on): super().__init__(self, 1, 1); self.did, self.on, self.count = [], on, count
    def read(self):
        self.rows = {i: dict(role="ListItem", label=f"Mail {i}", value="x" * 290, enabled=True, selected=i == self.on, parent_index=1000 + i // 50) for i in range(self.count)}
        self.title, self.app, self.labels, self.options, self.snapshot, self.tree, self.old = "Mail", "mail.exe", [], {}, "s", "", False
        self.text = "\n".join(r["label"] for r in self.rows.values()); return self
    def call(self, tool, **a): self.did.append(tool); return dict(ok=True, ms=1, text="", data={})
def deleted(count, on, then):
    """He is asked about the line that is selected, and by the time of his yes another one is. Is the key pressed?"""
    w = Mails(count, on).read(); L = pilot.TerpPilot(w, None, lambda what, about: setattr(w, "on", then) or True); L.steps, L.served, L.typed, L.prior, L.first, L.began, L.waited = [], 0, None, {}, None, 0, 0
    try: L.act(dict(do="key", keys="delete", careful="Delete the mail"), w)
    except pilot.Stop: pass
    return bool(w.did)
check("a key that he was asked about, and nothing else happened: it is pressed", deleted(9, 3, 3) and deleted(400, 300, 300))
check("another line is selected by then: it is not", not deleted(9, 3, 4))
check("nor when both stand so far down that the brain is not told of them", "Mail 300" not in Mails(400, 300).read().describe() and not deleted(400, 300, 301))

class Scrolled(pilot.Window):
    """A list of 150 with two buttons of one name beside it, scrolled by so much."""
    def __init__(self): super().__init__(self, 1, 1); self.did, self.top, self.on, self.last = [], 0, 3, "x"
    def read(self):
        at = lambda x, y, w=300: dict(frame=dict(x=x, y=y, w=w, h=20), enabled=True)
        rows = [dict(role="List", label="Mail", frame=dict(x=0, y=0, w=300, h=400)), dict(role="ScrollBar", label="Vertical", value=str(self.top), parent_index=0), *(dict(role="ListItem", label=f"Mail {i}", parent_index=0, selected=i == self.on, **at(0, 20 * i - self.top)) for i in range(149)),
                dict(role="ListItem", label="Mail 149", value=self.last, parent_index=0, **at(0, 2980 - self.top)), dict(role="Button", label="Delete", **at(400, 0, 50)), dict(role="Button", label="Delete", **at(400, 50, 50))]
        self.rows, self.title, self.app, self.labels, self.options, self.snapshot, self.tree, self.old = dict(enumerate(rows)), "Mail", "mail.exe", [], {}, "s", "", False
        self.text = "\n".join(r["label"] for r in rows); return self
    def call(self, tool, **a): self.did.append(tool); return dict(ok=True, ms=1, text="", data={})
def meanwhile(step, **then):
    """He is asked, and before his yes this happens. Is it done?"""
    w = Scrolled().read(); L = pilot.TerpPilot(w, None, lambda *_: w.__dict__.update(then) or True); L.steps, L.served, L.typed, L.prior, L.first, L.began, L.waited = [], 0, None, {}, None, 0, 0
    try: L.act(step, w)
    except pilot.Stop: pass
    return bool(w.did)
for step in (dict(do="click", id=152), dict(do="key", keys="delete", careful="Delete the mail")):
    check(f"he scrolls the list while he is asked, to look: his yes to the {step['do']} holds", meanwhile(step) and meanwhile(step, top=1000))
    check("  but not if another line was selected as well, or one says something else", not meanwhile(step, top=1000, on=60) and not meanwhile(step, top=2700, last="y") and not meanwhile(step, last="y", top=400))

# ---- a number the brain gave before the window was read again, and several controls have that name -----------------------------
def aimed(was, now, id, name="Open"):
    """Which number is pressed, or nothing."""
    L = pilot.TerpPilot(None, None, lambda *a: False); w = Fake(rows=was.rows, at=dict(window_id=1), blind=False, old=False, tree="", url=""); L.names = byname.Names(w, 0); w.rows = now.rows
    try: return L.still(dict(do="click", id=id), w, ("Button", name))["id"]
    except pilot.Stop as e: return None
three = table(ana, bob, zoe)                    # their buttons are 2, 6 and 10
check("the window is as it was: the same number", aimed(three, table(ana, bob, zoe), 6) == 6)
check("a line came above: the number moves along", aimed(table(ana, bob), three := table(zoe, ana, bob), 6) == 10 and aimed(table(ana, bob), three, 2) == 6, aimed(table(ana, bob), three, 6))
check("a line above is gone", aimed(table(ana, bob, zoe), table(bob, zoe), 6) == 2)
check("one went and one came, so there are as many as before", aimed(table(ana, bob, zoe), table(bob, zoe, ("Kim", "7", False)), 6) == 2)
check("its own line is gone, and the next one stands in its place: not pressed", aimed(table(ana, bob, zoe), table(ana, zoe), 6) is None and aimed(table(ana, bob, zoe), table(ana, zoe, ("Kim", "7", False)), 6) is None)
check("only the number beside it changed: still that one", aimed(table(ana, bob), table(ana, ("Bob", "21", False)), 6) == 6 and aimed(table(ana, bob), table(("Ana", "11", True), ("Bob", "20", False)), 6) == 6)
kim = "Kim", "7", False
check("its own line became another one, and all the others stayed: not pressed", aimed(table(ana, bob, zoe), table(ana, kim, zoe), 6) is None, aimed(table(ana, bob, zoe), table(ana, kim, zoe), 6))
check("one line is left of several: only pressed if it is that one", aimed(table(ana, bob), table(ana), 6) is None and aimed(table(ana, bob), table(bob), 6) == 2 and aimed(table(ana, bob), table(bob), 2) is None, [aimed(table(ana, bob), table(x), n) for x, n in ((ana, 6), (bob, 6), (bob, 2))])
check("the last line moved up, so its old number is none at all: still found", aimed(table(ana, bob, zoe), table(bob, zoe), 10) == 6)
check("there was one line, and now there are two", aimed(table(bob), table(bob, kim), 2) == 2 and aimed(table(bob), table(kim, bob), 2) == 6 and aimed(table(bob), table(ana, kim), 2) is None, [aimed(table(bob), table(*x), 2) for x in ((bob, kim), (kim, bob), (ana, kim))])
flat = lambda n, *more: native([*more, *[dict(role="Button", label="Open")] * n]); check("nothing tells them apart: the number holds as long as nothing came or went", aimed(flat(3), flat(3), 1) == 1 and aimed(flat(3), flat(2), 1) is None and aimed(flat(3), flat(3, dict(role="Button", label="New")), 1) is None)
big = lambda n: table(*[(f"Name {i}", str(i), False) for i in range(n)]); one, two = big(100), big(101); t = time.perf_counter(); got = aimed(one, two, 6); ms = 1000 * (time.perf_counter() - t); check("a hundred of them take no time", got == 6 and ms < 200, (got, ms)); print(f"     {ms:.0f} ms to tell which of 100 it is")
one, two = big(1200), big(1201); t = time.perf_counter(); got = aimed(one, two, 4798); ms = 1000 * (time.perf_counter() - t); check("nor do as many as a window can have", got == 4798 and ms < 500, (got, ms))
round_ = native([dict(role="Group", label="A", parent_index=1), dict(role="Group", label="B", parent_index=0), dict(role="ListItem", label="C", parent_index=0)]); round_.sought, round_.cut = "", (0, 0, False); done = []
threading.Thread(target=lambda: done.append((pilot.as_it_was(round_), pilot.knobs.crowd(round_))), daemon=True).start(); time.sleep(.3); check("two controls that say they stand in each other do not hold it up", done)
print(f"{good}/{good + bad}", flush=True); sys.exit(bool(bad))
