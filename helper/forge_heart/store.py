"""Settings, paired phones and pairing codes. Everything lives in helper/data."""
from __future__ import annotations

import contextlib
import errno
import hashlib
import hmac
import json
import logging
import os
import secrets
import sys
import threading
import time
from pathlib import Path

from .forges import is_forge, usual

# The packed app is replaced as a whole by a newer one, so what it keeps lives elsewhere.
HOME = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Forge Heart" if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent / "data"
DATA = Path(os.environ.get("FORGE_HEART_DATA") or HOME)
DEFAULTS = {
    "forge_dir": "",  # found by itself, or typed on the pairing page
    "forge_port": 7860,
    "port": 7870,
    "host": "0.0.0.0",  # 127.0.0.1 keeps it to this PC
    "keep_awake_while_working": True,
}


FULL = 500_000_000  # with less than this left on a drive, Windows itself starts to struggle
WRITING = threading.Lock()  # one save at a time: two threads saving the same file would trip over its .tmp


def write_json(path: Path, value) -> None:
    with WRITING:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        try:
            tmp.write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(tmp, path)
        except OSError:
            with contextlib.suppress(OSError):
                tmp.unlink(missing_ok=True)
            raise


def no_room(e: BaseException) -> bool:
    """Whether this went wrong because the drive is full."""
    return isinstance(e, OSError) and (e.errno == errno.ENOSPC or getattr(e, "winerror", None) in (39, 112))


def try_json(path: Path, value) -> bool:
    """For what is also held in memory: a save that doesn't work now is made later, and nothing stops because of it."""
    try:
        write_json(path, value)
        return True
    except OSError as e:
        logging.getLogger("forge_heart").warning("%s couldn't be saved: %s", path.name, type(e).__name__)
        return False


def read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


class Store:
    CODE_LIFE = 600
    MAX_TRIES = 8

    def __init__(self, data: Path = DATA):
        self.data = data
        data.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.settings = {**DEFAULTS, **read_json(data / "settings.json", {})}
        if not self.settings["forge_dir"] or not is_forge(self.forge_dir):
            here = usual()
            if len(here) == 1:  # with several, its owner says which
                self.settings["forge_dir"] = str(here[0])
        write_json(data / "settings.json", self.settings)
        self.devices: list[dict] = read_json(data / "devices.json", [])
        self.seen: dict[str, float] = {}
        self.via: dict[str, str] = {}  # the way each phone came last: "home", or "away" for Tailscale
        self._code = ""
        self._code_until = 0.0
        self._tries = 0
        self._tickets: dict[str, tuple[float, str]] = {}
        self._cookies: dict[str, str] = {}

    @property
    def forge_dir(self) -> Path:
        return Path(self.settings["forge_dir"])

    def set(self, name: str, value) -> None:
        self.settings[name] = value
        write_json(self.data / "settings.json", self.settings)

    # Pairing: a short code shown only on the PC, swapped once for a long token.
    def pairing_code(self) -> str:
        with self.lock:
            if not self._code or time.time() > self._code_until or self._tries >= self.MAX_TRIES:
                self._code = f"{secrets.randbelow(10**8):08d}"
                self._code_until = time.time() + self.CODE_LIFE
                self._tries = 0
            return self._code

    def pair(self, code: str, name: str) -> str | None:
        with self.lock:
            if not self._code or time.time() > self._code_until or self._tries >= self.MAX_TRIES:
                return None
            self._tries += 1
            if not hmac.compare_digest("".join(filter(str.isdigit, code)).encode(), self._code.encode()):
                return None
            self._code = ""
            token = secrets.token_urlsafe(32)
            self.devices.append({
                "id": secrets.token_hex(4),
                "name": (name or "Phone")[:60],
                "hash": hashlib.sha256(token.encode()).hexdigest(),
                "paired": int(time.time()),
            })
            write_json(self.data / "devices.json", self.devices)
            return token

    def device_for(self, token: str) -> dict | None:
        if not token:
            return None
        digest = hashlib.sha256(token.encode()).hexdigest()
        hit = next((d for d in self.devices if hmac.compare_digest(d["hash"], digest)), None)
        if hit:
            self.seen[hit["id"]] = time.time()
        return hit

    def forget(self, device_id: str) -> bool:
        with self.lock:
            before = len(self.devices)
            self.devices = [d for d in self.devices if d["id"] != device_id]
            self._cookies = {c: d for c, d in self._cookies.items() if d != device_id}
            write_json(self.data / "devices.json", self.devices)
            return len(self.devices) < before

    # The full desktop page opens in a web view, which can't send a header on every
    # request. A one-minute ticket is swapped for a cookie that lasts until restart.
    def ticket(self, device_id: str) -> str:
        now = time.time()
        with self.lock:
            self._tickets = {t: v for t, v in self._tickets.items() if v[0] > now}
            t = secrets.token_urlsafe(24)
            self._tickets[t] = (now + 60, device_id)
            return t

    def redeem(self, ticket: str) -> str | None:
        with self.lock:
            until, device_id = self._tickets.pop(ticket, (0, ""))
            if time.time() > until:
                return None
            cookie = secrets.token_urlsafe(32)
            self._cookies[cookie] = device_id
            return cookie

    def cookie_ok(self, cookie: str) -> bool:
        return bool(cookie) and any(hmac.compare_digest(cookie, c) for c in self._cookies)
