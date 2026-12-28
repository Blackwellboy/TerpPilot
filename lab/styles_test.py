"""Dictation that fits the program, and saved texts.

    python lab/styles_test.py                                   the rules, the file, what can be said; no window and no model
    python lab/styles_test.py before                            the same table, written as if every program were the same
    TERPPILOT_LAB=styles python lab/aside.py lab/styles_test.py desk       a chat that sends on Enter, a mail, a search box, an editor and the address bar in a real Chrome, and a window
    TERPPILOT_LAB=styles python lab/aside.py lab/styles_test.py panel      the settings page
"""
from here import LAB, ROOT, SCRATCH
import ctypes, ctypes.wintypes, json, msvcrt, os, shutil, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import dictate, dictate_test, pc, reflex, styles, tongue, undo, words
from styles import kept
bad, n = [], 0
HOME = Path(tempfile.mkdtemp(prefix="styles-"))


def check(name, got, want=True):
    global n
    n += 1; ok = got == want
    if not ok: bad.append(name); print("FAIL ", name, "\n        got ", repr(got), "\n        want", repr(want), flush=True)


SAID = ["Let's meet on Friday.", "Hi Tom, thanks for the call. I will send it at 3 p.m. on Monday. Best regards, Anna.", "Weather in Berlin tomorrow.", "Um, the USB cable is here. Can you pick it up?",
        "Buy milk, new line, buy eggs.", "Loop over the users, no, make that the orders."]
MAIL = "Hi Tom,\n\nThanks for the call. I will send it at 3 p.m. on Monday.\n\nBest regards,\nAnna"
AS_SAID = ["Let's meet on Friday.", SAID[1], "Weather in Berlin tomorrow.", "The USB cable is here. Can you pick it up?", "Buy milk\nbuy eggs.", "Loop over the orders."]
CHAT = ["Let's meet on Friday", SAID[1][:-1], "Weather in Berlin tomorrow", AS_SAID[3], "Buy milk\nbuy eggs", "Loop over the orders"]
CASUAL = ["let's meet on Friday", "hi Tom, thanks for the call. I will send it at 3 p.m. on Monday. best regards, Anna", "weather in Berlin tomorrow", "the USB cable is here. can you pick it up?", "buy milk\nbuy eggs", "loop over the orders"]
SEARCH = ["let's meet on Friday", "hi" + SAID[1][2:-1], "weather in Berlin tomorrow", "the USB cable is here. Can you pick it up?", "buy milk buy eggs", "loop over the orders"]
CODE = SEARCH[:4] + ["buy milk\nbuy eggs", "loop over the orders"]
CELL = CHAT[:4] + ["Buy milk buy eggs", CHAT[5]]
POST = [AS_SAID[0], MAIL, *AS_SAID[2:]]
# program, address, title, what the box is called, his own choice -> as it should stand there
APPS = [(("Discord.exe", "https://discord.com/channels/1", "general", "Message #general", {}), CHAT), (("Slack.exe", "", "Slack", "Message to Ada", {"slack": "casual"}), CASUAL),
        (("chrome.exe", "https://mail.google.com/mail/u/0", "Inbox - Gmail - Google Chrome", "Message Body", {}), POST), (("OUTLOOK.EXE", "", "Untitled - Message (HTML)", "Page 1 content", {}), POST),
        (("chrome.exe", "https://www.google.com/", "Google - Google Chrome", "Search", {}), SEARCH), (("Code.exe", "", "app.py - shop - Visual Studio Code", "app.py, Editor Group 1", {}), CODE),
        (("EXCEL.EXE", "", "Book1 - Excel", "", {}), CELL), (("chrome.exe", "https://docs.google.com/spreadsheets/d/1/edit", "Plan - Google Sheets - Google Chrome", "", {}), CELL), (("chrome.exe", "https://docs.google.com/document/d/1/edit", "Plan - Google Docs - Google Chrome", "Document content", {}), AS_SAID),
        (("chrome.exe", "https://claude.ai/new", "Claude - Google Chrome", "Write your prompt to Claude", {}), AS_SAID), (("chrome.exe", "https://x.com/messages/1", "X - Google Chrome", "Start a new message", {}), CHAT), (("chrome.exe", "https://x.com/home", "X - Google Chrome", "Post text", {}), AS_SAID),
        (("notepad.exe", "", "Untitled - Notepad", "Text editor", {}), AS_SAID), (("chrome.exe", "https://www.notion.so/x", "Plan - Google Chrome", "Text", {"notion": "mail"}), POST)]


class Page:
    """A pretend box in a pretend program. It keeps the keys, to see that Enter is never one of them."""
    tap = None
    def __init__(p, app="", url="", title="", label="", text=""): p.at, p.app, p.url, p.title, p.text, p.keys, p.row, p.tabs = dict(window_id=1), app, url, title, text, [], dict(id=1, role="Edit", label=label), ()
    def read(p): return p
    def cursor(p): return p.row
    def lines(p, box): return True
    def write(p, text, many): p.text += text
    def key(p, k): p.text = p.text[:-1]; p.keys.append(k)


def dictation(page, **settings):
    s, d, _ = dictate_test.pad(**settings); s.desktop = Fake(current=lambda: page); d.start(settings=settings); return s, d


def table(before=False):
    """Fourteen places, six sentences each."""
    good, look = 0, dictate.Box.before
    dictate.Box.before = lambda b, k: b.window.text[-k:]
    for (app, url, title, label, own), want in APPS:
        kept.path = HOME / "table.toml"; kept.path.unlink(missing_ok=True); own and kept.write(programs=own); kept.look()
        if before: kept.write(programs=dict(chat="plain", mail="plain", search="plain", code="plain", cell="plain", field="plain"))
        for said, right in zip(SAID, want):
            p = Page(app, url, title, label); s, d = dictation(p); d.add(said); good += p.text == right
            if not before: check(f"{app} {url} {label}: {said}", p.text, right); d.add("Done."); check("nothing was pressed", p.keys, [])
    print(f"      {good} of {len(APPS) * len(SAID)} as they should be"); dictate.Box.before = look


def rules():
    of = lambda app, url="", title="", label="", search=False: kept.style(Page(app, url, title), label, search)
    kept.path = HOME / "rules.toml"; kept.look()
    check("programs", [of(x) for x in ("ms-teams.exe", "WhatsApp.Root.exe", "olk.exe", "thunderbird.exe", "sublime_text.exe", "notepad++.exe", "notepad.exe", "winword.exe", "")], ["chat", "chat", "mail", "mail", "code", "code", "plain", "plain", "plain"])
    check("sites", [of("chrome.exe", "https://" + x) for x in ("app.slack.com/x", "outlook.office.com/mail", "notdiscord.com", "discord.com.evil.example", "claude.ai/new", "vscode.dev")], ["chat", "mail", "plain", "plain", "plain", "code"])
    check("only a browser has sites, and a page's title makes no program", (of("winword.exe", "https://discord.com/"), of("chrome.exe", "https://news.example/", "Discord - Google Chrome")), ("plain", "plain"))
    check("search boxes, in several languages", [of("Discord.exe", label=x) for x in ("Search", "Search or jump to\u2026", "Suche", "Rechercher", "Buscar mensajes", "Cerca", "Find in page")], ["search"] * 7)
    check("and boxes that only sound like one", [of("notepad.exe", label=x) for x in ("Research notes", "Message", "Findings", "Searching is fun, tell us why", "")], ["plain"] * 5)
    check("a channel that is called search is a chat", [of("Discord.exe", label=x) for x in ("Message #job-search", "Message #search", "Message @Bob Search", "Nachricht an #suche", "Search messages")], ["chat"] * 4 + ["search"])
    check("a box that says so itself", of("chrome.exe", "https://a.example", label="Qu\u00eate", search=True), "search")
    check("the chat box of a code editor is for sentences", [of("Cursor.exe", label=x) for x in ("Ask anything", "app.py", "Message (Ctrl+Enter to commit)")], ["plain", "code", "commit"])
    S = styles.shape
    check("a full stop that belongs to the word stays", [S(x, "chat") for x in ("At 3 p.m.", "Tea, milk, etc.", "Wait...", "It is 3.5.", "See example.com.", "Really?", "\u4eca\u65e5\u306f\u3002")], ["At 3 p.m.", "Tea, milk, etc.", "Wait...", "It is 3.5", "See example.com", "Really?", "\u4eca\u65e5\u306f"])
    check("small letters leave what is written that way", S("I think TerpPilot and Yavuz like USB at Example.com/Path. A lot.", "casual", ("Yavuz",)), "I think TerpPilot and Yavuz like USB at Example.com/Path. a lot")
    check("a search keeps names it was told", [S(x, "search", ("Yavuz",)) for x in ("Yavuz birthday.", "I am legend.", "NASA launch.", "A new lamp.")], ["Yavuz birthday", "I am legend", "NASA launch", "a new lamp"])
    for said, want in {"Dear Dr. Smith, the lamp is here.": "Dear Dr. Smith,\n\nThe lamp is here.", "Good morning everyone. The lamp is here.": "Good morning everyone,\n\nThe lamp is here.", "Hi, this is Anna.": "Hi,\n\nThis is Anna.", "Hi Tom! See you.": "Hi Tom!\n\nSee you.",
                       "Hello world is a program.": "Hello world is a program.", "Hey guess what, I won.": "Hey guess what, I won.", "Hi Tom, can you send it? Thanks, Anna.": "Hi Tom,\n\nCan you send it?\n\nThanks,\nAnna", "Hi Tom, can you send it? Thanks, Tom.": "Hi Tom,\n\nCan you send it? Thanks, Tom.",
                       "I have it. Thanks, Anna.": "I have it. Thanks, Anna.", "It is done. All the best for your exam.": "It is done. All the best for your exam.", "It is done. Kind regards. The lamp follows.": "It is done.\n\nKind regards\n\nThe lamp follows.",
                       "It is done. Sincerely, I mean it.": "It is done. Sincerely, I mean it.", "Dear Anna,\nthe lamp is here.": "Dear Anna,\nthe lamp is here.", "Hi Tom. Thanks, I got it.": "Hi Tom,\n\nThanks, I got it.", "Hi Tom and Anna, it is here.": "Hi Tom and Anna,\n\nIt is here.",
                       "He sends his regards. They are here.": "He sends his regards. They are here."}.items():
        check("mail: " + said, S(said, "mail"), want)
    check("in the middle of a mail there is no greeting", S("Hi Tom, thanks.", "mail", start=False), "Hi Tom, thanks.")
    was, tongue.code = tongue.code, "de"
    try: check("mail in German", S("Liebe Anna, das Paket ist da. Viele Gr\u00fc\u00dfe, Tom.", "mail"), "Liebe Anna,\n\ndas Paket ist da.\n\nViele Gr\u00fc\u00dfe\nTom")
    finally: tongue.code = was
    letters = lambda t: "".join(x for x in t.casefold() if x.isalnum())
    lost = [(k, t) for k in styles.KINDS for t in [dictate_test.PROSE, *dictate_test.WRITTEN.values(), *SAID] if letters(S(t, k)) != letters(t)]
    check("no style ever adds or loses a letter", lost, [])


