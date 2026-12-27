"""Room on the drives and in the memory. Nothing the helper keeps for itself grows without end, a full drive makes the queue wait
rather than fail, and a model nobody uses leaves the memory by itself."""
from __future__ import annotations

import asyncio
import contextlib
import ctypes
import logging
import os
import shutil
import time
from pathlib import Path

import httpx

from .civitai import KINDS
from .install import weigh
from .store import FULL

LOW = 5_000_000_000  # from here on both apps say so
IDLE = 15 * 60
OFTEN, SELDOM = 60, 3600

log = logging.getLogger("space")


def drive_of(path: Path) -> str:
    return (path.drive or path.anchor or "/").upper()


def apart(folders: list[Path]) -> list[Path]:
    """Without the ones that are inside another, so nothing is counted twice."""
    out: list[Path] = []
    for f in sorted({f.resolve() for f in folders if f.is_dir()}, key=lambda f: len(f.parts)):
        if not any(f.is_relative_to(o) for o in out):
            out.append(f)
    return out


def split(folders: list[Path]) -> dict:
    """How much they hold together, and on which drive."""
    on: dict[str, int] = {}
    for f in folders:
        on[drive_of(f)] = on.get(drive_of(f), 0) + weigh(f)
    return {"size": sum(on.values()), "on": [{"drive": d, "size": n} for d, n in on.items() if n]}


def thrown_away(drive: str) -> int:
    """What the Recycle Bin holds of this drive. It takes room until it's emptied."""
    class Info(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_ulong), ("size", ctypes.c_int64), ("count", ctypes.c_int64)]

    info = Info(cbSize=ctypes.sizeof(Info))
    with contextlib.suppress(AttributeError, OSError):
        if ctypes.windll.shell32.SHQueryRecycleBinW(f"{drive}\\", ctypes.byref(info)) == 0:
            return max(0, info.size)
    return 0


class Space:
    def __init__(self, store, forge, library, pictures, jobs, shared, civitai, tuner):
        self.store, self.forge, self.library, self.pictures, self.jobs, self.shared, self.civitai, self.tuner = store, forge, library, pictures, jobs, shared, civitai, tuner
        self._look: tuple[float, list[dict]] = (0.0, [])
        self._parts: tuple[float, list[dict]] = (0.0, [])
        self.used, self.stamp, self.eased = time.time(), "", False
        self.tidied, self.was_low = 0.0, False
        jobs.room = self.room

    # The drives
    def drives(self, fresh: bool = False) -> list[dict]:
        """The drives that pictures and the helper's own files go to, the fullest first."""
        at, had = self._look
        if not fresh and time.time() - at < 5:
            return had
        out: dict[str, dict] = {}
        made = self.library.folders().values() if self.store.settings["forge_dir"] else []
        for path in (*made, self.store.data):
            drive = drive_of(path)
            if drive not in out:
                with contextlib.suppress(OSError):  # unplugged, or a place on the network that doesn't answer
                    now = shutil.disk_usage(path)
                    out[drive] = {"drive": drive, "free": now.free, "total": now.total, "low": now.free < LOW, "full": now.free < FULL}
        had = sorted(out.values(), key=lambda d: d["free"])
        self._look = (time.time(), had)
        return had

    def room(self) -> bool:
        """Whether another picture can be made and kept."""
        return not any(d["full"] for d in self.drives(fresh=True))

    def parts(self) -> list[dict]:
        """What takes the room, for the page that shows it."""
        at, had = self._parts
        if time.time() - at < 60:
            return had
        made = apart(list(self.library.folders().values()))
        out = [{"id": "pictures", **split(made)}] if made else []
        if self.store.settings["forge_dir"] and self.store.forge_dir.is_dir():
            home = self.store.forge_dir.resolve()
            models = apart([home / "models", *(r for kind in KINDS for r in self.civitai.roots(kind))])
            inside = sum(weigh(f) for f in apart([*made, *models]) if f.is_relative_to(home))
            out += [{"id": "models", **split(models)}, {"id": "forge", "size": max(0, weigh(home) - inside)}]
        out.append({"id": "own", "size": weigh(self.store.data)})
        if bin_ := sum(thrown_away(d["drive"]) for d in self.drives()):
            out.append({"id": "bin", "size": bin_})
        self._parts = (time.time(), out)
        return out

    # Looking after them
    def tidy(self) -> None:
        low = any(d["low"] for d in self.drives(fresh=True))
        for what in (lambda: self.library.tidy(self.library.SMALL_LOW if low else self.library.SMALL_MOST), lambda: self.pictures.tidy(self.jobs.uploads(), self.shared.uploads()), self.jobs.tidy, self.library.rest, self.leftovers):
            try:
                what()
            except Exception:  # one that didn't work leaves the others their turn
                log.exception("Tidying up")
        self.tidied, self.was_low = time.time(), low

    def leftovers(self) -> None:
        """Saves that were cut off half-way."""
        for p in self.store.data.glob("*.tmp"):
            with contextlib.suppress(OSError):
                if time.time() - p.stat().st_mtime > SELDOM:
                    p.unlink()

    # The memory
    def touch(self) -> None:
        self.used, self.eased = time.time(), False

    async def ease(self) -> bool:
        """Takes the model out of the memory once nobody has made anything for a while, here or on Forge's own page."""
        if not self.store.settings.get("ease", True) or self.tuner.working or any(j["state"] in ("queued", "working") for j in self.jobs.jobs) or not await self.forge.up():
            self.touch()
            return False
        try:
            r = await self.forge.http.get("/sdapi/v1/progress?skip_current_image=true", timeout=8)
            r.raise_for_status()
            now = r.json()["state"]
        except (httpx.HTTPError, ValueError, KeyError):
            self.touch()
            return False
        if now.get("job") or now.get("job_count") or now.get("job_timestamp") != self.stamp:
            self.stamp = now.get("job_timestamp")
            self.touch()
        if self.eased or time.time() - self.used < IDLE:
            return False
        self.eased = True
        with contextlib.suppress(httpx.HTTPError):
            await self.forge.http.post("/sdapi/v1/unload-checkpoint", timeout=60)
            return True
        return False

    async def run(self) -> None:
        while True:
            try:
                low = any(d["low"] for d in await asyncio.to_thread(self.drives))
                if time.time() - self.tidied > SELDOM or low and not self.was_low:
                    await asyncio.to_thread(self.tidy)
                self.was_low = low
                for kept in (self.jobs, self.shared):
                    if kept.unsaved:
                        kept.write()
                await self.ease()
            except Exception:
                log.exception("Looking after the room")
            await asyncio.sleep(OFTEN)
