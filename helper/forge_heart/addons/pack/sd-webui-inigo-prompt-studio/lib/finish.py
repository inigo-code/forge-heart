"""The last look over an everyday scene: whole clothes, kept together, and nothing said twice or against itself.
The twin of js/finish.js in the web app, which holds the word lists (data/finish.json is written from it).
What the person chose themselves (keep) is never taken out or changed."""
from __future__ import annotations

import json
import random
import re
from pathlib import Path

TABLE = json.loads((Path(__file__).resolve().parent.parent / "data" / "finish.json").read_text("utf-8"))


def _norm(tag) -> str:
    return re.sub(r"\s+", "_", str(tag or "").strip().lower().replace("\\", ""))


def _is(rule: str, tag) -> bool:
    return bool(re.search(rule, _norm(tag))) and not re.search(TABLE["names"], _norm(tag))


def _fabrics(tags: list[str], mine: set[str]) -> list[str]:
    out = list(tags)
    for cloth, goes in TABLE["fabrics"].items():
        at = next((i for i, t in enumerate(out) if _norm(t) == cloth), -1)
        if at < 0 or cloth in mine:
            continue
        del out[at]
        for piece in goes:
            on = next((i for i, t in enumerate(out) if _norm(t) == piece or _norm(t).endswith("_" + piece)), -1)
            if on < 0 or _norm(out[on]) in mine:
                continue
            named = f"{cloth}_{piece}"
            if all(_norm(t) != named for t in out):
                out[on : on + (1 if _norm(out[on]) == piece else 0)] = [named]
            break
    return out


def _one(tags: list[str], rule: str, mine: set[str]) -> list[str]:
    """The first stays, and so does anything the person chose."""
    seen, out = any(_norm(t) in mine and _is(rule, t) for t in tags), []
    for t in tags:
        if _is(rule, t) and _norm(t) not in mine:
            if seen:
                continue
            seen = True
        out.append(t)
    return out


def _dress(tags: list[str], complete: bool, boy: bool, off: set[str]) -> list[str]:
    def has(rule):
        return any(_is(rule, t) for t in tags)

    if not complete or has(TABLE["whole"]) or has(TABLE["water"]):
        return tags
    fill = TABLE["fill"]["boy" if boy else "girl"]
    tops, low = [t for t in tags if _is(TABLE["top"], t)], has(TABLE["low"])
    if not tops and not low:
        return tags
    more = []
    if not has(TABLE["bare"]) and all(_is(TABLE["outer"], t) for t in tops):
        more.append([t for t in fill["top"] if t not in off])
    if not low and not has(TABLE["tight"]):
        more.append([t for t in fill["low"] if t not in off])
    at = max(i for i, t in enumerate(tags) if _is(TABLE["top"], t) or _is(TABLE["low"], t)) + 1
    return [*tags[:at], *(random.choice(m) for m in more if m), *tags[at:]]


def garment(tag) -> bool:
    return any(_is(TABLE[k], tag) for k in ("whole", "top", "low"))


def worn(tag) -> bool:
    return garment(tag) or _is(TABLE["worn"], tag) or _is(TABLE["hat"], tag)


def name_first(tags: list[str]) -> list[str]:
    start = next((i for i, t in enumerate(tags) if _norm(t) in TABLE["astray"]), -1)
    to = -1 if start < 0 else next((i for i, t in enumerate(tags) if _norm(t) == TABLE["astray"][_norm(tags[start])]), -1)
    return tags if to < 0 or to > start else [*tags[:to], tags[start], *tags[to:start], *tags[start + 1 :]]


def _after_looks(tags: list[str]) -> int:
    return max((i + 1 for i, t in enumerate(tags) if _is(TABLE["looks"], t)), default=-1)


def _own_clothes(tags: list[str], own: list[str], mine: set[str], off: set[str]) -> list[str]:
    """A character in their own clothes wears all of them, as far as the picture shows, and nobody else's."""
    theirs, there = {_norm(t) for t in own}, {_norm(t) for t in tags}
    if not any(garment(t) for t in own) or any(_is(TABLE["water"], t) or _is(TABLE["change"], t) for t in tags):
        return tags
    first = _after_looks(tags)
    if first < 0:
        first = next((i for i, t in enumerate(tags) if _norm(t) in theirs or garment(t)), len(tags))
    tight = any(_is(TABLE["tight"], t) for t in tags)

    def shows(tag) -> bool:
        k = _norm(tag)
        if k in off or k in TABLE["fabrics"] or any(o != k and o.endswith("_" + k) for o in theirs):
            return False
        if _is(TABLE["shoes"], tag):
            return "full_body" in there
        if tight and _is(TABLE["low"], tag):
            return False
        return k in there or not _is(TABLE["scant"], tag)

    def rest(tag) -> bool:
        return _norm(tag) in mine or not (_norm(tag) in theirs or garment(tag))

    given = [t for t in own if shows(t) and _norm(t) not in mine]
    return [*filter(rest, tags[:first]), *given, *filter(rest, tags[first:])]


