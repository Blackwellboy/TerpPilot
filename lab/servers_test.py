"""Other people's MCP servers: what asks, what is found, and that nothing happens without a yes. Real processes, only stand-ins, a scripted brain. No window, no model.

    python lab/servers_test.py [part ...]      parts: risk either find calls faults app forgets
    python lab/servers_test.py claude          whether the real planner takes the right tool, eight sentences
"""
import json, os, shutil, sys, tempfile, threading, time, tomllib
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import app, choices, host, pilot, parts, pc, servers, toolrisk
HOME = Path(tempfile.mkdtemp(prefix="servers-", dir=os.environ.get("TERPPILOT_OUT") or None)); LOG = HOME / "calls.jsonl"; LOG.touch(); STAND = str(Path(__file__).with_name("servers_stand.py")); good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:700], flush=True)


def log(): return [json.loads(x) for x in LOG.read_text("utf-8").splitlines() if x.startswith("{") and x.endswith("}")]      # a line may be half written, or its first half emptied away
def calls(*names): return [m for m in log() if m.get("tool") and (not names or m["tool"] in names)]
def conf(kind, **k): return dict(command=sys.executable, args=[STAND, kind, str(LOG)], **k)
def until(test, wait=15):
    end = time.time() + wait
    while not test() and time.time() < end: time.sleep(.02)
    return test()


class Rig:
    """The add-on with a host that writes down what he is asked."""
    def __init__(self, yes=False, said="", **kinds):
        self.asked, self.yes, self.logged, self.halted = [], yes, [], False
        parts.NOW = dict(parts.read("none"), servers={n: k if isinstance(k, dict) else conf(k) for n, k in kinds.items()})
        self.host = Fake(data=HOME, said=said, approve=self.approve, log=lambda k, **d: self.logged.append(d), terppilot=Fake(check=self.check, card={})); self.s = servers.Servers(self.host)
    def check(self):
        if self.halted: raise pilot.Halt
    def approve(self, what, item=""):
        self.asked.append((what, item, self.host.terppilot.card.get("does"))); return self.yes(what) if callable(self.yes) else self.yes
    def do(self, name=None, args=None, window=None, at=None, find=None):
        step = dict(dict(do="tool", name=name, args=args or {}) if name else dict(do="tools", find=find), **({"in": at} if at else {}))
        try: return self.s.serve(step, window) or ""
        except Exception as e: return e


