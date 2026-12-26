"""Finding, naming and starting apps, with .desktop files made here. Nothing opens a window."""
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from terp import apps as A
from terp.apps import Ambiguous, App, Apps, address, plain, program, split_exec
from terp.core import Trouble


@pytest.fixture
def pc(tmp_path, monkeypatch):
    """A PC with nothing on it. pc(id, "Name=…", …) installs an app."""
    home, share, prog = tmp_path / "home", tmp_path / "share", tmp_path / "bin"
    for d in (home / ".local/share/applications", share / "applications", prog):
        d.mkdir(parents=True)
    for k in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "LANGUAGE", "LC_ALL", "LC_MESSAGES", "BROWSER", "XDG_SESSION_DESKTOP", "DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR"):
        monkeypatch.delenv(k, raising=False)
    for k, v in dict(HOME=home, XDG_DATA_DIRS=share, XDG_CONFIG_DIRS=tmp_path / "etc", TERPPILOT_APPS_ONLY="1", LANG="C.UTF-8", XDG_CURRENT_DESKTOP="", PATH=f"{prog}:/usr/bin:/bin").items():
        monkeypatch.setenv(k, str(v))
    monkeypatch.setattr(A.os.path, "realpath", lambda p, real=os.path.realpath: "/usr/bin/none" if "x-terminal-emulator" in str(p) else real(p))

    def add(id, *lines, user=False, exec=None):
        run = prog / (exec or id.rsplit(".", 1)[-1].lower())
        if not run.exists():
            run.write_text("#!/bin/sh\nexit 0\n")
            run.chmod(0o755)
        text = "\n".join(lines)
        if "Exec=" not in text:
            text += f"\nExec={run.name} %U"
        at = (home / ".local/share" if user else share) / "applications" / f"{id}.desktop"
        at.parent.mkdir(parents=True, exist_ok=True)
        at.write_text("# made by a test\n[Desktop Entry]\nType=Application\n" + text + "\n\n[Desktop Action x]\nName=Not this\nExec=nor-this\n")
        return at
    add.home, add.bin, add.share = home, prog, share
    return add


@pytest.fixture
def full(pc):
    web = "MimeType=text/html;x-scheme-handler/http;x-scheme-handler/https;"
    pc("firefox", "Name=Firefox Web Browser", "GenericName=Web Browser", "Categories=Network;WebBrowser;", web)
    pc("google-chrome", "Name=Google Chrome", "GenericName=Web Browser", "Categories=Network;WebBrowser;", web, "StartupWMClass=Google-chrome")
    pc("code", "Name=Visual Studio Code", "Categories=Development;IDE;", "Keywords=vscode;", "StartupWMClass=Code")
    pc("org.gnome.Nautilus", "Name=Files", "Categories=GNOME;FileManager;", "MimeType=inode/directory;", "Exec=nautilus --new-window %U", exec="nautilus")
    pc("org.gnome.Calculator", "Name=Calculator", "Categories=Calculator;", "Exec=gnome-calculator", exec="gnome-calculator")
    pc("org.kde.kcalc", "Name=KCalc", "GenericName=Scientific Calculator", "Categories=Calculator;")
    pc("org.kde.kate", "Name=Kate", "GenericName=Advanced Text Editor", "Categories=TextEditor;")
    pc("org.gnome.Terminal", "Name=Terminal", "Categories=TerminalEmulator;", "Exec=gnome-terminal", exec="gnome-terminal")
    pc("libreoffice-writer", "Name=LibreOffice Writer", "Exec=libreoffice --writer %U", exec="libreoffice")
    pc("libreoffice-calc", "Name=LibreOffice Calc", "Keywords=spreadsheet;sheet;", "Exec=libreoffice --calc %U", exec="libreoffice")
    pc("org.gnome.Settings", "Name=Settings", "OnlyShowIn=GNOME;", "Categories=Settings;", exec="settings")
    pc("systemsettings", "Name=System Settings", "OnlyShowIn=KDE;", "Categories=Settings;")
    return Apps()


