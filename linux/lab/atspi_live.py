"""Checks terp/atspi.py on real windows: python3 lab/atspi_live.py [gtk3] [gtk4] [qt] [web] [apps] [--keep]

Starts a screen of its own (Xvfb, openbox) and a D-Bus session of its own, so that nothing of the user's is touched. Needs: xvfb openbox at-spi2-core dbus, python3-gi gir1.2-gtk-3.0 gir1.2-gtk-4.0 python3-pyqt5, and a
Chromium for "web" (TERP_CHROMIUM, or the one on the path).
"""
from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
PAGE = """<!doctype html><meta charset=utf-8><title>Practice page</title><body style="font:16px sans-serif">
<h1>Order form</h1><p>Please fill in the <a href="#help">help page</a> first.</p>
<form onsubmit="st.textContent='Sent for '+n.value+' '+c.value+' '+(g.checked?'gift':'plain')+' '+r.value+' '+seen;return false">
<label>Name <input id=n oninput="seen='typed'"></label><br><input id=m placeholder="you@example.com"><br><label>Password <input id=p type=password value=hunter2></label><br>
<label>Notes <textarea id=t></textarea></label><br><label>Country <select id=c><option>Germany<option>France<option>Spain</select></label><br>
<label><input type=checkbox id=g> Gift wrap</label> <label><input type=radio name=w checked> Express</label><label><input type=radio name=w id=slow> Standard</label><br>
<label>Amount <input type=range min=1 max=20 value=3 id=r></label><br><div id=ed contenteditable role=textbox aria-label="Message" style="border:1px solid;min-height:30px"></div>
<button>Send order</button> <button type=button aria-label="Close banner">x</button><button type=button disabled>Refund</button></form><p id=st role=status>Nothing sent</p>
<div onclick="st.textContent='div clicked'" role=button tabindex=0>Fancy button</div>
<table border=1><tr><th>Article<th>Price</tr><tr><td>Lamp<td>12.50</tr></table>
<ul id=u></ul><script>var seen='untyped';for(let i=1;i<=400;i++){let l=document.createElement('li');l.innerHTML='Line '+i+' <a href="#l'+i+'">open '+i+'</a>';u.append(l)}</script>"""

passed, failed = 0, []


def check(what: str, ok, more="") -> None:
    global passed
    passed += bool(ok)
    if not ok:
        failed.append(what)
    print(("  ok    " if ok else "  WRONG ") + what + ("" if ok else f"   {more}"), flush=True)


def soon(f, wait=1.5):
    end = time.time() + wait
    while time.time() < end:
        try:
            if v := f():
                return v
        except (OSError, ValueError, KeyError, StopIteration):
            pass
        time.sleep(.03)
    return None


def refuses(f, words: str = "") -> bool:
    from terp.core import Trouble
    try:
        f()
    except Trouble as e:
        return words in str(e)
    return False


class App:
    """A program that runs as long as it is looked at."""
    def __init__(self, *command: str, title: str = "", wait: float = 20):
        from terp import atspi
        self.p = subprocess.Popen(command, start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=open(os.environ["TERP_LAB"] + "/log", "a"))
        self.acc = soon(lambda: next((w[0] for w in atspi.windows() if title in w[3] and w[1] and os.getsid(w[1]) == self.p.pid), None), wait)          # not one that only looks the same

    def __enter__(self):
        return self

    def __exit__(self, *_):
        try:
            os.killpg(self.p.pid, signal.SIGTERM)
            self.p.wait(3)
        except (OSError, subprocess.TimeoutExpired):
            os.killpg(self.p.pid, signal.SIGKILL)


def hands_and_desk():
    """The real ones, if they are there and run."""
    try:
        from terp.hands.x11 import X11Hands as H
    except ImportError:
        try:
            import terp.hands.x11 as m
            H = next(v for k, v in vars(m).items() if isinstance(v, type) and k.endswith("Hands") and v.__module__ == m.__name__)
        except (ImportError, StopIteration):
            return None
    try:
        return H()
    except Exception as e:
        print("  no hands:", e)
        return None


