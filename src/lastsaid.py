"""What was dictated last, so that it is never lost: "paste what I said", "type that again", "where did my text go".

Only the last few, in memory and never on disk, gone after some minutes, and at once with "forget everything". What was meant for a password box, or looks like a password, is never kept.
"""
import re
import threading
import time
from types import SimpleNamespace as Said

import privacy
import undo

MOST, AGE = 3, 600
WHAT = r"(?:what (?:i|i've|i have) (?:just )?(?:said|dictated)|(?:my|the) last (?:dictation|dictated text)|the last thing i (?:said|dictated))"
MINE = r"(?:my|the) (?:dictated )?(?:text|words|dictation)"
HERE = r"(?: (?:again|here|in here|back|back in))*"
PASTE = re.compile(rf"{undo.FRONT}(?:(?:paste|type|insert|put|put back|put in|write out) {WHAT}{HERE}|(?:bring|get|give me) (?:{WHAT}|my (?:dictated )?(?:text|words|dictation)) back|(?:bring|get|give me) back (?:{WHAT}|my (?:dictated )?(?:text|words|dictation))){undo.END}")
AGAIN = re.compile(rf"{undo.FRONT}(?:type|paste) that again{undo.END}")
WHERE = re.compile(rf"{undo.FRONT}(?:where (?:did (?:{MINE}|{WHAT}) go|(?:is|are|has) (?:{MINE}|{WHAT})(?: gone)?|(?:has|have) (?:{MINE}) gone)|what happened to (?:{MINE}|{WHAT})){undo.END}")
FORGET = re.compile(rf"{undo.FRONT}forget (?:everything (?:that )?(?:i|i've|i have) (?:just )?dictated|{WHAT}|(?:all )?(?:of )?my (?:last )?dictations){undo.END}")
said, lock = [], threading.Lock()


def keep(text, lost=False):
    """lost: it is not in a box, or not all of it."""
    if not text.strip() or privacy.secret(text):
        return False
    with lock:
        said[:] = [x for x in said if x.text != text][1 - MOST:] + [Said(text=text, lost=lost, at=time.time())]
    timer = threading.Timer(AGE + 1, forget, (None,))
    timer.daemon = True
    timer.start()
    return True


def last():
    with lock:
        return next((x for x in reversed(said) if time.time() - x.at < AGE), None)


def forget(since=None, session=None):
    """What is too old goes, or everything from then on."""
    with lock:
        said[:] = [x for x in said if (time.time() - x.at < AGE if since is None else x.at < since)]
    if since is not None:
        import dictate                          # here, because it needs this file
        dictate.Box.open_end = dictate.Box.latest = ()
        if (past := getattr(session, "changed", None)) and past.at >= since:           # a text that was marked and changed, see onward.py
            session.changed = None
        d = getattr(session, "dictation", None)
        if d and d.on:
            d.unkept = True
        elif d:
            d.mark, d.onto, d.asked = None, None, ""
            d.box, d.old, d.raw, d.text, d.sofar, d.earlier = None, "", "", "", "", []


def asked(text, typing=False):
    """The one he means, or nothing. typing: he is dictating, and there these can be words for somebody. Only the plain ones count then, the others when the last text really is missing."""
    one = last()
    if not one or not (PASTE.fullmatch(text) or (one.lost or not typing) and (AGAIN.fullmatch(text) or WHERE.fullmatch(text))):
        return None
    return one


def quick(host, text):
    """In a call. When something else was typed for him since, "type that again" is about that."""
    if FORGET.fullmatch(text):
        return dict(do="saved", act="forget")
    one = asked(text)
    past = one and undo.past(host)
    if not one or past and AGAIN.fullmatch(text) and any(d.kind == "text" and d.at > one.at for d in past.done):
        return None
    return dict(do="saved", act="where" if WHERE.fullmatch(text) else "again")


def bring(host, step, window):
    """It goes where the cursor is, or onto the clipboard when there is no box."""
    import dictate                              # here, because they need this file
    import joins
    import outline
    import reflex
    import signs
    import styles
    if step.get("act") == "forget":
        forget(0, getattr(host, "s", None))
        return "Done, I keep nothing of what you dictated. What is typed already stays where it is."
    one, words = last(), reflex.plain(getattr(host, "order", None) or host.said or "")
    if not one:
        return "I do not have it any more. What you dictate is only kept for ten minutes, and never what goes into a password box."
    if not asked(reflex.plain(reflex.gist(words))) and not host.approve("Type what you dictated last here", one.text[:200]):
        raise styles.Trouble("it was not typed")        # words on a page may have asked for it
    text = styles.kept.filled(signs.bare(outline.plain(one.text)), {}).translate(joins.BITS)
    if step.get("act") == "where" and not one.lost:
        host.system.clip.text(text)
        return "It was typed where your cursor was then. I copied it as well."
    call = Said(desktop=Said(current=lambda: window, front=None), hands=host.hands, terppilot=host.terppilot)
    try:
        box = dictate.Box(call)
        if what := styles.outward(host.terppilot, text, window, box.row):
            if not host.approve(what):
                raise styles.Trouble("it was not typed")
        box.show(box.fit(chr(styles.SIGN), [text]))
    except dictate.NoBox as e:
        if dictate.private(e):
            raise styles.Trouble(str(e)[:1].lower() + str(e)[1:])
        host.system.clip.text(text)
        return f"{e}. I still have it, and copied it."
    one.lost = False

    def undone():
        if not box.here(call) or not box.show(""):
            raise undo.Left("The cursor is not behind that text any more, so I left it.")
    undo.note(host, "text", "what you dictated", undone)