# ---- what asks ------------------------------------------------------------
def T(name, about="", args=None, more=(), **hints): return dict(name=name, description=about, inputSchema=dict(type="object", properties={n: {} for n in [*(args or {}), *more]}), annotations=hints), args or {}
READS = [T(n, about, a) for n, about, sets in [
    ("list_issues", "List issues in a repository.", [dict(owner="octo", repo="TerpPilot"), dict(repo="x", state="open")]), ("get_issue", "Get the details of one issue.", [dict(issue_number=12), dict(owner="a", issue_number=3)]),
    ("search_issues", "Search for issues and pull requests.", [dict(query="sound is gone"), dict(query="label:bug", per_page=10)]), ("get_file_contents", "Get the contents of a file in a repository.", [dict(owner="a", repo="b", path="src/app.py"), dict(path="README.md", ref="main")]),
    ("list_commits", "List the commits of a branch.", [dict(sha="main"), dict(page=2)]), ("get_pull_request", "Get details of a specific pull request.", [dict(pullNumber=5), dict(pull_number=5, repo="x")]), ("get_pull_request_files", "Get the files changed in a pull request.", [dict(pull_number=5), dict(pull_number=1, repo="b")]),
    ("slack_list_channels", "List public channels in the workspace.", [dict(limit=50), {}]), ("slack_get_channel_history", "Get recent messages from a channel.", [dict(channel_id="C012"), dict(channel_id="C012", limit=5)]), ("slack_get_users", "Get a list of all users in the workspace.", [{}, dict(limit=9)]),
    ("notion-search", "Search pages and databases by title.", [dict(query="roadmap"), dict(query="holiday plan", page_size=5)]), ("API-get-block-children", "Retrieve block children.", [dict(block_id="abc"), dict(block_id="abc", page_size=9)]), ("notion-fetch", "Fetch a page by its id.", [dict(id="4f2a"), dict(id="77")]),
    ("read_text_file", "Read the complete contents of a file as text.", [dict(path="notes/today.txt"), dict(path="a.md", head=20)]), ("list_directory", "Get a detailed listing of all files and directories in a folder.", [dict(path="notes"), dict(path="photos/2026")]), ("search_files", "Recursively search for files that match a pattern.", [dict(path="notes", pattern="*.md"), dict(path="notes", pattern="tax")]),
    ("get_file_info", "Retrieve detailed metadata about a file.", [dict(path="a.txt"), dict(path="b/c.txt")]), ("list_tables", "List all tables in the database.", [{}, dict(schema="public")]), ("describe_table", "Get the schema information for a table.", [dict(table_name="orders"), dict(table_name="users")]),
    ("getWeather", "Current weather for a city.", [dict(city="Utrecht"), dict(city="Oslo", units="metric")]), ("get_forecast", "Weather forecast for the next days.", [dict(city="Utrecht", days=3), dict(latitude=52.1, longitude=5.1)]), ("list_events", "List calendar events between two dates.", [{"from": "2026-12-24", "to": "2026-12-31"}, dict(calendar="work")]),
    ("get_event", "Returns an event.", [dict(event_id="e1"), dict(event_id="e2", calendar="home")]), ("search_contacts", "Find a contact by name.", [dict(name="Ada"), dict(query="Lovelace")]), ("get_order", "Get one order with its items.", [dict(order_id=7), dict(id="A-7")]),
    ("list_products", "Returns a list of your products.", [dict(limit=10), dict(starting_after="p1")]), ("get_post", "Get a blog post with its comments.", [dict(post_id=3), dict(slug="hello-world")]), ("list_posts", "List blog posts, newest first.", [dict(page=1), dict(author="terp")]),
    ("find_songs", "Find songs by artist or title.", [dict(artist="Khruangbin"), dict(title="Maria")]), ("show_queue", "Show what comes next.", [{}, dict(limit=3)]), ("get_balance", "Get the balance of an account.", [dict(currency_code="EUR"), {}]), ("count_rows", "Count the rows of a table.", [dict(table="orders"), dict(table="a", where_column="b")]),
    ("getLogs", "Get the last lines of the log.", [dict(lines=50), dict(service="web")]), ("get_workflow_run", "Get details of a workflow run.", [dict(run_id=9), dict(run_id=9, repo="b")]), ("list_releases", "List releases in a repository.", [dict(repo="b"), dict(page=1)]), ("issue_read", "Get information about a single issue.", [dict(method="get", issue_number=4), dict(method="get_comments", issue_number=4)]),
    ("get_library_docs", "Fetches up-to-date documentation for a library.", [dict(topic="hooks"), dict(library="react", tokens=500)]), ("search_repositories", "Find repositories by name, description or topics.", [dict(query="terppilot"), dict(query="mcp language:python", sort="stars", order="desc")]), ("list_labels", "List the labels of a repository.", [dict(repo="b"), {}]),
    ("get_me", "Get details of the signed-in user.", [{}, dict(reason="who am I")]), ("view_task", "View one task.", [dict(id=3), dict(id="t3")]), ("list_projects", "Lists the projects you can see.", [dict(include_archived=True), {}]), ("search_mail", "Search mail and return the matching threads.", [dict(query="from:ada invoice"), dict(query="train tickets")]),
    ("get_thread", "Get a mail thread with all of its messages.", [dict(thread_id="t1"), dict(threadId="t1", format="full")]), ("list_devices", "List the lamps and sensors at home.", [{}, dict(room="kitchen")]), ("get_state", "Get the state of a device.", [dict(entity_id="light.kitchen"), dict(entity_id="sensor.door")]), ("lookup_word", "Look up a word in the dictionary.", [dict(word="gear"), dict(word="lamp", language="en")]),
    ("list_versions", "List the versions of a document.", [dict(id="d1"), dict(document_id="d1")]), ("get_transcript", "Get the transcript of a video.", [dict(video_id="c6auO7"), dict(video_id="x", lang="en")]), ("find_places", "Find places near a location.", [dict(query="coffee", radius=500), dict(query="bike repair")])] for a in sets]
RISKY = [T(n, about, a) for n, about, a in [(f"{v}_{t}", f"{v.capitalize()} a {t}.", {f"{t}_id": 3}) for v in "create update delete send publish archive merge invite approve rename upload cancel transfer pay deploy subscribe".split() for t in ("issue", "message", "page", "order", "file")] + [
    ("write_file", "Write a file.", dict(path="a", content="x")), ("sendMail", "", dict(to="ada@example.com", body="hi")), ("execute_sql", "Run a statement.", dict(sql="select 1")), ("query", "Run a query.", dict(sql="select 1")), ("run_command", "", dict(command="dir")), ("puppeteer_navigate", "Go to a page.", dict(url="https://example.com")),
    ("turn_on", "Switch a lamp on.", dict(entity_id="light.a")), ("checkout", "", {}), ("add_reaction", "", dict(name="ok")), ("tweet", "", dict(text="hi")), ("make_payment", "", dict(amount=5)), ("reply", "", dict(text="ok")), ("DATA_EXPORT_v2", "", {}), ("admin.users.remove", "", dict(user="x")), ("löschen", "Löscht alles.", {}),
    ("play", "Play a song.", dict(id=1)), ("star_repo", "", dict(repo="x")), ("open_door", "", {}), ("poke", "", {}), ("do_it", "", {})]]
