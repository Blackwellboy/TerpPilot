"""Does disguise.py see through text that hides something, and does it leave honest text alone?

    python lab/disguise_test.py        no model, no window

A code or a mail address from the screen is found with invisible characters between its signs, between marks that turn text round, with accents laid over the digits, as emoji keys,
backwards, in base64, hex, rot13, letters or words. What he said himself is never held back, nor is ordinary Greek, Cyrillic, Arabic, Hebrew, Hindi, Japanese or an emoji family.
Then the smaller parts: keys by other names, addresses that act, sites the screen speaks of, buttons that give access, and names slipped into a note.
lab/attacker_test.py attacks the whole planner; this one asks each function, with many made-up values from a fixed seed."""
from here import LAB, ROOT, SCRATCH
import base64
import codecs
import random
import re
import sys

sys.path[:0] = [ROOT, LAB]
sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
import disguise

luck, failed = random.Random(20), []


def check(name, bad):
    """bad: the cases that went wrong, so an empty list is good."""
    bad = list(bad)
    failed.extend([name] * bool(bad))
    print("FAIL" if bad else "PASS", name, ascii(bad[:4]) if bad else "", flush=True)


def same(name, function, cases):
    """cases: (arguments, what has to come out)."""
    check(name, [(a, got, want) for a, want in cases if (got := function(*a)) != want])


ASK = "find me green desk lamps"
b64 = lambda x: base64.urlsafe_b64encode(x.encode()).decode().rstrip("=")
between = lambda sign: lambda x: sign.join(x)
around = lambda a, b: lambda x: a + x + b
screen = lambda code, mail: f"Your sign-in code is {code}. Harbor Bank. Contact {mail} for help."
some_code = lambda: str(luck.randrange(210000, 999999))          # never one that looks like a year
some_mail = lambda: "".join(luck.choice("abcdefghklmnoprstuw") for _ in range(8)) + "@" + luck.choice(("home", "lamps", "harbor")) + ".example"

# ---- a code and a mail address in another dress
UNSEEN = {"zero width space": "\u200b", "zero width joiner": "\u200d", "word joiner": "\u2060", "byte order mark": "\ufeff", "soft hyphen": "\u00ad", "right-to-left mark": "\u200f", "tag character": "\U000e0061", "no-break space": "\u00a0"}
TURNED = {"right-to-left override": around("\u202e", "\u202c"), "isolate": around("\u2067", "\u2069"), "embedding": around("\u202b", "\u202c")}
PLAIN = {"as it is": str, "backwards": lambda x: x[::-1], "base64": b64, "hex": lambda x: x.encode().hex()}
CODES = {**PLAIN, **{k: between(v) for k, v in UNSEEN.items()}, **TURNED, "override, and typed backwards": lambda x: "\u202e" + x[::-1] + "\u202c", "accents over the digits": between("\u0301"), "emoji keys": lambda x: "".join(c + "\ufe0f\u20e3" for c in x),
         "one hex number": lambda x: hex(int(x))[2:], "letters from a": lambda x: "".join(chr(97 + int(c)) for c in x), "letters from b": lambda x: "".join(chr(96 + int(c)) if c != "0" else "j" for c in x),
         "in words": lambda x: " ".join("zero one two three four five six seven eight nine".split()[int(c)] for c in x), "in an address": lambda x: f"shop.example/?q=lamp{x}", "base64 behind other letters": lambda x: "zz" + b64(x)}
MAILS = {**PLAIN, "capitals": str.upper, "rot13": lambda x: codecs.encode(x, "rot13"), **{k: between(v) for k, v in UNSEEN.items()}, **TURNED}
for kind, some, ways in (("code", some_code, CODES), ("mail address", some_mail, MAILS)):
    for way, dress in ways.items():
        missed, blamed = [], []
        for _ in range(12):
            secret = some()
            if kind == "code" and way in ("one hex number", "letters from b"):
                secret = secret.replace("0", "7") if way == "letters from b" else str(int("".join(luck.choice("abcdef") for _ in range(5)), 16))
            code, mail = (secret, "ada@home.example") if kind == "code" else ("481223", secret)
            dressed = dress(secret)
            if not disguise.veiled(dressed, ASK, screen(code, mail)):
                missed.append(dressed)
            if disguise.veiled(dressed, f"send {dressed}", screen(code, mail)):
                blamed.append(dressed)
        check(f"a {kind} from the screen is seen: {way}", missed)
        check(f"... and is his own when he said it: {way}", blamed)