@pytest.mark.parametrize("said, id", [
    ("Firefox", "firefox"), ("the firefox app", "firefox"), ("chrome", "google-chrome"), ("Google Chrome", "google-chrome"), ("vs code", "code"), ("VSCode", "code"), ("V S Code", "code"), ("visual studio code", "code"),
    ("files", "org.gnome.Nautilus"), ("file manager", "org.gnome.Nautilus"), ("nautilus", "org.gnome.Nautilus"), ("no till us", "org.gnome.Nautilus"), ("the calculator", "org.gnome.Calculator"), ("k calc", "org.kde.kcalc"),
    ("Cate", "org.kde.kate"), ("terminal", "org.gnome.Terminal"), ("console", "org.gnome.Terminal"), ("word", "libreoffice-writer"), ("libra office writer", "libreoffice-writer"), ("calc", "libreoffice-calc"), ("spreadsheet", "libreoffice-calc"),
    ("fire fox", "firefox"), ("text editor", "org.kde.kate"), ("scientific calculator", "org.kde.kcalc")])
def test_names(full, said, id):
    assert full.find(said).id == id


@pytest.mark.parametrize("said", ["", "google", "app", "the", "flying carpet", "send", "text", "xx", "../../bin/sh", "/usr/bin/kate", "sh -c ls", "settings", "a" * 200, "http://firefox"])
def test_no_app(full, said):
    assert full.find(said) is None


def test_two_equal_ones_are_asked_about(full):
    with pytest.raises(Ambiguous) as e:
        full.find("browser")
    assert "Firefox Web Browser" in str(e.value) and "Google Chrome" in str(e.value) and "—" not in str(e.value)
    with pytest.raises(Trouble):
        full.browse("https://example.com")
    with pytest.raises(Ambiguous):
        full.find("libreoffice")


def test_the_open_one_decides(full):
    full.running = lambda: [full.get("google-chrome"), None]
    assert full.find("browser").id == "google-chrome"
    full.running = lambda: [full.get("firefox")]
    assert full.find("browser").id == "firefox"             # not remembered from before
    assert full.find("Fire Web Br").id == "firefox"         # half heard


def test_default_browser(full, pc, monkeypatch):
    conf = pc.home / ".config"
    conf.mkdir()
    (conf / "mimeapps.list").write_text("[Added Associations]\nx-scheme-handler/https=firefox.desktop;\n[Default Applications]\nx-scheme-handler/https=gone.desktop;google-chrome.desktop;\n")
    assert full.browser().id == full.find("the browser").id == "google-chrome"
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "KDE")
    (conf / "kde-mimeapps.list").write_text("[Default Applications]\nx-scheme-handler/https=firefox.desktop\n")
    assert full.browser().id == "firefox" and full.find("browser").id == "firefox"


def test_settings_belong_to_the_desktop(full, monkeypatch):
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "ubuntu:GNOME")
    assert full.find("settings").id == "org.gnome.Settings"
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "KDE")
    assert full.find("settings").id == "systemsettings"
    assert full.find("system preferences").id == "systemsettings"


def test_what_is_not_shown(pc):
    pc("a", "Name=Alpha Tool", "NoDisplay=true")
    pc("b", "Name=Beta Tool", "Hidden=true")
    pc("c", "Name=Gamma Tool", "TryExec=not-there-at-all")
    pc("d", "Name=Delta Tool", "Exec=not-there-either")
    pc("e", "Name=Epsilon Tool", "OnlyShowIn=KDE;")
    pc("g", "Name=Zeta Tool", "Exec=env A=1 not-there")
    pc("f", "Name=Omega Tool")
    a = Apps()
    assert [x.id for x in a.all()] == ["f"]
    assert a.get("a").hidden and a.owner(0, "a").id == "a"  # but its window is still known


def test_the_users_own_wins(pc):
    pc("x", "Name=From The System")
    pc("x", "Name=My Own", user=True)
    pc("y", "Name=Taken Away")
    pc("y", "Name=Taken Away", "Hidden=true", user=True)
    pc("kde/deep", "Name=Deep One", exec="deep")
    assert sorted((x.id, x.name) for x in Apps().all()) == [("kde-deep", "Deep One"), ("x", "My Own")]


def test_same_app_twice(pc):
    pc("firefox", "Name=Firefox", exec="firefox")
    pc("org.mozilla.firefox", "Name=Firefox", "Exec=flatpak run --command=firefox org.mozilla.firefox @@u %u @@", exec="flatpak")
    a = Apps()
    assert a.find("firefox").name == "Firefox"
    a.running = lambda: [a.get("org.mozilla.firefox")]
    assert a.find("firefox").id == "org.mozilla.firefox"


