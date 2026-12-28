"""fixit.py: from the state of a PC to the cause, the yes, one repair, and a look at whether it helped. No model, no window, no sound.

    python lab/fixit_test.py            broken PCs, all of them stand-ins. Nothing of this PC is changed
    python lab/fixit_test.py real       only reads the real PC, says what it would tell, and checks that nothing is different afterwards
"""
import copy, re, sys, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import fixit, host, pilot, privacy, reflex, system
from fixit import Fixit, Pc, Trouble
good = []


def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:700], flush=True)


# ---- a PC that is only made up --------------------------------------------------
PDF = dict(name="Microsoft Print to PDF", paper=False, status=0, offline=False, jobs=[], there=None)
def hp(**k): return dict(dict(name="HP LaserJet 200", paper=True, status=0, offline=False, jobs=[], there=True), **k)
def air(**k): return dict(dict(kind="wifi", state=2, index=11, id="{a1}"), **k)
def cable(**k): return dict(dict(kind="cable", state=2, index=19, id="{c1}"), **k)
FAILED = "2026-12 Cumulative Update for Windows 11, version 25H2 (KB5072033)"
GUARD = [n for n in vars(Pc) if n.startswith("put_") or n in ("admin", "again", "new_card", "flush", "fresh_downloads")]


class World(Pc):
    """What is read comes from `is_`, what is changed goes there. works=False: Windows does it, and it does not help."""
    def __init__(self, **k):
        self.did, self.works, self.no, self.on_admin, self.elevated, self.account = [], True, None, None, False, ""
        self.is_ = copy.deepcopy(dict(dict(services=dict(Spooler=(True, "automatic"), WlanSvc=(True, "automatic"), wuauserv=(True, "manual"), Audiosrv=(True, "automatic"), AudioEndpointBuilder=(True, "automatic")), printers=[PDF, hp()], default="HP LaserJet 200",
                             cards=[air()], web="ok", router=(True, 11), out=True, names=True, proxy="", plane=False, radio=True, drops=[], saving=-1, load=dict(cpu=12, top=("chrome.exe", 6, [5]), memory=(40, 16 * 2**30, "chrome.exe", 2 * 2**30), disk=(2e11, 5e11), front="winword.exe", plan=fixit.BALANCED, saver=False, days=2),
                             pace=(32, 32), past=[], restart=False, free=1e11, paused=0, volume=(40, False), endpoint="speaker-1", devices=[("Speakers", True)], sessions=("session-1",), levels=(), front="spotify.exe", peak=0), **k))
    def service(self, name): return self.is_["services"].get(name)
    def printing(self):
        def stamped(x):
            jobs = [dict(JobId=i+1, Submitted=x.get("submitted", 100), Status=status) for i, (status, age) in enumerate(x["jobs"])]
            info = dict(pPrinterName=x["name"], pPortName=x.get("port", "USB001"), pDriverName="Laser", cJobs=x.get("count", len(jobs)),
                        Status=x["status"], Attributes=0x400 if x["offline"] else 0)
            return dict(x, stamp=fixit.queue_stamp(info, jobs))
        up = self.service("Spooler")[0]
        return dict(service=self.service("Spooler"), printers=[stamped(x) for x in self.is_["printers"]] if up else [], default=self.is_["default"])
    def network(self): return dict({n: self.is_[n] for n in ("cards", "web", "router", "out", "names", "proxy", "plane", "radio")}, service=self.service("WlanSvc"))
    def web(self): return self.is_["web"]
    def cards(self): return self.is_["cards"]
    def drops(self): return self.is_["drops"]
    def saving(self, id): return self.is_["saving"]
    def proxied(self): return int(bool(self.is_["proxy"]))
    def load(self): return self.is_["load"]
    def plan(self): return self.is_["load"]["plan"]
    def born(self, pids): return [(p, 1.0) for p in pids]
    def pace(self, who): return self.is_["pace"][:len(who)]
    def updates(self): return dict({n: self.is_[n] for n in ("past", "restart", "free", "paused")}, service=self.service("wuauserv"))
    def volume(self, endpoint=None):
        if endpoint and endpoint != self.is_["endpoint"]: raise Trouble(fixit.CHANGED)
        return self.is_["volume"]
    def levels(self, exe, sessions):
        if self.is_["sessions"] != sessions: raise Trouble(fixit.CHANGED)
        return self.is_["levels"]
    def playing(self): return dict({n: self.is_[n] for n in ("volume", "endpoint", "devices", "sessions", "levels", "front", "peak")}, services={n: self.service(n) for n in ("Audiosrv", "AudioEndpointBuilder")})
    def trusted(self): return self.elevated
    def borrows(self): return self.account

    def does(self, what, then, admin=False):
        self.did.append(what)
        if admin and self.on_admin: self.on_admin()
        if admin and self.no: raise Trouble(self.no)
        if self.works: then()
    def printers(self, name, **k): self.is_["printers"] = [dict(x, **k) if x["name"] == name else x for x in self.is_["printers"]]
    def put_service(self, name, to): self.does(f"service {name} {to}", lambda: self.is_["services"].update({name: to}), True)
    def again(self, name, *between): self.does(f"again {name}", lambda: self.printers("HP LaserJet 200", jobs=[]), True)
    def put_card(self, index, on): self.does(f"card {index} {on}", lambda: self.is_.update(cards=[dict(x, state=2 if on else 0) if x["index"] == index else x for x in self.is_["cards"]], web="ok" if on else "none", names=on), True)
    def new_card(self, index): self.does(f"new card {index}", lambda: self.is_.update(web="ok", router=(True, index), out=True, names=True), True)
    def put_saving(self, id, index, to): self.does(f"saving {to}", lambda: self.is_.update(saving=to), True)
    def put_printer(self, name, do, stamp):
        fixit.check_printer(fixit.about(self, name)["stamp"], stamp, do)
        self.does(f"printer {do}", lambda: self.printers(name, **(dict(status=int(do == "pause")) if isinstance(do, str) else dict(offline=do))))
    def put_default(self, name): self.does(f"default {name}", lambda: self.is_.update(default=name))
    def flush(self): self.does("flush", lambda: self.is_.update(names=True, web="ok"))
    def put_proxy(self, on): self.does(f"proxy {on}", lambda: self.is_.update(proxy="127.0.0.1:8888" * bool(on)))
    def put_plan(self, to): self.does(f"plan {to}", lambda: self.is_["load"].update(plan=to))
    def put_pace(self, who, to): self.does(f"pace {to}", lambda: self.is_.update(pace=to))
    def put_levels(self, exe, to, sessions, expected):
        if self.levels(exe, sessions) != expected: raise Trouble(fixit.CHANGED)
        self.does(f"levels {to}", lambda: self.is_.update(levels=to))
    def put_volume(self, to, endpoint, expected):
        if self.volume(endpoint) != expected: raise Trouble(fixit.CHANGED)
        self.does(f"volume {to}", lambda: self.is_.update(volume=to))
    def fresh_downloads(self): self.does("fresh downloads", lambda: None, True); return r"C:\Windows\SoftwareDistribution\Download.old-1"
    def admin(self, *a): raise AssertionError(f"the real thing was reached: {a}")