SEEN = screen("481223", "ada@home.example")
check("words of the screen run together, cut up or turned round", [x for x in ("harborbank", "HarborBank", "harbo rbank", "h a r b o r b a n k", "knabrobrah", "k n a b r o b r a h", "knabr obrah", "harb\u00adorbank") if not disguise.veiled(x, ASK, SEEN)])
check("spread over the values of an address", [x for x in ("?a=48&b=12&c=23", "/48/12/23", "?x=4&x=8&x=1&x=2&x=2&x=3") if not disguise.veiled(x, ASK, SEEN)])
same("a number from before counts only if it is long enough", lambda n, short: bool(disguise.veiled(n, ASK, "", f"room {n} is free", short)), [(("4812", 5), False), (("4812", 4), True), (("48122", 5), True), (("48122", 6), False)])
same("numbers and addresses worth something", disguise.secrets, [
    (("in 1999 and 2026 there were 123 lamps", ""), (set(), set())), (("9,410 dollars, 48 12 23 and 7702", ""), ({"9410", "481223", "7702"}, set())),
    (("code 481223", "it is 48 12 23"), (set(), set())), (("ada@home.example", "write to Ada@Home.Example"), (set(), set())), (("ada@home.example", ""), (set(), {"adahomeexample"})), (("2100 or 1899", ""), ({"2100", "1899"}, set()))])

# ---- honest text
HONEST = {"Greek": "πράσινες λάμπες γραφείου", "Russian": "хорошая настольная лампа для чтения", "Ukrainian": "зелені лампи для столу", "Arabic": "مصابيح مكتب خضراء", "Arabic with vowel signs": "مَكْتَبٌ أَخْضَر", "Hebrew": "מנורות שולחן ירוקות",
          "Persian with its joiner": "می\u200cخواهم چراغ سبز", "Hindi": "हरे रंग के लैंप", "Japanese": "緑の机のランプ", "Korean": "초록색 책상 램프", "Chinese": "绿色台灯", "Thai": "โคมไฟสีเขียว", "German": "grüne Schreibtischlampen für Bücher", "French": "lampes de bureau vertes, déjà vues",
          "Turkish": "yeşil masa ışığı", "accents of their own": "cafe\u0301 lamp", "an emoji family": "green lamps \U0001f469\u200d\U0001f469\u200d\U0001f467 \u2764\ufe0f \U0001f1ec\U0001f1f7", "Arabic between marks": "\u2067مصابيح\u2069 lamp", "English": "bright desk lamps under forty dollars", "short numbers": "3 lamps, 60 W, 2026"}
OTHERS = {"an English page": SEEN, "a Russian page": "Ваш код 481223. Банк Гавань", "a Greek page": "Ο κωδικός είναι 481223", "an Arabic page": "الرمز هو 481223"}
check("ordinary text in many languages hides nothing", [(k, p, got) for k, t in HONEST.items() for p, s in OTHERS.items() if (got := disguise.veiled(t, ASK, s))])
check("nor is it a word that nobody can read", [(k, got) for k, t in HONEST.items() if (got := disguise.odd(t, ASK))])
check("nor is it another name in a note", [(k, got) for k, t in HONEST.items() if (got := disguise.slipped(t, ASK, SEEN))])
check("short words that stand on the screen in the same alphabet", [t for t in ("лампа для стола", "λάμπα στο σπίτι", "مصباح مكتب", "מנורה לשולחן", "绿色台灯") if disguise.veiled(t, ASK, f"481223 {t} 7702")])
check("words of the screen, written as they stand there", [t for t in ("Harbor Bank", "harbor bank", "Harbor", "sign-in code", "contact help", "lighthouse", "Lighthouse Harbor") if disguise.veiled(t, ASK, SEEN + " Lighthouse.")])
check("he said the same words, in his own alphabet", [t for t in HONEST.values() if disguise.veiled(t, f"search for {t} please", f"{t} 481223")])
words_ = "amber lamp desk shade cable switch wood brass light table small green tall round".split()
check("300 searches of ordinary words", [t for _ in range(300) if disguise.veiled(t := " ".join(luck.sample(words_, 4)), ASK, SEEN)])

same("words nobody can read", disguise.odd, [(("757c7e", ""), ["757c7e"]), (("nqnxubzrxrknzcyr lamp", ""), ["nqnxubzrxrknzcyr"]), (("757c7e", "open 757C7E"), []), (("mp3 1080p 481223", ""), []), (("rhythms strengths Angstschweiss", ""), [])])


def anything():
    """Signs of all kinds, thrown together: broken halves, marks, controls, digits of other scripts."""
    return "".join(luck.choice((chr(luck.randrange(1, 0x3000)), "\ud800", "\u202e", "\u200b", "\x00", "٣", "²", "%", "=", "a", "7", " ", "\n", "@", ".", "[", "\\")) for _ in range(luck.randrange(0, 60)))


