"""What is written in each language, where it goes, and what must not happen. A pretend editor and a pretend clipboard; on Windows the real clipboard as well, on one
that is not the user's. Python is read by Python itself, JavaScript by node and Bash by bash where they are there; the other languages are compared with a table."""
import ast
import ctypes
import itertools
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load, own_clipboard

if sys.platform == "win32":
    own_clipboard()
a, host = load(__file__)
real, m = a.real, a.module
names, render, board = m.names, m.render, m.clipboard
bad, count = [], itertools.count(1)
done = 0


def ok(what, good, more=""):
    global done
    done += 1
    if not good:
        bad.append(what)
        print("FAIL", what, more)


def same(what, got, want):
    ok(what, got == want, f"\n--- got\n{got}\n--- want\n{want}")


def fails(what, says, do):
    try:
        got = do()
    except RuntimeError as e:
        ok(what, says in str(e), str(e))
    else:
        ok(what, False, f"it gave {got!r}")


def part(name, before=[0, 0]):
    print("PASS" if len(bad) == before[0] else "FAIL", name, f"({done - before[1]})")
    before[:] = len(bad), done


write = lambda lang, act, unit=None, deep=0, **step: render.write(dict(step, act=act), lang, unit, deep)
code = lambda *x, **y: write(*x, **y)[0]
notes = lambda *x, **y: " / ".join(write(*x, **y)[2])
STRICT = ["path", dict(name="strict", default=True)]

# ---- names ------------------------------------------------------------------------
for said, lang, kind, want in (("parse config", "python", "fn", "parse_config"), ("parse config", "javascript", "fn", "parseConfig"), ("parse config", "csharp", "fn", "ParseConfig"), ("parse config", "powershell", "fn", "Parse-Config"),
                               ("parse config", "go", "fn", "parseConfig"), ("parse config", "rust", "fn", "parse_config"), ("parse config", "java", "fn", "parseConfig"), ("parse config", "bash", "fn", "parse_config"), ("main menu", "css", "type", "main-menu"),
                               ("user account", "python", "type", "UserAccount"), ("parseConfig", "python", "fn", "parse_config"), ("HTTPServer", "python", "fn", "http_server"), ("class", "python", "var", "class_"), ("class", "java", "var", "class_"), ("type", "go", "var", "type_"), ("order", "sql", "var", "order_"),
                               ("order", "python", "var", "order"), ("2 factor", "python", "var", "two_factor"), ("user u r l", "javascript", "var", "userUrl"), ("h t t p server", "python", "type", "HttpServer"), ("user two", "python", "var", "user_2"), ("x one", "java", "var", "x1"), ("version two point one", "python", "var", "version_2_1"), ("version two point one", "java", "var", "version2_1"), ("version two point one", "sql", "var", "version_2_1"), ("twenty one items", "python", "var", "_21_items"), ("image URLs", "python", "var", "image_urls"), ("dunder init", "python", "fn", "__init__"), ("Größe", "python", "var", "größe"), ("Größe", "c", "var", "grosse"), ("user's name", "javascript", "var", "usersName"), ("path", "bash", "var", "path"),
                               ("a; rm -rf /", "bash", "fn", "a_rm_rf"), ("x\nimport os", "python", "fn", "x_import_os"), ("true", "python", "type", "True_"), ("args", "powershell", "var", "args_")):
    same(f"{said} in {lang}", names.name(said, lang, kind), want)
for said, lang, want in (("user id", "python", "user_id"), ("user dot first name", "javascript", "user.firstName"), ("user.name", "csharp", "user.Name"), ("user id", "powershell", "$userId"), ("self dot name", "javascript", "this.name"), ("cfgItems", "python", "cfgItems"), ("MAX_SIZE", "go", "MAX_SIZE"),
                         ("items[0]", "python", "items[0]"), (5, "java", "5"), ("none", "go", "nil")):
    same(f"{said} there already in {lang}", names.thing(said, lang), want)
for said in ("", "...", "\u202e", "red orange yellow green blue purple black white grey", None):
    fails(f"no name: {said!r}", "name", lambda: names.name(said or "", "c"))
for said, want in (("Python", "python"), ("java script", "javascript"), ("C sharp", "csharp"), ("c++", "cpp"), ("TS", "typescript"), ("power shell", "powershell"), ("golang", "go"), ("cobol", None), (None, None)):
    same(f"language {said}", names.language(said), want)
part("names")

# ---- values, types and conditions -------------------------------------------------
for value, lang, want in ((True, "python", "True"), ("true", "javascript", "true"), ("False", "powershell", "$false"), (None, "csharp", "null"), ("null", "cpp", "nullptr"), ("five", "go", "5"), ("30", "java", "30"), (1.5, "python", "1.5"), ("utf-8", "python", '"utf-8"'), ("007", "python", '"007"'),
                          ("empty list", "javascript", "[]"), ("empty string", "rust", '""'), ('a"b\\', "java", '"a\\"b\\\\"'), ("$(rm x) `y`", "bash", '"\\$(rm x) \\`y\\`"'), ("$(x) `y", "powershell", '"`$(x) ``y"'), ("it's", "sql", "'it''s'"), ("a\u202eb\nc", "python", '"ab c"')):
    same(f"value {value!r} in {lang}", names.literal(value, lang), want)
fails("a list that is not empty is no default", "only write", lambda: names.literal([1], "python"))
for said, lang, want in (("list of strings", "python", "list[str]"), ("list of numbers", "java", "List<Integer>"), ("optional int", "rust", "Option<i32>"), ("user or none", "typescript", "User | null"), ("a dictionary", "go", "map[string]any"), ("list of user profiles", "csharp", "List<UserProfile>"), ("dict[str, int]", "python", "dict[str, int]"), ("list of strings", "c", "const char **"), ("nothing", "java", "void")):
    same(f"type {said} in {lang}", names.type_(said, lang), want)
for said, lang, want in (("count is greater than five", "python", "count > 5"), ("user is not none", "python", "user is not None"), ("user is none", "rust", "user.is_none()"), ("status equals 'active' and not done", "javascript", "status === 'active' && !done"), ("x > 5 && y", "java", "x > 5 && y"), ("a or b", "powershell", "$a -or $b"),
                         ("count is at least 3", "powershell", "$count -ge 3"), ("count is less than 5", "bash", '[[ "$count" -lt 5 ]]'), ("name is none", "bash", '[[ -z "$name" ]]'), ("age is at most 18 and name is not none", "sql", "age <= 18 AND name IS NOT NULL"), (None, "python", "condition"), ("first\nsecond", "python", "first_second")):
    same(f"condition {said} in {lang}", names.condition(said, lang), want)
for word, want in (("users", "user"), ("categories", "category"), ("boxes", "box"), ("matches", "match"), ("children", "child"), ("data", "row"), ("status", "item"), ("user names", "user name"), ("addresses", "address")):
    same(f"one of {word}", names.singular(word), want)
part("values, types and conditions")

