"""Is it saved? One place for all ways to save: a button, a menu, ctrl+s, Enter in a form, "save and close". "Saved" is only said when something shows it.

From right before the press it is looked, cheapest first, for a sign: the file has other contents, the star has left the title, the window says so itself, the form emptied or went away.
A dialog, a red line or a full disk that says no counts more than any of those. When nothing speaks he hears just that. What it takes costs no question to a brain.
"""
import contextlib
import copy
import os
import re
import shutil
import time
from collections import Counter

import psutil

import chords
import effects
import knobs
import native
import proof
import tongue
from proof import flat

NAME = re.compile(r"(?<!\w)(?:save|speichern|sichern|enregistrer|sauvegarder|guardar|salvar?|opslaan|bewaren|zapisz|spara|сохранить)(?!\w)|保存|저장", re.I)
# "Save as" asks for a name first, and to save a video for later or to save money is something else
OTHER = re.compile(r"\bsave (?:(?:a copy )?as|to|for|search|image|video|link|money|up to|\d)\b|\b(?:don['’]?t|do not|without|never|nicht|ne pas|não|non|no|niet)\s+(?:\w+\s+)?(?:sav|speicher|enregistrer|guardar|salv|opslaan)|"
                   r"\bauto-?\s?save|(?:speichern unter|enregistrer sous|(?:guardar|salvar) como|salva con nome|opslaan als)|\d ?%", re.I)
KEPT = re.compile(r"\b(?:saved|stored|updated|added|created|gespeichert|gesichert|aktualisiert|hinzugefügt|enregistrée?s?|sauvegardée?s?|guardad[oa]s?|salvat[oaie]|salv[oa]s?|opgeslagen|zapisano|sparat|сохранен[оаы]?|сохранено)\b|保存しました|已保存|저장됨", re.I)
ALL = re.compile(r"\b(?:all (?:your )?changes (?:have been |are |were )?saved|everything (?:is )?saved|no unsaved changes|alle änderungen (?:wurden |sind )?gespeichert|todos los cambios (?:se han )?guardados?)\b", re.I)
OPEN = re.compile(r"\bunsaved\b|\b(?:nothing|none|no|0)\b(?: \w+){0,3} saved\b|\b(?:not|never|isn['’]?t|aren['’]?t|wasn['’]?t|weren['’]?t|nicht|ne|pas|no|não|non|niet) (?:\w+ ){0,2}(?:saved|stored|updated|gespeichert|enregistré|guardad|salv|opgeslagen)|\b(?:be|once|when|until|before|if|last) (?:\w+ )?saved\b|\bungespeichert", re.I)
NO = re.compile(r"\b(?:conflict|newer version|read-?only|(?:changed|edited|modified|opened|locked) (?:\w+ ){0,4}(?:in another|by another|by somebody|by someone|elsewhere)|(?:somebody|someone|another \w+) (?:else )?(?:has )?(?:changed|edited|modified)|"
                r"(?:disk|drive) (?:is )?full|not enough|no space|schreibgeschützt|zu wenig speicher|datenträger voll|disque plein|lecture seule|disco lleno|solo lectura)\b", re.I)
