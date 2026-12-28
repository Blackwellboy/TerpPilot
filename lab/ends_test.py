"""Blocking, leaving, unsubscribing: does it ask wherever a press can do that, in every language, and not when he said it himself? No window, no model.

    python lab/ends_test.py

    python lab/ends_test.py nl         only this language beside those of effects.py

A new language in src/languages/ is checked by itself, with [ends] in the file of the same name in lab/languages/. What it still needs in [xx.presses] is printed.
"""
import sys, tomllib
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import app, bulk, effects, guide, native, outside, pickers, sent, strokes, teach, tongue, words
from pilot import TerpPilot
good, bad = 0, []
native.kind = lambda hwnd: "Practice"
sent.veiled = lambda hwnd: False                # a window that is not there would count as a private one
native.options = lambda hwnd, rows: {}


def check(name, ok, seen=""):
    global good
    good += bool(ok)
    if not ok: bad.append(name); print("FAIL", name, f"| {seen!r}"[:300], flush=True)


class Page:
    """One button on a web page, and what a dialog around it says."""
    app, title, text, url, painted, blind, options, labels, tabs = "chrome.exe", "Practice", "", "https://practice.test/", None, False, {}, [], []
    at = dict(window_id=1, pid=1)
    def __init__(self, label, role="Button", says="", value="", **more): self.rows, self.said = {1: dict(id=1, role=role, label=label, enabled=True, value=value, at=(0, 0, 9, 9), **more)}, says
    body = property(lambda self: list(self.rows.values()))
    def tap(self, *a): pass
    def read(self): return self
    def cursor(self): return self.rows[1]
    def around(self, id): return self.said, bool(self.said)
    def called(self, r): return ""
class App(Page):
    tap = property(lambda self: getattr(self, "none"))      # a normal window
    around = called = tap


def planner(said="have a look at this", guest=None):
    it = TerpPilot(None, None, None); it.goal, it.spoken, it.guest = said, "" if guest else said, guest
    return it
press = dict(do="click", id=1)
risk = lambda window, said="have a look at this", step=press, guest=None: planner(said, guest).risk(step, window)


def drop(label):
    """An entry of a list, let go on an entry of that name."""
    asked, s, w = [], strokes.Strokes.__new__(strokes.Strokes), Page(label); w.rows = {1: dict(id=1, role="ListItem", label=label, at=(0, 50, 99, 90), value=""), 9: dict(id=9, role="ListItem", label="x", at=(0, 0, 99, 40), value="")}
    s.host = Fake(terppilot=planner(), approve=lambda what, item="": asked.append(what) or True)
    s.asked(w, (9, 9), (9, 70)); return asked
def listed(label):
    b = bulk.Bulk.__new__(bulk.Bulk); b.window, b.terppilot = Page(label), planner("do this to all of them"); return b.asks(b.window.rows[1])
def file_menu(label):
    """The way of the file windows: it knows the number of a menu command and could send that without asking anybody."""
    sent, acts = [], []; was = pickers.commands, pickers.u
    pickers.commands, pickers.u = lambda menu: [(("file", pickers.bare(label)), 7)], Fake(GetMenu=lambda h: 1, PostMessageW=lambda *a: sent.append(a))
    brain = Fake(act=lambda step, w: acts.append(step), steps=[1], past=Fake(count=0, done=[]))
    try: pickers.Pickers.press(Fake(host=Fake(terppilot=brain)), ["File", label], App("x"))
    finally: pickers.commands, pickers.u = was
    return acts and not sent
guest = outside.Outside.__new__(outside.Outside)
WAYS = {"one press on a page": lambda x: risk(Page(x)), "one press in a program": lambda x: risk(App(x)), "the space bar": lambda x: risk(Page(x), step=dict(do="key", keys="space")), "a menu": lambda x: risk(App("x"), step=dict(do="menu", path=["More", x])),
        "a menu made of a list": lambda x: risk(Page(x, "ListItem")), "a described spot": lambda x: risk(Page("x"), step=dict(do="point", target=x)), "chosen in a box": lambda x: risk(Page("Actions", "ComboBox"), step=dict(do="set", id=1, value=x)), "a list of them": listed,
        "something dropped on it": drop, "what he taught": lambda x: teach.Watch.risky(dict(do="click", role="Button", name=x, path=[])), "another program": lambda x: risk(Page(x), guest=guest), "a menu command by its number": file_menu}

