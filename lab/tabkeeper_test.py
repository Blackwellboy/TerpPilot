"""Many browser tabs at once: how many there are, which, closing a site's, the others, the doubles, and bringing them back.

    python lab/tabkeeper_test.py                    his words, which tabs are meant, and the whole way with a browser that is only played here
    python lab/aside.py lab/tabkeeper_test.py page  the same in Chrome; with EDGE=1 in Edge
"""
from here import LAB, ROOT
import sys, time
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import page, pilot, reflex, tabkeeper as tk, undo
bad, clock = [], time.perf_counter


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if ok else str(more)[:600], flush=True)
    bad.append(what) if not ok else None


CHROME = Fake(tap=1, app="chrome.exe", at=dict(window_id=1))
OPEN = ("Open a new tab", "New tab")
IN_CHROME = ("Open a fresh Chrome tab", "Open a new tab in Chrome", "New tab in Chrome")
C = lambda which, **more: dict(do="tabs", act="close", which=which, **more)
SAID = {
    "How many tabs do I have open?": dict(act="count"), "how many tabs are open right now": dict(act="count"), "Count my tabs please": dict(act="count"), "How many YouTube tabs do I have open?": dict(act="count", which=["youtube"]),
    "how many tabs are open in all windows": dict(act="count", where="all"), "how many tabs do I have open in this window": dict(act="count"),
    "What tabs are open?": dict(act="list"), "Which tabs do I have open?": dict(act="list"), "list my tabs": dict(act="list"), "what are my open tabs": dict(act="list"), "Can you tell me what tabs I have open": dict(act="list"), "What tabs do I have open across all my windows?": dict(act="list", where="all"),
    "Close the YouTube tabs.": C(["youtube"]), "close all my Reddit tabs": C(["reddit"]), "Get rid of all the Hacker News tabs please": C(["hacker news"]), "close every Amazon tab": C(["amazon"]), "close the YouTube and Reddit tabs": C(["youtube", "reddit"]),
    "close all tabs from Wikipedia": C(["wikipedia"]), "close all the YouTube tabs in every window": C(["youtube"], where="all"), "close all YouTube tabs except this one": C(["youtube"], but=["this"]), "close the empty tabs": C("empty"),
    "Close all the other tabs.": C("others"), "Can you close the other tabs for me?": C("others"), "close the rest of my tabs": C("others"), "close every other tab": C("others"), "close the tab on the right": C("right", one=True), "close every tab to the right": C("right"), "only keep this tab open": C("others"), "close the other tab": C("others", one=True), "close all the other tabs except my mail": C("others", but=["mail"]),
    "Close the tabs to the right": C("right"), "close all tabs on the left": C("left"), "close everything to the right of this tab": C("right"), "close all the tabs to the right of this one": C("right"), "close all tabs after this one": C("right"),
    "Close duplicate tabs": C("duplicates"), "close all the duplicate tabs please": C("duplicates"), "close tabs that are open twice": C("duplicates"), "deduplicate my tabs": C("duplicates"),
    "Close everything except my mail and this one": C("all but", but=["mail", "this"], ask=True), "close all tabs but this one": C("all but", but=["this"]), "close all tabs except Gmail, YouTube and this one": C("all but", but=["gmail youtube", "this"]), "close every tab that isn't this one": C("all but", but=["this"]), "close all my tabs except for my e-mail": C("all but", but=["e mail"]),
    "Open that tab again": dict(act="open again"), "reopen the last closed tab": dict(act="open again"), "Bring back the tab I just closed.": dict(act="open again"), "reopen the tab I closed by accident": dict(act="open again"), "bring that tab back": dict(act="open again"), "I didn't mean to close that tab": dict(act="open again"), "restore the closed tab": dict(act="open again")}
ALONE = ("close this tab", "close the tab", "close the YouTube tab", "close the tabs", "close all tabs", "close all my tabs", "close everything", "close everything except Discord", "close everything except my mail", "close all the windows", "close the other window", "close the others", "close the tabs I don't need",
         "close the old tabs", "close all the shopping tabs", "close the last three tabs", "close the first two tabs", "close tabs", "close the tabs that are playing music", "close the tabs to the", "close the tabs except", "close all tabs except my mail and", "close all tabs except my", "close everything but the", "close all the other tabs and open YouTube",
         "close all the other tabs and tell me the news", "close the YouTube tabs then go to Reddit", "how many tabs can Chrome handle", "how many tabs", "how many tabs is too many", "how many guitar tabs are on this site", "how many tabs are there on this page", "close the other tabs on this page", "how many tabs are", "close everything except this one and Discord and", "what tabs should I close", "what is a tab", "what tabs", "which tab is playing music", "go to the tab with the invoice",
         "open the new tab", "open the YouTube tab", "open the first tab", "next tab", "switch tabs", "move this tab to the other window", "pin this tab", "mute the other tabs", "bookmark all tabs", "don't close the other tabs", "should I close the other tabs", "I closed the other tabs", "why are so many tabs open", "press tab", "press control shift tab",
         "open a new tab and search for cats", "don't open a new tab", "never open a fresh Chrome tab", "open two new tabs", "open a new tab in Chrome and close this one", "open a new tab.txt", "open the file new tab", "search for open a new tab", 'open "a new tab"', '"Open a new tab in Chrome"', "open a new tab on this page",
         "new tab and search for cats", "new tab.txt", "type new tab", '"New tab"', "new tab in Chrome and close this one",
         "close the settings and the tab bar", "close the table", "close the tablet app", "open the last tab", "show me my tabs", "save my tabs", "reload all tabs", "close the new tabs", "group my tabs", "open all the tabs in a new window", "undo that", "bring back the page", "restore the window", "close the tabs in the sidebar on Figma", "how do I close duplicate tabs", "close the Reddit and not the YouTube tabs", "close the Reddit tabs and not the YouTube tabs", "close not the YouTube tabs", "close Reddit and leave the YouTube tabs", "please don't close the YouTube tabs", "never close the YouTube tabs", "sort my tabs", "compare these two tabs", "close the other tabs in all windows", "open that again")


