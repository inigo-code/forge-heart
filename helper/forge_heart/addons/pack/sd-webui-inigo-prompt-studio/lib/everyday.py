"""Everyday stories: a place, a pose, something to do, and light that belong together.

Python twin of codebase/js/everyday.js. The stories and rules live there and come
here as data/everyday.json through `npm run sync:extension`; only the logic is written twice.
"""
from __future__ import annotations

import json
import random
import re
from pathlib import Path
from typing import Any

from .vignettes import load_vignettes

_PATH = Path(__file__).resolve().parent.parent / "data" / "everyday.json"
_DATA: dict[str, Any] | None = None
_ROWS: list[dict[str, Any]] | None = None
_KEYS: set[str] = set()

RECENT_N = 60
_RECENT_ROWS: list[str] = []
_RECENT_SHOTS: list[str] = []


def data() -> dict[str, Any]:
    global _DATA
    if _DATA is None:
        _DATA = json.loads(_PATH.read_text(encoding="utf-8")) if _PATH.is_file() else {}
    return _DATA


def ready() -> bool:
    return bool(data().get("stories"))


def genres() -> list[str]:
    return [g["id"] for g in data().get("genres") or []] or ["any", "cozy"]


def genre_choices() -> list[str]:
    """What the menu shows: "slice of life", not "slice"."""
    named = [g["label"].split(" (")[0].lower() for g in data().get("genres") or []]
    return ["any", *named[1:]] if named else ["any", "cozy"]


def genre_id(choice: str) -> str:
    word = str(choice or "").strip().lower().split(" ")[0]
    return word if word in genres() else "any"


def _hit(key: str, text: str) -> bool:
    return bool(re.search(data()[key], text or ""))


def tags_of(place: str) -> list[str]:
    return [re.sub(r"\s+", "_", t.strip()) for t in str(place or "").lower().split(",") if t.strip()]


def _pick(items: list) -> Any:
    return random.choice(items) if items else ""


def all_rows() -> list[dict[str, Any]]:
    global _ROWS, _KEYS
    if _ROWS is None:
        retold = data().get("retold") or {}
        _ROWS = [{**r, **retold.get(r.get("id"), {})} for r in load_vignettes() if "sfw" in (r.get("modes") or [])] + list(data().get("stories") or [])
        _KEYS = {k for r in _ROWS for k in r.get("places") or []}
    return _ROWS


def places_of(place: str) -> list[str]:
    """Story places this location stands for, most telling first."""
    all_rows()
    d = data()
    tags = tags_of(place)
    out: list[str] = []

    def add(k: str) -> None:
        if k and k not in out:
            out.append(k)

    for t in tags:
        if t in d["placeFirst"]:
            add(t)
    for t in tags:
        add(d["placeAlias"].get(t) or (t if t in _KEYS else ""))
    if ("day" in tags or "full_moon" not in tags) and "moonlit" in out:
        out.remove("moonlit")
    add("indoor" if "indoors" in tags else "outdoor")
    return out


def time_of(text: str) -> str:
    s = str(text or "").lower()
    for hour in ("night", "dusk", "day"):
        if re.search(data()["time"][hour], s):
            return hour
    return ""


def _has_any(tags: list[str], words: list[str]) -> bool:
    return any(t == w or w in t.split("_") for w in words or [] for t in tags)


def _is_wet(tags: list[str]) -> bool:
    return any(t in ("rain", "rainy", "heavy_rain", "storm") for t in tags)


def _fits(row: dict, tags: list[str], place: str) -> bool:
    needs = row.get("needs") or []
    if needs and not _has_any(tags, needs):
        return False
    if row.get("avoid") and _has_any(tags, row["avoid"]):
        return False
    if row.get("dry") and _is_wet(tags):
        return False
    if "rain" in tags and "outdoors" in tags and "rain" not in needs:
        return False  # out in the rain, the rain is the story
    label = str(row.get("label") or "").lower()
    evening = "evening" in label
    row_time = time_of(label) or ("dusk" if evening else "")
    place_time = time_of(place)
    if row_time and place_time and row_time != place_time and not (row_time == "dusk" and evening and place_time == "night"):
        return False
    if re.search(r"\brain(y|s|ing)?\b", label) and not _is_wet(tags):
        return False
    if re.search(r"\bsnow", label) and not _has_any(tags, ["snow", "winter"]):
        return False
    return True


