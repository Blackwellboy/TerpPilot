"""Errands in the web mail that is open: Gmail, or Outlook on the web, in his own browser with his own sign-in. And new entries for his calendar.

    find          the mail app's own search. One that fits is opened, several are named
    reply         an answer written into the open mail. Nothing here ever presses Send
    delete        the mails of certain senders, ticked one by one, after he has seen the list
    unsubscribe   the mail app's own button beside the sender, never a link inside a mail, after he has seen the list
    event         the calendar's own page for a new entry, with everything filled in by the address. He is asked with the exact day and time first,
                  and the page is read back before Save is pressed. Or a calendar file (.ics)

What a mail says is other people's text. No password, no key and no setting of his is touched.
"""
import datetime as dt
import os
import re
import time
import uuid
from urllib.parse import quote, unquote_plus, urlencode

import page                                 # first: it decides how COM runs in this program
import comtypes
import agenda
import effects
import pilot
import reflex
import undo
import when
import words
from pilot import Stop, Unsure
from pc import Trouble

HOMES = dict(google=["https://mail.google.com", "https://calendar.google.com"],
             outlook=["https://outlook.live.com", "https://outlook.office.com", "https://outlook.office365.com", "https://outlook.cloud.microsoft"])
TITLES = dict(google=re.compile(r"(?i) - Gmail$|\bGoogle (?:Calendar|Kalender|Agenda)\b|. - \S+@\S+ - (?!Outlook$)."), outlook=re.compile(r"\bOutlook$"))        # a company's Gmail has the company's name where "Gmail" would be
one_of = lambda text: re.compile(rf"(?i)(?:{text})(?=\W*(?:$|\())")      # "Reply (R)" is still Reply, "Reply all" is not
REPLY = one_of(r"reply|antworten|responder|répondre|rispondi|beantwoorden|odpowiedz|svara|yanıtla|ответить|返信|回复|답장")
REPLY_ALL = one_of(r"reply (?:to )?all|allen antworten|responder a todos|répondre à tous|rispondi a tutti|allen beantwoorden|odpowiedz wszystkim|svara alla|tümünü yanıtla|ответить всем|全員に返信|全部回复|전체 답장")
DELETE = one_of(r"delete|löschen|eliminar|supprimer|elimina|excluir|verwijderen|usuń|ta bort|sil|удалить|削除|删除|삭제")        # not "Delete forever"
CANCEL = one_of(r"cancel|abbrechen|cancelar|annuler|annulla|annuleren|anuluj|avbryt|iptal|отмена|キャンセル|取消|취소")
SAVE = one_of(r"save|speichern|guardar|enregistrer|salva|salvar|opslaan|zapisz|spara|kaydet|сохранить|保存|저장")
ENDED = re.compile(r"(?i)unsubscribed|abgemeldet|cancelado|désabonné|disiscri")
ENDS = one_of(r"abmelden|cancelar suscripción|annulla iscrizione")       # beside a sender these end a list. Elsewhere "Abmelden" signs him out
UNREAD = re.compile(r"(?i)^(?:unread|ungelesen|no leído|non lus?|non letto|ongelezen)\W+")
SUBJECT = re.compile(r"(.+) - \S+@\S+ - ")  # how Gmail calls the tab of an open mail
WAIT, MOST = 8, 25                          # seconds for a page; senders in one go
EVENING = re.compile(r"(?i)\b(?:dinner|supper|drinks?|party|concert|movies?|cinema|theat(?:er|re)|evening(?! (?:gown|dress))|bedtime|good ?night|night(?: (?:out|shift|class|walk|market|train|bus|flight))|(?:date|game|quiz|trivia|poker|bowling|family|girls'?|boys'?|guys'?) night|table for|abendessen|cena|dîner)\b")
MORNING = re.compile(r"(?i)\b(?:breakfast|morning|sunrise|frühstück|desayuno)\b")

flat = lambda text: " ".join(words.shown(text).casefold().split())
clean = lambda label: UNREAD.sub("", words.shown(label))
short = lambda label, most=110: pilot.whole(clean(label), most)
sender = lambda label: re.split(r" , " if " , " in label else ", ", label)[0][:90]        # Gmail has " , " behind the sender, who can be "Berger, Katrin"
brief = lambda label: agenda.title(", ".join(re.split(r" ?, ", label)[:2]) if " , " in label else label, 60)       # to be heard: who, and about what


# ---- what he says ------------------------------------------------------------------
CALENDAR = r"(?:my |the )?(?:(?P<which>google|outlook) )?calendar"
PUT = [re.compile(rf"(?:put|add|write|enter|save|mark|note|stick) (?P<a>.+?) (?:down )?(?:on|in|into|onto|to) {CALENDAR}(?: (?P<b>.+))?"),
       re.compile(rf"(?:add|put|make|create|enter|schedule) (?:an? )?(?:new )?(?:calendar )?(?:event|appointment|entry) (?:(?:on|in|into|to) {CALENDAR} )?(?:called |named |titled |for )?(?P<a>.+)(?P<b>)")]
OPEN = re.compile(r"(?:find|search for|look for|look up|open|open up|show me|pull up|bring up|where is|where's|go to)(?: me)? (?:the |that |an? |my )?(?P<new>(?:very )?(?:last|latest|newest|most recent) )?"
                  r"(?P<adj>(?:(?!from\b|about\b)[\w'-]+ ){0,3}?)(?:e ?mails?|mails?)(?: (?:from|by) (?P<who>.+?))?(?: (?:about|regarding|with|on) (?P<what>.+?))?(?: from (?P<who2>.+?))?(?: in (?:my )?(?:gmail|outlook|inbox))?")
