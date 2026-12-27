"""A full drive makes the queue wait, what's kept stays within its size, and an unused model leaves the memory."""
import asyncio
import errno
import json
import os
import time
from types import SimpleNamespace

import httpx
import pytest
from PIL import Image

from forge_heart import jobs as jobs_module, space as space_module, store as store_module
from forge_heart.jobs import Jobs
from forge_heart.library import Library
from forge_heart.pictures import Pictures
from forge_heart.shared import Shared
from forge_heart.space import Space, apart, split


def full(*_, **__):
    raise OSError(errno.ENOSPC, "No space left on device")


class Forge:
    def __init__(self, state=None):
        self.state, self.sent, self.on = state or {"job": "", "job_count": 0, "job_timestamp": "1"}, [], True
        self.http = SimpleNamespace(get=self.get, post=self.post)

    async def up(self, fresh=False):
        return self.on

    async def get(self, path, **_):
        return httpx.Response(200, json={"state": self.state}, request=httpx.Request("GET", "http://x"))

    async def post(self, path, **_):
        self.sent.append(path)

    def options(self):
        return {}


def waiting(jobs, jid="a", **payload):
    jobs.jobs.append({"id": jid, "kind": "txt2img", "state": "queued", "images": [], "made": 0, "prompt": ""})
    jobs.payloads[jid] = payload


def make(tmp_path, forge=None, **settings):
    store = SimpleNamespace(data=tmp_path, settings={"forge_dir": "", **settings})
    jobs = Jobs(store, forge or Forge(), SimpleNamespace(fill=lambda p: p), [])
    return store, jobs


def test_the_queue_goes_on_when_nothing_can_be_saved(tmp_path, monkeypatch):
    _, jobs = make(tmp_path)

    async def post(path, payload):
        return {"images": [], "info": "{}"}

    async def go():
        monkeypatch.setattr(jobs, "post", post)
        monkeypatch.setattr(store_module.os, "replace", full)
        waiting(jobs, "a"), waiting(jobs, "b")
        task = asyncio.create_task(jobs.run())
        await asyncio.sleep(0.3)
        assert not task.done()
        task.cancel()
    asyncio.run(go())
    assert [j["state"] for j in jobs.jobs] == ["done", "done"] and jobs.unsaved
    assert not list(tmp_path.glob("*.tmp"))
    monkeypatch.undo()
    jobs.write()
    assert not jobs.unsaved and len(json.loads((tmp_path / "jobs.json").read_text())) == 2


def test_a_full_drive_makes_it_wait_and_room_sets_it_going(tmp_path, monkeypatch):
    _, jobs = make(tmp_path)
    room = [False]
    jobs.room, jobs.AGAIN = lambda: room[0], 0.05

    async def post(path, payload):
        return {"images": [], "info": "{}"}

    async def go():
        monkeypatch.setattr(jobs, "post", post)
        waiting(jobs)
        waiting(jobs, "b")
        task = asyncio.create_task(jobs.run())
        await asyncio.sleep(0.2)
        assert [j["state"] for j in jobs.jobs] == ["queued", "queued"]
        await jobs.stop("a")
        room[0] = True
        await asyncio.sleep(0.3)
        task.cancel()
    asyncio.run(go())
    assert [j["state"] for j in jobs.jobs] == ["stopped", "done"]


def test_a_drive_that_fills_up_halfway_says_so_and_leaves_no_half_picture(tmp_path, monkeypatch):
    _, jobs = make(tmp_path)
    import base64
    import io
    buf = io.BytesIO()
    Image.new("RGB", (8, 8)).save(buf, "PNG")

    async def post(path, payload):
        return {"images": [base64.b64encode(buf.getvalue()).decode()], "info": "{}"}

    def half(self, raw):
        with open(self, "wb") as f:
            f.write(raw[:5])
        full()

    async def go():
        monkeypatch.setattr(jobs, "post", post)
        monkeypatch.setattr(type(tmp_path), "write_bytes", half)
        waiting(jobs)
        await jobs.work(jobs.jobs[0])
    asyncio.run(go())
    assert (jobs.jobs[0]["state"], jobs.jobs[0]["problem"]) == ("failed", "space")
    assert not list((tmp_path / "results").iterdir())


@pytest.mark.parametrize("text,problem,freed", [("CUDA out of memory", "memory", True), ("[Errno 28] No space left on device", "space", False)])
def test_forges_own_reasons(tmp_path, monkeypatch, text, problem, freed):
    forge = Forge()
    _, jobs = make(tmp_path, forge)

    async def post(path, payload):
        r = httpx.Response(500, text=text, request=httpx.Request("POST", "http://x"))
        raise httpx.HTTPStatusError("no", request=r.request, response=r)

    async def go():
        monkeypatch.setattr(jobs, "post", post)
        waiting(jobs)
        await jobs.work(jobs.jobs[0])
    asyncio.run(go())
    assert jobs.jobs[0]["problem"] == problem
    assert (forge.sent == ["/sdapi/v1/unload-checkpoint"]) is freed


def old(path, size=10, hours=2.0):
    path.write_bytes(b"x" * size)
    os.utime(path, (time.time() - hours * 3600,) * 2)
    return path


def test_sent_pictures_stay_within_a_size_but_never_the_ones_in_use(tmp_path):
    pictures = Pictures(tmp_path / "up", None)
    names = [f"{n:024x}" for n in range(6)]
    for n, name in enumerate(names):
        old(pictures.dir / name, 100, 10 - n)
    old(pictures.dir / ("e" * 24), 100, 80), old(pictures.dir / ("f" * 24), 100, 80)
    fresh = pictures.dir / ("d" * 24)
    fresh.write_bytes(b"x" * 100)
    pictures.tidy({names[0], "f" * 24}, {names[1], "e" * 24}, most=300)
    left = {p.name for p in pictures.dir.iterdir()}
    assert left == {names[0], names[1], names[5], "f" * 24, "d" * 24}


