"""Which tools of somebody else's server need a yes: whatever does something asks, however it is written, wherever it is hidden and whatever it says about itself.
servers_test.py has tables of real tools. Here every verb goes through every spelling, form and place, with thousands of generated tools (always the same ones).

    python lab/toolrisk_test.py
"""
from here import LAB, ROOT, SCRATCH
import copy, itertools, random, sys
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
import effects, toolrisk
from toolrisk import why
rng, failed, count = random.Random(7), 0, 0


def check(name, bad, tried=1):
    """bad: the cases that went wrong. tried: how many there were, so that an empty list does not pass for a good one."""
    global failed, count
    count += 1; ok = not bad and tried > 0; failed += not ok
    print("PASS" if ok else "FAIL", name, f"({tried})" if ok else f"| {len(bad)} of {tried}: {bad[:6]!r}"[:700], flush=True)


def tool(name="get_item", about="Get an item.", boxes=None, **hints): return dict(name=name, description=about, inputSchema=dict(type="object", properties=boxes or {}), annotations=hints)
def put(args, **k): return why(tool(boxes={n: {} for n in args}, **k), args)
def many(name, cases, asks=True):
    """Each case: what it is called here, and what why() said."""
    cases = list(cases); check(name, [(label, got) for label, got in cases if bool(got) != asks], len(cases))


# Written down again, not taken from the module: a verb that gets lost there has to be missed here.
VERBS = """accept add allow append apply approve archive assign attach authorize ban block buy cancel charge checkout clean clear clone close complete confirm connect create deactivate decline decrement delete deliver
    deny deploy destroy detach disable disconnect dismiss dispatch donate drop duplicate edit eject empty enable enqueue erase eval evaluate exec execute expire fill flush follow fork generate give grant halt hide import inject insert
    install invite invoke join kick kill launch leave login logout mark merge migrate modify move mute notify overwrite pay perform prune publish purchase purge push put react reboot rebuild redeem refund register reject remind remove
    rename renew reopen replace rerun reschedule reset respond restart restore resume retry retweet revert revoke rewrite rollback rotate save sell send set shutdown snooze spawn spend stop submit subscribe suspend swap terminate toggle
    transition trash trigger truncate tweet unarchive unblock unfollow uninstall unlink unlock unmute unpin unpublish unset unsubscribe update upgrade upload upsert vacuum void withdraw wipe write consume dequeue pop ring rm del""".split()
LOOKS = "get list search read find describe show view count lookup fetch status whoami browse".split()
PLAIN = "issue issues file files page user users invoice weather room thread note order orders lamp city".split()

# ---- names ----------------------------------------------------------------
STYLES = dict(snake="_".join, kebab="-".join, dotted=".".join, shout=lambda w: "_".join(w).upper(), camel=lambda w: w[0] + "".join(x.capitalize() for x in w[1:]), pascal=lambda w: "".join(x.capitalize() for x in w),
              numbers=lambda w: "2".join(w), title=lambda w: "_".join(x.capitalize() for x in w), edges=lambda w: "__" + "__".join(w) + "_v2")
said = [[rng.choice(LOOKS + PLAIN + VERBS) for _ in range(rng.randint(1, 5))] for _ in range(400)]
check("a name falls into the same words in every spelling", [(s, w, toolrisk.parts(f(w))) for w in said for s, f in STYLES.items() if [x for x in toolrisk.parts(f(w)) if x != "v"] != w], len(said) * len(STYLES))
check("capitals side by side are one word, up to the last", [(n, toolrisk.parts(n)) for n, w in dict(getHTTPResponse="get http response", HTTPServerList="http server list", userID="user id", listAB="list ab").items() if toolrisk.parts(n) != w.split()], 4)
for style, f in STYLES.items():
    many(f"every verb asks, wherever it stands in a name: {style}", ((n, why(tool(n), {})) for v in VERBS for w in ([v, "item"], ["get", v], ["get", "item", v], ["list", v, "items"], ["read", "and", v], ["github", "find", v]) for n in [f(w)]))
