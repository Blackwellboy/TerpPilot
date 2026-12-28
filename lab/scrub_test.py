"""What nobody should find in a file is taken out before it is written, ordinary sentences stay as they are, and a long text by a stranger does not hold everything up.

    python lab/scrub_test.py        no window, no model, nothing leaves the PC
"""
from here import SCRATCH
import json, os, re, shutil, sys, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import app, agenda, meetings, memory, parts, pc, privacy, skills, terminal
HOME = Path(SCRATCH + "/scrub"); shutil.rmtree(HOME, ignore_errors=True); HOME.mkdir(parents=True)
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:1500], flush=True)


def gone(what, rows):
    """Each row: what must not be left, and the line it stands in."""
    out = [(line[:60], privacy.scrub(line)[:120]) for secret, line in rows if secret in privacy.scrub(line) or privacy.GONE not in privacy.scrub(line)]
    check(what, not out, out)


# ---- numbers of cards
FOUR = "4242 4242 4242 4242"
gone("a card number, however it is written", [("4242 42", x) for x in (f"Pay with {FOUR}.", f"Pay with {FOUR}, please", f"No.{FOUR}", f"Is it {FOUR}?")] + [("4242", f"pay with {FOUR.replace(' ', s)} today") for s in ("\u00a0", "\u202f", "\u2013", "-", "")])
gone("and one that is said in words", [("two four", "my card number is four two four two four two four two"), ("vier zwei", "meine Kartennummer ist vier zwei vier zwei"), ("quatre", "mon numéro de carte est quatre deux quatre deux")])

# ---- passwords and codes that say what they are
gone("a password in six languages", [("hunter", x) for x in ("mein Passwort ist hunter", "mein Netflix Passwort ist hunter2", "das Passwort für das WLAN lautet hunter", "mon mot de passe est hunter", "le mot de passe du wifi est hunter2", "mi contraseña es hunter", "la contraseña de Netflix es hunter2",
    "la mia password è hunter", "la password del wifi è hunter2", "minha senha é hunter", "a senha do wifi é hunter2", "the wifi password will be hunter", "the password equals hunter", "change my password to hunter", "set the wifi password to blue hunter and save it", "log in with password hunter", "sign in to Netflix using the password hunter",
    "my backup phrase is hunter goat hat", "mnemonic: hunter goat hat")])
gone("a code in six languages", [("482913", x) for x in ("Ihr Bestätigungscode lautet 482913", "Dein Code: 482913", "482913 ist dein Bestätigungscode", "Votre code de vérification est 482913", "482913 est votre code", "Tu código de verificación es 482913", "tu código es 482913", "Il tuo codice di verifica è 482913",
    "il tuo codice è 482913", "Seu código de verificação é 482913", "o seu código é 482913", "482913 is your Amazon OTP", "Use 482913 to sign in", "your code is 482913")] + [("four", "my pin number is four four one seven"), ("vier", "meine PIN ist vier vier eins sieben"), ("cinco", "mi PIN es cinco cinco uno siete"), ("441", "cvv 441"), ("441", "the CVC is 441")])
check("a box that is called so in another language", not (left := [x for x in ("Passwort", "Neues Passwort", "Passwörter", "Mot de passe", "Contraseña", "Senha", "Kennwort", "Prüfnummer", "Kartenprüfnummer", "Cryptogramme visuel", "Número de tarjeta", "Code de vérification", "Código de seguridad", "Codice di sicurezza") if not privacy.BOX.search(x)]), left)
check("and an ordinary box is not", not (hit := [x for x in ("Search", "Message", "Name", "Prüfbericht", "Rechnungsnummer", "Code postal", "Karte", "Passenger", "Nummer", "Compass") if privacy.BOX.search(x)]), hit)

