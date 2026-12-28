"""What is left alone: password managers, the password dialogs of the system, and what the user calls private."""
import json
import os
import stat
import sys
from pathlib import Path
from types import SimpleNamespace as Win

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp import closed as c                        # noqa: E402
from terp.closed import Closed, Shut                # noqa: E402
from terp.core import Trouble, WindowInfo           # noqa: E402

ZW = "\u200b"


def app(name, bundle, title="", **more): return Win(app=name, bundle=bundle, title=title, url=more.pop("url", ""), is_browser=more.pop("web", False), **more)
def page(url="", title="", name="Firefox", bundle="org.mozilla.firefox"): return app(name, bundle, title, url=url, web=True)


# ---- password managers

@pytest.mark.parametrize("u", ["https://vault.bitwarden.com/#/vault", "https://my.1password.com/app", "https://acme.1password.com/home", "https://passwords.google.com/", "https://lastpass.com/vault/", "https://www.lastpass.com/vault", "https://keepersecurity.eu/vault/", "chrome://password-manager/passwords", "about:logins", "ABOUT:LOGINS?filter=x", "https://pass.proton.me/u/0", "edge://settings/passwords", "edge://wallet/passwords",
                               "brave://password-manager/passwords", "chrome:password-manager", "chrome://settings/passwords", "chrome://settings/autofill/passwords", "https://VAULT.bitwarden.COM:443/", "https://vault.bitwarden.com./", "view-source:https://vault.bitwarden.com/", "chrome-extension://nngceckbapebfimnlniiiahkandclblb/popup/index.html"])
def test_pages(u):
    assert c.vault_page(u) and Closed(False).cover(page(u)) is c.MANAGER and c.why_not(page(u)) == c.VAULT
    assert Closed(False).is_private(u)


@pytest.mark.parametrize("u", ["https://bitwarden.com/pricing", "https://support.1password.com/", "https://www.lastpass.com/pricing", "https://en.wikipedia.org/wiki/Password_manager", "https://example.com/vault", "https://vault.bitwarden.com.evil.example/", "https://example.com/?to=vault.bitwarden.com", "about:blank", "http://[bad"])
def test_pages_about_them(u):
    assert not c.vault_page(u, "Best password managers") and Closed(False).cover(page(u, "Best password managers")) is None


def test_on_a_machine_of_their_own():
    assert c.vault_page("https://pw.home.arpa/", "Vaults | Bitwarden Web vault") and c.vault_page("moz-extension://0a1b/popup.html", "Bitwarden") and not c.vault_page("moz-extension://0a1b/x.html", "Dark Reader")
    assert c.vault_page("https://pw.home.arpa/", f"Vaults | Bit{ZW}warden Web vault")


@pytest.mark.parametrize("t", ["Passwords — Mozilla Firefox", "Passwörter — Mozilla Firefox", "Zugangsdaten & Passwörter — Mozilla Firefox", "Mots de passe — Mozilla Firefox", "Contraseñas - Google Chrome", "Senhas - Google Chrome", "Password Manager - Google Chrome", "Logins & Passwords — Mozilla Firefox"])
def test_by_title_while_no_address_is_known(t):
    assert c.vault_page("", t) and Closed(False).cover(WindowInfo(1, "Firefox", t, bundle="org.mozilla.firefox"))
    assert not c.vault_page("https://example.com/help", t)


@pytest.mark.parametrize("b", ["org.keepassxc.KeePassXC", "keepassxc", "keepass2", "com.bitwarden.desktop", "bitwarden", "1password", "com.onepassword.OnePassword", "org.gnome.seahorse.Application", "seahorse", "org.kde.kwalletmanager5", "kwalletmanager", "org.gnome.World.Secrets", "me.proton.Pass", "proton-pass", "protonpass", "io.enpass.Enpass", "enpass", "com.dashlane.dashlane", "nordpass", "com.belmoussaoui.Authenticator",
                               "/usr/bin/keepassxc", "org.keepassxc.KeePassXC.desktop", "qtpass", "buttercup-desktop"])
def test_apps(b):
    assert c.is_vault(b) and c.why_not(app("X", b)) == c.VAULT and Closed(False).is_private(app("X", b))
    with pytest.raises(Trouble):
        c.check(WindowInfo(1, "X", "anything", bundle=b))