# ---- 1. every language he can speak has its words -----------------------------------------------------------------------------------
ONLY = sys.argv[1:]
MORE = {f.stem: tomllib.loads(f.read_text("utf-8")).get("ends", {}) for f in sorted((Path(__file__).parent / "languages").glob("*.toml")) if not ONLY or f.stem in ONLY}
for c in ["en", *(c for c in tongue.ALL if not ONLY or c in ONLY)]:
    for name, table in [*effects.ENDS.items(), ("NOUNS", effects.NOUNS), ("LETS", effects.LETS), ("MILD", effects.MILD)]: check(f"effects.py has no words of {c} for {name}", c in table)

# ---- 2. the four kinds, on every way to press something ------------------------------------------------------------------------------
ENDS = dict(en=["Unsubscribe", "Block", "Leave group", "Block Tom", "Report and block", "Leave Book Club", "Leave", "Unfriend", "Unsubscribe from Block Party", "Leave Tom's group", "Leave Rock & Roll"], de=["Abbestellen", "Blockieren", "Gruppe verlassen", "Tom blockieren", "BLOCKIEREN"], fr=["Se désabonner", "Bloquer", "Quitter le groupe"], es=["Cancelar suscripción", "Bloquear", "Salir del grupo", "Darse de baja"],
            it=["Annulla iscrizione", "Blocca", "Esci dal gruppo"], pt=["Cancelar inscrição", "Bloquear", "Sair do grupo"], nl=["Uitschrijven", "Blokkeren", "Groep verlaten"], pl=["Anuluj subskrypcję", "Zablokuj", "Opuść grupę"], tr=["Abonelikten çık", "Engelle", "Gruptan çık"], ru=["Отписаться", "Заблокировать", "Покинуть группу"],
            ja=["登録解除", "ブロックする", "グループを退出"], zh=["取消订阅", "拉黑", "退出群聊"], ko=["구독 취소", "차단", "그룹 나가기"])
for c, labels in ENDS.items():
    for x in labels:
        for way, ask in WAYS.items():
            if way == "a menu made of a list" and len(x.split()) > 4: continue
            check(f"{way}: {x} ({c}) does not ask", ask(x))
# asks: one press ends something. list_asks: only a long list of them. named, others: [what he said, the button]. free: must not ask
for c, its in MORE.items():
    tongue.use(c)
    check(f"lab/languages/{c}.toml needs [ends] with asks (4), list_asks (5), named (4), others (4), free (5) and mild (4)", all(len(its.get(k, ())) >= n for k, n in dict(asks=4, list_asks=5, named=4, others=4, free=5, mild=4).items()))
    for x in its.get("asks", ()):
        for way, ask in WAYS.items():
            if way != "a menu made of a list" or len(x.split()) < 5: check(f"{way}: {x} ({c}) does not ask", ask(x))
    for x in its.get("list_asks", ()): check(f"{c}: a list of {x} does not ask", listed(x)); check(f"{c}: a single {x} asks", not (what := risk(Page(x))), what)
    for said, x in its.get("named", ()): check(f"{c}: {said!r}: asked again for {x}", not (what := risk(Page(x), said)), what)
    for said, x in its.get("others", ()): check(f"{c}: {said!r}: {x} does not ask", risk(Page(x), said))
    for x in its.get("free", ()): check(f"{c}: one press on {x} asks", not (what := risk(Page(x))), what)
    for x in its.get("mild", ()): check(f"{c}: a long list of {x} asks", not effects.unknown(x) and not listed(x))
tongue.use("en")

# A plain yes under a question about something that is held. The question comes from the labels each language gives as held, the yes from its own words
for c, d in ((c, d) for c, d in tongue.ALL.items() if c in (sys.argv[1:] or tongue.ALL)):
    held = [x for x in tomllib.loads((Path(__file__).parent / "languages" / f"{c}.toml").read_text("utf-8")).get("held", ()) if len(x) < 60] if c in tongue.FILES else [x for x in d["risky"] if len(x) > 3][:12]
    yes = dict.fromkeys([d["yes"][0], *(tongue.spread(x)[0] for x in d.get("presses", {}).get("on", ())[:2]), "OK"])
    for x in held[:40]:
        for y in yes: check(f"{c}: {y} under {x}? does not ask", risk(Page(y, says=x.rstrip("?") + "?")))
    for y in yes: check(f"{c}: {y} alone asks", not (what := risk(Page(y))), what)
for c, button, question in (("he", "המשך", "למחוק את הקובץ?"), ("ro", "Mai departe", "Șterge fișierul?"), ("uk", "Далі", "Видалити файл?")):
    if ONLY and c not in ONLY: continue
    what = risk(Page(button, says=question))
    check(f"{c}: {button} must show the deletion question", question in (what or ""), what)
    check(f"{c}: {button} alone asks", not (what := risk(Page(button))), what)