def test_uploads_in_use_are_found(tmp_path):
    a, b = "a" * 24, "b" * 24
    _, jobs = make(tmp_path)
    waiting(jobs, init_images=[{"$picture": {"upload": a}}])
    shared = Shared(tmp_path)
    shared.change({"img2img.source": {"ref": {"upload": b}, "width": 1}}, [])
    assert jobs.uploads() == {a} and shared.uploads() == {b}


def test_make_keeps_a_change_it_couldnt_save(tmp_path, monkeypatch):
    shared = Shared(tmp_path)
    monkeypatch.setattr(store_module.os, "replace", full)
    assert shared.change({"prompt": "a lamp"}, []) == 1 and shared.unsaved
    monkeypatch.undo()
    shared.write()
    assert Shared(tmp_path).values == {"prompt": "a lamp"}


def test_results_nobody_points_at_go(tmp_path):
    _, jobs = make(tmp_path)
    kept, lost, new = old(jobs.dir / "kept.png"), old(jobs.dir / "lost.png"), old(jobs.dir / "new.png", hours=0.1)
    jobs.jobs.append({"id": "a", "state": "done", "images": [{"path": str(kept), "temp": True}]})
    jobs.tidy()
    assert kept.exists() and new.exists() and not lost.exists()


def test_the_library_lets_go_when_nobody_searches(tmp_path):
    lib = Library(SimpleNamespace(data=tmp_path, settings={}, forge_dir=tmp_path), Forge())
    here = old(tmp_path / "here.safetensors")
    lib.cards, lib.dirs = {str(here): {}, str(tmp_path / "gone.safetensors"): {}}, {str(tmp_path): (0, [], []), str(tmp_path / "gone"): (0, [], [])}
    lib.texts, lib.tags = {("a", 1.0): "b"}, [("lamp", 0, 5, "")]
    lib.rest()
    assert lib.texts and lib.tags and list(lib.cards) == [str(here)] and list(lib.dirs) == [str(tmp_path)]
    lib.asked -= 4000
    lib.rest()
    assert not lib.texts and lib.tags is None
    assert lib.find_tags("lamp") == []  # read again, from a list that isn't there


def test_only_a_folder_inside_another_is_left_out(tmp_path):
    for f in ("a/b", "ab"):
        (tmp_path / f).mkdir(parents=True)
    assert set(apart([tmp_path / "a", tmp_path / "a/b", tmp_path / "ab", tmp_path / "none"])) == {(tmp_path / "a").resolve(), (tmp_path / "ab").resolve()}


def spaces(tmp_path, forge=None, free=50_000_000_000, monkeypatch=None, **settings):
    forge = forge or Forge()
    store, jobs = make(tmp_path, forge, **settings)
    if monkeypatch:
        monkeypatch.setattr(space_module.shutil, "disk_usage", lambda p: SimpleNamespace(free=free, total=10 ** 12, used=10 ** 12 - free))
    lib = SimpleNamespace(folders=lambda: {})
    return Space(store, forge, lib, Pictures(tmp_path / "up", lib), jobs, Shared(tmp_path), None, SimpleNamespace(working=False)), jobs, forge


@pytest.mark.parametrize("free,low,is_full", [(50_000_000_000, False, False), (4_000_000_000, True, False), (100_000_000, True, True)])
def test_the_drive_says_how_it_is(tmp_path, monkeypatch, free, low, is_full):
    space, jobs, _ = spaces(tmp_path, free=free, monkeypatch=monkeypatch)
    d = space.drives()[0]
    assert (d["free"], d["low"], d["full"]) == (free, low, is_full)
    assert jobs.room() is not is_full


def test_a_drive_that_doesnt_answer_stops_nothing(tmp_path, monkeypatch):
    space, jobs, _ = spaces(tmp_path)
    monkeypatch.setattr(space_module.shutil, "disk_usage", full)
    assert space.drives(fresh=True) == [] and jobs.room()


def test_an_unused_model_leaves_the_memory_once(tmp_path):
    space, _, forge = spaces(tmp_path)

    async def go():
        assert not await space.ease()  # first seen now
        space.used -= space_module.IDLE + 1
        assert await space.ease() and not await space.ease()
        forge.state = {"job": "", "job_count": 0, "job_timestamp": "2"}  # made something on Forge's own page
        assert not await space.ease()
        space.used -= space_module.IDLE + 1
        assert await space.ease()
    asyncio.run(go())
    assert forge.sent == ["/sdapi/v1/unload-checkpoint"] * 2


@pytest.mark.parametrize("why", ["off", "busy", "queue", "tuning", "forge off"])
def test_a_model_in_use_stays(tmp_path, why):
    space, jobs, forge = spaces(tmp_path, ease=why != "off")
    if why == "busy":
        forge.state["job"] = "txt2img"
    if why == "queue":
        waiting(jobs)
    space.tuner.working, forge.on = why == "tuning", why != "forge off"

    async def go():
        await space.ease()
        space.used -= space_module.IDLE + 1
        assert not await space.ease()
    asyncio.run(go())
    assert not forge.sent


def test_what_is_on_each_drive_is_told_apart(tmp_path, monkeypatch):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir(), b.mkdir(), old(a / "x", 10), old(b / "y", 5)
    monkeypatch.setattr(space_module, "drive_of", lambda p: "C:" if p == a else "E:")
    assert split([a, b]) == {"size": 15, "on": [{"drive": "C:", "size": 10}, {"drive": "E:", "size": 5}]}
