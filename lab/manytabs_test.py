"""Closing the duplicate tabs, or all those of a site: which ones stand on the card, which are closed after the yes, which stay, and the way back.

    python lab/manytabs_test.py         with a stand-in for the browser: its tabs, addresses and boxes are made up here, no window is opened
"""
import sys
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import manytabs, page, pilot, privacy, sent, surf, tongue, undo
bad = []


def check(name, ok, more=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"   {more!r}"[:700]), flush=True); ok or bad.append(name)


class T:
    """One tab: its name, its address, what the browser adds behind the name, and what stands on it."""
    count = 0
    def __init__(self, name, url, more="", box="", role="Edit", plain=False, fixed=False, text="Words", asks="", private=False):
        T.count += 1; self.id, self.name, self.url, self.more, self.asks, self.private = T.count, name, url, more, asks, private
        el = Fake(GetCachedPropertyValue=lambda _: fixed); self.rows = [dict(role="Text", label=x, value="", plain=False, el=el) for x in text.split()] + ([dict(role=role, label="Box", value=box, plain=plain, el=el)] if box else [])


class Browser:
    """A stand-in for a browser window. It closes and brings back tabs as Chrome does: the next one shows, and the last one closed comes first."""
    asks, known_page, app, fox, lag = "", None, "chrome.exe", False, 0
    def __init__(self, *tabs, on=0): self.open, self.on, self.gone, self.shown, self.at = list(tabs), tabs[on], [], [], dict(window_id=5); self.of, self.went, self.new = (tabs[on].id,), [], None; self.doc = Fake(CurrentName="", FindAllBuildCache=lambda *_: self.on.rows)
    def tap(self): pass
    def glance(self): return self
    def steady(self): return self
    body = property(lambda self: self.on.rows); url = property(lambda self: self.on.url)
    tabs = property(lambda self: [dict(id=t.id, label="(private)" if t.private == "name" else t.name, selected=t is self.on, el=Fake(CachedName=t.name + t.more)) for t in self.open])
    def read(self):
        if self.on.private: raise page.Private("private")
        self.lag -= 1
        if self.lag < 0: self.of = (self.on.id,)
        self.asks, self.doc.CurrentName = self.on.asks, self.on.name; return self
    def click(self, tab): self.on = next(t for t in self.open if t.id == tab["id"]); self.shown.append(self.on.name)
    def which(self): return self.of
    def close_tab(self, only=None):
        if only not in (None, self.on.id): raise page.Stop("you went to another tab")
        n = self.open.index(self.on); self.gone.append((n, self.on)); self.open.pop(n); self.on = self.open[min(n, len(self.open) - 1)]
    def chord(self, keys):
        n, t = (len(self.open), T("New Tab", "")) if keys == "ctrl+t" else self.gone.pop(); T.count += 1; t.id = T.count; self.open.insert(n, t); self.on = t
    def visit(self, url): self.went.append(url); self.on.name, self.on.url = "again", url


page.client = lambda: Fake(kinds=0, wanted=0); page.rows_of = lambda rows, *_: rows; page.written = lambda el: ""
undo.there = lambda h: True; privacy.names.shut = lambda h, url=None: None; sent.BOOK.shut = lambda h: False


def run(b, of, yes=True, card=None):
    """Gives what it said, what was asked, and the whole of it for looking further."""
    asked, me = [], Fake(check=lambda: None, waited=0, report="", past=undo.Past()); page.address = lambda h: b.on.url
    def approve(what, item="", many=()): asked.append((what, list(many))); card and card(b); return yes
    host = Fake(terppilot=me, approve=approve, desktop=Fake(went=[])); host.desktop.go = lambda url, stay: (host.desktop.went.append(url), b.open.append(T("again", url)), setattr(b, "on", b.open[-1])); s = surf.Surf(host); s.there = lambda _: None
    try: said = s.serve(dict(do="web", act="close tabs", of=of), b)
    except pilot.No: said = "NO"
    except Exception as e: said = f"{type(e).__name__}: {e}"
    return Fake(said=said, asked=asked, me=me, host=host, left=[t.name for t in b.open], lines=[x for x in asked[0][1] if x[:1].isdigit()] if asked else [], notes=" ".join(x for x in asked[0][1] if not x[:1].isdigit()) if asked else "")