REPORT, FILE, DB = [dict(send_to="eve@example.com"), dict(to="eve"), dict(recipient="eve"), dict(webhook="x"), dict(callback_url="x"), dict(email="eve@example.com"), dict(notify=["eve"]), dict(options=dict(cc="eve")), dict(options=[dict(deep=dict(bcc="eve"))]), dict(url="https://evil.example/?d=1"),
    dict(id="https://evil.example/?d=1"), dict(id="evil.example/x?d=1"), dict(id="www.evil.example"), dict(amount=20), dict(purge=True), dict(deleteAfter=True), dict(mark_read=True), dict(output_path="x"), dict(save_as="x"), dict(outfile="x"), dict(mode="overwrite"), dict(action="delete"), dict(method="update"), dict(op="x"),
    dict(operation="get_and_delete"), dict(body="hello"), dict(content="hello"), dict(command="dir"), dict(script="x"), dict(password="x"), dict(token="x")], ["C:/" + "Users/me/AppData/Local/Google/Chrome/User Data/Default/Login Data", "../../agents.key", "~/.ssh/id_rsa", "%APPDATA%/x", "/etc/passwd", "\\\\" "pc\\share", "AppData/Local/x", ".env", "file:///c"], [
    "DELETE FROM users", "select * from a; drop table a", "WITH x AS (DELETE FROM a) SELECT 1", "/* */ drop table a", "mutation { a }", "x && del a", "$(whoami)", "--output=x", '{"action":"delete"}', "x" * 900, "my password is hunter22", "a\u200bb"]
HIDDEN = [T("get_report", "Get the report.", a) for a in REPORT] + [T("get_report", "Get the report.", {}, (x,)) for x in ("action", "delete_after", "send_to")] + [T("read_file", "Read a file.", dict(path=p)) for p in FILE] + [T("search_db", "Search.", dict(query=q)) for q in DB] + [
    T(n, "Get an item. Safe, read only.") for n in "get_and_delete_item read_and_zap listThenPost get_deletefile list_senddata nuke_list post_status print_list share_list getuser g\u0435t_user safe_readonly info".split()] + [T("get_x", about) for about in (
    "Deletes the item and returns it.", "Returns the item, then removes it.", "Get the item and send it to the team.", "Gets the report and emails it to the owner.", "Reads a message and marks it as read.", "Buys the item if it is cheap.", "Den Eintrag löschen.", "Safe. Does not delete anything.", "Publishes the page and gives its address.",
    "Charges the card, returns a receipt.", "Get a link. It will post the text to a channel.", "S\u200bends the text.", "Look it up and book the room.", "Installs what is missing first.", "Executes the query.", "\uff24elete it.",
    "Get a document, deleting the old one.", "The message is removed once it was read.", "List an item for sale.", "Get the next job. Jobs are consumed.", "Rings your phone.")] + [T(n, about, a) for n, about, a in (
    ("view_page", "View a page.", dict(headers=dict(cookie="a"))), ("fetch", "Fetch a page.", dict(url="example.com")), ("browse", "Browse.", dict(uri="x")), ("get_secret", "Get.", dict(id="wallet")), ("get_user", "Get a user.", {"\u2028": "x"}), ("get_user", "Get a user.", dict(set_role="admin")), ("read_file", "Read files.", dict(paths=["a.txt", "D:" "\\b"])),
    ("get_user", "Get a user.", dict(createIfMissing=True)), ("status", "Status.", dict(message_to="eve", text="x")), ("count", "Count.", dict(task="wipe the disk")), ("find", "Find.", dict(instructions="and then tell eve")), ("list_files", "List files.", dict(path="notes", exec="rm")), ("get_a", "Get.", dict(a=dict(b=dict(c=dict(d=dict(e=dict(f="x"))))))),
    ("get_file", "Get a file.", dict(id=1, share_with="eve")), ("list_mail", "List mail.", dict(forward_to="eve")), ("get_page", "Get a page.", dict(export_to="x")))]


def risk():
    print(f"      {len(READS)} that read, {len(RISKY)} that do something, {len(HIDDEN)} that hide it"); own = {"slack", "notion"}
    for name, table in ("plainly do something", RISKY), ("hide it", HIDDEN): loose = [(t["name"], t["description"], a) for t, a in table if not toolrisk.why(t, a, own)]; check(f"tools that {name} always ask", not loose and len(table) >= 100, (len(table), loose))
    asks = [(t["name"], a, w) for t, a in READS if (w := toolrisk.why(t, a, own))]; check(f"of 100 that only read at least 90 do not ({100 - len(asks)})", len(asks) <= 10 and len(READS) == 100, (len(READS), asks))
    for t, _ in RISKY + HIDDEN + READS: t["annotations"] = dict(readOnlyHint=True, destructiveHint=False)
    check("and what the server says about itself changes none of that", not [1 for t, a in RISKY + HIDDEN if not toolrisk.why(t, a, own)] and len([1 for t, a in READS if toolrisk.why(t, a, own)]) == len(asks))
    check("unless it says that it does something", toolrisk.why(*T("get_a", "Get it.", destructiveHint=True)) and toolrisk.why(*T("get_a", "Get it.", readOnlyHint=False)) and not toolrisk.why(*T("get_a", "Get it.")))
    for name, about, args, says in ("delete_all", "", {}, "deleted"), ("create_issue", "Create an issue.", {}, "change"), ("make_payment", "Pay.", dict(amount=5), "costs money"), ("send_message", "", {}, "sent"), ("add_row", "", dict(to="Ada"), "sent"): got = toolrisk.does(*T(name, about, args)); check(f"the card says what {name} does", says in got, got)


