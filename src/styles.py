"""Dictation that fits the program, and saved texts that a short phrase puts in.

In a chat the last full stop is left out, a mail gets its greeting and its closing on lines of their own, a search box and a code editor get no capital and
no full stop he did not ask for. "Insert my address" puts in the text he saved under that name. All of it is one small file, data/dictation.toml:

  Kept       that file, read again whenever it has changed
  shape()    what he said, as it is written in that kind of place. Rules only: no word is added, and none is lost. Boxes of a form are in formboxes.py
  Styles     what he can say and click about it
"""
import _winapi
import hashlib
import re
import threading
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit

import tomllib

import formboxes
import pilot
import pc
import privacy
import reflex
import tongue
import undo
import words
from native import c, k
from pc import Trouble

KINDS = dict(plain="as you say it", chat="no full stop at the end", casual="small letters where a sentence begins, no full stop at the end", mail="the greeting and the closing on lines of their own",
             search="no capital and no full stop", code="no capital at the start, no full stop at the end",
             cell="a number in digits, no full stop at the end", field="an address, a number, a date or a title in the way its box is called")
GROUPS = dict(chat=("Chats", ("plain", "chat", "casual")), mail=("Mail", ("plain", "mail")), search=("Search boxes", ("plain", "search")), code=("Code editors", ("plain", "code")), cell=("Spreadsheets", ("plain", "cell")), field=("Boxes of a form, by their names", ("plain", "field")))
# Whole sentences, as he says them, unless he wants another way. Two words each, because one could be a program that somebody has in the file already.
WHOLE = {"social posts": "Social posts", "ai chats": "Chats with an AI", "documents and notes": "Documents and notes", "work tools": "Issues, code review, calendars, customers"}
GROUPS |= {name: (title, ("plain", "chat", "casual")) for name, title in WHOLE.items()}
flat = lambda name: " ".join(re.sub(r"[-_.\s]+", " ", re.sub(r"(?i)\.exe$", "", str(name or ""))).casefold().split())        # "ms-teams.exe" is "ms teams", and Notepad++ is not Notepad
# What is known from the start: what he calls it, then its programs and sites.
KNOWN = [(kind, name, {x if "." in x else flat(x) for x in also.split(", ")}) for kind, lines in dict(
    chat="""discord: discord, discordptb, discordcanary, discord.com
            slack: slack, slack.com
            teams: teams, ms teams, msteams, teams.microsoft.com, teams.live.com, teams.cloud.microsoft
            whatsapp: whatsapp, whatsapp root, web.whatsapp.com
            telegram: telegram, web.telegram.org
            signal: signal
            messenger: messenger, messenger.com
            google chat: chat.google.com
            element: element, app.element.io
            zulip: zulip, zulipchat.com
            mattermost: mattermost
            messenger: facebook.com/messages
            instagram messages: instagram.com/direct
            x messages: x.com/messages, x.com/i/chat, twitter.com/messages
            linkedin messages: linkedin.com/messaging
            reddit chat: chat.reddit.com, reddit.com/chat
            google messages: messages.google.com
            webex: ciscocollabhost, web.webex.com
            wechat: wechat, weixin
            viber: viber
            line: line
            kakaotalk: kakaotalk
            beeper: beeper
            rocket chat: rocket chat, open.rocket.chat
            groupme: web.groupme.com
            irccloud: irccloud.com""",
    mail="""outlook: outlook, olk, hxoutlook, outlook.live.com, outlook.office.com, outlook.office365.com, outlook.cloud.microsoft
            gmail: mail.google.com
            thunderbird: thunderbird, betterbird
            proton mail: proton mail, mail.proton.me
            yahoo mail: mail.yahoo.com
            fastmail: app.fastmail.com
            mailspring: mailspring
            icloud mail: icloud.com/mail
            zoho mail: mail.zoho.com, mail.zoho.eu
            aol mail: mail.aol.com
            tuta: app.tuta.com, mail.tutanota.com
            hey: hey, app.hey.com
            superhuman: mail.superhuman.com
            em client: mailclient
            mailbird: mailbird
            spark: spark desktop""",
    code="""vs code: code, code insiders, vscodium, vscode.dev, github.dev, visual studio code
            cursor: cursor
            windsurf: windsurf
            visual studio: devenv
            sublime text: sublime_text
            notepad++: notepad++
            zed: zed
            jetbrains: idea64, pycharm64, webstorm64, phpstorm64, rider64, clion64, goland64, rustrover64
            android studio: studio64
            jetbrains data: datagrip64, dataspell64, rubymine64
            positron: positron
            rstudio: rstudio
            neovide: neovide""",
    cell="""excel: excel, excel.cloud.microsoft
            google sheets: docs.google.com/spreadsheets
            libreoffice calc: libreoffice calc""",
    **{"social posts": """x: x, x.com, twitter.com
            bluesky: bsky.app
            mastodon: mastodon.social
            threads: threads.com, threads.net
            linkedin: linkedin, linkedin.com
            facebook: facebook, facebook.com
            instagram: instagram, instagram.com
            reddit: reddit.com
            tumblr: tumblr.com
            youtube: youtube.com
            hacker news: news.ycombinator.com""",
       "ai chats": """claude: claude, claude.ai
            chatgpt: chatgpt, chatgpt.com, chat.openai.com
            gemini: gemini.google.com
            copilot: copilot, copilot.microsoft.com, m365.cloud.microsoft
            perplexity: perplexity, perplexity.ai
            grok: grok.com, x.com/i/grok
            deepseek: chat.deepseek.com
            mistral: chat.mistral.ai
            poe: poe, poe.com
            meta ai: meta.ai
            hugging face chat: huggingface.co/chat
            ai studio: aistudio.google.com
            notebooklm: notebooklm.google.com
            lm studio: lm studio""",
       "documents and notes": """word: winword, word.cloud.microsoft
            powerpoint: powerpnt, powerpoint.cloud.microsoft
            google docs: docs.google.com/document
            google slides: docs.google.com/presentation
            libreoffice writer: libreoffice writer
            onenote: onenote, onenote.com, onenote.cloud.microsoft
            notion: notion, notion.so, app.notion.com
            obsidian: obsidian
            evernote: evernote, evernote.com
            google keep: keep.google.com
            joplin: joplin
            logseq: logseq
            typora: typora
            zettlr: zettlr
            simplenote: simplenote, app.simplenote.com
            dropbox paper: paper.dropbox.com
            coda: coda.io
            workflowy: workflowy.com
            confluence: atlassian.net/wiki""",
       "work tools": """github: github.com
            github desktop: githubdesktop
            gitlab: gitlab.com
            bitbucket: bitbucket.org
            jira: atlassian.net
            linear: linear, linear.app
            trello: trello, trello.com
            asana: asana, app.asana.com
            clickup: clickup, app.clickup.com
            monday.com: monday.com
            shortcut: app.shortcut.com
            azure devops: dev.azure.com, visualstudio.com
            stack overflow: stackoverflow.com
            google calendar: calendar.google.com
            notion calendar: calendar.notion.so
            hubspot: app.hubspot.com
            salesforce: lightning.force.com, my.salesforce.com
            pipedrive: pipedrive.com
            zendesk: zendesk.com
            intercom: app.intercom.com
            freshdesk: freshdesk.com
            help scout: secure.helpscout.net
            front: app.frontapp.com"""}).items() for name, also in (line.strip().split(": ") for line in lines.splitlines())]