# ---- the sentences from the task, in every language ----------------------------------
same("python function", code("python", "function", name="parse config", args=STRICT, returns="dict"), "def parse_config(path, strict=True) -> dict:\n    raise NotImplementedError")
same("python types when said", code("python", "function", name="load", args=[dict(name="path", type="string"), "mode", dict(name="strict", default=True)], returns="list of users"), "def load(path: str, mode, strict: bool = True) -> list[User]:\n    raise NotImplementedError")
same("python class", code("python", "class", name="user", fields=["name", "email"]), "class User:\n    def __init__(self, name, email):\n        self.name = name\n        self.email = email")
same("python for", code("python", "for", over="items"), "for item in items:\n    pass")
same("python import", code("python", "import", what="path", **{"from": "pathlib"}), "from pathlib import Path")
same("python import as", code("python", "import", what="numpy", **{"as": "np"}), "import numpy as np")
same("python test", code("python", "test", name="parse config"), "def test_parse_config():\n    raise NotImplementedError")
same("python debug", code("python", "print", value="user id"), 'print("user_id:", user_id)')
same("python todo", code("python", "comment", text="fix the timeout", todo=True), "# TODO: fix the timeout")
same("todo only once", code("python", "comment", text="todo: fix it", todo=True), "# TODO: fix it")
same("ts arrow", code("typescript", "arrow", name="fetch user", args=["id"], **{"async": True}), "const fetchUser = async (id: unknown): Promise<void> => {\n  // TODO: write this\n};")
same("js arrow", code("javascript", "arrow", name="fetch user", args=["id"], **{"async": True}), "const fetchUser = async (id) => {\n  // TODO: write this\n};")
same("js switch", code("javascript", "switch", on="status", cases=["active"]), 'switch (status) {\n  case "active":\n    // TODO: write this\n    break;\n  default:\n    // TODO: write this\n    break;\n}')
same("js try", code("javascript", "try"), "try {\n  // TODO: write this\n} catch (error) {\n  throw error;\n}")
GOLD1 = dict(
    typescript="function parseConfig(path: string, strict: boolean = true): Record<string, unknown> {\n  throw new Error(\"not written yet\");\n}",
    csharp="public static Dictionary<string, object> ParseConfig(string path, bool strict = true) {\n    throw new NotImplementedException();\n}",
    go="func parseConfig(path string, strict bool) map[string]any {\n\tpanic(\"not written yet\")\n}",
    rust="fn parse_config(path: &str, strict: bool) -> HashMap<String, String> {\n    todo!()\n}",
    java="public static Map<String, Object> parseConfig(String path, boolean strict) {\n    throw new UnsupportedOperationException(\"not written yet\");\n}",
    c="void *parse_config(const char *path, bool strict) {\n    // TODO: write this\n    return 0;\n}",
    cpp="std::map<std::string, std::string> parse_config(const std::string &path, bool strict = true) {\n    // TODO: write this\n    return {};\n}",
    powershell="function Parse-Config {\n    param(\n        $path,\n        [bool]$strict = $true\n    )\n    throw \"not written yet\"\n}",
    bash='parse_config() {\n    local path="$1"\n    local strict="${2:-true}"\n    echo "not written yet" >&2\n    return 1\n}')
for lang, want in GOLD1.items():
    same(f"function in {lang}", code(lang, "function", name="parse config", args=STRICT, returns="dict"), want)
GOLD2 = dict(
    typescript="class User {\n  name: string;\n  email: string;\n\n  constructor(name: string, email: string) {\n    this.name = name;\n    this.email = email;\n  }\n}",
    csharp='public class User {\n    public string Name { get; set; } = "";\n    public string Email { get; set; } = "";\n}', go="type User struct {\n\tName  string\n\tEmail string\n}", rust="#[derive(Debug, Clone)]\npub struct User {\n    pub name: String,\n    pub email: String,\n}",
    java="public class User {\n    private String name;\n    private String email;\n\n    public User(String name, String email) {\n        this.name = name;\n        this.email = email;\n    }\n}",
    c="typedef struct {\n    const char *name;\n    const char *email;\n} User;", cpp="class User {\npublic:\n    std::string name;\n    std::string email;\n};", powershell="class User {\n    $Name\n    $Email\n}")
for lang, want in GOLD2.items():
    same(f"class in {lang}", code(lang, "class", name="user", fields="name and email"), want)
GOLD3 = dict(csharp="foreach (var item in items) {", go="for _, item := range items {", rust="for item in &items {", java="for (var item : items) {", cpp="for (const auto &item : items) {", c="for (size_t i = 0; i < items_count; i++) {", powershell="foreach ($item in $items) {", bash='for item in "${items[@]}"; do', javascript="for (const item of items) {")
for lang, want in GOLD3.items():
    same(f"loop in {lang}", code(lang, "for", over="items").split("\n")[0], want)
GOLD4 = dict(csharp="for (int i = 0; i < 10; i++) {", go="for i := 0; i < 10; i++ {", rust="for i in 0..10 {", python="for i in range(10):", powershell="for ($i = 0; $i -lt 10; $i++) {", bash="for ((i = 0; i < 10; i++)); do", javascript="for (let i = 0; i < 10; i++) {")
for lang, want in GOLD4.items():
    same(f"counting in {lang}", code(lang, "for", count=10).split("\n")[0], want)
GOLD5 = dict(javascript='console.log("userId:", userId);', csharp='Console.WriteLine("userId: " + userId);', go='fmt.Printf("userId: %+v\\n", userId)', rust="dbg!(&user_id);", java='System.out.println("userId: " + userId);', c='printf("user_id: %d\\n", user_id);', cpp="std::cerr << \"user_id: \" << user_id << '\\n';", powershell='Write-Host "userId: $($userId)"', bash='echo "user_id: $user_id" >&2')
for lang, want in GOLD5.items():
    same(f"debug line in {lang}", code(lang, "print", value="user id"), want)
GOLD6 = dict(csharp="using System.IO;", java="import java.util.List;", go='import "fmt"', rust="use std::path::Path;", c="#include <stdio.h>", cpp="#include <vector>", powershell="Import-Module Pester")
for (lang, want), step in zip(GOLD6.items(), (dict(what="System.IO"), {"what": "List", "from": "java.util"}, dict(what="fmt"), {"what": "Path", "from": "std::path"}, dict(what="stdio"), dict(what="vector"), dict(what="Pester"))):
    same(f"import in {lang}", code(lang, "import", **step), want)
same("js import", code("javascript", "import", what=["usestate", "useEffect"], **{"from": "react"}), 'import { useState, useEffect } from "react";')
same("js import of one", code("javascript", "import", what="express"), 'import express from "express";')
GOLD7 = dict(csharp="[Fact]\npublic void ParseConfigWorks() {\n    throw new NotImplementedException();\n}", go='func TestParseConfig(t *testing.T) {\n\tt.Fatal("this test is not written yet")\n}', rust="#[test]\nfn parse_config_works() {\n    todo!()\n}", powershell='Describe "Parse-Config" {\n    It "works" {\n        throw "this test is not written yet"\n    }\n}')
for lang, want in GOLD7.items():
    same(f"test in {lang}", code(lang, "test", name="parse config"), want)
