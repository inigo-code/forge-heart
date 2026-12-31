import asyncio, json
from pathlib import Path

import pytest

from forge_heart import extensions as ext
from forge_heart.addons.inigo import PACK, Addon
from forge_heart.addons.pack import ages
from forge_heart.downloads import Trouble
from forge_heart.store import Store

PEOPLE = json.loads((PACK / "data" / "characters.json").read_text("utf-8"))
NSFW = {"mode": "nsfw", "subject": "female", "outfit_scope": "any", "scenario": "(random)"}


@pytest.mark.parametrize("who", ["Anya Forger", "Blossom", "Toph Beifong", "Kinomoto Sakura", "Hermione Granger", "Someone New"])
@pytest.mark.parametrize("how", [{}, {"mode": "sfw", "outfit_scope": "lingerie"}, {"mode": "sfw", "outfit_scope": "nude"}, {"mode": "sfw", "scenario": "suggestive"}])
def test_only_adults(who, how):
    out = ages.fit({**NSFW, **how, "character": who}, PEOPLE)
    assert not ages.revealing(out) and out["character"] == who


def test_random_is_an_adult():
    for subject in ("female", "male"):
        assert all(ages.fit({**NSFW, "subject": subject, "character": "(random)"}, PEOPLE)["character"] in ages.ADULTS[subject] for _ in range(2000))


@pytest.mark.parametrize("text", ["anya forger, smile", r"anya_\(spy_x_family\)", "<lora:anya_forger_v2:0.8>", "a young girl", "Killua Zoldyck", "1girl, child", "loli"])
def test_named_in_the_prompt(text):
    assert not ages.allowed({**NSFW, "character": "Tifa Lockhart"}, PEOPLE, text)
    assert not ages.allowed({**NSFW, "character": "Tifa Lockhart", "always_include": text}, PEOPLE)


@pytest.mark.parametrize("who, text", [("Shego", "shego, (kim_possible), park"), ("Palutena", "palutena, \\(kid_icarus\\), temple"), ("Tsunade", "tsunade_\\(naruto\\), (naruto)")])
def test_a_series_is_not_a_person(who, text):
    assert ages.allowed({**NSFW, "character": who}, PEOPLE, text)
    assert not ages.allowed({**NSFW, "character": who}, PEOPLE, text + ", Ariel")


@pytest.mark.parametrize("text", ["tifa lockhart, red dress, power lines", "harbour at dawn, red boats", "adult woman, office"])
def test_ordinary_words(text):
    assert ages.allowed({**NSFW, "character": "Tifa Lockhart"}, PEOPLE, text)


def test_no_school():
    assert ages.tidy(NSFW, "red_dress, school_uniform, classroom, smile") == "red_dress, smile"


class Http:
    async def get(self, *a, **k):
        labels = ["Use Inigo", "Keep this scene", "Subject", "Mode", "Character", "Clothes", "Scenario", "Second character", "Also in the scene"]
        return type("R", (), {"json": lambda s: [{"name": "inigo prompt", "args": [{"label": x} for x in labels]}], "status_code": 404})()


def job(*args, prompt=""):
    a = Addon(type("F", (), {"http": Http()})())
    p = {"prompt": prompt, "alwayson_scripts": {"inigo prompt": {"args": list(args)}}}
    asyncio.run(a.before_job(p))
    return p["alwayson_scripts"]["inigo prompt"]["args"]


def test_jobs_are_held_to_it():
    with pytest.raises(Trouble):
        job(True, False, "female", "nsfw", "Anya Forger", "any", "(random)")
    with pytest.raises(Trouble):
        job(True, False, "female", "nsfw", "Tifa Lockhart", "any", "(random)", prompt="anya forger")
    assert job(True, False, "female", "nsfw", "(random)", "any", "(random)")[4] in ages.ADULTS["female"]
    assert job(True, False, "female", "sfw", "Anya Forger", "any", "(random)")[4] == "Anya Forger"