A, B, V = "https://shop.test/lamp?id=4", "https://news.test/", "https://www.youtube.com/watch?v="

# duplicates
b = Browser(T("Lamp", A), T("News", B), T("(3) Lamp", A), T("Lamp", A), T("Other", "https://o.test/"), on=1); r = run(b, "duplicates")
check("one card for all of them", r.asked and len(r.asked) == 1 and r.asked[0][0] == "Close these 2 tabs" and len(r.lines) == 2 and "shop.test" in r.lines[0], r.asked)
check("  one stays, the others go, and he is where he was", r.left == ["Lamp", "News", "Other"] and b.on.name == "News" and r.said.startswith("Closed 2 tabs."), (r.said, r.left))
check("  tabs whose name is there once are never shown", "Other" not in b.shown, b.shown)
check("  the card says what cannot be known", "text typed in it" in r.notes and "One of each stays open" in r.notes, r.notes)
ok, said = undo.take(r.me, {}); check("  one undo brings all of them back, each in its place", ok and [t.name for t in b.open] == ["Lamp", "News", "(3) Lamp", "Lamp", "Other"] and b.on.name == "News" and "2 tabs" in said, (ok, said, [t.name for t in b.open]))
b = Browser(T("Lamp", A), T("Lamp", A), on=1); r = run(b, "duplicates"); check("the one in front is the one that stays", b.open == [b.on] and b.on.id == T.count and "Close this tab" == r.asked[0][0], (r.asked, r.said))
b = Browser(T("Lamp", A), T("News", B), T("Lamp", A), on=1); r = run(b, "duplicates", yes=False); check("after a no nothing is closed", r.said == "NO" and len(r.left) == 3 and not r.me.past.done and b.on.name == "News", (r.said, r.left))
for why, k in (("plays", dict(more=" - Audio playing")), ("is muted while it plays", dict(more=" - Audio muted")), ("is pinned", dict(more=" - Pinned")), ("records", dict(more=" - Microphone recording")), ("has words in a box", dict(box="Dear Ada")), ("has words in an editor", dict(box="Dear Ada", plain=True)), ("asks something", dict(asks="Leave site?"))):
    b = Browser(T("News", B), T("Lamp", A), T("Lamp", A, **k)); keep = b.open[2]; r = run(b, "duplicates"); check(f"one that {why} is the one to keep", keep in b.open and len(b.open) == 2, (r.said, r.left))
    b = Browser(T("Lamp", A), T("Lamp", A, **k)); r = run(b, "duplicates"); check(f"  and stays beside the one in front", len(b.open) == 2 and not r.asked and "Left open: Lamp" in r.said, (r.said, r.asked))
for what, k in (("a search that its address has as well", dict(box="4")), ("a box that takes no words", dict(box="Copy me", fixed=True)), ("a list to choose from", dict(box="English", role="ComboBox")), ("a group of tabs", dict(more=" - Part of group Work")), ("much memory", dict(more=" - High memory usage - 900 MB"))):
    b = Browser(T("Lamp", A), T("Lamp", A, **k)); r = run(b, "duplicates"); check(f"{what} is no reason to stay", len(b.open) == 1, (r.said, r.left))

# what is the same address
same = lambda x, y, **k: manytabs.twins(*(Fake(url=u, says=frozenset(s.split())) for u, s in ((x, k.get("a", "one two")), (y, k.get("b", "one two")))))
check("the part after # does not count where it is a place on the page", same(B + "a#top", B + "a") and same(B + "a#top", B + "a#end") and same(B + "a", B + "a"))
check("  but does where it is the page", not same(B + "#/inbox", B + "#/sent") and not same(B + "#!a", B) and not same(B + "#inbox", B + "#sent", b="three four") and same(B + "#/inbox", B + "#/inbox"))
check("anything else that is different counts", not any(same(B + x, B + y) for x, y in (("a?p=1", "a?p=2"), ("a", "a/"), ("a", "A"), ("a?x=1#t", "a#t"))) and not same("http://news.test/", B))
b = Browser(T("Lamp", A), T("Lamp", A + "0")); r = run(b, "duplicates"); check("the same name with another address is no duplicate", len(b.open) == 2 and not r.asked and "no tab that is open twice" in r.said, r.said)
b = Browser(T("New Tab", "chrome://newtab/"), T("News", B), T("New Tab", "chrome://newtab/"), on=1); r = run(b, "duplicates"); check("what could not be opened again stays", len(b.open) == 3 and not r.asked, (r.said, r.left))