def light_fits(light: str, place: str) -> bool:
    if not light:
        return True
    ban = data()["lightBan"]
    tags = tags_of(place)
    hour = time_of(place)
    if hour and re.search(f"^({ban[hour]})$", light):
        return False
    if _is_wet(tags) and re.search(f"^({ban['rain']})$", light):
        return False
    if "indoors" in tags and re.search(f"^({ban['indoor']})$", light):
        return False
    return not ("outdoors" in tags and light == "window_light")


def is_clear(light: str) -> bool:
    return bool(light) and not _hit("muddy", light)


def clear_light(place: str) -> str:
    """A light that reads well here, for a place whose own light would turn muddy."""
    tags = tags_of(place)
    if "indoors" in tags:
        return "warm_lighting"
    if "outdoors" not in tags:
        return "soft_lighting"
    hour = time_of(place)
    if _is_wet(tags) or re.search(r"fog|mist|overcast|storm", ",".join(tags)):
        return "street_lights" if hour == "night" else "soft_lighting"
    if hour == "night":
        return "moonlight"
    if hour == "dusk":
        return "golden_hour"
    return "daylight" if _has_any(tags, ["snow", "winter"]) else "sunlight"


def prop_fits(prop: str, place: str) -> bool:
    d = data()
    p = str(prop or "").lower()
    if not p:
        return True
    tags = tags_of(place)
    if "outdoors" in tags and p in d["indoorProps"]:
        return False
    if "indoors" in tags and p in d["outdoorProps"]:
        return False
    need = d["propNeeds"].get(p)
    return not need or bool(re.search(need, ",".join(tags)))


def _rows_for(place: str, genre: str) -> list[dict]:
    rows = all_rows()
    tags = tags_of(place)
    g = str(genre or "").lower()
    keys = places_of(place)
    if g and g not in ("any", "none"):
        for k in keys:
            hit = [r for r in rows if r.get("genre") == g and k in r["places"] and _fits(r, tags, place)]
            if hit:
                return hit
    for k in keys:
        hit = [r for r in rows if k in r["places"] and _fits(r, tags, place)]
        if hit:
            return hit
    return []


def place_has_genre(place: str, genre: str) -> bool:
    """Does this place have a story of that genre? Auto Generate only goes where it does."""
    g = str(genre or "").lower()
    if not g or g in ("any", "none"):
        return True
    tags = tags_of(place)
    keys = [k for k in places_of(place) if k not in ("indoor", "outdoor")]
    return any(r.get("genre") == g and any(k in r["places"] for k in keys) and _fits(r, tags, place) for r in all_rows())


def _is_plain(r: dict) -> bool:
    d = data()
    ids = r.get("fashionIds") or []
    return (r.get("outfitScope") or "") not in d["bareScopes"] and not (all(f in d["bareFashion"] for f in ids))


def _is_for_all(r: dict) -> bool:
    d = data()
    return (
        _is_plain(r)
        and r.get("outfitScope") != "swimwear"
        and not any(f in d["bareFashion"] for f in r.get("fashionIds") or [])
        and not _hit("notForAll", str(r.get("label") or "").lower())
    )


