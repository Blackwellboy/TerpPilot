"""Named Forget removes a personal skill's approvals, never the files. Windows, local fixtures only."""
import ctypes
import json
from contextlib import contextmanager
from ctypes import wintypes
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import skills
import pc


@contextmanager
def locked(path):
    """Deny Windows file sharing. Check the lock before using the test."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                       wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    create.restype = wintypes.HANDLE
    handle = create(str(path), 0x80000000, 0, None, 3, 0x80, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        try:
            path.read_bytes()
        except PermissionError:
            pass
        else:
            raise AssertionError("expected a sharing violation")
        yield
    finally:
        kernel.CloseHandle(wintypes.HANDLE(handle))


class SkillForget(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="skill-forget-")
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.host = SimpleNamespace(s=SimpleNamespace(), data=root / "app")
        self.one, self.two = root / "one", root / "two"
        self.project = root / "project"
        self.enterContext(patch.multiple(skills, PLACES=[self.one, self.two], CLAUDE=root / "claude"))
        self.enterContext(patch.object(skills.Skills, "near", return_value=[]))
        self.files = {}
        def put(path, name, grant, **extra):
            path.mkdir(parents=True)
            file = path / "SKILL.md"
            file.write_text(f"---\nname: {name}\n---\nSynthetic example only.\n", "utf-8")
            self.files[file] = file.read_bytes()
            x = skills.Skill(path).read()
            return {str(x.folder): dict(name=name, mark=x.mark, about="", grant=grant, **extra)}
        self.first = self.one / "lamp"
        self.second = self.two / "nested" / "alternate"
        self.both = put(self.first, "lamp-note", "one") | put(self.second, "lamp-note", "two")
        self.keep = (put(self.one / "other", "lamp-notes", "other")
                     | put(self.project / ".claude/skills/lamp", "lamp-note", "project")
                     | put(root / "plugin", "lamp-note", "plugin", plugin="plugin Some: lampnote")
                     | put(root / "two-more" / "lamp", "lamp-note", "prefix")
                     | {str(self.one / "disabled"): {"off": True}})
        self.store = self.host.data / "addons-data" / "skills.json"
        self.store.parent.mkdir(parents=True)
        self.store.write_text(json.dumps(self.both | self.keep), "utf-8")
        self.before = self.store.read_bytes()
        self.new = self.store.with_name("skills.json.new")

    def forget(self, owner):
        step = owner.quick("forget my lamp note skill")
        self.assertEqual((step["do"], step["act"], step["name"]), ("skill", "forget", "lamp-note"))
        return owner.serve(step)

    def check_disk(self):
        self.assertEqual(json.loads(self.store.read_bytes()), self.keep)
        self.assertFalse(self.new.exists())
        fresh = skills.Skills(SimpleNamespace(s=SimpleNamespace(), data=self.host.data))
        self.assertFalse(fresh.known(skills.Skill(self.first)))
        self.assertFalse(fresh.known(skills.Skill(self.second)))
        self.assertEqual(self.files, {f: f.read_bytes() for f in self.files})

    def test_visible_with_partial_save(self):
        self.new.write_bytes(b'{"unfinished":')
        self.forget(skills.Skills(self.host))
        self.check_disk()

    def test_locked_twin_returns(self):
        with locked(self.second / "SKILL.md"):
            owner = skills.Skills(self.host)
            self.assertEqual(len([x for x in owner.there() if x.key == "lampnote"]), 1)
            self.forget(owner)
        self.check_disk()

    def test_interrupted_twin_returns(self):
        path = self.second / "SKILL.md"
        interrupted = path.with_name("SKILL.md.new")
        path.rename(interrupted)
        self.forget(skills.Skills(self.host))
        interrupted.rename(path)
        self.check_disk()

    def test_locked_store_at_start_then_available(self):
        with locked(self.store):
            owner = skills.Skills(self.host)
        self.assertEqual(self.store.read_bytes(), self.before)
        self.forget(owner)
        self.check_disk()

    def test_no_save_from_incomplete_start(self):
        with locked(self.store):
            owner = skills.Skills(self.host)
        with self.assertRaisesRegex(pc.Busy, "skills.json"):
            owner.save(strict=True)
        self.assertEqual(self.store.read_bytes(), self.before)
        self.forget(owner)
        self.check_disk()

    def test_both_twins_vanish_after_lookup(self):
        self.stale_lookup([])

    def test_project_namesake_after_lookup(self):
        self.stale_lookup([self.project])

    def stale_lookup(self, projects):
        owner = skills.Skills(self.host)
        step = owner.quick("forget my lamp note skill")
        twins = [p / "SKILL.md" for p in (self.first, self.second)]
        for f in twins:
            f.rename(f.with_name("SKILL.md.new"))
        owner.looked = 0
        owner.near = lambda: projects
        self.assertEqual([x.key for x in owner.there()], ["lampnotes", "lampnote"] if projects else ["lampnotes"])
        try:
            owner.serve(step)
        except pc.Trouble:
            pass
        self.assertIn(str(self.one / "other"), json.loads(self.store.read_bytes()))
        self.assertIn(str(self.project / ".claude/skills/lamp"), json.loads(self.store.read_bytes()))
        self.assertEqual(self.store.read_bytes(), self.before)
        for f in twins:
            f.with_name("SKILL.md.new").rename(f)
        owner.looked = 0
        self.forget(owner)
        self.check_disk()

    def test_save_blocked_then_addon_reloaded(self):
        owner = skills.Skills(self.host)
        with locked(self.store):
            with self.assertRaisesRegex(pc.Busy, "skills.json"):
                self.forget(owner)
        self.assertEqual(self.store.read_bytes(), self.before)
        self.assertFalse(set(self.both) & owner.yes.keys())
        reloaded = skills.Skills(self.host)
        self.assertFalse(set(self.both) & reloaded.yes.keys())
        self.forget(reloaded)
        self.check_disk()

    def test_locked_remnant_retry(self):
        self.new.write_bytes(b"partial")
        owner = skills.Skills(self.host)
        with locked(self.new):
            with self.assertRaisesRegex(pc.Busy, "skills.json"):
                self.forget(owner)
        self.assertEqual(self.store.read_bytes(), self.before)
        self.assertEqual(self.new.read_bytes(), b"partial")
        self.forget(owner)
        self.check_disk()


if __name__ == "__main__":
    unittest.main(verbosity=2)
