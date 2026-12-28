"""What only he can do: type a password or a code, prove that he is human, press in a window that has more rights than this program.
The request stops there and says in one sentence what is needed. Then it waits, without asking a model and without touching anything, and goes on by itself once his part is done.
Nothing here types, presses or solves anything."""
import copy
import ctypes as c
import os
import re
import threading
import time
from ctypes import wintypes as w
from urllib.parse import unquote, urlsplit

import java
import native
import overlay
import pc
import tongue

STOPPED = "Stopped. I do not wait for it any more."
MOST, ROUNDS = 600, 6           # seconds it waits, and how often one request may need him
WORDS = {kind: f"Your turn: {what}." for kind, what in dict(       # each of them stands in languages.toml as well
    password="type your password", code="type in the code", human="show that you are human", phone="confirm it on your phone", signin="sign in", other="do your part here, then say done",
    windows="Windows asks whether to allow this, and only you can say yes or no", admin="this window runs as administrator, so only you can press anything in it. Say done when I should go on",
    java="this program asks something, and only you can answer it there").items()}
YOURS = re.compile(r"(?i)\W*your turn\b\W*")
NEEDS = re.compile(r"(?i)\b(?:password|pass(?:code|phrase)|(?:verification|security|one-time|login|sms|\d-digit|your) code|(?:sign|log)(?:ged|ed)?[ -]?in|(?:are|you're) (?:a )?human|not a robot|captcha|verify (?:that )?(?:you|it's you))\b")
DONE = re.compile(r"(?:(?:okay|ok|alright|all|i|i'm|i am|it's|it is|that's|i've|i have|and|now|you can|please) )*(?:done(?: with (?:it|that))?|finished|ready|go on|go ahead|carry on|continue|keep going|(?:signed|logged) in|did (?:it|that)|got in|(?:typed|entered|put) (?:it|the code)(?: in)?|(?:approved|confirmed) it)(?: (?:now|then|please))*|(?:i'm|i am) in(?: now)?")
CODE = re.compile(r"(?i)\botp\b|\bone[- ]time (?:pass\w*|code|pin)|\b(?:verification|authenticat\w+|2fa|mfa|two[- ]?(?:factor|step)|log-?in|sign-?in|sms|(?:\d|six|eight)[- ]digit|security) code\b(?! scann)|bestätigungscode|sicherheitscode|einmalcode|"
                  r"code de (?:vérification|sécurité|validation)|código de (?:verificación|seguridad|verificação|segurança)|codice di (?:verifica|sicurezza)|verificatiecode|kod weryfikacyjny|код подтверждения|验证码|驗證碼|確認コード|認証コード|인증 ?(?:번호|코드)")
MAYBE = re.compile(r"(?i)^(?!.*\b(?:zip|postal|post|country|area|dial\w*|promo\w*|discount|coupon|gift|voucher|referral|invite|meeting|game|class|room|qr|source)\b).*(?:\bcode\b|\bdigit\b|\bpasscode\b|\bpin\b)")     # a code, if the page is about signing in
CARD = re.compile(r"(?i)\bcard number\b|\bcvv2?\b|\bcvc2?\b|\bexpir")               # there "security code" is on the back of a card
PHONE = re.compile(r"(?i)\b(?:check|open|look at|use|unlock) your (?:phone|device|authenticator|tablet)|\btap yes\b|\bapprove (?:the |this )?(?:sign-?in|log-?in|request|notification)|\b(?:sent|send) (?:a|you a) notification")
SCAN = re.compile(r"(?i)\bscan (?:the |this )?(?:qr[- ]?code|code)?\b.{0,30}\b(?:log|sign) in\b|\b(?:log|sign) in (?:with|by) (?:a |scanning a )?qr")
IN = re.compile(r"(?i)\b(?:sign|log)[ -]?(?:in|on)\b|\btwo-step|\b2-step|anmeld|einlogg|connexion|iniciar sesi|accedi\b|entrar\b|inloggen|zaloguj")
AT = re.compile(r"(?i)^(?:accounts?|log-?in|sign-?in|auth|sso|idp|id)\.|[/._-](?:log-?in|sign-?in|log-?on|sso|oauth2?|2fa|mfa|challenge)(?=$|[/._?-])")
WHO = re.compile(r"(?i)e-?mail|user ?name|phone|benutzername|identifiant|usuario|utente|gebruikersnaam")
WITH = re.compile(r"(?i)(?:sign in|log in|continue) with\b")