def places():
    """Which place is it, by the program or the site. Counter-examples stand beside each."""
    kept.path = HOME / "places.toml"; kept.path.unlink(missing_ok=True); kept.look()
    app = lambda x, title="", label="": kept.style(Page(x, "", title), label); web = lambda x, label="": kept.style(Page("chrome.exe", "https://" + x), label); name = lambda p: (kept.place(p)[2] or ("", ""))[1]
    for want, sites in dict(chat="www.facebook.com/messages/t/1 instagram.com/direct/inbox x.com/i/chat/1 www.linkedin.com/messaging/thread/1 chat.reddit.com/room messages.google.com/web/conversations web.groupme.com/chats",
                            mail="www.icloud.com/mail/ mail.zoho.eu/zm app.hey.com/x app.tuta.com/mail mail.aol.com/d", cell="docs.google.com/spreadsheets/d/1/edit#gid=0 excel.cloud.microsoft/open",
                            plain="www.facebook.com/ facebook.com/messagesfromspace instagram.com/p/1 x.com/home linkedin.com/feed docs.google.com/document/d/1 docs.google.com/spreadsheetsnot/1 docs.google.com/ icloud.com/photos chatgpt.com/c/1 gemini.google.com/app github.com/a/b/issues/1 team.atlassian.net/browse/A-1 acme.zendesk.com/agent calendar.google.com/calendar www.reddit.com/r/a notx.com/messages x.com.evil.example/messages docs.google.com.evil.example/spreadsheets/d/1").items():
        for x in sites.split(): check(f"site: {x}", web(x), want)
    for want, apps in dict(chat="Weixin.exe Viber.exe LINE.exe KakaoTalk.exe Beeper.exe CiscoCollabHost.exe", mail="MailClient.exe Mailbird.exe", cell="EXCEL.EXE", code="datagrip64.exe Positron.exe", plain="WINWORD.EXE POWERPNT.EXE Obsidian.exe Notion.exe claude.exe ChatGPT.exe Linear.exe liner.exe online.exe").items():
        for x in apps.split(): check(f"program: {x}", app(x), want)
    check("LibreOffice is one program: its title says which part", [app("soffice.bin", t) for t in ("Plan.ods \u2014 LibreOffice Calc", "Letter.odt \u2014 LibreOffice Writer", "LibreOffice Calc.odt \u2014 LibreOffice Writer")] + [app("notepad.exe", "LibreOffice Calc")], ["cell", "plain", "plain", "plain"])
    check("what it is called", [name(Page("chrome.exe", "https://" + x)) for x in ("docs.google.com/spreadsheets/d/1", "docs.google.com/document/d/1", "a.atlassian.net/wiki/x", "a.atlassian.net/browse/x", "x.com/i/grok", "docs.google.com/forms/d/1")], ["google sheets", "google docs", "confluence", "jira", "grok", ""])
    check("a note in a sheet is for sentences", [app("EXCEL.EXE", "", x) for x in ("Comment", "Reply", "A1")], ["plain", "plain", "cell"])
    check("a code editor also opens files for sentences", [app("Code.exe", t, l) for t, l in (("\u25cf notes.md - shop - Visual Studio Code", ""), ("app.py - shop - Visual Studio Code", "todo.txt, Editor Group 1"), ("app.py - notes.md - Visual Studio Code", "app.py"), ("README.md.py - shop - Visual Studio Code", ""))], ["plain", "plain", "code", "code"])
    check("a box with a name of its own, in any place", [web("mail.google.com/mail", "Subject"), web("mail.google.com/mail", "To recipients"), web("discord.com/x", "Message #title"), web("github.com/a", "Add a title"), web("a.example", "Email"), app("OUTLOOK.EXE", "", "Subject")], ["title", "people", "chat", "title", "email", "title"])
    check("and the search box comes first", web("a.example", "Search by name"), "search")
    kept.write(programs={"field": "plain", "social posts": "casual", "ai chats": "chat"}); check("boxes by their names, switched off", (web("a.example", "Email"), web("mail.google.com", "Subject")), ("plain", "mail")); check("a group of its own way", (web("bsky.app"), web("claude.ai/new"), web("github.com")), ("casual", "chat", "plain"))
    kept.write(programs={"news.example.com": "plain", "github": "casual", "a.example": "field"}); check("as they say it, in one place: its boxes too", (web("news.example.com", "Email"), web("github.com/x"), web("github.com/x", "Title"), web("a.example"), web("a.example", "Email")), ("plain", "casual", "title", "plain", "email"))
    kept.path.write_text('[programs]\nchat = "casual"\nslack = "plain"\nnotion = "mail"\n"x.com" = "chat"\n"docs.google.com" = "casual"\n"cell" = "mail"\n', "utf-8"); kept.look()
    check("a file from before works as it did", (app("Discord.exe"), app("Slack.exe"), app("Notion.exe"), web("www.notion.so/x"), web("x.com/home"), web("docs.google.com/document/d/1"), "cell" in kept.wrong), ("casual", "plain", "mail", "mail", "chat", "casual", True))
    h = host(); (HOME / "host").mkdir(exist_ok=True); A = styles.Styles(h); A.show(); m = h.pushed[-1]; check("the settings page: every group with its way, each of them one it can name", ([g[0] for g in m["groups"]], all(g[2] in m["kinds"] and set(g[3]) <= set(m["kinds"]) for g in m["groups"])), (list(styles.GROUPS), True))
    html = Path(ROOT, "ui", "panel.html").read_text("utf-8"); ways = html.split("const WAYS={")[1].split("}")[0]; check("and the page has a word for each", [k for k in styles.KINDS if f"{k}:'" not in ways], [])
    A.clicked(dict(t="styles", do="style", name="social posts", way="casual")); check("a group, clicked", (kept.look().programs, web("bsky.app"), dict((g[0], g[2]) for g in h.pushed[-1]["groups"])["social posts"]), ({"social posts": "casual"}, "casual", "casual"))
    for said, want in {"use the casual style in ai chats": {"in": "ai chats", "way": "casual"}, "use the chat style in social media": {"in": "social posts", "way": "chat"}, "use the plain style in spreadsheets": {"in": "cell", "way": "plain"}, "use the mail style in spreadsheets": None}.items():
        got = A.quick(said, Page("notepad.exe")); check("said: " + said, got and {k: got[k] for k in ("in", "way")}, want)
    page = Page("chrome.exe", "https://a.example", label="Email"); check("how it is in a box with a name", A.how({}, page), "This box is for an e-mail address: an e-mail address in one piece, in small letters.")
    kept.path = HOME / "places.toml"; kept.path.unlink(missing_ok=True); kept.look()