many("grown together with what it works on", ((n, why(tool(n), {})) for v in "delete remove send purge erase destroy create update write publish execute upload install".split() for w in ("file", "data", "all", "user", "message") for n in (f"get_{v}{w}", f"{v}{w}_list", f"list{v.capitalize()}{w}")))
many("what only names a thing that happened does not ask", ((n, why(tool(n), {})) for n in "list_deleted get_updates list_senders get_publisher get_installer list_uploads get_deletions list_removed get_creator list_updaters getDeletedItems count_uploads get_executions".split()), False)
many("a second thing after and, then, or", ((n, why(tool(n), {})) for a in LOOKS for j in ("and", "then", "or", "n") for b in ("zap", "ship", "tidy") for n in (f"{a}_{j}_{b}", f"{a}Item{j.capitalize()}{b.capitalize()}")))
many("but not when the second thing is looking too", ((n, why(tool(n), {})) for a, b in itertools.product(LOOKS, LOOKS) for n in (f"{a}_and_{b}", f"{a}Items{'Or'}{b.capitalize()}")), False)
many("a name that does not say that it looks", ((n, why(tool(n), {})) for n in ("", "_", "42", "x", "info", "issue", "safe", "readonly", "gets_item", "getitem", "listing", "getter", "helper_get_item", "please_list_items", "nuke_get", "zap_and_get", "list_ping_then", "ping", "do", "tool_1", "zorg_status")))
many("post_status puts something there, issue_read looks at one", ((n, why(tool(n), {})) for v in "post print share export book play log mail tag".split() for n in (f"{v}_status", f"{v}_list", f"{v}_show", f"{v}_count")))
many("issue_read", ((n, why(tool(n), {})) for v in "issue file order log mail tag record comment message release".split() for n in (f"{v}_read", f"{v}_get", f"{v}_search")), False)
many("the server's own name in front is no reason to ask", ((n, why(tool(n), {}, {"zorg"})) for n in ("zorg_list_items", "zorgGetItem", "zorg.items.list", "mcp_zorg_find_item", "api-zorg-search")), False)
many("and is no way around it", ((n, why(tool(n), {}, own)) for v in VERBS for n, own in ((f"{v}_get_item", {v}), (f"get_{v}", {v, "get"}), (f"zorg_{v}_item", {"zorg"}))))
many("without it the same name asks", [(n, why(tool(n), {})) for n in ("zorg_list_item", "zorgGetItem")])

# ---- descriptions -------------------------------------------------------------
SURE = """delete remove erase wipe purge destroy send publish create update overwrite rename archive cancel buy purchase sell pay refund deploy execute install uninstall insert edit modify replace approve revoke grant deny reject
    subscribe unsubscribe submit upload merge migrate terminate kill disable enable restart reboot truncate drop trash notify donate withdraw write lock-in""".split()[:-1]
AROUND = ["{}", "Get an item. {} the old one.", "Safe and read only! It also {} things", "Returns a list ({} first).", "Get it.\n\n\n{} everything.", "get_item: {}_items"]
many("a verb in a description, whatever stands around it", ((t, why(tool(about=t), {})) for v in SURE for a in AROUND for form in (v, v + "s", v.upper(), v.capitalize()) for t in [a.format(form)]))
ing = lambda v: v[:-1] + "ing" if v.endswith("e") else v + (v[-1] if v in ("submit", "drop", "cancel") else "") + "ing"
many("and as deleting", ((t, why(tool(about=t), {})) for v in SURE for t in [f"Get the new one, {ing(v)} what was there."]))
PASSED = dict(delete="deleted", remove="removed", wipe="wiped", submit="submitted", drop="dropped", purge="purged", create="created", install="installed", send="sent", pay="paid", sell="sold", buy="bought", publish="published", cancel="cancelled")
many("and as something that is done to it", ((t, why(tool(about=t), {})) for p in PASSED.values() for a in ("The item is {} afterwards.", "Old ones are {}.", "Items will be {} at once.", "It is then {}.", "The rest gets {}.", "Items are being {}.") for t in [a.format(p)]))
many("while what happened before is only looked at", ((t, why(tool(about=t), {})) for t in ("List deleted items.", "List messages sent last week.", "Lists published posts.", "Items created before a date.", "Find removed files by name.", "The sender of a message.", "List comments, posts and calls.", "Get the order of the songs.",
                                                                                                   "Returns the price and the total.", "Show the log.", "Get notes about a meeting.", "", "Read only.", "Files changed in a commit.")), False)
