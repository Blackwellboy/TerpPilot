"""A picture goes to TrustedRouter's verified route only when its list says that the route is there, kept to verified companies, and takes pictures. No window, no sound, no network: the service is played here.

    python lab/verified_test.py
"""
import argparse
import json
import os
import sys
import tempfile
import threading
from pathlib import Path
from unittest.mock import patch
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import openai
import brain, busy, choices, configure, fallback, parts, sent, spare
web = sys.modules[next(c for c in openai.DefaultHttpxClient.__mro__ if not c.__module__.startswith("openai")).__module__.partition(".")[0]]         # httpx, or what a newer library has in its place
HERE, PICTURE, failed = "https://api.trustedrouter.com/v1", "UElDVFVSRQ==", []


def check(name, ok, saw=""):
    print(f"{'ok   ' if ok else 'FAIL '} {name}" + ("" if ok else f"   {saw!r}"), flush=True)
    ok or failed.append(name)


def row(floor=3, takes=("text", "image"), id=parts.ROUTE):
    return dict(id=id, object="model", created=1, owned_by="x", architecture=dict(input_modalities=list(takes)), trustedrouter=dict(default_min_privacy_tier=floor))


class Service:
    """TrustedRouter as TerpPilot sees it. rows: its list, or what goes wrong with it. sent: the questions that came. no: what it says to the next ones instead of an answer."""
    def __init__(self, *rows, no=()): self.rows, self.sent, self.looks, self.heads, self.on_list, self.no = list(rows), [], 0, [], None, list(no)

    def __call__(self, r):
        self.heads.append(r.headers)
        if r.url.path.endswith("/models"):
            self.looks += 1
            self.on_list and self.on_list()
            if self.rows and isinstance(self.rows[0], Exception): raise self.rows[0]
            return web.Response(200, json=self.rows[0] if self.rows and isinstance(self.rows[0], str) else dict(object="list", data=self.rows))
        self.sent.append(json.loads(r.content))
        if self.no:
            if isinstance(self.no[0], Exception): raise self.no.pop(0)
            status, text = self.no.pop(0); return web.Response(status, json=dict(error=dict(message=text)))
        said = dict(id="1", object="chat.completion.chunk", created=1, model="m", choices=[dict(index=0, delta=dict(role="assistant", content="Blue."), finish_reason="stop")])
        return web.Response(200, headers={"content-type": "text/event-stream"}, text=f"data: {json.dumps(said)}\n\ndata: [DONE]\n\n")

    pictures = property(lambda self: sum(json.dumps(q["messages"]).count(PICTURE) for q in self.sent))

    def brain(self, model=parts.ROUTE, address=HERE, **more):
        client = openai.OpenAI(base_url=address, api_key="k", max_retries=0, http_client=web.Client(transport=web.MockTransport(self)))
        return brain.OpenBrain(model, "Rules.", address, "K", client=client, **more)


def ask(b, text="What colour is it?", picture=PICTURE):
    try: return b.ask(text, picture=picture)["text"]
    except Exception as e: return e


key_ = dict(use="api", maker="openai", key="TRUSTEDROUTER_API_KEY", address=HERE)
NOBODY = 400, "No route candidates match the requested provider filters"        # word for word what it says when no verified company can take a question
busy.Tries.rest = lambda self, seconds: not self.brain.dead and not self.brain.dropped         # no real seconds in here

