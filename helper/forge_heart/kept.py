"""What this PC remembers for every device: the pictures chosen as favourites, and the prompts used last."""
from __future__ import annotations

import hashlib
import os
import threading
import time
from pathlib import Path

from .store import read_json, write_json


class Favourites:
    def __init__(self, data: Path):
        self.file, self.lock = data / "favourites.json", threading.Lock()
        self.paths: dict[str, float] = {str(p): t for p, t in read_json(self.file, {}).items()}  # and when each was chosen

    def __contains__(self, path) -> bool:
        return str(path) in self.paths

    def put(self, paths: list, on: bool) -> None:
        with self.lock:
            now = dict(self.paths)
            for p in map(str, paths):
                if on:
                    now.setdefault(p, time.time())
                else:
                    now.pop(p, None)
            if now != self.paths:
                self.paths = now
                write_json(self.file, now)

    def found(self) -> list[tuple[float, str]]:
        out = []
        for p in self.paths:
            try:
                out.append((os.stat(p).st_mtime, p))
            except OSError:  # deleted, or on a drive that isn't there now: it comes back with the drive
                pass
        return out


class Prompts:
    MOST = 60

    def __init__(self, data: Path):
        self.file = data / "prompts.json"
        self.list: list[dict] = read_json(self.file, [])

    def add(self, prompt: str, negative: str) -> None:
        """The newest goes on top. One used before moves up instead of being there twice."""
        prompt, negative = prompt.strip()[:20000], negative.strip()[:20000]
        if not prompt:
            return
        pid = hashlib.sha256(f"{prompt}\0{negative}".encode()).hexdigest()[:16]
        self.list = [{"id": pid, "prompt": prompt, "negative": negative, "at": int(time.time())}, *(p for p in self.list if p["id"] != pid)][:self.MOST]
        write_json(self.file, self.list)

    def forget(self, pid: str) -> None:
        self.list = [] if pid == "all" else [p for p in self.list if p["id"] != pid]
        write_json(self.file, self.list)
