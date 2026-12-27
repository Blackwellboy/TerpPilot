"""A picture goes to TrustedRouter's verified route only when its list says that the route is there, kept to verified companies, and takes pictures. No window, no sound, no network: the service is played here.

    python lab/verified_test.py
"""
import json
import os
import sys
import tempfile
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import openai
import brain, choices, configure, fallback, parts, sent, spare
web = sys.modules[next(c for c in openai.DefaultHttpxClient.__mro__ if not c.__module__.startswith("openai")).__module__.partition(".")[0]]         # httpx, or what a newer library has in its place
HERE, PICTURE, failed = "https://api.trustedrouter.com/v1", "UElDVFVSRQ==", []


def check(name, ok, saw=""):
    print(f"{'ok   ' if ok else 'FAIL '} {name}" + ("" if ok else f"   {saw!r}"), flush=True)
    ok or failed.append(name)


def row(floor=3, takes=("text", "image"), id=parts.ROUTE):
    return dict(id=id, object="model", created=1, owned_by="x", architecture=dict(input_modalities=list(takes)), trustedrouter=dict(default_min_privacy_tier=floor))


class Service:
    """TrustedRouter as TerpPilot sees it. rows: its list, or what goes wrong with it. sent: the questions that came."""
    def __init__(self, *rows): self.rows, self.sent, self.looks, self.heads, self.on_list = list(rows), [], 0, [], None

    def __call__(self, r):
        self.heads.append(r.headers)
        if r.url.path.endswith("/models"):
            self.looks += 1
            self.on_list and self.on_list()
            if self.rows and isinstance(self.rows[0], Exception): raise self.rows[0]
            return web.Response(200, json=self.rows[0] if self.rows and isinstance(self.rows[0], str) else dict(object="list", data=self.rows))
        self.sent.append(json.loads(r.content))
        said = dict(id="1", object="chat.completion.chunk", created=1, model="m", choices=[dict(index=0, delta=dict(role="assistant", content="Blue."), finish_reason="stop")])
        return web.Response(200, headers={"content-type": "text/event-stream"}, text=f"data: {json.dumps(said)}\n\ndata: [DONE]\n\n")

    pictures = property(lambda self: sum(json.dumps(q["messages"]).count(PICTURE) for q in self.sent))

    def brain(self, model=parts.ROUTE, address=HERE, **more):
        client = openai.OpenAI(base_url=address, api_key="k", max_retries=0, http_client=web.Client(transport=web.MockTransport(self)))
        return brain.OpenBrain(model, "Rules.", address, "K", client=client, **more)


def ask(b, text="What colour is it?", picture=PICTURE):
    try: return b.ask(text, picture=picture)["text"]
    except Exception as e: return e


# ---- one that may go, and none that may not
s = Service(row()); said = ask(s.brain())
check("the route is verified and takes pictures: the picture goes", (said, s.pictures, s.looks) == ("Blue.", 1, 1), (said, s.pictures, s.looks))
for name, rows in (("the route is not on the list", [row(id="someone/else")]), ("the list is empty", []), ("no verified company takes pictures", [row(takes=["text"])]), ("the route is no longer kept to verified companies", [row(floor=2)]),
                   ("the floor is not named", [dict(row(), trustedrouter={})]), ("the list has another form", [dict(id=parts.ROUTE, object="model", created=1, owned_by="x")]), ("the list is no list", ["down for repair"]),
                   ("the list cannot be reached", [web.ConnectError("no")]), ("the list takes too long", [web.ReadTimeout("late")])):
    s = Service(*rows); b = s.brain(); said = ask(b)
    check(f"{name}: no picture, no question, no other model", isinstance(said, brain.Unchecked) and not s.sent and s.looks == 1 and len(b.talk) == 1, (said, s.sent, s.looks))
    check("  and he hears why", "I sent no picture" in brain.plainly(said) and "not sent" in sent.wrong(said), (str(said), sent.wrong(said)))
    check("  neither [spare] nor another plan gets it instead", spare.why(said) == "" and not fallback.used_up(said, "api"), said)

# ---- what is still in the conversation
s = Service(row()); b = s.brain(); ask(b); s.rows, b.fit = [row(takes=["text"])], 0
said = ask(b, "And now?", None)
check("the route stops taking pictures: words go on, without the picture from before", said == "Blue." and s.pictures == 1 and "And now?" in json.dumps(s.sent[-1]) and "What colour is it?" in json.dumps(s.sent[-1]), (said, s.sent[-1]))
s = Service(row()); b = s.brain(); ask(b); s.rows, b.fit = [row(takes=["text"])], 0; said = ask(b)
check("  another picture does not go, and the first one not again", isinstance(said, brain.Unchecked) and s.pictures == 1 and len(s.sent) == 1, (said, s.pictures))
s = Service(row()); b = s.brain(); ask(b); ask(b)
check("a yes counts for a minute", s.looks == 1 and s.pictures == 3, (s.looks, s.pictures))
b.fit = 0; ask(b, picture=None); check("  and then it is asked again, also for a picture from before", s.looks == 2, s.looks)
s = Service(row(takes=["text"])); b = s.brain(); ask(b); s.rows = [row()]; said = ask(b)
check("a no counts for that one question", said == "Blue." and s.pictures == 1, (said, s.pictures))