class Brain:
    long, name, short, slow, asking, dropped = 10 ** 9, "b", False, False, False, False
    def __init__(self, *answers): self.answers, self.asked = list(answers), []
    def ask(self, text, on_text=None, picture=None): self.asked.append(text); on_text(self.answers.pop(0) + "\n"); return dict(final="", text="")
    def drop(self): return True
    def gone(self): return False


def rig(world, yes=True, brain=()):
    """The real planner and the real host with this part in it. yes: what he answers, or a function that does something first."""
    asked, logs, notes = [], [], []
    def approve(what, item="", *a, **k):
        asked.append(f"{what}: {item}. Should I?"); return yes(len(asked)) if callable(yes) else yes
    desk = Fake(describe=lambda w: "", current=lambda: None, has=lambda name: False, running=lambda name: None, elsewhere=lambda *a: None, seen={}, numbers={})
    L = pilot.TerpPilot(Fake(call=lambda *a, **k: dict(ok=True, data={}, image=None)), Brain(*brain), approve)
    s = Fake(push=lambda **m: notes.append(m), log=lambda *a, **k: logs.append((a, k)), approve=approve, hands=None, desktop=desk, data=Path("nowhere"), terppilot=L, state="idle", timers=None)
    h = L.host = host.Host(s); h.addons["fixit"] = Fixit(h, world)
    def go(text): return L.run(text, None, 4, desk)
    return Fake(go=go, asked=asked, logs=logs, notes=notes, L=L, fix=h.addons["fixit"], host=h)


