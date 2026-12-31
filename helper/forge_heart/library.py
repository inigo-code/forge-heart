"""Models, LoRAs, tags, wildcards and the gallery, in phone-sized pieces."""
from __future__ import annotations

import asyncio
import base64
import contextlib
import csv
import datetime
import hashlib
import json
import os
import re
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageOps
from send2trash import send2trash

from .forge import Forge
from .kept import Favourites
from .store import Store, read_json, try_json

IMAGES = {".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif"}
MEDIA = IMAGES | {".mp4", ".webm"}
# Beside a large PNG, Forge leaves a lighter copy of the same name. The PNG is the one to show.
_IMAGE_RANK = {".png": 0, ".jpg": 1, ".jpeg": 2, ".webp": 3, ".avif": 4, ".gif": 5}


def read_infotext(path: Path) -> str:
    try:
        with Image.open(path) as im:
            if text := im.info.get("parameters"):
                return text
            exif = im.getexif().get_ifd(0x8769).get(0x9286) if im.format in ("JPEG", "WEBP", "AVIF") else None
        if isinstance(exif, bytes):
            head, body = exif[:8], exif[8:]
            return body.decode("utf-16-be" if head.startswith(b"UNICODE") else "utf-8", "ignore").strip("\0")
        return exif or ""
    except (OSError, ValueError, SyntaxError):
        return ""


def read_saved_text(path: Path) -> str:
    """The prompt in this file, or in the PNG or JPG saved beside it under the same name."""
    text = read_infotext(path)
    if text.strip():
        return text
    return next((got for q in copies(path) if (got := read_infotext(q)).strip()), text)


def copies(path: Path) -> list[Path]:
    """The same picture in another format, saved beside it under the same name."""
    here = path.suffix.lower()
    return [q for ext in _IMAGE_RANK if ext != here and (q := path.with_suffix(ext)).is_file()] if here in IMAGES else []


def _one_picture(rows: list) -> list:
    """One row per picture. A PNG and a JPG of the same name count as the PNG. Videos stay separate."""
    best: dict[str, tuple] = {}
    for row in rows:
        path = row[1].lower()
        name, ext = os.path.splitext(path)
        rank = _IMAGE_RANK.get(ext)
        key, rank = (path, 0) if rank is None else (name, rank)
        had = best.get(key)
        if had is None or rank < had[0]:
            best[key] = (rank, row)
    return [row for _, row in best.values()]


BASES = [(r"(sd|stable.?diffusion).?xl", "SDXL 1.0"), (r"(sd|stable.?diffusion).?v?1", "SD 1.5"), (r"(sd|stable.?diffusion).?v?2", "SD 2.1"), (r"flux", "Flux.1")]


def spelled(base: str | None) -> str | None:
    """Trainers each write the same model their own way. This is how Civitai writes it."""
    return next((to for pattern, to in BASES if re.match(pattern, str(base), re.I)), base) if base else base


class Damaged(Exception):
    """A picture that is there but can't be read."""


