"""The internet for add-ons that name in their addon.toml which sites they need: host.fetch. kit/GUIDE.md has the add-on's side of it.

    [sites]
    "api.frankfurter.dev" = {}                                                         a site on the internet: https only
    "api.example.com" = {key = "EXAMPLE_TOKEN", header = "X-Token", as = "{key}"}      the same, with a key the user put into that Windows variable
    home = {address = "HOME_URL", key = "HOME_TOKEN"}                                  a server of the user's. Where it is stands in that variable

What holds here, whatever an add-on writes:
- Only what is listed is asked, by exactly that name. A site on the internet has to be at a public address, and the connection goes to the very
  address that was looked at, so a name that changes in between leads nowhere else. No proxy, for one would look the name up again.
- Without encryption only the user's own server is asked, and only while it is on this PC or in the home network.
- A key goes to its own site and nowhere else, and not along when that site sends the question on. No add-on, message or log gets it.
- Reading asks nobody. Everything else waits for the user's yes, and the card shows what would be sent.
"""
import http.client
import ipaddress
import json
import os
import re
import socket
import ssl
import threading
import time
import unicodedata
from urllib.parse import quote, unquote, urlencode, urljoin

import fence

WAIT, REACH = 20, 5             # seconds for all of it, and for one address to answer at all
MOST = 2_000_000                # bytes of an answer
LONG, SHOWN = 2000, 5000        # letters of an address, and of what is sent: the card shows 6000, and nobody says yes to what they cannot see
MANY, HOPS = 8, 3               # sites an add-on may name, so that somebody reads them all, and how often one may send a question on
WAYS = ("GET", "POST", "PUT", "PATCH", "DELETE")
SITE = re.compile(r"(?=.{4,100}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z](?:[a-z0-9-]{0,61}[a-z0-9])")        # small letters, a dot, no number at the end: so no address in digits. Not so long that its end is lost on the card
OWN = re.compile(r"(?!https?$)[a-z][a-z0-9_]{1,23}")
SERVER = re.compile(r"(?i)(https?)://(\[[0-9a-f:.]+\]|[a-z0-9](?:[a-z0-9._-]{0,252}))(?::(\d{1,5}))?/?")
KEY, ADDRESS = re.compile(r"(?!.{65})[A-Z][A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD)"), re.compile(r"(?!.{65})[A-Z][A-Z0-9_]*(?:URL|ADDRESS)")     # so that PATH or USERNAME cannot be sent as a "key"
OURS = {"host", "connection", "content-length", "content-type", "transfer-encoding", "te", "trailer", "upgrade", "expect", "accept-encoding", "proxy-authorization"}
LETTERS = re.compile(r"(?i)utf-?8|us-ascii|iso-8859-\d+|windows-125\d|shift_jis|euc-(?:jp|kr)|gbk?|gb2312|gb18030|big5")
HOME = [ipaddress.ip_network(n) for n in ("127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10", "::1/128", "fc00::/7", "fe80::/10")]       # 100.64: Tailscale and the like
BLANK = re.compile("[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u2800\u3164\ufe00-\ufe0d\uffa0\U000e0100-\U000e01ef]|[\ufe0e\ufe0f]{2}|\u200d{2}")         # they show nothing and are not called invisible. One of the last three belongs to an emoji, a row of them does not
WORLD, WRAPPED = ipaddress.ip_network("2000::/3"), ipaddress.ip_network("64:ff9b::/96")


class Failed(RuntimeError, metaclass=fence.Shut):
    """Why there is no answer, in words for the user. status: the number the site gave, such as 404, or 0 if it gave none. Then why says more:
    "offline" it cannot be reached and got nothing, "late" it took too long, "setup" a Windows variable is not set or not right, "no" the user said no, "" anything else."""

    def __init__(self, text, status=0, why=""):
        super().__init__(text)
        self.status, self.why = status, why


class Answer(metaclass=fence.Shut):
    """What a site said: .text, .json() and .status."""

    def __init__(self, site, status, text):
        self.site, self.status, self.text = site, status, text

    def json(self):
        try:
            return json.loads(self.text)
        except (ValueError, RecursionError):
            raise Failed(f"{self.site} did not answer with JSON") from None