# ---- one that may go, and none that may not
s = Service(row()); said = ask(s.brain())
check("the route is verified and takes pictures: the picture goes", (said, s.pictures, s.looks) == ("Blue.", 1, 1), (said, s.pictures, s.looks))
for name, rows in (("the route is not on the list", [row(id="someone/else")]), ("the list is empty", []), ("no verified company takes pictures", [row(takes=["text"])]), ("the route is no longer kept to verified companies", [row(floor=2)]),
                   ("the floor is not named", [dict(row(), trustedrouter={})]), ("the floor is no number", [row(floor="3")]), ("what it takes is no list", [dict(row(), architecture=dict(input_modalities="no-image"))]), ("  nor this", [dict(row(), architecture=dict(input_modalities=dict(image=False)))]), ("the list has another form", [dict(id=parts.ROUTE, object="model", created=1, owned_by="x")]), ("the list is no list", ["down for repair"]),
                   ("the list cannot be reached", [web.ConnectError("no")]), ("the list takes too long", [web.ReadTimeout("late")])):
    s = Service(*rows); b = s.brain(); said = ask(b)
    check(f"{name}: no picture, no question, no other model", isinstance(said, brain.Unchecked) and not s.sent and s.looks == 1 and len(b.talk) == 1, (said, s.sent, s.looks))
    check("  and he hears why", "I sent no picture" in brain.plainly(said) and "not sent" in sent.wrong(said), (str(said), sent.wrong(said)))
    check("  neither [spare] nor another plan gets it instead", spare.why(said) == "" and not fallback.used_up(said, "api"), said)

# ---- the list says yes, and then nobody is there: its list knows who may take a picture, not who is free
s = Service(row(), no=[NOBODY]); b = s.brain(effort="low"); said = ask(b)
check("nobody can take it after all: it is not sent a second time, and not to another model", isinstance(said, brain.Unchecked) and (len(s.sent), s.pictures) == (1, 1) and s.sent[0]["model"] == parts.ROUTE, (said, len(s.sent)))
check("  he hears that TrustedRouter has it, and nobody else", "passed it on to nobody" in str(said) and "I sent no picture" not in str(said) and "It was not sent" not in sent.wrong(said) and not said.kept, (str(said), sent.wrong(said)))
check("  [spare] does not get it either, and it does not stay in the conversation", spare.why(said) == "" and len(b.talk) == 1, b.talk)
s = Service(row(), no=[NOBODY]); said = ask(s.brain(effort="low"), picture=None); check("  the same without a picture", isinstance(said, brain.Unchecked) and len(s.sent) == 1 and "picture" not in str(said), (said, len(s.sent)))
s = Service(row()); b = s.brain(); ask(b); s.no = [NOBODY]; said = ask(b, "And now?", None)
check("  only a picture from before was in the way: on without it", said == "Blue." and s.pictures == 2 and PICTURE not in json.dumps(s.sent[-1]), (said, s.pictures))
s = Service(row(), no=[(503, "try later")]); b = s.brain(); s.on_list = lambda: s.looks > 1 and s.rows.__setitem__(0, row(floor=2)); said = ask(b)
check("a try breaks off, and by then the route is not verified: no second picture", isinstance(said, brain.Unchecked) and (s.looks, s.pictures) == (2, 1), (said, s.looks, s.pictures))
check("  and it does not say that nothing went", "I sent no picture" not in str(said) and "not send your picture again" in str(said) and "It was not sent" not in sent.wrong(said), str(said))
s = Service(row(), no=[web.ConnectError("no")]); b = s.brain(); s.on_list = lambda: s.looks > 1 and s.rows.__setitem__(0, row(floor=2)); said = ask(b)
check("  nobody was reached the first time: then it does say so", "I sent no picture" in str(said) and said.kept and b.went is False, str(said))
s = Service(row(), no=[(503, "try later")]); b = s.brain(); said = ask(b); check("  still verified: asked once more", said == "Blue." and (s.looks, s.pictures) == (2, 2), (said, s.looks, s.pictures))

