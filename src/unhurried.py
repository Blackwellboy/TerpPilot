"""More time to speak, for whoever talks slowly, stutters, or stops in the middle of a sentence: "give me more time to speak", "wait longer before you
answer", "you can answer faster again".

One setting, usual, longer or longest, that also stands on the settings page. access.py keeps it, and words.extra() is what everybody who waits for the end of
his words adds to the usual time. A stop never waits for it, nor does a no. A question for his yes stays open for ten minutes while it is on.
"""
import re

import access
import words
from pc import Trouble

NOW = r"(?: (?:from now on|in general|when i(?:'m| am) (?:talking|speaking)|when i (?:talk|speak|pause)))?"
MORE = r"(?:even |a (?:little |bit |little bit )?|some |much |lots of |a lot )?"
SAY = r"(?:speak|talk|answer you|finish (?:(?:my (?:sentences?|words)|speaking|talking|what i(?:'m| am) saying))|say (?:it|things|something|what i (?:want|mean))|get (?:my words|the words|it|words) out)"
ANSWER = r"(?:answer(?:ing)?(?: me)?|repl(?:y|ying)(?: to me)?|respond(?:ing)?(?: to me)?|act(?:ing)?)"
LONGER = re.compile(rf"(?:give me|i need|i want|let me have|allow me) {MORE}(?:more|extra|longer) time (?:to {SAY}|for (?:speaking|talking|my sentences)|when i (?:speak|talk))(?: please)?{NOW}|"
                    rf"(?:wait|pause) (?:for )?(?:me )?{MORE}(?:longer|more)(?: for me)?(?: time)? (?:before|until) (?:you )?{ANSWER}{NOW}|(?:wait|pause) {MORE}longer (?:when|after|if) i (?:pause|stop|stutter)(?: (?:talking|speaking))?|"
                    rf"don't cut me off|(?:be|have) (?:more patient|more patience)(?: with me| when i (?:speak|talk|pause|stutter))?|(?:answer|reply|respond)(?: to)?(?: me)? {MORE}(?:slower|less quickly){NOW}|"
                    r"(?:don't|do not|stop) (?:cut(?:ting)? me off|interrupt(?:ing)? me|answer(?:ing)?|repl(?:y|ying))(?: so (?:soon|quickly|fast|early))? (?:when i (?:pause|stutter|stop for a moment|am not done|'m not done)|(?:before|until) i(?:'m| am| have|'ve) (?:done|finished)(?: (?:talking|speaking|my sentence))?)")
LONGEST = re.compile(rf"(?:give me|i need) (?:the most|as much) time (?:as (?:you can|possible) )?to {SAY}|wait as long as (?:you can|possible) before you {ANSWER}|give me all the time (?:you can |there is )?to {SAY}")
FASTER = re.compile(rf"(?:you can |you may )?(?:answer|reply|respond)(?: to)?(?: me)? (?:at (?:the|your) (?:usual|normal) speed|as (?:usual|fast as (?:before|usual)|quickly as (?:before|usual))|(?:faster|quicker|more quickly|sooner|quickly|normally) again)|"
                    rf"(?:i don't|i do not|i no longer) need (?:any |the |that )?(?:more |extra |longer )*time to {SAY}(?: (?:any ?more|now|any longer))?|(?:you )?(?:don't|do not) (?:have to |need to )?wait (?:so |that |as )?long(?:er)?(?: any ?more)? before you {ANSWER}(?: any ?more)?|"
                    rf"(?:wait (?:the )?(?:usual|normal)(?: time| amount of time)?|stop waiting (?:so long|longer)) before (?:you )?{ANSWER}")
LESS = re.compile(rf"(?:you can |you may )?(?:answer|reply|respond)(?: to)?(?: me)? (?:a (?:little |bit |little bit ))?(?:faster|quicker|sooner|more quickly){NOW}|(?:don't |do not )?wait (?:a (?:little |bit |little bit ))?(?:less(?: time| long)?|shorter|not so long) before (?:you )?{ANSWER}")
HOW = re.compile(rf"how (?:long|much longer) (?:do|will) you wait (?:for me )?(?:before you {ANSWER}|when i pause|until you {ANSWER})|how much time (?:do i have|do you give me) to {SAY}")
SAYS = dict(usual="Okay, I answer as soon as you sound finished.", longer="Okay, I wait over a second longer before I answer. Stop still works at once.", longest="Okay, I wait almost three seconds longer before I answer. Stop still works at once.")
NAMES = tuple(words.LONGER)


class Unhurried:
    DO, PROMPT = {"patience"}, ""       # said in a few fixed ways, and none of them needs a model

    def __init__(self, host):
        self.host = host

    def quick(self, text, window):
        at = NAMES.index(access.wants["patience"])
        if HOW.fullmatch(text):
            return dict(do="patience", act="how")
        if LONGEST.fullmatch(text):
            return dict(do="patience", to="longest")
        if FASTER.fullmatch(text):
            return dict(do="patience", to="usual")
        if LESS.fullmatch(text):
            return dict(do="patience", to=NAMES[max(0, at - 1)])
        if LONGER.fullmatch(text):
            return dict(do="patience", to=NAMES[min(2, at + 1)], most=at == 2, **(dict(more=True) if text == "be more patient" else {}))         # more: "be more patient" may go on, "with your brother"
        return None

    def serve(self, step, window=None):
        if step.get("act") == "how":
            return dict(usual="I answer as soon as you sound finished. Say give me more time to speak, and I wait longer.", longer="Over a second longer than usual.", longest="Almost three seconds longer than usual, and that is the longest.")[access.wants["patience"]]
        to = step.get("to")
        if to not in NAMES:
            raise Trouble("How long I wait can be usual, longer or longest")
        if step.get("most"):
            return "I wait as long as I can already, almost three seconds longer than usual."
        self.host.push(t="unhurried", to=to)
        if words.pace != to:                    # nobody took it: he would count on it
            raise Trouble("I could not change how long I wait. It is on the settings page, under Voice")
        return SAYS[to]

    def told(self, step):
        return "Looked at how long I wait" if step.get("act") == "how" else "Changed how long I wait"

    def stop(self):
        pass

    def close(self):
        pass
