"""Finding Forge Neo on a PC. First the usual places, which takes no time, then every folder of every drive built into it.
Only the names of folders are read, and one small file in each Forge."""
from __future__ import annotations

import os
import re
import threading
import time
from collections import deque
from pathlib import Path

from .drives import disks

# Windows' own, and folders with thousands of parts inside where nobody keeps a program.
SKIP = {"windows", "windows.old", "winsxs", "system volume information", "recovery", "windowsapps", "node_modules", "site-packages", "__pycache__", "venv", "models", "output", "outputs", "extensions", "windowsimagebackup"}
DEPTH, LONGEST = 8, 120


def is_forge(folder: Path) -> bool:
    return (folder / "webui-user.bat").is_file() and (folder / "modules_forge").is_dir()


def read(path: Path) -> str:
    try:
        return path.read_text("utf-8", "replace")[:4000]
    except OSError:
        return ""


def is_neo(folder: Path) -> bool:
    """The original Forge and Forge Classic have the same files, but don't call themselves this."""
    return bool(re.search(r"""^version\s*=\s*["']neo""", read(folder / "modules_forge" / "forge_version.py"), re.M)
                or re.search(r"""^name\s*=\s*["']ForgeNeo""", read(folder / "pyproject.toml"), re.M)
                or read(folder / ".git" / "HEAD").strip() == "ref: refs/heads/neo")


def is_other(folder: Path) -> bool:
    """Surely another kind. A folder that doesn't say what it is gets the benefit of the doubt when someone chooses it."""
    return (folder / "modules_forge" / "forge_version.py").is_file() and not is_neo(folder)


def usual() -> list[Path]:
    """Where people unpack Forge: next to this app, at the top of each drive, and in the home folder. Every Neo there."""
    if os.environ.get("FORGE_HEART_FRESH"):  # trying the set-up on a PC that already has one
        return []
    tops = [Path(d) for d in disks(sticks=True)]
    out: list[Path] = []
    for spot in [Path(__file__).resolve().parents[2], *tops, *(d / n for d in tops for n in ("AI", "SD", "StableDiffusion")),
                 Path.home(), Path.home() / "Documents", Path.home() / "Downloads", Path.home() / "Desktop"]:
        try:
            for f in [spot, *sorted(spot.glob("*forge*")), *sorted(spot.glob("*webui*"))]:
                if f not in out and is_forge(f) and is_neo(f):
                    out.append(f)
        except OSError:
            continue
    return out


def used(folder: Path) -> float:
    """When it last made a picture or had a setting changed."""
    times = []
    for name in ("params.txt", "config.json"):
        try:
            times.append((folder / name).stat().st_mtime)
        except OSError:
            pass
    return max(times, default=0)


class Search:
    """One look through every drive at a time. What it finds shows at once."""

    def __init__(self, tops: list[Path] | None = None):
        trial = os.environ.get("FORGE_HEART_FRESH")  # a folder to look in, in place of this PC
        self.tops, self.lock = [Path(trial)] if trial and tops is None else tops, threading.Lock()
        self.found: list[Path] = []
        self.others: list[Path] = []
        self.left = 0
        self.began = 0.0
        self.whole = False  # every folder was looked in

    def start(self, again: bool = False) -> None:
        with self.lock:
            if self.left or (self.began and not again):
                return
            tops = self.tops if self.tops is not None else [Path(d) for d in disks()]
            self.found, self.others, self.began, self.left, self.whole = [], [], time.time(), len(tops), True
        for f in usual() if self.tops is None else []:
            self.add(f)
        for top in tops:
            threading.Thread(target=self.walk, args=(top,), daemon=True, name="looking for Forge").start()

    def add(self, folder: Path) -> None:
        with self.lock:
            to = self.found if is_neo(folder) else self.others
            if not any(os.path.normcase(f) == os.path.normcase(folder) for f in to):
                to.append(folder)

    def walk(self, top: Path) -> None:
        """The nearest folders first, since that is where a Forge is."""
        try:
            line = deque([(str(top), 0)])
            while line:
                if time.time() - self.began > LONGEST:
                    self.whole = False
                    return
                at, deep = line.popleft()
                try:
                    with os.scandir(at) as inside:
                        folders = [e for e in inside if e.name == "webui-user.bat" or e.is_dir(follow_symlinks=False)]
                except OSError:  # not ours to look in
                    continue
                names = {e.name.lower() for e in folders}
                if {"webui-user.bat", "modules_forge"} <= names and is_forge(Path(at)):
                    self.add(Path(at))
                elif deep < DEPTH:
                    for e in folders:
                        if e.name.lower() not in SKIP and e.name[0] not in ".$" and not e.is_junction() and e.name != "webui-user.bat":
                            line.append((e.path, deep + 1))
        finally:
            with self.lock:
                self.left -= 1

    def out(self, now: Path | None) -> dict:
        with self.lock:
            found, others, looking, whole = list(self.found), list(self.others), self.left > 0, self.whole
        if now and is_forge(now) and not any(os.path.normcase(f) == os.path.normcase(now) for f in found):
            found.insert(0, now)
        return {"looking": looking, "whole": whole, "found": sorted(({"folder": str(f), "used": used(f), "now": bool(now) and os.path.normcase(f) == os.path.normcase(now)} for f in found if f.is_dir()), key=lambda x: -x["used"]),
                "others": [str(f) for f in others]}
