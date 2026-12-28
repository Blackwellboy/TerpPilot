"""Lists in boxes whose editor has ideas of its own: it shows a dot for a dash, and begins the next line with a sign by itself.

    python lab/bullets_test.py words              the comparison only, no window
    python lab/aside.py lab/bullets_test.py       a page with several editors (bullets.html) in the test Chrome, on the hidden desktop. "first" or "second": only that half of it
"""
from here import LAB, ROOT
import functools, http.server, re, sys, threading, time
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import page
from steps import Flow
good = []


def check(what, ok, more=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", what, "" if ok else f"| {str(more)[:600]}", flush=True)


# ---- is it the text that was typed?
for want, now, yes in (("- milk\n- eggs", "• milk\n• eggs", True), ("- milk\n- eggs", "• milk • eggs", True), ("- milk\n- eggs", "milk\neggs", True), ("- milk\n- eggs", "milkeggs", False), ("- [ ] milk\n- [x] eggs", "• milk\n• eggs", True), ("- [ ] milk\n- [x] eggs", "- [ ] milk\n- [x] eggs", True), ("- [ ] milk", "- [ ] - [ ] milk", False), ("1. milk\n2. eggs", "1. milk\n2. eggs", True), ("# Title\ntext", "Title\ntext", True), ("> so\nit is", "so\nit is", True),
                       ("Buy:\n- milk\nThanks", "Buy:\n• milk\nThanks", True), ("- milk\n- eggs", "• milk", False), ("- milk\n- eggs", "• milk\n• milk\n• eggs", False), ("- milk\n- eggs", "• milk\n- eggs", True), ("- milk\n- eggs", "• milk\n• - eggs", False), ("- milk", "• - milk", False), ("- 5 eggs", "• eggs", False), ("1. pay 20", "1. pay 2", False),
                       ("5 - 3 = 2", "5 3 = 2", False), ("a - b", "a • b", False), ("it costs 3. Good", "it costs Good", False), ("-5 degrees", "5 degrees", False), ("#one of them", "one of them", False), ("", "• ", False), ("- Check 5 - 3 = 2", "• Check 5 + 3 = 2", False), ("- Meet at 5.", "• Meet at", False), ("- 1.", "", False), ("- milk\n1. step", "• milk\n1. step", True),
                       ("- milk\n1. step", "• milk\n• step", False), ("- Meet @ada at 5", "• Meet Ada Lovelace at 5", True), ("- ok :+1:\n- go", "• ok \ufffc • go", True), ("> said\n# Big", "said Big", True), ("- a - b", "• a - b", True), ("- a - b", "• a b", False),
                       ("- @ada hello", "• @ada hello", True), ("- @ada hello", "• Ada Lovelace hello", True), ("1. @ada hi", "1. Ada Lovelace hi", True), ("> @ada", "Ada", True), ("- @ada hello", "• Bob hello", False),
                       ("- *important*\n- eggs", "*important*\neggs", True), ("- -5 degrees", "-5 degrees", True), ("- -5 degrees", "5 degrees", False), ("1. 20 apples\n2. 30 pears", "20 apples\n30 pears", True), ("1. 20 apples", "0 apples", False), ("- [ ] [a] milk", "[a] milk", True), ("# #1 of all", "#1 of all", True), ("> >> more", ">> more", True)):
    check(f"{want!r} and the box shows {now!r}: {'the same' if yes else 'not the same'}", bool(page.same(want, now)) == yes)
for want, now, yes in (("1. First\n3. Third", "1. First\n2. Third", False), ("1. First\n3. Third\n7. Seventh", "1. First\n2. Third\n3. Seventh", False), ("3. c\n4. d", "1. c\n2. d", False), ("1. First\n3. Third", "First\nThird", True), ("1. a\n1. b\n1. c", "1. a\n2. b\n3. c", True), ("1. a\n1. b", "1. a\n1. b", True),
                       ("1. a\n2. b\nAnd:\n1. c", "1. a\n2. b\nAnd:\n3. c", False), ("1. @ada hi\n3. @bob yo", "1. Ada Lovelace hi\n2. Bob yo", False), ("1. @ada hi\n2. @bob yo", "1. Ada Lovelace hi\n2. Bob yo", True), ("- milk\n3) step", "• milk\n1) step", False), ("5. five @ada", "5. five Ada Lovelace", True)):
    check(f"numbers: {want!r} and the box shows {now!r}: {'the same' if yes else 'he hears of it'}", bool(page.same(want, now)) == yes)
for want, now, yes in (("- jam", "• milk • jam", True), ("- jam", "• • jam", False), ("- jam\n- salt", "• jam • - salt", False), ("- jam\n- salt", "Buy: • jam • salt. Bye", True), ("- jam", "• milk", False), ("jam", "• jam", True), ("1. milk\n2. eggs", "1. old 2. older 3. milk 4. eggs", True), ("1. milk\n3. eggs", "1. old 2. milk 3. eggs", False)):
    check(f"  {want!r} is a part of {now!r}: {'yes' if yes else 'no'}", bool(page.same(want, now, True)) == yes)
check("  'Thanks' is not where another number stands in front of it", not page.same("Thanks", "3Thanks", "start") and bool(page.same("Thanks", "Thanks 5", "start")))
at = time.perf_counter(); page.same("\n".join(["- - -"] * 60), "\n".join(["• - -"] * 59 + ["x"])); took = time.perf_counter() - at; check("sixty entries made of dashes: known at once", took < .5, took)
check("the first name is filled in, the next is the same", page.same("@ada @ada please", "Ada Ada Ada please") == "Ada Ada Ada please")
check("a name and list numbers in part of a longer message", page.same("1. @ada hi", "1. start 2. Ada Lovelace hi", True) == "1. Ada Lovelace hi")
names = "@ada " * 18
at = time.perf_counter(); got = page.same(names + "please check", "Ada " * 27 + "please wait"); took = time.perf_counter() - at
check("a list of names and a different last word: known at once", not got and took < .5, took)
want = "\n".join(f"- thing number {i}" for i in range(80))
for what, sign, end, yes in (("nothing for the dash, and another end", "", "X", False), ("dots, and another end", "• ", "X", False), ("nothing for the dash", "", "79", True), ("dots", "• ", "79", True)):
    at = time.perf_counter(); got = bool(page.same(want, "\n".join(f"{sign}thing number {i}" for i in range(79)) + f"\n{sign}thing number {end}")); took = time.perf_counter() - at; check(f"a list of 80, the box shows {what}: known at once", got == yes and took < .5, (got, took))
check("what stands behind a word that is written longer in small letters", page.beyond("Straße", "Straße und Haus") == " und Haus" == page.beyond("Haus", "haus und Haus") and page.beyond("Haus", "Maus") == "Maus", page.beyond("Straße", "Straße und Haus"))


def boxes():
    import lab_chrome as lc; from hands import Hands
    quiet = type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None)); web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(quiet, directory=LAB)); threading.Thread(target=web.serve_forever, daemon=True).start()
    h = Hands("bulletslab"); pid, hwnd = lc.reuse(h, f"http://127.0.0.1:{web.server_port}/bullets.html"); time.sleep(1); tab = lc.Tab(next(p for p in lc.pages() if "bullets" in p["url"])["webSocketDebuggerUrl"]); P = page.Page(h, pid, hwnd)
    box = lambda name: next(r for r in P.read().body if r["role"] == "Edit" and r["label"] == name)
    shows = lambda name: tab.js({"Notes": "lines.join('\\n')", "Post": "[...post.querySelectorAll('li')].map(x=>'• '+x.innerText).join('\\n')||post.innerText", "Message": "plain.value", "Readme": "readme.value"}[name]).rstrip("\n")

    def flow(r, text, add=False, late=0):
        """As from a model: a few letters at a time, also in the middle of a sign."""
        f = Flow(""); f.may = lambda _: None
        def writes():
            time.sleep(late)
            for i in range(0, len(text), 3): f.more(text[:i + 3]); time.sleep(.012)
            f.end()
        threading.Thread(target=writes, daemon=True).start(); P.pour(r, f, add, False, lambda: None)

    def said(do):
        try: do()
        except page.Stop as e: return str(e)
        return ""
    try:
        if "first" not in sys.argv: more(P, tab, box, shows, flow, said)
        if "second" in sys.argv: return
        for how, put in (("typed at once", lambda r, t: P.set(r, t)), ("typed while it is written", flow)):
            for text, notes in (("- milk\n- eggs\n- tea", "• milk\n• eggs\n• tea"), ("Buy:\n1. milk\n2. eggs\nThanks", "Buy:\n1. milk\n2. eggs\nThanks"), ("- milk\n- eggs\n\nThanks, Ada", "• milk\n• eggs\n\nThanks, Ada"), ("No list here - only 2 lines.\nThat is all.", "No list here - only 2 lines.\nThat is all."),
                                ("* 3 apples\n* 2 pears", "• 3 apples\n• 2 pears"), ("9. nine\n10. ten\n11. eleven", "9. nine\n10. ten\n11. eleven")):
                for name in ("Notes", "Post", "Message"):          # each over what the last one left
                    at = time.perf_counter(); why = said(lambda: put(box(name), text)); took = time.perf_counter() - at; now = shows(name); want = notes if name == "Notes" else text
                    if name == "Post": now, want = (" ".join(re.sub(r"(?<!\S)(?:[-+*•]|\d+[.)])(?!\S)", " ", x).split()) for x in (now, want))
                    check(f"{name}, {how}: {text[:24]!r} is there, no sign twice and none missing, after {took:.1f} s", not why and now == want and took < 4, (why, now))
        slow = tab.js("slow=60"); why = said(lambda: P.set(box("Notes"), "- milk\n- eggs\n- tea")); check("the editor takes a moment for its sign: still no sign twice", not why and shows("Notes") == "• milk\n• eggs\n• tea", (why, shows("Notes"))); tab.js("slow=0")
        for how, add in (("at once", lambda r, t: P.add(r, t)), ("while it is written", lambda r, t: flow(r, t, True))):
            for name, first in (("Notes", "•"), ("Message", "-")):
                said(lambda: P.set(box(name), "- milk\n- eggs")); why = said(lambda: add(box(name), "- jam\n- salt")); check(f"{name}: two more behind the list, {how}", not why and shows(name) == f"{first} milk\n{first} eggs\n{first} jam\n{first} salt", (why, shows(name)))
                why = said(lambda: add(box(name), "\nThat is all.")); check(f"  and a line that is no entry", not why and shows(name).endswith(f"{first} salt\nThat is all."), (why, shows(name)))
        for name in ("Notes", "Post", "Message"):
            said(lambda: P.set(box(name), "- milk\n- eggs")); why = said(lambda: P.set(box(name), "")); check(f"{name}: emptied, and no sign is left behind", not why and shows(name).strip() == "", (why, shows(name)))
        tab.js("lines=['Dear Ada'];show();keys.length=0"); P.set(box("Notes"), "Hello"); check("a text without a list gets no backspace first", shows("Notes") == "Hello" and tab.js("keys.join()") == ",".join(["insertText"] * 5), (shows("Notes"), tab.js("keys.join()")))
        for text, want in (("- milk\n1. step one", "• milk\n1. step one"), ("1. First\n- sub", "1. First\n• sub"), ("1) note\n- milk\n- eggs", "1) note\n• milk\n• eggs"), ("- milk\n-5 degrees", "• milk\n-5 degrees"), ("- milk\n---", "• milk\n---"), ("- a - b\n- c • d", "• a - b\n• c • d")):
            for how, put in (("at once", lambda r, t: P.set(r, t)), ("while it is written", flow)): why = said(lambda: put(box("Notes"), text)); check(f"{text!r}, {how}: each line keeps the kind of sign it has", not why and shows("Notes") == want, (why, shows("Notes")))
        for name in ("Notes", "Message"): said(lambda: P.set(box(name), "Buy:")); why = said(lambda: flow(box(name), "milk\neggs", True, .35)); check(f"{name}: behind what is there, and the first word comes late: still in a new line", not why and shows(name) == "Buy:\nmilk\neggs", (why, shows(name)))
        tab.js("slow=180"); said(lambda: P.set(box("Notes"), "- milk\n- eggs")); why = said(lambda: P.add(box("Notes"), "- jam\n- salt")); now = shows("Notes"); tab.js("slow=0"); check("an editor that is very late with its sign: no sign twice, or he is told", now == "• milk\n• eggs\n• jam\n• salt" or why, (why, now))
        why = said(lambda: P.set(box("Notes"), "  - set in\n- milk\n- eggs\n- tea")); check("a dash that is set in is left alone there, and the ones after it are not", not why and shows("Notes") == "  - set in\n• milk\n• eggs\n• tea", (why, shows("Notes")))
        # a list has opened under the box, and the page says that the cursor is on an entry of it
        tab.js("notes.insertAdjacentHTML('afterend','<div id=people role=listbox><div id=ada role=option>Ada Lovelace</div></div>')")
        for how, names in (("which it names", "notes.setAttribute('aria-controls','people')"), ("which it names, and says that it is open", "notes.ariaExpanded='true'"), ("which it does not name, and says that it offers one", "notes.removeAttribute('aria-controls');notes.setAttribute('aria-haspopup','listbox')")):
            tab.js(f"notes.setAttribute('aria-activedescendant','ada');{names}"); why = said(lambda: P.set(box("Notes"), "- milk\n- eggs\n\nThanks")); check(f"a list is open under the box, {how}: it goes on" + (", or he is told: Firefox does not say whether the entry could have the cursor itself" if P.fox and "offers" in how else ""), not why and shows("Notes") == "• milk\n• eggs\n\nThanks" or why and P.fox and "offers" in how, (why, shows("Notes")))
        tab.js("notes.removeAttribute('aria-activedescendant');notes.setAttribute('aria-controls','people');notes.ariaExpanded='true'")
        for id_, what, at_ in (("letter", "a letter that does not say it is a box", "letter.innerText"), ("mail", "a mail in a list", "mail.gone")):          # there a backspace would take a letter, or the mail
            for where in ("mark", "signed"):
                tab.js("letter.innerText='Important';mail.gone=0"); said(lambda: P.set(box("Notes"), "- milk\n- eggs")); real, left = getattr(P, where), [1]
                def goes(*a):
                    got = real(*a)
                    if left and (where == "mark" or got): left.pop(); tab.js(f"(e=>{{e.focus();if(e.isContentEditable){{const r=document.createRange();r.selectNodeContents(e);r.collapse(false);getSelection().removeAllRanges();getSelection().addRange(r)}}}})({id_})"); time.sleep(.08)
                    return got
                setattr(P, where, goes)
                try: why = said(lambda: P.set(box("Notes"), "" if where == "mark" else "- jam\nThanks"))
                finally: delattr(P, where)
                check(f"he goes to {what} {'while it is emptied' if where == 'mark' else 'before a sign is taken back'}: nothing goes there, and he is told", why and not left and tab.js(at_) == (0 if id_ == "mail" else "Important"), (left, tab.js(at_), why, shows("Notes")))
        for how, put in (("at once", lambda r, t: P.set(r, t)), ("while it is written", flow), ("it is only to be emptied", lambda r, t: P.set(r, ""))):           # his click comes between the selecting and the first key
            real, left = P.mark, [1]; said(lambda: P.set(box("Notes"), "- milk\n- eggs")); tab.js("plain.value='1. Mine'")
            def leaves(*a): real(*a); left and left.pop() and (tab.js("plain.focus();plain.setSelectionRange(7,7)"), time.sleep(.05))
            P.mark = leaves
            try: said(lambda: put(box("Notes"), "- jam\n- salt"))
            finally: del P.mark
            check(f"he clicks into another box at that moment, {how}: nothing of his is taken away", tab.js("plain.value").startswith("1. Mine"), tab.js("plain.value"))
    finally: tab.close(); h.close(); lc.stop()


