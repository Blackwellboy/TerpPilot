"""What TerpPilot stays out of: password managers and the password dialogs of the system, always, and what the user calls private.

It is not read, not pictured, and nothing is pressed or typed there. No brain can change that. It can still be opened, moved and closed.

    Closed(path=None)           the user's list, kept in a file that nobody else can read. path=False: only in memory
      .is_private(thing, title="", url="")      thing: a Screen, a WindowInfo, or a name, a title or an address
      .cover(...)               the same, giving the entry (Shut) or None
      .add("Chase and Slack", find=None)        gives what to say. find("slack") -> ("Slack", "slack") or None, for installed apps
      .add_this(screen, app=False)  .remove(name)  .entry(name)  .list()  .told()  .names(title)
    check(screen, closed=None)  raises Trouble for all three kinds. For everybody who reads, pictures or presses
    why_not(screen, closed=None)    the same as a sentence, or None
    is_vault(bundle, app="")    vault_page(url, title)      system_ask(bundle, app="", title="")
"""
from __future__ import annotations

import json
import os
import re
import tempfile
import threading
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable
from urllib.parse import unquote, urlsplit

from .core import Trouble, flat, folder

TITLE = "(private)"             # what a brain is told instead of the title
NO = "that is private, so I stay out of it"
VAULT = "I stay out of password managers"
ASKING = "that is a password dialog of the system. Only you can answer it"
I = re.I


def words(text: str) -> list[str]:
    """Small letters without accents, signs or characters that nobody sees. "it's" stays one word."""
    t = "".join(c for c in unicodedata.normalize("NFKD", str(text or "").replace("’", "'")) if unicodedata.category(c) not in ("Mn", "Cf"))
    return re.sub(r"[^\w' ]+|_", " ", unicodedata.normalize("NFC", t).casefold()).split()


def joined(text: str) -> str:
    return " ".join(words(text))


FULL = "\ue0ff"          # more was read than is kept


class Heard:
    """The words of what was read in a job, each once, so that a long page that is looked at again and again pushes nothing out. When it is full, nothing is forgotten either: from then on every new word in an address is asked about."""
    MOST = 150_000

    def __init__(self) -> None:
        self._words: dict[str, None] = {}
        self._last, self._text = "", ""
        self.full = False

    def add(self, text: str) -> None:
        if not text or text == self._last or self.full:
            return
        self._last, n = text, len(self._words)
        self._words.update(dict.fromkeys(words(text)))
        if len(self._words) > self.MOST:
            self.full = True
        if len(self._words) != n:
            self._text = " ".join(self._words) + (" " + FULL if self.full else "")

    def __str__(self) -> str:
        return self._text


# ---- browsers ----

_BROWSER = re.compile(r"(?:^|[./_-])(?:firefox|librewolf|waterfox|floorp|zen(?:[-_.]?browser)?|zen_browser|icecat|palemoon|seamonkey|torbrowser|tor[- ]browser|mullvad[-_ .]?browser|chrome|chromium|ungoogled[-_]chromium|thorium|brave|vivaldi|opera|edge|epiphany|gnome[-_ ]web|falkon|qutebrowser|konqueror|midori|nyxt|min|angelfish|ladybird|helium|browser)(?:$|[./_ -])", I)
_NO_BROWSER = re.compile(r"file|disk|database|db[-_]?browser|image|gnomeweb\.chat|torrent", I)


def is_browser(bundle: str, app: str = "") -> bool:
    b = bundle.lower().removesuffix(".desktop")
    return bool(_BROWSER.search(b) and not _NO_BROWSER.search(b)) or not b and bool(_BROWSER.search(app))


# ---- password managers ----

