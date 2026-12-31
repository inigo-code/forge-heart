"""The queue. Jobs live here, not on the phone, so they finish while the phone sleeps."""
from __future__ import annotations

import asyncio
import base64
import contextlib
import ctypes
import io
import json
import logging
import re
import secrets
import time
from pathlib import Path

import httpx
from PIL import Image

from . import timed
from .downloads import Trouble
from .forge import Forge
from .library import read_infotext
from .pictures import Gone, Pictures
from .previews import Previews
from .store import Store, no_room, read_json, try_json

KEEP = 60
UPLOAD = re.compile(r'"upload": "([0-9a-f]{24})"')
EXT = {"PNG": "png", "JPEG": "jpg", "WEBP": "webp", "GIF": "gif", "AVIF": "avif"}
STATES = {"queued", "working", "done", "failed", "stopped"}
PROBLEMS = {"memory", "space", "missing", "lost", "interrupted", "picture", "adults-only", "unknown"}


def clean_job(raw: object) -> dict | None:
    """Keep old or interrupted queue files renderable on both clients."""
    def number(value: object, default: int = 0) -> int:
        try:
            return int(value)  # type: ignore[arg-type]
        except (TypeError, ValueError, OverflowError):
            return default

    if not isinstance(raw, dict) or not isinstance(raw.get("id"), str) or not raw["id"]:
        return None
    state = raw.get("state") if raw.get("state") in STATES else "done"
    images = [i for i in raw.get("images", []) if isinstance(i, dict) and isinstance(i.get("path"), str) and i["path"]] if isinstance(raw.get("images"), list) else []
    out = {
        **raw,
        "id": raw["id"],
        "kind": raw.get("kind") if raw.get("kind") in ("txt2img", "img2img", "extras") else "txt2img",
        "state": state,
        "made": number(raw.get("made")),
        "images": images,
        "prompt": str(raw.get("prompt") or ""),
        "width": raw.get("width") if isinstance(raw.get("width"), (int, float)) else None,
        "height": raw.get("height") if isinstance(raw.get("height"), (int, float)) else None,
        "count": max(1, number(raw.get("count"), 1)),
    }
    if not origin(out.get("source")):
        out.pop("source", None)
    if out.get("problem") not in PROBLEMS:
        out.pop("problem", None)
    return out


def origin(ref: object) -> dict | None:
    """The picture an upscale was made from, so the two can be laid over each other."""
    return ref if isinstance(ref, dict) and any(isinstance(ref.get(k), str) and ref[k] for k in ("key", "upload")) else None


def source_of(kind: str, payload: dict) -> dict:
    image = payload.get("image") if kind == "extras" else None
    ref = origin(image.get("$picture")) if isinstance(image, dict) else None
    return {"source": ref} if ref else {}


def same(payload: dict) -> dict:
    """Forge's own page turns "Use same ..." into nothing chosen before it draws. Its API doesn't, and fails on the words."""
    out = {k: v for k, v in payload.items() if not (k in ("hr_checkpoint_name", "hr_sampler_name", "hr_scheduler") and str(v).startswith("Use same"))}
    if out.get("enable_hr") and not isinstance(out.get("hr_additional_modules"), list):
        out["hr_additional_modules"] = ["Use same choices"]  # left out, Forge would drop the VAE and text encoder
    return out


class Pace:
    """How long a picture still takes, from its own steps. Forge counts from the moment it was asked, loading the model
    included, so its first guess for a picture of forty seconds was five minutes."""
    def __init__(self):
        self.of = None  # the job and the pass being timed
        self.rate = None

    def left(self, job: str, turn: int, part: float, now: float | None = None) -> float | None:
        now = time.monotonic() if now is None else now
        if not 0 < part < 1:
            return None
        if self.of is None or self.of[0] != job:
            self.rate = None
        if self.of != (job, turn) or part < self.seen[1]:  # a pass can be slower than the one before, so each is timed by itself
            self.of, self.first, self.seen = (job, turn), (now, part), (now, part)
        elif part > self.seen[1]:
            self.seen = (now, part)
            if now > self.first[0]:
                self.rate = (part - self.first[1]) / (now - self.first[0])
        return max(0.0, (1 - self.seen[1]) / self.rate - (now - self.seen[0])) if self.rate else None