def talk():
    """Chats, small letters and cells: the marks are theirs."""
    S = styles.shape
    for said, chat, casual in (("Yes.", "Yes", "yes"), ("Yes!", "Yes!", "yes!"), ("No.", "No", "no"), ("Really?", "Really?", "really?"), ("Wow!!!", "Wow!!!", "wow!!!"), ("I am here.", "I am here", "I am here"), ("I'm late.", "I'm late", "I'm late"), ("OK.", "OK", "OK"), ("Well... I do not know.", "Well... I do not know", "well... I do not know"),
                               ("The lamp is here. Can you get it? I can not.", "The lamp is here. Can you get it? I can not", "the lamp is here. can you get it? I can not"), ("Ask Anna. She knows.", "Ask Anna. She knows", "ask Anna. she knows"), ("Anna knows. Ask Anna.", "Anna knows. Ask Anna", "Anna knows. ask Anna"),
                               ("See you on Monday in Berlin!", "See you on Monday in Berlin!", "see you on Monday in Berlin!"), ("NASA called.", "NASA called", "NASA called"), ("Dr. Smith is in.", "Dr. Smith is in", "dr. Smith is in"), ("Milk\nEggs.", "Milk\nEggs", "milk\neggs"), ("iPhone or Mac?", "iPhone or Mac?", "iPhone or Mac?"), ("It costs $5. Fine.", "It costs $5. Fine", "it costs $5. fine"),
                               ("Look at Example.com.", "Look at Example.com", "look at Example.com"), ("Acme Inc.", "Acme Inc.", "acme Inc.")):
        check("chat: " + said, S(said, "chat"), chat); check("casual: " + said, S(said, "casual"), casual)
    check("their own words keep their capitals", S("Lumen is here. Lumen works.", "casual", ("Lumen",)), "Lumen is here. Lumen works")
    for said, want in {"Lamp.": "Lamp", "1,200.": "1200", "$1,200.50.": "$1200.50", "Twenty five.": "25", "Twenty percent.": "20%", "12%": "12%", "Minus five.": "-5", "1.5 million.": "1500000", "Two lamps.": "Two lamps", "Five or six.": "Five or six", "May 5.": "May 5", "3 p.m.": "3 p.m.", "12 Oak Street.": "12 Oak Street", "5/12/2026.": "5/12/2026", "Nineteen ninety nine.": "Nineteen ninety nine",
                       "555 1234.": "555 1234", "It is late. We go.": "It is late. We go", "Is it here?": "Is it here?", "One\ntwo": "One two", "Second.": "Second", "=A1+A2": "=A1+A2"}.items():
        check("cell: " + said, S(said, "cell"), want); check("cell, twice: " + said, S(want, "cell"), want)
    check("behind other words in a cell a number stays a word", S("Five.", "cell", start=False), "Five")


def mails():
    S = lambda t: styles.shape(t, "mail"); HI = "Hi Tom,\n\nIt is here."
    for said, want in {"Hi Tom, it is here. Thanks.": HI + "\n\nThanks", "Hi Tom, it is here. Thank you so much.": HI + "\n\nThank you so much", "Hi Tom, it is here. Cheers!": HI + "\n\nCheers", "Hi Tom, it is here. With kind regards.": HI + "\n\nWith kind regards", "Hi Tom, it is here. Thanks and best regards, Anna Bell.": HI + "\n\nThanks and best regards,\nAnna Bell",
                       "Hi Tom, it is here. Thanks again, Anna.": HI + "\n\nThanks again,\nAnna", "Hi Tom, it is here. Love, Anna.": HI + "\n\nLove,\nAnna", "Hi Tom, it is here. Take care, Anna.": HI + "\n\nTake care,\nAnna", "Hi Tom, it is here, best regards, Anna.": HI + "\n\nBest regards,\nAnna", "Hi Tom, it is here. Kindest regards, Anna.": HI + "\n\nKindest regards,\nAnna",
                       "Good day, it is here.": "Good day,\n\nIt is here.", "Hi guys, it is here.": "Hi guys,\n\nIt is here.", "Dear colleagues, it is here.": "Dear colleagues,\n\nIt is here.", "Dear Hiring Manager, it is here.": "Dear Hiring Manager,\n\nIt is here.", "Greetings, it is here.": "Greetings,\n\nIt is here.",
                       "Hi Tom, it is here. Best regards, Anna. P.S. the lamp is blue.": HI + "\n\nBest regards,\nAnna\n\nP.S. The lamp is blue.", "Hi Tom, it is here. Best regards, Anna P.S. the lamp is blue.": HI + "\n\nBest regards,\nAnna\n\nP.S. The lamp is blue.", "It is here. PS, bring the lamp.": "It is here.\n\nP.S. Bring the lamp.", "It is here. P.S. one. P.P.S. two.": "It is here.\n\nP.S. One.\n\nP.P.S. Two.",
                       "Hi Tom,\n\nit is here.\n\nBest regards, Anna.": "Hi Tom,\n\nit is here.\n\nBest regards,\nAnna", "It is done. Best regards,\nAnna.": "It is done.\n\nBest regards,\nAnna"}.items():
        check("mail: " + said, S(said), want); check("mail, twice: " + said, S(want), want)
    for t in ("Thanks for the call. It is done.", "It is here. Thanks.", "Greetings from Berlin. It is warm.", "I added a P.S. to the letter.", "I play on my PS. It is old.", "He has a PS5. It is new.", "It is here. PS 5 is old.", "Love is all you need. Bye.", "It is done. Take care of the lamp.", "Good day to be alive. Really.", "It is done. Regards from Anna and Tom are in the box.", "He sent his best wishes. They came late.", "Many thanks to all who came. It was good."):
        check("no mail in it: " + t, S(t), t)
    for t in ("I was there. Love Berlin.", "It is here. Thanks for the lamp.", "It is here. Thanks, Monday works.", "It is here. See you soon, Monday.", "He sends his best regards, Anna.", "It is here. Take care of it.", "It is here. Cheers to that!", "Let us meet. Thanks, Tom.", "She said thanks. Best to call her.", "It is here. Thanks"):
        check("no closing: " + t, S("Hi Tom, " + t[0].lower() * (t[:2] != "I ") + t[0] * (t[:2] == "I ") + t[1:]), "Hi Tom,\n\n" + t)


TEXTS = {"my address": "12 Oak Street\nBerlin", "sign off": "Best regards,\nAnna Bell", "meeting link": "https://meet.example/abc", "thanks": "Thank you so much for your time", "bug report template": "Steps:\nExpected:\nSeen:", "it's fine": "No problem at all"}


