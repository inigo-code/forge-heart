"""One bad job never stops the ones behind it."""
import asyncio
import json
from types import SimpleNamespace

from forge_heart.jobs import Jobs


class Pictures:
    def fill(self, payload):
        if payload.get("bad"):
            raise TypeError("points in the wrong shape")
        return payload


class Forge:
    stopped_at = 0.0

    async def up(self, fresh=False):
        return True


def test_old_and_partial_queue_records_are_cleaned(tmp_path):
    (tmp_path / "jobs.json").write_text(json.dumps([
        None,
        {"state": "queued"},
        {"id": "partial", "state": "future", "images": [None, {}, {"path": "p1.png"}], "made": "bad", "prompt": None, "count": "bad"},
    ]))
    jobs = Jobs(SimpleNamespace(data=tmp_path, settings={}), Forge(), Pictures(), [])
    assert len(jobs.jobs) == 1
    assert jobs.jobs[0]["state"] == "done"
    assert jobs.jobs[0]["kind"] == "txt2img"
    assert jobs.jobs[0]["prompt"] == ""
    assert jobs.jobs[0]["count"] == 1
    assert jobs.jobs[0]["images"] == [{"path": "p1.png"}]


def test_a_broken_job_leaves_the_queue_running(tmp_path, monkeypatch):
    async def go():
        jobs = Jobs(SimpleNamespace(data=tmp_path, settings={}), Forge(), Pictures(), [])
        async def post(path, payload):
            return {"images": [], "info": json.dumps({})}
        monkeypatch.setattr(jobs, "post", post)
        monkeypatch.setattr(jobs, "keep", lambda *a: None)
        for n, bad in enumerate((True, False)):
            jobs.jobs.append({"id": str(n), "kind": "txt2img", "state": "queued", "images": [], "made": 0})
            jobs.payloads[str(n)] = {"bad": bad}
        task = asyncio.create_task(jobs.run())
        for _ in range(100):
            await asyncio.sleep(0.01)
            if all(j["state"] in ("done", "failed") for j in jobs.jobs):
                break
        task.cancel()
        return [(j["state"], j.get("problem")) for j in jobs.jobs]
    assert asyncio.run(go()) == [("failed", "unknown"), ("done", None)]


def test_hires_fix_never_sends_the_words_use_same():
    from forge_heart.jobs import same
    sent = same({"enable_hr": True, "hr_sampler_name": "Use same sampler", "hr_scheduler": "Use same scheduler", "hr_checkpoint_name": "Use same checkpoint", "hr_scale": 2})
    assert sent == {"enable_hr": True, "hr_scale": 2, "hr_additional_modules": ["Use same choices"]}
    chosen = {"enable_hr": True, "hr_sampler_name": "Euler", "hr_scheduler": "Karras", "hr_additional_modules": ["a.safetensors"]}
    assert same(chosen) == chosen
    assert same({"prompt": "x"}) == {"prompt": "x"}


def decoders(tmp_path, monkeypatch):
    from forge_heart import previews as pv
    monkeypatch.setattr(pv, "LEAST", 4)
    folder = tmp_path / "models" / "VAE-taesd"
    folder.mkdir(parents=True)
    for name in pv.NAMES:
        (folder / name).write_bytes(b"PK" + b"x" * 8)
    return folder


def test_a_job_asks_for_taesd_when_decoders_are_ready(tmp_path, monkeypatch):
    from forge_heart import previews as pv
    decoders(tmp_path, monkeypatch)
    monkeypatch.setattr(pv, "fetch_one", lambda *a, **k: (_ for _ in ()).throw(AssertionError("downloaded anyway")))
    jobs = Jobs(SimpleNamespace(data=tmp_path, settings={"forge_dir": str(tmp_path)}), Forge(), Pictures(), [])
    sent = asyncio.run(jobs.prepare_preview({"prompt": "x", "override_settings": {"CLIP_stop_at_last_layers": 2}}))
    assert sent == {"prompt": "x", "override_settings": {"CLIP_stop_at_last_layers": 2, "show_progress_type": "TAESD"}}