SITES = [(a, i) for i, x in enumerate(KNOWN) for a in x[2] if "." in a]
ONE_LINE = {"search", "cell"}               # a new line in a cell is the next cell
# What dictation does with the words themselves, each with a switch: its title and an example, as the settings page shows them.
WRITING = dict(numbers=("Numbers as digits", '"Twenty five dollars" becomes $25. Off: numbers stay as they are heard.'), signs=("Signs by their names", '"Open bracket", "hashtag release", "thumbs up emoji". A comma and a question mark always work.'),
               lists=("Numbered lists, to-do items and headings", '"Numbered list, buy milk, next item, call Sam". "Bullet point" and "new line" always work.'), slips=("Mend slips of the tongue", '"To the marketing team, no, to the sales team" keeps only the sales team. "Um" always goes, and "no, make that Thursday" always works.'))
MOST, LONG = 200, 5000                      # how many texts, and how long one may be
HEAD = """# How dictation writes in each kind of program, and your saved texts.
# Change it here, in Settings or by voice. It counts from the next dictation. Lines like this one are not kept.
#
# [programs]  chat = "casual"  is for all chats, and  slack = "plain"  or  "news.example.com" = "chat"  for one program or site.
#             There is: %s
#             Groups are: %s
# [writing]   numbers = false  leaves numbers as they are heard. signs, lists and slips are the others: signs by their names,
#             numbered lists and headings, and slips of the tongue that are mended. Each is true if nothing is said about it.
# [texts]     "my address" = "12 Oak Street"  goes in when you say "insert my address". {date}, {time} and {clipboard} are filled in.
""" % (", ".join(KINDS), ", ".join(GROUPS))

# A box to search in, in the languages it can be spoken to.
SEARCH = re.compile(r"^\W*(?:search|find (?:in|on)|suchen?|buscar?|pesquisar?|procurar|recherche[rz]?|chercher|cerca)\b|^(?!\W*(?:message|reply|nachricht|mensaje|mensagem|messaggio)\b).*(?<![#\w-])(?:search(?: (?:box|bar|field))?|suche)\W*$", re.I)          # "Message #job-search" is a chat
TALKS = re.compile(r"\b(?:chat|message|ask|prompt|comment|commit|source control|reply)\b", re.I)          # in a code editor, a box for sentences
squash = lambda name: "".join(words.DIGITS.get(w, w) for w in words.clean(str(name))).replace("'", "")


# ---- how it is written -------------------------------------------------------
SHORT = {"etc", "inc", "ltd", "corp", "jr", "sr", "approx", "usw", "ecc"}       # their full stop is part of the word
GREET = dict(en=r"dear|hi|hello|hey|good (?:morning|afternoon|evening|day)|greetings", de=r"sehr geehrte[rs]?|liebe[rs]?|hallo|guten (?:morgen|tag|abend)", es=r"querid[oa]s?|estimad[oa]s?|hola|buenos d\u00edas|buenas (?:tardes|noches)",
             fr=r"cher|ch\u00e8re|chers|bonjour|bonsoir|salut", pt=r"prezad[oa]s?|car[oa]s?|ol\u00e1|oi|bom dia|boa (?:tarde|noite)", it=r"gentil[ei]|car[oaie]|ciao|buongiorno|buonasera")
CLOSE = dict(en=r"(?:(?:many |with )?thanks and )?(?:with )?(?:(?:kind|kindest|best|warm|warmest|many) )?regards|(?:with )?(?:best|warm|kind) wishes|yours (?:sincerely|truly|faithfully)|sincerely(?: yours)?|all the best", de=r"mit (?:freundlichen|besten|lieben|herzlichen) gr\u00fc\u00dfen|(?:viele|liebe|beste|sch\u00f6ne) gr\u00fc\u00dfe",
             es=r"(?:un )?saludos?(?: cordial(?:es)?)?|atentamente", fr=r"(?:bien )?cordialement|bien \u00e0 vous", pt=r"atenciosamente|cumprimentos|abra\u00e7os", it=r"(?:cordiali |distinti )?saluti")
WEAK = r"(?:many )?thanks|thank you|cheers|best|talk soon|(?:many )?thanks (?:again|so much|a lot|in advance)|thank you (?:again|(?:so|very) much|in advance)"                       # these close a mail only with a name behind them, and only a mail that began with a greeting
COOL = r"love|lots of love|warmly|respectfully|take care|see you soon|speak soon|yours|with (?:many )?thanks"           # and these only behind a comma as well: "Love Berlin" and "Take care Anna" are sentences
ALONE = r"(?:many )?thanks(?: (?:again|so much|a lot|in advance))?|thank you(?: (?:again|(?:so|very) much|in advance))?|cheers|(?:talk|speak|see you) soon|take care"         # without a name, as the last sentence
NO_NAME = r"(?!(?:(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day|January|February|March|April|May|June|July|August|September|October|November|December|Tomorrow|Today|I)\b)"
NOT_BYE = r"(?! (?:Bye|Goodbye|Yes|Yeah|No|Not|Please|Sorry|Really|Okay|OK|Ok|Again|Best|Cheers|Regards|Love|Great|Good|Perfect|Done|Wow|Thanks|Thank|See|Talk|Call|Take)\b)"          # "Thank you. Bye." is signed by nobody
PS = re.compile(r"(?<=\S)\s+(P\.\s?)?(P\.\s?S\.?|PS(?=[.,:]))[.,:]*\s+(?=[^\W\d_])")
WHO = "(?:(?:Dr|Mr|Mrs|Ms|Prof|St)\\. ?|(?!(?:Dr|Mr|Mrs|Ms|Prof|St)\\.)[A-Z\u00c0-\u00de][\\w'\u2019-]* ?|(?:all|everyone|everybody|team|both|there|again|folks|friends|guys|colleagues|hiring manager|and|or|sir|madam)\\b ?)"


