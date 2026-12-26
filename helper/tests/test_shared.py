"""One set of settings for the window and every phone."""
import asyncio

from forge_heart.shared import Shared


def test_changes_are_told_and_kept(tmp_path):
    s = Shared(tmp_path)
    assert s.since(0, "")["set"] == {} and s.rev == 0
    first = s.change({"txt2img/core/steps": 20, "txt2img/core/prompt": "a fox"}, [])
    assert s.change({"txt2img/core/steps": 20}, ["never/there"]) == first  # nothing new, nothing said
    s.change({"txt2img/core/steps": 30}, ["txt2img/core/prompt"])
    got = s.since(first, s.id)
    assert (got["set"], got["drop"]) == ({"txt2img/core/steps": 30}, ["txt2img/core/prompt"])
    again = Shared(tmp_path)
    assert (again.id, again.rev, again.values) == (s.id, s.rev, s.values)
    assert again.since(99, "another")["set"] == {"txt2img/core/steps": 30}


def test_on_and_one_are_not_the_same(tmp_path):
    s = Shared(tmp_path)
    s.change({"a": 1}, [])
    s.change({"a": True}, [])
    assert s.values["a"] is True


def test_a_question_waits_for_news(tmp_path):
    async def go():
        s = Shared(tmp_path)
        s.change({"a": 1}, [])
        asked = asyncio.create_task(s.wait(s.rev, s.id, 5))
        await asyncio.sleep(0.05)
        assert not asked.done()
        s.change({"a": 2}, [])
        assert (await asyncio.wait_for(asked, 1))["set"] == {"a": 2}
        assert (await s.wait(s.rev, s.id, 0.05))["set"] == {}
    asyncio.run(go())