def wall(window):
    """What on this page or window waits for him: human, code, password, phone, signin. Nothing if nothing does."""
    page = hasattr(window, "tap")
    rows = window.body if page else window.rows.values()
    if page:                                    # "Save password?" of the browser itself has such a box too, just when he is through; its own window for signing in stands alone
        own = [r for r in rows if not r.get("win")]
        rows = own if len(own) > 1 else rows
    if page and (overlay.puzzle(rows) or overlay.CHECKING.match(window.title or "")) or any(r["role"] in ("CheckBox", "Button") and not r.get("selected") and overlay.HUMAN.search(r.get("label") or "") or
            page and r["role"] == "Edit" and overlay.LETTERS.search(r.get("label") or "") for r in rows):
        return "human"
    if any(code_box(r, window) for r in rows if r["role"] == "Edit"):
        return "code"
    if any(r.get("is_password") for r in rows):
        return "password"
    if not page:
        return None
    text, signing = " ".join(r["label"] for r in rows if r["role"] == "Text")[:4000], about(window)
    if signing and PHONE.search(text) or SCAN.search(text):
        return "phone"
    boxes = [r for r in rows if r["role"] == "Edit"]
    return "signin" if signing and len(boxes) < 4 and (any(WHO.search(r["label"]) for r in boxes) or any(r["role"] in overlay.PRESS and WITH.match(r["label"]) for r in rows)) else None


def about(page):
    """Is this page about signing in? Its name or its address says so; a button somewhere on it does not count."""
    u = urlsplit(getattr(page, "url", "") or "")
    return bool(IN.search(getattr(page, "title", "") or "") or AT.search(f"{u.hostname or ''}{u.path}"))


def code_box(r, window):
    label = r.get("label") or ""
    if not (CODE.search(label) or MAYBE.search(label) and about(window)):
        return False
    return "security" not in label.casefold() or not any(CARD.search(x.get("label") or "") for x in window.rows.values() if x["role"] == "Edit")


def meant(ending, window):
    """The brain gives up. Is that because this is his to do? Gives what it waits for, or nothing."""
    say = str(ending.get("say") or "")
    if ending["do"] not in ("fail", "ask") or window is None:
        return None
    kind = wall(window)
    if YOURS.match(say):
        return kind or "other"
    return kind if kind and ending["do"] == "fail" and NEEDS.search(say) else None


# ---- Windows itself ---------------------------------------------------------------------
k, u, a = c.WinDLL("kernel32", use_last_error=True), c.WinDLL("user32", use_last_error=True), c.WinDLL("advapi32", use_last_error=True)       # of its own: other parts give the same functions other types
k.OpenProcess.restype, k.OpenProcess.argtypes, k.CloseHandle.argtypes = w.HANDLE, [w.DWORD, w.BOOL, w.DWORD], [w.HANDLE]
k.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, c.POINTER(w.DWORD)]
a.OpenProcessToken.argtypes = [w.HANDLE, w.DWORD, c.POINTER(w.HANDLE)]
a.GetTokenInformation.argtypes = [w.HANDLE, c.c_int, c.c_void_p, w.DWORD, c.POINTER(w.DWORD)]
a.GetSidSubAuthorityCount.restype, a.GetSidSubAuthorityCount.argtypes = c.POINTER(c.c_ubyte), [c.c_void_p]
a.GetSidSubAuthority.restype, a.GetSidSubAuthority.argtypes = c.POINTER(w.DWORD), [c.c_void_p, w.DWORD]
u.GetForegroundWindow.restype, u.IsWindow.argtypes = w.HWND, [w.HWND]
u.GetWindowThreadProcessId.argtypes = [w.HWND, c.POINTER(w.DWORD)]
u.OpenInputDesktop.restype, u.OpenInputDesktop.argtypes, u.CloseDesktop.argtypes = w.HANDLE, [w.DWORD, w.BOOL, w.DWORD], [w.HANDLE]


def level(pid):
    """How much a program may do: 8192 as usual, 12288 as administrator. None if there is no such program; a refusal means more than this one may."""
    h, t = k.OpenProcess(0x1000, False, pid), w.HANDLE()
    if not h:
        return 1 << 16 if c.get_last_error() == 5 else None
    try:
        if not a.OpenProcessToken(h, 8, c.byref(t)):
            return 1 << 16 if c.get_last_error() == 5 else None
        out, n = c.create_string_buffer(128), w.DWORD()
        try:
            if not a.GetTokenInformation(t, 25, out, 128, c.byref(n)):
                return None
            sid = c.cast(out, c.POINTER(c.c_void_p))[0]
            return a.GetSidSubAuthority(sid, a.GetSidSubAuthorityCount(sid)[0] - 1)[0]
        finally:
            k.CloseHandle(t)
    finally:
        k.CloseHandle(h)