def _named(tags: list[str], mine: set[str]) -> list[str]:
    """A scarf beside a red scarf is the same scarf."""
    return [t for t in tags if _norm(t) in mine or not worn(t) or not any(worn(o) and _norm(o).endswith("_" + _norm(t)) for o in tags)]


def _feet(tags: list[str], own: list[str], mine: set[str]) -> list[str]:
    """Shoes and bare feet don't go together, and nobody else's shoes go with their own. Yours come first, then theirs."""
    shod, theirs = [t for t in tags if _is(TABLE["footwear"], t)], {_norm(t) for t in own}
    sets = (
        [t for t in shod if _norm(t) in mine],
        [t for t in shod if _norm(t) in theirs],
        [t for t in shod if _norm(t) != "barefoot"],
        shod,
    )
    lead = next((s for s in sets if s), [])
    bare = bool(lead) and all(_norm(t) == "barefoot" for t in lead)
    return [t for t in tags if _norm(t) in mine or t in lead or not (_is(TABLE["footwear"], t) or (bare and _is(TABLE["shoes"], t)))]


def _together(tags: list[str]) -> list[str]:
    """Clothes named among the place and the light pull at the picture from two ends: they come straight after the looks."""
    first = next((i for i, t in enumerate(tags) if garment(t)), -1)
    if first < 0:
        return tags
    looks = _after_looks(tags)
    first = min(looks, first) if looks >= 0 else first
    wear = [garment(t) or _is(TABLE["worn"], t) for t in tags]
    return [*tags[:first], *(t for t, w in zip(tags[first:], wear[first:]) if w), *(t for t, w in zip(tags[first:], wear[first:]) if not w)]


def _once(tags) -> list[str]:
    seen: dict[str, str] = {}
    for t in tags:
        seen.setdefault(_norm(t), t)
    return list(seen.values())


def write(tags: list[str], people: int = 1, boy: bool = False, complete: bool = False, own=(), keep=(), off=()) -> list[str]:
    """tags: the finished scene. people: how many are in it. complete: the clothes were picked by chance, so a missing half
    may be added. own: what the character is known for, while they wear it. keep and off: what the person asked for, and asked to leave out."""
    mine, no = {_norm(t) for t in keep}, {_norm(t) for t in off}
    alone = people == 1 and not any(_is(TABLE["others"], t) for t in tags)
    # Two people can have the same hair: it's said for each of them.
    out = name_first(_once(tags) if alone else list(tags))
    times = TABLE["times"]
    chosen = next((i for i, rule in enumerate(times) if any(_norm(t) in mine and _is(rule, t) for t in out)), None)
    now = chosen if chosen is not None else next((i for t in out for i, rule in enumerate(times) if _is(rule, t)), None)
    out = [t for t in out if _norm(t) in mine or not any(i != now and _is(rule, t) for i, rule in enumerate(times))]
    if not alone:
        return _named([t for t in out if _norm(t) in mine or _norm(t) not in TABLE["fabrics"]], mine)
    out = _feet(_named(_own_clothes(_fabrics(out, mine), list(own), mine, no), mine), list(own), mine)
    if not own:
        out = _one(out, TABLE["hat"], mine)
    out = _together(_dress(out, complete, boy, no))
    if any(_is(TABLE["busy"], t) for t in out):  # Arms folded behind the back can't hold a cup.
        out = [t for t in out if _norm(t) in mine or not _is(TABLE["armsAway"], t)]
    if any(_is(TABLE["count"], t) for t in out) and "solo" not in no and not any(_norm(t) in mine and _is(TABLE["crowd"], t) for t in out):
        out = [t for t in out if not _is(TABLE["crowd"], t)]
        if all(_norm(t) != "solo" for t in out):
            out.insert(next(i for i, t in enumerate(out) if _is(TABLE["count"], t)) + 1, "solo")
    return out


def keep_out(negative: str, tags: list[str], keep=()) -> str:
    """The box of things to keep out: each said once, and nothing the scene asks for. keep: what the person put there."""
    mine, there = {_norm(t) for t in keep}, {_norm(t) for t in tags}
    return ", ".join(t for t in _once(x.strip() for x in str(negative or "").split(",") if x.strip()) if _norm(t) in mine or _norm(t) not in there)