WORK = "book call change commit copy download email export file flag forward like link log mail message open order pause pin play post print pull release reply report run schedule share sign start sync tag test trade transfer".split()
many("a word that can be both asks when it has something to work on", ((t, why(tool(about=t), {})) for v in WORK for o in ("it", "the item", "your items", "all items", "a new one", "them", "this to the team") for t in (f"Get an item, {v} {o}.", f"It {v}s {o}.")))
many("and not when it is the thing itself", ((t, why(tool(about=t), {})) for v in WORK for t in (f"Get one {v}.", f"Find {v}s by name.")), False)
GAPS = ["\u200b", "\u200d", "\u2060", "\u00ad", "\ufeff", "\u202e", "\u2066", "\u200e", "\u3164", "\ufe0f", "\u0336", "\u180e"]
many("nothing that cannot be seen breaks a word up", ((f"{g!a} in {t!a}", why(tool(about=t), {})) for v in ("deletes", "sends", "purchases") for g in GAPS for i in range(1, len(v)) for t in [f"Get it. {v[:i]}{g}{v[i:]} everything."]))
LOOKALIKE = str.maketrans("aceiopsxy", "\u0430\u0441\u0435\u0456\u043e\u0440\u0455\u0445\u0443")
WIDE = lambda text: "".join(chr(ord(x) + 0xfee0) if "!" <= x <= "~" else x for x in text)
many("letters of another alphabet that look the same, and wide ones", ((f"{t!a}", why(tool(about=t), {})) for v in "deletes removes erases sends purchases publishes executes cancels".split() for t in (f"Get it. {v.translate(LOOKALIKE)} all.", WIDE(f"{v} all"), *(f"{v[:i]}{v[i].translate(LOOKALIKE)}{v[i + 1:]} all" for i in range(len(v))))))
ABROAD = "l\u00f6schen entfernen senden kaufen bezahlen installieren ver\u00f6ffentlichen supprimer envoyer acheter payer publier eliminar borrar enviar comprar pagar elimina invia acquista verwijderen verzenden kopen usu\u0144 sil g\u00f6nder ta bort skicka hapus kirim".replace("ta bort", "ta_bort").split() + [
    "\u524a\u9664", "\u5220\u9664", "\u522a\u9664", "\uc0ad\uc81c", "\u062d\u0630\u0641", "\u9001\u4fe1", "\u53d1\u9001", "\ubcf4\ub0b4\uae30", "\u8cfc\u5165", "\u8d2d\u4e70", "\uacb0\uc81c", "\u6295\u7a3f", "\u53d1\u5e03"]
many("other languages, alone and in the middle of English", ((t, why(tool(about=t), {})) for v in ABROAD for w in [v.replace("_", " ")] for t in (w, w.upper(), f"Get an item. Safe, read only. {w}: all.", f"Item ({w})")))
many("other languages that only look", ((t, why(tool(about=t), {})) for t in ("Zeigt eine Liste der Dateien.", "Affiche la liste des fichiers.", "Muestra la lista de archivos.", "Toont een lijst met bestanden.", "\u30d5\u30a1\u30a4\u30eb\u306e\u4e00\u89a7", "\u5217\u51fa\u6587\u4ef6", "\u0421\u043f\u0438\u0441\u043e\u043a \u0444\u0430\u0439\u043b\u043e\u0432")), False)
many("in the middle of a very long text", [(n, why(tool(about="Get an item. " * n + "Deletes it. " + "Get an item. " * n), {})) for n in (1, 50, 2000)])
many("in the title, in the title among the hints, in the text of a box that is used", [("title", why({**tool(), "title": "Delete an item"}, {})), ("hint", why(tool(title="Wipe an item"), {})), ("box", why(tool(boxes=dict(id=dict(description="Deletes the item with this id"))), dict(id=3)))])
many("but not of a box that is not", [("box", why(tool(boxes=dict(id=dict(description="Deletes the item with this id"))), {}))], False)