def test_apps_by_name():
    for n in ("KeePassXC", "Bitwarden", "Passwords and Keys", "1Password", "Proton Pass", "KDE Wallet Manager", "Password Safe", "Secrets"):
        assert c.is_vault("", n) and Closed(False).is_private(n), n
    for n in ("Notes", "Firefox", "Files", "Compass", "org.gnome.TextEditor", "Passenger", "Secret Santa", "Text Editor"):
        assert not c.is_vault(n) and not c.is_vault("", n), n


def test_only_in_a_browser():
    assert Closed(False).cover(app("Notes", "org.gnome.notes", "Bitwarden Web vault")) is None


# ---- the system asks for a password

@pytest.mark.parametrize("b", ["polkit-gnome-authentication-agent-1", "org.kde.polkit-kde-authentication-agent-1", "polkit-mate-authentication-agent-1", "lxqt-policykit-agent", "lxpolkit", "hyprpolkitagent", "pinentry-gnome3", "pinentry-qt", "ksshaskpass", "ssh-askpass", "gcr-prompter", "org.gnome.keyring.SystemPrompter", "lxqt-sudo", "kdesu", "gksudo", "kwalletd6", "swaylock", "kscreenlocker_greet"])
def test_system_dialogs(b):
    assert c.system_ask(b) and c.why_not(app("X", b)) == c.ASKING


@pytest.mark.parametrize("t", ["Authentication Required", "Authentication required", "Authenticate", "Unlock Login Keyring", "KDE Wallet Service", "Legitimierung erforderlich", "Authentifizierung erforderlich", "Authentification requise", "Se requiere autenticación", "Autenticação necessária", "Autenticazione richiesta"])
def test_system_dialogs_by_title(t):
    assert c.why_not(app("gnome-shell", "gnome-shell", t)) == c.ASKING and c.why_not(page("https://example.com", t)) is None


def test_no_system_dialog():
    for t in ("Two-factor authentication guide.pdf", "Password policy.odt", "Authentication notes"):
        assert c.why_not(app("Document Viewer", "org.gnome.evince", t)) is None


# ---- what the user says

def hit(s, name, bundle, title, url="", web=False): return s.covers(name, bundle, title, url, web)


def test_sites():
    s, chrome = Shut("chase.com"), "Google Chrome"
    for u in ("https://chase.com", "https://www.chase.com/login?x=1", "https://secure.chase.com/a", "http://CHASE.com:443/", "https://chase.com./"):
        assert hit(s, chrome, "g", "Sign in", u, True), u
    for u in ("https://purchase.com", "https://chase.com.example.org", "https://example.org/?to=chase.com", "https://chase.community"):
        assert not hit(s, chrome, "g", "Chase review", u, True), u
    assert hit(s, chrome, "g", "Chase: accounts - Google Chrome", web=True) and not hit(s, chrome, "g", "Weather - Google Chrome", web=True)       # no address yet
    assert not hit(s, "Document Viewer", "p", "Chase.pdf") and c.core("bbc.co.uk") == "bbc" and c.core("secure.chase.com") == "chase"


def test_names():
    s = Shut("Chase")
    assert hit(s, "Firefox", "f", "Accounts", "https://secure.chase.com/", True) and hit(s, "Firefox", "f", "Chase statement", "https://mail.example.com", True) and hit(s, "Document Viewer", "p", "Chase statement.pdf")
    assert hit(s, "Document Viewer", "p", f"Cha{ZW}se statement.pdf") and hit(s, "Document Viewer", "p", "CHASE_statement.pdf")
    assert not hit(s, "Document Viewer", "p", "Purchases.pdf") and not hit(s, "Firefox", "f", "Purchase", "https://purchase.com", True)
    k, n = Shut("Slack", "com.slack.Slack"), Shut("Notes", "org.gnome.Notes")
    assert hit(k, "Slack", "com.slack.slack.desktop", "general") and hit(k, "Firefox", "f", "general", "https://app.slack.com/x", True) and not hit(k, "Mail", "m", "Slack invite")
    assert hit(n, "Notes", "org.gnome.notes", "") and not hit(n, "Firefox", "f", "Release notes", "https://example.com", True)
    assert not hit(Shut("Google"), "Google Chrome", "g", "News - Google Chrome", "https://news.example.com", True)