def test_a_job_keeps_its_own_preview_choice(tmp_path, monkeypatch):
    decoders(tmp_path, monkeypatch)
    jobs = Jobs(SimpleNamespace(data=tmp_path, settings={"forge_dir": str(tmp_path)}), Forge(), Pictures(), [])
    asked = {"prompt": "x", "override_settings": {"show_progress_type": "RGB"}}
    assert asyncio.run(jobs.prepare_preview(asked)) == asked


def test_a_missing_decoder_leaves_views_on_rgb(tmp_path, monkeypatch):
    from forge_heart import previews as pv
    async def gone(*a, **k):
        return False
    monkeypatch.setattr(pv, "fetch_one", gone)
    jobs = Jobs(SimpleNamespace(data=tmp_path, settings={"forge_dir": str(tmp_path)}), Forge(), Pictures(), [])
    asked = {"prompt": "x"}
    assert asyncio.run(jobs.prepare_preview(asked)) == asked
    folder = tmp_path / "models" / "VAE-taesd"
    assert folder.is_dir() and not list(folder.iterdir())


def test_decoders_are_downloaded_whole_before_use(tmp_path, monkeypatch):
    import httpx
    from forge_heart import previews as pv
    monkeypatch.setattr(pv, "LEAST", 4)
    seen = []

    def answer(request):
        seen.append(str(request.url))
        if "taef2" in str(request.url):
            return httpx.Response(200, content=b"<html>no</html>", headers={"content-type": "text/html"})
        return httpx.Response(200, content=b"PK" + b"x" * 8, headers={"content-type": "application/octet-stream"})

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(answer)) as http:
            p = pv.Previews(tmp_path / "VAE-taesd", http=http)
            return await p.fill(), await p.ok()
    filled, ok = asyncio.run(go())
    folder = tmp_path / "VAE-taesd"
    assert filled is False and ok is False
    assert sorted(q.name for q in folder.iterdir()) == sorted(n for n in pv.NAMES if n != "taef2_decoder.pth")
    # The first try was four answers; the second only asked again for the one still missing.
    assert seen == [pv.SOURCE + n for n in pv.NAMES] + [pv.SOURCE + "taef2_decoder.pth"]


def test_ready_previews_download_missing_decoders_once(tmp_path, monkeypatch):
    import httpx
    from forge_heart import previews as pv
    monkeypatch.setattr(pv, "LEAST", 4)
    seen = []

    def answer(request):
        seen.append(str(request.url))
        return httpx.Response(200, content=b"PK" + b"x" * 8, headers={"content-type": "application/octet-stream"})

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(answer)) as http:
            p = pv.Previews(tmp_path / "VAE-taesd", http=http)
            first = await p.ok()
            again = await p.ok()
            return first, again
    assert asyncio.run(go()) == (True, True)
    assert sorted(seen) == sorted(pv.SOURCE + n for n in pv.NAMES)


def test_a_queued_job_sends_the_preview_override(tmp_path, monkeypatch):
    decoders(tmp_path, monkeypatch)
    async def go():
        jobs = Jobs(SimpleNamespace(data=tmp_path, settings={"forge_dir": str(tmp_path)}), Forge(), Pictures(), [])
        sent = []

        async def post(path, payload):
            sent.append(payload)
            return {"images": [], "info": json.dumps({})}
        monkeypatch.setattr(jobs, "post", post)
        monkeypatch.setattr(jobs, "keep", lambda *a: None)
        jobs.jobs.append({"id": "1", "kind": "txt2img", "state": "queued", "images": [], "made": 0})
        jobs.payloads["1"] = {"prompt": "x"}
        task = asyncio.create_task(jobs.run())
        for _ in range(100):
            await asyncio.sleep(0.01)
            if jobs.jobs[0]["state"] in ("done", "failed"):
                break
        task.cancel()
        return sent
    sent = asyncio.run(go())
    assert sent[0]["override_settings"] == {"show_progress_type": "TAESD"}


