"""Finds models on Civitai and puts them where Forge looks. It asks nothing of Civitai until its owner has given it a key."""
from __future__ import annotations

import asyncio
import json
import os
import re
import shlex
from pathlib import Path

import httpx

from .downloads import Trouble, fetch, free
from .store import Store, write_json
from .vault import Vault

BASE = os.environ.get("FORGE_HEART_CIVITAI") or "https://civitai.com"
# What Civitai calls it, where Forge keeps it, and the launch option that names other folders for it.
KINDS = {
    "LORA": ("Lora", "--lora-dir"), "LoCon": ("Lora", "--lora-dir"), "DoRA": ("Lora", "--lora-dir"), "Checkpoint": ("Stable-diffusion", "--ckpt-dir"),
    "TextualInversion": ("embeddings", "--embeddings-dir"), "VAE": ("VAE", "--vae-dir"), "Upscaler": ("ESRGAN", "--esrgan-models-path"), "Controlnet": ("ControlNet", "--controlnet-dir"),
}
SHELF = {"Lora": "loras", "Stable-diffusion": "checkpoints", "embeddings": "embeddings", "VAE": "modules"}
SORTS = {"best": "Highest Rated", "most": "Most Downloaded", "new": "Newest"}
SAFE = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')
IMAGE = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}


# What Forge can load. The first two can hold no program.
PLAIN, READS = (".safetensors", ".sft"), (".safetensors", ".sft", ".gguf", ".ckpt", ".pt", ".pth")


def small(i: dict, width: int = 450, light: bool = True) -> str:
    """Civitai resizes its pictures by their address, and gives a still of a video the same way. A light one is less than half the size."""
    film = i.get("type") == "video"
    url = re.sub(r"/[^/]*=[^/]*(?=/[^/]*$)", f"/{'anim=false,transcode=true,' if film else ''}width={width}{',optimized=true' if light else ''}", i["url"])
    return re.sub(r"\.\w+$", ".jpeg", url) if film else url


def stills(v: dict) -> list[dict]:
    """Its pictures in the maker's order, and a still of each video."""
    return [i for i in v.get("images") or [] if i.get("url") and i.get("type", "image") in ("image", "video")]


def refused(r: httpx.Response) -> bool:
    """Whether it's the key that was turned down. A guard page in front of Civitai answers 403 too, and says nothing about the key."""
    return r.status_code == 401 or (r.status_code == 403 and "json" in r.headers.get("content-type", ""))


def options(forge_dir: Path) -> list[str]:
    """The launch options as they stand in webui-user.bat."""
    try:
        text = (forge_dir / "webui-user.bat").read_text("utf-8", "replace")
    except OSError:
        return []
    found = re.findall(r"^\s*set\s+\"?COMMANDLINE_ARGS=(.*?)\"?\s*$", text, re.I | re.M)
    try:
        return [a.strip('"') for a in shlex.split(found[-1].replace("%COMMANDLINE_ARGS%", ""), posix=False)] if found else []
    except ValueError:
        return []


