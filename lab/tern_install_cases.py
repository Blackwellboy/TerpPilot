"""A fake Tern CLI and a private pair of plugin and message directories."""
import hashlib
import json
import shutil
import stat
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from agent_connect.adapters import tern
from agent_connect.core import ConnectError


def refused(f):
    try:
        f()
    except ConnectError:
        return True
    return False


def run(check):
    with tempfile.TemporaryDirectory(prefix="tern-install-") as tmp:
        root, box = Path(tmp) / "plugins/terppilot", Path(tmp) / "plugin-data/terppilot"
        box.mkdir(parents=True)
        calls = []

        def cli(argv, **kwargs):
            assert argv[:2] == ["fake-tern", "plugin"]
            calls.append(argv)
            if argv[2] == "remove":
                assert argv[3:] == ["terppilot"]
                shutil.rmtree(root)
            else:
                assert argv[2] == "install" and Path(argv[3]) != tern.PLUGIN
                if root.exists():
                    assert argv[4:] == ["--force"]
                    shutil.rmtree(root)
                else:
                    assert len(argv) == 4
                shutil.copytree(argv[3], root)
            return SimpleNamespace(returncode=0)

        with (patch.object(tern, "program", return_value="fake-tern"),
              patch.object(tern, "plugin", return_value=str(root)),
              patch.object(tern, "folder", return_value=str(box)),
              patch.object(tern.procs, "pids", return_value={5}),
              patch.object(tern.subprocess, "run", side_effect=cli)):
            ad = tern.TernAdapter()
            disconnect = lambda: tern.change(remove=True)
            tern.change()
            first = tern.connection()
            check("fresh plugin installed with a connection", len(first) == 32 and ad.connected() and len(calls) == 1)
            tern.change()
            check("an unchanged plugin is left running", tern.connection() == first and len(calls) == 1)

            def publish(link):
                pane = dict(pane=9, pid=41, state="idle", title="Login", command="claude")
                card = dict(v=2, window="1-7", at=time.time(), agents=[pane], connection=link)
                (box / "1-7.json").write_text(json.dumps(card), encoding="utf-8")

            publish(first)
            before = ad.list()[0]
            with patch.object(tern.mailbox, "hand_over", return_value={"status": "accepted"}) as hand:
                ad.send(before, "Hello")
                check("the installed bridge owns the request", hand.call_args.args[2]["connection"] == first)
                check("Stop precedes any mailbox write", refused(lambda: ad.send(before, "No", cancelled=lambda: True))
                      and hand.call_count == 1)
                with patch.object(tern.subprocess, "run", return_value=SimpleNamespace(returncode=0)):
                    check("a no-op remove is no success", refused(disconnect) and tern.connection() == first)
                disconnect()
                check("a fresh card cannot outlive disconnect", not ad.connected() and refused(ad.list)
                      and refused(lambda: ad.send(before, "No")) and hand.call_count == 1)
                tern.change()
                second = tern.connection()
                check("reinstall cannot inherit the previous window", second and first != second and refused(ad.list))
                publish(second)
                check("even the same pane cannot inherit an earlier approval",
                      refused(lambda: ad.send(before, "No")) and hand.call_count == 1)
                after = ad.list()[0]
                ad.send(after, "Again")
                check("a current request names the new connection", hand.call_count == 2
                      and hand.call_args.args[2]["connection"] == second)
                pending = hand.call_args.kwargs["cancelled"]
                check("still connected during handoff", not pending())
                disconnect()
                check("disconnect cancels an uncollected request", pending())

            # A small stand-in for the old Luau rather than shipping a second executable bridge.
            old = (b'name = "TerpPilot"\nversion = "1.0.0"\n', b"-- Original plugin\n")
            root.mkdir()
            manifest, source = root / "plugin.toml", root / "window.luau"
            manifest.write_bytes(old[0])
            source.write_bytes(old[1])
            hashes = tuple(hashlib.sha256(data).hexdigest() for data in old)
            with patch.object(tern, "_LEGACY", hashes):
                with patch.object(tern.subprocess, "run", return_value=SimpleNamespace(returncode=0)):
                    check("old files left behind are no upgrade", refused(tern.change) and not ad.connected())
                prior = len(calls)
                source.write_bytes(old[1] + b"-- My edit\n")
                check("no replacement or removal of an edited older bridge",
                      refused(tern.change) and refused(disconnect) and len(calls) == prior)
                source.write_bytes(old[1])
                stage = tern.stage

                def edit_during_install(*args):
                    stage(*args)
                    source.write_bytes(b"-- Changed meanwhile\n")

                with patch.object(tern, "stage", edit_during_install):
                    check("recheck ownership just before force",
                          refused(tern.change) and len(calls) == prior and source.read_bytes() == b"-- Changed meanwhile\n")
                source.write_bytes(old[1])
                tern.change()
                check("only an exact original can be upgraded", ad.connected() and calls[-1][-1] == "--force")

            def preserved(label):
                prior = len(calls)
                snapshot = {p.name: p.read_bytes() for p in root.iterdir()}
                check(label, not ad.connected() and refused(tern.change) and refused(disconnect)
                      and len(calls) == prior and snapshot == {p.name: p.read_bytes() for p in root.iterdir()})

            original = source.read_bytes()
            lstat = Path.lstat
            for redirected in (root.parent, root, source):
                def reparse(path):
                    if path == redirected:
                        return SimpleNamespace(st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)
                    return lstat(path)

                with patch.object(Path, "lstat", reparse):
                    preserved("a link or junction stays: " + redirected.name)
            source.write_bytes(original + b"-- keep this edit\n")
            preserved("the right display name cannot authorize replacing an edited script")
            source.write_bytes(original)
            extra = root / "notes.txt"
            extra.write_bytes(b"Keep me")
            preserved("even an extra file in an otherwise exact plugin stays")
            extra.unlink()
            manifest.write_bytes(b'# name = "TerpPilot"\nname = "Mine"\n')
            preserved("a matching name in a comment is not ownership")
            manifest.unlink()
            preserved("a partial installation is left for inspection")
            shutil.rmtree(root)
            link = root.with_suffix(".path")
            link.write_bytes(b"my plugin")
            prior = len(calls)
            check("a Tern path plugin cannot be overwritten or declared removed",
                  refused(tern.change) and refused(disconnect) and not ad.connected()
                  and len(calls) == prior and link.read_bytes() == b"my plugin")
