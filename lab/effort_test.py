"""Settings controller round trips with invented providers and a memory-only store."""
import ast, json, re, hashlib, threading, sys, tomllib, types, os
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

src = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(src))
silent = NS(on=False)
with patch.dict(sys.modules, silent=silent), patch.dict(os.environ, {}, clear=True):
    import parts
parts.os = NS(environ={})
parts.FILE = Path("imaginary") / "setup.toml"
KEYS, scribe = {}, NS(KEY="FICTIONAL")
ROUTED, OWN, ROOM = "key fake", "terppilot-", 32768
OURS = "# Synthetic settings\n"
os = NS(environ={})
class No(Exception):
    pass


def read(file, names, env, methods=()):
    tree = ast.parse((src / file).read_bytes())
    selected = []
    for node in tree.body:
        if methods and isinstance(node, ast.ClassDef) and node.name == "Choices":
            node.body = [m for m in node.body if getattr(m, "name", "") in methods]
            assert len(node.body) == len(methods)
            selected.append(node)
        elif getattr(node, "name", "") in names:
            selected.append(node)
    tree.body = selected
    exec(compile(tree, file, "exec"), env)


store, trials, probes, unsupported = {}, [], [], set()
def text(file, *args, **kw):
    if file.name not in store:
        raise FileNotFoundError
    return store[file.name]


def keep(file, value, before_replace=None):
    if before_replace:
        before_replace()
    store[file.name] = value


def get(url, body=None, wait=None):
    if url.endswith("/api/version"):
        return {}
    assert url.endswith("/chat/completions")
    probes.append((url, body["model"], body["reasoning_effort"]))
    return dict(choices=[dict(message=dict(content="Not supported" if url in unsupported else "ready"))])


def trial(role, table, halt):
    trials.append((role, table["model"], table["effort"]))
    return dict(ok=True)


pc = NS(keep=keep, bytes_of=lambda p: text(p).encode(), Trouble=RuntimeError)
configure = types.ModuleType("configure")
vars(configure).update(parts=parts, pc=pc, ODD=(ValueError,), json=json, re=re,
                       shutil=NS(copyfile=lambda a,b: keep(b,text(a))))
read("configure.py", {"selected_model","unseen","setup_snapshot","check_setup","prepare_replace"},vars(configure))
choices = dict(hashlib=hashlib, json=json, re=re, os=os, threading=threading, tomllib=tomllib,
               configure=configure, parts=parts, pc=pc, KEYS=KEYS, scribe=scribe, ROUTED=ROUTED,
               OWN=OWN, ROOM=ROOM, OURS=OURS, No=No, get=get, trial=trial,
               given=lambda do, close, stop, seconds: do())
read("choices.py", {"raw","written","tables","edited","copy_of","fitted","source","image_opt_out","stopped"}, choices,
     {"__init__", "said", "table", "to_mind", "put", "replace", "model"})
Choices, edited = choices["Choices"], choices["edited"]
a, b = "http://alpha.invalid/v1", "http://beta.invalid/v1"
models = ("muse-glimmer-1.5-30b","qwen4-35b-a3b","inkling-2-mini")
results = []


def check(label, actual, expected):
    results.append(actual == expected)
    if actual != expected:
        print("FAIL", label, repr(actual), "expected", repr(expected))


def restart():
    parts.NOW = None
    page = Choices(NS(session=None, stuck=None))
    page.say = lambda *args: None
    return page


def write(brain, thinker=None):
    store.clear()
    unsupported.clear()
    data = dict(brain=brain, voice=dict(use="none"))
    if thinker is not None:
        data["thinker"] = thinker
    store["setup.toml"] = edited(OURS, data)
    return restart()


def use(page, model, place=a, role="brain", only_try=False):
    probes.clear()
    trials.clear()
    page.to_mind(dict(what=role, id="at "+place, model=model), only_try)
    assert len(trials)==1
    return trials[0][2], parts.read()[role]["effort"], len(probes)