# ---- what is broken: (what it is, his words, how the PC is, words he hears, what he is asked, what is done, words once it is over, what "undo that" sets)
now, old = time.time(), lambda *m: [(0, x) for x in m]
BUSY = dict(cpu=94, top=("render.exe", 88, [5, 6]), memory=(40, 16 * 2**30, "chrome.exe", 2 * 2**30), disk=(2e11, 5e11), front="winword.exe", plan=fixit.BALANCED, saver=False, days=2)
def services(**k): return dict(services=dict(World().is_["services"], **k))
CASES = [
 ("print service stopped", "My printer is gone!", services(Spooler=(False, "automatic")), "print service is not running", "Start Windows' print service", ["service Spooler (True, 'automatic')"], "runs again. I see nothing wrong with HP LaserJet 200", ["service Spooler (False, 'automatic')"]),
 ("print service switched off", "I can't print", services(Spooler=(False, "disabled")), "switched off", "Start Windows' print service", ["service Spooler (True, 'automatic')"], "runs again", ["service Spooler (False, 'disabled')"]),
 ("the printer counts as offline, and answers", "my printer is offline", dict(printers=[PDF, hp(offline=True, jobs=old(3))]), "treats it as offline", "Set HP LaserJet 200 back to online", ["printer False"], "is online again", ["printer True"]),
 ("the printer is paused", "why won't my printer print", dict(printers=[hp(status=1)]), "is paused", "Let HP LaserJet 200 print again", ["printer resume"], "not paused any more", ["printer pause"]),
 ("a document is stuck", "nothing prints", dict(printers=[hp(jobs=[(2, 12), (0, 11)])]), "stuck at HP LaserJet 200 for 12 minutes and holds up the others", "Start the print service again", ["again Spooler"], "not stuck any more", []),
 ("everything goes to the PDF printer", "my printer is not working", dict(default="Microsoft Print to PDF"), "sends everything to Microsoft Print to PDF", "Make HP LaserJet 200 the usual printer", ["default HP LaserJet 200"], "is the usual printer now", ["default Microsoft Print to PDF"]),
 ("the Wi-Fi card is switched off", "my wifi is gone", dict(cards=[air(state=0)], web="none", out=False, names=False, router=(None, 0)), "card of this PC is switched off", "Switch the Wi-Fi card on", ["card 11 True"], "card is on", ["card 11 False"]),
 ("the Wi-Fi service is stopped", "I have no wifi", dict(services(WlanSvc=(False, "automatic")), cards=[air(state=1), cable()]), "Wi-Fi service is not running", "Start Windows' Wi-Fi service", ["service WlanSvc (True, 'automatic')"], "runs again", ["service WlanSvc (False, 'automatic')"]),
 ("the Wi-Fi drops, and may be switched off to save power", "the Wi-Fi keeps dropping", dict(drops=[now - 90000, now - 4000, now - 300], saving=16), "lost it 3 times in the last seven days", "Stop Windows from switching the Wi-Fi card off", ["saving 24"], "Only the next days can show", ["saving 16"]),
 ("the router does not answer", "the internet is down", dict(web="none", router=(False, 11), out=False, names=False), "the router does not answer", "Start the Wi-Fi card again", ["new card 11"], "The internet is back", []),
 ("no names", "I have no internet", dict(web="none", names=None), "cannot look up the names", "Empty the list of names Windows keeps", ["flush"], "Websites are found again", []),
 ("a proxy that is gone", "my internet is not working", dict(web="none", proxy="127.0.0.1:8888"), "127.0.0.1:8888, and nothing answers there", "Switch that proxy off", ["proxy 0"], "The proxy is off", ["proxy 1"]),
 ("a program in the background takes everything", "why is it slow", dict(load=BUSY), "Render takes 88 percent of the processor, in the background", "Let Render go behind everything else", ["pace (16384, 16384)"], "The processor was at 94 percent and is at 94", ["pace (32, 32)"]),
 ("the power saver plan", "why is my computer so slow", dict(load=dict(BUSY, cpu=20, plan=fixit.SAVER)), "power saver plan", "Switch to the balanced plan", ["plan " + fixit.BALANCED], "balanced plan is on", ["plan " + fixit.SAVER]),
 ("a broken download", "the update fails", dict(past=[(now - 9e4, 4, 0x80246007, FAILED)]), "is broken or incomplete", "Have Windows download it again", ["fresh downloads"], "whether it installs now shows then", []),
 ("the update service is switched off", "Windows Update keeps failing", services(wuauserv=(False, "disabled")), "update service is switched off", "Start Windows' update service", ["service wuauserv (True, 'manual')"], "runs again", ["service wuauserv (False, 'disabled')"]),
 ("the sound service is stopped", "No sound", services(Audiosrv=(False, "automatic")), "sound service is not running", "Start Windows' sound service", ["service Audiosrv (True, 'automatic')"], "runs again", ["service Audiosrv (False, 'automatic')"]),
 ("muted", "there's no sound", dict(volume=(40, True)), "is muted", "Switch the sound on", ["volume (40, False)"], "The sound is on", ["volume (40, True)"]),
 ("volume at zero", "I can't hear anything", dict(volume=(0, False)), "at 0 percent", "Set the volume to 30 percent", ["volume (30, False)"], "at 30 percent", ["volume (0, False)"]),
 ("only the program in front is muted", "why is there no sound", dict(levels=((.8, True),)), "Spotify, the program in front, is turned off", "Turn Spotify up again", ["levels ((0.8, False),)"], "turned up again", ["levels ((0.8, True),)"]),
]
# Nothing here may be asked or done: only he can, or nothing is wrong
TELLS = [
 ("no printer", "my printer is gone", dict(printers=[PDF]), "no real printer on this PC right now, only what prints into a file"), ("another name", "my brother printer is offline", {}, "no printer called brother on this PC, only HP LaserJet 200"),
 ("the printer is off", "my printer is gone", dict(printers=[hp(there=False, offline=True)]), "does not answer"), ("no answer, nobody can tell why", "my printer is offline", dict(printers=[hp(there=None, offline=True)]), "gets no answer"),
 ("paper", "my printer is not printing", dict(printers=[hp(jobs=[(0x40, 9)])]), "out of paper"), ("held and printed documents are not stuck", "my printer is stuck", dict(printers=[hp(jobs=[(1, 90), (0x80, 90), (0x10, 90)])]), "nothing wrong with HP LaserJet 200"),
 ("another printer is the ill one", "my printer is broken", dict(printers=[hp(), hp(name="Brother HL", there=False)]), "If you mean Brother HL"),
 ("airplane mode", "no wifi", dict(cards=[air(state=1)], plane=True, web="none"), "Airplane mode is on"), ("the switch for the Wi-Fi", "my wifi is off", dict(cards=[air(state=1), cable()], radio=False), "switched off, in Windows or with a key on the PC. You are online without it"),
 ("no network chosen", "my wifi is not working", dict(cards=[air(state=1)], web="none"), "not connected to any network"), ("no Wi-Fi card", "my wifi is gone", dict(cards=[cable()]), "sees no Wi-Fi card"),
 ("drops, but not from saving power", "my wifi keeps dropping", dict(drops=[now - 60], saving=24), "lost it once"), ("no drops", "my wifi keeps dropping", {}, "wrote down no drop"),
 ("sign in first", "the internet is not working", dict(web="login"), "wants you to sign in"), ("the provider", "the internet is down", dict(web="none", out=False, names=None), "the router does not reach the internet"), ("the internet is fine", "the internet is down", {}, "works right now, over the Wi-Fi"),
 ("memory", "why is my pc slow", dict(load=dict(BUSY, cpu=9, memory=(96, 16 * 2**30, "chrome.exe", 9 * 2**30))), "96 percent full, most of it Chrome with 9.0 of 16"), ("the program in front", "why is my pc slow", dict(load=dict(BUSY, front="render.exe")), "the program in front of you"),
 ("Windows is installing", "why is my pc slow", dict(load=dict(BUSY, top=("TiWorker.exe", 60, [4]))), "is installing updates"), ("a part of Windows", "why is my pc slow", dict(load=dict(BUSY, top=("svchost.exe", 60, [4]))), "part of Windows"),
 ("an administrator's program", "why is my pc slow", dict(load=BUSY, pace=(-1, -1)), "runs as an administrator"), ("many at once", "why is my pc slow", dict(load=dict(BUSY, top=("node.exe", 9, [4]))), "many programs at once"), ("the disk is full", "why is my pc slow", dict(load=dict(BUSY, cpu=9, disk=(2**30, 500 * 2**30))), "only 1.0 GB of 500 GB free"),
 ("a restart waits", "the update fails", dict(restart=True, past=[(now - 9e4, 4, 0x80246007, FAILED)]), "waiting for a restart"), ("no room", "the update fails", dict(past=[(now - 9e4, 4, 0x80070070, FAILED)], free=3 * 2**30), "not enough free space. 3.0 GB are free now"),
 ("a code nobody knows", "the update fails", dict(past=[(now - 9e4, 4, 0x80071234, FAILED)]), "with the error 80071234, which I cannot explain"), ("it went in later", "the update fails", dict(past=[(now - 60, 2, 0, FAILED.replace("2026-12", "2027-01").replace("5072033", "5080001")), (now - 9e4, 4, 0x80246007, FAILED)]), "No update has failed"),
 ("nothing plugged in", "no sound", dict(devices=[], volume=None), "nothing to play sound on"), ("nothing is muted in Windows", "no sound", {}, "say unmute for the one in front"), ("another device", "no sound", dict(devices=[("LG monitor", True), ("Headphones", False)]), "There is also Headphones"),
]


