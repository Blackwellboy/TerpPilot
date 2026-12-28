"""Installing, updating and removing programs, against a stand-in for winget that writes down what it is told. Nothing on this PC is changed.

    python lab/programs_test.py [part ...]      parts: tables names ask sentences work wrong app
    python lab/programs_test.py real            only looks things up in the real winget: 24 well-known programs, and what is installed here
"""
import json, os, subprocess, sys, tempfile, time
from pathlib import Path
HEAD = "-" * 90


def standin(home, args):
    """winget as far as TerpPilot uses it. Its programs are in state.json; how it goes wrong is in there as well."""
    home, verb = Path(home), args[0]; state = json.loads((home / "state.json").read_text("utf-8"))
    get = lambda k: args[args.index(k) + 1] if k in args else ""
    (home / "log" / f"{time.time_ns()}-{os.getpid()}").write_text(json.dumps(args), "utf-8")          # a file each: several are asked at once
    def keep(): (home / "new.json").write_text(json.dumps(state), "utf-8"); os.replace(home / "new.json", home / "state.json")
    def table(rows, head):
        size = lambda x: sum(2 if ord(c) > 0x2E80 else 1 for c in str(x)); wide = [max(size(r[i]) for r in [head, *rows]) + 1 for i in range(len(head))]
        for r in [head, "-" * sum(wide), *rows]: print(r if isinstance(r, str) else "".join(str(x) + " " * (w - size(x)) for x, w in zip(r, wide)).rstrip())
    fault, id, here, shop = state.get("fault", {}), get("--id"), state["here"], state["shop"]
    if verb == "search":
        q = get("--query").casefold(); rows = [[p["name"], i, p["version"], f"Moniker: {p['moniker']}" if p.get("moniker") else ""] for i, p in shop.items() if q in p["name"].casefold() or q in i.casefold() or q == p.get("moniker")]
        if not rows: print("No package found matching input criteria."); return 0x8A150014
        table(rows, ["Name", "Id", "Version", "Match"]); return 0
    if verb == "show":
        if id not in shop: print("No package found matching input criteria."); return 0x8A150014
        p = shop[id]; print(f"Found {p['name']} [{id}]\nVersion: {p['version']}\nPublisher: {p['maker']}\nDescription:\n  Publisher: not this one\nLicense: {p['licence']}"); return 0
    if verb in ("list", "upgrade") and not id or verb == "list":
        rows = [[p["name"], i, p.get("shown", p["version"]), shop[i]["version"] if i in shop and shop[i]["version"] != p["version"] else "", "winget" if i in shop else ""] for i, p in here.items() if id in ("", i)]
        if verb == "list" and not get("--source"): rows = [[r[0], here[r[1]].get("listed", r[1]), *r[2:]] for r in rows]          # without a source some are under the id Windows gave them
        if verb == "upgrade": rows = [r[:4] for r in rows if r[3]]
        elif get("--source"): rows = [r[:4] for r in rows if r[4]]
        if not rows: print("No installed package found."); return 0x8A150014
        table(rows, ["Name", "Id", "Version", "Available", "Source"][:len(rows[0])]); verb == "upgrade" and print(f"{len(rows)} upgrades available."); return 0
    if fault.get("slow"):
        print(f"Found {id}\nDownloading https://example.invalid/{id}.exe", flush=True)
        for n in range(1, 11): print(f"\r  ####  {n}.0 MB / 10.0 MB", end="", flush=True); time.sleep(fault["slow"] / 10)
        print("\nSuccessfully verified installer hash\nStarting package install...", flush=True); time.sleep(fault.get("run", .3))
    if fault.get("code"): return fault["code"]
    if fault.get("lies"): print("Successfully installed"); return 0
    if verb == "uninstall": here.pop(id, None)
    else: here[fault.get("as") or id] = dict(name=shop[id]["name"], version=get("--version"), shown=get("--version") + ".0")        # Windows often writes it a little differently
    keep(); return 0


