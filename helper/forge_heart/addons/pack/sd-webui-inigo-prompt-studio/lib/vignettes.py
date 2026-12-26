"""Story-first vignettes. Named rows are DNA; pick_vignette composes unique place-fit scenes."""
from __future__ import annotations

import json
import random
import re
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

PLACE_KEYS = (
    "locker_room",
    "underwater",
    "space_station",
    "train_station",
    "train_interior",
    "shopping_mall",
    "flower_field",
    "cherry_blossoms",
    "bar_(place)",
    "throne_room",
    "server_room",
    "waterfall",
    "classroom",
    "library",
    "bathroom",
    "bathtub",
    "shower",
    "bedroom",
    "living_room",
    "kitchen",
    "onsen",
    "bathhouse",
    "church",
    "hospital",
    "office",
    "nightclub",
    "hotel",
    "cafe",
    "gym",
    "rooftop",
    "alley",
    "beach",
    "pool",
    "forest",
    "street",
    "studio",
    "dungeon",
    "spaceship",
    "festival",
    "arcade",
    "laboratory",
    "museum",
    "castle",
    "hallway",
    "clubroom",
    "pier",
    "desert",
    "mountain",
    "balcony",
    "casino",
    "park",
    "lake",
    "ruins",
    "temple",
    "cave",
    "field",
)

PLACE_FAMILY = {
    "classroom": "school",
    "hallway": "school",
    "library": "school",
    "clubroom": "school",
    "gym": "gym",
    "locker_room": "locker",
    "rooftop": "rooftop",
    "bedroom": "private",
    "living_room": "private",
    "kitchen": "private",
    "bathroom": "wet_home",
    "shower": "wet",
    "bathtub": "wet",
    "onsen": "wet",
    "bathhouse": "wet",
    "beach": "beach",
    "pool": "beach",
    "underwater": "beach",
    "pier": "beach",
    "waterfall": "waterfall",
    "forest": "nature",
    "field": "nature",
    "flower_field": "nature",
    "cherry_blossoms": "nature",
    "park": "nature",
    "lake": "nature",
    "mountain": "nature",
    "desert": "nature",
    "ruins": "nature",
    "temple": "nature",
    "cave": "nature",
    "street": "street",
    "alley": "street",
    "cafe": "public",
    "office": "office",
    "church": "church",
    "hospital": "public",
    "museum": "public",
    "nightclub": "club",
    "hotel": "hotel",
    "bar_(place)": "club",
    "casino": "club",
    "space_station": "space",
    "spaceship": "space",
    "laboratory": "space",
    "server_room": "space",
    "studio": "studio",
    "festival": "festival",
    "dungeon": "dungeon",
    "castle": "castle",
    "throne_room": "castle",
    "arcade": "club",
    "train_station": "transit",
    "train_interior": "transit",
    "shopping_mall": "public",
    "balcony": "private",
    "indoor": "indoor",
    "outdoor": "outdoor",
}