# ---- what is still in the conversation
s = Service(row()); b = s.brain(); ask(b); s.rows, b.fit = [row(takes=["text"])], 0
said = ask(b, "And now?", None)
check("the route stops taking pictures: words go on, without the picture from before", said == "Blue." and s.pictures == 1 and "And now?" in json.dumps(s.sent[-1]) and "What colour is it?" in json.dumps(s.sent[-1]), (said, s.sent[-1]))
s = Service(row()); b = s.brain(); ask(b); s.rows, b.fit = [row(takes=["text"])], 0; said = ask(b)
check("  another picture does not go, and the first one not again", isinstance(said, brain.Unchecked) and s.pictures == 1 and len(s.sent) == 1, (said, s.pictures))
s = Service(row()); b = s.brain(); ask(b); ask(b)
check("a yes counts for a minute", s.looks == 1 and s.pictures == 3 and 0 < b.fit - brain.time.monotonic() <= 60, (s.looks, s.pictures))
b.fit -= 60; ask(b, picture=None); check("  and then it is asked again, also for a picture from before", s.looks == 2, s.looks)
s = Service(row(takes=["text"])); b = s.brain(); ask(b); s.rows = [row()]; said = ask(b)
check("a no counts for that one question", said == "Blue." and s.pictures == 1, (said, s.pictures))

# ---- he said no, or stop
for route in (parts.ROUTE, "other"):
    s = Service(row()); b = s.brain(model=route)
    with patch.object(brain, "copy") as snapshot:
        snapshot.deepcopy.side_effect = lambda messages: b.drop() and list(messages)
        dropped = ask(b)
    check("cancelled while preparing a picture stays local", dropped == "" and not s.sent and not b.went, (route, dropped))
    said = ask(b, "And now?", None)
    check("the next request cannot carry that unsent picture", said == "Blue." and len(s.sent) == 1 and s.pictures == 0, route)
    s = Service(row()); b = s.brain(model=route)
    def connecting(**request):
        b.drop()  # The SDK has the snapshot but has not written any request bytes.
        return iter(())
    with patch.object(b.client.chat.completions, "create", side_effect=connecting) as start:
        dropped = ask(b)
    check("cancelled after entering the SDK, before writing a picture", start.called and dropped == "" and not s.sent, route)
    said = ask(b, "And now?", None)
    check("a later text-only request cannot carry a cancelled snapshot", said == "Blue." and len(s.sent) == 1 and s.pictures == 0, route)
s = Service(row()); said = ask(s.brain(sees=False))
check("pictures are off: none goes, and nobody is asked about it", said == "Blue." and (s.pictures, s.looks) == (0, 0) and "you cannot see pictures" in json.dumps(s.sent), (said, s.pictures, s.looks))
s = Service(row()); b = s.brain(); s.on_list = b.drop; said = ask(b)
check("he drops it while the list is read: nothing goes", not s.sent, (said, s.sent))
s.on_list = None; said = ask(b, "And now?", None); check("  nor does its picture go with the next question", said == "Blue." and s.pictures == 0 and "And now?" in json.dumps(s.sent[-1]), (said, s.sent))
for name, first in (("no", row(floor=2)), ("nothing", web.ConnectError("no"))):
    s = Service(first); b = s.brain(); s.on_list = b.drop; ask(b); s.on_list, s.rows = None, [row()]; ask(b, "And now?", None); check(f"  the same when the list had said {name}", len(s.sent) == 1 and s.pictures == 0, s.sent)
s = Service(row()); b = s.brain(); ask(b); s.no, s.on_list, b.fit = [(503, "try later")], lambda: s.looks > 2 and b.drop(), 0; ask(b)
check("he drops it between two tries: no second one", len(s.sent) == 2 and s.pictures == 3, (len(s.sent), s.pictures))
s = Service(row(), no=[web.ConnectError("no")]); b = s.brain(); rest, busy.Tries.rest = busy.Tries.rest, lambda self, seconds: bool(b.drop()) and False; ask(b); busy.Tries.rest = rest; s.sent.clear(); said = ask(b, "And now?", None)
check("he drops it while it waits for the next try: its picture goes with no later question", said == "Blue." and len(s.sent) == 1 and s.pictures == 0, (said, s.sent))
s = Service(row()); b = s.brain(); ask(b); ask(b, "And now?", None); check("  one that was answered stays in the conversation", s.pictures == 2, s.pictures)
calls, first = [], sent.BOOK.ask; sent.BOOK.ask = lambda *a: calls.append(first(*a)) or calls[-1]
for name, rows, stop, stays in (("a no", [row(floor=2)], None, True), ("dropped while the list is read", [row()], "drop", True), ("it went", [row()], None, False)):
    s = Service(*rows); b = sent.watch(s.brain(), dict(key_, model=parts.ROUTE), "Rules."); s.on_list = stop and getattr(b, stop); ask(b); check(f"Last request, {name}: it was {'not ' * stays}sent", calls[-1].kept is stays, calls[-1].kept)
