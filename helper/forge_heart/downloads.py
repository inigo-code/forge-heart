"""Large files from the internet: one at a time, carried on where they stopped, and checked before they are used."""
from __future__ import annotations

import asyncio
import contextlib
import hashlib
import os
import secrets
import shutil
import time
from pathlib import Path

import httpx

ROOM = 1_500_000_000  # always left free on the drive


class Trouble(Exception):
    """Why something couldn't be done, as a code the screens have words for."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def free(path: Path) -> int:
    while not path.exists() and path != path.parent:
        path = path.parent
    return shutil.disk_usage(path).free


async def fetch(http: httpx.AsyncClient, url: str, to: Path, *, sha256: str = "", size: int = 0, headers: dict | None = None, tick=lambda done, total: None) -> Path:
    """Downloads to a .part beside it, which stays if the connection drops, so the next try goes on from there."""
    part = to.with_name(to.name + ".part")
    to.parent.mkdir(parents=True, exist_ok=True)
    for again in range(6):
        have = part.stat().st_size if part.exists() else 0
        if size and have > size:
            part.unlink()
            have = 0
        if size and have == size:
            break
        try:
            ask = {**(headers or {}), **({"Range": f"bytes={have}-"} if have else {})}
            async with http.stream("GET", url, headers=ask, follow_redirects=True, timeout=httpx.Timeout(45, connect=20)) as r:
                if r.status_code == 416:  # nothing after what's here already
                    break
                if r.status_code in (401, 403):
                    raise Trouble("not-allowed")
                if r.status_code == 404:
                    raise Trouble("not-there")
                r.raise_for_status()
                if "text/html" in r.headers.get("content-type", ""):  # a sign-in page in place of the file
                    raise Trouble("not-allowed")
                if have and r.status_code != 206:
                    have = 0
                total = have + int(r.headers.get("content-length") or 0)
                if total - have + ROOM > await asyncio.to_thread(free, to.parent):
                    raise Trouble("no-room")
                tick(have, total or size)
                with open(part, "ab" if have else "wb") as f:
                    async for piece in r.aiter_bytes(1 << 20):
                        await asyncio.to_thread(f.write, piece)
                        have += len(piece)
                        tick(have, total or size)
            break
        except httpx.HTTPError:
            if again == 5:
                raise Trouble("offline") from None
            await asyncio.sleep(1.5 * 2 ** again)
        except OSError as e:
            raise Trouble("no-room" if e.errno == 28 else "disk") from None
    if sha256 and await asyncio.to_thread(digest, part) != sha256.lower():
        part.unlink(missing_ok=True)
        raise Trouble("damaged")
    os.replace(part, to)
    return to


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while piece := f.read(1 << 22):
            h.update(piece)
    return h.hexdigest()


class Pace:
    """How quickly it's coming, smoothed, so the time left doesn't jump about."""

    def __init__(self):
        self.at, self.done, self.rate = time.monotonic(), 0, 0.0

    def __call__(self, done: int) -> float:
        now = time.monotonic()
        if (gap := now - self.at) >= 0.8:
            new = max(0, done - self.done) / gap
            self.rate = new if not self.rate else self.rate * 0.7 + new * 0.3
            self.at, self.done = now, done
        return self.rate


class Downloads:
    """The list of models being brought in. `work` does one: it is given the entry and calls `tick`."""

    def __init__(self):
        self.list: list[dict] = []
        self.jobs: dict[str, object] = {}
        self.task: asyncio.Task | None = None
        self.now: asyncio.Task | None = None

    def out(self) -> list[dict]:
        return self.list[::-1]

    def add(self, entry: dict, work) -> dict:
        item = {"id": secrets.token_hex(5), "state": "waiting", "done": 0, "total": 0, "rate": 0, **entry}
        self.list = [x for x in self.list if x["state"] in ("waiting", "working")] + [x for x in self.list if x["state"] not in ("waiting", "working")][-12:]
        self.list.append(item)
        self.jobs[item["id"]] = work
        if not self.task or self.task.done():
            self.task = asyncio.create_task(self.run())
        return item

    async def run(self):
        while item := next((x for x in self.list if x["state"] == "waiting"), None):
            item["state"], pace = "working", Pace()

            def tick(done: int, total: int, item=item, pace=pace):
                item.update(done=done, total=total, rate=int(pace(done)))

            self.now = asyncio.create_task(self.jobs[item["id"]](item, tick))
            try:
                await self.now
                item["state"] = "done"
            except asyncio.CancelledError:
                item["state"] = "stopped"
            except Trouble as e:
                item.update(state="failed", problem=e.code)
            except Exception:
                import logging

                logging.getLogger("forge_heart").exception("A download failed")
                item.update(state="failed", problem="unknown")

    def stop(self, wid: str) -> bool:
        item = next((x for x in self.list if x["id"] == wid), None)
        if not item:
            return False
        if item["state"] == "working" and self.now:
            self.now.cancel()
        elif item["state"] == "waiting":
            item["state"] = "stopped"
        else:
            with contextlib.suppress(ValueError):
                self.list.remove(item)
            self.jobs.pop(wid, None)
        return True

    def again(self, wid: str) -> bool:
        item = next((x for x in self.list if x["id"] == wid), None)
        if not item or item["state"] not in ("failed", "stopped"):
            return False
        item.pop("problem", None)
        self.list.remove(item)
        item["state"] = "waiting"
        self.list.append(item)
        if not self.task or self.task.done():
            self.task = asyncio.create_task(self.run())
        return True
