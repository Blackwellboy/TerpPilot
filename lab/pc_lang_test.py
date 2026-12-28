"""PCs in other languages and countries: how old programs write letters, what Windows calls its own buttons, how a date box shows its time and its year.

    python lab/pc_lang_test.py                     stand-ins only. Reads nothing of his, changes nothing on this PC
"""
from here import SCRATCH
import re, sys
from pathlib import Path
SRC = Path(__file__).resolve().parent.parent / "src"
sys.path[:0] = [str(SRC)]; sys.stdout.reconfigure(encoding="utf-8")
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


class With:
    """Something else in this place for a while."""
    def __init__(self, thing, **new): self.thing, self.new = thing, new
    def __enter__(self): self.old = {k: getattr(self.thing, k) for k in self.new}; [setattr(self.thing, k, v) for k, v in self.new.items()]
    def __exit__(self, *_): [setattr(self.thing, k, v) for k, v in self.old.items()]


def old_files():
    import bulk, lists, native, papers, pc, privacy
    if hasattr(native, "ansi"):
        class K: GetACP = staticmethod(lambda: 65001)
        check("this PC's own way of writing", native.ansi() == ("cp1252" if native.k.GetACP() == 65001 else "mbcs"), native.ansi())
        with With(native, k=K): check("Windows set to UTF-8: the western one", native.ansi() == "cp1252")
    for land, code, word in (("Russian", "cp1251", "Сбербанк"), ("Polish", "cp1250", "Śląski Żubr"), ("Japanese", "cp932", "三井住友銀行"), ("German", "cp1252", "Müller")):
        home = Path(SCRATCH) / f"lang {code}"; home.mkdir(exist_ok=True); f = home / "old.txt"; f.write_bytes(f"{word}\r\nNetflix\r\n".encode(code))
        with With(native, ansi=lambda code=code: code) if hasattr(native, "ansi") else With(native), With(pc, OLD=code):
            if hasattr(privacy, "ansi"): privacy.ansi = native.ansi
            owner = next(c for c in vars(privacy).values() if isinstance(c, type) and "written" in vars(c)); x = object.__new__(owner); x.path = f
            check(f"{land} PC: the list of private names, saved by an old editor", word in x.written(), x.written())
            check(f"{land} PC: the notes", pc.Notes(f).lines()[0] == word, pc.Notes(f).lines())
            got = list(papers.plain(str(f), "txt")); check(f"{land} PC: a document", got[0][1] == word, got)
            b = object.__new__(bulk.Bulk); b.host = type("Host", (), {"private": lambda *_: None, "system": None})(); sheet = home / "names.csv"; sheet.write_bytes(f"Name;City\r\n{word};X\r\n".encode(code))
            got = b.table(str(sheet)); check(f"{land} PC: the rows of a sheet that Excel saved as CSV", got == [["Name", "City"], [word, "X"]], got)
            k = object.__new__(lists.Lists); k.path = lambda name: f; got = k.load("shopping"); check(f"{land} PC: a list of his, and how it is written back", got[2][0].strip() == word and "".join(got[2]).encode(got[3]) == got[1], got)