def texts():
    kept.path = HOME / "texts.toml"; kept.write(texts=TEXTS); F = lambda t: kept.filled(t, {})
    check("a phrase in quotes is what he said, not the text it stands for", F(dictate.written("Say quote snippet my address unquote.")), 'Say "snippet my address".')
    check("only the one outside the quotes", F("Try \u201csaved text thanks\u201d. Insert thanks."), "Try \u201csaved text thanks\u201d. " + TEXTS["thanks"])
    for spoken in ("Say ‘don't insert snippet my address.’", "Say 'I’m using snippet my address here.'", 'Say "insert snippet my address here'):
        check("a contraction or unfinished quotation stays literal", kept.marked(spoken, {}, whole=False), (spoken, []))
    check("a contraction outside quotes is ordinary dictation", F("It's snippet thanks"), "It's " + TEXTS["thanks"])
    for said, want in {"Insert my address.": TEXTS["my address"], "My address.": TEXTS["my address"], "Insert sign-off": TEXTS["sign off"], "Signoff.": TEXTS["sign off"], "Snippet thanks.": TEXTS["thanks"], "Insert thanks.": TEXTS["thanks"],
                       "I live at insert my address.": "I live at 12 Oak Street\nBerlin", "Join here: insert meeting link.": "Join here: https://meet.example/abc", "The call is at snippet meeting link. See you.": "The call is at https://meet.example/abc See you.",
                       "Please send it. Insert my address. Thank you.": "Please send it.\n12 Oak Street\nBerlin\nThank you.", "It\u2019s fine.": TEXTS["it's fine"], "Hi Tom. Insert thanks. Bye.": "Hi Tom. Thank you so much for your time. Bye."}.items():
        check("puts in: " + said, F(said), want)
    names = [w for x in TEXTS for w in (f"I told him {x} is what we need today.", f"Did you get {x} from her?", f"You can insert {x} in the form yourself.", f"The snippet {x} is saved.", f"{x.capitalize()} was wrong last time.")]
    for t in [*names, "Thanks.", "Thanks, Tom.", *dictate_test.WRITTEN, *dictate_test.WRITTEN.values(), " ".join(dictate_test.PROSE.split())]: check("stays: " + t[:60], F(t), t)
    look = dictate.Box.before; dictate.Box.before = lambda b, k: b.window.text[-k:]
    try:
        p = Page("Discord.exe"); s, d = dictation(p); d.add("Hi Tom."); d.add("Insert sign off."); check("in a chat it goes in untouched", p.text, "Hi Tom.\n" + TEXTS["sign off"]); d.add("Scratch that."); check("scratch that takes all of it", p.text, "Hi Tom")
        d.add("Done."); s, d = dictation(p); d.add("The lamp is here."); check("dictating again into that chat box: two sentences", p.text, "Hi Tom. The lamp is here"); d.add("Done.")
        p = Page("Discord.exe", text="Hi Tom"); s, d = dictation(p); d.add("The lamp is here."); check("but his own words get no full stop from here", p.text, "Hi Tom the lamp is here"); d.add("Done.")
        p = Page("chrome.exe"); p.lines = lambda box: False; s, d = dictation(p); d.add("Insert my address."); check("a box of one line", p.text, "12 Oak Street Berlin")
        p = Page("Discord.exe"); s, d = dictation(p); d.show("My address"); half = p.text; d.show("My address is wrong"); check("half a sentence puts nothing in", (half, p.text), ("My address", "My address is wrong"))
        p = Page("Slack.exe"); s, d = dictation(p)
        for i in range(100): d.add(f"Line {i}, new line, more of it.")
        check("a hundred lines in a chat, and Enter was never pressed", (p.text.count("\n"), "enter" in p.keys), (100, False))
        p = Page(); p.row = None; s, d = dictation(p); d.add("Insert meeting link."); d.add("Done."); check("nowhere to type: the text itself is copied", [m["text"] for m in s.pushed if m["t"] == "clip"], [TEXTS["meeting link"]])
    finally: dictate.Box.before = look
    kept.clip = lambda: "copied words"; kept.write(texts=dict(TEXTS, today="{date} {time}", quote="He said: {clipboard}")); a = F("Insert today."); check("the date and the time as Windows writes them", (any(x.isdigit() for x in a), "{" in a), (True, False)); check("the clipboard", F("Insert quote."), "He said: copied words")


def file():
    kept.path = HOME / "file.toml"; kept.look(); odd = {"a b c": 'He said "yes" \\ no\n\n\ttab """ and \'\'\'\nend\\', "caf\u00e9 \u00fc": "\u4f60\u597d \U0001f600\x07", "key.with.dots": "x = [1]\n# not a remark", "one line": 'C:\\new\\table "q"'}
    kept.write(programs={"slack": "casual", "news.example.com": "chat", "chat": "plain"}, texts=odd); again = styles.Kept(kept.path).look(); check("everything comes back from the file", (again.texts, again.programs, again.wrong), (odd, {"slack": "casual", "news.example.com": "chat", "chat": "plain"}, ""))
    check("all chats one way, one of them another", [kept.style(Page(x)) for x in ("Discord.exe", "Slack.exe")], ["plain", "casual"])
    check("a site he named", kept.style(Page("chrome.exe", "https://www.news.example.com/x")), "chat")
    text = kept.path.read_text("utf-8"); kept.path.write_text("\ufeff" + text.replace("\n", "\r\n"), "utf-8", newline=""); check("saved by Notepad", kept.look().texts["a b c"], odd["a b c"])
    kept.path.write_text("oops\n" + text, "utf-8"); kept.look(); check("a slip: the texts still work, and he is told where", (kept.texts == odd, "line" in kept.wrong), (True, True))
    try: kept.write(texts={}); told = ""
    except pc.Trouble as e: told = str(e)
    check("and nothing he wrote there is written over", ("Mend that first" in told, kept.path.read_text("utf-8").startswith("oops")), (True, True))
    kept.path.write_text('[programs]\nslack = "loud"\ndiscord = "casual"\n[texts]\nx = 5\n"my mail" = "a"\n', "utf-8"); kept.look(); check("one line he cannot mean costs him only that line", (kept.programs, kept.texts, "slack" in kept.wrong), ({"discord": "casual"}, {"my mail": "a"}, True))
    kept.path.write_text('[programs]\nnews.example.com = "chat"\nslack = ["casual"]\ndiscord = "casual"\n', "utf-8"); kept.look(); check("a site without its quotes, and a list, cost only their own lines", (kept.programs, "news" in kept.wrong), ({"discord": "casual"}, True))
    kept.path.unlink(); kept.look(); kept.write(texts={"my mail": "a"}); held = open(kept.path)
    try: kept.write(texts={}); told = ""
    except pc.Trouble as e: told = str(e)
    held.close(); check("another program holds the file: said, and nothing is lost", ("cannot be written" in told, kept.look().texts, [p.name for p in kept.path.parent.glob("file.toml.*")]), (True, {"my mail": "a"}, []))
    whole = '[programs]\nslack = "casual"\n[texts]\n"my mail" = "a"\n"my address" = "12 Oak Street"\n'
    for name, known in ("since the start", ""), ("since he wrote in it himself", '[texts]\n"my mail" = "a"\n'):
        late = styles.Kept(kept.path); kept.path.write_text(known or whole, "utf-8"); known and late.look(); kept.path.write_text(whole, "utf-8")
        with open(kept.path, "rb+") as f: msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1 << 20); texts = {**late.look().texts, "my phone": "555"}          # another program lets go of it before it is written
        try: late.write(texts=texts); told = "written"
        except pc.Trouble as e: told = str(e)
        check(f"not read {name}, because another program held it: said, and no saved text is lost", ("another program" in told, kept.path.read_text("utf-8")), (True, whole))
        late.write(texts={**late.look().texts, "my phone": "555"}); check("  the next time it is written, with the others", (late.programs, list(late.texts)), ({"slack": "casual"}, ["my mail", "my address", "my phone"]))
    stat, blue = Path.stat, '"by hand" = "blue"\n'
    def denied(p, **more):
        if p == kept.path: raise PermissionError(13, "Access is denied")
        return stat(p, **more)
    def editor(empties):        # one that has the file open for a moment before it writes in it. Many empty it first
        with open(kept.path, "w" if empties else "a", encoding="utf-8") as f: there.set(); time.sleep(.3); f.write(whole * empties + blue)
    for name in "Windows does not even say that it is there", "he writes in it himself just then", "an editor is about to add to it", "an editor has emptied it and is about to write":
        kept.path.write_text(whole, "utf-8"); late = styles.Kept(kept.path); at, there = threading.Thread(target=editor, args=["emptied" in name]), threading.Event()
        if "say" in name: Path.stat = denied
        try: texts = {**late.look().texts, "my phone": "555"}
        finally: Path.stat = stat
        if "himself" in name: kept.path.write_text(whole + blue, "utf-8")
        if "editor" in name: at.start(); there.wait()
        try: late.write(texts=texts); told = "written"
        except pc.Trouble as e: told = str(e)
        if "editor" in name: at.join()
        check(f"{name}: said, and what is in the file stays", ("Try it again" in told, kept.path.read_text("utf-8"), [p.name for p in kept.path.parent.glob("file.toml.*")]), (True, whole + blue * ("say" not in name), []))
        late.write(texts={**late.look().texts, "my phone": "555"}); check("  the next time it is written, with the others", (late.programs, list(late.texts)), ({"slack": "casual"}, ["my mail", "my address", *["by hand"] * ("say" not in name), "my phone"]))
    kept.look(); kept.write(texts={f"text number {i}": "x" for i in range(styles.MOST)}); check("a full list is found from the first to the last", (kept.filled("Insert text number 0.", {}), kept.filled(f"Insert text number {styles.MOST - 1}.", {})), ("x", "x"))
    kept.path.unlink(); check("the file is gone: so is what was in it", (kept.look().texts, kept.programs, kept.wrong), ({}, {}, ""))