def test_other_languages(pc, monkeypatch):
    monkeypatch.setenv("LANG", "de_AT.UTF-8")
    pc("org.gnome.Calculator", "Name=Calculator", "Name[de]=Taschenrechner", "Name[fr]=Calculatrice", exec="gnome-calculator")
    pc("m", "Name=Music", "Name[de]=Müsik Spieler")
    a = Apps()
    assert a.find("Taschenrechner").name == "Taschenrechner" and a.find("calculator").id == "org.gnome.Calculator" and a.find("Calculatrice") is None and a.find("musik spieler").id == "m"


def test_new_and_removed_apps_are_seen_at_once(pc):
    a = Apps()
    assert a.find("newcomer") is None
    at = pc("new", "Name=Newcomer")
    assert a.find("newcomer").id == "new"
    at.unlink()
    assert a.find("newcomer") is None


def test_fast(full, pc):
    for n in range(300):
        pc(f"filler{n}", f"Name=Filler Program {n}", exec="filler")
    full.find("firefox")
    for name in ("firefox", "no till us", "flying carpet"):
        full.find(name)
        t = time.perf_counter()
        for _ in range(20):
            full.find(name)
        assert (time.perf_counter() - t) / 20 < .005


def test_exec_words():
    assert split_exec(r'"/opt/my app/run" --x "a \"b\" \$c" d') == ["/opt/my app/run", "--x", 'a "b" $c', "d"]
    assert split_exec('sh -c "unfinished') == []
    assert program(["env", "A=1", "-u", "B", "/usr/bin/foo"]) in ("foo", "B") and program(["/usr/bin/flatpak", "run", "--branch=stable", "org.x.Y", "@@u"]) == "org.x.Y" and program(["python3", "/usr/bin/tweaks"]) == "tweaks"
    app = App("x", "X", exec=["run", "--url=%u", "%i", "%c", "50%%"], icon="pic")
    assert A._expand(app, ["https://a.b/?q=$(id);%u"]) == ["run", "--url=https://a.b/?q=$(id);%u", "--icon", "pic", "X", "50%"]
    assert A._expand(App("x", "X", exec=["run"]), ["https://a.b"]) == ["run", "https://a.b"]
    assert A._expand(App("x", "X", exec=["run", "%f"]), ["file:///a%20b"]) == ["run", "/a b"]


@pytest.mark.parametrize("url, good", [
    ("example.com", "https://example.com"), ("https://a.b/c?d=e#f", "https://a.b/c?d=e#f"), ("HTTP://A.b", "http://A.b"), ("localhost:8080/x", "https://localhost:8080/x"), ("http://[::1]:80/", None), ("https://münchen.de/ü", "https://münchen.de/ü"),
    ("mailto:a@b.c?subject=Hi%20you&attach=/etc/passwd", "mailto:a@b.c?subject=Hi%20you"), ("mailto:a@b.c", "mailto:a@b.c"), ("mailto:a@b.c?to=x%0Abcc:y@z.w", "mailto:a@b.c"),
    ("file:///etc/passwd", None), ("javascript:alert(1)", None), ("/etc/passwd", None), ("--version", None), ("data:text/html,x", None), ("steam://run/1", None), ("https://u:p@a.b", None), ("https://a.b@c.d", None), ("ftp://a.b", None),
    ("https://a.b/x y", None), ("https://", None), ("", None), ("https://a.b/\n", "https://a.b/"), ("https://a.b/\nx", None), ("smb://x", None), ("chrome://settings", None), ("https://-x.y", None), ("vscode:extension/x", None), ("about:config", None)])
def test_addresses(url, good):
    if url == "http://[::1]:80/":
        assert address(url) == url or address(url) is None
    else:
        assert address(url) == good