def words_alone():
    K = tk.Tabkeeper(Fake(terppilot=None))
    for said, want in SAID.items():
        got = K.quick(said, CHROME); more = got and got.pop("more", None); want = dict(want, do="tabs")
        if said.startswith("close all tabs except Gmail"): continue         # below: three names
        check(said, got == want, got); check(f"  his usual pause first: {said}", bool(more) == (want["act"] in ("close", "open again")), more)
    got = K.quick("close all tabs except Gmail, and YouTube and this one", CHROME); check("three that stay", got and got["but"] == ["gmail", "youtube", "this"], got)
    for said in ALONE:
        got = K.quick(said, CHROME); check(f"left alone: {said}", got is None, got)
    check("only in a browser", K.quick("close the other tabs", None) is None and K.quick("close the other tabs", Fake(tap=1, app="Discord.exe", at={})) is None and K.quick("close the other tabs", Fake(app="chrome.exe", at={})) is None)
    every = list(SAID) + list(ALONE) + ["close the " + "very " * 18 + "tab", "close all the tabs from " + "a and " * 12]; most = 0
    for said in every:
        t = clock(); [K.quick(said, CHROME) for _ in range(20)]; most = max(most, (clock() - t) / 20)
    check("in no time while he talks", most < .002, f"{1000 * most:.2f} ms")


# ---- which tabs ---------------------------------------------------------------
def tab(i, name, on=False, x=None):
    """As page.tabs gives it, from what Chrome calls it."""
    return dict(id=i, role="TabItem", web=False, label=name if name == tk.SECRET else page.tab_name(name), raw=name, loud=" - Audio playing" in name, selected=on, at=((x if x is not None else i) * 100, 0, (x if x is not None else i) * 100 + 100, 30))


ROW = [tab(1, "(12) lofi hip hop - YouTube - Audio playing"), tab(2, "Inbox (4) - ada@example.com - Gmail - Pinned"), tab(3, "Kettle, 1.7 L : Harbor & Finch"), tab(4, "How to descale a kettle - YouTube", True), tab(5, "YouTube changes its rules - Northbank News"),
       tab(6, "Black hole - Wikipedia"), tab(7, "Meet - abc-defg-hij - Microphone recording"), tab(8, tk.SECRET), tab(9, "Amazon.com: copper kettle"), tab(10, "Amazon rainforest - Wikipedia"), tab(11, "Stack Overflow - Where Developers Learn")]
ids = lambda some: [t["id"] for t in some]
why = lambda p: {t["id"]: w for t, w in p.stay}