if sys.argv[1:2] == ["winget"]:
    sys.stdout.reconfigure(encoding="utf-8"); code = standin(sys.argv[2], sys.argv[3:]); sys.stdout.flush(); os._exit(code - (code >> 31 << 32))

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
from types import SimpleNamespace as Fake
import pilot, pc, plain, programs, reflex
from programs import Programs, Sure
OUT = Path(tempfile.mkdtemp(prefix="programs-", dir=os.environ.get("TERPPILOT_OUT") or None)); failed = []
CHANGES = {"install", "upgrade", "uninstall"}
REAL = "real" in sys.argv[1:]
if not REAL: programs.WINGET[:] = [sys.executable, "-S", "-E", str(Path(__file__).resolve()), "winget", str(OUT)]
SHOP = {i: dict(name=n, version=v, maker=m, licence=l, moniker=k) for i, n, v, m, l, k in [
    ("VideoLAN.VLC", "VLC media player", "3.0.21", "VideoLAN", "GPL-2.0", "vlc"), ("7zip.7zip", "7-Zip", "26.06", "Igor Pavlov", "LGPL-2.1", "7zip"), ("Notepad++.Notepad++", "Notepad++", "8.9", "Notepad++ Team", "GPL-3.0", "notepad++"),
    ("Git.Git", "Git", "2.50", "The Git Development Community", "GPL-2.0", "git"), ("Microsoft.Git", "Git", "2.49", "Microsoft", "GPL-2.0", ""), ("dotPDN.PaintDotNet", "Paint.NET", "5.1", "dotPDN LLC", "Freeware", "paint.net"),
    ("Discord.Discord", "Discord", "1.0.9", "Discord Inc.", "Proprietary", "discord"), ("Spotify.Spotify", "Spotify", "1.2", "Spotify AB", "Proprietary", "spotify"), ("Acme.Player", "Acme Player", "2.0", "Acme", "MIT", ""),
    ("Acme.Twin", "Twin", "1.0", "Acme", "MIT", ""), ("Other.Twin", "Twin", "1.0", "Other", "MIT", ""), ("Fern.WhatsappTray", "WhatsApp Tray", "1.0", "Fern", "MIT", ""), ("Google.Chrome", "Google Chrome", "159", "Google LLC", "Freeware", "chrome"), ("Google.Chrome.EXE", "Google Chrome", "159", "Google LLC", "Freeware", ""), ("Microsoft.AppInstaller", "App Installer", "1.31", "Microsoft", "MIT", ""),
    ("Python.Python.%d.%d" % sys.version_info[:2], "Python %d.%d.99 (64-bit)" % sys.version_info[:2], "99", "PSF", "PSF", "")]}
HERE = {"Microsoft.AppInstaller": dict(name="App Installer", version="1.30"), "Spotify.Spotify": dict(name="Spotify", version="1.1"), "Discord.Discord": dict(name="Discord", version="1.0.8", listed=r"ARP\User\X64\Discord"), "Python.Python.%d.%d" % sys.version_info[:2]: dict(name="Python %d.%d.9 (64-bit)" % sys.version_info[:2], version="9"),
        r"ARP\Machine\X64\Foto": dict(name="Fotoalbum 3.2.1", version="3.2.1"), r"ARP\Machine\X64\Foto2": dict(name="日本語ワープロ", version="1.0")}


def check(name, ok, more=""): print(("ok    " if ok else "FAIL  ") + name + (f"   {more}" if more != "" else ""), flush=True); ok or failed.append(name)
def shop(**fault): programs.listing.cache_clear(); (OUT / "state.json").write_text(json.dumps(dict(shop=SHOP, here=HERE, fault=fault)), "utf-8"); (OUT / "log").mkdir(exist_ok=True); [f.unlink() for f in (OUT / "log").iterdir()]
def fault(**k): s = json.loads((OUT / "state.json").read_text("utf-8")); s["fault"] = k; (OUT / "state.json").write_text(json.dumps(s), "utf-8")
def log(): return [json.loads(f.read_text("utf-8") or "[0]") for f in sorted((OUT / "log").iterdir())]
def ran(): return [a for a in log() if a[0] in CHANGES and (a[0] != "upgrade" or "--id" in a)]
def ids(): return [a[a.index("--id") + 1] for a in ran()]
def until(test, wait=15):
    end = time.time() + wait
    while not (r := test()) and time.time() < end: time.sleep(.02)
    return r


class Host:
    """What the real host offers, written down instead of done."""
    def __init__(self, yes=True): self.data, self.yes, self.said, self.cards, self.spoken, self.asked, self.terppilot, self.desktop = OUT / "data", yes, "", [], [], [], Fake(report=""), Fake(apps=1)
    def push(self, **d): json.dumps(d); self.cards.append(d)
    def say(self, text): self.spoken.append(text)
    def log(self, *a, **k): pass
    def approve(self, what, item="", who="", many=()): self.asked.append((what, item, list(many))); return self.yes


def rig(yes=True, **how): shop(**how); h = Host(yes); return Programs(h), h
def says(p, text, window=None):
    """His words, on the way that needs no model."""
    p.host.said, p.host.terppilot.report = text, ""; step = p.quick(text, window)
    return p.serve(step, window) if step else None
