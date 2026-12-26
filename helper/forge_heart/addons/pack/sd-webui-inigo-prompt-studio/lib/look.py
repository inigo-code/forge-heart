"""The character's own look, for everyday scenes.

Python twin of codebase/js/look.js, which explains the rules. The word lists come
here as data/look.json through `npm run sync:extension`; only the logic is written twice.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Callable

_PATH = Path(__file__).resolve().parent.parent / "data" / "look.json"
_DATA: dict[str, Any] | None = None
_RX: dict[str, re.Pattern] = {}
_SLOTS: list[tuple[str, re.Pattern]] = []
_WHO = re.compile(r"^(?:1girl|1boy|solo)$")
_GARMENTS = ("outer", "suit", "onepiece", "top", "bottom")


def data() -> dict[str, Any]:
    global _DATA
    if _DATA is None:
        _DATA = json.loads(_PATH.read_text(encoding="utf-8")) if _PATH.is_file() else {}
        _SLOTS[:] = [(name, re.compile(rx)) for name, rx in _DATA.get("slots") or []]
        for k in ("never", "changed", "mouth", "close", "uniform", "bodysuit", "end", "legs"):
            if _DATA.get(k):
                _RX[k] = re.compile(_DATA[k])
    return _DATA


def ready() -> bool:
    return bool(data().get("slots"))


def _plain(t: Any) -> str:
    return re.sub(r"\s+", "_", str(t or "").replace("\\", "").strip().lower())


def _list(v: Any) -> list[str]:
    return [k for k in map(_plain, v if isinstance(v, (list, tuple)) else str(v or "").split(",")) if k]


def slot_of(k: str) -> str:
    data()
    return next((name for name, rx in _SLOTS if rx.search(k)), "")


def hold(
    tags: list[str],
    *,
    name: str,
    written: str = "",
    outfit: Any = "",
    signature: Any = (),
    hair_style: Any = "",
    male: bool = False,
    worn: bool = True,
    cover: bool = False,
    body: bool = True,
    bare: Callable[[str], bool] | None = None,
    left_out: Callable[[str], bool] | None = None,
) -> list[str]:
    d = data()
    out = list(tags)
    me = _plain(name)
    if not me or not d:
        return out

    def keys() -> list[str]:
        return [_plain(t) for t in out]

    # Sasha Blouse is a person, not a blouse to give a colour.
    out = [t for t in out if not _plain(t).endswith("_" + me)]
    ks = keys()
    if me not in ks:
        i = next((n for n, k in enumerate(ks) if _WHO.match(k)), -1)
        if i >= 0:
            i += 1 + (1 if i + 1 < len(ks) and _WHO.match(ks[i + 1]) else 0)
        out.insert(max(i, 0), me)
        ks = keys()
    # The spelling the picture model learned.
    if written and _plain(written) != me:
        i = ks.index(me)
        out[i : i + 1] = [] if _plain(written) in ks else [_plain(written)]
        me = _plain(written)
        ks = keys()
    clothes = _list(outfit)
    own = list(dict.fromkeys([*clothes, *_list(hair_style), *_list(signature)]))
    # A festival comes with yukata in its words. Someone already dressed doesn't put one over their coat.
    if worn and any(slot_of(k) in _GARMENTS and k in ks for k in clothes):
        out = [t for t in out if not re.search(r"(?:^|_)yukata$", _plain(t)) or _plain(t) in own]
        ks = keys()
    # Nor a sci-fi liner that came along with a word like "leather".
    if worn and "skinsuit" not in own and any(map(slot_of, clothes)):
        out = [t for t in out if _plain(t) != "skinsuit"]
        ks = keys()
    changed = any(_RX["changed"].search(k) and k not in own for k in ks)

    def there(k: str) -> bool:  # A colour in front still counts: navy_shorts are their shorts.
        return any(t == k or t.endswith("_" + k) for t in ks)

    def is_garment(k: str) -> bool:
        return bool(slot_of(k) in _GARMENTS or _RX["uniform"].search(k) or _RX["bodysuit"].search(k))

    theirs = [k for k in clothes if is_garment(k) or (slot_of(k) and slot_of(k) not in d["person"])]
    dressed = bool(worn) and not changed and (any(map(there, theirs)) or not any(map(is_garment, ks)))
    close = any(_RX["close"].search(k) for k in ks)
    busy_mouth = any(_RX["mouth"].search(k) for k in ks)

    filled: set[str] = set()
    for k in ks:
        s = slot_of(k)
        if s and k != me:
            filled.add(s)
        for w in ("uniform", "bodysuit"):
            if _RX[w].search(k):
                filled.add(w)

    back: list[str] = []
    for k in own:
        s = slot_of(k)
        if not s or k == me or there(k) or len(back) >= d["most"]:
            continue
        if not (body if s in d["person"] else dressed):
            continue
        if _RX["never"].search(k) or (bare and bare(k)) or (left_out and left_out(k)):
            continue
        if male and re.search(r"(?:skirt|dress|gown)$", k):
            continue
        if close and s in d["low"]:
            continue
        if s == "mask" and busy_mouth:
            continue
        if any(x in filled for x in d["taken"].get(s, [s])):
            continue
        filled.add(s)
        back.append(k)
    now = [k for k in ks + back if k != me]
    if (worn or cover) and not changed and not close and any(slot_of(k) in ("outer", "top", "cape") for k in now) and not any(map(_RX["legs"].search, now)):
        back.append("black_pants")
    if not back:
        return out
    # Beside the rest of their look.
    i = max((n for n, k in enumerate(ks) if k in own), default=-1)
    if i < 0:
        i = ks.index(me)
    end = next((n for n, k in enumerate(ks) if _RX["end"].search(k)), len(ks))
    at = min(i + 1, max(end, ks.index(me) + 1))
    out[at:at] = back
    # Trousers and bare legs, or a shirt and no sleeves, were never both meant.
    clash: list[str] = []
    if any(re.search(r"(?:^|_)(?:pants|jeans)$", k) for k in back):
        clash.append("bare_legs")
    if any(re.search(r"shirt$|jacket$|(?:^|_)coat$|sweater$", k) for k in back):
        clash += ["sleeveless", "bare_shoulders"]
    return [t for t in out if _plain(t) not in clash or _plain(t) in own]