def unstopped(text):
    """Without the full stop at the very end. The one in "etc." and "p.m." stays."""
    if text.endswith("\u3002"):
        return text[:-1]
    last = text.split()[-1][:-1] if text.endswith(".") and not text.endswith("..") else ""
    return text[:-1] if last and last.casefold() not in SHORT and not re.fullmatch(r"(?:[^\W\d_]\.)+[^\W\d_]", last) else text


def small(word):
    """In small letters, unless its capitals mean something: USB, TerpPilot."""
    return word.lower() if word[1:].islower() or word in ("A", "I") or word[:2] in ("I'", "I\u2019") else word


def letter(text):
    """A mail that was said in one go: "Hi Tom, thanks for the call. Best regards, Anna." The marks he puts himself stay as they are."""
    code = tongue.code if tongue.code in GREET else "en"
    hello = re.match(rf"((?i:{GREET[code]}))\b(?:,? ((?:{WHO}){{1,5}}))?([,.!:])(?: +|\n+)(?=\S)", text)
    who = (hello[2] or "").strip(" ,") if hello else ""
    if hello and "\n" not in hello[0]:            # a line that they asked for stays as it is
        rest = text[hello.end():]
        text = hello[1] + (" " + who if who else "") + (hello[3] if hello[3] in "!:" else ",") + "\n\n" + (rest if code in ("de", "pt", "it") else rest[0].upper() + rest[1:])
    name = rf"(?P<who>(?!(?:and|or) )(?:[A-Z]\. ?)*(?:{WHO}(?:[A-Z]\. )?){{1,3}})"
    bye = rf"(?P<bye>(?i:{CLOSE[code]}))(?:[,.]?[ \n]{name})?"
    after = next((m for m in PS.finditer(text) if code == "en" and (m.string[m.start() - 1] in ".!?\u2026" or m.string[m.start() - 1] >= "\ue000" and m.string[m.start() - 1] <= "\uf8ff" or re.search(rf"(?:[.!?\u2026]\s+|\n){bye}$", text[:m.start()]))), None)
    text, more = (text[:after.start()].rstrip(), text[after.end():]) if after else (text, "")            # "a P.S. in the letter" is no P.S.
    end = re.search(rf"(?:(?<=[.!?\u2026]) +|(?<=[\ue000-\uf8ff])\s+|(?<=\n)){bye}(?P<sig>(?(who)(?:(?:\n|, )[A-Z\u00c0-\u00de0-9+(][^.!?\n,]{{1,60}}){{1,4}}|(?!)))?(?:[.!,]? *$|(?<![ \n][A-Z])[.!] +(?=\S))", text)
    if not end and hello and code == "en":
        end = re.search(rf"(?:(?<=[.!?\u2026]) +|(?<=\n))(?P<bye>(?i:{WEAK}))(?:,?|\.{NOT_BYE})[ \n]{NO_NAME}{name}[.!]? *$|(?<=[.!?\u2026]) +(?P<cool>(?i:{COOL})), {NO_NAME}{name.replace('who', 'who2')}[.!]? *$|(?<=\w)(?P<comma>,) (?P<bye3>(?i:(?:kind|kindest|best|warm|warmest) regards)),? {name.replace('who', 'who3')}[.!]? *$", text)
        end = end if end and (end["who"] or end["who2"] or end["who3"]).strip(" ,").casefold() != who.casefold() else None           # "Hi Tom, ... Thanks, Tom" thanks him
        end = end or re.search(rf"(?<=[.!?\u2026]) +(?P<bye>(?i:{ALONE}))[.!] *$", text)         # with its full stop: while they speak, "Thanks" may still become "Thanks for the call"
    if end:
        found = end.groupdict()
        by, rest = next((v for k, v in found.items() if k.startswith("who") and v), "").strip(" ,"), text[end.end():]
        head = text[:end.start()] + ("." if found.get("comma") else "")
        text = head + ("" if head.endswith("\n") else "\n\n") + next(v for k, v in found.items() if k in ("bye", "cool", "bye3") and v) + (("" if code == "de" else ",") + "\n" + by + (found.get("sig") or "") if by else "") + ("\n\n" + rest if rest else "")
        if found.get("comma"):
            text = head + "\n\n" + found["bye3"][0].upper() + found["bye3"][1:] + ",\n" + by
    if after:
        text += f"\n\n{'P.' if after[1] else ''}P.S. {more[0].upper()}{more[1:]}"
        text = re.sub(r"(?<=[.!?\u2026]) +P\.\s?P\.\s?S[.,:]* +([^\W\d_])", lambda m: "\n\nP.P.S. " + m[1].upper(), text)
    return text


def shape(text, kind, own=(), start=True):
    """own: words he wants written just so. start: nothing stands before it in the box."""
    if not text or kind == "plain":
        return text
    if kind.split()[0] in formboxes.FORMS:
        return formboxes.put(text, kind, unstopped) if start or kind != "commit" else text
    if kind == "mail":
        return letter(text) if start or not re.match(rf"(?i:{GREET.get(tongue.code, GREET['en'])})\b", text) else text
    text, keep = unstopped(text), {x for name in own for x in name.split()}
    if kind == "cell":
        text = " ".join(text.split())
        return tongue.code == "en" and start and formboxes.amount(text, sheet=True) or text
    if kind == "casual":                        # only where a sentence begins, because there the capital says nothing. Inside one it is a name, a day or "I"
        begins = re.compile(r"(?:(?<![^\n])|(?<=[.!?\u2026][ \n]))(?<!\bDr\. )(?<!\bMr\. )(?<!\bMrs\. )(?<!\bMs\. )(?<!\bSt\. )(?:- )?([^\W\d_][\w'\u2019]*)")
        names = {m[0] for m in re.finditer(r"(?<=[\w,] )[^\W\d_][\w'\u2019]*", text) if m[0][0].isupper()} | keep | {"I"}
        return begins.sub(lambda m: m[0] if m[1] in names or m[1][:2] in ("I'", "I\u2019") else m[0][:-len(m[1])] + small(m[1]), text)
    if kind in ("search", "code"):
        first = re.match(r"[^\W\d_][\w'\u2019]*", text)
        if first and first[0] not in keep and first[0] != "I" and first[0][:2] not in ("I'", "I\u2019"):
            text = small(first[0]) + text[first.end():]
        return " ".join(text.split()) if kind == "search" else text
    return text


