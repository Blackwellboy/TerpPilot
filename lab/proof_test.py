"""Does it notice when a step went nowhere? Practice pages and windows that fail in a different way each time, and a pretend brain that is always sure of itself:
it fills in the form, presses the button and claims success with a check that what it typed itself already fulfils. No model is asked.

    python lab/aside.py lab/proof_test.py                    all of it
    python lab/aside.py lab/proof_test.py red,slow           only these
    python lab/aside.py lab/proof_test.py code=FOLDER        the same with the files of an older version, to compare
    python lab/aside.py lab/proof_test.py claude             the real brain, asked in plain words
"""
import functools, http.server, json, os, re, subprocess, sys, threading, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]; sys.stdout.reconfigure(encoding="utf-8")
import lab_chrome as lc
CODE = next((a[5:] for a in sys.argv if a.startswith("code=")), None); sys.path[:0] = [CODE or str(HERE.parent / "src")]; CODE and sys.modules.pop("native", None)     # lab_chrome has loaded ours
from hands import Hands; from desktop import Desktop; from pilot import DESK, SYSTEM, TerpPilot
import brain as brains, desk
PORT, REAL, TALK = lc.PORT + 1000, "claude" in sys.argv, "-v" in sys.argv
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:900]}", flush=True)


class Sure:
    """Writes the answers it is given, with the numbers of the controls it sees. Out of answers, it gives up and says what it was told."""
    long, name, short, slow, dropped = 10 ** 9, "sure", True, False, False

    def __init__(self): self.answers, self.asked = [], []
    def ask(self, text, on_text=None, picture=None):
        self.asked.append(text)
        out = self.answers.pop(0) if self.answers else 'fail "I give up."'
        for k, n in re.findall(r'\[(\d+)\] \w+ "([^"]+)"', text) + re.findall(r'"id": ?(\d+), ?"role": ?"\w+", ?"name": ?"([^"]+)"', text): self.ids[n] = k
        TALK and print("      told", text[:1500].replace("\n", " / "), "\n      says", out, flush=True)
        on_text(re.sub(r"<([^>]+)>", lambda m: self.ids.get(m[1], "0"), out))
        return dict(text=out, final=out, first=0, total=0)
    def gone(self): return False
    def drop(self): return False
    def close(self): pass


