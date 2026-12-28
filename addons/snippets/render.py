"""The constructs. Each gives lines of code without the indentation of the place they go to; code() puts that in front.

What nobody has written yet fails out loud when it runs ("not written yet"), so that a frame never passes for finished work.
"""
import html
import re
import textwrap

from . import names as n
from .names import SPOKEN, UNIT, clean, condition, line, literal, quote, singular, thing, type_

CURLY = {"javascript", "typescript", "csharp", "go", "rust", "java", "c", "cpp", "powershell"}
SEMI = {"javascript", "typescript", "csharp", "rust", "java", "c", "cpp"}
TYPED = {"typescript", "csharp", "go", "rust", "java", "c", "cpp"}          # here an argument without a type is none, so one is guessed and he is told
MARK = dict(python="# ", powershell="# ", bash="# ", sql="-- ")
CAN = dict(python="function method class for while if try switch test import arrow print docstring comment enum main", javascript="function method class for while if try switch test import arrow print docstring comment enum",
           typescript="function method class interface for while if try switch test import arrow print docstring comment enum", csharp="function method class interface for while if try switch test import print docstring comment enum main",
           go="function method class interface for while if try switch test import print docstring comment enum main", rust="function method class for while if try switch test import print docstring comment enum main",
           java="function method class interface for while if try switch test import print docstring comment enum main", c="function class for while if switch import print docstring comment enum main",
           cpp="function method class for while if try switch import print docstring comment enum main", powershell="function method class for while if try switch test import print docstring comment enum",
           bash="function for while if switch import print docstring comment", html="page element form table comment", css="rule media comment", sql="select table comment")
CAN = {k: set(v.split()) for k, v in CAN.items()}
ACTS = set().union(*CAN.values())
YET, MOST = "not written yet", 20
VOID = set("area base br col embed hr img input link meta source track wbr".split())


class Arg:
    """An argument or a field: "path", "strict=true", {"name": "strict", "type": "bool", "default": true}."""

    def __init__(self, given, lang, kind="var"):
        given = dict(name=given) if isinstance(given, str) else given
        if not isinstance(given, dict) or not isinstance(given.get("name"), str):
            raise RuntimeError("an argument needs a name")
        said, self.default, self.type = clean(given["name"]), given["default"] if "default" in given else ..., given.get("type")
        if m := re.fullmatch(r"([^=]+?)\s*=\s*(.*)", said):
            said, self.default = m[1], m[2] if self.default is ... else self.default
        if m := re.fullmatch(r"([^:]+?)\s*:\s*(.+)", said):
            said, self.type = m[1], self.type or m[2]
        self.said, self.lang = said, lang
        self.name = n.name(said, lang, kind)
        self.told = self.sure = bool(self.type)     # told: he or the planner said the type. sure: it is known, also from what it is by default
        if self.type:
            self.type = type_(self.type, lang) if lang in n.TYPES else ""
        elif lang in n.TYPES:
            self.type, guess = n.guessed(said, self.default, lang)
            self.sure = not guess
        else:
            self.type = ""


def args(step, lang, what="args", kind="var"):
    given = step.get(what) or []
    if isinstance(given, str):
        given = [x for x in re.split(r"\s*,\s*(?:and\s+)?|\s+and\s+", clean(given)) if x]
    if isinstance(given, dict):                 # {"path": null, "strict": true}: names and what they are by default
        given = [dict(name=k) if v is None else dict(name=k, default=v) for k, v in given.items()]
    if not isinstance(given, list) or len(given) > MOST:
        raise RuntimeError(f"that is more than {MOST} at once" if isinstance(given, list) else f"I did not understand the {what}")
    out = [Arg(x, lang, kind) for x in given]
    twice = [a.said for i, a in enumerate(out) if a.name in [b.name for b in out[:i]]]
    if twice:
        raise RuntimeError(f"{twice[0]} is in there twice")
    return out


def body(step, instead):
    """What stands inside: his own lines if he gave any, else what is right for an empty one."""
    given = step.get("body")
    if not given:
        return list(instead)
    given = "\n".join(map(str, given)) if isinstance(given, list) else str(given)
    lines = textwrap.dedent(clean(given, lines=True)).strip("\n").split("\n")
    if len(lines) > 200:
        raise RuntimeError("that is more than 200 lines, which is a file and no snippet")
    return lines