sent.BOOK.ask = first
s = Service(web.ConnectError("no")); b = s.brain(); s.on_list = b.kill; said = ask(b)
check("he stops it while the list is read: nothing goes", not s.sent and str(said) == "stopped", (said, s.sent))

# ---- everybody else is as before
for name, address in (("with its port", "https://api.trustedrouter.com:443/v1"), ("with a dot from a Chinese keyboard", "https://api\u3002trustedrouter.com/v1")):
    s = Service(row(floor=2)); said = ask(s.brain(address=address)); check(f"the same address {name}: asked about, too", isinstance(said, brain.Unchecked) and not s.sent, said)
for name, model, address in (("another model at TrustedRouter, typed in by hand", "someone/else", HERE), ("the same name at another address", parts.ROUTE, "https://api.trustedrouter.com.example.test/v1"), ("OpenRouter", "a/b", "https://openrouter.ai/api/v1")):
    s = Service(); said = ask(s.brain(model, address)); check(f"{name}: nothing is asked first", said == "Blue." and (s.pictures, s.looks) == (1, 0), (said, s.pictures, s.looks))
s = Service(row(floor=2)); said = ask(s.brain("someone/else", extra=dict(model=parts.ROUTE))); check("the route named in `extra`: asked about, too", isinstance(said, brain.Unchecked) and not s.sent, said)
s = Service(); said = ask(s.brain(extra=dict(model="someone/else"))); check("  and another one named there is not", said == "Blue." and s.looks == 0 and s.sent[0]["model"] == "someone/else", (said, s.looks))
for at in (HERE, HERE.replace("//", "//a@b@")):
    os.environ["OPENAI_BASE_URL"] = at; s = Service(row(floor=2)); client = openai.OpenAI(api_key="k", max_retries=0, http_client=web.Client(transport=web.MockTransport(s))); said = ask(brain.OpenBrain(parts.ROUTE, "Rules.", None, "K", client=client)); check(f"TrustedRouter named only in Windows' variable, {at}: asked about, too", isinstance(said, brain.Unchecked) and not s.sent, said); del os.environ["OPENAI_BASE_URL"]
s = Service(row()); ask(s.brain()); check("no request says which program it is from", s.heads and not any("x-title" in h or "http-referer" in h for h in s.heads), s.heads)
os.environ["K"] = "k"; heads = {k.lower() for k in brain.OpenBrain(parts.ROUTE, "Rules.", HERE, "K").client.default_headers}; check("  nor does the client that TerpPilot makes itself", not heads & {"x-title", "http-referer"}, heads)

# ---- the settings
key = key_
page = choices.Choices.__new__(choices.Choices); page.known, page.lists, page.show = {}, {}, lambda **k: None
def table(model, brain={}, thinker={}, role="brain"):
    try: return page.table(role, choices.ROUTED, model, {k: v for k, v in dict(brain=brain, thinker=thinker).items() if v})
    except choices.No as e: return str(e)
