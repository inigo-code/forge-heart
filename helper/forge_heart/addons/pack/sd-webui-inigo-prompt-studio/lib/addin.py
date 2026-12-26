"""Keep the text the user wrote, then add the new scene.

The previous Inigo scene is removed so two generated scenes do not stack.
Words the user typed or edited stay in place, including tags after 1girl.
"""
from __future__ import annotations

import re

# Inigo scenes start with a subject count. User LoRAs/quality sit before this.
_SCENE_START = re.compile(
    r"(?:,\s*)?(?:solo,\s*)?(?:1girl|1boy|2girls|2boys)\b",
    re.I,
)
# LoRA tokens, and weight groups that contain a comma. Do not mask
# keqing_(genshin_impact) — that paren has no comma, and masking it left
# the literal placeholder "keqing_ __ATOM0__" in the prompt.
_ATOM = re.compile(r"<lora:[^>]+>|\([^()]*,[^()]*\)", re.I)
_ATOM_LEAK = re.compile(r"__ATOM\d+__")
_LORA = re.compile(r"<lora:[^>]+>", re.I)


def strip_chunk(existing: str, chunk: str) -> str:
    keep = existing or ""
    if chunk and chunk in keep:
        keep = keep.replace(chunk, "", 1)
    # The scene sat between the prefix and a LoRA card, leaving ", ," .
    keep = re.sub(r"(?:,\s*){2,}", ", ", keep)
    return keep.strip().strip(",").strip()


def strip_stacked_scenes(text: str) -> str:
    """If two subject openers exist, keep only the prefix before the first."""
    cur = (text or "").strip()
    starts = list(_SCENE_START.finditer(cur))
    if len(starts) < 2:
        return cur
    return cur[: starts[0].start()].rstrip(" ,")


def split_keeping_atoms(text: str) -> list[str]:
    """Split on commas without breaking LoRA tokens or (weight, groups)."""
    atoms: list[str] = []

    def repl(m: re.Match) -> str:
        atoms.append(m.group(0))
        return f"\x00A{len(atoms) - 1}\x00"

    masked = _ATOM_LEAK.sub("", text or "")
    masked = _ATOM.sub(repl, masked)
    out: list[str] = []
    for raw in re.split(r"[,;\n]+", masked):
        t = raw.strip()
        if not t:
            continue
        t = re.sub(r"\x00A(\d+)\x00", lambda m: atoms[int(m.group(1))], t).strip()
        t = _ATOM_LEAK.sub("", t).strip()
        if t:
            out.append(t)
    return out


def _strip_dangling_open(user: str) -> str:
    """A cut weight group was saved as 'style, (' and then reused forever."""
    u = _ATOM_LEAK.sub("", user or "")
    u = u.strip()
    while u.endswith("("):
        u = u[:-1].rstrip(" ,")
    return u.strip(" ,")


def _lora_tags(text: str) -> list[str]:
    return _LORA.findall(text or "")


def _with_loras(prefix: str, source: str) -> str:
    """Keep <lora:name:weight> tags that sit after the scene opener.

    Clicking a LoRA card appends the tag at the end of the box. Cutting at
    1girl used to throw that tag away and leave only the trigger word.
    """
    prefix = (prefix or "").strip().strip(",")
    have = {tag.lower() for tag in _lora_tags(prefix)}
    extra = []
    for tag in _lora_tags(source):
        if tag.lower() in have:
            continue
        extra.append(tag)
        have.add(tag.lower())
    if not extra:
        return prefix
    tail = ", ".join(extra)
    return f"{prefix}, {tail}" if prefix else tail


def _activation_parts(raw: str) -> list[str]:
    parts = []
    for part in re.split(r"[,;\n]+", raw or ""):
        part = part.strip().strip("|").strip()
        if part:
            parts.append(part)
    return parts


