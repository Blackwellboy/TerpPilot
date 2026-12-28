"""His phone gives TerpPilot orders, from its browser on the same home network: he talks or types there, and sees the steps and what came of it.

What holds for every phone:
- Off until he turns it on. While it is off no port is open. The port is open on one private address of this PC, for its own network only, never in one that Windows calls public, and only with TLS.
- He lets each phone in himself, on the PC, after both have shown the same number. A code alone opens nothing.
- A phone never says yes. What needs a yes is asked on the PC, and there is no way to answer it from here but no.
- It sees what came of its own requests, and nothing else: no settings, no history, no other phone.
- Nothing works while the PC is locked. A phone that he removes is out at that moment, also in the middle of a request.
"""
import asyncio
import base64
import collections
import contextlib
import hashlib
import ipaddress
import itertools
import json
import logging
import os
import re
import secrets
import socket
import ssl
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace as Fields
from urllib.parse import quote

from aiohttp import web

import tongue
import words

PAGE = Path(__file__).resolve().parent / "ui" / "phone.html"
LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"        # 32 of them, none that looks like another: ten make 50 bits
GOOD, TRIES, FETCH = 300, 5, 120         # seconds a code is good for, wrong tries it survives, seconds in which a phone has to fetch its yes
MOST, DAYS = 5, 30                      # phones, and days without use after which one is forgotten
HOLD, SLOW, IDLE, LOOK = 20, 15, 35, 10          # seconds: a long poll, a body on its way or a connection that says nothing, the same for a phone that is paired (Safari uses a line again for up to 29), between two looks at the address
LINES, EACH, POLLS = 64, 12, 3          # connections in all and from one address; long polls of one phone
RENEW = 7 * 86400                       # a certificate with less time left is made anew
HOME = [ipaddress.ip_network(x) for x in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]
TUNNEL = re.compile(r"vpn|tailscale|zerotier|wireguard|^wg\d|nordlynx|proton|hamachi|radmin|wintun|\b(?:tap|tun|ppp)", re.I)          # leads to other people's networks: never
VIRTUAL = re.compile(r"vethernet|hyper-?v|wsl|virtualbox|vbox|vmware|vmnet|docker|virbr|^br-|^veth|bluetooth", re.I)          # only if there is no other: with Hyper-V the home network itself can be behind one
HEAD = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Cross-Origin-Resource-Policy": "same-origin", "Server": "TerpPilot"}
CLOSED = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
COOKIE = "__Host-phone"
OUT = "This phone is not paired with the PC."
PUBLIC = "Windows treats this network as public, as in a caf\u00e9, so no phone can reach this PC here. Only if it is your home network, change that in Windows: Settings, Network & internet, your network, Private network"


class Trouble(Exception):
    """Something he has to know, in plain words. Not the one in pc.py: that file needs Windows."""


class No(Exception):
    """A request that is refused: the status, and the sentence the phone shows."""

    def __init__(self, status, why):
        super().__init__(why)
        self.status, self.why = status, why


# ---- files ---------------------------------------------------------------------
def patient(do):
    """A virus scanner may be looking at a file for a moment, so there is a second try, and a tenth."""
    for left in range(9, -1, -1):
        try:
            return do()
        except PermissionError:
            if not left:
                raise
            time.sleep(.03)


def keep(path, text):
    """Writes a small file as a whole or not at all, and only for his own eyes where the system can do that."""
    new = path.with_name(path.name + ".new")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        new.unlink(missing_ok=True)
        with open(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600), "wb") as f:
            f.write(text.encode())
            f.flush()
            os.fsync(f.fileno())
        patient(lambda: new.replace(path))
    except OSError:
        raise Trouble(f"{path.name} cannot be written")


def drop(path):
    for x in (path.with_name(path.name + ".new"), path):
        try:
            patient(lambda: x.unlink(missing_ok=True))
        except OSError:
            raise Trouble(f"{x.name} cannot be deleted")


# ---- what comes from a phone -----------------------------------------------------
def called(name):
    """How a phone is called on his screen. Whoever holds it chose the name, so it can not be his or TerpPilot's, and has no number in it that looks like the one he compares."""
    name = re.sub(r"\d(?:\W*\d){2,}|[^\w '+-]", " ", words.plain(str(name)[:200].replace("\u2019", "'")))
    name = " ".join(name.split())[:24].strip()
    return name if re.search(r"\w", name) and not re.search(r"(?i)\b(?:terp ?pilot|terp|user|your?|shows?|allow|me|owner|windows|system)\b", name) else "A phone"


def readable(text):
    """A request without what nobody can see in it: his card and his history show what was really asked."""
    text = str(text).replace("\r\n", "\n").encode("utf-8", "ignore").decode()
    return "\n".join(words.shown("".join(x if x.isprintable() or x == "\u200d" else " " for x in line)) for line in text.split("\n")).strip()


def same(a, b):
    return secrets.compare_digest(str(a).encode("utf-8", "replace"), str(b).encode("utf-8", "replace"))


