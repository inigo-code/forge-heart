"""A model whose preview picture is damaged is shown as one without a preview, not as an error."""
import asyncio
import os
from types import SimpleNamespace

import pytest
from PIL import Image
from starlette.testclient import TestClient

from forge_heart import server
from forge_heart.library import Damaged, Library


def damage(path):
    """Cut off part way: it still opens, and fails when it's read."""
    Image.effect_noise((300, 300), 60).convert("RGB").save(path, "PNG")
    whole = path.read_bytes()
    path.write_bytes(whole[:200] + b"\0" * 400 + whole[600:])


@pytest.fixture
def models(tmp_path, monkeypatch):
    async def up(fresh=False): return True
    data = tmp_path / "data"
    data.mkdir()
    made = Library(SimpleNamespace(data=data, settings={}, forge_dir=tmp_path), SimpleNamespace(boot=1, up=up))
    file = tmp_path / "cliff.safetensors"
    file.write_bytes(b"x")
    made.cache["paths-loras"] = (1, [{"name": "cliff", "path": str(file)}])
    monkeypatch.setattr(server, "library", made)
    monkeypatch.setattr(server, "forge", made.forge)
    monkeypatch.setattr(server, "device", lambda r: server.ME)
    listed = lambda: made.cache.__setitem__("loras", (1, [made.card(str(file), "cliff")]))
    return made, file, listed, TestClient(server.app)


ASK = "/fh/models/loras/preview?name=cliff&w=480"


def test_damaged_preview_counts_as_none(models):
    l, file, listed, web = models
    bad = file.with_suffix(".preview.png")
    damage(bad)
    with pytest.raises(Damaged):
        l.thumb(bad, 480)
    listed()
    assert l.cache["loras"][1][0]["preview"] is True  # not known until it's read
    assert web.get(ASK).status_code == 404 and web.get(ASK).status_code == 404
    assert l.cache["loras"][1][0]["preview"] is False and l.card(str(file), "cliff")["preview"] is False
    assert not list(l.thumbs.glob("*"))
    Image.new("RGB", (30, 30), "#204060").save(bad)  # mended
    os.utime(bad, (5000, 5000))
    assert l.card(str(file), "cliff")["preview"] is True and web.get(ASK).status_code == 200


def test_the_next_preview_is_used(models):
    l, file, listed, web = models
    damage(file.with_suffix(".preview.png"))
    Image.new("RGB", (30, 30), "#204060").save(file.with_suffix(".jpg"))
    listed()
    assert web.get(ASK).headers["content-type"] == "image/webp"
    assert l.cache["loras"][1][0]["preview"] is True


def test_a_damaged_picture_is_sent_as_it_is(tmp_path, models):
    bad = tmp_path / "made.png"
    damage(bad)
    r = asyncio.run(server.picture(bad, SimpleNamespace(query_params={"w": "480"})))
    assert str(r.path) == str(bad)


def test_a_missing_picture_is_not_called_damaged(tmp_path, models):
    with pytest.raises(FileNotFoundError):
        models[0].thumb(tmp_path / "gone.png", 480)


def test_one_shown_large_is_as_wide_as_asked_and_keeps_its_detail(models, tmp_path):
    """The usual sizes are for small tiles. A picture that fills a screen comes at that screen's own width, shrunk only once."""
    l = models[0]
    big = tmp_path / "big.png"
    Image.effect_noise((2048, 2688), 90).convert("RGB").save(big)
    with Image.open(l.thumb(big, 1013, True)) as im:
        assert im.size == (1013, 1330)
    with Image.open(l.thumb(big, 1013)) as im:
        assert im.width == 960
    with Image.open(l.thumb(big, 99999, True)) as im:
        assert im.size == (2048, 2688)  # never larger than it is