def activation_ids(raw: str) -> list[str]:
    """Coined single-word ids such as plump, ttbo, or lownips.

    Underscored Danbooru tags (sagging_breasts) are prompt words. Matching
    those was attaching LowNipsIllust whenever the user wrote sagging breasts.
    """
    out = []
    for part in _activation_parts(raw):
        if " " in part or "_" in part:
            continue
        key = part.lower()
        if len(key) >= 3:
            out.append(key)
    return out


def activation_trigger(raw: str) -> str:
    """The LoRA's own trigger id, if it has one.

    "Semi-realism" and "ma1ma1helmes_b_illu" are trigger ids. A phrase such
    as "thick thighs" or "large breasts" is a normal prompt tag. Matching
    those was loading plumpill and ThickerThanABowlOfOatmealILL at weight 1
    whenever the prompt described a body. An underscored body tag such as
    sagging_breasts is the same kind of prompt word, even though it has no
    space; a digit or hyphen marks a real trigger id.
    """
    found: list[str] = []
    for part in _activation_parts(raw):
        if " " in part:
            continue
        key = part.lower()
        if len(key) < 8 or not re.search(r"[\d\-]", key):
            continue
        found.append(key)
    if not found:
        return ""
    return max(found, key=len)


def _fmt_weight(weight: float) -> str:
    if abs(weight - round(weight)) < 1e-6:
        return str(int(round(weight)))
    return f"{weight:.4f}".rstrip("0").rstrip(".")


def _has_lora_alias(text: str, alias: str) -> bool:
    if not alias:
        return False
    return re.search(rf"<lora:\s*{re.escape(alias)}\s*:", text or "", re.I) is not None


_ACT_CACHE: dict = {"key": None, "rows": []}


def _catalog_from_forge() -> list[dict]:
    """Activation word → <lora:alias:weight> from the user's LoRA sidecars."""
    try:
        import networks
        from modules import extra_networks, shared
    except Exception:
        return []
    nets = getattr(networks, "available_networks", None) or {}
    if not nets:
        return []
    key = tuple(sorted(nets))
    if _ACT_CACHE.get("key") == key:
        return list(_ACT_CACHE.get("rows") or [])
    try:
        default_w = float(getattr(shared.opts, "extra_networks_default_multiplier", 1) or 1)
    except (TypeError, ValueError):
        default_w = 1.0
    if default_w <= 0:
        default_w = 1.0
    rows = []
    for name, net in nets.items():
        filename = getattr(net, "filename", "") or ""
        try:
            meta = extra_networks.get_user_metadata(filename) or {}
        except Exception:
            meta = {}
        raw = str(meta.get("activation text") or "")
        token = activation_trigger(raw)
        ids = activation_ids(raw)
        if not token and not ids:
            continue
        try:
            pref = float(meta.get("preferred weight") or 0)
        except (TypeError, ValueError):
            pref = 0.0
        weight = pref if pref > 0 else default_w
        alias = net.get_alias() if hasattr(net, "get_alias") else (getattr(net, "name", None) or name)
        if not alias:
            continue
        rows.append({"token": token, "alias": str(alias), "weight": weight, "ids": ids})
    _ACT_CACHE["key"] = key
    _ACT_CACHE["rows"] = rows
    return list(rows)


