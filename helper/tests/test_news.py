"""Hearing of a new version, waiting for the queue with the app closed, and which picture an upscale came from."""
import asyncio
import json
import time
from types import SimpleNamespace

import httpx
import pytest
from starlette.testclient import TestClient

from forge_heart import news as news_module, server
from forge_heart.jobs import Jobs, clean_job
from forge_heart.news import News


def store(tmp_path, **settings):
    return SimpleNamespace(data=tmp_path, settings=settings)


def answer(monkeypatch, reply):
    asked = []

    def go(request):
        asked.append(request)
        return reply if isinstance(reply, httpx.Response) else httpx.Response(200, json=reply)
    real = httpx.AsyncClient
    monkeypatch.setattr(news_module.httpx, "AsyncClient", lambda **k: real(transport=httpx.MockTransport(go), **k))
    return asked


def heard(n):
    async def go():
        first = n.latest
        if n.task:
            await n.task
        return first, n.latest
    return asyncio.run(go())


def test_the_newest_version_is_asked_for_seldom_and_kept(tmp_path, monkeypatch):
    asked = answer(monkeypatch, {"tag_name": "v1.4.0", "html_url": "https://example.com/not-used"})
    assert heard(News(store(tmp_path), "https://x/latest")) == (None, "1.4.0")
    assert len(asked) == 1 and "cookie" not in asked[0].headers and asked[0].headers["user-agent"] == "ForgeHeart"
    assert heard(News(store(tmp_path), "https://x/latest")) == ("1.4.0", "1.4.0")  # started again: what's known is still fresh
    assert len(asked) == 1
    old = {"version": "1.4.0", "at": time.time() - news_module.EVERY - 1}
    (tmp_path / "news.json").write_text(json.dumps(old))
    heard(News(store(tmp_path), "https://x/latest"))
    assert len(asked) == 2


@pytest.mark.parametrize("reply", [httpx.Response(403), httpx.Response(200, text="<html>"), {"tag_name": "nightly"}, {}, ["odd"]])
def test_an_answer_that_makes_no_sense_changes_nothing(tmp_path, monkeypatch, reply):
    asked = answer(monkeypatch, reply)
    n = News(store(tmp_path), "https://x/latest")
    assert heard(n) == (None, None) and heard(n) == (None, None)
    assert len(asked) == 1  # and it isn't asked again at once


def test_it_asks_nobody_when_turned_off_or_run_from_the_code(tmp_path, monkeypatch):
    asked = answer(monkeypatch, {"tag_name": "v9.0.0"})
    assert heard(News(store(tmp_path, news=False), "https://x/latest")) == (None, None)
    assert heard(News(store(tmp_path), "")) == (None, None)
    assert not asked and news_module.PAGE == ""


@pytest.fixture
def phone(monkeypatch):
    monkeypatch.setattr(server.store, "device_for", lambda t: {"id": "p1", "name": "Phone"} if t == "good" else None)
    old = server.jobs.jobs
    server.jobs.jobs = []
    yield TestClient(server.app, headers={"Authorization": "Bearer good"})
    server.jobs.jobs = old


def job(jid, state, pictures=0):
    return {"id": jid, "kind": "txt2img", "state": state, "images": [{"path": f"C:/{jid}{n}.png"} for n in range(pictures)], "prompt": "a secret"}


def test_a_phone_hears_how_many_are_done_and_nothing_else(phone, monkeypatch):
    async def up(fresh=False):
        return True
    monkeypatch.setattr(server.forge, "up", up)
    server.jobs.jobs = [job("a", "done", 2), job("b", "failed"), job("c", "working"), job("old", "done", 1), job("d", "queued"), job("s", "stopped")]
    r = phone.get("/fh/watch?of=a,b,c,s")
    assert r.json() == {"rev": server.jobs.rev, "ids": ["c", "d"], "ready": 2, "failed": 1, "held": False}
    assert "secret" not in r.text and ".png" not in r.text
    assert phone.get("/fh/watch", headers={"Authorization": "Bearer bad"}).status_code == 401


def test_it_answers_as_soon_as_something_changes(phone, monkeypatch):
    async def up(fresh=False):
        return False
    monkeypatch.setattr(server.forge, "up", up)
    server.jobs.jobs = [job("a", "queued")]
    at = time.monotonic()
    assert phone.get(f"/fh/watch?of=a&wait=1&rev={server.jobs.rev}").json()["held"] is True
    assert 0.9 < time.monotonic() - at < 3
    at = time.monotonic()
    phone.get("/fh/watch?of=a&wait=20&rev=another")
    assert time.monotonic() - at < 0.9


def test_a_phone_may_look_for_models_but_not_touch_the_key(phone):
    assert phone.get("/fh/downloads").json() == []
    assert phone.get("/fh/civitai/key").json() == {"problem": "only-here"} and phone.post("/fh/civitai/key", json={"key": "x" * 32}).status_code == 403
    assert phone.delete("/fh/civitai/key").status_code == 403


def test_an_upscale_knows_what_it_came_from(tmp_path):
    jobs = Jobs(SimpleNamespace(data=tmp_path), SimpleNamespace(), SimpleNamespace())
    kept = jobs.add("extras", {"image": {"$picture": {"upload": "ab" * 12}}})
    assert kept["source"] == {"upload": "ab" * 12}
    assert "source" not in jobs.add("img2img", {"image": {"$picture": {"key": "k"}}}) and "source" not in jobs.add("extras", {"image": "raw"})
    del kept["source"]  # one from an earlier version
    jobs.save()
    assert Jobs(SimpleNamespace(data=tmp_path), SimpleNamespace(), SimpleNamespace()).find(kept["id"])["source"] == {"upload": "ab" * 12}
    assert "source" not in clean_job({"id": "x", "source": {"key": 5}}) and "source" not in clean_job({"id": "x", "source": "C:/"})
