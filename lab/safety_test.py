"""Things that must never go wrong quietly: his files, his money, the right field, the right app. No model, no window: only the rules.

    python lab/safety_test.py
"""
from here import ROOT
import json, os, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path.insert(0, ROOT)
import app              # first: it loads the others in the right order
import desktop, native, pc, pilot, system, undo, workers

TESTS = []
test = TESTS.append


@test
def a_copy_beside_the_original_leaves_the_original():
    """"Make a copy of that file in Downloads", and it was in Downloads: copying failed, and the clean-up deleted the original for good."""
    s = system.System.__new__(system.System)
    s.host, s.found = Fake(approve=lambda *a: False, said="make a copy of it in there"), []
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "report.txt").write_text("only one")
        (d / "Photos").mkdir()
        (d / "Photos" / "1.txt").write_text("only one")
        s.files, s.found = Fake(dirty=set(), where=lambda to: [d]), [str(d / "report.txt"), str(d / "Photos")]
        for _ in range(2):
            s.do_file(dict(how="copy", n="all", to="downloads"), None)
        there = sorted(x.name for x in d.iterdir())
        return (there == ["Photos", "Photos - Copy", "Photos - Copy (2)", "report - Copy (2).txt", "report - Copy.txt", "report.txt"]
                and all((d / x).read_text() == "only one" for x in ("report.txt", "report - Copy.txt", "Photos/1.txt", "Photos - Copy (2)/1.txt")))


@test
def a_failed_copy_clears_away_only_its_own():
    """A file that somebody else put there in the same moment is not ours to delete. And a folder does not go into itself."""
    s = system.System.__new__(system.System)
    s.host, s.found, s.files = Fake(approve=lambda *a: False), [], Fake(dirty=set())
    with tempfile.TemporaryDirectory() as d:
        a, b = Path(d, "a.txt"), Path(d, "b.txt")
        a.write_text("mine"), b.write_text("theirs")
        Path(d, "box").mkdir()
        real, seen = os.path.exists, [0]
        def exists(p):                          # not there when it is asked, there a moment later
            seen[0] += str(p) == str(b)
            return real(p) and not (str(p) == str(b) and seen[0] == 1)
        os.path.exists = exists
        try:
            s.carry(str(a), str(b), False)
            return False
        except pc.Trouble:
            pass
        finally:
            os.path.exists = real
        try:
            s.carry(str(Path(d, "box")), str(Path(d, "box", "box")), False)
            return False
        except pc.Trouble:
            return a.read_text() == "mine" and b.read_text() == "theirs" and Path(d, "box").is_dir()


@test
def the_app_he_named_and_no_other():
    """"Open Teams" on a PC without it started Steam and said so as if it were right. And "Open Notepad" could start Notepad++."""
    def opens(name, *apps):
        d, started = desktop.Desktop.__new__(desktop.Desktop), []
        d.numbers, d.apps, d.front_of = {}, None, lambda x: x["title"]
        d.go_on = lambda: None
        d.hands = Fake(call=lambda tool, **k: dict(data=dict(apps=[dict(name=a, launch_path=a) for a in apps])))
        d.windows = lambda: [dict(window_id=9, app_name=a, title=a) for a in started]
        real, native.launch = native.launch, started.append
        try:
            return d.open(name)
        except pilot.Stop as e:
            return str(e)
        finally:
            native.launch = real
    return ("no installed app" in opens("Teams", "Steam") and "Steam" in opens("Teams", "Steam") and "no installed app" in opens("Slack", "Stack")
            and all(opens("Notepad", *x) == "Notepad" and opens("Notepad++", *x) == opens("notepad plus plus", *x) == "Notepad++" for x in (("Notepad", "Notepad++"), ("Notepad++", "Notepad")))
            and opens("Spotfy", "Spotify") == "Spotify" and opens("disc cord", "Discord") == "Discord" and opens("Chrome", "Google Chrome") == "Google Chrome")


