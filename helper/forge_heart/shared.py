"""What Make is set to, held once for the window and every phone. Each sends only what was changed there and picks up what was
changed elsewhere. A value nobody touched isn't here: it follows Forge."""
from __future__ import annotations

import asyncio
import json
import re
import secrets
from pathlib import Path

from .store import read_json, try_json

MOST = 8 * 1024 * 1024


class Shared:
    def __init__(self, folder: Path):
        self.path = folder / "make.json"
        kept = read_json(self.path, {})
        kept = kept if isinstance(kept, dict) else {}
        self.id: str = kept.get("id") or secrets.token_hex(8)
        self.rev: int = int(kept.get("rev") or 0)
        self.values: dict = kept.get("values") or {}
        self.at: dict[str, int] = kept.get("at") or {}  # when each was last changed, the ones since dropped as well
        self.news = asyncio.Event()
        self.unsaved = False

    def write(self) -> None:
        self.unsaved = not try_json(self.path, {"id": self.id, "rev": self.rev, "values": self.values, "at": self.at})

    def uploads(self) -> set[str]:
        """The pictures sent here that Make is still set to."""
        return set(re.findall(r'"upload": "([0-9a-f]{24})"', json.dumps(self.values)))

    def since(self, rev: int, of: str) -> dict:
        """Everything changed after `rev`, or all of it for someone who doesn't know this set yet."""
        if of != self.id or rev > self.rev:
            rev = 0
        new = {k: n for k, n in self.at.items() if n > rev}
        return {"id": self.id, "rev": self.rev, "set": {k: self.values[k] for k in new if k in self.values}, "drop": [k for k in new if k not in self.values], "at": new}

    async def wait(self, rev: int, of: str, seconds: float) -> dict:
        """The same, held back until there is something to say."""
        if of == self.id and rev == self.rev and seconds > 0:
            news = self.news
            try:
                await asyncio.wait_for(news.wait(), min(seconds, 25))
            except TimeoutError:
                pass
        return self.since(rev, of)

    def change(self, new: dict, drop: list[str]) -> int:
        new = {k: v for k, v in new.items() if k not in self.values or json.dumps(self.values[k]) != json.dumps(v)}  # to Python, 1 and True are the same
        gone = [k for k in drop if k in self.values and k not in new]
        if new or gone:
            self.rev += 1
            self.values.update(new)
            for k in gone:
                del self.values[k]
            self.at.update(dict.fromkeys([*new, *gone], self.rev))
            self.write()
            self.news.set()
            self.news = asyncio.Event()
        return self.rev
