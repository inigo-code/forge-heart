"""Better live previews: ask Forge for TAESD, once its tiny decoders are safely on disk.

Forge's default RGB preview is a blurry colour guess at latent size. TAESD decodes
the latent with a miniature autoencoder for a sharp preview. Forge downloads a missing
decoder during sampling and loses the preview if that fails, so only ask for TAESD
when every common decoder is already complete locally (or downloads cleanly first).
"""
from __future__ import annotations

import asyncio
import os
import secrets
import time
from pathlib import Path

import httpx

NAMES = (
    "taesd_decoder.pth",
    "taesdxl_decoder.pth",
    "taef1_decoder.pth",
    "taef2_decoder.pth",
)
SOURCE = "https://github.com/madebyollin/taesd/raw/main/"
LEAST = 1_000_000  # every decoder here is at least 2.7 MB
WAIT = 25  # seconds to allow the first download before a job goes ahead with RGB
RETRY = 300  # seconds before missing files are tried again after a failed download


def good(path: Path) -> bool:
    """A complete decoder file, not an error page or a cut-off download."""
    try:
        if path.stat().st_size < LEAST:
            return False
        with open(path, "rb") as f:
            return f.read(2) == b"PK"
    except OSError:
        return False


async def fetch_one(client: httpx.AsyncClient, url: str, to: Path) -> bool:
    """Downloads to a temporary file beside the target, then moves it into place."""
    part = to.with_name(f"{to.name}.{secrets.token_hex(4)}.part")
    try:
        async with client.stream("GET", url, follow_redirects=True) as r:
            r.raise_for_status()
            if "text/html" in r.headers.get("content-type", ""):
                return False
            with open(part, "wb") as f:
                async for piece in r.aiter_bytes(1 << 16):
                    f.write(piece)
        if not good(part):
            return False
        os.replace(part, to)
        return True
    except (httpx.HTTPError, OSError):
        return False
    finally:
        part.unlink(missing_ok=True)


class Previews:
    def __init__(self, folder: Path, http: httpx.AsyncClient | None = None):
        self.folder = Path(folder)
        self.http = http
        self.ready: bool | None = None
        self.failed_at = 0.0
        self.lock = asyncio.Lock()

    def local(self) -> bool:
        return all(good(self.folder / name) for name in NAMES)

    async def fill(self) -> bool:
        missing = [name for name in NAMES if not good(self.folder / name)]
        if not missing:
            return True
        self.folder.mkdir(parents=True, exist_ok=True)
        made = self.http is None
        client = self.http or httpx.AsyncClient(timeout=httpx.Timeout(15, connect=4), trust_env=False)
        try:
            await asyncio.gather(*(fetch_one(client, SOURCE + name, self.folder / name) for name in missing))
        finally:
            if made:
                await client.aclose()
        return self.local()

    async def ok(self) -> bool:
        """True when every decoder is present; at most one bounded download try in a while."""
        if self.local():
            self.ready = True
            return True
        if self.ready is False and time.time() - self.failed_at < RETRY:
            return False
        async with self.lock:
            if self.local():
                self.ready = True
                return True
            if self.ready is False and time.time() - self.failed_at < RETRY:
                return False
            try:
                done = await asyncio.wait_for(self.fill(), timeout=WAIT)
            except (asyncio.TimeoutError, OSError):
                done = False
            self.ready = done
            if not done:
                self.failed_at = time.time()
            return done
