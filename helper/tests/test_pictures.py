import base64, io
import pytest
from PIL import Image
from forge_heart.pictures import Gone, Pictures


class NoLibrary:
    def open(self, key): return None


@pytest.fixture
def pics(tmp_path): return Pictures(tmp_path, NoLibrary())


def png(size=(200, 100), color="#204060", **kw):
    b = io.BytesIO(); Image.new("RGB", size, color).save(b, "PNG", **kw); return b.getvalue()


def opened(text): return Image.open(io.BytesIO(base64.b64decode(text)))


def test_mask_is_full_size_and_erases(pics):
    ref = pics.keep(png())
    line = {"w": .1, "points": [.1, .5, .9, .5]}
    m = opened(pics.fill({"mask": {"$mask": [line, {"w": .1, "erase": True, "points": [.5, .5]}], "of": ref}})["mask"])
    assert m.size == (200, 100) and m.mode == "L"
    assert m.getpixel((40, 50)) == 255 and m.getpixel((100, 50)) == 0 and m.getpixel((40, 90)) == 0


def test_paint_and_erase_leave_the_picture(pics):
    ref = pics.keep(png())
    p = opened(pics.fill([{"$picture": ref, "paint": [{"w": .2, "color": "#ff0000", "points": [.2, .5, .8, .5]}, {"w": .2, "erase": True, "points": [.8, .5]}]}])[0])
    assert p.getpixel((60, 50)) == (255, 0, 0) and p.getpixel((160, 50)) == (0x20, 0x40, 0x60)


def test_plain_picture_is_sent_untouched(pics):
    raw = png(); assert base64.b64decode(pics.fill({"$picture": pics.keep(raw)})) == raw


def test_sideways_photo_is_turned(pics):
    im, ex, b = Image.new("RGB", (200, 100)), Image.Exif(), io.BytesIO(); ex[0x0112] = 6; im.save(b, "JPEG", exif=ex)
    ref = pics.keep(b.getvalue()); assert (ref["width"], ref["height"]) == (100, 200)


@pytest.mark.parametrize("ref", [{"upload": "../store"}, {"upload": "0" * 24}, {"key": "x"}, {}])
def test_only_kept_pictures(pics, ref):
    with pytest.raises(Gone): pics.fill({"$picture": ref})