BUSY = re.compile(r"\W*(?:saving|speicher[nt]|wird gespeichert|enregistrement|guardando|salvando|salvataggio|opslaan bezig)\b[^.!?]{0,30}(?:\.{2,3}|…)?\W*", re.I)
STAR = re.compile(r"^\s*[*●•]\s*|\s*[*●•]\s*$|\*(?=\s+[-–—|])|\s*[(\[](?:modified|unsaved|edited|not saved|geändert|modifié|modificado|\+)[)\]]", re.I)
LEAVE = re.compile(r"\W*(?:no|not now|cancel|abort|nein|abbrechen|non|annuler|cancelar|não|annulla|nee|annuleren|discard|verwerfen|descartar|abandonner|scarta)\b", re.I)         # besides "Don't save": the answers that keep nothing
AGO = re.compile(r"(?<!\w)(?:\d+|an?|einem|einer|una?|uma?|une)\s*(?:m|h|d|min|minut\w*|hours?|stunden?|horas?|heures?|ore|days?|tag(?:en)?|d[ií]as?|jours?|giorn[io]|weeks?|months?|years?)\b", re.I)       # "Saved 5 minutes ago" was another time, and only the clock went on
DRAFT = re.compile(r"\b(?:draft|entwurf|brouillon|borrador|rascunho|bozza)", re.I)
OFF = re.compile(r"\W*(?:un-?save|remove|undo|entfernen|retirer|quitar|remover|rimuovi)\b", re.I)      # what a "Save" says that has been pressed
NOW = "It is saved now."
BOXES = ("Edit", "ComboBox", "Document")
FILE = re.compile(r"\b(?:files?|attach\w*|upload\w*|browse|datei\w*|hochladen|durchsuchen|fichiers?|parcourir|archivos?|ficheiros?|arquivos?|bestand\w*|pliku?|fil(?:er)?)\b|файл|ファイル|文件|파일|[^\s.]\.[a-z][a-z0-9]{1,4}\W*$", re.I)         # the button that a page has for choosing one, and it says which one was chosen
# Why a program did not save it, in its own words or in those of Windows. The first that fits counts: a busy file is the only one where the same press can go through a moment later.
REFUSED = {kind: re.compile(rule, re.I) for kind, rule in dict(
    exists=r"\balready exists\b|\bexistiert bereits\b|\bist bereits vorhanden\b|\bexiste déjà|\bya existe\b|\bjá existe\b|\besiste già",
    full=r"\b(?:disk|drive|volume|storage) (?:is |was )?(?:almost )?full\b|\bnot enough (?:\w+ ){0,2}(?:space|storage)\b|\b(?:no|insufficient|out of) (?:\w+ ){0,2}(?:space|storage)\b|\bdatenträger (?:ist )?voll\b|\b(?:nicht genügend|zu wenig) speicher|"
         r"\bdisque (?:est )?plein\b|\bespace insuffisant|\bdisco (?:está )?(?:lleno|cheio|pieno)\b|\bespacio insuficiente|\bespaço insuficiente|\bspazio insufficiente",
    readonly=r"\bread-?only\b|\bwrite[- ]protected\b|\bschreibgeschützt|\blecture seule\b|\bsolo lectura\b|\b(?:só|somente) (?:de )?leitura\b|\bsola lettura\b",
    denied=r"\baccess (?:to .{0,80}?)?(?:is |was )?denied\b|\bpermission denied\b|\b(?:don['’]?t|do not|does not|doesn['’]?t) have (?:\w+ ){0,3}(?:permissions?|access|rights)\b|\bneed (?:\w+ ){0,2}permission\b|\bnot (?:allowed|authori[sz]ed|permitted) to\b|"
           r"\bzugriff verweigert|\bkeine berechtigung|\baccès refusé|\bacceso denegado|\bacesso negado|\baccesso negato",
    busy=r"\bbeing used by\b|\bin use\b|\b(?:is|was) (?:\w+ )?(?:busy|locked)\b|\blocked (?:by|for)\b|\bopen(?:ed)? (?:in|by) (?:another|a different)\b|\bsharing violation\b|\bwird (?:.{1,40} )?(?:verwendet|benutzt)\b|\bin benutzung\b|"
         r"\ben cours d['’]utilisation|\butilisée? par\b|\ben uso\b|\bem uso\b|\bin uso\b|\bsiendo utilizado|\bsendo usado").items()}
A_FILE = re.compile(r"\b(?:files?|documents?|workbooks?|spreadsheets?|presentations?|datei|dokument|arbeitsmappe|fichier|archivo|documento|ficheiro|arquivo)\b|[^\s.]\.[a-z][a-z0-9]{1,4}(?!\w)", re.I)         # "The room is in use" is about something else
NAMED = re.compile(r"\"[^\"]*\"|[“„«][^”“»]*[”“»]|‘[^’]*’(?!\w)|(?<!\w)'[^']*'(?!\w)|\b[a-z]:\\.{0,250}?\.[a-z]\w{0,4}(?!\w)|\b[a-z]:\\\S*|\S+\.[a-z]\w{1,4}(?!\w)", re.I)          # what a file is called says nothing about it: "disk full.txt"
RETRY = re.compile(r"\W*(?:retry|try again|wiederholen|erneut versuchen|réessayer|reintentar|tentar novamente|repetir|riprova)\W*", re.I)
ELSE = re.compile(r"\b(?:if|otherwise|or else|unless|in case|wenn|falls|sonst|sinon)\b", re.I)           # he said himself what is to happen then
OTHERWISE = dict(readonly="Should I save it under another name?", exists="Which name should I use?", full="Where should I save it instead?", denied="Where should I save it instead?")
FORM = {"Button", "Edit", "ComboBox", "Document", "CheckBox", "RadioButton", "Spinner", "ListItem", "DataItem", "TreeItem", "TabItem"}
TWICE = "The file was busy at first, so I pressed Save twice."
FREE = 2.0              # how long somebody else may take to let go of a file: a virus scanner, or a program that copies it into the cloud
WAIT, SLOW, SURE = 2.3, 12.0, 1.5       # for a sign when nothing moves; while it says that it is saving; how long a page has to stand by a "Saved" that came sooner than any server answers