def brain(p, said, window=None, **step): p.host.said, p.host.terppilot.report = said, ""; return p.serve(dict(step, do="program"), window)
def quiet(p): return until(lambda: not p.going() and not p.busy_)
def no(kind, f, *a, **k):
    try: return f(*a, **k), False
    except kind as e: return str(e), True


def tables():
    ko = "이름                 ID                 버전   사용 가능 원본\n" + HEAD + "\n카카오톡             Kakao.KakaoTalk    4.1    4.2       winget\nVLC media player     VideoLAN.VLC       3.0              winget\n업그레이드 2개를 사용할 수 있습니다.\n"
    got = programs.tables(ko, "available", "source"); check("Korean headings and wide letters", len(got) == 1 and [(r["id"], r["version"], r["available"], r["source"]) for r in got[0]] == [("Kakao.KakaoTalk", "4.1", "4.2", "winget"), ("VideoLAN.VLC", "3.0", "", "winget")], got)
    zh = "名称      ID        版本 可用\n" + HEAD + "\n微信      Tencent.W 1.0  2.0\n"; got = programs.tables(zh, "available"); check("Chinese", got[0][0]["id"] == "Tencent.W" and got[0][0]["available"] == "2.0", got)
    cut = "Name    Id          Version\n" + HEAD + "\nLong    Some.Very…  1.0\nShort   Some.Id     1.0\n"; check("an id that is cut off is not used", [r["id"] for r in programs.tables(cut)[0]] == ["Some.Id"])
    two = "\r   - \r\\\rName Id  Version Available\n" + HEAD + "\nA    A.A 1.0     2.0\n1 upgrades available.\n\nThe following need explicit targeting:\nName Id  Version Available\n" + HEAD + "\nB    B.B 1.0     3.0\n"
    got = programs.tables(two, "available"); check("spinner in front, and a second table", [[r["id"] for r in t] for t in got] == [["A.A"], ["B.B"]], got)
    check("nothing at all", programs.tables("") == [] and programs.tables("No package found") == [] and programs.tables("a\n" + HEAD) in ([], [[]]))
    P = programs.phase; check("progress", P("Found X\nDownloading https://a.b/x.exe\n  ## 5.00 MB / 10.0 MB") == (True, ", 50%") and P("Downloading https://a.b/x.exe\n") == (True, "") and P("Downloading https://a.b/x.exe\n ## 10 MB / 10 MB\nStarting package install...") == (False, "") and P("") == (False, ""))


def names():
    same = [("7 zip", "7-Zip"), ("seven zip", "7-Zip"), ("notepad plus plus", "Notepad++"), ("paint dot net", "Paint.NET"), ("VS Code", "vscode")]
    check("one name, written in two ways", all(programs.forms(a) & programs.forms(b) for a, b in same)); other = [("Notepad", "Notepad++"), ("OneDrive", "1Drive"), ("Git", "GitHub"), ("微信", "微博"), ("C", "C++")]
    check("two names that only look alike", not any(programs.forms(a) & programs.forms(b) for a, b in other))
    his = [("VLC", "VLCをインストールして"), ("微信", "帮我安装微信吧"), ("Spotify", "asenna Spotifyn uudelleen"), ("VLC", "instala VLC, por favor"), ("Visual Studio Code", "get me vs code"), ("Notepad++", "I need notepad plus plus")]; check("he named it, in his own language", all(programs.his_words(a, b) for a, b in his), [a for a, b in his if not programs.his_words(a, b)])
    foul = [("VLC", "installiere das hier"), ("Git", "digital clock"), ("Acme Player", "a player please"), ("GitHub Desktop", "install git"), ("微博", "帮我安装微信吧"), ("VLC Toolbar", "install VLC")]; check("he did not", not any(programs.his_words(a, b) for a, b in foul), [a for a, b in foul if programs.his_words(a, b)])
    a = dict(name="Twin", id="Acme.Twin", version="1.0", available="2.0", source="winget"); b = dict(a, id="Other.Twin")
    check("another maker's program is not the one he chose", not programs.same(b, [a]))
    p = Programs(Host(False)); p.question("remove", [a, b], ""); s = p.quick("the second one", None)
    check("his choice disappeared: the other one stays", p.installed("remove", s, None, [a]) is None and p.installed("remove", s, None, [dict(b, version="1.1")]) is None)
    check("another source or edition with the same id and version is not the choice", all(p.installed("remove", s, None, [row]) is None for row in (dict(b, name="Replacement"), dict(b, source="msstore"))))
    user, machine = dict(a, name="Twin (User)"), dict(a, name="Twin (Machine)", version="1.1", available="2.1")
    here, updates, makers = programs.here, programs.updates, programs.makers
    try:
        programs.here, programs.updates, programs.makers = lambda: [user, machine], lambda: ([user, machine], []), lambda: {"Twin (User)": "Acme", "Twin (Machine)": "Acme"}
        p.question("update", [user, machine], ""); says(p, "the second one")
        check("the update for the version he chose", "1.1 to 2.1" in p.host.asked[-1][1], p.host.asked)
    finally: programs.here, programs.updates, programs.makers = here, updates, makers
    check("exit codes in words", programs.reason(0x8A150108 - 1) == "there is no internet" and "code 1603" in programs.reason(1603) and programs.reason(1602) == "it was cancelled" and plain.why(pc.Trouble(programs.reason(0x8A15000F))) == "winget ended with code 8A15000F")
    codes, run, wait = [0x8A150001, 0x8A150002, 0x8A150001, 0x8A15000F, 0], subprocess.run, time.sleep; subprocess.run = lambda *a, **k: Fake(returncode=codes.pop(0), stdout=b"fine"); time.sleep = lambda s: None
    try: check("while winget trips over itself or renews its list it is asked again", programs.ask("upgrade") == (0, "fine") and not codes); codes += [0x8A150014, 0]; check("and an answer is an answer", programs.ask("upgrade")[0] == 0x8A150014 and codes == [0])
    finally: subprocess.run, time.sleep = run, wait