def hashed(token):
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


# ---- which address -----------------------------------------------------------------
def at_home(ip):
    return any(ipaddress.ip_address(ip) in net for net in HOME)


def category(name):
    """What Windows calls the network behind this adapter: 0 public, 1 private, 2 a company's domain. None if it does not say."""
    if sys.platform != "win32" or not name:
        return None
    v = None
    try:
        import bell                             # only here, like everything that needs Windows
        import ctypes as c
        import uuid
        guid = lambda s: c.create_string_buffer(uuid.UUID(s).bytes_le, 16)
        ip, luid, mine, own = c.WinDLL("iphlpapi"), c.c_uint64(), c.create_string_buffer(16), c.create_string_buffer(16)
        n, kind, kinds = c.c_uint32(), c.c_int32(), []
        if ip.ConvertInterfaceAliasToLuid(c.c_wchar_p(name), c.byref(luid)) or ip.ConvertInterfaceLuidToGuid(c.byref(luid), mine):
            return None
        with bell.Visit() as v:                 # the numbers are the places of the methods in netlistmgr.h
            lists = c.c_void_p()
            v.sure(c.WinDLL("ole32").CoCreateInstance(guid("dcb00c01-570f-4a9b-8d69-199fdba5723b"), None, 23, guid("dcb00000-570f-4a9b-8d69-199fdba5723b"), c.byref(lists)))
            v.got.append(lists)
            links = v.get(lists, 9)             # GetNetworkConnections
            while True:
                link = c.c_void_p()
                v.call(links, 8, c.c_uint32(1), c.byref(link), c.byref(n))         # Next
                if not link:
                    return min(kinds, default=None)         # one adapter can be in two networks: then the public one counts
                v.got.append(link)
                v.call(link, 12, own)           # GetAdapterId
                if own.raw == mine.raw:
                    v.call(v.get(link, 7), 18, c.byref(kind))          # GetNetwork, GetCategory
                    kinds.append(kind.value)
    except (ImportError, OSError, AttributeError):
        return None
    finally:
        if v and v.began:
            v.rt.RoUninitialize()