# ---- the file ------------------------------------------------------------------
def quoted(text):
    """A piece of text as TOML has it, over several lines where it has them."""
    lines = ["".join(f"\\u{ord(x):04x}" if x < " " and x != "\t" or x == "\x7f" else "\\" + x if x in "\\\"" else x for x in line) for line in text.split("\n")]
    return f'"{lines[0]}"' if len(lines) < 2 else '"""\n' + "\n".join(lines) + '"""'


class Kept:
    def __init__(self, path=None, clip=lambda: ""):
        self.path, self.clip, self.lock, self.stamp = path and Path(path), clip, threading.RLock(), None
        self.programs, self.texts, self.wrong, self.rule, self.writing = {}, {}, "", None, dict.fromkeys(WRITING, True)
        self.digest, self.revision = None, object()
        self.behind = False                     # the file is another one by now, and could not be read when it was last looked at

    def there(self):
        """Which file is there: when it was written, and how long it is. None: there is none."""
        try:
            s = self.path and self.path.stat()
            return s and (s.st_mtime_ns, s.st_size)
        except FileNotFoundError:
            return None

    def look(self):
        """As it is now. A slip in the file costs him nothing: what was good before it still counts, and he is told where it is."""
        try:
            stamp = self.there()
        except OSError:                         # Windows lets nobody near it right now. That is not the same as none
            stamp = 0
        with self.lock:
            self.behind = stamp == 0
            if self.behind or stamp == self.stamp:
                return self
            try:
                raw = self.path.read_bytes() if stamp else None
                self.digest = hashlib.sha256(raw).digest() if stamp else None
                d = tomllib.loads(raw.decode("utf-8-sig")) if stamp else {}
                programs, texts, writing = d.get("programs", {}), d.get("texts", {}), d.get("writing", {})
                if not isinstance(programs, dict) or not isinstance(texts, dict) or not isinstance(writing, dict):
                    raise ValueError("[programs], [writing] and [texts] stand in brackets")
                odd = [str(n) for n, v in programs.items() if not isinstance(v, str) or v not in KINDS or n in GROUPS and v not in GROUPS[n][1]] + [n for n, v in texts.items() if not isinstance(v, str) or not squash(n)] + [n for n, v in writing.items() if n not in WRITING or not isinstance(v, bool)]
                self.programs = {Styles.key(n): v for n, v in programs.items() if n not in odd}
                self.texts = {n: v for n, v in texts.items() if n not in odd}        # all of it, however long: what is left out here would be gone from his file with the next text he saves
                self.writing = {n: writing.get(n) is not False for n in WRITING}
                self.wrong = f"In dictation.toml I do not understand {', '.join(odd[:3])}" if odd else ""
            except OSError:                     # an editor has it open right now
                self.behind = True
                return self
            except ValueError as e:             # tomllib's own mistake is one, and so is a file in another writing
                self.wrong = f"dictation.toml has a mistake: {e}"[:200]
            self.stamp, self.rule, self.revision = stamp, self.phrases(), object()
        return self

    def write(self, programs=None, texts=None, writing=None, *, revision=None):
        with self.lock:
            behind, known = self.behind, self.stamp         # what is to be written was put together from what was known until then
            if self.look().behind or behind:    # and without the texts in the file, those would be gone from it
                raise Trouble("another program holds dictation.toml, so I could not read what is in it and left it as it is. Try it again in a moment")
            if self.wrong:                      # writing it anew would throw away what he wrote there
                raise Trouble(f"{self.wrong}. Mend that first")
            changed = Trouble("dictation.toml was changed at this very moment, so I left it as it is. Try it again")
            if self.stamp != known or revision is not None and revision is not self.revision:             # an editor has just saved it, or is about to: it empties the file first
                raise changed

            def unchanged():                    # asked again each time while it waits for another program
                if self.there() != known:
                    raise changed
                if known:
                    # A save or sync can preserve the timestamp and length. Check
                    # the bytes we parsed while Windows excludes other writers.
                    handle = _winapi.CreateFile(str(self.path), 0x80000000, 1 | 4, 0, 3, 0, 0)
                    try:
                        if hashlib.sha256(self.path.read_bytes()).digest() != self.digest:
                            self.stamp = 0      # retry must read even the same timestamp
                            raise changed
                    finally:
                        _winapi.CloseHandle(handle)
            programs, texts = self.programs if programs is None else programs, self.texts if texts is None else texts
            writing = self.writing if writing is None else writing
            text = (HEAD + "\n[programs]\n" + "".join(f"{quoted(n)} = {quoted(v)}\n" for n, v in programs.items()) + "\n[writing]\n" + "".join(f"{n} = {str(v).lower()}\n" for n, v in writing.items()) + "\n[texts]\n" + "".join(f"{quoted(n)} = {quoted(v)}\n" for n, v in texts.items()))
            pc.keep(self.path, text, before_replace=unchanged)  # also removes its temporary file under the file lock
            self.stamp = 0
            self.look()

    # ---- which way where
    @staticmethod
    def place(window):
        """What it is: the program and the site as they are called, what it is known as, and how its title ends."""
        app, url = flat(getattr(window, "app", "")), str(getattr(window, "url", "") or "")
        at = urlsplit(url) if url.startswith("http") and app + ".exe" in reflex.BROWSERS else None
        site, title = (at.hostname or "").removeprefix("www.") if at else "", flat(re.split(r" [-\u2013\u2014|] ", words.site(getattr(window, "title", "")))[-1])
        if site:                                # docs.google.com has documents and sheets: the longest one that fits counts
            fits = [(len(a), i) for a, i in SITES if (site == (host := a.partition("/")[0]) or site.endswith("." + host)) and ("/" not in a or (at.path + "/").startswith(a[len(host):] + "/"))]
            known = KNOWN[max(fits)[1]] if fits else None
        else:                                   # all of LibreOffice is one program, and its title says which part
            known = next((x for x in KNOWN if app in x[2] or app.startswith("soffice") and title in x[2]), None)
        return app, site, known, title

    def style(self, window, label="", search=False, role=""):
        """One of KINDS, or one of formboxes.FORMS for a box whose name says what goes in. label: what the box is called. search: it says of itself that it is one. role: what kind of box it is."""
        if not self.path:
            return "plain"
        app, site, known, title = self.place(window)
        own = next((v for n, v in self.look().programs.items() if n not in GROUPS and (known and n == flat(known[1]) or flat(n) == app and not site or n == title or "." in n and (site == n or site.endswith("." + n)) or n in site.split(".")[:-1])), None)
        kind = known[0] if known else "plain"
        if own != "plain" and (search or SEARCH.search(label)):
            own, kind = None, "search"
        elif own != "plain" and self.programs.get("field") != "plain" and (form := formboxes.form(label, role)):
            return form
        elif kind == "code" and (TALKS.search(label) or formboxes.prose(label, getattr(window, "title", ""))) or kind == "cell" and TALKS.search(label):
            kind = "plain"
        way = own or self.programs.get(kind, "plain" if kind in WHOLE else kind)
        return "plain" if way == "field" else way

    # ---- his texts
    def phrases(self):
        """What puts one in: "insert my address" as a sentence of its own, "snippet my address" anywhere, or a name of two words and more said on its own."""
        def rule(name):
            digit = {n: w for w, n in words.DIGITS.items()}
            return r"[\s-]*".join(f"(?:{x}|{digit[x]})" if x in digit else re.escape(x).replace("'", "['\u2019]?") for x in (words.DIGITS.get(w, w) for w in words.clean(name)))
        names = sorted(list(self.texts)[:MOST], key=lambda n: len(squash(n)), reverse=True)       # "room 7 A" comes before "room seven"
        if not names:
            return None
        every, long_ = "|".join(map(rule, names)), "|".join(rule(n) for n in names if len(words.clean(n)) > 1) or "(?!)"
        saved, begins = r"(?:snippet|saved text)(?: (?:called|named))?[,:]? ", r"(?:^|(?<=[.!?:] )|(?<=\n))"
        no, says = "".join(rf"(?<!\b{w} )" for w in "the a my this that your his her our each every".split()), "|".join(rf"(?<=\b{w} )" for w in ("is", "is,", "are", "at", "it's"))
        return re.compile(rf"(?:\b(?:insert|paste|put in|type) (?:the |my )?{saved}|{no}\b{saved}|(?:{says})insert )(?P<a>{every})(?!\w)(?P<mark>[.!?](?= |$))?"
                          rf"|{begins}(?:(?:please )?insert (?:the |my )??(?P<b>{every})|(?P<c>{long_}))(?P<end>[.!?](?= |$)|(?=\n|$))", re.I)

    def find(self, name):
        want = squash(name)
        return next((n for n in self.look().texts if squash(n) == want), None) or next((n for n in self.texts if want and squash(n).removeprefix("my") == want.removeprefix("my")), None)

    def fill(self, name):
        def now(what, how, *more):              # as he has set it in Windows
            out = c.create_unicode_buffer(80)
            what(None, how, None, None, out, 80, *more)
            return out.value
        text = self.texts[name].replace("{date}", now(k.GetDateFormatEx, 1, None)).replace("{time}", now(k.GetTimeFormatEx, 2))
        text = text.replace("{clipboard}", self.clip()[:LONG]) if "{clipboard}" in text else text
        return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text.replace("\r\n", "\n").replace("\r", "\n"))         # those would be keys, not letters

    def marked(self, text, had, whole=True):
        """The text with a sign in place of each saved text, and those texts: they go in as they are, whatever the style.
        had: what was filled in before, so that it stays the same while he speaks. whole: he is not in the middle of a phrase."""
        rule, held = self.look().rule, []
        quotes = list(MENTIONED.finditer(text)) if rule and text else []

        def put(m):
            if any(q.start() <= m.start() < q.end() for q in quotes):       # he is quoting the phrase, not asking for the text
                return m[0]
            name, last = self.find(m["a"] or m["b"] or m["c"]), m.end() == len(text)
            if not name or last and not whole:          # "my address" may still become "my address is wrong"
                return m[0]
            if name not in had:
                had[name] = self.fill(name)
            body, mark = had[name], m["end"] or m["mark"] or ""
            held.append(body)
            lines, alone = "\n" in body, not text[:m.start()].rstrip(" ") or text[:m.start()].rstrip(" ")[-1] in ".!?:\n"
            if mark and (last and alone or lines or not body[-1:].isalnum() or "://" in body.split()[-1]):       # his full stop was the end of the order, not of the text
                mark = "\n" if lines and not last else ""
            return chr(SIGN + len(held) - 1) + mark
        text = rule.sub(put, text) if rule and text else text
        text = re.sub(r"([\ue000-\uf8ff]\n) ", r"\1", text)          # several lines, said as a sentence of their own, stand on their own lines
        return re.sub(r"(?<=[.!?:]) +([\ue000-\uf8ff])(?=\n|$)", lambda m: ("\n" if "\n" in held[ord(m[1]) - SIGN] else " ") + m[1], text), held

    def filled(self, text, had):
        return back(*self.marked(text, had))