MINE = level(os.getpid()) or 8192


def above(pid):
    """Windows lets no program press anything in the window of one with more rights."""
    return bool(pid) and (level(pid) or 0) > MINE


def called(pid):
    h, name, n = k.OpenProcess(0x1000, False, pid), c.create_unicode_buffer(400), w.DWORD(400)
    if not h:
        return ""
    k.QueryFullProcessImageNameW(h, 0, name, c.byref(n))
    k.CloseHandle(h)
    return os.path.basename(name.value).casefold()


def asks_windows():
    """Is Windows asking whether a program may change this PC? It does that on a screen of its own that nobody else can see or press, or in a window in front."""
    pid = w.DWORD()
    u.GetWindowThreadProcessId(u.GetForegroundWindow(), c.byref(pid))
    if called(pid.value) == "consent.exe":
        return True
    d = u.OpenInputDesktop(0, False, 1)
    if d:
        u.CloseDesktop(d)
        return False
    if native.locked():
        return False
    import psutil
    return any((p.info["name"] or "").casefold() == "consent.exe" for p in psutil.process_iter(["name"]))


# ---- one request that waits -------------------------------------------------------------
def site(host):
    """example.co.uk of login.example.co.uk"""
    parts = (host or "").casefold().split(".")
    if parts[-1].isdigit():
        return ".".join(parts)
    return ".".join(parts[-3 if len(parts) > 2 and len(parts[-1]) < 3 and parts[-2] in ("co", "com", "org", "net", "gov", "gob", "gouv", "ac", "edu", "ne", "or") else -2:])


class Turn:
    def __init__(self, job, kind, say, look, ran, came, went=None):
        window = job.window
        self.kind, self.window, self.look, self.ran, self.came, self.steps = kind, copy.copy(window), look, ran, came, (went.steps if went else []) + job.steps
        self.filled, self.typed = dict(job.filled), job.typed
        self.job, self.rounds, self.end = job.past.job, went.rounds + 1 if went else 1, time.monotonic() + MOST
        self.page, self.url = hasattr(window, "tap"), getattr(window, "url", "") or ""
        self.tab = next((t["id"] for t in getattr(window, "tabs", ()) if t["selected"]), None)
        self.homes = went.homes if went else set()           # the sites this request is about: only there it goes on by itself
        for x in (self.url, *(s.get("url") for s in self.steps if s["do"] == "go")):
            self.knows(x)
        self.say = self.words(say)

    def knows(self, url):
        """A sign-in page often names in its address where it leads."""
        url = unquote(unquote(str(url or "")))
        self.homes |= {site(h) for h in re.findall(r"//([\w.-]+)", url if "//" in url else "//" + url)}

    def words(self, say=""):
        """One sentence, always with the same beginning, so that he knows it at once."""
        say = YOURS.sub("", say).strip()
        return f"{tongue.say('Your turn')}: {say}" if say else tongue.say(WORDS[self.kind])

    def ready(self, desktop):
        """He may have changed tabs while the request waited in line after his part."""
        page = self.window and desktop.known(self.window.at["window_id"])
        if not page or page.at.get("pid") != self.window.at.get("pid"):  # Windows can reuse a closed window's handle
            return None
        if self.tab and (not hasattr(page, "open_tab") or page.read().open_tab() != self.tab):
            raise pc.Trouble("The tab I waited for is no longer showing, so I stopped")
        return page

    def state(self):
        """clear: his part is done. there: it is not. away: he is somewhere else, so nobody knows. lost: what it waited in is gone."""
        if self.kind == "windows":
            return "there" if asks_windows() or native.locked() else "clear"      # behind the lock screen nobody can tell
        if not u.IsWindow(self.window.at["window_id"]):
            return "lost" if self.tab or self.kind == "other" else "clear"          # a small window for signing in closes by itself
        if self.kind == "admin":
            return "there"
        if self.kind == "java":
            return "there" if java.waits(self.window.at["window_id"]) else "clear"
        self.window.recent(.7)          # a page does not announce every change
        if self.tab:
            showing = next((t["id"] for t in self.window.tabs if t["selected"]), None)
            if showing != self.tab:
                return "away" if any(t["id"] == self.tab for t in self.window.tabs) or not self.window.tabs else "lost"
        kind = wall(self.window)
        if kind:
            self.knows(getattr(self.window, "url", ""))
            self.kind = kind
            return "there"
        if not self.page:
            return "clear" if self.kind != "other" else "there"
        if self.window.blind or not self.window.doc or self.window.loading() or overlay.waiting(self.window.body):
            return "there"
        if self.kind == "other" and self.window.url.split("#")[0] == self.url.split("#")[0]:
            return "there"
        return "clear" if site(urlsplit(self.window.url).hostname) in self.homes else "away"


