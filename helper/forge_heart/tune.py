"""Launch options that suit this PC's parts. The advice follows how Forge Neo handles memory (backend/memory_management.py);
a speed check then makes the same picture both ways and keeps the faster. Only the options named here are ever touched."""
from __future__ import annotations

import asyncio
import contextlib
import logging
import math
import re
import time

import httpx
import psutil

from .civitai import options
from .downloads import Trouble
from .forge import Forge
from .install import FIRST, card, set_options
from .jobs import Jobs

GB = 1 << 30
WORTH = 0.97  # less than three in a hundred is chance
PICTURE = {**FIRST, "steps": 12, "cfg_scale": 5, "sampler_name": "Euler a", "scheduler": "Automatic", "seed": 20261225, "n_iter": 1, "batch_size": 1, "save_images": False, "send_images": False}
log = logging.getLogger("forge_heart")


def advise(gpu: dict, ram: int, now: list[str]) -> list[dict]:
    """What to have on and off, and why, for these parts. What isn't named is left as it is."""
    name, memory = gpu.get("name") or "", gpu.get("memory") or 0
    if not name:
        return []
    small = memory < 15 * GB  # below this, the larger models don't fit whole and Forge moves them in and out
    out = []

    def add(option: str, title: str, why: str, want: bool) -> None:
        if want or option in now:
            out.append({"id": option, "name": title, "about": why, "want": want, "on": option in now})

    if re.search(r"\bRTX\b", name, re.I):
        add("--cuda-malloc", "Quicker memory", "Your card has its own memory manager, and Forge suggests using it", True)
    if small:
        add("--cuda-stream", "Move models in the background", f"With {round(memory / GB)} GB, models are moved in and out of the card. This does it while the card works", True)
        if ram >= 22 * GB:
            add("--pin-shared-memory", "Keep models ready in memory", f"Your {math.ceil(ram / GB)} GB of memory has room for it, and the card gets them sooner", True)
        elif ram < 14 * GB:
            add("--pin-shared-memory", "Keep models ready in memory", f"With {math.ceil(ram / GB)} GB of memory, Windows needs that room itself", False)
    if re.search(r"\bRTX\s*50\d\d", name, re.I):
        add("--xformers", "xFormers", "It doesn’t support this series of cards", False)
    return out


def suited(now: list[str], advice: list[dict]) -> list[str]:
    on, off = [a["id"] for a in advice if a["want"]], {a["id"] for a in advice if not a["want"]}
    return [*(a for a in now if a not in off), *(a for a in on if a not in now)]


