"""Opening an app by name on PCs that are not ours: other languages, other lists, slow starts. Nothing is started: a made-up Start menu and made-up windows.
    python lab/openapp_test.py"""
import sys
from pathlib import Path
from types import SimpleNamespace as NS
TOP = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(TOP / "src"), str(TOP)]
import desktop, envelope, native
from pilot import Stop
failed = []


def check(name, ok, more=""):
    print(("ok    " if ok else "FAIL  ") + name + (f"   {more}" if more != "" else ""), flush=True); ok or failed.append(name)


STORE = "shell:appsFolder\\"
def exe(name, path, rest=""): return dict(name=name, bundle_id=path, launch_path=f'"{path}" {rest}' if rest else path)
def store(name, family, id="App"): return dict(name=name, bundle_id=family, launch_path=f"{STORE}{family}!{id}")
def win(n, app, title, how=""): return dict(window_id=n, pid=n, app_name=app, title=title, how=how)
BASE = [exe("Google Chrome", r"C:\Program Files\Google\Chrome\Application\chrome.exe"), exe("Registry Editor", r"C:\Windows\regedit.exe"), exe("Steam", r"C:\Program Files (x86)\Steam\steam.exe")]


class PC:
    """apps: the Start menu. then: what is on the screen after so many seconds from the start of an app."""
    def __init__(self, apps, open_=(), then=(), later=None, gone=()):
        self.lists, self.open, self.then, self.now, self.begun, self.started, self.asked = [BASE + list(apps)] + ([BASE + list(later)] if later else []), list(open_), list(then), 0.0, None, [], 0
        self.gone = gone
        D = self.D = desktop.Desktop.__new__(desktop.Desktop)
        D.gone, D.mine, D.listed, D.starting = 77, lambda pid: False, (None, None, 0), lambda since: False         # a window he went to, as in the running program
        D.apps, D.front, D.only, D.windows, D.front_of, D.hands = None, None, None, self.windows, self.front, NS(call=self.call)

    def call(self, tool):
        self.asked += 1; return dict(ok=True, data=dict(apps=self.lists[min(self.asked, len(self.lists)) - 1]))
    def windows(self, age=2): return self.open + [x for a, b, x in self.then if self.begun is not None and a <= self.now - self.begun < b]
    def front(self, x):
        if x["how"] == "vanishes": self.then = [t for t in self.then if t[2] is not x]; raise Stop("Windows kept another window in front of it")
        return x["window_id"]
    def launch(self, path):
        if path in self.gone: raise OSError("that program is not on this PC any more")
        self.started.append(path); self.begun = self.now
    def sleep(self, s): self.now += s

    def says(self, name, preview=None):
        """The number of the window that came up, or why none did."""
        real = {k: getattr(native, k, None) for k in ("launch", "titles", "passing", "shape", "u")}, desktop.time
        native.launch, native.titles, native.u = self.launch, lambda: [(x["window_id"], 1, x["title"]) for x in self.windows()], NS(IsWindow=lambda h: any(x["window_id"] == (getattr(h, "value", h) or 0) for x in self.windows()), GetForegroundWindow=lambda: 0)
        native.shape = lambda h: (0, 0, 800, 600, False, False)
        native.passing = lambda h, title="": "says so" if native.LATE.search(title) else next(x["how"] for x in self.windows() if x["window_id"] == h) if any(x["window_id"] == h and x["how"] == "looks so" for x in self.windows()) else ""
        desktop.time = NS(perf_counter=lambda: self.now, monotonic=lambda: self.now, time=lambda: self.now, sleep=self.sleep)
        try:
            if preview is None:
                return self.D.open(name)
            target = self.D.bind_app(name)
            preview()
            return self.D.open(name, target=target)
        except (Stop, OSError) as e:
            self.error = e
            return str(e)
        finally:
            for k, v in real[0].items(): setattr(native, k, v)
            desktop.time = real[1]


def opens(what, name, apps, path, window, **more):
    pc = PC(apps, then=[(1, 99, window)], **more); got = pc.says(name)
    check(what, got == window["window_id"] and pc.started == [path], (got, pc.started))


