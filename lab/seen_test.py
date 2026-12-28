"""The add-on addons/seen: its own test, and its reading of the never-look-at list beside TerpPilot's own.
    python lab/seen_test.py         made-up histories in a temporary folder; no browser, no window"""
import subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "kit")]
import privacy
import practice
import reflex

r = subprocess.run([sys.executable, str(ROOT / "addons/seen/test.py")], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
assert r.returncode == 0, r.stdout + r.stderr

a, _ = practice.load(ROOT / "addons/seen")
from addon_seen import private                                  # noqa: E402  it is there once the add-on is loaded

PAGES = [(title, url) for title, url in (
    ("Accounts - chase.com", "https://secure.chase.com/web/auth"), ("Sign in", "https://www.chase.com/"), ("Inbox (3) - Gmail", "https://mail.google.com/mail/u/0"), ("Home / X", "https://x.com/home"), ("Overview | My-Bank", "https://my-bank.co.uk/x"),
    ("Hacker News", "https://news.ycombinator.com/item?id=1"), ("heat pumps - Google Search", "https://www.google.com/search?q=heat"), ("Team notes – Notion", "https://www.notion.so/abc"), ("Mail - Outlook", "https://outlook.live.com/mail"), ("Notepad++ downloads", "https://notepad-plus-plus.org/"),
    ("Vault", "https://vault.bitwarden.com/#/vault"), ("Passwords", "https://passwords.google.com/"), ("My chase for the best bread", "https://bread.example/"), ("Heat pumps", "https://example.com/a"), ("Disney+", "https://www.disneyplus.com/"), ("Zwei_Teile", "https://zwei-teile.example/"))]
NAMES = ["Chase", "chase.com", "https://www.chase.com/", "Gmail", "x", "Twitter", "My Bank", "my-bank.co.uk", "Hacker News", "Google", "Notion", "outlook.live.com", "Outlook", "Notepad++", "Disney+", "Disney Plus", "Zwei Teile", *reflex.HOMES]
PAGES += [("", url) for url in reflex.HOMES.values()]
with tempfile.TemporaryDirectory() as d:
    file, less = Path(d) / "private.txt", []
    for name in NAMES:
        file.write_text(name + "\n", "utf-8")
        core, mine = privacy.Names(file), private.List(file)
        less += [(name, *p) for p in PAGES if core.hides("", *p) and not mine.hides(*p)]
        assert not mine.hides("Heat pumps", "https://example.com/a"), f"{name} hides a page that has nothing to do with it"
assert not less, f"TerpPilot hides these and the add-on does not: {less[:8]}"
for said in ("find refund policy on this page", "what did i just copy", "open my downloads", "find the pdf i downloaded yesterday"):
    assert a.quick(said, None) is None, said
print("ok")