def which_ones():
    p = tk.plan(ROW, ["youtube"]); check("a site's tabs, not one that is about it", ids(p.close) == [1, 4] and why(p) == {5: "only mentions it"} and p.sure, p)
    p = tk.plan(ROW, "others"); check("the others: pinned, sound, a call and a private one stay", ids(p.close) == [3, 5, 6, 9, 10, 11] and why(p) == {1: "it plays sound", 2: "pinned", 7: "a call or a recording is going on"} and p.private == 1, p)
    p = tk.plan(ROW, "right"); check("to the right", ids(p.close) == [5, 6, 9, 10, 11] and p.private == 1, p)
    p = tk.plan(ROW, "left"); check("to the left", ids(p.close) == [3] and set(why(p)) == {1, 2}, p)
    p = tk.plan(ROW, "all but", ["mail", "this"]); check("but my mail and this one", ids(p.close) == [3, 5, 6, 9, 10, 11] and 2 not in why(p) and 4 not in why(p), p)
    p = tk.plan(ROW, "all but", ["wikipedia"]); check("but one site: this one goes too", ids(p.close) == [3, 4, 5, 9, 11], p)
    p = tk.plan(ROW, ["amazon"]); check("Amazon is the shop and not the forest", ids(p.close) == [9] and p.sure and why(p) == {10: "only mentions it"}, p)
    p = tk.plan(ROW, ["kettle"]); check("a word in the titles is less sure, so it asks", ids(p.close) == [3, 4, 9] and not p.sure, p)
    p = tk.plan(ROW, ["youtube"], ["this"]); check("a site's but this one", ids(p.close) == [1], p)
    p = tk.plan(ROW, ["youtube", "wikipedia"]); check("two sites", sorted(ids(p.close)) == [1, 4, 6, 10], p)
    p = tk.plan(ROW, [3, 6, 2]); check("by the numbers the planner gives", ids(p.close) == [3, 6] and why(p) == {2: "pinned"}, p)
    for what, how, kind in (("a number that is gone", ([3, 99],), tk.Trouble), ("a site he has not open", (["netflix"],), tk.Unsure), ("an exception that is not there closes nothing", ("all but", ["netflix"]), tk.Trouble)):
        try: got = tk.plan(ROW, *how)
        except Exception as e: got = e
        check(what, type(got) is kind, repr(got))
    mix = [tab(1, "A", x=3), tab(2, "B", True, x=1), tab(3, "C", x=0), tab(4, "D", x=2)]; check("a tab he has moved: the order on the screen counts", ids(tk.plan(mix, "right").close) == [4, 1] and ids(tk.plan(mix, "left").close) == [3])
    down = [dict(t, at=(0, 30 * n, 200, 30 * n + 30)) for t, n in zip(mix, (2, 1, 0, 3))]; check("tabs in a column", ids(tk.plan(down, "right").close) == [1, 4], ids(tk.plan(down, "right").close))
    all_yt = [tab(1, "One - YouTube"), tab(2, "Two - YouTube", True)]; p = tk.plan(all_yt, ["youtube"]); check("never all of them: the window would go too", ids(p.close) == [1] and why(p) == {2: "without it the window would close"}, p)
    e = [tab(1, "New Tab"), tab(2, "Neuer Tab"), tab(3, "How to use a new tab - Blog", True)]; check("empty ones", ids(tk.plan(e, "empty").close) == [1, 2])
    for name, label, want in (("mail", "Inbox (4) - ada@example.com - Gmail", 2), ("e mail", "Mail - Ada - Outlook", 2), ("mail", "Best email clients - PC Paper", 1), ("mail", "Black hole - Wikipedia", 0), ("x", "Home / X", 2), ("x", "The X files - Wikipedia", 0), ("github", "ada/kettle: tools - GitHub", 2), ("stack overflow", "python - Sort a list - Stack Overflow", 2), ("amazon", "Kessel : Amazon.de : K\u00fcche", 2),
                              ("harbor and finch", "Kettle : Harbor & Finch", 0), ("wikipedia", "Black hole \u2013 Wikipedia", 2), ("recipes", "Best recipe for soup", 1), ("netflix", "www.netflix.com/browse", 2), ("tube", "One - YouTube", 0), ("notion", "The notion of time", 1), ("reddit", "Best kettle : r/tea", 2), ("github", "GitHub - ada/kettle: tools", 2), ("discord", "Discord | #general | Tea", 2), ("youtube", "YouTube changes its rules - News", 1)):
        check(f"{name} and {label!r}: {want}", tk.fits(name, label) == want, tk.fits(name, label))
    for name, label, sure in (("youtube", "YouTube - Wikipedia", 0), ("youtube", "YouTube alternatives - Blog", 0), ("youtube", "Why I left YouTube", 0), ("claude", "An interview with Jean-Claude", 0), ("netflix", "10 best shows on Netflix", 0), ("youtube", "YouTube: a history | The Paper", 0), ("mail", "Email | A Dictionary", 0), ("x", "What happened on X", 0), ("reddit", "How to ask : r/tea - Blog", 0),
                              ("twitter", "Home / X", 1), ("reddit", "Best kettle : r/tea", 1), ("youtube", "Song - YouTube", 1), ("amazon", "Amazon.com: kettle", 1), ("mail", "Mail - Ada - Outlook", 1), ("netflix", "www.netflix.com/browse", 1), ("youtube", "YouTube", 1)):
        p = tk.plan([tab(1, label), tab(2, "Z", True)], [name]); check(f"{name} and {label!r}: {'closed at once' if sure else 'asked first'}", ids(p.close) == [1] and p.sure == bool(sure), p)
    p = tk.plan([tab(1, "Cats - YouTube"), tab(2, "YouTube - Wikipedia"), tab(3, "Z", True)], ["youtube"]); check("an article about a site stays when the site itself is open", ids(p.close) == [1] and why(p) == {2: "only mentions it"}, p)
    docs = [tab(1, "Untitled document - Google Docs", True), tab(2, "Untitled document - Google Docs"), tab(3, "(2) Home / X"), tab(4, "(5) Home / X"), tab(5, "Home / X"), tab(6, tk.SECRET), tab(7, tk.SECRET), tab(8, "Lone page")]
    check("the same title makes only a candidate, and private ones make none", [ids(g) for g in tk.twins(docs)] == [[1, 2], [3, 4, 5]], tk.twins(docs))
    p = tk.doubles(docs, {1: "https://docs.test/a", 2: "https://docs.test/b", 3: "https://x.com/home", 4: "https://x.com/home/"}); check("doubles have the same address, and one of each stays", ids(p.close) == [4] and why(p) == {5: "same title, but I could not see its address"}, p)
    p = tk.doubles([tab(1, "S - Audio playing"), tab(2, "S", True), tab(3, "S"), tab(4, "S - Pinned")], dict.fromkeys((1, 2, 3, 4), "https://a.test/")); check("the one he is on stays, and so do sound and pins", ids(p.close) == [3] and set(why(p)) == {1, 4}, p)
    p = tk.doubles([tab(1, "S"), tab(2, "S - Pinned")], {1: "https://a.test/#1", 2: "https://a.test/#1"}); check("of a pinned one and a plain one the plain one goes", ids(p.close) == [1], p)
    p = tk.doubles([tab(1, "S"), tab(2, "S")], {1: "https://a.test/#1", 2: "https://a.test/#2"}); check("another place behind the # is another page", p.close == [], p)


def says():
    what, lines = tk.card(tk.plan(ROW, "others")); text = "\n".join(lines); check("the card: every one by name, what stays and why", what == "Close these 6 tabs" and lines[0] == "1. Kettle, 1.7 L : Harbor & Finch" and "Stays open: Inbox (4) - ada@example.com - Gmail (pinned)" in text and lines[-1] == "1 private tab stays open" and tk.SECRET not in text, (what, lines))
    what, lines = tk.card(tk.plan(ROW, ["youtube"])); check("the card says which plays sound", "lofi hip hop - YouTube (plays sound)" in lines[0], lines)
    for got, want in ((tk.report(["A"], []), "Closed it: A."), (tk.report(["A", "B"], [("C", "pinned")]), "Closed 2 tabs: A, B. Left open: C, pinned."), (tk.report(list("ABCDE"), [], 2), "Closed 5 tabs. 2 private tabs stayed open."), (tk.report([], [("C", tk.ASKING)]), f"I closed nothing. Left open: C, {tk.ASKING}."), (tk.report(["A"], [], 0, "Stopped."), "Stopped. Closed it: A.")):
        check(want, got == want, got)
    got = tk.listing(ROW[:3] + [tab(8, tk.SECRET)]); check("a short list by name, the private one only counted", got == "lofi hip hop - YouTube; Inbox (4) - ada@example.com - Gmail; Kettle, 1.7 L : Harbor & Finch; 1 private", got)
    got = tk.listing(ROW); check("a long one by site", got.startswith("2 on YouTube; 2 on Wikipedia; ") and got.endswith("; 1 private") and tk.SECRET not in got, got)
    B = lambda x, **k: dict(dict(role="Button", label=x, web=False, id=x), **k); T = lambda x, **k: dict(dict(role="Text", label=x, web=False, id=x), **k)
    box = [T("Leave site?"), T("Changes you made may not be saved."), B("Leave"), B("Cancel")]
    check("the browser's question, and the button that stays", tk.staying(box)[1]["label"] == "Cancel" and tk.staying([T("Website verlassen?"), B("Verlassen"), B("Abbrechen")])[1]["label"] == "Abbrechen" and tk.staying([T("Leave this page?"), B("Leave"), B("Stay on page")])[1]["label"] == "Stay on page")
    check("the words of a page or of a tab are not that question", tk.staying([dict(r, web=True) for r in box]) == (False, None) and tk.staying([dict(T("Leave site? - Forum"), role="TabItem"), B("Cancel")]) == (False, None) and tk.staying([T("North Shop wants to know your location"), B("Block"), B("Cancel")]) == (False, None))