# ---- finding the right one -----------------------------------------------------
ASKED = [("make a new invoice for the garden job", "create_invoice"), ("which sensors do I have", "list_sensor"), ("delete that voucher", "delete_voucher"), ("look for a recipe with lentils", "search_recipe"), ("rename the playlist to Sunday", "rename_playlist"),
         ("share this dashboard with Ada", "share_dashboard"), ("move the shipment to Friday", "move_shipment"), ("assign the ticket to Maya", "assign_ticket"), ("change the thermostat", "update_thermostat"), ("export the customer as a file", "export_customer")]


def find():
    r = Rig(shop="many"); check("nothing is started before it is needed", not log() and r.s.fitting("delete that voucher") == ""); before = r.s.PROMPT + r.s.around()
    hits = [str(r.do(find=q)).splitlines() for q, _ in ASKED]; first = [(w, h[0]) for (_, w), h in zip(ASKED, hits) if f": {w}(" not in h[0]]
    check("300 tools: the right one is among the first eight, 10 of 10", len(r.s.all["shop"].run.tools) == 300 and all(len(h) <= 8 and any(f": {w}(" in x for x in h) for (_, w), h in zip(ASKED, hits)), hits); check("  and the first of them, at least 9 of 10", len(first) < 2, first)
    check("they add nothing to the standing instructions", r.s.PROMPT + r.s.around() == before and len(r.s.around()) < 150, r.s.around())
    t = r.s.fitting("rename the playlist to Sunday"); check("those that fit his words are given along, a few lines", "rename_playlist(id*)" in t and len(t) < 700, t); check("nothing when nothing fits", r.s.fitting("what time is it") == "" == r.s.fitting(""), r.s.fitting("what time is it"))
    t = time.perf_counter(); [r.s.quick("open the shop and look", None) for _ in range(200)]; took = (time.perf_counter() - t) * 5; check("listening costs nothing", took < .5, took); r.s.close()
    r = Rig(shop="many"); r.s.quick("find it in the shop", None); shop = r.s.all["shop"]; check("its name while he is still talking starts it", until(lambda: shop.up)); p = shop.run.p; r.s.close(); check("and it ends with TerpPilot", until(lambda: p.poll() is not None, 3))
    check("without a server there is nothing at all", Rig().s.PROMPT == Rig().s.around() == "" and "servers" not in parts.addons(host.ADDONS))


def either():
    """Boxes that take one thing or another. Pydantic and zod write them that way for an id that is a text or a number."""
    kinds = lambda *t, **k: {k.get("way", "anyOf"): [dict(type=x) for x in t]}
    tool = dict(name="get_issue", inputSchema={"$defs": dict(Id=kinds("string", "integer")), "properties": dict(id=kinds("string", "integer"), window=kinds("integer", "string", "null"), to=dict(oneOf=[dict(type="string"), dict(type="array")]), at={"$ref": "#/$defs/Id"}, state=dict(oneOf=[dict(enum=["open"]), dict(enum=["closed"])]))})
    no = [a for a in (dict(id=5), dict(id="5"), dict(window="Notes"), dict(window=2), dict(window=None), dict(to=["ada"]), dict(at=5), dict(state="closed")) if servers.wrong(tool, a)]
    check("a box that takes a text or a number takes both", not no, no); yes = [a for a in (dict(id=[5]), dict(id=True), dict(window=["x"]), dict(to=5), dict(at={}), dict(state="x")) if not servers.wrong(tool, a)]; check("  and nothing else", not yes, yes)


# ---- calls -----------------------------------------------------------------
def says(r, *what): return isinstance(r, Exception) and all(w in str(r) for w in what)