FAMILY = {
    "school": {
        "poseSfw": ["sitting", "standing", "leaning_to_the_side", "walking"],
        "poseNsfw": ["sitting", "standing", "against_wall", "kneeling", "bent_over"],
        "actionSfw": ["holding_book", "writing", "walking", ""],
        "actSolo": ["skirt_lift", "upskirt", "flashing", "clothes_lift", "self_fondle", "fingering"],
        "actPartner": ["kissing", "clothed_sex", "groping", "vaginal", "fellatio"],
        "posSolo": ["sitting", "standing"],
        "posPartner": ["sitting", "against_wall", "standing_sex", "kneeling"],
        "framing": ["cowboy_shot", "upper_body", "medium_shot"],
        "expr": ["light_smile", "bored", "blush", ""],
        "lighting": ["window_light", "soft_lighting", "natural_lighting"],
    },
    "gym": {
        "poseSfw": ["standing", "sitting", "squatting"],
        "poseNsfw": ["standing", "sitting", "squatting", "on_back"],
        "actionSfw": ["stretching", ""],
        "actSolo": ["presenting", "flashing", "clothes_lift", "self_fondle"],
        "actPartner": ["kissing", "clothed_sex", "groping"],
        "posSolo": ["standing", "sitting", "squatting"],
        "posPartner": ["against_wall", "sitting"],
        "framing": ["cowboy_shot", "medium_shot"],
        "lighting": ["fluorescent_lamp", "soft_lighting"],
    },
    "locker": {
        "poseSfw": ["sitting", "standing"],
        "poseNsfw": ["sitting", "standing"],
        "actSolo": ["stripping", "flashing", "undressing", "clothes_lift"],
        "actPartner": ["groping", "kissing", "clothed_sex"],
        "posSolo": ["sitting", "standing"],
        "posPartner": ["against_wall", "standing"],
        "framing": ["cowboy_shot", "medium_shot"],
        "lighting": ["fluorescent_lamp", "soft_lighting"],
    },
    "rooftop": {
        "poseSfw": ["standing", "sitting", "leaning_on_rail"],
        "poseNsfw": ["standing", "sitting", "against_wall"],
        "actionSfw": ["", "walking"],
        "actSolo": ["skirt_lift", "flashing", "upskirt", "clothes_lift", "exhibitionism"],
        "actPartner": ["kissing", "clothed_sex"],
        "posSolo": ["standing", "sitting"],
        "posPartner": ["against_wall", "standing_sex", "standing"],
        "framing": ["cowboy_shot", "medium_shot"],
        "lighting": ["sunlight", "golden_hour", "cinematic_lighting"],
    },
    "private": {
        "poseSfw": ["sitting", "lying", "standing", "waking_up"],
        "poseNsfw": ["sitting", "lying", "on_back", "kneeling", "all_fours", "straddling"],
        "actionSfw": ["", "holding_book", "holding_phone", "waking_up"],
        "actSolo": ["self_fondle", "presenting", "female_masturbation", "fingering", "using_vibrator", "shirt_lift", "clothes_lift"],
        "actPartner": ["kissing", "sex", "vaginal", "fellatio", "cunnilingus", "cowgirl_position"],
        "posSolo": ["sitting", "on_back", "lying"],
        "posPartner": ["missionary", "cowgirl_position", "sitting", "doggystyle", "kneeling"],
        "framing": ["cowboy_shot", "medium_shot", "upper_body"],
        "expr": ["blush", "light_smile", ""],
        "lighting": ["window_light", "warm_lighting", "soft_lighting", "dimly_lit"],
    },
    "wet_home": {
        "poseSfw": ["standing", "sitting"],
        "poseNsfw": ["standing", "sitting"],
        "actSolo": ["flashing", "shirt_lift", "clothes_lift", "self_fondle"],
        "actPartner": ["kissing", "groping"],
        "posSolo": ["standing", "sitting"],
        "posPartner": ["standing", "sitting"],
        "framing": ["cowboy_shot", "upper_body"],
        "lighting": ["soft_lighting", "fluorescent_lamp"],
    },
    "wet": {
        "poseSfw": ["sitting", "standing"],
        "poseNsfw": ["sitting", "standing", "against_wall", "kneeling"],
        "actSolo": ["female_masturbation", "fingering", "self_fondle", "washing_body", "using_vibrator"],
        "actPartner": ["kissing", "sex", "cunnilingus", "fellatio"],
        "posSolo": ["sitting", "standing"],
        "posPartner": ["sitting", "against_wall", "kneeling"],
        "framing": ["cowboy_shot", "medium_shot"],
        "lighting": ["soft_lighting", "warm_lighting", "dimly_lit"],
    },
    "beach": {
        "poseSfw": ["standing", "sitting", "reclining"],
        "poseNsfw": ["standing", "sitting", "lying", "on_back", "kneeling"],
        "actionSfw": [""],
        "actSolo": ["presenting", "flashing", "bikini_pull", "self_fondle"],
        "actPartner": ["kissing", "sex", "clothed_sex"],
        "posSolo": ["standing", "sitting", "on_back"],
        "posPartner": ["standing_sex", "missionary", "on_back", "kneeling"],
        "framing": ["cowboy_shot", "medium_shot"],
        "lighting": ["sunlight", "backlighting", "golden_hour"],
    },
    "waterfall": {
        "poseSfw": ["sitting", "standing"],
        "poseNsfw": ["sitting", "standing", "on_back", "kneeling", "against_wall"],
        "actSolo": ["presenting", "female_masturbation", "fingering", "using_vibrator", "bikini_pull"],
        "actPartner": ["kissing", "sex", "vaginal"],
        "posSolo": ["sitting", "standing", "on_back"],
        "posPartner": ["on_back", "missionary", "against_wall", "kneeling"],
        "framing": ["cowboy_shot", "medium_shot"],
        "lighting": ["dappled_sunlight", "volumetric_lighting", "backlighting"],
    },
    "nature": {
        "poseSfw": ["standing", "sitting", "walking"],
        "poseNsfw": ["standing", "sitting", "lying", "against_wall"],
        "actionSfw": ["walking", ""],
        "actSolo": ["flashing", "clothes_lift", "skirt_lift", "presenting", "self_fondle"],
        "actPartner": ["kissing", "sex", "clothed_sex"],
        "posSolo": ["standing", "sitting", "on_back"],
        "posPartner": ["against_wall", "missionary", "standing_sex"],
        "framing": ["cowboy_shot", "medium_shot"],
        "lighting": ["dappled_sunlight", "sunlight", "golden_hour"],
    },
    "street": {
        "poseSfw": ["standing", "walking"],
        "poseNsfw": ["standing", "against_wall", "kneeling"],
        "actionSfw": ["walking", ""],
        "actSolo": ["flashing", "upskirt", "exhibitionism", "skirt_lift"],
        "actPartner": ["kissing", "clothed_sex", "groping", "fellatio"],
        "posSolo": ["standing"],
        "posPartner": ["against_wall", "standing_sex", "kneeling"],
        "framing": ["cowboy_shot", "medium_shot"],
        "lighting": ["sunlight", "cinematic_lighting", "neon_lights"],
    },
    "public": {
        "poseSfw": ["sitting", "standing"],
        "poseNsfw": ["sitting", "standing"],
        "actionSfw": ["", ""],
        "actSolo": ["skirt_lift", "upskirt", "clothes_lift", "flashing"],
        "actPartner": ["kissing", "groping", "clothed_sex"],
        "posSolo": ["sitting", "standing"],
        "posPartner": ["sitting", "against_wall"],
        "framing": ["cowboy_shot", "upper_body"],
        "lighting": ["window_light", "soft_lighting", "warm_lighting"],
    },
    "office": {
        "poseSfw": ["sitting", "standing"],
        "poseNsfw": ["sitting", "standing", "against_wall", "kneeling", "bent_over"],
        "actionSfw": ["", "holding_paper"],
        "actSolo": ["skirt_lift", "clothes_lift", "shirt_lift", "fingering"],
        "actPartner": ["kissing", "clothed_sex", "fellatio", "sex"],
        "posSolo": ["sitting", "standing"],
        "posPartner": ["sitting", "against_wall", "kneeling", "bent_over"],
        "framing": ["cowboy_shot", "upper_body", "medium_shot"],
        "lighting": ["window_light", "fluorescent_lamp", "soft_lighting"],
    },
    "church": {
        "poseSfw": ["standing", "sitting", "kneeling"],
        "poseNsfw": ["standing", "sitting", "kneeling"],
        "actionSfw": [""],
        "actSolo": ["flashing", "clothes_lift", "exhibitionism", "skirt_lift"],
        "actPartner": ["kissing", "clothed_sex"],
        "posSolo": ["kneeling", "sitting", "standing"],
        "posPartner": ["against_wall", "standing_sex", "kneeling"],
        "framing": ["cowboy_shot", "medium_shot"],
        "lighting": ["dramatic_lighting", "soft_lighting"],
    },
    "club": {
        "poseSfw": ["standing", "sitting", "dancing"],
        "poseNsfw": ["standing", "sitting", "against_wall"],
        "actionSfw": ["dancing", ""],
        "actSolo": ["flashing", "clothes_lift", "presenting", "self_fondle"],
        "actPartner": ["kissing", "groping", "clothed_sex", "handjob"],
        "posSolo": ["standing", "sitting"],
        "posPartner": ["against_wall", "sitting", "standing_sex"],
        "framing": ["cowboy_shot", "medium_shot"],
        "lighting": ["neon_lights", "dimly_lit", "colored_lighting"],
    },
    "hotel": {
        "poseSfw": ["sitting", "standing", "lying"],
        "poseNsfw": ["sitting", "lying", "on_back", "kneeling", "straddling"],
        "actSolo": ["female_masturbation", "fingering", "presenting", "flashing", "exhibitionism"],
        "actPartner": ["sex", "vaginal", "fellatio", "kissing", "cowgirl_position"],
        "posSolo": ["on_back", "sitting", "standing"],
        "posPartner": ["missionary", "cowgirl_position", "kneeling", "against_wall"],
        "framing": ["cowboy_shot", "medium_shot"],
        "lighting": ["dimly_lit", "warm_lighting", "cinematic_lighting", "city_lights"],
    },
    "space": {
        "poseSfw": ["standing", "sitting"],
        "poseNsfw": ["standing", "sitting", "on_back", "against_wall"],
        "actSolo": ["clothes_lift", "fingering", "female_masturbation", "flashing"],
        "actPartner": ["kissing", "sex", "clothed_sex"],
        "posSolo": ["sitting", "standing", "on_back"],
        "posPartner": ["against_wall", "on_back", "missionary", "sitting"],
        "framing": ["cowboy_shot", "medium_shot", "upper_body"],
        "lighting": ["cool_lighting", "cinematic_lighting", "rim_lighting"],
    },
    "studio": {
        "poseSfw": ["standing", "sitting"],
        "poseNsfw": ["standing", "sitting", "kneeling", "lying"],
        "actSolo": ["presenting", "clothes_lift", "self_fondle"],
        "actPartner": ["kissing"],
        "posSolo": ["sitting", "standing"],
        "posPartner": ["standing"],
        "framing": ["portrait", "upper_body", "cowboy_shot"],
        "lighting": ["studio_lighting", "soft_lighting", "rim_lighting"],
    },
    "festival": {
        "poseSfw": ["standing", "walking", "sitting"],
        "poseNsfw": ["standing", "against_wall"],
        "actionSfw": ["walking", "eating", ""],
        "actSolo": ["flashing", "clothes_lift"],
        "actPartner": ["kissing", "clothed_sex"],
        "posSolo": ["standing"],
        "posPartner": ["against_wall", "standing_sex"],
        "framing": ["cowboy_shot", "medium_shot"],
        "lighting": ["warm_lighting", "night"],
    },
    "dungeon": {
        "poseSfw": ["standing", "kneeling"],
        "poseNsfw": ["kneeling", "against_wall", "on_back", "lying"],
        "actSolo": ["presenting", "bound"],
        "actPartner": ["sex", "against_wall", "fellatio"],
        "posSolo": ["kneeling", "on_back"],
        "posPartner": ["against_wall", "on_back", "kneeling", "missionary"],
        "framing": ["cowboy_shot", "medium_shot"],
        "lighting": ["dramatic_lighting", "dimly_lit"],
    },
    "castle": {
        "poseSfw": ["standing", "sitting", "leaning_on_rail"],
        "poseNsfw": ["standing", "sitting", "kneeling", "against_wall"],
        "actSolo": ["clothes_lift", "flashing", "presenting"],
        "actPartner": ["kissing", "clothed_sex", "sex", "fellatio"],
        "posSolo": ["standing", "sitting", "kneeling"],
        "posPartner": ["against_wall", "sitting", "kneeling"],
        "framing": ["cowboy_shot", "medium_shot"],
        "lighting": ["cinematic_lighting", "dramatic_lighting", "sunlight"],
    },
    "transit": {
        "poseSfw": ["standing", "sitting"],
        "poseNsfw": ["standing", "sitting"],
        "actionSfw": [""],
        "actSolo": ["upskirt", "flashing", "skirt_lift"],
        "actPartner": ["groping", "clothed_sex", "fellatio"],
        "posSolo": ["standing", "sitting"],
        "posPartner": ["standing_sex", "sitting", "kneeling"],
        "framing": ["cowboy_shot", "upper_body"],
        "lighting": ["fluorescent_lamp", "soft_lighting"],
    },
    "indoor": {
        "poseSfw": ["standing", "sitting"],
        "poseNsfw": ["standing", "sitting", "lying", "against_wall", "kneeling"],
        "actionSfw": [""],
        "actSolo": ["self_fondle", "clothes_lift", "flashing", "skirt_lift", "fingering"],
        "actPartner": ["kissing", "clothed_sex", "sex"],
        "posSolo": ["sitting", "standing"],
        "posPartner": ["against_wall", "sitting", "missionary", "kneeling"],
        "framing": ["cowboy_shot", "medium_shot", "upper_body"],
        "lighting": ["soft_lighting", "cinematic_lighting", "window_light"],
    },
    "outdoor": {
        "poseSfw": ["standing", "sitting", "walking"],
        "poseNsfw": ["standing", "sitting", "lying", "against_wall", "kneeling"],
        "actionSfw": ["walking", ""],
        "actSolo": ["flashing", "exhibitionism", "skirt_lift", "clothes_lift", "presenting"],
        "actPartner": ["kissing", "clothed_sex", "sex"],
        "posSolo": ["standing", "sitting"],
        "posPartner": ["against_wall", "standing_sex", "missionary", "kneeling"],
        "framing": ["cowboy_shot", "medium_shot"],
        "lighting": ["sunlight", "cinematic_lighting", "golden_hour"],
    },
}