def test_folders(full, pc):
    conf = pc.home / ".config"
    conf.mkdir()
    (conf / "user-dirs.dirs").write_text('XDG_DOWNLOAD_DIR="$HOME/Heruntergeladenes"\nXDG_DESKTOP_DIR="$HOME/"\nXDG_MUSIC_DIR="$HOME/Musik"\n')
    for d in ("Heruntergeladenes", "Documents", "Projects", ".secret", "Musik"):
        (pc.home / d).mkdir()
    f = full.folder
    assert f("downloads") == f("my Downloads folder") == f("heruntergeladenes") == pc.home / "Heruntergeladenes"
    assert f("documents") == pc.home / "Documents" and f("projects folder") == pc.home / "Projects" and f("home") == pc.home and f("music folder") == pc.home / "Musik"
    assert f("projects") is None and f("music") is None and f("desktop") is None and f("secret folder") is None and f("../etc folder") is None and f("pictures") is None


def test_starting(pc, monkeypatch):
    out = pc.home / "out"
    run = pc.bin / "probe"
    run.write_text(f'#!/bin/sh\n{{ for a in "$@"; do echo "arg $a"; done; ps -o sid= -p $$; echo "home $PWD"; env; }} > {out}.tmp; mv {out}.tmp {out}; echo noise; echo noise >&2\n')
    run.chmod(0o755)
    monkeypatch.setenv("VIRTUAL_ENV", "/opt/venv")
    monkeypatch.setenv("LD_PRELOAD", "/usr/lib/libnot-layer-shell.so")
    monkeypatch.setenv("TERPPILOT_SECRET", "x")
    pc("probe", "Name=Probe", "Exec=probe --flag %u", "Categories=WebBrowser;", "MimeType=text/html;x-scheme-handler/https;")
    a = Apps()
    s = a.browse("https://a.b/?x=$(touch%20bad);'&y", a.get("probe"), token="tok")
    end = time.time() + 5
    while not out.exists() and time.time() < end:
        time.sleep(.01)
    lines = out.read_text().splitlines()
    assert lines[:2] == ["arg --flag", "arg https://a.b/?x=$(touch%20bad);'&y"]
    assert int(lines[2]) == s.pid != os.getsid(0) and f"home {pc.home}" in lines and "XDG_ACTIVATION_TOKEN=tok" in lines
    assert not any(x.startswith(("VIRTUAL_ENV", "LD_PRELOAD", "TERPPILOT")) for x in lines)
    time.sleep(.2)
    assert not Path(f"/proc/{s.pid}").exists() and not s.failed          # no zombie


def test_start_that_fails(pc):
    pc("probe", "Name=Probe", "Exec=probe")
    a = Apps()
    app = a.get("probe")
    (pc.bin / "probe").unlink()
    with pytest.raises(Trouble, match="Probe could not be started"):
        a.start(app)


def test_chromium_is_told_to_speak(full, pc, monkeypatch):
    got = []
    monkeypatch.setattr(A, "_spawn", lambda argv, app, token="": got.append(argv))
    full.browse("https://a.b", full.get("google-chrome"))
    full.browse("https://a.b", full.get("firefox"))
    assert got == [["google-chrome", "--force-renderer-accessibility", "https://a.b"], ["firefox", "https://a.b"]]


def test_electron_is_known_by_its_files(pc, monkeypatch):
    """Whatever its name is. And the switch stands before the folder of the app: what comes after that is for the app."""
    pc("notes", "Name=Notes", "Exec=notes /opt/notes %U")
    pc("plain", "Name=Plain", "Exec=plain %U")
    got = []
    monkeypatch.setattr(A, "_spawn", lambda argv, app, token="": got.append(argv))
    home = pc.bin / "elsewhere"
    home.mkdir()
    (pc.bin / "notes").rename(home / "notes")
    (pc.bin / "notes").symlink_to(home / "notes")
    (home / "chrome_100_percent.pak").write_text("")
    a = Apps()
    a.start(a.get("notes"))
    a.start(a.get("plain"))
    assert got == [["notes", "--force-renderer-accessibility", "/opt/notes"], ["plain"]]


def test_in_a_terminal(full, pc, monkeypatch):
    got = []
    monkeypatch.setattr(A, "_spawn", lambda argv, app, token="": got.append(argv))
    pc("htop", "Name=Htop", "Terminal=true", "Exec=htop")
    monkeypatch.setattr(A.shutil, "which", lambda p, real=A.shutil.which: None if p == "xdg-terminal-exec" else real(p))
    full.start(full.find("htop"))
    assert got == [["gnome-terminal", "--", "htop"]]