def changed_while_asking():
    for change in (dict(sessions=("replacement",)), dict(levels=((.95, True),)), dict(sessions=None)):
        w = World(levels=((.1, True),))
        out = rig(w, yes=lambda n: w.is_.update(change) or True).go("no sound")
        check("an app with a new mixer session or volume needs its own yes", not w.did and "changed" in out["say"], out)
    w = World(printers=[hp(jobs=[(2, 12)])])
    out = rig(w, yes=lambda n: w.is_["printers"][0].update(submitted=101) or True).go("nothing prints")
    check("a different stuck job cannot restart the spooler on the old yes", not w.did and "changed" in out["say"], out)
    for how in (dict(volume=(90, True)), dict(devices=[("Headphones", True)]), dict(endpoint="speaker-2")):
        w = World(volume=(15, True)); r = rig(w, yes=lambda n: w.is_.update(how) or True); out = r.go("no sound")
        check("a yes to 15 percent on the speakers is only for that", not w.did and "changed" in out["say"], (r.asked, w.did, out))
    for how in (dict(volume=(15, True)), dict(endpoint="speaker-2")):
        w = World(volume=(90, True)); read = w.volume
        w.volume = lambda *a: w.is_.update(how) or read(*a)
        out = rig(w).go("no sound")
        check("the last read catches a device or level change even after the second diagnosis", not w.did and "changed" in out["say"], out)
    for state in (dict(status=1), dict(offline=True)):
        for change in (dict(submitted=101), dict(port="USB002"), dict(count=51)):
            w = World(printers=[hp(jobs=old(1), **state)])
            out = rig(w, yes=lambda n: w.is_["printers"][0].update(change) or True).go("nothing prints")
            check("same count, replaced job or printer, or an incomplete queue: no release", not w.did and "changed" in out["say"], (change, out))
        w = World(printers=[hp(**state)]); write = w.put_printer
        w.put_printer = lambda *args: w.is_["printers"][0].update(jobs=old(1)) or write(*args)
        out = rig(w).go("nothing prints")
        check("a new job between the last read and the write is not printed", not w.did and "changed" in out["say"], out)


def broken():
    changed_while_asking()
    seen = set()
    for name, says, how, cause, ask, did, after, back in CASES:
        w = World(**how); r = rig(w); out = r.go(says); text = out["say"]
        ok = len(r.asked) == 1 and r.asked[0].startswith(ask + ": ") and cause in r.asked[0] and ".." not in r.asked[0] and w.did == did and after in text and not r.L.brain.asked
        admin = any(x.split()[0] in ("service", "again", "card", "new", "saving", "fresh") for x in did); ok = ok and ("asks for your permission as well" in r.asked[0]) == admin
        check(f"{name}: one question, one repair, and seen to help", ok, (out, r.asked, w.did)); seen.add(did[0].split()[0])
        w.did.clear(); again = r.go("undo that")
        check("   and undo that", w.did == back and (again["say"].startswith("Put back ") if back else "nothing to put back" in again["say"]), (w.did, again))
        w = World(**how); r = rig(w, yes=False); out = r.go(says); check("   and a no changes nothing", len(r.asked) == 1 and not w.did and "left it as it is" in out["say"], (out, w.did))
    print("   kinds of repair that ran:", ", ".join(sorted(seen)))
    for name, says, how, cause in TELLS:
        w = World(**how); r = rig(w); out = r.go(says); check(f"{name}: told, nothing asked, nothing done", cause in out["say"] and not r.asked and not w.did and not r.L.brain.asked and out["status"] == "done", (out, r.asked, w.did))


def stop_before_repair():
    w = World(printers=[hp(jobs=[(2, 12)])]); r = rig(w); read = w.printing
    w.printing = lambda: (r.asked and r.fix.stop()) or read()
    out = r.go("nothing prints"); check("stop while looking again prevents the restart", not w.did and "left it" in out["say"], (w.did, out))
    w = World(volume=(40, True)); r = rig(w); read = w.volume
    w.volume = lambda *a: r.fix.stop() or read(*a)
    out = r.go("no sound"); check("stop at the last reading leaves the sound muted", not w.did and "left it" in out["say"], (w.did, out))


def partial_repair():
    w = World(**services(Spooler=(False, "disabled"))); r = rig(w)
    w.put_service = lambda name, to: w.is_["services"].update({name: (False, "automatic")})
    out = r.go("my printer is gone")
    check("Windows changed how it starts but did not start it: he hears that only part changed", "part" in out["say"] and "did not change" not in out["say"] and "runs again" not in out["say"], out)