@pytest.mark.parametrize("second, group", [("Anya Forger", []), ("(none)", ["Anya Forger"]), ("Yor Briar", ["Ada Wong", "Anya Forger"]), ("Someone New", [])])
def test_everyone_in_the_scene_is_held_to_it(second, group):
    with pytest.raises(Trouble):
        job(True, False, "female", "nsfw", "Tifa Lockhart", "any", "group", second, group)
    assert job(True, False, "female", "sfw", "Tifa Lockhart", "any", "(random)", second, group)[7:] == [second, group]


def test_adults_together_are_left_alone():
    assert job(True, False, "female", "nsfw", "Tifa Lockhart", "any", "group", "Yor Briar", ["Ada Wong"])[4:] == ["Tifa Lockhart", "any", "group", "Yor Briar", ["Ada Wong"]]


@pytest.fixture
def here(tmp_path):
    s = Store(tmp_path / "data")
    (tmp_path / "forge").mkdir()
    s.settings["forge_dir"] = str(tmp_path / "forge")
    f = type("F", (), {"store": s, "options": lambda self: {}, "since": lambda self: None})()
    return ext.Extensions(f, tmp_path / "tools", [Addon.packed])


def test_packed_in_and_updated(here):
    name = asyncio.run(here.add_packed("inigo"))
    p = here.root / name
    assert (p / "scripts/inigo_prompt_studio.py").is_file() and here.offered()[0]["have"] and not here.newer(p)
    with pytest.raises(Trouble):
        asyncio.run(here.add_packed("inigo"))
    (p / "kept").mkdir(); (p / "kept/x.json").write_text("1"); (p / "forge-heart.json").write_text('{"id":"inigo","version":"old"}')
    assert here.newer(p)
    asyncio.run(here.update(name))
    assert not here.newer(p) and (p / "kept/x.json").read_text() == "1"


def test_a_link_is_only_unhooked(here, tmp_path):
    import _winapi
    real = tmp_path / "his"; real.mkdir(); (real / "work.txt").write_text("mine")
    here.root.mkdir(parents=True)
    _winapi.CreateJunction(str(real), str(here.root / "his"))
    asyncio.run(here.remove("his"))
    assert (real / "work.txt").read_text() == "mine" and not (here.root / "his").exists()


def test_everyday_scenes_stay_dressed():
    """Everyday scenes used to give anyone swimwear and baths. Now they are written again until they're ordinary."""
    said, asked = iter(["1girl, red_bikini, beach", "1girl, bathtub, smile", "1girl, medium_breasts, red_dress, garden"]), []

    def roll(who):
        asked.append(who)
        return next(said), "bad"
    out = ages.scene(roll, {"subject": "female", "character": "(random)"}, PEOPLE, {"character": "Anya Forger"}, {})
    assert out == ("1girl, red_dress, garden", "bad") and asked == ["(random)", "Anya Forger", "Anya Forger"]
    assert ages.scene(lambda who: ("1girl, red_bikini, smile", ""), {"character": "Anya Forger"}, PEOPLE, {}, {})[0] == "1girl, smile, fully_clothed"


def test_a_bikini_by_name_is_for_adults():
    asked = {"mode": "sfw", "outfit_scope": "any", "outfit": "Beachwear / swim / Classic bikini"}
    assert not ages.allowed({**asked, "character": "Anya Forger"}, PEOPLE) and ages.allowed({**asked, "character": "Tifa Lockhart"}, PEOPLE)
    pins = {"pin_outfit": "red_bikini, sandals"}
    ages.scene(lambda who: ("smile", ""), {"character": "Anya Forger"}, PEOPLE, {}, pins)
    assert not pins


def test_the_list_knows_every_kind_of_revealing_clothes():
    from forge_heart.addons.pack import ages as rule
    for word in ("light_blue_tankini", "monokini", "one-piece", "black_leotard", "open_clothes", "skirt_pull", "boxer_briefs", "slip_dress", "strapless_dress"):
        assert rule.BODY.search(rule._plain(word)) or rule.BODY.search(word), word
    for word in ("bubble", "slippers", "sweatpants", "open_jacket", "transparent_background", "overexposed", "leg_lift", "tank_top"):
        assert not rule.BODY.search(rule._plain(word)), word