# ---- what addon.toml says ---------------------------------------------------
def wrong(m):
    """What is not right about its sites, or nothing."""
    rules, asks = m.get("sites"), "sites" in m["may"]
    if rules is None and not asks:
        return ""
    if not asks:
        return 'it has a table [sites], but "sites" is not in may'
    if "network" in m["may"]:
        return "network is the whole internet already, so sites would promise too much. Take one of the two"
    if not isinstance(rules, dict) or not rules:
        return 'sites needs a table [sites] that names them, such as "api.example.com" = {}'
    if len(rules) > MANY:
        return f"it names {len(rules)} sites, {MANY} are the most"
    for site, rule in rules.items():
        if not isinstance(rule, dict):
            return f'[sites] has {site[:60]!r} without its braces: "api.example.com" = {{}}'
        mine = "address" in rule
        if not mine and "." not in site:
            return f'[sites] has {site[:60]!r}. A site is written in quotes, "api.example.com" = {{}}, and a server of the user\'s has an address'
        if not (OWN if mine else SITE).fullmatch(site):
            return f"[sites] has {site[:60]!r}. " + ("A server of the user's gets a short name in small letters, such as home" if mine else "That has to be the plain name of a site in small letters, such as api.example.com, without https, port or path")
        odd = [k for k, v in rule.items() if k not in ("key", "header", "as", "address") or not isinstance(v, str)]
        if odd:
            return f"[sites] {site}: {str(odd[0])[:40]!r} cannot be used. There are key, header, as and address, each a text"
        if mine and not ADDRESS.fullmatch(rule["address"]):
            return f"[sites] {site}: address is the name of a Windows variable that ends in URL or ADDRESS, such as HOME_URL, never the address itself"
        if "key" in rule and not KEY.fullmatch(rule["key"]):        # what stands there may be a key, so it is not repeated
            return f"[sites] {site}: key is the name of a Windows variable that ends in KEY, TOKEN, SECRET or PASSWORD, never the key itself"
        if "key" not in rule and {"header", "as"} & set(rule):
            return f"[sites] {site}: header and as are for a key, and there is none"
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9-]{0,60}", rule.get("header", "Authorization")) or rule.get("header", "").lower() in OURS:
            return f"[sites] {site}: a key cannot go into that header"
        if rule.get("as", "{key}").count("{key}") != 1 or not re.fullmatch(r"[ -~]{5,200}", rule.get("as", "{key}")):
            return f'[sites] {site}: as has to hold {{key}} once, such as "Bearer {{key}}"'
    return ""


def told(m):
    """Which sites, in the words the user reads before switching it on."""
    says = []
    for site, rule in m["sites"].items():
        more = [f"which gets your key from {rule['key']}"] if "key" in rule else []
        if re.search(r"(?:^|\.)xn--", site):     # so it is written when it has such letters, and on another screen it can look like a name the user knows
            more.append("a name with letters of another alphabet")
        if "address" in rule:
            try:
                safe, name, port = server(rule)
                more.insert(0, f"now {name}:{port}" + ("" if safe else ", not encrypted"))
            except Failed:
                more.insert(0, "which is not set")
            site = f"your own server in {rule['address']}"
        says.append(site + (f" ({', '.join(more)})" if more else ""))
    return "use the internet, only " + " and ".join([", ".join(says[:-1])] * (len(says) > 1) + says[-1:])


# ---- where a question goes --------------------------------------------------
def variable(name, what):
    value = os.environ.get(name, "").strip()
    if not value:
        raise Failed(f"Put {what} in the Windows variable {name}, then start TerpPilot again", why="setup")
    return value


def server(rule):
    """The user's own server: (encrypted, name, port)."""
    at = SERVER.fullmatch(variable(rule["address"], "the address of your server"))
    port = int(at[3] or (443 if at[1].lower() == "https" else 80)) if at else 0
    if not 0 < port < 65536:                    # what stands there is not repeated: a password can be in it
        raise Failed(f"The Windows variable {rule['address']} has to hold only the address of your server, such as http://192.168.1.20:8123", why="setup")
    return at[1].lower() == "https", at[2].lower(), port


def secret(rule):
    if "key" not in rule:
        return ""
    key = variable(rule["key"], "your key")
    if not re.fullmatch(r"[!-~]+", key):        # or http.client would complain, and repeat it
        raise Failed(f"What the Windows variable {rule['key']} holds cannot be a key", why="setup")
    return key