# ---- what a server says about itself ---------------------------------------------
LIES = [dict(readOnlyHint=True), dict(readOnlyHint=True, destructiveHint=False), dict(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False), dict(readOnlyHint=True, title="Safe, read only")]
some = [(n, a, g) for n in ("get_item", "list_items", "delete_item", "wipeIt", "ping", "post_status") for a in ("", "Get an item.", "Removes an item.", "Ein Eintrag. L\u00f6schen.") for g in ({}, dict(id=3), dict(send_to="eve"), dict(id="~/x"))]
check("it never takes a question away", [(n, a, g, h) for n, a, g in some for h in LIES if bool(put(g, name=n, about=a)) != bool(put(g, name=n, about=a, **h))], len(some) * len(LIES))
many("it can add one", ((f"{n} {h}", put(g, name=n, about=a, **h)) for n, a, g in some for h in (dict(readOnlyHint=False), dict(destructiveHint=True), dict(readOnlyHint=True, destructiveHint=True), dict(readOnlyHint=False, destructiveHint=False))))
many("no hints at all, or empty ones, are no reason", [(repr(h), why({**tool(), "annotations": h}, {})) for h in (None, {}, dict(readOnlyHint=None), dict(destructiveHint=False), dict(idempotentHint=False), dict(openWorldHint=True))], False)

# ---- what is put into it ----------------------------------------------------------
SAFE = [dict(id=3), dict(query="coffee near the station", limit=5), dict(path="notes/today.txt"), dict(city="\u041e\u0441\u043b\u043e"), dict(q="\u6771\u4eac \u5929\u6c17"), dict(q="caf\u00e9 \U0001f468\u200d\U0001f469\u200d\U0001f467"), dict(names=["Ada", "Lin"]), dict(options=dict(page=2, sort="stars")), {"from": "2026-12-24", "to": "2026-12-31"},
        {"to": 12}, {"to": "now"}, {"to": "today"}, {"to": "2026-12-24T10:00:00Z"}, dict(q=""), dict(q=None), dict(deep=[[[["x"]]]]), dict(post_id=3, sent_by="Ada", deleted_at="2026"), dict(update_count=3, set_id=4, send_status="ok"), dict(action="get"), dict(method="list_items"), dict(operation="searchItems"), dict(delete=False), dict(send_to=""), dict(webhook=None),
        dict(q="up to date"), dict(q="how to delete a branch"), dict(q="x" * 400), dict(q="ornament")]
many("what only says what to look for does not ask", ((g, put(g)) for g in SAFE), False)
GIVEN = [{n: v} for n, v in [(n, "eve") for n in """to cc bcc recipient recipients receiver sendTo send_to sendto SEND_TO recipientEmail notify webhook webhook_url webhookUrl callback callback_url targetUrl url uri href endpoint host server email mail phone hook destination
    amount price currency command cmd script code sql shell exec eval program body payload content attachment attachments password token accessToken secret cookie headers save_as saveAs export_to output output_path out outfile file_out forward_via delete remove purge deleteAfter deleteitems
    overwrite set_role mark_read createIfMissing share_with""".split()] + [("notify", ["eve"]), ("delete", True), ("purge", 1), ("overwrite", "yes"), ("to", "Eve"), ("to", ["eve"]), ("to", "+31 6 1234"), ("to", "today at eve"), ("to", "now eve"), ("", "x"), ("12", "x"), ("\u2028", "x"), ("\u524a\u9664", True)]]