RECENT_STORY_N = 128
_RECENT_STORIES: list[str] = []
_LAST: dict[str, Any] | None = None
_FALL = ["tennis_uniform", "racket", "cheerleader"]

_DATA: list[dict[str, Any]] | None = None


def load_vignettes() -> list[dict[str, Any]]:
    global _DATA, PLACE_KEYS
    if _DATA is not None:
        return _DATA
    path = DATA_DIR / "vignettes.json"
    raw: Any = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []
    if isinstance(raw, dict):
        keys = raw.get("placeKeys") or []
        if keys:
            PLACE_KEYS = tuple(keys)
        _DATA = list(raw.get("vignettes") or [])
    else:
        _DATA = list(raw or [])
    return _DATA


def place_id(blob: str) -> str:
    load_vignettes()
    s = (blob or "").lower()
    for k in PLACE_KEYS:
        if re.search(rf"\b{re.escape(k)}\b", s):
            return k
    if re.search(r"\bindoors\b", s):
        return "indoor"
    if re.search(r"\boutdoors\b", s):
        return "outdoor"
    return ""


def _matches_mode(v: dict, mode: str) -> bool:
    modes = v.get("modes") or ["sfw", "nsfw"]
    return mode in modes or "both" in modes


def _matches_scenario(v: dict, scenario: str) -> bool:
    if not scenario:
        return True
    sc = v.get("scenarios") or []
    if not sc:
        return True
    return scenario in sc or "any" in sc


