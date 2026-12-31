"""Favourites, recent prompts, removing several, and lists that aren't read twice."""
import os
import time
from types import SimpleNamespace

import pytest
from PIL import Image, PngImagePlugin
from starlette.testclient import TestClient

from forge_heart import library as lib
from forge_heart import server
from forge_heart.kept import Favourites, Prompts
from forge_heart.library import Library


def picture(path, at, words="a cliff"):
    path.parent.mkdir(parents=True, exist_ok=True)
    note = PngImagePlugin.PngInfo()
    note.add_text("parameters", f"{words}\nSteps: 6")
    Image.new("RGB", (8, 8)).save(path, pnginfo=note)
    os.utime(path, (at, at))
    return path


@pytest.fixture
def shelf(tmp_path, monkeypatch):
    out = tmp_path / "out"
    options = {"outdir_txt2img_samples": str(out)}
    forge = SimpleNamespace(options=lambda: options, path=lambda v: (tmp_path / v))
    data = tmp_path / "data"
    data.mkdir()
    made = Library(SimpleNamespace(data=data, settings={}, forge_dir=tmp_path), forge)
    monkeypatch.setattr(made, "folders", lambda: {"txt2img": out.resolve()})
    return made, out


def test_favourites_are_listed_and_leave_with_their_picture(shelf, monkeypatch):
    l, out = shelf
    a, b, c = (picture(out / f"{n}.png", 1000 + n).resolve() for n in range(3))
    l.favourites.put([a, c], True)
    assert [i["name"] for i in l.gallery("favourites", None, 60)["items"]] == ["2.png", "0.png"]
    assert [i.get("fav", False) for i in l.gallery("txt2img", None, 60)["items"]] == [True, False, True]
    monkeypatch.setattr(lib, "send2trash", lambda p: os.unlink(p))
    assert l.recycle([a, b, out / "never.png"])[:2] == [a, b]
    assert set(Favourites(l.store.data).paths) == {str(c)}


def test_a_folder_is_read_again_only_when_it_changed(shelf, monkeypatch):
    l, out = shelf
    picture(out / "day" / "1.png", 1001)
    for d in (out / "day", out):
        os.utime(d, (time.time() - 60,) * 2)
    assert len(l._found("txt2img")) == 1
    looked, real = [], os.scandir
    monkeypatch.setattr(lib.os, "scandir", lambda p: looked.append(str(p)) or real(p))
    assert len(l._found("txt2img")) == 1 and looked == []
    picture(out / "day" / "2.png", 1002)
    assert len(l._found("txt2img")) == 2 and len(looked) == 1
    (out / "day" / "1.png").unlink()
    assert [x[1][-5:] for x in l._found("txt2img")] == ["2.png"]


def test_a_png_and_its_jpg_count_as_one_picture(shelf):
    l, out = shelf
    picture(out / "00001-1.png", 1000, "a red fox by the sea")
    jpg = out / "00001-1.jpg"
    Image.new("RGB", (8, 8)).save(jpg)
    os.utime(jpg, (1001, 1001))
    picture(out / "00002-2.png", 1002, "a cliff")
    items = l.gallery("txt2img", None, 60)["items"]
    assert [i["name"] for i in items] == ["00002-2.png", "00001-1.png"]
    assert l.tally("txt2img")["folders"]["txt2img"] == 2
    assert "fox" in l._text(1000, str((out / "00001-1.png").resolve()))
    bare = out / "00003-3.jpg"
    Image.new("RGB", (8, 8)).save(bare)
    note = PngImagePlugin.PngInfo()
    note.add_text("parameters", "only on the png\nSteps: 4")
    Image.new("RGB", (8, 8)).save(out / "00003-3.png", pnginfo=note)
    assert "only on the png" in lib.read_saved_text(bare)


def test_the_search_finds_words_and_pages_on(shelf):
    l, out = shelf
    for n in range(150):
        picture(out / f"{n}.png", 1000 + n, "a red fox" if n % 3 == 0 else "a cliff")
    first = l.gallery("txt2img", None, 30, "fox red")
    assert len(first["items"]) == 30 and first["next"]
    rest = l.gallery("txt2img", first["next"], 30, "fox red")
    names = [i["name"] for i in first["items"] + rest["items"]]
    assert len(set(names)) == 50 and names[0] == "147.png"