# ---- names
CALC, NOTE = "Microsoft.WindowsCalculator_8wekyb3d8bbwe", "Microsoft.WindowsNotepad_8wekyb3d8bbwe"
rechner, editor = store("Windows-Rechner", CALC), store("Windows-Editor", NOTE)
opens("Calculator on a German Windows is the Rechner", "Calculator", [rechner], f"{STORE}{CALC}!App", win(7, "ApplicationFrameHost.exe", "Rechner"))
opens("Rechner on an English one is the Calculator", "Rechner", [store("Windows Calculator", CALC)], f"{STORE}{CALC}!App", win(7, "ApplicationFrameHost.exe", "Calculator"))
opens("Notepad is the Editor there, and not Notepad++", "Notepad", [exe("Notepad++", r"C:\Program Files\Notepad++\notepad++.exe"), editor], f"{STORE}{NOTE}!App", win(7, "Notepad.exe", "Unbenannt \u2013 Editor"))
opens("Editor on an English one is Notepad, and never the Registry Editor", "Editor", [store("Windows Notepad", NOTE)], f"{STORE}{NOTE}!App", win(7, "Notepad.exe", "Untitled - Notepad"))
for name, title in (("\u0411\u043b\u043e\u043a\u043d\u043e\u0442", "\u0411\u0435\u0437 \u0438\u043c\u0435\u043d\u0438 \u2014 \u0411\u043b\u043e\u043a\u043d\u043e\u0442"), ("\u30e1\u30e2\u5e33", "\u7121\u984c - \u30e1\u30e2\u5e33"), ("\u5fae\u4fe1", "\u5fae\u4fe1")):
    others = [exe("\u041f\u0440\u043e\u0432\u043e\u0434\u043d\u0438\u043a", r"C:\a\other.exe"), exe("\u8a08\u7b97\u6a5f", r"C:\a\more.exe")]
    opens(f"a name in another script: {name}", name, [others[0], exe(name, r"C:\a\this one.exe"), others[1]], r"C:\a\this one.exe", win(7, "this one.exe", title))
opens("an accent he does not say", "Parametres", [store("Param\u00e8tres", "Vendor.Parametres_1")], f"{STORE}Vendor.Parametres_1!App", win(7, "x.exe", "Param\u00e8tres"))
shop = [exe("Adobe Photoshop 2024", r"C:\Adobe\24\Photoshop.exe"), exe("Adobe Photoshop 2025", r"C:\Adobe\25\Photoshop.exe"), exe("Adobe Photoshop Elements 2024", r"C:\Adobe\e\Elements.exe")]
opens("Photoshop is Adobe Photoshop, the newer one", "Photoshop", shop, r"C:\Adobe\25\Photoshop.exe", win(7, "Photoshop.exe", "Adobe Photoshop 2025"))
opens("the wrong year already open under the same program name", "Photoshop 2025", shop, r"C:\Adobe\25\Photoshop.exe", win(7, "Photoshop.exe", "Adobe Photoshop 2025"), open_=[win(4, "Photoshop.exe", "Adobe Photoshop 2024")])
studio = [exe("Visual Studio Code", r"C:\VS\Code.exe"), exe("Visual Studio 2022", r"C:\VS\devenv.exe")]
opens("Visual Studio is not Visual Studio Code", "Visual Studio", studio, r"C:\VS\devenv.exe", win(7, "devenv.exe", "Microsoft Visual Studio"))
opens("VS Code is", "VS Code", studio, r"C:\VS\Code.exe", win(7, "Code.exe", "Welcome - Visual Studio Code"))
opens("a window layout names it by its program", "Devenv", studio, r"C:\VS\devenv.exe", win(7, "devenv.exe", "Microsoft Visual Studio"))
opens("a small slip of the ear is still understood", "power point", [exe("PowerPoint", r"C:\o\POWERPNT.EXE")], r"C:\o\POWERPNT.EXE", win(7, "POWERPNT.EXE", "PowerPoint"))

def none(what, name, apps):
    pc = PC(apps); got = pc.says(name); check(what, "no installed app is called" in str(got) and not pc.started, (got, pc.started))
none("a different Cyrillic vowel after a shared prefix", "Studio \u0412\u0441\u0451", [exe("Studio \u0412\u0441\u0435", r"C:\Test\Other.exe")])
none("do not guess a longer Japanese name", "\u30ab\u30e1\u30e9\u30a2\u30d7\u30ea", [exe("\u30ab\u30e1\u30e9\u30a2\u30d7\u30ea\u30ba", r"C:\Test\Other.exe")])
for request, neighbor in (("Studio 2.2", "Studio 2.3"), ("Studio 42", "Studio 142"),
                          ("Studio 2.2", "Studio 22"), ("Studio 2.12", "Studio 21.2"),
                          ("Studio 2.3", "Studio 3.2"), ("Studio 2.2", "Studio 2.2.1")):
    none("missing app version " + request, request, [exe(neighbor, r"C:\Test\Other.exe")])

