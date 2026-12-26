"""How long a picture took, written beside its seed and size in the file Forge saved. Only the words change: the picture's own
data is copied as it is, never drawn again."""
from __future__ import annotations

import os
import re
import struct
import zlib
from pathlib import Path

from PIL import Image

NAME = "Time taken"
SAID = re.compile(rf",? *{NAME}: ([\d.]+) s\b")


def said(text: str) -> float | None:
    """The time a picture's settings give."""
    m = SAID.search((text or "").rsplit("\n", 1)[-1])
    return float(m[1]) if m else None


def with_time(text: str, seconds: float) -> str:
    return f"{SAID.sub('', text.rstrip())}, {NAME}: {seconds:.1f} s"


def chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


def words(text: str) -> bytes:
    """A PNG's note called "parameters", in the plain kind when its letters allow, as Forge writes it."""
    try:
        return chunk(b"tEXt", b"parameters\0" + text.encode("latin-1", "strict"))
    except UnicodeEncodeError:
        return chunk(b"iTXt", b"parameters\0\0\0\0\0" + text.encode("utf-8"))


def png(raw: bytes, text: str, seconds: float) -> bytes:
    out, at, done = [raw[:8]], 8, False
    while at < len(raw):
        size, kind = struct.unpack(">I", raw[at:at + 4])[0], raw[at + 4:at + 8]
        body = raw[at + 8:at + 8 + size]
        if kind in (b"tEXt", b"iTXt", b"zTXt") and body.split(b"\0", 1)[0] in (b"parameters", NAME.encode()):
            pass  # written again below
        else:
            if kind == b"IDAT" and not done:
                out.append(words(with_time(text, seconds)) if text else chunk(b"tEXt", f"{NAME}\0{seconds:.1f} s".encode()))
                done = True
            out.append(raw[at:at + 12 + size])
        at += 12 + size
    return b"".join(out) if done else raw


def jpeg(raw: bytes, path: Path, text: str, seconds: float) -> bytes:
    with Image.open(path) as im:
        exif = im.getexif()
        exif.get_ifd(0x8769)[0x9286] = b"UNICODE\0" + with_time(text, seconds).encode("utf-16-be")
        note = exif.tobytes()
    note = note if note.startswith(b"Exif\0\0") else b"Exif\0\0" + note
    if len(note) > 65000:
        return raw
    out, at = [raw[:2], b"\xff\xe1" + struct.pack(">H", len(note) + 2) + note], 2
    while raw[at] == 0xFF and raw[at + 1] != 0xDA:
        size = struct.unpack(">H", raw[at + 2:at + 4])[0] + 2
        if not (raw[at + 1] == 0xE1 and raw[at + 4:at + 10] == b"Exif\0\0"):
            out.append(raw[at:at + size])
        at += size
    return b"".join([*out, raw[at:]])


def write(path: Path, text: str, seconds: float) -> bool:
    """True when the file says it now. Other kinds of file are left alone, and the list of jobs remembers for them."""
    raw, st = path.read_bytes(), path.stat()
    new = png(raw, text, seconds) if raw.startswith(b"\x89PNG") else jpeg(raw, path, text, seconds) if raw.startswith(b"\xff\xd8") and text else raw
    if new == raw:
        return False
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_bytes(new)
        with Image.open(tmp) as im:
            im.verify()
        os.utime(tmp, ns=(st.st_atime_ns, st.st_mtime_ns))  # it keeps its place by date
        os.replace(tmp, path)
        return True
    except (OSError, SyntaxError, ValueError):  # another program is reading it: the picture stays as it was
        tmp.unlink(missing_ok=True)
        return False


def of_file(path: Path) -> float | None:
    """For a picture without settings, such as an enlarged one."""
    try:
        with Image.open(path) as im:
            return float(str(im.info.get(NAME, "")).split(" ")[0])
    except (OSError, ValueError, SyntaxError):
        return None