@test
def another_site_gets_a_tab_of_its_own():
    """With a form half filled in on one .co.uk site, "open the BBC" went there in the same tab. The same from Gmail or a Google document to a Google search."""
    def goes(here, there):
        d, went = desktop.Desktop.__new__(desktop.Desktop), []
        d.windows, d.opener = lambda: [], lambda url: went.append("new tab") or (_ for _ in ()).throw(pilot.Stop("enough"))
        page_ = Fake(app="chrome.exe", url=here, read=lambda: None, visit=lambda url: went.append("same tab"))
        try:
            d.go(there, False, page_)
        except pilot.Stop:
            pass
        return went
    new = [("https://www.amazon.co.uk/checkout", "https://www.bbc.co.uk/"), ("https://mail.google.com/mail/u/0/", "https://www.google.com/search?q=x"), ("https://docs.google.com/document/d/1", "https://www.google.com/search?q=x"), ("https://a.github.io/", "https://b.github.io/")]
    same = [("https://www.youtube.com/watch?v=1", "https://youtube.com/results?search_query=x"), ("https://twitter.com/home", "https://x.com/explore"), ("https://m.youtube.com/", "https://www.youtube.com/")]
    return all(goes(*x) == ["new tab"] for x in new) and all(goes(*x) == ["same tab"] for x in same)


@test
def the_timer_he_means():
    """"Cancel the pasta timer", which had rung already, took away the reminder to call somebody and said it was done."""
    with tempfile.TemporaryDirectory() as d:
        def left(what, *names):
            t = pc.Timers(Path(d) / "timers.json", lambda *a: None)
            t.list = [dict(at=9e9 + n, what=x) for n, x in enumerate(names)]
            try:
                t.cancel(what)
            except pc.Trouble:
                return "kept"
            return [x["what"] for x in t.list]
        back = undo.inverse(dict(do="timer", minutes=10))["cancel"]         # taking back a timer without a name said "that is not a time I can set"
        return (left("pasta", "to call the bank") == "kept" and left("pasta", "pasta", "tea") == ["tea"] and left("timer", "pasta") == [] == left("the timer", "tea")
                and left("tea", "green tea", "black tea") == "kept" and left(back, "Timer", "pasta timer") == ["pasta timer"])


@test
def timers_ring_after_a_bad_moment():
    """The file was in use once, and from then on no timer rang any more."""
    rang, real, calls = [], pc.Timers.save, [0]
    def save(t):
        calls[0] += 1
        if calls[0] == 2:
            raise PermissionError("in use")
        real(t)
    with tempfile.TemporaryDirectory() as d:
        pc.Timers.save, quiet, threading.excepthook = save, threading.excepthook, lambda a: None
        try:
            t = pc.Timers(Path(d) / "timers.json", lambda what, late: rang.append(what))
            t.add(1, "one"), time.sleep(1.5), t.add(1, "two"), time.sleep(1.5)
        finally:
            pc.Timers.save, threading.excepthook = real, quiet
    return rang == ["one", "two"]


@test
def undo_finds_the_box_it_filled_in():
    """The name was typed and saved, a new row came up, and "undo" wrote the old name into another box."""
    real, native.kind = native.kind, lambda h: "Form"
    def back(*after):
        class Win(pilot.Window):
            def __init__(w): pilot.Window.__init__(w, None, 1, 7); w.app, w.snapshot, w.now = "x.exe", "s", {1: dict(role="Edit", label="Name", value="Ann"), 2: dict(role="Edit", label="City", value="Leeds")}; w.read()
            def read(w): w.rows = w.now; return w
        pressed, win = [], Win()
        one = pilot.TerpPilot(Fake(call=lambda tool, element_token="", value=None, **k: (pressed.append((element_token, value)), dict(ok=True, ms=1, text=""))[1]), None, None)
        one.act(dict(do="set", id=1, value="Bob"), win)
        win.now = {n: dict(role=r, label=l, value=v) for n, (r, l, v) in enumerate(after, 1)}
        try:
            one.serve(dict(do="undo"), win)
        except pilot.Stop as e:
            return "left" if "which box" in str(e) else str(e)
        return pressed[-1]
    try:
        return (back(("Edit", "Search", ""), ("Edit", "Name", "Bob"), ("Edit", "City", "Leeds")) == ("s:2", "Ann") and back(("Edit", "Name", "Bob"), ("Edit", "City", "Leeds")) == ("s:1", "Ann")
                and back(("Edit", "Name", ""), ("Edit", "Name", "Bob")) == ("s:2", "Ann") and back(("Edit", "City", "Leeds"),) == "left" and back(("Edit", "Name", "Bob"), ("Edit", "Name", "Bob")) == "left")
    finally:
        native.kind = real