# ---- the whole way ---------------------------------------------------------------
class Browser:
    """A browser that is only played: it closes what its close button is pressed for, says what page is in front, and has a stack of closed tabs."""
    vivaldi, asks, tap_ok = False, "", True

    def __init__(self, *some, window=1, app="chrome.exe"):
        self.app = app
        self.at, self.tabs_, self.closed, self.did, self.dialog, self.other, self.late = dict(window_id=window), [], [], [], None, None, 0
        for n, (name, url, *more) in enumerate(some, 10 * window):
            self.tabs_.append(dict(id=n, name=name, url=url, guards="guards" in more, on="on" in more, tight="tight" in more))
        self.next, self.doc_of = 900 * window, None

    # what page.py would give
    def strip(self):
        out = []
        for n, t in enumerate(self.tabs_):
            bare = t["name"]; el = Fake(CachedName=bare, CurrentName=bare, CurrentFrameworkId="Chrome", t=t, FindAll=lambda how, rule, t=t: (lambda b: Fake(Length=len(b), GetElement=b.__getitem__))([] if "Pinned" in t["name"] or t["tight"] and not t["on"] else [Fake(t=t, CurrentName="Close", CurrentClassName="TabCloseButton")]))
            out.append(dict(id=t["id"], role="TabItem", web=False, label=tk.SECRET if "secret" in bare else page.tab_name(bare), selected=t["on"], at=(100 * n, 0, 100 * n + 100, 30), el=el))
        return out
    def glance(self): return self
    def stir(self): pass
    def show(self, id):
        self.late, self.stale = 2, next((t for t in self.tabs_ if t["on"]), None)
        for t in self.tabs_: t["on"] = t["id"] == id
    def click(self, r):
        self.did.append(("show" if r["role"] == "TabItem" else "press", r["label"]))
        if r["role"] == "TabItem": self.show(r["id"])
        else: self.dialog = None
    def tap(self, x, y):
        t = self.aim; self.did.append(("cross", t["name"]))
        if t["guards"]: self.show(t["id"]); self.dialog = t
        else: self.shut(t)
    def shut(self, t):
        n = self.tabs_.index(t); self.tabs_.remove(t); self.closed.append(t)
        if t["on"] and self.tabs_: self.show(self.tabs_[min(n, len(self.tabs_) - 1)]["id"])
    def chord(self, keys):
        self.did.append(("keys", keys)); assert keys == "ctrl+shift+t"
        if self.closed: self.next += 1; t = dict(self.closed.pop(), id=self.next); self.tabs_.append(t); self.show(t["id"])
    def steady(self):
        now = next(t for t in self.tabs_ if t["on"])
        if self.late and self.stale: self.late -= 1; now = self.stale      # the page before still answers for a moment
        self.url = now["url"]; self.doc = Fake(GetCurrentPropertyValue=lambda _: (42, now["id"])) if now["url"] else None
        if "vault" in now["url"]: raise pilot.Private("his")
        self.body = [dict(role=r, label=x, web=False, id=x) for r, x in (("Text", "Leave site?"), ("Text", "Changes you made may not be saved."), ("Button", "Leave"), ("Button", "Cancel"))] if self.dialog else [dict(role="Text", label="Leave site?", web=True, id=1)]
        return self
    names = property(lambda self: [t["name"] for t in self.tabs_])


class Session:
    def __init__(self, browser, *more, yes=True, meanwhile=None):
        self.b, self.asked, self.yes, self.meanwhile, self.log, self.push = browser, [], yes, meanwhile, lambda *a, **k: None, lambda *a, **k: None
        all_ = {b.at["window_id"]: b for b in (browser, *more)}
        page.tabs = lambda h: all_[h].strip()
        page.box_of = lambda x: (setattr(next(b for b in all_.values() if x.t in b.tabs_), "aim", x.t), (5, 5, 15, 15))[1]
        page.client = lambda: Fake(CreatePropertyCondition=lambda *a: None)
        self.halted, self.L = 0, None
        def halt(): self.halted -= 1; (_ for _ in ()).throw(pilot.Halt()) if self.halted == 0 else None
        self.terppilot = self.L = Fake(check=halt, waited=0, report="", past=undo.Past(), goal="", steps=[], served=0)
        self.L.take_back = lambda step, w: pilot.TerpPilot.take_back(self.L, step, w)
        self.desktop = Fake(windows=lambda: [dict(app_name=b.app, window_id=h) for h, b in all_.items()] + [dict(app_name="notepad.exe", window_id=77)], at=lambda x: all_[x["window_id"]])
        self.L.past.begin(); self.K = tk.Tabkeeper(self)

    def approve(self, what, chosen="", many=()):
        self.asked.append((what, list(many))); self.meanwhile and self.meanwhile(self.b); return self.yes

    def say(self, text):
        self.L.past.begin()
        if (back := undo.asked(reflex.plain(text))) and self.L.past.jobs(back.get("what")): return self.L.take_back(back, self.b)       # as pilot.reflex has it: that comes first
        step = self.K.quick(text, self.b)
        if not step: return "to the planner"
        try: return self.L.take_back(step, self.b) if step["do"] == "undo" else self.K.serve(step, self.b)
        except Exception as e: return e