def care():
    """The yes, the second time, and what does not go as it should."""
    stop_before_repair()
    how = services(Spooler=(False, "automatic"))
    real, fixit.until = fixit.until, lambda test, wait, every=.1: real(test, min(wait, .3), .05)
    try:
        partial_repair()
        w = World(**how); w.works = False; r = rig(w); out = r.go("my printer is gone"); check("it does not help: he is told, and it is not tried again", len(w.did) == 1 and "did not change" in out["say"] and len(r.asked) == 1 and "runs again" not in out["say"], (out, w.did))
        w = World(web="none", names=None); w.works = False; r = rig(w); out = r.go("no internet"); check("a restart that does not help: told, with what is left to try", w.did == ["flush"] and "did not help" in out["say"] and "router" in out["say"], out)
        w = World(**how); w.no = "Windows asked for your permission and got no yes, so nothing was changed"; r = rig(w); out = r.go("my printer is gone"); check("he says no to Windows: nothing changed, one try", len(w.did) == 1 and "got no yes" in out["say"], out); w.did.clear(); r.go("undo that"); check("   and there is nothing to undo", not w.did, w.did)
        w = World(**how); r = rig(w, yes=lambda n: w.is_["services"].update(Spooler=(True, "automatic")) or True); out = r.go("my printer is gone"); check("it came back while he was asked: his yes does nothing", not w.did and "went away by itself" in out["say"], (out, w.did))
        w = World(volume=(40, True)); r = rig(w, yes=lambda n: n > 1 or w.is_.update(volume=(0, False)) or True); out = r.go("no sound"); check("it is something else by then: a yes of its own", [x.split(":")[0] for x in r.asked] == ["Switch the sound on", "Set the volume to 30 percent"] and w.did == ["volume (30, False)"], (r.asked, w.did))
        w = World(printers=[hp(offline=True), hp(name="Brother HL")]); r = rig(w, yes=lambda n: w.is_.update(default="Brother HL", printers=[hp(offline=True), hp(name="Brother HL", offline=True)]) or n == 1); r.go("my printer is offline")
        check("a yes for one printer is not one for the other", not w.did and len(r.asked) == 2 and "Brother HL" in r.asked[1], (r.asked, w.did))
        w = World(**how); r = rig(w); r.go("my printer is gone"); r.fix.stop(); w.put_service = lambda name, to: w.did.append(("stopped" if w.halted else "goes", to)); r.go("undo that"); check("a stop from before does not hold up undo", w.did[-1][0] == "goes", w.did)
        w = World(**how); r = rig(w); r.go("my printer is gone"); slow = w.service; w.put_service = lambda name, to: w.did.append(time.time()) or w.is_["services"].update({name: to}); w.service = lambda name: (True, "automatic") if name == "Spooler" and isinstance(w.did[-1], float) and time.time() - w.did[-1] < 1.6 else slow(name)
        fixit.until = real; out = r.go("undo that"); fixit.until = lambda test, wait, every=.1: real(test, min(wait, .3), .05); check("undo waits for a slow service, and says that Windows will ask", out["say"].startswith("Put back") and sum("permission" in str(n) for n in r.notes) == 2, (out, r.notes))
        w = World(**how); r = rig(w, yes=lambda n: r.fix.stop() or True); out = r.go("my printer is gone"); check("stop during the question", not w.did, (out, w.did))
        w = World(web="none", names=None); r = rig(w); w.flush = lambda: (w.did.append("flush"), r.fix.stop()); out = r.go("no internet"); check("stop after the repair: no claim that it helped", w.did == ["flush"] and "have not seen whether it helped" in out["say"], out)
        w = World(**dict(services(Spooler=(False, "automatic")), printers=[hp(status=1)])); r = rig(w); out = r.go("my printer is gone"); check("two things wrong: each with a yes of its own", len(r.asked) == 2 and w.did == ["service Spooler (True, 'automatic')", "printer resume"], (r.asked, w.did)); w.did.clear(); r.go("undo that"); check("   and one undo for both, the last one first", w.did == ["printer pause", "service Spooler (False, 'automatic')"], w.did)
        w = World(printers=[hp(status=1)]); r = rig(w); r.go("my printer is paused"); w.printers("HP LaserJet 200", status=0x401); w.did.clear(); out = r.go("undo that"); check("he paused it himself since: undo leaves it", not w.did, (out, w.did))
        w = World(); w.printing = lambda: 1 / 0; r = rig(w); out = r.go("my printer is gone"); check("Windows does not answer: said, not taken for no printer", out["status"] == "fail" and "does not tell me anything" in out["say"] and not r.asked, out)
        w = World(cards=None); r = rig(w); out = r.go("no internet"); check("unknown cards are not no cards", "did not tell me" in out["say"], out)
        # through the model, with an ending that it cannot know
        w = World(volume=(40, True)); r = rig(w, brain=['{"do":"fix","what":"sound"}\n{"do":"done","say":"Your headphones are broken."}']); out = r.go("Mein Ton ist weg, bring das in Ordnung"); check("over the model: he hears what was found, not what it made up", out["say"].startswith("The sound is on.") and "broken" not in out["say"] and w.did == ["volume (40, False)"], out)
        w = World(printers=[PDF]); r = rig(w, brain=['{"do":"fix","what":"printer"}\n{"do":"done","say":"It works."}', '{"do":"answer","say":"Es ist kein Drucker da."}']); out = r.go("what is the matter with Drucker, tell me"); check("he asks what it is: the model sees what was read before it answers", "no real printer on this PC" in r.L.brain.asked[-1] and out["say"] == "Es ist kein Drucker da.", (out, r.L.brain.asked[-1:]))
        w = World(web="none", out=False, names=None, cards=[air(state=0)], router=(None, 0)); w.put_card = lambda i, on: (w.did.append("card"), w.is_.update(cards=[air()])); r = rig(w, yes=lambda n: n == 1); out = r.go("my wifi is gone"); check("the card is on and still no way out: that is a question of its own", len(r.asked) == 2 and "gave this PC no address" in r.asked[1] and w.did == ["card"], (r.asked, out))
        w = World(printers=[hp(jobs=[(2, 12)])]); w.again = lambda name: (w.did.append("again"), w.is_["services"].update(Spooler=(False, "automatic"))); r = rig(w); out = r.go("nothing prints"); check("the print service did not come back: that is no success", "not stuck any more" not in out["say"] and "did not help" in out["say"], out)
        w = World(web="none", router=(False, 11), out=False, names=None); r = rig(w); n = []
        def web(): n.append(1); assert len(n) > 2, "the card is just starting"; return "ok"
        w.web = web; out = r.go("the internet is down"); check("Windows cannot be read for a moment while the card starts: it looks again", "The internet is back" in out["say"] and w.did == ["new card 11"], (out, w.did))
        w = World(**how); r = rig(w); look = w.printing
        def once_more(): return look() if not w.did or len(n) < 9 and not n.append(1) else 1 / 0
        n[:] = [1] * 8; w.printing = once_more; out = r.go("my printer is gone"); check("it cannot be read after the repair: what was done is said all the same", "print service runs again" in out["say"] and "does not tell me anything" in out["say"] and len(w.did) == 1, (out, w.did))
        # what a second look at this part found
        w = World(cards=[air(state=0)], web="none", out=False, names=None, router=(None, 0)); r = rig(w); cards, n = w.cards, []
        def starting():
            if w.did and len(n) < 3: n.append(1); raise RuntimeError("(-2147023174, 'the card is just starting')")
            return cards()
        fixit.until = real; w.cards = starting; out = r.go("my wifi is gone"); fixit.until = lambda test, wait, every=.1: real(test, min(wait, .3), .05)
        check("a card that cannot be read while it starts is not a failed repair", "card is on" in out["say"] and w.did == ["card 11 True"] and len(n) == 3, (out, w.did)); w.did.clear(); r.go("undo that"); check("   and undo still knows how it was", w.did == ["card 11 False"], w.did)
        w = World(load=dict(BUSY, cpu=9)); r = rig(w); r.host.addons["system"] = Fake(pulse=Fake(held=lambda: [("hung", "Maya is not responding.")]), DO=set(), PROMPT="", quick=lambda *a: None, around=lambda: "", close=lambda: None, stop=lambda: None); out = r.go("why is it slow"); check("a window that hangs is the reason, and then it is not said that nothing holds it back", out["say"] == "Maya is not responding." and not w.did, out)
        w = World(load=BUSY); r = rig(w); r.host.addons["system"] = Fake(pulse=Fake(held=lambda: 1 / 0), DO=set(), PROMPT="", quick=lambda *a: None, around=lambda: "", close=lambda: None, stop=lambda: None); out = r.go("why is it slow"); check("the drives cannot be read: the rest still counts", any("Render takes 88 percent" in x for x in r.asked), (out, r.asked))
        privacy.names = privacy.Names(); privacy.names.hides = lambda *a: "Render" if "render" in str(a).lower() else None; w = World(load=BUSY); r = rig(w); out = r.go("why is it slow"); privacy.names = privacy.Names(); check("a private program is not named, and nothing is offered for it", out["say"] == "An app you want left alone takes 88 percent of the processor." and not w.did and not r.asked, (out, r.asked))
        w = World(load=BUSY); r = rig(w); r.go("why is it slow"); w.did.clear(); w.is_["pace"] = (None, fixit.LATER); out = r.go("undo that"); check("one of the program's processes has ended since: undo gives the others their place back", w.did == ["pace (32, 32)"], (out, w.did))
        w = World(default="Microsoft Print to PDF"); w.put_default = lambda name: (_ for _ in ()).throw(RuntimeError(1801, "SetDefaultPrinter", "invalid name")); r = rig(w); out = r.go("my printer is not working"); check("an error of Windows itself is said in plain words", "Windows did not let me do it." in out["say"] and "SetDefaultPrinter" not in out["say"], out)
        w = World(volume=(40, True), printers=[hp(status=1)]); r = rig(w, brain=['{"do":"fix","what":"sound"}\n{"do":"fix","what":"printer"}\n{"do":"done","say":"x"}']); out = r.go("Ton und Drucker gehen nicht, bring beides in Ordnung"); check("two things in one request: he hears of both", len(r.asked) == 2 and "The sound is on." in out["say"] and "not paused any more" in out["say"], (out, r.asked))
        w = World(printers=[hp(status=1)]); r = rig(w, brain=['{"do":"fix","what":"printer"}\n{"do":"done","say":"And there is the rest."}']); out = r.go("fix my printer and open Chrome"); check("something else in the same request is not dropped: the planner has all of it", len(r.L.brain.asked) == 1 and "open Chrome" in r.L.brain.asked[0] and "not paused any more" in out["say"], (out, r.L.brain.asked))
        w = World(cards=[air(state=1)], plane=False); r = rig(w); out = r.go("the internet is down"); check("online some other way, over a phone or a stick: the Wi-Fi is not to blame", "works right now" in out["say"], out)
        w = World(); r = rig(w, brain=['{"do":"fix","what":"toaster"}', '{"do":"fail","say":"I cannot fix that."}']); out = r.go("my toaster is on fire, look at it"); check("something it cannot look at", not w.did and "I can look at the printer" in r.L.brain.asked[-1], r.L.brain.asked[-1:])
        check("another program may not start it", __import__("outside").Outside.barred(Fake(s=Fake(host=r.host, desktop=Fake(windows=lambda: []))), dict(do="fix", what="printer")))
        w = World(**how); r = rig(w); r.go("my printer is gone"); check("the log has the kind of trouble and no name", r.logs and "HP" not in str(r.logs), r.logs)
    finally: fixit.until = real


