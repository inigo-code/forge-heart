"""Whether a newer Forge Heart is out. It asks GitHub for the number of the latest one, at most twice a day and only while an app is open.
Nothing about this PC goes along, and nothing is downloaded."""
from __future__ import annotations

import asyncio
import contextlib
import os
import re
import time

import httpx

from . import place
from .store import Store, read_json, try_json

PAGE = os.environ.get("FORGE_HEART_NEWS") or ("https://api.github.com/repos/inigo-code/forge-heart/releases/latest" if place.PACKED else "")  # the code on its own asks nobody
EVERY = 12 * 3600
AGAIN = 1800  # after no answer


class News:
    def __init__(self, store: Store, page: str = PAGE):
        self.store, self.page, self.file = store, page, store.data / "news.json"
        kept = read_json(self.file, {})
        self.kept = kept if isinstance(kept, dict) else {}
        self.next, self.task = 0.0, None

    @property
    def on(self) -> bool:
        return bool(self.store.settings.get("news", True))

    @property
    def latest(self) -> str | None:
        """The newest version, as far as is known. The first question of the day answers with what was known before."""
        if not self.on or not self.page:
            return None
        if time.time() >= max(self.next, min(self.kept.get("at") or 0, time.time()) + EVERY) and (not self.task or self.task.done()):
            self.next = time.time() + AGAIN
            self.task = asyncio.create_task(self.look())
        return self.kept.get("version")

    async def look(self) -> None:
        with contextlib.suppress(httpx.HTTPError, ValueError, AttributeError):
            async with httpx.AsyncClient(timeout=15, follow_redirects=True, headers={"User-Agent": "ForgeHeart", "Accept": "application/vnd.github+json"}) as http:
                r = await http.get(self.page)
            r.raise_for_status()
            if found := re.fullmatch(r"v?(\d{1,3}\.\d{1,3}\.\d{1,3})", str(r.json().get("tag_name"))):
                self.kept = {"version": found[1], "at": time.time()}
                try_json(self.file, self.kept)
