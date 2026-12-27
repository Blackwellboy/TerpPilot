"""Exercise Windows handle checks and rollback only in disposable scratch folders."""
from here import ROOT, SCRATCH
import _winapi
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import win32api
import win32con
import win32file
import win32security as security

sys.path.insert(0, ROOT)
from agent_connect import link_files as links  # noqa: E402


class Files(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=SCRATCH))).resolve()
        self.a, self.b = self.root / "first", self.root / "second"

    def test_missing_create_edit_noop_and_remove(self):
        path = self.root / "nested" / "settings"
        self.assertIsNone(links.read(path))
        links.commit([(path, None, None)])
        self.assertFalse(path.parent.exists())
        links.commit([(path, None, b"")])
        links.commit([(path, b"", b"data")])
        identity = path.stat().st_ino
        links.commit([(path, b"data", b"data")])
        self.assertEqual(path.stat().st_ino, identity)
        self.assertEqual(links.read(path), b"data")
        links.commit([(path, b"data", None)])
        self.assertIsNone(links.read(path))
        self.assertEqual(list(path.parent.iterdir()), [])

    def test_preflight_checks_unchanged_files_and_duplicate_destinations(self):
        self.b.write_bytes(b"user edit")
        for other in ((self.b, b"expected", b"expected"), (self.a, None, b"other")):
            with self.assertRaises(links.FileError):
                links.commit([(self.a, None, b"new"), other])
            self.assertFalse(self.a.exists())
            self.assertEqual(self.b.read_bytes(), b"user edit")

    def test_size_limits_and_private_errors(self):
        limit = b"x" * (1024 * 1024)
        self.a.write_bytes(limit)
        self.assertEqual(links.read(self.a), limit)
        for operation in (lambda: links.commit([(self.a, limit, limit + b"secret")]),
                          lambda: links.commit([(self.a, b"secret", b"other")])):
            with self.assertRaises(links.FileError) as failure:
                operation()
            self.assertNotIn("secret", str(failure.exception))
        self.a.write_bytes(limit + b"x")
        with self.assertRaises(links.FileError):
            links.read(self.a)

    def test_local_names_only_and_no_hardlinks(self):
        self.a.write_bytes(b"original")
        self.b.hardlink_to(self.a)
        for path in (self.b, self.root, self.root / ".." / "other", Path("relative"),
                     Path(r"\\example.invalid\share\file"), Path(r"\\?\C:\other"),
                     self.root / "NUL.txt", self.root / "file:stream", self.root / "alias."):
            with self.subTest(path=path), self.assertRaises(links.FileError):
                links.read(path)
        with self.assertRaises(links.FileError):
            links.commit([(self.a, b"original", None)])
        self.assertEqual(self.b.read_bytes(), b"original")

    def test_reparse_parent_and_leaf(self):
        self.a.mkdir()
        _winapi.CreateJunction(str(self.a), str(self.b))
        for path in (self.b, self.b / "missing" / "config"):
            with self.assertRaises(links.FileError):
                links.read(path)
            with self.assertRaises(links.FileError):
                links.commit([(path, None, b"value")])
        self.assertFalse(list(self.a.iterdir()))

    def restrict(self):
        token = security.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
        owner = security.GetTokenInformation(token, security.TokenUser)[0]
        dacl = security.ACL()
        dacl.AddAccessAllowedAce(security.ACL_REVISION, 0x1F01FF, owner)
        security.SetNamedSecurityInfo(str(self.a), security.SE_FILE_OBJECT,
                                      security.DACL_SECURITY_INFORMATION | security.PROTECTED_DACL_SECURITY_INFORMATION,
                                      None, None, dacl, None)
        return owner

    def test_private_permissions_survive_replacement(self):
        self.a.write_bytes(b"original")
        owner = self.restrict()
        links.commit([(self.a, b"original", b"replacement")])
        sd = security.GetFileSecurity(str(self.a), security.DACL_SECURITY_INFORMATION)
        self.assertTrue(sd.GetSecurityDescriptorControl()[0] & security.SE_DACL_PROTECTED)
        self.assertEqual(sd.GetSecurityDescriptorDacl().GetAceCount(), 1)
        self.assertEqual(sd.GetSecurityDescriptorDacl().GetAce(0)[2], owner)

    def test_permission_change_during_staging_stops_replacement(self):
        self.a.write_bytes(b"original")
        flush = win32file.FlushFileBuffers

        def race(handle):
            flush(handle)
            self.restrict()

        with patch.object(win32file, "FlushFileBuffers", race), self.assertRaises(links.FileError):
            links.commit([(self.a, b"original", b"replacement")])
        self.assertEqual(self.a.read_bytes(), b"original")
        self.assertEqual(list(self.root.iterdir()), [self.a])

    def test_conflict_after_first_change_restores_prior_bytes_and_deletion(self):
        self.a.write_bytes(b"old")
        deleted = self.root / "deleted"
        deleted.write_bytes(b"keep")
        self.b.write_bytes(b"other")
        write = links._write

        def race(path, *args):
            if path == self.b:
                path.write_bytes(b"their edit")
            return write(path, *args)

        with patch.object(links, "_write", race), self.assertRaises(links.FileError):
            links.commit([(self.a, b"old", b"new"), (deleted, b"keep", None), (self.b, b"other", b"ours")])
        self.assertEqual(self.a.read_bytes(), b"old")
        self.assertEqual(deleted.read_bytes(), b"keep")
        self.assertEqual(self.b.read_bytes(), b"their edit")
        self.assertEqual(set(self.root.iterdir()), {self.a, self.b, deleted})

    def test_new_file_race_cannot_overwrite_and_rolls_back_our_creation(self):
        rename = win32file.SetFileInformationByHandle

        def race(handle, kind, params):
            if kind == win32file.FileRenameInfo and params["FileName"] == str(self.b):
                self.b.write_bytes(b"their new file")
            return rename(handle, kind, params)

        with patch.object(win32file, "SetFileInformationByHandle", race), self.assertRaises(links.FileError):
            links.commit([(self.a, None, b"first"), (self.b, None, b"second")])
        self.assertEqual(list(self.root.iterdir()), [self.b])
        self.assertEqual(self.b.read_bytes(), b"their new file")

    def test_unexpected_move_with_identical_replacement_blocks_rollback(self):
        write = links._write
        moved = self.root / "moved"

        def race(path, *args):
            if path == self.b:
                self.a.rename(moved)
                self.a.write_bytes(b"first")
                raise OSError("private details")
            return write(path, *args)

        with patch.object(links, "_write", race), self.assertRaisesRegex(links.FileError, "check") as failure:
            links.commit([(self.a, None, b"first"), (self.b, None, b"second")])
        self.assertNotIn("private", str(failure.exception))
        self.assertEqual(self.a.read_bytes(), b"first")
        self.assertEqual(moved.read_bytes(), b"first")
        self.assertFalse(self.b.exists())


if __name__ == "__main__":
    unittest.main()
