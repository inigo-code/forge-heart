"""Keeps a key on this PC, locked by Windows to this person's account. It is never sent back to any screen or written to a log."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from pathlib import Path


class _Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_char))]


def _windows(what: str, raw: bytes) -> bytes:
    into, out = _Blob(len(raw), ctypes.cast(ctypes.create_string_buffer(raw, len(raw)), ctypes.POINTER(ctypes.c_char))), _Blob()
    if not getattr(ctypes.windll.crypt32, what)(ctypes.byref(into), None, None, None, None, 0x1, ctypes.byref(out)):
        raise OSError("Windows couldn't open or lock the key")
    try:
        return ctypes.string_at(out.data, out.size)
    finally:
        ctypes.windll.kernel32.LocalFree(out.data)


class Vault:
    def __init__(self, path: Path):
        self.path = path

    def read(self) -> str:
        try:
            return _windows("CryptUnprotectData", self.path.read_bytes()).decode()
        except (OSError, ValueError):
            return ""

    def write(self, key: str) -> None:
        if not key:
            return self.path.unlink(missing_ok=True)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_bytes(_windows("CryptProtectData", key.encode()))

    @property
    def filled(self) -> bool:
        return bool(self.read())