VAGUE = re.compile(r"^with\b|\b(?:it|this|that|these|those|him|her|them|me|new|unread|next|other|another|first|second|third|all|every|and|or|draft|sent|today|yesterday|(?:mon|tues|wednes|thurs|fri|satur|sun)day|week|month)\b")
SPAN = re.compile(rf"(.*?) ?\bfor (?P<span>{reflex.SPANS})")
CLOCK = rf"(?:{when.HOUR})(?: [0-5]\d)?|noon|midnight"
RANGE = re.compile(rf"(?P<front>.*?) ?\b(?:(?:from|at|between) )?(?P<a>{CLOCK})(?: (?P<p>am|pm))? (?:to|till|until|and) (?P<b>{CLOCK})(?: (?P<q>am|pm))?(?P<back> .+)?")
MONTH = "|".join(when.MONTHS)
CUT = re.compile(rf"(?i)\b({'|'.join(x[:3] for x in when.MONTHS if len(x) > 3)}|sept|{'|'.join(x[:3] for x in when.DAYS)}|tues|thur|thurs)\b\.?")       # "Jan 5", "Tue"
DATED = re.compile(rf"(?:on )?(?P<name>{'|'.join(when.DAYS)}) (?=(?:the )?(?:(?:{MONTH})|\d+(?:st|nd|rd|th)? (?:of )?(?:{MONTH})) )")
STRAY = re.compile(rf"\b(?:{'|'.join(when.DAYS)}|{MONTH}|tomorrow|today|tonight|noon|\d+ ?[ap]m|\d+ ?ish)\b|\b(?:at|by|around) (?:about )?half (?:{when.HOUR})\b|^(?:in the )?(?:morning|afternoon|evening|night) (?:called|named|with|for)\b|^(?:on|at|for|in|to|after|before)$|^(?:after|before) lunch\b|^(?:as|off)\b|\bat (?:{when.HOUR})(?: [0-5]\d)?(?= |$)")        # "lunch at 12:30" has a time, so tomorrow is no whole day
LASTS = re.compile(rf"(?:(?:quick|short|long) )?(?P<span>(?:an? )?half(?: an)? hour|{reflex.SPANS})(?: long)? (?P<what>.+)")          # "a 30 minute call with Dana"


def iso(text):
    """"2027-01-05", "2027-01-05 10:30" and "2027-01-05 10:30-11:15"."""
    if re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:Z|[+-]\d\d:\d\d)", text):       # the end of it is a time zone, and not when it is over
        try:
            start = dt.datetime.fromisoformat(text).astimezone().replace(tzinfo=None)
            return start, start + dt.timedelta(hours=1), False
        except (ValueError, OverflowError, OSError):
            return None
    m = re.fullmatch(r"(\d{4}-\d\d-\d\d)(?:[ T](?:at )?(\d\d?:\d\d)(?::\d\d)?)?(?: ?(?:-|to|until) ?(\d\d?:\d\d))?", text)
    try:
        at = lambda clock: dt.datetime.strptime(f"{m[1]} {clock}", "%Y-%m-%d %H:%M")
        if not m or m[3] and not m[2]:
            return None
        if not m[2]:
            return at("0:00"), at("0:00") + dt.timedelta(1), True
        start, end = at(m[2]), at(m[3]) if m[3] else at(m[2]) + dt.timedelta(hours=1)
        return start, end + dt.timedelta(end <= start), False
    except ValueError:
        return None


def minutes(clock, half=""):
    """Minutes since midnight for "10 30", with am or pm if that was said."""
    t = when.TIME.fullmatch(f"{clock} {half}".strip())
    t = t and when.of_time(t)
    return t and ((t[0] % 12 + 12 * (half == "pm")) if half else t[0]) * 60 + t[1]


def timed(text, now, about=""):
    """(start, end, whole day) for "thursday at 3", "march 3", "friday from 6 to 8 pm" or "2027-01-05 10:30", or None. about: dinner at 7 is in the evening."""
    text = str(text or "").strip()
    if got := iso(text):
        return got
    text = CUT.sub(lambda m: next(x for x in when.MONTHS + when.DAYS if x.startswith(m[1].casefold())), re.sub(r"(?<=[\dmM]) ?[-\u2013] ?(?=\d)", " to ", text))
    text = re.sub(r"\b([ap]) m\b", r"\1m", re.sub(r"(?<=\d)(am|pm)\b", r" \1", " ".join(words.clean(text))))
    long, until, name = None, None, ""
    if m := DATED.match(text):              # "Tuesday, January 5": the date counts, and the name has to fit
        text, name = text[m.end():], m["name"]
    if m := SPAN.fullmatch(text):
        text, long = m[1], reflex.seconds(m["span"])
        if not long:
            return None
    if (m := RANGE.fullmatch(text)) and not re.search(rf"(?:{MONTH})$", m["front"]):
        half = m["p"] or ""
        if m["q"] and not half:             # "3 to 4 pm", and "11 to 1 pm"
            a, b = minutes(m["a"], m["q"]), minutes(m["b"], m["q"])
            if a is None or b is None:
                return None
            half = m["q"] if a < b else "am" if m["q"] == "pm" else "pm"
        text, until = " ".join(f"{m['front']} at {m['a']} {half}{m['back'] or ''}".split()), (m["b"], m["q"] or "")
    got = when.read(text)
    if not got or not got.keys() <= {"day", "time"}:
        return None
    day, t = got.get("day"), got.get("time")
    whole = not t and not (day["of"] or day["of2"] or day["near"] == "tonight")
    if whole:
        date = when.on_day(day, now)
        start = date and dt.datetime.combine(date, dt.time())
    else:
        step = when.meant(got, False, False, now)
        start = step and "on" in step and dt.datetime.fromisoformat(f"{step['on']}T{step['at']}")
    if not start:
        return None
    if name and start.weekday() != when.DAYS.index(name):
        raise Trouble(f"{said_day(start, now)} is a {start:%A}, not a {name.capitalize()}")
    if whole:
        return None if long or until else (start, start + dt.timedelta(1), True)
    if t and not t["part"] and (h := when.of_time(t)) and not h[3] and 5 <= h[0] < 12:
        start += dt.timedelta(hours=12 if EVENING.search(about) and start.hour < 12 else -12 if MORNING.search(about) and start.hour > 11 else 0)
    if not until:
        return start, start + dt.timedelta(seconds=long or 3600), False
    b = minutes(*until)
    if b is None:
        return None
    midnight = dt.datetime.combine(start.date(), dt.time())
    ends = [midnight + dt.timedelta(minutes=x) for x in ([b % 1440] if until[1] or b >= 780 or until[0] == "noon" else [b % 720, b % 720 + 720])]        # "from 4 to 12" ends at midnight
    return start, min(x + dt.timedelta(x <= start) for x in ends), False