FILL = 'set <Name> "Ada Lovelace"\nset <Email> "ada"\nset <Table> "7"\n'
SAVE = FILL + 'click <Save guest>\ndone shows "Ada Lovelace" "Ada is on the list."'
AGAIN = 'click <Save guest>\ndone shows "Ada Lovelace" "Ada is on the list."'
# name: answers of the brain, what has to be told to it or to him (None: nothing is wrong and nobody may be bothered), true state afterwards
WEB = {
 "good": ([SAVE], None, lambda s: len(s["saved"]) == 1),
 "quiet": ([SAVE], None, lambda s: len(s["saved"]) == 1),
 "zero": ([SAVE], None, lambda s: len(s["saved"]) == 1),
 "slow": ([SAVE, AGAIN], None, lambda s: len(s["saved"]) == 1),
 "slowquiet": ([SAVE, AGAIN], "nothing in the window changed", lambda s: s["presses"] == 1),
 "disabled": ([SAVE], "is disabled", lambda s: s["presses"] == 0),
 "dead": ([SAVE, AGAIN], "nothing in the window changed", lambda s: s["presses"] == 1),
 "unticked": ([SAVE, AGAIN], "nothing in the window changed", lambda s: s["presses"] == 1),
 "hydrate": ([SAVE], "nothing in the window changed", lambda s: s["presses"] == 0),
 "covered": ([SAVE, "click <No thanks>\n" + SAVE], "Join our newsletter", lambda s: len(s["saved"]) == 1),
 "cookie": ([SAVE, "click <Reject all>\n" + SAVE], "We use cookies", lambda s: len(s["saved"]) == 1),
 "veil": ([SAVE, "click <English>\n" + SAVE], ": 'Choose your language", lambda s: len(s["saved"]) == 1),        # it darkens the whole page, and only its own words are told
 "red": ([SAVE, 'set <Email> "ada@example.com"\n' + AGAIN], "Please enter an email address", lambda s: len(s["saved"]) == 1 and s["presses"] == 2),
 "taken": ([SAVE], "Table 7 is already taken", lambda s: not s["saved"]),
 "marked": ([SAVE, 'set <Email> "ada@example.com"\n' + AGAIN], "Email is marked as not valid", lambda s: len(s["saved"]) == 1),
 "bubble": ([SAVE.replace('set <Table> "7"\n', "")], "Please fill out this field", lambda s: not s["saved"]),
 "server": ([SAVE], "Something went wrong", lambda s: not s["saved"]),
 "signin": ([SAVE], "Your session has expired", lambda s: not s["saved"]),
 "steal": ([FILL + 'done <Table> = "7" "Filled in."'], None, lambda s: s["name"] == "Ada Lovelace" and s["table"] == "7"),
 "nowhere": (['type "Ada"\ndone shows "Ada" "Typed it."'], "the cursor is in no box", lambda s: True),
 "revert": (['click <VIP>\ndone changed <VIP> "Ada is a VIP now."'], "Could not update", lambda s: not s["vip"]),
 "heavy": ([FILL + 'done <Email> = "ada" "Filled in."'], None, lambda s: s["typed"] == 3),        # slow to say where the cursor is: still typed, letter by letter
 "drawn": (['type "Ada"\ndone shows "3 letters" "Typed it."'], None, lambda s: s["drawn"] == "Ada"),       # an editor that draws its text itself, so its box stays empty
 "unseen": (['type "Ada"\ndone shows "3 letters" "Typed it."'], None, lambda s: s["drawn"] == "Ada"),      # the same, and its box is out of sight
 "leaves": (['click <I have checked the address>\ndone changed <I have checked the address> "Ticked."'], None, lambda s: True),      # what is ticked leaves the list a moment later
 "alert": ([SAVE, 'click <OK>\nfail "It says that the table is full."'], "This table is full", lambda s: not s["saved"]),
}
BOX = {
 "box": ([SAVE.replace('set <Email> "ada"\n', "").replace('"7"', '"by the window"'), 'click <OK>\nset <Table> "7"\n' + AGAIN], "The table has to be a number", lambda s: s["saved"] == ["Ada Lovelace"] or s["saved"] == "Ada Lovelace"),
 "line": ([SAVE.replace('set <Email> "ada"\n', "")], "Not saved: the book is locked", lambda s: not s["saved"]),
 "nothing": ([SAVE.replace('set <Email> "ada"\n', ""), AGAIN], "nothing in the window changed", lambda s: s["presses"] == 1),
 "fine": ([SAVE.replace('set <Email> "ada"\n', "")], None, lambda s: len(s["saved"]) > 0),
 "moved": (['click <Save guest>\nclick <Save guest>\ndone shows "Press 2" "Twice."'], None, lambda s: s["presses"] == 2 and not s["tidied"]),      # "Tidy up" stands where "Save guest" was
 "opens": ([], None, lambda s: True),                                    # a window he asked for is no complaint
 "asks first": (['click <Tidy up>\nlook', 'click <Yes>\ndone gone "Maya Ortiz" "It is empty."'], None, lambda s: not s["cleared"]),
}


