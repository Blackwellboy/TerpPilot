"""Do the parts for web pages fit together, with the older parts and with the host? Who gets which sentence, in the order of host.py. No window, no model.

    python lab/webparts_test.py
"""
import importlib, sys, tempfile, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import door, host, reflex, undo
NEW = "trail sitesearch results gather sift checkout formcheck webstate tabkeeper".split()
OLD = "lists draw surf reader redpen weather mailweb react media tunes".split()         # those that start nothing when they are made
bad = []


def check(name, ok, seen=""):
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:300], flush=True)
    ok or bad.append(name)


def window(app, **more):
    return Fake(at=dict(window_id=1), app=app, title="Shoes", url="https://shop.example/list?q=shoes", tabs=[], body=[], rows={}, hasty=False, **more)
web, notepad = window("chrome.exe", tap=lambda: None), window("notepad.exe")
h = object.__new__(host.Host)
h.__dict__.update(s=Fake(terppilot=Fake(past=undo.Past(), check=lambda: None, window=None)), addons={}, failed={}, log=lambda *a, **k: None, push=lambda **k: None, hands=None, desktop=None, data=Path(tempfile.mkdtemp(prefix="webparts-")))
broke = []; h.broken = lambda name, how: broke.append((name, how))
CLASS = {n: getattr(importlib.import_module(n), host.ADDONS[n]) for n in host.ADDONS if n in NEW + OLD}       # in the real order
h.addons.update({n: c(h) for n, c in CLASS.items()})


def who(text, at=web):
    step = h.quick(text, at)
    return (next((n for n, a in h.addons.items() if step["do"] in a.DO), step["do"]) if isinstance(step, dict) else step and "reflex"), step


# ---- what the host asks of each of them ------------------------------------------------
for n in NEW:
    check(f"{n}: the host can call all that it calls", not door.misfits(CLASS[n]) and not door.misfits(h.addons[n], False), door.misfits(CLASS[n]))
door.each(h, "noted", "next page", dict(status="done")); check("a request that is over breaks none of them", not broke, broke)
own = [d for n in host.ADDONS for d in getattr(importlib.import_module(n), host.ADDONS[n]).DO]
check("no two parts have a step of the same name", len(own) == len(set(own)), sorted({d for d in own if own.count(d) > 1}))

# ---- who gets it -----------------------------------------------------------------------
GETS = dict(
    trail="next page|go to page 3|load more|show me more results|open the first three results in new tabs",
    sitesearch="search this site for red shoes|search here for floor lamps|look for a job on this site|search for shoes on this website",
    results="what's the cheapest one with free delivery|which of these is the cheapest|compare the first three|open the best rated under 100|how many of these are under 50 dollars",
    sift="cheapest first|sort by date|only show size 42|under 50 dollars|just the blue ones|clear all filters|only show the open box ones|only like new ones",
    checkout="check this order before I buy|what's in my cart|are there any hidden fees",
    formcheck="what's still missing in this form|scroll to the first missing field|show me the next error|why won't it submit",
    webstate="is this site down|why won't this page load|the page is blank",
    tabkeeper="how many tabs do I have open|close the other tabs|close everything except my mail and this one|close the tabs to the right|open a new tab|new tab",
    surf="find refund policy on this page|zoom in|scroll to the refund policy", react="only press the green ones|press the green ones, not the red ones")
for part, some in GETS.items():
    wrong = [(t, got) for t in some.split("|") for got in [who(t)] if got[0] != part]
    check(f"for {part}", not wrong, wrong)
    if part in NEW:
        far = [(t, w and w.app, got) for t in some.split("|") for w in (notepad, None) for got in [who(t, w)] if got[0] in NEW]
        check(f"and {part} is quiet outside of a browser", not far, far)