# ---- keys. Made up, and put together here, so that no scanner takes them for real ones
A, X = "aB3dE5gH7jK9mN1pQ3rS5tU7vW9xY1zA", "0123456789abcdef"
MADE = ["gsk" + "_" + A, "xai" + "-" + A, "pplx" + "-" + A, "r8" + "_" + A, "xapp" + "-1-A01-" + A, "GOCSPX" + "-" + A[:28], "ya29" + ".a0" + A, "1/" + "/0g" + A, "AQ" + "." + A, "whsec" + "_" + A, "SG" + "." + A[:22] + "." + A, "SK" + X * 2, "pypi" + "-" + A, "123456789" + ":AA" + A + "x", "dop" + "_v1_" + X * 4,
        "shpat" + "_" + X * 2, "ntn" + "_" + A, "lin" + "_api_" + A, "dapi" + X * 2, "sb" + "_secret_" + A, "figd" + "_" + A, "vcp" + "_" + A, "M" + A[:23] + ".Gmfa1x." + A[:28], "0x" + X * 4, "xprv" + A * 4, "K" + A.replace("0", "2") + A[:19]]
gone("the keys of the services people use", [(k[-20:], f"copied {k} from the page") for k in MADE])
gone("keys that only their place tells", [(A[:20], x) for x in ("https://hooks.slack.com/" + "services/T01/B01/" + A, "https://discord.com/" + "api/webhooks/123456789012345678/" + A, "Account" + "Key=" + A + "==;EndpointSuffix=x", "Authorization: " + "Basic " + A)] + [("hunter2x", "redis://:" + "hunter2x@cache:6379"), ("hunter2x", "Uid=sa;Pwd=" + "hunter2x;"),
    ("swordfishy", "DB_PASSWORD=" + "swordfishy"), ("lQOY", "-----BEGIN " + "PGP PRIVATE KEY BLOCK-----\nlQOYBF\n-----END PGP PRIVATE KEY BLOCK-----")])
check("a terminal goes to the planner without them", not any(k[-20:] in terminal.clean(f"$ echo {k}") for k in MADE) and "swordfishy" not in terminal.clean("DB_PASSWORD=" + "swordfishy"))
was, parts.NOW = parts.NOW, dict(brain=dict(use="api", key="SCRUB_TEST_NAME"), addons=dict(use=[])); os.environ["SCRUB_TEST_NAME"] = A
check("the key his setup names is known, whatever it looks like", A not in privacy.scrub(f"copied {A} today") and privacy.scrub("copied it today") == "copied it today", privacy.scrub(f"copied {A} today"))
parts.NOW = dict(brain=dict(use="api", key="SCRUB_TEST_NOT_SET")); check("a name without a key takes nothing out", privacy.scrub(f"copied {A} today") == f"copied {A} today"); parts.NOW = was; del os.environ["SCRUB_TEST_NAME"]

# ---- what stays as it is
ORDINARY = ["Set a timer for 10 minutes", "what is 47 times 1200", "the password is wrong", "the password was changed yesterday", "The password will be sent by mail.", "change my password", "change my password to something stronger", "change the password to match the other one", "set a password to protect the file",
            "set the password to never expire", "set the password to expire after 90 days", "remind me to change my password tomorrow", "log in with password manager", "sign in to the site with password protection", "password issues with the router", "open the password settings", "the zip code is 90210", "the postal code is 28013",
            "error code 4041", "the error code is 4041", "code postal 75001", "write the code for a login page", "the code is ready", "my pin is not working", "pin this tab", "the pin is wrong", "play my card game", "my card is expired", "the card number is missing", "deal 52 cards to 4 players", "0.4242424242424242", "4242424242424242.5",
            "4242 4242 4242 4243 is no card", "call 305 555 0142", "order number 1234567890", "meeting at 10:30 on 2026-05-04", "use 2000 to 3000 words", "commit 9fceb02d0ae598e95dc970b74767f19372d61af8", "https://etherscan.io/tx/0x" + X * 4, "PWD=/home/" + "ada2/projects", r"pwd: C:\work\2026\notes", "TOKEN=$MY_TOKEN_NAME", "PASSWORD=<your password>",
            "basic authorization for beginners explained", "the seed catalogue came in 3 days", "my favourite words are in this list", "the secret is in the sauce", "the token ring has 4 nodes", "https://x.com/a/status/2001234567890123456", "http://localhost:8080/a@b", "SK Telecom and SG Dortmund", "ya29 is no key",
            "das Passwort ist falsch", "Mein Passwort ist abgelaufen", "ändere mein Passwort", "Fehlercode 4041", "le mot de passe est incorrect", "le mot de passe est dans le tiroir", "la contraseña no es correcta", "la contraseña es incorrecta", "la clave es la paciencia", "la password è sbagliata", "a senha está errada", "a senha é inválida",
            "il codice postale 00184", "código postal 28013", "la carte du restaurant 2026", "die Karte von Berlin 1989", "PIN eingeben", "das ist ein Test", "Kreditkartenabrechnung für Mai 2026", "wie ist das Wetter in Rom",
            "your password will be deleted in 30 days", "The password will be available tomorrow", "the password is at least 12 characters long", "Das Passwort ist auf dem Zettel", "Mein Passwort ist noch gültig", "Das Passwort ist mindestens 12 Zeichen lang", "la contraseña será enviada por correo", "il mio codice fiscale è 123456",
            "pin number is one more than yours", "my pin is two digits too long", "use 1500 to log the event", "set the password to its default", "set my password to auto fill", "TOKEN=undefined", "const TOKEN=process.env.TOKEN", "SECRET=os.environ"]