def test_a_large_picture_points_at_the_png_not_its_lighter_copy(tmp_path):
    from PIL import Image, PngImagePlugin
    text, im = "a cliff\nSteps: 6", Image.new("RGB", (8, 8))
    im.save(tmp_path / "00000-1.jpg", exif=(e := Image.Exif()) or e)
    note = PngImagePlugin.PngInfo()
    note.add_text("parameters", text)
    im.save(tmp_path / "00000-1.png", pnginfo=note)
    jobs = Jobs.__new__(Jobs)
    jobs.forge = SimpleNamespace(options=lambda: {"outdir_txt2img_samples": "x"}, path=lambda _: tmp_path)
    assert [p.suffix for p, _ in jobs.recent(0)] == [".png", ".jpg"]


def test_each_picture_gets_its_own_time(tmp_path):
    import os
    from PIL import Image
    def saved(name, at, **more):
        p = tmp_path / name
        Image.new("RGB", (8, 8)).save(p)
        os.utime(p, (at, at))
        return {"path": str(p), "info": "", **more}
    jobs = Jobs(SimpleNamespace(data=tmp_path, settings={}), Forge(), Pictures(), [])
    took = lambda job, *a: (jobs.time(job, *a), [i.get("took") for i in job["images"]])[1]
    # A grid first, then two rounds of two.
    four = {"kind": "txt2img", "started": 1000, "images": [saved("g.png", 1031), saved("a.png", 1010), saved("b.png", 1010.5), saved("c.png", 1030), saved("d.png", 1030.5)]}
    assert took(four, 1031, 1, 2) == [31, 10.5, 10.5, 20, 20]
    # Ones Forge keeps no file of share the time between them.
    assert took({"kind": "txt2img", "started": 1000, "images": [saved("e.png", 1050, temp=True), saved("f.png", 1050, temp=True)]}, 1020, 0, 1) == [10, 10]
    assert took({"kind": "extras", "started": 1000, "images": [saved("u.png", 1004)]}, 1004.2, 0, 1) == [4.2]
    from forge_heart.timed import of_file
    assert (of_file(tmp_path / "u.png"), of_file(tmp_path / "e.png")) == (4.2, 10)


class Off(Forge):
    on = False

    async def up(self, fresh=False):
        return self.on


def queue(tmp_path, forge=None):
    return Jobs(SimpleNamespace(data=tmp_path, settings={}), forge or Forge(), Pictures(), [])


def test_waiting_ones_go_on_waiting_after_a_restart(tmp_path):
    jobs = queue(tmp_path)
    one, two, three = (jobs.add("txt2img", {"prompt": p}, make={"txt2img/core/prompt": p}) for p in ("a", "b", "c"))
    one["state"] = "working"
    jobs.save()
    jobs.ask_file(three["id"]).unlink()
    now = queue(tmp_path)
    assert [(j["state"], j.get("problem"), j["asked"]) for j in now.jobs] == [("failed", "interrupted", True), ("queued", None, True), ("failed", "interrupted", False)]
    assert now.payloads == {two["id"]: {"prompt": "b"}}
    assert now.asked(one["id"])["make"] == {"txt2img/core/prompt": "a"}


def test_the_same_again_is_what_was_asked_then(tmp_path):
    jobs = queue(tmp_path)
    old = jobs.add("img2img", {"prompt": "a lamp", "steps": 9}, make={"mode": "sketch"})
    assert jobs.again(old["id"]) is None  # still waiting
    old.update(state="failed", problem="memory")
    new = jobs.again(old["id"], {"id": "p", "name": "Phone"})
    assert (new["kind"], new["prompt"], new["by"]["id"]) == ("img2img", "a lamp", "p") and jobs.asked(new["id"])["make"] == {"mode": "sketch"}
    assert jobs.jobs == [new] and not jobs.ask_file(old["id"]).exists()
    new.update(state="done", images=[{"key": "k", "path": str(tmp_path / "x.png")}])
    assert jobs.again(new["id"]) and len(jobs.jobs) == 2
    assert jobs.again("nothing") is None


