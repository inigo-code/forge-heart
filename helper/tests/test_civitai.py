"""What Civitai sends, as it was on 2026-12-27, and what is made of it. Nothing here asks the real one."""
import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest

from forge_heart import civitai as module, server
from forge_heart.civitai import Civitai, small
from forge_heart.downloads import Trouble

AT = "https://image.civitai.com/xG1/7c79113b-a6d7"


def picture(level=1, kind="image", name="64739376.jpeg"):
    return {"url": f"{AT}/original=true/{name}", "type": kind, "nsfwLevel": level, "width": 768, "height": 1024}


def file(name="a.safetensors", kind="Model", **more):
    return {"type": kind, "name": name, "sizeKB": 1000, "pickleScanResult": "Success", "virusScanResult": "Success", **more}


def model(n, *files, images=(), **more):
    return {"id": n, "name": f"m{n}", "type": "LORA", "nsfw": False, "stats": {"downloadCount": 5}, "modelVersions": [{"id": n * 10, "name": "v1", "files": list(files or [file()]), "images": list(images), **more}]}


@pytest.fixture
def civitai(tmp_path):
    c = Civitai(SimpleNamespace(data=tmp_path, forge_dir=tmp_path, settings={}))
    c.vault = SimpleNamespace(read=lambda: "k" * 32, filled=True)
    return c


def answers(c, *replies):
    asked, left = [], list(replies)

    def go(request):
        asked.append(request)
        r = left.pop(0)
        return r if isinstance(r, httpx.Response) else httpx.Response(200, json=r)
    c.http = httpx.AsyncClient(base_url=module.BASE, transport=httpx.MockTransport(go))
    return asked


def look(c, mature=False, kind="LORA"):
    return asyncio.run(c.search("", kind, "", "most", mature, ""))


def test_picture_addresses():
    assert small(picture()) == f"{AT}/width=450,optimized=true/64739376.jpeg"
    assert small({"url": f"{AT}/anim=false,width=1200/x.png"}, 512, light=False) == f"{AT}/width=512/x.png"
    assert small(picture(kind="video", name="153547303.mp4")) == f"{AT}/anim=false,transcode=true,width=450,optimized=true/153547303.jpeg"


def test_the_window_shows_pictures_from_wherever_civitai_keeps_them():
    # image.civitai.com sends on to blobs-b2.civitai.com, and a window that allows only the first shows none.
    rule = next(p for p in server.GUARD["Content-Security-Policy"].split(";") if "img-src" in p).split()
    assert "https://*.civitai.com" in rule and "https:" not in rule and "*" not in rule


def test_a_model_with_only_a_video_has_a_picture(civitai):
    answers(civitai, {"items": [model(1, images=[picture(kind="video", name="9.mp4")]), model(2, images=[picture(level=4), picture()])]})
    one, two = look(civitai)["items"]
    assert one["versions"][0]["pictures"][0]["url"].endswith("transcode=true,width=450,optimized=true/9.jpeg")
    assert len(two["versions"][0]["pictures"]) == 1


def test_which_file_is_the_model(civitai):
    of = lambda kind, *f: (civitai.file({"files": list(f)}, kind) or {}).get("name")  # noqa: E731
    assert of("Checkpoint", file("vae.safetensors", "VAE"), file("m.ckpt")) == "m.ckpt"
    assert of("Checkpoint", file("vae.safetensors", "VAE")) is None
    assert of("Checkpoint", file("te.safetensors", "Text Encoder"), file("m.safetensors", "Diffusion Model")) == "m.safetensors"
    assert of("VAE", file("vae.safetensors", "VAE")) == "vae.safetensors"
    assert of("Upscaler", file("all.zip", "Archive")) is None and of("Upscaler", file("all.zip")) is None
    assert of("Upscaler", file("x.pth")) == "x.pth" and of("Upscaler", file("x.pth", pickleScanResult="Danger")) is None
    assert of("LORA", file("a.safetensors"), file("b.safetensors", primary=True)) == "b.safetensors"


def test_paid_ones_say_so(civitai):
    answers(civitai, {"items": [model(1, paidAccess={"permanent": False, "endsAt": "2027-01-11T12:10:00.000Z"}), model(2, paidAccess={"permanent": True, "endsAt": None}), model(3, paidAccess=None)]})
    assert [(i["versions"][0]["early"], i["versions"][0]["until"]) for i in look(civitai)["items"]] == [(True, "2027-01-11T12:10:00.000Z"), (True, None), (False, None)]


def test_a_nearly_empty_page_is_filled_from_the_next(civitai):
    hidden = [{**model(n), "nsfw": True} for n in range(5)]
    asked = answers(civitai, {"items": hidden, "metadata": {"nextCursor": "a|1"}}, {"items": [model(9)], "metadata": {}})
    got = look(civitai)
    assert [i["id"] for i in got["items"]] == [9] and got["next"] is None and asked[1].url.params["cursor"] == "a|1"
    # What did come is shown when the next page fails, and that page is asked for again later.
    answers(civitai, {"items": [model(9)], "metadata": {"nextCursor": "b"}}, httpx.Response(500))
    got = look(civitai)
    assert len(got["items"]) == 1 and got["next"] == "b"


@pytest.mark.parametrize("reply,code", [(httpx.Response(401, json={}), "bad-key"), (httpx.Response(403, json={}), "bad-key"), (httpx.Response(403, text="<html>", headers={"content-type": "text/html"}), "site-busy"), (httpx.Response(429), "site-busy")])
def test_only_civitai_itself_can_turn_a_key_down(civitai, reply, code):
    answers(civitai, reply)
    with pytest.raises(Trouble) as e:
        look(civitai)
    assert e.value.code == code


def test_the_card_beside_a_model_gets_a_still_too(civitai, tmp_path):
    asked = answers(civitai, httpx.Response(200, content=b"jpg", headers={"content-type": "image/jpeg"}))
    asyncio.run(civitai.notes({"images": [picture(kind="video", name="9.mp4")], "trainedWords": ["lamp"]}, tmp_path / "a.safetensors"))
    assert (tmp_path / "a.preview.jpg").read_bytes() == b"jpg" and "transcode=true" in str(asked[0].url) and "authorization" not in asked[0].headers
    assert json.loads((tmp_path / "a.json").read_text("utf-8"))["activation text"] == "lamp"
