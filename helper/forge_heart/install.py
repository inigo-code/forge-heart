"""Installs the official Forge Neo on a PC that has none, step by step as its own guide says, and looks after it later: updates, going back, repair.
Nothing is changed in Forge's own files except the launch options in webui-user.bat, which are its owner's to set."""
from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import re
import shutil
import subprocess
import time
import zipfile
from pathlib import Path

import httpx
import psutil

from .civitai import options
from .downloads import Pace, Trouble, fetch, free
from .extensions import Extensions, clear
from .forge import Forge
from .jobs import Jobs
from .drives import disks, outside
from .forges import is_forge
from .store import read_json, write_json

REPO = "https://github.com/Haoming02/sd-webui-forge-classic"
BRANCH = "neo"
TOOLS = {
    "uv": ("https://github.com/astral-sh/uv/releases/download/0.14.0/uv-x86_64-pc-windows-msvc.zip", "4599e5fcab7f4eb1c1524c2ead0a95f825971b5d32015cdc22477193b4b7e27f"),
    "git": ("https://github.com/git-for-windows/git/releases/download/v2.56.1.windows.2/MinGit-2.56.1.2-64-bit.zip", "e9a9cad9be796c049d2bf709aadb728d85615011675b8e0c67548bda66f30d28"),
}
HF = "https://huggingface.co/"
MODELS = [
    {"id": "illustrious", "name": "Illustrious XL 1.0", "about": "Drawings and anime", "file": "Illustrious-XL-v1.0.safetensors", "size": 6938040736, "sha256": "735cf3fefcbdc4f7817f53247e38b836ffd27c7641af6d8daa21d245242cb4bd",
     "page": HF + "OnomaAIResearch/Illustrious-XL-v1.0", "first": {"steps": 26, "cfg_scale": 5, "sampler_name": "Euler a"}},
    {"id": "sdxl", "name": "SDXL 1.0", "about": "A bit of everything", "file": "sd_xl_base_1.0.safetensors", "size": 6938078334, "sha256": "31e35c80fc4829d14f90153f4c74cd59c90b779f6afe05a74cd6120b893f7e5b",
     "page": HF + "stabilityai/stable-diffusion-xl-base-1.0", "first": {"steps": 26, "cfg_scale": 6, "sampler_name": "Euler a"}},
    {"id": "dreamshaper", "name": "DreamShaper XL Turbo", "about": "Painterly, done in few steps", "file": "DreamShaperXL_Turbo_V2-SFW.safetensors", "size": 6939220250, "sha256": "6e718af03dcb651250ec8911554c4df8472a6d7027bcb3678a206c1170cc94fc",
     "page": HF + "Lykon/dreamshaper-xl-v2-turbo", "first": {"steps": 8, "cfg_scale": 2, "sampler_name": "DPM++ SDE"}},
]
PARTS = 5_000_000_000  # Forge, Python and PyTorch once unpacked
TORCH_DOWN, TORCH_UNPACKED = 2_330_000_000, 3_300_000_000
FIRST = {"prompt": "small fishing harbour, wooden boats, morning light, seagulls, scenery, no humans", "negative_prompt": "lowres, text, watermark", "width": 832, "height": 1088}
STEPS = ("tools", "forge", "python", "torch", "rest", "extensions", "model", "picture")
NO_WINDOW = subprocess.CREATE_NO_WINDOW
log = logging.getLogger("forge_heart")