def test_one_can_be_next_and_one_taken_out_comes_back_to_its_place(tmp_path):
    jobs = queue(tmp_path)
    a, b, c = (jobs.add("txt2img", {"prompt": p}) for p in "abc")
    a["state"] = "done"
    assert jobs.first(c["id"]) and [j["prompt"] for j in jobs.jobs] == ["a", "c", "b"]
    assert not jobs.first(a["id"])
    asyncio.run(jobs.stop(c["id"]))
    assert c["state"] == "stopped" and jobs.uploads() == set()
    assert jobs.back(c["id"]) and [(j["prompt"], j["state"]) for j in jobs.jobs] == [("a", "done"), ("c", "queued"), ("b", "queued")]
    b.update(state="stopped", started=1.0)  # one that had begun isn't put back halfway
    assert not jobs.back(b["id"]) and not jobs.back(a["id"])


def test_the_queue_waits_for_forge(tmp_path, monkeypatch):
    import httpx
    forge = Off()
    jobs = queue(tmp_path, forge)
    jobs.SOON, asked = 0.02, []

    async def post(path, payload):
        asked.append(payload["prompt"])
        if len(asked) == 1:
            raise httpx.ConnectError("gone")
        return {"images": [], "info": "{}"}

    async def go():
        monkeypatch.setattr(jobs, "post", post)
        monkeypatch.setattr(jobs, "keep", lambda *a: None)
        job = jobs.add("txt2img", {"prompt": "a"})
        task = asyncio.create_task(jobs.run())
        await asyncio.sleep(0.1)
        assert job["state"] == "queued" and not asked
        forge.on = True
        await asyncio.sleep(0.3)
        task.cancel()
        assert job["state"] == "done" and asked == ["a", "a"] and job.get("problem") is None
    asyncio.run(go())


def test_stopping_forge_is_not_a_failure(tmp_path, monkeypatch):
    import time

    import httpx
    forge = Off()
    jobs = queue(tmp_path, forge)

    async def go(purpose):
        async def post(path, payload):
            forge.stopped_at = time.time() if purpose else 0.0
            raise httpx.ReadError("cut off")
        monkeypatch.setattr(jobs, "post", post)
        job = jobs.add("txt2img", {"prompt": "a"})
        await jobs.work(job)
        return job["state"], job.get("problem")
    assert asyncio.run(go(True)) == ("stopped", None)
    assert asyncio.run(go(False)) == ("failed", "lost")


def test_finished_pictures_are_still_there_after_a_restart(tmp_path):
    jobs = queue(tmp_path)
    kept = jobs.dir / "only-copy.png"
    kept.write_bytes(b"picture")
    __import__("os").utime(kept, (1, 1))
    job = jobs.add("txt2img", {"prompt": "a"})
    job.update(state="done", images=[{"path": str(kept), "temp": True, "width": 8, "height": 8, "info": ""}])
    jobs.save()
    again = queue(tmp_path)
    assert again.jobs[0]["images"] == job["images"]
    again.tidy()
    assert kept.exists()


def test_the_reason_for_an_adults_only_scene_is_kept(tmp_path):
    (tmp_path / "jobs.json").write_text(json.dumps([{"id": "a", "state": "failed", "problem": "adults-only", "images": []}]))
    assert queue(tmp_path).jobs[0]["problem"] == "adults-only"


def test_what_was_asked_goes_with_the_job(tmp_path):
    import os
    jobs = queue(tmp_path)
    job, lost = jobs.add("txt2img", {}), jobs.asks / "lost.json"
    lost.write_text("{}")
    os.utime(lost, (1, 1))
    os.utime(jobs.ask_file(job["id"]), (1, 1))
    jobs.tidy()
    assert not lost.exists() and jobs.ask_file(job["id"]).exists()
    job["state"] = "done"
    jobs.forget(job["id"])
    assert not list(jobs.asks.iterdir())