def up(title: str):
    subprocess.run(["xdotool", "search", "--name", title, "windowactivate", "--sync"], timeout=5, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def where(title: str):
    from terp.core import Rect
    i = subprocess.run(["xdotool", "search", "--name", title.replace("(", r"\(").replace(")", r"\)")], capture_output=True, text=True, timeout=5).stdout.split()
    if not i:
        return None
    i = i[-1]
    t = dict(x.split("=") for x in subprocess.run(["xdotool", "getwindowgeometry", "--shell", i], capture_output=True, text=True, timeout=5).stdout.split())
    return Rect(int(t["X"]), int(t["Y"]), int(t["WIDTH"]), int(t["HEIGHT"]))


def kit(kind: str, hands) -> None:
    from terp import atspi
    from terp.core import Trouble
    out = Path(os.environ["TERP_LAB"]) / f"{kind}{'-hands' if hands else ''}.json"
    title = f"Practice order ({dict(gtk3='GTK 3', gtk4='GTK 4', qt='Qt')[kind]})"
    print(f"\n{kind}, {'with real keys and mouse' if hands else 'through accessibility alone'}")

    def state(k=None):
        s = json.loads(out.read_text())
        return s if k is None else s[k]
    with App(sys.executable, str(HERE / f"practice_{kind}.py"), str(out), title=title) as app:
        check("window found", app.acc)
        if not app.acc:
            return
        s = atspi.AtspiScreen(app.acc, hands=hands, activate=lambda: up(title.replace("(", r"\(").replace(")", r"\)")), frame=(lambda: where(title)) if hands else None)
        s.raise_()
        s.read()
        ids = {r.id: r.label for r in s.rows}
        times = []
        for _ in range(5):
            s.read()
            times.append(s.ms)
        print(f"  read in {sorted(times)[2]} ms, {len(s.rows)} rows")

        def row(label, kind_=None):
            s.read()
            r = next((r for r in s.rows if label in (r.label, r.hint) and (kind_ is None or r.kind in kind_.split())), None)
            if r is None:
                raise Trouble(f"no {label} in " + ", ".join(x.line() for x in s.rows))
            return r

        def attempt(what, act, proof, wait=1.5, keys=False):
            if keys and not hands:
                try:
                    act()
                    return check(what + ": says that it can't", False)
                except Trouble as e:
                    return check(what + ": says that it can't", True, e)
            try:
                act()
                check(what, soon(proof, wait), state())
            except Trouble as e:
                check(what, False, f"Trouble: {e}")
            except Exception:
                check(what, False, traceback.format_exc())
        check("numbers stay", {r.id: r.label for r in s.rows} == ids)
        check("it is quick", sorted(times)[2] < 250, times)
        check("title and app", s.title == title and s.pid and s.app, (s.title, s.app))
        check("labels of the boxes", all(any(r.label == n and r.holds_text for r in s.rows) for n in ("Name", "Notes")), [r.line() for r in s.rows])
        check("a placeholder is a hint or a label", row("you@example.com", "field"))
        secrets = [r for r in s.rows if r.secret]
        check("password boxes are known", len(secrets) == (2 if kind == "gtk4" else 1), secrets)
        check("no secret is read", not any(w in repr(s.rows) for w in ("hunter2", "4711")))
        check("nothing is written in one", refuses(lambda: s.set(secrets[0], "x"), "password") and state("password") == "hunter2")
        check("greyed out is seen, and not pressed", not row("Refund").enabled and refuses(lambda: s.press(row("Refund")), "greyed"))
        attempt("write in a field", lambda: s.set(row("Name", "field"), "Zoë Müller 漢字"), lambda: state("name") == "Zoë Müller 漢字")
        check("and read it back", row("Name", "field").value == "Zoë Müller 漢字", row("Name", "field"))
        attempt("add to it", lambda: s.set(row("Name", "field"), "Süß", add=True), lambda: state("name") == "Zoë Müller 漢字 Süß")
        attempt("empty it", lambda: s.set(row("Name", "field"), ""), lambda: state("name") == "")
        attempt("a line break in a field is a space", lambda: s.set(row("Name", "field"), "Ann\nLee"), lambda: state("name") == "Ann Lee")
        attempt("several lines", lambda: s.set(row("Notes", "area"), "One\nTwo ✓"), lambda: state("notes") == "One\nTwo ✓")
        attempt("add to several lines", lambda: s.set(row("Notes", "area"), "three", add=True), lambda: state("notes") == "One\nTwo ✓ three")
        long = "Long text. " * 3000
        attempt("a long text", lambda: s.set(row("Notes", "area"), long), lambda: state("notes") == long, 4)
        r = row("Notes", "area")
        check("a row holds its beginning, whole gives all", len(r.value) <= s.MOST and s.whole(r) == long, (len(r.value), len(s.whole(r))))
        attempt("shorter again", lambda: s.set(row("Notes", "area"), "The quick brown fox"), lambda: state("notes") == "The quick brown fox")
        for c in ("Spain", "france", "Germany", "Portugal")[:4 if hands or kind == "gtk3" else 1]:
            attempt(f"popup to {c}", lambda: s.set(row("Country", "popup"), c), lambda: state("country").lower() == c.lower(), keys=kind != "gtk3")
            check("  and the row says so", kind != "gtk3" and not hands or row("Country", "popup").value.lower() == c.lower(), row("Country", "popup"))
        check("an option that is not there is named", refuses(lambda: s.set(row("Country", "popup"), "Atlantis"), "It has: \"Germany\""))
        attempt("nothing is left open after it", lambda: None, lambda: not s.read() and not any(r.label == "France" for r in s.rows))
        attempt("tick", lambda: s.set(row("Gift wrap"), "on"), lambda: state("gift") is True, keys=kind == "gtk4")
        poor = kind == "gtk4" and not hands
        check("tick is seen", poor or row("Gift wrap").selected is True)
        attempt("tick again changes nothing", lambda: s.set(row("Gift wrap"), "on"), lambda: state("gift") is True, keys=kind == "gtk4")
        attempt("untick by a press", lambda: s.press(row("Gift wrap")), lambda: state("gift") is False, keys=kind == "gtk4")
        attempt("radio", lambda: s.press(row("Standard")), lambda: state("way") == "Standard", keys=kind == "gtk4")
        attempt("slider", lambda: s.set(row("Amount", "slider"), "12"), lambda: state("amount") == 12)
        check("a slider has its ends", refuses(lambda: s.set(row("Amount", "slider"), "99"), "1 to 20"))
        attempt("number box", lambda: s.set(row("Size", "field"), "35"), lambda: state("size") == 35)
        attempt("choose in a list", lambda: s.press(row("Red chair")), lambda: state("product") == "Red chair")
        check("chosen is seen", row("Red chair").selected, row("Red chair"))
        attempt("focus", lambda: s.focus(row("Name", "field")), lambda: (f := s.focused()) and f.label == "Name", keys=kind == "gtk4")
        attempt("button", lambda: s.press(row("Place order")), lambda: "order" in state("log"))
        check("its answer is read", row("Ordered for Ann Lee"))
        attempt("button without words", lambda: s.press(next(r for r in s.rows if "Refresh prices" in (r.label, r.hint))), lambda: "refresh" in state("log"))
        if kind == "gtk4":
            attempt("switch", lambda: s.set(row("Notifications", "checkbox"), "on"), lambda: state("loud") is True)
            attempt("menu behind a button", lambda: s.menu(["Main Menu", "Save"]), lambda: "menu save" in state("log"))
            attempt("  deeper", lambda: s.menu(["Main Menu", "Export As", "PDF…"]), lambda: "menu pdf" in state("log"))
            attempt("  by its last name", lambda: s.menu(["Show Ruler"]), lambda: state("ruler") is True)
            check("  greyed out", refuses(lambda: s.menu(["Main Menu", "Undo"]), "greyed"))
            check("  one that is not there", refuses(lambda: s.menu(["Main Menu", "Fly"]), "no menu command"))
            all_ = s.read_button_menus()
            check("  all of them", ["Main Menu", "Save"] in all_ and s.shortcut(["Main Menu", "Save"]) in ("ctrl+s", ""), all_)
            print("       shortcut read:", repr(s.shortcut(["Main Menu", "Save"])))
        else:
            all_ = s.menu_commands()
            check("menu commands", ["File", "Export As", "PDF…"] in all_ and ["View", "Show Ruler"] in all_, all_)
            check("shortcut", s.shortcut(["File", "Save"]) == "ctrl+s" and s.command("ctrl+p") == ["File", "Print…"], s.shortcut(["File", "Save"]))
            attempt("menu", lambda: s.menu(["File", "Save"]), lambda: "menu Save" in state("log"))
            attempt("menu, deeper, other letters", lambda: s.menu(["file", "export as", "pdf"]), lambda: "menu PDF…" in state("log"))
            attempt("menu with a tick", lambda: s.menu(["View", "Show Ruler"]), lambda: state("ruler") is True)
            check("greyed out menu command", refuses(lambda: s.menu(["Edit", "Undo"]), "greyed"))
            check("a menu command that is not there", refuses(lambda: s.menu(["File", "Fly"]), "no menu command"))
        # the selection
        n = s._node(row("Notes", "area"))
        if not poor:
            s.focus(row("Notes", "area"))
        atspi.ask_all([(n.acc, atspi.TEXT, "AddSelection", "ii", 4, 9)])
        if s._marked(n.acc) != (4, 9):
            atspi.ask_all([(n.acc, atspi.TEXT, "SetSelection", "iii", 0, 4, 9)])
        if s._marked(n.acc) == (4, 9):
            check("selection", s.selection() == "quick", repr(s.selection()))
            back = []
            attempt("replace it", lambda: back.append(s.replace("lazy ünd")), lambda: state("notes") == "The lazy ünd brown fox")
            if back:
                attempt("and back", back[0], lambda: state("notes") == "The quick brown fox")
        else:
            print("  (this kit does not let a selection be made from outside)")
        # the dialog
        try:
            s.press(row("Delete all"))
        except Trouble as e:
            check("dialog opens", False, e)
        d = soon(lambda: next((w for w in atspi.windows() if w[1] == s.pid and w[0] != s.acc), None), 2)
        check("dialog opens", d)
        if d:
            q = atspi.AtspiScreen(d[0], hands=hands)
            q.read()
            check("its words", q.dialog and any("Delete all orders?" in w for w in q.dialog) and any("undone" in w for w in q.dialog), (q.dialog, [r.line() for r in q.rows]))
            b = next((r for r in q.rows if r.kind == "button" and r.label.strip("_&").lower() == "cancel"), None)
            check("its buttons", b, [r.line() for r in q.rows])
            if b:
                attempt("cancel it", lambda: q.press(b), lambda: "kept" in state("log"))
                check("a window that is gone says so", refuses(lambda: soon(lambda: q.read() or False, 1) or q.read()), "")
        # the long list
        attempt("tab", lambda: s.press(row("Stock", "tab")), lambda: state("tab") == 1)
        time.sleep(.3)
        s.read()
        items = [r for r in s.rows if r.kind == "row" and r.label.startswith("Item")]
        print(f"  list of 300: {s.ms} ms, {len(items)} rows in sight, partial {s.partial}")
        check("rows in sight", 8 < len(items) < 260 and items[0].label.startswith("Item 1"), [r.label for r in items][:5])
        check("the tab says so", kind == "qt" or next(r for r in s.rows if r.kind == "tab" and r.label == "Stock").selected)
        attempt("choose in the long list", lambda: s.press(next(r for r in s.rows if r.label.startswith("Item 7"))), lambda: state("article") == "Item 7")
        if kind == "qt" and not hands:
            check("scrolling: says that it can't", refuses(lambda: s.scroll("down"), "nothing moved"))
        else:
            attempt("scroll down", lambda: s.scroll("down"), lambda: state("scroll") > 0)
            at = state("scroll")
            s.read()
            check("other rows are in sight", kind == "gtk4" or not any(r.label.startswith("Item 1 ") for r in s.rows), [r.label for r in s.rows][:12])
            attempt("scroll to the bottom", lambda: s.scroll("bottom"), lambda: state("scroll") > 2 * at)
            s.read()
            check("the last row", any(r.label.startswith("Item 300") for r in s.rows), [r.label for r in s.rows][-5:])
            check("the end is told", refuses(lambda: s.scroll("bottom"), "nothing moved"))
            attempt("up", lambda: s.scroll("up"), lambda: 0 < state("scroll"))
            attempt("to the top", lambda: s.scroll("top"), lambda: state("scroll") == 0)
        s.press(row("Order", "tab"))
        if hands:
            attempt("keys", lambda: (s.focus(row("Name", "field")), s.key_press("ctrl+a"), s.type("Typed Ünicode")), lambda: state("name") == "Typed Ünicode")
            if kind == "gtk4":
                s._click(row("Password", "field"), s._node(row("Password", "field")))
            else:
                atspi.ask_all([(s._node(secrets[0]).acc, atspi.COMP, "GrabFocus", "")])
            time.sleep(.2)
            check("no key goes in a password box", refuses(lambda: s.type("oops"), "password") and state("password") == "hunter2", state("password"))
            attempt("shortcut", lambda: (s.focus(row("Name", "field")), s.key_press("ctrl+s")), lambda: state("log")[-1].lower() == "menu save")
        # the window hangs
        os.killpg(app.p.pid, signal.SIGSTOP)
        t = time.time()
        check("a window that hangs is told, and soon", refuses(s.read) and time.time() - t < 2.5, time.time() - t)
        t = time.time()
        atspi.windows()
        check("and does not hold up the others", time.time() - t < 2, time.time() - t)
        os.killpg(app.p.pid, signal.SIGCONT)
        time.sleep(.3)
        check("then it goes on", not s.read() and s.rows)


def web(hands) -> None:
    from terp import atspi
    from terp.core import Trouble
    chrome = os.environ.get("TERP_CHROMIUM") or next((p for p in map(shutil.which, ("chromium", "google-chrome", "chromium-browser")) if p), "") or "/opt/pw-browsers/chromium"
    if not os.path.exists(chrome):
        return print("\nno Chromium here")
    lab = os.environ["TERP_LAB"]
    page = Path(lab) / "form.html"
    page.write_text(PAGE)
    print(f"\nweb, {'with real keys and mouse' if hands else 'through accessibility alone'}")
    root = ["--no-sandbox"] if os.getuid() == 0 else []
    with App(chrome, *root, "--test-type", "--password-store=basic", "--force-renderer-accessibility", f"--user-data-dir={lab}/chrome{bool(hands)}", "--no-first-run", "--disable-gpu", "--disable-background-networking", "--disable-component-update", "--disable-sync", "--window-size=1100,860", page.as_uri(), title="Practice page") as app:
        check("window found", app.acc)
        if not app.acc:
            return
        s = atspi.AtspiScreen(app.acc, hands=hands, activate=lambda: up("Practice page"), frame=(lambda: where("Practice page")) if hands else None)
        s.raise_()
        soon(lambda: s.read() or any(r.web and r.label == "Send order" for r in s.rows), 8)
        times = []
        for _ in range(5):
            s.read()
            times.append(s.ms)
        print(f"  read in {sorted(times)[2]} ms, {len(s.rows)} rows, partial {s.partial}")

        def row(label, kind_=None):
            s.read()
            r = next((r for r in s.rows if r.web and label in (r.label, r.hint) and (kind_ is None or r.kind in kind_.split())), None)
            if r is None:
                raise Trouble(f"no {label} in " + ", ".join(x.line() for x in s.rows))
            return r

        def says(t):
            s.read()
            return any(t in r.label for r in s.rows if r.web)

        def attempt(what, act, proof, wait=2, keys=False):
            if keys and not hands:
                return check(what + ": says that it can't", refuses(act, "no keys"))
            try:
                act()
                check(what, soon(proof, wait), [r.line() for r in s.rows if r.web][:40])
            except Trouble as e:
                check(what, False, f"Trouble: {e}")
            except Exception:
                check(what, False, traceback.format_exc())
        check("address and browser", s.url == page.as_uri() and s.is_browser, (s.url, s.is_browser, s.bundle))
        check("page and program are told apart", any(not r.web and r.kind == "tab" for r in s.rows) and row("Send order", "button").web)
        check("links have their address", row("help page", "link").url.endswith("#help"), row("help page").url)
        check("password box", [r.label for r in s.rows if r.secret] == ["Password"] and "hunter2" not in repr(s.rows))
        check("only what is in sight", not any(r.label.startswith("Line 300") for r in s.rows))
        check("options", row("Country", "popup").options == ("Germany", "France", "Spain"), row("Country", "popup"))
        attempt("write in a field", lambda: s.set(row("Name", "field"), "Zoë 漢字"), lambda: row("Name", "field").value == "Zoë 漢字", keys=True)
        attempt("write several lines", lambda: s.set(row("Notes", "area"), "One\nTwo"), lambda: s.whole(row("Notes", "area")) == "One\nTwo", keys=True)
        attempt("write in an editor", lambda: s.set(row("Message", "area field"), "Hello there"), lambda: row("Message", "area field").value == "Hello there", keys=True)
        attempt("popup", lambda: s.set(row("Country", "popup"), "Spain"), lambda: row("Country", "popup").value == "Spain")
        attempt("tick", lambda: s.set(row("Gift wrap"), "on"), lambda: row("Gift wrap").selected)
        attempt("radio", lambda: s.press(row("Standard")), lambda: row("Standard").selected)
        attempt("slider", lambda: s.set(row("Amount", "slider"), "9"), lambda: row("Amount", "slider").value == "9")
        attempt("button, and the page saw all of it", lambda: s.press(row("Send order")), lambda: says("Sent for Zoë 漢字 Spain gift 9 typed" if hands else "Spain gift 9"))
        attempt("a button that is none", lambda: s.press(row("Fancy button")), lambda: says("div clicked"))
        attempt("focus", lambda: s.focus(row("Name", "field")), lambda: (f := s.focused()) and f.label == "Name")
        n = s._node(row("Name", "field"))
        atspi.ask_all([(n.acc, atspi.TEXT, "SetSelection", "iii", 0, 0, 3)])
        check("selection", not hands or soon(lambda: s.selection() == "Zoë"), repr(s.selection()))
        attempt("scroll down", lambda: s.scroll("down"), lambda: says("Line 40") and not says("Order form"))
        attempt("scroll to the bottom", lambda: s.scroll("bottom"), lambda: says("Line 400"))
        attempt("scroll to the top", lambda: s.scroll("top"), lambda: says("Order form"))
        if hands:
            attempt("keys", lambda: (s.focus(row("Name", "field")), s.key_press("ctrl+a"), s.type("Typed ünd")), lambda: row("Name", "field").value == "Typed ünd")
        attempt("a link", lambda: s.press(row("help page", "link")), lambda: not s.read() and s.url.endswith("#help"))
        shut = atspi.AtspiScreen(app.acc, is_private=lambda look: "form.html" in look.url)
        check("a private page stays closed", refuses(shut.read, "private") and not shut.rows and shut.title == atspi.PRIVATE and not shut.url and refuses(lambda: shut.key_press("a"), "private"))


def apps(hands) -> None:
    from terp import atspi
    text = Path(os.environ["TERP_LAB"]) / "letter.txt"
    text.write_text("Dear all,\nthis is a letter.\n")
    print("\nreal programs")
    for name, command in (("gedit", ["gedit", "--standalone", str(text)]), ("kate", ["kate", "-n", str(text)]), ("mousepad", ["mousepad", str(text)]), ("gnome-text-editor", ["gnome-text-editor", "-s", str(text)]), ("gnome-calculator", ["gnome-calculator"]), ("kcalc", ["kcalc"])):
        if not shutil.which(command[0]):
            continue
        if name == "kate" and os.getuid() == 0:
            print("  kate: does not run as root")
            continue
        with App(*command) as a:
            if not a.acc:
                check(f"{name}: window found", False)
                continue
            time.sleep(1.5)
            s = atspi.AtspiScreen(a.acc, hands=hands)
            s.read()
            t = time.time()
            m = s.menu_commands()
            print(f"  {name}: {s.app!r} {s.bundle!r} {s.title!r}, {len(s.rows)} rows in {s.ms} ms, {len(m)} menu commands in {round((time.time() - t) * 1000)} ms, partial {s.partial}")
            if "--rows" in sys.argv:
                for r in s.rows:
                    print("     ", r.line())
                print("     ", m[:12])
            try:
                if name.endswith("calc") or name.endswith("calculator"):
                    for k in "7", "×", "6", "=":
                        s.read()
                        s.press(next(r for r in s.rows if r.kind == "button" and (r.label == k or r.hint == k or r.label.lower()) in (True, k, {"×": "multiply", "=": "calculate result"}.get(k, k), {"=": "solve"}.get(k, k))))
                        time.sleep(.1)
                    check(f"{name}: 7 × 6", soon(lambda: s.read() or any("42" in (r.value + r.label) for r in s.rows)), [r.line() for r in s.rows])
                else:
                    box = max((r for r in s.rows if r.kind == "area"), key=lambda r: r.frame.w * r.frame.h if r.frame else 0)
                    check(f"{name}: reads the text", "this is a letter" in box.value, box)
                    s.set(box, "Written by the check.\nSecond line ü.")
                    s.read()
                    check(f"{name}: writes it", s.whole(box).strip() == "Written by the check.\nSecond line ü.", repr(s.whole(box)))
            except Exception as e:
                check(f"{name}: works", False, f"{type(e).__name__}: {e}")
                if "--rows" not in sys.argv:
                    print("      ", [r.line() for r in s.rows][:40])


def inside() -> None:
    from terp import atspi
    wm = subprocess.Popen(["openbox"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        atspi.enable()
        check("accessibility is on", atspi.ready()[0], atspi.ready())
        want = [a for a in sys.argv[1:] if not a.startswith("-")] or ["gtk3", "gtk4", "qt", "web", "apps"]
        real = hands_and_desk()
        for w in want:
            for h in ([None] if "--no-hands" in sys.argv else [None, real] if real else [None]):
                try:
                    kit(w, h) if w in ("gtk3", "gtk4", "qt") else web(h) if w == "web" else apps(real) if h is None else None
                except Exception:
                    check(f"{w} got to its end", False, traceback.format_exc())
        if real:
            real.close()
    finally:
        wm.terminate()
    print(f"\n{passed} right, {len(failed)} wrong" + ("" if not failed else ": " + "; ".join(failed)))
    sys.exit(1 if failed else 0)


def main() -> None:
    if os.environ.get("TERP_LAB"):
        return inside()
    lab = tempfile.mkdtemp(prefix="terp-atspi-")
    os.chmod(lab, 0o700)
    env = {k: v for k, v in os.environ.items() if k not in ("WAYLAND_DISPLAY", "AT_SPI_BUS_ADDRESS", "DBUS_SESSION_BUS_ADDRESS")}
    r, w = os.pipe()
    x = subprocess.Popen(["Xvfb", "-displayfd", str(w), "-screen", "0", "1280x900x24"], pass_fds=(w,), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.close(w)
    try:
        screen = os.read(r, 20).decode().strip()
        env |= dict(TERP_LAB=lab, HOME=lab, XDG_RUNTIME_DIR=lab, DISPLAY=f":{screen}", GDK_BACKEND="x11", QT_QPA_PLATFORM="xcb", QT_LINUX_ACCESSIBILITY_ALWAYS_ON="1", GTK_A11Y="atspi", GSK_RENDERER="cairo", LIBGL_ALWAYS_SOFTWARE="1", PYTHONDONTWRITEBYTECODE="1")
        env.pop("NO_AT_BRIDGE", None)
        code = subprocess.run(["dbus-run-session", "--", sys.executable, *sys.argv], env=env, timeout=600).returncode
    finally:
        x.terminate()
        x.wait()
        if "--keep" not in sys.argv:
            shutil.rmtree(lab, ignore_errors=True)
    sys.exit(code)


if __name__ == "__main__":
    main()