def _uniq(seq) -> list:
    out = []
    seen = set()
    for x in seq or []:
        if not x or x in seen:
            continue
        seen.add(x)
        out.append(x)
    return out


def _remember(vid: str) -> None:
    if not vid:
        return
    if vid in _RECENT_STORIES:
        _RECENT_STORIES.remove(vid)
    _RECENT_STORIES.insert(0, vid)
    del _RECENT_STORIES[RECENT_STORY_N:]


def _rows_for(pid: str, mode: str, scenario: str, genre: str = "") -> list[dict[str, Any]]:
    rows = load_vignettes()
    pool = [v for v in rows if pid in (v.get("places") or []) and _matches_mode(v, mode)]
    scen = [v for v in pool if _matches_scenario(v, scenario)]
    if scen:
        pool = scen
    g = (genre or "").strip().lower()
    if g and g not in ("any", "", "none"):
        themed = [v for v in pool if (v.get("genre") or "") == g]
        if themed:
            pool = themed
    if not pool:
        fam = PLACE_FAMILY.get(pid) or ""
        if pid in ("indoor", "outdoor"):
            fallback = pid
        elif fam in ("beach", "nature", "outdoor", "rooftop", "street"):
            fallback = "outdoor"
        else:
            fallback = "indoor"
        pool = [v for v in rows if fallback in (v.get("places") or []) and _matches_mode(v, mode)]
        scen = [v for v in pool if _matches_scenario(v, scenario)]
        if scen:
            pool = scen
        if g and g not in ("any", "", "none"):
            themed = [v for v in pool if (v.get("genre") or "") == g]
            if themed:
                pool = themed
    return pool