def card() -> dict:
    """The graphics card, and whether its driver is new enough for the PyTorch that Forge uses."""
    exe = shutil.which("nvidia-smi") or r"C:\Windows\System32\nvidia-smi.exe"
    try:
        row = subprocess.run([exe, "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=15, creationflags=NO_WINDOW).stdout.strip().splitlines()[0]
        name, memory, driver = (x.strip() for x in row.split(","))
        said = subprocess.run([exe], capture_output=True, text=True, timeout=15, creationflags=NO_WINDOW).stdout
    except (OSError, subprocess.SubprocessError, IndexError, ValueError):
        return {"name": None, "old": False}
    cuda = re.search(r"CUDA(?: UMD)? Version\s*:\s*(\d+)", said, re.I)
    return {"name": name, "memory": int(float(memory)) * 1048576, "driver": driver, "old": bool(cuda) and int(cuda[1]) < 13}


def weigh(*folders: Path) -> int:
    total, stack = 0, [str(f) for f in folders]
    while stack:
        with contextlib.suppress(OSError):
            for e in os.scandir(stack.pop()):
                if e.is_dir(follow_symlinks=False):
                    stack.append(e.path)
                else:
                    total += e.stat(follow_symlinks=False).st_size
    return total


def runs(python: Path) -> bool:
    """A Python that was cut off half-way still has its file, but doesn't start."""
    try:
        return python.is_file() and subprocess.run([python, "-c", "import pip"], creationflags=NO_WINDOW, capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def set_options(forge_dir: Path, args: list[str]) -> None:
    """Writes the launch options, and keeps a copy of the file as it was."""
    bat = forge_dir / "webui-user.bat"
    text = bat.read_bytes().decode("utf-8", "surrogateescape")
    line = "set COMMANDLINE_ARGS=" + " ".join(f'"{a}"' if " " in a else a for a in args)
    if re.search(r'[\r\n%&|<>^]', line.removeprefix("set COMMANDLINE_ARGS=")):
        raise Trouble("refused")
    new, n = re.subn(r"(?im)^[ \t]*set[ \t]+\"?COMMANDLINE_ARGS=[^\r\n]*", lambda _: line, text, count=1)
    if not n:
        new = re.sub(r"(?im)^[ \t]*call[ \t]+webui\.bat", lambda m: f"{line}\r\n\r\n{m[0]}", text, count=1)
    if new != text:
        shutil.copyfile(bat, bat.with_name("webui-user.bat.before_forge_heart"))
        bat.write_bytes(new.encode("utf-8", "surrogateescape"))


class Setup:
    def __init__(self, forge: Forge, jobs: Jobs, extensions: Extensions):
        self.forge, self.store, self.jobs, self.extensions = forge, forge.store, jobs, extensions
        self.path = self.store.data / "setup.json"
        self.plan: dict = read_json(self.path, {})
        self.steps: dict[str, dict] = {}
        self.state = "paused" if self.plan and not self.plan.get("done") else "none"
        self.problem = ""
        self.task: asyncio.Task | None = None
        self.child: subprocess.Popen | None = None
        self.http = httpx.AsyncClient(headers={"User-Agent": "ForgeHeart/1.0"})
        self.log = self.store.data / "setup.log"
        self.caring: dict | None = None  # an update, a return or a repair under way
        self.latest: dict | None = None

    # ---- What the screens ask

    def look(self) -> dict:
        drives = []
        for d in disks():
            with contextlib.suppress(OSError):
                drives.append({"drive": d[:2], "free": shutil.disk_usage(d).free, "outside": outside(d)})
        best = max(drives, key=lambda d: (not d["outside"], d["free"]), default={"drive": "C:", "free": 0})
        home = next((d for d in drives if d["drive"] == "C:" and d["free"] > 40e9), best)
        return {"card": card(), "drives": drives, "folder": f"{home['drive']}\\Forge Heart" if home["drive"] != "C:" else str(Path.home() / "Forge Heart"), "found": self.store.settings["forge_dir"] if is_forge(self.store.forge_dir) else None,
                "models": [{k: m[k] for k in ("id", "name", "about", "size", "page")} for m in MODELS], "parts": PARTS}

    def out(self) -> dict:
        order = [s for s in STEPS if s != "extensions" or self.plan.get("extensions") or self.plan.get("packed")]
        order = [s for s in order if s not in ("model",) or self.plan.get("model") in {m["id"] for m in MODELS}]
        if self.plan.get("model") == "none":
            order = [s for s in order if s != "picture"]
        model = next((m for m in MODELS if m["id"] == self.plan.get("model")), None)
        return {"state": self.state, "problem": self.problem, "folder": self.plan.get("folder"), "model": model and model["name"], "version": self.plan.get("version"), "picture": self.plan.get("picture"),
                "steps": [{"id": s, "state": "waiting", **self.steps.get(s, {})} for s in order]}

    def begin(self, folder: str, model: str, own: str = "", extensions: list[str] = (), packed: list[str] = ()) -> None:
        if self.task and not self.task.done():
            raise Trouble("busy")
        to = Path(folder.strip().strip('"'))
        if not to.is_absolute() or not to.drive or to.parent == to or re.search(r"[%&^!;]", str(to)) or not str(to).isascii():
            raise Trouble("bad-folder")  # Forge's own scripts trip over these
        if any(str(to).lower().startswith(p.lower()) for p in (os.environ.get("ProgramFiles", "C:\\Program Files"), os.environ.get("SystemRoot", "C:\\Windows"))):
            raise Trouble("bad-folder")
        repo = to / "Forge Neo"
        if repo.exists() and any(repo.iterdir()) and self.plan.get("folder") != str(to):
            raise Trouble("not-empty")
        if model == "own" and not Path(own).is_dir():
            raise Trouble("bad-folder")
        need = PARTS + next((m["size"] for m in MODELS if m["id"] == model), 0)
        if free(to) < need + 1_500_000_000 and self.plan.get("folder") != str(to):
            raise Trouble("no-room")
        self.plan = {"folder": str(to), "model": model, "own": own if model == "own" else "", "extensions": [u for u in extensions if u.startswith("https://")][:30], "packed": [p for p in packed if p in self.extensions.packed]}
        self.go()

    def go(self) -> None:
        if not self.plan or (self.task and not self.task.done()):
            raise Trouble("busy")
        self.steps, self.problem, self.state = {}, "", "working"
        write_json(self.path, self.plan)
        self.task = asyncio.create_task(self.run())

    async def pause(self) -> None:
        self.state = "paused"
        if self.task:
            self.task.cancel()
        await asyncio.to_thread(self.end_child)

    def forget(self) -> None:
        """Back to the first page. What was already downloaded stays, for the next try."""
        if self.task and not self.task.done():
            raise Trouble("busy")
        self.plan, self.state, self.steps = {}, "none", {}
        self.path.unlink(missing_ok=True)

    # ---- The steps

    @property
    def folder(self) -> Path:
        return Path(self.plan["folder"])

    @property
    def repo(self) -> Path:
        return self.folder / "Forge Neo"

    @property
    def tools(self) -> Path:
        return self.folder / "tools"

    def set(self, step: str, state: str = "working", **more) -> None:
        self.steps[step] = {**self.steps.get(step, {}), "state": state, **more}

    def ticker(self, step: str):
        pace = Pace()
        return lambda done, total: self.set(step, done=done, total=total, rate=int(pace(done)))

    async def run(self) -> None:
        both: list[asyncio.Task] = []
        try:
            both = [asyncio.create_task(self.forge_itself()), asyncio.create_task(self.model())]
            await asyncio.gather(*both)
            await self.picture()
            self.plan["done"] = True
            write_json(self.path, self.plan)
            self.state = "done"
        except asyncio.CancelledError:
            if self.state != "paused":
                self.state = "paused"
        except Trouble as e:
            self.state, self.problem = "failed", e.code
        except Exception:
            log.exception("Setting up failed")
            self.state, self.problem = "failed", "unknown"
        finally:
            for t in both:
                t.cancel()
            await asyncio.to_thread(self.end_child)

    async def forge_itself(self) -> None:
        self.set("tools")
        await self.get_tools()
        self.set("tools", "done")

        self.set("forge")
        self.extensions.tools = self.tools
        if not is_forge(self.repo):
            await asyncio.to_thread(clear, self.repo)
            self.folder.mkdir(parents=True, exist_ok=True)
            await self.extensions.git("clone", "--quiet", "--branch", BRANCH, "--filter=blob:none", REPO, str(self.repo), timeout=1800)
        tag = await self.newest(self.repo)
        if tag and not self.plan.get("version"):
            await self.extensions.git("reset", "--quiet", "--hard", tag, cwd=self.repo)  # the last finished version, still on its own branch
        self.plan["version"] = (await self.name_of(self.repo)) or tag
        write_json(self.path, self.plan)
        args = ["--api", "--uv"]
        if self.store.settings["forge_port"] != 7860:
            args += ["--port", str(self.store.settings["forge_port"])]
        if self.plan.get("own"):
            args += self.models_in(Path(self.plan["own"]))
        from .tune import advise, suited  # it uses this module too

        args = suited(args, advise(await asyncio.to_thread(card), psutil.virtual_memory().total, args))
        await asyncio.to_thread(set_options, self.repo, args)
        self.store.set("tools", str(self.tools))
        self.set("forge", "done")

        self.set("python")
        if not await asyncio.to_thread(runs, self.repo / "venv" / "Scripts" / "python.exe"):
            await asyncio.to_thread(clear, self.repo / "venv")
            await self.do([self.uv, "venv", "venv", "--python", "3.13", "--managed-python", "--seed", "--clear"], "unknown")
        self.set("python", "done")

        if self.plan.get("extensions") or self.plan.get("packed"):
            self.store.settings["forge_dir"] = str(self.repo)
            self.set("extensions")
            for pid in self.plan.get("packed") or []:
                with contextlib.suppress(Trouble):  # already there from an earlier try
                    await self.extensions.add_packed(pid)
            for n, url in enumerate(self.plan["extensions"]):
                self.set("extensions", done=n, total=len(self.plan["extensions"]))
                try:
                    await self.extensions.install(url)
                except Trouble as e:
                    if e.code == "offline":
                        raise
            self.set("extensions", "done")
        await self.parts(self.repo)
        self.store.set("forge_dir", str(self.repo))
        self.store.set("installed_here", str(self.folder))

    async def get_tools(self) -> None:
        for name, (url, sha) in TOOLS.items():
            if (self.tools / name / ("uv.exe" if name == "uv" else "cmd/git.exe")).is_file():
                continue
            self.tools.mkdir(parents=True, exist_ok=True)
            z = await fetch(self.http, url, self.tools / f"{name}.zip", sha256=sha, tick=self.ticker("tools"))

            def unpack(z=z, to=self.tools / name):
                half = to.with_name(to.name + ".half")
                clear(half)
                with zipfile.ZipFile(z) as f:
                    f.extractall(half)
                clear(to)
                half.rename(to)
                z.unlink()

            await asyncio.to_thread(unpack)

    @property
    def uv(self) -> str:
        return str(self.tools / "uv" / "uv.exe")

    async def parts(self, repo: Path, step=None) -> None:
        """Forge's own launcher brings the rest: it knows which versions belong together. --exit ends it before it opens."""
        self.set("torch")
        cache, had = [self.tools / "cache", repo / "venv"], 0
        done = (repo / "venv/Lib/site-packages/torch").is_dir()
        if not done:
            had = await asyncio.to_thread(weigh, *cache)
        pace = Pace()

        async def watch():
            while True:
                text = self.tail()
                if done or re.search(r"Installing (packaging|gradio|requirements)", text):
                    self.set("torch", "done")
                    self.set("rest", "working")
                else:
                    got = min(0.98, max(0, await asyncio.to_thread(weigh, self.tools / "cache") - had) / TORCH_UNPACKED) * TORCH_DOWN
                    self.set("torch", done=int(got), total=TORCH_DOWN, rate=int(pace(int(got))))
                await asyncio.sleep(2)

        w = asyncio.create_task(watch())
        try:
            args = [a for a in options(repo)]
            await self.do([str(repo / "venv" / "Scripts" / "python.exe"), "launch.py", *args, "--exit"], "unknown", cwd=repo)
        finally:
            w.cancel()
        self.set("torch", "done")
        self.set("rest", "done")

    async def model(self) -> None:
        m = next((m for m in MODELS if m["id"] == self.plan.get("model")), None)
        if not m:
            return
        # Kept outside the repository's folder until Forge itself has arrived there.
        kept, final = self.folder / "downloads" / m["file"], self.repo / "models" / "Stable-diffusion" / m["file"]
        self.set("model", done=0, total=m["size"])
        if not final.is_file():
            if not kept.is_file():
                await fetch(self.http, f"{m['page']}/resolve/main/{m['file']}", kept, sha256=m["sha256"], size=m["size"], tick=self.ticker("model"))
            while not is_forge(self.repo):
                await asyncio.sleep(1)
            final.parent.mkdir(parents=True, exist_ok=True)
            await asyncio.to_thread(os.replace, kept, final)
            with contextlib.suppress(OSError):
                kept.parent.rmdir()
        self.set("model", "done", done=m["size"], total=m["size"])

    async def picture(self) -> None:
        if self.plan.get("model") == "none":
            return
        self.set("picture")
        await self.forge.start()
        for _ in range(900):
            if await self.forge.up(fresh=True):
                break
            if (await self.forge.state()).get("failed"):
                raise Trouble(self.why(self.forge.log))
            await asyncio.sleep(1)
        else:
            raise Trouble("no-start")
        have = (await self.forge.http.get("/sdapi/v1/sd-models", timeout=60)).json()
        if not have:
            raise Trouble("no-model")
        m = next((m for m in MODELS if m["id"] == self.plan.get("model")), {})
        mine = next((x["title"] for x in have if m and x["filename"].endswith(m["file"])), have[0]["title"])
        await self.forge.http.post("/sdapi/v1/options", json={"sd_model_checkpoint": mine}, timeout=120)
        # A plain landscape shows whether everything works, so what adds to the prompt stays out of this one.
        quiet = {k: v for i in self.plan.get("packed") or [] for k, v in self.extensions.packed.get(i, {}).get("quiet", {}).items()}
        plain = {"alwayson_scripts": quiet} if quiet else {}
        job = self.jobs.add("txt2img", {**FIRST, "steps": 26, "cfg_scale": 5, "sampler_name": "Euler a", "scheduler": "Automatic", "n_iter": 1, "batch_size": 1, "seed": -1, **m.get("first", {}), **plain}, {"id": "pc", "name": "This PC"})
        self.plan["picture"] = job["id"]
        while job["state"] in ("queued", "working"):
            await asyncio.sleep(0.5)
        if job["state"] != "done":
            raise Trouble("memory" if job.get("problem") == "memory" else "no-picture")
        self.set("picture", "done")

    # ---- Running things out of sight

    def env(self, repo: Path) -> dict:
        """As Forge's own start file leaves it: its tools and its own Python first."""
        keep = {k: v for k, v in os.environ.items() if k not in ("VIRTUAL_ENV", "PYTHONHOME", "PYTHONPATH", "NODEFAULTCURRENTDIRECTORYINEXEPATH")}
        own = {**keep, **self.forge.own_tools(self.tools)}
        return {**own, "VIRTUAL_ENV": str(repo / "venv"), "PATH": f"{repo / 'venv' / 'Scripts'}{os.pathsep}{own.get('PATH', '')}", "SD_WEBUI_RESTARTING": "1", "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1", "GIT_TERMINAL_PROMPT": "0"}

    async def do(self, cmd: list[str], code: str, cwd: Path | None = None) -> None:
        with open(self.log, "wb") as out:
            self.child = subprocess.Popen(cmd, cwd=cwd or self.repo, env=self.env(cwd or self.repo), stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
        while self.child.poll() is None:
            await asyncio.sleep(0.4)
        if self.child.returncode:
            why = self.why(self.log)
            raise Trouble(why if why != "unknown" else code)

    def end_child(self) -> None:
        if self.child and self.child.poll() is None:
            with contextlib.suppress(psutil.Error):
                p = psutil.Process(self.child.pid)
                doomed = [p, *p.children(recursive=True)]
                for q in doomed:
                    with contextlib.suppress(psutil.Error):
                        q.terminate()
                psutil.wait_procs(doomed, timeout=8)

    def tail(self, path: Path | None = None, n: int = 40000) -> str:
        try:
            return (path or self.log).read_bytes()[-n:].decode("utf-8", "replace")
        except OSError:
            return ""

    def why(self, path: Path) -> str:
        text = self.tail(path).lower()
        for pattern, code in ((r"update your gpu driver|older driver", "old-driver"), (r"not able to access any compute device|no kernel image", "no-card"), (r"no space left|os error 112|not enough space", "no-room"),
                              (r"error sending request|dns error|failed to fetch|connection (reset|refused|aborted)|timed out|getaddrinfo", "offline"), (r"being used by another process|os error 32", "in-use"), (r"access is denied|os error 5\b", "blocked")):
            if re.search(pattern, text):
                return code
        return "unknown"

    @staticmethod
    def models_in(folder: Path) -> list[str]:
        """A folder of models from another program: Forge reads them where they are."""
        root = folder / "models" if (folder / "models").is_dir() else folder
        out = []
        for option, names in (("--ckpt-dirs", ("Stable-diffusion", "checkpoints")), ("--lora-dirs", ("Lora", "loras")), ("--vae-dirs", ("VAE", "vae")), ("--text-encoder-dirs", ("text_encoder", "text_encoders", "clip"))):
            hit = next((root / n for n in names if (root / n).is_dir()), None)
            if hit:
                out += [option, hit.as_posix()]
        return out or ["--ckpt-dirs", folder.as_posix()]

    # ---- Looking after it

    async def newest(self, repo: Path) -> str:
        tags = (await self.extensions.git("tag", "--sort=-v:refname", cwd=repo)).split()
        return next((t for t in tags if re.fullmatch(r"v?\d+(\.\d+)+", t)), "")

    async def name_of(self, repo: Path) -> str:
        try:
            return re.sub(r"-\d+-g[0-9a-f]+$", "", await self.extensions.git("describe", "--tags", cwd=repo))
        except Trouble:
            return ""

    async def version(self, fresh: bool = False) -> dict:
        repo, git = self.store.forge_dir, self.extensions.git
        if not (repo / ".git").exists():
            return {"now": "", "newest": "", "same": True, "git": False}
        if fresh:
            await git("fetch", "--quiet", "--tags", "origin", BRANCH, cwd=repo, timeout=120)
            self.store.set("looked", int(time.time()))
        now, tag = await self.name_of(repo), await self.newest(repo)
        try:
            await git("merge-base", "--is-ancestor", tag, "HEAD", cwd=repo)
            same = True
        except Trouble:
            same = not tag
        before = self.store.settings.get("forge_before")
        at = int(await git("log", "-1", "--format=%ct", cwd=repo) or 0)
        return {"now": now, "at": at, "newest": tag, "same": same, "git": True, "looked": self.store.settings.get("looked"), "before": before and before["name"], "ours": self.store.settings.get("installed_here") or None,
                "page": f"{REPO}/commits/{BRANCH}", "caring": self.caring}

    def care(self, what: str) -> None:
        if self.caring and self.caring["state"] == "working":
            raise Trouble("busy")
        self.caring = {"what": what, "state": "working"}
        self.task = asyncio.create_task(self._care(what))

    async def _care(self, what: str) -> None:
        repo, git = self.store.forge_dir, self.extensions.git
        was = await self.forge.up(fresh=True)
        try:
            if was:
                await asyncio.to_thread(self.forge.stop)
                await asyncio.sleep(1)
            head, name = await git("rev-parse", "HEAD", cwd=repo), await self.name_of(repo)
            if what == "update":
                await git("fetch", "--quiet", "--tags", "origin", BRANCH, cwd=repo, timeout=300)
                await git("merge", "--quiet", "--ff-only", await self.newest(repo), cwd=repo)
                self.store.set("forge_before", {"commit": head, "name": name})
            elif what == "back":
                old = self.store.settings.get("forge_before")
                if not old:
                    raise Trouble("not-there")
                await git("reset", "--quiet", "--keep", old["commit"], cwd=repo)
                self.store.set("forge_before", None)
            elif what == "repair":
                await self.repair(repo)
            self.caring = {"what": what, "state": "done"}
        except Trouble as e:
            self.caring = {"what": what, "state": "failed", "problem": e.code}
        except Exception:
            log.exception("Looking after Forge failed")
            self.caring = {"what": what, "state": "failed", "problem": "unknown"}
        finally:
            if was:
                await self.forge.start()

    async def repair(self, repo: Path) -> None:
        """New parts in place of the old ones, which come back if it doesn't work out."""
        self.plan.setdefault("folder", str(Path(self.store.settings.get("tools") or self.store.data / "tools").parent))
        if free(repo) < PARTS + 1_500_000_000:
            raise Trouble("no-room")
        await self.get_tools()
        venv, old = repo / "venv", repo / "venv.before_repair"
        await asyncio.to_thread(clear, old)
        try:
            if venv.exists():
                await asyncio.to_thread(venv.rename, old)
        except OSError:
            raise Trouble("in-use") from None
        try:
            await self.do([self.uv, "venv", "venv", "--python", "3.13", "--managed-python", "--seed"], "unknown", cwd=repo)
            await self.parts(repo)
        except BaseException:
            await asyncio.to_thread(self.end_child)
            await asyncio.to_thread(clear, venv)
            if old.exists():
                await asyncio.to_thread(old.rename, venv)
            raise
        await asyncio.to_thread(clear, old)

    async def remove(self, keep: bool) -> None:
        """Only a Forge this app installed itself, in the folder it made."""
        folder = Path(self.store.settings.get("installed_here") or "")
        repo = folder / "Forge Neo"
        if not self.store.settings.get("installed_here") or self.store.forge_dir != repo or not is_forge(repo):
            raise Trouble("not-ours")
        if await self.forge.up(fresh=True):
            await asyncio.to_thread(self.forge.stop)
            await asyncio.sleep(1)

        def go():
            saved = folder / "Kept from Forge"
            if keep:
                saved.mkdir(exist_ok=True)
                for name in ("models", "output"):
                    if (repo / name).exists():
                        to, n = saved / name, 2
                        while to.exists():
                            to, n = saved / f"{name} {n}", n + 1
                        (repo / name).rename(to)
            clear(repo)
            clear(folder / "tools")
            with contextlib.suppress(OSError):
                folder.rmdir()

        try:
            await asyncio.to_thread(go)
        except OSError:
            raise Trouble("in-use") from None
        for name in ("installed_here", "tools", "forge_before"):
            self.store.set(name, None)
        self.store.set("forge_dir", "")
        self.plan, self.state = {}, "none"
        self.path.unlink(missing_ok=True)