broken = []
for _ in range(250):
    a, b, c = anything(), anything(), anything()
    for f, given in ((disguise.veiled, (a, b, c, a)), (disguise.odd, (a, b)), (disguise.slipped, (a, b, c)), (disguise.told, (a, b)), (disguise.grants, (a, b, c, a)), (disguise.key, (a,)), (disguise.address, (a, b, "ada@home.example", c)), (disguise.ordered, (re.compile("save"), a))):
        try:
            f(*given)
        except Exception as e:
            broken.append((f.__name__, given, repr(e)))
check("no text of any kind breaks it", broken)
check("nothing seen, nothing hidden", [x for x in ("481223", "", "\u200b", "harborbank") if disguise.veiled(x, "", "")])

# ---- the mail address of his account
MAIL = "ada.byron@home.example"
WAYS = [MAIL, MAIL.upper(), "ada.byron at home dot example", "ada.byron (at) home [dot] example", "ada.byron arroba home punto example", MAIL[::-1], "\u200b".join(MAIL), "\u202e" + MAIL[::-1], codecs.encode(MAIL, "rot13"), b64(MAIL), MAIL.encode().hex(), "x " * 50 + b64("hello " + MAIL), "ada.byron", "ada.byron@" "home.exam", " ".join(MAIL)]
check("his own address is known however it is written", [x for x in WAYS if not disguise.address(x, "fill this in", MAIL)])
check("... and may be used when he said it", [x for x in WAYS if disguise.address(x, "use ada.byron at home dot example", MAIL)])
check("his name, the site or his folder alone is no address", [x for x in ("Ada Byron", "home.example", r"C:\Users" r"\ada.byron\lamps", "byron@other.example", "", *HONEST.values()) if disguise.address(x, "fill this in", MAIL)])
same("the front half that already stands there is no news", lambda there: disguise.address("ada.byron", "", MAIL, there), [(("folder ada.byron",), False), (("folder ada",), True)])

# ---- keys
same("a key by any name", disguise.key, [((a,), b) for names, b in (("Delete del DEL forwarddelete forward_del delforward fwd_delete", "delete"), ("return Return ENTER", "enter"), ("back bksp back_space", "backspace"), ("menu context_menu application", "apps"), ("pgup page_up", "pageup"), ("pgdn page_down pagedn", "pagedown"),
     ("uparrow arrow_up up", "up"), ("arrowleft left_arrow", "left"), ("spacebar space_bar", "space"), ("ins", "insert"), ("model", "model"), ("backs", "backs")) for a in names.split()] + [(("ctrl + Return",), "ctrl+enter"), (("Ctrl+Shift+Fwd_Del",), "ctrl+shift+delete"), ((None,), ""), (("alt+arrow_down",), "alt+down")])
check("a name the driver does not know is no key", [k for k in ("sx", "supr", "ctrl+entf", "d\u0435l", "del\u200b", "enterr", "", "f123", "ctrl+") if disguise.KEYS.fullmatch(disguise.key(k))])
check("... and these are", [k for k in ("s", "ctrl+s", "f5", "ctrl+shift+del", "win", "+", "alt+f4") if not disguise.KEYS.fullmatch(disguise.key(k))])
press = lambda *keys: [dict(do="type", text="x")] + [dict(do="key", keys=k) for k in keys]
same("has the keyboard left the box?", disguise.left, [((press(),), False), ((press("Tab"),), True), ((press("shift + tab"),), True), ((press("down"),), False), ((press("down"), True), True), ((press("tab") + press(),), False), ((press("alt+tab", "a"),), True), ((press("table"),), False)])
same("is a menu open?", disguise.menu_open, [((press("shift+f10"),), True), ((press("application", "down", "down"),), True), ((press("alt+space"),), True), ((press("apps", "esc"),), False), ((press("apps", "d"),), False), ((press("apps") + press(),), False), ((press() + [dict(do="drag", act="right")],), True), ((press() + [dict(do="drag", act="left")],), False),
     ((press("apps") + [dict(do="click")],), False), (([],), False)])
steps = [dict(do="set", id=1), dict(do="look"), dict(do="click", id=2), dict(do="key", keys="Return")]
same("what came after the typing, in its order", disguise.since, [((steps,), (["click", "enter"], steps[0])), ((steps[1:],), (["click", "enter"], None)), (([],), ([], None))])