class Civitai:
    def __init__(self, store: Store):
        self.store = store
        self.vault = Vault(store.data / "civitai.key")
        self.http = httpx.AsyncClient(base_url=BASE, timeout=httpx.Timeout(40, connect=12), headers={"User-Agent": "ForgeHeart/1.0"})

    def _auth(self) -> dict:
        key = self.vault.read()
        if not key:
            raise Trouble("no-key")
        return {"Authorization": f"Bearer {key}"}

    async def ask(self, path: str, **params) -> dict:
        try:
            r = await self.http.get(f"/api/v1/{path}", params=params, headers=self._auth())
        except httpx.HTTPError:
            raise Trouble("offline") from None
        if refused(r):
            raise Trouble("bad-key")
        if r.status_code == 404:
            raise Trouble("not-there")
        if r.status_code in (403, 429) or r.status_code >= 500:
            raise Trouble("site-busy")
        if r.status_code >= 400:
            raise Trouble("unknown")
        try:
            return r.json()
        except ValueError:
            raise Trouble("site-busy") from None

    async def connect(self, key: str) -> None:
        """Keeps a key only once Civitai has accepted it."""
        key = key.strip()
        if not re.fullmatch(r"[\x21-\x7e]{16,200}", key):
            raise Trouble("bad-key")
        try:
            r = await self.http.get("/api/v1/me", headers={"Authorization": f"Bearer {key}"})
        except httpx.HTTPError:
            raise Trouble("offline") from None
        if refused(r):
            raise Trouble("bad-key")
        if r.status_code >= 400:
            raise Trouble("site-busy")
        self.vault.write(key)

    # Folders
    def roots(self, kind: str) -> list[Path]:
        folder, option = KINDS.get(kind, KINDS["LORA"])
        home, given = self.store.forge_dir / "models" / folder, []
        args = options(self.store.forge_dir)
        for n, a in enumerate(args):
            name, _, value = a.partition("=")
            if name.rstrip("s") == option.rstrip("s"):
                value = value or (args[n + 1] if n + 1 < len(args) else "")
                if value:
                    given.append(Path(value) if Path(value).is_absolute() else self.store.forge_dir / value)
        return [p for p in dict.fromkeys([*given, home]) if p.is_dir() or p == home]

    def places(self, kind: str) -> list[dict]:
        out = []
        for n, root in enumerate(self.roots(kind)):
            room = free(root)
            inside = sorted((p for p in root.rglob("*") if p.is_dir() and not p.name.startswith(".")), key=lambda p: str(p).lower())[:200] if root.is_dir() else []
            out += [{"id": f"{n}/{p.relative_to(root).as_posix()}" if p != root else str(n), "name": p.relative_to(root).as_posix() if p != root else root.name, "drive": root.drive, "top": p == root, "free": room} for p in [root, *inside]]
        return out

    def place(self, kind: str, pid: str) -> Path:
        n, _, inside = pid.partition("/")
        roots = self.roots(kind)
        if not n.isdigit() or int(n) >= len(roots):
            raise Trouble("not-there")
        root = roots[int(n)].resolve()
        to = (root / inside).resolve()
        if not to.is_relative_to(root):
            raise Trouble("not-there")
        return to

    def mine(self, kind: str) -> set[str]:
        return {p.stem.lower() for root in self.roots(kind) if root.is_dir() for p in root.rglob("*") if p.suffix.lower() in READS}

    # Looking
    @staticmethod
    def file(version: dict, kind: str = "") -> dict | None:
        """The model itself, in the format that can hold no program. Others only when Civitai's own checks passed."""
        files = [f for f in version.get("files") or [] if str(f.get("name", "")).lower().endswith(READS)]
        # A checkpoint may come with its VAE and text encoder. Those are never taken for the model.
        files = [f for f in files if f.get("type") in ("Model", "Pruned Model", "Diffusion Model", None)] or [f for f in files if f.get("type") in ("VAE", "Negative") and kind != "Checkpoint"]
        some = [f for f in files if f["name"].lower().endswith(PLAIN)] or [f for f in files if f.get("pickleScanResult") == "Success" and f.get("virusScanResult") == "Success"]
        return next((f for f in some if f.get("primary")), some[0] if some else None)

    def version(self, v: dict, kind: str, mine: set[str], mature: bool) -> dict:
        f, paid = self.file(v, kind), v.get("paidAccess") if isinstance(v.get("paidAccess"), dict) else {}
        pics = [i for i in stills(v) if mature or (i.get("nsfwLevel") or 99) <= 1]
        return {"id": v["id"], "name": v.get("name") or "", "base": v.get("baseModel"), "words": ", ".join(w.strip(" ,") for w in v.get("trainedWords") or []),
                "file": f and f.get("name"), "size": int((f.get("sizeKB") or 0) * 1024) if f else 0, "have": bool(f) and self.named(f).rsplit(".", 1)[0].lower() in mine,
                "early": bool(paid) or v.get("availability") == "EarlyAccess", "until": None if paid.get("permanent") else paid.get("endsAt") or v.get("earlyAccessEndsAt"), "pictures": [{"url": small(i), "width": i.get("width"), "height": i.get("height")} for i in pics[:8]]}

    async def search(self, q: str, kind: str, base: str, sort: str, mature: bool, cursor: str) -> dict:
        params = {"limit": 24, "types": kind if kind in KINDS else "LORA", "nsfw": "true" if mature else "false", "sort": SORTS.get(sort, SORTS["most"]), "period": "AllTime"}
        if q.strip():
            params["query"] = q.strip()[:120]
        if base:
            params["baseModels"] = base
        if cursor:
            params["cursor"] = cursor
        mine, items, after = await asyncio.to_thread(self.mine, params["types"]), [], None
        # Some of a page can be left out here. A page left nearly empty is filled from the next.
        for _ in range(4):
            try:
                got = await self.ask("models", **params)
            except Trouble:
                if not items:
                    raise
                break
            items += [i for m in got.get("items") or [] if (i := self.item(m, params["types"], mine, mature))]
            after = (got.get("metadata") or {}).get("nextCursor")
            if not after or len(items) >= 12:
                break
            params["cursor"] = after
        return {"items": items, "next": after}

    def item(self, m: dict, kind: str, mine: set[str], mature: bool) -> dict | None:
        versions = [v for v in (self.version(v, kind, mine, mature) for v in m.get("modelVersions") or []) if v["file"]]
        if not versions or (not mature and m.get("nsfw")):
            return None
        stats = m.get("stats") or {}
        return {"id": m["id"], "name": m["name"], "kind": m["type"], "by": (m.get("creator") or {}).get("username"), "downloads": stats.get("downloadCount") or 0,
                "likes": stats.get("thumbsUpCount") or 0, "about": plain(m.get("description") or ""), "versions": versions[:12]}

    # Bringing one in
    @staticmethod
    def named(f: dict) -> str:
        name = SAFE.sub(" ", str(f.get("name") or "model.safetensors")).strip(" .")
        return re.sub(r"\s{2,}", " ", name)[-150:]

    async def bring(self, vid: int, place: str, entry: dict, tick) -> Path:
        v = await self.ask(f"model-versions/{int(vid)}")
        kind = (v.get("model") or {}).get("type") or "LORA"
        f = self.file(v, kind)
        if kind not in KINDS or not f:
            raise Trouble("not-safe")
        to = self.place(kind, place) / self.named(f)
        entry["file"] = to.name
        if to.exists():
            raise Trouble("have-it")
        url = str(f.get("downloadUrl") or v.get("downloadUrl") or "")
        if httpx.URL(url).host != httpx.URL(BASE).host:  # the key goes to Civitai and nowhere else
            raise Trouble("not-there")
        await fetch(self.http, url, to, sha256=(f.get("hashes") or {}).get("SHA256") or "", headers=self._auth(), tick=tick)
        await self.notes(v, to)
        return to

    async def notes(self, v: dict, to: Path) -> None:
        """The card beside a model: its words, what it's for, and a picture, as Forge and its extensions read them."""
        await asyncio.to_thread(to.with_suffix(".civitai.info").write_text, json.dumps(v, ensure_ascii=False, indent=1), "utf-8")
        words = ", ".join(w.strip(" ,") for w in v.get("trainedWords") or [])
        if not to.with_suffix(".json").exists():
            base = str(v.get("baseModel") or "")
            await asyncio.to_thread(write_json, to.with_suffix(".json"), {"description": plain(v.get("description") or "")[:600], "sd version": "SDXL" if re.search(r"XL|Pony|Illustrious|Noob", base) else "Unknown", "activation text": words, "preferred weight": 0, "notes": ""})
        pics = stills(v)
        pics.sort(key=lambda i: i.get("nsfwLevel") or 99)
        for i in pics[:2]:
            try:
                r = await self.http.get(small(i, 512, light=False), headers={}, follow_redirects=True)
            except httpx.HTTPError:
                continue
            end = IMAGE.get(r.headers.get("content-type", "").split(";")[0])
            if r.status_code == 200 and end:
                await asyncio.to_thread(to.with_name(to.stem + ".preview" + end).write_bytes, r.content)
                break


def plain(text: str) -> str:
    import html

    text = re.sub(r"<(br|/p|/li|/h\d)[^>]*>", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", html.unescape(re.sub(r"<[^>]+>", "", text))).strip()[:1500]