def collect_slots(pid: str, mode: str, scenario: str = "", gender: str = "female", genre: str = "") -> dict[str, Any]:
    nsfw = mode == "nsfw"
    partner = scenario in ("partner", "yuri", "yaoi")
    suggestive = scenario == "suggestive"
    rows = _rows_for(pid, mode, scenario, genre)
    fam = FAMILY.get(PLACE_FAMILY.get(pid) or ("outdoor" if pid == "outdoor" else "indoor")) or FAMILY["indoor"]
    fashion_key = "fashionIdsMale" if gender == "male" else "fashionIds"
    forbid = _uniq([t for r in rows for t in (r.get("forbid") or [])])
    hard_solo = [
        "female_masturbation",
        "masturbation",
        "fingering",
        "using_vibrator",
        "riding_dildo",
        "object_insertion",
        "spreading_own_pussy",
    ]
    hard_partner = ["sex", "vaginal", "fellatio", "cunnilingus", "clothed_sex", "handjob", "anal", "paizuri"]
    nsfw_solo = _uniq([t for r in rows for t in (r.get("nsfwActSolo") or [])] + list(fam.get("actSolo") or []))
    nsfw_part = _uniq([t for r in rows for t in (r.get("nsfwActPartner") or [])] + list(fam.get("actPartner") or []))
    if nsfw and not suggestive:
        fam_name = PLACE_FAMILY.get(pid) or ("outdoor" if pid == "outdoor" else "indoor")
        if fam_name == "church":
            nsfw_solo = _uniq(["fingering", "female_masturbation", "exhibitionism"] + nsfw_solo)
            nsfw_part = _uniq(["clothed_sex", "kissing", "fingering"] + nsfw_part)
        else:
            nsfw_solo = _uniq(hard_solo + ["flashing", "exhibitionism", "clothes_lift", "skirt_lift"] + nsfw_solo)
            nsfw_part = _uniq(hard_partner + nsfw_part)
    return {
        "pid": pid,
        "rows": rows,
        "pose": _uniq([t for r in rows for t in (r.get("pose") or [])] + list(fam.get("poseNsfw" if nsfw else "poseSfw") or [])),
        "framing": _uniq(
            [t for r in rows for t in (r.get("framing") or [])]
            + list(fam.get("framing") or [])
        ),
        "fashionIds": _uniq([t for r in rows for t in (r.get(fashion_key) or r.get("fashionIds") or [])]),
        "fashionIdsMale": _uniq([t for r in rows for t in (r.get("fashionIdsMale") or [])]),
        "actionSfw": _uniq([t for r in rows for t in (r.get("actionSfw") or [])] + list(fam.get("actionSfw") or [])),
        "nsfwActSolo": nsfw_solo,
        "nsfwActPartner": nsfw_part,
        "nsfwPosSolo": _uniq([t for r in rows for t in (r.get("nsfwPosSolo") or [])] + list(fam.get("posSolo") or [])),
        "nsfwPosPartner": _uniq([t for r in rows for t in (r.get("nsfwPosPartner") or [])] + list(fam.get("posPartner") or [])),
        "expression": _uniq([t for r in rows for t in (r.get("expression") or [])] + list(fam.get("expr") or [])),
        "lighting": _uniq([t for r in rows for t in (r.get("lighting") or [])] + list(fam.get("lighting") or [])),
        "outfitScope": _uniq([r.get("outfitScope") for r in rows if r.get("outfitScope")]),
        "genre": _uniq([r.get("genre") for r in rows if r.get("genre")]),
        "labels": _uniq([r.get("label") for r in rows if r.get("label")]),
        "forbid": forbid or list(_FALL),
        "partner": partner,
        "suggestive": suggestive,
        "nsfw": nsfw,
    }