def more(P, tab, box, shows, flow, said):
    """What Neon, looking for gaps, found: letters for signs, signs that cannot be read, spaces in front, an empty entry, and the cursor going elsewhere in the middle."""
    ways = ("at once", lambda r, t: P.set(r, t)), ("while it is written", flow)
    for how, put in ways:
        for text in ("Buy:\n1. milk\n2. eggs\nThanks", "9. nine\n10. ten\nDone", "- [ ] milk\n- [x] eggs\n- [ ] tea", "- fruit\n  - apple\n  - pear\n- bread", "- milk\n- eggs\n\nThanks", "- milk\n- eggs\n", "1. milk\n2. eggs\n- tea\n- jam"):
            why = said(lambda: put(box("Readme"), text)); check(f"Readme, {how}: {text!r} stands there as it was said", not why and shows("Readme") == text.rstrip("\n"), (why, shows("Readme")))
        why = said(lambda: put(box("Notes"), "- milk\n- eggs\n")); check(f"Notes, {how}: a new line at the end of the list leaves no sign behind", not why and shows("Notes") == "• milk\n• eggs", (why, shows("Notes")))
        tab.js("drawn=1;lines=[''];show()"); why = said(lambda: put(box("Notes"), "- milk\n- eggs\n\nThanks")); check(f"dots that are drawn and cannot be read, {how}: none twice", not why and shows("Notes") == "• milk\n• eggs\n\nThanks", (why, shows("Notes"))); tab.js("drawn=0;lines=[''];show()")
    for name, sign in (("Readme", "2."), ("Notes", "2."), ("Message", "2.")):
        said(lambda: P.set(box(name), "1. milk\n2. eggs")); why = said(lambda: P.add(box(name), "\nThanks")); check(f"{name}: a line behind a numbered list, and no number is left in front of it", not why and shows(name) == "1. milk\n2. eggs\nThanks", (why, shows(name)))
    for name, js, want in (("Notes", "lines=['• milk','• '];show()", "• milk\n• jam"), ("Readme", "readme.value='- milk\\n- '", "- milk\n- jam"), ("Message", "plain.value='Version\\n5.'", "Version\n5.\njam")):
        for how, put in (("at once", lambda r, t: P.add(r, t)), ("while it is written", lambda r, t: flow(r, t, True))):
            tab.js(js); time.sleep(.2); why = said(lambda: put(box(name), "jam")); check(f"{name}, {how}: {'behind a sign that waits for it' if name != 'Message' else 'a number at the end that is no sign'}", not why and shows(name) == want, (why, shows(name)))
    # he goes away in the middle of it: into another box, and into the address field
    long = "\n".join(f"- item {i}" for i in range(12)); clean = page.clean
    for how, put in ways:
        for where in ("another box", "the address field"):
            tab.js("lines=[''];show();plain.value='1. Mine'"); real, n = P.chord, [0]
            def chord(keys):
                real(keys); n[0] += keys == "shift+enter"
                if n[0] == 4: n[0] = 99; tab.js("plain.focus();plain.setSelectionRange(7,7)") if where == "another box" else real("ctrl+l"); time.sleep(.15)
            P.chord = chord; url = page.field(P.at["window_id"]).GetCurrentPropertyValue(page.VALUE)
            try: why = said(lambda: put(box("Notes"), long)) if how == "at once" else said(lambda: put(box("Notes"), long))
            finally: del P.chord
            now, at_ = tab.js("plain.value"), page.field(P.at["window_id"]).GetCurrentPropertyValue(page.VALUE); whole = shows("Notes") == long.replace("- ", "• ")
            check(f"he goes to {where} in the middle, {how}: nothing goes there, and it is all in its box or he is told", now == "1. Mine" and at_ == url and (why or whole), (now, at_, why, shows("Notes")))
            real("escape"); box("Notes")
    # he goes to something that is no box: a button, which a new line would press, and a list of mails that says for itself where its cursor is
    tab.js("mail.insertAdjacentHTML('afterend','<button id=send>Send</button><div id=inbox role=listbox tabindex=0 aria-activedescendant=m1><div id=m1 role=option>Mail 1</div></div>');for(const e of [send,inbox]){e.got=[];e.addEventListener('keydown',x=>e.got.push(x.key))}send.sent=0;send.onclick=()=>send.sent++;notes.setAttribute('aria-haspopup','listbox')")
    lots = "\n".join(f"line {i}" for i in range(12))
    for name, text, begins in (("Notes", long, ""), ("Notes", long, "Buy:"), ("Message", lots, ""), ("Message", lots, "Buy:")):
        for how, put in (("at once", (lambda r, t: P.add(r, t)) if begins else ways[0][1]), ("while it is written", (lambda r, t: flow(r, t, True)) if begins else flow)):
            for where, id_ in (("a button", "send"), ("a list of mails", "inbox")):
                tab.js("lines=[''];show();plain.value='';send.got.length=inbox.got.length=send.sent=0"); begins and P.set(box(name), begins); real, n = P.chord, [0]
                def chord(keys):
                    real(keys); n[0] += keys == "shift+enter"
                    if n[0] == 4: n[0] = 99; tab.js(id_ + ".focus()"); time.sleep(.15)
                P.chord = chord
                try: why = said(lambda: put(box(name), text))
                finally: del P.chord
                got = tab.js("[send.sent,send.got.join(),inbox.got.join()].join('|')"); whole = shows(name) == (begins + "\n" + text).strip().replace("- ", "• " if name == "Notes" else "- ")
                check(f"{name}{', behind what is there' if begins else ''}: he goes to {where} in the middle, {how}: no key goes there, and it is all in its box or he is told", got == "0||" and (why or whole), (got, why, shows(name)))
    for name, begins, text in (("Notes", "Buy:", "line 1\nline 2"), ("Notes", "", "line 1\nline 2\nline 3"), ("Message", "Buy:", "line 1\nline 2"), ("Message", "", "line 1\nline 2\nline 3")):
        for how, put in (("at once", (lambda r, t: P.add(r, t)) if begins else ways[0][1]), ("while it is written", (lambda r, t: flow(r, t, True)) if begins else flow)):
            tab.js("lines=['Hello'];show();plain.value='Hello';send.got.length=send.sent=0"); begins and P.set(box(name), begins); real, left = (P.chord, "chord") if begins else (P.mark, "mark"), [1]
            def leaves(*a):
                real[0](*a)
                if left and (real[1] == "mark" or a[0] == "ctrl+end"): left.pop(); tab.js("send.focus()"); time.sleep(.15)
            setattr(P, real[1], leaves)
            try: why = said(lambda: put(box(name), text))
            finally: delattr(P, real[1])
            got = tab.js("[send.sent,send.got.join()].join('|')"); check(f"{name}, {how}: he clicks on a button before the first letter of {(begins + ' ...').strip()!r}: it is not pressed", got == "0|" and not left and (why or shows(name) == (begins + "\n" + text).strip()), (got, why, shows(name)))
    tab.js("send.remove();inbox.remove();notes.removeAttribute('aria-haspopup')")
    # he clicks into an earlier line of the very same box, just before a sign is taken away again
    for name, js, begins, mine in (("Readme", "readme.setSelectionRange(12,12)", "Dear Ada, my own words\n", "Dear Ada, my own words"), ("Readme", "readme.setSelectionRange(0,0)", "Dear Ada, my own words\n", "Dear Ada, my own words"), ("Readme", "readme.setSelectionRange(8,8)", "", "1. milk\n2. eggs"),
                                   ("Notes", "(r=>{r.setStart(notes.children[0].firstChild,5);r.collapse(true);getSelection().removeAllRanges();getSelection().addRange(r)})(document.createRange())", "", "1. milk\n2. eggs")):
        for how, put in (("at once", (lambda r, t: P.add(r, t)) if begins else ways[0][1]), ("while it is written", (lambda r, t: flow(r, t, True)) if begins else flow)):
            tab.js("lines=[''];show();readme.value='';keys.length=0"); begins and tab.js(f"readme.value={begins!r}"); real, left = P.signed, [1]
            def goes(*a):
                got = real(*a)
                if left and got == "3.": left.pop(); tab.js(js); time.sleep(.08)
                return got
            P.signed = goes
            try: why = said(lambda: put(box(name), "1. milk\n2. eggs\nThanks"))
            finally: del P.signed
            now = tab.js({"Notes": "lines.join('\\n')", "Readme": "readme.value"}[name]); check(f"{name}, {how}: he clicks into an earlier line of the same box ({js[24:-1] if name == 'Readme' else 'the first one'}): not a letter of his is taken away, and he is told", not left and mine in now and "1. milk\n2. eggs" in now and "another line" in why, (left, now, why))
    # the same at the very last moment: after it was looked where he is, and after the sign was marked
    for moment in ("further_up", "chord"):
        for spot in (12, 24, 27):
            for how, put in (("at once", lambda r, t: P.add(r, t)), ("while it is written", lambda r, t: flow(r, t, True))):
                tab.js("readme.value='Dear Ada, my own words\\n'"); time.sleep(.2); real, left = getattr(P, moment), [1]
                def goes(*a):
                    got = real(*a)
                    if left and (moment != "chord" or a[0] == "shift+home"): left.pop(); tab.js(f"readme.focus();readme.setSelectionRange({spot},{spot})"); time.sleep(.08)
                    return got
                setattr(P, moment, goes)
                try: why = said(lambda: put(box("Readme"), "1. milk\n2. eggs\nThanks"))
                finally: delattr(P, moment)
                now = tab.js("readme.value"); check(f"Readme, {how}: he clicks at letter {spot} of the same box {'before' if moment != 'chord' else 'after'} the sign is marked: not a letter is taken away, and he is told", not left and now.startswith("Dear Ada, my own words") and "\n1. milk\n2. eggs\n" in now and "another line" in why, (left, now, why))
    # or into another box, right after the sign was marked: there the last letter of his would go
    for how, put in (("at once", lambda r, t: P.add(r, t)), ("while it is written", lambda r, t: flow(r, t, True))):
        tab.js("readme.value='Dear Ada';plain.value='DRAFT'"); real, left = P.chord, [1]
        def goes(keys):
            real(keys)
            if left and keys == "shift+home": left.pop(); tab.js("plain.focus();plain.setSelectionRange(5,5)"); time.sleep(.08)
        P.chord = goes
        try: why = said(lambda: put(box("Readme"), "1. milk\n2. eggs\nThanks"))
        finally: del P.chord
        now = tab.js("plain.value"); check(f"Readme, {how}: he clicks into another box after the sign is marked: nothing is taken away there", not left and now == "DRAFT", (left, now, why, tab.js("readme.value")))
    # he clicks beside the box, in a dialog that can have the cursor itself, or on a button of the editor
    tab.js("window.ask=document.createElement('div');ask.setAttribute('role','dialog');ask.tabIndex=-1;ask.got=[];notes.before(ask);ask.append(notes);const b=document.createElement('button');b.id='bold';b.textContent='Bold';ask.append(b);ask.addEventListener('keydown',e=>{if(e.target!=notes)ask.got.push(e.key)});ask.addEventListener('keypress',e=>{if(e.target!=notes)ask.got.push(e.key)});show()"); time.sleep(.6)
    for where in ("ask", "bold"):
        for how, put in ways:
            tab.js("lines=[''];show();ask.got.length=0"); real, n = P.chord, [0]
            def chord(keys):
                real(keys); n[0] += keys == "shift+enter"
                if n[0] == 3: n[0] = 99; tab.js(where + ".focus()"); time.sleep(.15)
            P.chord = chord
            try: why = said(lambda: put(box("Notes"), long))
            finally: del P.chord
            got = tab.js("ask.got.join()"); check(f"he clicks {'beside the box in its dialog' if where == 'ask' else 'on a button in that dialog'}, {how}: no key goes there, and it is all in its box or he is told", got == "" and n[0] >= 99 and (why or shows("Notes") == long.replace("- ", "• ")), (got, why, shows("Notes")))
    tab.js("ask.before(notes);ask.remove();show()")
    # a box around the part that is written in: Chrome calls that one a group, and says that it is only to be read. The cursor goes nowhere at all then
    tab.js("window.outer=document.createElement('div');outer.setAttribute('role','textbox');outer.ariaMultiLine='true';outer.ariaLabel='Outer';outer.innerHTML='<div id=inner contenteditable=true style=\"height:120px\"></div>';notes.before(outer);window.stray=[];document.body.addEventListener('keydown',e=>{if(e.target==document.body)stray.push(e.key)});document.body.addEventListener('keypress',e=>{if(e.target==document.body)stray.push(e.key)})"); time.sleep(.6)
    for how, put in (("at once", lambda r, t: P.set(r, t)), ("behind what is there", lambda r, t: P.add(r, t)), ("while it is written", flow)):
        try: r = box("Outer")
        except StopIteration: check("the box around a box is found", False, [x["label"] for x in P.body]); break
        tab.js("inner.innerText='Hi';stray.length=0"); real, n = P.chord, [0]
        def chord(keys):
            real(keys); n[0] += keys == "shift+enter"
            if n[0] == 2: n[0] = 99; tab.js("inner.blur()"); time.sleep(.15)
        P.chord = chord
        try: why = said(lambda: put(r, lots))
        finally: del P.chord
        got = tab.js("stray.join()"); check(f"a box around a box, and he clicks on the empty page, {how}: no key goes there, and it is all in its box or he is told", got == "" and n[0] >= 99 and (why or tab.js("inner.innerText").strip().endswith("line 11")), (got, n, why, tab.js("inner.innerText")[:200]))
    # the box loses the cursor before the first letter
    for name, inside in (("Outer", "inner"), ("Notes", "notes"), ("Message", "plain")):
        for how, put in (("at once", lambda r, t: P.set(r, t)), ("behind what is there", lambda r, t: P.add(r, t)), ("while it is written", lambda r, t: flow(r, t, True))):
            tab.js("inner.innerText='Hi';lines=['Hi'];show();plain.value='Hi';stray.length=0"); time.sleep(.2); moment = "mark" if how == "at once" else "chord"; real, left = getattr(P, moment), [1]
            def leaves(*a):
                real(*a)
                if left and (moment == "mark" or a[0] == "ctrl+end"): left.pop(); tab.js(inside + ".blur()"); time.sleep(.1)
            setattr(P, moment, leaves)
            try: why = said(lambda: put(box(name), "line 1\nline 2"))
            finally: delattr(P, moment)
            got = tab.js("stray.filter(x=>x!='Backspace').join()"); check(f"{name} loses the cursor before the first letter, {how}: no key goes to the page, and he is told or it is all there", got == "" and not left and (why or tab.js({"Outer": "inner.innerText", "Notes": "lines.join('\\n')", "Message": "plain.value"}[name]).strip().endswith("line 1\nline 2")), (got, left, why))
    tab.js("outer.remove()")
    # an editor that counts for itself, whatever is typed
    tab.js("window.own=()=>{let n=0;const was=lines.join();lines=lines.map(x=>{const m=x.match(/^(\\d+)\\. (.+)$/s);return m?++n+'. '+m[2]:x});if(lines.join()!=was)show()};window.beat=new MutationObserver(own);beat.observe(notes,{childList:true})")
    for how, put in ways:
        tab.js("lines=[''];show()"); why = said(lambda: put(box("Notes"), "1. First\n3. Third")); check(f"an editor that makes 2 of his 3, {how}: he is told what the box shows", "2. Third" in why and "2. Third" in shows("Notes"), (why, shows("Notes")))
        tab.js("lines=[''];show()"); why = said(lambda: put(box("Notes"), "1. First\n1. Second\n1. Third")); check(f"  and 1, 2, 3 for 1, 1, 1 is what he meant", not why and shows("Notes") == "1. First\n2. Second\n3. Third", (why, shows("Notes")))
    tab.js("beat.disconnect();lines=[''];show()"); real = P.keeps_numbers
    def late(*a): tab.js("lines=['1. First','2. Third'];show()"); time.sleep(1.2); return False
    P.keeps_numbers = late
    try: why = said(lambda: P.set(box("Notes"), "1. First\n3. Third"))
    finally: del P.keeps_numbers
    check("  it does that when all the time is up: he is told what the box shows now, or it is right after all", "2. Third" in why or not why and shows("Notes").strip().endswith("1. First\n3. Third"), (why, shows("Notes")))
    P.set(box("Notes"), "1. old\n2. older"); why = said(lambda: P.add(box("Notes"), "1. milk\n2. eggs")); check("a list with numbers behind one with numbers: the editor goes on with 3 and 4, and that is fine", not why and shows("Notes") == "1. old\n2. older\n3. milk\n4. eggs", (why, shows("Notes"))); tab.js("lines=[''];show()")
    # a sign that waits, and more than one line for it
    for name, js in (("Notes", "lines=['• milk','• '];show();notes.focus()"), ("Readme", "readme.value='- milk\\n- '")):
        for text, want in (("jam\n- salt", "• milk\n• jam\n• salt"), ("- jam\n- salt", "• milk\n• jam\n• salt"), ("jam\nThanks", "• milk\n• jam\nThanks"), ("  - pear", "• milk\n• pear"), ("jam\n- salt\nThanks", "• milk\n• jam\n• salt\nThanks")):
            for how, put in (("at once", lambda r, t: P.add(r, t)), ("while it is written", lambda r, t: flow(r, t, True))):
                tab.js(js); time.sleep(.2); why = said(lambda: put(box(name), text)); now = shows(name).replace("- ", "• ") if name == "Readme" else shows(name)
                check(f"{name}, {how}: {text!r} behind a sign that waits", not why and now == want, (why, now))
    for text, want in (("- [x] eggs", "- milk\n- [x] eggs"), ("- [ ] eggs", "- milk\n- [ ] eggs"), ("1. step", "- milk\n1. step"), ("\nHi", "- milk\nHi")):
        for how, put in (("at once", lambda r, t: P.add(r, t)), ("while it is written", lambda r, t: flow(r, t, True))):
            tab.js("readme.value='- milk\\n- [ ] '"); time.sleep(.2); why = said(lambda: put(box("Readme"), text)); check(f"Readme, {how}: {text!r} behind a box to tick that waits", not why and shows("Readme") == want, (why, shows("Readme")))
            tab.js("readme.value='- milk\\n-\\n   '"); time.sleep(.2); why = said(lambda: put(box("Readme"), "- jam")); now = tab.js("readme.value"); check(f"Readme, {how}: a line of spaces behind the sign: that one waits for nothing, and the new line keeps its own", not why and now.startswith("- milk\n-\n   ") and now.endswith("\n- jam"), (why, now))
    # dots that are drawn, and texts that themselves begin with something like a sign
    for how, put in ways:
        for text in ("- *important*\n- eggs", "- -5 degrees\n- -7 degrees\n- 3 degrees", "- [ ] milk\n- [ ] eggs\n- [x] tea", "- milk\n1. step", "- milk\n1. step\n2. next\n3. last", "1. step\n2. next\n- milk\n- eggs"):
            tab.js("drawn=1;lines=[''];show()"); why = said(lambda: put(box("Notes"), text)); check(f"dots that are drawn, {how}: {text!r} arrives", not why and shows("Notes") == "\n".join("• " + x[2:] if x[0] == "-" else x for x in text.split("\n")), (why, shows("Notes")))
    tab.js("drawn=0;lines=[''];show()")
    tab.js("notes.insertAdjacentHTML('afterend','<div id=folk role=listbox><div id=bob role=option>Bob</div></div>');notes.setAttribute('aria-controls','folk');notes.ariaExpanded='true';lines=[''];show();notes.setAttribute('aria-activedescendant','bob')")
    why = said(lambda: flow(box("Notes"), "- milk\n- eggs")); check("a list is open under the box while it is written: it goes on", not why and shows("Notes") == "• milk\n• eggs", (why, shows("Notes"))); tab.js("folk.remove();['aria-controls','aria-expanded','aria-activedescendant'].map(x=>notes.removeAttribute(x));lines=[''];show()")