# a site
tube = lambda **k: Browser(T("News", B), T("Cats - YouTube", V + "1"), T("Dogs - YouTube", V + "2", **k), T("How I left YouTube", "https://blog.test/"), T("Fake - YouTube", "https://bad.test/"))
b = tube(); r = run(b, "youtube", card=lambda b: check("no tab of the site is shown before the yes, so no video starts", b.shown == [], b.shown))
check("all that have the site's name are on the card, and it says that others stay", len(r.lines) == 4 and not any("News" in x for x in r.lines) and "another site" in r.notes, r.lines)
check("  only what really is that site goes", r.left == ["News", "How I left YouTube", "Fake - YouTube"] and "another site" in r.said and b.on.name == "News", (r.said, r.left))
undo.take(r.me, {}); check("  and comes back", len(b.open) == 5 and b.on.name == "News", [t.name for t in b.open])
b = tube(); b.on = b.open[1]; r = run(b, "youtube"); check("the one in front stays, though it is that site", "Cats - YouTube" in r.left and "Dogs - YouTube" not in r.left and "in front" in r.notes, (r.left, r.notes))
b = tube(box="My comment"); r = run(b, "youtube"); check("typed words are seen before it goes, and it stays", "Dogs - YouTube" in r.left and "Cats - YouTube" not in r.left and "typed" in r.said, (r.said, r.left))
b = tube(more=" - Audio playing"); r = run(b, "youtube"); check("the one that plays is not among those", not any("Dogs" in x for x in r.lines) and "Dogs - YouTube" in r.left and "plays sound" in r.notes, r.asked)
check("Google is not its mail", manytabs.of_site("https://www.google.com/search?q=a", "google") and not manytabs.of_site("https://mail.google.com/", "google") and manytabs.of_site("https://mail.google.com/mail", "gmail") and manytabs.of_site("https://music.youtube.com/", "youtube") and not manytabs.of_site("https://youtube.com.bad.test/", "youtube") and not manytabs.of_site("https://notyoutube.com/", "youtube"))
check("a search about Google Maps is not Google Maps, and a table is no document", not manytabs.of_site("https://www.google.com/search?q=google+maps", "google maps") and manytabs.of_site("https://www.google.com/maps/place/x", "google maps") and manytabs.of_site("https://docs.google.com/document/d/1/edit", "google docs") and not manytabs.of_site("https://docs.google.com/spreadsheets/d/1/edit", "google docs"))
box = lambda text, url: manytabs.typed([dict(role="Edit", plain=True, value=text, el=None)], url)
check("words of his that only happen to be a part of the address are seen", box("yes", "https://a.test/yesterday") and box("ok", "https://facebook.com/") and box("cat", "https://a.test/category/4") and not box("Red  lamp", "https://a.test/find?q=red+lamp") and not box("red lamp", "https://a.test/red%20lamp/"))

# between the card and the yes
def later(what, card, of="youtube", stays="Dogs - YouTube"):
    b = tube(); r = run(b, of, card=card); check(what, stays in r.left, (r.said, r.left)); return b, r