# These sound close, and belong to the planner, to a short command or to another program
NOT = ("only open the new ones|only delete the red ones|only buy the cheap ones|only click on the big ones|narrow it down to three|only show unread mails|sort my downloads|order the first one|order more coffee|cheapest flight to Rome|what's the cheapest way to ship this|open the first three|"
       "open the top two|open the first two mails|next|next one|next video|next slide|next tab|next chapter|back|go back|back to the video|show more|show me more|load more comments|page down|page up|search for shoes|search this page for shoes|find the search box|find the contact page on this site|"
       "search the web for shoes|is YouTube down|is my internet down|is it done|what's wrong|what's wrong with my code|check this|check my spelling|check out|go to checkout|buy it|submit the form|fill in this form|fix the first error|how many errors are there|how many files are here|"
       "close this|close this tab|close the YouTube tab|close the browser tabs|close all windows|close everything|replace tabs with spaces|open the new tab|compare these two files|which one should I buy|read the first post|clear everything|remove the first one|turn off the lights|4 stars|make it blue|under construction")
wrong = [(t, got) for t in NOT.split("|") for got in [who(t)] if got[0] in NEW]
check("left alone", not wrong, wrong)
HALF = ("sort by|sort by price and then|only show|only show the|close the|close all the|close everything except|search this site for|search this site for a|search this site for red shoes and open the first one|next page and then read it|load more and then tell me the top one|close the other tabs and open YouTube|"
        "what's the cheapest one with|what's the cheapest one and is it in stock|check this order and buy it|go to page|open the first three in|back to the|is this site|why won't this|how many tabs do|between 20 and|at least|open the cheapest one under")
wrong = [(t, got) for t in HALF.split("|") for got in [who(t)] if got[0] in NEW]
check("never on half a sentence, nor on two in one", not wrong, wrong)
# He may only be taking a breath. What such a step would change is not done before his usual pause
GOES_ON = "open the cheapest one under twenty|open the best rated one under 100|compare the first two|clear all filters|remove the filter|only the blue ones|sort by price|go to page two|close the other tabs|close the YouTube tabs|search this site for red shoes|open the first three results|open a new tab|new tab|new tab in Chrome"
wrong = [(t, step) for t in GOES_ON.split("|") for _, step in [who(t)] if not (step and step.get("more"))]
check("the rest of the sentence is waited for", not wrong, wrong)

# ---- and it costs nothing --------------------------------------------------------------
took = []
for t in (NOT + "|" + "|".join(GETS.values()) + "|" + "show me the first one " * 5).split("|"):
    said = reflex.smooth(t); given = [(h.addons[n].quick, said if getattr(h.addons[n], "WHOLE", False) else reflex.plain(said)) for n in NEW]; best = 9
    for _ in range(5):
        at = time.perf_counter(); [f(x, web) for f, x in given]; best = min(best, time.perf_counter() - at)
    took.append(1000 * best)