class Tuner:
    def __init__(self, forge: Forge, jobs: Jobs):
        self.forge, self.store, self.jobs = forge, forge.store, jobs
        self.gpu: dict | None = None
        self.doing: dict | None = None
        self.task: asyncio.Task | None = None

    @property
    def working(self) -> bool:
        return self.task is not None and not self.task.done()

    def recover(self) -> None:
        """A check that was cut off, by a power cut say, leaves the options as they were before it."""
        old = self.store.settings.get("tuning")
        if old:
            with contextlib.suppress(OSError, Trouble):
                set_options(self.store.forge_dir, old)
            self.store.set("tuning", None)

    def look(self) -> dict:
        self.gpu = self.gpu if self.gpu and self.gpu.get("name") else card()
        ram, now = psutil.virtual_memory().total, options(self.store.forge_dir)
        advice = advise(self.gpu, ram, now)
        last, fits = self.store.settings.get("tuned"), all(a["on"] == a["want"] for a in advice)
        # Checked here and not quicker: then they aren't suggested again.
        settled = not fits and bool(last) and last.get("kept") is False and last.get("for") == [a["id"] for a in advice]
        return {"card": self.gpu.get("name"), "memory": self.gpu.get("memory"), "old": self.gpu.get("old", False), "ram": ram, "advice": advice, "fits": fits, "settled": settled,
                "working": self.working, "doing": self.doing, "last": last, "back": self.store.settings.get("tune_before") is not None}

    def use(self) -> None:
        """Sets the advice without a check."""
        if self.working:
            raise Trouble("busy")
        now = options(self.store.forge_dir)
        self.store.set("tune_before", now)
        self.store.set("tuned", None)
        set_options(self.store.forge_dir, suited(now, self.look()["advice"]))
        self.forge.asked = time.time()

    def back(self) -> None:
        old = self.store.settings.get("tune_before")
        if self.working:
            raise Trouble("busy")
        if old is None:
            raise Trouble("not-there")
        set_options(self.store.forge_dir, old)
        self.store.set("tune_before", None)
        self.store.set("tuned", None)
        self.forge.asked = time.time()

    def check(self) -> None:
        if self.working:
            raise Trouble("busy")
        if any(j["state"] in ("queued", "working") for j in self.jobs.jobs):
            raise Trouble("making")
        self.doing = {"round": 0, "picture": 0}
        self.jobs.held = True
        self.task = asyncio.create_task(self._check())

    async def cancel(self) -> None:
        if self.working:
            self.task.cancel()
            await asyncio.wait([self.task], timeout=30)

    async def _check(self) -> None:
        now = options(self.store.forge_dir)
        advice = self.look()["advice"]
        better = suited(now, advice)
        was, kept, result = await self.forge.up(fresh=True), False, None
        self.store.set("tuning", now)
        try:
            before = await self.time(0, now)
            after = await self.time(1, better)
            kept = after <= before * WORTH
            result = {"at": int(time.time()), "before": round(before, 1), "after": round(after, 1), "kept": kept, "for": [a["id"] for a in advice]}
        except asyncio.CancelledError:
            pass
        except Trouble as e:
            result = {"at": int(time.time()), "problem": e.code, "round": self.doing["round"]}
        except Exception:
            log.exception("The speed check failed")
            result = {"at": int(time.time()), "problem": "unknown", "round": self.doing["round"]}
        try:
            if kept:
                self.store.set("tune_before", now)
            else:
                await asyncio.to_thread(set_options, self.store.forge_dir, now)
            self.store.set("tuning", None)
            self.store.set("tuned", result)
            on = await self.forge.up(fresh=True) or (self.forge.proc is not None and self.forge.proc.poll() is None)
            if on and not (kept and was):  # Forge is running with options that don't stay, or wasn't on to begin with
                await asyncio.to_thread(self.forge.stop)
                await asyncio.sleep(1)
            if was:
                await self.forge.start()
        finally:
            self.doing, self.jobs.held = None, False
            self.jobs.wake.set()

    async def time(self, n: int, args: list[str]) -> float:
        """Seconds for one picture with these options. The first one, which also loads the model, doesn't count."""
        self.doing = {"round": n, "picture": 0}
        await asyncio.to_thread(self.forge.stop)
        for _ in range(40):  # Windows holds the port for a moment
            if await asyncio.to_thread(self.forge.pid) is None:
                break
            await asyncio.sleep(0.5)
        await asyncio.to_thread(set_options, self.store.forge_dir, args)
        await self.forge.start()
        for _ in range(900):
            if await self.forge.up(fresh=True):
                break
            if (await self.forge.state()).get("failed"):
                raise Trouble("no-start")
            await asyncio.sleep(1)
        else:
            raise Trouble("no-start")
        quiet = {k: v for a in self.jobs.addons if a.packed for k, v in a.packed.get("quiet", {}).items()}
        have = {s.lower() for s in (await self.forge.http.get("/sdapi/v1/scripts", timeout=60)).json().get("txt2img", [])}
        quiet = {k: v for k, v in quiet.items() if k in have}
        spent = []
        for k in range(3):
            self.doing = {"round": n, "picture": k + 1}
            t = time.perf_counter()
            try:
                await self.jobs.post("txt2img", {**PICTURE, **({"alwayson_scripts": quiet} if quiet else {})})
            except httpx.HTTPStatusError as e:
                raise Trouble("memory" if self.jobs.reason(e.response) == "memory" else "no-picture") from None
            except httpx.HTTPError:
                raise Trouble("no-start") from None
            spent.append(time.perf_counter() - t)
        return min(spent[1:])