def names(label):
    """Does a control or a menu entry with these words save?"""
    label = " ".join(str(label or "").replace("&", "").split("\t")[0].split())
    return label if len(label) < 60 and NAME.search(label) and not OTHER.search(label) and not proof.bad(label) else ""


def leaves(name):
    """Does this answer to "do you want to save it?" leave everything unsaved?"""
    return bool(LEAVE.match(name) or NAME.search(name) and OTHER.search(name) and not names(name))


def refusal(text):
    """Why a program did not save: busy, readonly, full, denied or exists. Nothing when it is something else, such as a red field or a newer text of somebody else."""
    bare = NAMED.sub(" ", str(text or ""))
    kind = next((k for k, rule in REFUSED.items() if rule.search(bare)), "")
    return "" if kind in ("busy", "exists") and not A_FILE.search(str(text)) else kind


def known(line):
    """A sentence of the program in his language, or nothing: half a sentence of English in another language helps nobody."""
    return said if (said := tongue.say(line)) != line or tongue.code == "en" else ""


def about(step, window, meant=None, last=None, asks=lambda name, window: ""):
    """What this step presses to save, or nothing. meant: role and name of its control as the brain saw it. last: the box that was filled in last. asks: what a message box with that button says."""
    do, page, rows = step["do"], hasattr(window, "tap"), window.rows
    if getattr(window, "term", None):
        return ""
    if do == "click":
        row = rows.get(step.get("id")) or {}
        role, label = meant or (row.get("role"), row.get("label"))
        if role not in ("Button", "SplitButton", "MenuItem", "Hyperlink") or role == "Hyperlink" and str(row.get("value") or "").startswith("http") or row.get("selected") is not None:
            return ""                           # one that stays pressed is a bookmark
        if RETRY.fullmatch(label or ""):        # it tries the same saving again
            return label if refusal(asks(label, window)) else ""
        return names(label) or (label if effects.vague(label or "") == "yes" and re.search(rf"(?:{NAME.pattern})[^.!]*\?", asks(label, window), re.I) else "")
    if do == "menu":
        path = [step["path"]] if isinstance(step.get("path"), str) else step.get("path") or [""]
        return names(path[-1])
    if do != "key":
        return ""
    keys = chords.read(step["keys"])
    if not keys:
        return ""
    if keys == (frozenset(("ctrl",)), "s"):
        return step["keys"]
    if keys == (frozenset(), "enter"):          # in the box of a form with one button that saves. In a text it only makes a new line
        saves = [r for r in rows.values() if r["role"] == "Button" and names(r.get("label"))]
        box = len(saves) == 1 and (window.recent().cursor() if page else last)
        if not box or box["role"] != "Edit" or effects.searchy(box.get("label") or "") or not any(r is box or r.get("id", 0) == box.get("id", 1) for r in effects.form(rows.values(), saves[0])):
            return ""
        own = None if page else knobs.own(window, box, "edit")
        return "" if page and window.lines(box) or own and native.u.GetWindowLongW(own, -16) & 4 else step["keys"]
    hit = not page and chords.ours(step["keys"]) and chords.meant(window.at["window_id"], step["keys"])
    return step["keys"] if hit and names(hit[0][-1]) else ""


def of_title(title, pid):
    """The file that a window names in its title: with its whole path, or by the name the program was started with. Nothing if that is not certain."""
    title = STAR.sub("", title).strip()
    at = re.search(r"[A-Za-z]:\\", title)
    if at:
        rest = title[at.start():]
        return next((rest[:m.end()] for m in reversed(list(re.finditer(r"\.\w{1,10}(?!\w)", rest))) if os.path.isfile(rest[:m.end()])), None)
    name = next((x.strip() for x in re.split(r"\s+[-–—|]\s+", title) if re.fullmatch(r"[^\\/:*?\"<>|]+\.\w{1,10}", x.strip())), None)
    if not name:
        return None
    try:
        p = psutil.Process(pid)
        there = {os.path.normcase(os.path.join(p.cwd(), a)) for a in p.cmdline()[1:] if os.path.basename(a).casefold() == name.casefold()}
    except (psutil.Error, OSError, ValueError):
        return None
    return next(iter(there)) if len(there) == 1 and os.path.isfile(next(iter(there))) else None


def stamp(path):
    try:
        s = os.stat(path)
        return s.st_mtime_ns, s.st_size
    except OSError:
        return None


