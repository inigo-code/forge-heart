"""What people do together in an everyday scene: friends, or a couple of any pairing.
The twin of js/together.js in the web app, which holds the word lists (data/together.json is written from it).
A couple is only ever two clear adults (lib/ages.py). Anyone else is written as friends."""
from __future__ import annotations

import json
import random
import re
from pathlib import Path

from . import finish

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

    # It keeps out the colours the first person doesn't wear. Someone else may.
    colours = {t.split("_")[0] for t in there if finish.worn(t)}

    def stays(tag: str) -> bool:
        k = _norm(tag)
        clashes = "_" in k and finish.worn(k) and k.split("_")[0] in colours
        return k in mine or not (k in there or clashes or re.search(TABLE["alone"], k) or (girls and re.search(TABLE["herClothes"], k)))

    out = [t for t in (x.strip() for x in str(negative).split(",")) if t and stays(t)]
    more = ["solo", *([] if boys else ["1boy"]), *([] if girls else ["1girl"]), *(["3girls", "3boys", "crowd"] if total == 2 else []), *(TABLE["grown"] if "couple" in there else [])]
    have = {_norm(t) for t in out}
    return ", ".join([*out, *(t for t in more if t not in have | there)])


def looks(tags: list[str], people: list[dict], clothes: bool = True, adults: bool = False, own: bool = False, keep=()) -> list[str]:
    """Each person keeps their own looks. The first one's hair and eyes come up again among their clothes, which put them on
    the last person named. And everyone else had no clothes of their own, so they were drawn in the first one's.
    The first one's clothes came after everybody, which mixed them up: they go back to the first one.
    own: whether the first one wears theirs too, and nothing picked by chance.
    people: in the order they are named, {id, hair, eyes, outfit}. clothes: whether they wear their own.
    adults: whether every one of them is a clear adult."""
    if len(people) < 2:
        return tags
    tags = finish.name_first(tags)
    mine = {_norm(t) for t in keep}

    def at(person, items) -> int:
        return next((i for i, t in enumerate(items) if _norm(t) == _norm(person["id"])), -1)

    # Without everyone's figure, a woman among men was drawn as one of them. woman: a clear adult, in a group with men.
    tags = list(tags)
    for p in people:
        i = at(p, tags) if p.get("woman") else -1
        if i >= 0:
            tags.insert(i + (2 if i + 1 < len(tags) and tags[i + 1].startswith("(") else 1), "mature_female")
    first = at(people[-1], tags)
    if first < 0:
        return tags
    colouring, said, out = {_norm(t) for k in ("hair", "eyes") for t in str(people[-1].get(k) or "").split(",")}, set(), []
    for i, t in enumerate(tags):
        k = _norm(t)
        if i > first and k not in mine and re.search(TABLE["colour"], k):
            if k not in colouring or k in said:
                continue
            said.add(k)
        out.append(t)
    if not clothes:
        return out
    # In the water nobody gets their street clothes.
    wet = any(re.search(TABLE["posture"][0][1], _norm(t)) for t in out)
    names, given = {_norm(p["id"]) for p in people}, []
    for p in [] if wet else people[1:]:
        start = at(p, out)
        if start < 0:
            continue
        wear = _wear(p, adults)
        end = start + 1
        while end < len(out) and _norm(out[end]) not in names and not (re.search(TABLE["colour"], _norm(out[end - 1])) and _norm(out[end - 1]).endswith("_eyes")):
            end += 1
        if end < len(out):
            while end < len(out) and re.search(f"{TABLE['build']}|{TABLE['body']}", _norm(out[end])):
                end += 1
        else:
            end = start + (2 if out[start + 1 : start + 2] and out[start + 1].startswith("(") else 1)
        out = [*out[:end], *wear, *out[end:]]
        given += wear
    out = _first_clothes(out, people, given, mine)
    return out if wet or not own else _own_first(out, people, _wear(people[0], adults), mine)