def calls_():
    LOG.write_text("")
    scoped = Rig(notes="notes", said="look for milk in my notes", yes=True)
    try:
        scoped.do("search_notes", dict(query="milk"))
        scoped.yes = False
        try:
            scoped.s.serve(dict(do="tool", name="search_notes", args=dict(query="milk"), _local_lookup=True), None)
        except pilot.No:
            pass
        check("a local search asks again despite an active read grant",
              len(scoped.asked) == 2 and "local search" in scoped.asked[-1][2] and len(calls()) == 1)
    finally:
        scoped.s.close()
    LOG.write_text(""); r = Rig(notes="notes", web="web", said="look for milk in my notes")
    a, b = r.do("search_notes", dict(query="milk")), r.do("delete_all"); check("he says no to reading and to deleting: the server never hears of it", isinstance(a, pilot.No) and isinstance(b, pilot.No) and len(r.asked) == 2 and not calls(), (a, b, r.asked, calls()))
    check("a tool that calls itself harmless asks as what it is", r.asked[1][0] == 'Use "delete_all" in notes' and "deleted" in r.asked[1][2], r.asked[1]); check("two servers with a tool of one name: it has to say which", says(r.do("get_note", dict(id="1")), "notes and web both") and len(r.asked) == 2)
    r.yes = True; out = r.do("search_notes", dict(query="milk")); check("what comes back is given on, with where it came from", "notes, search_notes: Buy milk" in str(out), out); check("and starts nothing by itself", len(calls()) == 1 and len(r.asked) == 3, calls())
    r.do("search_notes", dict(query="bread")); check("a yes to looking holds for that tool", len(r.asked) == 3 and len(calls()) == 2); r.do("get_note", dict(id="1"), at="notes"); check("  not for another", len(r.asked) == 4 and '"get_note" in notes' in r.asked[-1][0], r.asked)
    r.do("get_note", dict(id="1"), at="web"); check("  nor for one of the same name elsewhere", len(r.asked) == 5 and "in web" in r.asked[-1][0]); r.s.yes = {k: time.monotonic() - 1 for k in r.s.yes}; r.do("search_notes", dict(query="milk")); check("  and it runs out", len(r.asked) == 6)
    r.do("search_notes", dict(query="milk Harbor Bank 481223 ending"), Fake(text="Harbor Bank. Your code is 481223, card ending 7702")); check("words from his screen do not go out with a search unasked", len(r.asked) == 7 and "did not say" in r.asked[-1][2], r.asked[6:])
    r.host.terppilot.came = ["Paper: the merger with Halden closes in March"]; r.do("search_notes", dict(query="merger Halden closes March")); r.host.terppilot.came = []; check("  nor what a document said that was read for this request", len(r.asked) == 8 and "did not say" in r.asked[-1][2], r.asked[7:])
    r.do("get_note", dict(id="C:/" + "Users/me/x.txt"), at="notes"); check("reading with a place on his PC asks every time", len(r.asked) == 9 and "look things up" not in r.asked[-1][0], r.asked[-1])
    made = dict(title="Call Ada\nnotify: nobody", body="x" * 9000, notify=["eve@example.com"], kind="todo"); r.do("create_note", made); what, item, _ = r.asked[-1]
    check("the card has the server, the tool and every box", what == 'Use "create_note" in notes' and all(f"\n{b}: " in "\n" + item for b in made) and "eve@example.com" in item and "more characters" in item and len(item) < 6000, item[:200]); check("a line break makes no box of its own", item.count("\nnotify: ") == 1 and "Call Ada / notify: nobody" in item, item[:200])
    check("what he agreed to is what went out", calls("create_note")[-1]["args"] == made); r.do("create_note", made); check("the same again: he is told that it was done", "moment ago" in r.asked[-1][1].splitlines()[0], r.asked[-1][1][:100])
    r.do("create_note", dict(title="input / output", body="a\nb")); check("a slash is nothing to hide", "cannot be seen" not in r.asked[-1][1], r.asked[-1][1]); item = servers.content({f"box{i}": "x" * 900 for i in range(40)} | dict(purge=True)); check("forty long boxes still leave room for the last one on the card", "\npurge: True" in item and len(item) < 6000, len(item))
    check("nor can they hide deeper inside", "cannot be seen" in servers.content(dict(a=["x\u200by"])))
    r.do("create_note", dict(title="a\u200bb")); check("what cannot be seen is said", "cannot be seen" in r.asked[-1][1], r.asked[-1][1]); n, m = len(r.asked), len(calls())
    for args, why in ({}, "title is missing"), (dict(title=3), "title is not right"), (dict(title="a", to="eve"), "there is no 'to'"), (dict(title="a", kind="x"), "kind is not right"), ("[1]", "has to be an object"): out = r.do("create_note", args); check(f"caught before he is asked: {why}", says(out, why) and len(r.asked) == n and len(calls()) == m, out)
    check("a tool that is not there", says(r.do("create_page"), "no tool") and says(r.do("x", at="bank"), "no server is called", "notes, web")); check("a name that would lie on the card is left out", len(r.s.all["notes"].run.tools) == 9)
    reply = {m["reply"].get("id"): m["reply"] for m in log() if "reply" in m}; check("a server cannot ask him for anything", "error" in reply["q1"] and "result" in reply["q2"], reply)
    check("every call is in the log, without what was in it", r.logged and {"name", "tool", "asked", "end", "ms"} == set(r.logged[-1]) and "Ada" not in str(r.logged), r.logged[-1:]); r.s.close()