same("go method", code("go", "method", name="get name", of="user", returns="string").split("\n")[0], "func (u *User) getName() string {")
same("powershell method", write("powershell", "method", name="get name", returns="string")[:2], ('[string] GetName() {\n    throw "not written yet"\n}', "GetName"))
same("go try", code("go", "try"), "if err != nil {\n\treturn err\n}")
same("html list", code("html", "element", tag="ul", count=2), "<ul>\n  <li></li>\n  <li></li>\n</ul>")
same("html is text", code("html", "element", tag="p", text="<script>x</script>", id="main text"), '<p id="main-text">&lt;script&gt;x&lt;/script&gt;</p>')
ok("html page", code("html", "page", title="A <b>").count("A &lt;b&gt;") == 2)
ok("html form", 'type="email"' in code("html", "form", fields=["name", "email"]))
same("css rule", code("css", "rule", name="main menu", props={"background color": "red"}), ".main-menu {\n  background-color: red;\n}")
same("sql", code("sql", "select", what="name and email", where="age is at least 18", limit=5, **{"from": "users"}), "SELECT name, email\nFROM users\nWHERE age >= 18\nLIMIT 5;")
same("sql table", code("sql", "table", name="users", fields=["id", "name", dict(name="active", default=False)]), "CREATE TABLE users (\n    id INTEGER PRIMARY KEY,\n    name VARCHAR(255),\n    active BOOLEAN DEFAULT FALSE\n);")
part("golden tables")

# ---- read by the languages themselves ---------------------------------------------
HARD = ["class", dict(name="default", default='"; import os #'), dict(name="list", default=[]), dict(name="n", default="five")]
ALL = [dict(act="function", name="parse config", args=STRICT, returns="dict"), dict(act="function", name="import", args=HARD), {"act": "function", "name": "load", "async": True, "args": {"path": None, "retries": 3}}, dict(act="function", name="add", args="a and b", body="return a + b"), dict(act="class", name="user", fields=["name", "email", dict(name="age", default=3)]),
       dict(act="class", name="admin", extends="user", fields=["level"]), dict(act="class", name="empty"), dict(act="for", over="user names"), dict(act="for", over="user.items", index=True), dict(act="for", count=10), dict(act="for", count="n", item="k"), dict(act="while", cond="count is less than five and user is not none"),
       {"act": "if", "cond": "not done", "else": True}, dict(act="if"), dict(act="try"), dict(act="try", error="value error", **{"finally": True}), dict(act="switch", on="status", cases=["active", 2, "it's \"x\""]), dict(act="switch", on="status"), dict(act="test", name="parse config"), dict(act="test", name='a"); evil("'), {"act": "import", "what": "path", "from": "pathlib"},
       dict(act="import", what="json"), dict(act="arrow", name="fetch user", args=["id"]), {"act": "arrow", "name": "fetch user", "args": ["id"], "async": True}, dict(act="print", value="user id"), dict(act="print", text='say "$x" {a} \\'), dict(act="docstring"), dict(act="docstring", text='ends with """ and \\', args=["path"], returns="a dict"),
       dict(act="comment", text="fix it */ \\", todo=True), dict(act="comment", text="word " * 60), dict(act="enum", name="color", values=["red", "dark blue"]), dict(act="main"), dict(act="method", name="get name", args=["self", "class"], returns="string")]


def python(text):
    ast.parse(text)


def program(name):
    """The real one, or nothing. On Windows the bash of the system is only the door to a Linux that may not be there."""
    path = shutil.which(name)
    return None if not path or sys.platform == "win32" and any(x in path.casefold() for x in ("system32", "windowsapps")) else path


def works(*command, **more):
    """It is there, and it runs as well."""
    try:
        return command[0] and not subprocess.run(command, **quiet, **more).returncode
    except (OSError, subprocess.TimeoutExpired):
        return False


quiet = dict(capture_output=True, timeout=60, creationflags=0x08000000 if sys.platform == "win32" else 0)
place = Path(tempfile.mkdtemp(prefix="terppilot-snippets-"))
node, bash = program("node"), program("bash")
node, bash = works(node, "--version") and node, works(bash, "-n", input=b"x=1\n") and bash


def javascript(text):
    f = place / f"{next(count)}.mjs"
    f.write_text(text, "utf-8")
    r = subprocess.run([node, "--check", str(f)], **quiet)
    if r.returncode:
        raise SyntaxError(r.stderr.decode("utf-8", "replace")[:600])


def shell(text):
    r = subprocess.run([bash, "-n"], input=text.encode(), **quiet)
    if r.returncode:
        raise SyntaxError(r.stderr.decode("utf-8", "replace")[:600])


for lang, reads, there in (("python", python, True), ("javascript", javascript, node), ("bash", shell, bash)):
    if not there:
        print(f"note: no {lang} on this PC to read with, so only the tables were compared")
        continue
    together = []
    for step in ALL:
        if step["act"] not in render.CAN[lang]:
            continue
        for unit, deep in ((None, 0), ("\t", 2)):
            if step is ALL[3] and lang == "bash":
                continue
            text = render.write(step, lang, unit, deep)[0]
            if deep:                            # as it stands in the file: the cursor's line is that far in already
                text = "\n".join(x[deep:] if x.startswith(unit * deep) else x for x in text.split("\n"))
            text = "class X {\n" + text + "\n}" if step["act"] == "method" and lang == "javascript" else text
            if lang == "javascript" and step["act"] != "import":
                text = "{\n" + text + "\n}"
            if lang == "python":
                try:
                    reads(text)
                    ok("read", True)
                except SyntaxError as e:
                    ok(f"{lang} {step}", False, f"{e}\n{text}")
            else:
                together.append((step, text))
    if together:                                # starting a program for each takes long on Windows
        try:
            reads("\n".join(t for s, t in together if s["act"] != "import") + "\n")
            for s, t in together:
                s["act"] == "import" and reads(t)
            ok("read", True)
        except SyntaxError as e:
            ok(f"{lang} as a whole", False, str(e))
shutil.rmtree(place, True)
every = 0
for lang in names.SPOKEN:                       # nothing breaks anywhere, and brackets and quotes are as many as they should be
    for step in ALL + [dict(act="interface", name="user", fields=["name"]), dict(act="page"), dict(act="form", fields="name and email"), dict(act="table", name="users", fields="id and name"), {"act": "select", "from": "users"}, dict(act="rule", name="a"), dict(act="media", width=600)]:
        if step["act"] in render.CAN[lang] and not (lang == "c" and step == ALL[6]) and not (lang == "go" and step["act"] == "method"):
            text, every = code(lang, **step), every + 1
            if step["act"] not in ("comment", "docstring", "print", "test", "switch") and step is not ALL[1]:
                ok(f"{lang} brackets {step}", all(text.count(x) == text.count(y) for x, y in ("()", "[]", "{}")), text)
            ok(f"{lang} clean {step}", not any(x != x.rstrip() for x in text.split("\n")) and "\r" not in text, text)
ok("all of it was tried", every > 230, every)
part("read by the languages themselves")