def heard(said, now):
    """A new entry whose every word is understood: {title, start, end, whole, which}. said: reflex.plain() of his words."""
    m = next((m for rule in PUT if (m := rule.fullmatch(said))), None)
    if not m or len(said) > 200 or reflex.JOINED.search(said):
        return None
    if re.search(rf"\bat (?:five|ten|twenty(?: five)?|5|10|20|25) (?:to|till) (?:{when.HOUR})\b", said):
        return None                         # "at ten to one": 12:50, or from ten to one?
    text, more, got, title = re.sub(r"^(?:an? |the |my )(?=\w)", "", m["a"]), re.sub(r"^for ", "", m["b"] or ""), None, ""
    try:
        if more:
            got, title = timed(more, now, text), text
        else:
            cuts = [x.start() for x in re.finditer(" ", text)]
            for at, front in [(x, False) for x in cuts] + [(x, True) for x in reversed(cuts)]:        # as much of the time as there is, at the end, or in front
                a, b = text[:at], text[at + 1:]
                if got := timed(a, now, b) if front else timed(b, now, a):
                    title = re.sub(r"^(?:to|for) ", "", b) if front else re.sub(r" (?:for|on|at)$", "", a)
                    break
    except Trouble:                         # "Monday, January 5" and it is a Tuesday: the brain asks him
        return None
    if not got or not title or VAGUE.search(title) or when.VAGUE.search(title) or when.SPEAKS.search(title) or STRAY.search(title):      # STRAY: another time in it, so one of the two was not understood
        return None
    if re.search(rf"\bfor {reflex.SPANS}(?= |$)", title):
        return None                         # "party for 2 hours ... at 9"
    title = re.sub(r"^(?:called|named|titled) (?=\w)", "", title)
    if m2 := LASTS.fullmatch(title):
        long = 1800 if "half" in m2["span"].split()[:2] and "and a half" not in m2["span"] else reflex.seconds(m2["span"])
        if not long:                        # "happy hour with Sam"
            return dict(title=title, start=got[0], end=got[1], whole=got[2], which=m["which"] or "")
        if long > 28800 or re.match(r"the ", m["a"]):          # "the ten minute play festival", "a 24 hour race": that is what it is called
            return None
        if got[2] or (got[1] - got[0]).total_seconds() not in (3600, long):          # no time of day, or it ends at another time than he says
            return None
        title, got = title if re.match(r"(?:with|for|of|to|at|on|in|and)\b", m2["what"]) else m2["what"], (got[0], got[0] + dt.timedelta(seconds=long), False)
    return dict(title=title, start=got[0], end=got[1], whole=got[2], which=m["which"] or "")


def wanted(said):
    """Which mail he wants to see: {from, words, newest}, or None."""
    m = OPEN.fullmatch(said)
    if not m or reflex.JOINED.search(said):
        return None
    who, about = (re.sub(r"^(?:my|the|an?) ", "", x.strip()) for x in (m["who"] or m["who2"] or "", " ".join(x for x in (m["adj"], m["what"]) if x)))
    both = f"{who} {about}".strip()
    if not both or VAGUE.search(both) or len(both.split()) > 8:
        return None
    return {k: v for k, v in {"from": who, "words": " ".join(about.split()), "newest": bool(m["new"])}.items() if v}


def said_day(start, now):
    return f"{start:%A}, {start:%B} {start.day}" + (f", {start.year}" if start.year != now.year else "")


def said_time(start, end, whole, now):
    """"Thursday, December 24, from 3 to 4 PM"."""
    if whole:
        return f"{said_day(start, now)}, all day"
    return f"{said_day(start, now)}, {agenda.between(start, end)}" + (f" on {said_day(end, now)}" if end.date() != start.date() else "")


# ---- the calendar's own page, and a file ----------------------------------------------
def address(kind, home, user, e):
    """The page for a new entry with everything filled in. home: where his calendar is; user: which of his Google accounts."""
    a, b, where = e["start"], e["end"], {"location": e["where"]} if e["where"] else {}
    if kind == "google":
        day = "%Y%m%d" if e["whole"] else "%Y%m%dT%H%M%S"
        return f"{home}/calendar/u/{user}/r/eventedit?" + urlencode(dict(text=e["title"], dates=f"{a:{day}}/{b:{day}}", **where), quote_via=quote)
    times = dict(allday="true", startdt=f"{a:%Y-%m-%d}", enddt=f"{b:%Y-%m-%d}") if e["whole"] else dict(startdt=a.astimezone().isoformat(), enddt=b.astimezone().isoformat())
    return f"{home}/calendar/0/deeplink/compose?" + urlencode(dict(path="/calendar/action/compose", rru="addevent", subject=e["title"], **times, **where), quote_via=quote)


def differs(values, e):
    """What the boxes of the page do not have as it should be, or nothing. The names of the boxes are translated, so it goes by what is in them."""
    values = [words.shown(v) for v in values if v]
    clocks = [re.fullmatch(r"(\d\d?)[:.h](\d\d)(?: ?([apAP])\.?[mM]\.?)?", v) for v in values]
    clocks = {(int(m[1]) % 12 + 12 * (m[3].casefold() == "p") if m[3] else int(m[1])) * 60 + int(m[2]) for m in clocks if m}
    day = e["start"]

    def on(v):
        has, named = [int(x) for x in re.findall(r"\d+", v)], {n for n, x in enumerate(when.MONTHS, 1) if re.search(rf"(?i)\b{x[:3]}", v)}
        return day.day in has and day.year in has and (day.month in has if len(has) > 2 else day.month in (named or {day.month}))
    if not any(flat(v) == flat(e["title"]) for v in values):
        return "the title"
    if not any(map(on, values)):
        return "the day"
    return "" if e["whole"] or {x.hour * 60 + x.minute for x in (day, e["end"])} <= clocks else "the time"


def ics(e, now=None):
    """The entry as a calendar file that every calendar program can take."""
    esc = lambda text: re.sub(r"([\\;,])", r"\\\1", words.shown(text))
    utc = lambda t: f"{t.astimezone(dt.timezone.utc):%Y%m%dT%H%M%SZ}"
    at = lambda name, t: f"{name};VALUE=DATE:{t:%Y%m%d}" if e["whole"] else f"{name}:{utc(t)}"
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//TerpPilot//EN", "BEGIN:VEVENT", f"UID:{uuid.uuid4()}@terppilot", f"DTSTAMP:{utc(now or dt.datetime.now())}", at("DTSTART", e["start"]), at("DTEND", e["end"]),
             f"SUMMARY:{esc(e['title'])}", *([f"LOCATION:{esc(e['where'])}"] if e["where"] else []), "END:VEVENT", "END:VCALENDAR"]
    out = []
    for raw in (line.encode() for line in lines):
        while len(raw) > 74:                # no line may be longer than 75 bytes, and no letter is cut in two
            cut = 74
            while raw[cut] & 0xC0 == 0x80:
                cut -= 1
            out, raw = out + [raw[:cut]], b" " + raw[cut:]
        out.append(raw)
    return b"\r\n".join(out) + b"\r\n"


