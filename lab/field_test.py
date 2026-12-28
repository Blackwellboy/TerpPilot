"""One box, one number, choice or tick, said by its name: set at once, without a model. Everything with a second meaning stays with the model.

    python lab/field_test.py                                 the words. No window, no model
    TERPPILOT_LAB=NAME python lab/aside.py lab/field_test.py real      on a practice page and in a practice window
"""
import functools, http.server, shutil, sys, tempfile, threading, time
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import page, pilot, reflex         # page: before anything else loads comtypes, see app.py
good = bad = 0
MOVES = """param([string]$State, [int]$X, [int]$Y)
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$form = [Windows.Forms.Form]::new(); $form.Text = 'Print options'; $form.StartPosition = 'Manual'; $form.Location = [Drawing.Point]::new($X, $Y); $form.ClientSize = [Drawing.Size]::new(400, 200)
$tick = [Windows.Forms.CheckBox]::new(); $tick.Text = 'Watermark'; $tick.SetBounds(16, 16, 200, 24); $form.Controls.Add($tick)
$tick.add_CheckedChanged({ if ($tick.Checked) { foreach ($n in 'First line', 'Second line', 'Third line') { $b = [Windows.Forms.TextBox]::new(); $b.AccessibleName = $n; $b.SetBounds(16, 50 + 30 * $form.Controls.Count, 200, 24); $form.Controls.Add($b); $form.Controls.SetChildIndex($b, 0) } } })
$form.add_Shown({ '{}' | Set-Content -LiteralPath $State }); [void]$form.ShowDialog()
"""         # a tick that brings three boxes before itself


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:700], flush=True)


def box(i, role, label, value="", **more): return dict(dict(id=i, role=role, label=label, value=value, enabled=True, selected=None, web=True), **more)


class Page:
    tabs, url, options = (), "", {2: ["Normal", "High", "Very high"], 7: ["Red", "red"], 14: ["C++", "Python", "-5"]}
    body = [box(9, "Text", "Quantity"), box(1, "Edit", "Quantity", "1"), box(2, "ComboBox", "Priority", "Normal"), box(3, "CheckBox", "Gift wrap", selected=False), box(4, "Edit", "Customer"), box(5, "Edit", "Size", "2"),
            box(6, "Edit", "Size", "3"), box(7, "ComboBox", "Colour", "Red"), box(8, "Edit", "Weight", "4", enabled=False), box(10, "Edit", "Pin", "1", is_password=True), box(11, "Slider", "Zoom", "100"), box(12, "Edit", "Code", "A7"), box(13, "Edit", "Year", "2024"), box(14, "ComboBox", "Language", "Python")]
    def tap(self): pass


def words():
    def what(text): r = reflex.find(text, Page(), lambda: Page.body); return r and r.kind == "field" and (r.value[0]["id"], r.value[1]) or None
    for text, want in (("Set the quantity to five.", (1, "5")), ("Please set quantity to 250", (1, "250")), ("change the quantity to twenty five", (1, "25")), ("Set the priority to high.", (2, "High")), ("Change the priority to very high", (2, "Very high")),
                       ("Check the gift wrap box.", (3, True)), ("tick the gift wrap checkbox", (3, True)), ("Uncheck the gift wrap box", (3, False))):
        check(text, what(text) == want, what(text))
    for text, why in (("set the customer to Ada", "a name has a spelling"), ("set the size to four", "two boxes of that name"), ("set the colour to red", "two choices of that name"), ("set the weight to five", "it is switched off"),
                      ("set the pin to five", "a password is his"), ("set the quantity to max", "nobody knows how many that is"), ("set the quantity to half", "of what"), ("set the priority to highest", "no such choice"), ("set the quantity to five and save", "two things"),
                      ("set the code to five", "no number stands in it"), ("don't set the quantity to five", "he said no"), ("should I set the quantity to five?", "a question"), ("set the quantity of the lamps to five", "says more than the name"), ("tick the box", "which one"),
                      ("check the priority box", "that means look at it"), ("set the quantity to -5", "less than nothing"), ("set the quantity to \u22125", "less than nothing"), ("set the quantity to -$5", "less than nothing"), ("set the quantity to .5", "half of one"),
                      ("set the year to twenty six", "2026 is meant"), ("set the language to C", "that is not C++"), ("set the language to 5", "nor is it -5"), ("set the zoom to fifty", "a slider has its own steps")):
        check(f"not at once, {why}: {text}", what(text) is None, what(text))
    check('"set the volume to 30" is still the volume', reflex.find("set the volume to 30", Page(), lambda: Page.body).kind == "pc")