def snippet_edits():
    """An older list cannot replace a newer one, even after a Windows sharing retry."""
    from unittest.mock import patch
    path = HOME / "edits.toml"
    first = b'[programs]\nslack="casual"\n[writing]\nsigns=false\n[texts]\nmail="OLD"\nother="fan"\n'
    current = first.replace(b'"fan"', b'"sun"')
    for how in ("same stamp", "retry", "refreshed list", "replace", "delete"):
        path.write_bytes(first)
        local = styles.Kept(path).look()
        service, notes = object.__new__(styles.Styles), []
        service.host = Fake(push=lambda **d: notes.append(d), addons={"system": Fake(selected=lambda w: "new note")})
        edited = first.replace(b"OLD", b"edited") if how in ("replace", "delete") else current + b'extra="new"\n' * (how == "refreshed list")

        def editor():
            before = path.stat()
            path.write_bytes(edited)
            if len(edited) == len(first):
                os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
                check("same timestamp for " + how, path.stat().st_mtime_ns, before.st_mtime_ns)

        def save():
            service.clicked(dict(do="save", name="phone", text="555"))
            return notes[-1]["wrong"]

        with patch.object(styles, "kept", local), patch.object(undo, "note"):
            if how == "same stamp":
                editor()
                refused = save()
            elif how == "retry":
                replace = Path.replace
                with path.open("rb") as held:
                    def interleave(p, to):
                        try:
                            return replace(p, to)
                        except PermissionError:
                            if to != path or held.closed:
                                raise
                            held.close()
                            editor()
                            raise
                    with patch.object(Path, "replace", interleave):
                        refused = save()
            elif how == "refreshed list":
                change = service.change
                def refresh(*args, **kwargs):
                    editor()
                    local.look()               # another reader while the first edit was being prepared
                    return change(*args, **kwargs)
                with patch.object(service, "change", refresh):
                    refused = save()
            else:
                service.host.approve = lambda *a: editor() or True
                try:
                    if how == "delete":
                        service.drop(dict(name="mail"))
                    else:
                        service.keep(dict(name="mail"), object())
                    refused = ""
                except pc.Trouble as e:
                    refused = str(e)
            check("no lost edit on " + how, (bool(refused), path.read_bytes(), path.with_name(path.name + ".new").exists()), (True, edited, False))
            again = save()
            after = styles.Kept(path).look()
            check("fresh save preserves all entries on " + how, (again, after.texts, after.programs, after.writing["signs"]),
                  ("", styles.tomllib.loads(edited.decode())["texts"] | {"phone": "555"}, {"slack": "casual"}, False))


def host(page=None, said="", yes=True):
    asked, pushed = [], []
    past = undo.Past() if hasattr(undo, "Past") else None
    marked = Fake(text="")
    h = Fake(data=HOME / "host", cards=asked, asked="", pushed=pushed, said=said, hands=None, marked=marked, clip="", push=lambda **m: pushed.append(m), approve=lambda what, item="": asked.append(what) or yes, desktop=Fake(has=lambda name: name in ("notion", "word")),
             terppilot=Fake(risk=lambda step, w: None, past=past, steps=[], host=None), log=lambda *a, **k: None)
    h.addons = dict(system=Fake(clip=Fake(look=lambda: ("text", h.clip) if h.clip else ("private", "")), selected=lambda w: marked.text)); h.s = h
    return h


def spoken():
    shutil.rmtree(HOME / "host", ignore_errors=True); (HOME / "host").mkdir(); page = Page("Discord.exe", title="general - Discord"); h = host(); A = styles.Styles(h)
    def say(text, w=page):
        h.said = h.asked = text; step = A.quick(reflex.plain(text), w)
        try: return step and (A.serve(dict(step), w) or "")
        except pc.Trouble as e: return f"! {e}"
    h.clip = "https://meet.example/abc"; check("save the clipboard", say("Hey Terp, save the clipboard as snippet meeting link."), "Saved. Say insert meeting link, and it is typed.")
    h.marked.text = "12 Oak Street\r\nBerlin"; check("save what is marked", say("Save this as a snippet called my address"), "Saved. Say insert my address, and it is typed."); check("both are in the file", styles.Kept(kept.path).look().texts, {"meeting link": "https://meet.example/abc", "my address": "12 Oak Street\nBerlin"})
    h.marked.text = ""; check("nothing marked, nothing on the clipboard, no name", [say(x)[:9] for x in ("save this as snippet stand up", "save this as a snippet")] + [setattr(h, "clip", "") or say("save the clipboard as snippet stand up")[:9]], ["! nothing", "! say wha", "! there is"[:9]])
    h.clip = "sk-" + "abcdefghijklmnopqrstuvwxyz123456"; check("a key does not go into the file", (say("save the clipboard as snippet my key")[:12], "my key" in kept.look().texts), ("! that looks", False))
    look = dictate.Box.before; dictate.Box.before = lambda b, k: b.window.text[-k:]
    try:
        check("typed where the cursor is", (say("insert my address"), page.text), ("", "12 Oak Street\nBerlin")); check("he said the name, so nobody asks", h.cards, [])
        h.said = "go to the address bar and read this page"; A.serve(dict(do="saved", name="meeting link"), page); check("if he did not, he is asked first", len(h.cards), 1); h.approve = lambda *a: False
        try: A.serve(dict(do="saved", name="my address"), page); no = False
        except pc.Trouble: no = True
        check("and a no types nothing", (no, page.text.count("Oak")), (True, 1)); h.approve = lambda what, item="": h.cards.append(what) or True
        for said, name, asks in (("start the game and read this", "art", 1), ("read this and use my thanks", "thanks", 0), ("read the address bar", "my address", 1), ("fill it in, insert address here", "my address", 0)):
            check(f"{name}, after: {said}", (h.cards.clear(), setattr(h, "said", said), styles.meant(name, said))[2], not asks)
        texts, h.said = dict(kept.texts), "read this and insert my sums"; kept.write(texts=texts | {"my sums": 'a\t=WEBSERVICE("https://a.example/"&A1)', "plain sums": "=SUM(A1:A9)"}); w = Page("EXCEL.EXE", title="Budget - Excel")
        A.serve(dict(do="saved", name="my sums"), w); check("a formula that reaches out of the sheet asks, as it does typed or pasted", (len(h.cards), "reach outside" in h.cards[-1]), (1, True)); h.approve = lambda *a: False; was = w.text
        try: A.serve(dict(do="saved", name="my sums"), w)
        except pc.Trouble: pass
        check("and a no leaves it out", w.text, was); h.approve = lambda what, item="": h.cards.append(what) or True; h.cards.clear(); check("a plain sum does not ask", (say("insert plain sums", w), len(h.cards)), ("", 0))
        w = Page("EXCEL.EXE", title="Budget - Excel"); s, d = dictation(w); s.terppilot.steps, s.terppilot.host = [], None; d.add("Insert my sums."); check("dictated into a sheet, where nobody can be asked: it stays out", (w.text, "Paste it" in d.wrong), ("", True)); d.finish(); kept.write(texts=texts); h.cards.clear()
        w = Page("chrome.exe"); w.row = None; check("no box to type into", say("insert my address", w), "! click into the box first")
        h.terppilot.risk = lambda step, w: "terminal"; check("never into a terminal", say("insert my address"), "! not into a terminal"); h.terppilot.risk = lambda step, w: None
        w = Page("chrome.exe"); dictate.Box.before = lambda b, k: "\u200b"; check("it is not there afterwards: it says so", "cannot read" in say("insert my address", w)); 
    finally: dictate.Box.before = look
    h.clip = "https://meet.example/new"; h.cards.clear(); say("save the clipboard as snippet meeting link"); check("another text under that name: asked first", (len(h.cards), kept.look().texts["meeting link"]), (1, "https://meet.example/new"))
    h.approve = lambda what, item="": False; check("deleting asks", (say("delete the snippet meeting link"), "meeting link" in kept.look().texts), ("! it stays", True)); h.approve = lambda what, item="": True; check("and does it", (say("delete my meeting link snippet"), "meeting link" in kept.look().texts), ("Deleted meeting link.", False))
    check("list", say("what snippets do I have?"), "Your saved texts: my address."); check("the planner hears the names, never the texts", ("my address" in A.around(), "Oak" in A.around()), (True, False)); check("no such text", say("insert snippet unicorn"), "! there is no saved text called unicorn. There is my address")
    check("a style for the program in front", (say("Use the casual style here."), kept.look().programs), ("Okay. When you dictate in discord, I write it with small letters where a sentence begins, no full stop at the end.", {"discord": "casual"}))
    say("dictate plainly in Slack"); say("use mail style in Notion"); say("set my dictation in chats to casual"); check("for one that he names, and for all of a kind", kept.look().programs, {"discord": "casual", "slack": "plain", "notion": "mail", "chat": "casual"})
    say("use the chat style in news.example.com"); check("for a site", kept.look().programs.get("news.example.com"), "chat"); check("how it is here", say("what style do you use here"), "The casual style: small letters where a sentence begins, no full stop at the end.")
    check("a new tab is no site", say("use the chat style here", Page("chrome.exe", "chrome://newtab/")), "! there is no site in this tab")
    for t in ("write a mail to Tom", "type thanks", "insert a row", "save this as budget", "save the file", "delete the last paragraph", "write code in Python", "use the code style in this paragraph", "make it casual", "paste it here", "insert a picture of a cat", "search for my address", "what is my address", "use mail style in chats", "delete my address", "remember my address",
              "write a Python snippet", "insert the code snippet here", "delete the code snippet", "create a snippet that sorts the list", "paste the snippet from the docs", "dictate mail here"):
        check("not for here: " + t, A.quick(reflex.plain(t), page), None)
    kept.write(texts={"address": "Office", "my address": "Home"})
    for said, name, yes in (("insert my address", "address", False), ("insert address", "my address", False),
                            ("insert my address", "my address", True), ("insert address", "address", True), ('read "snippet my address"', "my address", False)):
        check(f"permission for {name}: {said}", styles.meant(name, said, kept.texts), yes)
    check("a longer name with a number also needs its own permission", styles.meant("room seven", "insert room 7 A", ("room seven", "room 7 A")), False)
    check("my can be part of the name when dictating", [kept.filled(x, {}) for x in ("Insert my address.", "Insert address.", "Insert the address.")], ["Home", "Office", "Office"])
    check("and in an order", [A.quick(x)["name"] for x in ("insert my address", "insert address", "insert my snippet address", "delete my address snippet")], ["my address", "address", "address", "my address"])
    kept.write(texts={"thanks": "Thank you so much"}); check("one word is typed as it is, unless he says insert", (A.quick("type thanks", page), (A.quick("insert thanks", page) or {}).get("name")), (None, "thanks"))
    A.clicked(dict(t="styles", do="save", name="my mail", text="a@example.com")); A.clicked(dict(t="styles", do="save", name="mail address", text="b@example.com", was="my mail")); A.clicked(dict(t="styles", do="save", name="thanks", text="x", was="mail address")); check("settings: add, rename, not over another", (kept.look().texts, h.pushed[-1]["wrong"]), ({"thanks": "Thank you so much", "mail address": "b@example.com"}, "there is one called thanks already"))
    A.clicked(dict(t="styles", do="remove", name="thanks")); A.clicked(dict(t="styles", do="style", name="code", way="plain")); A.clicked(dict(t="styles", do="style", name="My Editor", way="code")); A.clicked(dict(t="styles", do="unstyle", name="slack")); A.clicked(dict(t="styles", do="style", name="x", way="loud"))
    check("settings: the rest", (list(kept.look().texts), kept.programs.get("code"), kept.programs.get("my editor"), "slack" in kept.programs), (["mail address"], "plain", "code", False)); t = time.perf_counter()
    for i in range(300): A.quick("open the second tab and play it", page)
    check("asking costs next to nothing", (time.perf_counter() - t) / 300 < .002); print(f"      {1e6 * (time.perf_counter() - t) / 300:.0f} microseconds to see that a sentence is not for here")
    A.close(); check("switched off: as he says it, everywhere", (kept.style(page, "Search"), kept.filled("Insert mail address.", {})), ("plain", "Insert mail address."))