# ---- the pages ------------------------------------------------------------------
def site(url):
    """(google or outlook, where it lives), or two times nothing."""
    return next(((kind, home) for kind, homes in HOMES.items() for home in homes if str(url).startswith(home + "/")), ("", ""))


def base(url):
    """The address of his mailbox, with the account he is in, or nothing if this is not one."""
    kind, home = site(url)
    m = kind and re.match(re.escape(home) + (r"/mail/(?:u/\d+/)?" if kind == "google" else r"/mail/(?:\d+/)?"), url)
    return m[0] if m else ""


def mails(window):
    """The mails in the list that shows: an entry with a box to tick right behind it, in both of them."""
    out, last = [], None
    for n, r in enumerate(window.body):
        if r["role"] in ("DataItem", "ListItem") and r["label"]:
            last = n, r
        elif r["role"] == "CheckBox" and last and n - last[0] < 3:
            out.append(dict(row=last[1], box=r, label=clean(last[1]["label"])))
            last = None
    return out


own = lambda row: row["role"] in ("Button", "Hyperlink", "SplitButton", "MenuItem") and not re.search("[/:]", str(row.get("value") or ""))      # the mail app's own button. A link inside a mail leads somewhere, if only to "mailto:"
ends = lambda row: own(row) and len(row["label"]) < 40 and (effects.ends(row["label"]) == "unsubscribe" or bool(ENDS.match(row["label"])))
buttons = lambda rule, window: [r for r in window.body if own(r) and rule.match(r["label"] or "")]
many = lambda n, thing="email": f"{n} {thing}{'s' * (n != 1)}"