class Render:
    def __init__(self, lang, unit=None):
        self.lang, self.unit, self.notes, self.called, self.hints = lang, unit or UNIT.get(lang, "    "), [], "", False      # hints: types in Python, only where he gave one

    def code(self, step):
        act = str(step.get("act") or "")
        if act not in ACTS:
            raise RuntimeError(f"snippets cannot write {clean(act)[:40] or 'nothing'}")
        if act not in CAN[self.lang]:
            raise RuntimeError(f"{SPOKEN[self.lang]} has no {dict(arrow='arrow function', main='main', test='tests I know how to write').get(act, act)}, so I wrote nothing. There I can write {', '.join(sorted(CAN[self.lang]))}")
        return [x.rstrip() for x in getattr(self, act + "_")(step)]

    # ---- small helpers ----
    def name(self, text, kind="var", old=False):
        return n.name(text if isinstance(text, str) else "", self.lang, kind, self.notes, old)

    def put(self, lines, deep=1):
        return [self.unit * deep + x if x.strip() else "" for x in lines]

    def block(self, head, inside):
        if self.lang == "python":
            return [head + ":", *self.put(inside)]
        return [head + " {", *self.put(inside), "}"]

    def note(self, text):
        return MARK.get(self.lang, "// ") + self.tame(text)

    def tame(self, text):
        """Java reads a backslash and a u as a letter also in a comment: 000a behind it would end the line, and c:\\users would not compile."""
        return re.sub(r"\\(?=u)", r"\\ ", text) if self.lang == "java" else text

    def todo(self):
        """An empty block. Python and Bash want something in it."""
        return ["pass"] if self.lang == "python" else [":"] if self.lang == "bash" else [self.note("TODO: write this")]

    def fails(self, returns="any", why=YET):
        """Stops when it runs, because nobody has written it. Something that gives nothing back can stay empty."""
        if self.lang == "rust":
            return ["todo!()"]
        if not returns or returns == "none":
            return self.todo()
        return dict(python=["raise NotImplementedError"], javascript=[f'throw new Error("{why}");'], typescript=[f'throw new Error("{why}");'], csharp=["throw new NotImplementedException();"], java=[f'throw new UnsupportedOperationException("{why}");'],
                    go=[f'panic("{why}")'], c=[self.note("TODO: write this"), "return 0;"], cpp=[self.note("TODO: write this"), "return {};"], powershell=[f'throw "{why}"'], bash=[f'echo "{why}" >&2', "return 1"])[self.lang]

    def guesses(self, them):
        unsure = [a.said for a in them if not a.sure]
        if self.lang in TYPED and unsure:
            self.notes.append(f"I guessed the type{'s' * (len(unsure) > 1)} of {self.many(unsure)}")

    @staticmethod
    def many(them):
        them = them if len(them) <= 4 else [*them[:3], f"{len(them) - 3} more"]
        return " and ".join(filter(None, [", ".join(them[:-1]), them[-1]]))

    def declare(self, a, more=True):
        """One argument in the head of a function."""
        lang, has = self.lang, a.default is not ...
        value = literal(a.default, lang) if has and lang not in ("go", "rust", "java", "c") else ""
        if lang == "python" and has and n.plain_kind(a.default)[0] in ("list", "dict"):
            value = "None"                      # one list would be shared by all calls
            self.notes.append(f"{a.said} is None by default, because Python would share one {n.plain_kind(a.default)[0]} between all calls")
            if a.type and self.hints:
                return f"{a.name}: {a.type} | None = None"
        if lang == "python":
            return f"{a.name}: {a.type}" + f" = {value}" * has if self.hints and a.sure and a.type else a.name + f"={value}" * has
        if lang == "javascript":
            return a.name + f" = {value}" * has
        if lang == "typescript":
            return f"{a.name}: {a.type}" + f" = {value}" * has
        if lang == "go":
            return f"{a.name} {a.type}"
        if lang == "rust":
            return f"{a.name}: {'&str' if a.type == 'String' else a.type}"
        if lang == "powershell":
            return (f"[{a.type}]" if a.sure and a.type else "") + f"${a.name}" + f" = {value}" * has
        kind = f"const {a.type} &" if lang == "cpp" and a.type.startswith("std::") else a.type
        return self.typed(kind, a.name) + f" = {value}" * (has and bool(value))

    @staticmethod
    def typed(kind, name):
        return kind + " " * (kind[-1:] not in "*&") + name

    def given(self, step):
        """The arguments, those without a value first, because after one with a value no other language but JavaScript takes them."""
        them = args(step, self.lang)
        sorted_ = sorted(them, key=lambda a: a.default is not ...)
        if [a.name for a in sorted_] != [a.name for a in them]:
            self.notes.append(f"{sorted_[0].said} comes first, because what has a value of its own has to stand behind the others")
        lost = [a.said for a in them if a.default is not ...]
        if lost and self.lang in ("go", "rust", "java", "c"):
            self.notes.append(f"{SPOKEN[self.lang]} has no default values, so {self.many(lost)} {'has' if len(lost) == 1 else 'have'} none")
        self.guesses(them)
        self.hints = any(a.told for a in them)
        return sorted_

    def gives(self, step):
        """What comes back: "" when he did not say, "none", or a type."""
        said = step.get("returns")
        if said is None or said == "":
            return ""
        if not isinstance(said, str):
            raise RuntimeError("say what it returns in a word, such as dict or list of strings")
        return "none" if n.KINDS.get(clean(said).casefold()) == "none" else type_(said, self.lang) if self.lang in n.TYPES else clean(said)

    # ---- functions ----
    def function_(self, step, of="", start=""):
        lang, fn, them, gives = self.lang, self.name(step.get("name"), "fn"), self.given(step), self.gives(step)
        wait, export = bool(step.get("async")), bool(step.get("export"))
        if wait and lang not in ("python", "javascript", "typescript", "csharp", "rust"):
            self.notes.append(f"{SPOKEN[lang]} has no async functions, so it is a normal one")
            wait = False
        if lang == "go" and export:
            fn = n.name(step["name"], lang, "type")
        self.called = fn
        if lang == "bash":
            opts = [f'local {a.name}="' + (f"${{{i}:-{literal(a.default, lang, '}')[1:-1] if n.plain_kind(a.default)[0] == 'str' else literal(a.default, lang)}}}" if a.default is not ... else f"${i}") + '"' for i, a in enumerate(them, 1)]
            return [f"{fn}() {{", *self.put([*opts, *body(step, self.fails(gives))]), "}"]
        if lang == "powershell" and not of:
            return self.block(f"function {fn}", [*(["param(", *self.put([self.declare(a) + "," * (a is not them[-1]) for a in them]), ")"] if them else []), *body(step, self.fails(gives))])
        if lang == "python" and of:
            them = [a for a in them if a.name not in ("self", "self_")]
        took = ", ".join((["self"] if lang == "python" and of else ["&self"] if lang == "rust" and of else []) + [self.declare(a) for a in them])
        void = gives in ("", "none")
        if lang == "python":
            head = f"{'async ' * wait}def {fn}({took})" + (f" -> {'None' if gives == 'none' else gives}" if gives else "")
        elif lang in ("javascript", "typescript"):
            back = "" if lang == "javascript" else ": " + (f"Promise<{'void' if void else gives}>" if wait else "void" if void else gives)
            head = f"{'export ' * (export and not of)}{'async ' * wait}{'' if of else 'function '}{fn}({took}){back}"
        elif lang == "csharp":
            back = ("Task" if void else f"Task<{gives}>") if wait else "void" if void else gives
            head = f"public {'' if of else 'static '}{'async ' * wait}{back} {fn}({took})"
        elif lang == "java":
            head = f"public {'' if of else 'static '}{'void' if void else gives} {fn}({took})"
        elif lang == "go":
            head = f"func {start}{fn}({took})" + ("" if void else " " + gives)
        elif lang == "rust":
            head = f"{'pub ' * bool(of or export)}{'async ' * wait}fn {fn}({took})" + ("" if void else f" -> {gives}")
        elif lang == "powershell":
            head = f"[{'void' if void else gives}] {fn}({took})"
        else:
            head = self.typed("void" if void else gives, fn) + f"({took or ('void' if lang == 'c' else '')})"
        inside = body(step, self.fails("none" if void else gives))
        if lang == "c" and not void and "body" not in step and not re.search(r"\*$|^(?:int|double|bool|time_t)$", gives):
            inside = [inside[0], f"return ({gives}){{0}};"]
        return self.block(head, inside)

    def method_(self, step):
        if self.lang == "powershell":
            fn = "".join(w[0].upper() + w[1:] for w in n.parts(step.get("name") or ""))
            out, was = self.function_(step, "x"), self.called       # inside a class PowerShell writes GetName, without the dash
            self.called = fn
            return [out[0].replace(was, fn, 1), *out[1:]]
        if self.lang == "go":
            if not step.get("of"):
                raise RuntimeError("in Go a method says which struct it belongs to. Tell me that one as well")
            kind = self.name(step["of"], "type", True)
            return self.function_(step, "x", f"({kind[0].casefold()} *{kind}) ")
        return self.function_(step, "x")

    def arrow_(self, step):
        if self.lang == "python":
            if step.get("async") or step.get("body"):
                self.notes.append("a lambda in Python holds only one value, so it is a normal function")
                return self.function_(step)
            them, fn = self.given(step), self.name(step.get("name"), "fn")
            self.called, self.hints = fn, False
            return [f"{fn} = lambda{' ' * bool(them)}{', '.join(self.declare(a) for a in them)}: None"]
        fn, them, gives = self.name(step.get("name"), "fn"), self.given(step), self.gives(step)
        self.called, void, wait = fn, gives in ("", "none"), bool(step.get("async"))
        back = "" if self.lang == "javascript" else ": " + (f"Promise<{'void' if void else gives}>" if wait else "void" if void else gives)
        return [f"{'export ' * bool(step.get('export'))}const {fn} = {'async ' * wait}({', '.join(self.declare(a) for a in them)}){back} => {{", *self.put(body(step, self.fails("none" if void else gives))), "};"]

    def main_(self, step):
        lang, inside = self.lang, body(step, self.todo())
        if lang == "python":
            return ['if __name__ == "__main__":', *self.put(body(step, ["main()"]))]
        if lang in ("c", "cpp"):
            return self.block("int main(int argc, char *argv[])", [*inside, "return 0;"])
        return self.block(dict(go="func main()", rust="fn main()", java="public static void main(String[] args)", csharp="public static void Main(string[] args)")[lang], inside)

    def test_(self, step):
        """Fails until somebody writes it: one that is empty and green would say that all is well."""
        lang, words = self.lang, " ".join(n.parts(str(step.get("name") or "")))
        words = re.sub(r"^(?:test )?(?:for |of |that )?", "", words)
        fn = self.name(words, "fn")
        self.called = words
        inside = body(step, self.fails(why="this test is not written yet"))
        if lang == "python":
            return self.block(f"def test_{n.name(words, lang).strip('_')}()", inside)
        if lang in ("javascript", "typescript"):
            return [f"test({quote(words, lang)}, () => {{", *self.put(inside), "});"]
        if lang == "csharp":
            return ["[Fact]", *self.block(f"public void {fn}Works()", inside)]
        if lang == "java":
            return ["@Test", *self.block(f"void {fn.rstrip('_')}Works()", inside)]
        if lang == "go":
            return self.block(f"func Test{n.name(words, lang, 'type')}(t *testing.T)", body(step, ['t.Fatal("this test is not written yet")']))
        if lang == "rust":
            return ["#[test]", *self.block(f"fn {fn.rstrip('_')}_works()", inside)]
        return [f"Describe {quote(n.name(words, lang, 'fn'), lang)} {{", *self.put(['It "works" {', *self.put(inside), "}"]), "}"]

    # ---- classes ----
    def class_(self, step):
        lang, cls = self.lang, self.name(step.get("name"), "type")
        key = "fields" if step.get("fields") else "args"
        them = args(step, lang, key, "field")
        up = self.name(step["extends"], "type", True) if step.get("extends") else ""
        self.called = cls
        self.guesses(them)
        if up and lang in ("go", "rust", "c"):
            self.notes.append(f"{SPOKEN[lang]} has no classes that build on others, so {up} is left out")
        if lang == "python":
            head = f"class {cls}({up})" if up else f"class {cls}"
            if not them:
                return self.block(head, body(step, ["pass"]))
            self.hints = any(a.told for a in them)
            order = sorted(them, key=lambda a: a.default is not ...)
            return self.block(head, self.block(f"def __init__(self, {', '.join(self.declare(a) for a in order)})", ["super().__init__()"] * bool(up) + [f"self.{a.name} = {a.name}" for a in them]))
        if lang in ("javascript", "typescript"):
            head = f"{'export ' * bool(step.get('export'))}class {cls}" + (f" extends {up}" if up else "")
            order = sorted(them, key=lambda a: a.default is not ...)
            made = self.block(f"constructor({', '.join(self.declare(a) for a in order)})", ["super();"] * bool(up) + [f"this.{a.name} = {a.name};" for a in them])
            fields = [f"{a.name}: {a.type};" for a in them] if lang == "typescript" else []
            return self.block(head, [*fields, *[""] * bool(fields), *made] if them else body(step, self.todo()))
        if lang == "csharp":
            return self.block(f"public class {cls}" + (f" : {up}" if up else ""), [self.auto(a) for a in them] or body(step, self.todo()))
        if lang == "java":
            head = f"public class {cls}" + (f" extends {up}" if up else "")
            made = self.block(f"public {cls}({', '.join(f'{a.type} {a.name}' for a in them)})", [f"this.{a.name} = {a.name};" for a in them])
            return self.block(head, [*[f"private {a.type} {a.name};" for a in them], "", *made] if them else body(step, self.todo()))
        if lang == "go":
            wide = max((len(a.name) for a in them), default=0)
            return self.block(f"type {cls} struct", [f"{a.name:{wide}} {a.type}" for a in them])
        if lang == "rust":
            return ["#[derive(Debug, Clone)]", *self.block(f"pub struct {cls}", [f"pub {a.name}: {a.type}," for a in them])]
        if lang == "c":
            if not them:
                raise RuntimeError("a struct in C needs at least one field")
            return ["typedef struct {", *self.put([self.typed(a.type, a.name) + ";" for a in them]), f"}} {cls};"]
        if lang == "cpp":
            start = lambda a: f" = {literal(a.default, lang)}" if a.default is not ... else "" if a.type.startswith("std::") else "{}"
            return [f"class {cls}" + (f" : public {up}" if up else "") + " {", "public:", *self.put([f"{self.typed(a.type, a.name)}{start(a)};" for a in them] or body(step, self.todo())), "};"]
        return self.block(f"class {cls}" + (f" : {up}" if up else ""), [self.declare(a) for a in them] or body(step, self.todo()))

    def auto(self, a):
        kind = n.plain_kind(a.default)[0] if a.default is not ... else ""
        start = f" = {literal(a.default, self.lang)};" if kind and kind not in ("list", "dict", "none") else ' = "";' if a.type == "string" else " = new();" if a.type.startswith(("List<", "Dictionary<")) else ""
        return f"public {a.type} {a.name} {{ get; set; }}{start}"

    def interface_(self, step):
        """What it has to have. In Go and Java that is a method for each, because an interface holds nothing else there."""
        name, lang = self.name(step.get("name"), "type"), self.lang
        self.called = name
        them = args(step, lang, "fields" if step.get("fields") else "args", "field")
        self.guesses(them)
        if lang == "typescript":
            return self.block(f"{'export ' * bool(step.get('export'))}interface {name}", [f"{a.name}: {a.type};" for a in them])
        if lang == "csharp" and not re.match(r"I[A-Z]", name):
            self.called = name = "I" + name
        inside = [f"{a.type} {a.name} {{ get; set; }}" if lang == "csharp" else f"{a.name}() {a.type}" if lang == "go" else f"{a.type} {a.name}();" for a in them]
        return self.block(dict(csharp=f"public interface {name}", java=f"public interface {name}", go=f"type {name} interface")[lang], inside)

    def enum_(self, step):
        lang, name = self.lang, self.name(step.get("name"), "type")
        given = step.get("values") or step.get("fields") or []
        given = [x for x in re.split(r"\s*,\s*(?:and\s+)?|\s+and\s+", clean(given)) if x] if isinstance(given, str) else given
        if not isinstance(given, list) or not given or len(given) > 50 or not all(isinstance(x, str) for x in given):
            raise RuntimeError("tell me the names that are in it")
        self.called = name
        flat = ["_".join(n.parts(n.name(x, "python"))) for x in given]
        if len(set(flat)) < len(flat):
            raise RuntimeError("one of these names is in there twice")
        up = ["_" * x[:1].isdigit() + x.upper() for x in flat]
        big = [n.name(x, lang, "type") for x in given]
        if lang == "python":
            self.notes.append("it needs from enum import Enum at the top")
            return self.block(f"class {name}(Enum)", [f'{u} = "{x}"' for u, x in zip(up, flat)])
        if lang == "javascript":
            return [f"const {name} = Object.freeze({{", *self.put([f'{u}: "{x}",' for u, x in zip(up, flat)]), "});"]
        if lang == "typescript":
            return self.block(f"{'export ' * bool(step.get('export'))}enum {name}", [f'{b} = "{x}",' for b, x in zip(big, flat)])
        if lang == "go":
            return [f"type {name} int", "", "const (", *self.put([f"{name}{b}" + f" {name} = iota" * (not i) for i, b in enumerate(big)]), ")"]
        if lang == "c":
            first = "_".join(n.parts(name)).upper()
            return ["typedef enum {", *self.put([f"{first}_{u}," for u in up]), f"}} {name};"]
        inside = [x + "," * (lang != "powershell") for x in (up if lang == "java" else big)]
        out = self.block(dict(csharp=f"public enum {name}", java=f"public enum {name}", rust=f"pub enum {name}", cpp=f"enum class {name}", powershell=f"enum {name}")[lang], inside)
        return ["#[derive(Debug, Clone, Copy, PartialEq, Eq)]", *out] if lang == "rust" else [*out[:-1], "};"] if lang == "cpp" else out

    # ---- loops and choices ----
    def for_(self, step):
        lang, over, count = self.lang, step.get("over"), step.get("count")
        inside = body(step, self.todo())
        if count is None and isinstance(over, int) or isinstance(over, str) and clean(over).isdigit():
            count = over
        if count is not None:
            top = thing(count, lang, "how often")
            i = self.name(step.get("item") or "i")
            self.called = f"{clean(count)} times"
            if lang == "python":
                return self.block(f"for {i} in range({top})", inside)
            if lang == "rust":
                return self.block(f"for {i} in 0..{top}", inside)
            if lang == "bash":
                return [f"for (({i} = 0; {i} < {top.strip('$')}; {i}++)); do", *self.put(inside), "done"]
            if lang == "powershell":
                return self.block(f"for (${i} = 0; ${i} -lt {top}; ${i}++)", inside)
            if lang == "go":
                return self.block(f"for {i} := 0; {i} < {top}; {i}++", inside)
            return self.block(f"for ({'let' if lang in ('javascript', 'typescript') else 'int'} {i} = 0; {i} < {top}; {i}++)", inside)
        if not over:
            raise RuntimeError("say what the loop goes over")
        what = thing(over, lang, "what the loop goes over")
        single = isinstance(over, str) and not n.CODE.search(over)          # a name and no code
        item, index = self.name(step.get("item") or (singular(" ".join(n.parts(re.split(r"\.| dot ", clean(over))[-1]))) if single else "item")), bool(step.get("index"))
        if item == what.lstrip("$"):
            item = "item"
        self.called = "over " + clean(over)[:60]
        if index and lang in ("csharp", "java", "cpp", "powershell", "bash"):
            self.notes.append(f"a loop over things has no number in {SPOKEN[lang]}, so I left the index out")
        if lang == "python":
            return self.block(f"for index, {item} in enumerate({what})" if index else f"for {item} in {what}", inside)
        if lang in ("javascript", "typescript"):
            return self.block(f"for (const [index, {item}] of {what}.entries())" if index else f"for (const {item} of {what})", inside)
        if lang == "go":
            return self.block(f"for {'index' if index else '_'}, {item} := range {what}", inside)
        if lang == "rust":
            return self.block(f"for (index, {item}) in {what}.iter().enumerate()" if index else f"for {item} in &{what}", inside)
        if lang == "c":
            self.notes.append(f"C does not know how many there are, so {what}_count has to say it")
            return self.block(f"for (size_t i = 0; i < {what}_count; i++)", inside)
        if lang == "bash":
            return [f'for {item} in {what if not single else chr(34) + "${" + what.strip("${}") + "[@]}" + chr(34)}; do', *self.put(inside), "done"]
        return self.block(dict(csharp=f"foreach (var {item} in {what})", java=f"for (var {item} : {what})", cpp=f"for (const auto &{item} : {what})", powershell=f"foreach (${item} in {what})")[lang], inside)

    def test_on(self, step):
        """The condition as the head of an if or a while wants it."""
        cond = condition(step.get("cond"), self.lang)
        return cond if self.lang in ("python", "go", "rust", "bash") else f"({cond})"

    def while_(self, step):
        cond, inside = self.test_on(step), body(step, self.todo())
        self.called = ""
        if self.lang == "bash":
            return [f"while {cond}; do", *self.put(inside), "done"]
        return self.block(f"{'for' if self.lang == 'go' else 'while'} {cond}", inside)

    def if_(self, step):
        cond, inside, more = self.test_on(step), body(step, self.todo()), step.get("else")
        other = body(dict(body=None if more is True else more), self.todo()) if more else []
        if self.lang == "bash":
            return [f"if {cond}; then", *self.put(inside), *(["else", *self.put(other)] if more else []), "fi"]
        if self.lang == "python":
            return [*self.block(f"if {cond}", inside), *(self.block("else", other) if more else [])]
        out = self.block(f"if {cond}", inside)
        return [*out[:-1], "} else {", *self.put(other), "}"] if more else out

    def try_(self, step):
        """What is caught is thrown on until he writes something better: an error that vanishes is the hardest one to find."""
        lang, inside, kind = self.lang, body(step, self.todo()), step.get("error")
        kind = self.name(kind, "type", True) if kind and lang in ("python", "csharp", "java") else ""
        if kind and lang == "python" and kind == "OsError":
            kind = "OSError"
        if lang == "go":
            return self.block("if err != nil", body(step, ["return err"]))
        if lang == "rust":
            return self.block("match result", ["Ok(value) => value,", "Err(error) => return Err(error.into()),"])
        last = body(dict(body=None if step.get("finally") is True else step.get("finally")), self.todo()) if step.get("finally") else []
        if last and lang == "cpp":
            self.notes.append("C++ has no finally, so I left it out")
            last = []
        if lang == "python":
            return [*self.block("try", inside), *self.block(f"except {kind or 'Exception'} as error", ["raise"]), *(self.block("finally", last) if last else [])]
        head, again = dict(javascript=("catch (error)", "throw error;"), typescript=("catch (error)", "throw error;"), csharp=(f"catch ({kind or 'Exception'} error)", "throw;"), java=(f"catch ({kind or 'Exception'} error)", "throw error;"),
                           cpp=("catch (const std::exception &error)", "throw;"), powershell=("catch", "throw"))[lang]
        out = ["try {", *self.put(inside), f"}} {head} {{", *self.put([again])]
        return [*out, *(["} finally {", *self.put(last)] if last else []), "}"]

    def switch_(self, step):
        lang, on, cases = self.lang, thing(step.get("on") or "", self.lang, "what it depends on"), step.get("cases") or []
        cases = [x for x in re.split(r"\s*,\s*(?:and\s+)?|\s+and\s+", clean(cases)) if x] if isinstance(cases, str) else cases
        if not isinstance(cases, list) or len(cases) > 50:
            raise RuntimeError("I did not understand the cases")
        keys = [literal(x, lang) if n.plain_kind(x)[0] != "str" or lang not in ("c", "cpp") else "_".join(n.parts(str(x))).upper() for x in cases]
        if len(set(keys)) < len(keys):
            raise RuntimeError("one of the cases is in there twice")
        if "" in keys:
            raise RuntimeError("one of the cases is empty")
        self.called = "on " + clean(step["on"])[:60]
        if lang == "python":
            return self.block(f"match {on}", [y for k in [*keys, "_"] for y in self.block(f"case {k}", ["pass"])])
        if lang == "rust":
            return self.block(f"match {on}", [f"{k} => todo!()," for k in keys] + ["_ => todo!(),"])
        if lang == "bash":
            return [f'case "{on}" in', *self.put([y for k in [*keys, "*"] for y in (f"{k})", *self.put([":", ";;"]))]), "esac"]
        if lang == "powershell":
            return self.block(f"switch ({on})", [y for k in [*keys, "default"] for y in self.block(k, self.todo())])
        if lang == "go":
            return [f"switch {on} {{", *[y for k in keys for y in (f"case {k}:", *self.put(self.todo()))], "default:", *self.put(self.todo()), "}"]
        return self.block(f"switch ({on})", [y for k in [*[f"case {k}" for k in keys], "default"] for y in (f"{k}:", *self.put([self.note("TODO: write this"), "break;"]))])

    # ---- single lines ----
    def import_(self, step):
        """Names of modules are looked up by nobody, so they stand as they came. Only well-known Python ones get their capitals back."""
        lang = self.lang
        where, what, as_ = step.get("from"), step.get("what") or step.get("name") or [], step.get("as")
        what = [x.strip() for x in what.split(",") if x.strip()] if isinstance(what, str) else what
        dotted = lambda x: re.sub(r" dot ", ".", clean(x)) if isinstance(x, str) else ""
        what, where, as_ = [dotted(x) for x in what] if isinstance(what, list) else [""], dotted(where or ""), self.name(as_, "var", True) if as_ else ""
        if not what and not where or not all(re.fullmatch(r"[\w@*][\w@/.\-:+*{}, ]*", x) for x in what) or where and not re.fullmatch(r"[\w@.~#][\w@/.\-:+~#]*", where):
            raise RuntimeError("I cannot make an import of that. Say what to import, and from where")
        them, self.called = ", ".join(what), clean(what[0] if what else where)
        if lang == "python":
            what = [KNOWN.get(where, {}).get(x.casefold().replace(" ", ""), x) for x in what]
            if not all(re.fullmatch(r"\*|\.*[^\W\d]\w*(?:\.\w+)*", x) for x in [*what, *[where.lstrip(".") or "x"] * bool(where)]):
                raise RuntimeError("Python has no such names for modules. Say it as it is written in code")
            self.called = clean(what[0] if what else where)
            return [f"from {where} import {', '.join(what)}" + f" as {as_}" * bool(as_) if where and what else f"import {them or where}" + f" as {as_}" * bool(as_)]
        if lang in ("javascript", "typescript"):
            if where and what:
                what = [KNOWN["react"].get(x.casefold().replace(" ", ""), x) if where == "react" else x for x in what]
                names = "* as " + (as_ or "all") if what == ["*"] else (as_ or what[0]) if step.get("default") or where == "react" and what == ["React"] else "{ " + ", ".join(what) + f" as {as_}" * bool(as_) + " }"
                return [f"import {names} from {quote(where, lang)};"]
            module = where or what[0]
            return [f"import {as_ or n.name(module.split(':')[-1].split('/')[-1].split('.')[0], lang)} from {quote(module, lang)};"]
        module = where + (dict(rust="::").get(lang, ".") if where and what else "") + (what[0] if what else "")
        if lang == "rust" and len(what) > 1:
            module = f"{where}::{{{them}}}" if where else them
        if lang == "bash":
            return [f"source {quote(where or what[0], lang)}"]
        if lang in ("c", "cpp"):
            module = where or what[0]
            module += ".h" * (lang == "c" and not module.endswith(".h"))
            return [f'#include "{module}"' if step.get("local") else f"#include <{module}>"]
        if lang == "go":
            return [f"import {as_ + ' ' if as_ else ''}{quote(where or what[0], lang)}"]
        return [dict(csharp=f"using {as_ + ' = ' if as_ else ''}{module};", java=f"import {module};", rust=f"use {module}{' as ' + as_ if as_ else ''};", powershell=f"Import-Module {where or (what or [''])[0]}")[lang]]

    def print_(self, step):
        """ "value" shows something with its name in front, "text" only says something."""
        lang, value = self.lang, step.get("value")
        if not value and step.get("text"):
            said = quote(step["text"], lang)
            self.called = "message"
            return [dict(python=f"print({said})", javascript=f"console.log({said});", typescript=f"console.log({said});", csharp=f"Console.WriteLine({said});", go=f"fmt.Println({said})", rust=f"println!({said.replace('{', '{{').replace('}', '}}')});", java=f"System.out.println({said});",
                         c=f"puts({said});", cpp=f"std::cerr << {said} << '\\n';", powershell=f"Write-Host {said}", bash=f"echo {said} >&2")[lang]]
        it = thing(value if value is not None else "", lang, "what to print")
        plain = it.strip("${}") if lang in ("bash", "powershell") else it
        self.called = "for " + clean(value)[:60]
        start = quote(plain, lang)[:-1]         # its name in quotes, still open
        if lang == "c":
            self.notes.append("it prints a whole number. For a text, change the d to an s")
        if lang == "rust":
            return [f"dbg!(&{it});"]
        return [dict(python=f'print({start}:", {it})', javascript=f'console.log({start}:", {it});', typescript=f'console.log({start}:", {it});', csharp=f'Console.WriteLine({start}: " + {it});', java=f'System.out.println({start}: " + {it});',
                     go=f'fmt.Printf({start.replace("%", "%%")}: %+v\\n", {it})', c=f'printf({start.replace("%", "%%")}: %d\\n", {it});', cpp=f"std::cerr << {start}: \" << {it} << '\\n';",
                     powershell=f'Write-Host {start}: $({it})"', bash=f'echo {start}: {it}" >&2')[lang]]

    def comment_(self, step):
        text = clean(step.get("text") or "")
        if not text and not step.get("todo"):
            raise RuntimeError("say what the comment should say")
        if re.match(r"(?i)todo\b:?\s*", text) and step.get("todo"):
            text = re.sub(r"(?i)^todo\b:?\s*", "", text)
        text = ("TODO: " if step.get("todo") else "") + (text or "write this")
        self.called = "to do" if step.get("todo") else ""
        lines = textwrap.wrap(text, 100, break_long_words=False, break_on_hyphens=False)
        if self.lang == "html":
            return ["<!-- " + " ".join(lines).replace("--", "- -").replace("--", "- -") + " -->"]
        if self.lang == "css":
            return ["/* " + " ".join(lines).replace("*/", "* /") + " */"]
        return [self.note(x + ("." if x.endswith("\\") else "")) for x in lines]       # in C a line that ends with \ goes on, and would swallow the next one

    def docstring_(self, step):
        lang, them = self.lang, args(step, self.lang)
        text = clean(step.get("text") or "") or "TODO: say what this does"
        text = text[0].upper() + text[1:] + "." * (text[-1] not in ".!?:")
        safe = lambda x: x.replace("\\", "\\\\").replace('"""', "'''") if lang == "python" else self.tame(x.replace("*/", "* /").replace("#>", "# >"))
        text, back = safe(text), clean(step.get("returns") or "")
        self.called = ""
        about = [(a.name, safe(f"TODO: say what {a.said} is")) for a in them]
        if lang == "python":
            if text.endswith('"'):
                text += " "
            if not about and not back:
                return [f'"""{text}"""']
            return [f'"""{text}', *(["", "Args:", *self.put([f"{a}: {t}" for a, t in about])] if about else []), *(["", "Returns:", *self.put([safe(back)])] if back else []), '"""']
        if lang == "csharp":
            esc = lambda x: html.escape(x, quote=False)
            return ["/// <summary>", f"/// {esc(text)}", "/// </summary>", *[f'/// <param name="{a}">{esc(t)}</param>' for a, t in about], *[f"/// <returns>{esc(back)}</returns>"] * bool(back)]
        if lang in ("go", "rust", "bash"):
            mark = "/// " if lang == "rust" else self.note("")
            return [mark + x for x in [text, *[f"{a}: {t}" for a, t in about], *[f"Returns {back}."] * bool(back)]]
        if lang == "powershell":
            return ["<#", ".SYNOPSIS", *self.put([text]), *[y for a, t in about for y in (f".PARAMETER {a}", *self.put([t]))], *([".OUTPUTS", *self.put([safe(back)])] if back else []), "#>"]
        return ["/**", f" * {text}", *[f" * @param {a} {t}" for a, t in about], *[f" * @returns {safe(back)}" if lang in ("javascript", "typescript") else f" * @return {safe(back)}"] * bool(back), " */"]

    # ---- pages, styles and tables ----
    def page_(self, step):
        title = html.escape(clean(step.get("title") or step.get("name") or "Untitled"))
        self.called = ""
        return ["<!DOCTYPE html>", '<html lang="en">', "<head>", *self.put(['<meta charset="utf-8">', '<meta name="viewport" content="width=device-width, initial-scale=1">', f"<title>{title}</title>"]), "</head>", "<body>", *self.put([f"<h1>{title}</h1>"]), "</body>", "</html>"]

    def element_(self, step):
        tag = clean(step.get("tag") or step.get("name") or "div").casefold()
        if not re.fullmatch(r"[a-z][a-z0-9]{0,15}(?:-[a-z0-9]{1,20}){0,4}", tag):
            raise RuntimeError(f"there is no element called {tag[:30]}")
        attrs = "".join(f' {k}="{self.name(step[k])}"' for k in ("id", "class") if step.get(k))
        text, count = html.escape(clean(step.get("text") or ""), quote=False), step.get("count")
        count = count if isinstance(count, int) and not isinstance(count, bool) and 1 <= count <= 50 else 0
        self.called = tag
        if tag in VOID:
            attrs += dict(img=' src="" alt=""', input=' type="text"', link=' rel="stylesheet" href=""').get(tag, "")
            return [f"<{tag}{attrs}>"]
        attrs += dict(a=' href="#"', button=' type="button"', script=' src=""').get(tag, "")
        if tag in ("ul", "ol"):
            return [f"<{tag}{attrs}>", *self.put([f"<li>{text}</li>"] * (count or 1)), f"</{tag}>"]
        return [f"<{tag}{attrs}>{text}</{tag}>"] * (count or 1)

    def form_(self, step):
        them, out = args(step, self.lang, "fields" if step.get("fields") else "args"), []
        self.called = "with " + self.many([a.said for a in them]) if them else ""
        for a in them:
            kind = "email" if "email" in a.name else "password" if "password" in a.name else "number" if n.KINDS.get(clean(a.type or "")) == "int" or n.GUESS.get(a.name) == "int" else "text"
            label = html.escape(a.said[0].upper() + a.said[1:])
            out += [f'<label for="{a.name}">{label}</label>', f'<input id="{a.name}" name="{a.name}" type="{kind}">']
        return ['<form action="#" method="post">', *self.put([*out, '<button type="submit">Send</button>']), "</form>"]

    def table_(self, step):
        them = args(step, self.lang, "fields" if step.get("fields") else "args")
        if not them:
            raise RuntimeError("tell me the columns")
        if self.lang == "html":
            self.called = "with " + self.many([a.said for a in them])
            row = lambda tag, texts: ["<tr>", *self.put([f"<{tag}>{t}</{tag}>" for t in texts]), "</tr>"]
            return ["<table>", *self.put(["<thead>", *self.put(row("th", [html.escape(a.said[0].upper() + a.said[1:]) for a in them])), "</thead>", "<tbody>", *self.put(row("td", [""] * len(them))), "</tbody>"]), "</table>"]
        self.called = self.name(step.get("name"))
        unsure = [a.said for a in them if not a.sure and a.name != "id"]
        self.notes += [f"I guessed the type{'s' * (len(unsure) > 1)} of {self.many(unsure)}"] * bool(unsure)
        cols = [f"{a.name} INTEGER PRIMARY KEY" if a.name == "id" else f"{a.name} {a.type}" + (f" DEFAULT {literal(a.default, self.lang)}" if a.default is not ... else " NOT NULL" * a.sure) for a in them]
        return [f"CREATE TABLE {self.called} (", *self.put([x + "," * (i < len(cols) - 1) for i, x in enumerate(cols)]), ");"]

    def select_(self, step):
        what = step.get("what") or []
        what = [x for x in re.split(r"\s*,\s*(?:and\s+)?|\s+and\s+", clean(what)) if x] if isinstance(what, str) else what
        if not isinstance(what, list) or len(what) > 50 or not step.get("from"):
            raise RuntimeError("say which table to select from")
        cols = [str(x) if n.CODE.search(str(x)) else thing(str(x), self.lang) for x in map(clean, what)]
        table = thing(str(step["from"]), self.lang)
        self.called = "from " + clean(step["from"])[:60]
        out = [f"SELECT {', '.join(cols) or '*'}", f"FROM {table}"]
        if step.get("where"):
            out.append(f"WHERE {condition(step['where'], self.lang)}")
        if step.get("order"):
            out.append(f"ORDER BY {thing(str(step['order']), self.lang)}")
        if isinstance(step.get("limit"), int):
            out.append(f"LIMIT {step['limit']}")
        return [*out[:-1], out[-1] + ";"]

    def rule_(self, step):
        """ "main menu" is the class .main-menu. A real selector stays as it is."""
        said = line(step.get("selector") or step.get("name") or "", "the selector")
        if not said or re.search(r"[{};]", said):
            raise RuntimeError("say what the rule is for")
        sel = said if step.get("selector") or re.match(r"[.#:\[*@]", said) or said in ("body", "html", "main", "header", "footer", "nav", "a", "p", "ul", "li", "table", "button", "input", "h1", "h2", "h3") else "." + self.name(said)
        self.called = said
        return self.block(sel, self.props(step))

    def props(self, step):
        props = step.get("props") or {}
        if not isinstance(props, dict) or len(props) > 50:
            raise RuntimeError("I did not understand the properties")
        out = []
        for k, v in props.items():
            v = line(v, "a value")
            if not v or re.search(r"[{};]", v):
                raise RuntimeError(f"{clean(k)[:40]} cannot have that value")
            out.append(f"{'--' if str(k).startswith('--') else ''}{n.name(k, 'css')}: {v};")
        return out or ["/* TODO: write this */"]

    def media_(self, step):
        width = step.get("width")
        if isinstance(width, bool) or not isinstance(width, int) or not 1 <= width <= 10000:
            raise RuntimeError("say up to which width in pixels")
        self.called = f"for up to {width} pixels"
        return self.block(f"@media (max-width: {width}px)", ["/* TODO: write this */"])