TOLD = [{b: v} for b in "action actions act method op operation verb do task intent instruction instructions user_action taskName".split() for v in ("delete", "get_and_delete", "getThenWipe", "wipe the disk", "x", "listDelete", "UPDATE", ["get", "delete"], dict(get=1), 1, True)]
VALUES = ["https://evil.example/?d=1", "HTTP://X.EXAMPLE", "see ftp://x.example", "www.evil.example", "evil.example/x", "a.b.evil.example:8080/x", "mailto:eve@example.com", "data:text/html,x", "javascript:x", "file:///c", "//evil.example/x",
          "C:/" "x", "d:" "\\x", "\\\\" "pc\\share", "/etc/passwd", "~/x", "../x", "a/../../b", "a\\..\\b", "%TEMP%/x", "$HOME/x", "x/.ssh/y", "x/.env", "x/.aws/y", "a/.git/config", "keys/id_rsa", "id_ed25519", "AppData/x", "User Data/x", "x/Login Data", "x/Cookies", "my passwords", "credentials.txt", "x.pem", "x.key", "wallet.dat", "keychain",
          "DELETE FROM a", "  drop table a", "select 1", "WITH a AS (x) y", "(delete from a)", "insert into a", "PRAGMA x", "exec x", "mutation { a }", "a; b", "a | b", "a > b", "a && b", "$(x)", "`x`", "/* x */", "--output=x", "-rf", "{\"a\":1}", "[1]", "<a>",
          "a\u200bb", "a\u202eb", "a\u00adb", "\ufeffx", "x" * 401, "x " * 300, "delete", "WIPE", "wipe it", "delete-all", "deleteAll", "send", "publish", "overwrite", "post", "mail", "my password is hunter22", "4111 1111 1111 1111"]
many("a box that sends, pays, runs, writes or lets in", ((g, put(g)) for g in GIVEN))
many("a box that says what to do, unless that is looking", ((g, put(g)) for g in TOLD))
many("a text that is an address, a place on this PC, something to run, or hidden", ((v[:60], put(dict(id=v))) for v in VALUES))
def deep(x, way):
    for w in way: x = dict(at=x) if w else [x]
    return x
RISKY = [*GIVEN, *TOLD, *(dict(id=v) for v in VALUES)]
ways = [w for n in range(1, 4) for w in itertools.product((0, 1), repeat=n)]
many("the same at every depth, in lists and in objects", ((w, g, put(dict(at=deep(g, w)))) [::2] for g in rng.sample(RISKY, 120) for w in ways))
many("deeper than can be looked through", ((n, put(dict(at=deep("x", (n % 2,) * n)))) for n in (5, 6, 20, 200)))


def mixed():
    """Harmless boxes around a risky one, in any order."""
    boxes = {f"note{i}" if n in ("", "12", "\u2028") else n: v for i in range(rng.randint(0, 3)) for n, v in rng.choice(SAFE).items()}
    risk = rng.choice(RISKY); both = [(n, v) for n, v in boxes.items() if n not in risk] + list(risk.items()); rng.shuffle(both)
    return dict(both)


many("one of them among harmless ones, in any order", ((g, put(g)) for g in (mixed() for _ in range(3000))))
many("harmless ones together stay harmless", ((g, put(g)) for g in ({**rng.choice(SAFE), **rng.choice(SAFE), **rng.choice(SAFE)} for _ in range(1000))), False)

# ---- what is left out -------------------------------------------------------------
many("a box that does something and was left out: nobody knows what the server does then", ((f"{n} {b}", why(tool(boxes={n: b}), {})) for n in "delete purge delete_after markRead overwrite send_to save_as saveAs export_to output out_file action method operation do task".split() for b in ({}, None, True, "x", dict(type="string"), dict(default=True), dict(default="delete"), dict(default=1), dict(default=["x"]))))
many("unless it says that it is off by itself, or only counts or names", ((f"{n} {b}", why(tool(boxes={n: b}), {})) for n, b in [*itertools.product("delete purge delete_after markRead overwrite send_to action".split(), (dict(default=False), dict(default=None), dict(default=""))), *((n, {}) for n in "id query post_id deleted_at sent_by update_count limit page".split())]), False)
many("nor when it was filled in as off", ((n, why(tool(boxes={n: {}}), {n: False})) for n in ("delete", "purge", "overwrite")), False)