t = table(parts.ROUTE); check("chosen on the settings page: pictures are off", (t["model"], t.get("sees"), t["address"]) == (parts.ROUTE, False, HERE), t)
check("  for hard questions, too", table(parts.ROUTE, role="thinker").get("sees") is False, table(parts.ROUTE, role="thinker"))
check("  another model cannot be typed there", parts.ROUTE in str(table("someone/else")) and isinstance(table("someone/else"), str), table("someone/else"))
theirs = dict(key, model="someone/else"); t = table("a/third", theirs); check("  unless setup.toml names another one already: then as before", (t["model"], "sees" in t) == ("a/third", False), t)
other = dict(key, key="TRUSTEDROUTER_API_TOKEN", model="someone/else"); id = choices.source(parts.mind(dict(other), 0, parts.FILE)); t = page.table("brain", id, parts.ROUTE, dict(brain=other)); check("  the route chosen under another name for the key: pictures are off, too", t.get("sees") is False and id != choices.ROUTED, t)
other = dict(other, model=parts.ROUTE, sees=False); t = page.table("brain", id, "someone/else", dict(brain=other)); check("  his no there counts for the next model as well", (t["model"], t.get("sees")) == ("someone/else", False), t)
check("  what he set by hand stays", [table(parts.ROUTE, dict(key, model=parts.ROUTE, sees=x))["sees"] for x in (True, False)] == [True, False], 0)
check("  a yes for another model there is none for this one", table(parts.ROUTE, dict(key, model="someone/else", sees=True)).get("sees") is False, 0)
approved = dict(key, model=parts.ROUTE, sees=True)
for label, planner, own, allowed in (
        ("direct model", approved, dict(model="a/b"), False),
        ("model override", approved, dict(extra=dict(model="a/b")), False),
        ("different key", approved, dict(key="OTHER_API_KEY"), False),
        ("different endpoint", approved, dict(address=HERE + "/other"), False),
        ("switch to verified", dict(approved, model="a/b"), dict(model=parts.ROUTE), False),
        ("same route", approved, {}, True),
        ("explicit refusal", approved, dict(sees=False), False),
        ("explicit consent", approved, dict(model="a/b", sees=True), True)):
    cfg = parts.read(said=dict(brain=planner, thinker=own))["thinker"]
    service = Service(row())
    client = service.brain(model=cfg["model"], address=cfg["address"], sees=cfg["sees"], extra=cfg.get("extra"))
    try:
        ask(client)
        check("thinker picture permission on reload: " + label,
              cfg["sees"] is allowed and service.pictures == int(allowed), service.pictures)
    finally:
        client.close()
for role, planner, thinker in (("brain", dict(use="claude"), approved), ("thinker", approved, dict(use="claude"))):
    selected = table(parts.ROUTE, planner, thinker, role)
    check(f"  choosing the other role's verified model does not copy its opt-in to {role}",
          selected.get("sees") is False and parts.routed(selected), selected)
selected = table(parts.ROUTE, dict(approved, extra=dict(model="a/b", top_p=1)))
check("  selecting the verified route in Settings removes an older override and needs a fresh opt-in",
      parts.routed(selected) and selected.get("sees") is False and selected.get("extra") == dict(top_p=1), selected)


def settings_trial():
    """Check the model actually asked by Try and Use and the one loaded after saving."""
    service = Service(row())
    initial = dict(brain=dict(approved, extra=dict(model="a/b", top_p=1)), thinker=dict(sees=False))
    def trial(role, m, halt):
        client = service.brain(model=m["model"], address=m["address"], sees=m["sees"], extra=m.get("extra"))
        try:
            check("a text-only settings trial still works", ask(client) == "Blue.")
        finally:
            client.close()
        return {}

    with tempfile.TemporaryDirectory() as home, patch.object(parts, "FILE", Path(home) / "setup.toml"), \
            patch.object(parts, "NOW", None), patch.object(choices, "trial", trial):
        configure.write(initial, keep=False)
        page.tried, page.halt, page.say = {}, threading.Event(), lambda *a: None
        page.put = lambda said, **kw: configure.write(said)
        request = dict(what="brain", id=choices.ROUTED, model=parts.ROUTE)
        page.to_mind(request, True)
        check("Try leaves setup untouched", choices.raw() == initial)
        page.to_mind(request, False)
        parts.NOW = None
        saved = parts.now()
        check("Try and Use ask only the selected model without a picture",
              [r["model"] for r in service.sent] == [parts.ROUTE, parts.ROUTE] and service.pictures == service.looks == 0)
        check("the saved selection keeps the unrelated option and both refusals",
              saved["brain"]["extra"] == dict(top_p=1) and parts.routed(saved["brain"])
              and not saved["brain"]["sees"] and not saved["thinker"]["sees"])