def barred(file, text=""):
    """Why nobody can write this text into this file right now, in words that refusal() knows, or nothing. Windows is asked for the right to write, and nothing is written."""
    c, w = native.c, native.w
    try:
        there = os.stat(file)
        if there.st_file_attributes & 1:
            return "the file is read-only"
        h = c.WINFUNCTYPE(w.HANDLE, w.LPCWSTR, w.DWORD, w.DWORD, c.c_void_p, w.DWORD, w.DWORD, w.HANDLE, use_last_error=True)(("CreateFileW", native.k))(file, 0x40000000, 7, None, 3, 0, None)       # to write, whatever others do with it, and only if it is there
        if h == w.HANDLE(-1).value:
            return {5: "access to the file is denied", 32: "the file is in use by another program", 33: "the file is in use by another program"}.get(c.get_last_error(), "")
        native.k.CloseHandle(w.HANDLE(h))
        return "the disk is full" if shutil.disk_usage(os.path.dirname(file)).free < len(text or "") - there.st_size else ""
    except OSError:                             # it is gone, or its disk is
        return ""


def written(hwnd):
    """All of the text in the one big box of an editor, or nothing."""
    try:
        box = chords.only(hwnd)
        size = box and knobs.send(box, 0xE)
        if not box or size > 1_000_000:
            return None
        text = native.c.create_unicode_buffer(size + 1)
        knobs.send(box, 0xD, size + 1, native.c.addressof(text))
        return "\n".join(text.value.splitlines()).rstrip()
    except ValueError:
        return None


def holds(path, text):
    """Does this file hold just this text?"""
    try:
        if text is None or os.path.getsize(path) > 4_000_000:
            return False
        with open(path, "rb") as f:
            raw = f.read()
    except OSError:                             # it is being written right now
        return False
    for code in ("utf-16",) if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "mbcs"):
        try:
            if "\n".join(raw.decode(code).splitlines()).rstrip() == text:
                return True
        except UnicodeError:
            pass
    return False


def root(hwnd):
    """The window that a dialog, or a box over a dialog, belongs to in the end. Windows' own answer to that leaves out dialogs that are drawn as normal windows."""
    for _ in range(9):
        if not (of := native.home(hwnd)):
            break
        hwnd = of
    return hwnd


def boxes(*tops):
    """The windows that wait for an answer in front of these, also a box in front of a dialog: "Replace it?" over "Save as"."""
    u, found = native.u, []
    if not all(map(u.IsWindowEnabled, tops)):
        roots = set(map(root, tops))
        u.EnumWindows(native.PROC(lambda h, _: (h not in tops and u.IsWindowVisible(h) and u.IsWindowEnabled(h) and (of := native.home(h)) and not u.IsWindowEnabled(of) and root(h) in roots and found.append(h)) or True), 0)
    return found


class Gone(Exception):
    """Somebody else is at work by now, or he went on to another page."""