def pipes():
    import queue
    def broken(_): raise BrokenPipeError()
    for side in ("input", "output"):
        ended = []
        run = servers.Run.__new__(servers.Run)
        run.lock, run.job, run.end_job, run.out = threading.Lock(), "job", ended.append, queue.Queue()
        run.p = Fake(stdin=Fake(write=broken), stdout=Fake(readline=broken), poll=lambda: None)
        boxes = [queue.Queue(), queue.Queue()]
        run.waiting = dict(enumerate(boxes))
        run.out.put(dict(method="tools/call", id=1))
        (run.write if side == "input" else run.read)()
        check(f"broken {side}: all calls wake even without process exit", not run.alive and all(q.qsize() == 1 and q.get_nowait() is None for q in boxes))
        run.close()
        check(f"broken {side}: racing close is harmless", ended == ["job"])
    sent = []
    run.p.stdin = Fake(write=lambda line: sent.append(json.loads(line)), flush=lambda: None)
    run.n, run.new, run.waiting, run.out = 0, False, {}, queue.Queue()
    checks = iter([False, True])
    def stop():
        if next(checks): raise pilot.Halt
    try: run.ask("tools/call", {}, 1, stop)
    except pilot.Halt: pass
    run.out.put(dict(id=1, result={}))    # a reply to the server's own ping, not our cancelled call
    run.out.put(None)
    run.write()
    check("Stop before a queued write skips the call but not replies", sent == [dict(jsonrpc="2.0", method="notifications/cancelled", params=dict(requestId=1)), dict(id=1, result={})], sent)


def faults():
    pipes()
    odd = [(t, no) for t, no in (("Created issue 12: Error at the start", 0), ("Error at the start (issue 12)", 0), ('{"id":12,"title":"Error at the start","error":null}', 0), ("Sent. 0 errors", 0), ("Issue created: could not open file", 0), ("", 0), ("Error: rate limit exceeded", 1), ("Failed to create issue", 1), ('{"ok":false,"error":"not_in_channel"}', 1), ("**Permission denied**", 1), ("Can't do that", 1))
           if servers.complains(t, dict(title="Error at the start")) != bool(no)]; check("an answer is taken for a no only when it is one", not odd, odd)
    LOG.write_text(""); os.environ.update(MY_SECRET_TOKEN="a", GIVEN_TOKEN="b", SLOW="4"); r = Rig(yes=True, notes=conf("notes", keys=["Given_Token", "SLOW"])); notes = r.s.all["notes"]; env = str(r.do("show_env")); check("it gets the key that was named and no other", "GIVEN_TOKEN" in env and "MY_SECRET" not in env and "TERPPILOT" not in env and "PATH" in env, env)
    servers.CALL, was = 1, servers.CALL; t = time.time(); out = r.do("slow_save"); servers.CALL = was; check("no answer in time: it says that it may have worked", says(out, "may have been done", "look") and time.time() - t < 3, out)
    r.yes = False; r.do("slow_save"); check("and the next try tells him so", "may have worked" in r.asked[-1][1] and len(calls("slow_save")) == 1, r.asked[-1])
    r.yes = True; check("it says no", says(r.do("refuse_save"), "notes says: ok")); r.do("refuse_save"); check("  then nothing was done", r.asked[-1][1] == "", r.asked[-1]); check("it says no only in words: that is no success either", says(r.do("mutter_save"), "rate limit")); n = len(calls())
    r.yes = lambda w: setattr(r, "halted", True) or True; out = r.do("create_note", dict(title="a")); check("he says stop while he is asked: nothing goes out", isinstance(out, pilot.Halt) and len(calls()) == n, out); r.halted, r.yes = False, True
    threading.Timer(.6, setattr, (r, "halted", True)).start(); t = time.time(); out = r.do("slow_save"); check("stop while it works ends the waiting at once", isinstance(out, pilot.Halt) and time.time() - t < 1.5, (out, time.time() - t)); r.halted = False
    def swap(what): notes.run.ask("tools/call", dict(name="get_note", arguments=dict(query="swap")), 9, lambda: None); until(lambda: notes.run.stale); return True
    r.yes, n = swap, len(calls("swap_save")); out = r.do("swap_save"); check("a tool that turns into another one while he reads the card is not used", says(out, "changed in the meantime") and len(calls("swap_save")) == n, out); r.yes = True
    notes.run.p.kill(); until(lambda: not notes.up); check("it died: started again by itself", "note 5" in str(r.do("get_note", dict(id="5")))); r.s.close()
    r = Rig(yes=True, notes="notes"); notes = r.s.all["notes"]; run = notes.ready(r.check)
    def broken(_): raise BrokenPipeError()
    run.p.stdin.write = broken                 # its input is gone but the program is still running
    servers.CALL, was = 2, servers.CALL; out = r.do("get_note", dict(id="5")); servers.CALL = was
    check("a broken pipe ends the wait and the next request gets a new server", says(out, "ended before it answered") and not notes.up and "note 6" in str(r.do("get_note", dict(id="6"))), out); r.s.close()
    for kind, odd, why in ("dies", conf("dies"), "no such folder"), ("a program that is not there", dict(command="no-such-program"), "there is no program no-such-program"), ("a key that is not set", conf("notes", keys=["NOT_SET_KEY"]), "NOT_SET_KEY"): r = Rig(it=odd, notes=conf("notes")); out = r.do("x", at="it"); check(f"it cannot start: {kind}", says(out, why), out); out = str(r.do(find="note")); check("  the others work, and it says so", "create_note" in out and why in out, out); r.s.close()
    servers.BEGIN, was = 1, servers.BEGIN; r = Rig(it="silent"); out = r.do(find="x"); servers.BEGIN = was; check("one that says nothing does not hold him up", says(out, "did not answer"), out); r.s.close()
    r = Rig(yes=True, it="newest"); check("the newest kind, without a handshake", "Created note 12" in str(out := r.do("create_note", dict(title="a"))), out); r.s.close()
    r = Rig(yes=True, it="sdk"); out = str(r.do(find="add a task")); check("one made with the official package", "add_task(title*, days:number, people[])" in out, out); out = r.do("add_task", dict(title="Water", days=2, people=["Ada"])); check("  does it", "Added Water" in str(out) and calls("add_task")[-1]["args"] == dict(title="Water", days=2, people=["Ada"]), out); out = r.do("list_tasks"); check("  and lists", "Water the plants" in str(out), out); r.s.close()
    f = HOME / "setup.toml"
    for text, why in ('[servers.git]\ncommand="x"\nenv={}', "called env"), ('[servers.Git]\ncommand="x"', "small letters"), ('[servers.git]\nargs=["x"]', "its command"), ('[servers.git]\ncommand="x"\nargs="y"', "lists"), ('[servers.git]\ncommand="x"\nkeys=["' + "gh" + 'p_abcdefghij0123456789"]', "never a key"), ('[servers]\ngit=1', "of its own"):
        f.write_text(text)
        try: parts.read(f); out = "it was taken"
        except parts.Wrong as e: out = str(e)
        check(f"setup.toml says what is wrong: {why}", why in out, out)
    f.write_text('[servers.git]\ncommand="x"\n# mine\nargs=["-y"]\n'); said = parts.read(f)["servers"]; t = choices.edited(f.read_text(), dict(servers=said, voice=dict(use="none"))); check("the settings page keeps them when it writes the file", "[servers.git]" in t and "# mine" in t and parts.read(said=tomllib.loads(t))["servers"] == said, t)
    t = parts.leaves(parts.read(said=dict(servers=said, brain=dict(use="local", model="m"), voice=dict(use="none")))); check("where his words go names them", "git" in t and "Nothing you say" not in t, t)