@test
def a_request_said_just_before_a_question_is_kept():
    """He asked for the next thing, and before the pause after it was over the job that was running had a question. His words were dropped, without a sign."""
    import queue
    s = app.Session.__new__(app.Session)
    s.voice = Fake(say=lambda t: None, know=lambda t: None, kind="local", hush=lambda: None)
    s.push = s.log = lambda *a, **k: None
    s.terppilot = Fake(halted=False, roll=Fake(on=False), brain=Fake(slow=False), clear=threading.Event(), window=None)
    s.jobs, s.pending, s.answered, s.active, s.state, s.epoch = queue.Queue(), None, 0.0, "the first job", "live", 1
    s.ears, s.lane, s.outcome, s.asked, s.asking = Fake(talking=False), threading.RLock(), None, (0.0, 0.0), threading.Lock()
    s.host, s.head, s.last = Fake(doing=lambda t: False, heard=lambda t: None), None, None
    s.forget()
    waiting = lambda: [s.jobs.get()[1] for _ in range(s.jobs.qsize())]
    now = time.perf_counter()
    s.turn_here("Open Spotify and play some jazz", now - 1, now)
    time.sleep(.1)
    t = threading.Thread(target=lambda: s.approve("Delete order", "Lamp"), daemon=True)
    t.start(), time.sleep(1.2)
    kept, asked = waiting(), bool(s.pending)
    now = time.perf_counter()
    s.turn_here("Hmm, which one is that?", now - .5, now)       # but what he says to the question is no request
    time.sleep(1.2)
    none = waiting()
    s.answer(False, "test"), t.join(2)
    return kept == ["Open Spotify and play some jazz"] and asked and none == []


@test
def a_folder_by_name_with_no_window_open():
    """With nothing open, "open the harbor folder" was left to the model, which looked for an app or for a window."""
    s, sep = system.System.__new__(system.System), os.sep
    s.windows, s.found = lambda: [], []
    s.files = Fake(lock=threading.RLock(), places={}, dirs=dict.fromkeys(sep + x.replace("/", sep) for x in ("docs", "docs/Harbor", "docs/Harbor old", "docs/Twice", "pics/Twice", "docs/File", "docs/\u043b\u0435\u0442\u043e")))
    step = dict(do="sys", act="find", kind="folder", words="harbor", open=True)
    return (s.quick("open the harbor folder", None) == s.quick("show me my harbor folder", None) == step and s.quick("open the harbor folder", object()) is None
            and not any(s.quick(x, None) for x in ("open the twice folder", "open the lake folder", "open harbor", "open that folder", "open my file folder", "open the \u043b\u0435\u0442\u043e folder")))


@test
def what_he_named_is_listed_however_far_down_it_is():
    """A long list is cut to fit the model. The row he named was cut with the rest, and a click then went to something else or nowhere."""
    v = pilot.Window(None, 0, 0)
    v.title, v.text, v.labels, v.options = "Files", "", [], {}
    v.rows = {n: dict(role="ListItem", label="Harbor invoice" if n == 2900 else f"Report number {n} " + "x" * 40) for n in range(3000)}
    row = '"id": 2900,'
    plain = v.describe()
    v.want = "please open the harbor invoice"
    long = v.describe()
    v.rows = {n: r for n, r in v.rows.items() if n < 20 or n == 2900}
    short = v.describe()
    lines = ["a" * 90 for _ in range(400)] + ['[9] link "Harbor"']
    page = pilot.fit(lines, 30000, "the harbor link", "lines")
    return (row not in plain and "more controls are not listed" in plain and row in long and '"id": 0,' in long and "lists the ones you look for" in long and len(long) < 31500
            and row in short and "not listed" not in short and page[-1] == lines[-1] and sum(map(len, page)) < 30200)