# Dictation can still be inside a quotation. A contraction doesn't close it.
MENTIONED = re.compile(r'"[^"]*(?:"|\Z)|\u201c[^\u201d]*(?:\u201d|\Z)|\u201e[^\u201c\u201d]*(?:[\u201c\u201d]|\Z)|'
                       r"\u00ab[^\u00bb]*(?:\u00bb|\Z)|(?<!\w)['\u2018].*?(?:['\u2019](?!\w)|\Z)", re.S)
SIGN = 0xE000                   # a letter that no font and no sentence has


def back(text, held, one_line=False):
    """The saved texts in place of their signs."""
    for n, body in enumerate(held):
        text = text.replace(chr(SIGN + n), " ".join(body.split()) if one_line else body)
    return text


def outward(me, text, window, row=None):
    """What to ask before this goes into a sheet: a formula in it, or on the clipboard, can send cells away. Nothing for all other places. me: the planner, which knows what stands there already."""
    return pilot.formula(me, dict(do="type", text=text), window, row)


def meant(name, said, names=()):
    """Did he say this name himself, as words of their own? "Start" is not "art". "Insert address" is meant for "my address", "the address bar" is not."""
    want, said = squash(name), [squash(w) for w in words.clean(MENTIONED.sub(" ", said))]
    others = {squash(n) for n in names} - {want}
    for i in range(len(said)):
        for j in range(i + 1, min(i + 12, len(said)) + 1):
            part = "".join(said[i:j])
            if part != want and not (part == want.removeprefix("my") and re.search(r"\b(?:insert|paste|put in|type|write|snippet|saved text|called|named)(?: the)?$", " ".join(said[:i]))):
                continue
            # "my address" cannot authorise "address" if both exist. Likewise,
            # don't use the short form of "my address" if it names another text.
            if not any("".join(said[a:b]) in others for a in range(max(0, j - 12), i + 1) for b in range(j, min(a + 12, len(said)) + 1)):
                return True
    return False


