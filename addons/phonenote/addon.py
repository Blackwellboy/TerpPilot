"""A short text to his phone, through ntfy: one request to the server he named. Nothing is ever read from there.

phonenote.json in this add-on's own data folder says where to. It holds the NAMES of environment variables, never what is in them:
    {"server": "https://ntfy.sh", "topic": "NTFY_TOPIC"}        and "token": "NTFY_TOKEN" for a server that wants one
The topic is as good as a password: who knows it can read along. So it is in no message, no question and no log of ours."""
import http.client
import json
import os
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

from .guard import secret

MOST = 1000             # letters, at most 4 bytes each: ntfy makes a file out of more than 4096 bytes
HELD = 24 * 3600        # so long a yes given beforehand counts
WAIT = 10               # seconds for the server
HERE = ("localhost", "127.0.0.1", "::1")
HOW = "the last part of docs/PHONE.md says how to set it up"

HEAD = r"(?i)\s*(?:(?:hey|ok|okay|please|terp ?pilot|can you|could you)[, ]+)*"
COLON = re.compile(HEAD + r"(?:send (?:(?:this|this note|this text|a note|a text|a message) )?to my phone(?: saying| that says)?|(?:tell|text) my phone)\s*:\s*(?P<text>\S.*)", re.S)
TELL = re.compile(HEAD + r"(?:tell|text) my phone,? (?:that )?(?P<text>\S.*)", re.S)
# "Tell my phone when ...", "to ring", "about it", "the link": there somebody has to think first
ELSE = re.compile(r"(?i)(?:to|about|what|which|how|who|where|why|it|this|these|those|them|everything|something|again|later|please|and|or|but|then|now|at|on|today|tonight|tomorrow|(?:number|company|provider|carrier|contract|plan|bill|shop|store|repair|case|guy|app)s?)\b|the (?:link|address|page|text|picture|file)\W*$")
LATER = re.compile(r"(?i)\b(?:when|whenever|if|once|until|till|unless|after|before|every|each|as soon as|in (?:\w+ ){1,2}(?:seconds?|minutes?|hours?|days?))\b")
MORE = re.compile(r"(?i)(?:\band|,|\.) then\b")


class Stay(urllib.request.HTTPRedirectHandler):
    """The text goes where he said and nowhere else, whatever the server answers."""

    def redirect_request(self, *_):
        return None


def tidy(text):
    """What is sent is what the card shows: nothing hidden or turned around in it, and no empty lines."""
    text = "".join(c for c in str(text or "").replace("\t", " ") if c == "\n" or unicodedata.category(c) not in ("Cc", "Cf", "Co", "Cs", "Zl", "Zp"))
    return "\n".join(filter(None, (" ".join(line.split()) for line in text.split("\n"))))


def same(text):
    """The same words, whatever its commas and capitals. A sign counts as well: 5$ is not 5\u20ac."""
    return " ".join(re.findall(r"[\w%.,:+-]*\w%?|[^\w\s.,:;!?'\"()\u2018-\u201e-]", text.casefold()))