# ---- honest about what a language does not have -------------------------------------
fails("bash has no classes", "Bash has no class", lambda: code("bash", "class", name="x"))
fails("css has no function", "CSS has no function", lambda: code("css", "function", name="x"))
fails("c has no try", "C has no try", lambda: code("c", "try"))
fails("nothing like that", "cannot write", lambda: code("python", "poem"))
fails("a method in Go needs its struct", "which struct", lambda: code("go", "method", name="x"))
fails("twice the same", "twice", lambda: code("python", "function", name="x", args=["user id", "userId"]))
fails("too many", "more than 20", lambda: code("python", "function", name="x", args=[f"a{i}" for i in range(21)]))
fails("args of nonsense", "needs a name", lambda: code("python", "function", name="x", args=[5]))
fails("no name", "called", lambda: code("python", "function"))
fails("no such import", "cannot make an import", lambda: code("python", "import", what='os"; x'))
fails("no such module", "no such names", lambda: code("python", "import", what="a-b"))
fails("css stays in its rule", "cannot have that value", lambda: code("css", "rule", name="a", props={"color": "red; } body { x: y"}))
fails("no such element", "no element", lambda: code("html", "element", tag="p onload=x"))
fails("a loop over nothing", "goes over", lambda: code("python", "for"))
ok("no default values", "has no default values, so strict has none" in notes("go", "function", name="x", args=STRICT))
ok("a guess is said", "guessed the type of path" in notes("java", "function", name="x", args=STRICT) and not notes("java", "function", name="x", args=[dict(name="path", type="string")]))
ok("order is said", "path comes first" in notes("python", "function", name="x", args=STRICT[::-1]) and "(path, strict=True)" in code("python", "function", name="x", args=STRICT[::-1]))
ok("no shared list", "items=None" in code("python", "function", name="x", args=[dict(name="items", default=[])]) and "share" in notes("python", "function", name="x", args=[dict(name="items", default=[])]))
ok("a reserved word is said", "underscore" in notes("python", "function", name="import"))
ok("no async in Go", "no async" in notes("go", "function", name="x", **{"async": True}))
same("tabs and depth", code("python", "if", "\t", 1, cond="a", body="b()\n\nc()"), "if a" ":\n\t\tb()\n\n\t\tc()")
for lang in ("java",):                       # there a backslash and a u is a letter also in a comment, and 000a ends the line
    for act, more in (("comment", {}), ("docstring", dict(returns="x \\u000a y"))):
        ok(f"{lang} {act} stays one", "\\u" not in code(lang, act, text="look in c:\\users \\u000a evil();", **more), code(lang, act, text="look in c:\\users", **more))
part("honest about what does not go")

for said, want in (("x is greater than or equal to y", "x >= y"), ("x is less than or equal to ten and y is 2", "x <= 10 and y == 2"), ("x is between 1 and 5", "1 <= x <= 5"), ("x is not between 1 and 5 or done", "not 1 <= x <= 5 or done"), ("the list is empty", "not list"),
                   ("the list is not empty", "list"), ("x in names", "x in names"), ("x is not in names", "x not in names"), ("name contains part", "part in name"), ("name starts with prefix", "name.startswith(prefix)"), ("not x is 5", "not (x == 5)"), ("is active and has items", "is_active and has_items"), ("logged in", "logged_in")):
    same(f"condition: {said}", names.condition(said, "python"), want)
for lang, said, want in (("javascript", "x is between 1 and 5", "(x >= 1 && x <= 5)"), ("javascript", "the list is empty", "list.length === 0"), ("sql", "x is between 1 and 5", "x BETWEEN 1 AND 5"), ("java", "names does not contain x", "!names.contains(x)"), ("bash", "x is at least 5", '[[ "$x" -ge 5 ]]'),
                         ("go", "the list is empty", "len(list) == 0"), ("powershell", "x is not between 1 and 5", "($x -lt 1 -or $x -gt 5)")):
    same(f"condition in {lang}: {said}", names.condition(said, lang), want)
for lang, said in (("python", "x is 5 or 6"), ("python", "x is either a or b"), ("python", "password matches pattern"), ("python", "x is even"), ("python", "is between 1"), ("bash", "name contains part"), ("c", "the list is empty")):
    fails(f"a condition nobody can be sure of: {said} in {lang}", "", lambda: names.condition(said, lang))


# ---- a pretend editor and a pretend clipboard ----------------------------------------
class Board:
    now, seen, log, lost, late, TAKES = "what he copied", None, [], False, False, 20

    def __init__(self, text, window=None):
        self.text = text
        assert window == 7

    def press(self, how):
        how()

    def __enter__(self):
        self.was, Board.now = Board.now, self.text
        Board.log.append("lent")
        return self

    def __exit__(self, *_):
        Board.now = self.was
        Board.log.append("back")


m.clipboard = SimpleNamespace(Lent=Board)
real.wait = .3


class Lost(Board):
    lost = True


class Editor:
    """Says what is in it and takes a paste after a moment. deaf: it takes it and shows nothing, as VS Code can. dead: it takes nothing."""

    def __init__(self, title="main.py - shop - Visual Studio Code", box="main.py, Editor Group 1", bar=(), app="Code.exe", deaf=False, dead=False, tabs=(), late=0, **more):
        self.title, self.app, self.file, self.deaf, self.dead, self.late, self.pasted, self.at, self.reads = title, app, "", deaf, dead, late, [], dict(window_id=7), 0
        self.box, self.bar, self.tabs = box, list(bar), tabs
        self.__dict__.update(more)

    @property
    def rows(self):
        return {1: dict(role="Edit", label=self.box, value="" if self.deaf else self.file, focused=True), **{i: dict(role="Button", label=x, value="") for i, x in enumerate(self.bar, 2)}, **{i: dict(role="TabItem", label=x, selected=on, value="") for i, (x, on) in enumerate(self.tabs, 50)}}

    def cursor(self):
        return self.rows[1]

    text = property(lambda self: "" if self.deaf else self.file)

    def read(self):
        self.reads += 1
        if self.late and self.pasted:
            self.late -= 1
            if not self.late:
                self.file += self.pasted[-1]
        return self


def act(step, window):
    host.steps.append(step)
    assert step == {"do": "key", "keys": "ctrl+v"}, step
    window.pasted.append(Board.now)
    if not window.dead and not window.late:
        window.file += Board.now


host.terppilot.act = act
do = lambda window, act_, **step: a.serve(dict(step, do="snippets", act=act_), window)
e = Editor(bar=["Ln 12, Col 5", "Spaces: 4", "Python"])
same("it says what it wrote", do(e, "function", name="parse config", args=STRICT, returns="dict"), "Wrote the function parse_config in Python.")
same("inside a class it goes on where the cursor is", e.file, "def parse_config(path, strict=True) -> dict:\n        raise NotImplementedError")
ok("his clipboard is back", Board.now == "what he copied" and Board.log == ["lent", "back"])
ok("nothing was asked", not host.asked)
m.clipboard = SimpleNamespace(Lent=Lost)
ok("he hears that his copy is gone", "copied before" in do(Editor(), "try"))
m.clipboard = SimpleNamespace(Lent=type("Slow", (Board,), dict(late=True)))
ok("an editor that has taken nothing yet", "has not taken it yet" in do(Editor(dead=True), "try"))
m.clipboard = SimpleNamespace(Lent=Board)
e = Editor(late=2)
ok("it waits for a slow editor", do(e, "try").startswith("Wrote a try block") and Board.now == "what he copied")
for e in (Editor(deaf=True), Editor(dead=True)):
    ok("it does not claim what it cannot see", "does not let me read it back" in do(e, "for", over="items") and Board.now == "what he copied")