check("all of them together answer in less than 1 ms", sorted(took)[len(took) // 2] < 1 and max(took) < 3, f"median {sorted(took)[len(took) // 2]:.2f} ms, most {max(took):.2f}")
check("none of them broke", not broke, broke)

# ---- one shop, all of them in a row ----------------------------------------------------
import checkout, pilot, results, sent, sift, surf, trail
from pc import Trouble
A = "https://lamps.example"
LAMPS = [("Heron desk lamp in brass", 60, 1), ("Willow floor lamp, tall", 38, 0), ("Marble bedside lamp, round", 45, 0), ("Fjord reading lamp in oak", 29, 0), ("Copper ceiling lamp, wide", 90, 1), ("Pebble night lamp for children", 19, 0), ("Orbit wall lamp with switch", 77, 0), ("Lantern for the garden table", 9, 1)]


class Shop:
    """Eight lamps on two pages, or the three brass ones. An address in `down` is answered with an error, once."""
    app, tap, asks, blind, text, title, options, painted = "chrome.exe", 1, "", False, "", "Lamps", {}, None
    def __init__(self): self.at, self.doc, self.been, self.did, self.down, self.broke, self.rows = dict(window_id=7), Fake(CurrentBoundingRectangle=Fake(left=0, top=0, right=1200, bottom=900)), [A + "/s?q=lamp"], [], "", False, {}
    url = property(lambda s: s.been[-1]); tabs = property(lambda s: [dict(id=1, label="x", selected=True)])
    def here(self):
        out, path = [], self.url[len(A):]
        def row(role, label, x, y, value="", wide=300): out.append(dict(id=self.url + str(len(out)), role=role, label=label, value=value, at=(x, y, x + wide, y + 24), enabled=True, selected=None, is_password=False, web=True, el=None))
        if self.broke: row("Text", "502 Bad Gateway", 300, 60); row("Text", "nginx", 300, 100); return out
        row("Hyperlink", "Cart (1)", 900, 10, A + "/cart", 80)
        if path.startswith("/s"):
            n, some = 2 if "page=2" in path else 1, [(k, x) for k, x in enumerate(LAMPS) if x[2] or "brass" not in path]
            row("Text", f"{len(some)} results", 300, 60); row("Text", "Material", 20, 60, wide=100)
            if "brass" not in path: row("Hyperlink", "Brass (3)", 20, 130, A + "/s?q=lamp&brass=1", 100); row("Hyperlink", "Oak (1)", 20, 160, A + "/s?q=lamp&oak=1", 100)
            for y, (k, (name, price, _)) in enumerate(some[6 * n - 6:6 * n]): row("Hyperlink", name, 300, 100 + 110 * y, f"{A}/lamp/{k}"); row("Text", f"${price}.00", 300, 130 + 110 * y, wide=80)
            for k in (1, 2) * (len(some) > 6): row("Text" if k == n else "Hyperlink", str(k), 260 + 40 * k, 800, "" if k == n else f"{A}/s?q=lamp" + "&page=2" * (k == 2), 30)
            if len(some) > 6 and n == 1: row("Hyperlink", "Next", 390, 800, A + "/s?q=lamp&page=2", 50)
        elif path == "/review":
            for y, x in enumerate(("Review your order", "Heron desk lamp in brass", "$60.00", "Order total $65.00", "Delivery $5.00")): row("Text", x, 300, 60 + 40 * y)
            row("Button", "Next", 300, 400, wide=60)
        else: row("Text", "A lamp of its own", 300, 60)
        return out
    def steady(self): self.title = "502 Bad Gateway" if self.broke else "Lamps"; self.body = self.here(); self.rows = {r["id"]: r for r in self.body}; return self
    read = glance = steady
    def coming(self): return False
    def loading(self): return False
    def to(self, url): self.broke, self.down = bool(self.down) and self.down in url, "" if self.down and self.down in url else self.down; self.been.append(url); self.steady()
    def click(self, r): self.did.append(r["label"]); r["value"] and self.to(r["value"])
    def visit(self, url): self.did.append("address"); self.to(url)
    def travel(self, way): self.did.append(way); self.been.pop(); self.broke = False; self.steady()


shop, me = Shop().steady(), h.s.terppilot; halt = [False]; asked = []
def look():
    if halt[0]: raise pilot.Halt()
me.__dict__.update(window=shop, check=look, risk=lambda *a, **k: None, touch=lambda *a, **k: None, host=h, report=""); h.approve = lambda what, chosen=(): asked.append(what)
now = [100.0]; walker = h.addons["gather"]; walker.clock, walker.sleep = lambda: now[0], lambda s: now.__setitem__(0, now[0] + s)
kept = surf.seen, results.every, trail.Trail.whole, sift.Sift.whole, sent.veiled, checkout.Checkout.whole, trail.undo.went
surf.seen, results.every, trail.Trail.whole, sift.Sift.whole, sent.veiled, checkout.Checkout.whole, trail.undo.went = (lambda page, row: row["at"]), (lambda page: page.here()), (lambda self, page: page.here()), (lambda self, page: sift.tidied(page.here())), (lambda hwnd: False), (lambda self, page: page.here()), (lambda *a: None)


def say(text):
    """His sentence as the host hears it, and what he is told. What is kept after a request is kept."""
    step = h.quick(text, shop)
    if not isinstance(step, dict): return "planner"
    a = h.owner(step["do"]); shop.did.clear()
    try: out = a.serve(step, shop) or a.told(step)
    except (Trouble, pilot.Stop, pilot.Halt) as e: out = f"{type(e).__name__}: {e}"
    h.addons["trail"].look(shop.steady()); return out


def step(text, where, *words):
    out = say(text); check(f"on the way: {text}", shop.url == A + where and all(w in out for w in words), (shop.url, out, shop.did))
try:
    h.addons["trail"].look(shop); L1, L2 = "/s?q=lamp", "/s?q=lamp&page=2"
    step("what's the cheapest one", L1, "of the 6", "Pebble", "$19"); step("open the cheapest one", "/lamp/5", "Pebble"); step("back to the results", L1, "Back at"); step("previous result", "/lamp/4", "Copper"); step("back to the results", L1, "Back at")
    step("go through all the pages and find the cheapest", L2, "2 pages, 8 things", "Lantern", "Page 2 is open"); step("open the cheapest one", "/lamp/7", "Lantern")
    step("back to the results", L2, "Back at"); check("the last page of two things is the list he came from, not the first page", shop.did == ["back"], shop.did)
    shop.to(A + L1); h.addons["trail"].look(shop); step("only the brass ones", L1 + "&brass=1", "3 results"); step("open the cheapest one", "/lamp/7", "Lantern", "$9"); step("next result", "/lamp/7", "last of the 3"); step("previous result", "/lamp/4", "Copper"); step("back to the results", L1 + "&brass=1", "Back at")
    # an error page is never what he asked for, whatever its address says
    down = "problem right now (502)"
    shop.down = "/lamp"; step("open the cheapest one", "/lamp/7", "I pressed Lantern", down); shop.down = "/lamp"; step("previous result", "/lamp/4", down); shop.down = "/s?"; step("back to the results", L1 + "&brass=1", down); step("back to the results", L1 + "&brass=1", "Back at")
    shop.to(A + L1); h.addons["trail"].look(shop); shop.down = "page=2"; step("next page", L2, down); step("back to the results", L1, "Back at"); step("next page", L2, "The next page")
    shop.to(A + L1); h.addons["trail"].look(shop); shop.down = "brass"; step("only the brass ones", L1 + "&brass=1", down)
    # a page that keeps its filter to itself has lost it when it is opened anew
    shop.to(A + L1); known = h.addons["trail"].look(shop) or h.addons["trail"].lists[7, 1]; known.items, known.hops = [(x, f"{A}/lamp/{x}") for x in "abcd"], 1; shop.to(A + "/lamp/b"); step("back to the results", L1, "others now")
    check("the same search with one filter more, on another page, and another one", [trail.narrower(A + x, A + L1) for x in (L1 + "&brass=1", L2, "/s?q=vase", "/lamp/1", "/s?brass=1")] == [True, True, False, False, False])
    # "Next" on the page that places the order is nobody's next page, and there is no list to go through
    shop.to(A + "/review"); check("the order is read", "$65" in say("check this order before I buy")); [step(t, "/review", "Unsure") for t in ("next page", "next result", "open the cheapest one", "go through all the pages and find the cheapest", "cheapest first")]; check("and nothing was pressed there", not shop.did and not asked, shop.did)
    shop.to(A + L1); h.addons["trail"].look(shop); halt[0] = True; [step(t, L1, "Halt") for t in ("next page", "open the cheapest one", "go through all the pages and find the cheapest")]; check("stop: nothing was pressed", not shop.did, shop.did); halt[0] = False
finally:
    surf.seen, results.every, trail.Trail.whole, sift.Sift.whole, sent.veiled, checkout.Checkout.whole, trail.undo.went = kept
check("none of them broke on the way", not broke, broke)
print(f"{len(bad)} wrong: {bad}" if bad else "all good"); sys.exit(bool(bad))