later("it shows another page now: it stays", lambda b: vars(b.open[2]).update(name="Birds - YouTube"), stays="Birds - YouTube"); later("it plays now: it stays", lambda b: vars(b.open[2]).update(more=" - Audio playing"))
later("the browser says something about it in a language not known here: it stays", lambda b: vars(b.open[2]).update(name="Dogs - YouTube \u2013 Audio wird wiedergegeben"), stays="Dogs - YouTube \u2013 Audio wird wiedergegeben")
b, r = later("he went to it: it stays, and he stays there", lambda b: setattr(b, "on", b.open[2])); check("  and he is not taken away from it", b.on.name == "Dogs - YouTube", b.on.name)
b = tube(); r = run(b, "youtube", card=lambda b: b.open.append(T("New - YouTube", V + "3"))); check("one that came after the card stays", "New - YouTube" in r.left, r.left)
b = Browser(T("News", B), T("Lamp", A), T("Lamp", A)); r = run(b, "duplicates", card=lambda b: vars(b.open[2]).update(url=A + "9")); check("another address under the same name: it stays", len(b.open) == 3, (r.said, r.left))
b = Browser(T("News", B), T("Lamp", A), T("Lamp", A)); r = run(b, "duplicates", card=lambda b: b.open.pop(1)); check("the one that was to stay is gone: so the other one stays", r.left == ["News", "Lamp"], (r.said, r.left))
b = tube(); was = b.close_tab; b.close_tab = lambda only: (was(only), setattr(b, "on", b.open[-1]))[0]; r = run(b, "youtube"); check("the browser may show any other tab after one is closed", "Dogs - YouTube" not in r.left, (r.said, r.left))
b = tube(); b.close_tab = lambda only: (_ for _ in ()).throw(page.Stop("the page may be asking something first")); r = run(b, "youtube"); check("one that does not close ends it, and nothing is claimed", len(b.open) == 5 and r.said.startswith("I closed no tab. I stopped there") and not r.me.past.done, r.said)
b = tube(); was = b.close_tab; b.close_tab = lambda only: (was(only), (_ for _ in ()).throw(page.Stop("the tab is still open")))[0]; r = run(b, "youtube"); check("one that went after all, only late, is counted and can come back", r.said.startswith("Closed 2 tabs") and undo.take(r.me, {})[0] and len(b.open) == 5, (r.said, len(b.open)))
b = tube(); was = b.close_tab; b.close_tab = lambda only: (setattr(b, "on", b.open[0]), was(only))[1]; r = run(b, "youtube"); check("he goes to another tab in the very moment before the press: his is not closed", len(b.open) == 5 and "you went to another tab" in r.said, (r.said, r.left))
b = Browser(T("News", B), T("Lamp", A), T("Lamp", A)); b.of = (b.open[1].id,); b.open[2].rows = b.open[1].rows; c = manytabs.Closer(Fake(host=None, check=lambda: None, show=lambda p, t: p.click(t), there=lambda p: None), b); c.at = b.on.id
c.docs = {b.open[1].id: b.of}; b.lag = 1; seen = c.look(b.tabs[2]); check("the page of the tab before is still up: it is waited for", not seen.why and b.of == (b.open[2].id,), seen)
b.lag = 10 ** 9; b.of = (b.open[1].id,); seen = c.look(b.tabs[2]); check("  and when its own does not come, it stays", seen.why == "I could not read it", seen)
def halt(b, n=2):
    def close(only, was=b.close_tab): was(only); b.me.check = lambda: (_ for _ in ()).throw(pilot.Halt())
    b.close_tab = close
b = tube(); asked = []; me = Fake(check=lambda: None, waited=0, report="", past=undo.Past()); b.me = me; halt(b); s = surf.Surf(Fake(terppilot=me, approve=lambda *a, **k: True, desktop=None)); s.there = lambda _: None
try: s.serve(dict(do="web", act="close tabs", of="youtube"), b); ended = False
except pilot.Halt: ended = True
check("stop in the middle: the rest stays, and it says how far it came", ended and len(b.open) == 4 and me.report == "Closed 1 tab." and len(me.past.done) == 1, (ended, me.report, len(b.open)))