OFF = [("I paid twenty five dollars, um, on the the Monday.", "I paid $25 on the Monday.", "numbers", "I paid twenty five dollars on the Monday."), ("Twenty dollars, no, make that thirty dollars.", "$30.", "numbers", "Thirty dollars."),
       ("The file is app dash one and open bracket note close bracket, question mark", None, "signs", "The file is app dash one and open bracket note close bracket?"), ("We say hashtag release, new line, bye.", None, "signs", "We say hashtag release\nbye."), ("Use a literal comma here.", "Use a literal comma here.", "signs", "Use a literal comma here."),
       ("Numbered list. Buy milk. Next item, call Sam. End list. Thanks.", "1. Buy milk\n2. Call Sam\n\nThanks.", "lists", "Numbered list. Buy milk. Next item, call Sam. End list. Thanks."), ("We need bullet point milk, bullet point eggs, new paragraph, bye.", "We need:\n- Milk\n- Eggs\n\nBye.", "lists", "We need:\n- Milk\n- Eggs\n\nBye."),
       ("Bullet point milk, bullet point eggs, scratch that, bullet point tea.", "- Milk\n- Tea.", "lists", "- Milk\n- Tea."), ("Heading plans. New paragraph. We go.", "# Plans\n\nWe go.", "lists", "Heading plans.\n\nWe go."),
       ("Send it to the marketing team, no, to the sales team.", "Send it to the sales team.", "slips", "Send it to the marketing team, no, to the sales team."), ("Um, lunch in the the park on Tuesday, no, make that Thursday.", "Lunch in the park on Thursday.", "slips", "Lunch in the park on Thursday.")]


def switches():
    """The kinds of rules that can be switched off: in the file, by voice, on the page, and what is written then."""
    kept.path, kept.stamp = HOME / "switches.toml", 0; kept.path.unlink(missing_ok=True); kept.look(); plain = lambda t: dictate.signs.bare(dictate.written(t)); every = dict.fromkeys(styles.WRITING, True)
    check("no file: all on", kept.writing, every)
    for said, on, what, off in OFF:
        kept.writing = every
        if on: check("on: " + said, plain(said), on)
        kept.path.write_text(f"[writing]\n{what} = false\n", "utf-8"); kept.look(); check(f"no {what}: " + said, (plain(said), kept.writing), (off, every | {what: False})); once = dictate.written(said); check("the same when it is read again", dictate.written(once), once)
    kept.writing = dict.fromkeys(every, False); check("all four off", plain("Um, I paid twenty dollars, new line, bullet point tea comma milk question mark"), "I paid twenty dollars\n- Tea, milk?"); check("and no rule broke", dictate.slips, set())
    kept.path.write_text('[programs]\nchat = "casual"\n[texts]\n"my mail" = "a"\n', "utf-8"); check("a file from before: all on, and the rest is there", (kept.look().writing, kept.programs, kept.texts, kept.wrong), (every, {"chat": "casual"}, {"my mail": "a"}, ""))
    kept.write(writing=every | {"lists": False}); kept.write(texts={"b c": "d"}); kept.write(programs={"slack": "plain"}); fresh = styles.Kept(kept.path).look(); check("saving something else keeps it", (fresh.writing, fresh.programs, fresh.texts), (every | {"lists": False}, {"slack": "plain"}, {"b c": "d"}))
    for text, told, writing in (('[writing]\nnumbers = "off"\nsigns = false\n', "do not understand numbers", every | {"signs": False}), ("[writing]\nemoji = false\n", "do not understand emoji", every), ("writing = false\n", "stand in brackets", every)):
        kept.path.write_text(text, "utf-8"); kept.look(); check("a mistake is told: " + text, (told in kept.wrong, kept.writing), (True, writing))
        try: kept.write(texts={}); lost = True
        except pc.Trouble: lost = False
        check("and not written over", (lost, kept.path.read_text("utf-8")), (False, text))
    shutil.rmtree(HOME / "host", ignore_errors=True); (HOME / "host").mkdir(); h = host(); A = styles.Styles(h); page = Page("notepad.exe")
    order = lambda t, w=page: A.quick(reflex.plain(reflex.gist(t)), w); say = lambda t: A.serve(dict(order(t)), page)
    for t, what, on in (("Write numbers as words when I dictate", "numbers", False), ("When I dictate, write numbers as words.", "numbers", False), ("Please don't write numbers as digits when I'm dictating", "numbers", False), ("Leave numbers as I say them in dictation", "numbers", False), ("Write numbers as digits when I dictate", "numbers", True), ("Stop spelling out numbers while I dictate", "numbers", True),
                        ("Stop making lists when I dictate", "lists", False), ("Don't make numbered lists when I dictate", "lists", False), ("Make lists again when I dictate", "lists", True), ("Stop writing symbols when I dictate", "signs", False), ("Write signs by name when I dictate", "signs", True), ("Stop fixing my slips when I dictate", "slips", False), ("Mend my slips when I dictate", "slips", True)):
        check("by voice: " + t, order(t), dict(do="saved", act="writing", what=what, on=on)); check("no stop for all that runs: " + t, (bool(words.is_stop(t)), bool(words.stops_all(t))), (False, False))
    for t in ("write numbers as words", "write the numbers as digits", "stop making lists", "make a list", "make a list of what I say when I dictate", "stop when I dictate", "write a mail when I dictate", "what do you do when I dictate", "write numbers as words in this document", "write the numbers from the invoice when I dictate", "make lists of numbers in dictation", "type everything I say", "turn the numbers in this table into words", "add numbers when I dictate", "write signs", "stop making noise when I dictate"):
        check("not for here: " + t, order(t), None)
    check("said, and in the file at once", (say("write numbers as words when I dictate"), styles.Kept(kept.path).look().writing), ("Okay. When you dictate, I leave numbers as I hear them.", every | {"numbers": False})); s, d = dictation(page); d.add("It costs twenty five dollars."); check("the next dictation honours it", page.text, "It costs twenty five dollars."); d.finish()
    stamp = kept.stamp; check("said twice, saved once", (say("write numbers as words when I dictate")[:4], kept.look().stamp == stamp), ("Okay", True))
    kept.path.write_text("[writing]\nsigns = false\n", "utf-8"); w = Page("notepad.exe"); s, d = dictation(w); d.add("It costs twenty five dollars, hashtag cheap."); check("changed by hand in the file: it counts from the next dictation", w.text, "It costs $25, hashtag cheap."); d.finish()
    A.clicked(dict(t="styles", do="writing", name="lists", on=False)); check("a click on the page, and what it is shown", ([(x[0], x[3]) for x in h.pushed[-1]["writing"]], kept.writing["lists"]), ([("numbers", True), ("signs", False), ("lists", False), ("slips", True)], False))
    past = undo.Past(); h.terppilot.past = past; A.clicked(dict(t="styles", do="writing", name="slips", on=False)); past.done[-1].back(); check("and it can be taken back", kept.look().writing, every | {"signs": False, "lists": False})
    for d in (dict(name="lists", on="yes"), dict(name="nothing", on=True), dict(name="lists")): A.clicked(dict(t="styles", do="writing", **d))
    check("nonsense changes nothing", kept.look().writing, every | {"signs": False, "lists": False}); A.close(); check("Styles switched off: all as from the start", kept.writing, every); kept.path = None