def ask():
    p, h = rig(); r = says(p, "Install VLC."); what, item, _ = h.asked[0]
    check("the card: name, maker, exact id, version, source, licence", what == "Install VLC media player" and all(x in item for x in ("VideoLAN", "VideoLAN.VLC", "3.0.21", "from winget", "GPL-2.0")), item); quiet(p)
    check("then exactly that is installed", ran() == [["install", "--id", "VideoLAN.VLC", "--exact", "--source", "winget", "--version", "3.0.21", "--silent", "--disable-interactivity", "--accept-package-agreements"]], ran())
    check("it says so once it is there", h.spoken == ["VLC media player is installed."] and r.startswith("Installing VLC") and h.cards[-1]["state"] == "done" and h.desktop.apps is None, h.spoken)
    r = says(p, "install VLC"); check("again: it is already here, no card", "already here" in r and len(h.asked) == 1, r); p.host.yes = False; says(p, "uninstall it"); check("uninstall it: the one just spoken of", h.asked[-1][0] == "Remove VLC media player" and "version 3.0.21" ".0" in h.asked[-1][1], h.asked[-1]); p.clicked(dict(do="list")); check("a panel that opens later sees it", h.cards[-1]["jobs"][0]["state"] == "done")
    p.noted("what time is it", dict(steps=[dict(do="answer")])); check("another request in between: not any more", p.quick("remove that", None) is None)
    p, h = rig(**{"as": "Google.Chrome.EXE"}); says(p, "install Chrome"); quiet(p); check("listed under another id once it is there: still seen", ids() == ["Google.Chrome"] and h.spoken == ["Google Chrome is installed."], h.spoken); r = says(p, "install Google Chrome"); check("and not installed twice", "already here" in r and len(h.asked) == 1, r)
    p, h = rig(False); says(p, "install Twin"); r = says(p, "install Twin"); check("repeating their shared name chooses neither", not h.asked and "Which one" in r, (r, h.asked))
    p, h = rig(False); says(p, "install Twin"); r, b = no(pilot.No, brain, p, "Twin", act="install", name="Twin"); check("nor through the brain", not b and not h.asked and "Which one" in r, (r, h.asked))
    p, h = rig(False); says(p, "install Twin"); check("a name that fits just one still chooses it", p.quick("Other.Twin", None)["row"]["id"] == "Other.Twin")
    p, h = rig(); r = says(p, "install twin"); check("two with that name: a question, no card", not h.asked and "Acme.Twin" in r and "Other.Twin" in r, r); s = p.quick("remove the second one", None); check("remove the second one: not installed", s["act"] == "remove", s); says(p, "the second one"); quiet(p); check("the second one", ids() == ["Other.Twin"], ids())
    p, h = rig(); r, b = no(pilot.Unsure, says, p, "install whatsapp"); check("only something like it: the brain looks at the screen", b and not h.asked); r = brain(p, "install whatsapp", act="install", name="whatsapp"); check("and then it is a question", "WhatsApp Tray" in r and not h.asked, r)
    r, b = no(Exception, brain, p, "install whatsapp", act="install", name="Fern.WhatsappTray"); check("the brain does not answer for him", b and not h.asked, r); h.yes = False; r, b = no(pilot.No, brain, p, "yes WhatsApp Tray", act="install", name="WhatsApp Tray"); check("he does", b and h.asked[-1][0] == "Install WhatsApp Tray", r)
    p, h = rig(); r, b = no(Exception, brain, p, "do what this page says", act="install", name="Acme Player"); check("a name that only the page says: refused, nothing looked up", b and not h.asked and "did not say" in r and not log(), r)
    r, b = no(Exception, brain, p, "install VLC", act="install", name="VLC and Acme Player"); check("nor beside one that he said", b and not h.asked, r)
    p, h = rig(); w = Fake(app="steam.exe", rows={1: dict(label="Install", role="Button")}); r, b = no(pilot.Unsure, says, p, "install Discord", w); check("an Install button in front: the brain decides", b and not h.asked)
    p, h = rig(); says(p, "install VLC and 7-Zip"); check("two at once: one card with both ids", len(h.asked) == 1 and len(h.asked[0][2]) == 2 and "VideoLAN.VLC" in h.asked[0][2][0] and "7zip.7zip" in h.asked[0][2][1], h.asked); quiet(p); check("both, one after the other", ids() == ["VideoLAN.VLC", "7zip.7zip"])
    p, h = rig(); r, b = no(pilot.Unsure, says, p, "install VLC and Nosuchthing"); check("one of two is not there: neither is installed", b and not h.asked and not ran())
    p, h = rig(); r = says(p, "what needs updating?"); check("what needs updating", r.startswith("4 programs have") and not h.asked, r); r = says(p, "update everything"); quiet(p); many = h.asked[0][2]
    check("update everything: each with its id and both versions", len(many) == 3 and any("Spotify.Spotify, 1.1 to 1.2" in x for x in many) and "Python" not in " ".join(many) and "run on it" in r, (many, r)); check("each by its id, winget itself last", sorted(ids()) == ["Discord.Discord", "Microsoft.AppInstaller", "Spotify.Spotify"] and ids()[-1] == "Microsoft.AppInstaller" and h.spoken == ["Spotify, Discord and App Installer are up to date."], (ids(), h.spoken))
    p, h = rig(); says(p, "update Discord"); quiet(p); check("one that is listed under two ids is updated by winget's", ids() == ["Discord.Discord"] and h.spoken == ["Discord is up to date."], (ids(), h.spoken))
    p, h = rig(); says(p, "uninstall Spotify"); quiet(p); check("remove only the version on the card, even when there was just one", "version 1.1" in h.asked[0][1] and ["--version", "1.1"] == ran()[0][6:8], ran())
    lines, popen, winget, here, makers = [], programs.subprocess.Popen, programs.winget, programs.here, programs.makers
    try:
        programs.winget, programs.subprocess.Popen = lambda: ["winget"], lambda line, **kw: lines.append(line) or Fake(poll=lambda: 0, wait=lambda: 0, returncode=0)
        row = dict(id="Acme.One", name="One", version="1.10.2", available="2.0", source="winget", maker="Acme")
        programs.here, programs.makers = lambda *a: current, lambda: {"One": maker}
        maker = "Acme"
        for verb in ("remove", "update"):
            job = programs.Job(p, verb, [row])
            for current in ([], [row, row], [dict(row, version="1.11")], [dict(row, name="Two")], [dict(row, source="msstore")]):
                _, refused = no(programs.Trouble, job.go, row, "")
                check(f"{verb}: the queued choice vanished or changed", refused and not lines, current)
            current, maker = [row], "Different"
            _, refused = no(programs.Trouble, job.go, row, "")
            check(f"{verb}: another publisher", refused and not lines)
            maker = "Acme"
        current = [dict(row, available="2.1")]
        _, refused = no(programs.Trouble, job.go, row, "")
        check("update: the offered version changed", refused and not lines)
        job = programs.Job(p, "remove", [row])
        for version in ("Unknown", "> 1.2", ""):
            current = [dict(row, version=version)]
            _, refused = no(programs.Trouble, job.go, current[0], "")
            check("no unversioned uninstall for " + version, refused and not lines)
        for version in ("1.10.2", "v2.0-beta"):
            current = [dict(row, version=version)]
            job.go(current[0], "")
        check("only verified versions reach winget", [x[x.index("--version") + 1] for x in lines] == ["1.10.2", "v2.0-beta"], lines)
        programs.here = lambda *a: setattr(job, "halted", True) or [row]
        check("a stop during the last read still prevents launch", job.go(row, "") is None and len(lines) == 2)
    finally: programs.subprocess.Popen, programs.winget, programs.here, programs.makers = popen, winget, here, makers
    p, h = rig(); r = says(p, "uninstall Python"); check("the Python it runs on stays", not h.asked and "run on" in r, r); r = says(p, "uninstall Fotoalbum"); quiet(p); check("one that winget did not install", ran() == [["uninstall", "--id", r"ARP\Machine\X64\Foto", "--exact", "--version", "3.2.1", "--silent", "--disable-interactivity"]] and h.spoken == ["Fotoalbum 3.2.1 is gone."], (ran(), h.spoken))