def _drop_unasked_phrase_loras(text: str, rows: list[dict]) -> str:
    """Remove a weight-1 tag we attached from a body phrase.

    plumpill's real id is plump. ThickerThanABowlOfOatmealILL's is ttbo.
    A tag at weight 1 with neither word was not clicked by the user.
    A tag the user weighted themselves is left alone.
    """
    atoms = set()
    for piece in split_keeping_atoms(text):
        atoms.add(piece.strip().lower())
        atoms.add(piece.strip().lower().replace(" ", "_"))
    for row in rows:
        if row.get("token"):
            continue
        ids = [str(i).lower() for i in (row.get("ids") or []) if i]
        alias = str(row.get("alias") or "")
        if not ids or not alias or not _has_lora_alias(text, alias):
            continue
        # "InkSediment v2 Lora" already says inksediment. plumpill does not
        # say plump, and LowNipsIllust does not say lownips.
        alias_words = {w for w in re.split(r"[\s_]+", alias.lower()) if w}
        if any(i in atoms or i in alias_words for i in ids):
            continue
        text = re.sub(
            rf"\s*<lora:\s*{re.escape(alias)}\s*:\s*1(?:\.0+)?\s*>",
            "",
            text,
            flags=re.I,
        )
    text = re.sub(r"(?:,\s*){2,}", ", ", text)
    return text.strip().strip(",").strip()


def attach_activation_loras(user: str, catalog: list[dict] | None = None) -> str:
    """Keep the user's LoRA tags. Do not add any from the catalog.

    Trigger words such as Semi-realism do not load a file, and they also must
    not invent a <lora:> tag. The tags already in the box stay. A weight-1
    body LoRA with no coined id (plump, ttbo, lownips) is still removed.
    """
    text = _strip_dangling_open(user)
    if not text:
        return text
    rows = _catalog_from_forge() if catalog is None else list(catalog)
    if not rows:
        return text
    return _drop_unasked_phrase_loras(text, rows)


def restore_saved_loras(user: str, history: list[str] | None = None) -> str:
    """Put the LoRA block back when the saved prefix is only the style stub.

    Trigger words such as Semi-realism do not load a LoRA. Forge needs the
    <lora:name:weight> tags. Those tags were cut off with the quality group
    and are still in an older history row that starts with the same style.
    """
    cleaned = _strip_dangling_open(user)
    if not cleaned or _LORA.search(cleaned):
        return cleaned
    key = cleaned.lower()
    for prompt in history or []:
        raw = _ATOM_LEAK.sub("", str(prompt or ""))
        scene = _SCENE_START.search(raw)
        block = (raw[: scene.start()] if scene else "").strip().rstrip(" ,")
        if not block or not _LORA.search(block):
            continue
        if block.lower().startswith(key):
            return block
    return cleaned


_BREAST_PHRASE = re.compile(
    r"\b(?:tiny|small|medium|large|huge|gigantic|big)\s+breasts\b|\bflat\s+chest\b|"
    r"\b(?:tiny|small|medium|large|huge|gigantic|big)_breasts\b|\bflat_chest\b",
    re.I,
)
_BREAST_TAG = re.compile(
    r"^(?:tiny|small|medium|large|huge|gigantic|big)_breasts$|^flat_chest$"
)
_DUTCH = re.compile(r"dutch[_ ](?:tilt|angle)|\bdutch_angle\b", re.I)
_USER_QUALITY_RE = re.compile(
    r"masterpiece|best[_ ]quality|amazing[_ ]quality|very[_ ]aesthetic",
    re.I,
)
_CHUNK_QUALITY_KEYS = {
    "masterpiece",
    "best_quality",
    "amazing_quality",
    "very_aesthetic",
    "newest",
    "absurdres",
    "highres",
    "incredibly_absurdres",
    "sharp_focus",
    "great_composition",
}
_COMPETING_ANGLE = re.compile(
    r"^(?:from_side|from_above|from_below|straight-on|straight_on|profile|"
    r"three-quarter_view|three_quarter_view|low_angle|high_angle|pov|"
    r"over-the-shoulder_shot|over_the_shoulder_shot)$"
)


def _atom_key(tag: str) -> str:
    return re.sub(r"[\s-]+", "_", str(tag or "").strip().lower())


def _bare_key(tag: str) -> str:
    """Atom key without emphasis parens or a :weight suffix."""
    t = str(tag or "").strip()
    if re.fullmatch(r"\(+[^()]*\)+", t):
        t = t.strip("()").rsplit(":", 1)[0]
    return _atom_key(t)


