"""The user's never-look-at list, data/private.txt, for pages out of the history.

An add-on cannot use TerpPilot's own src/privacy.py, so this reads the same file by a rule that leaves out rather more than that one:
a name counts wherever it stands in a title or an address. lab/seen_test.py holds the two side by side.
"""
import re

SAFES = re.compile(r"(?i)//(?:[\w-]+\.)*(?:1password\.(?:com|ca|eu)|bitwarden\.(?:com|eu)|dashlane\.com|pass\.proton\.me|passwords\.google\.com|lastpass\.com)(?=[/:?#]|$)")
SHARED = {"google", "live", "office", "cloud", "web", "pages", "github", "substack", "blogspot", "wordpress", "tumblr", "notion", "slack", "atlassian", "sharepoint"}
# Names whose site is called otherwise
HOMES = {"twitter": "x.com", "tweetdeck": "x.com", "x pro": "x.com", "gmail": "mail.google.com", "hacker news": "news.ycombinator.com", "google docs": "docs.google.com", "google sheets": "docs.google.com",
         "google slides": "docs.google.com", "google drive": "drive.google.com", "google calendar": "calendar.google.com", "google photos": "photos.google.com", "google keep": "keep.google.com",
         "google translate": "translate.google.com", "youtube studio": "studio.youtube.com", "youtube music": "music.youtube.com", "google maps": "google.com", "pump fun": "pump.fun"}


def flat(text):
    return " ".join(re.sub(r"[\W_]+", " ", re.sub(r"(?<=\w)\+\+(?!\w)", " plus plus", str(text or ""))).casefold().split())


def host(url):
    """urllib would do it, but an add-on that has urllib has to ask for the internet. This one shall not have it."""
    m = re.match(r"(?i)https?://(?:[^/?#]*@)?([^/?#:]+)", url)
    return m[1].casefold() if m else ""


def unquote(url):
    return re.sub(r"(?:%[0-9a-f]{2})+", lambda m: bytes.fromhex(m[0].replace("%", "")).decode("utf-8", "replace"), url, flags=re.I)


class List:
    def __init__(self, path):
        """Raises when the list is there and cannot be read: then nothing may be looked up."""
        try:
            raw = path.read_bytes()
        except FileNotFoundError:
            raw = b""
        except OSError:
            raise RuntimeError("I could not read your private list just now, so I left the history alone")
        try:
            text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252", "replace")
        self.raw = raw
        names = [x.strip() for x in text.splitlines()]
        self.names = [self.known(x) for x in names if x and not x.startswith("#") and not x.casefold().startswith("not ")]

    @staticmethod
    def known(name):
        """How it is found: its words, and its site if that is known."""
        site = re.fullmatch(r"(?i)(?:https?://)?(?:www\.)?((?:[\w-]+\.)+[a-z]{2,})/?", name)
        if not site:
            return flat(name), HOMES.get(flat(name), "")
        own = re.sub(r"\.(?:com?|org?|net?|gov|gouv|gob|gv|edu|ac)(?=\.\w\w$)", "", site[1].casefold()).split(".")[:-1]
        return flat(max(own, key=len) if own[-1] in SHARED else own[-1]), site[1].casefold()

    def browser(self, name):
        """Is the browser itself on it? "Google" alone is a site here, and not Google Chrome."""
        return any(plain.split()[-1:] in ([name.casefold()], ["ms" + name.casefold()]) for plain, _ in self.names)

    def hides(self, title, url):
        if SAFES.search(url):
            return True
        where = host(url)
        labels, said = where.replace("-", "").split("."), f" {flat(title)} {flat(unquote(url))} "
        ends = {flat(x) for x in re.split(r" [-|\u2013\u2014/\u2022] ", str(title or ""))}
        for plain, home in self.names:
            joined = plain.replace(" ", "")
            if plain and (joined in (labels[:-1] or labels) or plain in ends or len(joined) > 2 and f" {plain} " in said or home and (where == home or where.endswith("." + home))):
                return True
        return False