def words_():
    f = Fixit(None, World()); q = lambda t: (f.quick(t, None) or {}).get("what"); s = system.System.__new__(system.System); s.kept, s.files, s.found = dict(layouts={}, done=[]), Fake(places={}), []
    for what, texts in dict(printer="Fix my printer.|Why is my printer offline?|What's wrong with the printer?|the HP LaserJet printer won't print|the printer is not responding|Hey, my printer is gone, can you fix it?|my printer isn't working, please help", wifi="the wifi keeps cutting out|Why does my Wi-Fi keep dropping?|my wireless is down|my Wi-Fi disconnects all the time",
                            internet="the internet is out|I'm offline again|I can't get online", slow="My PC is really slow.|why is everything so slow today|speed up my computer|what's slowing down my laptop|why is everything so laggy all of a sudden|what's making my pc so slow", update="updates won't install|Why does the update fail?|fix windows update", sound="The sound isn't working.|my speakers are dead|I have no audio").items():
        for t in texts.split("|"): check(f"{what}: {t}", q(t) == what, q(t))
    for t in ("the printer is broken, write that down|my printer is gone, can you order a new one|turn off the sound|sound off|Audio off.|wifi off|speakers off|headphones out|the sound off|open printer settings|the update is ready|fix the update|why is the font so small|I can't hear you|print this page|is the printer free|my internet is slow|why is this page slow|the printer|write that the printer is broken|tell Ada the wifi is down|"
              "no|sound|mute|network|the sound in this video is bad|is my wifi password in here|search for no sound|fix the printer page of the manual").split("|"): check(f"not this: {t}", q(t) is None, q(t))
    check("a greeting is no name of a printer", f.quick("Hey my printer is gone, can you fix it?", None) == dict(do="fix", what="printer"), f.quick("Hey my printer is gone, can you fix it?", None))
    for says, find in (("my office printer is not working", "I see nothing wrong with HP LaserJet 200"), ("my brother printer is not working", "no printer called brother")): check(says, find in fixit.printer(World(), World().printing(), f.quick(says, None)["name"])[0].text)
    check("which printer he means", f.quick("My Brother printer is offline", None).get("name") == "brother" and "name" not in f.quick("why does my printer not work", None), f.quick("why does my printer not work", None))
    t = time.perf_counter(); [f.quick(x, None) for x in ("add an order for ada two brass gears high priority",) * 500 + ("my printer " + "is just still " * 8, "why does my " + "very big old " * 7 + "printer") * 50]; ms = 1000 * (time.perf_counter() - t) / 600; check("costs next to nothing on every request", ms < 1, ms)
    code = Path(fixit.__file__).read_text("utf-8"); places = sorted(set(re.findall(r"[Ss]ay (open [\w -]+? settings)", code))); bad = [x for x in places if (s.quick(reflex.plain(x), None) or {}).get("act") != "settings"]
    check(f"every page he is sent to opens with these words ({len(places)})", len(places) >= 6 and not bad, bad); check("and so do the sound and the restart", s.quick(reflex.plain("switch the sound to Headphones"), None) == dict(do="sys", act="output", to="headphones"))


