"""Windows' own window for choosing a folder."""
from __future__ import annotations

import ctypes
import uuid
from ctypes import wintypes as w

HR = ctypes.c_long


def _guid(text: str):
    return (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(text).bytes_le)


def _call(it, slot: int, *args, types=()):
    """Calls one of a COM object's own functions, by its place in the list."""
    table = ctypes.cast(it, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    return ctypes.WINFUNCTYPE(HR, ctypes.c_void_p, *types)(table[slot])(it, *args)


def ask_folder(title: str, start: str = "") -> str:
    """The folder that was chosen, or nothing if the window was closed. Waits, so it belongs in a thread."""
    ole, shell, user = ctypes.OleDLL("ole32"), ctypes.OleDLL("shell32"), ctypes.WinDLL("user32")
    ole.CoTaskMemFree.argtypes, ole.CoTaskMemFree.restype = [ctypes.c_void_p], None
    user.GetForegroundWindow.restype = w.HWND
    front = user.GetForegroundWindow()  # the window whose button was pressed
    ole.CoInitializeEx(None, 2)
    box, item, name = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
    try:
        ole.CoCreateInstance(_guid("DC1C5A9C-E88A-4dde-A5A1-60F82A20AEF7"), None, 1, _guid("d57c7288-d4ad-4768-be02-9d969532d960"), ctypes.byref(box))
        _call(box, 9, 0x20 | 0x40 | 0x8, types=[w.DWORD])  # folders only, real ones, and leave the working folder alone
        _call(box, 17, title, types=[w.LPCWSTR])
        if start:
            at = ctypes.c_void_p()
            try:
                shell.SHCreateItemFromParsingName(ctypes.c_wchar_p(start), None, _guid("43826d1e-e718-42ee-bc55-a1e261c37bfe"), ctypes.byref(at))
                _call(box, 12, at, types=[ctypes.c_void_p])
                _call(at, 2)
            except OSError:
                pass  # it isn't there yet
        if _call(box, 3, front, types=[w.HWND]) != 0 or _call(box, 20, ctypes.byref(item), types=[ctypes.c_void_p]) != 0:
            return ""
        _call(item, 5, 0x80058000, ctypes.byref(name), types=[ctypes.c_ulong, ctypes.c_void_p])
        return ctypes.wstring_at(name) if name else ""
    finally:
        ole.CoTaskMemFree(name)
        for it in (item, box):
            if it:
                _call(it, 2)
        ole.CoUninitialize()