def numbered_windows():
    import system
    match = system.System.match
    def test_numbered_windows():
        for request, sibling in (("Studio 2.2", "Studio 2.2.1"), ("Studio 42", "Studio 42.1"),
                                 ("Studio 2.2", "Studio 2.3"), ("Studio 42", "Studio 142"),
                                 ("Studio 2.2", "Studio 22"), ("Studio 2.12", "Studio 21.2")):
            neighbor = (1, 0, "decoy.exe", sibling)
            right = (2, 0, "right.exe", request + " - current")
            for rows, expected in (([neighbor], None), ([right, neighbor], right), ([neighbor, right], right)):
                assert match(NS(windows=lambda: rows), request) == expected
        for app, title, request in (("Editor", "Studio 3.2.2", "2.2"), ("Studio22", "Empty", "Studio 2.2"), ("Studio212", "Empty", "Studio 2.12"),
                                    ("Editor 42", "Draft", "Draft 42"), ("Editor 42", "Draft 42.1", "Draft 42")):
            assert match(NS(windows=lambda: [(1, 0, app, title)]), request) is None
    test_numbered_windows()
    for name, sibling in (("Studio 42", "Studio 42.1"), ("Studio 2.2", "Studio 2.2.1")):
        path = r"C:\Test\real.exe"
        fake = PC([exe(name, path)], then=[(1, 99, win(6, "decoy.exe", sibling)), (2, 99, win(7, "real.exe", name))])
        check("skip the earlier sibling " + sibling, fake.says(name) == 7 and fake.started == [path])
numbered_windows()

none("Teams is not here: Steam is not started for it", "Teams", [])
for edition in ("Calculator Plus", "Microsoft Word Pro", "Example Browser Beta", "Microsoft Word XL"):
    none("no fuzzy fallback for " + edition, edition, [exe(edition.rsplit(" ", 1)[0], r"C:\Test\Base.exe")])
opens("a named edition may have a vendor prefix", "Studio Pro", [exe("Acme Studio Pro", r"C:\Test\Studio.exe")],
      r"C:\Test\Studio.exe", win(7, "Studio.exe", "Acme Studio Pro"))
none("an uninstaller is not started for the name of its program", "Foo", [exe("Uninstall Foo", r"C:\Foo\unins000.exe")])
none("nor for an editor the Registry Editor", "Editor", [])
none("nor a way in from outside for Chrome's name in it", "Desktop Assistant", [exe("Chrome Remote Desktop Assistant", r"C:\c\crd.exe")])
opens("Foo with its uninstaller beside it", "Foo", [exe("Uninstall Foo", r"C:\Foo\unins000.exe"), exe("Foo Professional Edition", r"C:\Foo\foo.exe")], r"C:\Foo\foo.exe", win(7, "foo.exe", "Foo"))
D = PC([exe("Uninstall Foo", r"C:\Foo\unins000.exe"), rechner]).D
check("has() knows no Foo either, and a name in no letters is no app", not D.has("Foo") and not D.has("...") and D.has("Rechner"))
opens("the uninstaller by its whole name", "Uninstall Foo", [exe("Uninstall Foo", r"C:\Foo\unins000.exe")], r"C:\Foo\unins000.exe", win(7, "unins000.exe", "Foo Uninstall"))

# ---- the list
opens("an app he installed since the list was made", "VLC", [], r"C:\v\vlc.exe", win(7, "vlc.exe", "VLC media player"), later=[exe("VLC media player", r"C:\v\vlc.exe")])
opens("one that an update has moved", "Zoom", [exe("Zoom", r"C:\z\1\Zoom.exe")], r"C:\z\2\Zoom.exe", win(7, "Zoom.exe", "Zoom"), later=[exe("Zoom", r"C:\z\2\Zoom.exe")], gone=[r"C:\z\1\Zoom.exe"])
two = [exe("Zoom", r"C:\new\Zoom.exe"), exe("Zoom", r"C:\old\Zoom.exe")]
opens("two entries of one name: the first, which runs or is the newer", "Zoom", two, r"C:\new\Zoom.exe", win(7, "Zoom.exe", "Zoom"))

