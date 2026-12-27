"""Focused OMP registry and hand-off checks. Run inside omp_test's synthetic process fixture."""
import json
import tempfile
from pathlib import Path
from unittest.mock import patch


def run(O, tools, home, card, A, B, check, refused):
    # Nothing is written to the outer fixture's fake OMP installation.
    with tempfile.TemporaryDirectory(dir=home) as root, patch.object(O, "agent_dir", return_value=root), \
            patch.object(tools, "agent_dir", return_value=root), patch.object(tools, "program", return_value="omp"):
        box = Path(root, "terppilot")
        box.mkdir()
        extension = Path(root, "extensions", "terppilot.ts")
        install = lambda **kw: tools.change("python", [r"C:\test\terppilot.py", "mcp"], **kw)
        ad = O.OmpAdapter()
        config = Path(root, "mcp.json")
        for text in ('{"mcpServers": {}, "mcpServers": {}}',
                     '{"mcpServers":{"terppilot":{"type":"stdio","command":"other","args":["/other/terppilot.py","mcp"]}}}'):
            config.write_text(text, encoding="utf-8")
            check("a conflicting configuration is not ours", refused(install) and refused(lambda: install(remove=True))
                  and not extension.exists() and config.read_text("utf-8") == text)
        config.unlink()
        install()
        link = ad.connection()
        install()
        check("an unchanged installation keeps its connection", link and link == ad.connection())

        def put(**change):
            row = dict(v=1, id=A, pid=71, began=1000, title="Fix the login bug", state="working",
                       cwd=r"C:\work\Atlas", file="", changed=1234, target="a" * 32, connection=ad.connection())
            row.update(change)
            (box / f"{A}.71.json").write_text(json.dumps(row), encoding="utf-8")

        put()
        approved, = ad.list()
        send = lambda: ad.send(approved, "check the build")
        with patch.object(O.mailbox, "hand_over") as hand:
            other = box / f"{B}.72.json"
            other.write_text("{half", encoding="utf-8")
            check("another unreadable card blocks a unique match", ad.list().partial and refused(send) and not hand.called)
            other.unlink()
            check("the registry recovers on its next read", not ad.list().partial)
            for key, new in (("title", "Renamed"), ("cwd", r"C:\work\Other"), ("file", "another.jsonl"),
                             ("target", "b" * 32), ("connection", "c" * 32)):
                put(**{key: new})
                check("same process, changed " + key, refused(send) and not hand.called)
            put(state="idle")
            check("a Stop cannot start idle work", refused(lambda: ad.send(dict(approved, _targeted_stop=True), "stop")) and not hand.called)
            put(changed=5678)
            check("a Stop cannot interrupt the next job", refused(lambda: ad.send(dict(approved, _targeted_stop=True), "stop")) and not hand.called)
            put()
            r = ad.send(approved, "hello", sender="TerpPilot", note="for him")
            m = hand.call_args.args[2]
            check("the receipt identifies a single message without copying a project name",
                  r["id"] in m["text"] and O.strip_frame(m["text"]) == "hello" and "Atlas" not in str(m))

        def revoke():
            if any(box.glob("*.msg")):
                install(remove=True)
            return False

        error = refused(lambda: ad.send(approved, "cancel before pickup", cancelled=revoke))
        check("disconnect takes back a waiting message", "Stopped" in error and not list(box.glob("*.msg")))
        with patch.object(O.mailbox, "hand_over") as hand:
            check("a loaded extension cannot outlive permission", not ad.list() and refused(send) and not hand.called)
            install()
            put()
            check("a new connection does not inherit approval", link != ad.connection() and refused(send) and not hand.called)
            ad.send(ad.list()[0], "fresh")
            check("a new selection works", hand.call_count == 1)
        original = extension.read_bytes()
        extension.write_bytes(original + b"// user's changes\n")
        check("an edited extension is neither trusted nor replaced nor removed",
              not ad.connected() and refused(install) and refused(lambda: install(remove=True))
              and extension.read_bytes() == original + b"// user's changes\n")