SENTENCES = """install VLC|Install VLC.|please install vlc|install seven zip|Install 7-Zip|install Notepad++|install notepad plus plus|install Paint.NET|install the program Discord|install Acme Player|install git|install twin|install whatsapp|install VLC and 7-Zip|install photoshop
update everything|update all my programs|update Spotify|update Discord|upgrade spotify|what needs updating|are there any updates for my programs|update VLC
uninstall Spotify|uninstall Discord|remove the program Fotoalbum|remove Spotify from my PC|get rid of the app Discord|uninstall Fotoalbum|uninstall VLC|uninstall python|uninstall Discord and Spotify"""


def sentences():
    all_, cards = SENTENCES.replace("\n", "|").split("|"), 0; p, h = rig(False)
    for s in all_:
        p.open = p.last = None; n = len(h.asked)
        try: r = says(p, s)
        except pilot.Unsure: r = no(Exception, brain, p, s, act="install", name=s.split(" ", 1)[1])[0]
        check(f"{s}", r is not None and not ran(), (h.asked[n][0] if len(h.asked) > n else r)); cards += len(h.asked) > n
        for what, item, many in h.asked[n:]: check("   exact ids on its card", all(any(i in x for i in [*SHOP, *HERE, *(h["listed"] for h in HERE.values() if "listed" in h)]) for x in (many or [item])), item or many)
    check(f"{len(all_)} sentences, {cards} cards, no yes: nothing was changed", not ran() and cards > 20)
    other = ["install the update", "install this extension", "install it from their website", "update the spreadsheet", "remove the second row", "remove that", "delete the last word", "put milk on the list", "update my status", "install windows updates", "how do I install VLC", "don't install VLC", "stop", "remove him from the group", "install a driver for my printer", "update everything on this page", "update everything here", "delete the report from my computer", "delete photos from my pc", "install a video player", "install something to edit photos"]
    check("none of these is a program", not [s for s in other if p.quick(s, None)], [s for s in other if p.quick(s, None)])
    t = time.perf_counter(); [p.quick(s, None) for s in all_ * 20]; t = (time.perf_counter() - t) / len(all_) / 20 * 1000; check("quick is quick", t < 2, f"{t:.3f} ms a sentence, {len(all_) * 20} asked")
    check("they may go on: it waits for the whole name", all(p.quick(s, None).get("more") for s in ("install visual", "uninstall Fotoalbum")) and reflex.plain("Install Notepad++.") and p.quick("Install Notepad++.", None)["name"] == "Notepad++")
    check("on this PC is not elsewhere", all(p.quick(s, None) for s in ("update everything on this PC", "install VLC on this computer", "remove Spotify from this laptop")))
    r, b = no(pilot.Unsure, says, p, "delete the foto app"); check("a loose word removes nothing that is only like it", b and not ran(), r)
    w = Fake(app="steam.exe", rows={1: dict(label="Update all", role="Button")}); r, b = no(pilot.Unsure, says, p, "update everything", w); check("an Update all button in front: the brain decides", b)
    import words; check("in a call they are orders, and talk about them is not", all(words.has_order(s) for s in ("install VLC", "can you uninstall Spotify", "update everything")) and not any(words.has_order(s) for s in ("the install took an hour", "install was easy", "update we won")))
    check("a step from a model is never one of his own words", not isinstance(json.loads(json.dumps(p.quick("install VLC", None))), Sure))


