"""The drives of this PC, and what each one hangs on."""
from __future__ import annotations

import ctypes

import psutil


def bus(drive: str) -> int | None:
    """How a drive is connected, in Windows' own numbers. None for one that isn't a disk at all, such as Google Drive's."""
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.restype, k.CreateFileW.argtypes = ctypes.c_void_p, [ctypes.c_wchar_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p]
    k.DeviceIoControl.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_void_p]
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    h = k.CreateFileW(f"\\\\.\\{drive[:2]}", 0, 3, None, 3, 0, None)
    if h in (None, ctypes.c_void_p(-1).value):
        return None
    try:
        ask, got, n = (ctypes.c_ulong * 3)(0, 0, 0), ctypes.create_string_buffer(1024), ctypes.c_ulong()
        ok = k.DeviceIoControl(h, 0x2D1400, ask, 12, got, 1024, ctypes.byref(n), None)
        return int.from_bytes(got.raw[28:32], "little") if ok else None
    finally:
        k.CloseHandle(h)


def outside(drive: str) -> bool:
    """Whether a drive hangs on a USB cable: slower, and gone when it's unplugged."""
    return bus(drive) in (7, 4)  # USB, FireWire


def disks(sticks: bool = False) -> list[str]:
    """Every real disk, as C:\\. The system's own always counts."""
    kinds = ("fixed", "removable") if sticks else ("fixed",)
    return [d.device for d in psutil.disk_partitions() if any(k in d.opts for k in kinds) and (d.device[:1].upper() == "C" or bus(d.device) is not None)]