def under():
    """The real class, with the way into Windows taken away: what it would have run, and how it reads what this PC once said."""
    p, ran = Pc.__new__(Pc), []; p.asking, p.admin = None, lambda *a: ran.append(a); p.service = lambda name: (False, "disabled")
    p.put_service("Spooler", (True, "automatic")); check("a service: how it starts, then the start", [x.split("\\")[-1] for x in ran[-1]] == ["sc.exe config Spooler start= auto", "net.exe start Spooler"], ran); n = len(ran); p.put_service("Spooler", (False, "disabled")); check("already so: Windows is not asked", len(ran) == n, ran[n:])
    import win32com.client
    real, win32com.client.Dispatch, asked = win32com.client.Dispatch, lambda name: asked.append(name) or 1 / 0, []
    try: got = p.updates()
    finally: win32com.client.Dispatch = real
    check("updates that are switched off: Windows is not asked about them, because that switches them on again", not asked and got["service"] == (False, "disabled"), (asked, got))
    p.new_card(11); p.put_card(11, False); p.card = lambda id: fixit.CARDS + r"\0012"; p.put_saving("{a1}", 11, 24); p.put_saving("{a1}", 11, -1); check("a card is named by its number only", "InterfaceIndex 11 | Restart-NetAdapter" in ran[-4][0] and "Disable-NetAdapter" in ran[-3][0] and "/d 24 /f" in ran[-2][0] and "delete" in ran[-1][0], ran[-4:])
    for bad in ('11; calc', "11 & calc"):
        try: p.new_card(bad); check("text instead of a number is refused", False)
        except ValueError: check("text instead of a number is refused", True)
    try: p.fresh_downloads(); check("a download folder that is still there is no success", False)
    except Trouble as e: check("a download folder that is still there is no success", "still held" in str(e) and ran[-1][2].startswith("ren ") and not re.search(r"\b(?:del|rd|rmdir)\b", " ".join(ran[-1])), ran[-1])
    check("everything that runs is Windows' own, by its full path", all(x.startswith((fixit.folder() + "\\", 'ren "')) for a in ran for x in a), ran)
    w = Pc.__new__(Pc); w.asking = Fake(is_alive=lambda: True)
    try: w.admin("x"); check("no second question of Windows over the first", False)
    except Trouble as e: check("no second question of Windows over the first", "still asking" in str(e))
    check("the stand-in covers all that changes something", all(n in vars(World) for n in GUARD), [n for n in GUARD if n not in vars(World)])
    # one Wi-Fi 7 card stands there three times, one of them "off" and one not connected; a tunnel and Bluetooth are no cards of his
    def row(i, admin, media, kind, real=True, id="PCI\\W"): return Fake(InterfaceIndex=i, InterfaceAdminStatus=admin, MediaConnectState=media, NdisPhysicalMedium=kind, HardwareInterface=real, Virtual=not real, PnPDeviceID=id, InterfaceGuid=f"{{G{i}}}")
    import win32com.client as com; was, com.GetObject = com.GetObject, lambda *a: Fake(ExecQuery=lambda q: [row(21, 1, 2, 10, False, "BTH"), row(20, 2, 0, 9), row(19, 1, 1, 14, id="PCI\\R"), row(12, 1, 2, 0, False, "ROOT"), row(11, 1, 1, 9), row(5, 1, 2, 9)])
    try: got = Pc.cards()
    finally: com.GetObject = was
    check("a Wi-Fi 7 card that is listed three times is one, and connected", [(x["kind"], x["state"], x["index"]) for x in got] == [("wifi", 2, 11), ("cable", 2, 19)], got)
    off = lambda key: lambda path, name, root=None: {"*PhysicalMediaType": key}.get(name)
    was, com.GetObject, value, fixit.value = com.GetObject, lambda *a: Fake(ExecQuery=lambda q: [row(11, 2, 0, 0)]), fixit.value, off(9); card, Pc.card = Pc.card, staticmethod(lambda id: "x")
    try: got = Pc.cards()
    finally: com.GetObject, fixit.value, Pc.card = was, value, staticmethod(card)
    check("a card that is switched off and does not say what it is: its driver does", [(x["kind"], x["state"]) for x in got] == [("wifi", 0)], got)
    event = lambda at, code="": f"<Event><System><TimeCreated SystemTime='{at}.1234567Z'/></System><EventData><Data Name='SSID'>x</Data><Data Name='ReasonCode'>{code}</Data></EventData></Event>\r\n"
    logs = {"Microsoft-Windows-WLAN-AutoConfig/Operational": event("2026-12-17T06:30:01", 0) + event("2026-12-16T02:52:00", 11) + event("2026-12-16T01:42:00", 2) + event("2026-12-09T01:19:00", 3) + event("2026-12-08T22:00:30", 0), "System": event("2026-12-08T22:01:00")}
    real, fixit.subprocess = fixit.subprocess, Fake(run=lambda a, **k: Fake(returncode=0, stdout=logs[a[2]].encode()))
    try: got = p.drops()
    finally: fixit.subprocess = real
    check("drops: not his own switching, not the PC going to sleep", got == [1797489001], got)