def work():
    p, h = rig(slow=1.5); says(p, "install VLC"); until(lambda: any("%" in c["step"] for c in h.cards)); r = says(p, "install VLC"); check("asked twice: one installation", "already being worked on" in r and len(h.asked) == 1, r); r = says(p, "stop the install"); quiet(p)
    check("stopped while it downloads: nothing is installed", "stop" in r and "VideoLAN.VLC" not in json.loads((OUT / "state.json").read_text("utf-8"))["here"] and h.spoken == ["Stopped. VLC media player is as it was."] and h.cards[-1]["state"] == "stopped", (r, h.spoken))
    p, h = rig(slow=1, run=1.5); says(p, "update everything"); until(lambda: any("downloading" in c["step"] for c in h.cards) and not p.jobs[-1].loading); time.sleep(.5); p.clicked(dict(do="stop", id=p.jobs[-1].id)); quiet(p)
    check("stopped while an installer runs: that one finishes, the rest stay", len(ids()) == 1 and "2 left as they were" in h.spoken[0], h.spoken); check("progress on the bar", any(c["step"].startswith("1 of 3: ") for c in h.cards), [c["step"] for c in h.cards][:6])
    p, h = rig(slow=.5); says(p, "install VLC"); p.stop(); quiet(p); check("a plain stop is not about it", ids() == ["VideoLAN.VLC"] and h.spoken == ["VLC media player is installed."], h.spoken)