def reconcile_chunk_with_user(user: str, chunk: str) -> str:
    """Drop scene tags that fight the user's own words. The user string is not edited.

    The scene is coherced on its own, so it never sees "(large breasts:1.8)" or
    "(Dutch tilt:1.6)" in the prefix. Those phrases still have to win.
    """
    user = user or ""
    chunk = (chunk or "").strip().strip(",")
    if not user or not chunk:
        return chunk
    tags = split_keeping_atoms(chunk)
    if _BREAST_PHRASE.search(user):
        tags = [t for t in tags if not _BREAST_TAG.match(_atom_key(t))]
    if _DUTCH.search(user):
        # The prefix already says the camera. A second angle, including a look
        # back over the shoulder, fights that prose. Do not invent from_behind.
        tags = [t for t in tags if not _COMPETING_ANGLE.match(_atom_key(t))]
        tags = [t for t in tags if _atom_key(t) != "looking_back"]
        said_dutch = any(
            _bare_key(a) == "dutch_angle"
            for a in split_keeping_atoms(user)
            if "<lora:" not in a.lower()
        )
        if not said_dutch and not any(_atom_key(t) == "dutch_angle" for t in tags):
            tags.append("dutch_angle")
    # The prefix already named the quality stack. Do not append a second one.
    # Weighted groups and <lora:> stay. A prompt with no quality words keeps its tail.
    if _USER_QUALITY_RE.search(user):
        tags = [
            t
            for t in tags
            if _atom_key(t) not in _CHUNK_QUALITY_KEYS or "(" in str(t) or "<lora:" in str(t).lower()
        ]
    # Anything the prefix already says is not said twice: "wide hips" vs wide_hips,
    # "(curvy)" vs curvy, "(large breasts:1.8)" vs large_breasts.
    said = {_bare_key(a) for a in split_keeping_atoms(user) if "<lora:" not in a.lower()}
    tags = [t for t in tags if "<lora:" in str(t).lower() or _bare_key(t) not in said]
    return ", ".join(t for t in tags if str(t).strip())


def append_scene(user: str, chunk: str) -> str:
    """User text first, unchanged. The generated scene follows it."""
    user = (user or "").strip().strip(",")
    chunk = (chunk or "").strip().strip(",")
    if user and chunk:
        return f"{user}, {chunk}"
    return user or chunk


def user_part(current: str, last_full: str, last_chunk: str, last_user: str) -> str:
    """Text the user wrote. Drop only the previous Inigo scene.

    An unedited box is the last apply, so the owned part is the saved prefix
    and the old scene is replaced. An edit, or tags the user added after
    1girl, stay. Cutting at the first 1girl was deleting those words.
    """
    cur = (current or "").strip()
    chunk = (last_chunk or "").strip()
    full = (last_full or "").strip()
    user = (last_user or "").strip()
    if not cur:
        return ""
    # Previous generated scene is still in the box — remove that scene only.
    # LoRA cards append <lora:> after the scene. Keep those tags.
    if chunk and chunk in cur:
        return _with_loras(strip_chunk(cur, chunk), cur)
    # Untouched last apply. Owned text is the saved prefix, not the scene.
    if full and cur == full:
        return _with_loras(user, cur)
    if user and (cur == user or cur.startswith(user + ",") or cur.startswith(user + " ")):
        rest = cur[len(user) :].lstrip(" ,")
        if not rest:
            return _with_loras(user, cur)
        # Anything after the prefix that is not the saved scene is theirs.
        return _with_loras(cur, cur)
    if full and full in cur:
        return _with_loras(strip_chunk(cur, full) or user, cur)
    # No saved scene to identify. Two subject openers would glue cafe+kitchen.
    if not (chunk or full or user):
        stacked = strip_stacked_scenes(cur)
        if stacked != cur:
            return _with_loras(stacked, cur)
    return _with_loras(cur, cur)