def pick(place: str, genre: str = "", gender: str = "female", adult: bool = True, own_clothes: bool = False) -> dict | None:
    """One everyday story for a place. adult=False keeps to stories for everyone."""
    d = data()
    pose_class = d["poseClass"]
    place = str(place or "")
    tags = tags_of(place)
    test = _is_plain if adult else _is_for_all
    rows = [r for r in _rows_for(place, genre) if test(r)]
    if not rows:
        base = "indoor" if "indoors" in tags else "outdoor"
        rows = [r for r in all_rows() if base in r["places"] and _is_for_all(r) and _fits(r, tags, place)]
    if not rows:
        return None
    if own_clothes:
        rows = [r for r in rows if not _hit("ownClothes", str(r.get("label") or "").lower())] or rows

    # Least recently told first, so a place goes through its stories before repeating.
    last = {rid: i for i, rid in enumerate(_RECENT_ROWS)}
    oldest = min(last.get(r["id"], -1) for r in rows)
    row = _pick([r for r in rows if last.get(r["id"], -1) == oldest])

    act = _pick(row.get("actionSfw") or [""])
    pose = _pick(row.get("pose") or ["standing"])
    # The everyday filter takes "against_wall" out, so say it the way it stays in.
    if pose == "against_wall":
        pose = "leaning_on_object"
    # An action that is itself a way of moving becomes the pose.
    if act in ("walking", "dancing", "running", "jumping", "stretching"):
        if act != "stretching" or pose_class.get(pose) == "upright":
            pose = act
        act = "" if act == pose else act
    if pose in ("sleeping", "waking_up"):
        act, pose = pose, "lying"
    elif act == "sleeping" and pose_class.get(pose) == "upright":
        act = ""

    lights = [t for t in row.get("lighting") or [] if t not in d["timeWords"] and light_fits(t, place)]
    hours = [] if time_of(place) or "indoors" in tags else [t for t in row.get("lighting") or [] if t in d["timeWords"]]
    male = gender == "male"
    clothes = (row.get("fashionIdsMale") if male else row.get("fashionIds")) or row.get("fashionIds") or []
    skip = {"lingerie", "m_nsfw"} if adult else {*d["bareFashion"], "beachwear", "m_swim"}
    clothes = [f for f in clothes if f not in skip]
    scope = row.get("outfitScope") or ""
    if scope in d["bareScopes"] or not adult:
        scope = ""
    _RECENT_ROWS.append(row["id"])
    del _RECENT_ROWS[:-RECENT_N]
    return {
        "id": row["id"],
        "label": row.get("label") or "",
        "genre": row.get("genre") or "",
        "places": row["places"],
        "modes": ["sfw"],
        "pose": [pose],
        "actionSfw": [act],
        "fashionIds": (row.get("fashionIds") or []) if male else clothes,
        "fashionIdsMale": clothes if male else (row.get("fashionIdsMale") or []),
        "outfitScope": scope,
        "framing": (row.get("framing") or []) if row["id"].startswith("ev_") else [],
        "expression": [e for e in row.get("expression") or [] if e],
        "gaze": row.get("gaze") or [],
        "lighting": lights,
        "props": [p for p in row.get("props") or [] if prop_fits(p, place)],
        "time": hours[0] if hours else "",
        "forbid": row.get("forbid") or [],
        "everyday": True,
    }


def shot(story: dict, action: str, place: str) -> dict:
    """The camera follows the story: hands, crop, angle, and gaze that suit its pose."""
    d = data()
    pose = (story.get("pose") or ["standing"])[0] or "standing"
    act = str(action or "")
    busy = _hit("hands", act)
    c = d["poseClass"].get(pose) or "upright"
    outside = "outdoors" in tags_of(place)
    pool = [x for x in d["shots"] if x["c"] == c and (not busy or x.get("busy")) and (not x.get("wide") or outside)]
    if story.get("framing"):
        pool = [x for x in pool if x["framing"] in story["framing"]] or pool

    def key(x: dict) -> str:
        return f"{x['c']}|{x['framing']}|{x['angle']}"

    last_angles = [k.split("|")[2] for k in _RECENT_SHOTS[-2:]]
    fresh = [x for x in pool if key(x) not in _RECENT_SHOTS[-8:] and x["angle"] not in last_angles]
    fresh = fresh or [x for x in pool if key(x) not in _RECENT_SHOTS[-3:]]
    base = _pick(fresh or pool)
    _RECENT_SHOTS.append(key(base))
    del _RECENT_SHOTS[:-16]
    rec = {
        "pose": (base.get("pose") if pose == "standing" else "") or pose,
        "arms": "" if busy else base.get("arms") or "",
        "legs": base.get("legs") or "",
        "framing": base["framing"],
        "angle": base["angle"],
        "gaze": base["gaze"],
        "expression": _pick(story.get("expression") or []) or base.get("expression") or "",
        "action": act,
    }
    if pose in ("stretching", "climbing", "seiza", "wariza", "on_tiptoes", "swimming"):
        rec["arms"] = ""
    if pose in ("seiza", "wariza"):
        rec["legs"] = ""
    if base["angle"] != "from_behind" or base.get("wide"):
        if story.get("gaze"):
            rec["gaze"] = _pick(story["gaze"])
        elif _hit("eyesDown", act):
            rec["gaze"] = "looking_at_viewer" if _hit("eyesFree", act) and random.random() < 0.4 else "looking_down"
    if act == "sleeping" or rec["expression"] == "closed_eyes":
        rec["gaze"] = ""
        if act == "sleeping":
            rec["expression"] = "closed_eyes"
    return rec


def _plain(t: str) -> str:
    return re.sub(r"\s+", "_", re.sub(r"^\((.+):[\d.]+\)$", r"\1", str(t or "").strip().lower()))