class Save:
    """One press that saves, from right before it until it is known what came of it. state: yes, no, asks (a window came up and wants an answer) or open."""

    def __init__(self, name, press, window, filled=()):
        self.name, self.press, self.window, self.page = name, press, window, hasattr(window, "tap")
        self.hwnd, self.state, self.why, self.how, self.told, self.fetched, self.mixed, self.place = press.window, "open", "", "", False, False, False, None       # mixed: good and bad news at once; place: the page it has to stay on, once he may go on himself
        self.alone, self.working = True, False                           # can only this press have changed the window, or is he at it again; does a box of its own say that it is saving
        self.top = root(self.hwnd)       # the window that this dialog belongs to
        self.lines = Counter(map(flat, proof.said(window)))
        self.filled = [(label, text) for label, text in filled if text]
        self.pid = window.at.get("pid")
        self.process = None if self.page else native.k.OpenProcess(0x1000, False, self.pid or 0)      # how it ended can only be asked by who held on to it
        self.title = title = native.title(self.top)
        self.star = not self.page and bool(STAR.search(title))
        file = None if self.page else of_title(title, self.pid)
        self.other = file if self.hwnd != self.top and any(r["role"] in BOXES for r in window.rows.values()) else None      # "Save as" asks for a name: the file in the title is the old one then, and it stays as it is
        self.file = None if self.other else file
        self.was, self.text = self.file and stamp(self.file), None if self.page else written(self.top)
        self.boxes, self.box, self.twice, self.retried, self.renames = set(boxes(self.hwnd, self.top)), None, False, False, False       # renames: it asked for another name instead of saving; box: the one that came up, what it says and its buttons; twice: was it pressed once more without a question; retried: once more in any way, and that worked
        self.since, self.began = time.time(), time.perf_counter()        # right before the press

    def __del__(self):
        if getattr(self, "process", None):
            native.k.CloseHandle(self.process)

    def crashed(self):
        """Is the window gone because the program fell over?"""
        code = native.w.DWORD()
        return bool(self.process and native.k.GetExitCodeProcess(self.process, native.c.byref(code)) and code.value not in (0, 259))

    def coming(self):
        """Is the page still on its way?"""
        return bool(getattr(self.window, "coming", bool)())

    # ---- the signs, cheapest first --------------------------------------------
    def asked(self):
        """A window that came up after it: a no, a question, or the news that it worked."""
        self.working = False
        for h in [b for b in boxes(self.hwnd, self.top) if b not in self.boxes]:
            said, buttons = native.message(h)
            if BUSY.fullmatch(said or ""):
                self.working = True
                continue
            self.box = h, said, buttons
            if native.says(h) and said and len(buttons) < 2:
                if proof.bad(said) or NO.search(said) or OPEN.search(said) or refusal(said) and not KEPT.search(said):
                    return self.set("no", said)
                if KEPT.search(said):
                    return self.set("yes", how=said)
            if self.file and stamp(self.file) == self.was and not native.says(h) and (NAME.search(native.title(h)) or OTHER.search(native.title(h))) and (why := barred(self.file, self.text)):
                self.renames = True             # Windows' own Notepad says nothing else when it may not write: it comes with "Save as"
                return self.set("no", why)
            return self.set("asks", said or native.title(h))
        return False

    def titled(self):
        """Has the title lost its mark, or does it say "Letter - Saved to this PC" by now?"""
        now = native.title(self.top)
        if self.star and not self.alone and not STAR.search(now) and flat(STAR.sub("", self.title)) != flat(now) and not (self.text and written(self.top) == self.text):
            return False                        # he is in another tab by now. That one has no mark, and says nothing about this text
        return not STAR.search(now) if self.star else bool(KEPT.search(now)) and not OPEN.search(now) and not KEPT.search(self.title)

    def on_disk(self):
        """True: the file holds what was to be saved. False: it is still the old one. Nothing: no file is known."""
        file = self.file or not self.page and of_title(native.title(self.top), self.pid)        # a new text has its name only now
        if not file or file == self.other:
            return None
        now = stamp(file)
        if (file, now) != getattr(self, "looked", None):        # a large file is not read again sixty times a second
            if holds(file, self.text):
                return True
            self.looked = stamp(file) == now and (file, now)
        if self.text and now and now[1] < len(self.text):       # only a part of it so far, or for good
            return False
        new = now and (now != self.was if self.file else now[0] / 1e9 > self.since - 2)
        steady, self.last = now == getattr(self, "last", None), now         # it may be in the middle of writing
        return bool(new and steady and (now[1] or self.text == "") and not (self.star and STAR.search(native.title(self.top))))

    def signs(self, window):
        """What in the window itself speaks for it."""
        new, rows = {k: t for k, t in self.press.new(window).items() if not (KEPT.search(t) and AGO.search(t))}, window.rows
        now = [flat(t) for t in proof.said(window)]
        if any(OPEN.search(ALL.sub("", t)) for t in now):
            return ""
        if hit := next((t for k, t in new.items() if len(t) < 160 and KEPT.search(t) and not proof.bad(t) and not BUSY.fullmatch(t)), None):
            return hit
        if not self.alone:                      # he may have gone on to another page or emptied the form himself
            return ""
        had, by_now = self.press.rows.get(self.press.step.get("id")), self.press.step["do"] == "click" and self.press.now(self.press.step.get("id"), window)
        if had and by_now and OFF.match(by_now.get("label") or "") and not OFF.match(had.get("label") or ""):
            return "the button says " + by_now["label"]
        if self.page and window.url == self.press.url and any("?" in t for t in new.values()) and any(r["role"] == "Button" and i not in self.press.rows for i, r in rows.items()):
            return ""                           # the page asks something first: "Overwrite Rome?" is not Rome in the list
        mine, offers = [flat(t) for _, t in self.filled if len(flat(t)) > 2], {flat(r.get("label")) for r in window.body if r["role"] == "ListItem" and r.get("selected") is not None} if self.page else ()        # what a box offers to pick from is no list of his
        lines = Counter(now)                    # one more order for Ada is one more line, also when it says the same
        if hit := next((t for t in now if lines[t] > self.lines[t] and (t in new or self.lines[t]) and t not in offers and any(proof.within(x, t) for x in mine) and not proof.bad(proof.around(t, mine))), None):
            return "it is listed: " + hit
        labels = {flat(l) for l, _ in self.filled}
        boxes = [r for r in rows.values() if r["role"] in BOXES and flat(r.get("label")) in labels]
        if labels and len(boxes) == len(labels) and not any(r.get("value") for r in boxes):
            return "the form is empty again"
        if self.page and self.press.went(window) and window.body and not self.coming():
            return "the page went on"
        if self.page and labels and not boxes and self.press.step.get("id") not in rows and window.body:
            return "the form is gone"
        if any(ALL.search(t) and not AGO.search(t) for t in now) and time.perf_counter() - self.began > .8:
            return "all changes are saved"
        return ""

    def set(self, state, why="", how=""):
        self.state, self.why, self.how = state, " ".join(str(why).split())[:300].rstrip(" ."), how
        if state == "no":
            self.press.no = self.press.no or self.why
        return state

    # ---- looking ----------------------------------------------------------------
    def look(self, check=lambda: None, wait=WAIT):
        """Look until it is known, or until nothing moves any more. Gives the state."""
        if self.state in ("yes", "no"):
            return self.state
        self.state, still, first, read, seen, shut, busy, disk = "open", time.perf_counter(), None, 0.0, False, None, False, None
        while True:
            check()
            now = time.perf_counter()
            if self.asked():
                return self.state
            if not self.page:
                disk = self.on_disk()
                if disk:
                    return self.set("yes", how="the file")
                if not (native.u.IsWindow(self.hwnd) and native.u.IsWindowVisible(self.hwnd)):      # it closed. Without a file that is all there is to see of it
                    shut = shut or now
                    if disk is None and self.crashed():
                        self.why = "the program ended with an error"
                        return "open"
                    if disk is None and now - shut > .2 and not self.working:
                        return self.set("yes", how="closed")
                    if now - shut > 1:
                        return self.unknown(disk)
                elif disk is None and self.titled():
                    return self.set("yes", how="the title")
            if not shut and now >= read:
                try:
                    (self.window.look if getattr(self.window, "painted", None) else self.window.read)()        # what is painted is only in its picture
                except Exception as e:          # it is busy and does not answer, or it closes just now
                    if type(e).__name__ not in ("Stop", "Deaf", "COMError"):
                        raise
                    busy = True
                else:
                    if self.place not in (None, getattr(self.window, "url", "")):
                        raise Gone
                    if no := self.press.complaint(self.window, "loud" if self.press.picks else ""):
                        if self.asked():        # a box, and it knows best what that wants
                            return self.state
                        if KEPT.search(no) and not OPEN.search(ALL.sub("", no)) and not NO.search(no):       # "Saved. Two fields are still empty": that is for the brain to weigh, and he hears the words themselves
                            self.mixed = True
                            return self.set("asks", no)
                        return self.set("no", no)
                    new = self.press.new(self.window).values()
                    if no := next((t for t in new if len(t) < 240 and (NO.search(t) or OPEN.search(ALL.sub("", t)) and proof.bad(t) or not self.page and refusal(t) and not KEPT.search(t))), None):
                        return self.set("no", no)
                    busy = any(BUSY.fullmatch(t) for t in proof.said(self.window)) or any(proof.BUSY.fullmatch(t) for t in new) or self.page and self.coming()
                    how = "" if busy else self.signs(self.window)
                    if how and disk is None:    # the file knows better than any words
                        first = first or now
                        if seen or not self.page or now - self.began > SURE:
                            return self.set("yes", how=how)
                    elif not how:
                        seen, first = seen or now - self.began > .06, None       # there was a moment without that word, so somebody answered. Right after the press it only was not drawn yet
                read = time.perf_counter() + (.02 if self.page else .15)
            busy = busy or self.working
            still = time.perf_counter() if busy else still
            now = time.perf_counter()
            if now - self.began > SLOW or not busy and now - still > wait and not (first and now - first < SURE):
                return self.unknown(disk)
            time.sleep(.015)

    def unknown(self, disk):
        """Nothing shows it. What speaks against it is said with it."""
        self.press.slow = self.press.slow or self.began     # nobody waits a second time for the same "working on it"
        self.why = f"the file on the disk is still the old one: {os.path.basename(self.file)}" if disk is False and self.file and stamp(self.file) == self.was else "only a part of it is in the file" if disk is False and self.text else "the window still marks it as not saved" if self.star and STAR.search(native.title(self.top)) else self.why
        return "open"

    def fetch(self, had, check=lambda: None):
        """When nothing else speaks: is it still there after the page was loaded again? Only where every box that has something in it was filled in just now, so that no words of his can be lost,
        and said something else before: a form that begins empty is empty again either way. Boxes to tick would lose what was ticked, and a file that he chose would be gone. had: what the boxes said before."""
        page, mine = self.window, dict(self.filled)
        if self.state != "open" or self.fetched or not self.page or not mine or not str(getattr(page, "url", "")).startswith("http") or any(len(t) > 200 or not had.get(l) or flat(had[l]) == flat(t) for l, t in mine.items()):
            return self.state
        fields = lambda: [r for r in page.read().rows.values() if r["role"] in BOXES and r.get("web")]
        now = fields()
        if page.url != self.press.url or any(r["role"] in ("CheckBox", "RadioButton", "Slider", "Spinner") and r.get("web") for r in page.rows.values()) or any(r["role"] == "Button" and r.get("web") and FILE.search(f"{r.get('label') or ''} {r.get('value') or ''}") for r in page.rows.values()) or len(now) < len(mine) or any(r.get("is_password") or (r.get("value") or r["role"] == "Document") and r.get("label") not in mine for r in now) or len({r.get("label") for r in now}) < len(now):
            return self.state
        self.fetched = True
        try:
            page.travel("reload")
            end = time.perf_counter() + 5
            while time.perf_counter() < end and (self.coming() or len(fields()) < len(now)):
                check()
                time.sleep(.05)
            time.sleep(.15)                     # some fill their boxes only then
            now = {r.get("label"): flat(r.get("value")) for r in fields()}
        except Exception as e:
            if type(e).__name__ not in ("Stop", "Deaf", "COMError"):
                raise
            if getattr(page, "asks", ""):       # it wants to send the form a second time, or warns that something is lost
                with contextlib.suppress(Exception):
                    page.key("escape")
            return self.state
        if any(OPEN.search(ALL.sub("", t)) or DRAFT.search(t) for t in proof.said(page)):       # the page has kept it for itself, and nobody else has it
            return self.state
        if all(now.get(l) == flat(t) for l, t in mine.items()):
            return self.set("yes", how="still there after the page was loaded again")
        if any(flat(had[l]) == now.get(l) for l in mine):
            for r in fields():                   # what he wanted there is not lost over looking
                try:
                    page.set(r, mine[r["label"]]) if r.get("label") in mine else None
                except Exception as e:
                    if type(e).__name__ not in ("Stop", "Deaf", "COMError"):
                        raise
            self.why = "after the page was loaded again the old text is there"        # a slow server may still take it, so that is no certain no
        return self.state

    def later(self, free, wait=10):
        """He has his answer, and nobody else is at work: is there news of it after all? Gives what to tell him, or nothing."""
        if self.page and self.state == "yes" or self.state == "no":
            return ""                           # a page that takes it back is looked after by pilot.py
        self.alone, self.window = False, copy.copy(self.window)      # a new request may use the old one meanwhile
        self.place = getattr(self.window, "url", "")

        def check():
            if not free():
                raise Gone
        was, how, end = self.state, self.how, time.perf_counter() + (wait if self.state != "yes" else 2.5)
        while time.perf_counter() < end:
            time.sleep(.1)
            if not free():
                return ""
            if was == "yes":
                self.asked()
                if self.state == "no":
                    return f"It was not saved after all: {self.why}."
                if self.state == "asks" and how == "closed" and not any(r["role"] in BOXES for r in self.press.rows.values()):
                    return self.say()           # "Save the changes?" had closed, and only now the program asks for a name
                self.state = "yes"
            elif not native.u.IsWindow(self.hwnd):
                return ""
            try:
                if was != "yes" and self.look(check, 0) in ("yes", "no"):
                    return NOW if self.state == "yes" else self.say()
            except Gone:
                return ""
        return ""

    # ---- the program refused ----------------------------------------------------------
    def refused(self):
        """What kept the program from saving, see refusal(). "Replace it?" is a question of its own, and a page is left to the brain."""
        kind = "" if self.page or self.mixed or not (self.state == "no" or self.state == "asks" and self.box) else refusal(self.why)
        return "" if self.state == "asks" and kind == "exists" else kind

    def whole(self):
        """Is all of his text still in the window, as it was right before the press?"""
        return self.text is not None and written(self.top) == self.text

    def harmless(self, check):
        """Can the same press not do any harm? Only where it writes the same text into the same file, nothing has been written yet, and whoever held the file has let go of it. Waits a moment for that."""
        end = time.perf_counter() + FREE
        while self.file and self.was and stamp(self.file) == self.was and self.whole():
            check()
            if not barred(self.file, self.text):
                return True
            if time.perf_counter() > end:
                return False
            time.sleep(.1)
        return False

    def button(self, retry=False):
        """What to press in its message box first, by its number: the one button there is, or Retry. Nothing when that is not certain."""
        if self.renames:
            return None
        label = next((b for b in self.box[2] if RETRY.fullmatch(b)), None) if retry else self.box[2][0] if len(self.box[2]) == 1 else None
        hits = [i for i, r in self.window.rows.items() if r["role"] == "Button" and label and flat(r.get("label")) == flat(label)]
        return hits[0] if len(hits) == 1 else None

    def still(self, boxed=False):
        """Is all as it was when the program refused, and nothing saved meanwhile? Then the same press means the same. boxed: its message still stands there and is what will be pressed."""
        if self.file and stamp(self.file) != self.was:
            return False
        if self.text is not None and not self.whole():
            return False
        if boxed:
            return bool(native.u.IsWindow(self.box[0])) and native.message(self.box[0]) == (self.box[1], self.box[2])
        if boxes(self.hwnd, self.top) or native.title(self.top) != self.title:
            return False
        if not self.box and not any(refusal(t) and flat(t) in flat(self.why) or flat(self.why) in flat(t) for t in proof.said(self.window) if t):
            return False                        # it says something else by now, and that can be "Saved"
        fields = lambda rows: [(r["role"], flat(r.get("label")), r.get("value") if r["role"] in BOXES and self.text is None else None) for _, r in sorted(rows.items()) if r["role"] in BOXES]
        others = lambda rows: Counter((r["role"], flat(r.get("label")), r.get("selected")) for r in rows.values() if r["role"] in FORM and r["role"] not in BOXES)
        was, now = fields(self.press.rows), fields(self.window.rows)
        return len(was) == len(now) and all(a[:2] == b[:2] and proof.same_value(a[2], b[2]) for a, b in zip(was, now)) and others(self.press.rows) == others(self.window.rows)

    def same(self, before):
        """The second press brought nothing new, and what the program said to the first one still stands there. Where the file is known, that is a no again."""
        if self.state == "open" and any(flat(before.why) in flat(t) for t in proof.said(self.window) if t):
            if self.file and stamp(self.file) == self.was:
                self.set("no", before.why)
            else:
                self.why = f"the window still says: {before.why}"

    def unkept(self):
        """That it was not saved and why, also when the message still waits for an answer."""
        return tongue.say(f"It was not saved: {self.why}.") if self.state == "asks" else self.say()

    def ends(self, kind, guest=False):
        """How the request ends when the same press would only fail again: what happened, what is still there, and one question."""
        asks = OTHERWISE.get("readonly" if self.renames else kind, "") if self.file or self.other or self.text is not None else ""        # a form has no other name to be saved under
        if self.state == "asks":
            asks = f"Should I press {' or '.join(self.box[2])}?" if len(self.box[2]) > 1 else ""
        asks = "" if guest else known(asks) if asks else ""
        said = [self.unkept(), known("Your text is still in the window.") if self.whole() else "", asks]
        return "ask" if asks else "unproven", " ".join(filter(None, said))

    # ---- words --------------------------------------------------------------------
    def say(self):
        """For him, sentence by sentence in his language."""
        did, say = f"{self.press.did} {self.name}", tongue.say
        if self.state == "no":
            why = re.sub(r"(?i)^(?:(?:it|this|the file|your changes) (?:was|were) )?not saved\W+", "", self.why)
            return re.sub(r"(?<=[?!])\.$", "", say(f"It was not saved: {why}." if why else "It was not saved."))
        if self.state == "asks":
            return say(f"I {did}, and the window says: {self.why}")
        return say(f"I {did}, and nothing shows whether it worked.") + (" " + say(f"{self.why[0].upper()}{self.why[1:]}.") if self.why else "")

    def speaks(self, check):
        """Is this check of the brain only about the saving, which is known better here?"""
        x = dict(shows=check) if isinstance(check, str) else check if isinstance(check, dict) else {}
        text = str(x.get("shows") or x.get("gone") or "")
        if "value" in x:                        # his words are in the box, and the file was compared with that
            return self.how == "the file" and bool(self.text) and flat(x["value"]) == flat(self.text)
        return "changed" in x and x["changed"] == self.press.step.get("id") or bool(KEPT.search(text)) or "gone" in x and bool(re.search(r"^\W*[*●•]|unsaved|modified", text, re.I) or names(text))

    def shown(self, checks):
        """Do these checks of the brain, which hold now, show something that only came with the press? What was typed or stood there before does not."""
        for x in checks or ():
            x = dict(shows=x) if isinstance(x, str) else x
            text = isinstance(x, dict) and str(x.get("shows") or x.get("address") or "")
            if text and not self.speaks(x) and not self.press.held(x) and not any(flat(text) in flat(t) for _, t in self.filled):
                return True
        return False
