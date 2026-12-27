"""Guarded local settings edits. No saved copies and no following links.

Hold each ancestor against renames while working underneath it. Windows has no
compare-and-replace by destination file ID. Recheck immediately before rename,
check the resulting identity and bytes, and never retry a conflicting edit.
"""
from __future__ import annotations

import os
import re
import threading
import uuid
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path

import win32con as con
import win32file as files
import win32security as security

_MAX = 1024 * 1024
_FLAGS = files.FILE_FLAG_OPEN_REPARSE_POINT | files.FILE_FLAG_BACKUP_SEMANTICS
_LOCK = threading.Lock()
_RESERVED = getattr(os.path, "isreserved", lambda name: Path(name).is_reserved())


class FileError(Exception):
    """A user-facing error. Do not include filenames, contents or system errors."""


@dataclass
class _State:
    data: bytes | None = None
    identity: tuple | None = None
    permissions: object = None


def _info(handle, directory=False):
    info = files.GetFileInformationByHandle(handle)
    attributes = info[0]
    if (files.GetFileType(handle) != files.FILE_TYPE_DISK
            or attributes & (con.FILE_ATTRIBUTE_REPARSE_POINT | con.FILE_ATTRIBUTE_OFFLINE | con.FILE_ATTRIBUTE_ENCRYPTED)
            or bool(attributes & con.FILE_ATTRIBUTE_DIRECTORY) != directory
            or not directory and (info[7] != 1 or info[5] or info[6] > _MAX)):
        raise ValueError
    return info[4], info[8], info[9]  # volume and file id


def _parents(path, stack, create=False):
    if (not isinstance(path, Path) or not path.is_absolute() or not re.fullmatch("[a-zA-Z]:", path.drive)
            or not path.name or files.GetDriveTypeW(path.anchor) != con.DRIVE_FIXED
            or any(part.endswith((".", " ")) or re.search(r'[<>:"|?*\x00-\x1f]', part)
                   or _RESERVED(part) for part in path.parts[1:])):
        raise ValueError
    for folder in reversed(path.parents):
        try:
            h = files.CreateFile(str(folder), 0x80, 3, None, files.OPEN_EXISTING, _FLAGS, None)
        except files.error as e:
            if e.winerror not in (2, 3):
                raise
            if not create:
                return False
            folder.mkdir()
            h = files.CreateFile(str(folder), 0x80, 3, None, files.OPEN_EXISTING, _FLAGS, None)
        stack.callback(h.Close)
        _info(h, directory=True)
    return True


def _rights(sd):
    if sd is None:
        return None
    acl = sd.GetSecurityDescriptorDacl()
    protected = sd.GetSecurityDescriptorControl()[0] & security.SE_DACL_PROTECTED
    # Windows can mark an identical entry inherited on creation in this folder.
    entries = None if acl is None else [acl.GetAce(i) for i in range(acl.GetAceCount())]
    return protected, None if entries is None else [
        (kind, flags & ~security.INHERITED_ACE, fields) for (kind, flags), *fields in entries]


def _expect(state, expected):
    if (state.identity != expected.identity or state.data != expected.data
            or _rights(state.permissions) != _rights(expected.permissions)):
        raise ValueError


def _snapshot(path, *, remove=None):
    """With parents pinned, read and optionally delete this exact open file."""
    try:
        access = files.GENERIC_READ | (con.DELETE if remove else 0)
        h = files.CreateFile(str(path), access, files.FILE_SHARE_READ, None, files.OPEN_EXISTING, _FLAGS, None)
    except files.error as e:
        if e.winerror not in (2, 3) or remove:
            raise
        return _State()
    try:
        identity = _info(h)
        data = files.ReadFile(h, _MAX + 1)[1]
        if len(data) > _MAX:
            raise ValueError
        sd = security.GetSecurityInfo(h, security.SE_FILE_OBJECT, security.DACL_SECURITY_INFORMATION)
        state = _State(data, identity, sd)
        if remove:
            _expect(state, remove)
            files.SetFileInformationByHandle(h, files.FileDispositionInfo, dict(DeleteFile=True))
        return state
    finally:
        h.Close()


def read(path: Path) -> bytes | None:
    try:
        with _LOCK, ExitStack() as stack:
            return _snapshot(path).data if _parents(path, stack) else None
    except Exception:
        raise FileError("I couldn't safely read this local settings file.") from None


def _write(path, before, after, permissions):
    if after is None:
        _snapshot(path, remove=before)
        return _State()
    # The original DACL applies from creation, before the first byte is written.
    attrs = None
    if permissions is not None:
        attrs = security.SECURITY_ATTRIBUTES()
        attrs.SECURITY_DESCRIPTOR = permissions
    temp = path.with_name("." + uuid.uuid4().hex + ".tmp")
    h = files.CreateFile(str(temp), files.GENERIC_WRITE | con.DELETE, 0, attrs, files.CREATE_NEW, _FLAGS, None)
    renamed = False
    try:
        actual = security.GetSecurityInfo(h, security.SE_FILE_OBJECT, security.DACL_SECURITY_INFORMATION)
        if permissions is not None and _rights(permissions) != _rights(actual):
            raise ValueError  # never stage content under a different access policy
        if files.WriteFile(h, after)[1] != len(after):
            raise ValueError
        files.FlushFileBuffers(h)
        result = _State(after, _info(h), actual)
        _expect(_snapshot(path), before)
        files.SetFileInformationByHandle(h, files.FileRenameInfo, dict(
            ReplaceIfExists=before.data is not None, RootDirectory=None, FileName=str(path)))
        renamed = True
        return result
    finally:
        try:
            if not renamed:
                files.SetFileInformationByHandle(h, files.FileDispositionInfo, dict(DeleteFile=True))
        finally:
            h.Close()


def commit(changes: list[tuple[Path, bytes | None, bytes | None]]):
    """None is absence. Check even unchanged entries. Undo only our own exact results."""
    with _LOCK, ExitStack() as stack:
        planned, done = {}, []
        try:
            for path, before, after in changes:
                if path in planned or any(x is not None and (type(x) is not bytes or len(x) > _MAX) for x in (before, after)):
                    raise ValueError
                current = _snapshot(path) if _parents(path, stack) else _State()
                if current.data != before:
                    raise ValueError
                planned[path] = current, after
            for path, (before, after) in planned.items():
                if before.data == after:
                    continue
                if before.data is None:
                    _parents(path, stack, create=True)
                result = _write(path, before, after, before.permissions)
                done.append((path, before, result))
                _expect(_snapshot(path), result)
            for path, (before, after) in planned.items():
                if before.data == after and _parents(path, stack):
                    _expect(_snapshot(path), before)
            for path, _, result in done:
                _expect(_snapshot(path), result)
        except Exception:
            uncertain = False
            for path, before, result in reversed(done):
                try:
                    restored = _write(path, result, before.data, before.permissions)
                    _expect(_snapshot(path), restored)
                except Exception:
                    uncertain = True
            if uncertain:
                raise FileError("A file changed during recovery. Please check the settings before continuing.") from None
            raise FileError("I couldn't apply those changes safely. Please check the files and try again.") from None