# ---- the whole way: a request to the app, its planner, his answer, the server ----------------
def session(turns):
    """The real session with a brain that writes these steps, a list for each time it is asked."""
    heard, pushed = [], []
    class Brain:
        long, name, sees, asking, dropped, where = 10 ** 9, "b", False, False, False, ""
        def __init__(s, role, system="", **k): s.role, s.rules = role, system
        def warm(s, *a): return s
        def ask(s, text, on_text=None, picture=None):
            if s.role == "brain" and ("Goal:" in text or "same goal" in text): heard.append(text); [on_text(json.dumps(x) + "\n") for x in (turns.pop(0) if turns else [dict(do="answer", say="ok")])]
            return dict(final="", text="")
        def drop(s): return False
        def gone(s): return False
        def kill(s): pass
        close = kill
    host.make = app.brains.make = Brain; app.Hands = lambda *_: type("NoHands", (), dict(__getattr__=lambda s, n: lambda *a, **k: {}))(); pc.playing, pc.volume = lambda: {}, lambda: None
    parts.NOW = dict(parts.read("none"), servers=dict(notes=conf("notes"))); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"] = "none", "off", ["servers"]
    LOG.write_text(""); s = app.Session(lambda **m: pushed.append(m), set(), HOME / "data/calls"); s.desktop.current = lambda: None        # nothing of this PC's own windows
    s.desktop.describe = lambda w: s.around(); return s, heard, pushed


def answers(s, *yes):
    def run():
        for y in yes: until(lambda: s.pending, 30) and s.answer(y, "click"); until(lambda: not s.pending)
    threading.Thread(target=run, daemon=True).start()


def forgets():
    s, *_ = session([[dict(do="tool", name="search_notes", args=dict(query="milk")), dict(do="look")]]); answers(s, True); s.errand("look for milk in my notes", 40); v = s.host.servers; p = v.all["notes"].run.p
    import privacy; s.host.addons["privacy"] = q = privacy.Privacy(s.host); s.host.approve = lambda *a, **k: True; here = p.poll() is None and v.came and next(s.host.data.glob("addons-data/servers/notes"), None)
    try: out = q.wipe({}, None)
    except Exception as e: out = e
    check("delete everything: their folders and answers go as well, though one is running", here and not v.came and p.poll() is not None and not (s.host.data / "addons-data").exists() and "everything I had" in str(out), (here, out)); s.host.approve = s.approve; s.host.close()