e = Editor()
e.file = "for item in items:\n    pass"
e.dead = True
ok("the same code from before is no proof", "Have a look" in do(e, "for", over="items"))
for title, want in (("● app.ts - shop - Visual Studio Code", "typescript"), ("shop – Main.java", "java"), ("next.js – main.py", "python"), ("main.py - next.js - Visual Studio Code", "python"), ("*C:\\work\\a b\\run.ps1 - Notepad++", "powershell"), ("types.d.ts - x", "typescript"), ("README.md - next.js - Code", None), ("shop - Microsoft Visual Studio", None),
                    ("v1.2 - main.go", "go"), ("deploy.sh (Working Tree) - x", "bash"), ("a\u202e.py", "python"), ("", None), ("style.css", "css")):
    same(f"title {title!r}", real.by_title(title)[0], want)
fails("no language known", "cannot see which language", lambda: do(Editor(title="shop - Microsoft Visual Studio"), "try"))
fails("a file of another kind", "do not know which language README.md is", lambda: do(Editor(title="README.md - x"), "try"))
fails("a language nobody taught it", "cannot write cobol", lambda: do(Editor(), "try", lang="cobol"))
ok("the open tab says it", "in C#" in do(Editor(title="shop - Microsoft Visual Studio", tabs=[("a.py", False), ("Program.cs*", True)]), "try"))
ok("the bar says it", "in Rust" in do(Editor(title="Untitled-1 - Visual Studio Code", bar=["Rust", "Ln 1, Col 1"]), "try"))
ok("he says it", "in Go" in do(Editor(), "try", lang="golang"))
e = Editor(title="a.go", bar=["Ln 3, Col 9", "Tab Size: 4"])
do(e, "if", cond="ok")
same("two tabs in", e.file, "if ok {\n\t\t\t// TODO: write this\n\t\t}")
e = Editor(bar=["Ln 3, Col 18", "Spaces: 4"])
do(e, "if", cond="ok")
same("behind text there is no indentation", e.file, "if ok:\n    pass")
e = Editor(bar=["Ln 3, Col 1", "Spaces: 2"])
do(e, "if", cond="ok", indent=1)
same("the file's own width, and he says how deep", e.file, "if ok:\n    pass")
fails("indent of nonsense", "from 0 to 20", lambda: do(Editor(), "try", indent="a lot"))
e = Editor(title="a.py", box="Terminal 1")
e.cursor = None                                 # a normal window cannot say it by itself, so all of it is looked through
fails("the cursor is found in any window", "in a terminal", lambda: do(e, "try"))
part("into the editor")

# ---- never where it runs, never into another box -------------------------------------
Board.log.clear()
for what, w in (("a console", Editor(app="WindowsTerminal.exe", term=SimpleNamespace(before="C:\\>"))), ("PuTTY", Editor(app="putty.exe")), ("cmd", Editor(app="cmd.exe")), ("the terminal of VS Code", Editor(box="Terminal 1, powershell")), ("its debug console", Editor(box="Debug Console"))):
    for step in (dict(act_="for", over="items"), dict(act_="put", name="x")):
        real.saved = {"x": "echo hi"}
        fails(what, "in a terminal", lambda: do(w, **step))
    ok(f"nothing went to {what}", not w.pasted and not Board.log)
real.saved = {}
for box in ("Chat Input", "Search: Type Search Term", "Find", "Message (Ctrl+Enter to commit on \"main\")", "Source Control Input"):
    fails(box, "not in the file", lambda: do(Editor(box=box), "try"))
ok("a file may be called search.py", do(Editor(title="search.py - x", box="search.py, Editor Group 1"), "try").startswith("Wrote"))
ok("and terminal.py too", do(Editor(title="terminal.py - x", box="terminal.py, Editor Group 1"), "try").startswith("Wrote"))
fails("no window", "no window", lambda: do(None, "try"))
e = Editor()
read, e.read = e.read, lambda: (setattr(e, "box", "Terminal 1, bash"), e)[1]
fails("he clicked into the terminal meanwhile", "in a terminal", lambda: do(e, "try"))
ok("and nothing was written there", not e.pasted)


def breaks(step, window):
    raise RuntimeError("the window does not take shortcuts right now")


host.terppilot.act = breaks
fails("what TerpPilot says comes through", "does not take shortcuts", lambda: do(Editor(), "try"))
ok("his clipboard is back also then", Board.now == "what he copied")
host.terppilot.act = act

# what is marked would be gone, so he is asked
for bar in ("Ln 12, Col 5 (20 selected)", "Sel : 20"):
    e, host.asked[:], host.yes = Editor(bar=[bar]), [], False
    ok("no leaves it", do(e, "for", over="items") == "Left as it was." and not e.pasted and host.asked == ["Replace the 20 selected characters with a loop over items in Python"], host.asked)
    host.yes = True
    ok("yes replaces it", do(e, "for", over="items").startswith("Wrote") and len(e.pasted) == 1)
e = Editor(bar=["Ln 12, Col 5 (20 selected)"])
approve, host.approve = host.approve, lambda *x: e.bar.__setitem__(0, "Ln 1, Col 1 (900 selected)") or True
fails("another selection by then", "selection changed", lambda: do(e, "try"))
ok("so nothing was written", not e.pasted)
host.approve = approve
ok("nothing selected needs no question", not host.asked.clear() and do(Editor(bar=["Sel : 0"]), "try") and not host.asked)
for bar, says in (("Sel : 1,234 | 2", "1,234"), ("12 lines, 340 characters selected", "340"), ("Zeile 12, Spalte 5 (20 ausgewählt)", "20"), ("340 chars, 12 line breaks", "340"), ("20 of 300 characters", "20"), ("2 selections (40 characters selected)", "40")):
    e, host.yes = Editor(bar=["x (0 selected).py", bar]), False
    host.asked.clear()
    ok(f"marked, as other editors say it: {bar}", do(e, "try") == "Left as it was." and not e.pasted and host.asked == [f"Replace the {says} selected characters with a try block in Python"], host.asked)
host.yes = True
for what, change in (("as many marked, but others", lambda: e.bar.__setitem__(0, "Ln 90, Col 5 (20 selected)")), ("another file by then", lambda: setattr(e, "title", "other.py - shop - Visual Studio Code"))):
    e = Editor(bar=["Ln 12, Col 5 (20 selected)"])
    host.approve = lambda *x: change() or True
    fails(what, "so I wrote nothing", lambda: do(e, "try"))
    ok(f"{what}: nothing was written", not e.pasted)