def fresh():
    """The browser can disappear while it waits for a held key, or be slow to show a new tab."""
    from unittest.mock import patch

    def try_it(said, app="chrome.exe", fault="", whole=None, **planned):
        keys, rows, pid = [], [dict(id=1, selected=True)], [70]
        if fault == "no strip": rows.clear()
        def press(hwnd, key, stay):
            if fault == "reused": pid[0] += 1
            if fault == "changed": rows[0]["id"] = 2
            if fault == "stop": L.check = lambda: (_ for _ in ()).throw(pilot.Halt())
            stay()
            keys.append((hwnd, key))
            if fault == "late": return
            rows[0]["selected"] = fault == "background"
            rows.append(dict(id=2, selected=not rows[0]["selected"]))

        def window(h, name, p):
            return Fake(app=name, at=dict(window_id=h, pid=p), tap=True, chord=lambda key, stay: press(h, key, stay))
        chrome = window(7, "chrome.exe", 70)
        current = chrome if app == chrome.app else window(9, app, 90)
        choices = [dict(app_name="chrome.exe", **chrome.at)]
        if fault == "ambiguous": choices.append(dict(app_name="chrome.exe", window_id=8, pid=80))
        if fault == "absent": choices.clear()
        L = Fake(check=lambda: None, goal=whole or said, window=current)
        desk = Fake(windows=lambda: choices, front_of=lambda x: chrome)
        K = tk.Tabkeeper(Fake(terppilot=L, desktop=desk))
        step = K.quick(said, current)
        if not step or not step.get("more"): return "missed", keys
        step.update(planned)
        with patch.multiple(tk, pages=Fake(tabs=lambda h: rows), undo=Fake(until=lambda test, wait: test() or test()),
                            gaming=Fake(owner=lambda h: pid[0] if h == 7 else 90, closed=lambda h: None),
                            sent=Fake(BOOK=Fake(shut=lambda h: fault == "private")),
                            privacy=Fake(program=lambda p: "notepad.exe" if fault == "other app" else "chrome.exe" if p == 70 else app)):
            try: return K.serve(step, current), keys
            except (tk.Trouble, tk.Unsure, pilot.Halt) as e: return type(e), keys

    for said in OPEN + IN_CHROME:
        got = try_it(said)
        check(said, got == ("Opened a new tab.", [(7, "ctrl+t")]), got)
    for said in IN_CHROME:
        got = try_it(said, "msedge.exe")
        check("Chrome even with Edge in front: " + said, got == ("Opened a new tab.", [(7, "ctrl+t")]), got)
    for said in OPEN:
        got = try_it(said, "msedge.exe")
        check("the current browser when none named: " + said, got == ("Opened a new tab.", [(9, "ctrl+t")]), got)
    for said in IN_CHROME:
        for fault in ("ambiguous", "absent", "private", "no strip", "reused", "changed", "other app", "stop", "late", "background"):
            got = try_it(said, "notepad.exe", fault)
            check(f"{said} from another app: {fault}", got == (pilot.Halt if fault == "stop" else tk.Trouble, [(7, "ctrl+t")] if fault in ("late", "background") else []), got)
    for whole in ("Open a new tab and search for cats", '"Open a new tab"', "Never open a new tab", "How many tabs are open?", "New tab and search for cats", '"New tab"'):
        for target in ("", None):
            got = try_it(OPEN[0], whole=whole, browser=target)
            check(f"the whole request counts even with browser={target!r}: {whole}", got == (tk.Unsure, []), got)
    for asked, target in (("Open a new tab in Chrome", ""), ("New tab in Chrome", ""), ("New tab", "chrome.exe"), (OPEN[0], "chrome.exe")):
        got = try_it(OPEN[0], "msedge.exe", whole=asked, browser=target)
        check("the planner cannot change the browser he asked for", got == (tk.Unsure, []), got)