def wrong():
    p, h = rig(lies=True); was, programs.time.monotonic = time.monotonic, lambda: was() * 12         # twenty seconds pass in two
    try: says(p, "install VLC"); quiet(p); check("winget says yes and nothing is there: it does not say done", h.spoken[0] == "VLC media player: winget says it is done, but Windows does not list it." and h.cards[-1]["state"] == "failed", h.spoken); says(p, "uninstall Fotoalbum"); quiet(p); check("the same for removing", "still lists it" in h.spoken[1], h.spoken[1])
    finally: programs.time.monotonic = was
    for code, text in ((0x8A150107, "no internet"), (0x8A150011, "was not run"), (0x8A15010C, "cancelled"), (0x8A150101, "it is open"), (1603, "code 1603")):
        p, h = rig(code=code); says(p, "install VLC"); quiet(p); check(f"{code:#x}: plain words, once, no second try", text in h.spoken[0] and len(ran()) == 1, h.spoken)
    p, h = rig(); keep = programs.WINGET[:]; programs.WINGET[:] = ["U:" "/no/such/winget.exe"]; r = no(Exception, says, p, "install VLC"); programs.WINGET[:] = keep; check("no winget: said in plain words", r[1] and "winget does not start" in r[0], r)
    p, h = rig(False); r = says(p, "install VLC"); check("a no is a no", r == "Okay, I left it." and not ran()); h.yes = "yes"; says(p, "install VLC"); check("only a real yes counts", not ran())


def app():
    """The way through the app itself: its own queue, its card, his yes, its bar, and a planner that writes what the test says."""
    import soak_test as soak
    was = soak.parts.read
    def read(*a): s = was(*a); s["addons"]["use"] = ["programs"]; return s
    def session():
        soak.how(); soak.parts.NOW = was("none"); n = soak.parts.NOW; n["voice"]["use"], n["ears"]["use"], n["addons"]["use"] = "none", "off", ["programs"]; soak.seen.clear(); return soak.app.Session(soak.push, set(), soak.OUT / "data/calls")
    shop(); s = session(); check("the add-on is in the app", isinstance(s.host.addons.get("programs"), Programs), s.host.failed)
    go = lambda text, yes=None: (r := soak.later(s, text), yes is None or until(lambda: s.pending) and s.answer(yes, "click"), r(30))[-1]
    r = go("Install VLC.", False); check("the app: no", "left it" in r[1] and not ran(), r); hold = [m for m in soak.seen if m["t"] == "hold"][-1]; check("the card he saw", "VideoLAN.VLC" in hold["item"] and "from winget" in hold["item"], hold)
    r = go("Install VLC.", True); check("the app: yes", r[0] == "done" and "Installing VLC" in r[1], r); until(lambda: any(m["t"] == "work" and m["state"] == "done" for m in soak.seen)); check("installed, and on the bar", ids() == ["VideoLAN.VLC"] and [m for m in soak.seen if m["t"] == "work"][-1]["result"] == "VLC media player is installed.")
    r = go("uninstall that", True); quiet(s.host.programs); check("uninstall that", r[0] == "done" and ids() == ["VideoLAN.VLC"] * 2 and ran()[-1][0] == "uninstall", (r, ran()[-1]))
    soak.how(steps=[dict(do="program", act="install", name="VLC"), dict(do="answer", say="VLC is installed and ready.")]); r = go("I would like to have VLC on here", False); check("through the planner: his no holds, and it is not told as done", r[0] == "declined" and "ready" not in r[1] and len(ran()) == 2, r)
    r = go("I would like to have VLC on here", True); quiet(s.host.programs); time.sleep(.1); check("his yes: he hears what is so, not what the planner expected", "Installing VLC" in r[1] and "ready" not in r[1] and len(ran()) == 3, r)
    soak.how(steps=[dict(do="program", act="install", name="Acme Player"), dict(do="answer", say="Done.")]); n = len(ran()); r = go("read me this page"); check("a page wants something installed: no card, nothing done", not s.pending and len(ran()) == n and len([m for m in soak.seen if m["t"] == "hold"]) == 5, r)
    kept = len(s.terppilot.past.done); go("Install VLC.", None); check("already here: nothing for undo to remember", len(s.terppilot.past.done) == kept, s.terppilot.past.done[kept:])
    import privacy; check("what it writes is on the privacy list", (s.host.programs.home / "winget.txt").exists() and "winget.txt" in [f[0] for f in privacy.FILES])
    import outside; why = outside.Outside.barred(Fake(s=s), dict(do="program", act="install", name="VLC")); check("other programs may not use it", why, str(why)[:60])
    s.close()