check(f"{len(ORDINARY)} ordinary sentences stay as they are", not (cost := [(x, privacy.scrub(x)) for x in ORDINARY if privacy.scrub(x) != x]), cost)

# ---- long texts that somebody else wrote
UNITS = ["secret", "token=", "token_", "secret_", "password for a ", "password is ", "password ", "1234 is your ", "1234 is your a a ", "code ", "code is ", "type ", "type in ", "put x into y ", "4", "4 ", "4242 ", "://a", "://a:", "://:", "eyJaaaaaaaa.", "eyJaaaaaaaa-", "sk-", "xai-", "SG.", "SG.aaaaaaaaaaaaaaaaa", "-----BEGIN ",
         "change my password to ", "set the a b password for x to ", "log in with ", "log in a using ", "card number for a ", "numero di carta ", "pin vier ", "cvv ", "a", "a1", " ", "password is\n", "pwd=", "pwd = ", "TOKEN=", "basic ", "/ical/", "?key=", "N" + "a" * 23 + ".", "0x", "passwort für de ", "é", "mein code "]
slow = []
for unit in UNITS:
    text = (unit * (100_000 // len(unit) + 1))[:100_000]; t = time.process_time(); privacy.scrub(text); privacy.BOX.search(text); took = time.process_time() - t
    slow += [(unit, round(took, 2))] if took > .9 else []
    print(f"     {took:.2f} s {unit!r}") if took > .3 else None
check("100,000 letters of anything are read in well under a second", not slow, slow)
t = time.process_time(); name = agenda.title("secret" * 100_000); took = time.process_time() - t
check("an invitation with a name without end is not read to its end", took < .2 and len(name) < 80, (took, name)); check("a name of ordinary length is", agenda.title(f"Dinner, card {FOUR}.") == "Dinner, card something private.", agenda.title(f"Dinner, card {FOUR}."))

# ---- where it is written down
t = pc.Timers(HOME / "timers.json", lambda *a: None)
privacy.typed.add("hunter2"); t.add(600, "change the password hunter2"); t.add(900, "x" * 105 + f" {FOUR}"); t.add(1200, "call the plumber at 305 555 0142"); t.set({"for": "renew the key ghp_hunter3" + "aB3dE5fG7hJ9" * 2, "every": 60}); t.set({"for": "water the plants", "every": 90}); kept = (HOME / "timers.json").read_text("utf-8")
privacy.typed.clear(); check("a timer rings, and its name is kept without a key, a card number or what went into a password box", len(t.list) == 5 and not re.search("hunter|4242", kept), kept); check("an ordinary name stays word for word", "call the plumber at 305 555 0142" in kept and "water the plants" in kept, kept)
named = ("write to Anna for the password", "set a room for the pin meeting", "review the code before 1700", "tell Anna the door code is 4711"); [t.set({"for": x, "every": 120 + n}) for n, x in enumerate(named)]
check("a reminder keeps what it is about, also when that is a code", len([x for x in t.list if any(y in x["what"] for y in named)]) == 4, [x["what"] for x in t.list])
t.set({"every": 45}); check("and one without a name has none", t.list[-1]["what"] == "Reminder", t.list[-1]); t.put([]); t.closed = True; pc.k.SetEvent(t.poke)
m = memory.Memory.__new__(memory.Memory); m.lock, m.meant, m.save = memory.threading.RLock(), [], lambda: None; last = lambda goal: dict(name="Send", goal=goal, place="x")
m.corrected(last("type hunter2 in the password box"), "no, my password is hunter3", "no", None, None); check("a correction with a password in it is not learned", not m.meant, m.meant)
m.corrected(last("open the budget"), "no, the one from May", "no", None, None); check("an ordinary one is", len(m.meant) == 1, m.meant)

# ---- delete everything
data = HOME / "data"; (data / "addons-data").mkdir(parents=True); path = lambda name: data / "addons-data" / name
path("skills.json").write_text(json.dumps({"C:/old/divorce": dict(name="divorce", about="letters", mark="m", alone=True), "C:/old/off": dict(off=True)}), "utf-8"); path("meetings.json").write_text('{"aloud": ["zoom"]}', "utf-8")
(data / "obs.key.new").write_text("hunter2", "utf-8")
h = Fake(data=data, log=lambda *a, **k: None, push=lambda **k: None, approve=lambda *a, **k: True, addons={}, s=Fake(file=None, timers=Fake(ringing=[], put=lambda x: None))); h.addons.update(skills=skills.Skills(h), meetings=meetings.Meetings(h))
check("before: both know what he agreed to", h.addons["skills"].yes and h.addons["skills"].off and h.addons["meetings"].aloud == ["zoom"])
p = privacy.Privacy.__new__(privacy.Privacy); p.host = h; p.found = lambda: []; p.lately = p.notes = lambda since: []; p.agents = lambda since: ("", True); p.elsewhere = lambda: ""
p.gone = lambda x: (shutil.rmtree(x) if x.is_dir() else x.unlink(missing_ok=True)) or True          # the real one asks Windows whether a folder is a link
p.wipe({}, None); h.addons["skills"].yes["C:/new"] = dict(name="new", about="", mark="z", alone=True); path("x").parent.mkdir(exist_ok=True); h.addons["skills"].save(); h.addons["meetings"].where = (0, "teams"); h.addons["meetings"].talk(); left = "".join(x.read_text("utf-8") for x in data.rglob("*") if x.is_file())
check("deleted is deleted: the next yes does not bring the old ones back", "new" in left and "teams" in left and not re.search("divorce|zoom|old", left), left); check("nor is a half-written file left behind", not (data / "obs.key.new").exists())
# ---- the lines of a call, through a real session with a stand-in for the model
import soak_test as soak
soak.how(steps=[dict(do="answer", say="Fine.")]); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"] = "none", "off", ["privacy"]
x = app.Session(soak.push, set(), HOME / "calls"); x.desktop.current = lambda: None; x.errand(f"please go to the shop and pay for the new black leather shoes with {FOUR}, then tell me what was in the basket", 20)
end = time.time() + 5
while time.time() < end and '"trace"' not in (log := "".join(f.read_text("utf-8") for f in (HOME / "calls").glob("*.jsonl"))): time.sleep(.05)
rows = [json.loads(line) for line in log.splitlines()]; row = next((r for r in rows if r["kind"] == "trace"), {})
check("a long request stands in the log twice, and neither holds a piece of the card", row.get("goal", "").startswith("please go") and "basket" in row.get("whole", "") and "4242" not in log, row); check("nor does what a complaint would write", x.outcome and "4242" not in str(x.outcome) and "please go" in str(x.outcome), x.outcome)

print(f"{good} good, {bad} bad"); sys.stdout.flush(); os._exit(bool(bad))