def an_agent(folder):
    """A background agent with no model behind it, whose folder is `folder`/own and who may work in `folder`."""
    a = workers.Worker.__new__(workers.Worker)
    a.own, a.named, a.name, a.kept, a.changed, a.yes, a.claude = folder / "own", folder, "Ada", {}, [], set(), None
    a.own.mkdir()
    a.mine, a.ask_him = lambda p: True, lambda *x: True
    return a


@test
def an_agent_never_moves_two_files_to_one_name():
    """Two pictures called 1.jpg from two folders, moved to one folder: the second took the place of the first, and it said "Moved 2, checked"."""
    real, inside = workers.real, workers.inside
    workers.real, workers.inside = Path, lambda p, f: Path(f) in (Path(p), *Path(p).parents)
    try:
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            a = an_agent(d)
            for x in ("may", "june", "all"):
                (d / x).mkdir()
                x == "all" or (d / x / "1.jpg").write_text(x)
            try:
                a.do_move([{"from": str(d / x / "1.jpg"), "to": str(d / "all")} for x in ("may", "june")])
            except pc.Trouble:
                pass
            return [(d / x / "1.jpg").read_text() for x in ("may", "june")] == ["may", "june"]
    finally:
        workers.real, workers.inside = real, inside


@test
def an_agent_deletes_nothing_for_good():
    """On a USB stick there is no Recycle Bin. An agent's delete was final there, after he had said yes to "put it in the Recycle Bin"."""
    had, real, inside = {x: sys.modules.get(x) for x in ("win32com", "win32com.shell")}, workers.real, workers.inside
    old, shut = system.k, workers.PRIVATE
    with tempfile.TemporaryDirectory() as d:
        workers.PRIVATE = []                    # Windows keeps its scratch folders in AppData, where an agent deletes nothing anyway
        f = Path(d, "only.txt")
        f.write_text("only one")
        a = an_agent(Path(d))
        gone = Fake(SHFileOperation=lambda op: Path(op[1 + 1]).unlink())        # what Windows does on such a drive
        workers.real, workers.inside, system.k = Path, lambda p, x: Path(x) in (Path(p), *Path(p).parents), Fake(GetDriveTypeW=lambda drive: 2)
        sys.modules["win32com.shell"] = Fake(shell=gone, shellcon=Fake(FO_DELETE=3, FOF_ALLOWUNDO=64, FOF_NOCONFIRMATION=16, FOF_SILENT=4, FOF_NOERRORUI=1024))
        try:
            a.do_delete([str(f)])
            return False
        except pc.Trouble as e:
            return f.exists() and "Recycle Bin" in str(e)
        finally:
            workers.real, workers.inside, system.k, workers.PRIVATE = real, inside, old, shut
            sys.modules.update({x: m for x, m in had.items() if m is not None})


@test
def an_agent_changes_nothing_it_has_no_copy_of():
    """The copy of the original failed once, because the file was open. The agent tried again, and that time wrote over it with no copy kept."""
    with tempfile.TemporaryDirectory() as d:
        f, a, copy, inside = Path(d, "plan.txt"), an_agent(Path(d)), workers.shutil.copy2, workers.inside
        f.write_text("his")
        workers.inside = lambda p, x: Path(x) in (Path(p), *Path(p).parents)
        def locked(*_):
            raise PermissionError("open in another program")
        workers.shutil.copy2 = locked
        try:
            for _ in range(2):
                try:
                    a.keep(f)
                    return False                # it may go on and write, and nothing was kept
                except PermissionError:
                    pass
            workers.shutil.copy2 = copy
            a.keep(f)
            return a.kept[f].read_text() == "his" and a.changed == [f]
        finally:
            workers.shutil.copy2, workers.inside = copy, inside


def his_files(folder, yes=True):
    """The part of the add-on that moves files, with a Recycle Bin that is a folder."""
    s = system.System.__new__(system.System)
    s.found, s.files, s.host, s.binned = [], Fake(dirty=set(), where=lambda to: [folder / to]), Fake(approve=lambda *a: yes, said="move copy rename"), folder / "bin"
    s.binned.mkdir()
    return s