class Addon:
    DO, WHOLE = {"phonenote"}, True             # with its capitals, as he said it
    PROMPT = """
    {"do":"phonenote","text":"buy milk"}   "send this to my phone: buy milk". A push to his phone. He sees the text and is asked. Only his words, or what he asked to have sent
    {"do":"phonenote","act":"ready","text":"The render is done"}   "tell my phone when the render is done": he says yes now to this one text, because he may be away later. Then in the same reply habit watch as always, with "then":"tell my phone the render is done", the same words
    It cannot read his phone, and sends no pictures or files. Never put passwords, access tokens, one-time codes or card numbers in a note.
    """

    def __init__(self, host):
        self.host, self.lock, self.held = host, threading.Lock(), {}         # held: what he said yes to beforehand, {(where, text): (until when, the text, since when)}. Only in memory

    def serve(self, step, window):
        act, text = str(step.get("act") or "send"), step.get("text")
        if act not in ("send", "ready"):
            raise RuntimeError("I can only send something to your phone, not look at it")
        if text is not None and not isinstance(text, str):
            raise RuntimeError("I can only send a text to your phone")
        text = tidy(text)
        if not text:
            raise RuntimeError("say what your phone should get")
        if len(text) > MOST:
            raise RuntimeError(f"that is too long for a note to your phone, {MOST} letters is the most")
        if why := secret(text):                 # before approval, including a one-time approval for later
            raise RuntimeError(why)
        where = self.where()                    # before he is asked: a yes to something that cannot be sent helps nobody
        decoded = urllib.parse.unquote(text)
        if any(value and (value in text or value in decoded) for value in where[1:]):
            raise RuntimeError("That note contains your phone topic or access token, so I did not send it")
        name = urllib.parse.urlsplit(where[0]).hostname
        if act == "send" and (ready := self.take(where, text)):
            return self.send(where, ready)
        reads = "the server can read it, and so can everyone who knows your topic"
        if not self.host.approve(f"Send this to your phone {'once within 24 hours, without asking again,' if act == 'ready' else 'now'} through {name}: {reads}", text):
            return "Not sent."
        if act == "send":
            return self.send(where, text)
        with self.lock:
            self.held[where, same(text)] = time.monotonic() + HELD, text, time.time()
        return "That text may go to your phone once. Nothing is sent yet."

    def take(self, where, text):
        """The text he said yes to beforehand. It counts once, for the same words and the same place."""
        with self.lock:
            now = time.monotonic()
            self.held = {k: v for k, v in self.held.items() if v[0] > now}
            return self.held.pop((where, same(text)), (0, ""))[1]

    def wipe(self, since):
        """ "Forget the last ten minutes": a yes given beforehand holds his text, so it goes too, and he is asked again."""
        with self.lock:
            self.held = {k: v for k, v in self.held.items() if v[2] < since}

    def where(self):
        """(server, topic, token). What is wrong is said without what stands there: it may be the topic itself."""
        try:
            m = json.loads((self.host.data / "phonenote.json").read_text("utf-8-sig"))
            server, names = str(m["server"]).strip().rstrip("/"), [m["topic"], *([m["token"]] if m.get("token") else [])]
        except FileNotFoundError:
            raise RuntimeError(f"your phone is not set up yet. {HOW}") from None
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            raise RuntimeError(f"phonenote.json, which says how to reach your phone, cannot be read. {HOW}") from None
        try:
            u = urllib.parse.urlsplit(server)
            good = re.fullmatch(r"[!-~]+", server) and u.hostname and len(u.hostname) <= 80 and u.hostname.isascii() and (u.scheme == "https" or u.scheme == "http" and u.hostname in HERE) and not (u.username or u.password or u.query or u.fragment) and (u.port or 1)
        except ValueError:
            good = False
        if not good:
            raise RuntimeError("the server in phonenote.json has to be an address that begins with https, and nothing secret in it")
        values = [os.environ.get(n, "").strip() if isinstance(n, str) and re.fullmatch(r"\w{1,100}", n) else "" for n in names]
        if not all(values):
            raise RuntimeError("phonenote.json names an environment variable that is not set. It holds the name of the variable, never the topic or the token itself. After setting one, start TerpPilot again")
        topic, token = values[0], values[1] if len(values) > 1 else ""
        if re.match(r"tk_\w{20}", topic):
            raise RuntimeError("The topic looks like an access token. Set the topic and token separately in phonenote.json")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", topic) or token and not re.fullmatch(r"[!-~]+", token):
            raise RuntimeError("the topic for your phone may only have letters, digits, - and _, 64 at most, and a token no spaces")
        if len(topic) < 16 and not token:
            raise RuntimeError("the topic for your phone is too easy to guess, and who guesses it can read along. Take 16 random letters and digits or more")
        return server, topic, token

    def send(self, where, text):
        server, topic, token = where
        ask = urllib.request.Request(server + "/", json.dumps(dict(topic=topic, message=text), ensure_ascii=False).encode(), {"Content-Type": "application/json", "User-Agent": "TerpPilot", **({"Authorization": f"Bearer {token}"} if token else {})})
        unsure = "I do not know whether your phone got it. Look there before you send it again"
        try:                                                    # ensure_ascii: ntfy takes 8192 bytes of JSON, and a smiley written as \u... has twelve
            with urllib.request.build_opener(Stay, *[urllib.request.ProxyHandler({})] * (urllib.parse.urlsplit(server).hostname in HERE)).open(ask, timeout=WAIT) as r:
                got = json.loads(r.read(65536))
        except urllib.error.HTTPError as e:
            e.close()
            why = {401: "the server wants a token, or does not take yours", 403: "the server does not let you write to that topic", 429: "the server says it was too much for now", 413: "it was too long for the server"}
            if e.code >= 500:
                raise RuntimeError(f"the server had a problem ({e.code}). {unsure}") from None
            raise RuntimeError(f"not sent: {why.get(e.code, 'the server sent me elsewhere, and I do not follow' if e.code < 400 else f'the server refused it ({e.code})')}") from None
        except urllib.error.URLError as e:                      # it never got there, except when the time ran out
            raise RuntimeError(unsure if isinstance(e.reason, TimeoutError) else "not sent: the server for your phone cannot be reached") from None
        except (OSError, ValueError, RecursionError, http.client.HTTPException):       # it went out, and then no answer, or one that makes no sense
            raise RuntimeError(unsure) from None
        if not (isinstance(got, dict) and got.get("event") == "message" and got.get("id") and got.get("topic") == topic and got.get("message") == text):
            raise RuntimeError(unsure)
        return "The server has it for your phone. Whether it rang there I cannot see."

    def quick(self, text, window):
        if "my phone" not in text.casefold():
            return None
        if m := COLON.fullmatch(text):
            said = m["text"]
        elif (m := TELL.fullmatch(text)) and not ELSE.match(m["text"]) and not LATER.search(m["text"]):
            said = re.sub(r"(?i),? (?:please|thanks|thank you)[.!]*$", "", m["text"])
        else:
            return None
        said = re.sub(r"(?<!\.)\.$", "", said.strip()).strip(' "\u201c\u201d')
        return dict(do="phonenote", text=said, more=True) if said and not MORE.search(said) else None           # more: he may go on, "and bread"

    def told(self, step):
        return "Your phone: a note"