# ---- he said no, or stop
s = Service(row()); said = ask(s.brain(sees=False))
check("pictures are off: none goes, and nobody is asked about it", said == "Blue." and (s.pictures, s.looks) == (0, 0) and "you cannot see pictures" in json.dumps(s.sent), (said, s.pictures, s.looks))
s = Service(row()); b = s.brain(); s.on_list = b.drop; said = ask(b)
check("he drops it while the list is read: nothing goes", not s.sent, (said, s.sent))
s = Service(web.ConnectError("no")); b = s.brain(); s.on_list = b.kill; said = ask(b)
check("he stops it while the list is read: nothing goes", not s.sent and str(said) == "stopped", (said, s.sent))

# ---- everybody else is as before
for name, model, address in (("another model at TrustedRouter, typed in by hand", "someone/else", HERE), ("the same name at another address", parts.ROUTE, "https://api.trustedrouter.com.example.test/v1"), ("OpenRouter", "a/b", "https://openrouter.ai/api/v1")):
    s = Service(); said = ask(s.brain(model, address)); check(f"{name}: nothing is asked first", said == "Blue." and (s.pictures, s.looks) == (1, 0), (said, s.pictures, s.looks))
s = Service(row()); ask(s.brain()); check("no request says which program it is from", s.heads and not any("x-title" in h or "http-referer" in h for h in s.heads), s.heads)
os.environ["K"] = "k"; heads = {k.lower() for k in brain.OpenBrain(parts.ROUTE, "Rules.", HERE, "K").client.default_headers}; check("  nor does the client that TerpPilot makes itself", not heads & {"x-title", "http-referer"}, heads)

# ---- the settings
key = dict(use="api", maker="openai", key="TRUSTEDROUTER_API_KEY", address=HERE)
page = choices.Choices.__new__(choices.Choices); page.known, page.lists, page.show = {}, {}, lambda **k: None
def table(model, brain={}, thinker={}, role="brain"):
    try: return page.table(role, choices.ROUTED, model, {k: v for k, v in dict(brain=brain, thinker=thinker).items() if v})
    except choices.No as e: return str(e)
t = table(parts.ROUTE); check("chosen on the settings page: pictures are off", (t["model"], t.get("sees"), t["address"]) == (parts.ROUTE, False, HERE), t)
check("  for hard questions, too", table(parts.ROUTE, role="thinker").get("sees") is False, table(parts.ROUTE, role="thinker"))
check("  another model cannot be typed there", parts.ROUTE in str(table("someone/else")) and isinstance(table("someone/else"), str), table("someone/else"))
check("  what he set by hand stays", [table(parts.ROUTE, dict(key, model=parts.ROUTE, sees=x))["sees"] for x in (True, False)] == [True, False], 0)
check("  a yes for another model there is none for this one", table(parts.ROUTE, dict(key, model="someone/else", sees=True)).get("sees") is False, 0)
was, choices.models, choices.parts.has = (choices.models, parts.has), lambda *a, **k: ["a/b", parts.ROUTE, "trustedrouter/fast"], lambda k: True
had, choices.raw = choices.raw, lambda: {}
page.list("brain", choices.ROUTED); check("  only that one is on its list", list(page.lists.values()) == [[parts.ROUTE]], page.lists)
(choices.models, parts.has), choices.raw = was, had
check("written by hand, pictures are as they were: on", parts.mind(dict(key, model=parts.ROUTE), 0, Path("setup.toml"))["sees"] is True, 0)

# ---- the setup
import argparse
def setup(answers, was={}, yes=False, model=""):
    said, answers = [], list(answers); configure.print = lambda *a, **k: said.append(" ".join(map(str, a))); real, configure.typed = configure.typed, lambda q: said.append(q) or answers.pop(0)
    try: return configure.routed(argparse.Namespace(yes=yes), dict(key, **(dict(model=model) if model else {})), was), " ".join(said)
    finally: configure.typed = real; del configure.print
for answers, want in (([""], False), (["n"], False), (["y"], True)):
    t, said = setup(answers); check(f"setup, {answers[0] or 'Enter'!r} to pictures: {want}", (t["model"], t["sees"]) == (parts.ROUTE, want), t)
check("  who gets it is said before the question", 0 <= said.find("goes to TrustedRouter, and from there to a company that runs the model") < said.find("Send pictures as well?"), said)
check("  nobody there to ask: off", setup([], yes=True)[0] == dict(key, model=parts.ROUTE, sees=False), setup([], yes=True))
check("  another model that he has there already: Enter keeps it, as it was", (lambda t: (t["model"], t["sees"]))(setup([""], dict(key, model="someone/else", sees=True))[0]) == ("someone/else", True), 0)
mine = dict(key, model=parts.ROUTE); check("  once more, and he had them on: Enter keeps that, and a no counts", [setup([x], dict(mine, sees=True))[0]["sees"] for x in ("", "n")] == [True, False], 0)
t = configure.kept(dict(mine, sees=True), dict(mine, sees=True), dict(mine, sees=False)); check("  the older yes does not come back", t["sees"] is False, t)
t = setup([], yes=True, model="someone/else"); check("  a model he named himself: taken, without pictures", (t[0]["model"], t[0]["sees"]) == ("someone/else", False) and "gets no pictures" in t[1], t)
print("all good" if not failed else f"{len(failed)} wrong: {'; '.join(failed)}"); sys.exit(bool(failed))