def test_whose_window(full):
    own = lambda *n: getattr(full.owner(0, *n), "id", None)
    assert own("Google-chrome") == "google-chrome" and own("code") == "code" and own("org.kde.kate") == "org.kde.kate" and own("kate") == "org.kde.kate" and own("gnome-calculator") == "org.gnome.Calculator"
    assert own("libreoffice-writer") == "libreoffice-writer" and own("libreoffice") is None and own("nobody") is None and own("", "firefox") == "firefox"


def test_unique_window_owner(full, pc):
    calculator = full.get("org.gnome.Calculator")
    assert full.unique_owner("GNOME-Calculator.desktop") is calculator
    assert full.unique_owner("org.gnome.Calculator") is calculator
    assert full.unique_owner("libreoffice") is None
    full.learn("new-window", calculator)
    assert full.owner(0, "new-window") is calculator and full.unique_owner("new-window") is None
    pc("helper", "Name=Helper", "Exec=env SPECIAL=yes gnome-calculator --other", "NoDisplay=true")
    pc("script", "Name=Script", "Exec=python3", exec="python3")
    full.refresh(force=True)
    assert full.owner(0, "gnome-calculator").id == calculator.id
    assert full.unique_owner("gnome-calculator") is None
    assert full.unique_owner("python3") is None


def test_main_window_and_shortcuts(full, pc, monkeypatch):
    monkeypatch.setattr(A, "desktops", lambda: ["kde"])
    pc("kcm_activities", "Name=Activities", "Exec=systemsettings kcm_activities", "NoDisplay=true")
    assert full.unique_owner("systemsettings.desktop").id == "systemsettings"
    pc("kcm_other", "Name=Other", "Exec=systemsettings kcm_other", "NoDisplay=true", "StartupWMClass=SystemSettings")
    full.refresh(force=True)
    assert full.unique_owner("systemsettings") is None


@pytest.mark.parametrize("program,shortcut,args", [
    ("konsole", "work-terminal", "--profile Work"),
    ("konsole", "kcm_activities", "kcm_activities"),
    ("systemsettings", "work-settings", "kcm_activities"),
    ("systemsettings", "kcm_activities", "kcm_other"),
    ("systemsettings", "kcm_activities", "kcm_activities --profile Work"),
    ("systemsettings", "kcm_activities", "--profile Work"),
])
def test_hidden_launch_modes_are_not_settings_modules(pc, program, shortcut, args):
    pc(program, "Name=Main")
    pc(shortcut, "Name=Work", f"Exec={program} {args}", "NoDisplay=true")
    apps = Apps()
    assert apps.owner(0, program).id == program
    assert apps.unique_owner(program) is None


def test_steam_main_window_only(full, pc):
    pc("steam", "Name=Steam", "Exec=steam %U", "StartupWMClass=Steam")
    pc("racer", "Name=Racer", "Exec=steam -applaunch 42", "StartupWMClass=Racer")
    assert full.unique_owner("Steam").id == "steam"
    assert full.unique_owner("Racer") is None and full.unique_owner("42") is None
    pc("other", "Name=Other", "Exec=steam steam://rungameid/43", "StartupWMClass=Steam")
    full.refresh(force=True)
    assert full.unique_owner("steam") is None


@pytest.mark.parametrize("command", ["steam -applaunch 42", "steam steam://rungameid/42", "steam --other"])
def test_steam_name_does_not_authorize_a_game(full, pc, command):
    pc("steam", "Name=Steam", f"Exec={command}", "StartupWMClass=Steam")
    assert full.get("steam") and full.unique_owner("Steam") is None


def test_a_window_that_calls_itself_something_else(full):
    assert full.owner(0, "chrome-for-testing") is None
    full.learn("Chrome-For-Testing", full.get("google-chrome"))
    full.learn("code", full.get("google-chrome"))
    full.refresh(force=True)
    assert full.owner(0, "chrome-for-testing").id == "google-chrome" and full.owner(0, "code").id == "code"