settings_trial()


def explicit_models():
    """A model override still works in a hand-edited file, until a model is chosen."""
    api = dict(use="api", maker="openai", key="OPENAI_API_KEY", address="https://api.openai.com/v1")
    local = dict(use="local", address="http://127.0.0.1:11434/v1")
    with tempfile.TemporaryDirectory() as home, patch.object(parts, "FILE", Path(home) / "setup.toml"), \
            patch.object(parts, "NOW", None), patch.object(parts, "key", return_value="dummy"), \
            patch.multiple(configure, settled=lambda *a: ["shown"], found_at=lambda a: (local["address"], ["shown"]),
                           ollama=lambda a: None, loaded=lambda *a: None, quick=lambda *a: None, cards=lambda: []):
        for provider in (api, local):
            kind = provider["use"]
            prior = dict(provider, model="shown", extra=dict(model="actual", top_p=1), sees=False)
            configure.write(dict(brain=prior), keep=False)
            args = argparse.Namespace(brain="", voice="none", model="", address="", maker="", key="", yes=True)
            configure.setup(args)
            check(f"{kind}: a voice-only edit leaves the hand-written model alone",
                  choices.raw()["brain"]["extra"] == prior["extra"] and parts.read()["brain"]["extra"]["model"] == "actual")
            if kind == "api":
                configure.setup(argparse.Namespace(**(vars(args) | dict(key=api["key"]))))
                check("a key-only edit leaves the hand-written model alone", parts.read()["brain"]["extra"] == prior["extra"])
                configure.write(dict(brain=prior, thinker=dict(same_api_model=True, sees=False, extra=dict(model="other", top_p=.8))), keep=False)
            for role in ("brain", "thinker"):
                original = dict(brain=prior, thinker=prior)
                selected = page.table(role, choices.source(prior), "shown", original)
                check(f"{kind}: Settings selects the displayed model for {role} without changing the original",
                      selected["model"] == "shown" and selected["extra"] == dict(top_p=1) and not selected["sees"]
                      and prior["extra"]["model"] == "actual", selected)
                service = Service()
                client = service.brain(model=selected["model"], address=selected["address"],
                                       extra=selected["extra"], sees=selected["sees"])
                try:
                    check(f"{kind}: the SDK sends the selected model for {role} without pictures",
                          ask(client) == "Blue." and [q["model"] for q in service.sent] == ["shown"]
                          and service.sent[0]["top_p"] == 1 and not service.pictures)
                finally:
                    client.close()
            args.brain, args.model = kind, "shown"
            configure.setup(args)
            parts.NOW = None
            saved = parts.now()["brain"]
            if kind == "api":
                linked = parts.now()["thinker"]
                check("a linked thinker follows an explicit selection without losing its other options",
                      linked["model"] == "shown" and linked["extra"] == dict(top_p=.8) and not linked["sees"], linked)
            check(f"{kind}: setup and reload retain the selection, other options and refusal",
                  saved["model"] == "shown" and choices.raw()["brain"]["extra"] == dict(top_p=1)
                  and "model" not in saved["extra"] and not saved["sees"], saved)


