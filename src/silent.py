"""Silent: no microphone and no sound from any part of the program, until he wants them back. For an open office, a sleeping child, and whoever cannot speak or hear.

One switch in the settings, or one sentence: "be silent from now on" and "talk to me again". What was a sound is something to see instead, and what
said "say ..." says "type ...". The page of the bar holds the microphone and the loudspeaker, and keeps both shut (ui/capsule.html). Here is what the rest has to know.
"Be quiet" in a call is something else: there he still talks, and only the answers are written.
"""
import json
import re
from pathlib import Path

import tongue
import words

on = False
LASTS = r"(?:from (?:now|here) on|always|for good|forever|permanently|all the time|until i (?:say|tell you)(?: otherwise| so)?)"
ON = re.compile(words.BEGINS + rf"(?:(?:be|stay|keep|remain|go) (?:completely |totally )?silent {LASTS}|{LASTS} (?:be|stay|keep|remain) (?:completely |totally )?silent"
                r"|(?:turn|switch) on (?:the )?silent(?: mode)?|(?:turn|switch) (?:the )?silent(?: mode)? on"
                rf"|(?:make )?no (?:more )?sounds?(?: at all)? {LASTS}|{LASTS} (?:make )?no (?:more )?sounds?)(?: please| thanks| thank you)?$")
ALONE = re.compile(words.START + r"(?:(?:be|stay|keep|go) silent|silent(?: mode)?)(?: please)?$")
OFF = re.compile(words.START + r"(?:talk to me(?: again)?|you can (?:talk|speak)(?: to me)?(?: again)?|start (?:talking|speaking)(?: to me)? again"
                 r"|(?:turn|switch) off (?:the )?silent(?: mode)?|(?:turn|switch) (?:the )?silent(?: mode)? off|(?:stop being|end|leave) silent(?: mode)?)(?: now| please)*$")
# The program's own hints, and only these: what a model writes, or somebody in a mail, stays as it is.
KNOWN = ("undo that", "leave the call", "done", "i['\u2019]m back", "stop watching", "free up space", "connect ", "keep scrolling", "have an agent do it", "do it for me", "copy the lesson",
         "leave step ", "what['\u2019]s new", "update yourself", "what came in", "set (?:it|the first one) up", "set up the first one", "set it up", "start [^\"]+ routine\"", "don['\u2019]t talk during calls")
HINT = re.compile(rf"\b(say)(?= (?:[\"\u201c](?:{'|'.join(KNOWN)})|which one|(?:start|stop) noticing\b|make a lesson|next when|so if you still|stop the agent|stop if you|done first|done\.?$))|(?:(?<=[.,;:?] )|(?<=then )|^)(say)(?= it again)|(?<=and )(say)(?= it again\.?$)|(?<=until you )(say)(?= stop\b)", re.I)


def use(settings):
    """The switch, as it stands in his settings. True when that is a change."""
    global on
    was, on = on, settings.get("silent") is True
    return on != was


def kept(data):
    """The switch, for a program of ours that runs by itself: the one that makes the copies, for example."""
    try:
        return json.loads((Path(data) / "settings.json").read_text("utf-8-sig")).get("silent") is True
    except (OSError, ValueError, AttributeError):
        return on


def wish(text, live=True):
    """Does he ask for it with these words, or take it back? True, False, or None for anything else: "talk to me about Rome" is a request.
    live: a call is open. There "be silent" is for this call, and typed without one it can only mean all of it."""
    # A quoted example or an unfinished thought must not reopen the microphone.
    # Inspect the original punctuation before translation and clean() discard it.
    if tongue.QUOTATION.search(text) or re.search(r"\.\.\.|…", text):
        return None
    said = " ".join(words.clean(tongue.en(text)))
    if tongue.QUESTION.search(tongue.tidy(text)) and not re.search(r"\b(?:can|could|would|will) you\b|\bplease\b", said):
        return None
    return True if ON.match(said) or not live and ALONE.match(said) else False if on and OFF.match(said) else None


def typed(text):
    """One of the program's own lines, for somebody who does not talk to it."""
    new = HINT.sub(lambda m: "Type" if m[0][0] == "S" else "type", text) if on and text else text
    return text if new != text and tongue.say(new) == new and tongue.say(text) != text else new       # known in his language only the other way


def shut(key):
    """For a key that would open the microphone."""
    return " ".join(map(tongue.say, ("Silent is on, so the microphone stays shut.", f"Press {key} and type." if key else "Type to me.")))


def told(key, alarms=0):
    """What he reads when it begins: how he goes on, how it ends, and what will not wake him."""
    return " ".join(map(tongue.say, ["Silent from now on: no microphone, no sound.", f"Press {key} and type." if key else "Type to me.", "\u201cTalk to me again\u201d ends it."] + ["Alarms will only show, not ring."] * bool(alarms)))