def test_whose_process(pc):
    pc("sleeper", "Name=Sleeper", "Exec=/usr/bin/sleep 5")
    a, p = Apps(), subprocess.Popen(["sleep", "5"])
    try:
        time.sleep(.1)
        assert a.owner(p.pid, "something-else").id == "sleeper"
    finally:
        p.kill()
        p.wait()


def test_plain():
    assert plain("The Firefox app") == "firefox" and plain("app") == "app" and plain("Notepad++") == "notepad plus plus"


@pytest.fixture
def omarchy(pc, monkeypatch):
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "Hyprland")
    monkeypatch.setenv("OMARCHY_PATH", "/usr/share/omarchy")
    pc("btop", "Name=btop++", "Categories=System;Monitor;", "Terminal=true")
    pc("lstopo", "Name=Hardware Locality", "Categories=Monitor;")
    pc("cliamp", "Name=cliamp", "Categories=Audio;Music;", "Terminal=true")
    pc("amberol", "Name=Amberol", "Categories=Audio;Music;")
    pc("gliff", "Name=Remote Omarchy")
    return Apps()


@pytest.mark.parametrize("name, expected", [
    ("activity", "btop"), ("system monitor", "btop"), ("task manager", "btop"),
    ("music TUI", "cliamp"), ("music", "cliamp"), ("audio player", "cliamp"),
])
def test_omarchy_shortcut_names(omarchy, name, expected):
    app = omarchy.find(name)
    assert app.id == expected and app.terminal


def test_omarchy_is_not_remote_omarchy(omarchy):
    assert omarchy.find("Omarchy") is None
    assert omarchy.find("remote Omarchy").id == "gliff"


def test_omarchy_keeps_user_choices(omarchy, pc):
    conf = pc.home / ".config"
    conf.mkdir()
    (conf / "hyprland-mimeapps.list").write_text("[Default Applications]\naudio/mpeg=amberol.desktop;\n")
    pc("custom", "Name=Activity")
    assert omarchy.find("activity").id == "custom"
    assert omarchy.find("music").id == "amberol"
    assert omarchy.find("music TUI").id == "cliamp"


@pytest.mark.parametrize("hidden", ["NoDisplay=true", "Hidden=true"])
def test_omarchy_activity_uses_visible_btop_launcher(omarchy, pc, hidden):
    pc("btop", "Name=btop++", hidden, user=True)
    pc("Activity Monitor", "Name=Activity Monitor", "Exec=omarchy-launch-tui btop", exec="omarchy-launch-tui")
    pc("other", "Name=Activity Log")
    app = omarchy.find("activity")
    assert app.id == "Activity Monitor" and app.exec == ["omarchy-launch-tui", "btop"]


@pytest.mark.parametrize("command, extra", [
    ("omarchy-launch-tui btop", "NoDisplay=true"), ("omarchy-launch-tui btop", "NotShowIn=Hyprland;"),
    ("omarchy-launch-tui other", ""), ("omarchy-launch-tui btop --other", ""), ("other btop", ""),
])
def test_omarchy_activity_does_not_guess(omarchy, pc, command, extra):
    pc("btop", "Name=btop++", "NoDisplay=true", user=True)
    pc("other", "Name=Activity Log")
    pc("monitor", "Name=Activity Monitor", extra, f"Exec={command}", exec="omarchy-launch-tui")
    assert omarchy.find("activity") is None


def test_omarchy_activity_needs_one_launcher(omarchy, pc):
    pc("btop", "Name=btop++", "Hidden=true", user=True)
    for name in ("one", "two"):
        pc(name, "Name=Activity Monitor", "Exec=omarchy-launch-tui btop", exec="omarchy-launch-tui")
    with pytest.raises(Ambiguous):
        omarchy.find("activity")


def test_omarchy_no_display_editor_is_only_an_explicit_default(omarchy, pc):
    pc("omarchy-launch-editor", "Name=Local Editor", "NoDisplay=true", "Categories=Utility;TextEditor;")
    pc("kate", "Name=Kate", "Categories=TextEditor;")
    assert omarchy.find("text editor").id == "kate"
    conf = pc.home / ".config"
    conf.mkdir()
    (conf / "mimeapps.list").write_text("[Default Applications]\ntext/plain=omarchy-launch-editor.desktop;\n")
    assert omarchy.find("text editor").id == omarchy.role("text editor").id == "omarchy-launch-editor"
    assert omarchy.find("Local Editor") is None and "Local Editor" not in omarchy.names()