_MAKERS = re.compile(r"1password|onepassword|agilebits|bitwarden|vaultwarden|goldwarden|lastpass|dashlane|nordpass|keepass|keeweb|keepersecurity|keeperpassword|keeper[ -]password|callpod|enpass|roboform|strongbox|buttercup|passbolt|padloc|psono|"
                     r"proton[._ -]?pass(?!enger)|passky|qtpass|password[ _-]?safe|passwordsafe|pwsafe|pw3270safe|password[ _-]?(?:manager|gorilla)|seahorse|kwallet|gnome[ _-]?keyring|"
                     r"world\.secrets|gnome[ _-]secrets|passwords and keys|kde ?wallet|\bauthy\b|belmoussaoui\.authenticator|gnome[ _-]?authenticator|otpclient|keysmith|ente[ ._-]?auth|io\.ente\.auth|2fast|yubico[ ._-]?(?:authenticator|yubioath)|yubioath", I)
_EXACT = {"secrets", "org.gnome.secrets", "gnome-secrets", "passwords", "org.gnome.passwords", "revelation", "figaro", "pass", "gopass", "gopass-ui", "authenticator", "com.apple.passwords", "in.sinew.enpass-desktop"}


def is_vault(bundle: str, app: str = "") -> bool:
    """An app is known by its desktop file or program, or by its name where the desktop tells no more."""
    b, a = (bundle or "").lower().removesuffix(".desktop").rsplit("/", 1)[-1], flat(app or "").lower()
    return bool(_MAKERS.search(b) or b in _EXACT or _MAKERS.search(a) or a in _EXACT)


# "password-manager" is the page of Chrome's own: chrome://password-manager.
_SITES = ("vault.bitwarden.com", "vault.bitwarden.eu", "passwords.google.com", "app.dashlane.com", "pass.proton.me", "app.nordpass.com", "online.roboform.com", "vault.zoho.com", "vault.zoho.eu", "app.keeweb.info", "web.enpass.io", "app.passbolt.com", "auth.ente.io", "password-manager")
_OWN = (".1password.com", ".1password.eu", ".1password.ca")
_OPEN = {"www", "support", "blog", "developer", "releases", "status", "watchtower", "community"}           # what 1Password shows to everybody
_PATHS = re.compile(r"(?:lastpass\.com/vault|(?:[\w-]+\.)?keepersecurity\.\w+(?:\.\w+)?/vault|icloud\.com/passwords|settings/(?:.*/)?(?:passwords|autofill/passwords|payments)|wallet/passwords|preferences/passwords|logins(?:/|$))", I)
# Somebody who runs one on a machine of their own has it under any address.
_TITLES = re.compile(r"\b(?:bitwarden web vault|vaultwarden web|google password manager|keeper vault|my vault\b.*\b(?:1password|lastpass|nordpass|dashlane|roboform|zoho))\b", I)
_HINTS = re.compile(r"passw|passkey|vault|warden|dashlane|lastpass|keeper|nordpass|proton pass|roboform|enpass|logins|zugangsdaten|mots de passe|contrase|senhas|palavras-passe|credenzial|密码|密碼|パスワード|пароли", I)
# Firefox and Chrome call the page so. It counts only while no address is known: an article can be called that as well.
_PLAIN = re.compile(r"(?:about:logins|(?:saved )?(?:logins(?: (?:&|and) passwords)?|passwords)|password manager|(?:zugangsdaten(?: (?:&|und) )?)?passw[oö]rter|identifiants(?: et mots de passe)?|mots de passe|(?:credenciales y )?contraseñas|(?:contas e )?senhas|(?:credenciais e )?palavras-passe|credenziali(?: e password)?|password|パスワード|密码|密碼|пароли)", I)
_NAME = re.compile(r"\s+[-–—|]\s+(?:mozilla |google |microsoft[ \u200b]*)?(?:firefox|chrome|chromium|brave|edge|vivaldi|opera|librewolf|zen(?: browser)?|web|waterfox|floorp|falkon|tor browser)(?: (?:private browsing|web browser|developer edition|nightly))?.*$", I)
# The little windows of their add-ons, which have an address that says nothing. Known by the number each has in the store.
_ADDONS = {"nngceckbapebfimnlniiiahkandclblb", "jbkfoedolllekgbhcbcoahefnbanhhlh", "aeblfdkhhhdcdjpifhhbdiojplfjncoa", "hdokiejnpimakedhajhdlcegeplioahd", "bbcinlkgjjkejfdpemiealijmmooekmp", "oboonakemofpalcgghocfoadofidjkkk", "pdffhmdngciaglkoonimfcmckehcpafo",
           "fdjamakpfbbddfjaooikfcpapjohcfmg", "ghmbeldphafepmbegfdlkpapadhbakde", "eiaeiblijfjekdanodkjadfinkhbfgcd", "pnlccmojcjkdelkhmhplmndbjpmjcibk", "bfogiafebfohielmmehodmfbbebbbpei"}