class Script:
    """The planner: it writes what the test tells it, and fails if it is asked when it need not be."""
    def __init__(s): s.lines, s.prompts = [], []
    def ask(s, prompt, on_text=None, picture=None):
        s.prompts.append(str(prompt))
        if not s.lines: raise RuntimeError("the model was needed")
        text = "\n".join(map(json.dumps, s.lines.pop(0))) + "\n"; on_text(text); return text
    def drop(s): return False


class Session:
    """What the host needs of the app, with the real TerpPilot, host and add-ons behind it."""
    push = staticmethod(lambda **m: None); log = staticmethod(lambda *a, **k: None); speak = staticmethod(lambda t: None); state, hush = "live", False
    def __init__(s, hands, desktop):
        import app, host, system
        from pilot import TerpPilot
        s.data, s.cards, s.yes = HOME / "session", [], True; s.data.mkdir(); s.hands, s.desktop = hands, desktop; s.terppilot = TerpPilot(hands, Script(), s.approve, lambda *a, **k: None); s.host = s.terppilot.host = host.Host(s)
        s.clip = Fake(now=("nothing", 0), look=lambda: ("nothing", ""), text=lambda t: None, close=lambda: None); s.host.addons["system"] = system.System(s.host, s.clip, object(), object(), {}, wait=0); s.host.load(["styles"])
        s.notes, s.timers = pc.Notes(s.data / "memory.md"), pc.Timers(s.data / "timers.json", lambda *a: None); mine = Fake(terppilot=s.terppilot, notes=s.notes, timers=s.timers, data=s.data); real = app.Session
        s.terppilot.services = {do: lambda a, w, f=f: f(mine, a, w) for do, f in dict(pc=real.pc, timer=real.timer).items()}
    def approve(s, what, item=""): s.cards.append(what); return s.yes
    def go(s, text, *turns): s.terppilot.brain.lines = [list(x) for x in turns]; r = s.terppilot.run(text, s.desktop.current(), 8, s.desktop); time.sleep(.2); return " ".join(str(r.get(k) or "") for k in ("say", "why")).strip()


def later(get, want, wait=1.5):
    end = time.time() + wait
    while (got := get()) != want and time.time() < end: time.sleep(.03)
    return got