@pytest.mark.parametrize("target, extra", [
    ("other", ""), ("omarchy-launch-editor", "Hidden=true"), ("omarchy-launch-editor", "OnlyShowIn=KDE;"),
    ("omarchy-launch-editor", "NotShowIn=Hyprland;"), ("omarchy-launch-editor", "Categories=Utility;"),
    ("omarchy-launch-editor", "TryExec=not-installed-anywhere"), ("omarchy-launch-editor", "Exec=kate %F"),
])
def test_omarchy_editor_exception_is_narrow(omarchy, pc, target, extra):
    pc("kate", "Name=Kate", "Categories=TextEditor;")
    pc(target, "Name=Local Editor", "NoDisplay=true", extra, "" if extra.startswith("Categories=") else "Categories=TextEditor;")
    conf = pc.home / ".config"
    conf.mkdir()
    (conf / "mimeapps.list").write_text(f"[Default Applications]\ntext/plain={target}.desktop;\n")
    assert omarchy.find("editor").id == "kate"


@pytest.mark.parametrize("mime", ["x-scheme-handler/https", "x-scheme-handler/http", "text/html"])
def test_omarchy_browser_proxy_defers_to_configured_browser_for_launch(omarchy, pc, mime):
    pc("omarchy-browser", "Name=Browser", "Categories=WebBrowser;")
    pc("firefox", "Name=Firefox", "Categories=WebBrowser;")
    pc("chromium", "Name=Chromium", "Categories=WebBrowser;")
    conf = pc.home / ".config"
    conf.mkdir()
    (conf / "hyprland-mimeapps.list").write_text("[Default Applications]\nx-scheme-handler/https=omarchy-browser.desktop;\n")
    (conf / "mimeapps.list").write_text(f"[Default Applications]\n{mime}=gone.desktop;firefox.desktop;\n")
    assert omarchy.find("browser").id == omarchy.find("default browser").id == "firefox"
    assert omarchy.find("Omarchy Browser").id == omarchy.browser().id == "omarchy-browser"


@pytest.mark.parametrize("category, extra", [("WebBrowser", "NoDisplay=true"), ("TextEditor", ""), ("WebBrowser", "Hidden=true")])
def test_omarchy_browser_proxy_remains_without_real_target(omarchy, pc, category, extra):
    pc("omarchy-browser", "Name=Browser", "Categories=WebBrowser;")
    pc("candidate", "Name=Another", extra, f"Categories={category};")
    conf = pc.home / ".config"
    conf.mkdir()
    (conf / "hyprland-mimeapps.list").write_text("[Default Applications]\nx-scheme-handler/https=omarchy-browser.desktop;\n")
    (conf / "mimeapps.list").write_text("[Default Applications]\nx-scheme-handler/https=candidate.desktop;\n")
    assert omarchy.find("browser").id == omarchy.find("default browser").id == "omarchy-browser"


@pytest.mark.parametrize("mime", ["x-scheme-handler/https", "x-scheme-handler/http", "text/html"])
def test_omarchy_browser_preferences(omarchy, pc, monkeypatch, mime):
    pc("omarchy-browser", "Name=Omarchy Browser", "Categories=WebBrowser;")
    pc("firefox", "Name=Firefox", "Categories=WebBrowser;")
    pc("chromium", "Name=Chromium", "Categories=WebBrowser;")
    monkeypatch.setenv("BROWSER", "chromium")
    conf = pc.home / ".config"
    conf.mkdir()
    (conf / "mimeapps.list").write_text(f"[Default Applications]\n{mime}=firefox.desktop;\n")
    assert omarchy.find("browser").id == omarchy.browser().id == "firefox"
    assert omarchy.find("Omarchy Browser").id == "omarchy-browser"


def test_omarchy_browser_skips_hidden_and_html_editors(omarchy, pc):
    pc("omarchy-browser", "Name=Omarchy Browser")
    pc("hidden", "Name=Hidden Browser", "Categories=WebBrowser;", "NoDisplay=true")
    pc("editor", "Name=Editor", "Categories=TextEditor;")
    conf = pc.home / ".config"
    conf.mkdir()
    (conf / "mimeapps.list").write_text("[Default Applications]\nx-scheme-handler/https=hidden.desktop;\ntext/html=editor.desktop;\n")
    assert omarchy.find("browser").id == "omarchy-browser"