host.approve = approve
e = Editor()
read, e.read = e.read, lambda: (setattr(e, "title", "app.js - shop - Visual Studio Code"), e)[1]
fails("he went to another file meanwhile", "so I wrote nothing", lambda: do(e, "try"))
ok("no Python in that JavaScript", not e.pasted)
e = Editor()
read = e.read
e.read = lambda: (setattr(e, "title", "\u25cf main.py - shop - Visual Studio Code"), read())[1]
ok("the mark of a changed file is no other file", do(e, "try").startswith("Wrote"))
for app in ("Hyper.exe", "Tabby.exe", "kitty.exe", "warp.exe", "ConEmu64.exe", "MobaXterm.exe"):
    fails(app, "in a terminal", lambda: do(Editor(app=app, title="vim main.py"), "try"))
for role in ("TreeItem", "Button", "TabItem", "CheckBox"):
    e = Editor(box="main.py")
    e.cursor = lambda: dict(role=role, label="main.py", focused=True)
    fails(f"the cursor is on a {role}", "not in the file", lambda: do(e, "try"))
# nobody can say where the cursor is: beside a terminal he is asked, because there it would run
for label, role, asks in (("Terminal 1, bash", "Edit", True), ("Terminal", "Button", True)):        # the second does not say where its terminal is, and there each line would run
    e, host.yes = Editor(tabs=()), False
    host.asked.clear()
    e.cursor = None
    e.__class__ = type("Mute", (Editor,), dict(rows=property(lambda self: {1: dict(role="Edit", label="main.py", value=self.file), 2: dict(role=role, label=label, value="")})))
    said = do(e, "try")
    ok(f"no cursor to be seen, and a {role} called {label}", bool(host.asked) == asks == (not e.pasted) and (not asks or said == "Left as it was." and "terminal" in host.asked[0]), (said, host.asked))
e, host.yes = Editor(), False
host.asked.clear()
e.cursor, e.__class__ = None, type("Mute", (Editor,), dict(rows=property(lambda self: {1: dict(role="Edit", label="main.py", value=self.file)})))
ok("one line does not run by itself, so it needs no question", do(e, "comment", text="fix it", todo=True) and e.pasted and not host.asked, host.asked)
e, host.yes = Editor(), False
host.asked.clear()
e.cursor = lambda: None
ok("a page that has the cursor nowhere", do(e, "try") == "Left as it was." and not e.pasted and len(host.asked) == 1)
host.yes = True
ok("and with a yes", do(e, "try").startswith("Wrote"))
host.asked.clear()
part("never where it would run or be lost")

# ---- his own snippets ------------------------------------------------------------------
host.yes, host.asked[:] = False, []
fails("no text, no snippet", "need the text", lambda: do(None, "save", name="header"))
fails("no name", "short name", lambda: do(None, "save", text="x"))
fails("no passwords", "password manager", lambda: do(None, "save", name="my api key", text="x"))
for key in ("gh" + "p_" + "a1B2" * 9, "s" + "k-" + "a1B2" * 9, "-----BEGIN " + "RSA PRIVATE KEY-----"):
    fails("no key inside either", "password manager", lambda: do(None, "save", name="deploy", text=f"x = '{key}'"))
fails("too long", "20,000", lambda: do(None, "save", name="x", text="x" * 20_001))
same("none yet", do(None, "list"), "No snippets are saved yet.")
same("saved", do(None, "save", name="File  Header", text="# Grüße 👋\r\n\tif x" ":\u202e\n\n        y"), "Saved as file header, 4 lines.")
same("as it was said", json.loads(real.file.read_text("utf-8")), {"file header": "# Grüße 👋\n\tif x" ":\n\n        y"})
ok("no need to ask for the same", "already" in do(None, "save", name="file header", text="# Grüße 👋\n\tif x" ":\n\n        y") and not host.asked)
ok("another text asks", do(None, "save", name="file header", text="new") == "Left as it was." and "Replace the snippet file header" in host.asked[0] and "cannot be brought back" in host.asked[0])
do(None, "save", name="footer", text="bye")
same("list", do(None, "list"), "2 snippets: file header, footer.".replace("file header, footer", "file header, footer" if "file header" < "footer" else "footer, file header"))
ok("the planner knows them", "footer" in a.around())
e = Editor(title="notes.txt - Notepad", bar=["Ln 1, Col 5"])
same("put, also in a file of any kind", do(e, "put", name="header"), "Wrote the snippet file header.")
same("indented like the line it goes to", e.file, "# Grüße 👋\n    \tif x" ":\n\n            y")
fails("unknown", "no snippet called nope", lambda: do(Editor(), "put", name="nope"))
fails("more than one", "more than one", lambda: do(Editor(), "put", name="er"))
host.asked.clear()
ok("no keeps it", do(None, "drop", name="footer") == "Still there." and "footer" in real.saved and "cannot be brought back" in host.asked[0])
host.yes = True
ok("yes deletes it", do(None, "drop", name="footer") == "Deleted the snippet footer." and json.loads(real.file.read_text("utf-8")).keys() == {"file header"})
ok("replaced after a yes", do(None, "save", name="file header", text="new").startswith("Saved") and real.saved["file header"] == "new")
again = type(real)(real.host)
ok("still there after a restart", again.saved == {"file header": "new"} and not again.broken)
for damage in ('{"half', "[1]", '{"a": 5}'):
    real.file.write_text(damage, "utf-8")
    again = type(real)(real.host)
    for do_ in ("save", "list", "drop"):
        fails(f"damaged {damage}", "damaged", lambda: again.serve(dict(act=do_, name="a", text="b"), None))
    ok("a damaged file is left alone", real.file.read_text("utf-8") == damage)
part("his own snippets")

# ---- what is certain without a model -----------------------------------------------------
real.saved = {"file header": "x"}
py, js, cs = Editor(), Editor(title="app.js - x"), Editor(title="Program.cs - x")
TAKEN = {
    "new function parse config with path and strict default true returning a dict": dict(act="function", name="parse config", args=["path", dict(name="strict", default="true")], returns="dict"), "new function load": dict(act="function", name="load", args=[]), "add a new function called save user with id": dict(act="function", name="save user", args=["id"]),
    "write a function called parse config": dict(act="function", name="parse config", args=[]), "new function total with items and retries defaults to five": dict(act="function", name="total", args=["items", dict(name="retries", default="five")]),
    "async function fetch user taking id": {"act": "function", "name": "fetch user", "args": ["id"], "async": True}, "make a new async function load returning a list of strings": {"act": "function", "name": "load", "args": [], "async": True, "returns": "list of strings"},
    "make a class user with name and email": dict(act="class", name="user", fields=["name", "email"]), "class shopping cart with items": dict(act="class", name="shopping cart", fields=["items"]), "for loop over items": dict(act="for", over="items"), "add a for loop over the user names": dict(act="for", over="user names"), "for each loop through rows": dict(act="for", over="rows"),
    "try catch": dict(act="try"), "add a try except block": dict(act="try"), "try catch finally": {"act": "try", "finally": True}, "switch statement on status": dict(act="switch", on="status"), "print debug line for user id": dict(act="print", value="user id"), "add a debug print for total": dict(act="print", value="total"),
    "todo comment fix the timeout": dict(act="comment", text="fix the timeout", todo=True), "add a to do comment that says fix the timeout": dict(act="comment", text="fix the timeout", todo=True), "import path from pathlib": {"act": "import", "what": "Path", "from": "pathlib"}, "import default dict from collections": {"act": "import", "what": "defaultdict", "from": "collections"},
    "insert my snippet file header": dict(act="put", name="file header")}