def real():
    import lab_chrome as lc
    from desk import Desk
    from desktop import Desktop
    from hands import Hands
    class Asked:
        long, name = 10 ** 9, "nobody"
        def ask(self, *a, **k): raise RuntimeError("the model was asked")
        def gone(self): return False
        def drop(self): return True
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None)), directory=str(Path(__file__).parent)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    h = Hands("field"); h.call("set_agent_cursor_enabled", enabled=False); desk = None
    try:
        pid, hwnd = lc.reuse(h, f"http://127.0.0.1:{server.server_port}/timeline.html"); tab = lc.Tab(next(p for p in lc.pages() if "timeline.html" in p["url"])["webSocketDebuggerUrl"])
        desk = Desk("field"); d = Desktop(h, only={pid, desk.pid}); time.sleep(1); asked = []
        L = pilot.TerpPilot(h, Asked(), lambda what, *a: asked.append(what) or False)
        def say(text): t = time.perf_counter(); r = L.run(text, d.current(), 1, d, [], quick=True); return r and (r["status"], r["say"]), round(1000 * (time.perf_counter() - t)), r and [s["do"] for s in r["steps"]]
        d.front = hwnd; r = say("Set the quantity to five."); check("there is a button that saves: the model does it, because it may have to be pressed as well", r[0] is None and not tab.js("S.qty"), r)
        tab.js("[...document.querySelectorAll('button')].find(b=>b.textContent=='Save order').remove();1"); time.sleep(.3)
        for text, want, told, js in (("Set the quantity to five.", "5", "Quantity is 5.", "S.qty"), ("Check the gift wrap box.", True, "Gift wrap is on.", "S.gift"), ("Uncheck the gift wrap box.", False, "Gift wrap is off.", "S.gift")):
            r = say(text); check(f"on a page: {text} {r[1]} ms", r[0] == ("done", told) and len(r[2]) == 1 and tab.js(js) == want, (r, tab.js("S")))
        r = say("Set the quantity to five."); check("it says 5 already: nothing is typed and it says so", r[0] == ("done", "Quantity is 5."), r)
        r = say("Set the priority to urgent."); check("a closed list of a page does not tell its choices: the model does it", r[0] is None and not tab.js("S.pri"), r)
        tab.js("$('gift').onchange=()=>{$('qty').value='1'};1"); r = say("Check the gift wrap box."); check("another box changed with it: he hears that, and nobody presses it again", r[0] == ("done", "Gift wrap is on, and something else in the window changed with it.") and tab.js("$('gift').checked") is True, r)
        tab.js("$('gift').onclick=e=>e.preventDefault();1"); r = say("Uncheck the gift wrap box."); check("a tick that does not go: he hears that, too", r[0] and r[0][0] != "done" and "did not change" in r[0][1], r)
        tab.js("$('qty').oninput=()=>say('Error: at most 3 for each customer');1"); r = say("Set the quantity to nine."); check("the page complains: the model has a look", r[0] is None, r)
        tab.js("document.body.insertAdjacentHTML('afterbegin','<label>Quantity <input value=7></label>');1"); time.sleep(.3); r = say("Set the quantity to eight."); check("two boxes of that name: nothing is touched", r[0] is None and tab.js("$('qty').value") == "9", r)
        d.front = next(x["window_id"] for x in d.windows() if x["pid"] == desk.pid); r = say("Set the priority to urgent."); check("the same in a window that saves", r[0] is None and desk.state()["clicks"] == 0, r)
        desk.close(); desk = Desk("field", "held.ps1"); d.only.add(desk.pid); time.sleep(1); d.front = next(x["window_id"] for x in d.windows() if x["pid"] == desk.pid)
        value = lambda name: next((r.get("value") for r in d.current().read().rows.values() if r.get("label") == name), None)
        for text, name, want in (("Set the copies to twelve.", "Copies", "12"), ("Change copies to 250.", "Copies", "250")):
            r = say(text); check(f"in a window: {text} {r[1]} ms", r[0] == ("done", f"{name} is {want}.") and value(name) == want, (r, value(name)))
        r = say("Undo that."); check("and it can be taken back", value("Copies") == "12", (r, value("Copies")))
        desk.close(); script = Path(tempfile.mkdtemp(prefix="field-", dir=desk.path.parent)) / "moves.ps1"; script.write_text(MOVES, "utf-8")
        try: desk = Desk("field", script)
        finally: shutil.rmtree(script.parent)
        d.only.add(desk.pid); time.sleep(1); d.front = next(x["window_id"] for x in d.windows() if x["pid"] == desk.pid)
        find = lambda: next((i, r.get("selected")) for i, r in d.current().read().rows.items() if r.get("label") == "Watermark"); had = find()
        r = say("Check the watermark box."); new = find(); check("a tick that brings new boxes gets another number, and is still known", new[0] != had[0] and new[1] and r[0] == ("done", "Watermark is on, and something else in the window changed with it."), (r, had, new))
        check("nothing was asked", not asked, asked)
    finally:
        desk and desk.close(); h.close(); lc.stop()


real() if "real" in sys.argv else words()
print(f"{good} good, {bad} bad"); sys.stdout.flush(); __import__("os")._exit(bool(bad))