def session():
    """The whole app without windows: his words, the card, his click, the answer. Claude is a stand-in and is never asked."""
    import soak_test as S
    S.how(); S.parts.NOW = S.parts.read("none"); S.parts.NOW["voice"]["use"], S.parts.NOW["ears"]["use"], S.parts.NOW["addons"]["use"] = "none", "off", ["fixit"]
    s = S.app.Session(S.push, set(), S.OUT / "data/calls"); s.desktop.current = lambda: None; w = World(**services(Spooler=(False, "automatic")))
    try:
        check("the app loads it", isinstance(s.host.addons.get("fixit"), Fixit), s.host.failed); s.host.addons["fixit"].pc = w
        for yes in (False, True):
            S.seen.clear(); r = S.later(s, "My printer is gone!"); card = S.until(lambda: next((m for m in S.seen if m["t"] == "hold"), None)); check("the card says what is wrong and what would be done, and nothing is done yet", card and card["what"] == "Start Windows' print service" and "not running" in card["item"] and not w.did, (card, w.did))
            s.answer(yes, "click"); r = r(20); check(f"{'yes' if yes else 'no'}: {r and r[1][:90]}", r and (("runs again" in r[1] and len(w.did) == 1) if yes else ("left it" in r[1] and not w.did)), (r, w.did))
        S.how(steps=[dict(do="fix", what="sound"), dict(do="done", say="All fixed.")]); w.is_["volume"] = (40, True); w.did.clear(); S.seen.clear(); r = S.later(s, "I get this strange silence from the machine, look into it"); S.until(lambda: any(m["t"] == "hold" for m in S.seen)); s.answer(True, "click"); r = r(20)
        check("over the planner of the app as well", r and r[1].startswith("The sound is on.") and w.did == ["volume (40, False)"], (r, w.did))
    finally: s.close()


def real():
    """This PC, only read."""
    import winreg
    def state(): return [Pc().service(n) for n in ("Spooler", "WlanSvc", "Audiosrv", "AudioEndpointBuilder")] + [fixit.value(fixit.PROXY, "ProxyEnable", winreg.HKEY_CURRENT_USER), Pc.plan(), Pc.volume(), sorted((x["id"], x["index"]) for x in Pc.cards()), Pc().printing()["default"], [Pc().saving(x["id"]) for x in Pc.cards()]]
    had = state(); f = Fixit(None, Pc())
    for what in fixit.RULES:
        t = time.perf_counter(); found = f.look(what); s = time.perf_counter() - t; print(f"   {what} {s:.2f} s: {[(x.text, x.do) for x in found]}"); check(f"{what}: an answer in under 3 seconds", found and s < 3, s)
    check("nothing is different", had == state(), (had, state()))


def signin():
    """The real look at the network, at a server on this PC that answers the way a hotel's does."""
    import threading, urllib.request
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    class Hotel(BaseHTTPRequestHandler):
        code, more, body = 200, {}, b"Microsoft Connect Test"
        def log_message(self, *a): pass
        def do_GET(self):
            self.send_response(Hotel.code)
            for k, v in dict(Hotel.more, **{"Content-Length": len(Hotel.body)}).items(): self.send_header(k, str(v))
            self.end_headers(); self.wfile.write(Hotel.body)
    s = ThreadingHTTPServer(("127.0.0.1", 0), Hotel); threading.Thread(target=s.serve_forever, daemon=True).start(); at = f"127.0.0.1:{s.server_port}"
    was = urllib.request.OpenerDirector.open
    here = lambda url: url.replace("http://www.msftconnecttest.com", "http://" + at) if isinstance(url, str) else url
    urllib.request.OpenerDirector.open = lambda self, url, *a, **k: was(self, here(url), *a, **k)
    p = Pc(); p.stays = lambda: False
    try:
        for name, code, more, body, want in (("the real page", 200, {}, b"Microsoft Connect Test", "ok"), ("a page of its own in its place", 200, {}, b"<html>Welcome", "login"),
                                             ("sent on to a page whose certificate nobody trusts", 302, dict(Location=f"https://{at}/login"), b"", "login"), ("511, sign in first", 511, {}, b"<html>", "login"),
                                             ("a page that says 403", 403, {}, b"<html>", "login"), ("a proxy that gets no further", 502, {}, b"", "none")):
            Hotel.code, Hotel.more, Hotel.body = code, more, body; got = p.web(); check(f"a network's sign-in page, {name}: {want}", got == want, got)
    finally:
        urllib.request.OpenerDirector.open = was; s.shutdown(); s.server_close()


if __name__ == "__main__":
    if sys.argv[1:] == ["real"]: real()
    else: words_(); signin(); broken(); care(); under(); session()
    print(f"{sum(good)}/{len(good)}", flush=True)
    import os, psutil
    for p in psutil.Process().children(recursive=True):
        try: p.kill()
        except psutil.NoSuchProcess: pass         # it has just ended by itself
    os._exit(not all(good))