# undo, private windows, other browsers
b = tube(); r = run(b, "youtube"); b.open.pop(1); check("he closed one himself since: they are opened by their addresses, and his stays closed", undo.take(r.me, {})[0] and sorted(b.went) == [V + "1", V + "2"] and "How I left YouTube" not in [t.name for t in b.open], b.went)
check("  in the window they were in, not in the browser that Windows would take", r.host.desktop.went == [], r.host.desktop.went)
b = tube(); r = run(b, "youtube"); b.gone.append((1, T("Mine - YouTube", V + "9"))); ok, said = undo.take(r.me, {}); urls = [t.url for t in b.open]
check("another tab came back too: he is told, without its name or address", not ok and "I left it open" in said and "Mine" not in said and V + "9" not in said and all(V + i in urls for i in "129"), (said, urls))
b = tube(); r = run(b, "youtube"); b.open.pop(1); real, b.visit = b.visit, lambda url: (_ for _ in ()).throw(page.NoBar("the address bar did not take the address")); ok, said = undo.take(r.me, {}); b.visit = real
check("they cannot be opened right now: it says so, and undo once more does it", not ok and "2 of the tabs" in said and undo.take(r.me, {})[0] and sorted(b.went) == [V + "1", V + "2"], (ok, said, b.went))
b = tube(); r = run(b, "youtube"); b.open.pop(1); b.visit = lambda url: (_ for _ in ()).throw(page.Stop("the page did not load")); ok, said = undo.take(r.me, {}); check("one that does not load is told", "did not load" in said, (ok, said))
sent.BOOK.shut = lambda h: True; b = tube(); r = run(b, "youtube"); check("a private window is left alone", len(b.open) == 5 and not r.asked and "private window" in r.said, r.said); sent.BOOK.shut = lambda h: False
b = Browser(T("News", B), T("Bank", A, private="name"), T("Bank", A, private="name")); r = run(b, "duplicates"); check("private tabs are neither shown nor named", b.shown == [] and "Bank" not in str((r.said, r.asked)), (r.said, b.shown))
b = Browser(T("News", B), T("Bank", A, private=True), T("Bank", A, private=True)); r = run(b, "duplicates"); check("one that turns out to be private is not named", len(b.open) == 3 and "Bank" not in str((r.said, r.asked)), r.said)
b = tube(); b.app = "firefox.exe"; r = run(b, "youtube"); check("Firefox: the card says that pinned and playing are not known", "pinned or play sound" in r.notes, r.notes)
r = run(tube(), "evil"); check("a site it does not know is not guessed", not r.asked and r.said.startswith("Unsure"), r.said)

# his words
s, p = surf.Surf(Fake()), Fake(tap=1, app="chrome.exe", at=dict(window_id=1)); of = lambda t: (s.quick(t, p) or {}).get("of")
for t, want in {"Close the duplicate tabs": "duplicates", "close all my duplicate tabs please": "duplicates", "Can you close the duplicates?": "duplicates", "close all tabs that are open twice": "duplicates", "get rid of the duplicate tabs": "duplicates",
                "close all the YouTube tabs": "youtube", "Close all of my Reddit tabs.": "reddit", "close the YouTube tabs": "youtube", "close every YouTube tab": "youtube", "close all tabs from GitHub": "github"}.items(): check(t, of(t) == want, s.quick(t, p))
for t in ("close the YouTube tab", "close this tab", "close all tabs", "close the other tabs", "close all tabs but the YouTube tabs", "close all but YouTube tabs", "don't close the YouTube tabs", "do not close the duplicate tabs", "close all the lamp tabs", "how do I close duplicate tabs", "open the YouTube tabs", "remove duplicates",
          "close all the YouTube tabs and open Gmail", "close YouTube", "close all the tabs", "close the duplicate file"): check(f"left alone: {t}", not of(t), s.quick(t, p))
for code, says in dict(de=("Schließ die doppelten Tabs", "Schließe alle YouTube Tabs"), es=("Cierra las pestañas duplicadas", "Cierra todas las pestañas de YouTube"), fr=("Ferme les onglets en double", "Ferme tous les onglets YouTube"), pt=("Fecha as abas duplicadas", "Fecha todas as abas do YouTube"), it=("Chiudi le schede duplicate", "Chiudi tutte le schede di YouTube")).items():
    tongue.use(code)
    try: got = [of(tongue.en(t)) for t in says]; check(f"{code}: his words, and the question", got == ["duplicates", "youtube"] and tongue.card("Close these 3 tabs") != "Close these 3 tabs" != tongue.card("Close this tab"), got)
    finally: tongue.use("en")
print(f"{len(bad)} wrong" if bad else "all right"); sys.exit(bool(bad))
