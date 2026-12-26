"""The advice for different PCs, and a check that never leaves the options worse than it found them."""
import asyncio
from types import SimpleNamespace

import pytest

from forge_heart import tune
from forge_heart.civitai import options
from forge_heart.tune import GB, Tuner, advise, suited

HIS = ["--api", "--uv", "--lora-dir", "E:/Lora"]


def on(name, memory, ram, now=()):
    return {a["id"]: a["want"] for a in advise({"name": name, "memory": memory * GB}, ram * GB, list(now))}


def test_advice():
    three = {"--cuda-malloc": True, "--cuda-stream": True, "--pin-shared-memory": True}
    assert on("NVIDIA GeForce RTX 3050 Ti Laptop GPU", 4, 31.7) == three
    assert on("NVIDIA GeForce RTX 4090", 24, 64) == {"--cuda-malloc": True}
    assert on("NVIDIA GeForce RTX 3060", 12, 16) == {"--cuda-malloc": True, "--cuda-stream": True}
    assert on("NVIDIA GeForce GTX 1660", 6, 8, ["--pin-shared-memory"]) == {"--cuda-stream": True, "--pin-shared-memory": False}
    assert on("NVIDIA GeForce RTX 5070", 12, 32, ["--xformers"]) == {**three, "--xformers": False}
    assert "--xformers" not in on("NVIDIA GeForce RTX 5070", 12, 32) and "--xformers" not in on("NVIDIA GeForce RTX 3060", 12, 32, ["--xformers"])
    assert advise({"name": None}, 32 * GB, []) == []


def test_his_own_options_stay():
    advice = advise({"name": "RTX 5070", "memory": 12 * GB}, 32 * GB, [*HIS, "--xformers"])
    assert suited([*HIS, "--xformers"], advice) == [*HIS, "--cuda-malloc", "--cuda-stream", "--pin-shared-memory"]


class Forge:
    def __init__(self, folder, on):
        self.store = SimpleNamespace(forge_dir=folder, settings={}, set=lambda k, v: self.store.settings.__setitem__(k, v))
        self.on, self.asked, self.proc, self.started = on, 0, None, []
        async def get(*a, **k):
            return SimpleNamespace(json=lambda: {"txt2img": ["demo extension"]})
        self.http = SimpleNamespace(get=get)

    async def up(self, fresh=False):
        return self.on

    async def start(self):
        self.on = True
        self.started.append(options(self.store.forge_dir))

    def stop(self):
        self.on = False

    def pid(self):
        return 1 if self.on else None


def run(tmp_path, monkeypatch, was, after, broken=False, cancel=False):
    (tmp_path / "webui-user.bat").write_text("@echo off\nset COMMANDLINE_ARGS=" + " ".join(HIS) + "\ncall webui.bat\n")
    monkeypatch.setattr(tune, "card", lambda: {"name": "RTX 3050 Ti", "memory": 4 * GB})
    forge, sent = Forge(tmp_path, was), []

    async def post(path, payload):
        sent.append(payload)
        fast = "--cuda-malloc" in options(tmp_path)
        if fast and broken:
            raise RuntimeError
        await asyncio.sleep(after if fast else 0.1)

    jobs = SimpleNamespace(jobs=[], held=False, wake=SimpleNamespace(set=lambda: None), post=post, addons=[SimpleNamespace(packed={"quiet": {"demo extension": {"args": [False]}, "gone": {}}})])

    async def go():
        t = Tuner(forge, jobs)
        t.check()
        assert jobs.held
        if cancel:
            while "--cuda-malloc" not in options(tmp_path):
                await asyncio.sleep(0.01)
            await t.cancel()
        await asyncio.wait([t.task])
        return t
    t = asyncio.run(go())
    assert not jobs.held and t.doing is None and forge.store.settings["tuning"] is None and forge.on == was
    assert all(p["save_images"] is False and list(p["alwayson_scripts"]) == ["demo extension"] for p in sent)
    if was:
        assert forge.started[-1] == options(tmp_path)  # it runs with what is written down
    return t, forge.store.settings["tuned"]


@pytest.mark.parametrize("was", [True, False])
def test_keeps_the_faster(tmp_path, monkeypatch, was):
    t, last = run(tmp_path, monkeypatch, was, 0.03)
    assert last["kept"] and "--cuda-malloc" in options(tmp_path)
    t.back()
    assert options(tmp_path) == HIS


@pytest.mark.parametrize("how", [{"after": 0.15}, {"after": 0.03, "broken": True}, {"after": 0.03, "cancel": True}])
def test_otherwise_nothing_changes(tmp_path, monkeypatch, how):
    _, last = run(tmp_path, monkeypatch, True, **how)
    assert options(tmp_path) == HIS and not (last or {}).get("kept")


def test_a_power_cut_is_undone(tmp_path):
    (tmp_path / "webui-user.bat").write_text("set COMMANDLINE_ARGS=--api --cuda-malloc\ncall webui.bat\n")
    forge = Forge(tmp_path, False)
    forge.store.settings["tuning"] = HIS
    Tuner(forge, None).recover()
    assert options(tmp_path) == HIS and forge.store.settings["tuning"] is None