def way():
    row = lambda: Browser(("lofi - YouTube - Audio playing", "https://yt.test/1"), ("Inbox - Gmail - Pinned", "https://mail.test/"), ("Kettle - Shop", "https://shop.test/k"), ("Descale - YouTube", "https://yt.test/2", "on"), ("Draft - Forum", "https://forum.test/new", "guards"), ("my secret bank", "https://bank.test/"), ("Black hole - Wikipedia", "https://w.test/"))
    s = Session(row()); r = s.say("how many tabs do I have open"); check("how many", r == "7 tabs are open in this window, 1 of them private.", r)
    r = s.say("what tabs are open"); check("which", r.startswith("7 tabs are open in this window: lofi - YouTube; Inbox - Gmail;") and "secret" not in r and r.endswith("1 private.") and s.b.did == [] and s.L.past.done == [], r)
    r = s.say("how many youtube tabs do I have open"); check("how many of a site", r == "2 YouTube tabs are open in this window: lofi - YouTube; Descale - YouTube.", r)
    r = s.say("how many reddit tabs do I have open"); check("none of a site", r == "No Reddit tab is open in this window.", r)
    s = Session(row()); r = s.say("close all the other tabs"); check("the others: one question with the whole list", len(s.asked) == 1 and s.asked[0][0] == "Close these 3 tabs" and "secret" not in str(s.asked), s.asked)
    check("  those go; the page that asks stays, and is named", s.b.names == ["lofi - YouTube - Audio playing", "Inbox - Gmail - Pinned", "Descale - YouTube", "Draft - Forum", "my secret bank"] and "Left open: Draft - Forum, it asks first" in r and r.startswith("Closed 2 tabs: Kettle - Shop, Black hole - Wikipedia.") and "secret" not in r, (r, s.b.names))
    check("  its question was answered with Cancel, and he is back on his tab", ("press", "Cancel") in s.b.did and ("press", "Leave") not in s.b.did and s.b.dialog is None and next(t["name"] for t in s.b.tabs_ if t["on"]) == "Descale - YouTube", s.b.did)
    r = s.say("undo that"); check("undo brings back both, the last one first, and his tab stays in front", r == "Put back the 2 tabs I closed." and s.b.names[-2:] == ["Black hole - Wikipedia", "Kettle - Shop"] and next(t["name"] for t in s.b.tabs_ if t["on"]) == "Descale - YouTube", (r, s.b.names))
    s = Session(row(), yes=False); r = s.say("close all the other tabs"); check("no: nothing is touched", isinstance(r, pilot.No) and s.b.did == [], (r, s.b.did))
    s = Session(row()); r = s.say("close the Wikipedia tabs"); check("one alone needs no question", r == "Closed it: Black hole - Wikipedia." and s.asked == [], (r, s.asked)); r = s.say("open that tab again"); check("  and comes back", r == "Put back the tab I closed." and s.b.names[-1] == "Black hole - Wikipedia", (r, s.b.names))
    s = Session(row()); r = s.say("close the hole tabs"); check("one that is only guessed is asked about", len(s.asked) == 1 and s.asked[0][0] == "Close this tab", s.asked)
    b = Browser(("A", "a"), ("B", "b", "on")); s = Session(b); s.say("close everything except this one"); check("without the word tab even one is asked about", len(s.asked) == 1 and b.names == ["B"], s.asked)
    r = Session(row()).say("close all the shopping tabs"); check("what no title says goes to the planner", r == "to the planner", r); r = Session(row()).say("close the netflix tabs"); check("a site he has not open as well", isinstance(r, pilot.Unsure), repr(r))
    r = (s := Session(row())).say("close the other tab"); check("the other tab, and there are several", isinstance(r, tk.Trouble) and s.b.did == [], repr(r))
    # between the yes and the closing
    def change(b): b.tabs_[2]["name"] = "Order placed - Shop"; b.tabs_.append(dict(id=555, name="Fresh one", url="u", guards=False, on=False, tight=False)); b.tabs_[6]["name"] += " - Audio playing"
    s = Session(row(), meanwhile=change); r = s.say("close all the other tabs"); check("what changed, began to play or is new since the question stays", s.b.closed == [] and "Fresh one" in s.b.names and "it shows something else now" in r and "it plays sound" in r, (r, s.b.names))
    s = Session(row(), meanwhile=lambda b: b.show(16)); r = s.say("close all the other tabs"); check("the tab he went to meanwhile stays", "Black hole - Wikipedia, you are looking at it now" in r and [t["name"] for t in s.b.closed] == ["Kettle - Shop"], r)
    s = Session(row(), meanwhile=lambda b: b.tabs_.pop(2)); r = s.say("close all the other tabs"); check("one he closed himself is not counted as mine", r.startswith("Closed it: Black hole - Wikipedia.") and "it was gone already" in r, r)
    s = Session(row()); s.halted = 6; r = s.say("close all the other tabs"); check("stop in the middle: it ends, and says how far it was", isinstance(r, pilot.Halt) and s.L.report.startswith("Stopped. Closed it: Kettle - Shop."), (r, s.L.report)); r = s.say("undo that"); check("  and what was closed can still come back", r == "Put back the tab I closed.", r)
    b = Browser(("A - YouTube", "a", "tight"), ("B - YouTube", "b", "tight"), ("C", "c", "on", "tight")); s = Session(b); r = s.say("close the youtube tabs"); check("narrow tabs without a button are shown first", b.names == ["C"] and ("show", "A - YouTube") in b.did and r.startswith("Closed 2 tabs"), (r, b.did))
    b = Browser(("A", "a"), ("B", "b", "on"), ("C", "c")); s = Session(b); b.tap = lambda x, y: b.shut(b.tabs_[2]) if len(b.tabs_) == 3 else None; r = s.say("close the tabs to the left"); check("if another tab goes instead, it ends and says so", isinstance(r, tk.Trouble) and "another tab went away" in str(r), repr(r))
    # undo
    s = Session(row()); s.say("close the tabs to the right"); s.b.shut(s.b.tabs_[2]); r = s.say("undo that"); check("he closed one himself since: nothing is mixed up", "You closed another tab since" in r and ("keys", "ctrl+shift+t") not in s.b.did, r)
    s = Session(row()); s.say("close the wikipedia tabs"); s.b.closed.append(dict(s.b.closed[0], name="From another window")); r = s.say("undo that"); check("another one comes back: said so", "The browser brought back another tab, From another window" in r, r)
    s = Session(row()); s.say("close the wikipedia tabs"); s.b.closed.clear(); r = s.say("undo that"); check("none comes back: not claimed", "did not bring it back" in r and "Put back" not in r, r)
    s = Session(row()); s.b.shut(s.b.tabs_[6]); r = s.say("Bring back the tab I just closed"); check("one he closed himself", r == "Open again: Black hole - Wikipedia.", r); r = s.say("undo that"); check("  and that can be undone", r == "Closed that tab again." and "Black hole - Wikipedia" not in s.b.names, (r, s.b.names))
    r = Session(row()).say("open that tab again"); check("nothing to bring back", isinstance(r, tk.Trouble), repr(r))
    # the same page twice
    b = Browser(("Untitled - Docs", "https://d.test/a"), ("News", "https://n.test/", "on"), ("Untitled - Docs", "https://d.test/b"), ("News", "https://n.test/"), ("Untitled - Docs", "https://d.test/a"), ("Lone", "https://l.test/")); s = Session(b); r = s.say("close duplicate tabs")
    check("doubles: same title and same address, also while the page before still answers", r == "Closed 2 tabs: Untitled - Docs, News." and sorted(t["url"] for t in b.tabs_) == ["https://d.test/a", "https://d.test/b", "https://l.test/", "https://n.test/"], (r, b.tabs_)); check("  asked once, and he is back on his tab", s.asked[0][0] == "Close these 2 duplicate tabs; one of each stays" and b.tabs_[1]["on"], s.asked)
    b = Browser(("Untitled - Docs", "https://d.test/a", "on"), ("Untitled - Docs", "https://d.test/b")); r = (s := Session(b)).say("close duplicate tabs"); check("same title, other pages: none goes", r == "No tab is open twice. Some have the same title, but they show different pages." and len(b.tabs_) == 2 and b.tabs_[0]["on"], r)
    b = Browser(("Page", "https://a.test/", "on"), ("Page", "https://vault.test/"), ("Page", "https://a.test/")); r = (s := Session(b)).say("close duplicate tabs"); check("one that turns out to be private is neither named nor closed", r == "Closed it: Page." and len(b.tabs_) == 2 and "https://vault.test/" in [t["url"] for t in b.tabs_], r)
    r = Session(Browser(("A", "a", "on"), ("B", "b"))).say("close duplicate tabs"); check("no doubles", r == "No tab is open twice.", r)
    # several windows
    two = lambda: (Browser(("One - YouTube", "1"), ("Notes", "2", "on")), Browser(("Two - YouTube", "3", "on"), ("Plain", "4"), window=2)); a, b = two(); s = Session(a, b); r = s.say("close the youtube tabs"); check("only the window in front", a.names == ["Notes"] and len(b.tabs_) == 2, r)
    a, b = two(); s = Session(a, b); r = s.say("close the youtube tabs in all windows"); check("all windows, when he says so", a.names == ["Notes"] and b.names == ["Plain"] and len(s.asked) == 1 and len(s.asked[0][1]) == 2, (r, s.asked)); r = s.say("how many tabs are open in all windows"); check("how many in all of them", r == "2 tabs are open in 2 windows.", r)
    a, b = Browser(("One - YouTube", "1"), ("Notes", "2", "on")), Browser(("YouTube changes its rules - News", "3"), ("Plain", "4", "on"), window=2); s = Session(a, b); r = s.say("close the youtube tabs in all windows"); check("a mention in another window is not that site", a.names == ["Notes"] and len(b.tabs_) == 2, (r, s.asked))
    r = Session(Browser(("YouTube changes its rules - News", "3"), ("Plain", "4", "on"))).say("how many youtube tabs do I have open"); check("nor is it counted as one", r == "1 tab in this window has YouTube in the title: YouTube changes its rules - News.", r)
    # Edge and Chrome side by side: the one he names is the one that is meant
    def both(front):
        edge, more, chrome = Browser(("Jade", "1", "on"), window=1, app="msedge.exe"), Browser(("Opal", "2"), ("Beryl", "3", "on"), window=2, app="msedge.exe"), Browser(("Iris - YouTube", "4"), ("Rose", "5", "on"), ("Lilac", "6"), window=3)
        return Session(*((edge, more, chrome) if front == "edge" else (chrome, edge, more))), edge, more, chrome
    for front, said, want in (("edge", "list my tabs across all Edge windows", "3 tabs are open in 2 Edge windows: Jade; Opal; Beryl."), ("edge", "list my tabs across all Chrome windows", "3 tabs are open in Chrome: Iris - YouTube; Rose; Lilac."), ("edge", "how many Chrome tabs are open", "3 tabs are open in Chrome."),
                              ("chrome", "count my Edge tabs", "3 tabs are open in 2 Edge windows."), ("chrome", "how many Chrome tabs are open", "3 tabs are open in this window."), ("edge", "count my Edge tabs", "1 tab is open in this window."), ("chrome", "how many YouTube tabs are open in all Edge windows", "No YouTube tab is open in 2 Edge windows."),
                              ("edge", "how many tabs are open in all windows", "6 tabs are open in 3 windows."), ("chrome", "how many tabs are open in all browser windows", "6 tabs are open in 3 windows.")):
        r = both(front)[0].say(said); check(f"with {front} in front: {said}", r == want, r)
    s, _, _, chrome = both("edge"); r = s.say("close the YouTube tabs in all Edge windows"); check("a tab in Chrome is not closed for the ones in Edge", isinstance(r, pilot.Unsure) and len(chrome.tabs_) == 3 and not s.asked, (repr(r), chrome.names))
    s, edge, _, chrome = both("edge"); r = s.say("close the YouTube tabs in all Chrome windows"); check("and it goes when he says Chrome, with Edge in front", r == "Closed it: Iris - YouTube." and chrome.names == ["Rose", "Lilac"] and edge.names == ["Jade"], (r, chrome.names))
    for said in ("close all Chrome tabs except this one", "close all the other Chrome tabs", "close duplicate Chrome tabs", "how many Edge tabs are open in all Chrome windows"):
        s, *all_ = both("edge"); r = s.say(said); check(f"left to the planner while Edge is in front: {said}", r == "to the planner" and sum(len(b.tabs_) for b in all_) == 6, r)
    s = Session(Browser(("Jade", "1", "on"), app="msedge.exe")); r = s.say("list my Chrome tabs"); check("no window of that browser is open", r == "No Chrome window is open.", r)
    r = s.say("close the YouTube tabs in all Chrome windows"); check("  and nothing is closed then", isinstance(r, tk.Trouble) and "no window of that browser" in str(r), repr(r))
    # A plan can omit or contradict the browser. No card or click goes to the other one.
    for goal, step in (
        ("close all Edge tabs except this one", dict(which="others")),
        ("close the YouTube tabs in all Edge windows", dict(which="YouTube", where="all", app="chrome.exe")),
        ("close the YouTube tabs in all Edge windows", dict(which=[30], where="all", app="msedge.exe")),
        ("close the YouTube tabs in Chrome", dict(which="YouTube", where="all")),
    ):
        s, edge, more, chrome = both("chrome")
        s.L.goal = goal
        try:
            s.K.serve(dict(do="tabs", act="close", **step), chrome)
        except tk.Trouble:
            pass
        check(f"refuse a mismatched plan: {goal} {step}", not s.asked and not any(b.did for b in (edge, more, chrome)), s.asked)
    s, edge, _, chrome = both("edge")
    s.L.goal = "close the YouTube tabs in all Chrome windows"
    r = s.K.serve(dict(do="tabs", act="close", which="YouTube", where="all"), edge)
    check("restore the browser when the planner left it out", r == "Closed it: Iris - YouTube." and not edge.did and len(chrome.closed) == 1, r)
    s, edge, _, chrome = both("edge")
    step = s.K.quick("close the YouTube tabs in this Edge window", edge)
    try:
        s.K.serve(step, chrome)
    except tk.Trouble:
        pass
    check("a quick step does not follow a change of browser", not chrome.did and not s.asked, chrome.did)
    # he goes somewhere else in the middle of it
    b = Browser(*[(f"{x} - YouTube", x) for x in "ABCD"], ("Notes", "n", "on")); s = Session(b); real = b.tap; b.tap = lambda x, y: (real(x, y), len(b.tabs_) == 4 and b.show(12)); r = s.say("close the youtube tabs"); check("a tab he goes to while the others close stays", b.names == ["C - YouTube", "Notes"] and "C - YouTube, you are looking at it now" in r, (r, b.names))
    b = Browser(("Doc", "https://d.test/a", "on"), ("Doc", "https://d.test/b"), ("Doc", "https://d.test/c")); s = Session(b); click, n = b.click, []; b.click = lambda r: (click(r), n.append(1), len(n) == 2 and b.show(10)); r = s.say("close duplicate tabs"); check("he goes to another tab while their addresses are read: it is not taken for that one's", len(b.tabs_) == 3, (r, s.asked))
    # what the planner writes
    a = row(); s = Session(a); r = s.K.serve(dict(do="tabs", act="close", which=["12", 16]), a); check("by the planner's numbers", r.startswith("Closed 2 tabs") and len(s.asked) == 1, r)
    for step in (dict(act="close"), dict(act="close", which="all but"), dict(act="close", which=[]), dict(act="close", which=["this"]), dict(act="burn")):
        try: r = s.K.serve(dict(step, do="tabs"), a)
        except tk.Trouble as e: r = e
        check(f"half a step does nothing: {step}", isinstance(r, tk.Trouble) and len(a.tabs_) == 5, r)