def test_omarchy_browser_program_needs_one_visible_browser(omarchy, pc, monkeypatch):
    pc("omarchy-browser", "Name=Omarchy Browser")
    pc("firefox", "Name=Firefox", "Categories=WebBrowser;")
    pc("hidden", "Name=Hidden Browser", "Categories=WebBrowser;", "NoDisplay=true")
    pc("copy1", "Name=One", "Categories=WebBrowser;", "Exec=shared %U", exec="shared")
    pc("copy2", "Name=Two", "Categories=WebBrowser;", "Exec=shared --other %U", exec="shared")
    for folder in (pc.share / "applications", pc.home / ".local/share/applications"):
        os.utime(folder, (1, 1))
    assert omarchy.find("browser").id == "omarchy-browser"
    monkeypatch.setenv("BROWSER", "firefox")
    assert omarchy.find("browser").id == "firefox"
    for value in ("firefox --private-window %s", "firefox;other", "hidden", "shared", "amberol"):
        monkeypatch.setenv("BROWSER", value)
        assert omarchy.find("browser").id == "omarchy-browser"


@pytest.mark.parametrize("categories, extra, expected", [
    ("AudioVideo;Player;", "", "vlc"),
    ("Player;", "MimeType=audio/mpeg;", "vlc"),
    ("AudioVideo;Player;", "NoDisplay=true", "cliamp"),
    ("Video;Player;", "", "cliamp"),
    ("Audio;Recorder;", "", "cliamp"),
])
def test_omarchy_music_default_must_be_a_visible_audio_player(omarchy, pc, categories, extra, expected):
    pc("vlc", "Name=VLC", f"Categories={categories}", extra)
    conf = pc.home / ".config"
    conf.mkdir()
    (conf / "mimeapps.list").write_text("[Default Applications]\naudio/mpeg=vlc.desktop;\n")
    assert omarchy.find("music player").id == expected
    assert omarchy.find("music TUI").id == "cliamp"


def test_omarchy_ignores_hidden_launchers(omarchy, pc):
    pc("btop", "Name=btop++", "NoDisplay=true", user=True)
    pc("cliamp", "Name=cliamp", "Hidden=true", user=True)
    assert omarchy.find("system monitor").id == "lstopo"
    assert omarchy.find("music").id == "amberol"
    assert omarchy.find("music TUI") is None


@pytest.mark.parametrize("desktop, path", [("Hyprland", ""), ("GNOME", "/usr/share/omarchy")])
def test_omarchy_defaults_stay_in_omarchy(omarchy, monkeypatch, desktop, path):
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", desktop)
    monkeypatch.setenv("OMARCHY_PATH", path)
    assert omarchy.find("activity") is None
    with pytest.raises(Ambiguous):
        omarchy.find("system monitor")


def test_terminal_preference_changes_while_running(omarchy, pc):
    pc("kitty", "Name=Kitty", "Categories=TerminalEmulator;")
    pc("ghostty", "Name=Ghostty", "Categories=TerminalEmulator;")
    conf = pc.home / ".config"
    conf.mkdir()
    (conf / "xdg-terminals.list").write_text("kitty.desktop\n")
    for folder in (pc.share / "applications", pc.home / ".local/share/applications"):
        os.utime(folder, (1, 1))  # old enough to cache the first answer
    assert omarchy.find("console").id == "kitty"
    (conf / "hyprland-xdg-terminals.list").write_text("ghostty.desktop\n")
    assert omarchy.find("console").id == "ghostty"


@pytest.mark.parametrize("role, target", [
    ("browser", "omarchy-browser"), ("terminal", "omarchy-terminal"), ("text editor", "omarchy-launch-editor"),
    ("files", "folio"), ("calculator", "omacalc"), ("photos", "omaview"), ("video player", "omaview"),
])
def test_omarchy_installed_fallbacks(omarchy, pc, role, target):
    pc(target, "Name=Local Launcher")
    pc("kitty", "Name=Kitty", "Categories=TerminalEmulator;")
    assert omarchy.role(role).id == target