class Handover:
    DO, PROMPT, PAGE = {"his turn"}, "", ("draw bar",)       # the bar's page has just begun, or found its way back after the PC slept

    def __init__(self, host):
        self.host, self.turn, self.back, self.lock = host, None, None, threading.Lock()

    # ---- waiting ------------------------------------------------------------
    def wait(self, turn, goal, talk, back, epoch):
        """The request stops here until he has done his part. back: who waits for what comes of it. epoch: a Stop since then counts. Says whether it does wait."""
        if turn.rounds > ROUNDS:
            return False
        self.end("Something else needs you now, so I let that one go.")
        turn.goal, turn.talk, turn.epoch = goal, talk, epoch
        with self.lock:
            self.turn, self.back = turn, back
        self.host.push(t="turn", text=turn.say)
        threading.Thread(target=self.watch, args=(turn,), daemon=True).start()
        return True

    def watch(self, turn):
        clear, kind, s, odd = 0, turn.kind, self.host.s, None
        while self.turn is turn:
            if turn.epoch != s.epoch:           # he said stop just before it began to wait
                return self.end(STOPPED, turn)
            time.sleep(.3)
            if time.monotonic() > turn.end:
                return self.end("I waited ten minutes and let it go. Ask me again if you still want it.", turn)
            if not turn.page and s.active:
                continue                        # reading a usual window again takes away the numbers that the other request works with
            try:
                state = turn.state()
            except Exception as e:              # it is just changing, or he wants it left alone
                if odd != type(e):              # once, not three times a second for ten minutes
                    odd = type(e)
                    self.host.log("note", text=f"his turn: {odd.__name__}")
                state = "there"
            if state == "lost":
                what = "page" if turn.page else "window"
                return self.end(f"The {what} I waited for is closed, so I let it go.", turn)
            clear = clear + 1 if state == "clear" else 0
            if clear > 1:                       # twice, because a page shows next to nothing on its way to the next one
                return self.go(turn)
            if state == "there" and turn.kind != kind:          # after the password comes the code
                kind, turn.say = turn.kind, turn.words()
                self.host.push(t="turn", text=turn.say)
                if self.host.live:
                    pc.news(self.host, turn.say)

    def take(self, turn=None):
        """Only one gets it: the request that goes on, or whoever ends it."""
        with self.lock:
            if self.turn is None or turn and turn is not self.turn:
                return None, None
            out, self.turn, self.back = (self.turn, self.back), None, None
        self.host.push(t="turn", text="")
        return out

    def go(self, turn=None):
        turn, back = self.take(turn)
        if turn:
            hwnd = turn.window.at["window_id"] if turn.window else None
            back.window, back.turn = turn if turn.tab or turn.kind == "other" else hwnd if hwnd and u.IsWindow(hwnd) else None, turn
            self.host.s.go_on(turn, back)
        return turn

    def end(self, why, turn=None):
        late = turn is not None                 # it ended by itself, so he hears it as well
        turn, back = self.take(turn)
        if turn:
            back.put(dict(status="stopped", say=why, steps=turn.steps))
            self.host.push(t="result", status="stopped", text=why, ms=0)
            self.host.log("note", text=f"his turn, let go: {why}")
            if late and self.host.live:
                pc.news(self.host, why)

    # ---- what the host asks for ------------------------------------------------
    def quick(self, text, window):
        return dict(do="his turn") if self.turn and (DONE.fullmatch(text) or tongue.through(self.host.said and self.host.goal)) else None          # goal: this one sentence. said has the talk before it as well, and is empty for another program

    def serve(self, step, window):
        if self.host.s.from_phone():
            raise RuntimeError("only somebody at the PC can say that his part is done")
        if not self.go():
            raise RuntimeError("nothing waits for him")

    def told(self, step):
        return "Going on"

    def around(self):
        t = self.turn
        return f"Waiting for the user to do his part ({t.say}) in the request {t.goal!r}. It goes on by itself after that." if t else ""

    def busy(self):
        return self.turn is not None

    def clicked(self, d):
        """What the bar was told last may have got lost on the way, and it would ask for his part for ever."""
        with self.lock:
            self.host.push(t="turn", text=self.turn.say if self.turn else "")

    def stop(self):
        self.end(STOPPED)

    def close(self):
        """Switched off, or the program ends."""
        self.stop()