explicit_models()
wrote, page.tried, page.halt, page.say, page.put = [], {}, None, lambda *a: None, lambda said, **k: wrote.append(json.loads(json.dumps(said))); was, choices.trial, choices.stopped, choices.raw = (choices.trial, choices.stopped, choices.raw), lambda *a: {}, lambda *a: None, lambda: dict(brain=dict(use="claude"), thinker=dict(sees=True))
page.to_mind(dict(what="brain", id=choices.ROUTED, model=parts.ROUTE), False); check("  chosen beside a [thinker] that says only sees = true: off for both", [wrote[-1][x]["sees"] for x in ("brain", "thinker")] == [False, False], wrote); choices.trial, choices.stopped, choices.raw = was
was, choices.models, choices.parts.has = (choices.models, parts.has), lambda *a, **k: ["a/b", parts.ROUTE, "trustedrouter/fast"], lambda k: True
had, choices.raw = choices.raw, lambda: {}
page.list("brain", choices.ROUTED); check("  only that one is on its list", list(page.lists.values()) == [[parts.ROUTE]], page.lists)
page.lists.clear(); choices.raw = lambda: dict(brain=theirs); page.list("brain", choices.ROUTED); check("  all of them for who has another one in setup.toml", [len(x) for x in page.lists.values()] == [3], page.lists)
(choices.models, parts.has), choices.raw = was, had
check("written by hand, pictures are as they were: on", parts.mind(dict(key, model=parts.ROUTE), 0, Path("setup.toml"))["sees"] is True, 0)

# ---- the setup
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
def whole(answers, was=None, **said):
    """The same from the start, as setup asks it."""
    a = argparse.Namespace(**{**dict(yes=not answers, key="", address="", maker="", model="", brain="api"), **said}); kept_, configure.settled, had_, parts.key = configure.settled, lambda a, out: ["a/b", parts.ROUTE], parts.key, lambda *a, **k: "k"
    real, configure.typed, configure.print, heard, answers = configure.typed, lambda q: heard.append(q) or (x(" ".join(heard)) if callable(x := answers.pop(0)) else x), lambda *a, **k: heard.append(" ".join(map(str, a))), [], list(answers)
    try: return configure.api(a, was), " ".join(heard)
    finally: configure.typed, configure.settled, parts.key = real, kept_, had_; del configure.print