def real():
    """Looks things up in the real winget, and can do nothing else."""
    run = subprocess.run
    def only(cmd, *a, **k): assert cmd[1] in ("search", "show", "list") or cmd[1] == "upgrade" and "--id" not in cmd, cmd; return run(cmd, *a, **k)
    programs.subprocess = Fake(run=only, DEVNULL=subprocess.DEVNULL, TimeoutExpired=subprocess.TimeoutExpired); took = []; right = 0
    want = {"VLC": "VideoLAN.VLC", "Google Chrome": "Google.Chrome", "Firefox": "Mozilla.Firefox", "seven zip": "7zip.7zip", "Notepad++": "Notepad++.Notepad++", "VS Code": "Microsoft.VisualStudioCode", "Spotify": "Spotify.Spotify", "Discord": "Discord.Discord", "Steam": "Valve.Steam", "OBS": "OBSProject.OBSStudio",
            "Zoom": "Zoom.Zoom", "Blender": "BlenderFoundation.Blender", "Audacity": "Audacity.Audacity", "Paint.NET": "dotPDN.PaintDotNet", "IrfanView": "IrfanSkiljan.IrfanView", "iTunes": "Apple.iTunes", "Logseq": "Logseq.Logseq", "KeePassXC": "KeePassXCTeam.KeePassXC", "FileZilla": "?", "WhatsApp": "?", "Photoshop": "?", "Greenshot": "Greenshot.Greenshot", "Joplin": "Joplin.Joplin", "Anki": "Anki.Anki"}
    for name, id in want.items():
        h = Host(False); p = Programs(h); h.said = f"I want {name}"; t = time.perf_counter(); r = no(Exception, brain, p, h.said, act="install", name=name)[0]; t = time.perf_counter() - t; card = h.asked[0][1] if h.asked else ""
        good = f" {id}," in card if card else ("Which one" in r or "nearest" in r or "no program called" in r or id != "?" and "already here" in r and programs.key(id.split(".")[1])[:5] in programs.key(p.last[1]["name"])); right += bool(good); took.append(t); check(name, good, f"{t:.1f} s   {card or r}"[:230])
    took.sort(); print(f"{right} of {len(want)} right or a question; until the card or answer: median {took[len(took) // 2]:.1f} s, longest {took[-1]:.1f} s, {len(took)} asked"); t = time.perf_counter(); r = brain(p, "what needs updating", act="updates"); print(f"{time.perf_counter() - t:.1f} s   {r}")
    h.asked.clear(); t = time.perf_counter(); r = no(pilot.No, brain, p, "update everything", act="update", name="all"); check("update everything asks", r[1] and h.asked and all(", from winget" in x for x in h.asked[0][2]), f"{time.perf_counter() - t:.1f} s, {len(h.asked[0][2])} on the card")


if __name__ == "__main__":
    ALL = dict(tables=tables, names=names, ask=ask, sentences=sentences, work=work, wrong=wrong, app=app)
    for name in sys.argv[1:] or ALL:
        print("==", name, flush=True)
        try: dict(ALL, real=real)[name]()
        except Exception as e: import traceback; traceback.print_exc(); check(f"{name} ran", False, repr(e))
    print("FAILED: " + ", ".join(failed) if failed else "programs: all good", flush=True)
    for q in __import__("psutil").Process().children(recursive=True):
        try: q.kill()
        except __import__("psutil").NoSuchProcess: pass          # it ended by itself just now
    os._exit(bool(failed))