def _wear(p: dict, adults: bool) -> list[str]:
    """The two things they are known by."""
    worn = _pieces(p)
    worn = [g for g in worn if re.search(TABLE["wear"], g) and not any(o != g and o.endswith("_" + g) for o in worn)]
    wear = worn[:2]
    if wear and re.search(finish.TABLE["top"], wear[0]):  # a top goes with something below it, not with a second top
        wear = [wear[0], *([g for g in worn if re.search(finish.TABLE["low"], g)] or worn[1:])[:1]]
    if not wear:
        suit = [g for g in _pieces(p) if re.search(TABLE["suit"], g) or (adults and re.search(TABLE["leotard"], g))]
        # The suit by its colour, and one thing that goes with it.
        main = next((g for g in suit if any(o != g and g.endswith("_" + o) for o in suit)), suit[0] if suit else None)
        rest = [g for g in _pieces(p) if main and g not in suit and finish.worn(g) and not re.search(TABLE["gear"], g) and not re.match("shiny|skin_tight", g)]
        wear = [*([main] if main else []), *rest[:1]]
        held = next((g for g in _pieces(p) if re.search(TABLE["leotard"], g) and "_" in g), None)
        if not main and held:  # covered, in their own colour
            wear = [held.split("_")[0] + "_jacket", "black_pants"]
    return wear


def _pieces(person: dict) -> list[str]:
    """What they wear. Some outfits name a look too, and that stays with whoever has it."""
    return [k for k in (_norm(x) for x in str(person.get("outfit") or "").split(",")) if k and not re.search(TABLE["body"], k)]


def _first_clothes(tags: list[str], people: list[dict], given: list[str], mine: set[str]) -> list[str]:
    def at(person) -> int:
        return next((i for i, t in enumerate(tags) if _norm(t) == _norm(person["id"])), -1)

    def shoes(tag) -> bool:
        return bool(re.search(finish.TABLE["footwear"], _norm(tag)))

    first, others = _pieces(people[0]), {k for p in people[1:] for k in _pieces(p)}
    second, end = min((i for i in map(at, people[1:]) if i >= 0), default=-1), at(people[-1])
    if second < 0 or not 0 <= at(people[0]) < second:
        return tags
    dressed = any(_norm(t) in first and finish.garment(t) for t in tags)
    given, theirs, rest = list(given), [], []
    for t in tags[end:]:
        k = _norm(t)
        if k in given:
            given.remove(k)
            rest.append(t)
        elif dressed and k not in mine and re.search(TABLE["gear"], k):
            continue
        elif k in mine or not (finish.worn(t) or k in first) or (k in others and k not in first):
            rest.append(t)
        elif not (dressed and shoes(t) and k not in first):  # nobody else's shoes with their own clothes
            theirs.append(t)
    has = {_norm(t) for t in [*tags[:second], *theirs]}
    if dressed and any(_norm(t) == "full_body" for t in tags):
        theirs += [t for t in first if shoes(t) and t not in has]
    before = {_norm(t) for t in tags[:second]}
    head = [t for t in tags[:second] if not dressed or _norm(t) in mine or not re.search(TABLE["gear"], _norm(t))]
    return [*head, *(t for t in dict.fromkeys(theirs) if _norm(t) not in before), *tags[second:end], *rest]


def _own_first(tags: list[str], people: list[dict], wear: list[str], mine: set[str]) -> list[str]:
    """A dress was thrown out because someone else had a top and a skirt, and a top was picked by chance instead."""
    at = [next((i for i, t in enumerate(tags) if _norm(t) == _norm(p["id"])), -1) for p in people]
    start, second = at[0], min((i for i in at[1:] if i >= 0), default=-1)
    if not wear or not 0 <= start < second:
        return tags
    theirs = set(_pieces(people[0]))
    block = [t for t in tags[start:second] if _norm(t) in mine or _norm(t) in theirs or not finish.garment(t)]
    there = {_norm(t) for t in block}
    if any(_norm(t) in mine and finish.garment(t) for t in block):  # something else was asked for
        return tags
    spot = next((i for i, t in enumerate(block) if _norm(t) in theirs and finish.worn(t)), len(block))
    return [*tags[:start], *block[:spot], *(g for g in wear if g not in there), *block[spot:], *tags[second:]]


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
    if total > 2:
        out = without(out, TABLE["figure"])
    elif not any(re.search(TABLE["posture"][0][1], _norm(t)) for t in out):
        out = without(out, TABLE["chest"])
    # Four or more on a level, side by side, or the last ones end up tiny behind the first.
    if total > 3:
        out = without(out, "^dutch_angle$")
    for rule in ("seductive", "lone", "hides", "apart"):
        out = without(out, TABLE[rule])
    add = [*(["group_picture"] if total > 2 else []), *(["lineup"] if total > 3 else []), *act["tags"]]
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