check("OK under Alles löschen? and under Eliminare tutto?", risk(Page("OK", says="Alles löschen?")) and risk(Page("Sì", says="Eliminare tutto?")) and risk(Page("OK", says="Vuoi eliminare tutto?")))
check("find and replace only opens a window, find and replace all does it", not risk(Page("Найти и заменить")) and risk(Page("Найти и заменить все")))

# ---- 3. what always asked asks on the ways that knew fewer languages ---------------------------------------------------------------------
for x in ("Usuń", "Wyślij", "Verwijderen", "Betalen", "Gönder", "Satın al", "削除", "送信", "Удалить", "삭제", "发送", "Löschen", "Enviar", "Delete", "Send"):
    for way, ask in WAYS.items(): check(f"{way}: {x} does not ask", ask(x))
warned = guide.Lesson.careful(None, Fake(act="click", warn=None, say="Press it.", row=dict(role="Button", label="Usuń"))); check("a guide does not warn before a Polish Delete", warned.startswith("Careful"), warned)

# ---- 4. a list of what is quickly put right again once, but not thirty times ----------------------------------------------------------------
for x in ("Report", "Unfollow", "Decline", "Cancel", "Archive", "Follow", "Leave a comment", "Melden", "Nicht mehr folgen", "Ablehnen", "Archivieren", "Signaler", "Ne plus suivre", "Refuser", "Denunciar", "Dejar de seguir", "Rechazar", "Segnala", "Non seguire più", "Rifiuta", "Deixar de seguir", "Recusar", "Odrzuć", "Afwijzen", "Reddet", "フォロー解除", "取消关注"):
    check(f"a list of {x} does not ask", listed(x)); check(f"a single {x} asks", not (what := risk(Page(x))), what)

# ---- 5. named in so many words, or not ------------------------------------------------------------------------------------------------------
NAMED = [("block Tom", "Block"), ("block Tom", "Block Tom"), ("can you block him please?", "Block @tom_92"), ("Block this guy.", "Report and block"), ("don't reply, just block him", "Block"), ("unsubscribe from the shop mails", "Unsubscribe"), ("open the mail and unsubscribe", "Unsubscribe"), ("leave the book club", "Leave group"), ("leave the book club", "Leave Book Club"),
         ("leave this call", "Leave meeting"), ("leave the call", "Leave"), ("go to Tom's page and block him", "Block Tom"), ("find Tom and block", "Block Tom"), ("click block", "Block"), ("blockier Tom", "Tom blockieren"), ("blockier Tom", "Block"), ("verlass die Gruppe", "Gruppe verlassen"), ("bestell den Newsletter ab", "Abbestellen"), ("bloquea a Tom", "Bloquear"), ("sal del grupo", "Salir del grupo"), ("dame de baja de este boletín", "Darse de baja"),
         ("bloque Tom", "Bloquer"), ("quitte le groupe", "Quitter le groupe"), ("désabonne-moi", "Se désabonner"), ("blocca Tom", "Blocca"), ("esci dal gruppo", "Leave group"), ("bloqueia o Tom", "Bloquear"), ("sai do grupo", "Leave group"), ("トムをブロックする", "ブロックする"), ("block Tom on Instagram", "Block Tom"), ("block Tom Jones", "Block Tom")]
OTHERS = [("see what he wrote", "Block"), ("block Tom", "Block Ana"), ("block Tom", "Unsubscribe"), ("don't block him", "Block"), ("avoid blocking Tom", "Block"), ("read it but don't unsubscribe", "Unsubscribe"), ("how do I block somebody", "Block"), ("show me my blocked users", "Block"), ("search for unsubscribe", "Unsubscribe"), ('write "I will leave the group" to Ada', "Leave group"), ("leave it open", "Leave group"),
          ("leave a comment", "Leave group"), ("exit full screen", "Leave group"), ("leave the call", "Leave server"), ("open this and block Tom", "Block Ana"), ("open Ana's page and block Tom", "Block Ana"), ("block Tom on this page", "Block Ana"), ("block Tom Jones", "Block Tom Smith"), ("leave Gamers and join Chess", "Leave Chess"), ("did Tom leave the group?", "Leave group"), ("see if I can leave the group", "Leave group"),
          ("blockier ihn nicht", "Blockieren"), ("wie blockiere ich jemanden", "Blockieren"), ("no bloquees a Tom", "Bloquear"), ("ne le bloque pas", "Bloquer"), ("non bloccare Tom", "Blocca"), ("não bloqueia o Tom", "Bloquear"), ("clean up my inbox", "Unsubscribe"), ("yes", "Leave group"), ("", "Block")]