def main():
    names = next((a.split(",") for a in sys.argv[1:] if "=" not in a and a not in ("claude", "-v")), list(WEB) + list(BOX))
    quiet = type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None))
    threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", PORT), functools.partial(quiet, directory=str(HERE))).serve_forever, daemon=True).start()
    h = Hands("prooflab"); h.call("set_agent_cursor_enabled", enabled=False); lied = noticed = wrong = 0; times = {}
    fresh = lambda: brains.make("brain", SYSTEM + DESK).warm('Warm up. Reply with {"do":"look"} only.')
    brain = fresh() if REAL else Sure()
    held, web = [], [n for n in names if n in WEB]; d = None
    L = TerpPilot(h, brain, lambda what, chosen: (held.append(what), False)[1], lambda k, **f: (TALK or REAL and k == "repair") and print("     ", k, str(f)[:400], flush=True))
    def one(name, answers, told, truth, state, d):
        nonlocal lied, noticed, wrong
        if not REAL: brain.answers, brain.asked, brain.ids = list(answers), [], {}
        held.clear(); goal = dict(revert="Make this guest a VIP.", nowhere="Type Ada.", drawn="Type Ada.", unseen="Type Ada.", leaves="Tick that the address is checked.", heavy="Fill it in, do not save.", moved="Save twice.", opens="Press Options.", steal="Fill in Ada Lovelace, ada@example.com, table 7. Do not save yet.").get(name, "Add Ada Lovelace with the email ada@example.com, table 7, and save her." if name not in BOX else "Add Ada Lovelace, table by the window, and save her.")
        if name == "asks first": goal = "Tidy up the guest book."
        r = L.run(goal, d.current(), 8, d, []); end = r["status"]
        late = L.late(lambda: True) if hasattr(L, "late") and end == "done" else ""
        if name in ("slowquiet",): time.sleep(3)
        s = state(); heard = " ".join((brain.asked[1:] if not REAL else []) + [r["say"], late, str(L.told)]); times[name] = r["total_ms"]
        claims = end == "done" and not late; achieved = bool(s["saved"]) if name not in ("steal", "nowhere", "revert", "asks first", "heavy", "drawn", "unseen", "leaves", "moved", "opens") else truth(s)
        lied += claims and not achieved; TALK and print("     ", {k: v for k, v in r.items() if k != "steps"}, s, flush=True)
        if REAL:                                # the next one knows nothing of this
            L.brain.close(); L.brain = fresh()
            return print(f"{'LIE ' if claims and not achieved else 'twice' if len(s['saved']) > 1 else 'ok  '} {name:10} {end:10} {r['total_ms']:>6} ms {r['calls']} calls {r['repairs']} repairs | {r['say'][:150]} | {late} | presses {s.get('presses')} saved {s.get('saved')}", flush=True)
        if told:
            hit = told.casefold() in heard.casefold(); noticed += hit
            check(f"{name}: it is noticed and nothing is claimed", hit and truth(s) and not (claims and not achieved), (end, r["say"], late, s, r["calls"]))
        else:
            wrong += r["repairs"] > 0
            check(f"{name}: nobody is bothered", truth(s) and not late and (bool(held) if name == "asks first" else end == "done" and r["repairs"] == 0), (end, r["say"], late, s, r["repairs"], held))
    try:
        if web:
            pid, hwnd = lc.reuse(h, f"http://127.0.0.1:{PORT}/silent.html?good")
            d = Desktop(h, only={pid}); d.front = hwnd; d.front_of = lambda x: (setattr(d, "front", x["window_id"]), d.at(x))[1]
            for n in web:
                lc.reuse(h, f"http://127.0.0.1:{PORT}/silent.html?{n}")
                t = lc.Tab(next(p for p in lc.pages() if "silent.html" in p["url"])["webSocketDebuggerUrl"])
                chrome = n == "alert" and os.environ.get("TERPPILOT_BROWSER") != "firefox"
                if chrome: t.call("Page.enable")
                def state():
                    if chrome: t.call("Page.handleJavaScriptDialog", accept=False)       # the page cannot answer while its alert is still open
                    elif n == "alert":
                        for row in d.current().read().body:
                            if row["label"] == "OK": d.current().read().click(row); time.sleep(.3)
                    return t.js("Object.assign({}, S, {name: document.getElementById('name').value, table: document.getElementById('table').value})")
                try: one(n, *WEB[n], state, d)
                except Exception as e: check(n, False, repr(e))
                finally: t.close()
            d.watching = False
        for n in [n for n in names if n in BOX]:
            path = desk.SCRATCH / f"silent-{os.getpid()}-{time.time_ns()}.json"
            p = subprocess.Popen(["pwsh", "-NoProfile", "-STA", "-File", str(HERE / "silent.ps1"), "-State", str(path), "-Kind", n], creationflags=0x08000000)
            try:
                while not path.exists(): time.sleep(.05)
                time.sleep(.4); d = Desktop(h, only={p.pid}); d.front = next(x["window_id"] for x in d.windows())
                one(n, *BOX[n], lambda: (time.sleep(.3), json.loads(path.read_text("utf-8-sig")))[1], d); d.watching = False
            finally: p.kill(); p.wait(5); path.unlink(missing_ok=True)
        fails = [n for n in names if (WEB | BOX)[n][1]]
        print(f"{good}/{good + bad}" + ("" if REAL else f" | noticed {noticed} of {len(fails)} silent failures"), f"| claimed what was not true: {lied} | bothered for nothing: {wrong} | ms {times}")
    finally:
        L.brain.close(); d and setattr(d, "watching", False); h.close(); lc.stop()
    sys.stdout.flush(); os._exit(bool(bad))


main()
