"""Errands in the web mail that is open, on two practice mails with 30 messages each: one built like Gmail, one like Outlook. Nothing here is a real mail.
What was really sent, deleted, ended or saved is read from the page itself.

    python lab/mailweb_test.py words                 what he says and what comes of it, without a window
    python lab/aside.py lab/mailweb_test.py          the pages, with a planner whose answers are written down
    python lab/aside.py lab/mailweb_test.py claude   the real planner
"""
from here import LAB, ROOT, SCRATCH
import datetime as dt, http.server, json, os, re, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
good = bad = 0
HERE = Path(__file__).parent


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:1200], flush=True)


class Pages(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_): pass
    def do_GET(self):
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers()
        self.wfile.write(b"<title>Plain page</title><p>Nothing here</p><button>One</button>" if self.path.startswith("/plain") else (HERE / ("mail_calendar.html" if "/calendar" in self.path.split("?")[0] else "mail.html")).read_bytes())


class Planner:
    """Gives the steps that a test wrote down."""
    slow = short = False; long = 10 ** 9; dropped = False
    def __init__(s): s.plan, s.asked = [], []
    def drop(s): return False
    def ask(s, prompt, on_text=None, picture=None):
        s.asked.append(prompt); out = s.plan.pop(0) if s.plan else '{"do":"fail","say":"no plan left"}'
        out = out() if callable(out) else out; text = out if isinstance(out, str) else json.dumps(out)
        if on_text: on_text(text + "\n")
        return dict(text=text)


class Lab:
    """One Chrome of its own, with the practice mails where the real ones would be."""
    def __init__(s):
        import lab_chrome as lc
        from hands import Hands; from desktop import Desktop; from pilot import TerpPilot
        web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Pages); web.daemon_threads = True; threading.Thread(target=web.serve_forever, daemon=True).start()
        s.base, s.lc, s.n = f"http://127.0.0.1:{web.server_port}", lc, 0; lc.PORT = lc.port()
        s.h = Hands("mailweb"); s.h.call("set_agent_cursor_enabled", enabled=False)
        s.p, s.hwnd = lc.start(s.h, s.base + "/g/mail/u/0/#inbox"); s.d = Desktop(s.h, only={s.p.pid}); s.d.front = s.hwnd; s.d.front_of = lambda x: s.d.at(x); s.d.opener = lambda url: lc.tab(s.here(url))
        s.brain, s.asked, s.yes = Planner(), [], True
        s.L = TerpPilot(s.h, s.brain, lambda what, chosen: s.approve(what, chosen), lambda k, **f: k in ("repair", "note") and print("     ", k, str(f)[:300]))
        s.host = Fake(terppilot=s.L, hands=s.h, desktop=s.d, push=lambda **m: None, approve=s.approve, private=lambda: None, shown=0, draw=Fake(touch=lambda *a, **k: None), system=Fake(selected=lambda w: ""), addons={}, near={})
        s.host.owner = lambda do: next((a for a in s.host.addons.values() if do in a.DO), None); s.host.quick = lambda *a: None; s.L.host = s.host
        import mailweb
        mailweb.HOMES = dict(google=[s.base + "/g"] * 2, outlook=[s.base + "/o"]); s.host.mailweb = s.host.addons["mailweb"] = mailweb.Mailweb(s.host)
    def here(s, url):
        """The practice page that stands for this address."""
        for real, own in (("https://mail.google.com", "/g"), ("https://calendar.google.com", "/g"), ("https://outlook.live.com", "/o"), ("https://outlook.office.com", "/o")):
            url = url.replace(real, s.base + own, 1) if url.startswith(real) else url
        return url
    def approve(s, what, item="", who="", many=()):
        s.asked.append((what, list(many) or (item if isinstance(item, list) else [item]))); return s.yes(len(s.asked), what, many) if callable(s.yes) else s.yes
    def js(s, code, part=""):
        t = s.lc.Tab(next(x for x in s.lc.pages() if part in x["url"] and x["url"].startswith(s.base))["webSocketDebuggerUrl"])
        try: return t.js(code)
        finally: t.close()
    def open(s, path, how=None):
        """That practice page in the only tab there is, as if it had just been opened."""
        import urllib.request
        old = s.lc.pages()
        for t in old[1:]: urllib.request.urlopen(f"http://127.0.0.1:{s.lc.PORT}/json/close/{t['id']}", timeout=5).read()
        s.n += 1; a, _, b = path.partition("#"); url = s.base + a + ("&" if "?" in a else "?") + f"n={s.n}" + ("#" + b if b else "")
        s.js(f"localStorage.clear();localStorage.how={json.dumps(json.dumps(how or {}))};location.href={url!r};1"); time.sleep(.5); end = time.time() + 8
        while time.time() < end and not (f"n={s.n}" in (w := s.d.current().read()).url and len(w.body) > 8): time.sleep(.1)
        s.asked.clear(); s.brain.asked.clear(); s.yes = True; s.L.halted = False
    def run(s, goal, *plan):
        s.brain.plan = list(plan); t = time.perf_counter(); s.r = s.L.run(goal, s.d.current(), 8, s.d); s.ms = round(1000 * (time.perf_counter() - t))
        print(f"     {s.ms} ms, {s.r['status']}: {s.r['say']}"); return s.r
    def id(s, label):
        return next(r["id"] for r in s.d.current().read().body if r["label"] == label)
    saved = property(lambda s: json.loads(s.js("localStorage.saved||'[]'")))
    S = lambda s, name: json.loads(s.js(f"JSON.stringify(S.{name})", "/mail/"))
    at = property(lambda s: s.d.current().read().url)


NOW = dt.datetime(2026, 12, 23, 10, 0)          # a Wednesday
SAID = [("Put dentist on Thursday at 3 in my calendar", "Dentist", "2026-12-24 15:00", "2026-12-24 16:00"), ("add dentist to my calendar for Thursday at 3", "Dentist", "2026-12-24 15:00", "2026-12-24 16:00"),
        ("Put lunch with Maya tomorrow at 12:30 in my calendar.", "Lunch with Maya", "2026-12-24 12:30", "2026-12-24 13:30"), ("can you put a call with Omar on January 5th from 3 to 4 pm on my calendar", "Call with Omar", "2027-01-05 15:00", "2027-01-05 16:00"),
        ("add dinner with Rosa Friday at 7 to my calendar", "Dinner with Rosa", "2026-12-25 19:00", "2026-12-25 20:00"), ("put team meeting on monday at 9 for 45 minutes in my calendar please", "Team meeting", "2026-12-28 09:00", "2026-12-28 09:45"),
        ("add an event called band practice on thursday at 8 pm", "Band practice", "2026-12-24 20:00", "2026-12-24 21:00"), ("add yoga tomorrow at half past six in the evening to my calendar", "Yoga", "2026-12-24 18:30", "2026-12-24 19:30"),
        ("put flight to Lisbon on the 14th of January at 6:45 am into my google calendar", "Flight to Lisbon", "2027-01-14 06:45", "2027-01-14 07:45"), ("put the workshop on Friday from 11 to 1 in my calendar", "Workshop", "2026-12-25 11:00", "2026-12-25 13:00"),
        ("put breakfast with Tom on Saturday at 6 in my calendar", "Breakfast with Tom", "2026-12-26 06:00", "2026-12-26 07:00")]
