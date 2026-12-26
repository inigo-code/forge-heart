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
    async def up(self, fresh=False):
        return True


def test_old_and_partial_queue_records_are_cleaned(tmp_path):
    (tmp_path / "jobs.json").write_text(json.dumps([
        None,
        {"state": "queued"},
        {"id": "partial", "state": "future", "images": [None, {}, {"key": "p1"}], "made": "bad", "prompt": None, "count": "bad"},
    ]))
    jobs = Jobs(SimpleNamespace(data=tmp_path, settings={}), Forge(), Pictures(), [])
    assert len(jobs.jobs) == 1
    assert jobs.jobs[0]["state"] == "done"
    assert jobs.jobs[0]["kind"] == "txt2img"
    assert jobs.jobs[0]["prompt"] == ""
    assert jobs.jobs[0]["count"] == 1
    assert jobs.jobs[0]["images"] == [{"key": "p1"}]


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