def commands():
    import workers
    utf, oem = "ready: Größe ✓", " Verzeichnis von C:\\Ü".replace("Ü", "ü")
    got = workers.printed(utf.encode() + b"\n" + oem.encode("oem") + b"\n") if hasattr(workers, "printed") else (utf.encode() + b"\n" + oem.encode("oem")).decode("utf-8", "replace")
    check("a command that writes both ways", got == f"{utf}\n{oem}\n", got)
    import os
    r, w_ = os.pipe(); os.write(w_, oem.encode("oem")); os.close(w_)
    class K:
        WaitForSingleObject = GetExitCodeProcess = CloseHandle = staticmethod(lambda *_: 0)
    with With(workers, k=K, end=lambda job: None): got = workers.follow(r, type("P", (), dict(process=0, thread=0))(), None, 1)
    check("what comes out of the box", got[1] == oem, got)
    import tempfile
    line = "ü" * 50 + "é日本"; long = tempfile.mktemp()
    with open(long, "wb") as f: f.write(b"x" + (line + "\n").encode() * (40_000_000 // len((line + "\n").encode())))
    with With(workers, k=K, end=lambda job: None): got = workers.follow(long, type("P", (), dict(process=0, thread=0))(), None, 1)[1]
    os.remove(long); odd = {x for x in got.lstrip("x").split("\n") if set(x) - set(line)}; check("so much that the middle is left out: no letter beside the gap turns into others", len(got) < 14e6 and not odd, odd)


class Box:
    """Windows' own box for a date or a time, without a window: up and down change one field, right goes to the next."""
    def __init__(self, shows, **at): self.shows, self.at, self.n, self.presses = shows, at, 0, 0; self.fields = [x for x in re.findall(r"\{(\w+)", shows)]
    def text(self, _=0): return self.shows.format(**self.at)
    def press(self, _, key):
        import knobs
        self.presses += 1
        name = self.fields[self.n]; low, high = dict(y=(1601, 9999), m=(1, 12), d=(1, 28), h=(0, 23), mi=(0, 59), s=(0, 59))[name]
        if key == knobs.RIGHT: self.n = (self.n + 1) % len(self.fields)
        else: self.at[name] = (self.at[name] - low + (1 if key == knobs.UP else -1)) % (high - low + 1) + low


def dates():
    import knobs
    def go(box, value, **said):
        knobs.months(); was = knobs.months.day_first; knobs.months.day_first = True
        def put():
            try: knobs.date(1, value)
            except ValueError as e: return str(e)
            return box.text()
        real = knobs.local
        try:
            with With(knobs, text_of=box.text, press=box.press, rect=lambda h: (0, 0, 9, 9), tap=lambda *a: None, local=lambda what: said.get(f"x{what:x}", real(what))): return put()
        finally: knobs.months.day_first = was
    got = go(Box("{h}.{mi:02}.{s:02}", h=9, mi=5, s=0), "14:30", x1e="."); check("a Finnish PC: a time box that shows 9.05.00", got == "14.30.00", got)
    got = go(Box("{d}.{m}.{y} {h}.{mi:02}", d=3, m=4, y=2026, h=9, mi=5), "2026-05-12 14:30", x1e="."); check("a Danish PC: day and time in one box", got == "12.5.2026 14.30", got)
    got = go(Box("{d}.{m:02}.{y}", d=3, m=4, y=2026), "2026-05-12", x1e="."); check("and one with a day only stays a day", got == "12.05.2026", got)
    got = go(Box("{h:02}:{mi:02}:{s:02}", h=9, mi=5, s=0), "14:30", x1e=":"); check("a German PC, as before", got == "14:30:00", got)
    got = go(Box("{d}/{m}/{y}", d=25, m=12, y=2569), "2027-01-15"); check("a Thai PC: 2027 is 2570 there", got == "15/1/2570", got)
    box = Box("{d}/{m}/{y}", d=6, m=7, y=1448); got = go(box, "2027-01-15"); check("a Saudi PC: another calendar is said, and nothing is touched", "another calendar" in got and not box.presses, (got, box.presses))


def frames():
    import pilot
    made = getattr(pilot, "captions", None); words = {900: "Minimieren", 901: "Maximieren", 903: "Verkleinern", 905: "Schließen"}
    names, shut = made(0x407, words.get) if made else (pilot.CAPTION, {"Close"})
    rows = [dict(element_index=n, role=r, label=t) for n, (r, t) in enumerate((("TitleBar", "Spiel"), ("MenuBar", "System"), ("MenuItem", "System"), ("Button", "Minimieren"), ("Button", "Verkleinern"), ("Button", "Schließen")))]
    class Hands: call = staticmethod(lambda *_, **__: dict(ok=True, data=dict(snapshot_id=1, elements=[dict(r) for r in rows], window_title="Spiel", app_name="spiel.exe")))
    with With(pilot, CAPTION=names):
        got = pilot.Window(Hands, 1, 1).read(); check("a German PC: a window with nothing but its frame paints itself, so its picture is read", got.blind, got.rows)
        rows.append(dict(element_index=9, role="Button", label="Neues Spiel")); check("and one with a button of its own does not", not pilot.Window(Hands, 1, 1).read().blind)
    if made:
        check("in English nothing else counts", made(0x409, words.get) == (pilot.ENGLISH, {"Close"}))
        names, shut = made(0x415, lambda n: ""); check("without Windows' own words the usual ones do", "Przywróć" in names and "Zamknij" in shut and "" not in names | shut, names)
        check("which of them closes the window", made(0x407, words.get)[1] >= {"Schließen", "Close"} and "Minimieren" not in made(0x407, words.get)[1])


def sliders():
    import listen, page
    class El:
        def __init__(s, name, kind=""): s.CurrentName, s.CurrentClassName = name, kind
        def GetCurrentPattern(s, _): return s
        def QueryInterface(s, _): return s
    class Doc:
        def __init__(s, *els): s.els = els; s.Length = len(els); s.GetElement = lambda i: els[i]
        FindAll = lambda s, *_: s
    a = type("A", (), dict(CreatePropertyCondition=lambda *_: None))()
    for land, seek, loud in (("Russian", "Ползунок поиска", "Громкость"), ("Japanese", "シーク バー", "音量"), ("German", "Suchleiste", "Lautstärke"), ("English", "Seek slider", "Volume")):
        time_, level = El(seek, "ytp-progress-bar"), El(loud, "ytp-volume-panel")
        w = type("W", (), dict(doc=Doc(time_, level), url="https://www.youtube.com/watch?v=a", sounding=lambda s: False))()
        with With(page, client=lambda: a):
            got = page.Page.player(w) if hasattr(page, "Page") else next(c for c in vars(page).values() if isinstance(c, type) and "player" in vars(c)).player(w)
            check(f"YouTube in {land}: its volume", got is level, got and got.CurrentName)
            bar = next(c for c in vars(listen).values() if isinstance(c, type) and "bar" in vars(c)).bar(None, w); check(f"YouTube in {land}: how far the video is", bar and bar[0] is time_, bar)


def devices():
    import system
    from types import SimpleNamespace as N
    def pick(every, to, flow=0):
        now = [next((i for i, _, on in every if on), None)]; s = object.__new__(system.System)
        s.sound, s.host = N(all=lambda f: [(i, n, i == now[0]) for i, n, _ in every], use=lambda i: now.__setitem__(0, i)), N()
        with With(system.undo, setting=lambda *a, **k: None):
            try: said = s.do_output(dict(to=to), None, flow)
            except system.Trouble as e: return str(e)
        return said or now[0]
    for land, first, second, word in (("Russian", "Динамики (Realtek)", "Наушники", "наушники"), ("Greek", "Ηχεία (Realtek)", "Ακουστικά", "ακουστικά"), ("Chinese", "扬声器 (Realtek)", "耳机", "耳机"), ("Thai", "ลำโพง (Realtek)", "หูฟัง", "หูฟัง")):
        got = pick([(1, first, True), (2, second, False)], word); check(f"{land} PC: a sound device by its name", got == 2, got)
    got = pick([(1, "Микрофон (Realtek)", True), (2, "Микрофон (USB Device)", False)], "микрофон USB", 1); check("two microphones that begin alike: the one with more of his words", got == 2, got)
    got = pick([(1, "Динамики (USB)", True), (2, "Наушники (USB)", False)], "usb"); check("and when nothing tells them apart he is asked", "more than one" in str(got), got)
    check("a plain name stays as it was", [system.simple(x) for x in ("msedge.exe", "Realtek(R) Audio_2", "DualSense\u2122", None)] == ["msedge", "realtek r audio 2", "dualsense", "none"])
    check("a Turkish capital i, and letters written in two pieces", system.simple("\u0130stanbul") == "istanbul" and system.simple("Mu\u0308ller") == system.simple("M\u00fcller") == "m\u00fcller")
    s = object.__new__(system.System); s.windows = lambda: [(1, 1, "mystery.exe", "Блокнот"), (2, 2, "weixin.exe", "微信")]
    got = [(s.match(x) or [None])[0] for x in ("блокнот", "微信", "Почта")]; check("a window by its Russian or Chinese name", got == [1, 2, None], got)


def explorer():
    import pilot
    from types import SimpleNamespace as N
    T = pilot.TerpPilot.__new__(pilot.TerpPilot); T.typed, T.guest, T.memory, T.filled, T.looked, T.spoken = None, None, None, {}, {}, "delete these"; T.emit = lambda *a, **k: print(a, k)
    def card(labels, marked, shown=40):
        rows = {n: dict(role="ListItem", label=f"{n}.txt", selected=n in marked) for n in range(shown)}
        return T.beside(dict(do="key", keys="shift+delete"), N(rows=rows, labels=labels, app="explorer.exe", title="X", text="\n".join(labels), at=dict(window_id=1)), "Press shift+delete").get("head")
    for land, foot in (("German", ["500 Elemente", "120 Elemente ausgewählt", "2,5 MB"]), ("Russian", ["Элементов: 500", "Выбрано 120 элементов", "2,5 МБ"]), ("Chinese", ["500 个项目", "选中 120 个项目", "2.5 MB"]), ("Japanese", ["500 個の項目", "120 個の項目を選択 2.5 MB"])):
        got = card(foot, range(40)); check(f"{land} Explorer: more are chosen than can be seen", got == "Delete 120 items or more?", got)
        got = card(foot, [0]); check(f"{land} Explorer: one of them in view", got == "Delete 120 items or more?", got)
    got = card(["1\u202f500 éléments", "1\u202f200 éléments sélectionnés"], range(40)); check("French: 1 200 is not 1", got == "Delete 1200 items or more?", got)
    for how, labels, marked, want in (("no line at the foot", [], range(40), "Delete 40 items or more?"), ("less than can be seen is not believed", ["500 Elemente", "3 Elemente ausgewählt"], range(40), "Delete 40 items or more?"),
            ("headings of groups, sizes and dates are no count", ["Heute (500)", "Gestern (120)", "500 KB", "120 KB", "03.04.2026 09:10", "05.06.2026 09:10"], range(40), "Delete 40 items or more?"),
            ("two lines that could be it", ["500 Elemente", "120 Elemente ausgewählt", "90 Bilder"], range(40), "Delete 40 items or more?"), ("all in view", ["40 Elemente", "3 Elemente ausgewählt"], range(4, 7), "Delete 3 items?"),
            ("English as before", ["500 items", "120 items selected"], range(40), "Delete 120 items?")):
        got = card(labels, marked); check(f"Explorer: {how}", got == want, got)


def marks():
    import knobs
    knobs.months(); was, knobs.months.day_first = knobs.months.day_first, False
    got = knobs.when("3.4.2026 г."); knobs.months.day_first = was; check("dots mean the day first, also with a letter of another script behind it", got == dict(d=3, m=4, y=2026), got)
    thai = "มกราคม กุมภาพันธ์ มีนาคม เมษายน พฤษภาคม มิถุนายน กรกฎาคม สิงหาคม กันยายน ตุลาคม พฤศจิกายน ธันวาคม".split(), "ม.ค. ก.พ. มี.ค. เม.ย. พ.ค. มิ.ย. ก.ค. ส.ค. ก.ย. ต.ค. พ.ย. ธ.ค.".split(), "ก่อนเที่ยง", "หลังเที่ยง"
    hindi = "जनवरी फ़रवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्तूबर नवंबर दिसंबर".split(), "जन॰ फ़र॰ मार्च अप्रैल मई जून जुल॰ अग॰ सित॰ अक्तू॰ नव॰ दिस॰".split(), "पूर्वाह्न", "अपराह्न"
    kept = {k: getattr(knobs.months, k) for k in ("names", "day_first", "noon") if hasattr(knobs.months, k)}
    try:
        for land, (long, short, am, pm) in (("Thai", thai), ("Hindi", hindi)):
            def local(what): return long[what - 0x38] if 0x38 <= what < 0x44 else short[what - 0x44] if 0x44 <= what < 0x50 else long[what - 0x10000038] if what >= 0x10000038 else {0x1F: "d/m/yyyy", 0x28: am, 0x29: pm}[what]
            if hasattr(knobs.months, "names"): del knobs.months.names
            with With(knobs, local=local):
                for kind, names in (("long", long), ("short", short)):
                    got = [knobs.when(f"15 {n} 2027") for n in names]; check(f"{land}: every month, {kind}", got == [dict(d=15, m=i + 1, y=2027) for i in range(12)], got)
                got = knobs.when(f"15/1/2027 2:30 {pm}"); check(f"{land}: the afternoon", got == dict(h=2, mi=30, pm=1, d=15, m=1, y=2027), got)
                got = knobs.when("May 12, 2026 2 PM"); check(f"{land}: English still works", got == dict(m=5, d=12, y=2026, h=2, pm=1), got)
    finally:
        if hasattr(knobs.months, "names"): del knobs.months.names
        for k, v in kept.items(): setattr(knobs.months, k, v)


def shares():
    import pulse
    def far(title):
        p = object.__new__(pulse.Pulse)
        with With(pulse.native, kind=lambda h: "OperationStatusWindow"): got = p.jobs(dict(who={}), [(1, 1, "explorer.exe", title)])
        return got[0][2] if got else None
    got = [far(x) for x in ("%50 tamamlandı", "50\u202f% terminé", "50\u00a0% abgeschlossen", "% 50 osatuta", "50% complete", "50 % fertig", "%50,5 tamam")]; check("how far it is, in Turkish, French, German, Basque and English", got == [50] * 7, got)
    got = [far(x) for x in ("resim.psd (%75)", "resim.psd @ %66,7", "image.psd @ 66,7\u202f%", "plum (75%)", "my%20file.txt", "a %20b", "%PATH%", "%500")]; check("how big a picture is shown, and other uses of the sign, are not", got == [None] * 8, got)


def voices():
    import comtypes, speech, tongue
    from types import SimpleNamespace as N
    class Token:
        def __init__(s, name, lcid): s.name, s.lcid = name, lcid
        def GetAttribute(s, _):
            if s.lcid is None: raise comtypes.COMError(-1, "", None)
            return s.lcid
    def engine(*tokens, name=""):
        e = speech.Engine.__new__(speech.Engine); e.found = list(tokens); e.names, e.name, e.code, e.voice, e.sound, e.title = [t.name for t in tokens], name, None, N(Voice=None), lambda t: None, ""
        return e
    katja, zira = Token("Microsoft Katja - Deutsch (Deutschland)", "407"), Token("Microsoft Zira - Englisch (USA)", "409")
    e = engine(katja, zira); e.speaks("en"); check("a German PC: its English voice reads English", e.voice.Voice is zira and e.english, e.title)
    e = engine(katja, Token("Microsoft George - anglais", "809")); e.speaks("en"); check("a British one", "George" in e.title and e.english, e.title)
    e = engine(katja, zira); e.speaks("de") if "de" in tongue.ALL else None; check("German goes to the German one", "de" not in tongue.ALL or e.voice.Voice is katja and not e.english, e.title)
    e = engine(katja, zira, name="Katja"); e.speaks("en"); check("the one he named still comes first, and is not taken for English", e.voice.Voice is katja and not e.english, e.title)
    e = engine(Token("Nameless", None), Token("Old - English", None), zira); e.speaks("en"); check("a voice that does not say its language breaks nothing", e.english and e.title in ("Old - English", zira.name), e.title)


for part in (old_files, commands, dates, frames, sliders, devices, explorer, marks, shares, voices):
    try: part()
    except Exception as e:
        import traceback; traceback.print_exc(); check(part.__name__, False, repr(e))
print(f"{good}/{good + bad}")
sys.exit(bool(bad))
