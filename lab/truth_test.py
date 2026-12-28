"""Whose words does it act on: ElevenLabs heard "Open Kubek", the voice service sent "Open G". No window, no microphone, nothing goes out.    python lab/truth_test.py"""
import queue, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as N
from unittest.mock import MagicMock
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]; sys.stdout.reconfigure(encoding="utf-8")
import app
bad = 0


def session(best=True):
    s = MagicMock(spec=app.Session); ran = []
    for name in "sort_out here noted_here early sure_of better second".split():
        setattr(s, name, getattr(app.Session, name).__get__(s))
    now = time.perf_counter()
    s.__dict__.update(truth=("", -99.0), handed=[], since=[], taken=0, turn=[], kept="", owed=0.0, put_off=[], off=(0.0, ""), piece=("", 0.0), state="live", mode="", playing=False, saying="", caught=0.0, covered=0.0,
                      pending=None, active=None, trying="", head=None, jobs=queue.Queue(), lane=threading.RLock(), ear=now, wrote=now - 1, closed=now, turned=0.0, silenced=(0.0, ""), outcome=None, alone=False, claim=None,
                      phrase=0, began=None, near=0.0, recent=[], tried="", epoch=1, got_for=("", []), last=None, ears=N(best=best, far=N(failed=None) if best else None, talking=False, level=1.0, model=1), log=lambda kind, **k: ran.append((kind, k)))
    s.without.side_effect = s.meant.side_effect = lambda t: t
    for quiet in "played rung moded quoting ends in_line beside adds far running may_go_on".split():
        if hasattr(s, quiet): getattr(s, quiet).return_value = False
    s.terppilot, s.steer = N(live_task=None), lambda *a, **k: False; s.traced = []; s.push = MagicMock(); s.voice = N(kind='chatgpt', hush=lambda: None); s.lined, s.going, s.quiet, s.raw, s.answered = -99.0, None, None, '', -99.0; s.line = MagicMock(); s.line.about.return_value = False; s.called_off.return_value = None; s.host.doing.return_value = s.host.awaits.return_value = False; s.onto.return_value = []
    return s, ran


def check(name, ok, more=""):
    global bad; bad += not ok; print("good" if ok else "BAD ", name, more)


def said(ears, service, best=True):
    s, log = session(best); now = time.perf_counter()
    try: s.here(ears, now - .8, now - .3)
    except TypeError as e: print("   (", str(e)[:80], ")")       # what comes after the words are kept is not what is tested here
    s.handed, s.piece = [], ("", 0.0); s.turn = app.words.clean(service); s.sort_out(dict(id="1", text=service, talk=[]))
    return [c.args[0] for c in s.goes.call_args_list], log


s, log = session()
s.noted_here("Open Kubek.", time.perf_counter())
s.noted_here("Type what I say: Dear Ada.", time.perf_counter())
check("opening dictation clears an earlier correction and leaves no text in the log", not s.sure_of() and log[-1][1]["text"] == "(not kept)", log)
got, log = said("Open Kubek.", "Open G"); check("ElevenLabs' words are done", got == ["Open Kubek."], got)
got, log = said("Click Kubek.", "Click back"); check("and not a page back", got == ["Click Kubek."], got)
got, log = said("Click Rebeck.", "Quick back"); check("not one word the same, and it is still done", got == ["Click Rebeck."], got)
got, log = said("Open Kubek.", "Open G", best=False); check("without ElevenLabs it is as before", got == ["Open G"], got)
got, log = said("Send it.", "Don't send it"); check("a no is never lost", got == ["Don't send it"], got)
s, log = session(); s.unsaid.return_value = "Open G"; s.early(); check("half a second early on the worse words: no", s.jobs.empty())
s, log = session(best=False); s.unsaid.return_value = "open youtube"; s.early(); check("without ElevenLabs the short way is still there", not s.jobs.empty())


import native, went
class Shared:
    """One "pressed since" for everybody who asks, as Windows has it. 10 is in front, and he clicks 20."""
    front, since = 10, 0
    def GetAsyncKeyState(s, k): got, s.since = int(k == s.since), s.since if k != s.since else 0; return got
    def GetForegroundWindow(s): return s.front
    def WindowFromPoint(s, p): return s.front
    def GetAncestor(s, h, _): return h
    def IsWindowVisible(s, h): return 1
    IsIconic = GetCursorPos = lambda s, *a: 0
    def EnumWindows(s, f, _): [f(h, 0) for h in (10, 20)]
was = native.u, went.u, native.kind; u = native.u = went.u = Shared(); native.kind = lambda h: "x"
w, bar = went.Went(), N(button=False, began=False, windows={}); w.look(); u.front, u.since = 20, 1; app.Server.pressed(bar); got = w.look(), w.look()
check("a quick click into another window is seen, also when the bar has asked about the button first, and only once", got == ((20, True), (20, False)), got)
native.since(0x1B, "escape"); w.look(); u.since = 0x1B; w.look(); got = native.since(0x1B, "escape"), native.since(0x1B, "escape"); check("an Escape is heard, also when somebody else has asked about it first, and only once", got == (1, 0), got); native.u, went.u, native.kind = was
print("good" if not bad else f"{bad} not good"); sys.exit(bool(bad))