def test_small_copies_are_kept_under_a_size(shelf):
    l, _ = shelf
    for n in range(10):
        p = l.thumbs / f"{n}.webp"
        p.write_bytes(b"x" * 100)
        os.utime(p, (1000 + n,) * 2)
    l.tidy(5000)
    assert len(list(l.thumbs.iterdir())) == 10
    l.tidy(500)
    assert sorted(p.name for p in l.thumbs.iterdir()) == ["6.webp", "7.webp", "8.webp", "9.webp"]


def test_a_prompt_used_again_moves_up(tmp_path):
    p = Prompts(tmp_path)
    for words in ("a fox", "a cliff", "  ", "a fox"):
        p.add(words, "blurry")
    assert [x["prompt"] for x in p.list] == ["a fox", "a cliff"]
    for n in range(80):
        p.add(f"a tree {n}", "")
    assert len(p.list) == Prompts.MOST and Prompts(tmp_path).list == p.list
    p.forget(p.list[0]["id"])
    assert p.list[0]["prompt"] == "a tree 78"
    p.forget("all")
    assert Prompts(tmp_path).list == []


def test_the_queue_is_sent_only_when_it_changed_and_files_go_together(shelf, monkeypatch, tmp_path):
    l, out = shelf
    from forge_heart.jobs import Jobs
    jobs = Jobs(SimpleNamespace(data=tmp_path, settings={}), SimpleNamespace(), SimpleNamespace(), [])
    a, b = (picture(out / f"{n}.png", 1000 + n).resolve() for n in range(2))
    jobs.jobs.append({"id": "1", "kind": "txt2img", "state": "done", "images": [{"path": str(a)}, {"path": str(b)}], "made": 2})
    monkeypatch.setattr(server, "library", l)
    monkeypatch.setattr(server, "jobs", jobs)
    monkeypatch.setattr(server, "device", lambda r: server.ME)
    monkeypatch.setattr(lib, "send2trash", lambda p: os.unlink(p))
    web = TestClient(server.app) if hasattr(server, "app") else None
    if web is None:
        from starlette.applications import Starlette
        web = TestClient(Starlette(routes=server.routes))
    assert isinstance(web.get("/fh/jobs").json(), list)  # what a phone from before asks for
    first = web.get("/fh/jobs?rev=").json()
    assert len(first["list"]) == 1 and web.get(f"/fh/jobs?rev={first['rev']}").json() == {"rev": first["rev"]}
    keys = [l.key(a), l.key(b)]
    assert web.post("/fh/favourite", json={"keys": keys[:1], "on": True}).json() == {"ok": True}
    after = web.get(f"/fh/jobs?rev={first['rev']}").json()
    assert [i.get("fav", False) for i in after["list"][0]["images"]] == [True, False]
    outside = l.key(picture(tmp_path / "private" / "x.png", 5).resolve())
    gone = web.post("/fh/files/remove", json={"keys": [*keys, outside]}).json()["gone"]
    assert set(keys) <= set(gone) and (tmp_path / "private" / "x.png").exists() and not a.exists()
    assert jobs.jobs[0]["images"] == [] and l.favourites.paths == {}


def test_deleting_a_picture_takes_its_lighter_copy_too(shelf, monkeypatch):
    l, out = shelf
    out.mkdir(parents=True, exist_ok=True)
    gone = []
    monkeypatch.setattr(lib, "send2trash", lambda p: (gone.append(os.path.basename(p)), os.unlink(p)))
    for name in ("1.png", "1.jpg", "2.png"):
        Image.new("RGB", (8, 8)).save(out / name)
    assert [p.name for p in l.recycle([out / "1.png", out / "1.jpg"])] == ["1.png", "1.jpg"]
    assert gone == ["1.png", "1.jpg"] and [p.name for p in out.iterdir()] == ["2.png"]