# A saved name or an approval is for one particular app. An ordinary launch above can follow an update.
def chosen(what, apps, later, *, before=(), after=(), gone=(), expected=None, name="Atlas", result=None, args=None):
    pc = PC(apps, open_=before, then=[(1, 99, result or win(7, "atlas.exe", "Atlas"))], gone=gone)
    pc.lists += [BASE + list(later)]
    brought, front = [], pc.D.front_of
    pc.D.front_of = lambda x: brought.append(x["window_id"]) or front(x)
    from unittest.mock import patch
    with patch.object(desktop.privacy, "file", lambda pid: r"C:\A\atlas.exe"), patch.object(desktop, "arguments", args or (lambda pid: [])):
        got = pc.says(name, lambda: setattr(pc, "open", list(after)))
    want = expected or ([], [])
    ok = got == want[1][0] if want[1] else isinstance(got, str) and (want[0] or isinstance(pc.error, desktop.AppChanged))
    check(what, (pc.started, brought) == want and ok, (got, pc.started, brought))

a, b = exe("Atlas", r"C:\A\atlas.exe"), exe("Atlas", r"C:\B\atlas.exe")
same = ([a["launch_path"]], [7])
chosen("the confirmed app opens once", [a], [a], expected=same)
chosen("two shortcuts to the same command are one choice", [a, a.copy()], [a], expected=same)
chosen("a duplicate display name is not a choice", [a, b], [a, b])
chosen("a second app appeared during preview", [a], [b, a])
chosen("the chosen app was removed", [a], [])
chosen("a same-name replacement cannot take the approval", [a], [b], gone=[a["launch_path"]])
chosen("a cached command is not run after uninstall even if its path still works", [a], [b])
chosen("new arguments change the command", [a], [exe("Atlas", a["launch_path"], "--other")])
chosen("one Store family can have distinct launch IDs", [store("Atlas", "Atlas_1", "A")], [store("Atlas", "Atlas_1", "B")])
chosen("a near name is not a replacement", [exe("Atlax", r"C:\X\atlax.exe")], [exe("Atlax", r"C:\X\atlax.exe")])
other = win(8, "other.exe", "Atlas")
chosen("another program cannot claim the name with a window title", [a], [a], after=[other], expected=same)
chosen("a new unrelated window with the right title is not proof", [a], [a], result=other, expected=([a["launch_path"]], []))
up = win(4, "atlas.exe", "Work - Atlas")
chosen("the same running window can be shown", [a], [a], before=[up], after=[up], expected=([], [4]))
chosen("another window cannot take its place", [a], [a], before=[up], after=[dict(up, window_id=6)])
chosen("the same handle in another process is not that window", [a], [a], before=[up], after=[dict(up, pid=6)])
chosen("two running copies require a choice", [a], [a], before=[up, dict(up, window_id=6)], after=[up])
chosen("no install or matching program, only a title", [], [], before=[other], after=[other])
profile = [exe("Atlas", a["launch_path"], "--profile-directory=" + p) for p in ("Work", "Home")]
chosen("different profiles do not collapse into one shortcut", profile, profile)
work, home = [a["launch_path"], "--profile-directory=Work"], [a["launch_path"], "--profile-directory=Home"]
only = profile[:1]
started = [only[0]["launch_path"]]
chosen("a Home window cannot stand for the Work shortcut", only, only, before=[up], after=[up],
       args=lambda pid: home if pid == 4 else work, expected=(started, [7]))
chosen("the matching Work window still comes forward", only, only, before=[up], after=[up], args=lambda pid: work, expected=([], [4]))
chosen("no profile information is not proof", only, only, expected=(started, []))
chosen("a new Home window cannot prove Work opened", only, only, args=lambda pid: home, expected=(started, []))
quoted = [exe("Atlas", a["launch_path"], '--user-data-dir="C:\\Test Data" --profile "Work Two"')]
chosen("quoted profile and user directory both count", quoted, quoted, before=[up], after=[up],
       args=lambda pid: [a["launch_path"], "--user-data-dir", r"C:\Test Data", "--profile=Work Two"], expected=([], [4]))
chosen("a different data directory is another profile", quoted, quoted, before=[up], after=[up],
       args=lambda pid: [a["launch_path"], "--user-data-dir", r"C:\Other", "--profile=Work Two"], expected=([quoted[0]["launch_path"]], []))