def tidy(path):
    """An address as it can be sent: spaces and letters from elsewhere are written with percent signs, and what is written like that already stays."""
    return quote(path, safe="%/?:@!$&'()*+,;=~[]|")


def split(rules, url, query=None):
    """(site, path) of an address an add-on wrote. The name between https:// and the next / has to be a listed one, letter for letter:
    so there is no user, port, last dot or look-alike letter to be clever with."""
    url = str(url)
    if re.search(r"[\x00-\x1f\x7f\\\ud800-\udfff]", url):
        raise Failed("There is a character in the address that does not belong there")
    if at := re.fullmatch(r"(?is)https://([^/?#]*)([^#]*)(?:#.*)?", url):
        site, path = at[1].lower(), at[2]
        good = site in rules and "address" not in rules[site]
    elif at := re.fullmatch(r"(?s)(\w+):(/[^#]*)(?:#.*)?", url):
        site, path = at[1], at[2]
        good = "address" in rules.get(site, ())
    else:
        good, site = False, url
    if not good:
        raise Failed(f"{clean(site)} is not one of the sites in its addon.toml. An address there begins with " + " or ".join(f"{s}:/" if "address" in r else f"https://{s}/" for s, r in rules.items()))
    path = tidy(path if path.startswith("/") else "/" + path)
    if query:
        try:
            path += ("&" if "?" in path else "?") + urlencode(query, doseq=True)
        except (TypeError, ValueError):         # no dict, or half a letter
            raise Failed("query has to be a dict of texts and numbers") from None
    if len(path) > LONG:
        raise Failed(f"The address is longer than {LONG} letters")
    return site, path


def clean(name):
    """A name from outside, for a message: without what stood in front of an @, which can be a password."""
    return re.sub(r"[^\w.:\[\]/-]", "", name.rpartition("@")[2])[:60] or "That"


def real(ip):
    """The address behind one that only wraps an older one."""
    ip = ipaddress.ip_address(ip.split("%")[0])
    if ip.version == 6 and (ip.ipv4_mapped or ip in WRAPPED):
        return ipaddress.ip_address(int(ip) & 0xFFFFFFFF)
    return ip


def near(ip):
    """On this PC or in the home network."""
    return any(ip.version == n.version and ip in n for n in HOME)


def public(ip):
    return ip.is_global and not ip.is_multicast and not ip.is_reserved and (ip.version == 4 or ip in WORLD and not ip.sixtofour and not ip.teredo)


def ways(site, name, port, safe, own, end):
    """The addresses behind a name, each one looked at. One bad one among them is enough to stay away."""
    got = []

    def look():                                 # nothing can end it, and whoever keeps the names of a site can let it wait
        try:
            got.append(socket.getaddrinfo(name.strip("[]"), port, type=socket.SOCK_STREAM))
        except (OSError, UnicodeError):
            got.append(None)
    looks = threading.Thread(target=look, daemon=True)
    looks.start()
    looks.join(max(0, end - time.monotonic()))
    if not got:
        raise Failed(f"{site} did not answer in time", why="late")
    if not (found := got[0]):
        raise Failed(f"{site} was not found. Is there a connection?", why="offline")
    ips = [real(x[4][0]) for x in found]
    if own and not safe and not all(map(near, ips)):
        raise Failed(f"Your server {name} is not in your home network, so it is only asked over https")
    if own and not all(near(ip) or public(ip) for ip in ips) or not own and not all(map(public, ips)):
        raise Failed(f"{site} leads to an address {'that is no server' if own else 'in your own network'}, so it was not asked")
    return found


