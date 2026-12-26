"""Finding Forge Neo wherever it is, and nothing that only looks like it."""
import time

import pytest

from forge_heart import forges, store
from forge_heart.drives import bus, disks


def forge(at, version='version = "neo"\nrelease = "2.34"\n'):
    (at / "modules_forge").mkdir(parents=True)
    (at / "webui-user.bat").write_text("@echo off")
    if version is not None:
        (at / "modules_forge" / "forge_version.py").write_text(version)
    return at


def looked(s, again=False):
    s.start(again)
    until = time.time() + 5
    while s.out(None)["looking"]:
        assert time.time() < until
        time.sleep(0.01)
    return s.out(None)


def test_every_neo_is_found_and_the_rest_left_out(tmp_path):
    a = forge(tmp_path / "Tools" / "StabilityMatrix" / "Packages" / "Pictures")
    b = forge(tmp_path / "Renamed")
    old = forge(tmp_path / "webui_forge_cu121" / "webui", "version = '2.0.1v1.10.1'\n")
    forge(tmp_path / "Windows" / "forge")
    forge(b / "backup")  # a copy inside another isn't a second one
    (tmp_path / "stable-diffusion-webui").mkdir()
    (tmp_path / "stable-diffusion-webui" / "webui-user.bat").write_text("")  # A1111 has this file too
    (b / "params.txt").write_text("a fox")
    s = forges.Search([tmp_path])
    got = looked(s)
    assert [f["folder"] for f in got["found"]] == [str(b), str(a)]  # the last one used comes first
    assert got["others"] == [str(old)] and got["whole"]
    c = forge(tmp_path / "Later")
    assert len(looked(s)["found"]) == 2 and str(c) in [f["folder"] for f in looked(s, True)["found"]]


def test_a_look_that_takes_too_long_says_so(tmp_path, monkeypatch):
    monkeypatch.setattr(forges, "LONGEST", -1)
    assert looked(forges.Search([tmp_path]))["whole"] is False


def test_telling_neo_apart(tmp_path):
    neo, old, silent, git = forge(tmp_path / "a"), forge(tmp_path / "b", "version = 'classic'"), forge(tmp_path / "c", None), forge(tmp_path / "d", None)
    (git / ".git").mkdir()
    (git / ".git" / "HEAD").write_text("ref: refs/heads/neo\n")
    assert [forges.is_neo(f) for f in (neo, old, silent, git)] == [True, False, False, True]
    assert [forges.is_other(f) for f in (neo, old, silent, git)] == [False, True, False, False]


@pytest.mark.parametrize("many", [0, 1, 2])
def test_only_a_single_one_is_taken_without_asking(tmp_path, monkeypatch, many):
    there = [tmp_path / str(n) for n in range(many)]
    monkeypatch.setattr(store, "usual", lambda: there)
    assert store.Store(tmp_path / "data").settings["forge_dir"] == (str(there[0]) if many == 1 else "")


def test_the_systems_drive_is_a_disk():
    assert "C:\\" in disks() and bus("C:\\") is not None


def test_another_one_waits_until_forge_is_off(tmp_path, monkeypatch):
    import asyncio
    from types import SimpleNamespace

    from forge_heart import server
    a, b = forge(tmp_path / "a"), forge(tmp_path / "box" / "b")
    settings = {"forge_dir": str(a)}
    monkeypatch.setattr(server, "store", SimpleNamespace(settings=settings, forge_dir=a, set=settings.__setitem__))
    up = [True]

    async def is_up(fresh=False):
        return up[0]
    monkeypatch.setattr(server.forge, "up", is_up)

    async def body():
        return {"folder": str(tmp_path / "box")}
    monkeypatch.setattr(server, "device", lambda request: server.ME)
    choose = lambda: asyncio.run(server.folder(SimpleNamespace(json=body, headers={}, state=SimpleNamespace()))).status_code
    assert choose() == 409 and settings["forge_dir"] == str(a)
    up[0] = False
    assert choose() == 200 and settings["forge_dir"] == str(b)  # the folder around it was chosen