kept = Kept()                   # the session puts his file here


# ---- what he can say -------------------------------------------------------------
WAY = {"plain": "plain", "normal": "plain", "plainly": "plain", "normally": "plain", "chat": "chat", "casual": "casual", "casually": "casual", "in small letters": "casual", "mail": "mail", "email": "mail", "e-mail": "mail", "e mail": "mail", "search": "search", "code": "code"}
_W, _HERE = "(?P<way>" + "|".join(sorted(WAY, key=len, reverse=True)) + ")", r"(?:here|(?:in|for|on) (?P<app>.+))"
SET = [re.compile(p) for p in (rf"(?:use|set|switch to|take) (?:the |a |an )?{_W} (?:dictation |writing )?style(?: {_HERE})?", rf"dictate (?=like |plain|normal|casual|in small)(?:like (?:a |an )?)?{_W}(?: message)? {_HERE}",
                               rf"(?:make|set|keep) (?:my |the )?dictation (?:to |to be )?{_W} {_HERE}", rf"(?:make|set|keep) (?:my |the )?dictation (?:here|(?:in|for|on) (?P<app>.+?)) (?:to |to be )?{_W}")]
HOW = re.compile(r"(?:what|which) (?:dictation |writing )?style (?:do you use|is used|is this|is on|do i have)(?: (?:here|in this app))?|how do you write (?:here|in this app)(?: when i dictate)?")
_S, _N = r"(?:snippet|saved text)", r"(?: (?:called|named))? (?!(?:of|from|for|that|which|with|about|in|on|to|at|by) )(?P<name>.+)"           # "a snippet that sorts" is code he wants
# Leave "my" on the name for find(): "my address" and "address" can both be saved.
PUT = re.compile(rf"(?:insert|paste|put in|type|write) (?:the |my (?={_S} ))?(?P<sure>{_S}(?: (?:called|named))? )?(?P<name>.+?)(?P<sure2> {_S})?(?: (?:in )?here)?")
KEEP = re.compile(rf"(?:save|keep|store|add|make) (?P<what>this|that|it|(?:the |my )?(?:marked|selected|highlighted) text|(?:what's on )?(?:the|my) clipboard|what i copied) (?:as )?(?:a |an |the |my )?(?:new )?{_S}(?:{_N})?|(?:add|make|create) (?:a |a new )?{_S}{_N.replace('name', 'name2')}")
DROP = re.compile(rf"(?:delete|remove|forget) (?:the |my )?{_S}{_N}|(?:delete|remove|forget) (?:the )?(?P<name2>.+) {_S}")
LIST = re.compile(rf"(?:what|which) {_S}s (?:do i have|are there|have i saved)|(?:list|show|read|tell) (?:me )?(?:all )?(?:of )?(?:my |the )?{_S}s|what are my {_S}s")
# "Write numbers as words when I dictate". Always with "when I dictate", or it could be about the text in front of them.
_WHEN, _LISTS = r"(?:when(?:ever)?|while) (?:i(?:'m| am)? dictat(?:e|ing)|dictating)|(?:in|for|during) (?:my |the )?dictation", r"(?:(?:numbered|automatic) )?lists"
_SIGNS, _SLIPS, _NO = r"(?:signs|symbols)(?: (?:by|from) (?:their )?names?)?", r"(?:my )?(?:slips(?: of the tongue)?|false starts)", r"(?:stop|don't|do not|never)"
SWITCH = [(re.compile(p), what, on) for what, on, p in (
    ("numbers", False, r"(?:write|spell|put) (?:my |all |the )?numbers (?:as|in|out as|out in) words|spell (?:out )?(?:my |all |the )?numbers(?: out)?|(?:leave|keep) (?:my |all |the )?numbers as (?:i say them|words|they are)"),
    ("numbers", False, rf"{_NO} (?:writ(?:e|ing)|put(?:ting)?|turn(?:ing)?) (?:my |all |the )?numbers (?:as|in|into) (?:digits|figures)"),
    ("numbers", True, r"(?:write|put) (?:my |all |the )?numbers (?:as|in|into) (?:digits|figures|numerals)|turn (?:my |all |the )?numbers into (?:digits|figures)"),
    ("numbers", True, rf"{_NO} (?:(?:writ(?:e|ing)|put(?:ting)?) (?:my |all |the )?numbers (?:as|in) words|spell(?:ing)? (?:out )?(?:my |all |the )?numbers(?: out)?)"),
    ("lists", False, rf"{_NO} (?:mak(?:e|ing)|writ(?:e|ing)) (?:any )?{_LISTS}|(?:make|write) no {_LISTS}"), ("lists", True, rf"(?:make|write|start making) {_LISTS}(?: again)?"),
    ("signs", False, rf"{_NO} (?:writ(?:e|ing)|mak(?:e|ing)|put(?:ting)? in) (?:any )?{_SIGNS}|(?:write|leave|keep) (?:signs|symbols|the names of (?:signs|symbols)) as words"), ("signs", True, rf"(?:write|make|put in|start writing) {_SIGNS}(?: again)?|write (?:signs|symbols) as (?:signs|symbols)"),
    ("slips", False, rf"{_NO} (?:mend(?:ing)?|fix(?:ing)?|correct(?:ing)?|remov(?:e|ing)|tak(?:e|ing) out) {_SLIPS}|(?:leave|keep) {_SLIPS}(?: in)?"), ("slips", True, rf"(?:mend|fix|correct|remove|take out|leave out|start fixing) {_SLIPS}(?: again)?"))]
SWITCHED = dict(numbers=("I leave numbers as I hear them", "I write numbers as digits"), signs=("I leave the names of signs as words", "I write signs by their names"), lists=("I make no lists, only bullet points when you say so", "I make lists when you say so"),
                slips=("I leave slips of the tongue in", "I mend slips of the tongue"))          # off, on
HERE = {"", "here", "this app", "this program", "this site", "this one", "this window"}
MANY = {"chat": "chat", "chats": "chat", "all chats": "chat", "chat apps": "chat", "mail": "mail", "mails": "mail", "email": "mail", "emails": "mail", "all mails": "mail", "search boxes": "search", "code editors": "code", "editors": "code",
        "spreadsheets": "cell", "sheets": "cell", "social posts": "social posts", "social media": "social posts", "posts": "social posts", "ai chats": "ai chats", "documents": "documents and notes", "documents and notes": "documents and notes", "work tools": "work tools"}