class Library:
    def __init__(self, store: Store, forge: Forge):
        self.store, self.forge = store, forge
        self.thumbs = store.data / "thumbs"
        self.thumbs.mkdir(exist_ok=True)
        self.cache: dict[str, tuple[int, list]] = {}
        self.tags: list[tuple[str, int, int, str]] | None = None
        self.sizes: dict[tuple[str, float], tuple[int, int]] = {}
        self.cards: dict[str, dict] = read_json(store.data / "cards.json", {})
        self.pool = ThreadPoolExecutor(8, "cards")
        self.painters = ThreadPoolExecutor(4, "thumbs")  # a page of large pictures opened at once would fill the memory
        self.dirs: dict[str, tuple[int, list, list]] = {}
        self.texts: dict[tuple[str, float], str] = {}
        self.favourites = Favourites(store.data)
        self._folders: tuple[float, dict, dict] = (0.0, {}, {})
        self.locks: dict[str, asyncio.Lock] = {}
        self.asked = time.time()  # when something was last searched for
        self.damaged: dict[str, int] = {}  # previews that can't be read, and when each was last changed

    # Models
    async def models(self, kind: str, refresh: bool = False) -> list[dict]:
        if refresh:
            await self.forge.http.post({"loras": "/sdapi/v1/refresh-loras", "checkpoints": "/sdapi/v1/refresh-checkpoints",
                                        "embeddings": "/sdapi/v1/refresh-embeddings", "modules": "/sdapi/v1/refresh-vae"}[kind], timeout=120)
        async with self.locks.setdefault(kind, asyncio.Lock()):
            boot, items = self.cache.get(kind, (-1, []))
            if refresh or boot != self.forge.boot:
                if kind != "loras":
                    self.cache.pop("paths-" + kind, None)
                items = await getattr(self, "_" + kind)()
                self.cache[kind] = (self.forge.boot, items)
            return items

    async def make_cards(self, wanted: list[tuple[str, str, dict]]) -> list[dict]:
        loop = asyncio.get_running_loop()
        out = await asyncio.gather(*(loop.run_in_executor(self.pool, lambda w=w: self.card(w[0], w[1], **w[2])) for w in wanted))
        await asyncio.to_thread(try_json, self.store.data / "cards.json", dict(self.cards))
        return list(out)

    async def listed(self, what: str):
        """One of Forge's lists. Just after Forge starts, the page answers a little before the lists do."""
        for wait in (1, 2, 3, 4, 5, 0):
            r = await self.forge.http.get(f"/sdapi/v1/{what}", timeout=60)
            if r.status_code == 200 or not wait:
                break
            await asyncio.sleep(wait)
        r.raise_for_status()
        return await asyncio.to_thread(r.json)

    async def _loras(self):
        raw = await self.listed("loras")
        self.cache["paths-loras"] = (self.forge.boot, [{"name": x["name"], "path": x["path"]} for x in raw])
        meta = [(x, x.get("metadata") or {}) for x in raw]
        out = await self.make_cards([(x["path"], x["name"], {"alias": x.get("alias"), "base": m.get("ss_base_model_version") or m.get("modelspec.architecture")})
                                     for x, m in meta])
        return sorted(out, key=lambda i: i["name"].lower())

    async def _checkpoints(self):
        raw = await self.listed("sd-models")
        return await self.make_cards([(x["filename"], x["model_name"], {"title": x["title"]}) for x in raw])

    async def _modules(self):
        raw = await self.listed("sd-modules")
        return [{"name": x["model_name"], "path": x["filename"]} for x in raw]

    async def _embeddings(self):
        raw = await self.listed("embeddings")
        root = self.forge.store.forge_dir / "models" / "embeddings"
        files = {p.stem: p for p in root.rglob("*") if p.suffix in (".pt", ".safetensors", ".bin")} if root.is_dir() else {}
        names = [(n, True) for n in raw["loaded"]] + [(n, False) for n in raw["skipped"]]
        names.sort(key=lambda t: t[0].lower())
        cards = {c["name"]: c for c in await self.make_cards([(str(files[n]), n, {}) for n, _ in names if n in files])}
        return [{**cards.get(n, {"name": n}), "fits": ok} for n, ok in names]

    def card(self, filename: str, name: str, **extra) -> dict:
        """One model's card. Reused until the model or one of the notes beside it changes."""
        p = Path(filename)
        stamp = []
        for q in (p, p.with_suffix(".json"), p.with_suffix(".civitai.info"), p.with_suffix(".info")):
            try:
                stamp.append(q.stat().st_mtime_ns)
            except OSError:
                stamp.append(0)
        old = self.cards.get(filename)
        if old and old["stamp"] == stamp and old["card"]["name"] == name and old["card"]["preview"] == (self.preview(p) is not None):
            return old["card"]
        made = self._card(p, name, **extra)
        self.cards[filename] = {"stamp": stamp, "card": made}
        return made

    def _card(self, p: Path, name: str, **extra) -> dict:
        user = read_json(p.with_suffix(".json"), {})
        civ = read_json(p.with_suffix(".civitai.info"), {}) or read_json(p.with_suffix(".info"), {})
        user, civ = user if isinstance(user, dict) else {}, civ if isinstance(civ, dict) else {}
        words = user.get("activation text") or ", ".join(w.strip(" ,") for w in civ.get("trainedWords") or [])
        out = {"name": name, "words": words, "negative": user.get("negative text") or "", "weight": user.get("preferred weight") or 0,
               "notes": user.get("notes") or "", "about": (user.get("description") or "")[:600],
               "base": civ.get("baseModel") or spelled(extra.pop("base", None)), "model": (civ.get("model") or {}).get("name"),
               "folder": p.parent.name,
               "preview": self.preview(p) is not None}
        try:
            out["size"], out["added"] = p.stat().st_size, int(p.stat().st_mtime)
        except OSError:
            pass
        return {**out, **{k: v for k, v in extra.items() if v and k != "base"}}

    def preview(self, p: Path) -> Path | None:
        return next((q for s in (".preview.png", ".png", ".preview.jpg", ".jpg", ".preview.jpeg", ".jpeg", ".preview.webp", ".webp")
                     if (q := p.with_name(p.stem + s)).is_file() and not self.is_damaged(q)), None)

    def is_damaged(self, q: Path) -> bool:
        at = self.damaged.get(str(q))
        return at is not None and at == q.stat().st_mtime_ns  # a new picture in its place is looked at again

    async def without(self, kind: str, name: str, damaged: Path) -> Path | None:
        """The next preview beside the model once one turns out damaged. With none left, the list stops promising one."""
        self.damaged[str(damaged)] = damaged.stat().st_mtime_ns
        left = await self.preview_of(kind, name)
        if not left:
            for card in self.cache.get(kind, (0, []))[1]:
                if card["name"] == name:
                    card["preview"] = False
        return left

    async def preview_of(self, kind: str, name: str) -> Path | None:
        path = await self.path_of(kind, name)
        return self.preview(path) if path else None

    async def path_of(self, kind: str, name: str) -> Path | None:
        return next((Path(x["path"]) for x in await self._paths(kind) if x["name"] == name), None)

    async def _paths(self, kind: str) -> list[dict]:
        key = "paths-" + kind
        boot, items = self.cache.get(key, (-1, []))
        if boot != self.forge.boot:
            if kind == "loras":
                await self.models("loras")
                return self.cache[key][1]
            elif kind == "checkpoints":
                items = [{"name": x["model_name"], "path": x["filename"]} for x in await self.listed("sd-models")]
            else:
                root = self.store.forge_dir / "models" / "embeddings"
                items = [{"name": p.stem, "path": str(p)} for p in root.rglob("*") if p.is_file()]
            self.cache[key] = (self.forge.boot, items)
        return items

    # Pictures
    def thumb(self, path: Path, width: int, exact: bool = False) -> Path:
        """A smaller copy. `exact` is for one picture shown large: as wide as it stands on that screen, so nothing shrinks it a second time."""
        width = max(240, min(2560, width)) if exact else min((240, 480, 960, 1440, 1920), key=lambda w: abs(w - width))
        st = path.stat()
        out = self.thumbs / (hashlib.sha1(f"{path}|{st.st_mtime_ns}|{st.st_size}|{width}{'x' * exact}".encode()).hexdigest() + ".webp")
        if not out.exists():
            try:
                with Image.open(path) as im:
                    im.draft("RGB", (width * 2, width * 4) if exact else (width, width * 2))
                    im = ImageOps.exif_transpose(im)
                    im = im.convert("RGBA" if "A" in im.getbands() else "RGB")
                    im.thumbnail((width, width * 3), Image.Resampling.LANCZOS if exact else Image.Resampling.BICUBIC, reducing_gap=None if exact else 2.0)
            except (FileNotFoundError, PermissionError):  # gone or in use, which says nothing about the picture
                raise
            except (OSError, ValueError, SyntaxError) as e:
                raise Damaged(path) from e
            tmp = out.with_suffix(f".{os.getpid()}.{id(im)}.tmp")
            try:
                im.save(tmp, "WEBP", quality=95 if exact else 90 if width >= 960 else 82, method=3)
            except OSError:
                with contextlib.suppress(OSError):
                    tmp.unlink(missing_ok=True)
                raise
            try:
                os.replace(tmp, out)
            except PermissionError:  # two asked at once, and the other one's copy is being read
                tmp.unlink(missing_ok=True)
                if not out.exists():
                    raise
        return out

    SMALL_MOST = 600 * 1024 * 1024
    SMALL_LOW = 100 * 1024 * 1024  # while the drive is low on room

    def tidy(self, most: int = SMALL_MOST) -> None:
        """Small copies are only there for speed. Past a size the oldest go, and are made again if they're looked at."""
        files = []
        for e in os.scandir(self.thumbs):
            try:
                files.append((e.stat().st_mtime, e.stat().st_size, e.path))
            except OSError:
                pass
        total = sum(size for _, size, _ in files)
        full = total > most
        for at, size, path in sorted(files):
            half_made = path.endswith(".tmp") and time.time() - at > 3600
            if full and total > most * 0.8 or half_made:
                with contextlib.suppress(OSError):
                    os.unlink(path)
                    total -= size

    def rest(self, after: float = 3600) -> None:
        """Lets go of what's only held to be quick: the words of every picture, the list of tags, and models that aren't there any more."""
        if time.time() - self.asked > after:
            self.texts.clear()
            self.tags = None
        for folder in list(self.dirs):
            if not os.path.isdir(folder):
                self.dirs.pop(folder, None)
        for file in list(self.cards):
            if not os.path.exists(file):
                self.cards.pop(file, None)

    @staticmethod
    def measure(path: Path) -> tuple[int, int]:
        try:
            with Image.open(path) as im:
                return im.size
        except (OSError, ValueError):
            return 0, 0  # a video

    def folders(self) -> dict[str, Path]:
        o, (at, had, known) = self.forge.options(), self._folders
        if had is o and time.time() - at < 10:
            return known
        names = {"txt2img": "outdir_txt2img_samples", "img2img": "outdir_img2img_samples", "extras": "outdir_extras_samples",
                 "txt2img-grids": "outdir_txt2img_grids", "img2img-grids": "outdir_img2img_grids", "videos": "outdir_videos", "saved": "outdir_save"}
        found = {}
        for name, key in names.items():
            shared = o.get("outdir_grids") if "grids" in name else o.get("outdir_samples") if name in ("txt2img", "img2img", "extras") else None
            value = shared or o.get(key)
            if value and self.forge.path(value).is_dir():
                found[name] = self.forge.path(value).resolve()
        self._folders = (time.time(), o, found)
        return found

    @staticmethod
    def key(path: Path) -> str:
        return base64.urlsafe_b64encode(str(path).encode()).decode().rstrip("=")

    def open(self, key: str) -> Path | None:
        """Only files inside Forge's output folders or the helper's own results can be reached."""
        try:
            path = Path(base64.urlsafe_b64decode(key + "=" * (-len(key) % 4)).decode()).resolve()
        except (ValueError, OSError):
            return None
        roots = [*self.folders().values(), (self.store.data / "results").resolve()]
        if path.suffix.lower() in MEDIA and path.is_file() and any(path.is_relative_to(r) for r in roots):
            return path
        return None

    EVERYTHING = ("txt2img", "img2img", "extras", "videos")

    def _found(self, folder: str) -> list[tuple[float, str, Path]]:
        """Every picture of a folder, or of the ones Forge makes pictures into, newest first."""
        if folder == "favourites":
            rows = [(t, p, Path(p).parent) for t, p in self.favourites.found()]
        else:
            all_, rows = self.folders(), []
            for root in {all_[f] for f in (self.EVERYTHING if folder == "all" else (folder,)) if f in all_}:
                stack = [str(root)]
                while stack:
                    files, dirs = self._look(stack.pop())
                    rows += [(t, p, root) for t, p in files]
                    stack += dirs
        return sorted(_one_picture(rows), reverse=True, key=lambda x: x[:2])

    def _look(self, folder: str) -> tuple[list[tuple[float, str]], list[str]]:
        """The pictures and folders in one folder. Windows notes when something was last added to or taken from a folder, so one that
        is as it was isn't read again."""
        try:
            stamp = os.stat(folder).st_mtime_ns
            had = self.dirs.get(folder)
            if had and had[0] == stamp:
                return had[1], had[2]
            files, dirs = [], []
            for e in os.scandir(folder):
                if e.is_dir(follow_symlinks=False):
                    dirs.append(e.path)
                elif os.path.splitext(e.name)[1].lower() in MEDIA:
                    files.append((e.stat().st_mtime, e.path))
        except OSError:  # it went away in between
            self.dirs.pop(folder, None)
            return [], []
        if time.time_ns() - stamp > 3e9:  # one still being filled may change again within the same tick of the clock
            self.dirs[folder] = (stamp, files, dirs)
        return files, dirs

    def _text(self, at: float, path: str) -> str:
        """What a picture says about itself, for the search. Kept, because every letter typed asks for all of them again."""
        self.asked = time.time()
        text = self.texts.get((path, at))
        if text is None:
            text = read_saved_text(Path(path)).lower()[:6000]
            if len(self.texts) > 12000:
                self.texts.clear()
            self.texts[path, at] = text
        return text

    def _searched(self, found: list, words: list[str]):
        for n in range(0, len(found), 64):
            part = found[n:n + 64]
            for x, text in zip(part, self.pool.map(lambda x: self._text(x[0], x[1]), part)):
                if all(w in text for w in words):
                    yield x

    def tally(self, folder: str) -> dict:
        """How many pictures there are, by folder and by day."""
        days = Counter(datetime.date.fromtimestamp(t).isoformat() for t, _, _ in self._found(folder))
        return {"folders": {f: len(self._found(f)) for f in ("all", "favourites", *self.folders())}, "days": sorted(days.items(), reverse=True)}

    def gallery(self, folder: str, before: float | None, limit: int, search: str = "", sizes: bool = False) -> dict:
        found = [x for x in self._found(folder) if before is None or x[0] < before]
        items, last, words = [], None, search.lower().split()
        for t, p, root in self._searched(found, words) if words else found:
            path = Path(p)
            item = {"key": self.key(path), "name": path.name, "at": t, "day": path.parent.name if path.parent != root else "", "video": path.suffix.lower() in (".mp4", ".webm")}
            if p in self.favourites:
                item["fav"] = True
            if sizes:
                if (p, t) not in self.sizes:
                    if len(self.sizes) > 40000:
                        self.sizes.clear()
                    self.sizes[p, t] = (0, 0) if item["video"] else self.measure(path)
                item["width"], item["height"] = self.sizes[p, t]
            items.append(item)
            last = t
            if len(items) >= limit:
                break
        return {"items": items, "next": last if len(items) >= limit else None, "total": len(found)}

    def recycle(self, paths: list[Path]) -> list[Path]:
        """Moves pictures to the Recycle Bin, and says which went. The lighter copies saved beside one go with it, or they'd take its place."""
        went = []
        for p in paths:
            if p in went:  # it went as the copy of another
                continue
            with contextlib.suppress(OSError):
                send2trash(str(p))
                went.append(p)
                for copy in copies(p):
                    with contextlib.suppress(OSError):
                        send2trash(str(copy))
                        went.append(copy)
        self.favourites.put(went, False)
        return went

    # Words
    def find_tags(self, q: str, limit: int = 12) -> list[dict]:
        self.asked, known = time.time(), self.tags
        if known is None:
            name = self.forge.options().get("tac_tagFile") or "danbooru.csv"
            path = self.store.forge_dir / "extensions" / "a1111-sd-webui-tagcomplete" / "tags" / Path(name).name
            known = []
            if path.is_file():
                with open(path, encoding="utf-8", newline="") as f:
                    for row in csv.reader(f):
                        if len(row) >= 3 and row[2].isdigit():
                            known.append((row[0], int(row[1] or 0), int(row[2]), row[3] if len(row) > 3 else ""))
                known.sort(key=lambda t: -t[2])
            self.tags = known
        q = re.sub(r"\s+", "_", q.strip().lower())
        if len(q) < 2:
            return []
        starts, inside, alias = [], [], []
        for t in known:
            if t[0].startswith(q):
                starts.append((t, None))
                if len(starts) >= limit:
                    break
            elif len(inside) < limit and q in t[0]:
                inside.append((t, None))
            elif len(alias) < limit and q in t[3]:
                hit = next((a for a in t[3].split(",") if a.startswith(q)), None)
                if hit:
                    alias.append((t, hit))
        return [{"tag": t[0], "type": t[1], "count": t[2], **({"alias": a} if a else {})} for t, a in (starts + alias + inside)[:limit]]

    def wildcards(self) -> list[str]:
        root = self.store.forge_dir / "extensions" / "sd-dynamic-prompts" / "wildcards"
        return sorted(str(p.relative_to(root).with_suffix("")).replace("\\", "/") for p in root.rglob("*.txt")) if root.is_dir() else []