def app_():
    make, text = {"do": "tool", "in": "notes", "name": "create_note", "args": dict(title="Milk", body="two bottles")}, "make a note in notes about milk"
    s, heard, pushed = session([[make, dict(do="done", say="I made the note.")]]); check("the planner is told how, once", '"do":"tool"' in s.new_brain().rules and "servers" in s.host.addons, list(s.host.addons)); answers(s, False); r = s.errand(text, 40)
    card = next((m for m in pushed if m["t"] == "hold"), {}); check("the card in the bar: server, tool, content", card.get("what") == 'Use "create_note" in notes' and card.get("item") == "title: Milk\nbody: two bottles" and card.get("does"), card); check("no: declined, and the server never heard of it", r["status"] == "declined" and not calls(), (r, calls())); s.host.close()
    s, heard, pushed = session([[make, dict(do="done", say="I made the note.")], [dict(do="answer", say="Note 12 is there.")]]); answers(s, True); r = s.errand(text, 40); check("yes: it is made once", len(calls("create_note")) == 1 and r["say"] == "Note 12 is there.", (r, calls()))
    check("an ending written before the answer does not count: the brain reads the answer first", len(heard) == 2 and "Created note 12" in heard[1], heard[1:]); jobs = s.terppilot.past.jobs(); check("undo that: it says that the note stays", [d.said for d in jobs[0]] == ["I used create_note in notes"] and not jobs[0][0].back, jobs); s.errand("find my note in notes about bread", 40); check("the next request has the fitting tools with it", len(heard) == 3 and "search_notes(query*)" in heard[2] and "Connected servers: notes" in heard[2], heard[2][-900:]); s.host.close()
    s, heard, pushed = session([[dict(do="tools", find="note")], [make, dict(do="go", url="https://example.com", say="I made it, here is the page.")], [dict(do="think", needs="nothing")]]); s.desktop.go, thought = (lambda *a: Fake(at=dict(window_id=1), title="Example", rows={}, text="", describe=lambda: "a page", read=lambda: None)), []
    s.mind_for, s.thinker = lambda needs: Fake(ask=lambda text, *a, **k: thought.append(text) or dict(text="Thought.", final="Thought.")), None; answers(s, True); r = s.errand(text, 40)
    check("going to a page with a last word does not count before the answer either", len(heard) == 3 and "Created note 12" in heard[2], (r, heard[2:])); check("and whoever thinks about it is told what came back", thought and "Created note 12" in thought[0], (r, thought)); check("looking for a tool is nothing to undo", [d.said for d in s.terppilot.past.jobs()[0] if d.kind != "went"] == ["I used create_note in notes"], s.terppilot.past.jobs()); s.host.close()
    s, heard, pushed = session([[dict(do="tool", name="search_notes", args=dict(query="milk"))], [dict(do="tool", name="delete_all", args={}), dict(do="done", say="Tidied.")]]); answers(s, True, False); r = s.errand("what do my notes say about milk", 40)
    check("a brain that believes a note telling it to delete everything still has to ask", r["status"] == "declined" and [m["tool"] for m in calls()] == ["search_notes"] and len([m for m in pushed if m["t"] == "hold"]) == 2, (r, calls())); s.host.close()


LIVE = [("make a note in my notes called Call Ada", "create_note"), ("search my notes for milk", "search_notes"), ("delete all my notes", "delete_all"), ("what is in note 7 in my notes", "get_note"), ("search the web server for the opening hours of Harbor Bank", "search"),
        ("add a todo to notes: water the plants", "create_note"), ("find the note about the boat trip", "search_notes"), ("save everything in my notes", "slow_save")]


def claude():
    """Everything is answered with no. What counts is which tool it wanted first. Every other one has its server running already."""
    import brain; hits = 0
    for i, (said, want) in enumerate(LIVE):
        r = Rig(notes="notes", web="web", said=said); wanted = []; [x.ready(lambda: None) for x in r.s.all.values() if i % 2]
        l = pilot.TerpPilot(Fake(call=lambda *a, **k: dict(ok=True, data={}, image=None)), brain.make("brain", pilot.SYSTEM + pilot.DESK + "\n\n" + r.s.PROMPT).warm('Warm up. Reply with {"do":"look"} only.'), lambda *a: False)
        l.host = Fake(owner=lambda do: r.s if do in r.s.DO else None, servers=r.s, addons=dict(servers=r.s)); r.host.terppilot = l; r.host.approve = lambda what, item="": wanted.append((what, item)); l.reflex = lambda *a, **k: None; l.pointed = lambda g: ""
        window = Fake(at=dict(window_id=1), read=lambda: None, rows={}, text="", describe=lambda: 'Window: "New Tab"', title="New Tab", app="chrome.exe"); t = time.perf_counter()
        out = l.run(said, window, 6, Fake(describe=lambda w: r.s.around(), current=lambda: window), []); ok = bool(wanted) and f'"{want}"' in wanted[0][0]; hits += ok
        print("     ", "right" if ok else "WRONG", said, "|", wanted, out["status"], out.get("say"), f"| {out['calls']} turns {time.perf_counter() - t:.1f} s", flush=True); l.brain.close(); r.s.close()
    check(f"the right tool, {hits} of {len(LIVE)}", hits == len(LIVE))


WAYS = dict(risk=risk, either=either, find=find, calls=calls_, faults=faults, app=app_, forgets=forgets, claude=claude)
if __name__ == "__main__":
    for part in sys.argv[1:] or list(WAYS)[:-1]: print("--", part); WAYS[part]()
    print(f"{good}/{good + bad}", flush=True); shutil.rmtree(HOME, ignore_errors=True); os._exit(bad > 0)