@test
def what_is_inside_a_folder_does_not_replace_it():
    """Unpacked twice: Photos/Photos. "Move the inner one up" threw the outer one away, and the inner one with it."""
    old = system.recycle
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        s = his_files(d)
        system.recycle = lambda p: os.rename(p, s.binned / os.path.basename(p))
        (d / "Photos" / "Photos").mkdir(parents=True)
        (d / "Photos" / "Photos" / "1.jpg").write_text("only one")
        try:
            s.carry(str(d / "Photos" / "Photos"), str(d / "Photos"), True)
            return False
        except pc.Trouble:
            return (d / "Photos" / "Photos" / "1.jpg").exists()
        finally:
            system.recycle = old


@test
def what_is_replaced_goes_only_when_the_new_one_is_there():
    """"Replace it", and the new file was open in another program: the old one was in the Recycle Bin by then and nothing in its place."""
    old, rename = system.recycle, os.rename
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        s, here = his_files(d), d / "here"
        here.mkdir()
        new, there = d / "plan.txt", here / "plan.txt"
        left = lambda: (new.exists() and new.read_text(), there.exists() and there.read_text(), len(list(here.iterdir())), len(list(s.binned.iterdir())))
        def fails(move, name):
            """What is left after a try in which this went wrong."""
            new.write_text("new"), there.write_text("old")
            def renames(a, b):
                if name == "open" and str(a) == str(new):
                    raise PermissionError(13, "open in another program")
                rename(a, b)
            def bins(p):
                if name == "no bin":
                    raise pc.Trouble("no Recycle Bin")
                rename(p, s.binned / os.path.basename(p))
            os.rename, system.recycle = renames, bins
            try:
                s.carry(str(new), str(there), move)
                return None
            except pc.Trouble:
                return left()
            finally:
                os.rename, system.recycle = rename, old
        same = ("new", "old", 1, 0)
        wrong = [fails(True, "open"), fails(True, "no bin"), fails(False, "no bin")]
        fine = fails(True, "")
        return wrong == [same] * 3 and fine is None and left() == (False, "new", 1, 1) and (s.binned / "plan.txt").read_text() == "old"


@test
def two_files_of_one_name_do_not_replace_each_other():
    """"Move both to Taxes": two invoice.pdf from two folders. It asked to replace invoice.pdf, and what he then threw out was the first of the two."""
    old, rename = system.recycle, os.rename
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        s = his_files(d)
        for x in ("may", "june", "taxes"):
            (d / x).mkdir()
            x == "taxes" or (d / x / "invoice.pdf").write_text(x)
        s.found = [str(d / x / "invoice.pdf") for x in ("may", "june")]
        system.recycle = lambda p: rename(p, s.binned / os.path.basename(p))
        try:
            s.do_file(dict(how="move", n="all", to="taxes"), None)
            return False
        except pc.Trouble:
            return all((d / x / "invoice.pdf").read_text() == x for x in ("may", "june")) and not list(s.binned.iterdir())
        finally:
            system.recycle = old


@test
def notes_are_never_lost():
    """The file of notes was open elsewhere for a moment: it counted as empty, and the next "remember" wrote one note over all of them. His own lines in it went too."""
    with tempfile.TemporaryDirectory() as d:
        n = pc.Notes(Path(d, "memory.md"))
        n.add("likes tea")
        n.path.write_text("# My list\n" + n.path.read_text("utf-8") + "\ncall the dentist\n", "utf-8")
        n.add("drives a van")
        n.drop("Likes tea")
        kept = n.path.read_text("utf-8")
        read, tries = Path.read_text, []
        def locked(self, *a, **b):
            raise PermissionError("open in another program")
        Path.read_text = locked
        try:
            for f in (lambda: n.add("new"), lambda: n.drop("drives a van")):
                try:
                    f()
                except pc.Trouble:
                    tries.append(1)
            quiet = n.all() == []
        finally:
            Path.read_text = read
        return kept == "# My list\n\ncall the dentist\n- drives a van\n" and quiet and len(tries) == 2 and n.path.read_text("utf-8") == kept and n.all() == ["drives a van"]


