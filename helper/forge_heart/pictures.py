"""Pictures a job works on. The phone names a picture on the PC or uploads its own; what it painted arrives as brush
strokes, drawn here at the picture's full size. In a payload these stand in for a picture:
  {"$picture": {"key": ...} | {"upload": ...}, "paint": [strokes]}      the picture, with what was painted on it
  {"$mask": [strokes], "of": {"key": ...} | {"upload": ...}}            white where it was painted, black elsewhere
A stroke: {"w": width, "points": [x, y, x, y, ...], "color": "#rrggbb", "erase": true}, all as parts of the picture's width and height."""
from __future__ import annotations

import base64
import contextlib
import io
import re
import secrets
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

LARGEST = 60 * 1024 * 1024
UPLOAD_LIFE = 3 * 86400
UPLOADS_MOST = 1024 ** 3


class Gone(Exception):
    """The picture isn't there any more."""


class Pictures:
    def __init__(self, folder: Path, library):
        self.dir, self.library = folder, library
        folder.mkdir(parents=True, exist_ok=True)

    def keep(self, raw: bytes) -> dict:
        with Image.open(io.BytesIO(raw)) as im:
            im.load()
            turned = ImageOps.exif_transpose(im)
            name = secrets.token_hex(12)
            try:
                if turned.size == im.size and im.format in ("PNG", "JPEG", "WEBP") and im.getexif().get(0x0112, 1) == 1:
                    (self.dir / name).write_bytes(raw)
                else:
                    turned.convert("RGBA" if "A" in turned.getbands() else "RGB").save(self.dir / name, "PNG", compress_level=1)
            except OSError:
                with contextlib.suppress(OSError):
                    (self.dir / name).unlink(missing_ok=True)  # half a picture
                raise
            return {"upload": name, "width": turned.width, "height": turned.height}

    def tidy(self, waiting: set[str] = frozenset(), chosen: set[str] = frozenset(), most: int = UPLOADS_MOST) -> None:
        """Sent pictures go after three days, and the oldest sooner when there are very many. One that a waiting job needs stays, and so
        does one that Make is set to, for its three days."""
        now, kept = time.time(), []
        for p in self.dir.iterdir():
            with contextlib.suppress(OSError):
                if not p.is_file() or p.name in waiting:
                    continue
                st = p.stat()
                if now - st.st_mtime > UPLOAD_LIFE:
                    p.unlink()
                else:
                    kept.append((st.st_mtime, st.st_size, p))
        total = sum(size for _, size, _ in kept)
        for at, size, p in sorted(kept):
            if total <= most or now - at < 3600:
                break
            if p.name not in chosen:
                with contextlib.suppress(OSError):
                    p.unlink()
                    total -= size

    def path(self, ref: dict) -> Path:
        if key := ref.get("key"):
            path = self.library.open(str(key))
        else:
            name = str(ref.get("upload") or "")
            path = self.dir / name if re.fullmatch(r"[0-9a-f]{24}", name) else None
        if not path or not path.is_file():
            raise Gone
        return path

    @staticmethod
    def draw(im: Image.Image, strokes: list[dict], mask: bool) -> None:
        pen, (w, h) = ImageDraw.Draw(im), im.size
        for s in strokes[:4000]:
            pts = s.get("points") or []
            xy = [(pts[i] * w, pts[i + 1] * h) for i in range(0, len(pts) - 1, 2)]
            if not xy:
                continue
            r = max(0.5, float(s.get("w") or 0.05) * w / 2)
            color = (0 if s.get("erase") else 255) if mask else s.get("color") if re.fullmatch(r"#[0-9a-fA-F]{6}", str(s.get("color"))) else "#ffffff"
            if len(xy) > 1:
                pen.line(xy, fill=color, width=max(1, round(r * 2)), joint="curve")
            for x, y in xy if len(xy) < 3 else (xy[0], xy[-1]):
                pen.ellipse((x - r, y - r, x + r, y + r), fill=color)

    def painted(self, path: Path, strokes: list[dict]) -> Image.Image:
        with Image.open(path) as im:
            base = im.convert("RGB")
        # Erasing takes away what was painted, never the picture, so paint goes on a layer of its own.
        layer, cover = Image.new("RGB", base.size), Image.new("L", base.size, 0)
        for s in strokes:
            self.draw(cover, [s], True)
            if not s.get("erase"):
                self.draw(layer, [s], False)
        base.paste(layer, (0, 0), cover)
        return base

    @staticmethod
    def text(im: Image.Image) -> str:
        buf = io.BytesIO()
        im.save(buf, "PNG", compress_level=1)
        return base64.b64encode(buf.getvalue()).decode()

    def fill(self, value):
        """The payload with every stand-in replaced by its picture."""
        if isinstance(value, list):
            return [self.fill(v) for v in value]
        if not isinstance(value, dict):
            return value
        if "$picture" in value:
            path = self.path(value["$picture"] or {})
            if value.get("paint"):
                return self.text(self.painted(path, value["paint"]))
            return base64.b64encode(path.read_bytes()).decode()
        if "$mask" in value:
            with Image.open(self.path(value.get("of") or {})) as im:
                size = im.size
            mask = Image.new("L", size, 0)
            self.draw(mask, value["$mask"] or [], True)
            return self.text(mask)
        return {k: self.fill(v) for k, v in value.items()}