import reflex
for said, want in TAKEN.items():
    got = a.quick(reflex.plain(said), py)
    same(f"quick: {said}", got, want and dict(want, do="snippets", more=True))
    if got:
        do(Editor(), **{**{k: v for k, v in got.items() if k not in ("do", "act")}, "act_": got["act"]})
    ok(f"not without a code file: {said}", not a.quick(reflex.plain(said), None) and (said.startswith("insert my") or not a.quick(reflex.plain(said), Editor(title="Shopping - Notepad"))))
    ok(f"not into a terminal or a chat: {said}", not a.quick(reflex.plain(said), Editor(box="Terminal 1")) and not a.quick(reflex.plain(said), Editor(box="Chat Input")) and not a.quick(reflex.plain(said), Editor(title="main.py - Chrome", url="https://github.com")))
ok("arrow in JavaScript", a.quick("async arrow function fetch user taking id", js) == {"do": "snippets", "act": "arrow", "name": "fetch user", "args": ["id"], "async": True, "more": True})
ok("no arrow in C#", a.quick("new arrow function fetch user", cs) is None)
for said in ("which snippets do i have", "list my snippets", "show me my code snippets", "what snippets are saved"):
    same(f"quick: {said}", a.quick(said, None), dict(do="snippets", act="list"))
LEFT = """new function parse config with path strict and mode|new function that parses the config|make the function faster|make this function async|explain this function|add a function to parse the config|what does this function do|go to function parse config|rename this function to load|delete the function load
new function parse config with user id and path|class diagram|make a class|open the class user|cancel my yoga class with anna and bob|make a class user that extends admin with name|what is a for loop|loop over the songs|for loop over items and print them|play it in a loop|try again|try catch does not work|remove the try catch|what does try catch do
switch on the light|switch on dark mode|switch on status|switch to discord|print this page|print line for line what it says|print two copies|todo buy milk|add milk to my to do list|comment nice video|add a comment|reply to this comment with thanks|import my bookmarks from chrome|import tax from china|import path from somewhere|import the photos from my phone
insert my snippet unknown|delete my snippets|snippets|copy that|paste that|class trip with anna and bob|the class party with alice|class action with lawyers|make class notes with pictures|create the class schedule with rooms|add the class photo with teachers|new class starts with maths|make class dinner with friends and family|print line for line|print line for grandma|switch case on the desk|switch block on monday
function named after him|new function parse underscore config|for loop over range ten|write hello world|add a test for parse config|run the tests|commit this|new branch parse config|new file parse config|save this as a snippet called header|docstring|open the function list|call the function load""".replace("\n", "|").split("|")
for said in LEFT:
    same(f"left alone: {said}", a.quick(reflex.plain(said), py), None)
slow = 0
for said in [*TAKEN, *LEFT, "new function " + "very " * 40, "new function a with " + "b and " * 35 + "that", "make a class " + "x " * 60 + "with"]:
    best = 9
    for _ in range(3):
        t = time.perf_counter()
        a.quick(said, py)
        best = min(best, time.perf_counter() - t)
    slow = max(slow, best)
ok("quick is quick", slow < .002, f"{1000 * slow:.2f} ms")
ok("told", a.told(dict(act="function", name="parse config")) == "Wrote code: function parse config" and a.told(dict(act="list")))
part(f"quick, {len(TAKEN) + 5} taken and {len(LEFT)} left alone")


# ---- the clipboard itself: first a Windows made of Python, then the real one -------------
class Windows:
    """Memory and clipboard as Windows does it, as far as clipboard.py uses them."""

    def __init__(self):
        self.mem, self.on, self.open, self.ids, self.names, self.busy = {}, [], False, itertools.count(1000), {}, 0
        self.mine, self.reader, self.windows, self.proc, self.pids = 0, 0, itertools.count(5), {}, {7: 70, 8: 80}

    def RegisterClipboardFormatW(self, name):
        return self.names.setdefault(name, 0xC000 + len(self.names))

    def CreateWindowExW(self, *_):
        return next(self.windows) + 100

    def DestroyWindow(self, me):
        self.proc.pop(me, None)
        self.mine = self.mine if self.mine != me else 0
        return 1

    def SetWindowLongPtrW(self, me, _, proc):
        self.proc[me] = ctypes.cast(proc, board.PROC)
        return 1

    def GetWindowThreadProcessId(self, window, at):
        at._obj.value = self.pids.get(window, 0)

    PeekMessageW = lambda self, *_: 0
    GetClipboardOwner = lambda self: self.mine
    GetOpenClipboardWindow = lambda self: self.reader
    IsClipboardFormatAvailable = lambda self, kind: kind in dict(self.on)

    def OpenClipboard(self, me):
        self.busy -= 1
        self.open, self.me = self.busy < 0, me
        return self.open

    def taken(self, by=0):
        """Somebody pastes: the text, for which Windows asks its owner when it was only promised."""
        self.reader, self.open = by, True
        if dict(self.on).get(13, 0) is None:
            self.on = [x for x in self.on if x[0] != 13]
            self.proc[self.mine](self.mine, 0x305, 13, 0)
        self.open = False
        return self.mem[dict(self.on)[13]].raw.decode("utf-16-le").rstrip("\0") if 13 in dict(self.on) else ""

    def CloseClipboard(self):
        self.open = False

    def EmptyClipboard(self):
        assert self.open
        self.on, self.mine = [], self.me

    def EnumClipboardFormats(self, after):
        kinds = [0] + [x for x, _ in self.on] + [0]
        return kinds[kinds.index(after) + 1]

    def GetClipboardData(self, kind):
        return dict(self.on)[kind]

    def SetClipboardData(self, kind, h):
        assert self.open
        self.on.append((kind, h))
        return h

    def GlobalAlloc(self, _, n):
        h = next(self.ids)
        self.mem[h] = ctypes.create_string_buffer(n)
        return h

    def GlobalLock(self, h):
        return ctypes.addressof(self.mem[h])

    def GlobalSize(self, h):
        return len(self.mem[h])

    GlobalUnlock = GlobalFree = lambda self, h: 1

    def put(self, *them):
        self.on, self.mine = [], 0
        for kind, raw in them:
            h = self.GlobalAlloc(2, len(raw))
            ctypes.memmove(self.GlobalLock(h), raw, len(raw))
            self.on.append((kind, h))

    all = property(lambda self: [(kind, self.mem[h].raw if h in self.mem else h) for kind, h in self.on])


was = board.u, board.k, board.SHY, board.OLE, board.MARKS, board.FILE
w = board.u = board.k = Windows()
board.SHY, board.OLE = w.RegisterClipboardFormatW("Exclude"), {w.RegisterClipboardFormatW("DataObject")}
uni = lambda x: x.encode("utf-16-le") + b"\0\0"
for had in ([(13, uni("Grüße 👋\r\nx"))], [(8, b"picture" * 1000)], [], [(board.SHY, b"\0\0\0\0"), (13, uni("hunter2"))], [(15, b"files"), (49161, b"more")]):
    w.put(*had)
    with board.Lent("def a():\n    pass"):
        w.taken()
        ok("the code is on it, and no history keeps it", w.all == [(board.SHY, bytes(4)), (13, uni("def a():\r\n    pass"))])
    same("all of it is back", w.all, had)