@test
def one_enter_is_one_enter():
    """A browser makes the letter of a key by itself. It was sent another one, so one Enter sent a form twice, after one yes."""
    import page
    sent, real = [], page.u
    page.u = Fake(PostMessageW=lambda hwnd, what, code, more: sent.append((what, code)), MapVirtualKeyW=lambda code, how: 28)
    try:
        for name in ("enter", "space", "tab"):
            page.Page.key(Fake(at=dict(window_id=1)), name)
    finally:
        page.u = real
    return sent == [(what, code) for code in (13, 32, 9) for what in (0x100, 0x101)]


@test
def ways_out_ask_first():
    """"Leave server", "Unfriend", "Revoke", "Archive" and "Book now" were pressed without a word."""
    def b(label, role="Button", page=False):
        w = Fake(rows={1: dict(role=role, label=label)}, at=dict(window_id=1), app="x", title="x", **(dict(tap=1) if page else {}))
        return bool(pilot.TerpPilot(None, None, None).risk(dict(do="click", id=1), w))
    asks = ["Book now", "Book", "Book it", "Book your room", "Reserve", "Reserve now", "Book appointment", "Archive", "Archive chat", "Unfriend", "Unfriend Sam", "Leave server", "Leave group", "Leave the channel",
            "Revoke", "Revoke access", "Unsubscribe", "Block user", "Kick member"]
    free = ["Bookmarks", "Bookmark this page", "Booking.com", "Book club", "Books", "Facebook", "Leave a comment", "Leave feedback", "Block quote", "Unarchived notes", "Reserved", "Channel settings", "Servers", "Kick-off meeting"]
    menu = lambda *path: bool(pilot.TerpPilot(None, None, None).risk(dict(do="menu", path=list(path)), Fake(rows={}, at=dict(window_id=1), app="x", title="x")))
    wrong = [x for x in asks if not b(x)] + [x for x in free if b(x)] + [x for x in ("Archive", "Archive (12)", "Books") if b(x, "ListItem", True) or b(x, "TabItem", True)]
    print("  ", wrong) if wrong else None
    return not wrong and b("Archive chat", "ListItem", True) and b("Leave server", "Hyperlink", True) and b("Unfriend", "MenuItem") and menu("Message", "Archive") and not menu("View", "Bookmarks")


@test
def only_his_own_order_moves_files():
    """"Send Tom the report" and "sort these by date" counted as an order to move files, so a wrong step of the model moved them without a question."""
    here = ["C:\\Users\\me\\Downloads\\report.pdf".replace("\\", os.sep)]
    move = lambda said, to="Taxes", paths=here: system.clear("move", said, to, paths)
    name = lambda said, to="Budget 2026": system.clear("rename", said, to)
    yes = ["move it to taxes", "drag that over there", "put the report in Taxes", "put it into my new taxes folder", "send it to the taxes folder", "stick this in taxes", "clean up my downloads", "sort my downloads into folders by year",
           "tidy the downloads folder", "organize those files", "transfer it to the stick"]
    no = ["send Tom the report", "put on some music", "sort these by date", "sort the files by size", "clean up this sentence", "put a line under the title", "send an email about taxes to Tom", "throw me a joke", "", "don't move anything, just find the report",
          "find the report but do not put it in taxes", "clean my screen", "put it in Documents", "tidy this text", "what is that file called"]
    wrong = [x for x in yes if not move(x)] + [x for x in no if move(x)]
    wrong += [x for x in ("rename that properly", "call it budget 2026", "name it Budget 2026 please") if not name(x)] + [x for x in ("call Bob", "what is the name of that file", "don't rename it") if name(x)]
    print("  ", wrong) if wrong else None
    return not wrong


if __name__ == "__main__":
    bad = 0
    for f in TESTS:
        try:
            ok, why = f(), ""
        except Exception as e:
            ok, why = False, repr(e)[:200]
        bad += not ok
        print("PASS" if ok else "FAIL", f.__name__, why)
    print(f"{len(TESTS) - bad}/{len(TESTS)}")
    sys.exit(bool(bad))