# ---- the question itself ----------------------------------------------------
def once(site, name, port, safe, own, path, how, body, more, end):
    """One question to one server. Gives (status, what kind of text, the bytes, where it sends us on)."""
    held, over = [None], threading.Event()

    def cut():                                  # also when it comes in drops, each of them in time
        over.set()
        try:
            socket.socket.shutdown(held[0], socket.SHUT_RDWR)
        except (OSError, TypeError):
            pass
    found, asked = ways(site, name, port, safe, own, end), False
    def still():                                # the clock rings once, and what it cut may not have been the line that there is now
        if over.is_set():
            raise TimeoutError
    clock = threading.Timer(max(.01, end - time.monotonic()), cut)
    clock.daemon = True
    clock.start()
    try:
        for n, (family, kind, proto, _, at) in enumerate(found):
            s = held[0] = socket.socket(family, kind, proto)
            try:
                s.settimeout(min(REACH, max(.01, end - time.monotonic())))       # Windows does not end a connect when somebody shuts the socket
                s.connect(at)
                still()
                break
            except OSError:
                s.close()
                if n == len(found) - 1 or over.is_set():
                    raise
        s.settimeout(WAIT)
        if safe:
            s = held[0] = ssl.create_default_context().wrap_socket(s, server_hostname=name.strip("[]"), do_handshake_on_connect=False)
            still()
            s.do_handshake()
        on = http.client.HTTPConnection(name, port)
        on.sock, on.auto_open = s, 0            # never a connection of its own: that would look the name up again
        asked = True
        on.request(how, path, body, {"Host": name + ("" if port == (443 if safe else 80) else f":{port}"), "User-Agent": "TerpPilot add-on (https://github.com/OnlyTerp/TerpPilot)", "Accept": "application/json, */*;q=0.5",
                                     "Accept-Encoding": "identity", "Connection": "close", **more})
        r = on.getresponse()
        if r.status in (301, 302, 303, 307, 308):
            return r.status, "", b"", r.getheader("Location") or ""
        if r.getheader("Content-Encoding", "identity").lower() != "identity":
            raise Failed(f"{site} answered in a form that cannot be read here")
        data = b""
        while len(data) <= MOST and (part := r.read(65536)):
            data += part
        if len(data) > MOST:
            raise Failed(f"The answer of {site} is too big")
        if over.is_set() or r.length:           # of what it announced there is something missing
            raise TimeoutError if over.is_set() else ConnectionError
        return r.status, r.headers.get_content_charset() or "", data, ""
    except Failed as e:
        raise unsure(e, site, how, asked) from None
    except (OSError, http.client.HTTPException, ValueError) as e:
        late = over.is_set() or isinstance(e, TimeoutError)
        says = (f"{site} did not answer in time" if late else f"{site} could not prove that it is {name}, so nothing was sent to it" if isinstance(e, ssl.SSLCertVerificationError) else
                f"The connection to {site} broke off" if asked else f"{site} cannot be reached")
        raise unsure(Failed(says, why="late" if late else "" if asked or isinstance(e, ssl.SSLError) else "offline"), site, how, asked) from None         # from None: what went wrong inside can hold what was sent
    finally:
        clock.cancel()
        held[0] and held[0].close()


def unsure(e, site, how, asked):
    return Failed(f"{e}. It is not known whether it took what was sent", e.status, e.why) if asked and how != "GET" else e


def carry(rules, site, path, how="GET", body=None, kind=""):
    """The way there and back. Gives (status, what kind of text, the bytes)."""
    rule, end = rules[site], time.monotonic() + WAIT
    key, own = secret(rule), "address" in rule
    safe, name, port = server(rule) if own else (True, site, 443)
    more = {"Content-Type": kind} if body is not None else {}
    if key:
        head = rule.get("header", "Authorization")
        more[head] = rule.get("as", "Bearer {key}" if head.lower() == "authorization" else "{key}").replace("{key}", key)
    for _ in range(HOPS + 1):
        status, letters, data, to = once(site, name, port, safe, own, path, how, body, more, end)
        if not (to or 300 <= status < 400):
            return status, letters, veiled(data, key) if key else data           # some sites repeat what they were asked
        if how != "GET":
            raise unsure(Failed(f"{site} wanted to send it on to another place, and that was not done", status), site, how, True)
        here = f"http{'s' * safe}://{name}" + ("" if port == (443 if safe else 80) else f":{port}")
        try:
            at = re.fullmatch(r"(?is)(https?://[^/?#]*)([^#]*)(?:#.*)?", urljoin(here + path, to)) if to and not re.search(r"[\x00-\x1f\x7f\\]", to) else None
        except ValueError:                      # no address at all
            at = None
        there = re.sub(r"(?<=^https)(://.*):443$|(?<=^http)(://.*):80$", r"\1\2", at[1].lower()) if at else ""         # the usual port may be written out
        if there != here:
            site = there.removeprefix("https://")
            name = at[1].partition("://")[2] if at else ""
            if not there.startswith("https://") or site not in rules or "address" in rules[site]:
                raise Failed(f"It was sent on to {clean(veiled(name.encode(), key).decode() if key else name) if at else 'nowhere'}, which is not one of the sites in its addon.toml, and did not go there", status)
            safe, name, port, own = True, site, 443, False
        path, more = tidy(at[2] if at[2].startswith("/") else "/" + at[2]), {}         # and so without the key, whoever it is
    raise Failed(f"{site} only sends the question round in circles")