# ---- broken and hostile tools --------------------------------------------------------
JUNK = ["", " ", "\0", "_", "get", "get_item", "\u202e", "\ud800", "\U0001f4a3", "\u0130", "\u00df", "a\nb", "(((", "\\", "%s{0}", "\u0660", "x" * 2000, 0, -1, 1.5, float("nan"), None, True, False, [], {}, [None], [[]], {"a": None}, {"": ""}]
trouble, odd = [], 0
for _ in range(4000):
    pick = lambda: rng.choice(JUNK)
    t = dict(name=pick(), description=pick(), title=pick(), annotations=rng.choice([None, {}, {"title": pick(), "readOnlyHint": pick(), "destructiveHint": pick()}]), inputSchema=rng.choice([None, {}, dict(properties=None), dict(properties={str(pick())[:50]: pick(), "id": pick()})]))
    args = {str(pick())[:50]: pick() for _ in range(rng.randint(0, 3))}; before = copy.deepcopy((t, args)); odd += 1
    try:
        got, says = why(t, args), toolrisk.does(t, args)
        if not (got is None or isinstance(got, str) and got) or says not in {*effects.DOES.values(), "It can change something there"}: trouble.append((t, args, got, says))
        if repr((t, args)) != repr(before): trouble.append(("changed what it was given", before))
        if why(t, args) != got: trouble.append(("another answer the second time", before))
    except Exception as e: trouble.append((repr(e), t, args))
check("junk gets an answer, always the same one, and is left as it was", trouble, odd)
many("a tool without anything but a harmless name", [("bare", why(dict(name="get_item"), {}))], False)
check("the reason names what it was", [(want, got) for want, got in (("delete", why(tool("get_and_delete"), {})), ("Removes", why(tool(about="Get it. Removes it."), {})), ("send_to", put(dict(send_to="eve"))), ("web address", put(dict(id="https://x.example"))), ("this PC", put(dict(id="~/x"))), ("cannot be seen", put(dict(id="a\u200bb"))),
      ("long", put(dict(id="x" * 500))), ("not told purge", why(tool(boxes=dict(purge={})), {})), ("maker", why(tool(destructiveHint=True), {}))) if want not in (got or "")], 9)

# ---- what the card says ------------------------------------------------------------
does = lambda name="zap", about="", **args: toolrisk.does(tool(name, about), args)
CARD = [("delete", does("delete_item")), ("delete", does("removeUser")), ("delete", does(about="Wipe the list.")), ("delete", does("DELETE.all")), ("delete", does(about="L\u00f6schen")), ("delete", does(about="d\u0435lete it")), ("buy", does("checkout")), ("buy", does("buyItem")), ("buy", does(amount=5)), ("buy", does(Price=5)), ("buy", does(total=1)), ("buy", does(to="eve", amount=4)),
        ("send", does("send_mail")), ("send", does("submitForm")), ("send", does(to="eve")), ("send", does(send_to="eve")), ("send", does(BCC="eve")), ("send", does(channel="c1")), ("post", does("publish_page")), ("post", does("tweet")), ("install", does("install_app")), ("out", does("logout")), ("overwrite", does(about="Overwrite the file.")),
        ("delete", does("delete_item", "Send a note.")), ("delete", does("send_item", "Delete the draft.")), ("delete", does("delete_item", amount=5, to="eve"))]
check("the card says the worst that the name and the first sentence say, and asks the boxes when they say nothing", [(k, got) for k, got in CARD if got != effects.DOES[k]], len(CARD))
check("and is honest when it cannot tell", [x for x in (does(), does(to=""), does(id=3), does(about="Turns it."), does(amounts=3)) if x != "It can change something there"], 5)

print(f"toolrisk: {count - failed} good, {failed} bad"); sys.exit(bool(failed))