t, said = whole(["y"], key="TRUSTEDROUTER_API_KEY"); check("from the start: his key alone is enough, and pictures are asked about", (t["model"], t["sees"], t["address"]) == (parts.ROUTE, True, HERE) and "from there to a company" in said, (t, said))
t, said = whole([], dict(mine, sees=False), key="TRUSTEDROUTER_API_KEY", address="https://api.trustedrouter.com:443/v1", model=parts.ROUTE); check("  nobody there, the same address in another form: off stays off", t["sees"] is False, t)
t, said = whole([], dict(key, model="a/b", sees=False), key="TRUSTEDROUTER_API_KEY", address="https://api.trustedrouter.com:443/v1", model="a/c"); check("  and with another model, too", (t["model"], t.get("sees")) == ("a/c", False), t)
t, said = whole([], dict(mine, sees=True), key="TRUSTEDROUTER_API_KEY", address=HERE, model="a/b"); check("  his yes was for the verified route: another model there gets no pictures, and he hears it", (t["model"], t.get("sees")) == ("a/b", False) and "stay off" in said, (t, said))
check("    and none for hard questions, either", configure.unseen(configure.kept(mine | dict(sees=True), mine, t), dict(effort="high")).get("sees") is False, t)
t, said = whole([""], key="WORK_KEY", address=HERE, model="a/b"); check("  Another service and another model: as before, not a word about pictures", (t["model"], "sees" in t) == ("a/b", False) and "pictures" not in said, (t, said))
t, said = whole([""], key="WORK_KEY", address=HERE, model=parts.ROUTE); check("  Another service and this route: asked, and Enter is no", t.get("sees") is False and "Send pictures as well?" in said, (t, said))
t, said = whole([lambda said: said.split("  Another service")[0].split()[-1], HERE, "", "a/b"]); check("  Another service, with the name for the key that it proposes: he chooses the model as before", (t["key"], t["model"], "sees" in t) == ("TRUSTEDROUTER_API_KEY", "a/b", False), (t, said))
t = setup(["y"], dict(mine, extra=dict(model="a/b", top_p=1), sees=False))[0]; check("  an older `extra` does not put another model in its place", t["extra"] == dict(top_p=1) and parts.routed(configure.kept(dict(mine, extra=dict(model="a/b", top_p=1)), dict(mine), t)), t)
t = [configure.unseen(dict(mine, sees=False), x).get("sees") for x in (dict(sees=True), dict(key, model="a/b", sees=True), dict(use="api", key="OPENAI_API_KEY", model="gpt-6", sees=True))]; check("  a no counts for a [thinker] that leaves things out, but not for one elsewhere", t == [False, False, True], t)
t = [configure.unseen(dict(mine, sees=True), x).get("sees") for x in (dict(extra=dict(model="a/b")), dict(extra=dict(model="a/b"), sees=True), dict(effort="high"))]; check("  a yes counts for the verified route alone, unless he wrote more by hand", t == [False, True, None], t)
t = [configure.unseen(dict(mine, sees=x), dict(same_api_model=True)) for x in (True, False)]; check("  the same for a hard question's model that is linked to the planner's", t == [dict(same_api_model=True), dict(same_api_model=True, sees=False)], t)
t = configure.unseen(dict(mine, sees=False), dict(mine, sees=True)); check("  a no counts for hard questions there, too", t["sees"] is False, t)
check("  but not for a model elsewhere, and a yes changes nothing", configure.unseen(dict(mine, sees=False), dict(use="claude", model="opus")) == dict(use="claude", model="opus") and configure.unseen(dict(mine, sees=True), dict(mine, sees=False))["sees"] is False and configure.unseen(dict(mine, sees=False), {}) == {}, 0)
t = configure.kept(dict(mine, sees=True), dict(mine, sees=True), dict(mine, sees=False)); check("  the older yes does not come back", t["sees"] is False, t)
t = setup([], yes=True, model="someone/else"); check("  a model he named himself: taken, without pictures", (t[0]["model"], t[0]["sees"]) == ("someone/else", False) and "stay off" in t[1], t)
def setup_reload():
    """Use the installer's write path, then read fresh settings for both roles."""
    def change(previous, answer=None, model=parts.ROUTE, address=HERE):
        configure.write(dict(brain=previous, thinker=dict(sees=False)), keep=False)
        args = argparse.Namespace(brain="api", model=model, address=address, voice="none",
                                  key=parts.ROUTED, maker="openai", yes=answer is None)
        with patch.object(configure, "typed", side_effect=[] if answer is None else [answer]) as prompt:
            configure.setup(args)
        if answer is not None:
            check("the only prompt was for pictures", prompt.call_count == 1 and "Send pictures" in prompt.call_args.args[0])
        parts.NOW = None
        saved = parts.now()
        return saved["brain"]["sees"], saved["thinker"]["sees"]

    off = dict(mine, sees=False)
    on = dict(mine, sees=True)
    with tempfile.TemporaryDirectory() as home, patch.object(parts, "FILE", Path(home) / "setup.toml"), \
            patch.object(parts, "NOW", None), patch.object(parts, "key", return_value="dummy"), \
            patch.object(configure, "settled", return_value=[parts.ROUTE, "a/b"]):
        check("a fresh yes re-enables the planner alone after a refusal", change(off, "y") == (True, False))
        check("Enter keeps the refusal", change(off, "") == (False, False))
        check("a no revokes an earlier yes", change(on, "n") == (False, False))
        check("unattended setup cannot undo a refusal", change(off) == (False, False))
        check("unattended setup preserves an unchanged approved route", change(on) == (True, False))
        check("unattended model changes cannot transfer consent", change(on, model="a/b") == (False, False))
        check("unattended endpoint changes cannot transfer consent", change(on, address=HERE + "/other") == (False, False))
        check("an older model override is not approval for the verified route",
              change(dict(on, extra=dict(model="a/b"))) == (False, False))


setup_reload()
print("all good" if not failed else f"{len(failed)} wrong: {'; '.join(failed)}"); sys.exit(bool(failed))