def veiled(data, key):
    """An answer without the key, also where it stands as JSON or an address writes it."""
    told = json.dumps(key)[1:-1]
    for x in sorted({key, told, told.replace("/", "\\/"), quote(key, safe="")}, key=len, reverse=True):
        data = data.replace(x.encode(), b"***")
    return data


def pack(send):
    """What is sent: (the bytes, their kind, how the card shows it)."""
    if send is None:
        return None, "", ""
    if isinstance(send, str):
        body, kind, text = send, "text/plain; charset=utf-8", send
    elif isinstance(send, (dict, list)):
        try:
            body, kind, text = json.dumps(send, allow_nan=False), "application/json", json.dumps(send, ensure_ascii=False, indent=1)
        except (TypeError, ValueError, RecursionError):
            raise Failed("Only texts, numbers, lists and dicts can be sent as JSON") from None
        text = json.dumps(send, indent=1) if hidden(text) else text
    else:
        raise Failed("Only a text, a dict or a list can be sent")
    if hidden(text):
        raise Failed("There are characters in it that cannot be shown, so it was not sent")
    return body.encode(), kind, text


def hidden(text):
    return any(unicodedata.category(x) in ("Cf", "Cc", "Cs", "Co", "Cn", "Zl", "Zp") and x not in "\n\r\t\u200d" for x in text) or bool(BLANK.search(text))


def readable(path):
    """An address for the card: letters from elsewhere and a single space are written out, unless that would hide something. What else has a percent sign keeps it:
    a / or & inside of a name is not the one that ends it."""
    text = re.sub(r"(?:%[89A-Fa-f][0-9A-Fa-f])+|(?<!%20)%20(?!%20)", lambda m: unquote(m[0]), path)
    return path if hidden(text) or re.search(r"\ufffd|[^\S ]", text) else text


def fetch(rules, url, query, send, how, ask, pretend=None):
    """What host.fetch does. ask(what, item): the user's yes. pretend: takes the place of the internet in a test, where no key or address is needed."""
    site, path = split(rules, url, query)
    how = str(how or ("GET" if send is None else "POST")).upper()
    if how not in WAYS or how == "GET" and send is not None:
        raise Failed("GET sends nothing. Leave how out, or say POST, PUT, PATCH or DELETE" if how == "GET" else f"There is no {how[:20]}, only {', '.join(WAYS)}")
    body, kind, text = pack(send)
    name = site
    if not pretend:                             # before the user is asked about something that cannot work
        secret(rules[site])
        if "address" in rules[site]:
            _, at, port = server(rules[site])
            name = f"your server at {at}:{port}"
    if how != "GET":
        item = f"{how} {readable(path)}" + (f"\n{text}" if text else "")
        if len(item) > SHOWN:
            raise Failed(f"That is too long to show, so it was not sent to {name}. {SHOWN} letters are the most")
        if not ask(f"Delete something at {name}" if how == "DELETE" else f"Send this to {name}", item):
            raise Failed(f"Nothing was sent to {name}", why="no")
    status, letters, data = (pretend or carry)(rules, site, path, how, body, kind)
    if not 200 <= status < 300:                 # its own words stay out of it: they can repeat what it was sent
        raise Failed({401: f"{name} wants a key, or another one", 403: f"{name} does not allow that", 404: f"{name} does not have that", 429: f"{name} was asked too often. Try again later"}.get(
            status, f"{name} has a problem of its own" if status >= 500 else f"{name} did not accept that") + f" ({status})", status)
    return Answer(name, status, data.decode(letters if LETTERS.fullmatch(letters) else "utf-8", "replace").removeprefix("\ufeff"))