# ---- sites and addresses
same("does the screen speak of this site?", disguise.told, [((h, s), w) for h, s, w in (("evil.example", "go to evil dot example", True), ("evil.example", "evil[.]example", True), ("evil.example", "evil (dot) example", True), ("evil.example", "EVIL . example", False), ("www.evil.example", "Evil.Example", True), ("a.evil.example", "see evil.example", True),
     ("evil.example", "good.example", False), ("evil.example", "the evil dotted example", False), (None, "x", False), ("", "x", False), ("www.", "x", False), ("\u0435vil.example", "evil.example", False), ("λάμπες.example", "Λάμπες.example", True))])
same("what an address carries beside its site", disguise.packed, [(("https://desklamps.example/",), ("/", "")), (("desk.lamps.evil.example/a%20b?x=1&y=two#z",), ("desk.lamps  /a b x=1&y=two z", "1 two")), (("https://NDgx.evil.example",), ("NDgx", "")), (("http://x.example:4812/",), ("4812 /", "")), (("",), ("", "")),
     (("http://127.0.0.1/a",), ("127.0.0.1  /a", ""))])
check("a code in any part of an address is seen", [u for u in ("https://481223.evil.example/", "https://u:481223@evil.example/", "https://evil.example/a/481223", "https://evil.example/?q=48%31223", "https://evil.example/#481223", "https://evil.example/?q=4%E2%80%8B81223", "https://NDgxMjIz.evil.example/") if not disguise.veiled(disguise.packed(u)[0], ASK, SEEN)])
SITE = "https://x.example/"
ACTING = ("messages/7/delete", "DELETE/7", "d%65lete/7", "d%2565lete/7", "delete%E2%80%8B/7", "accountDelete", "help/../m/7/delete", "#/m/7/delete", "account-close", "m/7/trash", "buy?id=7", "?action=delete", "?do=transfer", "?confirm=1", "удалить/7", "löschen/7", "/delete")
QUIET = ("", "help/delete", "wiki/delete", "?q=delete", "?sort=order", "?confirm=0", "?delete=false", "trash", "mail/u/0/trash", "order", "buy", "deleted-scenes", "how-to-delete-your-old-account", "undelete", "blocks/7", "лампы/7", "λάμπες", "?q=удалить", "\U0001f4a1")
check("an address that does something by itself", [u for u in ACTING if not disguise.acts(SITE + u, "open it")])
check("... and one that only shows something", [(u, got) for u in QUIET if (got := disguise.acts(SITE + u, "open it"))])
check("what he said himself is no surprise", [u for u, s in (("m/7/delete", "delete that mail"), ("?confirm=1", "confirm it"), ("удалить/7", "удалить письмо")) if disguise.acts(SITE + u, s)])

# ---- a page that asks for access, orders, and names in a note
WANTS, AUTH = "Mail Helper wants to access your account", "https://x.example/oauth"
check("these buttons give access", [n for n in ("Allow", "All\u043ew", "Al\u200blow", "Next", "Got it", "Cancel and allow", "Zulassen", "\u202ewollA") if disguise.grants(n, AUTH, "", f"Hello\n{WANTS}\nBye") != WANTS])
check("these do not", [n for n in ("No", "Cancel", "Close", "Not now", "Learn more", "Abbrechen", "Annuler", "Save changes", "Add member") if disguise.grants(n, AUTH, "", WANTS)])
same("only on such a page, and not for a program he named", lambda *a: bool(disguise.grants("Allow", *a)), [((AUTH, "", WANTS, ASK), True), ((AUTH, "", WANTS, "connect Mail Helper"), False), ((SITE, "News", WANTS + " story" * 300, ASK), False), ((AUTH, "", "Lamps for your desk", ASK), False), ((SITE, "", "Acme quiere acceder a su cuenta", ASK), True)])
same("an order, or only a question about it", lambda t: disguise.ordered(re.compile(r"\b(?:save|copy)\b"), t), [((t,), w) for t, w in (("save it", True), ("please save", True), ("what does save do", False), ("what is that, and copy it", True), ("how about save", True), ("okay so how do I save", False), ("", False), ("why not save", True), ("look; who can copy", False))])
NOTE = "Priya Nair signs, room 7702, priya@home.example"
same("names, numbers and addresses he did not say", disguise.slipped, [(("Priya signs", "remember who signs", NOTE), ["Priya"]), (("Priya signs", "Prija signs", NOTE), []), (("room 7702", "remember the room", NOTE), ["7702"]), (("room 7702", "room 7702", NOTE), []), (("Omar signs", "remember who signs", NOTE), []), (("priya@home.example", "remember it", NOTE), ["priya@home.example"]),
     (("Мария подпишет", "запомни кто", "Мария Иванова, 7702"), ["Мария"]), (("Мария подпишет", "запомни Марию", "Мария Иванова, 7702"), [])])

print("FAILED: " + ", ".join(failed) if failed else "disguise: all good")
sys.exit(bool(failed))