NO = w.RegisterClipboardFormatW("CanIncludeInClipboardHistory")
board.MARKS, board.FILE = {NO}, w.RegisterClipboardFormatW("FileContents")
w.put((13, uni("hunter2")))
w.on.insert(0, (NO, 0))                         # said without any data behind it
with board.Lent("code"):
    pass
same("a password stays out of the history", w.all, [(NO, bytes(4)), (13, uni("hunter2"))])
for had in ([(49300, 0)], [(w.names["DataObject"], 0)], [(board.FILE, 0), (49301, 1)]):
    w.on, w.mem[1] = had, ctypes.create_string_buffer(b"a mail")
    fails("what another program would have to give is not taken", "could not give back", lambda: board.Lent("x").__enter__())
    same("so it is still there", w.on, had)
w.put((13, uni("mine")))
with board.Lent("code") as lent:
    w.busy = 80                                 # for longer than one try
same("held for longer, and back all the same", (w.all, lent.lost), ([(13, uni("mine"))], False))
with board.Lent("code") as lent:
    w.busy = 10 ** 6
ok("not back, and it knows", lent.lost)
w.busy = 0
w.put((13, uni("old")))
with board.Lent("code"):
    w.put((13, uni("he copied this meanwhile")))
same("what he copied meanwhile stays", w.all, [(13, uni("he copied this meanwhile"))])
Lent, TAKES = board.Lent, board.Lent.TAKES


def until(what, good):
    end = time.monotonic() + 5
    while not good() and time.monotonic() < end:
        time.sleep(.01)
    ok(what, good(), w.all)


now = lambda: w.all == [(13, uni("mine"))]
for by in (7, 0, 90):                           # the editor, one that does not say who it is, and a window nobody knows
    w.put((13, uni("mine")))
    with board.Lent("code", 7) as lent:
        lent.press(lambda: None)
    ok("an editor that is busy does not get his old copy", lent.late and not now())
    fails("and nothing else in between", "has not taken the last piece", lambda: board.Lent("more", 7).__enter__())
    same("it takes the code seconds later", w.taken(by), "code")
    until("and then his copy is back", now)
    Lent.owing.thread.join(5)
with board.Lent("code", 7) as lent:
    lent.press(lambda: None)
    w.taken(7)
ok("taken at once, so it is back at once", now() and not lent.late)
with board.Lent("code", 7) as lent:
    lent.press(lambda: None)
    w.taken(8)                                  # a program that notes down what is copied
ok("somebody else took it, which says nothing about the editor", lent.late and lent.blind and w.taken(7) == "code")
board.close()
ok("TerpPilot ends, and it is back", now())
with board.Lent("code", 7) as lent:
    w.taken(0)
    lent.press(lambda: None)
ok("taken before the keys were pressed", lent.late and lent.blind)
board.close()
Lent.TAKES = .1
with board.Lent("code", 7) as lent:
    lent.press(lambda: None)
until("an editor that never takes it", now)
Lent.TAKES = TAKES
with board.Lent("code", 7) as lent:
    lent.press(lambda: None)
w.put((13, uni("he copied this meanwhile")))
until("he copies something while it waits", lent.given.is_set)
same("and that stays", w.all, [(13, uni("he copied this meanwhile"))])
w.put((13, uni("mine")))
try:
    with board.Lent("code", 7) as lent:
        lent.press(lambda: fails.nothing)
except AttributeError:
    ok("stopped in the middle, when the keys may be on their way", lent.late)
board.close()


def no():
    raise RuntimeError("no such key")


def unpressed():
    with board.Lent("code", 7) as lent:
        lent.press(no)


fails("no key was pressed", "no such key", unpressed)
ok("so his copy is back at once", now())
Lent.SECRET = .3
w.put((NO, bytes(4)), (13, uni("hunter2")))
with board.Lent("code", 7) as lent:
    pass
same("a password is back", w.all, [(NO, bytes(4)), (13, uni("hunter2"))])
until("and not for ever: its password manager may have looked just then", lambda: not w.on)
w.put((NO, bytes(4)), (13, uni("hunter2")))
with board.Lent("code", 7) as lent:
    lent.press(lambda: None)
    w.open, w.me = True, 0
    w.EmptyClipboard()                          # the password manager takes it off itself
    w.open = False
    lent.seen = True
same("a password that was taken off stays off", w.all, [])
w.put((NO, bytes(4)), (13, uni("hunter2")))
with board.Lent("code", 7) as lent:
    pass
w.put((13, uni("mine")))
lent.thread.join(5)
ok("what he copied after the password stays", now())
w.put((13, uni("x")))
w.busy = 3
with board.Lent("code"):
    pass
same("another program held it for a moment", w.all, [(13, uni("x"))])
w.busy = 10 ** 6
fails("somebody holds it for good", "holding the clipboard", lambda: board.Lent("x").__enter__())
w.busy = 0
w.on = [(14, 99)]
fails("what cannot be given back is not taken", "could not give back", lambda: board.Lent("x").__enter__())
same("and is still there", w.on, [(14, 99)])
w.put((8, b"xx" * 100))
most, board.MOST = board.MOST, 100
fails("too big to keep", "too big", lambda: board.Lent("x").__enter__())
ok("and is still there too", len(w.on) == 1 and not w.open)
board.MOST = most
board.u, board.k, board.SHY, board.OLE, board.MARKS, board.FILE = was


def windows():
    """For real, on a clipboard of our own."""
    with board.Held():
        assert board.fill([(board.TEXT, uni("Grüße 👋"))])
    with board.Lent("def a():\n    pass"):
        with board.Held():
            now = dict(board.everything())
        assert now[board.TEXT].startswith(uni("def a():\r\n    pass")) and board.SHY in now, now
    def back():
        with board.Held():
            now = dict(board.everything())
        assert now[board.TEXT].startswith(uni("Grüße 👋")) and board.SHY not in now, now
    back()
    with board.Lent("slow") as lent:            # the editor comes for it after we have stopped looking
        lent.press(lambda: None)
    assert lent.late and board.u.GetClipboardOwner()
    time.sleep(.3)
    with board.Held():
        assert dict(board.everything())[board.TEXT].startswith(uni("slow"))
    assert lent.given.wait(5) and lent.taken and not lent.lost
    back()


if sys.platform == "win32":
    for turn in range(5):                       # another test may copy something at the same moment
        try:
            windows()
            ok("the real clipboard", True)
            break
        except (AssertionError, RuntimeError) as e:
            if turn == 4:
                ok("the real clipboard", False, repr(e))
            time.sleep(1)
else:
    print("note: not on Windows, so the real clipboard was not tried")
part("the clipboard")
m.clipboard = board

print(f"{done - len(bad)} of {done} checks passed")
sys.exit(1 if bad else 0)
