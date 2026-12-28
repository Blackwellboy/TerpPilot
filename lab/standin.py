"""Stand-ins for the programs TerpPilot talks to, each a real process that can be made to fail: the driver, Claude Code and Codex. Used by soak_test.py.

    python lab/standin.py driver|claude|codex FILE      FILE says how it behaves right now: {"claude": "ok", "steps": [...], "write": {"words in the question": "what it answers to that"}, ...}

    claude   ok | offline (keeps trying, as the real one does) | drops (answers with a connection error) | limit | out (signed out) | dies | dies once | half (writes one step, then goes offline)
    driver   ok | dies | hangs | click (dies of that one)     codex   ok | drops (the open call ends) | dies
"""
import json, msvcrt, os, sys, threading, time
KIND, FILE = sys.argv[-2:]
FAILS = dict(drops="API Error: Unable to connect to API (ConnectionRefused)", limit="You've hit your limit · resets 3pm (Europe/Berlin)", out="Not logged in · Please run /login")


def follow(owner):
    # Even a hung driver or a reader whose mode file was removed must leave with its test.
    import _winapi as win
    win.WaitForSingleObject(owner, win.INFINITE)
    os._exit(0)


def now():
    while True:
        try: return json.load(open(FILE, encoding="utf-8"))
        except (OSError, ValueError): time.sleep(.01)
def out(**m): sys.stdout.write(json.dumps(m) + "\n"); sys.stdout.flush()
def wrote(what):
    with open(FILE + ".log", "ab", buffering=0) as f, open(FILE + ".turn", "ab") as turn:        # two stand-ins that write at once overwrite each other's lines on Windows, so they take turns
        turn.seek(0); msvcrt.locking(turn.fileno(), msvcrt.LK_LOCK, 1)
        f.write((json.dumps(dict(at=time.time(), pid=os.getpid(), kind=KIND, what=what)) + "\n").encode())


def claude():
    write = lambda text: out(type="stream_event", event=dict(delta=dict(type="text_delta", text=text)))
    for line in sys.stdin:
        m = json.loads(line)
        if m["type"] == "control_request": out(type="control_response", response=dict(subtype="success", request_id=m["request_id"])); continue
        text = m["message"]["content"][-1]["text"]; wrote(text[-3000:]); n = begun = 0
        while True:
            say = now(); how = say.get("claude", "ok")
            if how == "half":
                if not begun and "already ran" not in text and "Warm up" not in text: write(json.dumps(say["steps"][0]) + "\n")
                begun, how = 1, "offline"
            if how != "offline": break
            n += 1; out(type="system", subtype="api_retry", attempt=n, max_retries=10, error_status=None, error="unknown"); time.sleep(.3)
        if how == "dies once": open(FILE, "w", encoding="utf-8").write("{}")
        if how.startswith("dies"): os._exit(3)
        if how in FAILS: out(type="result", is_error=True, result=FAILS[how]); continue
        rest = say.get("steps", [])[1:] if "already ran" in text else say.get("steps", [])
        said = "ok" if "Warm up" in text else next((x for k, x in say.get("write", {}).items() if k in text), None) or "\n".join(json.dumps(s) for s in rest or [dict(do="answer", say="Fine.")]); write(said); out(type="stream_event", event=dict(type="message_stop")); out(type="result", is_error=False, result=said)


def driver():
    for line in sys.stdin:
        m = json.loads(line)
        if "id" not in m: continue
        name = m["params"].get("name"); how = now().get("driver", "ok"); r = {}
        if name: wrote(name)
        if name and how in ("dies", name): os._exit(3)
        while name and how == "hangs": time.sleep(9)
        if name == "list_windows": r = dict(structuredContent=dict(windows=now().get("windows", [])))
        if name == "list_apps": r = dict(structuredContent=dict(apps=[]))
        out(jsonrpc="2.0", id=m["id"], result=r)


def codex():
    calls = set()
    def watch():
        while True:
            time.sleep(.05); how = now().get("codex", "ok")
            if how == "dies": os._exit(3)
            if how == "drops":
                for t in list(calls): calls.discard(t); out(method="thread/realtime/closed", params=dict(threadId=t, reason="network"))
    threading.Thread(target=watch, daemon=True).start(); n = 0
    for line in sys.stdin:
        m = json.loads(line); do = m.get("method"); wrote(do + " " + str((m.get("params") or {}).get("text") or "")[:300])
        if "id" not in m: continue
        r = {"account/read": dict(account=dict(type="chatgpt")), "mcpServerStatus/list": dict(data=[])}.get(do, {})
        if do == "thread/start": n += 1; r = dict(thread=dict(id=f"t{os.getpid()}-{n}"))
        if do == "thread/realtime/start" and now().get("codex", "ok") != "ok": out(id=m["id"], error=dict(message="error sending request for url (https://chatgpt.com/realtime)")); continue
        out(id=m["id"], result=r)
        if do == "thread/realtime/start": calls.add(m["params"]["threadId"]); out(method="thread/realtime/sdp", params=dict(threadId=m["params"]["threadId"], sdp="v=0"))


sys.stdout.reconfigure(encoding="utf-8"); sys.stdin.reconfigure(encoding="utf-8")
if len(sys.argv) == 4:
    threading.Thread(target=follow, args=(int(sys.argv[1]),), daemon=True).start()
dict(claude=claude, driver=driver, codex=codex)[KIND]()
