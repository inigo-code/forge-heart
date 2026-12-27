"""Starts, stops and watches Forge Neo, and talks to it on this PC only."""
from __future__ import annotations

import asyncio
import os
import re
import subprocess
import time
from pathlib import Path

import httpx
import psutil

from .store import Store, read_json

STEPS = [
    (r"Startup time", "Almost ready"),
    (r"Running on local URL|CHv\d|create ui", "Building the controls"),
    (r"ADetailer|ControlNet preprocessor", "Loading your extensions"),
    (r"Total VRAM|PyTorch Version|Launching Web UI", "Waking the graphics card"),
    (r"Version:|venv", "Starting Python"),
]


class Forge:
    def __init__(self, store: Store):
        self.store = store
        self.base = f"http://127.0.0.1:{store.settings['forge_port']}"
        self.http = httpx.AsyncClient(base_url=self.base, timeout=httpx.Timeout(30, connect=2), trust_env=False)
        self.log = store.data / "forge.log"
        self.proc: subprocess.Popen | None = None
        self.started_at = 0.0
        self.stopping = False
        self._up = (0.0, False)
        self._door = asyncio.Lock()
        self._pid: int | None = None
        self._born: tuple[int, int] | None = None
        self._options: tuple[tuple, dict] = ((), {})
        self.asked = 0.0  # when its launch options were last changed
        self.by: dict | None = None  # the phone, or this PC, that started it
        self.boot = 0  # goes up each time Forge comes back, so cached control lists are dropped

    async def up(self, fresh: bool = False) -> bool:
        at, ok = self._up
        if not fresh and time.time() - at < 1.5:
            return ok
        asked = time.time()
        async with self._door:  # a page asks for many things at once, and one look answers them all
            at, ok = self._up
            return ok if at >= asked else await self._look(ok)

    async def _look(self, ok: bool) -> bool:
        self._pid = await asyncio.to_thread(self.pid)
        if self._pid is None:  # Windows takes seconds to refuse a closed port
            self._up = (time.time(), False)
            return False
        try:
            now = (await self.http.get("/sdapi/v1/samplers", timeout=4)).status_code == 200
        except httpx.TimeoutException:
            now = ok and await asyncio.to_thread(self.pid) is not None  # busy, not gone
        except httpx.HTTPError:
            now = False
        if now and not ok:
            self.boot += 1
        self._up = (time.time(), now)
        return now

    def pid(self) -> int | None:
        port = self.store.settings["forge_port"]
        for c in psutil.net_connections("tcp"):
            if c.status == psutil.CONN_LISTEN and c.laddr and c.laddr.port == port:
                return c.pid
        return None

    def _is_forge(self, p: psutil.Process) -> bool:
        try:
            line = " ".join(p.cmdline()).lower()
            return "launch.py" in line and Path(p.cwd()).resolve() == self.store.forge_dir.resolve()
        except (psutil.Error, OSError):
            return False

    async def state(self) -> dict:
        up = await self.up()
        alive = self.proc is not None and self.proc.poll() is None
        if self.stopping and (up or alive):
            name = "stopping"
        elif up:
            name = "on"
            self.stopping = False
        elif alive:
            name = "starting"
        else:
            name = "off"
            self.stopping = False
        out = {"state": name}
        if name == "on":
            out["since"] = self.since()
        if name == "starting":
            out["step"] = self.step()
            out["seconds"] = int(time.time() - self.started_at)
        if name == "off" and self.proc is not None and self.proc.poll() is not None and self.started_at:
            out["failed"] = time.time() - self.started_at < 900 and not self._ended_by_us
        return out

    _ended_by_us = True
    stopped_at = 0.0  # when it was last stopped on purpose

    def since(self) -> int | None:
        """When Forge was started, by us or on the PC."""
        pid = self._pid or self.pid()
        if pid and self._born and self._born[0] == pid:
            return self._born[1]
        try:
            self._born = (pid, int(psutil.Process(pid).create_time()))
            return self._born[1]
        except (psutil.Error, TypeError, ValueError):
            return None

    def step(self) -> str:
        try:
            with open(self.log, "rb") as f:  # only its end: a chatty start writes megabytes
                f.seek(max(0, self.log.stat().st_size - 20000))
                text = f.read().decode("utf-8", "replace")
        except OSError:
            return "Starting"
        return next((label for pattern, label in STEPS if re.search(pattern, text)), "Starting")

    def own_tools(self, folder: Path | None = None) -> dict:
        """uv, git and Python from the app's own folder, when Forge was installed by it."""
        tools = folder or (Path(self.store.settings["tools"]) if self.store.settings.get("tools") else None)
        if not tools or not (tools / "uv").is_dir():
            return {}
        return {"PATH": os.pathsep.join([str(tools / "uv"), str(tools / "git" / "cmd"), os.environ.get("PATH", "")]), "UV_CACHE_DIR": str(tools / "cache"), "UV_PYTHON_INSTALL_DIR": str(tools / "python"),
                "UV_NO_CONFIG": "1", "UV_LINK_MODE": "hardlink"}

    async def start(self, by: dict | None = None) -> None:
        if await self.up(fresh=True) or (self.proc and self.proc.poll() is None):
            return
        env = {**os.environ, **self.own_tools(), "SD_WEBUI_RESTARTING": "1", "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}
        env.pop("VIRTUAL_ENV", None)
        # Set by some shells: cmd would then not find webui.bat, which webui-user.bat calls by its bare name.
        env.pop("NODEFAULTCURRENTDIRECTORYINEXEPATH", None)
        with open(self.log, "wb") as log:
            self.proc = subprocess.Popen(
                ["cmd.exe", "/c", str(self.store.forge_dir / "webui-user.bat")],
                cwd=self.store.forge_dir, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        self.started_at = time.time()
        self.by = by
        self._ended_by_us = False

    def stop(self) -> bool:
        """Ends Forge only: the process tree we started, or the launch.py that owns Forge's port."""
        self._ended_by_us = True
        roots = []
        if self.proc and self.proc.poll() is None:
            try:
                roots.append(psutil.Process(self.proc.pid))
            except psutil.Error:
                pass
        else:
            pid = self.pid()
            if pid:
                try:
                    p = psutil.Process(pid)
                    if self._is_forge(p):
                        roots.append(p)
                except psutil.Error:
                    pass
        if not roots:
            return False
        self.stopping, self.stopped_at = True, time.time()
        doomed = [q for r in roots for q in [r, *r.children(recursive=True)]]  # the script first, or it could start Forge again
        for q in doomed:
            try:
                q.terminate()
            except psutil.Error:
                pass
        psutil.wait_procs(doomed, timeout=8)
        self._up = (0.0, False)
        return True

    def options(self) -> dict:
        """Forge's saved settings. Read from its file, because its own endpoint refuses older values."""
        file = self.store.forge_dir / "config.json"
        try:
            st = file.stat()
        except OSError:
            return {}
        stamp, (had, now) = (str(file), st.st_mtime_ns, st.st_size), self._options
        if stamp != had:
            read = read_json(file, None)
            if read is None:  # Forge is writing it just now. What it said a moment ago still stands
                return now if had[:1] == stamp[:1] else {}
            self._options = (stamp, now := read)
        return now

    def path(self, value: str) -> Path:
        p = Path(value)
        return p if p.is_absolute() else self.store.forge_dir / p

    async def gradio(self, dep: dict, data: list):
        """Runs one of the desktop page's own actions, so the phone gets exactly what the page gets."""
        r = await self.http.post("/run/predict", json={"fn_index": dep["id"], "data": data, "session_hash": "forgeheart"}, timeout=60)
        r.raise_for_status()
        return dict(zip(dep["outputs"], r.json()["data"]))