def is_story(o: dict) -> bool:
    """Is this place, pose, and action one of our stories?"""
    pose_class = data()["poseClass"]
    keys = set(places_of(o.get("place") or ""))
    pose, act = o.get("pose") or "", o.get("action") or ""
    cls = pose_class.get(pose)
    for r in all_rows():
        if not keys & set(r["places"]):
            continue
        acts, poses = r.get("actionSfw") or [], r.get("pose") or []
        if pose and pose not in acts and not any(p == pose or (cls and pose_class.get(p) == cls) for p in poses):
            continue
        if act and act not in acts and act not in poses:
            continue
        return True
    return False


def hold(tags: list[str], o: dict) -> list[str]:
    """The last word on an everyday scene.

    The clean-up rules guess which of two tags to drop; for a story we know, there
    is nothing to guess. o: place, prop, pose, action, arms, mood, light, lit.
    """
    d = data()
    place = tags_of(o.get("place") or "")
    if not place or not is_story(o):
        return tags
    where = o["place"]
    out = list(tags)
    pose_class = d["poseClass"]

    def has(k: str) -> bool:
        return any(_plain(t) == k for t in out)

    def drop(test) -> None:
        out[:] = [t for t in out if not test(_plain(t))]

    def is_light(k: str) -> bool:
        return _hit("lights", k)

    def find(test) -> int:
        return next((i for i, t in enumerate(out) if test(_plain(t))), -1)

    def end() -> int:
        i = find(lambda k: k in ("sharp_focus", "general", "sensitive", "questionable", "masterpiece", "best_quality"))
        return len(out) if i < 0 else i

    lit = o.get("lit", True)
    want = o.get("light") or ""
    light = ""
    if lit:
        if want and is_light(want) and is_clear(want) and light_fits(want, where):
            light = want
        else:
            light = next((k for k in place if is_light(k) and is_clear(k)), "") or clear_light(where)

    # The place, whole and in one piece.
    parts = [k for k in place if not is_light(k) or not lit]
    # Low sun and rain belong behind a window. Without one, the sun never shows and it rains in the aisle.
    behind_glass = light == "window_light" or ("indoors" in place and (light in ("golden_hour", "sunlight") or _is_wet(place)))
    if behind_glass and not any("window" in k for k in parts):
        parts.append("window")
    if "outdoors" in place:
        drop(lambda k: k == "indoors")
    if "indoors" in place:
        drop(lambda k: k == "outdoors")
    drop(lambda k: k in d["movedRooms"] and k != o.get("prop") and k not in place)
    at = find(lambda k: k in ("indoors", "outdoors"))
    if at < 0:
        at = find(lambda k: k in parts)
    if at < 0:
        at = end()
    mine = [next((t for t in out if _plain(t) == k), k) for k in parts]
    at -= sum(1 for t in out[:at] if _plain(t) in parts)
    drop(lambda k: k in parts)
    out[at:at] = mine

    # The sky agrees with the hour and the weather.
    sky = d["sky"].get("rain" if _is_wet(place) else time_of(where))
    if sky:
        drop(lambda k: k not in place and k != light and bool(re.search(sky, k)))
    # A photo backdrop has no moss or petals.
    if "indoors" not in place and "outdoors" not in place:
        drop(lambda k: k != o.get("prop") and k not in place and k in d["outdoorProps"] and not prop_fits(k, where))

    if light:
        kept = next((t for t in out if _plain(t) == light), light)
        drop(is_light)
        out.insert(end(), kept)

    # One pose, one job for the hands.
    pose, act = o.get("pose") or "", o.get("action") or ""
    own = pose_class.get(pose)
    if own:
        drop(
            lambda k: k not in (pose, act)
            and k in pose_class
            and pose_class[k] != own
            and not (own == "lean" and k == "standing")
        )
        if not has(pose):
            i = find(lambda k: k in pose_class or _hit("handJobs", k) or k.startswith("looking_"))
            out.insert(at if i < 0 else i, pose)
        if pose == "leaning_forward":
            drop(lambda k: k == "standing")
    if act:
        if not has(act):
            i = find(lambda k: k == pose)
            out.insert(at if i < 0 else i + 1, act)
        if _hit("hands", act):
            fine = [act, o.get("arms") or "", *(d["goesWith"].get(act) or [])]
            drop(lambda k: _hit("handJobs", k) and k not in fine)

    # One mood.
    mood = o.get("mood") or ""
    if not (_hit("moods", mood) and has(mood)):
        mood = next((_plain(t) for t in out if _hit("moods", _plain(t))), "")
    if mood:
        first = find(lambda k: k == mood)
        out = [t for i, t in enumerate(out) if i == first or not _hit("moods", _plain(t))]
    return out