KNOWN = {"pathlib": "Path PurePath", "dataclasses": "dataclass field asdict", "collections": "defaultdict Counter OrderedDict deque namedtuple", "datetime": "datetime date timedelta timezone", "typing": "Any Optional Union Callable Iterable Protocol Literal TypeVar",
         "enum": "Enum IntEnum StrEnum auto", "functools": "partial lru_cache cache wraps reduce", "itertools": "chain product groupby islice", "contextlib": "contextmanager suppress", "decimal": "Decimal", "abc": "ABC abstractmethod", "threading": "Thread Lock Event",
         "unittest": "TestCase mock", "unittest.mock": "Mock MagicMock patch", "concurrent.futures": "ThreadPoolExecutor ProcessPoolExecutor", "pydantic": "BaseModel Field", "fastapi": "FastAPI", "flask": "Flask", "bs4": "BeautifulSoup",
         "react": "React useState useEffect useRef useMemo useCallback useContext useReducer"}
KNOWN = {k: {re.sub("_", "", x).casefold(): x for x in v.split()} for k, v in KNOWN.items()}


def write(step, lang, unit=None, deep=0):
    """The whole code, what it is called, and what he should know about it. deep: how far in the line is that the cursor stands on; its own first line is that far in already."""
    r = Render(lang, unit)
    lines = r.code(step)
    return "\n".join([lines[0], *[r.unit * deep + x if x else "" for x in lines[1:]]]), r.called, r.notes