def local(model, **more):
    return dict(use="local", model=model, address=a, sees=False, **more)


def run(model):
    page = write(local("unlisted"))
    check("automatic "+model, use(page,model), ("low","low",1))
    check("restart "+model, parts.read()["brain"]["effort"], "low")
    page = write(local("unlisted"))
    unsupported.add(a+"/chat/completions")
    check("unsupported "+model, use(page,model), ("","",1))
    for effort in ("", "low", "medium", "high", "none"):
        page = write(local(model,effort=effort))
        expect = (effort,effort,0)
        before = dict(store)
        check("try "+model+effort, use(page, model, only_try=True), expect)
        check("trial leaves file", store, before)
        check("same explicit "+model+effort, use(page,model), expect)
        check("other server "+model+effort, use(page,model,b), ("low","low",1))
        check("resume "+model+effort, use(restart(),model), expect)
        page = write(local(model,effort=effort), local(model,effort="high"))
        use(page,model,b)
        check("same address different role "+model+effort, use(restart(),model), expect)
        page = write(local(model,effort="high"), local(model,effort=effort))
        check("current thinker "+model+effort, use(page,model,a,"thinker"), expect)
        use(page,model,b,"thinker")
        check("return thinker "+model+effort, use(restart(),model,a,"thinker"), expect)
        page = write(local(model,effort=effort), local("unlisted", effort="medium"))
        use(page,model,b)
        page = restart()
        selected = page.model(parts.read(), "at "+a)
        check("panel remembers both models "+model+effort, selected, dict(brain=model, thinker="unlisted"))
        check("return via default selection "+model+effort, use(page,selected["brain"]), expect)
        check("screen refusal preserved", parts.read()["brain"]["sees"], False)
    page = write(local(model,effort="medium"))
    use(page, model, b)
    # An edit to the current file overrides cached preferences and an explicit removal clears them.
    store["setup.toml"] = edited(OURS,dict(brain=local(model)))
    check("removed manual preference "+model,use(restart(),model),("low","low",1))
    page = write(local(model,effort="medium"))
    use(page,model,b)
    page = restart()
    store["setup.toml"] = edited(OURS, dict(brain=local(model,effort="high")))
    check("current edit wins "+model,use(page,model),("high","high",0))
    check("unlisted model "+model,use(page,"unlisted"),("","",0))


def offline_replacement():
    """The planner is offline but a previously warmed thinker is still usable."""
    import time
    class Away(Exception):
        pass

    env = dict(parts=parts, threading=threading, time=time, line=NS(Away=Away),
               wanted=lambda _: [], anew=lambda *_: [], No=No)
    read("choices.py", {"refit", "wait", "idle"}, env)
    for key, value in (("model", "another"), ("address", b), ("effort", ""), ("effort", "none"), ("effort", "low")):
        old = dict(brain=local("planner"), thinker=local("old", effort="high"),
                   voice=dict(use="none"), ears=dict(use="off"))
        new = dict(old, thinker=dict(old["thinker"], **{key: value}))
        closed = []
        def unavailable(_):
            raise Away()
        prior = NS(close=lambda: closed.append("old"))
        session = NS(host=NS(addons={}, minds={}), limited=True, thinker=prior,
                     new_thinker=unavailable, searcher=None, active=False,
                     introduce=lambda: None, refresh=lambda: None)
        with patch.object(parts, "NOW", old):
            swap, undo = env["refit"](session, new, threading.Event())
            undo()
            check("aborted save keeps old client", (session.thinker is prior, closed), (True, []))
            swap, _ = env["refit"](session, new, threading.Event())
            parts.NOW = new
            swap()
            check("retry the chosen " + key, (session.thinker, closed), (None, ["old"]))


if __name__ == "__main__":
    offline_replacement()
    with patch.object(Path, "read_text", text), patch.object(Path, "is_file", lambda p: p.name in store):
        for model in models:
            run(model)
    print(sum(results), "of", len(results))
    sys.exit(not all(results))
