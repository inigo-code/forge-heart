"""What people do together in an everyday scene: friends, or a couple of any pairing.
The twin of js/together.js in the web app, which holds the word lists (data/together.json is written from it).
A couple is only ever two clear adults (lib/ages.py). Anyone else is written as friends."""
from __future__ import annotations

import json
import random
import re
from pathlib import Path

TABLE = json.loads((Path(__file__).resolve().parent.parent / "data" / "together.json").read_text("utf-8"))
CHOICES = ["Friends", "Couple", "(none)"]


def _norm(tag) -> str:
    return re.sub(r"\s+", "_", str(tag or "").strip().lower())


def asked(value) -> str:
    """The choice on the form as one word. Nothing chosen means friends."""
    text = str(value or "").strip().lower()
    return "none" if text in ("(none)", "none") else "couple" if text == "couple" else "friends"


def keep_out(negative: str, tags: list[str], girls: int = 0, boys: int = 0, keep=()) -> str:
    """The box of things to keep out, for two or more named people: it may not forbid who is there, or what they do.
    keep: what the person asked to keep out themselves."""
    total = girls + boys
    if total < 2 or not str(negative or "").strip():
        return negative
    mine, there = {_norm(t) for t in keep}, {_norm(t) for t in tags}

    def stays(tag: str) -> bool:
        k = _norm(tag)
        return k in mine or not (k in there or re.search(TABLE["alone"], k) or (girls and re.search(TABLE["herClothes"], k)))

    out = [t for t in (x.strip() for x in str(negative).split(",")) if t and stays(t)]
    more = ["solo", *([] if boys else ["1boy"]), *([] if girls else ["1girl"]), *(["3girls", "3boys", "crowd"] if total == 2 else []), *(TABLE["grown"] if "couple" in there else [])]
    have = {_norm(t) for t in out}
    return ", ".join([*out, *(t for t in more if t not in have | there)])


def looks(tags: list[str], people: list[dict], clothes: bool = True, keep=()) -> list[str]:
    """Each person keeps their own looks. The first one's hair and eyes come up again among their clothes, which put them on
    the last person named. And everyone else had no clothes of their own, so they were drawn in the first one's.
    people: in the order they are named, {id, hair, eyes, outfit}. clothes: whether they wear their own."""
    if len(people) < 2:
        return tags
    mine = {_norm(t) for t in keep}

    def at(person, items) -> int:
        return next((i for i, t in enumerate(items) if _norm(t) == _norm(person["id"])), -1)

    first = at(people[-1], tags)
    if first < 0:
        return tags
    own, said, out = {_norm(t) for k in ("hair", "eyes") for t in str(people[-1].get(k) or "").split(",")}, set(), []
    for i, t in enumerate(tags):
        k = _norm(t)
        if i > first and k not in mine and re.search(TABLE["colour"], k):
            if k not in own or k in said:
                continue
            said.add(k)
        out.append(t)
    if not clothes or any(re.search(TABLE["posture"][0][1], _norm(t)) for t in out):
        return out
    names = {_norm(p["id"]) for p in people}
    for p in people[1:]:
        start = at(p, out)
        if start < 0:
            continue
        wear: list[str] = []
        for g in (_norm(x) for x in str(p.get("outfit") or "").split(",")):
            if len(wear) < 2 and re.search(TABLE["wear"], g) and not any(w.endswith(g) for w in wear):
                wear.append(g)
        end = start + 1
        while end < len(out) and _norm(out[end]) not in names and not (re.search(TABLE["colour"], _norm(out[end - 1])) and _norm(out[end - 1]).endswith("_eyes")):
            end += 1
        out = [*out[:end], *wear, *out[end:]]
    return out


def write(tags: list[str], want: str = "friends", girls: int = 0, boys: int = 0, adults: bool = False, keep=()) -> list[str]:
    """tags: the finished scene. girls and boys: how many are named. keep: tags the person chose themselves."""
    total = girls + boys
    if total < 2:
        return tags
    mine = {_norm(t) for t in keep}

    def without(items, rule):
        return [t for t in items if _norm(t) in mine or not re.search(rule, _norm(t))]

    out = [t for t in tags if not re.search(TABLE["partner"], _norm(t))]
    if want == "none":
        return out

    def has(rule):
        return any(re.search(rule, _norm(t)) for t in out)

    def chosen(rule):
        return any(re.search(rule, t) for t in mine)

    couple = want == "couple" and total == 2 and adults is True
    posture = next((name for name, rule in TABLE["posture"] if has(rule)), "stand")
    busy = chosen(TABLE["hands"])
    kind = "couple" if couple else "group" if total > 2 else "friends"
    fits = [a for a in TABLE[kind] if posture in a["on"] and not (busy and a.get("hands"))]
    if not fits:
        return out
    act = random.choice(fits)

    if act.get("hands") or total > 2:
        out = without(out, TABLE["hands"])
    out = without(without(out, TABLE["seductive"]), TABLE["lone"])
    add = [*(["group_picture"] if total > 2 else []), *act["tags"]]
    if not chosen(TABLE["gaze"]):
        out = without(out, TABLE["gaze"])
        if TABLE["eyes"][act["eyes"]]:
            add.append(random.choice(TABLE["eyes"][act["eyes"]]))
    if not has(TABLE["mood"]) and "laughing" not in add:
        add.append(random.choice(TABLE["moods"]["couple" if couple else "friends"]))
    # A face alone has no room for a second person.
    out = ["upper_body" if re.search(TABLE["tight"], _norm(t)) and _norm(t) not in mine else t for t in out]

    relation = ["couple", "yuri" if girls == 2 else "yaoi" if boys == 2 else "hetero", *(["mature_male"] if boys else [])] if couple else []
    have = {_norm(t) for t in out}
    at = max((i + 1 for i, t in enumerate(out) if re.search(TABLE["count"], _norm(t))), default=0)
    fresh = [t for t in dict.fromkeys([*relation, *add]) if t not in have]
    return [*out[:at], *fresh, *out[at:]]