flagged = [exe("Atlas", a["launch_path"], "--disable-restart")]
chosen("other launcher flags don't require profile evidence", flagged, flagged, before=[up], after=[up], expected=([], [4]))
chosen("a unique short name can still bind", [dict(a, name="Atlas Studio")], [dict(a, name="Atlas Studio")], expected=same)
chosen("a short name needs a choice between editions", [dict(a, name="Atlas Studio"), dict(b, name="Atlas Writer")], [a])
chosen("a translated Store name still works", [rechner], [rechner], name="Calculator",
       result=win(7, "ApplicationFrameHost.exe", "Rechner"), expected=([rechner["launch_path"]], [7]))
chosen("the same executable name at another path is not the selected window", [b], [b], result=up, expected=([b["launch_path"]], []))
for why in ("stopped", "unreadable", "gone"):
    pc = PC([a], gone=[a["launch_path"]])
    pc.lists += [BASE + [a], BASE + [b]]
    def again(why=why, pc=pc):
        if why == "unreadable":
            pc.D.hands = NS(call=lambda tool: dict(ok=False, text="offline"))
        if why == "stopped":
            pc.D.quit = lambda: pc.asked > 1
    got = pc.says("Atlas", again)
    check("during the last inventory check: " + why, not pc.started and pc.asked <= 2 and
          (str(got).startswith("he said stop ") if why == "stopped" else isinstance(getattr(pc, "error", None), desktop.AppChanged)), (got, pc.started, pc.asked))
pc = PC([], then=[(1, 99, win(7, "explorer.exe", "Home"))]); got = pc.says("File Explorer")
check("File Explorer, which is in no list", got == 7 and pc.started and pc.started[0].endswith("explorer.exe"), (got, pc.started))

# ---- its window
MS = "Microsoft.Windows.Photos_8wekyb3d8bbwe"
opens("Microsoft Photos calls its window Photos", "Microsoft Photos", [store("Microsoft Photos", MS)], f"{STORE}{MS}!App", win(7, "ApplicationFrameHost.exe", "Photos"))
opens("a window that only its program tells", "Windows Terminal Classic", [exe("Windows Terminal Classic", r"C:\t\wtc.exe")], r"C:\t\wtc.exe", win(7, "wtc.exe", "~"))
pc = PC(shop, open_=[win(3, "Photoshop.exe", "cat.psd @ 100% (RGB/8)")]); got = pc.says("Adobe Photoshop")
check("one that is open under another title comes to the front, and is not started again", got == 3 and not pc.started, (got, pc.started))
pc = PC([rechner], open_=[win(3, "ApplicationFrameHost.exe", "Rechner")]); got = pc.says("Calculator"); check("so does the Rechner", got == 3 and not pc.started, (got, pc.started))
STEAM = r"C:\Program Files (x86)\Steam\steam.exe"
life, steam = exe("Half Life", STEAM, "-applaunch 70"), win(3, "steam.exe", "Friends List")
pc = PC([life], open_=[steam], then=[(1, 99, win(4, "steam.exe", "Launching")), (5, 99, win(7, "hl.exe", "Half-Life"))]); got = pc.says("Half Life")
check("a game that Steam starts is not the window of Steam, open or new", got == 7 and pc.started == [life["launch_path"]], (got, pc.started))
pc = PC([life], open_=[steam]); got = pc.says("Steam"); check("  and Steam itself comes to the front", got == 3 and not pc.started, (got, pc.started))
games = [exe("Red Game", r"C:\red\launcher.exe"), exe("Blue Game", r"C:\blue\launcher.exe")]
pc = PC(games, open_=[win(3, "launcher.exe", "Red Game")], then=[(1, 99, win(7, "launcher.exe", "Blue Game"))]); got = pc.says("Blue Game"); check("two programs that are both called launcher.exe are two", got == 7, (got, pc.started))
vlc = [exe("VLC media player", r"C:\v\vlc.exe"), exe("VLC media player reset preferences", r"C:\v\vlc.exe", "--reset-config vlc://quit")]
pc = PC(vlc, open_=[win(3, "vlc.exe", "song.mp3")]); got = pc.says("VLC media player"); check("an entry that resets VLC takes no window from VLC", got == 3 and not pc.started, (got, pc.started))
DISCORD = exe("Discord", r"C:\d\Update.exe", "--processStart Discord.exe")
updater, real = win(5, "Discord.exe", "Discord Updater"), win(7, "Discord.exe", "Friends - Discord")
pc = PC([DISCORD], then=[(1, 25, updater), (26, 99, real)]); got = pc.says("Discord"); check("Discord Updater is not Discord yet, however long it takes", got == 7, got)
pc = PC([DISCORD], open_=[updater], then=[(1, 99, real)]); got = pc.says("Discord"); check("nor when it was there already", got == 7, got)
splash = win(5, "Photoshop.exe", "Adobe Photoshop 2025", "looks so")
pc = PC(shop, then=[(1, 6, splash), (6.5, 99, win(7, "Photoshop.exe", "Adobe Photoshop 2025"))]); got = pc.says("Photoshop"); check("a picture while it starts is not the app", got == 7, got)
pc = PC(shop, then=[(1, 99, splash)]); got = pc.says("Photoshop"); check("  but when nothing else comes, that is it", got == 5, got)
pc = PC(shop, then=[(1, 9, win(5, "Photoshop.exe", "Adobe Photoshop 2025", "vanishes")), (2, 99, win(7, "Photoshop.exe", "Adobe Photoshop 2025"))]); got = pc.says("Photoshop"); check("one that goes away just then is not an error", got == 7, got)
pc = PC(shop, then=[(16, 99, win(7, "Photoshop.exe", "Adobe Photoshop 2025"))]); pc.D.starting = lambda since: True; got = pc.says("Photoshop"); check("a slow PC gets 20 seconds, while the app is at work", got == 7, got)
def stopped(pc, at):
    pc.D.quit = lambda: pc.now >= at
    fronts, front = [], pc.D.front_of; pc.D.front_of = lambda x: fronts.append(x) or front(x); return pc.says("Photoshop"), fronts