def hinted(title: str) -> bool:
    """Could it be one? Only then is it worth looking up the address again."""
    return bool(_HINTS.search(title or ""))


def vault_page(url: str, title: str = "") -> bool:
    """Is this page the inside of a password manager?"""
    title = "".join(c for c in str(title or "") if unicodedata.category(c) != "Cf")
    if _TITLES.search(title):
        return True
    t = unquote(str(url or "")).strip().lower()
    if not t:
        return bool(_PLAIN.fullmatch(flat(_NAME.sub("", title))))
    if t.startswith(("about:logins", "about:passwords")):
        return True
    t = re.sub(r"^(chrome|edge|brave|vivaldi|opera|chromium|about):/*(?=\w)", r"\1://", t.removeprefix("view-source:"))
    try:
        c = urlsplit(t if "//" in t else "https://" + t)
        h = (c.hostname or "").rstrip(".")
    except ValueError:
        return False
    if not h:
        return False
    if c.scheme.endswith("extension"):
        return h in _ADDONS or bool(_MAKERS.search(title))
    if any(h == s or h.endswith("." + s) for s in _SITES):
        return True
    for own in _OWN:
        if h.endswith(own):
            return h.removesuffix(own) not in _OPEN
    return bool(_PATHS.match(h.removeprefix("www.") + c.path))


# ---- the system asking for a password ----

_ASKS = re.compile(r"polkit|policykit|pinentry|ask-?pass|gksu(?:do)?\b|kdesu(?:do)?\b|\bkdesu|lxqt-sudo|lxsudo|\bbeesu|gcr\d?-prompter|keyring\.systemprompter|gnome-keyring|kwalletd|ksecretd|kscreenlocker|swaylock|hyprlock|i3lock|xscreensaver|gnome-screensaver|cinnamon-screensaver|mate-screensaver|light-locker|xsecurelock|"
                   r"^gdm|^sddm|lightdm|greeter|gtklock|waylock|kcheckpass|kde_?password|org\.kde\.kpasswdserver|kpasswdserver|systemd-ask|systemd-tty-ask|fprintd|u2f-?(?:ui|touch)|xdg-credentials", I)
_ASKED = re.compile(r"\W*(?:authentication (?:is )?(?:required|needed)|authenticate|unlock (?:(?:login |default )?keyring|(?:kde )?wallet|private key|ssh key).*|kde ?wallet(?: service| wizard)?|enter (?:your )?(?:password|passphrase|pin).*|passphrase(?: required)?|password (?:required|needed)|administrator (?:password|rights) .*|\[?sudo\]?\b.*password.*|"
                    r"legitimierung (?:ist )?(?:erforderlich|benötigt)|authentifizierung (?:ist )?(?:erforderlich|benötigt)|identifizierung erforderlich|authentification (?:est )?(?:requise|nécessaire)|se requiere autenticación|(?:es )?necesari[ao] autenticarse|autenticación (?:requerida|necesaria)|(?:é necessária )?(?:a )?autenticação(?: (?:é )?(?:necessária|requerida|exigida))?|(?:è richiesta l['’])?autenticazione(?: (?:è )?(?:richiesta|necessaria))?|autenticazione)\W*", I)


