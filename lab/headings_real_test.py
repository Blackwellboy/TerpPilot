"""A page by its structure, in a real browser: lab/pages/outline.html says itself what was pressed and where it is scrolled to. The words alone are in headings_test.py.

    python lab/aside.py lab/headings_real_test.py
"""
from here import LAB, ROOT, SCRATCH
import json, os, sys, time, types
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import headings, pilot
import pages as lab
from hands import Hands
bad, clock = [], time.perf_counter


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, more, flush=True)
    bad.append(what) if not ok else None


class Script:                       # no model may be asked for any of this
    saw = None
    def ask(self, text, on_text=None, picture=None): self.saw = text; on_text(json.dumps(dict(do="fail", say="the brain was asked")) + "\n")
    def drop(self): return True


h = Hands("headings"); h.call("set_agent_cursor_enabled", enabled=False); site = lab.Site(h); asked, yes = [], [False]
L = pilot.TerpPilot(h, Script(), lambda what, chosen=(): (asked.append(what), yes[0])[1])
desk = types.SimpleNamespace(front=None, seen={}, elsewhere=lambda *a, **k: None, has=lambda n: False, running=lambda n: None, describe=lambda w: "", rolling=lambda: False)
host = types.SimpleNamespace(terppilot=L, private=lambda: None, desktop=desk, hands=h, draw=None, s=None); o = headings.Outline(host)
host.quick, host.owner = o.quick, lambda do: o if do == "headings" else None; L.host = host


def go(text, g):
    asked.clear(); L.brain.saw = None; desk.front = g.at["window_id"]; t = clock(); r = L.run(text, g, 3, desk, quick=True) or dict(status="to the brain", say="", steps=[]); o.noted(text, r)
    print(f"      {text}: {r['status']} in {round(1000 * (clock() - t))} ms: {r['say'][:300]}", flush=True); return r["say"]


try:
    g = site.show("outline.html"); did = lambda: site.js("did"); top = lambda what: site.js(f"document.querySelector('{what}').getBoundingClientRect().top"); high = site.js("innerHeight")
    tree = headings.Tree(g); print("     ", [(x["kind"], x["level"], x["name"], x["off"]) for x in tree.items])
    check("the headings of all of the page", (s := go("read the headings", g)) == "5 headings here. 1: Lamp shop. 2: Pricing. 3: Shipping costs. 4: Contact and help. 5: Trip news.", s)
    check("their levels", [x["level"] for x in tree.items if x["kind"] == "heading"] == [1, 2, 3, 2, 2])
    check("where he is", (s := go("where am I", g)).startswith("Lamp shop. You are under Lamp shop, heading 1 of 5. This is the top"), s)
    check("the first one that shows", go("next heading", g).startswith("Lamp shop. Heading 1 of 5")); check("and the next", go("next heading", g).startswith("Pricing."))
    s = go("next heading", g); check("one further down is brought into view", s.startswith("Shipping costs. Heading 3 of 5, level 3") and 0 <= top("h3") < high, (s, top("h3")))
    check("read this section", (s := go("read this section", g)).startswith("Shipping costs. Free over fifty pounds.") and "Write to us" not in s and "Contact" not in s, s)
    s = go("go to the heading contact and help", g); check("by name", s.startswith("Contact and help.") and 0 <= top("[role=heading]") < high, s)
    check("the table", (s := go("what does the table say", g)).startswith("Lamps: 5 rows and 3 columns, Name, Price, In stock. Row 1. Name: Desk lamp; Price: 19; In stock: 4. Row 2. Name: Floor lamp; Price: 49. Row 3."), s)
    check("next row", (s := go("next row", g)) == "Row 4. Name: Lantern; Price: 23; In stock: 1.", s)
    check("a column", (s := go("read column price", g)) == "Price, 5 rows. 19. 49. 7. 23. 9.", s)
    check("the links, those of the main part first", (s := go("list the links", g)) == "6 links here. 1: Sale. 2: Where we ship. 3: Trip news. 4: Legal. 5: Home. 6: Basket.", s)
    s = go("open the second one", g); check("the second one is pressed, far down the page", did() == ["ship"], (did(), s))
    check("the buttons", (s := go("what buttons are there", g)) == "3 buttons here. 1: Work out. 2: Delete order. 3: Print, greyed out. And 1 without a name.", s)
    s = go("press the second one", g); check("a risky one asks, and a no presses nothing", asked and "Delete order" in asked[0] and did() == ["ship"], (asked, did(), s))
    go("what buttons are there", g); site.js("work.textContent='Send all'"); time.sleep(.3); s = go("press the first one", g); check("it says something else by now: not pressed", did() == ["ship"] and not asked and "say list the buttons again" in s, (did(), s))
    go("list the links", g); site.js("sale.outerHTML='<a id=sale href=/arrived.html>Sale</a>'"); time.sleep(.3); s = go("open the first one", g); check("another link of that name is there by now, and leads somewhere else: not pressed", did() == ["ship"], (did(), s))
    site.js("scrollTo(0, 900)"); time.sleep(.6); was = top("h1"); s = go("skip to the main content", g); time.sleep(.3)
    check("the main part, from the middle of it", s.startswith("Main part. It begins with Lamp shop.") and was < -100 and -3 < top("h1") < .6 * high, (s, was, top("h1")))
    go("read the headings", g); s = go("open the last one", g); check("a heading with a link in it is opened by that", site.js("location.pathname") == "/note.html", s)
    s = go("where am I", g); check("the new page begins afresh", "Trip" in s and "heading 1 of 1" in s, s)
    check("a page without tables is for the planner", o.quick("next row", g) is None and go("read the table", g) == "")
    check("no brain was asked", L.brain.saw is None)
finally:
    lab.lc.stop(); h.close()
print("all good" if not bad else f"{len(bad)} failed: {bad}"); os._exit(bool(bad))