def _n(seq) -> int:
    return max(1, len(seq or []))


def slot_count(slots: dict) -> int:
    acts = slots["nsfwActPartner"] if slots["nsfw"] and slots["partner"] else (
        slots["nsfwActSolo"] if slots["nsfw"] else slots["actionSfw"]
    )
    return _n(slots["pose"]) * _n(acts) * _n(slots["framing"]) * _n(slots["fashionIds"]) * _n(slots["lighting"])


def count_possibilities(mode: str = "sfw", scenario: str = "", gender: str = "female") -> int:
    seen = set()
    total = 0
    for pid in list(PLACE_KEYS) + ["indoor", "outdoor"]:
        if pid in seen:
            continue
        seen.add(pid)
        total += slot_count(collect_slots(pid, mode, scenario, gender))
    return total


def _pick(seq):
    seq = [x for x in (seq or []) if x or x == ""]
    if not seq:
        return ""
    return random.choice(seq)


def _compose(slots: dict, prefer_id: str = "") -> dict[str, Any]:
    global _LAST
    if prefer_id and _LAST and _LAST.get("id") == prefer_id:
        want = "partner" if slots.get("partner") else ("suggestive" if slots.get("suggestive") else "solo")
        scen = (_LAST.get("scenarios") or [""])[0]
        if scen == want:
            return _LAST
    acts = slots["nsfwActPartner"] if slots["nsfw"] and slots["partner"] else (
        slots["nsfwActSolo"] if slots["nsfw"] else slots["actionSfw"]
    )
    pos_pool = slots["nsfwPosPartner"] if slots["nsfw"] and slots["partner"] else (
        slots["nsfwPosSolo"] if slots["nsfw"] else []
    )

    def once() -> dict[str, Any]:
        pose = _pick(slots["pose"]) or "standing"
        scope = _pick(slots["outfitScope"])
        act_pool = list(acts or [])
        if slots.get("nsfw") and not slots.get("suggestive"):
            hard = [
                a
                for a in act_pool
                if re.search(
                    r"masturb|finger|vibrator|dildo|vaginal|fellatio|cunnilingus|paizuri|clothed_sex|object_insertion|spreading_own|presenting_pussy|(^|_)sex$|anal|handjob",
                    a or "",
                )
            ]
            flash = [
                a
                for a in act_pool
                if re.match(r"^(flashing|exhibitionism|clothes_lift|skirt_lift|shirt_lift|upskirt|bikini_pull)$", a or "")
            ]
            if scope == "nude" and hard:
                act_pool = hard
            elif flash and random.random() < 0.3:
                act_pool = flash
            elif hard:
                act_pool = hard
        if scope == "nude":
            filtered = [a for a in act_pool if not re.match(r"^(flashing|upskirt|skirt_lift|clothes_lift|exhibitionism)$", a or "")]
            if filtered:
                act_pool = filtered
            else:
                act_pool = [a for a in (acts or []) if not re.match(r"^(flashing|upskirt|skirt_lift|clothes_lift|exhibitionism)$", a or "")]
        act = _pick(act_pool)
        framing = _pick(slots["framing"]) or "cowboy_shot"
        fashion = _pick(slots["fashionIds"])
        fashion_m = _pick(slots["fashionIdsMale"])
        light = _pick(slots["lighting"])
        expr = _pick(slots["expression"])
        pos = pose if pose in pos_pool else (_pick(pos_pool) or pose)
        seed = _pick(slots["labels"]) or slots["pid"]
        vid = "|".join([slots["pid"], pose, act or "-", framing, fashion or "-", light or "-", scope or "-", expr or "-"])
        label = f"{seed} · {act.replace('_', ' ')}" if act else seed
        return {
            "id": vid,
            "label": label,
            "places": [slots["pid"]],
            "modes": ["nsfw"] if slots["nsfw"] else ["sfw"],
            "scenarios": (
                ["partner"]
                if slots["partner"]
                else (["suggestive"] if slots.get("suggestive") else ["solo"])
            ),
            "fashionIds": [fashion] if fashion else [],
            "fashionIdsMale": [fashion_m] if fashion_m else list(slots["fashionIdsMale"][:1]),
            "outfitScope": scope or "",
            "pose": [pose],
            "framing": [framing],
            "actionSfw": [act] if act and not slots["nsfw"] else ([""] if not slots["nsfw"] else []),
            "actionNsfw": [act] if slots["nsfw"] and not slots["partner"] and act else [""],
            "nsfwActSolo": [act] if act and not slots["partner"] else [],
            "nsfwPosSolo": [pos] if not slots["partner"] else [],
            "nsfwActPartner": [act] if slots["partner"] and act else [],
            "nsfwPosPartner": [pos] if slots["partner"] else [],
            "expression": [expr] if expr else [],
            "lighting": [light] if light else [],
            "forbid": slots["forbid"],
            "genre": _pick(slots.get("genre") or []) or "",
            "composed": True,
        }

    for _ in range(48):
        story = once()
        if story["id"] not in _RECENT_STORIES:
            return story
    return once()


def pick_vignette(
    place_tags: str,
    mode: str = "sfw",
    scenario: str = "",
    gender: str = "female",
    prefer_id: str = "",
    skip_remember: bool = False,
    genre: str = "",
) -> dict[str, Any] | None:
    global _LAST
    mode = "nsfw" if mode == "nsfw" else "sfw"
    pid = place_id(place_tags) or ("indoor" if re.search(r"\bindoors\b", place_tags or "") else "outdoor")
    if prefer_id and _LAST and _LAST.get("id") == prefer_id and _matches_scenario(_LAST, scenario):
        return _LAST
    slots = collect_slots(pid, mode, scenario, gender, genre)
    if not slots["rows"] and not slots["pose"]:
        return None
    picked = _compose(slots, prefer_id)
    _LAST = picked
    if picked and not skip_remember:
        _remember(str(picked.get("id") or ""))
    return picked


def strip_forbid(tags: list[str], story: dict | None, keep=None) -> list[str]:
    if not story:
        return tags
    ban = set(story.get("forbid") or [])
    if not ban:
        return tags
    return [t for t in tags if t not in ban or (keep and keep(t))]