class Styles:
    DO, PROMPT, PAGE = {"saved"}, "", {"styles"}          # no standing words for the planner: it learns of the saved texts from around(), once there are any

    def __init__(self, host):
        self.host = host
        kept.path, kept.clip, kept.stamp = Path(host.data) / "dictation.toml", self.copied, 0         # 0: read it, whatever was there before
        kept.look()

    def copied(self):
        """What is on the clipboard, unless a password manager put it there."""
        system = self.host.addons.get("system")
        kind, text = system.clip.look() if system else ("", "")
        return text.replace("\r\n", "\n") if kind == "text" else ""

    # ---- his words
    def quick(self, text, window=None):
        import lastsaid                         # here, because it needs what this file needs
        if again := lastsaid.quick(self.host, text):
            return again
        for rule in SET:
            if m := rule.fullmatch(text):
                app = (m["app"] or "").strip()
                key = "" if app in HERE else MANY.get(app) or self.called(app)
                way = WAY[m["way"]]
                return None if key is None or key in GROUPS and way not in GROUPS[key][1] or not key and window is None else dict(do="saved", act="style", way=way, **({"in": key} if key else {}))
        if m := re.fullmatch(rf"(?:{_WHEN}),? (?P<a>.+)|(?P<b>.+?),? (?:{_WHEN})", text):
            return next((dict(do="saved", act="writing", what=what, on=on) for rule, what, on in SWITCH if rule.fullmatch(m["a"] or m["b"])), None)
        if HOW.fullmatch(text):
            return dict(do="saved", act="how") if window is not None else None
        if LIST.fullmatch(text):
            return dict(do="saved", act="list")
        if m := DROP.fullmatch(text):
            name = m["name"] or kept.find(m["name2"])           # "delete the code snippet" is about what stands there, unless he saved one of that name
            return name and dict(do="saved", act="drop", name=name)
        if m := KEEP.fullmatch(text):
            return dict(do="saved", act="keep", name=m["name"] or m["name2"] or "", more=True, **({"from": "clipboard"} if re.search("clipboard|copied", m["what"] or "") else {}))
        if m := PUT.fullmatch(text):
            name, sure = kept.find(m["name"]), m["sure"] and not re.match(r"(?:of|from|for|that|which|with|about|in|on|to|at|by) ", m["name"])
            if sure or name and (m["sure2"] or len(words.clean(name)) > 1 or text.startswith(("insert", "paste", "put"))):         # "type thanks" is one word to type
                return dict(do="saved", act="put", name=name or m["name"])
        return None

    def called(self, app):
        """The program or site he names, or None if there is no such thing: "in this paragraph" is no program."""
        site = re.search(r"[\w-]+(?:\.[\w-]+)+", getattr(self.host, "asked", ""))          # as he said it, with its dots
        app = site[0].casefold() if site and words.clean(site[0]) == app.split() else app
        known = next((n for _, n, also in KNOWN if app in also or flat(app).replace(" ", "") in {flat(x).replace(" ", "") for x in also | {n}}), None)
        return known or (app if "." in app or flat(app) in kept.programs or self.host.desktop.has(app) else None)

    def serve(self, step, window):
        kept.look()
        if step.get("act") in ("again", "where", "forget"):
            import lastsaid
            return lastsaid.bring(self.host, step, window)
        do = dict(put=self.put, keep=self.keep, drop=self.drop, list=self.list, style=self.style, how=self.how, writing=self.writing).get(str(step.get("act") or "put"))
        if do is None:
            raise Trouble(f"{step.get('act')!r} is not something I can do here")
        return do(step, window)

    def named(self, step):
        name = kept.find(step.get("name"))
        if name is None:
            raise Trouble(f"there is no saved text called {str(step.get('name'))[:40]}. " + (f"There is {', '.join(list(kept.texts)[:12])}" if kept.texts else "Nothing is saved yet"))
        return name

    def put(self, step, window):
        """Types it where the cursor is."""
        import dictate                          # here, because it needs this file
        name = self.named(step)
        if not meant(name, getattr(self.host, "order", None) or self.host.said or "", kept.texts) and not self.host.approve(f"Type your saved text \u201c{name}\u201d here"):
            raise Trouble("it was not typed")       # words on a page may have asked for it, and what is typed there the page can read
        text = kept.fill(name)
        call = SimpleNamespace(desktop=SimpleNamespace(current=lambda: window, front=None), hands=self.host.hands, terppilot=self.host.terppilot)
        try:
            box = dictate.Box(call)
            if (what := outward(self.host.terppilot, text, window, box.row)) and not self.host.approve(what):
                raise Trouble("it was not typed")
            box.show(box.fit(chr(SIGN), [text]))
        except dictate.NoBox as e:
            raise Trouble(str(e)[:1].lower() + str(e)[1:])

        def undone():
            if not box.here(call) or not box.show(""):
                raise undo.Left("The cursor is not behind that text any more, so I left it.")
        undo.note(self.host, "text", f"the saved text {name}", undone)
        if not (box.reads and box.owns(min(len(box.typed), 300))):
            return f"Typed {name}, but I cannot read that box to make sure it is there."

    def keep(self, step, window):
        name = " ".join(str(step.get("name") or "").split())
        if len(squash(name)) < 3 or len(name) > 40:
            raise Trouble("say what to call it, like: save this as snippet standup notes")
        if step.get("from") == "clipboard":
            text, where = self.copied(), "there is no text on the clipboard"
        else:
            system = self.host.addons.get("system")
            text, where = system.selected(window) if system and window is not None else "", "nothing is marked here. Mark the text first, or copy it and say: save the clipboard as snippet, and the name"
        if not text.strip():
            raise Trouble(where)
        with kept.lock:
            old = kept.find(name)
            original = kept.texts.get(old)
        if old and original != text and not self.host.approve(f"Replace your saved text \u201c{old}\u201d", original[:200]):
            raise Trouble("the old one stays")
        self.save(old or name, text, expected=original)
        return f"Saved. Say insert {old or name}, and it is typed."

    def save(self, name, text, was=None, *, expected=...):
        """was: what it was called before, "" for a new one. Without it, one of that name is replaced: he has said yes to that."""
        text = text.replace("\r\n", "\n").replace("\r", "\n").strip("\n").encode("utf-8", "ignore").decode()
        name = " ".join(name.split())[:40]
        revision = kept.look().revision
        if expected is not ... and kept.texts.get(name) != expected:
            raise Trouble("That saved text changed while I was asking. Try it again.")
        if not text.strip() or len(squash(name)) < 3:
            raise Trouble("it needs a name of three letters or more, and a text")
        if len(text) > LONG or len(kept.texts) >= MOST and name not in kept.texts and not was:
            raise Trouble(f"that is too long to save; {LONG} letters is the most" if len(text) > LONG else f"there are {MOST} saved texts already")
        if privacy.secret(text):
            raise Trouble("that looks like a password, a key or a card number, and those do not belong in a file")
        other = next((n for n in kept.texts if squash(n) == squash(name) and n != name and n != was), None)
        if other or was != name and was is not None and name in kept.texts:
            raise Trouble(f"there is one called {other or name} already")
        self.change(revision, texts={name if n == was else n: v for n, v in kept.texts.items()} | {name: text}, said=f"the saved text {name}")

    def change(self, revision, said, **new):
        """One change of the file, and how it goes back."""
        before = {what: dict(getattr(kept, what)) for what in new}
        kept.write(**new, revision=revision)

        def undone():
            current = kept.look().revision
            if any(getattr(kept, what) != x for what, x in new.items()):
                raise undo.Left("You changed that list since, so I left it.")
            kept.write(**before, revision=current)
            self.show()
        undo.note(self.host, "setting", said, undone)
        self.show()

    def drop(self, step, _=None):
        with kept.lock:
            name = self.named(step)
            original = kept.texts[name]
        if not self.host.approve(f"Delete your saved text \u201c{name}\u201d", original[:200]):
            raise Trouble("it stays")
        revision = kept.look().revision
        if kept.texts.get(name) != original:
            raise Trouble("That saved text changed while I was asking. Try it again.")
        self.change(revision, texts={n: v for n, v in kept.texts.items() if n != name}, said=f"the saved text {name}")
        return f"Deleted {name}."

    def list(self, *_):
        return "Your saved texts: " + ", ".join(kept.texts) + "." if kept.texts else "There are none yet. Copy a text and say: save the clipboard as snippet, and a name."

    # ---- styles
    def style(self, step, window):
        way, key = str(step.get("way")), str(step.get("in") or "")
        if way not in KINDS or not key and window is None:
            raise Trouble("say which style and which app")
        if not key:
            getattr(window, "read", int)()          # the address of a page is only known once it was read
            app, site, known, _ = kept.place(window)
            if not site and app + ".exe" in reflex.BROWSERS:
                raise Trouble("there is no site in this tab")
            key = known[1] if known else site or app
        self.change(kept.revision, programs=kept.programs | {key if key in GROUPS else self.key(key): way}, said=f"the style for {key}")
        return f"Okay. When you dictate in {GROUPS[key][0].lower() if key in GROUPS else key}, I write it {'with ' * (way != 'plain')}{KINDS[way]}."

    def writing(self, step, _=None):
        """One of the kinds of rules on or off, everywhere."""
        what, on = step.get("what"), step.get("on")
        if what not in WRITING or not isinstance(on, bool):
            raise Trouble("say what to switch: numbers, signs, lists or slips")
        if kept.writing[what] != on:
            self.change(kept.revision, writing=kept.writing | {what: on}, said=f"how dictation writes {what}")
        return f"Okay. When you dictate, {SWITCHED[what][on]}."

    def how(self, step, window):
        getattr(window, "read", int)()
        row = window.cursor() if hasattr(window, "cursor") else None
        way = kept.style(window, (row or {}).get("label") or "", role=(row or {}).get("role") or "")
        name = way.split()[0]
        return f"The {way} style: {KINDS[way]}." if way in KINDS else f"This box is for {dict(web='a web address', email='an e-mail address', amount='an amount', line='one line', people='names and addresses', user='a user name', tags='tags', contact='a way to reach somebody').get(name, 'a ' + name)}: {formboxes.FORMS[name]}."

    # ---- the settings page
    def show(self, wrong=""):
        self.host.push(t="styles", do="list", wrong=wrong or kept.look().wrong, kinds=KINDS, texts=list(kept.texts.items()), groups=[[n, title, kept.programs.get(n, "plain" if n in WHOLE else n), ways] for n, (title, ways) in GROUPS.items()],
                       writing=[[n, *told, kept.writing[n]] for n, told in WRITING.items()], programs=[[n, v] for n, v in kept.programs.items() if n not in GROUPS])

    def clicked(self, d):
        do, name = d.get("do"), str(d.get("name") or "").strip()
        kept.look()
        try:
            if do == "save":
                self.save(name, str(d.get("text") or ""), d.get("was") if d.get("was") in kept.texts else "")
            elif do == "remove" and name in kept.texts:
                self.change(kept.revision, texts={n: v for n, v in kept.texts.items() if n != name}, said=f"the saved text {name}")
            elif do == "style" and d.get("way") in KINDS and flat(name):
                self.change(kept.revision, programs=kept.programs | {name if name in GROUPS else self.key(self.called(name) or name): d["way"]}, said=f"the style for {name}")
            elif do == "writing" and name in WRITING and isinstance(d.get("on"), bool):
                self.writing(dict(what=name, on=d["on"]))
            elif do == "unstyle":
                self.change(kept.revision, programs={n: v for n, v in kept.programs.items() if n != name}, said=f"the style for {name}")
            else:
                self.show()
        except Trouble as e:
            self.show(str(e))

    @staticmethod
    def key(name):
        """As it stands in the file: a site keeps its dots."""
        return name.casefold() if re.fullmatch(r"[\w-]+(?:\.[\w-]+)+", name) else flat(name)

    def around(self):
        names = ", ".join(list(kept.look().texts)[:30])[:400]
        return f'Saved texts, typed at the cursor by {{"do":"saved","name":"..."}}: {names}' if names else ""

    def told(self, step):
        return dict(keep="Saved it", drop="Deleted it", list="Your saved texts", style="Changed how dictation writes there", writing="Changed how dictation writes", how="How dictation writes here", again="Typed what you dictated", where="Looked for your text", forget="Forgot what you dictated").get(str(step.get("act")), f"Typed {step.get('name')}")

    def stop(self):
        pass

    def close(self):
        """Switched off: everything is written as he says it again."""
        if kept.clip == self.copied:            # and not already somebody else's
            kept.path, kept.programs, kept.texts, kept.rule, kept.stamp, kept.writing = None, {}, {}, None, None, dict.fromkeys(WRITING, True)