class Jobs:
    def __init__(self, store: Store, forge: Forge, pictures: Pictures, addons: list = ()):
        self.store, self.forge, self.pictures, self.addons = store, forge, pictures, addons
        self.dir = store.data / "results"
        self.dir.mkdir(exist_ok=True)
        raw = read_json(store.data / "jobs.json", [])
        self.jobs: list[dict] = [j for item in (raw if isinstance(raw, list) else []) if (j := clean_job(item))]
        self.asks = store.data / "asked"  # what each job was asked to make, in a file of its own: some hold a lot of painted strokes
        self.asks.mkdir(exist_ok=True)
        self.payloads: dict[str, dict] = {}
        for j in self.jobs:
            asked = self.asked(j["id"])
            j["asked"] = asked is not None
            if asked and "source" not in j:  # from before 1.3.6
                j.update(source_of(j["kind"], asked["payload"]))
            if j["state"] == "queued" and asked:  # it goes on waiting where it was
                self.payloads[j["id"]] = asked["payload"]
            elif j["state"] in ("queued", "working"):
                j.update(state="failed", problem="interrupted")
        self.wake = asyncio.Event()
        self.unsaved = False
        self.room = lambda: True  # whether the drives can take another picture
        self.run_id, self.changes = secrets.token_hex(3), 0
        self._previews: Previews | None = None
        self.pace = Pace()

    @property
    def rev(self) -> str:
        """Another word each time something in the list changes, so a phone can ask for news instead of the whole list."""
        return f"{self.run_id}.{self.changes}"

    run_id, changes = "", 0

    def save(self):
        self.changes += 1
        for old in [j for j in self.jobs if j["state"] not in ("queued", "working")][:-KEEP]:
            self.forget(old["id"], save=False)
        self.write()

    def write(self) -> None:
        self.unsaved = not try_json(self.store.data / "jobs.json", self.jobs)

    def uploads(self) -> set[str]:
        """The pictures sent here that waiting jobs still need."""
        return set(UPLOAD.findall(json.dumps([self.payloads.get(j["id"]) for j in list(self.jobs) if j["state"] == "queued"])))

    def ask_file(self, jid: str) -> Path:
        return self.asks / f"{Path(jid).name}.json"

    def asked(self, jid: str) -> dict | None:
        """What a job was asked to make, and what Make was set to then."""
        kept = read_json(self.ask_file(jid), None)
        return kept if isinstance(kept, dict) and isinstance(kept.get("payload"), dict) else None

    def tidy(self) -> None:
        """Pictures kept here that no job in the list points at any more."""
        wanted = {Path(im["path"]).name for j in list(self.jobs) for im in list(j["images"]) if im.get("temp")}
        for p in self.dir.iterdir():
            with contextlib.suppress(OSError):
                if p.is_file() and p.name not in wanted and time.time() - p.stat().st_mtime > 3600:
                    p.unlink()
        known = {self.ask_file(j["id"]).name for j in list(self.jobs)}
        for p in self.asks.iterdir():
            with contextlib.suppress(OSError):
                if p.name not in known and time.time() - p.stat().st_mtime > 3600:
                    p.unlink()

    def find(self, jid: str) -> dict | None:
        return next((j for j in self.jobs if j["id"] == jid), None)

    def add(self, kind: str, payload: dict, by: dict | None = None, make: dict | None = None) -> dict:
        jid = secrets.token_hex(6)
        job = {"id": jid, "kind": kind, "state": "queued", "made": int(time.time()), "images": [],
               "prompt": str(payload.get("prompt") or "")[:2000], "width": payload.get("width"), "height": payload.get("height"),
               "count": int(payload.get("n_iter") or 1) * int(payload.get("batch_size") or 1), "by": by, "hires": bool(payload.get("enable_hr")), **source_of(kind, payload)}
        job["asked"] = try_json(self.ask_file(jid), {"payload": payload, "make": make or {}})
        self.jobs.append(job)
        self.payloads[jid] = payload
        self.save()
        self.wake.set()
        return job

    def again(self, jid: str, by: dict | None = None) -> dict | None:
        """The same once more, as it was asked then. One that came to nothing makes way for it."""
        old, asked = self.find(jid), self.asked(jid)
        if not old or not asked or old["state"] in ("queued", "working"):
            return None
        job = self.add(old["kind"], asked["payload"], by, asked.get("make"))
        if not old["images"]:
            self.forget(jid)
        return job

    def first(self, jid: str) -> bool:
        """Makes a waiting one the next."""
        job = self.find(jid)
        if not job or job["state"] != "queued":
            return False
        self.jobs.remove(job)
        self.jobs.insert(next((n for n, j in enumerate(self.jobs) if j["state"] == "queued"), len(self.jobs)), job)
        self.save()
        return True

    def back(self, jid: str) -> bool:
        """Puts one that was taken out of the queue back where it stood."""
        job = self.find(jid)
        if not job or job["state"] != "stopped" or job.get("started"):
            return False
        payload = self.payloads.get(jid) or (self.asked(jid) or {}).get("payload")
        if not payload:
            return False
        self.payloads[jid] = payload
        job["state"] = "queued"
        self.save()
        self.wake.set()
        return True

    def forget(self, jid: str, save: bool = True) -> bool:
        """Drops a finished job from the list. Images Forge saved in its output folder stay."""
        job = self.find(jid)
        if not job or job["state"] == "working":
            return False
        for im in job["images"]:
            if im.get("temp"):
                with contextlib.suppress(OSError):  # being looked at just now; tidying up takes it later
                    (self.dir / Path(im["path"]).name).unlink(missing_ok=True)
        self.jobs.remove(job)
        self.payloads.pop(jid, None)
        with contextlib.suppress(OSError):
            self.ask_file(jid).unlink(missing_ok=True)
        if save:
            self.save()
        return True

    async def stop(self, jid: str, skip: bool = False) -> bool:
        job = self.find(jid)
        if not job:
            return False
        if job["state"] == "queued":
            job["state"] = "stopped"  # what it was to make is kept, so it can be put back
            self.save()
        elif job["state"] == "working":
            if not skip:
                job["stopping"] = True
            await self.forge.http.post(f"/sdapi/v1/{'skip' if skip else 'interrupt'}")
        return True

    async def progress(self, job: dict, preview_id: int = -1) -> dict:
        if job["state"] != "working" or job["kind"] == "extras":
            return {}
        try:
            r, at = await asyncio.gather(
                self.forge.http.post("/internal/progress", json={"id_task": self.task(job), "id_live_preview": preview_id, "live_preview": preview_id >= -1}, timeout=8),
                self.forge.http.get("/sdapi/v1/progress?skip_current_image=true", timeout=8))
            s = at.json()["state"]
            told = r.json()
            told["eta"] = self.pace.left(job["id"], s["job_no"], told.get("progress") or 0)
            return {**told, "step": s["sampling_step"], "steps": s["sampling_steps"], "round": s["job_no"], "rounds": s["job_count"]}
        except (httpx.HTTPError, ValueError, KeyError):
            return {}

    @staticmethod
    def task(job: dict) -> str:
        return f"task(forgeheart-{job['id']})"

    AGAIN, SOON = 10, 2  # seconds until a full drive, or a Forge that is off, is looked at again
    held = False  # while the speed check has Forge to itself, new ones wait

    def preview_folder(self) -> Path | None:
        """Where Forge keeps TAESD decoders, when Forge's folder is known."""
        settings = getattr(self.store, "settings", None)
        raw = settings.get("forge_dir") if isinstance(settings, dict) else None
        if raw is None:
            raw = getattr(self.store, "forge_dir", None)
            if raw == Path("."):
                raw = None
        return Path(raw) / "models" / "VAE-taesd" if raw else None

    def previews(self, folder: Path) -> Previews:
        if self._previews is None or self._previews.folder != folder:
            self._previews = Previews(folder)
        return self._previews

    async def prepare_preview(self, payload: dict) -> dict:
        """Asks for the sharper TAESD preview when its decoders are ready, keeping RGB otherwise."""
        settings = payload.get("override_settings")
        if isinstance(settings, dict) and "show_progress_type" in settings:
            return payload
        folder = self.preview_folder()
        if folder is None:
            return payload
        try:
            if not await self.previews(folder).ok():
                return payload
        except Exception:
            logging.getLogger("forge_heart").exception("Could not prepare TAESD previews")
            return payload
        return {**payload, "override_settings": {**(settings if isinstance(settings, dict) else {}), "show_progress_type": "TAESD"}}

    async def warm_previews(self):
        folder = self.preview_folder()
        if folder is not None:
            try:
                await self.previews(folder).ok()
            except Exception:
                logging.getLogger("forge_heart").exception("Could not prepare TAESD previews")

    async def run(self):
        if self.preview_folder() is not None:
            self._warming = asyncio.create_task(self.warm_previews())
        while True:
            job = next((j for j in self.jobs if j["state"] == "queued"), None)
            if job is None or self.held:
                self.wake.clear()
                await self.wake.wait()
                continue
            if not await asyncio.to_thread(self.room):  # it goes on by itself once there is some again
                await self.rest(self.AGAIN)
                continue
            if not await self.forge.up():  # stopped, or not started yet: they wait for it
                await self.rest(self.SOON)
                continue
            if self.held or job["state"] != "queued" or job not in self.jobs:  # stopped while the drive was looked at
                continue
            await self.work(job)
            if job["state"] == "queued":  # Forge went just before it could be asked
                await self.rest(self.SOON)

    async def rest(self, seconds: float) -> None:
        """Waits a little, or until something in the queue changes."""
        self.wake.clear()
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(self.wake.wait(), seconds)

    async def work(self, job: dict):
        payload = given = self.payloads.pop(job["id"], None)
        if payload is None:
            job.update(state="failed", problem="interrupted")
            return self.save()
        job["state"], job["started"] = "working", time.time()
        self.save()
        self.awake(True)
        undo = []
        try:
            payload = await asyncio.to_thread(self.pictures.fill, payload)
            if job["kind"] == "txt2img":
                payload = same(payload)
            if job["kind"] == "extras":
                body = await self.post("extra-single-image", payload)
                images, info = [body["image"]], {}
            else:
                payload = await self.prepare_preview(payload)
                for a in self.addons:
                    if after := await a.before_job(payload):
                        undo.append(after)
                body = await self.post(job["kind"], {**payload, "save_images": True, "send_images": True, "force_task_id": self.task(job)})
                images, info = body["images"], json.loads(body["info"])
            finished = time.time()
            await asyncio.to_thread(self.keep, job, images, info)
            await asyncio.to_thread(self.time, job, finished, info.get("index_of_first_image") or 0, int(payload.get("batch_size") or 1))
            job["state"] = "stopped" if job.pop("stopping", False) else "done"
        except httpx.ConnectError:  # it never arrived, so nothing was made of it: it waits for Forge to come back
            job["state"], self.payloads[job["id"]] = "stopped" if job.get("stopping") else "queued", given
        except Gone:
            job["state"], job["problem"] = "failed", "picture"
        except Trouble as e:  # an extension's own helper said no
            job["state"], job["problem"] = "failed", e.code
        except httpx.HTTPStatusError as e:
            job["state"], job["problem"] = "failed", self.reason(e.response)
        except Exception as e:  # whatever went wrong ends this one only: the rest of the queue goes on
            if not isinstance(e, httpx.HTTPError):
                logging.getLogger("forge_heart").exception("A job failed")
            problem = "space" if no_room(e) else "lost" if not await self.forge.up(fresh=True) else "unknown"
            if problem == "lost" and (job.get("stopping") or self.forge.stopped_at >= job["started"]):  # Forge was stopped on purpose, so nothing went wrong
                job["state"] = "stopped"
            else:
                job["state"], job["problem"] = "failed", problem
        finally:
            self.awake(False)
            if job.get("problem") == "memory":  # what's left of it would be in the way of the next one
                with contextlib.suppress(httpx.HTTPError):
                    await self.forge.http.post("/sdapi/v1/unload-checkpoint", timeout=60)
            for after in undo:
                with contextlib.suppress(Exception):
                    await after()
            job.pop("stopping", None)
            if job["state"] == "queued":
                job.pop("started", None)
            else:
                job["ended"] = time.time()
            self.save()

    async def post(self, path: str, payload: dict) -> dict:
        r = await self.forge.http.post(f"/sdapi/v1/{path}", json=payload, timeout=httpx.Timeout(None, connect=5))
        r.raise_for_status()
        return r.json()

    @staticmethod
    def reason(r: httpx.Response) -> str:
        """A code the app turns into plain words. The raw error stays on the PC."""
        text = r.text[:4000].lower()
        if "out of memory" in text or "outofmemory" in text:
            return "memory"
        if "no space left" in text or "not enough space on the disk" in text:
            return "space"
        if "not found" in text or "no checkpoint" in text:
            return "missing"
        return "unknown"

    def awake(self, on: bool):
        if self.store.settings.get("keep_awake_while_working"):
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000001 if on else 0x80000000)

    def keep(self, job: dict, images: list[str], info: dict):
        """Points at the files Forge saved. Extras such as detector previews, which it doesn't save, are kept here."""
        texts = info.get("infotexts") or []
        fresh = self.recent(job["started"])
        for n, b64 in enumerate(images):
            raw = base64.b64decode(b64.split(",", 1)[-1])
            with Image.open(io.BytesIO(raw)) as im:
                w, h, fmt = im.width, im.height, EXT.get(im.format, "png")
                text = texts[n] if n < len(texts) else ""
            hit = next((p for p, t in fresh if t and t == text), None) if text else None
            if hit:
                fresh = [(p, t) for p, t in fresh if p != hit]
                entry = {"path": str(hit)}
            else:
                folder = self.dir
                if job["kind"] == "extras":
                    folder = self.forge.path(self.forge.options().get("outdir_extras_samples") or "output/extras-images")
                    folder.mkdir(parents=True, exist_ok=True)
                path = folder / f"{time.strftime('%Y%m%d-%H%M%S')}-{job['id']}-{n}.{fmt}"
                try:
                    path.write_bytes(raw)
                except OSError:
                    with contextlib.suppress(OSError):
                        path.unlink(missing_ok=True)  # half a picture
                    raise
                entry = {"path": str(path), **({"temp": True} if folder == self.dir else {})}
            job["images"].append({**entry, "width": w, "height": h, "info": text})

    def time(self, job: dict, finished: float, first: int, together: int) -> None:
        """How long each one took. Several, one after another, are told apart by when Forge saved them; ones drawn at once share a time."""
        rounds = max(1, -(-max(0, len(job["images"]) - first) // together))
        for im in job["images"]:
            if im.get("temp"):  # Forge kept no file of it, so there is no moment it was saved at
                self.say(im, (finished - job["started"]) / (1 if job["kind"] == "extras" else rounds))
        made = [(n, im, Path(im["path"])) for n, im in enumerate(job["images"]) if not im.get("temp")]
        if job["kind"] == "extras":
            ends = {0: finished}
        else:
            ends = {}
            for n, _, p in made:
                if n >= first:
                    ends[(n - first) // together] = max(ends.get((n - first) // together, 0), p.stat().st_mtime)
        before = job["started"]
        spent = {}
        for r in sorted(ends):
            spent[r], before = ends[r] - before, ends[r]
        for n, im, p in made:
            seconds = finished - job["started"] if n < first else spent.get((n - first) // together, 0)
            if seconds >= 0.05:
                self.say(im, seconds)

    def say(self, im: dict, seconds: float) -> None:
        im["took"] = round(seconds, 1)
        with contextlib.suppress(OSError, ValueError, SyntaxError):
            if timed.write(Path(im["path"]), im["info"], seconds) and im["info"]:
                im["info"] = timed.with_time(im["info"], seconds)

    def recent(self, since: float) -> list[tuple[Path, str]]:
        out = []
        o = self.forge.options()
        for key in ("outdir_samples", "outdir_txt2img_samples", "outdir_img2img_samples", "outdir_grids", "outdir_txt2img_grids", "outdir_img2img_grids"):
            if not o.get(key):
                continue
            root = self.forge.path(o[key])
            for folder in [root, *(d for d in (root.iterdir() if root.is_dir() else []) if d.is_dir() and d.stat().st_mtime >= since - 5)]:
                if folder.is_dir():
                    out += [p for p in folder.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".avif") and p.stat().st_mtime >= since - 2]
        # Beside a large PNG, Forge leaves a lighter JPG of the same name. The original is the one to point at.
        return [(p, read_infotext(p)) for p in sorted(dict.fromkeys(out), key=lambda p: p.suffix.lower() != ".png")]
