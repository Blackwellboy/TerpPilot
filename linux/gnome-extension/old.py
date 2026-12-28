"""Makes old/, the extension for GNOME 42 to 44, from the one for 45 and later: python3 gnome-extension/old.py
Only the way a file is imported changed in 45. A test makes sure that nobody forgets to run this."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
UUID = "terppilot@onlyterp.github.io"
MARK = "// ---- everything below"
HEAD = """// TerpPilot for GNOME Shell 42 to 44. Made by old.py from the extension for 45 and later: change that one.
/* exported init */
const {Clutter, Gio, GLib, GObject, Meta, Shell} = imports.gi;
const Main = imports.ui.main;
const Keyboard = imports.ui.status.keyboard;
"""


def make() -> dict[str, str]:
    """The files, by name."""
    code = (HERE / UUID / "extension.js").read_text("utf-8")
    about = json.loads((HERE / UUID / "metadata.json").read_text("utf-8"))
    body = code[code.index("\n", code.index(MARK)) + 1:]
    was = "export default class TerpPilotShell extends Extension {"
    if was not in body or "import " in body.split("class Guests")[0].split("IFACE")[0]:
        sys.exit("extension.js looks different now: change old.py, too")
    body = body.replace(was, "class TerpPilotShell {").rstrip() + "\n\nfunction init() {\n    return new TerpPilotShell();\n}\n"
    about["shell-version"] = ["42", "43", "44"]
    return {"extension.js": HEAD + body, "metadata.json": json.dumps(about, indent=2) + "\n"}


if __name__ == "__main__":
    to = HERE / "old" / UUID
    to.mkdir(parents=True, exist_ok=True)
    for name, text in make().items():
        (to / name).write_text(text, "utf-8")
        print(to / name)
