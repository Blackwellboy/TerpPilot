"""Windows made with Tk are pressed and typed in while the mouse, the keyboard and the window in front stay where they are. tk_window.py writes down itself what was done in it.

    TERPPILOT_LAB=tk python lab/aside.py lab/tk_test.py        a scripted brain, the real planner and driver, on the hidden desktop
"""
import ctypes as c, json, subprocess, sys, time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
LAB = Path(__file__).resolve().parent; sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(LAB)]; sys.stdout.reconfigure(encoding="utf-8")
import desk, native, tk
from eyes import Eyes, Reader
from hands import Hands
from pilot import TerpPilot, Window
from native import u, w
from sight_test import Hand
good = []


def check(name, ok, seen=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {str((seen['heard'][-1][0][:260], seen['S'], seen['heard'][0][0][-500:]) if isinstance(seen, dict) and 'heard' in seen else seen)[:1500]}", flush=True)
def until(f, wait=2):
    end = time.time() + wait
    while not (ok := f()) and time.time() < end: time.sleep(.02)
    return ok


def practice_window(process, state, title, wait=20):
    def find():
        if process.poll() is not None:
            raise RuntimeError(f"{title} exited before its window appeared ({process.returncode})")
        if state.exists():
            return next((h for h, pid, name in native.titles() if pid == process.pid and name == title), None)
    hwnd = until(find, wait)
    if not hwnd:
        raise RuntimeError(f"{title} did not open in process {process.pid}")
    return hwnd


def launch_checks():
    process = SimpleNamespace(pid=7, poll=lambda: None)
    state = SimpleNamespace(exists=lambda: True)
    with patch.object(native, "titles", return_value=[(21, 8, "Test"), (22, 7, "Other"), (23, 7, "Test")]):
        check("the practice window belongs to the child", practice_window(process, state, "Test", 0) == 23)
        process.pid = 9
        for code in (None, 1):
            process.returncode = code
            process.poll = lambda: process.returncode
            try:
                practice_window(process, state, "Test", 0)
            except RuntimeError as e:
                check("a missing practice window stops before the driver", ("did not open" if code is None else "exited") in str(e), e)
            else:
                check("a missing practice window stops before the driver", False)


class Tool:
    """One practice window."""
    def __init__(self, *how, title="Tk Practice", of="tk_window.py"):
        desk.SCRATCH.mkdir(parents=True, exist_ok=True); self.file = desk.SCRATCH / f"tk-{time.time_ns()}.json"
        if of == "tk_window.py" and "cover" not in how:
            how = (*how, "menu-input")
        # The Windows venv launcher delegates to another PID. Both practice scripts use only the standard library.
        self.p = subprocess.Popen([getattr(sys, "_base_executable", None) or sys.executable, "-I", str(LAB / of), str(self.file), *how], creationflags=0x08000000)
        try:
            self.hwnd = practice_window(self.p, self.file, title)
        except BaseException:
            self.close()
            raise
        time.sleep(.5)
    def state(self): return json.loads(until(lambda: self.file.read_text("utf-8")))       # empty for the moment in which the window writes it
    def menu(self, case):
        if case not in ("normal", "disabled", "duplicate", "submenu", "changed", "danger", "settings", "locked", "unmarked", "left", "right"):
            raise ValueError(case)
        request = self.file.with_suffix(".menu")
        new = self.file.with_suffix(".menu.new")
        new.write_text(case, "ascii")
        new.replace(request)
        if not until(lambda: not request.exists()) or self.state()["menu_case"] != case:
            raise RuntimeError(f"the practice window did not switch to {case}")
    def close(self):
        if self.p.poll() is None: self.p.kill()
        self.p.wait(5); self.file.unlink(missing_ok=True)
        self.file.with_suffix(".menu").unlink(missing_ok=True)
        self.file.with_suffix(".menu.new").unlink(missing_ok=True)
        self.file.with_suffix(".json.new").unlink(missing_ok=True)
    def leave(self):
        """He works somewhere else: the window's own thread has no focus any more."""
        me, them = native.k.GetCurrentThreadId(), u.GetWindowThreadProcessId(self.hwnd, None)
        u.AttachThreadInput(me, them, True); u.SetFocus(None); u.AttachThreadInput(me, them, False); time.sleep(.1)
        return tk.chords.focus(self.hwnd) is None


def popup_checks():
    """No application. Only this button's newly posted popup may receive Escape."""
    import tkmenu
    from unittest.mock import Mock
    button = (100, 40, 180, 75)
    side = (180, 40, 260, 100)
    info = SimpleNamespace(flags=4, active=1, capture=2, menu=2)
    api = Mock()
    api.IsWindowVisible.return_value = False
    with patch.object(tkmenu, "u", api), patch.object(tkmenu, "gui", return_value=info), \
            patch.object(tkmenu, "thread", return_value=12), patch.object(tkmenu.gaming, "owner", return_value=11), \
            patch.object(native, "kind", side_effect={2: "MenuWindowClass", 3: tk.knobs.POPUP}.get), \
            patch.object(tk.knobs, "tops", return_value=[3]), patch.object(tk.knobs, "send", return_value=7), \
            patch.object(tk.knobs, "rect", return_value=side) as rect:
        menu = tkmenu.Menu(SimpleNamespace(at=dict(window_id=1, pid=11)), {}, lambda: None)
        menu.before, menu.opener = set(), (5, "Options", 1, 11, 12, 4, button)
        for bounds in (side, (20, 40, 100, 100), (-27, 40, 69, 104), (100, 75, 180, 135)):
            rect.return_value = bounds
            check("adjacent popup belongs to the opener", menu.current() == (3, 7, 2, bounds), bounds)
        menu.popup = (3, 7, 2, side)
        for bounds, capture, before in ((side, 4, set()), (side, 2, {3}), ((200, 100, 260, 150), 2, set()),
                                        ((-29, 60, 67, 110), 2, set()), ((-110, 40, -14, 104), 2, set())):
            rect.return_value, info.capture, menu.before = bounds, capture, before
            try:
                menu.dismiss()
            except ValueError:
                pass
            check("never dismiss an unrelated popup", not api.PostMessageW.called)
        rect.return_value, info.capture, menu.before = side, 2, set()
        try:
            menu.dismiss()
        except ValueError:
            pass
        check("close the same side popup exactly once",
              api.PostMessageW.call_count == 1 and api.PostMessageW.call_args.args == (3, 0x100, tk.knobs.ESCAPE, 1))
        api.PostMessageW.reset_mock()
        api.IsWindowVisible.side_effect = [True, False]
        with patch.object(menu, "current", side_effect=[None, menu.popup]):
            menu.dismiss()
        check("a transient empty identity check retries only the observation", api.PostMessageW.call_count == 1)
        api.PostMessageW.reset_mock()
        api.IsWindowVisible.side_effect = None
        api.IsWindowVisible.return_value = True
        for observed in ([(3, 8, 2, side), menu.popup], [None, (4, 7, 2, side), menu.popup], [None] * 4):
            with patch.object(menu, "current", side_effect=observed):
                try:
                    menu.dismiss()
                except ValueError:
                    pass
            check("no Escape after a replacement or an unverified popup", not api.PostMessageW.called)

    # Tk uses the same check mark and native state for both selected kinds.
    items = (("Wrap lines", True, 18, 0x108, side), ("Fast", True, 19, 0x108, side),
             ("Slow", True, 20, 0x100, side))
    offer = tkmenu.Offer(menu.opener, items, time.monotonic() + 45)
    once = "Activate Wrap lines once in Options"
    for i, goal in ((0, "Uncheck Wrap lines"), (1, "Turn off Fast"), (1, once), (2, once),
                    (0, "Activate Wrap lines once in View"), (0, once + " and again"),
                    (1, "Activate Fast in Options"), (2, "Activate Slow in View"),
                    (2, "Activate Slow in Options and again"), (2, "Activate Slo in Options")):
        try:
            offer.setting(i, goal)
        except tkmenu.Unconfirmed:
            check("only the user's exact activation can proceed to approval", True)
        else:
            check("only the user's exact activation can proceed to approval", False, (i, goal))
    check("activation names the exact checked item and opener", offer.setting(0, once) == "activate")
    check("an exact unchecked activation follows ordinary approval",
          offer.setting(2, "Activate Slow in Options") is None and offer.setting(2, "Please activate Slow once under Options.") is None)
    cleared = offer._replace(items=(("Wrap lines", True, 18, 0x100, side), *items[1:]))
    check("only the bound mark can change on readback", offer.cleared(0, cleared)
          and not offer.cleared(0, offer) and not offer.cleared(0, cleared._replace(opener=(6, "Other")))
          and not offer.cleared(0, cleared._replace(items=cleared.items[:1])))


def menu_checks(t, L, run, where):
    """Real Tk menus and real popup OCR. Both the planner and the user answer are scripted."""
    import tkmenu
    # Recorded at 150% DPI, including the real V in a "V Fast" label.
    tick, initial, fast = ("V", 38, 122, 32, 35), ("V", 95, 122, 35, 41), ("Fast", 148, 122, 93, 41)
    check("only a tick in a checked row's mark column is omitted",
          tkmenu.caption([tick, initial, fast], 0x108, 84) == "V Fast"
          and tkmenu.caption([initial, fast], 0x108, 84) == "V Fast"
          and tkmenu.caption([tick, fast], 0x100, 84) == "V Fast")
    for line in ([tick], [("VFast", 38, 122, 203, 41)], [("X", *tick[1:]), fast]):
        try:
            tkmenu.caption(line, 0x108, 84)
        except ValueError:
            check("ambiguous mark refused", True)
        else:
            check("ambiguous mark refused", False, line)
    before, count = where(), t.state()["menu_calls"]
    closed = lambda: not any(native.kind(h) == tk.knobs.POPUP for h in tk.knobs.tops(t.p.pid))
    def select(word="Slow", goal=None, **kwargs):
        plan = json.dumps({"do": "menu", "path": ["Options", word]})
        # This trailing press was planned without knowing what the menu
        # contained. It must be drained even if we later approve the choice.
        return run(t, goal or f"Choose {word} in Options", 'click <Options>\nclick <Louder>\ndone "Wrong."',
                   plan + f'\ndone shows "menu {word}" "Done."', 'fail "No choice was made."', **kwargs)
    def unchanged():
        return until(closed) and t.state()["menu_calls"] == count and t.state()["volume"] == 2

    with patch.object(L.hands, "call", wraps=L.hands.call) as driver:
        r = run(t, "Choose Slow in Options", json.dumps(dict(do="menu", path=["Options", "Slow"])),
                'fail "No opener."')
        check("a missing Tk opener never contacts the foreground menu driver",
              not any(c.args and c.args[0] in ("invoke_menu", "bring_to_front") for c in driver.call_args_list)
              and r["status"] == "ask" and unchanged(), r)
    r = select(yes=False)
    check("the actual choice needs approval and No leaves it closed", r["status"] == "declined"
          and len(r["asked"]) == 1 and "Slow" in r["asked"][0] and unchanged(), r)
    # A reader holding the state file prevents Windows from replacing it.
    # Wait for the attempted publish so this really tests the retry.
    request = t.file.with_suffix(".menu")
    with t.file.open("rb"):
        new = t.file.with_suffix(".menu.new")
        new.write_text("right", "ascii")
        new.replace(request)
        check("a blocked update is not acknowledged", until(t.file.with_suffix(".json.new").exists) and request.exists())
    check("after release the menu changes without a click", until(lambda: not request.exists())
          and t.state()["menu_case"] == "right" and unchanged())
    for side in ("right", "left"):
        t.menu(side)
        r = select(yes=False)
        check(f"a popup posted to the {side} is read and closed on No",
              r["status"] == "declined" and len(r["asked"]) == 1 and unchanged(), r)
    t.menu("danger")
    r = select("Delete all", yes=False)
    check("the question names the destructive leaf, not just Options", r["status"] == "declined"
          and len(r["asked"]) == 1 and "Delete all" in r["asked"][0] and unchanged(), r)
    t.menu("normal")
    bind = tkmenu.Offer.bind
    with patch.object(tkmenu.Offer, "bind", lambda offer, *a: bind(offer._replace(expires=0), *a)):
        r = select()
    check("an expired menu cannot be chosen", not r["asked"] and unchanged(), r)
    r = select("Slo")
    check("part of a name cannot choose a row", not r["asked"] and unchanged(), r)
    for case in ("disabled", "duplicate", "submenu"):
        t.menu(case)
        r = select("Fast" if case == "duplicate" else "Slow")
        check(f"no choice in a {case} menu", unchanged() and not r["asked"], r)
    t.menu("normal")

    def swap(what, chosen):
        t.menu("changed")
        return True
    with patch.object(L, "approve", swap):
        r = select()
    check("reordered after Yes: no choice", t.state()["menu_case"] == "changed" and unchanged(), r)
    t.menu("normal")
    read = tkmenu.read
    def interrupted(how, *request):
        calls = []
        def interrupt(*args):
            items = read(*args)
            calls.append(True)
            if len(calls) == 3:               # discovery, reopen, final read of the highlighted item
                if how == "stop":
                    L.halted = True
                else:
                    return (items[0], ("Slower", *items[1][1:]))
            return items
        with patch.object(tkmenu, "read", interrupt):
            return select(*request), len(calls)
    for how in ("changed", "stop"):
        r, reads = interrupted(how)
        check(f"{how} during the last OCR read: no Enter and the menu closes",
              reads == 3 and unchanged() and (how != "stop" or r["status"] == "stopped"), r)

    r = select("Fast", "Activate Fast in Options", yes=False)
    check("an ordinary activation offers a choice and honors No",
          r["status"] == "declined" and len(r["asked"]) == 1 and "Fast" in r["asked"][0] and unchanged(), r)
    r = select("Fast", "Turn on Fast")
    check("an ordinary command is no proof of an unchecked setting", r["status"] == "ask" and not r["asked"] and unchanged(), r)
    t.menu("settings")
    for word, goal in (("Fast", "Turn off Fast"), ("Wrap lines", "Turn off Wrap lines")):
        r = select(word, goal)
        check(f"cannot tell if {word} is a toggle: no activation",
              r["status"] == "ask" and "toggle" in r["say"] and not r["asked"] and not r["steps"]
              and r["S"]["wrap"] and r["S"]["speed"] == "Fast" and unchanged(), r)
    for word, goal in (("Wrap lines", "Turn on Wrap lines"), ("Fast", "Choose Fast in Options")):
        r = select(word, goal)
        check(f"already checked: {word} stays checked without running its command",
              r["status"] == "done" and not r["steps"] and not r["asked"] and unchanged()
              and r["S"]["wrap"] and r["S"]["speed"] == "Fast"
              and '"checked choices": ["Wrap lines", "Fast"]' in r["heard"][-1][0], r)
    def untick(offer, *args):
        t.menu("unmarked")
        return bind(offer, *args)
    with patch.object(tkmenu.Offer, "bind", untick):
        r = select("Wrap lines", "Turn on Wrap lines")
    check("the tick disappeared while planning: no stale success or press",
          r["status"] == "ask" and not r["asked"] and not r["S"]["wrap"] and unchanged(), r)
    t.menu("settings")
    once = "Activate Wrap lines once in Options"
    def warned(r):
        return len(r["asked"]) == 1 and all(s in r["asked"][0] for s in ("Wrap lines", "Options", "already selected", "once"))

    r = select("Wrap lines", once, yes=False)
    check("No to activating a selected item", r["status"] == "declined" and warned(r)
          and r["S"]["wrap"] and unchanged(), r)
    r, reads = interrupted("stop", "Wrap lines", once)
    check("Stop after approval before Enter", r["status"] == "stopped" and warned(r)
          and reads == 3 and r["S"]["wrap"] and unchanged(), r)
    r = select("Wrap lines", once)
    count += 1
    check("activate once with a fresh menu read", r["status"] == "done" and warned(r)
          and r["S"]["menu"] == "Wrap lines" and not r["S"]["wrap"] and unchanged(), r)
    r = select("Wrap lines", "Turn off Wrap lines")
    check("no check mark does not authorize another press", r["status"] == "ask"
          and not r["asked"] and not r["S"]["wrap"] and unchanged(), r)
    t.menu("locked")
    r = select("Wrap lines", once)
    count += 1
    check("callback changed the picture but not the setting: no retry or success",
          r["status"] == "unproven" and warned(r) and r["S"]["wrap"] and unchanged(), r)
    t.menu("normal")
    for word in ("Slow", "Fast"):
        r = select(word)
        count += 1
        check(f"the exact {word} command, once with approval", unchanged() and r["status"] == "done"
              and r["S"]["menu"] == word and len(r["asked"]) == 1 and word in r["asked"][0]
              and len(r["steps"]) == 1 and r["steps"][0].get("path") == [word], r)
    r = select("Slow", "Activate Slow in Options")
    count += 1
    check("activate an ordinary command once with approval", unchanged() and r["status"] == "done"
          and len(r["asked"]) == 1 and "Slow" in r["asked"][0] and r["S"]["menu"] == "Slow", r)
    check("no menu kept the keyboard or moved the mouse", until(lambda: tk.chords.focus(t.hwnd) is None and where() == before))


def main():
    desk.aside.unseen()
    launch_checks()
    popup_checks()
    h, eyes, asked, says = Hands("tklab"), Eyes(Reader()), [], [True]; h.call("set_agent_cursor_enabled", enabled=False)
    L = TerpPilot(h, None, lambda what, chosen: asked.append(what) or says[0], lambda k, **f: "-v" in sys.argv and print("     ", k, str(f)[:300], flush=True))
    def run(t, goal, *answers, yes=True):
        asked.clear(); says[0] = yes; L.brain = Hand(True); L.brain.answers = list(answers); L.halted = False
        r = L.run(goal, Window(h, t.p.pid, t.hwnd, None, eyes)); time.sleep(.15); r["S"], r["asked"], r["heard"] = t.state(), list(asked), L.brain.heard
        return r
    where = lambda: ((lambda p: (u.GetCursorPos(c.byref(p)), p.x, p.y)[1:])(w.POINT()), u.GetForegroundWindow())
    mid = lambda row: ((row["at"][0] + row["at"][2]) // 2, (row["at"][1] + row["at"][3]) // 2)
    for how in ((), ("blur",)):
        t, name = Tool(*how), "enlarged by Windows: " if how else ""
        try:
            check(name + "nobody is in it", t.leave()); before = where()
            view = Window(h, t.p.pid, t.hwnd, None, eyes).look(); spots = {r["label"]: mid(r) for r in view.painted.values() if r["label"]}; "-v" in sys.argv and print([(r['role'], r['label'], r['at']) for r in view.painted.values()])
            loud, pear = (next((x for x in spots if x.lower().endswith(want)), want) for want in ("loud", "pear"))       # enlarged letters are not always read right
            box = w.RECT(); c.windll.dwmapi.DwmGetWindowAttribute(w.HWND(t.hwnd), 9, c.byref(box), c.sizeof(box)); at = spots["Louder"]
            h.pass_on("click", target=dict(kind="window", pid=t.p.pid, window_id=t.hwnd), x=at[0] - box.left, y=at[1] - box.top); time.sleep(.3)
            check(name + "the driver's own press does nothing, as before", t.state()["volume"] == 0, t.state())
            for n in (1, 2):
                r = run(t, "One louder, please, on that tool", f'click <Louder>\ndone shows "volume {n}" "Louder."')
                check(name + f"Louder, time {n}: once and no more", r["status"] == "done" and r["S"]["volume"] == n, r)
            r = run(t, "Tick loud there", f'click <{loud}>\ndone shows "tick 1" "On."'); check(name + "a box to tick", r["status"] == "done" and r["S"]["tick"] == 1, r)
            r = run(t, "Pick the pear", f'click <{pear}>\ndone shows "fruit Pear" "Pear."'); check(name + "a line of a list", r["status"] == "done" and r["S"]["fruit"] == "Pear", r)
            r = run(t, "Press what is painted", 'click <Round>\ndone shows "painted 1" "Pressed."'); check(name + "something that is only painted, and no double press", r["status"] == "done" and (r["S"]["painted"], r["S"]["second"]) == (1, 0), r)
            save = next(r["id"] for r in view.painted.values() if (r["role"], r["label"]) == ("Button", "Save"))        # the list beside it has no words but these
            t.leave(); r = run(t, "Name it Bässe 100 % and save it", f'set <Name> "Bässe 100 % Ω"\nclick {save}\ndone shows "saved" "Saved."')
            check(name + "writes into a box nobody is in, then Save", r["S"]["saved"] == "Bässe 100 % Ω", r)
            filled = [(r["label"], r["value"][:9]) for r in L.window.look().painted.values() if r["role"] == "Edit"]; check(name + "reads a filled box as one, with its name", filled[0] == ("Name", "Bässe 100") and not any("sse" in x[0] for x in filled[1:]), filled)
            check(name + "and it does not keep the keyboard after that", tk.chords.focus(t.hwnd) is None)
            r = run(t, "Throw them all away", 'click <Delete all>\ndone "Gone."', yes=False); check(name + "Delete all asks, and no means no", r["status"] == "declined" and r["S"]["volume"] == 2 and len(asked) == 1, r)
            if not how:
                r = run(t, "Go into the name and press enter", 'click <Name>\nkey end\ntype "!"\nkey enter\ndone shows "entered" "Entered."'); check("enter asks, and then arrives", "!" in r["S"]["entered"] and len(r["asked"]) == 1, r)
                r = run(t, "Open the options", 'click <Options>\ndone "Open."', 'fail "It opens a menu."')
                check("a click discovers the menu and closes it without choosing", "opened and closed menu" in r["heard"][-1][0]
                      and r["S"]["menu_calls"] == 0 and until(lambda: not [x for x in tk.knobs.tops(t.p.pid) if native.kind(x) == "#32768"]), r)
                menu_checks(t, L, run, where)
                note = max((r for r in tk.boxes(t.hwnd) if r[1] < spots["Save"][1] - 60), key=lambda r: r[3]); tk.press(t.hwnd, *mid(dict(at=note))); t.leave(); h.call("type_text", pid=t.p.pid, window_id=t.hwnd, text="one\ntwo\tüß"); h.call("press_key", pid=t.p.pid, window_id=t.hwnd, key="backspace")
                tk.press(t.hwnd, *spots["Save"]); time.sleep(.2); check("two lines, a tab and a key", t.state()["note"] == "one\ntwo\tü", t.state())
            over = Tool("cover", f"900x700+{box.left - 20}+{box.top - 20}", title="Cover")
            try:
                was = t.state()["volume"]; stack = lambda: [x for x, _, title in native.titles() if title in ("Cover", "Tk Practice")]
                check(name + "covered now", not tk.on_top(t.hwnd, at) and stack() == [over.hwnd, t.hwnd], stack())
                r = run(t, "One louder, please, on that tool", f'click <Louder>\ndone shows "volume {was + 1}" "Louder."'); check(name + "a covered window is pressed as well", r["status"] == "done" and r["S"]["volume"] == was + 1, r)
                check(name + "and is behind the other one again", stack() == [over.hwnd, t.hwnd], stack())
                u.SetWindowPos(over.hwnd, w.HWND(-1), 0, 0, 0, 0, 0x13); time.sleep(.2); r = run(t, "One louder, please, on that tool", 'click <Louder>\ndone "Louder."', 'fail "Something lies over it."')
                check(name + "under one that stays on top it says so and presses nothing", r["status"] == "fail" and r["S"]["volume"] == was + 1 and "lies over that place" in r["heard"][-1][0] and stack() == [over.hwnd, t.hwnd], r)
            finally: over.close()
            drop = next(r for x, _, r in native.parts(t.hwnd) if native.kind(x) == "TkChild" and spots["Save"][0] < r[0] < r[2] < box.right and r[3] - r[1] < 70)
            r = h.call("click", target=dict(kind="window", pid=t.p.pid, window_id=t.hwnd), x=drop[0] + 20 - box.left, y=drop[1] + 12 - box.top)
            check(name + "nor does a list that drops down", "a list, and" in r["text"] and until(lambda: len([x for x in tk.knobs.tops(t.p.pid) if native.kind(x) == tk.KIND]) == 1), (r, drop))
            check(name + "the mouse and the window in front are as before", where() == before, (before, where()))
            took = []
            for _ in range(5): s = time.perf_counter(); tk.press(t.hwnd, *at); took.append(1000 * (time.perf_counter() - s))
            print(f"{name}a press takes {sorted(took)[2]:.1f} ms (middle of 5)")
        finally: t.close()
    t = Tool(title="Mixer Tool", of="tool.py"); t.leave(); time.sleep(.5); taken = []            # Tk looks for the real mouse a quarter of a second after a press, and a press at that very moment was lost
    try:
        r = min((r for h, _, r in native.parts(t.hwnd) if native.kind(h).upper() == "BUTTON"), key=lambda r: (r[1], r[0])); at, loud = (r[0] + 20, r[1] + 12), lambda: t.state()["volume"]
        for k in range(20):
            was, first = loud(), time.perf_counter() + .3; time.sleep(.3); tk.press(t.hwnd, *at)
            while time.perf_counter() < first + .25 + k % 5 * .001: pass
            tk.press(t.hwnd, *at); until(lambda: loud() == was + 2, .3); taken.append(loud() - was)
    finally: t.close()
    check("a second press a quarter of a second after the first is not lost", taken == [2] * 20, taken)
    for n in (1, 2):                            # and one with nothing but painted buttons and a field
        t = Tool(title="Mixer Tool", of="tool.py")
        try:
            t.leave(); r = run(t, "Louder, loud, quiet, loud, and call it Bass", 'click <Louder>\nclick <Loud>\nclick <Quiet>\nclick <Loud>\nset <Name> "Bass"\nclick <Save>\ndone shows "saved as Bass" "Done."')
            again = run(t, "Clear all of it", 'click <Clear all>\ndone "Cleared."', 'fail "Nothing to see."'); r["S"] = again["S"]
            check("and a press that shows nothing is not called done", again["status"] == "fail" and again["S"]["cleared"] == 1, again)
            check(f"seven steps in a mixer, time {n}", r["status"] == "done" and r["S"] == dict(volume=1, mode="Loud", name="", saved="Bass", cleared=1), r)
        finally: t.close()
    h.close()


if __name__ == "__main__":
    main(); print(f"{sum(good)} good, {len(good) - sum(good)} bad"); sys.exit(not all(good))