def crosses():
    """Which button of a tab closes it. A narrow one that plays sound may only have the one for its sound."""
    def pick(*names):
        some = [Fake(CurrentClassName=c, CurrentName=n) for c, n in names]
        el = Fake(FindAll=lambda *a: Fake(Length=len(some), GetElement=lambda i: some[i]))
        got = tk.Tabkeeper.cross(None, dict(el=el)); return got and got.CurrentClassName + got.CurrentName
    was, page.client = page.client, lambda: Fake(CreatePropertyCondition=lambda *a: None)
    try:
        check("the cross", pick(("AlertIndicatorButton", "Mute tab"), ("TabCloseButton", "Close")) == "TabCloseButtonClose" and pick(("", "Schlie\u00dfen")) == "Schlie\u00dfen")
        check("the button for the sound is none", pick(("AlertIndicatorButton", "")) is None and pick(("", "Mute tab")) is None and pick() is None)
    finally: page.client = was


def pages_too():
    """In a real browser, with the practice pages. Run it through lab/aside.py."""
    from hands import Hands
    import pages as lab
    h = Hands("tabkeeper"); h.call("set_agent_cursor_enabled", enabled=False); s = lab.Site(h); asked, yes = [], [True]

    def approve(what, chosen="", who="", many=()): asked.append((what, list(many))); return yes[0]
    L = pilot.TerpPilot(h, Fake(ask=lambda *a, **k: None, drop=lambda: True), approve); host = Fake(terppilot=L, approve=approve, log=lambda *a, **k: None, draw=Fake(touch=lambda *a, **k: None, untouch=lambda: None))
    K = tk.Tabkeeper(host); host.quick = K.quick; host.owner = lambda do: K if do == "tabs" else None; L.host = host
    host.desktop = desk = Fake(seen={}, elsewhere=lambda pick, here=None: None, has=lambda n: False, running=lambda n: None, describe=lambda w: "", current=lambda: None, rolling=lambda: False)

    def go(goal, g): asked.clear(); t = clock(); r = L.run(goal, g, 5, desk, quick=True) or dict(status="to the brain", say=""); print(f"      {goal}: {r['status']} in {1000 * (clock() - t):.0f} ms: {r['say'][:300]}"); return r
    try:
        s.show("arrived.html")
        for x in ("note.html?1", "invoice.html?2", "long.html?3", "note.html?1", "popup.html?4", "note.html?5"): lab.lc.tab(lab.AT + x)
        time.sleep(3); g = page.Page(h, s.pid, s.hwnd); g.app = lab.APP; names = lambda: [t["label"] for t in g.glance().tabs]; n = len(names()); check("all are seen", n == 7, names())
        r = go("how many tabs do I have open", g); check("how many", str(n) in r["say"], r)
        r = go("close duplicate tabs", g); check("one of the two notes with the same address goes, the third stays", len(names()) == n - 1 and sum(x == names()[1] for x in names()) == 2, names())
        r = go("open that tab again", g); check("it comes back", len(names()) == n, names())
        g.click(next(t for t in g.tabs if t["label"].startswith("Invoice"))); time.sleep(.6)
        yes[0] = False; go("close the other tabs", g); yes[0] = True; check("no closes nothing", len(names()) == n and len(asked) == 1, asked)
        r = go("close the tabs to the right", g); right = len(names()); check("to the right", right < n and asked, names())
        r = go("close the other tabs", g); check("the others", len(names()) == 1 and names()[0].startswith("Invoice"), names())
        r = go("undo that", g); check("undo that", len(names()) == right, names())
        for said in OPEN + IN_CHROME if lab.APP.casefold() == "chrome.exe" else OPEN:
            before = {t["id"] for t in g.glance().tabs}
            r = go(said, g)
            now = g.glance().tabs
            check(said, r["status"] == "done" and r["calls"] == 0 and len(now) == len(before) + 1 and any(t["selected"] and t["id"] not in before for t in now), r)
    finally: s.tab.close(); lab.lc.stop(); h.close()


if __import__("os").environ.get("TERPPILOT_LAB") == "hidden" and "page" not in sys.argv: sys.argv.append("page")         # lab/hidden.py wants the part with a browser
if "page" in sys.argv:
    pages_too()
else:
    real = page.tabs, page.box_of, page.client
    words_alone(); fresh(); which_ones(); says(); way(); crosses()
    page.tabs, page.box_of, page.client = real
print("all good" if not bad else f"{len(bad)} wrong: {bad}"); sys.exit(bool(bad))
