"""The model lists wait for a Forge that has only just started."""
import asyncio

import httpx
import pytest

from forge_heart import library


def run(answers, monkeypatch):
    async def quick(_):
        return None
    monkeypatch.setattr(library.asyncio, "sleep", quick)
    left = list(answers)
    lib = library.Library.__new__(library.Library)
    lib.forge = type("F", (), {"http": httpx.AsyncClient(base_url="http://forge", transport=httpx.MockTransport(lambda _: left.pop(0) if len(left) > 1 else left[0]), timeout=5)})()
    return asyncio.run(lib.listed("loras"))


def test_a_list_that_is_not_there_yet_is_asked_for_again(monkeypatch):
    no, yes = httpx.Response(404, json={"detail": "Not Found"}), httpx.Response(200, json=[{"name": "a"}])
    assert run([no, no, yes], monkeypatch) == [{"name": "a"}]


def test_a_list_that_never_comes_is_a_plain_error(monkeypatch):
    with pytest.raises(httpx.HTTPStatusError):
        run([httpx.Response(500, json={"detail": "x"})], monkeypatch)


@pytest.mark.parametrize("raw, name", [("sdxl_1.0", "SDXL 1.0"), ("sdxl_base_v1-0", "SDXL 1.0"), ("stable-diffusion-xl-v1-base/lora", "SDXL 1.0"), ("sd_v1", "SD 1.5"), ("sd_v2_768_v", "SD 2.1"), ("Illustrious", "Illustrious"), (None, None)])
def test_one_spelling_for_each_base(raw, name):
    assert library.spelled(raw) == name