# ---- a page that shows late what a key did: the sign of the line that comes goes away, and never what he wrote above it
class Slow(page.Page):
    fox, signs = False, None

    def __init__(self, lines, behind):
        self.lines, self.behind, self.told = lines, behind, [(0, "\n".join(lines))]

    def bare(self): return [text for at, text in self.told if at <= time.perf_counter() - self.behind or not at][-1]
    def value_of(self, box): return self.bare().strip()
    def bare_line(self, box): return self.bare().rpartition("\n")[2]
    def astray(self, box): return False
    further_up = astray
    def only_a_sign(self, box): return True
    def chord(self, keys): assert keys == "shift+home"

    def key(self, name):
        assert name == "backspace"
        if self.lines[-1]: self.lines[-1] = ""
        else: self.lines.pop()
        self.told.append((time.perf_counter(), "\n".join(self.lines)))


for behind in (0, .12, .2, .35):
    P, why = Slow(["• milk", "• eggs", "• "], behind), ""
    try: P.unsign(None)
    except page.Stop as e: why = str(e)
    check(f"a page that is {behind:g} s late: his last entry stays", P.lines == ["• milk", "• eggs", ""] and not why, (P.lines, why))
P, why = Slow(["• milk", "• eggs", "• "], 9), ""
try: P.unsign(None)
except page.Stop as e: why = str(e)
check("a page that never shows it: one press, and he hears of it", P.lines == ["• milk", "• eggs", ""] and "did not show" in why, (P.lines, why))
for want, now in (("- milk\nThanks", "• milkThanks"), ("- milk\n- eggs\nSee you", "• milk\n• eggsSee you"), ("- call Bob", "• callBob")):
    check(f"{want!r} and the box shows {now!r}: a lost space or line is noticed", not page.same(want, now))


if "words" not in sys.argv: boxes()
print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