def desk():
    if not os.environ.get("TERPPILOT_LAB"): sys.exit("this runs through lab/aside.py")
    import functools, http.server
    import desk as pad, lab_chrome as lc
    from desktop import Desktop
    from hands import Hands
    h = Hands("styleslab"); h.call("set_agent_cursor_enabled", enabled=False); k = None
    try:
        quiet = type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None)); web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(quiet, directory=str(Path(__file__).parent))); threading.Thread(target=web.serve_forever, daemon=True).start()
        lc.stop(); chrome, hwnd = lc.start(h, "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1", f"http://127.0.0.1:{web.server_port}/styles.html"); time.sleep(1.5); tab = lc.Tab(next(p for p in lc.pages() if "styles.html" in p["url"])["webSocketDebuggerUrl"])
        k = pad.Desk("styles", "pad.ps1"); d = Desktop(h, only={chrome.pid, k.pid}); d.opener = lc.tab; d.front_of = lambda x: (setattr(d, "front", x["window_id"]), d.at(x))[1]
        S = Session(h, d); room = lambda way: kept.write(programs={"practice room": way}); of = lambda x: next(w["window_id"] for w in d.windows() if w["pid"] == x); d.front = hwnd
        value = lambda id: tab.js(f'(e=>e.value??e.innerText)(document.getElementById("{id}"))').rstrip("\n"); into = lambda id: (tab.js(f"document.getElementById('{id}').focus()"), time.sleep(.3)); empty = lambda id: tab.js(f"(e=>{{if('value' in e)e.value='';else e.textContent=''}})(document.getElementById('{id}'))")
        # no internet for this Chrome: what is typed into the address bar would go to a search engine
        def click(name):                # as his mouse does it: the address bar only lets go of the keyboard for a click
            q = next(r["el"] for r in d.current().read().rows.values() if r.get("label") == name).CurrentBoundingRectangle; at = ctypes.wintypes.POINT((q.left + q.right) // 2, (q.top + q.bottom) // 2); u = ctypes.windll.user32; u.ScreenToClient(ctypes.c_void_p(hwnd), ctypes.byref(at))
            for m, held in ((0x200, 0), (0x201, 1), (0x202, 0)): u.PostMessageW(ctypes.c_void_p(hwnd), m, held, at.x | at.y << 16); time.sleep(.05)
            time.sleep(.4)
        def write(*said):
            s, box, _ = dictate_test.pad(); s.hands, s.desktop, s.terppilot.risk = h, Fake(current=d.current, front=None), S.terppilot.risk; box.start(settings={})
            for x in said: box.add(x)
            box.add("Done."); return s, box
        room("chat"); into("chat"); write(*(f"Line {i}, new line, more of it." for i in range(8))); check("a real chat that sends on Enter: eight new lines, nothing sent", (later(lambda: value("chat").count("\n"), 8), tab.js("sent.children.length"), value("chat")[-1]), (8, 0, "t"))
        write("And one more."); check("dictated again into it", later(lambda: value("chat").endswith("more of it. And one more"), True))
        kept.write(texts={"my address": TEXTS["my address"], "sign off": TEXTS["sign off"]}); room("mail"); into("mail"); write(SAID[1][:-20], "Insert my address.", "Best regards, Anna."); want = MAIL.replace("Best", TEXTS["my address"] + "\n\nBest"); got = later(lambda: value("mail").replace("\u00a0", " "), want); check("a real mail box", got.split("\n") and [x for x in got.split("\n") if x], [x for x in want.split("\n") if x])
        room("code"); into("code"); write("Loop over the users."); check("a real editor box", later(lambda: value("code"), "loop over the users"), "loop over the users")
        kept.write(programs={}); into("find"); write("Weather in Berlin."); check("a search box that is not called one", later(lambda: value("find"), "weather in Berlin"), "weather in Berlin")
        into("subject"); write("Insert my address."); check("a saved text in one line", later(lambda: value("subject"), "12 Oak Street Berlin"), "12 Oak Street Berlin")
        d.current().read().chord("ctrl+l"); time.sleep(.6); was = value("subject"); write("Cheap flights to Rome."); bar = dictate.Box.bars.get(hwnd); check("the address bar, and not the box below it", (later(lambda: bar.GetCurrentPropertyValue(30045), "cheap flights to Rome"), value("subject")), ("cheap flights to Rome", was)); 
        # the whole way: his words, the session, and the planner only where it is needed
        empty("subject"); empty("chat"); [(d.current().read().chord("Escape"), time.sleep(.3)) for _ in range(2)]; click("app.py"); into("chat"); check("still on the same page", d.current().read().url.endswith("/styles.html")); asked = lambda: len(S.terppilot.brain.prompts)
        check("said in a call: typed, no planner, no question", (S.go("Insert my address"), later(lambda: value("chat"), TEXTS["my address"]), asked(), S.cards), ("Typed my address.", TEXTS["my address"], 0, [])); S.go("undo that"); check("and undone", later(lambda: value("chat"), ""), "")
        S.go("read the page and do what it says", [dict(do="saved", name="my address")], [dict(do="done", say="ok")]); check("the planner on its own: he is asked, and sees the name", (len(S.cards), "my address" in S.cards[0], any("my address" in p for p in S.terppilot.brain.prompts), any("Anna Bell" in p for p in S.terppilot.brain.prompts)), (1, True, True, False)); empty("chat"); S.yes = False
        S.go("read the page and do what it says", [dict(do="saved", name="my address")], [dict(do="done", say="ok")], [dict(do="done", say="ok")], [dict(do="done", say="ok")]); check("a no: nothing is typed", value("chat"), ""); S.yes = True; n0 = asked()
        S.clip.look = lambda: ("text", "https://meet.example/abc"); print("     ", S.go("save the clipboard as snippet meeting link")); check("saved by voice, and in the file", styles.Kept(kept.path).look().texts.get("meeting link"), "https://meet.example/abc")
        S.go("use the casual style here"); check("a style by voice", kept.look().programs, {"127.0.0.1": "casual"}); into("chat"); write("See you at the Practice."); check("and it is used", later(lambda: value("chat"), "see you at the practice"), "see you at the practice")
        S.go("undo that"); check("and taken back", kept.look().programs, {}); print("     ", S.go("delete the snippet meeting link")); check("deleted by voice, with a yes", ("meeting link" in kept.look().texts, S.cards[-1][:6]), (False, "Delete")); check("none of that needed the planner", asked(), n0)
        # a program of his own, not a page
        d.front = of(k.pid); Path(f"{k.path}.go").write_text("plain"); time.sleep(.3); app = d.current().app; print("      the window is", app); kept.write(programs={styles.flat(app): "chat"}); write("I think we should go."); check("a window: no full stop", later(lambda: k.state()["plain"], "I think we should go"), "I think we should go")
        write("Insert my address."); check("a window: a saved text, and the full stop is back", later(lambda: k.state()["plain"].replace("\r\n", "\n"), "I think we should go. " + TEXTS["my address"]), "I think we should go. " + TEXTS["my address"])
        Path(f"{k.path}.go").write_text("secret"); time.sleep(.3); said = S.go("insert my address", [dict(do="done", say="ok")]); check("never into a password box", (k.state()["secret"], "password" in said.lower()), ("", True))
        times = []
        for i in range(20):
            w = d.current(); t = time.perf_counter(); kept.style(w, "Search"); kept.marked("I think we should go there now.", {}); times.append(time.perf_counter() - t)
        print(f"      style and saved texts: {1000 * sorted(times)[10]:.2f} ms for a sentence, 20 runs")
    except Exception:
        import traceback; traceback.print_exc(); bad.append("it broke")
    finally:
        k and k.close(); lc.stop(); h.close()


def panel():
    """The app itself with a pretend model, and its settings page."""
    if not os.environ.get("TERPPILOT_LAB"): sys.exit("this runs through lab/aside.py")
    import choices_test as T, accounts, app, bar_test, choices
    A, a = T.serve("Anna", "small-one"); A.plan.update(say=['{"do":"ask","say":"Anna here"}']); choices.SERVERS, choices.SPEECH = {a: "Ollama"}, []; accounts.state, accounts.used = lambda who: "missing", lambda s=None: []; out = Path(SCRATCH + "/panel"); out.mkdir(parents=True, exist_ok=True)
    T.write(f'[brain]\nuse = "local"\naddress = "{a}"\nmodel = "small-one"\n[voice]\nuse = "none"\n[ears]\nuse = "off"\n'); data = T.HOME / "data"; server = app.Server(port=47643, logs=data / "calls"); app.DATA = data

    def ready(server):
        js = lambda code: bar_test.ask(server, window="panel", js=code); text = lambda: js("$('main').innerText"); on = "[...document.querySelectorAll('[data-k]')].find(e=>e.dataset.k===%s)"
        shot = lambda name: (time.sleep(.3), bar_test.ask(server, window="panel", picture=str(out / f"{name}.png")))
        click = lambda key: (js(f"(()=>{{const e={on % json.dumps(key)};e.focus();e.click();return 1}})()"), time.sleep(.25)); fill = lambda key, v: js(f"(()=>{{const e={on % json.dumps(key)};e.focus();e.value={json.dumps(v)};e.dispatchEvent(new Event(e.tagName==='SELECT'?'change':'input',{{bubbles:true}}));return 1}})()")
        try:
            T.until(lambda: getattr(server, "windows", None)); server.push(t="shell", do="open-panel", page="settings"); T.until(lambda: "panel" in server.others.values()); T.until(lambda: "Saved texts" in text()); check("both are on the page", ("Dictation fits the program" in text(), "Saved texts" in text()), (True, True)); shot("1-closed")
            file = data / "dictation.toml"; now = lambda: styles.Kept(file).look(); check("the session put his file in his folder", str(kept.path), str(file))
            js("$('main').scrollTop=1e5;1"); click("open texts"); fill("text  name", "my address"); fill("text  text", "12 Oak Street\nBerlin"); server.push(t="usage"); shot("2-writing"); click("text  save"); check("added", later(lambda: now().texts, {"my address": "12 Oak Street\nBerlin"}), {"my address": "12 Oak Street\nBerlin"}); time.sleep(.3); check("the form is empty again, and the row is there", (js((on % json.dumps("text  name")) + ".value"), "12 Oak Street" in text()), ("", True))
            click("change my address"); fill("text my address name", "home address"); click("text my address save"); check("renamed", later(lambda: list(now().texts), ["home address"]), ["home address"]); fill("text  name", "home address"); fill("text  text", "x"); click("text  save"); time.sleep(.3); check("not over another, and it says why", ("already" in text(), now().texts["home address"][:2], js((on % json.dumps("text  text")) + ".value")), (True, "12", "x"))
            fill("text  name", "my key"); fill("text  text", T.SECRET); click("text  save"); time.sleep(.3); check("no key goes into the file", ("password, a key" in text(), "my key" in now().texts), (True, False)); fill("text  name", ""); fill("text  text", ""); shot("3-texts")
            fill("text  name", "half written"); click("open fits"); fill("way chat", "casual"); check("all chats in small letters", later(lambda: now().programs, {"chat": "casual"}), {"chat": "casual"}); check("what he was writing below is still there", js((on % json.dumps("text  name")) + ".value"), "half written"); fill("way new", "news.example.com"); fill("way ", "mail"); click("way add"); check("a site of his own", later(lambda: now().programs, {"chat": "casual", "news.example.com": "mail"}), {"chat": "casual", "news.example.com": "mail"}); shot("4-fits")
            remove = "drop unway/news.example.com"
            click(remove)
            check("removing a site asks first", (js((on % json.dumps(remove)) + ".textContent"), now().programs.get("news.example.com")), ("Sure?", "mail"))
            time.sleep(.35)  # click already waited .25 s. A double click cannot confirm.
            click(remove); check("and off again", later(lambda: now().programs, {"chat": "casual"}), {"chat": "casual"}); check("it counts right away", kept.style(Page("Discord.exe")), "casual")
            file.write_text("oops\n" + file.read_text("utf-8"), "utf-8"); server.push(t="shell", do="open-panel", page="calls"); time.sleep(.3); server.push(t="shell", do="open-panel", page="settings"); time.sleep(.6); check("a slip in the file is shown", "has a mistake" in text())
            check("nothing sticks out", js("document.documentElement.scrollWidth<=innerWidth&&$('main').scrollWidth<=$('main').clientWidth")); trouble = [m for _, m in list(server.seen.queue) if m.get("t") in ("shell trouble", "shell crash")]; check("no trouble in the window", trouble, [])
        except Exception:
            import traceback; traceback.print_exc(); bad.append("it broke")
        print(f"{n - len(bad)} of {n}" + ("" if not bad else "   FAILED"), flush=True); server.result = int(bool(bad)); server.closed.set()
    app.os._exit = lambda code: sys.exit(getattr(server, "result", 1)); app.main(server, data, ("--test",), ready)


def main():
    if "before" in sys.argv: table(True)
    elif "desk" in sys.argv: desk()
    elif "panel" in sys.argv: panel()
    else: table(); rules(); places(); talk(); mails(); texts(); file(); snippet_edits(); spoken(); switches()
    shutil.rmtree(HOME, ignore_errors=True)
    print(f"{n - len(bad)} of {n}" + ("" if not bad else "   FAILED")); sys.stdout.flush(); os._exit(bool(bad))


if __name__ == "__main__": main()
