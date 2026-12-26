"""Forge's extensions: what is installed, what can be added, and keeping them up to date. It works the way Forge's own Extensions page does,
and also while Forge is off."""
from __future__ import annotations

import asyncio
import os
import re
import shutil
import stat
import subprocess
import time
from pathlib import Path

import httpx
from send2trash import send2trash

from .downloads import Trouble
from .forge import Forge
from .store import read_json, write_json

INDEX = "https://raw.githubusercontent.com/eduardoabreu81/forge-neo-extensions/main/index.json"  # the list Forge Neo's own page reads
MADE_FOR = "forge-neo"


def git_exe(tools: Path) -> str | None:
    own = tools / "git" / "cmd" / "git.exe"
    return str(own) if own.is_file() else shutil.which("git")


def tidy(url: str) -> str:
    return re.sub(r"(\.git)?/*$", "", url.strip().lower())


def linked(p: Path) -> bool:
    """A folder that is really somewhere else on the PC."""
    return p.is_symlink() or p.is_junction()


class Extensions:
    def __init__(self, forge: Forge, tools: Path, packed: list[dict] = ()):
        self.forge, self.store, self.tools = forge, forge.store, tools
        self.packed = {p["id"]: p for p in packed}  # extensions that come with the app
        self.changed = 0.0  # when something changed that Forge sees only after a restart
        self.news: dict[str, int] = {}
        self.busy: dict[str, str] = {}

    @property
    def root(self) -> Path:
        return self.store.forge_dir / "extensions"

    async def git(self, *args: str, cwd: Path | None = None, timeout: float = 600) -> str:
        exe = git_exe(self.tools)
        if not exe:
            raise Trouble("no-git")

        def run() -> str:
            env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", "GIT_ASKPASS": "echo"}
            r = subprocess.run([exe, *args], cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, creationflags=subprocess.CREATE_NO_WINDOW)
            if r.returncode:
                say = r.stderr.lower()
                raise Trouble("offline" if re.search(r"could not resolve|unable to access|timed out|connection", say) else "not-there" if re.search(r"not found|does not exist|authentication|could not read", say) else "changed-here" if re.search(r"would be overwritten|not possible to fast-forward|local changes|not uptodate", say) else "unknown")
            return r.stdout.strip()

        try:
            return await asyncio.to_thread(run)
        except subprocess.TimeoutExpired:
            raise Trouble("offline") from None

    def off(self) -> list[str]:
        return list(self.forge.options().get("disabled_extensions") or [])

    def folder(self, name: str) -> Path:
        p = self.root / name
        if not name or Path(name).name != name or name in (".", "..") or not p.is_dir():
            raise Trouble("not-there")
        return p

    @staticmethod
    def remote(p: Path) -> str:
        try:
            text = (p / ".git" / "config").read_text("utf-8", "replace")
        except OSError:
            return ""
        hit = re.search(r'\[remote "origin"\][^\[]*?url\s*=\s*(\S+)', text)
        return re.sub(r"//[^/@]+@", "//", hit[1]) if hit else ""  # never a sign-in kept in the address

    async def installed(self) -> list[dict]:
        off = set(self.off())
        names = {tidy(e["url"]): e["name"] for e in read_json(self.store.data / "extensions.json", {}).get("list") or []}
        found = [p for p in sorted(self.root.iterdir(), key=lambda p: p.name.lower()) if p.is_dir()] if self.root.is_dir() else []

        async def one(p: Path) -> dict:
            when = 0
            if (p / ".git").exists():
                try:
                    when = int(await self.git("log", "-1", "--format=%ct", cwd=p, timeout=20) or 0)
                except (Trouble, ValueError):
                    pass
            ours = read_json(p / "forge-heart.json", {}).get("id")
            behind = int(self.newer(p)) if ours in self.packed else self.news.get(p.name)
            return {"name": p.name, "title": self.packed[ours]["name"] if ours in self.packed else names.get(tidy(self.remote(p)), ""), "on": p.name not in off, "url": self.remote(p), "at": when, "behind": behind, "busy": self.busy.get(p.name), "linked": linked(p), "packed": ours in self.packed}

        return list(await asyncio.gather(*(one(p) for p in found)))

    def offered(self) -> list[dict]:
        """What comes with the app and can be put into Forge without a download."""
        return [{"id": k, "name": p["name"], "about": p["about"], "have": (self.root / p["folder"].name).exists()} for k, p in self.packed.items()]

    def newer(self, p: Path) -> bool:
        mine = read_json(p / "forge-heart.json", {})
        return mine.get("id") in self.packed and mine.get("version") != read_json(self.packed[mine["id"]]["folder"] / "forge-heart.json", {}).get("version")

    async def add_packed(self, pid: str, over: bool = False) -> str:
        if pid not in self.packed:
            raise Trouble("not-there")
        source = self.packed[pid]["folder"]
        to = self.root / source.name
        if to.exists() and not over:
            raise Trouble("have-it")

        def go():
            self.root.mkdir(parents=True, exist_ok=True)
            half = self.store.forge_dir / "tmp" / f"adding-{source.name}"
            clear(half)
            shutil.copytree(source, half, ignore=shutil.ignore_patterns("__pycache__"))
            if to.exists():  # an update keeps what it had remembered
                if (to / "kept").is_dir():
                    shutil.copytree(to / "kept", half / "kept")
                clear(to)
            half.rename(to)

        try:
            await asyncio.to_thread(go)
        except OSError:
            raise Trouble("in-use") from None
        self.changed = time.time()
        return source.name

    def waiting(self) -> bool:
        """Forge is running with the extensions as they were before."""
        since = self.forge.since()
        return bool(self.changed and since and self.changed > since)

    async def check(self) -> None:
        """Asks each one's own page whether there is something newer. Changes nothing."""
        async def one(p: Path):
            try:
                await self.git("fetch", "--quiet", cwd=p, timeout=60)
                self.news[p.name] = int(await self.git("rev-list", "--count", "HEAD..@{u}", cwd=p, timeout=20) or 0)
            except (Trouble, ValueError):
                self.news.pop(p.name, None)

        here = [p for p in self.root.iterdir() if (p / ".git").exists()] if self.root.is_dir() else []
        await asyncio.gather(*(one(p) for p in here))

    async def known(self, http: httpx.AsyncClient, fresh: bool = False) -> list[dict]:
        """Forge Neo's list of extensions, kept for a day."""
        kept = self.store.data / "extensions.json"
        old = read_json(kept, {})
        if fresh or not old.get("list") or time.time() - old.get("at", 0) > 86400:
            try:
                r = await http.get(INDEX, timeout=30, follow_redirects=True)
                r.raise_for_status()
                rows = [{"name": re.sub(r"^\W+", "", e.get("name", "")), "url": e["url"], "about": e.get("description") or e.get("github_description") or "", "stars": e.get("stars") or 0, "neo": MADE_FOR in (e.get("tags") or []),
                         "ads": "ads" in (e.get("tags") or []), "online": "online" in (e.get("tags") or []), "language": "localization" in (e.get("tags") or []), "at": e.get("commit_time") or "", "by": (e.get("full_name") or "/").split("/")[0]}
                        for e in r.json()["extensions"] if str(e.get("url", "")).startswith("https://")]
                old = {"at": time.time(), "list": rows}
                await asyncio.to_thread(write_json, kept, old)
            except (httpx.HTTPError, ValueError, KeyError):
                if not old.get("list"):
                    raise Trouble("offline") from None
        have = {tidy(self.remote(p)) for p in self.root.iterdir() if p.is_dir()} if self.root.is_dir() else set()
        return [{**e, "have": tidy(e["url"]) in have} for e in old["list"]]

    async def install(self, url: str, name: str = "") -> str:
        url = url.strip()
        if not re.fullmatch(r"https://[\w.-]+/[\w./~+%-]+", url) or ".." in url:
            raise Trouble("bad-address")
        name = name or re.sub(r"\.git$", "", url.rstrip("/").rsplit("/", 1)[-1])
        to = self.root / name
        if not re.fullmatch(r"[\w][\w. +-]{0,120}", name):
            raise Trouble("bad-address")
        if to.exists() or any(tidy(self.remote(p)) == tidy(url) for p in (self.root.iterdir() if self.root.is_dir() else []) if p.is_dir()):
            raise Trouble("have-it")
        self.root.mkdir(parents=True, exist_ok=True)
        half = self.store.forge_dir / "tmp" / f"adding-{name}"
        await asyncio.to_thread(clear, half)
        half.parent.mkdir(exist_ok=True)
        try:
            await self.git("clone", "--quiet", "--filter=blob:none", "--recurse-submodules", "--", url, str(half))
            await asyncio.to_thread(half.rename, to)
        finally:
            await asyncio.to_thread(clear, half)
        self.changed = time.time()
        return name

    async def update(self, name: str) -> None:
        p = self.folder(name)
        self.busy[name] = "updating"
        try:
            if not linked(p) and self.newer(p):
                await self.add_packed(read_json(p / "forge-heart.json", {})["id"], over=True)
                return
            await self.git("pull", "--quiet", "--ff-only", "--recurse-submodules", cwd=p)
            self.news[name] = 0
            self.changed = time.time()
        finally:
            self.busy.pop(name, None)

    async def switch(self, name: str, on: bool) -> None:
        self.folder(name)
        off = [n for n in self.off() if n != name] + ([] if on else [name])
        if await self.forge.up():
            r = await self.forge.http.post("/sdapi/v1/options", json={"disabled_extensions": off}, timeout=60)
            if r.status_code != 200:
                raise Trouble("refused")
        else:
            path = self.store.forge_dir / "config.json"
            now = read_json(path, None)
            if now is None and path.exists():
                raise Trouble("refused")  # never written over when it couldn't be read
            await asyncio.to_thread(write_json, path, {**(now or {}), "disabled_extensions": off})
        self.changed = time.time()

    async def remove(self, name: str) -> None:
        """To the Recycle Bin, so it can come back."""
        p = self.folder(name)
        try:
            # A link is only unhooked: what it points to belongs to its owner and stays.
            await asyncio.to_thread(os.rmdir if linked(p) else send2trash, str(p))
        except OSError:
            raise Trouble("in-use") from None
        self.changed = time.time()


def clear(folder: Path) -> None:
    """Git marks its own files read-only, which stops an ordinary delete."""
    def loosen(fn, path, _):
        os.chmod(path, stat.S_IWRITE)
        fn(path)

    if linked(folder):
        os.rmdir(folder)
    elif folder.exists():
        shutil.rmtree(folder, onexc=loosen)
