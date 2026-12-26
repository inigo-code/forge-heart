"""How long a picture took, written into its file without touching the picture."""
import os

import pytest
from PIL import Image, PngImagePlugin

from forge_heart import timed
from forge_heart.library import read_infotext

TEXT = "a fox\nNegative prompt: fog\nSteps: 20, Sampler: Euler, Seed: 5, Size: 64x48, Version: neo"


def drawn():
    im = Image.effect_noise((64, 48), 80).convert("RGB")
    return im


@pytest.mark.parametrize("text", [TEXT, TEXT.replace("a fox", "a fox, 狐, café")])
def test_png(tmp_path, text):
    p, im, note = tmp_path / "a.png", drawn(), PngImagePlugin.PngInfo()
    note.add_text("parameters", text)
    note.add_text("other", "kept")
    im.save(p, pnginfo=note)
    os.utime(p, (1000, 1000))
    assert timed.write(p, text, 83.42)
    assert read_infotext(p) == text + ", Time taken: 83.4 s" and timed.said(read_infotext(p)) == 83.4
    assert p.stat().st_mtime == 1000 and list(tmp_path.iterdir()) == [p]
    with Image.open(p) as now:
        assert now.tobytes() == im.tobytes() and now.info["other"] == "kept"
    timed.write(p, read_infotext(p), 9)  # said once, not twice
    assert read_infotext(p) == text + ", Time taken: 9.0 s"


def test_jpeg(tmp_path):
    p = tmp_path / "a.jpg"
    exif = Image.Exif()
    exif.get_ifd(0x8769)[0x9286] = b"UNICODE\0" + TEXT.encode("utf-16-be")
    drawn().save(p, exif=exif)
    with Image.open(p) as im:
        before = im.convert("RGB").tobytes()
    assert timed.write(p, TEXT, 12) and read_infotext(p) == TEXT + ", Time taken: 12.0 s"
    with Image.open(p) as im:
        assert im.convert("RGB").tobytes() == before


def test_without_settings(tmp_path):
    p = tmp_path / "up.png"
    drawn().save(p)
    assert timed.of_file(p) is None
    assert timed.write(p, "", 4.25) and timed.of_file(p) == 4.2 and read_infotext(p) == ""


def test_other_files_are_left_alone(tmp_path):
    p = tmp_path / "a.webp"
    drawn().save(p)
    was = p.read_bytes()
    assert not timed.write(p, TEXT, 5) and p.read_bytes() == was