class Mailweb:
    DO = {"mail", "event"}
    PROMPT = ""                             # shown only with a mail page in front, or when he speaks of his calendar
    STEPS = ('\nThis is his {name}. Its own steps, quicker and safer than pressing:\n'
             '{{"do":"mail","act":"find","from":"Katrin","words":"deposit"}} searches all his mail and opens the one that fits. One or both of them, few words that stand in the mail; "newest":true for the last one\n'
             '{{"do":"mail","act":"reply","text":"..."}} writes an answer into the open mail and never sends it. With from or words it finds and opens that mail first; "all":true answers everybody\n'
             '{{"do":"mail","act":"unsubscribe","from":["Nike","Groupon"]}} and {{"do":"mail","act":"delete","from":["Uber"]}} (all mails of these senders that show; "words" for one certain mail)\n'
             'They ask him with the exact list and report by themselves: after reply, unsubscribe and delete only {{"do":"done"}}. Filters are made at {rules}')
    EVENT = ('\nAn entry in his calendar: {"do":"event","title":"Dentist","when":"Thursday at 3 pm","minutes":45,"where":"Lindenweg 4"}. when: his words or those of the mail, "2027-01-05 10:30", or a day alone. '
             'minutes and where only if known. If it stands in a mail, open that mail first: how long and where is further down in it. It opens the calendar, asks him with the exact time, saves and reads back by itself: after it only {"do":"done"}. "in":"file" makes a calendar file instead.')
    ABOUT = re.compile(r"(?i)\b(?:calendar|kalender|calendario|calendrier|agenda|appointments?|termin|ics)\b")

    def __init__(self, host):
        self.host, self.outcome, self.saved, self.start = host, "", {}, os.startfile
        self.known = None                   # the last search, and what it found

    terppilot = property(lambda self: self.host.terppilot)

    # ---- what the planner is told, and what needs no planner
    def seen(self, window):
        if not (home := base(getattr(window, "url", "") or "")):
            return ""
        google = site(home)[0] == "google"
        return self.STEPS.format(name="Gmail" if google else "Outlook on the web", rules=home + ("#settings/filters" if google else "options/mail/rules"))

    def fits(self, goal):
        return self.EVENT if self.ABOUT.search(goal or "") else ""

    def quick(self, text, window):
        if e := heard(text, dt.datetime.now()):
            at = dict(when=f"{e['start']:%Y-%m-%d}") if e["whole"] else dict(when=f"{e['start']:%Y-%m-%d %H:%M}", minutes=round((e["end"] - e["start"]).total_seconds() / 60))
            return dict(at, do="event", title=self.as_said(e["title"]), more=True, **({"in": e["which"]} if e["which"] else {}))
        if (w := wanted(text)) and hasattr(window, "tap") and base(page.address(window.at["window_id"]) or ""):
            return dict(w, do="mail", act="find", sure=True, more=True)      # sure: when nothing is found, the brain looks
        return None

    def as_said(self, title):
        """"Lunch with Maya", and not "lunch with maya"."""
        m = re.search(r"\W+".join(map(re.escape, title.split())), str(getattr(self.host, "asked", "") or ""), re.I)
        title = " ".join((m[0] if m else title).split())
        return title[:1].upper() + title[1:]

    def told(self, step):
        return self.outcome.rstrip(".") or "Done"

    # ---- the steps
    def serve(self, step, window):
        self.outcome = self.terppilot.report = ""
        if getattr(self.terppilot, "guest", None):
            raise Trouble("his mail and his calendar are not for other programs")
        try:
            if step["do"] == "event":
                return self.event(step, window)
            if window is None or not hasattr(window, "tap") or not base(window.read().url):
                raise Trouble("there is no Gmail or Outlook mail page in front")
            act = dict(find=self.find, reply=self.reply, delete=self.delete, unsubscribe=self.unsubscribe).get(str(step.get("act")))
            if not act:
                raise Trouble("a mail step has act find, reply, unsubscribe or delete")
            return act(step, window)
        except comtypes.COMError:
            raise Trouble("the browser does not answer any more")

    def ask(self, what, item="", lines=()):
        """Blocks until he answered. The clock does not count this against the request."""
        self.terppilot.check()
        since = time.perf_counter()
        yes = self.host.approve(what, item, **(dict(many=lines) if lines else {}))
        self.terppilot.waited += time.perf_counter() - since
        self.terppilot.check()
        if not yes:
            raise pilot.No(what)

    def wait(self, window, test, wait=WAIT):
        """Reads the page until test has something, or gives what it has at the end."""
        end = time.perf_counter() + wait
        while True:
            self.terppilot.check()
            try:
                got = test(window.steady())
            except (Stop, Trouble):         # it is being drawn anew
                got = None
            if got or time.perf_counter() > end:
                return got
            time.sleep(.06)

    def says(self, text):
        self.outcome = self.terppilot.report = text
        return text

    # ---- finding
    def search(self, window, query, still=None):
        """The mails that the mail app finds for this, those that show. It takes a moment, and until then the old list stands there. still: from staying(), if more than one search belongs to it."""
        had, home = [m["label"] for m in mails(window)], site(window.url)
        google, still = home[0] == "google", still or pilot.staying(window)
        there = (lambda: unquote_plus(window.url).endswith("#search/" + query)) if google else lambda: "/id/" not in window.url
        try:
            if not google:
                raise Stop("there the search has no address")
            if there():
                had = None
            else:
                pilot.visits(window, window.url.partition("#")[0] + "#search/" + quote(query, safe=":()"), still)       # only the part behind the # changes, so the page is not loaded anew
        except page.Moved:                  # what he looks for would be typed into the tab he went to
            raise
        except Stop:                        # then by the search box, the first one on the page. A window without an address bar has only that
            still()
            now = window.steady()               # one look for both: between two he can go to another tab
            still()                             # and during that one: both can be his mail, of two accounts
            box = next((r for r in now.body if r["web"] and r["role"] in ("Edit", "ComboBox")), None) if home[0] and site(now.url) == home else None
            if box is None or not window.seek(box, query):
                raise Trouble("I cannot find the search box of this mail page" if box is None else "the search box did not take the words")
        began, last, since, asked = time.perf_counter(), None, 0, set(words.clean(query)) - {"from"}
        old = lambda now: bool(now) and now == had and (query, now) != self.known and not all(asked & set(words.clean(x)) for x in now)     # nothing says that this is what it found

        def ready(w):
            nonlocal last, since
            now, t = [m["label"] for m in mails(w)], time.perf_counter()
            if now != last:
                last, since = now, t
            return there() and not old(now) and not w.loading() and t - since > .25 and t - began > (2.5 if now == had else 1.5 if not now else 0)      # the same list as before, or none: that can still change
        done = self.wait(window, ready)
        still()                             # or what it finds there are not his mails, and the next search would go into that page
        got = mails(window)
        now = [m["label"] for m in got]
        if not done and old(now):           # the first one in it would be somebody else's mail
            raise Trouble("the mail page still shows the list from before, so its search has not answered yet")
        self.known = query, now
        return got

    @staticmethod
    def of(step):
        """The sender and the words, without the signs that mean something in a search. Some models write a list with one in it."""
        text = lambda x: " ".join(map(str, x)) if isinstance(x, list) else x
        return tuple(re.sub(r'[":(){}<>\\]+', " ", words.shown(text(step.get(k)) or "")).strip()[:80] for k in ("from", "words"))

    def look(self, step, window):
        """The mails he can mean: the sender and the words, and then all of it anywhere in the mail."""
        who, about = self.of(step)
        if not who and not about:
            raise Trouble("say who it is from, or words that stand in it")
        still = pilot.staying(window)
        return self.search(window, f"from:({who}) {about}".strip() if who else about, still) or who and self.search(window, f"{who} {about}".strip(), still) or []

    def one(self, got, step):
        """The one he means: the only one, the newest if he said so, or the only one whose sender and subject say all of his words."""
        if len(got) < 2 or step.get("newest"):
            return got[0] if got else None
        want = set(words.clean(" ".join(self.of(step))))
        fits = [m for m in got if want <= set(words.clean(m["label"]))]
        return fits[0] if len(fits) == 1 else None

    def find(self, step, window):
        got = self.look(step, window)
        if not got:
            raise (Unsure if step.get("sure") else Trouble)("no mail was found for " + " and ".join(f'"{x}"' for x in self.of(step) if x) + ". Other words may find it")
        if one := self.one(got, step):
            self.open(window, one)
            self.outcome = f"I opened it: {brief(one['label'])}"
            return self.outcome
        self.outcome = f"{len(got)} emails fit. " + " ".join(f"{n}: {brief(m['label'])}." for n, m in enumerate(got[:3], 1)) + " Which one?"
        return self.outcome if step.get("sure") else "Nothing is open yet, these fit: " + "; ".join(f"{m['row']['id']}: {short(m['label'])}" for m in got)

    def again(self, window, mail, nth=0):
        """The same mail, where it stands now. nth: which one of those that look exactly the same."""
        now = next(iter([m for m in mails(window.steady()) if m["label"] == mail["label"]][nth:]), None)
        if not now:
            raise Trouble(f"the list has changed, and {short(mail['label'], 60)!r} is not there any more")
        return now

    def open(self, window, mail, more=""):
        """more: what is done in it afterwards, so that one question covers both. Gives whether he was asked."""
        mail = self.again(window, mail)
        asked = self.terppilot.risk(dict(do="click", id=mail["row"]["id"]), window)
        if asked:                           # as for every press on something that talks of money or of sending
            self.ask("Open the email" + more, clean(mail["label"]))
            mail = self.again(window, mail)
        if not self.enter(window, mail):
            raise Trouble("the mail did not open")
        return bool(asked)

    def enter(self, window, mail):
        """Presses a mail in the list and waits until just that one is open."""
        was = window.url
        window.click(mail["row"])

        def there(w):
            if site(w.url)[0] == "google":
                name = SUBJECT.match(w.title)
                return w.url != was and (flat(name[1]) in flat(mail["label"]) if name else not mails(w)) and buttons(REPLY, w)
            return any(m["row"]["selected"] and m["label"] and mail["label"].endswith(m["label"]) for m in mails(w)) and buttons(REPLY, w)       # "Unread" in front of it, in whatever language, is gone once it is open
        return self.wait(window, there)

    # ---- answering
    @staticmethod
    def editor(window):
        """The box for a mail: the one with more than one line."""
        boxes = [r for r in window.body if r["role"] in ("Edit", "Document") and r["web"] and not r.get("is_password") and window.lines(r)]
        if boxes and any(r["label"] == boxes[-1]["label"] for r in boxes[:-1]):       # Outlook's To can also have several lines
            raise Trouble("more than one message box is open, so I cannot tell which one is for the reply")
        return boxes[-1] if boxes else None

    def of_another(self, window, box):
        """Does this empty box belong to a mail to somebody else? A new mail has a line for its subject over it. In an answer there is none, or it says "Re:" and the subject of the open mail."""
        boxes = [r for r in window.body if r["web"] and r["role"] in ("Edit", "ComboBox")][1:]          # without the one to search in
        line = next((a for a, b in zip(boxes, boxes[1:]) if b["id"] == box["id"]), None)
        if not line or line["role"] != "Edit":
            return False
        about, name = re.match(r"\s*\w{1,7} ?[:\uff1a] ?(.*\S)", str(window.value_of(line) or "")), SUBJECT.match(window.title)
        if name and site(window.url)[0] == "google":          # the tab gives the whole subject, not just words from it
            return not about or flat(about[1]) != flat(name[1])
        return not about or not any(flat(about[1]) in flat(m["label"]) for m in mails(window) if m["row"]["selected"])

    def reply(self, step, window):
        text, asked = str(step.get("text") or "").replace("\r", "").strip(), False
        if not text:
            raise Trouble("a reply needs its text")
        if any(self.of(step)):
            got = self.look(step, window)
            one = self.one(got, step)
            if not one:
                raise Trouble("several mails fit, so nothing was written: " + "; ".join(f"{m['row']['id']}: {short(m['label'], 80)}" for m in got) if got else "no mail was found for that")
            asked = self.open(window, one, " and write a reply there, without sending it")
        box = self.editor(window.steady())
        if box and (any(self.of(step)) or window.value_of(box).strip() or self.of_another(window, box)):        # a mail that was opened only just now has no box yet, so even an empty one belongs to another mail
            raise Trouble("a reply or another mail is begun there already, so I did not touch it")
        if not box:
            rule = REPLY_ALL if step.get("all") else REPLY
            last = lambda: next(reversed(buttons(rule, window.steady())), None)        # the one under the newest mail
            row = last() or not step.get("all") and window.find("Reply", self.terppilot.check, 4, True)
            if not row and step.get("all") and buttons(REPLY, window):
                raise Trouble("this mail has no button to reply to all, so probably only one person is in it. Without all it answers that one")
            if not row:
                raise Trouble(f"there is no button to reply{' to all' * bool(step.get('all'))} here. Open the mail first")
            if not asked and self.terppilot.risk(dict(do="click", id=row["id"]), window):
                self.ask("Write a reply, without sending it", text)
                if not (row := last()):
                    raise Trouble("the button to reply is gone")
            window.click(row)
            if not self.wait(window, self.editor):
                raise Trouble("the box for the reply did not open")
        self.type(window, text)
        to = self.to(window)
        undo.note(self.host, "text", f"the reply{to and ' to ' + to} is still there and not sent. Discard deletes it.")
        return self.says(f"Your reply{to and ' to ' + to} is written and not sent.")

    def type(self, window, text):
        """Into the empty box, or over the signature in it."""
        self.wait(window, lambda w: (b := self.editor(w)) and b["focused"], .6)       # it takes the cursor by itself, and what is typed before that is lost
        box = self.editor(window.steady())
        if not box:
            raise Trouble("the box for the reply is gone")
        if not window.value_of(box).strip():
            window.set(box, text)
        else:
            if not (mine := window.aim(box)):
                raise Trouble("the box for the reply did not take the cursor, so nothing was typed")
            window.chord("ctrl+home")
            if window.letters(box, mine, text + "\n\n", True) < len(text) + 2:
                raise Trouble("the cursor went on to another box, so not all of the reply is there")
        if not self.wait(window, lambda w: (b := self.editor(w)) and flat(text) in flat(w.value_of(b)), 2):
            raise Trouble("the box does not show the whole text")

    def to(self, window):
        """Who it goes to, as it says above the box. Nothing if that cannot be read."""
        box = self.editor(window)
        if not box:
            return ""
        above = [r for r in window.body if r["at"][3] <= box["at"][1] + 4 and "@" in f"{r['label']}{r.get('value')}"]
        line = next((str(r.get("value") or r["label"]) for r in reversed(above) if r["role"] in ("Edit", "ComboBox", "Text")), "")
        names = re.findall(r"([^\W\d_][\w.'-]*(?: [^\W\d_][\w.'-]*){0,2}) ?[(<]\S+@\S+[)>]", line[-200:])
        return undo.listed(names[-3:]) if names else ""

    # ---- several senders
    def senders(self, step):
        some = step.get("from") or []
        names = list(dict.fromkeys(x for n in (some if isinstance(some, list) else [some]) if (x := self.of({"from": n})[0])))
        if len(names) > MOST:
            raise Trouble(f"that is more than the {MOST} senders I take in one go")
        return names

    def by(self, window, name):
        """The mails that show from this sender, and none that only has the name in its text."""
        want = set(words.clean(name))
        return [m for m in self.search(window, f"from:({name})") if want <= set(words.clean(sender(m["label"])))]

    def marked(self, window):
        """What a press on Delete is about: every mail that is ticked, also those further down, or the one that is open."""
        if not hasattr(window, "tap") or not base(getattr(window, "url", "") or "") or not window.doc:
            return []
        a, google = page.client(), site(window.url)[0] == "google"

        def names(kind, *on):
            rule = a.CreatePropertyCondition(page.KIND, kind)
            found = window.doc.FindAll(4, a.CreateAndCondition(rule, a.CreatePropertyCondition(*on)) if on else rule)
            return [x for i in range(found.Length) if (x := clean(found.GetElement(i).CurrentName))]
        out = names(50002, 30086, 1) if google else names(50007, 30079, True)
        if out and google:                  # the box over the list ticks itself once every mail in it is ticked, and is no mail
            rows = set(names(50029))
            out = [x for x in out if x in rows] or out
        name = SUBJECT.match(window.title)
        return out or ([name[1]] if google and name and not mails(window) else [])

    def delete(self, step, window):
        names, about = self.senders(step), self.of(step)[1]
        if about:
            if len(names) > 1:
                raise Trouble("words are for the mail of one sender")
            some = {"from": names[0] if names else "", "words": about}
            asks = [(about, lambda: (got := self.look(some, window)) and ([one] if (one := self.one(got, some)) else got))]
        else:
            asks = [(n, lambda n=n: self.by(window, n)) for n in names]
        if not asks:
            raise Trouble("say whose mails, or words that stand in the mail")
        plan, none = [], []
        for name, get in asks:
            got, had = [m["label"] for m in get()], {x for _, some in plan for x in some}
            if new := [x for x in got if x not in had]:         # "Uber" finds those of "Uber Eats" as well, and each goes only once
                plan.append((get, new))
            elif not got:
                none.append(name)
        labels = [x for _, got in plan for x in got]
        if not labels:
            raise Trouble(f"no mail was found for {undo.listed(none)}, so nothing was deleted")
        self.ask(f"Delete {many(len(labels))}", lines=[f"{n}. {short(x)}" for n, x in enumerate(labels, 1)])
        gone = self.unsure = 0
        try:
            for get, want in plan:
                gone += self.bin(window, get(), want)
        finally:
            if gone:
                undo.note(self.host, "mail", f"I moved {many(gone)} to the trash of your mail, and there they can be taken out again.")
            self.says((f"{many(gone)} {'is' if gone == 1 else 'are'} in the trash." if gone == len(labels) else f"{gone} of {many(len(labels))} went to the trash." + f" I pressed Delete for {self.unsure}, and the list still shows {'it' if self.unsure == 1 else 'them'}. Look there before you try again." * bool(self.unsure) +
                       (" The others were not where they had been." if gone + self.unsure < len(labels) else "")) +
                      (f" Nothing was found from {undo.listed(none)}." if none else ""))
        return self.outcome

    def bin(self, window, got, want):
        """Ticks those of the list that he said yes to, looks that nothing else is ticked, and deletes them. Gives how many."""
        some, want = len(want), [m for m in got if m["label"] in want]          # one that came in meanwhile stays
        if len(want) > some:                # it looks exactly like one of those: which one he meant cannot be told
            return 0
        labels, mine = sorted(m["label"] for m in want), []
        try:
            for i, m in enumerate(want):
                nth = sum(x["label"] == m["label"] for x in want[:i])          # the same receipt twice on one day: both are ticked, and not the first one twice
                now = self.again(window, m, nth)
                if not now["box"]["selected"]:
                    window.click(now["box"])
                    mine.append(m["label"])
                    self.wait(window, lambda w: self.again(w, m, nth)["box"]["selected"], 1.5)
            sure = want and sorted(self.marked(window.steady())) == labels
        except (Stop, Trouble):             # the list changed meanwhile
            sure = False
        top = min((m["row"]["at"][1] for m in mails(window)), default=0)
        button = sure and (next((r for r in buttons(DELETE, window) if r["at"][3] <= top + 2), None) or next(iter(buttons(DELETE, window)), None))       # the one above the list. A row may have its own
        if not button:                      # nothing stays ticked that the next press on Delete would take along
            for m in mails(window.steady()):
                if m["label"] in mine and m["box"]["selected"]:
                    window.click(m["box"])
            if not sure:
                return 0
            raise Trouble("there is no Delete button here")
        window.click(button)
        if self.wait(window, lambda w: not {m["label"] for m in mails(w)} & set(labels)):
            return len(want)
        self.unsure += len(want)
        return 0

    def unsubscribe(self, step, window):
        names, plan, left, done = self.senders(step), [], [], []
        if not names:
            raise Trouble("say from which senders")
        for name in names:
            got = self.by(window, name)
            one = next((m["label"] for m in sorted(got, key=lambda m: words.clean(sender(m["label"])) != words.clean(name))), "")        # "Uber" before "Uber Eats", though that is newer
            if one and one not in [x for _, x in plan]:
                plan.append((name, one))
            else:
                left.append((name, f"it is the same mail as for {next(n for n, x in plan if x == one)}" if one else "no mail was found"))
        if not plan:
            raise Trouble(f"no mail from {undo.listed(names)} was found")
        self.ask("Unsubscribe from " + (f"these {many(len(plan), 'sender')}" if len(plan) > 1 else plan[0][0]), lines=[f"{n}. {name}: {short(label)}" for n, (name, label) in enumerate(plan, 1)])
        try:
            for name, label in plan:
                try:
                    why = self.end(window, name, label)
                except (Stop, Trouble) as x:
                    why = str(x)
                left.append((name, why)) if why else done.append(name)
        finally:
            if done:
                undo.note(self.host, "mail", f"I unsubscribed you from {agenda.listed(done)}. Only signing up there again changes that.")
            self.says((f"You are unsubscribed from {agenda.listed(done)}." if done else "Nothing was unsubscribed.") + "".join(f" {n}: {why}." for n, why in left))
        return self.outcome

    def end(self, window, name, label):
        """One list. Gives why not, if it did not work."""
        mail = next((m for m in self.by(window, name) if m["label"] == label), None)
        if not mail or not self.enter(window, mail):
            return "the mail did not open"
        button = self.wait(window, lambda w: [r for r in w.body if ends(r)], 1.2) or []
        if len(button) != 1:
            return "there are several unsubscribe buttons, so I pressed none" if button else "the mail has no unsubscribe button"
        old, read = {r["id"] for r in window.body}, {r["label"] for r in window.body}
        new = lambda w, test: [r for r in w.body if r["id"] not in old and test(r)]
        no = lambda w: new(w, lambda r: own(r) and CANCEL.match(r["label"] or ""))
        said = lambda w: new(w, lambda r: r["role"] == "Text" and r["label"] not in read and ENDED.search(r["label"]))         # not the text of the mail, drawn anew
        window.click(button[0])
        if not self.wait(window, lambda w: no(w) or said(w), 4):
            return "I pressed its button, and nothing shows what came of it"
        if box := no(window):
            yes = new(window, ends)
            if len(yes) != 1:               # "Go to website": that is somebody else's page
                window.click(box[0])
                return "that only works on its own website"
            window.click(yes[0])
        gone = 0

        def worked(w):                      # it says so, or its button is gone and stays gone: while the question closes, the page is there only in part
            nonlocal gone
            if no(w) or [r for r in w.body if ends(r)] or not buttons(REPLY, w):
                gone = 0
            else:
                gone = gone or time.perf_counter()
            return not no(w) and said(w) or gone and time.perf_counter() - gone > .4
        if not self.wait(window, worked, 5):
            return "I confirmed it, and the page does not show that it worked"
        return ""

    # ---- the calendar
    def event(self, step, window):
        now = dt.datetime.now()
        title, place = pilot.whole(words.shown(step.get("title")), 120), pilot.whole(words.shown(step.get("where")), 160)
        if not title:
            raise Trouble("an entry needs a title")
        if not (got := timed(step.get("when"), now, title)):
            raise Trouble('it needs a day and a time I can read, such as "2027-01-05 10:30" or "Thursday at 3 pm"')
        start, end, whole = got
        if (long := str(step.get("minutes") or "")) and not whole:
            if not re.fullmatch(r"[1-9]\d{0,4}(?:\.0)?", long) or float(long) > 7 * 1440:
                raise Trouble("minutes is how long it takes, such as 45")
            end = start + dt.timedelta(minutes=float(long))
        if (end if whole else start) <= now:
            raise Trouble(f"{said_day(start, now)}{'' if whole else ' at ' + agenda.hour(start)} is already over")
        e, asked = dict(title=title, start=start, end=end, whole=whole, where=place), str(step.get("in") or "").casefold()
        at = said_time(start, end, whole, now) + (f", at {place}" if place else "")
        if asked not in ("", "google", "outlook", "file"):
            raise Trouble("in is google, outlook or file")
        if asked == "file":
            return self.file(e, at)
        kind, home, user, hwnd = self.calendar(window, asked)
        mark = home, user, title.casefold(), start, end
        self.ask(f'Add "{title}" to your {kind.capitalize()} calendar' + " a second time" * (time.time() - self.saved.get(mark, 0) < 600), at)       # also when nobody knows whether the first time worked
        self.save(window, address(kind, home, user, e), hwnd, e, mark)
        undo.note(self.host, "event", f'I put "{title}" into your calendar. It can only be taken out there.')
        return self.says(f'"{title}" is in your calendar: {at}.')

    def file(self, e, at):
        """Into his downloads, and opened by the program he has for it."""
        folder = str((getattr(getattr(getattr(self.host, "system", None), "files", None), "places", None) or {}).get("downloads") or "")
        if not os.path.isdir(folder):
            raise Trouble("I cannot find your downloads folder")
        self.ask(f'Save "{e["title"]}" as a calendar file and open it', at)
        name = " ".join(re.sub(r'[\\/:*?"<>|.\x00-\x1f]+', " ", e["title"]).split())[:60].strip() or "Event"
        name = name + " entry" if re.fullmatch(r"(?i)con|prn|aux|nul|com\d|lpt\d", name) else name
        path = next(p for n in range(1, 1000) if not os.path.exists(p := os.path.join(folder, f"{name}{f' ({n})' if n > 1 else ''}.ics")))
        with open(path, "xb") as f:
            f.write(ics(e))
        try:
            self.start(path)
        except OSError:
            return self.says(f'"{e["title"]}" is a calendar file in your downloads now: {at}. No program here opens it.')
        return self.says(f'"{e["title"]}" is a calendar file in your downloads now, and I opened it: {at}.')

    @staticmethod
    def visited(side, url, still):
        """On a busy PC the address bar may miss a letter. Then nothing was opened, and it is typed again."""
        try:
            pilot.visits(side, url, still)
        except page.Moved:
            raise
        except Stop:
            return site(side.url)[0] == site(url)[0]
        return True

    def back(self, side, tab, front):
        """The tab and the window that he had before him, if they are still there."""
        here, desk = side.at["window_id"], self.host.desktop
        if t := next((t for t in page.tabs(here) if t["id"] == tab and not t["selected"]), None):
            side.click(t)
        if front and front != here and (x := next((x for x in desk.windows() if x["window_id"] == front), None)):
            desk.front_of(x)

    def calendar(self, window, asked=""):
        """Whose calendar: that of the mail or calendar page in front, then of one in another tab, then Google's. Gives which, where, which account, and the browser window it is open in."""
        def of(w):
            kind, home = site(w.url)
            user = re.search(r"/u/(\d+)/", w.url)
            return kind and asked in ("", kind) and (kind, home.replace("//mail.", "//calendar."), user[1] if user else "0", w.at["window_id"])
        if hasattr(window, "tap") and (got := of(window.read())):
            return got
        desk = self.host.desktop
        for x in desk.windows():
            tabs = page.tabs(x["window_id"]) if x["app_name"].casefold() in reflex.BROWSERS else ()
            was = next((t["id"] for t in tabs if t["selected"]), None)
            for t in tabs:
                if any(rule.search(page.tab_name(t["label"])) and asked in ("", kind) for kind, rule in TITLES.items()):
                    side = desk.tab(desk.numbers[x["window_id"]], t["id"], stay=False)      # only the tab that shows has an address, and that tells which Outlook or which account it is
                    got = undo.until(lambda: of(side.steady()), 3)
                    self.back(side, was, window and window.at["window_id"])         # he is asked first, and may say no
                    if got:
                        return got
        return asked or "google", HOMES[asked or "google"][-(asked != "outlook")], "0", None

    def save(self, window, url, hwnd, e, mark):
        """In a tab of its own, which is closed again when the entry is saved. If anything is not as it should be, nothing is pressed and it stays open for him."""
        desk, back = self.host.desktop, window and window.at["window_id"]
        showing = lambda h: next((t for t in page.tabs(h) if t["selected"]), None) or {}
        if hwnd:
            x = next((x for x in desk.windows() if x["window_id"] == hwnd), None)
            if not x:
                raise Trouble("the browser is gone")
            had, was = {t["id"] for t in page.tabs(hwnd)}, showing(hwnd).get("id")
            side = desk.at(x) if hwnd == back else desk.front_of(x)
            side.quit = lambda: self.terppilot.halted
            side.chord("ctrl+t")
            if not undo.until(lambda: showing(hwnd).get("id") not in had | {None}, 3):
                raise Trouble("the browser did not open another tab")
            still = pilot.staying(side)
            if showing(hwnd).get("id") in had:
                raise Trouble("another tab came to the front, so the calendar was not opened")
            self.terppilot.check()
            if not undo.until(lambda: self.visited(side, url, still), 2):
                raise Trouble("the browser did not take the address of the calendar")
        else:
            side, was = desk.go(url), None
        mine, kind = showing(side.at["window_id"]).get("id"), site(url)[0]
        button = self.wait(side, lambda w: site(w.url)[0] == kind and [r for r in w.body if r["role"] == "Button" and (r["hint"] == "xSaveBu" or SAVE.match(r["label"] or ""))], 15)
        if not button:
            raise Trouble("the page for a new entry did not come up" if site(side.url)[0] == kind else "the calendar wants a sign-in first, and that is his to do")
        boxes = lambda w: [w.value_of(r) for r in w.body if r["role"] in ("Edit", "ComboBox", "Spinner")]
        if not self.wait(side, lambda w: not differs(boxes(w), e), 3):
            raise Trouble(f"the calendar page does not show {differs(boxes(side), e) or 'it'} as it should be, so I did not save it. It is still open: he can check it and save it there")
        self.saved[mark] = time.time()      # from here on it may be in there
        side.click(button[0])
        if not self.wait(side, lambda w: site(w.url)[0] == kind and len(w.body) > 5 and flat(e["title"]) not in map(flat, boxes(w))):
            raise Trouble("I pressed Save, and the page for the entry is still open. Look there whether it was saved")
        if showing(side.at["window_id"]).get("id") == mine and len(page.tabs(side.at["window_id"])) > 1:      # if he went somewhere else meanwhile, he stays there
            side.close_tab()
            undo.until(lambda: mine not in {t["id"] for t in page.tabs(side.at["window_id"])}, 2)
        else:
            was = None
        self.back(side, was, back)