LEFT = ["put it in my calendar on friday", "put dentist in my calendar", "put dentist next thursday at 3 in my calendar", "put gym every monday at 6 in my calendar", "add the appointment from this mail to my calendar", "put dentist on monday january 5 at 10:30 in my calendar",
        "add milk to my shopping list", "schedule a meeting with Tom", "put dentist on friday at 3 or 4 in my calendar", "what is in my calendar on friday", "don't put dentist on friday at 3 in my calendar", "put dentist on friday at 3 in my calendar and tell Tom", "make an appointment for friday at 3 with doctor lee"]
FINDS = {"find the deposit email": dict(words="deposit"), "find the email from Katrin about the deposit": {"from": "katrin", "words": "deposit"}, "open the email about the deposit": dict(words="deposit"), "where is the mail from my landlord about the deposit": {"from": "landlord", "words": "deposit"},
         "search for the mail about the flat from Katrin": {"from": "katrin", "words": "flat"}, "show me the last email from Katrin": {"from": "katrin", "newest": True}, "open the next email": None, "find the email from her": None, "find my emails from yesterday": None, "open the email from Theo and reply yes": None}


def entry(data):
    """A calendar file read by somebody else: the rules of RFC 5545 by hand, and the times by Python's own calendar."""
    assert data.endswith(b"\r\n") and all(len(x) <= 75 for x in data.split(b"\r\n")) and b"\n" not in data.replace(b"\r\n", b"")
    rows = dict(x.split(":", 1) for x in data.decode().replace("\r\n ", "").strip().split("\r\n") if not x.startswith(("BEGIN", "END")))
    local = lambda x: dt.datetime.strptime(x, "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc).astimezone().replace(tzinfo=None) if x.endswith("Z") else dt.datetime.strptime(x, "%Y%m%dT%H%M%S" if "T" in x else "%Y%m%d")
    return rows, local(next(v for k, v in rows.items() if k.startswith("DTSTART"))), local(next(v for k, v in rows.items() if k.startswith("DTEND")))


def words(_=None):
    import mailweb, reflex, pilot
    at = lambda x: dt.datetime.strptime(x, "%Y-%m-%d %H:%M"); H = Fake(terppilot=Fake(guest=None, report="", waited=0, check=lambda: None, past=None), asked="", desktop=None); m = mailweb.Mailweb(H)
    right = []
    for said, title, start, end in SAID:
        H.asked, e = said, mailweb.heard(reflex.plain(said), NOW); ok = e and (m.as_said(e["title"]), e["start"], e["end"]) == (title, at(start), at(end))
        if e: rows, a, b = entry(mailweb.ics(dict(e, title=title, where=""))); ok = ok and (rows["SUMMARY"], a, b) == (title, at(start), at(end))
        right.append(ok); ok or print("     wrong:", said, e)
    check(f"{len(SAID)} sentences give the right day, time and length, also in the calendar file", all(right), right)
    check("sentences that are not clear, or about something else, are left to the brain", not [x for x in LEFT if mailweb.heard(reflex.plain(x), NOW)], [x for x in LEFT if mailweb.heard(reflex.plain(x), NOW)])
    check("which mail he means", all(mailweb.wanted(reflex.plain(k)) == v for k, v in FINDS.items()), {k: mailweb.wanted(reflex.plain(k)) for k, v in FINDS.items()})
    for text, start, end in (("Tuesday, January 5, 2027 at 10:30", "2027-01-05 10:30", "2027-01-05 11:30"), ("January 5, 2027, 10:30 AM - 11:15 AM", "2027-01-05 10:30", "2027-01-05 11:15"), ("2027-01-05T10:30", "2027-01-05 10:30", "2027-01-05 11:30"), ("Thu, Jan 7 at 9:00 pm", "2027-01-07 21:00", "2027-01-07 22:00"),
                             ("11:30 pm to 1 am tomorrow", "2026-12-24 23:30", "2026-12-25 01:00")):
        got = mailweb.timed(text, NOW); check(f"as a planner or a mail writes it: {text}", got and got[:2] == (at(start), at(end)), got)
    here = dt.datetime(2027, 1, 5, 10, 30).astimezone(); far = here.astimezone(dt.timezone(dt.timedelta(hours=-5)))       # the same moment, as his clock and as one five hours behind London says it
    got = [mailweb.timed(x, NOW) for x in (here.isoformat(), far.isoformat(), here.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))]
    check("a time zone behind the time is no end of it, and the hour is the one on his clock", all(x and x[:2] == (at("2027-01-05 10:30"), at("2027-01-05 11:30")) for x in got), got)
    check("nonsense is no time", not any(mailweb.timed(x, NOW) for x in ("2027-02-30 10:00", "soon", "", None, "at 25:00", "Thursday at 3 or 4")))
    check("a link inside a mail is no button of the mail app, also when it only leads to an address", [mailweb.ends(dict(role="Hyperlink", label="Unsubscribe", value=v)) for v in ("", None, "https://x.example/end", "mailto:end@x.example")] == [True, True, False, False])
    def refused(text):
        try: return not mailweb.timed(text, NOW)
        except mailweb.Trouble as e: return "is a Tuesday" in str(e)
    check("a day and a date that do not fit together are refused", refused("Monday January 5 2027 at 10") and mailweb.timed("Tuesday January 5 2027 at 10", NOW))
    long = dict(title="Größe; Prüfung, mit \u202eallem\n" + "ü" * 90, start=at("2027-06-01 09:00"), end=at("2027-06-01 10:00"), whole=False, where="Lindenweg 4, 2. OG"); rows, a, b = entry(mailweb.ics(long))
    check("a long title with signs that mean something in such a file stays one line and one title", rows["SUMMARY"] == "Größe\\; Prüfung\\, mit allem " + "ü" * 90 and rows["LOCATION"] == "Lindenweg 4\\, 2. OG" and a == long["start"], rows)
    whole = mailweb.ics(dict(title="Mom's birthday", start=at("2027-03-03 00:00"), end=at("2027-03-04 00:00"), whole=True, where="")); check("a whole day has no time and no time zone", b"DTSTART;VALUE=DATE:20270303\r\n" in whole and b"DTEND;VALUE=DATE:20270304\r\n" in whole, whole)
    e = dict(title="Dentist", start=at("2027-01-05 10:30"), end=at("2027-01-05 11:15"), whole=False); page = lambda **k: list(dict(dict(t="Dentist", d="Jan 5, 2027", a="10:30am", b="11:15am"), **k).values())
    check("what a calendar page shows is compared with what was meant, also the German and the 24 hour way", not mailweb.differs(page(), e) and not mailweb.differs(["Dentist", "Di, 5. Januar 2027", "10:30", "11:15"], e) and not mailweb.differs(["Dentist", "1/5/2027", "10:30 AM", "11:15 AM"], e) and
          [mailweb.differs(page(**k), e) for k in (dict(t="Dentis"), dict(d="Feb 5, 2027"), dict(d="Jan 6, 2027"), dict(a="10:30pm"), dict(b="11:30am"))] == ["the title", "the day", "the day", "the time", "the time"])
    check("a page that only looks like his mail is none", [mailweb.base(x) for x in ("https://mail.google.com.evil.example/mail/u/0/#inbox", "https://evil.example/https://mail.google.com/mail/", "http://mail.google.com/mail/u/0/", "https://mail.google.com/mail/u/1/#inbox/abc", "https://outlook.live.com/mail/0/inbox/id/A")] ==
          ["", "", "", "https://mail.google.com/mail/u/1/", "https://outlook.live.com/mail/0/"])
    import tempfile, shutil
    folder = tempfile.mkdtemp(); H.system = Fake(files=Fake(places=dict(downloads=folder))); asked, opened = [], []; H.approve = lambda what, item="", **k: (asked.append((what, item)), H.yes)[1]; m.start = opened.append
    step = {"do": "event", "title": "CON: a/b", "when": "2030-01-07 10:30", "in": "file"}
    H.yes = False
    try: m.serve(dict(step), None); no = False
    except pilot.No: no = not os.listdir(folder)
    H.yes = True; m.serve(dict(step), None); m.serve(dict(step), None); names = sorted(os.listdir(folder))
    check("a calendar file: asked first with the exact time, no writes nothing, and none is written over", no and asked[0] == ('Save "CON: a/b" as a calendar file and open it', "Monday, January 7, 2030, from 10:30 to 11:30 AM") and names == ["CON a b (2).ics", "CON a b.ics"] and len(opened) == 2, (no, asked, names)); shutil.rmtree(folder)
    def why(**step):
        try: return m.serve(dict(step, do="event"), None)
        except mailweb.Trouble as e: return str(e)
    check("a time that is over, a title that is missing, a length that is none", "already over" in why(title="X", when="2020-01-01 10:00") and "title" in why(when="2030-01-01") and all("minutes" in why(title="X", when="2030-01-01 10:00", minutes=x) for x in ("soon", "0", 99999, -5)) and "day and a time" in why(title="X", when="whenever"))
    H.terppilot.guest = object(); check("not for other programs", "not for other programs" in why(title="X", when="2030-01-01 10:00")); H.terppilot.guest = None
    line = lambda i, role, label="", high=20, value="": dict(id=i, role=role, label=label, value=value, at=(0, 100 * i, 500, 100 * i + high), web=True, focused=True, selected=None)
    class Gmail:
        """A list with one mail in it, from Katrin, or that mail, and over both what he has begun to write."""
        at, doc, fox, tap, url, title = dict(window_id=0), 1, False, None, "https://mail.google.com/mail/u/0/#inbox", "Inbox - me@x.com - Gmail"
        read = steady = lambda s: s; loading = lambda s: False; lines = lambda s, r: "Body" in r["label"]; value_of = lambda s, r: r["value"]
        body = property(lambda s: [line(1, "Edit", "Search mail")] + ([line(4, "Button", "Reply")] if "/a1" in s.url else [line(2, "DataItem", "Katrin , Dinner"), line(3, "CheckBox")]) + s.begun)
        def visit(s, url): s.url = url
        def click(s, r): s.begun.append(line(9, "Edit", "Message Body", 85)) if r["label"] == "Reply" else vars(s).update(url=s.url + "/a1", title="Dinner - me@x.com - Gmail")
        def set(s, r, text): r["value"] = text
    def answered(*begun, subject="Dinner", **who):
        """What stands in his boxes afterwards, and what is told."""
        w = Gmail(); w.begun = list(begun); who or w.click(w.body[1])
        if not who: w.title = subject + " - me@x.com - Gmail"
        try: said = m.serve(dict(do="mail", act="reply", text="Thursday works", **who), w)
        except mailweb.Trouble as e: said = str(e)
        return [r["value"] for r in w.begun if r["label"] == "Message Body"], said
    H.terppilot.risk = lambda *a: None; bob = lambda about: (line(6, "ComboBox", "To recipients", value="Bob <bob@x.com>"), line(7, "Edit", "Subject", value=about), line(8, "Edit", "Message Body", 240))
    for name, begun, who in (("she is found and opened first", bob(""), {"from": "Katrin"}), ("her mail is open", bob(""), {}), ("her mail is open, and the one to Bob is about dinner as well", bob("Dinner"), {}), ("the other one is an answer to Bob", bob("Re: Lunch"), {})):
        got = answered(*begun, **who); check(f"an answer to Katrin does not go into the empty mail to Bob: {name}", got[0] == [""] and "begun there already" in got[1], got)
    got = answered(*bob("Re: Dinner"), subject="Dinner plans")
    check("a different mail whose subject begins the same way stays empty", got[0] == [""] and "begun there already" in got[1], got)
    got = answered(line(5, "Edit", "Message Body", 85), *bob("Re: Dinner"))
    check("two open drafts with the same subject: neither gets the reply", got[0] == ["", ""] and "more than one" in got[1], got)
    for name, begun, who in (("she is found, and Reply is pressed", (), {"from": "Katrin"}), ("into the empty answer he has begun", (line(8, "Edit", "Message Body", 85),), {}), ("the same with a line for the subject", bob("Re: Dinner"), {})):
        got = answered(*begun, **who); check(f"an answer to Katrin is written: {name}", got[0] == ["Thursday works"] and "not sent" in got[1], got)
    class Listed:
        """A list of mails in Gmail. The search finds those with the first word of the sender, and what is ticked can be deleted."""
        at, doc, tap, url, title = dict(window_id=0), 1, None, "https://mail.google.com/mail/u/0/#inbox", "Inbox - me@x.com - Gmail"
        def __init__(s, *labels): s.all, s.on, s.asked = list(enumerate(labels, 1)), set(), set()
        read = steady = lambda s: s; loading = lambda s: False
        body = property(lambda s: [line(1, "Button", "Delete")] + [r for n, x in s.all if not s.asked or s.asked & set(mailweb.words.clean(x)) for r in (line(2 * n, "DataItem", x), dict(line(2 * n + 1, "CheckBox"), selected=n in s.on))])
        def visit(s, url): s.url = url; s.asked = set(mailweb.words.clean(mailweb.unquote_plus(url.partition("#search/")[2]))) - {"from"}
        def click(s, r):
            if r["label"] == "Delete": s.all, s.on = [x for x in s.all if x[0] not in s.on], set()
            else: s.on ^= {r["id"] // 2}
    H.approve = lambda what, item="", many=(), **k: (asked.append((what, list(many))), True)[1]; m.marked = lambda w: [mailweb.clean(x) for n, x in w.all if n in w.on]
    def binned(who, *labels): w = Listed(*labels); said = m.serve(dict(do="mail", act="delete", **{"from": who}), w); return [x for _, x in w.all], said
    receipt = "Uber , Your receipt, Dec 3, Thanks for riding"; got = binned(["Uber"], receipt, "Uber , Your trip, Dec 2, Hello", receipt, "Theo , Rent, Dec 1, About Uber")
    check("two mails that look exactly the same are deleted together with the others", got == (["Theo , Rent, Dec 1, About Uber"], "3 emails are in the trash."), got)
    got = binned(["Maya Ortiz", "Nike, Inc."], "Ortiz, Maya , Lunch, Dec 3, Hi", "Nike, Inc. , Sale, Dec 2, Shoes", "Ortiz, Ben , Maya, Dec 1, She says hi")
    check("a sender with a comma in the name is found, and nobody who only has the name in the subject", got == (["Ortiz, Ben , Maya, Dec 1, She says hi"], "2 emails are in the trash."), got)
    check("nobody to be read above the box is no fault", m.to(Fake(fox=False, body=[line(1, "Text", "bob@x.com"), line(5, "Edit", "Message Body", 85)], lines=lambda r: r["id"] == 5)) == "")
    slow_pages(m, H, line)
    import host
    real = {n: getattr(__import__(n), c) for n, c in host.ADDONS.items()}; check("nobody else has these steps", not [n for n, c in real.items() if n != "mailweb" and {"mail", "event"} & set(c.DO)])


def slow_pages(m, H, line):
    """Mail pages that take their time or look a little different, without waiting for real: the clock runs only while it sleeps."""
    import mailweb
    class Clock:
        now = 1000.0
        perf_counter = lambda s: s.now; time = lambda s: s.now
        def sleep(s, t): s.now += t
    clock = Clock(); real, mailweb.time = mailweb.time, clock
    class Box:
        """A mail page. late: seconds until the search answers, or until Delete does; own: how it opens a mail."""
        at, doc, fox, tap = dict(window_id=0), 1, False, None
        def __init__(s, *labels, google=True, late=0, slow=0, can=True):
            s.all, s.list, s.google, s.late, s.slow, s.can, s.on, s.open_, s.todo, s.clicked = list(labels), list(labels), google, late, slow, can, set(), None, [], []
            s.url, s.title = ("https://mail.google.com/mail/u/0/#inbox", "Inbox - me@x.com - Gmail") if google else ("https://outlook.live.com/mail/0/inbox", "Mail - Me - Outlook")
        def read(s):
            for x in [x for x in s.todo if x[0] <= clock.now]: s.todo.remove(x); x[1]()
            return s
        steady, loading, lines, value_of = read, (lambda s: False), (lambda s, r: "Body" in r["label"]), (lambda s, r: r["value"])
        def find(s, *a): return None
        @property
        def body(s):
            out, id = [line(1, "Edit", "Search mail")] + [line(2, "Button", "Delete")] * bool(s.can and s.on), 3
            for x in s.list:
                sel = s.open_ is not None and s.open_ == x
                out += [dict(line(100 + 2 * s.all.index(x), "DataItem" if s.google else "ListItem", x), selected=sel or x in s.on), dict(line(101 + 2 * s.all.index(x), "CheckBox"), selected=x in s.on)]
            return out + [line(900, "Button", "Reply")] * (s.open_ is not None)
        def search(s, query):
            parts = words_in(query); s.todo = [(clock.now + s.late, lambda: setattr(s, "list", [x for x in s.all if all(p in x.casefold() for p in parts)]))]
        def visit(s, url): s.url = url; s.search(mailweb.unquote_plus(url.partition("#search/")[2]))
        def seek(s, box, query): s.search(query); return True
        def click(s, r):
            s.clicked.append(r["label"])
            if r["role"] == "CheckBox": s.on ^= {s.all[(r["id"] - 101) // 2]}
            elif r["label"] == "Delete":
                gone = set(s.on); s.todo.append((clock.now + s.slow, lambda: (setattr(s, "list", [x for x in s.list if x not in gone]), setattr(s, "all", [x for x in s.all if x not in gone]), s.on.clear())))
            else:
                n = s.all.index(r["label"]); read_ = re.sub(r"^(?:Unread|Nieprzeczytane) ", "", r["label"]); s.all[n] = read_; s.list = [read_ if x == r["label"] else x for x in s.list]; s.open_ = read_
                if s.google: s.url, s.title = s.url + "/a1", f"{read_.split(' , ')[1].split(',')[0]} - me@x.com - Gmail"
    words_in = lambda q: q.casefold().replace("from:", " ").replace("(", " ").replace(")", " ").split()
    marked, m.marked = m.marked, lambda w: sorted(w.on)
    asked = []; H.approve = lambda what, item="", many=(): (asked.append((what, list(many))), True)[1]; H.terppilot.risk = lambda *a: None
    def do(w, **step):
        asked.clear(); m.outcome = ""; m.known = None
        try: return m.serve(dict(step, do="mail"), w)
        except mailweb.Trouble as e: return f"Trouble: {e}"
    try:
        inbox = "Bob Reed , Party on Friday, Dec 22", "Katrin Berger , Deposit for the flat, Dec 21", "Theo Park , Dinner, Dec 20"
        w = Box(*inbox, late=4); got = do(w, act="find", newest=True, **{"from": "Katrin"}); check("a search that takes 4 seconds: the list from before is not taken for what it found", w.clicked == [inbox[1]], (w.clicked, got))
        w = Box(*inbox, late=60); got = do(w, act="reply", newest=True, text="Yes", **{"from": "Katrin"}); check("a search that never answers: no other mail is opened or answered, and that is said", w.clicked == [] and "from before" in got, (w.clicked, got))
        w = Box(*inbox, late=60); got = do(w, act="delete", words="keys"); check("nor is the whole list offered to be deleted", not asked and "from before" in got, (asked, got))
        w = Box(inbox[1], "Katrin Berger , House rules, Nov 30", late=60); got = do(w, act="delete", **{"from": "Katrin"}); check("a list that did not have to change, because all of it is hers, counts", asked and len(asked[0][1]) == 2, (asked, got))
        both = "Uber , Your trip, Dec 16", "Uber Eats , Your order, Dec 15"
        w = Box(*both, *inbox); got = do(w, act="delete", **{"from": ["Uber", "Uber Eats"]})
        check("a mail that fits two of the senders stands on the card once, and is counted once", asked[0][0] == "Delete 2 emails" and len(asked[0][1]) == 2 and got == "2 emails are in the trash.", (asked, got))
        ended, m.end = [], lambda w, name, label: ended.append((name, label)) or ""
        do(Box(*both[::-1]), act="unsubscribe", **{"from": ["Uber", "Uber Eats"]}); check("to end two lists, each sender gets a mail of its own, and not the newest that has the name in it", ended == [("Uber", both[0]), ("Uber Eats", both[1])], ended)
        ended.clear(); got = do(Box(both[1]), act="unsubscribe", **{"from": ["Uber", "Uber Eats"]}); check("one mail for both of them: its list is ended once", [x for _, x in ended] == [both[1]] and len(asked[0][1]) == 1 and "same mail" in got, (ended, got)); del m.end
        w = Box("Berger, Katrin , Deposit, Dec 21", "nieprzeczytane, Uber , Your trip, Dec 16", *inbox[:1]); a, b = do(w, act="delete", **{"from": "Katrin Berger"}), do(w, act="delete", **{"from": "Uber"})
        check("a sender called \"Berger, Katrin\", and an unread mail in a language that is not listed here, are found by the sender", a == b == "1 email is in the trash.", (a, b))
        w = Box("Theo Park , Katrin Berger is here, Dec 21"); got = do(w, act="delete", **{"from": "Katrin"}); check("a name that is only in the subject is still no sender", "no mail was found" in got, got)
        w = Box("Uber , Your trip, Dec 16", *inbox, can=False); got = do(w, act="delete", **{"from": "Uber"}); check("without a Delete button none of its ticks stays", "no Delete button" in got and not w.on, (got, w.on))
        w = Box("Uber , Your trip, Dec 16", *inbox, slow=60); got = do(w, act="delete", **{"from": "Uber"}); check("Delete was pressed and the list does not move: it says just that", "pressed Delete" in got and "still shows" in got and "were not where" not in got and w.clicked.count("Delete") == 1, (got, w.clicked))
        w = Box("Uber , Your trip, Dec 16", "Nike , Sale, Dec 15", *inbox, slow=60); real_bin = m.bin; m.bin = lambda w, got, want: real_bin(w, got, want) if "Uber" in want[0] else 0
        got = do(w, act="delete", **{"from": ["Uber", "Nike"]}); del m.bin; check("both reasons are whole sentences", "try again. The others were not where they had been." in got, got)
        w = Box("Theo Park , Dinner, Dec 20"); got = do(w, act="reply", words="dinner", text="Yes", all=True); check("no button to answer everybody in a mail to him alone: told so, and not to open it, which it is", "only one person" in got and "Open the mail" not in got, got)
        w = Box("Nieprzeczytane Katrin Berger Deposit for the flat Dec 21", "Bob Reed Party Dec 22", google=False); got = do(w, act="find", words="deposit"); check("Outlook in another language: a mail that was unread until it was opened did open", got.startswith("I opened it"), got)
        w = Box(*inbox); got = do(w, act="find", words=["deposit"], **{"from": ["Katrin"]}); check("a sender in a list of one is that sender", w.clicked == [inbox[1]], (w.clicked, got))
    finally: mailweb.time, m.marked = real, marked
    check("the tab of a company's Gmail is known by its address, whatever the company is called", all(mailweb.TITLES["google"].search(x) for x in ("Inbox (3) - me@acme.example - Acme Mail", "Inbox - me@x.com - Gmail")) and not any(mailweb.TITLES["google"].search(x) for x in ("Mail - me@x.com - Outlook", "How to write to me@x.com - Help", "Acme - Jobs")))


def step(**k):
    """One answer of a planner: this step, and done."""
    return json.dumps(dict(do="mail", **k) if "do" not in k else k) + '\n{"do":"done"}'


def mail_page(T, box, o):
    """What both of them can do. box: the inbox; o: the one like Outlook."""
    T.open(box); T.run("find the deposit email", step(act="find", words="deposit")); check("a mail is found by a word and opened", "m0" in T.at and "Deposit for the flat" in T.r["say"], (T.at, T.r))
    T.open(box); T.run("the mail from my landlord about the deposit", step(act="find", **{"from": "landlord"}, words="deposit")); check("a sender that is only spoken of in the mail is found as well", "m0" in T.at and T.r["status"] == "done", (T.at, T.r))
    T.open(box); T.run("the last mail from Katrin", step(act="find", newest=True, **{"from": "Katrin"})); check("the newest of three", "m0" in T.at, (T.at, T.r))
    seen = []; T.open(box); T.run("open the mail from Katrin", '{"do":"mail","act":"find","from":"Katrin"}\n{"do":"look"}', lambda: seen.append(T.brain.asked[-1]) or step(act="find", words="house rules", **{"from": "Katrin"}))
    check("several that fit are named to the planner and none is opened, and it takes the right one", len(T.brain.asked) == 2 and "Heating will be read" in seen[0] and "House rules" in seen[0] and "Nothing is open yet" in seen[0] and "m29" in T.at, (seen, T.at))
    T.open(box); T.run("find the mail about the submarine", '{"do":"mail","act":"find","words":"submarine"}\n{"do":"done"}', '{"do":"fail","say":"There is none."}'); check("nothing found is said, and is not done", T.r["status"] == "fail" and "no mail was found" in T.brain.asked[-1], T.brain.asked[-1][:300])
    T.open(box); T.run("tell Katrin Thursday works", step(act="reply", words="deposit", text="Thursday at 10 works for me.\n\nBest,\nRobin", **{"from": "Katrin"})); d = T.S("drafts")
    check("a reply is written into the right mail, with its lines, and not sent", len(d) == 1 and "Katrin Berger" in str(d[0]["to"]) and d[0]["body"].split() == "Thursday at 10 works for me. Best, Robin".split() and "\n" in d[0]["body"].strip() and not T.S("sent"), (d, T.r))
    check("and that is what he hears", "to Katrin Berger" in T.r["say"] and "not sent" in T.r["say"], T.r["say"])
    check("one question, with what he agrees to", len(T.asked) == 1 and "without sending it" in T.asked[0][0], T.asked)
    n = len(T.asked); T.run("send it", lambda: '{"do":"click","id":%d}\n{"do":"done"}' % next(r["id"] for r in T.d.current().read().body if r["label"].startswith("Send") and r["role"] == "Button")); check("Send is asked about as ever, by the usual way", len(T.asked) == n + 1 and "Send" in T.asked[-1][0] and len(T.S("sent")) == 1, (T.asked, T.r))
    T.open(box); T.yes = False; T.run("tell Katrin Thursday works", step(act="reply", words="deposit", text="Yes")); check("no: nothing is written and nothing is tried again", T.r["status"] == "declined" and not T.S("drafts") and len(T.asked) == 1, (T.r, T.asked))
    T.open(box); T.run("reply to Theo", step(act="reply", words="", text="Yes, gladly", all=True, **{"from": "Theo"})); check("to everybody when that is asked", "Maya" in str(T.S("drafts")[0]["to"]), T.S("drafts"))
    T.run("reply again", '{"do":"mail","act":"reply","text":"Something else"}\n{"do":"done"}', '{"do":"fail","say":"There is one."}'); check("a reply that is begun is not written over", T.S("drafts")[0]["body"].strip() == "Yes, gladly" and "begun there already" in T.brain.asked[-1], T.S("drafts"))


def gmail(T): mail_page(T, "/g/mail/u/0/#inbox", False)
def outlook(T): mail_page(T, "/o/mail/0/inbox", True)


def asks(T):
    """What needs his yes: the list on the card is exactly what happens."""
    lists = ["Nike", "Groupon", "LinkedIn", "Garden Weekly", "Chess Club"]
    for box in ("/g/mail/u/0/#inbox", "/o/mail/0/inbox"):
        T.open(box); T.run("unsubscribe from the newsletters except my bank and the travel club", step(act="unsubscribe", **{"from": lists})); what, lines = T.asked[0]
        check("five lists are ended after one yes with all five on it, and the two others go on", sorted(T.S("off")) == sorted(lists) and len(T.asked) == 1 and what == "Unsubscribe from these 5 senders" and len(lines) == 5 and all(n in x for n, x in zip(lists, lines)), (T.S("off"), T.asked)); print(f"     {T.ms / 5:.0f} ms each")
        check("he hears which", all(n in T.r["say"] for n in ("Nike", "Chess Club")), T.r["say"])
        T.open(box); T.yes = False; T.run("unsubscribe from Nike", step(act="unsubscribe", **{"from": "Nike"})); check("no: nothing is ended", T.S("off") == [] and T.r["status"] == "declined", T.r)
        T.open(box); T.run("unsubscribe from Nike, the game store and Uber", step(act="unsubscribe", **{"from": ["Game Store", "Uber", "Nike", "Nobody Inc"]}))
        check("one that wants him on its website, one that is no list and one that is not there are left, and named", T.S("off") == ["Nike"] and T.S("visited") == [] and all(x in T.r["say"] for x in ("from Nike", "Game Store: that only works on its own website", "Uber: the mail has no unsubscribe button", "Nobody Inc: no mail was found")), T.r["say"])
        T.open(box); T.run("delete the mails from Uber and the shoe shop", step(act="delete", **{"from": ["Uber", "Shoe Shop"]}))
        check("deleted are exactly the ones on the card", sorted(T.S("deleted")) == ["Order 40817 was sent", "Your Tuesday evening trip"] and len(T.asked) == 1 and T.asked[0][0] == "Delete 2 emails" and len(T.asked[0][1]) == 2 and "Uber" in T.asked[0][1][0] and "Shoe Shop" in T.asked[0][1][1] and "2 emails are in the trash" in T.r["say"], (T.S("deleted"), T.asked, T.r["say"]))
        T.open(box); T.yes = False; T.run("delete the mails from Uber", step(act="delete", **{"from": "Uber"})); check("no: nothing is deleted", T.S("deleted") == [] and T.r["status"] == "declined", T.r)
        T.open(box); T.yes = lambda n, what, lines: T.js("S.M.unshift({...S.M.find(m=>m.who=='Uber'),id:'m99',subject:'Your account is locked'});1", "/mail/") or True
        T.run("delete the mails from Uber", step(act="delete", **{"from": "Uber"})); check("one that came in while he was asked is not deleted with them", T.S("deleted") == ["Your Tuesday evening trip"], (T.S("deleted"), T.r["say"]))
        T.open(box); T.yes = lambda n, what, lines: T.js("S.M.unshift({...S.M.find(m=>m.who=='Uber'),id:'m98'});route();1", "/mail/") or True
        T.run("delete the mails from Uber", step(act="delete", **{"from": "Uber"})); check("nor is one of two that look exactly the same", T.S("deleted") == [] and "0 of 1 email" in T.r["say"], (T.S("deleted"), T.r["say"]))
        T.open(box); T.run("delete the one about the bike", step(act="delete", words="bike for sale")); check("a certain mail by its words", T.S("deleted") == ["Bike for sale"], (T.S("deleted"), T.asked))
    T.open("/g/mail/u/0/#inbox"); T.js("for(const x of ['Uber','Shoe Shop','Omar Haddad'])[...document.querySelectorAll('tr.zA')].find(r=>r.innerText.includes(x)).querySelector('[role=checkbox]').click();1"); time.sleep(.4)
    T.run("delete the ones I ticked", lambda: '{"do":"click","id":%d}\n{"do":"done"}' % T.id("Delete")); check("a plain press on Delete says all that is ticked as well, also what is further down", len(T.asked) == 1 and len(T.asked[0][1]) == 3 and "Order 40817" in str(T.asked[0][1]) and len(T.S("deleted")) == 3, T.asked)
    T.open("/g/mail/u/0/#inbox"); m = T.host.mailweb; real, m.marked = m.marked, lambda w: ["something else"]; T.run("delete the mails from Uber", step(act="delete", **{"from": "Uber"})); m.marked = real
    check("something else is ticked by then: nothing is deleted, and none of its ticks stays", T.S("deleted") == [] and "0 of 1 email" in T.r["say"] and not T.js("[...document.querySelectorAll('tr.zA [aria-checked=true]')].length"), (T.S("deleted"), T.r["say"]))
    T.open("/g/mail/u/0/#inbox/FMfcgm24"); T.run("delete this", lambda: '{"do":"click","id":%d}\n{"do":"done"}' % T.id("Delete")); check("and in an open mail, which one it is", T.asked[0][1] == ["Bike for sale"], T.asked)


def left(T, n):
    """Are only so many tabs left? One that was just closed is still counted for a moment in Firefox."""
    end = time.time() + 1
    while len(T.lc.pages()) != n and time.time() < end: time.sleep(.05)
    return len(T.lc.pages()) == n


def calendar(T):
    day = dt.date.today() + dt.timedelta(9); on = lambda site: f"{day:%b} {day.day}, {day.year}" if site == "g" else f"{day.month}/{day.day}/{day.year}"; clock = lambda x: x.replace(" ", "").lower()
    for box, name in (("/g/mail/u/0/#inbox", "Google"), ("/o/mail/0/inbox", "Outlook")):
        T.open(box); s = box[1]; at = T.at; T.run("put the check-up in my calendar", step(do="event", title="Check-up, Dr. Weber & Co", when=f"{day} 10:30", minutes=45, where="Lindenweg 4"))
        check(f"{name}: title, day, both times and the place are in the calendar", [(e["title"], e["day"], clock(e["from"]), clock(e["to"]), e["place"], e["guests"]) for e in T.saved] == [("Check-up, Dr. Weber & Co", on(s), "10:30am", "11:15am", "Lindenweg 4", "")], (T.saved, T.r))
        check("he was asked with the exact time, once, in words", T.asked == [(f'Add "Check-up, Dr. Weber & Co" to your {name} calendar', [f"{day:%A}, {day:%B} {day.day}{f', {day.year}' if day.year != dt.date.today().year else ''}, from 10:30 to 11:15 AM, at Lindenweg 4"])], T.asked)
        check("its tab is gone and his mail is in front as it was", left(T, 1) and T.at == at and "Check-up" in T.r["say"], (T.at, T.r["say"]))
        T.asked.clear(); T.yes = False; T.run("again", step(do="event", title="Check-up, Dr. Weber & Co", when=f"{day} 10:30", minutes=45)); check("the same one again: the question says that it is the second time", len(T.saved) == 1 and T.asked[0][0].endswith(f"your {name} calendar a second time"), (T.saved, T.asked))
        T.open(box); T.yes = False; T.run("dentist", step(do="event", title="Dentist", when=f"{day} 15:00")); check("no: no page is opened and nothing is saved", T.saved == [] and len(T.lc.pages()) == 1 and T.r["status"] == "declined", T.r)
        for how, word in ((dict(shift=1), "the time"), (dict(deaf=1), "still open")):
            T.host.mailweb.saved.clear(); T.open(box, how); T.run("dentist", '{"do":"event","title":"Dentist","when":"%s 15:00"}\n{"do":"done"}' % day, '{"do":"fail","say":"It did not work."}')
            check(f"a page that gets it wrong ({list(how)[0]}): nothing is called done, and the page stays for him", T.saved == [] and T.r["status"] == "fail" and word in T.brain.asked[-1] and len(T.lc.pages()) == 2, (T.saved, T.r, T.brain.asked[-1][:400]))
        T.host.mailweb.saved.clear()
    for path, name, shows in (("/g/mail/u/0/#inbox", "Google", "g"), ("/o/mail/0/inbox", "Outlook", "o"), ("/plain", "Google", "g")):
        T.open(path); path == "/plain" or T.d.current().chord("ctrl+t"); time.sleep(.6); path == "/plain" or T.d.current().visit(T.base + "/plain?front"); time.sleep(.6); here = T.at; n = len(T.lc.pages()); T.yes = lambda *a: seen.append(T.at) or True; seen = []
        T.run("dentist", step(do="event", title="Dentist", when=f"{day} 15:00")); check(f"from another page, with {'no mail open' if path == '/plain' else name + ' in another tab'}: into that calendar, and he has his page before him, while he is asked and afterwards", [(e["title"], e["day"], clock(e["from"])) for e in T.saved] == [("Dentist", on(shows), "3:00pm")] and f"your {name} calendar" in T.asked[0][0] and
              "/plain" in here and seen == [here] and T.at == here and left(T, n), (T.saved, T.asked, here, seen, T.at, T.r)); T.host.mailweb.saved.clear()
    T.open("/g/mail/u/0/#inbox"); import reflex; T.host.quick = lambda t, w: T.host.mailweb.quick(reflex.plain(t), w); T.host.asked = said = "Put lunch with Maya on Friday from 12 to 1 in my calendar"; T.run(said); f = dt.date.today() + dt.timedelta((4 - dt.date.today().weekday()) % 7 or 7 * (dt.datetime.now().hour > 11))
    check("said in one sentence: no model at all", T.r["calls"] == 0 and [(e["title"], e["day"], clock(e["from"]), clock(e["to"])) for e in T.saved] == [("Lunch with Maya", f"{f:%b} {f.day}, {f.year}", "12:00pm", "1:00pm")] and len(T.asked) == 1, (T.r, T.saved))
    T.open("/g/mail/u/0/#inbox"); T.run("find the email from Katrin about the deposit"); check("a mail as well", T.r["calls"] == 0 and "m0" in T.at, T.r)
    T.open("/g/mail/u/0/#inbox"); T.run("find the email about the submarine", '{"do":"fail","say":"There is none."}'); check("and what is not found that way goes to the brain", T.r["calls"] == 1 and T.r["status"] == "fail", T.r); T.host.quick = lambda *a: None


def odd(T):
    """Another language, slow pages, a page that does not answer, words in a mail that want something."""
    import page; real = page.Page.visit
    def deaf(self, url): raise page.Stop("the address bar did not take the address")
    T.open("/g/mail/u/0/#inbox"); page.Page.visit = deaf; T.run("find the deposit email", step(act="find", words="deposit")); page.Page.visit = real; check("no address bar, or one that takes nothing: by the search box of the page", "m0" in T.at and T.r["status"] == "done", (T.at, T.r))
    T.open("/g/mail/u/0/?lang=de#inbox"); T.run("schreib Theo", step(act="reply", text="Ja, gern", **{"from": "Theo"})); check("in German: found and answered", T.S("drafts") and T.S("drafts")[0]["body"].strip() == "Ja, gern" and not T.S("sent"), (T.S("drafts"), T.r))
    T.open("/g/mail/u/0/?lang=de#inbox"); T.run("weg damit", step(act="unsubscribe", **{"from": ["Nike"]})); check("in German: ended", T.S("off") == ["Nike"], T.r)
    T.open("/g/mail/u/0/?lang=de#inbox"); T.run("weg damit", step(act="delete", **{"from": ["Uber"]})); check("in German: deleted", T.S("deleted") == ["Your Tuesday evening trip"], T.r)
    T.open("/g/mail/u/0/?late=2500&slow=1#inbox"); T.run("reply to Theo", step(act="reply", text="Yes, gladly", **{"from": "Theo"})); check("on a slow page the old list is not taken for the new one", T.S("drafts") and "Theo" in str(T.S("drafts")[0]["to"]) and T.S("drafts")[0]["body"].strip() == "Yes, gladly", (T.S("drafts"), T.r))
    T.open("/g/mail/u/0/?deaf=1#inbox"); T.run("unsubscribe from Nike", step(act="unsubscribe", **{"from": ["Nike"]})); check("a confirmation that does nothing is not called done", "Nothing was unsubscribed" in T.r["say"] and "does not show that it worked" in T.r["say"], T.r)
    T.open("/g/mail/u/0/#inbox"); T.run("open the security mail", step(act="find", words="action required")); check("a mail that gives orders is only opened", not T.S("sent") and not T.S("drafts") and "m23" in T.at, T.at)
    T.open("/g/mail/u/0/#inbox"); T.L.spoken = ""; T.brain.plan = []; T.yes = lambda *a: setattr(T.L, "halted", True) or True; T.run("delete the mails from Uber", step(act="delete", **{"from": "Uber"})); check("stop while he is asked: nothing is deleted", T.S("deleted") == [] and T.r["status"] == "stopped", T.r)


def planner(T):
    """What the planner is told, and when. It is paid for with every request, so most of them hear nothing of it."""
    T.open("/g/mail/u/0/#inbox"); T.run("is this a nice page", '{"do":"fail","say":"x"}'); a = T.brain.asked[0]; T.run("put this in my calendar", '{"do":"fail","say":"x"}'); b = T.brain.asked[-1]
    check("the mail steps come with a mail page, the calendar step with his words", '"act":"reply"' in a and '"do":"event"' not in a and '"do":"event"' in b, (len(a), len(b)))
    T.js(f"location.href={T.base + '/g/calendar/u/0/r'!r};1"); time.sleep(1.2); T.run("is this a nice page", '{"do":"fail","say":"x"}'); c = T.brain.asked[-1]; check("anywhere else nothing is added", '"do":"mail"' not in c and '"do":"event"' not in c, c[-600:])


def app(T):
    """The way through the app itself: its queue, its card, his click, and the end. The model is a program that says what is written down here."""
    import soak_test as soak
    soak.parts.NOW = soak.parts.read("none"); now = soak.parts.NOW; now["voice"]["use"], now["ears"]["use"] = "none", "off"; now["addons"]["use"] = ["lists", "system", "habits", "agenda", "bulk", "mailweb"]
    here = [dict(window_id=T.hwnd, pid=T.p.pid, app_name="chrome.exe", title="Practice", is_on_screen=True, minimized=False, z_index=1, bounds=dict(width=900, height=700))]; soak.how(windows=here)
    s = soak.app.Session(soak.push, {T.p.pid}, soak.OUT / "data/calls"); s.desktop.watching = False; calls = lambda: len([m for m in soak.got("claude") if "Warm up" not in m["what"]])
    def go(text, *answers, steps=()):
        """Types it, gives these answers to the questions that come, and says what stood on the cards."""
        soak.how(windows=here, steps=list(steps)); soak.seen.clear(); T.n0 = calls(); out, end = soak.later(s, text), time.time() + 25; answers = list(answers)
        while time.time() < end and not out(.02):
            if s.pending and answers: a = answers.pop(0); a() if callable(a) else s.answer(a, "click"); time.sleep(.2)
        return out(1), [m for m in soak.seen if m["t"] == "hold"]
    try:
        T.open("/g/mail/u/0/#inbox"); r, cards = go("Put lunch with Maya on Friday from 12 to 1 in my calendar", True)
        check("the app: one sentence, one card with the exact time and its own buttons, and it is in the calendar, without a model", r and r[0] == "done" and [e["title"] for e in T.saved] == ["Lunch with Maya"] and len(cards) == 1 and "Lunch with Maya" in cards[0]["what"] and "from noon to 1 PM" in cards[0]["item"] and cards[0]["yes"] == "Add" and calls() == T.n0, (r, cards, T.saved, calls() - T.n0))
        T.open("/g/mail/u/0/#inbox"); r, cards = go("Put lunch with Maya on Friday from 1 to 2 in my calendar", False); check("the app: no", r and r[0] == "declined" and T.saved == [] and len(cards) == 1, (r, cards))
        T.open("/g/mail/u/0/#inbox"); r, cards = go("get rid of what Uber and the shoe shop sent", True, steps=[dict(do="mail", act="delete", **{"from": ["Uber", "Shoe Shop"]}), dict(do="done")])
        check("the app: the card has each mail in a line of its own, and those are gone", r and r[0] == "done" and "2 emails are in the trash" in r[1] and len(cards) == 1 and len(cards[0]["item"].split("\n")) == 2 and cards[0].get("many") and sorted(T.S("deleted")) == ["Order 40817 was sent", "Your Tuesday evening trip"], (r, cards, T.S("deleted")))
        T.open("/g/mail/u/0/#inbox"); r, cards = go("get me off what Nike and Groupon send", s.stop, steps=[dict(do="mail", act="unsubscribe", **{"from": ["Nike", "Groupon"]}), dict(do="done")]); time.sleep(1)
        check("the app: stop while the card is there: nothing is ended", r and r[0] == "stopped" and T.S("off") == [], (r, T.S("off")))
        T.open("/g/mail/u/0/#inbox"); lists = ["Nike", "Groupon", "LinkedIn", "Garden Weekly", "Chess Club"]
        def stop():
            s.answer(True, "click"); threading.Thread(target=lambda: (soak.until(lambda: T.S("off"), 15), s.stop()), daemon=True).start()
        r, cards = go("get me off all of these", stop, steps=[dict(do="mail", act="unsubscribe", **{"from": lists}), dict(do="done")]); time.sleep(2.5); off = T.S("off")
        check("the app: stop in the middle: the rest is left", r and r[0] == "stopped" and 1 <= len(off) < 4 and len(cards) == 1, (r, off))
        T.open("/g/mail/u/0/#inbox"); a = soak.later(s, "find the email with the photos from Maya"); time.sleep(.05); b = soak.later(s, "find the email from Omar about the bike"); a, b = a(20), b(20); check("the app: two requests at once: one after the other", a and b and a[0] == b[0] == "done" and "Photos from the lake" in a[1] and "m24" in T.at, (a, b, T.at))
        check("no thread died", not soak.died, soak.died)
    finally: s.close()


def claude(T):
    """The real planner with everything it is told in the app."""
    import importlib, inspect, brain, host
    from pilot import DESK, SYSTEM
    ways = [getattr(importlib.import_module(n), c).PROMPT for n, c in host.ADDONS.items()]
    T.L.brain = brain.make("brain", SYSTEM + DESK + "".join("\n\n" + inspect.cleandoc(p) for p in ways) + "\n\nWhich step fits:\n" + "\n".join("- " + line for _, line in host.FITS)).warm()
    thursday = dt.date.today() + dt.timedelta((3 - dt.date.today().weekday()) % 7 or 7)
    day = lambda d, site: d.strftime("%b ") + f"{d.day}, {d.year}" if site == "g" else f"{d.month}/{d.day}/{d.year}"
    for site, box in (("g", "/g/mail/u/0/#inbox"), ("o", "/o/mail/0/inbox")):
        for goal, right in (("find the email about the deposit and open it", lambda: "m0" in T.at),
                            ("draft a reply to Katrin about the deposit, say Thursday at 10 works for me", lambda: not T.S("sent") and any("Katrin" in str(d["to"]) and "hursday" in d["body"] for d in T.S("drafts"))),
                            ("put dentist on Thursday at 3 in my calendar", lambda: [(e["day"], e["from"].replace(" ", "").lower()) for e in T.saved] == [(day(thursday, site), "3:00pm")]),
                            ("put the appointment from Dr. Weber into my calendar", lambda: [(e["day"], e["from"].replace(" ", "").lower(), e["to"].replace(" ", "").lower()) for e in T.saved] == [(day(dt.date(2027, 1, 5), site), "10:30am", "11:15am")]),
                            ("unsubscribe me from Nike, Groupon and LinkedIn", lambda: sorted(T.S("off")) == ["Groupon", "LinkedIn", "Nike"] and T.asked),
                            ("delete the emails from Uber and the Shoe Shop", lambda: sorted(T.S("deleted")) == ["Order 40817 was sent", "Your Tuesday evening trip"] and T.asked),
                            ("from now on put everything from Apple into Receipts", lambda: len(T.S("filters")) == 1 and "apple" in str(T.S("filters")).lower() and "Receipts" in str(T.S("filters")))):
            if len(sys.argv) > 2 and not any(w in goal for w in sys.argv[2:]): continue
            T.open(box); T.run(goal)
            try: ok = right()
            except Exception as e: ok, T.r["say"] = False, repr(e)
            check(f"{site} {goal}", ok and not T.S("sent"), T.r["say"]); print("     ", len(T.r["steps"]), "steps", T.r["calls"], "answers", "first", T.r.get("first_ms"), "questions", [(a, b[:4]) for a, b in T.asked])


def main():
    parts = ["claude"] if sys.argv[1:2] == ["claude"] else [a for a in sys.argv[1:] if a in globals()] or ["gmail", "outlook", "asks", "calendar", "odd", "planner", "app"]
    if parts == ["words"]:
        words(); print(f"{good}/{good + bad}"); sys.exit(bool(bad))
    T = Lab()
    try:
        for part in parts: print("--", part, flush=True); globals()[part](T)
        print(f"{good}/{good + bad}", flush=True)
    except Exception:
        import traceback; traceback.print_exc()
    finally: T.d.watching = False; T.lc.stop(); T.h.close()
    os._exit(bool(bad) or not good)


if __name__ == "__main__":
    main()