def system_ask(bundle: str, app: str = "", title: str = "", browser: bool | None = None) -> bool:
    """A window in which the system wants a password: polkit, sudo with a window, a keyring, GnuPG, SSH, a locked screen. A page that only calls itself so is none."""
    if _ASKS.search((bundle or "").lower()) or _ASKS.search(app or ""):
        return True
    return not (is_browser(bundle or "", app) if browser is None else browser) and bool(_ASKED.fullmatch(flat(title or "")))


# ---- what the user keeps to themselves ----

_ADDRESS = re.compile(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+", I)
# Apps whose names stand in many a title of a page.
_COMMON = {"notes", "messages", "files", "music", "photos", "calendar", "mail", "maps", "clock", "contacts", "settings", "text editor", "videos", "weather", "calculator", "terminal", "software", "discover", "web", "camera", "help", "fonts", "books", "news", "image viewer", "document viewer", "documents", "tasks", "to do", "chat", "store", "code"}


def core(site: str) -> str:
    """The part of an address that people say: "chase" in secure.chase.com, "bbc" in bbc.co.uk."""
    p = site.lower().split(".")[:-1]
    while len(p) > 1 and p[-1] in ("co", "com", "org", "net", "ac", "gov", "edu"):
        p.pop()
    return p[-1] if p else site


def is_site(t: str) -> bool:
    return bool(_ADDRESS.fullmatch(t or "")) and not re.fullmatch(r"[\d.]+", t)


def site(url: str) -> str:
    """"https://www.chase.com/login" is chase.com."""
    try:
        h = (urlsplit(url if "//" in url else "https://" + url).hostname or "").lower().rstrip(".")
    except ValueError:
        return ""
    return h.removeprefix("www.")


@dataclass(frozen=True)
class Shut:
    """An app or a site the user keeps to themselves."""
    name: str                   # as the user says it: "Chase", "chase.com", "Slack"
    bundle: str = ""            # the app, if one is called so

    @property
    def id(self) -> str:
        return joined(self.name)

    def covers(self, app: str, bundle: str, title: str, url: str, browser: bool) -> bool:
        """The app, its site, and every page with that name in its title. If no app is called so, other windows with it in their title as well: a statement in a PDF viewer, for instance."""
        bare = lambda b: b.lower().removesuffix(".desktop")
        if self.bundle and bundle and bare(self.bundle) == bare(bundle):
            return True
        host, own = site(url), joined(app)

        def titled(want: str) -> bool:      # the app's own name in the title says nothing about the page: "News - Google Chrome"
            t = f" {joined(title)} "
            return bool(want) and f" {want} " in (t.replace(f" {own} ", " ¦ ") if own else t)
        if is_site(self.name):
            want = self.name.lower().removeprefix("www.")
            if host:
                return host == want or host.endswith("." + want)
            return browser and titled(joined(core(want)))           # the address is not known yet
        want = self.id
        if not want:
            return False
        if own == want:
            return True
        if browser:
            if any(p.replace("-", "") == want.replace(" ", "") for p in host.split(".")[:-1]):
                return True
            return not (self.bundle and want in _COMMON) and titled(want)       # "Notes" and "Messages" stand in many titles
        return not self.bundle and titled(want)


MANAGER = Shut("password managers")         # always on the list, also as pages


def _facts(thing: Any, title: str, url: str) -> tuple[str, str, str, str, bool]:
    """app, bundle, title, url, and is it a browser?"""
    if isinstance(thing, str) or thing is None:
        t = thing or ""
        address = url or (t if "://" in t or t.lower().startswith("about:") or is_site(t) and not title else "")
        return ("" if address == t else t), "", title or ("" if address == t else t), address, True
    get = lambda k: str(getattr(thing, k, "") or "")
    app, bundle = get("app"), get("bundle")
    web = getattr(thing, "is_browser", None)
    # A window that hides its title for this very reason may tell the real one to us.
    return app, bundle, title or get("heading") or get("title"), url or get("url"), is_browser(bundle, app) if web is None else bool(web)


class Closed:
    """The user's list."""

    def __init__(self, path: Any = None, entries: Iterable[Shut] = ()):
        self._lock = threading.RLock()
        self._path = None if path is False else Path(path) if path else folder("data") / "private.json"
        self._list: list[Shut] = list(entries)
        self._stamp: Any = None
        self.trouble = ""               # why the file could not be read or written, for whoever shows it
        self.load()

    # -- the file

    def load(self) -> None:
        """Reads it if it changed. What was private stays private when the file is damaged or cannot be read."""
        if not self._path:
            return
        with self._lock:
            try:
                st = os.stat(self._path)
                stamp = (st.st_mtime_ns, st.st_size, st.st_ino)
            except FileNotFoundError:
                if self._stamp is not None and self._list:          # it went away while we run: nobody of ours does that
                    self._stamp = None
                    self.save()
                return
            except OSError as e:
                self.trouble = str(e)
                return
            if stamp == self._stamp:
                return
            try:
                raw = self._path.read_text("utf-8", "replace")
            except OSError as e:
                self.trouble = str(e)
                return
            self._stamp = stamp
            try:
                all_ = json.loads(raw)
                if not isinstance(all_, list):
                    raise ValueError("no list")
                read = [Shut(flat(str(e.get("name") or "")), str(e.get("bundle") or "")) if isinstance(e, dict) else Shut(flat(str(e))) for e in all_]
                self._list, self.trouble = [e for e in read if e.id], ""
            except ValueError:
                # The names that can still be made out, and all those that were known.
                found = [Shut(json.loads(m[1])) for m in re.finditer(r'"name"\s*:\s*("(?:[^"\\\n]|\\.)*")', raw) if _loads(m[1])]
                have = {e.id for e in self._list}
                self._list += [e for e in found if e.id and e.id not in have]
                self.trouble = f"{self._path} is damaged. I kept what could be read"
                try:
                    self._path.with_suffix(".damaged").write_bytes(raw.encode("utf-8"))
                    os.chmod(self._path.with_suffix(".damaged"), 0o600)
                except OSError:
                    pass

    def save(self) -> bool:
        if not self._path:
            return True
        with self._lock:
            try:
                self._path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                fd, name = tempfile.mkstemp(dir=self._path.parent, prefix=".private")       # 0600 from the start
                try:
                    with os.fdopen(fd, "w", encoding="utf-8") as f:
                        json.dump([{"name": e.name, **({"bundle": e.bundle} if e.bundle else {})} for e in self._list], f, ensure_ascii=False, indent=1)
                        f.flush()
                        os.fsync(f.fileno())
                    os.replace(name, self._path)
                except BaseException:
                    if os.path.exists(name):
                        os.unlink(name)
                    raise
                st = os.stat(self._path)
                self._stamp, self.trouble = (st.st_mtime_ns, st.st_size, st.st_ino), ""
                return True
            except OSError as e:
                self.trouble = f"I could not save what is private: {e.strerror or e}"
                return False

    # -- asking

    @property
    def all(self) -> list[Shut]:
        with self._lock:
            self.load()
            return list(self._list)

    @all.setter
    def all(self, entries: Iterable[Shut]) -> None:
        with self._lock:
            self._list = list(entries)
            self.save()

    def cover(self, thing: Any = None, title: str = "", url: str = "") -> Shut | None:
        app, bundle, title, url, web = _facts(thing, title, url)
        named = isinstance(thing, str)
        for e in self.all:
            if named and self._called(e, thing) or e.covers(app, bundle, title, url, web):
                return e
        if is_vault(bundle, app) or web and vault_page(url, "" if named and app == title and not hinted(title) else title):
            return MANAGER
        return None

    @staticmethod
    def _called(e: Shut, name: str) -> bool:
        want = joined(name)
        return bool(want) and (e.id == want or is_site(e.name) and joined(core(e.name)) == want)

    def is_private(self, thing: Any = None, title: str = "", url: str = "") -> bool:
        return self.cover(thing, title, url) is not None

    def names(self, title: str) -> bool:
        """For a name on its own: a tab, or a line in the History menu."""
        return any(e.covers("", "", title, "", True) for e in self.all) or vault_page("", title)

    def entry(self, name: str) -> Shut | None:
        """The one on the list that goes by this name."""
        want = flat(name)
        return next((e for e in self.all if self._called(e, want) or site(want) == e.name.lower() or e.bundle and e.bundle.lower() == want.lower()), None)

    def list(self) -> list[str]:
        return [e.name for e in self.all]

    def told(self) -> str:
        a = self.list()
        return "I stay out of password managers" + (", and out of " + (", ".join(a[:-1]) + " and " if len(a) > 1 else "") + a[-1] + "." if a else ". To add an app or a site, say “never look at” and its name.")

    # -- changing it. Each gives what to say

    def add(self, said: str, find: Callable[[str], Any] | None = None) -> str:
        """By its name, as it is said or typed: an app, an address, or a word that stands in the title."""
        name = flat("".join(c for c in str(said or "") if unicodedata.category(c) not in ("Cf", "Cc") or c.isspace()))[:80]
        w = words(name)
        if find and w and (a := find(name)):
            return self._add(Shut(a[0], a[1] or ""))
        if " " not in name and is_site(site(name)):
            return self._add(Shut(site(name)))
        parts = [p for p in re.split(r",? and |, ", name, flags=I) if words(p)]         # "Chase and Slack" are two, unless something is called that
        if len(parts) > 1:
            return " ".join(self.add(p, find) for p in parts)
        if len("".join(w)) < 3 or len(w) > 5 or joined(name) in ("this", "that", "everything", "anything", "the screen", "you", "them", "him", "her"):
            raise Trouble("say the name of an app or a site")
        return self._add(Shut(name[:1].upper() + name[1:] if name[:1].islower() else name))

    def add_this(self, screen: Any, app: bool = False) -> str:
        """The window in front: the site if it is a browser, or the app."""
        if screen is None:
            raise Trouble("there is no window in front")
        if c := self.cover(screen):
            return f"I already stay out of {c.name}."
        if app or not getattr(screen, "is_browser", False):
            return self._add(Shut(screen.app or screen.bundle, screen.bundle))
        s = site(getattr(screen, "url", "") or getattr(screen, "host", "") or "")
        if not is_site(s):
            raise Trouble("I can't see which site this is. Say “never look at” and its name")
        return self._add(Shut(s))

    def _add(self, e: Shut) -> str:
        with self._lock:
            self.load()
            if any(x.id == e.id for x in self._list):
                return f"I already stay out of {e.name}."
            self._list.append(e)
            kept = self.save()
        says = f"Okay, from now on I stay out of {e.name}." if e.bundle or is_site(e.name) else f"Okay, from now on I stay out of every window and page with “{e.name}” in its name."
        return says if kept else says + f" But only until I am closed: {self.trouble}."

    def remove(self, name: str) -> str:
        with self._lock:
            e = self.entry(name if isinstance(name, str) else name.name)
            if e is None:
                raise Trouble(f"{json.dumps(str(getattr(name, 'name', name))[:60], ensure_ascii=False)} is not on the list of what is private")
            self._list = [x for x in self._list if x.id != e.id]
            self.save()
        return f"Okay, I look at {e.name} again."


def _loads(t: str) -> bool:
    try:
        return isinstance(json.loads(t), str)
    except ValueError:
        return False


def why_not(thing: Any, closed: Closed | None = None) -> str | None:
    """Why this window is left alone, or None."""
    if thing is None:
        return None
    app, bundle, title, url, web = _facts(thing, "", "")
    if isinstance(thing, str):
        web = False
    if system_ask(bundle, app, title, web):
        return ASKING
    if is_vault(bundle, app) or web and vault_page(url, title):
        return VAULT
    if closed is not None and (c := closed.cover(thing)):
        return VAULT if c is MANAGER else NO
    return None


def check(thing: Any, closed: Closed | None = None) -> None:
    if why := why_not(thing, closed):
        raise Trouble(why)