pc = PC(shop, then=[(1, 6, splash), (10, 99, win(7, "Photoshop.exe", "Adobe Photoshop 2025"))]); got, fronts = stopped(pc, 3); check("he says stop while it starts: that is heard at once, and its window does not come to the front", str(got).startswith("he said stop ") and pc.now < 3.5 and not fronts, (got, pc.now, fronts))
pc = PC(shop, then=[(1, 99, win(7, "Photoshop.exe", "Adobe Photoshop 2025"))]); real = pc.call; pc.D.hands = NS(call=lambda tool: (pc.sleep(2), real(tool))[1]); got, fronts = stopped(pc, 1); check("  and while the list of apps is still on its way: nothing is started", str(got).startswith("he said stop ") and not pc.started and not fronts, (got, pc.started))
pc = PC(shop, then=[(5, 99, win(7, "Photoshop.exe", "Adobe Photoshop 2025"))]); got, _ = stopped(pc, 0); check("  a stop from before is not about this", got == 7, got)
pc = PC(shop, then=[(1, 99, win(5, "Other.exe", "A note"))]); got = pc.says("Photoshop"); check("somebody else's window is not taken for it", "its window did not appear" in str(got), got)
pc = PC([DISCORD], then=[(1, 99, updater)]); got = pc.says("Discord"); check("still updating: it says so", got == "Discord is still starting", got)
for name, asks_for in (("Registrierungs-Editor", "öffne den Registrierungs-Editor"), ("Invite de commandes", "ouvre l'invite de commandes"), ("Símbolo del sistema", "abre el símbolo del sistema"), ("Prompt dei comandi", "apri il prompt dei comandi"),
                       ("Prompt de Comando", "abra o prompt de comando"), ("Conexión a Escritorio remoto", "abre el escritorio remoto"), ("Connexion Bureau à distance", "ouvre le bureau à distance"), ("Connessione Desktop remoto", "apri desktop remoto"), ("Assistance rapide", "ouvre assistance rapide")):
    entry = desktop.plain(name); part = entry.split()[-1]
    check(f"{name} runs commands or lets others in: only when he said it, and not by half its name", envelope.launches(name, "open that page") and not envelope.launches(name, asks_for) and desktop.Desktop.fair(entry, entry) and not desktop.Desktop.fair(entry, part), (part, envelope.launches(name, "open that page"), envelope.launches(name, asks_for)))
check("other editors and assistants are only apps", not any(envelope.launches(x, "open that page") for x in ("Editor", "Video Editor", "Google Assistant", "Remote Mouse", "Desktop", "Registro de horas")))
print("\nFAILED: " + ", ".join(failed) if failed else "\nall ok"); sys.exit(bool(failed))