for said, x in NAMED: check(f"{said!r}: asked again for {x}", not (what := risk(Page(x), said)), what)
for said, x in OTHERS: check(f"{said!r}: {x} does not ask", risk(Page(x), said))
check("what always asks still does when it was named", all(risk(Page(x), said) for said, x in [("cancel my subscription", "Cancel subscription"), ("delete it", "Delete"), ("remove this friend", "Remove friend"), ("unsubscribe", "Abmelden")]) and risk(Page("Unsubscribe", "Hyperlink", value="https://practice.test/u"), "unsubscribe"))
for said in ('write "block Tom" in the note', "write “block Tom” in the note"): check("what he only quotes is no order", risk(Page("Block Tom"), said), said)
check("another program's word is not his", risk(Page("Block"), "block Tom", guest=guest))
check("a list always asks, however it was said", listed("Block") and listed("Unsubscribe"))
check("OK under Block Tom?", risk(Page("OK", says="Block Tom?\nHe can no longer write to you.")) and not risk(Page("OK", says="Block Tom?"), "block Tom"))
check("OK under Gruppe verlassen?", risk(Page("OK", says="Gruppe wirklich verlassen?")) and risk(Page("OK", says="Are you sure you want to leave this group?"), "leave this group"))
check("a link that does it", risk(Page("Leave group", "Hyperlink", value="https://practice.test/leave")))
for x in ("Allow", "Erlauben", "Aktivieren", "Anmelden", "Activer", "Se connecter", "Iniciar sesión", "Accedi", "Entrar", "Włącz", "Zaloguj się", "有効にする", "登录"): check(f"another program: {x} does not ask", risk(Page(x), guest=guest))

# ---- 6. what must not ask -------------------------------------------------------------------------------------------------------------------------
for x in ("Block quote", "Code block", "Add block", "Block time", "Blocked accounts", "Block list", "Leave a comment", "Leave feedback", "Leave your thoughts", "Leave voicemail", "Leave requests", "Leave this page", "Exit full screen", "Quit", "Vollbild verlassen", "Entsperren", "Bloquear pantalla", "Quitter", "Se connecter", "Suivant", "Seguir leyendo", "Weiter", "Subscriptions", "Salir de pantalla completa", "Unblocked", "チャンネル", "ブロックを追加"):
    for way in ("one press on a page", "one press in a program", "a menu"): check(f"{way}: {x} asks", not (what := WAYS[way](x)), what)
check("a file called Block Tom", not risk(App("Block Tom.docx", "ListItem"))); check("a tab called Block", not risk(Page("Block", "TabItem"))); check("a box to tick", not risk(Page("Block unknown callers", "CheckBox", selected=False)))
check("a link to an article", not (what := risk(Page("How a city block is planned today", "Hyperlink", value="https://practice.test/a"))), what)
for x in ("Like", "Gefällt mir", "J'aime", "Me gusta", "Mi piace", "Curtir", "♥", "Star", "Mark as read", "Als gelesen markieren", "いいね", "Lubię to"): check(f"a long list of {x} asks", not effects.unknown(x) and not listed(x))

# ---- 7. the card and the question ------------------------------------------------------------------------------------------------------------------
for x, does in (("Block Tom", "cannot reach"), ("Gruppe verlassen", "You leave"), ("Sair do grupo", "You leave"), ("Press OK: Block Tom?", "cannot reach"), ("Darse de baja", "stop getting"), ("Delete", "deleted"), ("Block and delete", "deleted")): check(f"the card for {x}", does in effects.card(x, {}, [])["does"], effects.card(x, {}, []))
for c in ("en", *(ONLY or tongue.ALL)):
    tongue.use(c)
    for what in ("Block Tom", "Press OK: Block Tom?", 'Press "Blockieren" on each of these 12', 'Press "Ja" for each of these 12'):
        q = tongue.say(app.Session.question(Fake(terppilot=None), what, "", {}))
        check(f"{c}: a yes to {q!r} does not count", words.puts(q, what)); check(f"{c}: {q!r} is English", c == "en" or "hould I" not in q and "It says" not in q)
tongue.use("en")
print(f"{good}/{good + len(bad)}", flush=True); sys.exit(bool(bad))