def where():
    """The address of this PC in his home network and its mask, or None. A VPN or a virtual machine has addresses too, and no phone is there. Trouble if Windows calls that network public."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as x:
        try:
            x.connect(("192.0.2.1", 9))         # nothing is sent: it only tells which way it would go
            usual = x.getsockname()[0]
        except OSError:
            usual = ""
    try:
        import psutil
        up = {name for name, s in psutil.net_if_stats().items() if s.isup}
        found = [(name, a.address, a.netmask) for name, all in psutil.net_if_addrs().items() if name in up for a in all if a.family == socket.AF_INET and not TUNNEL.search(name)]
    except (ImportError, OSError):
        found = [("", usual, None)] if usual else []
    found = [(name, ip, mask or "255.255.255.0") for name, ip, mask in found if at_home(ip)]
    found = [x for x in found if ipaddress.ip_network(f"{x[1]}/{x[2]}", strict=False).prefixlen < 31]       # a tunnel has no neighbours
    if not found:
        return None
    name, *place = min(found, key=lambda x: (bool(VIRTUAL.search(x[0])), x[1] != usual))
    if category(name) == 0:                     # if Windows does not say, it stays open: that must not shut him out at home
        raise Trouble(PUBLIC)
    return tuple(place)


def certificate(path, ip):
    """The certificate for this address, made here if there is none that fits. Gives what TLS needs, its fingerprint, and when it runs out."""
    from cryptography import x509               # only here: it takes a moment to load, and most people never switch this on
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    import datetime as dt
    now, name = dt.datetime.now(dt.timezone.utc), x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "TerpPilot")])

    def load():
        cert = x509.load_pem_x509_certificate(path.read_bytes())
        ips = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value.get_values_for_type(x509.IPAddress)
        if ips != [ipaddress.ip_address(ip)] or not cert.not_valid_before_utc <= now < cert.not_valid_after_utc - dt.timedelta(seconds=RENEW):
            raise ValueError
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.minimum_version = ssl.TLSVersion.TLSv1_2
        tls.load_cert_chain(path)
        return tls, cert.fingerprint(hashes.SHA256()).hex(":").upper(), cert.not_valid_after_utc.timestamp()
    try:
        return load()
    except (OSError, ValueError, x509.ExtensionNotFound):          # none yet, for another address, old, or damaged
        pass
    key = ec.generate_private_key(ec.SECP256R1())
    use = dict.fromkeys("content_commitment key_encipherment data_encipherment key_agreement key_cert_sign crl_sign encipher_only decipher_only".split(), False)
    cert = x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(x509.random_serial_number())
    cert = cert.not_valid_before(now - dt.timedelta(days=1)).not_valid_after(now + dt.timedelta(days=395))      # a day back, for a phone whose clock is behind
    for what, must in ((x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(ip))]), False), (x509.BasicConstraints(False, None), True),
                       (x509.KeyUsage(digital_signature=True, **use), True), (x509.ExtendedKeyUsage([x509.ExtendedKeyUsageOID.SERVER_AUTH]), False)):
        cert = cert.add_extension(what, must)
    pem = serialization.Encoding.PEM
    keep(path, (key.private_bytes(pem, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()) + cert.sign(key, hashes.SHA256()).public_bytes(pem)).decode())
    try:
        return load()
    except (OSError, ValueError):
        raise Trouble("The certificate for the phone could not be made")


class Phones:
    def __init__(self, data, desk, tell=lambda **m: None, port=47625, address=None):
        self.file, self.pem = Path(data) / "phones.json", Path(data) / "phone.pem"
        self.desk, self.tell, self.port, self.address = desk, tell, port, address
        self.lock, self.gate = threading.RLock(), asyncio.Lock()        # what is known, for all threads; opening and closing, one at a time
        self.loop, self.bell, self.looks, self.wanted = None, asyncio.Event(), None, False
        self.at, self.net, self.why, self.over, self.print, self.ends = None, None, "", (401, "The phone remote is switched off."), "", 0
        self.sock = self.runner = self.door = self.tls = None
        self.lines, self.greets = {}, set()     # open connections by where they come from; those that are still saying hello
        self.code = self.pairing = self.job = None         # the code he sees; the phone he is asked about; the request that runs, whoever it is from
        self.stale = False                      # the file still names a phone that is out
        self.asked, self.shut_in, self.ears, self.busy = "", True, False, collections.Counter()       # asked: the number on his card while that question is open
        self.slow, self.quick = ThreadPoolExecutor(4, "phone"), ThreadPoolExecutor(4, "phone quick")        # one question, one request and two recordings; and what must never wait behind them
        self.phones = self.read()

    # ---- the phones he let in ----------------------------------------------------
    def read(self):
        """A file that makes no sense lets nobody in."""
        try:
            kept, now, out = json.loads(self.file.read_text("utf-8")), time.time(), {}
            for x in kept[:MOST]:
                if not all(isinstance(x[k], str) and x[k] for k in ("id", "name", "key")) or not re.fullmatch("[0-9a-f]{64}", x["key"]) or not all(type(x[k]) in (int, float) and 0 < x[k] < now + 86400 for k in ("since", "seen")):
                    raise ValueError
                out[x["id"]] = self.phone(x["id"], x["name"], x["key"], x["since"], x["seen"])
            return out
        except (OSError, ValueError, TypeError, KeyError, RecursionError):
            return {}

    @staticmethod
    def phone(id, name, key, since, seen):
        return Fields(id=id, name=name, key=key, since=since, seen=seen, kept=seen, n=time.time_ns() // 1000, polls=0, job=None, came=False)      # n goes on from the clock, so one from before a restart never fits

    def write(self):
        with self.lock:
            keep(self.file, json.dumps([{k: getattr(p, k) for k in ("id", "name", "key", "since", "seen")} for p in self.phones.values()], indent=1, ensure_ascii=False))

    def list(self):
        with self.lock:
            return [dict(id=p.id, name=p.name, since=p.since, seen=p.seen) for p in self.phones.values()]

    def state(self):
        with self.lock:
            return dict(on=self.at is not None, address="https://%s:%d" % self.at if self.at else "", why=self.why, phones=self.list(), print=self.print if self.at else "")

    def told(self):
        self.tell(t="phones", **self.state())

    def remove(self, id, halt=True):
        """Out at once. If the file cannot be written it goes as a whole: a phone he removed must not be back after a restart."""
        with self.lock:
            phone = self.phones.pop(id, None)
            if not phone:
                return
            try:
                self.write()
            except Trouble:
                self.stale = True               # look() writes the others back, or goes on trying
                try:                            # Windows lets nobody replace or delete a file that somebody reads, but mostly empty it. An empty one lets nobody in
                    patient(lambda: self.file.write_bytes(b""))
                except OSError:
                    drop(self.file)
            finally:
                halt and self.halt(phone)
                self.ring()
        self.told()

    def mend(self):
        """The file still names a phone that is out, or none at all: once more, not on the loop, because it can take a moment."""
        with self.lock, contextlib.suppress(Trouble):
            if self.stale:
                self.write()
                self.stale = False

    def forget(self):
        with self.lock:
            self.stale = False
            gone, self.phones, self.code, self.pairing = list(self.phones.values()), {}, None, None
            for phone in gone:
                self.halt(phone)
            self.ring()
            try:
                drop(self.file)
            except Trouble:
                try:
                    patient(lambda: self.file.write_bytes(b""))         # as in remove()
                except OSError:
                    raise Trouble(f"{self.file.name} cannot be deleted")
            finally:
                drop(self.pem)
        self.told()

    # ---- a new one -----------------------------------------------------------------
    def pair(self):
        import qr
        with self.lock:
            if not self.at:
                raise Trouble(self.why or "The phone remote is switched off")
            if len(self.phones) >= MOST:
                raise Trouble(f"{MOST} phones are paired already. Remove one first")
            code = "".join(secrets.choice(LETTERS) for _ in range(10))
            self.code = Fields(code=code, until=time.time() + GOOD, tries=0)
            url = "https://%s:%d/#%s" % (*self.at, code)
            return dict(code=code, url=url, qr=qr.rows(url), until=self.code.until, print=self.print)

    def cancel(self):
        with self.lock:
            self.code = None

    async def pairs(self, _, request):
        """A phone brings the code. The first right use burns it, whatever he says then. Wrong tries count against the code and nobody else, so they never keep out a phone that is paired."""
        d = await self.fields(None, request, 2048)
        with self.lock:
            c = self.code
            if self.asked:
                raise No(429, "The PC is still asking about a phone. Answer that first.")
            if c is None or time.time() > c.until:
                raise No(403, "There is no code right now. Press Pair a phone on the PC.")
            if c.tries >= TRIES:
                raise No(429, "Too many wrong tries. Make a new code on the PC.")
            if not same(re.sub(r"[\s-]", "", str(d.get("code"))[:40]).upper(), c.code):
                c.tries += 1
                raise No(429 if c.tries >= TRIES else 403, "Too many wrong tries. Make a new code on the PC." if c.tries >= TRIES else "That is not the code on the PC.")
        await self.unlocked(None)
        with self.lock:
            if self.asked or self.code is not c or time.time() > c.until or c.tries >= TRIES:
                raise No(403, "That code is used up. Make a new one on the PC.")
            self.code, name = None, called(d.get("name") or "")
            others = {p.name for p in self.phones.values()}
            name = next(x for x in itertools.chain([name], (f"{name[:22]} {n}" for n in itertools.count(2))) if x not in others)
            self.asked = number = f"{secrets.randbelow(1000):03d}"
            self.pairing = p = Fields(name=name, number=number, ticket=secrets.token_urlsafe(32), state="waiting", until=float("inf"))
        self.slow.submit(self.let, p)
        return dict(number=number, ticket=p.ticket)

    def let(self, p):
        yes = False
        try:
            yes = self.desk.let(p.name, p.number) is True
        except Exception as e:
            logging.warning("phones: the question broke: %s", type(e).__name__)
        with self.lock:                         # if it was switched off meanwhile, nobody holds p any more and the yes is for nothing
            self.asked, p.state, p.until = "", "yes" if yes else "no", time.time() + FETCH
        self.ring()

    async def paired(self, _, request):
        """The phone waits for his answer. A yes is handed out once, and only then is the phone one of his."""
        d, gone = await self.fields(None, request, 2048), dict(state="no", why="That did not work. Make a new code on the PC.")
        p = self.pairing
        if not p or not same(d.get("ticket"), p.ticket):
            return gone
        with self.turn("paired", 2):
            await self.until(None, lambda: p.state != "waiting" or self.pairing is not p, HOLD)
        with self.lock:
            if self.pairing is not p or time.time() > p.until:
                return gone
            if p.state == "waiting":
                return dict(state="waiting")
            if (first := getattr(p, "first", None)) and self.phones.get(first.id) is first and not first.came:       # the answer got lost on the way: a new key, and the one that never came is void
                token = secrets.token_urlsafe(32)
                old, first.key = first.key, hashed(token)
                try:
                    self.write()
                except Trouble:
                    first.key = old
                    return dict(state="no", why="The PC could not write that down, so this phone is not paired.")
                return self.cookie(web.json_response(dict(state="yes", name=p.name)), token)
            if first:                           # it has its key, and only the answer to its next question got lost
                mine = self.phones.get(first.id) is first and same(hashed(request.cookies.get(COOKIE, "")[:200]), first.key)
                return dict(state="yes", name=p.name) if mine else gone
            if p.state == "no" or len(self.phones) >= MOST:
                self.pairing = None
                return dict(state="no", why="The PC said no." if p.state == "no" else f"{MOST} phones are paired already.")
            token, id, now = secrets.token_urlsafe(32), secrets.token_hex(4), time.time()
            self.phones[id] = self.phone(id, p.name, hashed(token), now, now)
            try:
                self.write()
            except Trouble:
                del self.phones[id]
                self.pairing = None
                return dict(state="no", why="The PC could not write that down, so this phone is not paired.")
            p.first = self.phones[id]
        self.told()
        return self.cookie(web.json_response(dict(state="yes", name=p.name)), token)

    @staticmethod
    def cookie(response, token):
        response.set_cookie(COOKIE, token, max_age=DAYS * 86400 if token else 0, path="/", secure=True, httponly=True, samesite="Strict")
        return response

    def known(self, request):
        """The phone this comes from. All of them are compared, so the time it takes says nothing."""
        key, found = hashed(request.cookies.get(COOKIE, "")[:200]), None
        with self.lock:
            for p in self.phones.values():
                if same(key, p.key) and time.time() - p.seen < DAYS * 86400:
                    found = p
        if not found:
            raise No(401, OUT)
        return found

    def used(self, phone):
        """Notes that it was here. On the disk only once in an hour; then its cookie lasts longer too."""
        with self.lock:
            phone.seen, phone.came = time.time(), True
            if phone.id in self.phones and phone.seen - phone.kept > 3600:
                phone.kept = phone.seen
                with contextlib.suppress(Trouble):
                    self.write()
                return True

    # ---- waiting, and who still may --------------------------------------------------
    def ring(self):
        """Something changed: everything that waits looks again. From any thread."""
        def strike():
            old, self.bell = self.bell, asyncio.Event()
            old.set()
        if self.loop:
            with contextlib.suppress(RuntimeError):         # that loop is closed
                self.loop.call_soon_threadsafe(strike)

    def mark(self, phone=None):
        with self.lock:
            for p in [phone] if phone else self.phones.values():
                p.n += 1
        self.ring()

    async def until(self, phone, test, most):
        """Waits, `most` seconds at the longest. A phone that is removed, or all of it switched off, ends that at once."""
        end = asyncio.get_running_loop().time() + most
        while True:
            bell = self.bell                    # before the look, so nothing that happens after it is missed
            if self.over:
                raise No(*self.over)
            if phone and self.phones.get(phone.id) is not phone:
                raise No(401, OUT)
            if (yes := test()) or asyncio.get_running_loop().time() >= end:
                return yes
            with contextlib.suppress(TimeoutError):
                async with asyncio.timeout_at(end):
                    await bell.wait()

    async def outcome(self, phone, work, most):
        """What comes of a task or of work in a thread, as long as the phone may still know it."""
        work.add_done_callback(lambda _: self.ring())
        try:
            if not await self.until(phone, work.done, most):
                raise No(408, "That took too long.")
            return work.result()
        finally:
            work.cancel()                       # nothing, if it is over or runs in a thread already

    async def ask_desk(self, phone, do, *a):
        return await self.outcome(phone, self.quick.submit(do, *a), 30)

    async def unlocked(self, phone):
        was, self.shut_in = self.shut_in, await self.ask_desk(phone, self.desk.locked) is not False
        if was != self.shut_in:
            self.mark()
        if self.shut_in:
            raise No(423, "The PC is locked. Unlock it first.")

    @contextlib.contextmanager
    def turn(self, what, most):
        with self.lock:
            if self.busy[what] >= most:
                raise No(429, "One moment, the PC is still busy with the last one.")
            self.busy[what] += 1
        try:
            yield
        finally:
            with self.lock:
                self.busy[what] -= 1

    async def body(self, phone, request, most):
        async def read():
            got = bytearray()
            async for part in request.content.iter_any():
                got += part
                if len(got) > most:
                    raise No(413, "That is too much at once.")
            return bytes(got)
        if (request.content_length or 0) > most:
            raise No(413, "That is too much at once.")
        return await self.outcome(phone, asyncio.ensure_future(read()), SLOW)

    async def fields(self, phone, request, most=1024):
        try:
            d = json.loads(await self.body(phone, request, most))
        except (ValueError, RecursionError):
            d = None
        if not isinstance(d, dict):
            raise No(400, "The PC did not understand that.")
        return d

    # ---- what a paired phone may do ----------------------------------------------------
    async def shows(self, phone, request):
        since = request.query.get("since")
        if phone.polls >= POLLS:
            raise No(429, "This page is open too often on this phone.")
        phone.polls += 1
        try:
            await self.until(phone, lambda: str(phone.n) != since, HOLD)
        finally:
            phone.polls -= 1
        with self.lock:
            j = phone.job
            job = j and dict({k: getattr(j, k) for k in ("id", "text", "state", "status", "say", "question")}, steps=[*j.steps])
            return dict(n=phone.n, name=phone.name, pc=socket.gethostname(), locked=self.shut_in, hears=self.ears, job=job)

    async def asks(self, phone, request):
        text = (await self.fields(phone, request, 32768)).get("text")
        if not isinstance(text, str) or len(text) > 2000 or not (text := readable(text)):
            raise No(400, "A request has 1 to 2000 characters.")
        await self.unlocked(phone)
        if why := await self.ask_desk(phone, self.desk.refuses, text):
            raise No(403, str(why))
        with self.lock:
            if self.over or self.phones.get(phone.id) is not phone:
                raise No(*self.over or (401, OUT))
            if self.job:
                raise No(409, "Your last request is still running." if self.job.phone is phone else "The PC is busy with a request from another phone.")
            job = self.job = phone.job = Fields(id=secrets.token_hex(4), phone=phone, text=text, state="waiting", status="", say="", steps=[], question=None, mine=False, halted=False)
        self.slow.submit(self.carry_out, job)
        self.mark(phone)
        return dict(id=job.id)

    def carry_out(self, job):
        r = dict(status="stopped", say="Stopped before it began.")
        try:
            r = r if job.halted else self.desk.ask(job.text, job.phone.name, job)
            status, say = str(r.get("status") or "done"), str(r.get("say") or "")
            if status == "stopped" and say == "Stopped before it began." and tongue.code != "en":
                say = tongue.say("Stopped before I changed anything.")
        except Exception as e:
            logging.warning("phones: a request broke: %s", type(e).__name__)
            status, say = "error", "Something broke on the PC."
        with self.lock:
            job.state, job.status, job.say, job.question, job.mine, self.job = "over", status, say, None, False, None
        self.mark(job.phone)

    def halt(self, phone):
        """Ends what this phone asked for, and never what he or somebody else is doing."""
        with self.lock:
            job = self.job
            if job and job.phone is phone:
                job.halted = True
                self.quick.submit(self.end, job)

    def end(self, job):
        if self.job is job:                     # looked at again right before: it may be over by now, and something else runs
            self.desk.stop(job)

    def saw(self, m, owner=None):
        """What app.py tells its own windows. The phone gets the steps between the start of its request and its end, and a question only if that request brought it up."""
        kind, job = m.get("t"), self.job if owner is None else owner
        if job is None or kind not in ("working", "step", "hold", "held"):
            return
        with self.lock:
            if self.job is not job:
                return
            if kind == "working":
                job.mine = " ".join(str(m.get("text")).split()) == " ".join(job.text.split())
                job.state = "working" if job.mine else job.state
                if job.mine and job.halted:     # the stop came before it had begun
                    self.halt(job.phone)
            elif not job.mine:
                return
            elif kind == "step":
                doing = getattr(job, "doing", None)
                if doing and (action := m.get("do") or m.get("doing")) and doing in ("save", action):
                    job.steps.pop()             # as in the bar: the end of a step replaces its beginning
                job.doing = m.get("doing")
                job.steps = [*job.steps[-199:], dict(text=str(m.get("text") or "")[:300], ok=bool(m.get("ok")))]
            elif kind == "hold":
                says, who = f"{m.get('what')} {m.get('item')}", str(m.get("who") or "")
                if self.asked and self.asked in says or who and job.phone.name not in who:
                    return                      # about a new phone, or from another program
                job.state, job.question = "asking", dict(of=m.get("of"), what=str(m.get("what") or ""), item=str(m.get("item") or ""))
            else:
                job.state, job.question = "working", None
        self.mark(job.phone)

    async def hears(self, phone, request):
        if request.content_type != "application/octet-stream":
            raise No(400, "The PC did not understand that.")
        pcm = await self.body(phone, request, 960000)
        if len(pcm) < 9600 or len(pcm) % 2:
            raise No(400, "That was too short to hear anything.")
        await self.unlocked(phone)
        if not await self.ask_desk(phone, self.desk.hears):
            raise No(503, "This PC has no ears of its own. Type it, or use the microphone on your keyboard.")
        return dict(text=str(await self.once(phone, "hear", 2, self.slow, self.desk.words, pcm) or ""))

    async def once(self, phone, what, most, pool, do, *a):
        """Something heavy, so few at a time. Its place is free when it is really over, not when the phone has gone."""
        turn = self.turn(what, most)
        turn.__enter__()
        work = pool.submit(do, *a)
        work.add_done_callback(lambda _: turn.__exit__(None, None, None))
        return await self.outcome(phone, work, 60)

    async def picture(self, phone, request):
        await self.unlocked(phone)
        got = await self.once(phone, "picture", 1, self.quick, self.desk.picture)
        if isinstance(got, str):
            raise No(403, got)
        return web.Response(body=got[0], content_type="image/jpeg", headers={"X-Title": quote(words.shown(got[1])[:200].encode("utf-8", "replace"), safe="")})

    async def stops(self, phone, request):
        of = (await self.fields(phone, request)).get("of")
        with self.lock:
            if self.job and self.job.phone is phone and (of is None or same(of, self.job.id)):
                self.halt(phone)
        return {}

    async def says_no(self, phone, request):
        of = (await self.fields(phone, request)).get("of")
        with self.lock:
            job = self.job
            q = job and job.phone is phone and job.question
        return dict(ok=bool(q and of is not None and same(of, q["of"]) and await self.ask_desk(phone, self.desk.no, q["of"])))

    async def leaves(self, phone, request):
        self.remove(phone.id)
        return self.cookie(web.json_response({}), "")

    WAYS = {("GET", "/state"): shows, ("POST", "/ask"): asks, ("POST", "/hear"): hears, ("POST", "/stop"): stops, ("POST", "/no"): says_no, ("POST", "/picture"): picture, ("POST", "/leave"): leaves}
    STRANGERS = {("POST", "/pair"): pairs, ("POST", "/paired"): paired}

    # ---- the door ------------------------------------------------------------------------
    async def answer(self, request):
        """Every request comes through here. Whatever goes wrong, the phone gets one plain sentence and the PC goes on."""
        line = self.lines.get(request.transport and request.transport.get_extra_info("peername")) or Fields(busy=0)
        line.busy += 1
        try:
            r = await self.goes(request)
            r = r if isinstance(r, web.Response) else web.json_response(r)
        except No as e:
            r = web.json_response(dict(why=e.why), status=e.status)
        except Exception as e:
            logging.warning("phones: %s broke: %s", request.path[:40], type(e).__name__)
            r = web.json_response(dict(why="Something broke on the PC."), status=500)
        finally:
            line.busy, line.since = line.busy - 1, time.monotonic()
        r.headers.update(HEAD)
        r.headers.setdefault("Content-Security-Policy", CLOSED)
        if not getattr(line, "ours", False):
            r.force_close()
        await asyncio.sleep(0)
        return r

    async def goes(self, request):
        here, way = "%s:%d" % self.at if self.at else "", (request.method, request.path)
        if self.over:
            raise No(*self.over)
        if ipaddress.ip_address((request.remote or "0.0.0.0").split("%")[0]) not in self.net:
            raise No(403, "Only from the same home network.")
        if request.headers.getall("Host", []) != [here]:
            raise No(403, "Open the address that the PC shows.")
        if way == ("GET", "/"):
            return self.page()
        if request.headers.get("X-TerpPilot") != "1" or request.method != "GET" and request.headers.getall("Origin", []) != [f"https://{here}"]:
            raise No(403, "Only TerpPilot's own page may do that.")
        if way in self.STRANGERS:
            return await self.STRANGERS[way](self, None, request)
        line = self.lines.get(request.transport and request.transport.get_extra_info("peername")) or Fields()
        line.ours = False                       # it may have been removed since its last request
        phone = self.known(request)
        line.ours = True
        if way not in self.WAYS:
            raise No(404, "There is nothing here.")
        longer = self.used(phone)
        r = await self.WAYS[way](self, phone, request)
        if longer and self.phones.get(phone.id) is phone:
            r = self.cookie(r if isinstance(r, web.Response) else web.json_response(r), request.cookies[COOKIE])
        return r

    @staticmethod
    def page():
        """Only the scripts that are in the file itself run: each is named by its hash. blob: is what they make themselves, for the microphone."""
        text = PAGE.read_text("utf-8")
        own = " ".join(f"'sha256-{base64.b64encode(hashlib.sha256(x.encode()).digest()).decode()}'" for x in re.findall(r"(?is)<script\b[^>]*>(.*?)</script>", text))
        return web.Response(text=text, content_type="text/html", headers={"Content-Security-Policy": f"{CLOSED}; script-src {own} blob:; style-src 'unsafe-inline'; connect-src 'self'; img-src 'self' blob: data:; media-src blob:"})

    async def doorman(self, sock):
        """Takes the connections himself, because aiohttp has no limit for them, and none for one that never says anything."""
        loop = asyncio.get_running_loop()
        while True:
            try:
                conn, peer = await loop.sock_accept(sock)
            except OSError:                     # it hung up again already, or there are too many open files
                await asyncio.sleep(.05)
                continue
            self.sweep()
            kin = peer[0] if ipaddress.ip_address(peer[0]) in self.net else ""         # all strangers together count as one
            if sum(x.kin == kin for x in self.lines.values()) >= EACH:
                conn.close()
                continue
            if len(self.lines) >= LINES:
                rank = lambda k: (0 if self.lines[k].way and not self.lines[k].busy else 1 if not self.lines[k].way else 2, self.lines[k].since)          # idle ones first, then the one that takes longest to begin: a busy one can be a phone that waits for its yes
                old = min((k for k, x in self.lines.items() if not x.ours), key=rank, default=None)
                if old is None:
                    conn.close()
                    continue
                gone = self.lines.pop(old)
                gone.way.abort() if gone.way else gone.task.cancel()
            line = self.lines[peer] = Fields(kin=kin, busy=0, since=time.monotonic(), way=None, task=None, ours=False)
            task = line.task = asyncio.create_task(self.greet(conn, peer, line))
            self.greets.add(task)
            task.add_done_callback(self.greets.discard)

    async def greet(self, conn, peer, line):
        try:
            line.way, _ = await asyncio.get_running_loop().connect_accepted_socket(self.runner.server, conn, ssl=self.tls, ssl_handshake_timeout=8)
        except (OSError, asyncio.CancelledError):           # not TLS, too slow, or a phone that does not trust the certificate yet
            conn.close()
            if self.lines.get(peer) is line:
                del self.lines[peer]

    def sweep(self):
        """Forgets connections that are gone, and ends those that have been silent, or are sending a request drop by drop."""
        for peer, line in list(self.lines.items()):
            if line.way and not line.busy and not line.way.is_closing() and time.monotonic() - line.since > (IDLE if line.ours else SLOW):
                line.way.abort()
            if line.way and line.way.is_closing():
                del self.lines[peer]

    # ---- open and closed ---------------------------------------------------------------------
    async def open(self):
        """Starts listening. If that does not work now it says why, and goes on trying until close(): after a start the Wi-Fi may need a moment."""
        self.loop = asyncio.get_running_loop()
        async with self.gate:
            if self.at:
                return
            self.wanted = True
            self.looks = self.looks or asyncio.create_task(self.look())
            await self.listen()

    async def listen(self):
        try:
            place = await self.loop.run_in_executor(self.quick, self.place)
            if not place:
                raise Trouble("This PC is not in a home network right now")
            self.tls, self.print, self.ends = await self.loop.run_in_executor(self.quick, certificate, self.pem, place[0])
            self.net = ipaddress.ip_network("/".join(place), strict=False)
            self.sock = socket.socket()
            self.sock.setblocking(False)
            self.sock.setsockopt(socket.SOL_SOCKET, *((socket.SO_EXCLUSIVEADDRUSE, 1) if sys.platform == "win32" else (socket.SO_REUSEADDR, 1)))        # on Windows the second would let another program in on it
            try:
                self.sock.bind((place[0], self.port))
                self.sock.listen(32)
            except OSError:
                raise Trouble(f"Another program has port {self.port}, or Windows does not let me use it")
            app = web.Application()
            app.router.add_route("*", "/{all:.*}", self.answer)
            self.runner = web.AppRunner(app, access_log=None, handler_cancellation=True, shutdown_timeout=1, keepalive_timeout=IDLE, lingering_time=2, auto_decompress=False)
            await self.runner.setup()
        except (Trouble, OSError) as e:
            await self.shut()
            was, self.why = self.why, str(e) if isinstance(e, Trouble) else "The phone remote could not start"
            if was != self.why:
                self.told()
            raise Trouble(self.why)
        self.at, self.why, self.over = (place[0], self.port), "", None
        self.door = asyncio.create_task(self.doorman(self.sock))
        self.told()

    def place(self):
        if self.address and not (at_home(self.address[0]) or ipaddress.ip_address(self.address[0]).is_loopback):
            raise Trouble("That address is not a private one")
        return self.address or where()

    async def shut(self):
        """The port is closed, and what is open gets its last answer."""
        self.over = self.over or (503, "The PC has moved to another address.")
        if self.door:
            self.door.cancel()
            await asyncio.wait({self.door})
        if self.sock:
            self.sock.close()
        self.ring()
        for task in [*self.greets]:
            task.cancel()
        if self.runner:
            await self.runner.cleanup()
        for line in self.lines.values():
            if line.way:
                line.way.abort()
        self.lines.clear()
        self.at = self.door = self.sock = self.runner = self.code = None

    async def close(self, leaving=False):
        self.wanted, self.over = False, (503, "TerpPilot is closed on the PC.") if leaving else (401, "The phone remote is switched off.")
        with self.lock:
            self.code = self.pairing = None
            if self.job:
                self.halt(self.job.phone)
        self.ring()
        async with self.gate:
            if self.looks:
                self.looks.cancel()
            self.looks, self.why = None, ""
            await self.shut()
        self.told()

    async def look(self):
        """Once a second: is the PC locked, and can it hear. Every ten: is its address still the same and its network not a public one, does the certificate still hold, and which phones have not come for a month."""
        due, wrong = 0, None
        while True:
            try:
                self.sweep()
                if self.stale:
                    await self.loop.run_in_executor(self.quick, self.mend)
                far = time.monotonic() >= due
                if self.at:
                    try:
                        now = await self.loop.run_in_executor(self.quick, lambda: (self.desk.locked() is not False, bool(self.desk.hears())))
                    except Exception as e:      # that must not keep the rest from its turn
                        if type(e) is not wrong:                # once, not every second
                            logging.warning("phones: %s", type(e).__name__)
                        now, wrong = (True, False), type(e)
                    else:
                        wrong = None
                    if now != (self.shut_in, self.ears):
                        self.shut_in, self.ears = now
                        self.mark()
                if far and due:                 # not in the first round: open() is at it right now
                    for old in [p.id for p in self.phones.values() if time.time() - p.seen > DAYS * 86400]:
                        self.remove(old)
                    try:
                        place = await self.loop.run_in_executor(self.quick, self.place)
                    except Trouble:             # the network is a public one now: listen() finds that too, and says it
                        place = None
                    async with self.gate:
                        if self.wanted and (not self.at or not place or place[0] != self.at[0] or ipaddress.ip_network("/".join(place), strict=False) != self.net or self.ends - time.time() < RENEW):
                            await self.shut()
                            await self.listen()
                due = time.monotonic() + LOOK if far else due
            except Exception as e:              # this has to live on; what is wrong is in state() already
                due = time.monotonic() + LOOK
                if not isinstance(e, Trouble):
                    logging.warning("phones: %s", type(e).__name__)
            await asyncio.sleep(min(1, LOOK))