APPS = {"slack": ("Slack", "com.slack.slack"), "research and development": ("Research and Development", "rd")}
def find(n): return APPS.get(n.lower())


def test_kept(tmp_path):
    f = tmp_path / "a" / "private.json"
    a = Closed(f)
    assert a.add("slack and chase.com", find) == "Okay, from now on I stay out of Slack. Okay, from now on I stay out of chase.com."
    assert "already" in a.add("Slack", find) and "Research and Development" in a.add("research and development", find) and "in its name" in a.add("my bank")
    for bad in ("ab", "  ", "", ZW, "this", "everything", "one two three four five six"):
        with pytest.raises(Trouble):
            a.add(bad)
    assert stat.S_IMODE(os.stat(f).st_mode) == 0o600
    b = Closed(f)
    assert b.list() == ["Slack", "chase.com", "Research and Development", "My bank"] and b.all[0].bundle == "com.slack.slack"
    assert b.is_private("chase") and b.is_private("SLACK") and b.is_private("https://secure.chase.com/x") and not b.is_private("Mail") and b.entry("chase").name == "chase.com"
    assert b.remove("slack") == "Okay, I look at Slack again." and "Slack" not in a.list()          # the other one sees it, too
    with pytest.raises(Trouble):
        b.remove("Slack")
    with pytest.raises(Trouble):
        b.remove("password managers")
    assert "chase.com" in b.told() and "password managers" in Closed(False).told() and [x for x in os.listdir(f.parent) if x != "private.json"] == []


def test_a_damaged_file_opens_nothing(tmp_path):
    f = tmp_path / "private.json"
    a = Closed(f)
    a.add("Chase")
    f.write_text('[{"name": "Chase"}, {"name": "Sla', "utf-8")
    assert a.is_private("Chase") and a.trouble and Closed(f).is_private("Chase")
    f.write_text("nonsense")
    os.utime(f, (1, 1))
    assert a.is_private("Chase")
    f.unlink()
    assert a.is_private("Chase") and json.loads(f.read_text())[0]["name"] == "Chase"
    f.write_text('["Signal", {"name": "Tresorit", "more": 1}, 5, null, {"name": ""}]')
    assert Closed(f).list()[:2] == ["Signal", "Tresorit"]


def test_it_says_when_it_could_not_be_saved(tmp_path):
    (tmp_path / "file").write_text("")
    a = Closed(tmp_path / "file" / "private.json")
    assert "only until" in a.add("Chase") and a.is_private("Chase")


def test_this_window():
    a = Closed(False)
    assert a.add_this(page("https://www.chase.com/a")) == "Okay, from now on I stay out of chase.com." and "already" in a.add_this(page("https://www.chase.com/b"))
    assert "Signal" in a.add_this(app("Signal", "org.signal.signal")) and "Firefox" in a.add_this(page("https://x.example"), app=True)
    for w in (page(""), None):
        with pytest.raises(Trouble):
            Closed(False).add_this(w)


def test_windows():
    a = Closed(False, [Shut("Chase"), Shut("Slack", "com.slack.slack")])
    assert a.is_private(WindowInfo(1, "Document Viewer", "Chase statement.pdf", bundle="org.gnome.evince")) and a.is_private(WindowInfo(1, "Slack", "", bundle="com.slack.slack")) and not a.is_private(WindowInfo(1, "Files", "Home", bundle="org.gnome.nautilus"))
    assert a.names("Chase: accounts") and a.names("Passwords") and not a.names("Weather")
    with pytest.raises(Trouble, match="private"):
        c.check(app("Slack", "com.slack.slack"), a)
    c.check(app("Slack", "com.slack.slack"))
    assert a.cover(None) is None


def test_browsers():
    for b in ("firefox", "org.mozilla.firefox", "firefox-esr", "google-chrome", "com.google.Chrome.desktop", "chromium-browser", "brave-browser", "microsoft-edge", "org.gnome.epiphany", "vivaldi-stable", "org.qutebrowser.qutebrowser", "librewolf", "zen", "app.zen_browser.zen", "opera", "falkon"):
        assert c.is_browser(b), b
    for b in ("org.gnome.nautilus", "slack", "filebrowser", "org.sqlitebrowser.sqlitebrowser", "minecraft", "thunderbird", "gnome-terminal"):
        assert not c.is_browser(b), b
