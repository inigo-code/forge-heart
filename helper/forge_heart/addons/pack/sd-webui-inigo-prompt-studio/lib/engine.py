"""Web-app generation engine (Python port).

Apply logic is hand-mirrored with prompt-builder.js. Do not run npm run sync:extension.
data/engine-rules.json is still read at import. Edit the Python and the JS together.
"""
from __future__ import annotations

import json
import random
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from .roles import current_costume_role, keep_role_tag

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

_KEEP_MIRRORS = False
_MIRROR_TAG_RE = re.compile(
    r"^(looking_at_mirror|mirror|mirror_reflection|hand_mirror|bathroom_mirror)$"
)
# Whole tokens. `bath` does not match bathroom. `water` matches water_reflection.
_WATERISH_RE = re.compile(
    r"(?:^|_)(?:pool|ocean|sea|lake|river|water|rain|puddle|waterfall|onsen|"
    r"bathtub|bathhouse|bathing|shower|beach|wet|bath)(?:_|$)"
)


def set_keep_mirrors(on: bool) -> None:
    global _KEEP_MIRRORS
    _KEEP_MIRRORS = bool(on)


def keep_mirrors() -> bool:
    return _KEEP_MIRRORS


def text_asks_mirror(text: str) -> bool:
    for part in re.split(r"[,;\n]", str(text or "")):
        if _MIRROR_TAG_RE.match(norm_tag(part)):
            return True
    return False

_RULES: dict[str, Any] | None = None
_CHARS: dict[str, Any] | None = None
_MALE_IDS: set[str] | None = None


def load_rules() -> dict[str, Any]:
    global _RULES
    if _RULES is not None:
        return _RULES
    path = DATA_DIR / "engine-rules.json"
    _RULES = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    return _RULES


def load_characters() -> dict[str, Any]:
    global _CHARS
    if _CHARS is not None:
        return _CHARS
    path = DATA_DIR / "characters.json"
    _CHARS = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"female": [], "male": []}
    return _CHARS


def _male_char_ids() -> set[str]:
    global _MALE_IDS
    if _MALE_IDS is not None:
        return _MALE_IDS
    ids: set[str] = set()
    for c in load_characters().get("male") or []:
        if isinstance(c, dict):
            cid = norm_tag(c.get("id") or "")
            if cid:
                ids.add(cid)
    _MALE_IDS = ids
    return ids


def infer_lead_gender(tags: list[str]) -> str:
    """Male if 1boy/male_focus XOR 1girl, else male-character id, else female."""
    keys = [norm_tag(t) for t in tags or []]
    blob = " ".join(keys)
    if re.search(r"\b1boy\b|\b2boys\b|\bmale_focus\b", blob) and not re.search(
        r"\b1girl\b|\b2girls\b", blob
    ):
        return "male"
    if re.search(r"\b1girl\b|\b2girls\b|\bfemale_focus\b", blob):
        return "female"
    male_ids = _male_char_ids()
    if any(k in male_ids for k in keys):
        return "male"
    return "female"


def _re(obj, default=None):
    if obj is None:
        return default
    if isinstance(obj, dict) and "__re" in obj:
        try:
            return re.compile(obj["__re"], 0 if "i" not in (obj.get("flags") or "") else re.I)
        except re.error:
            return default
    if isinstance(obj, str):
        try:
            return re.compile(obj)
        except re.error:
            return default
    return default


def _set(seq) -> set[str]:
    return set(seq or [])


def norm_tag(t: str) -> str:
    return _clean_tag(str(t or ""))


@lru_cache(maxsize=16384)  # the same tags come by thousands of times per prompt
def _clean_tag(t: str) -> str:
    s = t.strip().lower().replace(" ", "_")
    # Strip (tag:1.2) / ((tag:1.3)) weight wrappers so anchored rules and the
    # NSFW wall see the bare tag. Mirrors JS normTag.
    while True:
        m = re.search(r"\(([^():]+):\d+(?:\.\d+)?\)", s)
        if not m:
            break
        s = s[: m.start()] + m.group(1) + s[m.end() :]
    # Leftover weight-nesting wrappers: ((tag)) → tag.
    while True:
        m2 = re.fullmatch(r"\(([^():]+)\)", s)
        if not m2:
            break
        s = m2.group(1)
    return s


_REPEAT_HAIR_COLOR = re.compile(
    r"^(?:black|white|blonde|brown|red|blue|green|pink|purple|aqua|silver|grey|gray|orange|"
    r"yellow|turquoise|light_brown|dark_blue|platinum_blonde|multicolored|two-tone|gradient)_hair$"
)
_REPEAT_HAIR_LENGTH = re.compile(
    r"^(?:bald|very_short_hair|short_hair|medium_hair|long_hair|very_long_hair|absurdly_long_hair)$"
)
_REPEAT_HAIR_STYLE = re.compile(
    r"^(?:twintails|ponytail|high_ponytail|side_ponytail|low_ponytail|braid|twin_braids|"
    r"french_braid|single_braid|hair_bun|double_bun|hime_cut|drill_hair|half_updo|"
    r"wavy_hair|straight_hair|curly_hair|messy_hair|bob_cut|pixie_cut)$"
)
_REPEAT_EYES = re.compile(r"_eyes$|^heterochromia$")
_REPEAT_SKIN = re.compile(r"_skin$|^tan$")
_REPEAT_BREASTS = re.compile(
    r"^(?:tiny|small|medium|large|huge|gigantic|bursting|big)_breasts$|^flat_chest$"
)
_REPEAT_BUILD = re.compile(
    r"^(?:petite|slim|skinny|athletic|curvy|plump|muscular|toned|tall|hourglass|thick|chubby|"
    r"wide_hips|narrow_waist|thick_thighs|huge_ass|belly|soft_belly)$"
)


def _repeatable_identity(key: str) -> bool:
    """Hair, eyes, skin, and build may be said again for the next person."""
    return bool(
        _REPEAT_HAIR_COLOR.match(key)
        or _REPEAT_HAIR_LENGTH.match(key)
        or _REPEAT_HAIR_STYLE.match(key)
        or _REPEAT_EYES.search(key)
        or _REPEAT_SKIN.search(key)
        or _REPEAT_BREASTS.match(key)
        or _REPEAT_BUILD.match(key)
    )


def _person_edge(raw: str) -> bool:
    """A character id, or the series paren that sits in front of her hair."""
    text = str(raw or "").strip().replace("\\", "")
    if re.search(r"_\([^)]+\)$", text):
        return True
    if re.fullmatch(r"\([^(),]+\)$", text) and not re.search(r":\d", text):
        inner = text[1:-1]
        if re.search(r"_(?:hair|eyes|skin|dress|shirt)$", inner):
            return False
        return True
    return False


def uniq(tags: list[str]) -> list[str]:
    items = [str(t).strip() for t in (tags or []) if str(t).strip()]
    # One person still collapses to a single hair and a single build.
    allow = _more_than_one(items)
    seen = set()
    out = []
    for t in items:
        k = norm_tag(t)
        if not k:
            continue
        if allow and _person_edge(t):
            seen = {key for key in seen if not _repeatable_identity(key)}
        if k in seen:
            continue
        seen.add(k)
        out.append(t)
    return out


def uniq_with_break(tags: list[str]) -> list[str]:
    """Like uniq, but BREAK resets seen so 1boy / faceless_male can be re-asserted."""
    seen = set()
    out = []
    for t in tags or []:
        raw = str(t).strip()
        k = norm_tag(raw)
        if not k:
            continue
        if k == "break":
            out.append("BREAK")
            seen = set()
            continue
        if k in seen:
            continue
        seen.add(k)
        out.append(raw)
    return out


# Mirrors JS finalizeFlatTags: one quality block at the end (rating first),
# canonical order, no absurdres twice, plus the cross-section pairs no earlier
# pass owns. Keys are norm_tag form (underscores).
_FINAL_QUALITY_ORDER = [
    "masterpiece", "best_quality", "amazing_quality", "great_quality", "high_quality",
    "very_aesthetic", "highres", "absurdres", "incredibly_absurdres", "newest",
]
_FINAL_RATING_RE = re.compile(r"^(general|sensitive|questionable|explicit)$")
_FINAL_LOW_POSTURE_RE = re.compile(
    r"^(lying|on_back|on_stomach|on_side|curled_up|fetal_position|sitting|kneeling|squatting|"
    r"crouching|seiza|wariza|all_fours|sleeping|reclining)$"
)
_FINAL_LEG_POSE_RE = re.compile(
    r"^(crossed_legs|ankle_lock|legs_together|knees_together_feet_apart|legs_apart|"
    r"standing_on_one_leg|one_knee_up|knee_up|crossed_ankles)$"
)
_FINAL_MONO_RE = re.compile(r"^(greyscale|monochrome|sepia|lineart)$")
_FINAL_COLOR_RE = re.compile(
    r"^(rainbow|colorful|vibrant_colors|pastel_colors|soft_colors|"
    r"(red|pink|blue|green|yellow|purple|orange|aqua|gradient)_background)$"
)
_FINAL_SEVERAL_RE = re.compile(r"^(([2-9]|\d{2,})\+?(girls|boys)|multiple_(girls|boys))$")
_FINAL_HAIR_RE = re.compile(r"_hair$|^(hime_cut|twintails|ponytail|braid|bangs|ahoge|sidelocks|long_sidelocks|hair_bun|double_bun)$")


def _final_plain(t: str) -> bool:
    raw = str(t).strip()
    return "<" not in raw and ":" not in raw and not re.fullmatch(r"\(.*\)", raw)


def _sink_quality(tags: list[str]) -> list[str]:
    """Quality belongs at the end. Late pose/outfit fixes were landing after it."""
    lst = list(tags or [])

    def drop(rx) -> None:
        nonlocal lst
        lst = [t for t in lst if not (_final_plain(t) and rx.search(norm_tag(t)))]

    keys = lambda: [norm_tag(t) for t in lst]  # noqa: E731
    k = keys()
    if "standing" in k and any(_FINAL_LOW_POSTURE_RE.match(x) for x in k):
        drop(re.compile(r"^standing$"))
    k = keys()
    if any(x in ("portrait", "upper_body", "close-up") for x in k) and any(_FINAL_LEG_POSE_RE.match(x) for x in k):
        drop(_FINAL_LEG_POSE_RE)
    k = keys()
    if any(_FINAL_MONO_RE.match(x) for x in k) and any(_FINAL_COLOR_RE.match(x) for x in k):
        drop(_FINAL_COLOR_RE)
    # One bald person doesn't take the other one's hair.
    if "bald" in keys() and not any(_FINAL_SEVERAL_RE.match(x) for x in keys()) and len({"1girl", "1boy"} & set(keys())) < 2:
        drop(_FINAL_HAIR_RE)
    head: list[str] = []
    rating: list[str] = []
    quality: list[str] = []
    for t in lst:
        key = norm_tag(t)
        if _final_plain(t) and key in _FINAL_QUALITY_ORDER:
            quality.append(t)
        elif _final_plain(t) and _FINAL_RATING_RE.match(key):
            rating.append(t)
        else:
            head.append(t)
    quality.sort(key=lambda t: _FINAL_QUALITY_ORDER.index(norm_tag(t)))
    if any(norm_tag(t) == "absurdres" for t in quality):
        quality = [t for t in quality if norm_tag(t) != "incredibly_absurdres"]
    return head + rating[:1] + quality


_STYLE_LORA_RE = re.compile(
    r"<lora:[^>]*(?:semi[-_ ]?realism|ppw|people.?works|lhata|yottea|96yottea)",
    re.I,
)
_CLASH_BREAST_RE = re.compile(
    r"^(large_breasts|huge_breasts|gigantic_breasts|bursting_breasts|medium_breasts|small_breasts|sagging_breasts|flat_chest)$"
)
_COMPETING_ANGLE_RE = re.compile(
    r"^(from_side|from_above|from_below|straight-on|straight_on|profile|three-quarter_view|low_angle|high_angle|pov)$"
)
_DAY_LIGHT_RE = re.compile(r"^(sunlight|daylight|bright_sunlight|blue_sky|golden_hour|day|morning)$")
_MUDDY_GRADE_RE = re.compile(r"^(cinematic_lighting|dramatic_lighting|volumetric_lighting)$")
_STYLE_NOISE_RE = re.compile(
    r"^(anime|anime_coloring|cel_shading|flat_color|flat_colors|sketch|lineart|official_art|chibi|"
    r"monochrome|greyscale|grayscale|photorealistic|realistic|3d|cgi|simple_background|scenery|"
    r"detailed_background|beautiful_detailed_background)$"
)
_THIN_BODY_RE = re.compile(r"^(skinny|slim|petite|thin)$")


def strip_style_clashes(tags: list[str]) -> list[str]:
    """Drop generated tags that fight the user's style LoRAs and prefix.

    LoRA tokens and weighted prose groups stay. A bare breast-size tag loses
    to "natural breasts". A second camera loses to "Dutch tilt". Day sun loses
    to neon noir. Cel, photo, and scenery tags lose to a style LoRA.
    """
    raw_tags = list(tags or [])
    low = " ".join(str(t) for t in raw_tags).lower()
    style = bool(_STYLE_LORA_RE.search(low))
    natural_breasts = bool(re.search(r"natural[_ ]breasts?", low))
    thick = bool(re.search(r"thick[_ ]thighs", low))
    pair = _more_than_one(raw_tags)
    dutch = bool(re.search(r"dutch[_ ](?:tilt|angle)|\bdutch_angle\b", low))
    noir = bool(re.search(r"neon noire|neon noir|noire aesthetic|noir aesthetic", low))
    volum = bool(re.search(r"volumetric lighting|soft volumetric", low))
    if not (style or natural_breasts or thick or dutch or noir or volum):
        return raw_tags
    out: list[str] = []
    for t in raw_tags:
        raw = str(t)
        if "<lora:" in raw.lower() or "(" in raw:
            out.append(t)
            continue
        k = norm_tag(t)
        if style and _STYLE_NOISE_RE.search(k):
            continue
        if natural_breasts and _CLASH_BREAST_RE.search(k):
            continue
        if thick and not pair and _THIN_BODY_RE.search(k):
            continue
        if dutch and _COMPETING_ANGLE_RE.search(k):
            continue
        if noir and _DAY_LIGHT_RE.search(k):
            continue
        if volum and _MUDDY_GRADE_RE.search(k):
            continue
        out.append(t)
    if dutch and not any(norm_tag(t) == "dutch_angle" for t in out):
        out.append("dutch_angle")
    # from_side was the rear-view substitute. Once Dutch tilt removes it,
    # looking_back needs from_behind or the face turns the wrong way.
    if dutch and any(norm_tag(t) == "looking_back" for t in out):
        if not any(norm_tag(t) == "from_behind" for t in out):
            out.append("from_behind")
    return out


_PICTURE_LIGHT_RE = re.compile(
    r"^(god_rays|crepuscular_rays|dappled_sunlight|bright_sunlight|sunlight|sunbeam|"
    r"natural_light|natural_lighting|cinematic_lighting|rim_lighting|backlighting|soft_lighting|"
    r"hard_lighting|warm_light|warm_lighting|cool_lighting|dimly_lit|moonlight|candlelight|"
    r"neon_lights|street_lights|city_lights|volumetric_lighting|dramatic_lighting|studio_lighting|"
    r"stage_lights|fluorescent_lamp|sidelighting|underlighting|window_light|evening_light|"
    r"ambient_light|golden_hour|daylight|blue_lighting|cyan_lighting|cold_lighting|cold_light|"
    r"colored_lighting|orange_lighting|amber_lighting|spotlight|spot_lighting|firelight|"
    r"mood_lighting|atmospheric_lighting|overcast_lighting|side_lighting)$"
)
_PICTURE_DOLL = {
    "cute_face", "perfect_hands", "detailed_eyes", "detailed_face",
    "beautiful_detailed_eyes", "perfect_face", "beautiful_face",
}
_PICTURE_HEAVY = ["ahegao", "fucked_silly", "rolling_eyes", "orgasm_face", "torogao"]
_PICTURE_MILD = [
    "embarrassed", "flustered", "half-closed_eyes", "parted_lips", "seductive_smile",
    "smirk", "smile", "grin", "light_smile", "naughty_face", "seductive", "serious",
    "serene", "expressionless", "pout", "wink", "open_mouth", "moaning", "tongue_out",
]
_PICTURE_SCENERY = {
    "ancient_tree", "fern", "ferns", "mushroom", "stream", "roots", "flower", "vine", "moss",
    "pillar", "rubble", "vines", "statue", "broken_wall", "ivy", "stalactite", "stalagmite",
    "crystals", "cobweb", "bones", "butterfly", "petals", "hill", "tombstone", "dead_tree",
    "crow", "pine_tree", "snowflake", "ice", "frost", "rainbow", "ash", "ember", "seagull",
    "stone_lantern", "incense", "reed", "lily_pad", "dune", "palm_tree", "haze", "graffiti",
    "puddle", "tapestry", "chandelier",
}
_PICTURE_QUALITY_RE = re.compile(
    r"^(masterpiece|best_quality|amazing_quality|newest|absurdres|incredibly_absurdres|"
    r"sharp_focus|sensitive|explicit|general|questionable|highres|very_aesthetic|"
    r"great_quality|high_quality|outlines)$"
)
_PICTURE_LEAD_RE = re.compile(
    r"^(solo|1girl|2girls|3girls|1boy|2boys|3boys|couple|multiple_girls|multiple_boys|"
    r"solo_focus|female_focus|male_focus|faceless_male|faceless_female|hetero|yuri|yaoi|"
    r"nude_male|clothed_female_nude_male|clothed_male_nude_female)$|shirtless"
)
_PICTURE_META_RE = re.compile(
    r"^(indoors|outdoors|night|midnight|dusk|evening|twilight|day|morning|afternoon|"
    r"sunrise|sunset|dawn|sunny|rain|snow|snowing|winter|cloudy|storm|full_moon|"
    r"starry_sky|fireflies|blue_sky|night_sky)$"
)
_PICTURE_CLOTH_RE = re.compile(
    r"(?:^|_)(?:dress|skirt|shirt|blouse|hoodie|sweater|pants|jeans|shorts|gown|camisole|"
    r"jacket|coat|corset|leotard|bodysuit|uniform|kimono|yukata|apron|vest|bikini|swimsuit|"
    r"bra|panties|lingerie|tank_top|crop_top|overalls|jumpsuit|turtleneck|cardigan|thighhighs|"
    r"pantyhose|stockings|gloves|boots|heels|shoes|hat|choker|garter)(?:$|_)|"
    r"^(?:denim|backless_outfit|t-shirt|nude|completely_nude|partially_nude|topless|bottomless|"
    r"breasts_out|dress_lift|skirt_lift|clothes_lift|shirt_lift|no_panties|panties_aside|"
    r"barefoot|cleavage|collarbone)$|(?:^|_)t-shirt$|naked_apron$"
)
_PICTURE_PROP_RE = re.compile(
    r"^(bed|on_bed|pillow|blanket|bed_sheet|nightstand|curtains|curtain|window|desk|chair|"
    r"bottle|glass|mug|cup|stool|fireplace|lamp|steam|wood|door|wall|plant|couch|sofa|table|"
    r"counter|barrel|basket|crate|stall)$"
)
_PICTURE_POSE_RE = re.compile(
    r"^(standing|sitting|kneeling|lying|on_back|on_side|on_stomach|all_fours|bent_over|"
    r"squatting|crouching|seiza|wariza|reclining|straddling|walking|running|jumping|floating|"
    r"leaning_forward|leaning_back|leaning_to_the_side|arched_back|spread_legs|wide_spread_legs|"
    r"legs_up|knees_to_chest|girl_on_top|sitting_sideways|contrapposto|fighting_stance|cowgirl|"
    r"reverse_cowgirl|doggy_style|grinding|presenting|flashing|stripping|undressing|kissing|"
    r"french_kiss|groping|penetration|object_insertion|using_vibrator|riding_dildo|dildo_riding|"
    r"female_ejaculation|projectile_cum|orgasm|ejaculation|after_sex|after_vaginal|after_anal)$"
)
_PICTURE_HAND_RE = re.compile(r"^hands?_on_|^hand_on_|^grabbing_|^holding_|^covering_|^spreading_")
_PICTURE_ANATOMY_RE = re.compile(
    r"^(penis|large_penis|huge_penis|pussy|nipples|anus|pubic_hair|testicles|erection|veiny_penis)$"
)
_PICTURE_WET_RE = re.compile(r"wet|sweat|oiled|oil_on_|shower|onsen|bath|underwater|pool|rain|soaked")
_PICTURE_NSFW_RE = re.compile(
    r"^(pussy|penis|nipples|anus|completely_nude|nude|topless|bottomless|breasts_out|ahegao|"
    r"orgasm|female_ejaculation|flashing)$|(^|_)cum($|_)|ejaculat|orgasm"
)
_PICTURE_CLIMAX_RE = re.compile(r"(^|_)cum($|_)|ejaculat|orgasm|squirting|squirt")
_PICTURE_ORAL_RE = re.compile(r"^(fellatio|deepthroat|irrumatio|kissing|french_kiss)$")


def _picture_lane(k: str, raw: str) -> int:
    if "<lora:" in str(raw).lower():
        return 0
    if _PICTURE_LEAD_RE.search(k):
        return 1
    if _PICTURE_QUALITY_RE.search(k):
        return 9
    if _PICTURE_LIGHT_RE.search(k):
        return 8
    if k in _SCENE_FRAMES or k in _SCENE_ANGLES:
        return 5
    if (
        k.startswith("looking_")
        or k == "blush"
        or k in _PICTURE_HEAVY
        or k in _PICTURE_MILD
        or k in _NSFW_SCENE_KEYS
        or _PICTURE_POSE_RE.search(k)
        or _PICTURE_HAND_RE.search(k)
        or _PICTURE_ANATOMY_RE.search(k)
        or k.endswith("_cum")
        or k.startswith("cum_")
    ):
        return 4
    if _place_key(k) or _PICTURE_META_RE.search(k):
        return 6
    if k in _PICTURE_SCENERY:
        return 7
    if _PICTURE_CLOTH_RE.search(k) or _LOOSE_FABRIC_RE.search(k):
        return 3
    if _PICTURE_PROP_RE.search(k):
        return 6
    return 2


def _collapse_expression(tags: list[str]) -> list[str]:
    keys = [norm_tag(t) for t in tags]
    # ahegao and glaring cannot share a face. Drop the glare in the same
    # pass that removes an unearned ahegao, before the later XOR can see it.
    if "ahegao" in keys:
        tags = [t for t in tags if norm_tag(t) != "glaring"]
        keys = [norm_tag(t) for t in tags]
    if not any(k in _NSFW_SCENE_KEYS or _PICTURE_NSFW_RE.search(k) for k in keys):
        return tags
    oral = any(_PICTURE_ORAL_RE.search(k) for k in keys)
    climax = any(_PICTURE_CLIMAX_RE.search(k) for k in keys)
    pref = (
        ["open_mouth", "parted_lips"] + [n for n in _PICTURE_MILD if n not in ("open_mouth", "parted_lips")]
        if oral
        else list(_PICTURE_MILD)
    )
    heavy_here = [name for name in _PICTURE_HEAVY if name in keys]
    mild_here = [name for name in pref if name in keys]
    keep_heavy = heavy_here[0] if heavy_here and climax else None
    keep_mild = None if keep_heavy else (mild_here[0] if mild_here else None)
    drop: set[str] = set()
    for name in heavy_here:
        if name != keep_heavy:
            drop.add(name)
    for name in mild_here:
        if keep_heavy and oral and name in ("open_mouth", "parted_lips"):
            continue
        if name != keep_mild:
            drop.add(name)
    if not drop:
        return tags
    return [t for t in tags if norm_tag(t) not in drop]


def _pick_one_light(tags: list[str]) -> list[str]:
    lights = [t for t in tags if _PICTURE_LIGHT_RE.search(norm_tag(t))]
    if len(lights) <= 1:
        return tags
    keys = [norm_tag(t) for t in tags]

    def has(rx: re.Pattern[str]) -> bool:
        return any(rx.search(k) for k in keys)

    bath = has(re.compile(r"^(onsen|bathhouse|bathroom|shower|bathtub)$"))
    indoor = has(re.compile(r"^(indoors|bedroom|hotel_room|hotel|bathroom|classroom|library|office|kitchen|onsen|bathhouse)$"))
    night = has(re.compile(r"^(night|midnight|dusk|evening|twilight)$"))
    snow = has(re.compile(r"^(snow|winter|glacier|blizzard|frost|snowscape)$"))
    urban = has(re.compile(r"^(city|cityscape|highway|street|alley|rooftop|shopping_mall|town|overpass)$"))
    nature = (not indoor) and has(re.compile(r"^(forest|park|garden|jungle|grove|bamboo|bamboo_forest)$"))
    water = (not indoor) and has(re.compile(r"^(beach|ocean|sea|shore|seaside|pool|swimming_pool)$"))
    pref = None
    if bath:
        pref = ["soft_lighting", "warm_lighting", "dimly_lit", "candlelight"]
    elif snow and not night:
        pref = ["sunlight", "cool_lighting", "daylight"]
    elif night and urban:
        pref = ["neon_lights", "cinematic_lighting", "warm_lighting", "rim_lighting", "blue_lighting"]
    elif indoor and night:
        pref = ["warm_lighting", "dimly_lit", "candlelight", "soft_lighting", "window_light"]
    elif night:
        pref = ["moonlight", "cinematic_lighting", "rim_lighting", "warm_lighting"]
    elif water:
        pref = ["sunlight", "daylight", "dappled_sunlight"]
    elif nature:
        pref = ["dappled_sunlight", "sunlight", "god_rays", "daylight"]
    elif indoor:
        pref = ["window_light", "soft_lighting", "natural_lighting", "warm_lighting"]
    keep = None
    if pref:
        by_norm = {norm_tag(t): t for t in lights}
        for name in pref:
            if name in by_norm:
                keep = by_norm[name]
                break
    if keep is None:
        keep = lights[0]
    keep_k = norm_tag(keep)
    return [t for t in tags if not _PICTURE_LIGHT_RE.search(norm_tag(t)) or norm_tag(t) == keep_k]


def _cap_scenery(tags: list[str]) -> list[str]:
    n = 0
    out = []
    for t in tags:
        k = norm_tag(t)
        if _place_key(t) or k not in _PICTURE_SCENERY:
            out.append(t)
            continue
        n += 1
        if n <= 3:
            out.append(t)
    return out


def _compose_chunk(tags: list[str]) -> list[str]:
    out = [t for t in (tags or []) if str(t).strip()]
    wet = any(_PICTURE_WET_RE.search(norm_tag(t)) for t in out)
    kept = []
    for t in out:
        k = norm_tag(t)
        if k in _PICTURE_DOLL:
            continue
        if k == "shiny_skin" and not wet:
            continue
        kept.append(t)
    kept = _collapse_expression(kept)
    kept = _pick_one_light(kept)
    kept = _cap_scenery(kept)
    ranked = [( _picture_lane(norm_tag(t), str(t)), i, t) for i, t in enumerate(kept)]
    ranked.sort(key=lambda row: (row[0], row[1]))
    return [row[2] for row in ranked]


def compose_picture(tags: list[str]) -> list[str]:
    """Order the shot the act contract already chose. One light, one face."""
    out: list[str] = []
    cur: list[str] = []
    for t in list(tags or []):
        if norm_tag(t) == "break":
            out.extend(_compose_chunk(cur))
            out.append(t)
            cur = []
        else:
            cur.append(t)
    out.extend(_compose_chunk(cur))
    return _sink_quality(out)


def finish_tags(tags: list[str]) -> list[str]:
    lst = compose_picture(apply_nsfw_act_contract(strip_style_clashes(list(tags or []))))
    blob = " ".join(norm_tag(t) for t in lst)
    # 1girl+1boy must stay one CLIP stream. BREAK is what melted partner batches.
    if re.search(r"\b1girl\b|\b2girls\b", blob) and re.search(r"\b1boy\b|\b2boys\b", blob):
        lst = [t for t in lst if norm_tag(t) != "break"]
    if any(norm_tag(t) == "break" for t in lst):
        lst = uniq_with_break(lst)
    else:
        lst = uniq(lst)
    return _sink_quality(lst)


_FRONT_ACT_RE = re.compile(
    r"spreading_own|spread_pussy|fingering|female_masturbation|(?:^|_)masturbation$|"
    r"using_vibrator|presenting_pussy|presenting_anus"
)
_REAR_BODY_RE = re.compile(r"^(all_fours|bent_over|doggystyle|sex_from_behind|prone_bone)$")
# Cave stays (it is a set, and bedroom furniture is stripped elsewhere).
# recording_studio stays: a microphone is what names that room.
_PUBLIC_ROOM_RE = re.compile(
    r"^(arcade|casino|throne_room|throne|hospital|classroom|"
    r"library|church|gym|office|museum|space_station|laboratory)$"
)
_PUBLIC_PROP_RE = re.compile(r"^(screens|pillars|fluorescent_lamp)$")
# Props that name the room we just left. A church bed still had pews.
_ROOM_LEFTOVER_RE = re.compile(
    r"^(screens|pillars|fluorescent_lamp|pews|stained_glass|altar|crucifix|"
    r"chalkboard|blackboard|school_desk|bookshelf|desk|computer|laptop|office_chair|hospital_bed)$"
)
_PRIVATE_ROOM_RE = re.compile(
    r"^(bedroom|hotel_room|hotel|bathroom|shower|onsen|bathhouse|living_room|kitchen)$"
)
# Solo public acts used to land on bedroom every time. Cycle the room.
_PRIVATE_CYCLE = (
    ("bedroom", True),
    ("hotel_room", True),
    ("living_room", False),
    ("bathroom", False),
    ("onsen", False),
)
_PRIVATE_CYCLE_N = 0


def _next_private_room() -> tuple[str, bool]:
    global _PRIVATE_CYCLE_N
    room, bed = _PRIVATE_CYCLE[_PRIVATE_CYCLE_N % len(_PRIVATE_CYCLE)]
    _PRIVATE_CYCLE_N += 1
    return room, bed


def _has_place_token(tags: list[str]) -> bool:
    return any(_place_key(t) for t in tags)
_LIGHT_RE = re.compile(
    r"^(cinematic_lighting|soft_lighting|warm_lighting|dimly_lit|rim_lighting|backlighting|"
    r"window_light|natural_lighting|sunlight|moonlight|cool_lighting)$"
)
_CROP_FRAME_RE = re.compile(r"^(cowboy_shot|medium_shot|upper_body|portrait|close-up|close_up)$")
_LEG_POSE_RE = re.compile(r"^(legs_up|knees_to_chest|legs_over_head)$")
_NECK_TWIST_RE = re.compile(r"^(lying|jumping|reclining|floating|on_back)$")
_OTHER_GAZE_RE = re.compile(
    r"^(looking_at_viewer|looking_to_the_side|looking_afar|looking_ahead|looking_down|looking_up|looking_away)$"
)


def _settle_looking_back(out: list[str]) -> list[str]:
    """A look over the shoulder on a lie, jump, float, or recline twists the neck.

    Drop that gaze and the rear camera that existed only to support it.
    Walking and standing keep the gaze and gain from_behind at the call site.
    """
    if not any(norm_tag(t) == "looking_back" for t in out):
        return out
    if not any(_NECK_TWIST_RE.match(norm_tag(t)) for t in out):
        return out
    out = [t for t in out if norm_tag(t) not in ("looking_back", "from_behind")]
    if not any(_OTHER_GAZE_RE.match(norm_tag(t)) for t in out):
        out.append("looking_at_viewer")
    return out


_DEAD_WEIGHT_RE = re.compile(r":(\d+(?:\.\d+)?)\)\s*$")
_BED_PLACES = {"bedroom", "hotel_room", "hotel"}
_BED_PROPS = {"on_bed", "bed_sheet", "blanket", "nightstand", "canopy_bed"}
_SOFT_PROPS = {"pillow", "cushion"}
_OFFICE_PROPS = {"desk", "computer", "laptop", "office_chair"}
_OFFICE_OK = {"office", "classroom", "laboratory", "bedroom", "hotel_room", "living_room", "library"}
_OPEN_PLACES = {
    "flower_field", "beach", "desert", "forest", "cenote", "floating_island",
    "meadow", "field", "ocean", "lake", "mountain", "park", "street", "rooftop",
}
_OPEN_WATER_RE = re.compile(r"^(sea|seaside|shore|rocky_shore|coast|coastal|waves|island)$")


def _open_place_left(tags: list[str]) -> bool:
    """A beach, ocean, or field that survived a public-room strip is already the place."""
    for t in tags or []:
        k = norm_tag(t)
        if k in _OPEN_PLACES or _OPEN_WATER_RE.match(k):
            return True
    return False
_HARD_PUBLIC = {
    "museum", "dungeon", "arcade", "space_station", "studio", "photo_studio",
    "closet", "greenhouse", "forest", "beach", "desert", "flower_field", "cenote",
    "floating_island", "street", "park", "rooftop",
}
_BACKDROP = {"simple_background", "white_background", "grey_background", "gradient_background"}
_SEAGULL_WATER = {
    "beach", "ocean", "sea", "pier", "lake", "pool", "harbor", "harbour",
    "coast", "shore", "seaside", "dock", "island", "boat", "ship", "port",
}
_CROP_SHOTS = {"cowboy_shot", "medium_shot", "upper_body", "portrait", "close-up", "close_up"}
_LEANS = {"leaning_forward", "leaning_back", "leaning_to_the_side"}
_FRONT_GIVING = {"fellatio", "deepthroat", "irrumatio", "paizuri", "handjob"}
_REAR_POS = {"doggystyle", "sex_from_behind", "prone_bone", "bent_over"}
_NUDE_WORN_RE = re.compile(
    r"(?:^|_)(?:dress|skirt|shirt|blouse|hoodie|sweater|pants|jeans|shorts|gown|camisole|"
    r"jacket|coat|corset|leotard|bodysuit|uniform|kimono|yukata|apron|vest|bikini|swimsuit|"
    r"bra|panties|lingerie|tank_top|crop_top|overalls|jumpsuit|turtleneck|cardigan)(?:$|_)|"
    r"^(?:denim|backless_outfit|deep_v|top_pull|clothes_lift|dress_lift|skirt_lift|panty_pull|"
    r"lingerie_only|underwear_only|partially_nude|clothed_sex|clothed_female_nude_male|"
    r"holographic|t-shirt|topless_female|bottomless)$|(?:^|_)t-shirt$"
)
_OUTER_RE = re.compile(
    r"(?:^|_)(?:dress|gown|sweater|hoodie|jeans|shorts|pants|skirt|jacket|coat|turtleneck|"
    r"cardigan|blouse|overalls|apron|jumpsuit|vest|shirt|uniform)(?:$|_)|"
    r"^(?:denim|backless_outfit|t-shirt)$|(?:^|_)t-shirt$"
)
_LOOSE_FABRIC_RE = re.compile(
    r"^(velvet|sheer|iridescent|silk|satin|wool|lace|linen|brocade|sequin|leather|latex|"
    r"crochet|embroidered|pleated|ribbed)$"
)
_COVERING_RE = re.compile(
    r"(?:^|_)(?:dress|gown|qipao|china_dress|overalls|turtleneck|cardigan|blouse|shirt|sweater|"
    r"hoodie|jacket|coat|apron|pants|jeans|skirt|uniform|jumpsuit|shorts|vest)(?:$|_)|"
    r"(?:^|_)t-shirt$|naked_apron$"
)
_SCENE_FRAMES = {
    "close-up", "portrait", "upper_body", "cowboy_shot", "medium_shot", "full_body",
    "wide_shot", "very_wide_shot", "extreme_wide_shot", "landscape", "close_up",
}
_SCENE_ANGLES = {
    "from_above", "from_below", "from_side", "from_behind", "profile", "three-quarter_view",
    "dutch_angle", "high_angle", "low_angle", "pov", "straight-on", "over-the-shoulder_shot",
}
_NSFW_SCENE_KEYS = {
    "69", "cunnilingus", "fellatio", "deepthroat", "irrumatio", "paizuri", "handjob", "footjob",
    "anilingus", "fingering", "female_masturbation", "masturbation", "vaginal", "anal", "sex",
    "clothed_sex", "reverse_cowgirl_position", "cowgirl_position", "doggystyle", "sex_from_behind",
    "prone_bone", "bent_over", "missionary", "mating_press", "piledriver", "standing_sex",
    "full_nelson", "spooning", "lap_sex", "facesitting", "carrying_sex", "suspended_congress",
    "amazon_position", "spitroast", "group_sex", "orgy", "threesome",
    "ffm_threesome", "mmf_threesome", "foursome", "gangbang", "double_penetration",
}
_COUNT_GIRL_RE = re.compile(r"^(?:1girl|[2-5]girls|6\+girls)$")
_COUNT_BOY_RE = re.compile(r"^(?:1boy|[2-5]boys|6\+boys)$")
_MULTI_GIRL_RE = re.compile(r"^(?:[2-5]girls|6\+girls)$")
_MULTI_BOY_RE = re.compile(r"^(?:[2-5]boys|6\+boys)$")
_GROUP_META_RE = re.compile(
    r"^(?:group_sex|orgy|threesome|ffm_threesome|mmf_threesome|foursome|gangbang|[3-5]girls|6\+girls|[3-5]boys|6\+boys)$"
)
_GROUP_DROPS_COUPLE_RE = re.compile(
    r"^(?:[3-5]girls|6\+girls|[3-5]boys|6\+boys|orgy|threesome|ffm_threesome|mmf_threesome|foursome|gangbang)$"
)
_CHEST_HANDS = {"hands_on_own_thighs", "hands_on_another's_chest"}


def _drop_named(tags: list[str], names: set[str]) -> list[str]:
    return [t for t in tags if norm_tag(t) not in names]


@lru_cache(maxsize=16384)  # asked of every tag, again after every rule
def _place_key(tag: str) -> str:
    k = norm_tag(tag)
    best = ""
    for token in _PLACE_TOKENS:
        if (k == token or k.endswith("_" + token)) and len(token) > len(best):
            best = token
    return best


def settle_clothes_and_place(tags: list[str]) -> list[str]:
    """One clothing state, and no fireflies in snow, indoors, or a city."""
    out = list(tags or [])
    if any(re.search(r"naked_apron$", norm_tag(t)) for t in out):
        out = [
            t
            for t in out
            if re.search(r"naked_apron$|^apron$", norm_tag(t)) or not _COVERING_RE.search(norm_tag(t))
        ]

    def keys() -> list[str]:
        return [norm_tag(t) for t in out]

    ks = set(keys())
    if "completely_nude" in ks or "nude" in ks:
        out = [t for t in out if not _LOOSE_FABRIC_RE.match(norm_tag(t))]
    elif not any(
        _COVERING_RE.search(k) or re.search(r"bikini|swimsuit|lingerie|bra$|panties|kimono|yukata|leotard|bodysuit", k)
        for k in keys()
    ):
        out = [t for t in out if not _LOOSE_FABRIC_RE.match(norm_tag(t))]
    ks = set(keys())
    cold = any(re.search(r"snow|winter|glacier|blizzard|frost|snowflake", k) for k in ks)
    indoor = any(
        k == "indoors"
        or re.match(
            r"^(bedroom|hotel_room|hospital|classroom|office|library|kitchen|arcade|shopping_mall|dressing_room|onsen|bathroom)$",
            k,
        )
        or re.search(r"_dressing_room$|_mall$", k)
        for k in ks
    )
    urban = any(re.match(r"^(city|cityscape|highway|street|alley|rooftop|town|overpass|shopping_mall)$", k) for k in ks)
    if (cold or indoor or urban) and "fireflies" in ks:
        out = [t for t in out if norm_tag(t) != "fireflies"]
    return out


def cleanup_cast_framing(tags: list[str]) -> list[str]:
    """Yuri stays women, yaoi stays men, and a group is not a solo portrait."""
    out = list(tags or [])

    def k(t: str) -> str:
        return norm_tag(t)

    girl_count = any(_COUNT_GIRL_RE.match(k(t)) for t in out)
    boy_count = any(_COUNT_BOY_RE.match(k(t)) for t in out)
    yuri = any(k(t) == "yuri" for t in out) or (
        girl_count and not boy_count and any(_MULTI_GIRL_RE.match(k(t)) for t in out)
    )
    yaoi = any(k(t) == "yaoi" for t in out) or (
        boy_count and not girl_count and any(_MULTI_BOY_RE.match(k(t)) for t in out)
    )
    if yuri and not boy_count:
        drop = {
            "penis", "erect_penis", "testicles", "large_penis", "veiny_penis", "huge_penis",
            "1boy", "faceless_male",
            "vaginal", "sex", "clothed_sex",
            "fellatio", "handjob", "paizuri", "irrumatio", "deepthroat", "footjob",
            "missionary", "cowgirl_position", "reverse_cowgirl_position",
            "mating_press", "prone_bone", "standing_sex", "full_nelson",
            "spitroast", "suspended_congress", "piledriver", "amazon_position",
            "double_penetration", "penis_on_face", "imminent_fellatio",
            "imminent_penetration", "imminent_vaginal", "imminent_anal",
            "internal_cumshot", "projectile_cum", "cum", "cum_on_body", "cum_on_breasts",
            "cum_on_face", "cum_on_hair", "cum_on_ass", "cum_on_stomach",
            "cum_in_mouth", "cum_in_ass", "cum_in_pussy", "creampie", "facial",
            "bukkake", "cumshot", "covered_in_cum", "excessive_cum", "cumdrip",
            "cum_overflow", "precum", "cum_string", "after_ejaculation",
            "after_fellatio", "after_vaginal",
            "sumata", "thigh_sex", "thighjob", "intercrural",
            "sex_from_behind", "stealth_sex", "reverse_upright_straddle",
        }
        out = [t for t in out if k(t) not in drop]
        left = {k(t) for t in out}
        # Anal between women needs the toy. A hand act does not.
        if left & {"anal", "doggystyle"} and "strap-on" not in left:
            out.append("strap-on")
    if yaoi and not girl_count:
        drop = {
            "pussy", "spread_pussy", "clitoris", "1girl", "faceless_female",
            "vaginal", "paizuri", "cunnilingus", "female_ejaculation",
        }
        out = [t for t in out if k(t) not in drop]
    if not any(_GROUP_META_RE.match(k(t)) for t in out):
        return out
    out = [
        t
        for t in out
        if k(t) not in {"solo", "solo_focus", "faceless_male", "faceless_female", "portrait", "close-up", "close_up", "hetero"}
    ]
    if girl_count and boy_count:
        out = [t for t in out if k(t) not in {"female_focus", "male_focus"}]
    if any(_GROUP_DROPS_COUPLE_RE.match(k(t)) for t in out):
        out = [t for t in out if k(t) != "couple"]
    if any(re.match(r"^(?:2girls|[3-5]girls|6\+girls)$", k(t)) for t in out):
        out = [t for t in out if k(t) != "1girl"]
    if any(re.match(r"^(?:2boys|[3-5]boys|6\+boys)$", k(t)) for t in out):
        out = [t for t in out if k(t) != "1boy"]
    return out


def apply_nsfw_act_contract(tags: list[str]) -> list[str]:
    """Last writer for an NSFW scene: one framing, one angle, one clothing state."""
    out = cleanup_cast_framing(settle_clothes_and_place(tags))

    def has(name: str) -> bool:
        return any(norm_tag(t) == name for t in out)

    def keyset() -> set[str]:
        return {norm_tag(t) for t in out}

    if not (keyset() & _NSFW_SCENE_KEYS):
        return out

    def lock_shot(allow_f: set[str], allow_a: set[str], add_f: str, add_a: str) -> None:
        nonlocal out
        kept_f: list[str] = []
        kept_a: list[str] = []
        rest: list[str] = []
        for t in out:
            k = norm_tag(t)
            if k in _SCENE_FRAMES:
                if k in allow_f and not kept_f:
                    kept_f.append(t)
            elif k in _SCENE_ANGLES:
                if k in allow_a and not kept_a:
                    kept_a.append(t)
            else:
                rest.append(t)
        out = rest
        out.append(kept_f[0] if kept_f else add_f)
        if kept_a or add_a:
            out.append(kept_a[0] if kept_a else add_a)

    def drop_named(names: set[str]) -> None:
        nonlocal out
        out = _drop_named(out, names)

    keys = keyset()
    if "69" in keys:
        lock_shot({"full_body"}, {"from_side"}, "full_body", "from_side")
        out = [t for t in out if not _COVERING_RE.search(norm_tag(t))]
        drop_named({"spread_legs", "wide_spread_legs", "kneeling", "sitting", "standing", "from_behind", "looking_back"})
        if not has("lying") and not has("on_side"):
            out.append("lying")
        return out
    if "mating_press" in keys or "piledriver" in keys:
        lock_shot({"full_body"}, {"from_above", "from_side"}, "full_body", "from_above")
        drop_named({"from_behind", "looking_back", "standing", "against_wall"})
        return out
    if "cunnilingus" in keys:
        lock_shot({"full_body"}, {"from_side", "from_above"}, "full_body", "from_side")
        drop_named({"from_behind", "looking_back", "against_wall"})
        return out
    if "reverse_cowgirl_position" in keys:
        lock_shot({"cowboy_shot", "full_body"}, {"from_behind", "from_side"}, "cowboy_shot", "from_behind")
        drop_named({"looking_at_viewer", "from_above", "from_below"})
        if not has("looking_back"):
            out.append("looking_back")
        if not has("girl_on_top"):
            out.append("girl_on_top")
        return out
    if "cowgirl_position" in keys or "amazon_position" in keys:
        lock_shot({"full_body", "cowboy_shot"}, {"from_above", "from_side"}, "full_body", "from_above")
        drop_named({"from_behind", "looking_back"})
        if not has("looking_at_viewer") and not has("looking_down"):
            out.append("looking_at_viewer")
        return out
    if keys & {"doggystyle", "sex_from_behind", "prone_bone", "bent_over"}:
        lock_shot({"cowboy_shot", "full_body"}, {"from_behind", "from_side"}, "cowboy_shot", "from_behind")
        if has("from_behind"):
            drop_named({"looking_at_viewer"})
            if not has("looking_back"):
                out.append("looking_back")
        return out
    penetrative = bool(keys & {"vaginal", "anal", "sex", "clothed_sex"})
    if "standing_sex" in keys or (penetrative and ("against_wall" in keys or "standing" in keys)):
        lock_shot({"full_body"}, {"from_side", "straight-on"}, "full_body", "from_side")
        drop_named({"from_behind", "from_below", "looking_back"})
        return out
    if keys & {"missionary", "lotus_position", "spooning", "lap_sex"}:
        lock_shot({"full_body", "cowboy_shot"}, {"from_above", "from_side"}, "full_body", "from_above")
        drop_named({"from_behind", "looking_back"})
        return out
    if "facesitting" in keys or "anilingus" in keys:
        lock_shot({"full_body"}, {"from_below", "from_side", "from_behind"}, "full_body", "from_side")
        return out
    if "paizuri" in keys:
        lock_shot({"medium_shot", "upper_body"}, {"from_above", "from_side", "straight-on"}, "medium_shot", "from_above")
        drop_named({"from_behind", "from_below", "looking_back", "on_back", "all_fours"})
        return out
    if "handjob" in keys or "footjob" in keys:
        lock_shot({"medium_shot", "cowboy_shot"}, {"from_side", "straight-on"}, "medium_shot", "from_side")
        drop_named({"from_behind", "from_below", "looking_back", "on_back", "all_fours"})
        return out
    if keys & {"fellatio", "deepthroat", "irrumatio"}:
        lock_shot(
            {"medium_shot", "upper_body"},
            {"from_above", "from_side", "straight-on", "pov"},
            "medium_shot",
            "from_above",
        )
        drop_named({"from_behind", "from_below", "looking_back"})
        if not has("looking_up") and not has("looking_at_viewer"):
            out.append("looking_up")
        return out
    if keys & {"fingering", "female_masturbation", "masturbation"}:
        # A side or overhead camera twists the abdomen. Face the lens, or keep a partner POV.
        lock_shot({"full_body"}, {"straight-on", "pov"}, "full_body", "straight-on")
        drop_named({"from_behind", "from_below", "from_side", "from_above"})
        return out
    if keys & {"group_sex", "orgy", "threesome", "ffm_threesome", "mmf_threesome", "foursome", "gangbang"}:
        lock_shot({"full_body", "cowboy_shot"}, {"straight-on", "from_side"}, "full_body", "straight-on")
        drop_named({"portrait", "close-up", "close_up"})
        return out
    return out


def commit_scene(tags: list[str]) -> list[str]:
    """One place, one clothing state, one pose kit, and a shot that shows the act."""
    out: list[str] = []
    for t in tags or []:
        raw = str(t).strip()
        weight = _DEAD_WEIGHT_RE.search(raw)
        if weight:
            try:
                if float(weight.group(1)) <= 0.15:
                    continue
            except ValueError:
                pass
        out.append(t)

    def keys() -> list[str]:
        return [norm_tag(t) for t in out]

    place_hits = [(i, _place_key(t)) for i, t in enumerate(out) if _place_key(t)]
    place = place_hits[0][1] if place_hits else ""
    if len(place_hits) > 1:
        keep = place_hits[0][1]
        out = [t for t in out if not _place_key(t) or _place_key(t) == keep]
        place = keep

    ks = set(keys())
    if place in _BED_PLACES and (ks & _OFFICE_PROPS):
        def first_index(pred) -> int:
            for i, t in enumerate(out):
                if pred(norm_tag(t)):
                    return i
            return 10**9

        if first_index(lambda k: k in _OFFICE_PROPS) < first_index(lambda k: k in _BED_PLACES or k == "on_bed"):
            out = _drop_named(out, _BED_PLACES | _BED_PROPS | _SOFT_PROPS)
            place = ""
        else:
            out = _drop_named(out, _OFFICE_PROPS)
    if place and place not in _BED_PLACES:
        out = _drop_named(out, _BED_PROPS)
        if place in _HARD_PUBLIC or place in _OPEN_PLACES:
            out = _drop_named(out, _SOFT_PROPS)
    if place in _OPEN_PLACES:
        out = _drop_named(out, {"against_wall"})
    if place and place not in _OFFICE_OK:
        out = _drop_named(out, _OFFICE_PROPS)
    grounded = bool(place) or any(norm_tag(t) == "on_bed" for t in out)
    if grounded and place not in {"studio", "photo_studio", "recording_studio"}:
        out = _drop_named(out, _BACKDROP)
    ks = set(keys())
    if "seagull" in ks:
        wet = place in _SEAGULL_WATER or any(
            re.search(r"beach|ocean|\bsea\b|pier|coast|shore|harbor|dock|island", norm_tag(t))
            for t in out
        )
        if not wet:
            out = _drop_named(out, {"seagull"})
    ks = set(keys())
    if "against_wall" in ks and "on_back" in ks:
        out = _drop_named(out, {"against_wall"})

    ks = set(keys())
    if "completely_nude" in ks or "nude" in ks:
        out = [t for t in out if not _NUDE_WORN_RE.search(norm_tag(t))]
    elif "lingerie_only" in ks or "underwear_only" in ks:
        out = [t for t in out if not _OUTER_RE.search(norm_tag(t))]
    out = keep_first_outfit_family(out)

    ks = set(keys())
    sixty = "69" in ks
    giving = bool(ks & _FRONT_GIVING) and not sixty
    rear = bool(ks & _REAR_POS)
    if giving:
        out = _drop_named(
            out,
            {
                "from_behind", "looking_back", "spread_legs", "wide_spread_legs", "legs_up",
                "on_back", "grabbing_own_ass", "top-down_bottom-up", "all_fours", "mating_press",
                "against_wall",
            },
        )
        ks = set(keys())
        if "paizuri" in ks and "kneeling" not in ks and "sitting" not in ks:
            out.append("kneeling")
        if ks & {"fellatio", "deepthroat", "irrumatio"} and "kneeling" not in set(keys()):
            out.append("kneeling")
        gaze = set(keys())
        if "looking_at_viewer" not in gaze and "looking_up" not in gaze:
            out.append("looking_up" if gaze & {"fellatio", "deepthroat", "irrumatio"} else "looking_at_viewer")
    if sixty:
        out = _drop_named(
            out,
            _CROP_SHOTS
            | {
                "spread_legs", "wide_spread_legs", "legs_up", "cum_on_stomach", "cum_on_breasts",
                "kneeling", "sitting", "standing", "from_behind", "looking_back", "after_fellatio",
            },
        )
        out = [t for t in out if not re.search(r"bikini|swimsuit|slingshot", norm_tag(t))]
        if "lying" not in set(keys()) and "on_side" not in set(keys()):
            out.append("lying")
        if "from_side" not in set(keys()) and "full_body" not in set(keys()):
            out.append("from_side")
    if "cunnilingus" in set(keys()) and not sixty:
        out = _drop_named(
            out,
            _CROP_SHOTS | {"from_behind", "looking_back", "grabbing_own_ass", "hands_on_own_crotch", "against_wall"},
        )
        if "full_body" not in set(keys()):
            out.append("full_body")
    if "mating_press" in set(keys()):
        out = _drop_named(
            out,
            _CROP_SHOTS | {"from_behind", "grinding", "leaning_forward", "leaning_back", "standing", "against_wall", "looking_back"},
        )
        if "on_back" not in set(keys()):
            out.append("on_back")
        if "legs_up" not in set(keys()):
            out.append("legs_up")
        if "full_body" not in set(keys()):
            out.append("full_body")
    ks = set(keys())
    if (ks & {"cowgirl_position", "reverse_cowgirl_position"}) or {"leaning_forward", "leaning_back"} <= ks:
        leans = [t for t in out if norm_tag(t) in _LEANS]
        if len(leans) > 1:
            prefer = norm_tag(leans[0])
            if "hands_on_own_thighs" in ks and "hands_on_another's_chest" not in ks:
                prefer = "leaning_back"
            elif "hands_on_another's_chest" in ks and "hands_on_own_thighs" not in ks:
                prefer = "leaning_forward"
            out = [t for t in out if norm_tag(t) not in _LEANS or norm_tag(t) == prefer]
        ks = set(keys())
        if len([t for t in out if norm_tag(t) in _CHEST_HANDS]) > 1:
            keep_hand = "hands_on_own_thighs" if "leaning_back" in ks else "hands_on_another's_chest"
            out = [t for t in out if norm_tag(t) not in _CHEST_HANDS or norm_tag(t) == keep_hand]
    ks = set(keys())
    front_owned = (not rear) and "69" not in ks and bool(
        (ks & _FRONT_GIVING)
        or (ks & {"cunnilingus", "missionary", "mating_press", "cowgirl_position", "reverse_cowgirl_position"})
    )
    if front_owned and "looking_at_viewer" in ks and "looking_back" in ks:
        out = _drop_named(out, {"looking_back", "from_behind"})
    if front_owned and (ks & _FRONT_GIVING):
        out = _drop_named(out, {"from_behind", "looking_back"})
    live = set(keys()) & (
        _FRONT_GIVING
        | {
            "vaginal", "anal", "sex", "clothed_sex", "mating_press", "cowgirl_position",
            "reverse_cowgirl_position", "missionary", "cunnilingus", "69",
        }
    )
    if live:
        out = [t for t in out if not norm_tag(t).startswith("after_")]
    if "reverse_cowgirl_position" in set(keys()):
        out = _drop_named(out, {"cum_on_breasts"})
    if set(keys()) & {"large_penis", "veiny_penis", "huge_penis"}:
        out = _drop_named(out, {"penis"})
    return apply_nsfw_act_contract(out)


def stage_the_shot(tags: list[str]) -> list[str]:
    """One readable photograph.

    The last sessions kept a front act on a side or rear camera, a second
    hand pose, a public room, and a garment that covers the act.
    """
    out = list(tags or [])

    def has(rx: re.Pattern) -> bool:
        return any(rx.search(norm_tag(t)) for t in out)

    def has_tag(name: str) -> bool:
        return any(norm_tag(t) == name for t in out)

    front = has(_FRONT_ACT_RE)
    rear = has(_REAR_BODY_RE)
    partner = (
        (has_tag("1girl") or has_tag("2girls")) and (has_tag("1boy") or has_tag("2boys"))
    ) or has_tag("couple")
    solo = (has_tag("solo") or has_tag("1girl") or has_tag("1boy")) and not partner
    indoors = has_tag("indoors") or has(_PRIVATE_ROOM_RE)
    outdoors = has_tag("outdoors")

    if front and solo and not has_tag("exhibitionism") and not current_costume_role() and has(_PUBLIC_ROOM_RE):
        out = [
            t
            for t in out
            if not _PUBLIC_ROOM_RE.match(norm_tag(t))
            and not _PUBLIC_PROP_RE.match(norm_tag(t))
            and not _ROOM_LEFTOVER_RE.match(norm_tag(t))
        ]
        if (
            not any(_PRIVATE_ROOM_RE.match(norm_tag(t)) for t in out)
            and not _has_place_token(out)
            and not _open_place_left(out)
        ):
            room, bed_ok = _next_private_room()
            out = [t for t in out if norm_tag(t) != "outdoors"]
            out.append("indoors")
            out.append(room)
            if bed_ok and not any(
                re.match(r"^(standing|walking|running|against_wall)$", norm_tag(t)) for t in out
            ):
                if any(re.match(r"^(on_back|lying|reclining|sitting|squatting)$", norm_tag(t)) for t in out):
                    out.append("on_bed")
        indoors = True

    if indoors and not outdoors:
        out = [t for t in out if norm_tag(t) != "wind"]
        if not any(norm_tag(t) in ("window", "window_light") for t in out):
            out = [t for t in out if norm_tag(t) not in ("full_moon", "moonlight")]

    if has_tag("come_hither"):
        out = [
            t
            for t in out
            if norm_tag(t) not in ("looking_away", "looking_back", "looking_down", "looking_to_the_side")
        ]
        if not any(norm_tag(t) == "looking_at_viewer" for t in out):
            out.append("looking_at_viewer")

    if front and not rear:
        # A side, top, or foreshortened camera twists the abdomen and slides the navel.
        out = [
            t
            for t in out
            if norm_tag(t)
            not in (
                "from_side",
                "profile",
                "from_behind",
                "from_above",
                "from_below",
                "three-quarter_view",
                "dutch_angle",
                "high_angle",
                "low_angle",
            )
        ]
        if any(norm_tag(t) == "looking_back" for t in out):
            out = [t for t in out if norm_tag(t) != "looking_back"]
    out = _settle_looking_back(out)
    if (
        any(norm_tag(t) == "looking_back" for t in out)
        and not rear
        and not has_tag("from_behind")
        and not has_tag("from_side")
        and not has_tag("over-the-shoulder_shot")
    ):
        out.append("from_behind")
        out = [t for t in out if norm_tag(t) not in ("profile", "straight-on")]

    if any(_LEG_POSE_RE.match(norm_tag(t)) for t in out):
        if any(_CROP_FRAME_RE.match(norm_tag(t)) for t in out):
            out = [t for t in out if not _CROP_FRAME_RE.match(norm_tag(t))]
            if not any(norm_tag(t) == "full_body" for t in out):
                out.append("full_body")

    if front or any(re.search(r"nipple_tweak|nipple_stimulation|presenting_", norm_tag(t)) for t in out):
        out = [
            t
            for t in out
            if norm_tag(t)
            not in (
                "hand_on_own_shoulder",
                "hand_on_own_hip",
                "hands_on_hips",
                "breast_grab",
                "grabbing_own_breast",
                "grabbing_own_breasts",
            )
        ]
        if re.search(
            r"spreading_own|fingering|masturb|using_vibrator|presenting_",
            " ".join(norm_tag(t) for t in out),
        ):
            out = [t for t in out if not re.match(r"^nipple_(tweak|stimulation)$", norm_tag(t))]

    if any(norm_tag(t) == "breasts_out" for t in out):
        out = [
            t
            for t in out
            if not (re.search(r"(?:^|_)bra$", norm_tag(t)) and "lift" not in norm_tag(t))
        ]

    open_crotch = any(
        re.search(r"no_panties|bottomless|spreading_own|spread_pussy|presenting_pussy", norm_tag(t)) for t in out
    )
    if open_crotch:
        out = [t for t in out if "hakama" not in norm_tag(t)]
        kept_down = any(re.search(r"pants_down|shorts_aside|skirt_lift|dress_lift", norm_tag(t)) for t in out)
        out = [
            t
            for t in out
            if not (
                re.search(r"(?:^|_)pants$|^pants$|cargo_pants", norm_tag(t))
                and "down" not in norm_tag(t)
                and "aside" not in norm_tag(t)
                and not kept_down
            )
        ]
        if any(re.search(r"(?:^|_)skirt$|_skirt$", norm_tag(t)) for t in out) and not any(
            norm_tag(t) in ("skirt_lift", "completely_nude", "nude") for t in out
        ):
            out.append("skirt_lift")
        if any(re.search(r"(?:^|_)dress$|_dress$", norm_tag(t)) for t in out) and not any(
            norm_tag(t) in ("dress_lift", "completely_nude", "nude") for t in out
        ):
            out.append("dress_lift")

    swim = [
        t
        for t in out
        if re.search(r"bikini|swimsuit|tankini|monokini", norm_tag(t))
        and "aside" not in norm_tag(t)
        and "lift" not in norm_tag(t)
        and not re.search(r"_(top|bottom|strap|straps)$", norm_tag(t))
    ]
    if len(swim) > 1:
        keep = swim[0]
        out = [t for t in out if t not in swim or t is keep]

    lights = [t for t in out if _LIGHT_RE.match(norm_tag(t))]
    if len(lights) > 2:
        drop = set(id(t) for t in lights[2:])
        out = [t for t in out if id(t) not in drop]

    # `navel` tells Illustrious to stamp a belly button as a landmark. On a
    # cropped or twisted torso it lands between the breasts or on the hip.
    out = [t for t in out if norm_tag(t) not in ("navel", "navel_focus")]
    if front:
        out = [t for t in out if norm_tag(t) != "navel_cutout"]
    if any(norm_tag(t) == "clothes" for t in out) and any(
        re.search(
            r"completely_nude|^nude$|topless|bottomless|breasts_out|pussy|bikini|swimsuit|dress|skirt|shirt",
            norm_tag(t),
        )
        for t in out
    ):
        out = [t for t in out if norm_tag(t) != "clothes"]
    if (
        any(norm_tag(t) == "spread_legs" for t in out)
        and any(re.match(r"^(standing|against_wall|walking|contrapposto)$", norm_tag(t)) for t in out)
        and not any(
            re.match(r"^(on_back|lying|sitting|reclining|wariza|seiza|yokozuwari)$", norm_tag(t)) for t in out
        )
    ):
        out = [t for t in out if norm_tag(t) != "spread_legs"]
    # A waist crop cannot hold the chest and the crotch. The abdomen collapses
    # and the navel has nowhere true to sit. Riding faces the viewer the same way.
    torso_crop = front or any(re.match(r"^(riding_dildo|dildo_riding)$", norm_tag(t)) for t in out)
    if torso_crop and not rear:
        out = [
            t
            for t in out
            if norm_tag(t)
            not in ("from_above", "from_below", "three-quarter_view", "dutch_angle", "high_angle", "low_angle")
        ]
    if torso_crop and any(_CROP_FRAME_RE.match(norm_tag(t)) for t in out):
        out = [t for t in out if not _CROP_FRAME_RE.match(norm_tag(t))]
        if not any(norm_tag(t) == "full_body" for t in out):
            out.append("full_body")
    if any(norm_tag(t) in ("completely_nude", "nude") for t in out):
        out = [t for t in out if norm_tag(t) not in ("breasts_out", "one_breast_out")]

    return commit_scene(out)


# Costume pieces that lore often dumps into "signature" / identity.
# They paint canon colors (Raven purple hood, Velma orange sweater) even when
# the user turned default outfit off and rolled other clothes.
COSTUME_SIGNATURE_RE = re.compile(
    r"^(hood|cloak|cape|capelet|leotard|bodysuit|catsuit|plugsuit|unitard|zero_suit|"
    r"witch_hat|beret|armor|gauntlets?|detached_sleeves|spandex|skin_tight|shiny_clothes|"
    r"shark_hood|visor|tabard|sash|obi|choker|silk|satin|wool|metal)$"
    r"|_cape$|_cloak$|_hood$|_armor$|_leotard$|_bodysuit$|plugsuit"
)
HAIR_COLOR_NAMES = {
    "black",
    "blonde",
    "brown",
    "blue",
    "pink",
    "white",
    "grey",
    "gray",
    "purple",
    "red",
    "green",
    "orange",
    "aqua",
    "silver",
    "gold",
    "teal",
    "violet",
    "lavender",
    "ginger",
}
_GENERIC_OUTFIT_NEG = {
    "dress",
    "skirt",
    "shirt",
    "silk",
    "satin",
    "wool",
    "staff",
    "long_hair",
    "hair_ornament",
}
_PLACE_TOKENS = {
    "cafe",
    "living_room",
    "kitchen",
    "hospital",
    "clubroom",
    "gym",
    "library",
    "church",
    "bedroom",
    "bathroom",
    "bathtub",
    "shower",
    "office",
    "classroom",
    "onsen",
    "bathhouse",
    "nightclub",
    "arcade",
    "laboratory",
    "cave",
    "dungeon",
    "train_interior",
    "train_station",
    "festival",
    "forest",
    "beach",
    "rooftop",
    "street",
    "alley",
    "lake",
    "pool",
    "park",
    "castle",
    "balcony",
    "pier",
    "desert",
    "mountain",
    "waterfall",
    "underwater",
    "space_station",
    "spaceship",
    "shopping_mall",
    "hotel",
    "hotel_room",
    "locker_room",
    "stage",
    "kitchen",
    "dining_room",
    "throne_room",
    "city",
    "cityscape",
    "fitting_room",
    "cafeteria",
    "bakery",
    "flower_shop",
    "lecture_hall",
    "wrestling_ring",
    "ballroom",
    "amusement_park",
    "riverbank",
    "veranda",
    "dressing_room",
    "museum",
    "closet",
    "greenhouse",
    "photo_studio",
    "flower_field",
    "cenote",
    "floating_island",
    "studio",
    "meadow",
    "field",
    "ruins",
    "temple",
    "shrine",
    "bar",
    "restaurant",
    "warehouse",
    "cockpit",
    "recording_studio",
}
_ALT_BEATS_COSTUME_RE = re.compile(
    r"bikini|swimsuit|tankini|monokini|sweater|hoodie|jeans|shorts|t-shirt|tied_shirt|overalls|denim|"
    r"yukata|kimono|china_dress|tank_top|crop_top|loincloth|kigurumi|naked_sweater|naked_tabard|"
    r"lingerie|babydoll|negligee|naked_towel"
)
REAL_GARMENT_RE = re.compile(
    r"dress|skirt|shirt|blouse|bikini|swimsuit|tankini|monokini|swim_trunks|swimming_trunks|speedo|"
    r"swim_briefs|rash_guard|wetsuit|coat|jacket|sweater|hoodie|pants|jeans|"
    r"shorts|leotard|kimono|yukata|uniform|robe|towel|lingerie|\bbra\b|bodysuit|vest|"
    r"serafuku|china_dress|qipao|maid|cheerleader|jersey|raincoat|hakama|apron|"
    r"cardigan|camisole|tank_top|crop_top|t-shirt|suit|armor|cloak|cape|loincloth|kigurumi|tabard|"
    r"pajamas|nightgown|sleepwear|"
    r"hanfu|haori|shihakusho|tunic|overalls|gakuran|cassock|dougi|(?:^|_)gi$|magical_girl|costume|_outfit$|"
    r"turtleneck|gothic_lolita|blazer|breastplate|(?:japanese|chinese|korean|egyptian|tactical|biker|traditional|arabian)_clothes"
)
_IDENTITY_KEEP = {
    "glasses",
    "sunglasses",
    "forehead_jewel",
    "headphones",
    "horns",
    "wings",
    "halo",
    "freckles",
}


def is_costume_signature(tag: str) -> bool:
    return bool(COSTUME_SIGNATURE_RE.search(norm_tag(tag)))


def is_real_garment(tag: str) -> bool:
    k = norm_tag(tag)
    if k in {"bare_shoulders", "bare_legs", "barefoot", "navel", "collarbone", "hood"}:
        return False
    return bool(REAL_GARMENT_RE.search(k))


def costume_block_negatives(char, kept_tags: list[str] | None = None) -> list[str]:
    """When canon outfit is off, ban default garments + hair-color copies (purple_cloak)."""
    if not char:
        return []
    have = {norm_tag(t) for t in (kept_tags or [])}
    extra: list[str] = []
    color = ""
    hc = norm_tag(char.get("hair_color") or "")
    if hc.endswith("_hair"):
        color = hc[: -len("_hair")]
    pool = list(split_tags(char.get("default_outfit") or ""))
    pool += [s for s in (char.get("signature") or []) if is_costume_signature(s)]
    for t in pool:
        k = norm_tag(t)
        if not k or k in have or k in _IDENTITY_KEEP:
            continue
        if not (is_costume_signature(k) or is_real_garment(k)):
            continue
        if k in _GENERIC_OUTFIT_NEG:
            continue
        extra.append(k)
        if color and color in HAIR_COLOR_NAMES:
            extra.append(f"{color}_{k}")
    return extra


SPOKEN_FX_RE = re.compile(
    r"^(spoken_|speech_bubble|thought_bubble|talking|dialogue|sound_effects)"
)


def is_spoken_fx(tag: str) -> bool:
    return bool(SPOKEN_FX_RE.search(norm_tag(tag)))


def strip_spoken_fx(tags: list[str]) -> list[str]:
    """Drop comic speech overlays (spoken_heart, speech_bubble, talking…)."""
    return [t for t in (tags or []) if not is_spoken_fx(t)]


_DRESS_FABRIC_KEEP = {"silk", "satin", "wool", "knit"}
_DRESS_FABRIC_RE = re.compile(r"dress|gown|qipao|sundress|pinafore")


def dress_fabric_keep(tag: str, tags: list[str]) -> bool:
    """Silk on a sundress is the dress, not leftover canon."""
    if norm_tag(tag) not in _DRESS_FABRIC_KEEP:
        return False
    return any(_DRESS_FABRIC_RE.search(norm_tag(t)) for t in (tags or []))


def strip_canon_costume_clash(tags: list[str]) -> list[str]:
    """Drop leftover canon hood/cloak/silk when a modern/swim/east outfit is on.

    Do not drop cape just because purple_dress is also in the canon set.
    Bare metal is an armor texture. On a bikini, shirt, or coat it paints the
    skin like plate. Keep it when an armor piece is actually worn.
    """
    out = list(tags or [])
    if any(_ALT_BEATS_COSTUME_RE.search(norm_tag(t)) for t in out):
        out = [t for t in out if keep_role_tag(t) or dress_fabric_keep(t, out) or norm_tag(t) in _OWN_CLOTHES or not is_costume_signature(t)]
    armor_piece = re.compile(r"^(armor|plate_armor|knight_armor)$|_armor$")
    if any(armor_piece.search(norm_tag(t)) for t in out):
        return out
    leak = re.compile(r"^(metal|shiny_clothes|gauntlets|gauntlet)$")
    clothed = any(
        is_real_garment(t) and not leak.search(norm_tag(t)) and not armor_piece.search(norm_tag(t))
        for t in out
    )
    if not clothed:
        return out
    return [t for t in out if keep_role_tag(t) or not leak.search(norm_tag(t))]


def keep_first_place(tags: list[str]) -> list[str]:
    """One location. Stacked leftover scenes (cafe+kitchen, festival+hospital) keep the first."""
    keep = None
    out: list[str] = []
    for t in tags or []:
        k = norm_tag(t)
        if k in _PLACE_TOKENS:
            if keep is None:
                keep = k
                out.append(t)
            continue
        out.append(t)
    return out


_CURRENT_OUTFIT_SCOPE = ""
_HARD_OUTFIT_SCOPES = {"swimwear", "lingerie", "leisure", "nude"}
_SWIM_KEEP_RE = re.compile(
    r"bikini|swimsuit|micro_bikini|string_bikini|swim_trunks|speedo|board_shorts|"
    r"slingshot|rash_guard|sarong|one-piece|school_swimsuit|competition_swimsuit|wetsuit|"
    r"tankini|monokini|highleg_bikini|sport_bikini|frilled_bikini|halterneck_bikini|bandeau_bikini|"
    r"o-ring|strapless_bikini|sailor_bikini|bikini_skirt|bikini_shorts|off-shoulder_bikini|"
    r"gingham_bikini|checkered_bikini|two-tone_bikini|bow_bikini|front-tie_bikini|"
    r"maid_bikini|leaf_bikini|shell_bikini|old-fashioned_swimsuit|"
    r"triangle_bikini|high-neck|keyhole|plunging|g-string|t-back|impossible_clothes"
)
_LINGERIE_KEEP_RE = re.compile(
    r"lingerie|babydoll|negligee|chemise|^teddy$|(?<!sports)_bra$|^bra$|"
    r"panties|thong|garter|stockings|bustier|corset|underwear_only|see-through_lingerie|"
    r"bralette|bodysuit|strapless_bra|push-up_bra|highleg_panties|"
    r"shelf_bra|longline_bra|bunny_leotard|peignoir|underbust_corset|"
    r"balconette|bodystocking|g-string|cupless|pearl_thong|boyshorts|thighhighs|sports_bra"
)
_LEISURE_KEEP_RE = re.compile(
    r"tank_top|camisole|oversized_shirt|pajamas|pajama|sleepwear|nightshirt|nightgown|"
    r"short_shorts|sweatpants|hoodie|off_shoulder|loungewear|slippers|slip|tube_top|"
    r"boyshorts|crop_top|undershirt|slip_dress|frilled_camisole|robe|pajama|"
    r"sweater|shorts|cardigan|thermal|kigurumi|onesie|tap_pants|bloomers|"
    r"french_knickers|bike_shorts|striped_panties|polka_dot_panties|wide_pants|"
    r"sleep_shorts|pajama_pants"
)


def set_outfit_scope(scope: str = "") -> None:
    """Pick-time outfit scope so flatten/place filters do not fight AutoGen."""
    global _CURRENT_OUTFIT_SCOPE
    s = (scope or "").strip().lower()
    if s in ("", "any", "(random)", "none", "(none)"):
        _CURRENT_OUTFIT_SCOPE = ""
    else:
        _CURRENT_OUTFIT_SCOPE = s


_OWN_CLOTHES: set[str] = set()


def set_own_clothes(tags=()) -> None:
    """The clothes a character is known for, while they wear them: the picture model knows their colours better than we do."""
    global _OWN_CLOTHES
    _OWN_CLOTHES = {norm_tag(t) for t in tags or ()}


def current_outfit_scope() -> str:
    return _CURRENT_OUTFIT_SCOPE


def scoped_outfit_active() -> bool:
    return _CURRENT_OUTFIT_SCOPE in _HARD_OUTFIT_SCOPES


def keep_scoped_tag(tag: str, scope: str | None = None) -> bool:
    """True when this garment belongs to the active hard outfit scope."""
    s = (scope if scope is not None else _CURRENT_OUTFIT_SCOPE) or ""
    s = s.strip().lower()
    if not s or s == "any":
        return False
    k = norm_tag(tag)
    if s == "swimwear":
        return bool(_SWIM_KEEP_RE.search(k))
    if s == "lingerie":
        return bool(_LINGERIE_KEEP_RE.search(k))
    if s == "leisure":
        return bool(_LEISURE_KEEP_RE.search(k))
    if s == "nude":
        return bool(re.match(r"^(nude|completely_nude|partially_nude|topless|bottomless|naked|nipples|pectorals)", k))
    return False


_OUTFIT_FAMILIES = [
    ("swim", re.compile(r"bikini|swimsuit|micro_bikini|string_bikini|tankini|monokini")),
    ("towel", re.compile(r"naked_towel|(?:^|_)towel$")),
    ("lingerie", re.compile(r"lingerie|babydoll|negligee|chemise|^teddy$|(?<!sports)_bra$|^bra$")),
    ("east", re.compile(r"yukata|kimono|furisode|\bobi\b|naked_tabard|^tabard$")),
    ("uniform", re.compile(r"serafuku|school_uniform|_uniform$|^maid$|maid_headdress|hakama|shrine_maiden|^miko$")),
    ("antique", re.compile(r"peplos|toga|laurel_crown|loincloth|breast_curtain")),
    ("onesie", re.compile(r"kigurumi|onesie")),
    ("dress", re.compile(r"dress|china_dress|qipao|evening_gown|sundress|ball_gown|(?:^|_)gown$")),
    ("formal", re.compile(r"(?:^|_)suit$|suit_pants|necktie|blazer|dress_shirt|bowtie")),
    ("sep", re.compile(r"sweater|hoodie|shirt|blouse|jacket|shorts|skirt|pants|overalls|t-shirt|tied_shirt|tank_top|(?:^|_)vest$")),
]


def keep_first_outfit_family(tags: list[str]) -> list[str]:
    """Swim/lingerie beat canon suit in identity — not first-tag-wins."""
    present = [name for name, rx in _OUTFIT_FAMILIES if any(rx.search(norm_tag(t)) for t in (tags or []))]
    if len(present) <= 1:
        return list(tags or [])
    first = present[0]
    keep_rx = dict(_OUTFIT_FAMILIES)[first]
    drop_rx = [rx for name, rx in _OUTFIT_FAMILIES if name != first]
    out = []
    for t in tags or []:
        k = norm_tag(t)
        if any(rx.search(k) for rx in drop_rx) and not keep_rx.search(k):
            continue
        out.append(t)
    if any(norm_tag(t) == "hands_in_pockets" for t in out):
        has_pockets = any(
            re.search(r"pants|jeans|shorts|jacket|hoodie|coat|blazer|(?:^|_)suit$|cardigan", norm_tag(t))
            for t in out
        )
        if not has_pockets:
            out = [t for t in out if norm_tag(t) != "hands_in_pockets"]
    return out


_FABRIC_ORPHAN = {
    "silk", "satin", "wool", "velvet", "sheer", "iridescent", "lace", "linen", "brocade",
    "sequin", "leather", "latex", "crochet", "embroidered", "pleated", "ribbed",
}
_DRESSY_RE = re.compile(
    r"dress|kimono|yukata|robe|gown|peplos|china_dress|cape|coat|evening|silk_|"
    r"overalls|apron|shirt|skirt|sweater|pants|jeans|shorts|bikini|swimsuit|lingerie|"
    r"qipao|uniform|jumpsuit|vest|jacket|hoodie|cardigan|blouse|turtleneck|leotard|bodysuit"
)
# Bare `knit` with no sweater/hoodie is a texture field. That is what
# turned the Velma gens into a blur instead of a person.
_KNITWEAR_RE = re.compile(
    r"sweater|cardigan|turtleneck|hoodie|scarf|beanie|sock|thighhigh|glove|mitten|knitwear"
)
_SWIM_RE = re.compile(r"bikini|swimsuit|micro_bikini|slingshot|oiled_skin|oil_on_body")
_WET_PLACE_RE = re.compile(r"beach|pool|ocean|underwater|onsen|bathhouse|hot_spring|shower|bathtub|\bbath\b")
_INDOOR_PLACE_RE = re.compile(
    r"indoors|cafe|clubroom|library|classroom|office|kitchen|living_room|gym|"
    r"hospital|laboratory|train_interior|bedroom|hallway|church|shopping_mall|"
    r"fitting_room|lecture_hall|cafeteria|bakery|flower_shop|ballroom"
)


def strip_orphan_fabrics(tags: list[str]) -> list[str]:
    """silk/satin/wool need a dress. knit needs a knit garment.

    A lone `knit` has nothing to attach to, so Illustrious paints the
    whole frame as that texture and the person disappears.
    """
    out = list(tags or [])
    blob = " ".join(norm_tag(t) for t in out)
    if not _DRESSY_RE.search(blob):
        out = [t for t in out if norm_tag(t) not in _FABRIC_ORPHAN]
        blob = " ".join(norm_tag(t) for t in out)
    if not _KNITWEAR_RE.search(blob):
        out = [t for t in out if norm_tag(t) != "knit"]
    return out


def strip_offplace_swimwear(tags: list[str]) -> list[str]:
    """No clubroom micro-bikini. Swimwear stays at beach/pool/onsen/bath.

    Swimwear *scope* is an explicit user pick — keep the suit even indoors.
    """
    out = list(tags or [])
    if current_outfit_scope() == "swimwear":
        return out
    blob = " ".join(norm_tag(t) for t in out)
    if _WET_PLACE_RE.search(blob):
        return out
    if not _INDOOR_PLACE_RE.search(blob):
        return out
    return [t for t in out if keep_role_tag(t) or not _SWIM_RE.search(norm_tag(t))]


CUTOUT_OR_SLIT_RE = re.compile(
    r"^(cleavage_cutout|navel_cutout|underboob_cutout|sideboob_cutout|back_cutout|"
    r"side_cutout|stomach_cutout|shoulder_cutout|armpit_cutout|arm_cutout|"
    r"thigh_cutout|leg_cutout|hip_vent|side_slit|thigh_slit|high_slit|skirt_slit|"
    r"window_cutout|heart_cutout)$|_cutout$|_slit$|^hip_vent$"
)
_EAR_TAIL_PAIRS = [
    ("cat_ears", "cat_tail"),
    ("fox_ears", "fox_tail"),
    ("wolf_ears", "wolf_tail"),
    ("dog_ears", "dog_tail"),
    ("rabbit_ears", "rabbit_tail"),
    ("bear_ears", "bear_tail"),
    ("mouse_ears", "mouse_tail"),
    ("raccoon_ears", "raccoon_tail"),
    ("horse_ears", "horse_tail"),
    ("tiger_ears", "tiger_tail"),
]
_SPECIES_EARS = {e for e, _ in _EAR_TAIL_PAIRS}
_SPECIES_TAILS = {t for _, t in _EAR_TAIL_PAIRS}
_NAKED_ONLY_SPECS = [
    (
        "naked_shirt",
        re.compile(r"^(naked_shirt|shirt)$"),
        re.compile(r"crop_top|miniskirt|hoodie|blouse|pants|jeans|skirt|shorts|sweater|dress|jacket|coat|cardigan"),
    ),
    (
        "naked_sweater",
        re.compile(r"^(naked_sweater|sweater)$"),
        re.compile(
            r"crop_top|miniskirt|hoodie|blouse|pants|jeans|skirt|shorts|shirt|dress|jacket|coat|cardigan|t-shirt|camisole|tank_top"
        ),
    ),
    (
        "naked_tabard",
        re.compile(
            r"^(naked_tabard|tabard|pelvic_curtain|breast_curtain|pelvic_curtain_aside|"
            r"pelvic_curtain_lift|breast_curtain_lift)$"
        ),
        re.compile(
            r"crop_top|miniskirt|hoodie|blouse|pants|jeans|skirt|shorts|shirt|dress|jacket|coat|sweater|cardigan|t-shirt"
        ),
    ),
]


def apply_naked_only_attire(tags: list[str]) -> list[str]:
    out = list(tags or [])
    for key, keep, drop in _NAKED_ONLY_SPECS:
        if not any(norm_tag(t) == key for t in out):
            continue
        out = [t for t in out if keep.search(norm_tag(t)) or not drop.search(norm_tag(t))]
    return out


def pair_animal_ears_and_tails(tags: list[str]) -> list[str]:
    out = list(tags or [])
    keys = [norm_tag(t) for t in out]
    if "pointy_ears" in keys or "elf_ears" in keys:
        out = [
            t
            for t in out
            if norm_tag(t) not in _SPECIES_EARS
            and norm_tag(t) != "animal_ears"
            and norm_tag(t) not in _SPECIES_TAILS
        ]
        keys = [norm_tag(t) for t in out]
    if "playboy_bunny" in keys or "bunny_suit" in keys:
        return out
    hit = next((p for p in _EAR_TAIL_PAIRS if p[0] in keys), None)
    if not hit:
        return out
    keep_ear, keep_tail = hit
    out = [
        t
        for t in out
        if not (
            (norm_tag(t) in _SPECIES_EARS and norm_tag(t) != keep_ear)
            or (norm_tag(t) in _SPECIES_TAILS and norm_tag(t) != keep_tail)
        )
    ]
    have = {norm_tag(t) for t in out}
    if keep_tail not in have and "tail" not in have and not any(k.endswith("_tail") for k in have):
        out.append(keep_tail)
    return out


def ensure_lean_support(tags: list[str]) -> list[str]:
    out = list(tags or [])
    if not any(norm_tag(t) == "leaning_on_object" for t in out):
        return out
    support = re.compile(
        r"^(against_wall|leaning_on_rail|desk|table|tree|chair|counter|window|door|"
        r"column|pillar|fence|railing|bookshelf|office_chair)$"
    )
    if any(support.search(norm_tag(t)) for t in out):
        return out
    outdoor_nature = any(
        re.match(r"^(outdoors|forest|park|garden|woods|riverbank)$", norm_tag(t)) for t in out
    )
    out.append("tree" if outdoor_nature else "desk")
    return out


def xor_imminent_vs_in_progress(tags: list[str]) -> list[str]:
    """Imminent vs in-progress: never both. Pack pairs imminent_penetration + orifice."""
    out = list(tags or [])

    def has_re(rx: re.Pattern) -> bool:
        return any(rx.search(norm_tag(t)) for t in out)

    def drop_re(rx: re.Pattern) -> None:
        nonlocal out
        out = [t for t in out if not rx.search(norm_tag(t))]

    if has_re(
        re.compile(
            r"^(vaginal|anal|sex|clothed_sex|double_penetration|fellatio|deepthroat|irrumatio|facesitting)$"
        )
    ):
        drop_re(re.compile(r"^imminent_(anal|vaginal|penetration|fellatio|facesitting)$"))

    orifice = [norm_tag(t) for t in out if norm_tag(t) in ("imminent_anal", "imminent_vaginal")]
    if len(orifice) > 1:
        keep = orifice[0]
        out = [
            t
            for t in out
            if norm_tag(t) not in ("imminent_anal", "imminent_vaginal") or norm_tag(t) == keep
        ]

    def idx(rx: re.Pattern) -> int:
        for i, t in enumerate(out):
            if rx.search(norm_tag(t)):
                return i
        return -1

    hits = [
        ("oral", idx(re.compile(r"^imminent_fellatio$"))),
        ("gen", idx(re.compile(r"^(imminent_anal|imminent_vaginal|imminent_penetration)$"))),
        ("face", idx(re.compile(r"^imminent_facesitting$"))),
    ]
    hits = [h for h in hits if h[1] >= 0]
    if len(hits) > 1:
        hits.sort(key=lambda h: h[1])
        win = hits[0][0]
        if win != "oral":
            drop_re(re.compile(r"^imminent_fellatio$"))
        if win != "gen":
            drop_re(re.compile(r"^(imminent_anal|imminent_vaginal|imminent_penetration)$"))
        if win != "face":
            drop_re(re.compile(r"^imminent_facesitting$"))
    return out


def strip_scene_leftovers(tags: list[str]) -> list[str]:
    """Indoor rooms drop outdoor leftovers; one towel; coat doesn't block crotch acts."""
    out = list(tags or [])

    def blob() -> str:
        return " ".join(norm_tag(t) for t in out)

    indoor_room = bool(
        re.search(
            r"bedroom|hotel_room|onsen|bathhouse|classroom|library|office|kitchen|living_room|"
            r"locker_room|train_interior|cave|dungeon|throne_room|arcade|bathroom|bathtub|"
            r"shower|fitting_room|hospital|gym|cafe|church|nightclub|clubroom|laboratory",
            blob(),
        )
    )
    if indoor_room:
        out = [
            t
            for t in out
            if not re.match(
                r"^(path|city|skyscraper|horizon|scenery|nature|landscape|autumn_leaves|"
                r"fallen_leaves|cherry_blossoms|magic_circle|cables|holographic|crystal|"
                r"paint_splatter|chalkboard)$",
                norm_tag(t),
            )
        ]
        if not re.search(r"arcade|nightclub|cyberpunk|spaceship|space_station|cockpit", blob()):
            out = [t for t in out if not re.match(r"^(neon_lights|neon)$", norm_tag(t))]
    b = blob()
    if re.search(r"\bbedroom\b|hotel_room", b):
        out = [
            t
            for t in out
            if not (
                re.match(r"^(statue|hall|gate|handrail|cream)$", norm_tag(t))
                or (norm_tag(t) == "weights" and not re.search(r"\bgym\b", b))
                or (norm_tag(t) == "fireworks" and not re.search(r"festival", b))
                or (norm_tag(t) == "sci-fi" and not re.search(r"laboratory|spaceship|space_station", b))
                or (norm_tag(t) == "disco_lights" and not re.search(r"nightclub|arcade", b))
                or (
                    re.match(r"^(veil|bouquet)$", norm_tag(t))
                    and not re.search(r"wedding|bride|church|chapel", b)
                )
            )
        ]
    if re.search(r"\bdungeon\b", blob()):
        out = [t for t in out if not re.match(r"^(leaf|flower|window_light)$", norm_tag(t))]
    if re.search(r"\bbeach\b|\bocean\b|\blake\b", blob()) and not re.search(r"\bpool\b", blob()):
        out = [t for t in out if norm_tag(t) != "against_wall"]
    if re.search(r"onsen|bathhouse|hot_spring", blob()):
        out = [
            t
            for t in out
            if not re.match(r"^(desk|chalkboard|blackboard)$", norm_tag(t))
            and "serafuku" not in norm_tag(t)
        ]
    if re.search(r"\bbedroom\b", blob()) and "locker_room" not in blob():
        out = [t for t in out if not re.match(r"^(lockers|locker)$", norm_tag(t))]

    towels = [t for t in out if re.search(r"^(naked_towel|towel)$|_towel$", norm_tag(t))]
    if len(towels) > 1:
        keep = next((t for t in towels if "naked_towel" in norm_tag(t)), towels[0])
        keep_k = norm_tag(keep)
        out = [
            t
            for t in out
            if not re.search(r"^(naked_towel|towel)$|_towel$", norm_tag(t)) or norm_tag(t) == keep_k
        ]

    if any(re.match(r"^(fair_skin|pale_skin)$", norm_tag(t)) for t in out) and any(
        re.match(r"^(tan|tanned)$", norm_tag(t)) for t in out
    ):
        out = [t for t in out if not re.match(r"^(tan|tanned)$", norm_tag(t))]

    crotch_hard = any(
        re.search(
            r"spreading_own|masturb|fingering|riding_dildo|using_vibrator|object_insertion|presenting_pussy",
            norm_tag(t),
        )
        for t in out
    )
    if crotch_hard:
        has_open = any(
            re.search(
                r"open_clothes|clothes_lift|shirt_lift|breasts_out|completely_nude|^nude$",
                norm_tag(t),
            )
            for t in out
        )
        if not has_open:
            out = [
                t
                for t in out
                if norm_tag(t) == "lab_coat"
                or (
                    not re.match(r"^(coat|trench_coat|long_coat|duffel_coat|peacoat|fur_coat)$", norm_tag(t))
                    and not re.search(r"_coat$", norm_tag(t))
                )
            ]
        has_pants = any(
            (
                re.match(r"^(jeans|pants|trousers|leggings|cargo_pants|track_pants)$", norm_tag(t))
                or re.search(r"_pants$", norm_tag(t))
            )
            and not re.search(r"_down$", norm_tag(t))
            for t in out
        )
        if not has_pants:
            out = [t for t in out if norm_tag(t) != "pants_down"]
        out = [
            t
            for t in out
            if not re.match(r"^(pantyhose|tights|opaque_tights)$", norm_tag(t))
            and not re.search(r"_pantyhose$", norm_tag(t))
        ]
        out = [
            t
            for t in out
            if not re.match(
                r"^(hands_on_own_crotch|hand_on_own_crotch|hand_between_legs)$",
                norm_tag(t),
            )
        ]

    if (
        any(norm_tag(t) == "flashing" for t in out)
        and any(COVERING_TOP_RE.search(norm_tag(t)) for t in out)
        and not any(
            re.search(
                r"breasts_out|one_breast_out|shirt_lift|open_clothes|open_shirt|topless|completely_nude|^nude$",
                norm_tag(t),
            )
            for t in out
        )
    ):
        out.append("open_clothes")
        out.append("breasts_out")
    return strip_bg_interaction_scale(out)


def strip_bg_interaction_scale(tags: list[str]) -> list[str]:
    """Background objects must not collide with the body; sharp+blur melts scale."""
    out = list(tags or [])
    crotch_hard = any(
        re.search(
            r"spreading_own|masturb|fingering|riding_dildo|using_vibrator|object_insertion|presenting_pussy",
            norm_tag(t),
        )
        for t in out
    )
    char_crop = any(
        re.match(
            r"^(cowboy_shot|medium_shot|upper_body|portrait|close-up|close_up)$",
            norm_tag(t),
        )
        for t in out
    )
    full_wide = any(re.match(r"^(full_body|wide_shot)$", norm_tag(t)) for t in out)
    has_blurry = any(re.match(r"^(blurry_background|bokeh)$", norm_tag(t)) for t in out)
    has_detailed = any(
        re.match(r"^(detailed_background|beautiful_detailed_background)$", norm_tag(t)) for t in out
    )
    if has_blurry and has_detailed:
        if full_wide and not char_crop and not crotch_hard:
            out = [t for t in out if norm_tag(t) != "blurry_background"]
        else:
            out = [
                t
                for t in out
                if not re.match(
                    r"^(detailed_background|beautiful_detailed_background)$",
                    norm_tag(t),
                )
            ]
    if char_crop or crotch_hard:
        out = [t for t in out if not re.match(r"^(scenery|layered_depth|skyline)$", norm_tag(t))]
        if crotch_hard:
            out = [
                t
                for t in out
                if not re.match(
                    r"^(detailed_background|beautiful_detailed_background|clouds)$",
                    norm_tag(t),
                )
            ]

    if any(norm_tag(t) == "against_wall" for t in out):
        out = [
            t
            for t in out
            if not re.match(r"^(pillow|blanket|bed_sheet|nightstand|cushion|on_bed)$", norm_tag(t))
        ]
    if any(norm_tag(t) == "standing" for t in out) and not any(
        re.match(r"^(on_bed|lying|on_back|sitting|reclining)$", norm_tag(t)) for t in out
    ):
        out = [
            t
            for t in out
            if not re.match(r"^(pillow|blanket|bed_sheet|cushion)$", norm_tag(t))
        ]
    if crotch_hard:
        out = [
            t
            for t in out
            if not re.match(r"^(nightstand|statue|hall|weights|handrail|gate)$", norm_tag(t))
        ]

    blob = " ".join(norm_tag(t) for t in out)
    if (
        re.search(r"\bbedroom\b|hotel_room", blob)
        and any(
            re.match(r"^(sitting|straddling|riding_dildo|dildo_riding)$", norm_tag(t)) for t in out
        )
        and not any(
            re.match(r"^(standing|against_wall|on_bed|wariza|seiza)$", norm_tag(t)) for t in out
        )
    ):
        out.append("on_bed")

    if char_crop and crotch_hard:
        recumbent = any(re.match(r"^(on_back|lying|legs_up|m_legs)$", norm_tag(t)) for t in out)
        out = [t for t in out if not re.match(r"^(low_angle|from_below)$", norm_tag(t))]
        if (
            any(
                re.match(r"^(riding_dildo|dildo_riding|straddling|sitting)$", norm_tag(t))
                for t in out
            )
            and not recumbent
        ):
            out = [t for t in out if norm_tag(t) != "high_angle"]
    if crotch_hard:
        out = [t for t in out if norm_tag(t) != "over-the-shoulder_shot"]
    if any(norm_tag(t) == "over-the-shoulder_shot" for t in out):
        out = [
            t
            for t in out
            if not re.match(r"^(from_above|from_below|high_angle|low_angle)$", norm_tag(t))
        ]
    if crotch_hard or any(
        re.match(r"^(on_back|lying|on_bed|riding_dildo|dildo_riding)$", norm_tag(t)) for t in out
    ):
        out = [t for t in out if norm_tag(t) != "dutch_angle"]
    if any(re.match(r"^(high_angle|from_above)$", norm_tag(t)) for t in out) and not any(
        norm_tag(t) == "looking_at_viewer" for t in out
    ):
        out = [t for t in out if norm_tag(t) != "looking_up"]

    # Solid black / fuzzy white: "dark" + black void, or white/blur/god-ray stacks
    has_person = any(re.match(r"^(1girl|1boy|solo|2girls|2boys)$", norm_tag(t)) for t in out)
    black_bg = any(norm_tag(t) == "black_background" for t in out)
    white_bg = any(norm_tag(t) == "white_background" for t in out)
    if has_person:
        out = [t for t in out if norm_tag(t) != "dark"]
    if black_bg:
        out = [
            t
            for t in out
            if not re.match(r"^(dark|blurry_background|bokeh|fog|mist|overexposed)$", norm_tag(t))
        ]
        if not any(
            re.match(r"^(rim_lighting|backlighting|spotlight|studio_lighting)$", norm_tag(t)) for t in out
        ):
            out.append("rim_lighting")
    if white_bg:
        out = [
            t
            for t in out
            if not re.match(r"^(blurry_background|bokeh|fog|mist|overexposed|hazy)$", norm_tag(t))
        ]
        if not any(re.match(r"^(studio_lighting|soft_lighting)$", norm_tag(t)) for t in out):
            out.append("studio_lighting")
    shafts = [t for t in out if re.match(r"^(god_rays|light_rays|sunbeam|dappled_sunlight)$", norm_tag(t))]
    if len(shafts) > 1:
        # A park or forest lists both shafts. Dappled is the canopy; god rays are the extra beam.
        canopy = next((t for t in shafts if norm_tag(t) == "dappled_sunlight"), None)
        keep = "dappled_sunlight" if canopy is not None else norm_tag(shafts[0])
        out = [
            t
            for t in out
            if not re.match(r"^(god_rays|light_rays|sunbeam|dappled_sunlight)$", norm_tag(t))
            or norm_tag(t) == keep
        ]
    if any(norm_tag(t) == "sunlight" for t in out) and any(
        re.match(r"^(god_rays|light_rays|sunbeam|dappled_sunlight)$", norm_tag(t)) for t in out
    ):
        out = [
            t
            for t in out
            if not re.match(r"^(god_rays|light_rays|sunbeam|dappled_sunlight)$", norm_tag(t))
        ]

    # Foggy/unclear: never stack blur + bokeh + DoF + volumetric on a character.
    bath_steam = bool(
        re.search(r"onsen|bathhouse|hot_spring|bathtub|bathroom|shower", " ".join(norm_tag(t) for t in out))
    )
    if has_person:
        out = [
            t
            for t in out
            if not re.match(
                r"^(blurry_background|bokeh|soft_focus|hazy|fog|mist|atmospheric|"
                r"layered_depth|volumetric_lighting|depth_of_field|shallow_depth|"
                r"lens_flare|bloom)$",
                norm_tag(t),
            )
            and (bath_steam or not re.match(r"^(steam|condensation)$", norm_tag(t)))
        ]
    return out


CLOTHES_COLOR_POOL = [
    "black",
    "white",
    "red",
    "blue",
    "green",
    "yellow",
    "brown",
    "grey",
    "navy",
    "beige",
    "pink",
    "gold",
    "silver",
]
COLOR_PREFIX_RE = re.compile(
    r"^(hot_pink|pastel_pink|light_blue|dark_blue|light_green|"
    r"black|white|red|blue|green|yellow|brown|grey|gray|navy|beige|pink|orange|gold|silver|"
    r"purple|violet|lavender|magenta|teal|aqua|cyan|maroon|olive|cream)_"
)
COVERING_TOP_RE = re.compile(r"sweater|hoodie|jacket|coat|turtleneck|cardigan|raincoat|blazer")
COLORABLE_ITEM_RE = re.compile(
    r"dress|skirt|shirt|blouse|bikini|swimsuit|coat|jacket|sweater|hoodie|pants|shorts|"
    r"leotard|kimono|yukata|robe|towel|lingerie|\bbra\b|bodysuit|vest|serafuku|"
    r"camisole|tank_top|crop_top|t-shirt|apron|cardigan|sandals|flip-flops|boots|"
    r"sneakers|heels|pumps|loafers|slippers|footwear"
)
_PALETTE_ALIASES = {
    "purple": ("violet", "lavender", "magenta"),
    "violet": ("purple", "lavender"),
    "orange": ("yellow", "gold", "ginger", "red", "maroon"),
    "yellow": ("orange", "gold"),
    "ginger": ("orange", "yellow"),
    "gold": ("yellow", "orange"),
    "blue": ("navy", "teal"),
    "red": ("maroon", "orange"),
}


def character_palette_colors(char=None, tags: list[str] | None = None) -> set[str]:
    """Hair / eye / canon-outfit colors that models paint onto every garment."""
    colors: set[str] = set()
    if char:
        for key in ("hair_color", "eyes"):
            v = norm_tag(char.get(key) or "")
            for suf in ("_hair", "_eyes"):
                if v.endswith(suf):
                    c = v[: -len(suf)]
                    if c in HAIR_COLOR_NAMES:
                        colors.add(c)
        for t in split_tags(char.get("default_outfit") or ""):
            m = COLOR_PREFIX_RE.match(norm_tag(t))
            if m:
                colors.add(m.group(1))
    for t in tags or []:
        k = norm_tag(t)
        if k.endswith("_hair") and "pubic" not in k:
            c = k[: -len("_hair")]
            if c in HAIR_COLOR_NAMES:
                colors.add(c)
        elif k.endswith("_eyes"):
            c = k[: -len("_eyes")]
            if c in HAIR_COLOR_NAMES:
                colors.add(c)
    extra: set[str] = set()
    for c in list(colors):
        extra.update(_PALETTE_ALIASES.get(c, ()))
    colors.update(extra)
    colors.discard("")
    return colors


def palette_clothes_negatives(char=None, tags: list[str] | None = None) -> list[str]:
    """Ban hair-color clothes (purple_bikini, orange_sweater) when canon outfit is off."""
    extra: list[str] = []
    for c in sorted(character_palette_colors(char, tags)):
        extra += [
            f"{c}_clothes",
            f"{c} clothes",
            f"{c}_dress",
            f"{c}_bikini",
            f"{c}_leotard",
            f"{c}_sweater",
            f"{c}_skirt",
            f"{c}_shirt",
        ]
    return extra


_RECENT_RECOLOR: list[str] = []


def _pick_contrast_color(avoid: set[str], seed: str = "") -> str:
    pool = [c for c in CLOTHES_COLOR_POOL if c not in avoid]
    if not pool:
        pool = ["black", "white"]
    fresh = [c for c in pool if c not in _RECENT_RECOLOR[-8:]]
    color = random.choice(fresh or pool)
    _RECENT_RECOLOR.append(color)
    del _RECENT_RECOLOR[:-10]
    return color


_WARDROBE_ACCENTS = ["black", "white", "navy", "grey", "beige", "brown"]


def _wardrobe_accent(hero: str, avoid: set[str], seed: str = "") -> str:
    """Second color for a look. One dye on every garment reads as a catalog flat."""
    pool = [c for c in _WARDROBE_ACCENTS if c != hero and c not in avoid]
    if not pool:
        pool = ["white"] if hero != "white" else ["black"]
    h = sum(ord(ch) for ch in (seed or "x"))
    return pool[h % len(pool)]


def _drop_bare_shoulders_with_sleeves(tags: list[str]) -> list[str]:
    if not any(COVERING_TOP_RE.search(norm_tag(t)) for t in tags):
        return tags
    return [t for t in tags if norm_tag(t) != "bare_shoulders"]


ACCESS_STATE_RE = re.compile(
    r"(?:^|_)aside$|_down$|_lift$|_slip$|_pull$|"
    r"^(unzipped|open_clothes|open_shirt|open_jacket|no_panties|bottomless|"
    r"clothes_lift|clothing_aside|swimsuit_aside|bikini_aside|panties_aside|"
    r"panty_pull|pants_down|shorts_aside|towel_slip|dress_lift|skirt_lift|"
    r"shirt_lift|bra_lift)$"
)
ONE_PIECE_SWIM_RE = re.compile(
    r"one-piece|one_piece_swimsuit|competition_swimsuit|school_swimsuit|highleg_swimsuit|slingshot"
)


def is_access_state(tag: str) -> bool:
    return bool(ACCESS_STATE_RE.search(norm_tag(tag)))


def swim_access_tag(tags: list[str]) -> str:
    """One-piece gets swimsuit_aside; a bikini gets bikini_aside. Never a second color."""
    keys = [norm_tag(t) for t in (tags or [])]
    has_bikini = any("bikini" in k and "aside" not in k for k in keys)
    has_one = any(ONE_PIECE_SWIM_RE.search(k) for k in keys)
    if has_one and not has_bikini:
        return "swimsuit_aside"
    if has_bikini:
        return "bikini_aside"
    if any(re.search(r"swimsuit", k) and "aside" not in k for k in keys):
        return "swimsuit_aside"
    return "no_panties"


def drop_generic_outfit_siblings(tags: list[str]) -> list[str]:
    """Drop bare `bikini`/`swimsuit` sitting next to `navy_school_swimsuit`."""
    keys = [norm_tag(t) for t in (tags or [])]
    has_spec_swim = any(
        "swimsuit" in k and k != "swimsuit" and not is_access_state(k) for k in keys
    )
    has_spec_bikini = any(
        "bikini" in k and k != "bikini" and not is_access_state(k) for k in keys
    )
    has_spec_panties = any(
        "panties" in k and k != "panties" and not is_access_state(k) for k in keys
    )
    out = []
    for t in tags or []:
        k = norm_tag(t)
        if keep_role_tag(t):
            out.append(t)
            continue
        if k == "swimsuit" and has_spec_swim:
            continue
        if k == "bikini" and has_spec_bikini:
            continue
        if k == "panties" and has_spec_panties:
            continue
        out.append(t)
    return out


def _colored_stem_present(keys: list[str], stem: str) -> bool:
    return any(COLOR_PREFIX_RE.match(k) and re.search(rf"(?:^|_){re.escape(stem)}$", k) for k in keys)


def colorize_garments_off_palette(tags: list[str], avoid: set[str], seed: str = "") -> list[str]:
    """Prefix uncolored (or palette-colored) clothes with a contrasting color."""
    if not avoid:
        return list(tags or [])
    tags = drop_generic_outfit_siblings(tags)
    keys = [norm_tag(x) for x in tags]
    existing = []
    for k in keys:
        m = COLOR_PREFIX_RE.match(k)
        if m and COLORABLE_ITEM_RE.search(k) and m.group(1) not in avoid:
            existing.append(m.group(1))
    hero = existing[0] if existing else _pick_contrast_color(avoid, seed)
    accent = _wardrobe_accent(hero, avoid, seed)
    # The first open garment takes the hero color. The rest take one accent,
    # so a jacket, top, and skirt are a look instead of three copies of green.
    used_hero = bool(existing)
    out: list[str] = []
    for t in tags:
        k = norm_tag(t)
        # A recolor (bikini → grey_bikini) leaves the role keep-set and the
        # indoor swim strip then deletes the only garment.
        if keep_role_tag(t):
            out.append(t)
            continue
        if k in {"jeans", "denim_jacket", "denim_skirt", "denim_shorts"} or k in _OWN_CLOTHES:
            out.append(t)
            continue
        if is_access_state(k):
            out.append(t)
            continue
        if re.search(r"towel", k):
            out.append(t)
            continue
        if _place_key(k) or "shirtless" in k:
            out.append(t)
            continue
        # Acts / outfit-states are not garments — /skirt/ was painting white_upskirt,
        # /lingerie/ was painting green_lingerie_only.
        if re.match(r"^(upskirt|pantyshot|nude_cover)$", k) or k.endswith("_only"):
            out.append(t)
            continue
        if not COLORABLE_ITEM_RE.search(k):
            out.append(t)
            continue
        if k in {"lingerie", "bra", "panties"}:
            out.append(t)
            continue
        if COLOR_PREFIX_RE.match(k):
            out.append(t)
            continue
        skip_color = any(
            COLOR_PREFIX_RE.match(norm_tag(x)) and norm_tag(x).endswith("_" + k) for x in tags
        )
        if not skip_color:
            for stem in ("bikini", "swimsuit", "bra", "panties"):
                if (k == stem or k.endswith("_" + stem)) and _colored_stem_present(keys, stem):
                    skip_color = True
                    break
        if skip_color:
            out.append(t)
            continue
        if not used_hero:
            out.append(f"{hero}_{k}")
            used_hero = True
        else:
            out.append(f"{accent}_{k}")
    return uniq(out)


def recolor_clothes_off_palette(tags: list[str], char=None) -> list[str]:
    """When canon costume is gone, stop hair color painting every garment.

    `bikini` + `purple_hair` otherwise becomes a purple bikini (Raven). Skip when
    hood/cloak remain (default outfit on).
    """
    out = list(tags or [])
    if any(is_costume_signature(t) for t in out):
        return _drop_bare_shoulders_with_sleeves(out)
    out = drop_generic_outfit_siblings(out)
    avoid = character_palette_colors(char, out)
    if not avoid:
        return _drop_bare_shoulders_with_sleeves(out)
    seed = ",".join(norm_tag(t) for t in out if not is_real_garment(t) and not COLORABLE_ITEM_RE.search(norm_tag(t)))
    out = colorize_garments_off_palette(out, avoid, seed)
    return _drop_bare_shoulders_with_sleeves(out)


def split_tags(value) -> list[str]:
    if not value:
        return []
    if isinstance(value, (list, tuple)):
        out = []
        for v in value:
            out.extend(split_tags(v))
        return out
    return [s.strip() for s in re.split(r"[,;\n]+", str(value)) if s.strip()]


def normalize_sex_pos_key(k: str) -> str:
    n = norm_tag(k)
    return {
        "doggy": "doggystyle",
        "doggy_style": "doggystyle",
        "cowgirl": "cowgirl_position",
        "reverse_cowgirl": "reverse_cowgirl_position",
        "amazon": "amazon_position",
        "piledriver_(sex)": "piledriver",
    }.get(n, n)


def infer_scene_contract(blob: str, gender: str = "female") -> dict[str, Any]:
    R = load_rules()
    blob = str(blob or "").lower()
    male = gender == "male"
    outdoor = bool(re.search(r"\boutdoors\b", blob))
    indoor = bool(re.search(r"\bindoors\b", blob)) or bool(
        re.search(
            r"bedroom|classroom|office|library|onsen|bathhouse|hotel|hospital|church|gym|"
            r"cafe|clubroom|kitchen|living_room|train_interior|laboratory|bathroom|shower|cave|"
            r"fitting_room|lecture_hall|cafeteria|bakery|flower_shop|ballroom",
            blob,
        )
    )
    defn = None
    for d in R.get("scenePlaces") or []:
        if d.get("requireOut") and not outdoor:
            continue
        if d.get("requireIn") and not indoor and not re.search(r"\bindoors\b", blob):
            continue
        cre = _re(d.get("re"))
        if cre and cre.search(blob):
            defn = d
            break
    empty = {
        "id": "",
        "indoor": indoor and not outdoor,
        "outdoor": outdoor,
        "fashionIds": None,
        "lighting": [],
        "skipWeather": indoor and not outdoor,
        "forbidGarmentRe": None,
        "forbidLightRe": None,
        "forbidActionRe": None,
        "preferBody": None,
        "footwear": "",
        "legwear": "",
        "outfitHintRe": None,
    }
    if not defn:
        return empty
    is_in = True if defn.get("requireIn") else False if defn.get("requireOut") else indoor and not outdoor
    nsfwish = bool(re.search(r"nude|pussy|penis|completely_nude|sex|vaginal|anal", blob))
    forbid_g = _re(defn.get("forbidGarment"))
    if defn.get("id") == "onsen":
        forbid_g = _re(R.get("onsenBadClothes"))
    elif defn.get("forbidGarmentSfw") and not nsfwish:
        extra = _re(defn.get("forbidGarmentSfw"))
        if extra and forbid_g:
            forbid_g = re.compile(f"(?:{forbid_g.pattern})|(?:{extra.pattern})")
        elif extra:
            forbid_g = extra
    lighting = (defn.get("lightingIn") if is_in else defn.get("lightingOut")) or defn.get("lighting") or []
    skip = defn.get("skipWeather")
    skip_weather = is_in if skip == "indoor" else bool(skip)
    dayish = bool(re.search(r"\bmorning\b|\bday\b|sunrise|daylight|afternoon", blob))
    nightish = bool(re.search(r"\bnight\b|midnight|dusk|evening|twilight", blob))
    if dayish and not nightish:
        lighting = [t for t in lighting if not re.search(r"dimly_lit|candlelight|moonlight|neon_lights", t)]
        if not lighting:
            lighting = (
                ["window_light", "soft_lighting", "warm_lighting", "natural_lighting"]
                if is_in
                else ["sunlight", "soft_lighting", "natural_lighting"]
            )
    return {
        "id": defn.get("id") or "",
        "indoor": is_in,
        "outdoor": (not is_in) and outdoor,
        "fashionIds": (defn.get("fashionM") if male else defn.get("fashionF")) or None,
        "lighting": lighting,
        "skipWeather": skip_weather,
        "forbidGarmentRe": forbid_g,
        "forbidLightRe": _re(defn.get("forbidLightIn") if is_in else defn.get("forbidLightOut")),
        "forbidActionRe": _re(defn.get("forbidAction")),
        "preferBody": defn.get("preferBody") or None,
        "footwear": defn.get("footwear") or "",
        "legwear": defn.get("legwear") or "",
        "outfitHintRe": _re(defn.get("outfitHint")),
    }


def apply_scene_contract(tags: list[str], warnings: list[str] | None = None, label: str = "Scene") -> list[str]:
    if not tags:
        return tags or []
    c = infer_scene_contract(" ".join(norm_tag(t) for t in tags))
    if not c["id"]:
        return tags
    out = list(tags)

    def drop(rx, reason, skip_scoped=False):
        nonlocal out
        if not rx:
            return

        def hits(t):
            k = norm_tag(t)
            if not rx.search(k):
                return False
            if _KEEP_MIRRORS and _MIRROR_TAG_RE.match(k):
                return False
            if current_outfit_scope() == "action" and k in _ACTION_POSE_KEEP:
                return False
            if keep_role_tag(t):
                return False
            return not (skip_scoped and keep_scoped_tag(t))

        removed = [t for t in out if hits(t)]
        if not removed:
            return
        out = [t for t in out if not hits(t)]
        if warnings is not None:
            warnings.append(
                f"{label}: {c['id']} — {reason} (dropped {', '.join(norm_tag(t) for t in removed[:6])})."
            )

    drop(c["forbidGarmentRe"], "removed off-place clothes", skip_scoped=True)
    drop(c["forbidLightRe"], "removed off-place lights")
    drop(c["forbidActionRe"], "removed off-place action")
    return out


def _is_onsen_forbidden(tag: str) -> bool:
    t = norm_tag(tag)
    if not t:
        return False
    if keep_role_tag(t) or keep_scoped_tag(t):
        return False
    if re.match(r"^(yukata|kimono|furisode|robe|towel|naked_towel|silk|obi)$", t):
        return False
    rx = _re(load_rules().get("onsenBadClothes"))
    if rx and rx.search(t):
        return True
    return (
        "skirt" in t
        or "sweater" in t
        or "jacket" in t
        or "hoodie" in t
        or "shirt" in t
        or "shorts" in t
        or "blouse" in t
        or "negligee" in t
        or "serafuku" in t
        or "uniform" in t
    )


_CLOTHED_ACCESS = {
    "open_clothes",
    "clothes_lift",
    "skirt_lift",
    "shirt_lift",
    "panties_aside",
    "clothes_aside",
    "undressing",
    "disheveled",
    "unbuttoned",
    "open_shirt",
    "dress_lift",
    "bra_lift",
    "clothing_aside",
    "panty_pull",
    "pants_pull",
    "shorts_pull",
    "lifting_own_clothes",
    "top_pull",
    "shirt_pull",
    "swimsuit_aside",
    "pelvic_curtain_aside",
    "pelvic_curtain_lift",
    "breast_curtain_lift",
    "bikini_aside",
}


def _is_garment_blocking_nude(tag: str) -> bool:
    k = norm_tag(tag)
    if not k:
        return False
    # girl_on_top ends in _top. It is a sex pose, not a crop top.
    if k == "girl_on_top":
        return False
    # A room is not a dress, and a shirtless partner is not wearing a shirt.
    if _place_key(k) or "shirtless" in k:
        return False
    if re.match(
        r"^(pussy|anus|penis|nipples|spread_pussy|clitoris|breasts_out|one_breast_out|no_panties|uncensored|"
        r"erect_nipples|puffy_nipples|areola_slip|large_areolae|pubic_hair|erect_penis|testicles|partially_nude|"
        r"completely_nude|nude|naked)$",
        k,
    ):
        return False
    if re.search(r"_cutout$|_slit$|^hip_vent$", k) or re.match(
        r"^(cleavage_cutout|navel_cutout|underboob_cutout|sideboob_cutout|back_cutout|"
        r"side_cutout|stomach_cutout|shoulder_cutout|armpit_cutout|arm_cutout|"
        r"thigh_cutout|leg_cutout|hip_vent|side_slit|high_slit)$",
        k,
    ):
        return True
    if re.search(
        r"thighhigh|stocking|fishnet|high_heel|barefoot|choker|earring|necklace|collar|bracelet|garter|glasses|pasties",
        k,
    ):
        return False
    if re.search(
        r"skirt|shirt|blouse|dress|pants|trousers|jeans|jacket|coat|sweater|hoodie|uniform|armor|"
        r"bodysuit|spacesuit|leotard|catsuit|jumpsuit|plugsuit|serafuku|\bsuit\b|crop_top|tube_top|"
        r"tank_top|camisole|cardigan|cloak|cape|capelet|shield|jersey|"
        r"hakama|rash_guard|\bvest\b|"
        r"crop_top|swimsuit|bikini|(?:^|_)bra(?:_|$)|panties|panty|lingerie|babydoll|negligee|teddy|"
        r"robe|gown|kimono|yukata|hanfu|cheongsam|nightgown|corset|bustier|blazer|parka|tracksuit|"
        r"sweatpants|sweatshirt|turtleneck|shorts|overall|denim|\bhat\b|\bshoes\b|\bboots\b|apron|"
        r"kigurumi|loincloth|tabard",
        k,
    ):
        return True
    if re.search(
        r"_(jacket|coat|shirt|blouse|dress|skirt|pants|shorts|jeans|hoodie|sweater|uniform|top|shoes|boots|"
        r"sneakers|socks|gloves|hat|cap|bra|panties|bikini|swimsuit|leotard|bodysuit|suit)$",
        k,
    ):
        return True
    return False


def apply_pos_pose_rules(tags: list[str], pos_key: str, warnings: list[str] | None = None, label: str = "Pose") -> list[str]:
    R = load_rules()
    if not tags or not pos_key:
        return tags or []
    key = normalize_sex_pos_key(pos_key)
    rules = (R.get("posPoseRules") or {}).get(key) or (R.get("posPoseRules") or {}).get(pos_key)
    if not rules:
        return tags
    out = list(tags)
    drop = set()
    if rules.get("openHips"):
        drop |= _set(R.get("closedHipLegs"))
    drop |= _set(rules.get("forbidLegs"))
    drop |= _set(rules.get("forbidTags"))
    drop |= _set(R.get("casualBusy"))
    if drop:
        out = [t for t in out if norm_tag(t) not in drop]
    for req in rules.get("require") or []:
        if norm_tag(req) not in {norm_tag(t) for t in out}:
            out.append(req)
    if rules.get("gazeBack"):
        if "looking_back" not in {norm_tag(t) for t in out}:
            out = [t for t in out if norm_tag(t) != "looking_at_viewer"]
            out.append("looking_back")
    if rules.get("furnitureResolve"):
        has_bed = any(re.match(r"^(bed|on_bed|bed_sheet|edge_of_bed)$", norm_tag(t)) for t in out)
        has_couch = any(re.match(r"^(couch|sofa|on_couch|living_room)$", norm_tag(t)) for t in out)
        if has_bed and has_couch:
            out = [t for t in out if not re.match(r"^(couch|sofa|on_couch|living_room)$", norm_tag(t))]
            if "bedroom" not in {norm_tag(t) for t in out}:
                out.append("bedroom")
    if warnings is not None and out != list(tags):
        warnings.append(f"{label}: “{key}” — stripped conflicting legs/hands; aligned pose cues.")
    return out


def _act_hardness(a: str) -> int:
    k = norm_tag(a)
    if re.search(r"dildo|vibrator|insertion|masturb|sex|vaginal|anal|fellatio|cunnilingus", k):
        return 75
    if re.search(r"presenting|spread_|pussy|anus", k):
        return 65
    if re.search(r"breast|nipple|flash|strip|upskirt", k):
        return 30
    return 20


def positions_for_act(act: str) -> list[str]:
    return list((load_rules().get("actToPositions") or {}).get(norm_tag(act)) or [])


def enforce_sex_pose(tags: list[str], warnings: list[str] | None = None) -> list[str]:
    R = load_rules()
    if not tags:
        return tags or []
    # Action keeps the hero stance. A pasted sex act must not turn it into missionary.
    if current_outfit_scope() == "action":
        return tags
    norms = [norm_tag(t) for t in tags]
    exclusive = _set(R.get("exclusiveSexPos"))
    acts = _set(R.get("realSexActs"))
    toys = _set(R.get("toyTags"))
    act_map = R.get("actToPositions") or {}
    pos_map = R.get("posToPose") or {}
    primary_body = _set(R.get("primaryBody"))
    detect = list(R.get("sexPositionDetect") or [])
    implied = R.get("actImpliedBody") or {}
    hard = [k for k in norms if k in acts or k in toys or k in act_map]
    hard.sort(key=_act_hardness, reverse=True)
    exclusive_in = []
    for k in norms:
        nk = normalize_sex_pos_key(k)
        if (k in exclusive or nk in exclusive) and nk not in exclusive_in:
            exclusive_in.append(nk)
    pos_key = ""
    if hard and _act_hardness(hard[0]) >= 55:
        allowed = [norm_tag(p) for p in positions_for_act(hard[0])]
        if allowed:
            pos_key = next((p for p in exclusive_in if p in allowed), None) or (
                exclusive_in[0] if exclusive_in else None
            ) or next((p for p in allowed if p in norms), None) or allowed[0]
        elif implied.get(hard[0]):
            pos_key = implied[hard[0]]
    if not pos_key and exclusive_in:
        pos_key = exclusive_in[0]
    # A bed, table, or desk is the place until a real act or toy is named.
    # revealing_clothes is in the act map and must not turn the bed into missionary.
    sex_context = any(k in acts or k in toys for k in norms)
    if not pos_key:
        for k in detect:
            if k in ("on_bed", "on_table", "on_desk") and not sex_context:
                continue
            if k in norms:
                pos_key = k
                break
    if not pos_key:
        for a, body in implied.items():
            if a in norms:
                pos_key = body
                break
    if not pos_key:
        return tags
    pos_key = normalize_sex_pos_key(pos_key)
    mapping = pos_map.get(pos_key) or ({"body": pos_key} if pos_key in primary_body else None)
    if not mapping:
        return tags
    out = list(tags)
    dropped = []
    kept = []
    for t in out:
        k = norm_tag(t)
        nk = normalize_sex_pos_key(k)
        if k not in exclusive and nk not in exclusive:
            kept.append(t)
        elif nk == pos_key:
            kept.append(t)
        else:
            dropped.append(k)
    out = kept
    if pos_key in exclusive and pos_key not in {normalize_sex_pos_key(norm_tag(t)) for t in out}:
        out.append(pos_key)
    if warnings is not None and dropped:
        warnings.append(f"Final: sex position “{pos_key}” — removed conflicting {', '.join(dropped[:6])}.")
    body = mapping.get("body")
    legs = mapping.get("legs")
    if pos_key in ("standing_sex", "against_wall") or body == "standing":
        out = [t for t in out if norm_tag(t) not in {"on_back", "on_stomach", "lying", "reclining", "mating_press", "missionary"}]
    if pos_key == "missionary" or body in ("on_back", "lying"):
        out = [t for t in out if norm_tag(t) not in {"standing_sex", "against_wall", "carrying_sex", "suspended_congress"}]
    if pos_key in ("cowgirl_position", "reverse_cowgirl_position", "amazon_position", "lap_sex") or body == "sitting":
        out = [t for t in out if norm_tag(t) not in {"standing_sex", "all_fours", "on_stomach", "prone_bone", "doggystyle"}]
    if pos_key in ("doggystyle", "sex_from_behind") or body == "all_fours":
        out = [t for t in out if norm_tag(t) not in {"missionary", "on_back", "standing_sex", "mating_press", "legs_up"}]
    out = apply_pos_pose_rules(out, pos_key, warnings, "Final")
    if body:
        out = [t for t in out if norm_tag(t) not in primary_body or norm_tag(t) == body]
        if body not in {norm_tag(t) for t in out}:
            out.append(body)
    if body and body != "standing":
        bad = {"leg_lift", "standing_on_one_leg", "tiptoes", "wide_stance", "walking", "running", "jumping", "fighting_stance"}
        extra = (R.get("legsBadWithPrimary") or {}).get(body) or []
        bad |= _set(extra)
        out = [t for t in out if norm_tag(t) not in bad]
        upright = {"standing", "walking", "running", "jumping", "fighting_stance"}
        out = [t for t in out if norm_tag(t) not in upright]
    if legs:
        static = _set(R.get("staticLegs"))
        elevated = _set(R.get("supineElevatedLegs"))
        out = [
            t
            for t in out
            if not (
                norm_tag(t) != legs
                and (
                    (norm_tag(t) in static and norm_tag(t) in {"spread_legs", "legs_up", "legs_together", "crossed_legs", "wide_spread_legs", "m_legs"})
                    or norm_tag(t) in elevated
                )
            )
        ]
        if legs not in {norm_tag(t) for t in out}:
            out.append(legs)
    out = _apply_nsfw_pose_support(out, pos_key)
    return uniq(out)


def _support_index(tags: list[str], n: int) -> int:
    blob = "\n".join(norm_tag(t) for t in tags)
    h = 0
    for ch in blob:
        h = (h * 33 + ord(ch)) & 0xFFFFFFFF
    return h % n if n else 0


_PENIS_SUPPORT = {"penis", "large_penis", "veiny_penis", "erect_penis", "huge_penis"}
_SOLO_ANAL = {"anal_fingering", "anilingus", "anal_object_insertion"}


def _scene_support_bundles(norms: list[str], pos_key: str) -> list[list[str]] | None:
    """Camera, hands, and anatomy that belong with one planned act.

    A rear anal scene is from behind, on all fours, with the ass presented.
    Missionary stays a front view. The hash of the tag list picks the bundle,
    so the same prompt does not flicker between takes.
    """
    s = set(norms)
    pos = norm_tag(pos_key)
    solo_anal = pos in _SOLO_ANAL or bool(s & _SOLO_ANAL)
    anal = "anal" in s and not solo_anal
    vaginal = (not anal) and ("vaginal" in s or ("sex" in s and "anal" not in s))
    rear = pos in ("doggystyle", "sex_from_behind", "prone_bone", "bent_over")
    women_only = (
        "yuri" in s or any(re.match(r"^(?:[2-5]girls|6\+girls)$", k) for k in s)
    ) and not any(re.match(r"^(?:1boy|[2-5]boys|6\+boys)$", k) for k in s)
    # A rear view of two women was the same ass stack every time, and it
    # pulled a man in. Vary a lighter pose and name the toy when the act is anal.
    if women_only and solo_anal and "anal" not in s:
        return [
            ["from_behind", "all_fours", "looking_back", "blush"],
            ["from_side", "kneeling", "blush"],
            ["bent_over", "from_behind", "looking_back"],
        ]
    if women_only and rear and (anal or pos in ("doggystyle", "sex_from_behind", "bent_over")):
        return [
            ["from_behind", "all_fours", "strap-on", "looking_back"],
            ["from_side", "kneeling", "strap-on"],
            ["from_behind", "bent_over", "strap-on"],
        ]
    if solo_anal and "anal" not in s:
        return [["spread_ass", "top-down_bottom-up", "anus", "ass_focus", "looking_back", "blush"]]
    if "fellatio" in s or "deepthroat" in s or "irrumatio" in s or pos in ("fellatio", "deepthroat", "irrumatio"):
        return [
            ["looking_up", "penis", "saliva", "blush"],
            ["looking_up", "large_penis", "open_mouth", "blush"],
        ]
    if pos == "paizuri" or "paizuri" in s:
        return [
            ["penis", "between_breasts", "looking_at_viewer", "blush"],
            ["penis", "breasts_squeezed_together", "looking_at_viewer", "blush"],
        ]
    if "cunnilingus" in s:
        return [
            ["spread_legs", "looking_down", "blush"],
            ["spread_legs", "looking_down", "pussy_juice", "blush"],
        ]
    if anal and pos == "missionary":
        return [
            ["from_above", "anus", "spread_legs", "large_penis", "looking_at_viewer", "nipples", "blush"],
            ["from_above", "anus", "spread_anus", "large_penis", "veiny_penis", "looking_at_viewer", "nipples"],
        ]
    if anal and pos in ("cowgirl_position", "reverse_cowgirl_position"):
        return [
            ["girl_on_top", "leaning_forward", "anus", "large_penis", "looking_at_viewer", "hands_on_another's_chest"],
            ["girl_on_top", "leaning_back", "anus", "large_penis", "veiny_penis", "ass_focus", "looking_at_viewer"],
        ]
    if anal and rear:
        return [
            ["from_behind", "top-down_bottom-up", "anus", "spread_ass", "grabbing_own_ass", "ass_focus", "large_penis", "looking_back"],
            ["from_behind", "top-down_bottom-up", "anus", "spread_ass", "spread_anus", "ass_focus", "large_penis", "veiny_penis", "looking_back", "blush"],
            ["from_behind", "anus", "spread_ass", "grabbing_own_ass", "ass_focus", "large_penis", "looking_back"],
        ]
    if anal and pos in ("standing_sex", "against_wall"):
        return [
            ["leg_lift", "anus", "large_penis", "grabbing_another's_ass", "looking_at_viewer"],
            ["leg_lift", "from_side", "anus", "spread_ass", "large_penis", "veiny_penis", "looking_at_viewer"],
        ]
    if vaginal and rear:
        return [
            ["from_behind", "top-down_bottom-up", "pussy", "penis", "ass_focus", "looking_back", "grabbing_another's_ass"],
            ["from_behind", "top-down_bottom-up", "pussy", "large_penis", "looking_back", "blush", "arm_grab"],
        ]
    if vaginal and pos == "missionary":
        return [
            ["from_above", "spread_legs", "pussy", "penis", "looking_at_viewer", "nipples", "blush"],
            ["from_above", "pussy", "large_penis", "looking_at_viewer", "nipples", "spread_legs"],
        ]
    if vaginal and pos in ("cowgirl_position", "reverse_cowgirl_position"):
        return [
            ["girl_on_top", "leaning_forward", "pussy", "penis", "hands_on_another's_chest", "looking_at_viewer"],
            ["girl_on_top", "leaning_back", "pussy", "large_penis", "hands_on_own_thighs", "looking_at_viewer"],
        ]
    if vaginal and pos in ("standing_sex", "against_wall"):
        return [
            ["leg_lift", "pussy", "penis", "looking_at_viewer", "kissing_neck"],
            ["leg_lift", "pussy", "large_penis", "from_side", "grabbing_another's_ass", "looking_at_viewer"],
        ]
    return None


def _apply_nsfw_pose_support(tags: list[str], pos_key: str) -> list[str]:
    """Illustrious pose-library cues, plus the tags that build one planned act.

    Action stays a hero shot. No act, no cue. Underage tags are left untouched.
    Penis tags need a male partner. A bundle camera replaces other from_* views.
    """
    if not tags:
        return tags or []
    if has_underage(tags):
        return tags
    if current_outfit_scope() == "action":
        return tags
    rules = load_rules()
    table = rules.get("nsfwPoseSupport") or {}
    acts = _set(rules.get("realSexActs"))
    norms = [norm_tag(t) for t in tags]
    # A bare position name can survive an SFW strip. Cues need a real act.
    if not any(k in acts for k in norms):
        return tags
    rich = _scene_support_bundles(norms, pos_key)
    if rich:
        bundles = rich
    else:
        if not table:
            return tags
        key = ""
        if pos_key and pos_key in table:
            key = pos_key
        else:
            for k in norms:
                if k in table and (k in acts or k == pos_key):
                    key = k
                    break
        bundles = table.get(key) or []
        if not bundles:
            return tags
    bundle = list(bundles[_support_index(tags, len(bundles))] or [])
    male = "1boy" in norms or "2boys" in norms
    solo_anatomy = bool(set(norms) & (_SOLO_ANAL | {"cunnilingus"}))
    if not male or solo_anatomy:
        bundle = [t for t in bundle if norm_tag(t) not in _PENIS_SUPPORT]
    out = list(tags)
    if any(norm_tag(x).startswith("looking_") for x in bundle):
        out = [t for t in out if not norm_tag(t).startswith("looking_")]
    if any(norm_tag(x).startswith("from_") for x in bundle):
        out = [t for t in out if not norm_tag(t).startswith("from_")]
    bundle_keys = {norm_tag(x) for x in bundle}
    if bundle_keys & _LEANS:
        out = [t for t in out if norm_tag(t) not in _LEANS or norm_tag(t) in bundle_keys]
    if bundle_keys & _CHEST_HANDS:
        out = [t for t in out if norm_tag(t) not in _CHEST_HANDS or norm_tag(t) in bundle_keys]
    have = {norm_tag(t) for t in out}
    for tag in bundle:
        k = norm_tag(tag)
        if k and k not in have:
            out.append(tag)
            have.add(k)
    return out


def apply_conflict_matrix(tags: list[str], warnings: list[str] | None = None, label: str = "Coherence") -> list[str]:
    if not tags:
        return tags or []
    lst = list(tags)

    def n():
        return [norm_tag(t) for t in lst]

    def has_re(rx):
        return any(rx.search(k) for k in n())

    def first_index(pred):
        for i, t in enumerate(lst):
            if pred(norm_tag(t)):
                return i
        return -1

    def drop_re(rx, reason, skip=None):
        nonlocal lst
        def hits(t):
            if not rx.search(norm_tag(t)):
                return False
            if skip and skip(t):
                return False
            return True
        removed = [t for t in lst if hits(t)]
        if not removed:
            return
        lst = [t for t in lst if not hits(t)]
        if warnings is not None:
            warnings.append(
                f"{label}: {reason} (dropped {', '.join(norm_tag(t) for t in removed[:6])})."
            )

    def keep_family_first(families, reason):
        hits = []
        for f in families:
            idx = first_index(lambda k, r=f["re"]: r.search(k))
            if idx >= 0:
                hits.append({**f, "idx": idx})
        hits.sort(key=lambda x: x["idx"])
        if len(hits) <= 1:
            return
        winner = hits[0]
        for f in hits[1:]:
            drop_re(f["re"], f"{reason} — kept “{winner['id']}”, removed “{f['id']}”")

    keep_family_first(
        [
            {"id": "desert", "re": re.compile(r"^(desert|sand|dune|sandstorm|oasis|arid|cactus|wasteland)$|sand_dune")},
            {"id": "snow", "re": re.compile(r"^(snow|snowfall|blizzard|snowing|snowy|snowscape|ice|icy|frozen|glacier|hail)$")},
            {"id": "waterfall", "re": re.compile(r"^(waterfall|waterfalls|cascade|rapids|gorge|canyon)$")},
            {"id": "beach", "re": re.compile(r"^(beach|ocean|sea|seaside|shore|rocky_shore|ocean_view|sea_view|coast|coastal|tropical|palm_tree|island)$")},
            {"id": "pool", "re": re.compile(r"^(pool|swimming_pool|poolside|infinity_pool)$")},
            {"id": "bath", "re": re.compile(r"^(onsen|bathhouse|sento|hot_spring|ofuro|public_bath)$")},
            {"id": "forest", "re": re.compile(r"^(forest|woods|jungle|bamboo_forest|deep_forest|pine_forest)$")},
            {"id": "meadow", "re": re.compile(r"^(meadow|field|flower_field|sunflower_field|grassland|plains)$")},
            {"id": "urban", "re": re.compile(r"^(street|city|cityscape|alley|crosswalk|rooftop|skyline|sidewalk|highway|road|skyscraper|urban)$")},
            {"id": "underwater", "re": re.compile(r"^(underwater|under_water|scuba|diving|aquarium|coral)$")},
        ],
        "biome",
    )
    if has_re(re.compile(r"^(bedroom|hotel_room|on_bed)$")) and has_re(
        re.compile(r"^(hallway|corridor|arcade|hospital|crowd|platform)$")
    ):
        drop_re(
            re.compile(r"^(hallway|corridor|arcade|hospital|crowd|platform)$"),
            "bedroom — removed hallway/public leftover",
        )
    keep_family_first(
        [
            {"id": "bedroom", "re": re.compile(r"^(bedroom|hotel_room|messy_room|edge_of_bed|on_bed)$")},
            {"id": "bathroom", "re": re.compile(r"^(bathroom|shower|bathtub|toilet)$")},
            {"id": "classroom", "re": re.compile(r"^(classroom|school|locker_room|gym)$")},
            {"id": "library", "re": re.compile(r"^(library|bookstore)$")},
            {"id": "office", "re": re.compile(r"^(office|laboratory|server_room)$")},
            {"id": "cafe", "re": re.compile(r"^(cafe|restaurant|bar_\(place\)|nightclub)$")},
            {"id": "living", "re": re.compile(r"^(living_room|lounge|den)$")},
            {"id": "hallway", "re": re.compile(r"^(hallway|corridor|arcade|hospital|crowd|platform)$")},
        ],
        "indoor room",
    )
    if has_re(re.compile(r"^(hallway|corridor|arcade|hospital|crowd|platform)$")) and not has_re(
        re.compile(r"^(bedroom|hotel_room|on_bed)$")
    ):
        drop_re(
            re.compile(r"^(pillow|blanket|bed_sheet|nightstand|on_bed|cushion)$"),
            "hallway — removed bedroom leftover",
        )
    if has_re(re.compile(r"^(beach|ocean|sea|seaside|shore)$")):
        drop_re(re.compile(r"^(snow|snowfall|blizzard|ice|frozen|forest|woods|street|cityscape)$"), "beach/ocean — removed snow/forest/street")
    if has_re(re.compile(r"^(onsen|bathhouse|sento|hot_spring|ofuro|public_bath)$")):
        drop_re(
            re.compile(r"^(street|cityscape|crosswalk|beach|seaside|ocean_view|palm_trees|desert|rooftop|forest|classroom|library|outdoors)$"),
            "bath/onsen — removed street/coast/outdoors",
        )
        before = len(lst)
        lst = [t for t in lst if not _is_onsen_forbidden(t)]
        if len(lst) < before and warnings is not None:
            warnings.append(f"{label}: onsen — removed street/sport clothes (cheer/crop/hats).")
        drop_re(re.compile(r"^(airborne|flying|jumping|acrobatic|midair)$"), "onsen — removed airborne/jump")
        # A costume role keeps its own clothes in a bath the user asked for.
        # A towel on top of chainmail is the role disappearing into a soak.
        if (
            not current_costume_role()
            and current_outfit_scope() not in ("lingerie", "swimwear", "leisure")
            and not has_re(re.compile(r"^(completely_nude|nude|naked)$"))
            and not has_re(re.compile(r"^(towel|yukata|kimono|furisode|robe|naked_towel)$"))
        ):
            lst.append("towel")
        feet_ok = has_re(re.compile(r"^(full_body|wide_shot|very_wide_shot|extreme_wide_shot)$"))
        feet_crop = has_re(
            re.compile(r"^(cowboy_shot|medium_shot|upper_body|portrait|close-up|close_up|face_focus)$")
        )
        if (
            not current_costume_role()
            and feet_ok
            and not feet_crop
            and not has_re(re.compile(r"^(barefoot|no_shoes)$"))
        ):
            lst.append("barefoot")
    if has_re(re.compile(r"^(airborne|flying|jumping|midair)$")) and has_re(re.compile(r"^leaning")):
        drop_re(re.compile(r"^leaning"), "airborne — removed grounded leaning")
    if has_re(re.compile(r"^(library|bookstore|classroom)$")):
        drop_re(
            re.compile(r"^(outdoors|beach|ocean|seaside|forest|waterfall|street|cityscape|crosswalk|neon_lights)$"),
            "library/classroom — removed outdoor nature/street",
        )
    if has_re(re.compile(r"^(gym|fitness|weights|locker_room)$")):
        drop_re(
            re.compile(
                r"^(suit|business_suit|tuxedo|evening_gown|maid|cheerleader|pom_poms|"
                r"swimsuit|bikini|goggles|swimming_cap|kimono|armor|coat|jeans|turtleneck|sweater|slippers|hoodie)$"
            ),
            "gym — removed formal/swim/street layers",
            skip=keep_scoped_tag,
        )

    light_re = re.compile(
        r"^(god_rays|dappled_sunlight|sunlight|sunbeam|natural_lighting|cinematic_lighting|rim_lighting|"
        r"backlighting|soft_lighting|warm_lighting|cool_lighting|dimly_lit|moonlight|candlelight|neon_lights|"
        r"volumetric_lighting|studio_lighting|stage_lights|fluorescent_lamp|sidelighting|underlighting|"
        r"window_light|caustics|golden_hour|daylight)$"
    )
    light_n = 0
    nxt = []
    for t in lst:
        if light_re.search(norm_tag(t)):
            light_n += 1
            if light_n > 4:
                continue
        nxt.append(t)
    lst = nxt

    keep_family_first(
        [
            {"id": "night", "re": re.compile(r"^(night|midnight|dusk|evening|twilight|full_moon)$")},
            {"id": "day", "re": re.compile(r"^(day|morning|afternoon|sunrise|daylight|sunny)$")},
            {"id": "golden", "re": re.compile(r"^(sunset|golden_hour|dawn)$")},
        ],
        "time of day",
    )
    if has_re(re.compile(r"^(night|midnight|dusk|evening|twilight)$")):
        drop_re(re.compile(r"^(sunlight|daylight|dappled_sunlight|sunbeam|god_rays)$"), "night — removed hard sunlight")
        drop_re(re.compile(r"^(sun|blue_sky|clear_sky)$"), "night — removed day sky/sun")
    if has_re(re.compile(r"^(day|morning|afternoon|sunrise|sunny)$")) and not has_re(
        re.compile(r"^(night|midnight|dusk|evening)$")
    ):
        drop_re(re.compile(r"^(dimly_lit|candlelight|moonlight|neon_lights)$"), "day/morning — removed dim/night lights")

    bare_idx = first_index(lambda k: k in ("bare_legs", "barefoot_legs"))
    wear_idx = first_index(lambda k: bool(re.search(r"thighhigh|pantyhose|stockings|kneehighs|socks$|fishnet", k)))
    if bare_idx >= 0 and wear_idx >= 0:
        if wear_idx < bare_idx:
            drop_re(re.compile(r"^bare_legs$|^barefoot_legs$"), "legwear present — removed bare_legs")
        else:
            drop_re(re.compile(r"thighhigh|pantyhose|stockings|kneehighs|socks$|fishnet"), "bare_legs — removed covering legwear")

    # Full-leg garments / bodysuits cover the legs — a deliberate outfit choice
    # always wins over the bare_legs skin descriptor (jeans, trousers, batsuit…).
    if first_index(lambda k: k in ("bare_legs", "barefoot_legs")) >= 0 and (
        has_re(re.compile(r"(^|_)(jeans|pants|trousers|slacks|leggings|tights|jeggings|sweatpants|joggers)$"))
        or has_re(re.compile(r"bodysuit|catsuit|batsuit|jumpsuit|unitard|plugsuit|wetsuit|zentai|bodystocking|(^|_)zero_suit$"))
    ):
        drop_re(re.compile(r"^bare_legs$|^barefoot_legs$"), "full-leg garment present — removed bare_legs")

    bare_idx = first_index(lambda k: bool(re.match(r"^(barefoot|no_shoes)$", k)))
    shoe_idx = first_index(
        lambda k: bool(
            re.match(
                r"^(shoes|boots|sneakers|sandals|loafers|heels|high_heels|pumps|mary_janes|flip-flops|slippers|"
                r"combat_boots|ankle_boots|knee_boots|thigh_boots|geta|dress_shoes|platform_footwear|"
                r"roller_skates|ballet_slippers)$",
                k,
            )
            or re.search(r"boot|sandal|sneaker|loafer|heel|pump", k)
        )
    )
    if bare_idx >= 0 and shoe_idx >= 0:
        if shoe_idx < bare_idx:
            drop_re(re.compile(r"^(barefoot|no_shoes)$"), "footwear present — removed barefoot")
        else:
            drop_re(
                re.compile(
                    r"^(shoes|boots|sneakers|sandals|loafers|heels|high_heels|pumps|mary_janes|flip-flops|slippers|"
                    r"combat_boots|ankle_boots|knee_boots|thigh_boots|geta|dress_shoes|platform_footwear|"
                    r"roller_skates|ballet_slippers)$|boot|sandal|sneaker|loafer|heel"
                ),
                "barefoot — removed shoes",
            )

    if has_re(re.compile(r"^(completely_nude|nude|naked)$")):
        before = len(lst)
        lst = [t for t in lst if not _is_garment_blocking_nude(t)]
        if len(lst) < before and warnings is not None:
            warnings.append(f"{label}: nude — removed full garments.")

    if has_re(re.compile(r"bikini|swimsuit|swim_trunks|speedo")):
        drop_re(
            re.compile(r"school_uniform|serafuku|hoodie|sweater|jeans|blazer|necktie|pantyhose|thighhighs|boots|coat"),
            "swimwear — removed street/uniform layers",
            skip=keep_role_tag,
        )

    lst = apply_scene_contract(lst, warnings, label)
    lst = drop_generic_outfit_siblings(lst)

    blob_now = " ".join(norm_tag(t) for t in lst)
    wet_place = bool(
        re.search(
            r"beach|pool|ocean|underwater|onsen|bathhouse|hot_spring|shower|bathtub|\bbath\b|\brain\b|pier",
            blob_now,
        )
    )
    has_wetsuit = any(re.search(r"wetsuit", norm_tag(t)) for t in lst)
    if has_wetsuit and not wet_place:
        lst = [t for t in lst if "wetsuit" not in norm_tag(t)]
        if current_outfit_scope() == "swimwear" and not any(
            re.search(r"bikini|swimsuit", norm_tag(t)) for t in lst
        ):
            lst.append("bikini")
        has_wetsuit = False
    if not wet_place and not has_wetsuit:
        drop_re(re.compile(r"^(wet_skin|wet_clothes|wet)$"), "dry place — removed wet_skin")
    has_window_prop = any(norm_tag(t) in ("window", "curtains", "blinds", "window_shade") for t in lst)
    outdoor_now = any(norm_tag(t) == "outdoors" for t in lst) and not any(norm_tag(t) == "indoors" for t in lst)
    simple_bg = any(re.match(r"^(simple_background|gradient_background)$", norm_tag(t)) for t in lst)
    if not has_window_prop or simple_bg:
        drop_re(re.compile(r"^window_light$"), "no window — removed window_light")
    if has_re(re.compile(r"^overcast_lighting$")) and has_re(re.compile(r"^indoors$")):
        drop_re(re.compile(r"^overcast_lighting$"), "indoor — removed overcast")
    if has_re(re.compile(r"^dappled_sunlight$")) and not has_re(
        re.compile(r"^(forest|woods|park|garden|tree)$")
    ):
        drop_re(re.compile(r"^dappled_sunlight$"), "dappled_sunlight needs trees")
    if has_re(re.compile(r"^cinematic$")):
        if has_re(re.compile(r"^cinematic_lighting$")):
            drop_re(re.compile(r"^cinematic$"), "cinematic_lighting — dropped bare cinematic")
        else:
            lst = ["cinematic_lighting" if norm_tag(t) == "cinematic" else t for t in lst]
    if not _KEEP_MIRRORS:
        drop_re(_MIRROR_TAG_RE, "mirrors render poorly — dropped")
    if not any(_WATERISH_RE.search(norm_tag(t)) or norm_tag(t) == "water_reflection" for t in lst):
        drop_re(re.compile(r"^reflection$"), "reflections render poorly — dropped")
    if has_re(re.compile(r"^looking_back$")):
        drop_re(re.compile(r"^straight-on$"), "looking_back — removed straight-on")
        drop_re(re.compile(r"^(from_above|high_angle)$"), "looking_back — removed top-down")
    if has_re(re.compile(r"^looking_at_viewer$")):
        drop_re(re.compile(r"^pov$"), "looking_at_viewer — removed pov")
        drop_re(re.compile(r"^profile$"), "looking_at_viewer — removed profile")
    if has_re(re.compile(r"^looking_back$")):
        drop_re(re.compile(r"^pov$"), "looking_back — removed pov")
    if has_re(re.compile(r"^(cowboy_shot|from_below|from_above|upper_body|high_angle|low_angle)$")):
        drop_re(re.compile(r"^dutch_angle$"), "framed shot — removed dutch_angle")
    if has_re(re.compile(r"^pleated$")) and not has_re(
        re.compile(r"skirt|pleated_skirt|dress|serafuku|school_uniform")
    ):
        drop_re(re.compile(r"^pleated$"), "no skirt — removed pleated leftover")
    if has_re(re.compile(r"^(a-pose|t-pose)$")):
        drop_re(re.compile(r"^(a-pose|t-pose)$"), "dropped mannequin pose")
        if not has_re(re.compile(r"^(standing|sitting|lying)$")):
            lst.append("standing")
    if has_re(re.compile(r"^writing$")):
        drop_re(
            re.compile(r"^hands_on_own_shoulders$|^hands_up$|^w_arms$|^arms_crossed$"),
            "writing — freed hands",
        )
    if has_re(re.compile(r"^eating$")) and not has_re(
        re.compile(r"^holding_(food|cup|fork|chopsticks)$|^food$")
    ):
        lst.append("holding_food")
    if has_re(re.compile(r"^(bathtub|shower)$")) and has_re(re.compile(r"^standing$")):
        drop_re(re.compile(r"^standing$"), "tub — sit, don't stand")
        if not has_re(re.compile(r"^(sitting|lying|reclining)$")):
            lst.append("sitting")
    if has_re(re.compile(r"^(upper_body|portrait|close-up|close_up)$")) and current_outfit_scope() not in (
        "swimwear",
        "lingerie",
    ):
        drop_re(
            re.compile(
                r"^(panties|thong|g-string|boyshorts|briefs|garter_belt|stockings|"
                r"thighhighs|pantyhose|highleg_panties|bikini_bottom)$|_panties$"
            ),
            "tight frame — dropped lower lingerie",
        )
    if has_re(re.compile(r"^heart$")) and not has_re(re.compile(r"heart_print|heart_hands|valentine")):
        drop_re(re.compile(r"^heart$"), "stray heart prop")
    if current_outfit_scope() in ("swimwear", "lingerie"):
        drop_re(
            re.compile(
                r"^(drinking|sipping|holding_cup|holding_book|holding_paper|holding_phone|"
                r"eating|reading|peace_sign|v|heart_hands|clenched_hands|holding_notebook|"
                r"holding_tray|writing|holding_bottle|stretching|dancing)$"
            ),
            "glamour scope — dropped cup/prop busywork",
        )
        drop_re(
            re.compile(
                r"^(clenched_hands|hands_on_own_cheeks|hands_on_own_neck|hand_on_own_ear|"
                r"hand_on_own_wrist|holding_own_arm|outstretched_arms|reaching|"
                r"hands_on_own_cheeks|hand_on_own_wrist)$"
            ),
            "glamour scope — dropped weak hands",
        )
        # looking_back is a gaze. Any hand or arm tag already occupies the hands.
        if not has_re(
            re.compile(
                r"^(hand_.+|hands_.+|arms_.+|arm_up|arm_behind_back|adjusting_hair|"
                r"covering_mouth|covering_own_mouth)$"
            )
        ) and not has_re(
            re.compile(
                r"^(all_fours|floating|swimming|superhero_landing|fighting_stance|dynamic_pose|"
                r"walking|running|jumping|on_one_knee|leaning_forward|arched_back|crouching)$"
            )
        ):
            lst.append("hand_on_own_hip")
        if has_re(
            re.compile(
                r"^(all_fours|squatting|crouching|walking|jumping|stretching|contrapposto|"
                r"on_one_knee|lying|kneeling|reclining|floating)$"
            )
        ) and has_re(re.compile(r"^(cowboy_shot|medium_shot)$")):
            drop_re(re.compile(r"^(cowboy_shot|medium_shot)$"), "whole-body pose — opened the crop")
            if not has_re(re.compile(r"^full_body$")):
                lst.append("full_body")
        if has_re(re.compile(r"^(from_above|high_angle)$")) and has_re(re.compile(r"^looking_down$")):
            lst = ["looking_at_viewer" if norm_tag(t) == "looking_down" else t for t in lst]
        if has_re(re.compile(r"^walking$")) and has_re(
            re.compile(r"^(shower|bathtub|window_seat|vanity|closet|bathroom|bed|on_bed|canopy_bed)$")
        ):
            drop_re(re.compile(r"^walking$"), "tight place — not a walk")
            if has_re(re.compile(r"^(shower|bathtub|window_seat|vanity|closet|bed|on_bed|canopy_bed)$")):
                if not has_re(re.compile(r"^(sitting|lying|reclining|kneeling)$")):
                    lst.append("sitting")
            elif not has_re(re.compile(r"^(standing|sitting|lying|reclining|kneeling|contrapposto)$")):
                lst.append("standing")
        if has_re(re.compile(r"^spotlight$")) and has_re(re.compile(r"^soft_lighting$")):
            drop_re(re.compile(r"^soft_lighting$"), "spotlight — dropped the second soft key")
        if has_re(re.compile(r"^(warm_lighting|sunlight)$")) and has_re(re.compile(r"^sunbeam$")):
            drop_re(re.compile(r"^sunbeam$"), "keyed sun — dropped the extra beam")
        if has_re(re.compile(r"^(upper_body|portrait|close-up|close_up)$")):
            drop_re(
                re.compile(r"^(upper_body|portrait|close-up|close_up)$"),
                "glamour scope — opened crop to cowboy",
            )
            if not has_re(re.compile(r"^(cowboy_shot|full_body|medium_shot)$")):
                lst.append("cowboy_shot")
        if not has_re(
            re.compile(
                r"^(cinematic_lighting|rim_lighting|backlighting|sunlight|golden_hour|moonlight|"
                r"soft_lighting|warm_lighting|window_light|natural_lighting)$"
            )
        ):
            outdoor_shot = has_re(re.compile(r"^(outdoors|beach|ocean|forest|pool|shore|street)$"))
            night_shot = has_re(re.compile(r"^(night|midnight|dusk|twilight)$"))
            sunset_shot = has_re(re.compile(r"^(sunset|golden_hour|dawn)$"))
            bath_shot = has_re(re.compile(r"^(onsen|bathhouse|bathroom)$"))
            if bath_shot:
                lst.append("warm_lighting")
            elif sunset_shot:
                lst.append("golden_hour")
            elif outdoor_shot and night_shot:
                lst.append("moonlight")
            elif outdoor_shot:
                lst.append("sunlight")
            else:
                lst.append("soft_lighting")

    def _leg_family(k: str) -> str:
        if "bodystocking" in k:
            return "body"
        if "fishnet" in k:
            return "fishnet"
        if re.search(r"stocking|thighhigh|pantyhose|kneehigh", k):
            return "hose"
        return ""

    def _separate_under(k: str) -> bool:
        if "bodystocking" in k:
            return False
        return bool(
            re.search(
                r"(?:^|_)(?:bra|panties|thong|boyshorts|briefs|g-string|highleg_panties)$",
                k,
            )
        )

    families = {_leg_family(norm_tag(t)) for t in lst}
    families.discard("")
    hose_n = sum(1 for t in lst if _leg_family(norm_tag(t)) == "hose" and not keep_role_tag(t))
    if "body" in families or ("hose" in families and "fishnet" in families) or hose_n > 1:
        nxt_legs = []
        kept_hose = False
        for t in lst:
            k = norm_tag(t)
            fam = _leg_family(k)
            if keep_role_tag(t):
                nxt_legs.append(t)
                continue
            if "body" in families and (_separate_under(k) or fam in ("fishnet", "hose")):
                continue
            if "body" not in families and fam == "fishnet":
                continue
            if fam == "hose":
                if kept_hose:
                    continue
                kept_hose = True
            nxt_legs.append(t)
        lst = nxt_legs
    has_ling = any(
        re.search(
            r"lingerie|chemise|babydoll|teddy|bustier|bodystocking|(?:^|_)bra$|panties|thong",
            norm_tag(t),
        )
        for t in lst
    )
    if has_ling:
        lst = [t for t in lst if norm_tag(t) != "clothes" or keep_role_tag(t)]
        avoid = character_palette_colors(None, lst)
        if avoid:
            safe = next((c for c in ("black", "white", "navy", "grey", "beige") if c not in avoid), "black")
            shifted = []
            for t in lst:
                k = norm_tag(t)
                if keep_role_tag(t):
                    shifted.append(t)
                    continue
                m = COLOR_PREFIX_RE.match(k)
                if not m or m.group(1) not in avoid:
                    shifted.append(t)
                    continue
                rest = k[len(m.group(1)) + 1 :]
                if re.search(
                    r"(?:bra|panties|thong|chemise|babydoll|teddy|bustier|bralette|negligee|boyshorts|garter_belt)$",
                    rest,
                ):
                    shifted.append(f"{safe}_{rest}")
                else:
                    shifted.append(t)
            lst = shifted
    if has_re(re.compile(r"^full_moon$")) and has_re(re.compile(r"^moonlight$")):
        drop_re(re.compile(r"^full_moon$"), "moonlight — dropped the second night key")
    if has_re(re.compile(r"warm_lighting|candlelight|golden_hour")) and has_re(
        re.compile(r"cool_lighting|fluorescent_lamp")
    ):
        drop_re(re.compile(r"^(cool_lighting|fluorescent_lamp)$"), "warm light — removed cool/fluorescent")

    # One readable key. Stacked cinematic + sun + backlight flattens the face,
    # and bare foam on a person paints as semen.
    if not has_re(re.compile(r"beer|latte|cappuccino|root_beer|milk_foam")):
        drop_re(re.compile(r"^foam$"), "foam on a person reads as semen — dropped")
    open_sea = has_re(re.compile(r"^(beach|ocean|sea|seaside|shore|river|riverbank)$"))
    if has_re(re.compile(r"^(pool|swimming_pool|poolside|lake)$")) and not open_sea:
        drop_re(re.compile(r"^(waves|foam|splash)$"), "still water — removed sea foam and waves")
    if has_re(re.compile(r"^(waterfall|cascade|rapids)$")) and not has_re(
        re.compile(r"^(beach|ocean|sea|seaside|shore|pool|swimming_pool|lake|underwater)$")
    ):
        drop_re(re.compile(r"^(waves|splash|foam|floating)$"), "waterfall — not the open sea")
        if not has_re(
            re.compile(
                r"^(standing|sitting|kneeling|squatting|lying|reclining|contrapposto|"
                r"walking|running|jumping|leaning_forward|leaning_back|arched_back|all_fours|"
                r"fighting_stance|dynamic_pose|superhero_landing|on_one_knee|crouching|floating)$"
            )
        ):
            lst.append("standing")
    # One person cannot wear a bob and a ponytail. Two people can.
    if has_re(re.compile(r"^(bob_cut|short_hair|pixie_cut)$")) and not _more_than_one(lst):
        drop_re(
            re.compile(
                r"^(hair_bun|double_bun|twintails|ponytail|high_ponytail|side_ponytail|"
                r"braid|twin_braids|french_braid|long_hair|very_long_hair)$"
            ),
            "short hair — removed a long hairstyle",
        )
    specific = has_re(
        re.compile(
            r"^(sunlight|dappled_sunlight|golden_hour|moonlight|window_light|warm_lighting|"
            r"natural_lighting|neon_lights|candlelight|daylight)$"
        )
    )
    sunset = has_re(re.compile(r"^(sunset|golden_hour|dawn)$"))
    night_time = has_re(re.compile(r"^(night|midnight|dusk|twilight)$"))
    bath = has_re(re.compile(r"^(onsen|bathhouse|bathroom|shower|bathtub)$"))
    indoor = has_re(
        re.compile(
            r"^(indoors|bedroom|hotel_room|bathroom|classroom|library|office|kitchen|onsen|bathhouse)$"
        )
    )
    outdoor = has_re(
        re.compile(
            r"^(outdoors|beach|ocean|sea|shore|forest|pool|swimming_pool|waterfall|riverbank|street|field|park)$"
        )
    ) and not indoor
    water = open_sea or has_re(re.compile(r"^(pool|swimming_pool|poolside|lake|underwater)$"))
    if indoor and has_re(re.compile(r"^dimly_lit$")) and not bath:
        drop_re(
            re.compile(
                r"^(sunlight|dappled_sunlight|god_rays|daylight|golden_hour|cinematic_lighting|"
                r"volumetric_lighting|dramatic_lighting|backlighting)$"
            ),
            "dim indoor room — removed outdoor sun and a second grade",
        )
    elif specific:
        drop_re(
            re.compile(r"^(cinematic_lighting|volumetric_lighting|dramatic_lighting|dimly_lit)$"),
            "specific key — removed grade and underexposure",
        )
        drop_re(re.compile(r"^backlighting$"), "front key — removed silhouette backlight")
        if not indoor:
            drop_re(re.compile(r"^soft_lighting$"), "outdoor key — removed flat soft light")
    elif has_re(re.compile(r"^(backlighting|cinematic_lighting|dimly_lit)$")):
        drop_re(
            re.compile(r"^(cinematic_lighting|volumetric_lighting|dramatic_lighting|dimly_lit|backlighting)$"),
            "replaced muddy light with one readable key",
        )
        if bath and not has_re(re.compile(r"^warm_lighting$")):
            lst.append("warm_lighting")
        elif outdoor and sunset and not has_re(re.compile(r"^golden_hour$")):
            lst.append("golden_hour")
        elif outdoor and night_time and not has_re(re.compile(r"^moonlight$")):
            lst.append("moonlight")
        elif outdoor and not has_re(re.compile(r"^sunlight$")):
            lst.append("sunlight")
        elif not outdoor and not has_re(re.compile(r"^soft_lighting$")):
            lst.append("soft_lighting")
    if has_re(re.compile(r"^warm_lighting$")) and has_re(re.compile(r"^soft_lighting$")):
        drop_re(re.compile(r"^soft_lighting$"), "warm key — removed second soft key")
    if has_re(re.compile(r"^(god_rays|caustics)$")):
        drop_re(re.compile(r"^rim_lighting$"), "one accent light")
    if night_time or indoor:
        drop_re(re.compile(r"^god_rays$"), "no sun shafts at night or indoors")
    under = has_re(re.compile(r"underwater|under_water"))
    basin = has_re(
        re.compile(r"^(pool|swimming_pool|grotto|cenote|hot_tub|jacuzzi|wading_pool)$")
    )
    open_surface = has_re(
        re.compile(r"^(beach|ocean|lake|lagoon|sandbar|shore|riverbank)$")
    ) and not under and not basin
    walking_off = has_re(re.compile(r"^(walking|jumping)$")) and not under
    if has_re(re.compile(r"^caustics$")) and (
        not (water or basin or under) or open_surface or walking_off
    ):
        drop_re(re.compile(r"^caustics$"), "caustics stay in a basin or underwater")
    if has_re(re.compile(r"^(moonlight|dimly_lit|backlighting)$")):
        drop_re(re.compile(r"^shadow$"), "dark key — removed extra shadow")
    light_cap = re.compile(
        r"^(god_rays|crepuscular_rays|dappled_sunlight|bright_sunlight|sunlight|sunbeam|"
        r"natural_light|natural_lighting|cinematic_lighting|rim_lighting|backlighting|soft_lighting|"
        r"hard_lighting|warm_light|warm_lighting|cool_lighting|dimly_lit|moonlight|candlelight|"
        r"neon_lights|street_lights|city_lights|volumetric_lighting|dramatic_lighting|studio_lighting|"
        r"stage_lights|fluorescent_lamp|sidelighting|underlighting|window_light|evening_light|"
        r"ambient_light|caustics|golden_hour|daylight)$"
    )
    kept_lights = 0
    capped = []
    for t in lst:
        if light_cap.search(norm_tag(t)):
            kept_lights += 1
            if kept_lights > 2:
                continue
        capped.append(t)
    lst = capped
    if has_re(re.compile(r"^(sunset|golden_hour)$")):
        drop_re(
            re.compile(r"^(sunlight|dappled_sunlight|bright_sunlight)$"),
            "sunset — one sun key",
        )
    if has_re(re.compile(r"^clear_sky$")):
        drop_re(re.compile(r"^(clouds|cloudy_sky)$"), "clear sky — removed clouds")
    if has_re(re.compile(r"^tree$")) and has_re(re.compile(r"^trees$")):
        drop_re(re.compile(r"^trees$"), "one tree word")
    has_swim_garment = any(
        re.search(r"bikini|swimsuit|wetsuit|rash_guard|speedo|swim_trunks|slingshot|monokini|tankini", norm_tag(t))
        for t in lst
    )
    if not has_swim_garment:
        drop_re(
            re.compile(
                r"^(boyleg|scrunch|brazilian|criss-cross|multi-strapped|o-ring|"
                r"gingham|two-tone|highleg)$"
            ),
            "no swimsuit — removed swim mix-ins",
        )
    if has_swim_garment:
        keys = [norm_tag(t) for t in lst]
        paint = ("striped", "polka_dot", "floral_print", "gingham", "checkered", "leaf", "shell")
        finished_re = re.compile(
            r"leaf|shell|sport_bikini|gingham|scrunch|high-neck|high_neck|school_swimsuit|"
            r"striped|polka_dot|floral|print|checkered|crochet|ribbed|metallic|ruffled|shiny|"
            r"halterneck|frilled_bikini|o-ring|maid_bikini|sarong"
        )
        garmentish = [
            k for k in keys if re.search(r"bikini|swimsuit|swim_trunks", k) and "armor" not in k
        ]
        finished_cut = any(finished_re.search(k) for k in garmentish)
        drop_paint = []
        for word in paint:
            if word not in keys:
                continue
            needle = "floral" if word == "floral_print" else word
            named = any(needle in k and k != word for k in keys)
            if finished_cut or named:
                drop_paint.append(word)
        if drop_paint:
            lst = [t for t in lst if norm_tag(t) not in drop_paint]
        if finished_cut or any(
            re.search(r"striped|polka_dot|floral|print|gingham|checkered", norm_tag(t)) for t in lst
        ):
            lst = [t for t in lst if norm_tag(t) != "matte"]
        if any(
            re.search(r"bikini|swimsuit|swim_trunks", norm_tag(t)) and "armor" not in norm_tag(t)
            for t in lst
        ):
            lst = [t for t in lst if norm_tag(t) != "crop_top"]
        if any("high-neck" in norm_tag(t) or norm_tag(t) == "high_neck" for t in lst):
            lst = [t for t in lst if norm_tag(t) != "cleavage"]
        wet_place = any(
            re.search(
                r"river|stream|water|ocean|pool|lake|waterfall|underwater|lagoon|cenote|grotto|sea|shore",
                norm_tag(t),
            )
            for t in lst
        )
        if any(norm_tag(t) == "jungle" for t in lst) and not wet_place:
            lst.append("river")

    sun = has_re(re.compile(r"^(sunlight|dappled_sunlight|god_rays|golden_hour|daylight)$"))
    night = has_re(re.compile(r"^(dimly_lit|candlelight|moonlight)$"))
    stormy = has_re(re.compile(r"^(storm|dark_clouds|overcast|thunder|lightning)$"))
    indoor_room = has_re(re.compile(r"^(indoors|bedroom|hotel_room|bathroom|classroom|library|office|onsen|bathhouse)$"))
    if sun and night:
        outdoor_place = has_re(re.compile(r"^(outdoors|beach|field|meadow|street|forest|rooftop)$"))
        if indoor_room or not outdoor_place:
            drop_re(re.compile(r"^(sunlight|dappled_sunlight|god_rays|golden_hour|daylight)$"), "dim/night — removed outdoor sun")
        else:
            drop_re(re.compile(r"^(dimly_lit|candlelight|moonlight)$"), "sunlight — removed night/dim lights")
    if stormy and sun:
        drop_re(re.compile(r"^(sunlight|dappled_sunlight|god_rays|golden_hour|daylight)$"), "storm — removed hard sunlight")

    indoor_re = re.compile(
        r"^(indoors|bedroom|bathroom|classroom|kitchen|library|office|living_room|hotel_room|locker_room|"
        r"hospital|dungeon|throne_room|shower|bathtub|onsen|bathhouse|bed|on_bed|pillow|couch|sofa|desk|"
        r"cave|clubroom|cafe|museum|recording_studio|server_room|"
        r"fitting_room|cafeteria|bakery|flower_shop|lecture_hall|wrestling_ring|ballroom)$"
    )
    outdoor_re = re.compile(
        r"^(outdoors|beach|ocean|sea|seaside|lake|forest|mountain|rooftop|field|meadow|desert|street|cityscape|"
        r"waterfall|alley|sky|blue_sky|festival|park|castle|pier|balcony|amusement_park|riverbank|veranda)$"
    )
    in_i = first_index(lambda k: bool(indoor_re.search(k) or k == "indoors"))
    out_i = first_index(lambda k: bool(outdoor_re.search(k) or k == "outdoors"))
    if in_i >= 0 and out_i >= 0:
        if in_i <= out_i:
            drop_re(outdoor_re, "indoor scene — removed outdoor scenery")
            drop_re(re.compile(r"^outdoors$"), "indoor scene — removed outdoors")
        else:
            drop_re(indoor_re, "outdoor scene — removed indoor room/furniture")
            drop_re(re.compile(r"^indoors$"), "outdoor scene — removed indoors")

    keep_family_first(
        [
            {"id": "paizuri", "re": re.compile(r"^(paizuri|titjob)$")},
            {"id": "fellatio", "re": re.compile(r"^(fellatio|deepthroat|irrumatio|blowjob)$")},
            {"id": "cunnilingus", "re": re.compile(r"^(cunnilingus)$")},
            {"id": "handjob", "re": re.compile(r"^(handjob|footjob)$")},
            {"id": "penetrative", "re": re.compile(r"^(vaginal|anal|sex|clothed_sex|missionary|standing_sex|doggystyle|cowgirl_position|mating_press|prone_bone|sex_from_behind)$")},
            {"id": "masturbation", "re": re.compile(r"^(female_masturbation|male_masturbation|masturbation|fingering|stealth_masturbation)$")},
        ],
        "sex act",
    )
    lst = xor_imminent_vs_in_progress(lst)
    keep_family_first(
        [
            {"id": "back", "re": re.compile(r"^(backlighting)$")},
            {"id": "side", "re": re.compile(r"^(sidelighting|side_lighting)$")},
            {"id": "under", "re": re.compile(r"^(underlighting)$")},
            {"id": "over", "re": re.compile(r"^(overlighting)$")},
        ],
        "lighting direction",
    )
    if has_re(re.compile(r"^(completely_nude|nude)$")):
        drop_re(CUTOUT_OR_SLIT_RE, "nude — removed clothing cutout/slit tags")
    return finish_tags(lst)


def enforce_flat_list(tags: list[str], warnings: list[str] | None = None) -> list[str]:
    out = apply_conflict_matrix(list(tags or []), warnings, "Final")
    out = enforce_sex_pose(out, warnings)
    sitting_re = re.compile(
        r"^(sitting|seiza|wariza|indian_style|yokozuwari|straddling|lotus_position|sitting_sideways)$|^sitting_"
    )
    standing_re = re.compile(r"^(standing|walking|running|jumping|fighting_stance|contrapposto|tiptoes)$")
    primary = _set(load_rules().get("primaryBody"))
    body_keys = []
    for t in out:
        k = norm_tag(t)
        if k in ("on_bed", "on_table", "on_desk", "edge_of_bed"):
            continue
        if sitting_re.search(k) or standing_re.search(k) or k in primary:
            if k not in body_keys:
                body_keys.append(k)
    if len(body_keys) > 1:
        prefer = body_keys[0]
        has_sit = any(sitting_re.search(k) for k in body_keys)
        has_stand = any(standing_re.search(k) for k in body_keys)
        # A specific posture listed with a default standing wins. A requested
        # standing that is already first stays; fighting_stance is not a replacement.
        posed = next(
            (k for k in body_keys if k in {"stretching", "twisted_torso", "standing_on_one_leg"}),
            None,
        )
        if posed and "standing" in body_keys:
            prefer = posed
        elif has_sit and has_stand:
            prefer = next(k for k in body_keys if sitting_re.search(k))
        out = [t for t in out if norm_tag(t) not in body_keys or norm_tag(t) == prefer]
    def _is_gaze(k: str) -> bool:
        return bool(
            re.match(r"^looking_", k)
            or k
            in (
                "eye_contact",
                "sideways_glance",
                "glance",
                "averted_eyes",
                "bedroom_eyes",
                "mutual_gaze",
            )
        )

    gazes = [t for t in out if _is_gaze(norm_tag(t))]
    if len(gazes) > 1:
        keep = next(
            (t for t in gazes if norm_tag(t) == "looking_back"),
            next((t for t in gazes if norm_tag(t) == "looking_at_viewer"), gazes[0]),
        )
        keep_k = norm_tag(keep)
        out = [t for t in out if not _is_gaze(norm_tag(t)) or norm_tag(t) == keep_k]
    out = apply_webapp_flat_rules(finish_tags(out), warnings)
    return strip_isolated_footwear(out, warnings)


ORAL_GIVING = {"fellatio", "deepthroat", "irrumatio", "paizuri", "handjob", "footjob"}
PRESENTATION_LEGS = {"wide_spread_legs", "spread_legs", "m_legs", "legs_up", "legs_over_head", "presenting"}
BUSY_HAND_ACTS = {"fellatio", "deepthroat", "irrumatio", "handjob", "paizuri", "fingering"}
FREE_ARM_ORAL = {
    "arms_up",
    "arms_behind_back",
    "arms_behind_head",
    "hands_on_hips",
    "arms_crossed",
    "heart_hands",
    "waving",
    "salute",
}
LOCOMOTION = {"walking", "running", "jumping", "flying", "swimming", "dancing", "airborne", "midair"}
ANIMAL_BLEED_REWRITE = {
    "snake_earrings": ["gold_earrings", "earrings"],
    "snake_earring": ["gold_earrings", "earrings"],
    "snake_hair_ornament": ["hair_ornament"],
    "snake_bracelet": ["bracelet", "gold_bracelet"],
    "snake_necklace": ["necklace", "gold_necklace"],
    "dragon_earrings": ["gold_earrings", "earrings"],
    "salome": [],
    "boa": [],
    "boa_constrictor": [],
    "pet_snake": [],
    "snake": [],
}
ANIMAL_BLEED_DROP = {"salome", "boa", "boa_constrictor", "pet_snake", "snake", "python", "serpent"}
HAIR_LENGTH = {
    "very_short_hair",
    "short_hair",
    "medium_hair",
    "long_hair",
    "very_long_hair",
    "absurdly_long_hair",
    "bald",
    "buzz_cut",
}
HAIR_STYLE_EXCL = {
    "twintails",
    "ponytail",
    "side_ponytail",
    "high_ponytail",
    "low_ponytail",
    "braid",
    "twin_braids",
    "single_braid",
    "hair_bun",
    "double_bun",
    "hime_cut",
    "drill_hair",
    "half_updo",
}
ROOM_RE = re.compile(
    r"^(bedroom|kitchen|bathroom|classroom|library|office|living_room|hotel_room|locker_room|"
    r"cafe|restaurant|gym|hospital|laboratory|dungeon|onsen|bathhouse|"
    r"fitting_room|cafeteria|bakery|flower_shop|lecture_hall|wrestling_ring|ballroom)$"
)
ORPHAN_RE = re.compile(r"^(rivet|rivets|screw|bolt|nail|gear|cog|chain_link)$")
NIGHT_RE = re.compile(r"^(night|midnight|dusk|evening|evening_light|twilight|dark|neon_lights|moonlight|full_moon)$")
DAY_SUN_RE = re.compile(
    r"^(day|morning|afternoon|sunrise|sunlight|daylight|bright_sunlight|dappled_sunlight|sunny|blue_sky)$"
)
INDOOR_WILD_RE = re.compile(
    r"^(snow|snowfall|blizzard|rain|storm|fog|mist|haze|cloudy_sky|overcast|outdoors|sunlight|daylight|"
    r"golden_hour|cityscape|street|crosswalk|alley|rooftop|park|beach|sidewalk|neon_lights)$"
)


# Held objects in a character signature. Hair, ears, eyes, horns, and wings
# are body and stay. A staff or sword is optional: gone when the hands, crop,
# or place cannot show it, kept in a fight, and only sometimes present otherwise.
_HELD_CHARACTER_PROP_RE = re.compile(
    r"^(staff|holding_staff|wand|holding_wand|sword|katana|holding_sword|scythe|holding_scythe|spear|"
    r"naginata|trident|polearm|shield|gun|pistol|rifle|sniper_rifle|holding_gun|bow|axe|hammer|"
    r"dagger|rapier|claymore|greatsword|grimoire|broom|lantern|whip|orb|"
    r"holding_bow_\(weapon\)|holding_axe|holding_dagger|holding_katana|holding_spear|"
    r"lute|holding_lute|lightsaber|holding_lightsaber)$"
)
_HELD_PROP_OWN = {
    "staff": {"holding_staff"},
    "holding_staff": {"holding_staff"},
    "wand": {"holding_wand"},
    "holding_wand": {"holding_wand"},
    "sword": {"holding_sword", "holding_weapon"},
    "katana": {"holding_sword", "holding_weapon"},
    "holding_sword": {"holding_sword", "holding_weapon"},
    "gun": {"holding_gun", "holding_weapon"},
    "pistol": {"holding_gun", "holding_weapon"},
    "rifle": {"holding_gun", "holding_weapon"},
    "sniper_rifle": {"holding_gun", "holding_weapon"},
    "holding_gun": {"holding_gun", "holding_weapon"},
    "shield": {"holding_shield"},
    "spear": {"holding_spear", "holding_weapon"},
    "holding_spear": {"holding_spear", "holding_weapon"},
    "scythe": {"holding_scythe", "holding_weapon"},
    "holding_scythe": {"holding_scythe", "holding_weapon"},
    "lute": {"holding_lute"},
    "holding_lute": {"holding_lute"},
    "lightsaber": {"holding_lightsaber", "lightsaber"},
    "holding_lightsaber": {"holding_lightsaber", "lightsaber"},
    "bow": {"holding_bow_(weapon)", "holding_bow"},
    "holding_bow_(weapon)": {"holding_bow_(weapon)"},
    "axe": {"holding_axe", "holding_weapon"},
    "holding_axe": {"holding_axe", "holding_weapon"},
    "dagger": {"holding_dagger", "holding_weapon"},
    "holding_dagger": {"holding_dagger", "holding_weapon"},
    "holding_katana": {"holding_katana", "holding_sword", "holding_weapon"},
}
_HELD_PROP_BLOCK_RE = re.compile(
    r"^(portrait|close-up|close_up|face_focus)$|"
    r"fingering|masturbat|clothes_lift|skirt_lift|vaginal|anal|fellatio|paizuri|cunnilingus|kissing|"
    r"^(sleeping|swimming|on_back|all_fours|on_stomach)$|"
    r"^(completely_nude|nude|topless|bottomless|partially_nude|naked_towel)$|"
    r"^(onsen|bathhouse|bathtub|underwater|pool|shower)$|"
    r"^(arms_behind_back|arms_crossed|hands_on_hips|heart_hands|peace_sign|"
    r"hands_in_pockets|hands_clasped|clasped_hands|prayer_hands|own_hands_together)$"
)
_HELD_PROP_SWIM_RE = re.compile(r"bikini|swimsuit|tankini|monokini|lingerie")


def vary_held_character_props(tags: list[str]) -> list[str]:
    """Drop a carried prop when the shot cannot hold it. Keep it in a fight."""
    if not tags:
        return tags
    props = [t for t in tags if _HELD_CHARACTER_PROP_RE.match(norm_tag(t))]
    if not props:
        return tags
    keys = [norm_tag(t) for t in tags]
    prop_keys = {norm_tag(t) for t in props}
    own: set[str] = set()
    for prop in prop_keys:
        own.add(prop)
        own.update(_HELD_PROP_OWN.get(prop) or ())
    blocked = any(_HELD_PROP_BLOCK_RE.search(k) for k in keys) or (
        not current_costume_role() and any(_HELD_PROP_SWIM_RE.search(k) for k in keys)
    )
    other_hold = any(k.startswith("holding_") and k not in own for k in keys)
    # The costume weapon stays. A stray umbrella must not take its place.
    if current_costume_role() and other_hold and not blocked:
        return [
            t
            for t in tags
            if not (norm_tag(t).startswith("holding_") and norm_tag(t) not in own)
        ]
    if blocked or other_hold:
        return [
            t
            for t in tags
            if norm_tag(t) not in prop_keys and not (blocked and norm_tag(t) == "racket")
        ]
    if (
        current_outfit_scope() == "action"
        or current_costume_role()
        or any(k in ("fighting_stance", "aiming") for k in keys)
    ):
        return tags
    if random.random() < 0.45:
        return tags
    return [t for t in tags if norm_tag(t) not in prop_keys]


def apply_webapp_flat_rules(tags: list[str], warnings: list[str] | None = None) -> list[str]:
    """Mirror prompt-builder enforceFlatListCoherence extras (oral, rooms, night, bleed)."""
    out = list(tags or [])

    def ks():
        return [norm_tag(t) for t in out]

    oral = next((k for k in ks() if k in ORAL_GIVING), "")
    if oral:
        out = [t for t in out if norm_tag(t) not in PRESENTATION_LEGS]
        if oral in BUSY_HAND_ACTS:
            out = [t for t in out if norm_tag(t) not in FREE_ARM_ORAL]

    sit = any(
        re.match(
            r"^(sitting|seiza|wariza|indian_style|yokozuwari|straddling|lotus_position)$|^sitting_",
            k,
        )
        for k in ks()
    )
    if sit:
        out = [t for t in out if norm_tag(t) not in LOCOMOTION]

    out = [t for t in out if not ORPHAN_RE.search(norm_tag(t))]

    nxt = []
    seen = set()
    # This pass also collapses exact duplicates. A second person may reuse
    # long_hair, a breast size, or a build. Reset those keys at each name.
    allow_repeat = _more_than_one(out)
    for raw in out:
        k = norm_tag(raw)
        if allow_repeat and _person_edge(raw):
            seen = {key for key in seen if not _repeatable_identity(key)}
        if k in ANIMAL_BLEED_REWRITE:
            for r in ANIMAL_BLEED_REWRITE[k]:
                rk = norm_tag(r)
                if rk and rk not in seen:
                    seen.add(rk)
                    nxt.append(r)
            continue
        if k in ANIMAL_BLEED_DROP:
            continue
        if k not in seen:
            seen.add(k)
            nxt.append(raw)
    out = nxt

    nightish = any(NIGHT_RE.search(k) for k in ks())
    morningish = any(re.match(r"^(day|morning|afternoon|sunrise|daylight|sunny)$", k) for k in ks())
    if nightish and not morningish:
        out = [t for t in out if not DAY_SUN_RE.search(norm_tag(t))]
    if morningish and not nightish:
        out = [t for t in out if not re.match(r"^(dimly_lit|candlelight|moonlight|neon_lights)$", norm_tag(t))]

    indoor = any(
        re.search(
            r"indoors|bedroom|bathroom|classroom|kitchen|library|office|living_room|hotel_room|"
            r"locker_room|onsen|bathhouse|dungeon|church|on_bed|edge_of_bed",
            k,
        )
        for k in ks()
    )
    if indoor:
        out = [t for t in out if not INDOOR_WILD_RE.search(norm_tag(t))]

    # Leftover scene props (cafe coffee glued onto a bedroom, cave loot on a bed)
    keys_lp = [norm_tag(t) for t in out]
    rooms = [k for k in keys_lp if ROOM_RE.search(k)]
    if "bedroom" in keys_lp or "on_bed" in keys_lp or "hotel_room" in keys_lp:
        if "cafe" not in keys_lp:
            out = [t for t in out if norm_tag(t) not in ("coffee", "coffee_cup", "latte", "cream")]
        if not any(k in ("cave", "dungeon") for k in keys_lp):
            out = [t for t in out if norm_tag(t) not in ("treasure",)]
        if "gym" not in keys_lp:
            out = [t for t in out if norm_tag(t) != "weights"]
        if "festival" not in keys_lp:
            out = [t for t in out if norm_tag(t) != "fireworks"]
        if not any(k in ("laboratory", "spaceship", "space_station") for k in keys_lp):
            out = [t for t in out if norm_tag(t) != "sci-fi"]
        if not any(k in ("nightclub", "arcade") for k in keys_lp):
            out = [t for t in out if norm_tag(t) != "disco_lights"]
        out = [
            t
            for t in out
            if not re.match(r"^(statue|hall|gate|handrail)$", norm_tag(t))
        ]
        if "church" not in keys_lp and "chapel" not in keys_lp:
            out = [t for t in out if norm_tag(t) not in ("veil", "bouquet")]
    if any(k in ("cave", "dungeon") for k in keys_lp) and "bedroom" not in keys_lp:
        out = [
            t
            for t in out
            if not re.match(
                r"^(on_bed|nightstand|curtains|curtain|blanket|bed_sheet|pillow|leaf|flower|window_light)$",
                norm_tag(t),
            )
        ]
    if any(k in ("beach", "ocean", "lake") for k in keys_lp) and "pool" not in keys_lp:
        out = [t for t in out if norm_tag(t) != "against_wall"]
    if rooms and "coffee" in keys_lp and "cafe" not in keys_lp and rooms != ["cafe"]:
        out = [t for t in out if norm_tag(t) not in ("coffee", "coffee_cup", "latte")]

    # ── Hard solo sex acts belong somewhere private unless exhibition is the point ──
    # Private tags insert BEFORE any outdoor token so the later perfect-image
    # indoor/outdoor first-wins pass keeps the relocation (parity with web).
    _OUTDOOR_ANY = re.compile(
        r"outdoors|rooftop|street|beach|ocean|sea|seaside|shore|lake|forest|mountain|field|meadow|"
        r"desert|park|garden|alley|cityscape|waterfall|pier|harbor|bridge|cliff|ruins|road|highway|"
        r"skyline|crosswalk|clouds|^sky$|starry_sky|night_sky|scenery|nature|landscape|waves|sand|"
        r"dune|tree|trees|cherry_blossoms|flower_field|snowscape|glacier|island|volcano|wasteland"
    )

    def _insert_private(lst: list[str], room: str = "bedroom") -> list[str]:
        keys_ins = [norm_tag(t) for t in lst]
        add = [t for t in ("indoors", room) if t not in keys_ins]
        if not add:
            return lst
        idx = -1
        for i, t in enumerate(lst):
            if _OUTDOOR_ANY.search(norm_tag(t)):
                idx = i
                break
        if idx >= 0:
            return lst[:idx] + add + lst[idx:]
        return lst + add

    blob_pub = " ".join(norm_tag(t) for t in out)
    hard_act = bool(
        re.search(
            r"masturb|fingering|using_vibrator|riding_dildo|object_insertion|spreading_own|"
            r"presenting_pussy|vaginal|anal|(?<![_a-z])sex(?![_a-z])",
            blob_pub,
        )
    )
    exhibition = bool(re.search(r"exhibitionism|stealth_flashing|flashing", blob_pub))
    # Token-guarded: school≠school_uniform, store≠bookstore, station≠space_station
    mundane_public = re.compile(
        r"classroom|(?<![_a-z])school(?![_a-z])|schoolyard|crosswalk|train_interior|train_station|bus_stop|"
        r"\btrain\b|\bbus\b|(?<![_a-z])station(?![_a-z])|convenience_store|(?<![_a-z])store(?![_a-z])|"
        r"office|laboratory|cafe|restaurant|bar_\(place\)|bus_interior|shopping_mall|nightclub|"
        r"museum|rooftop|pier|harbor|gym|church|festival|street|cityscape|park|hallway|clubroom|"
        r"server_room|\balley\b|balcony"
    )
    partner_here = (
        any(norm_tag(t) in ("1girl", "2girls") for t in out)
        and any(norm_tag(t) in ("1boy", "2boys") for t in out)
    ) or any(norm_tag(t) == "couple" for t in out)
    # A partner keeps the public room. Solo leaves it, and not always for the same bedroom.
    if hard_act and not exhibition and not partner_here and mundane_public.search(blob_pub) and not current_costume_role():
        out = [
            t
            for t in out
            if not mundane_public.search(norm_tag(t)) and not _ROOM_LEFTOVER_RE.match(norm_tag(t))
        ]
        if not _has_place_token(out) and not _open_place_left(out):
            room, _bed = _next_private_room()
            out = _insert_private(out, room)
    # Towel + outdoor sex is an onsen leftover, not a storm photoshoot
    if (
        hard_act
        and not exhibition
        and any(re.match(r"^(naked_towel|towel)$", norm_tag(t)) or re.search(r"naked_towel|_towel$", norm_tag(t)) for t in out)
        and any(_OUTDOOR_ANY.search(norm_tag(t)) for t in out)
        and not any(re.search(r"onsen|bathhouse|hot_spring|beach|pool", norm_tag(t)) for t in out)
    ):
        out = [
            t
            for t in out
            if not _OUTDOOR_ANY.search(norm_tag(t))
            and norm_tag(t) != "outdoors"
            and not re.match(r"^(storm|dark_clouds|overcast|rain|sunlight|wind)$", norm_tag(t))
        ]
        keys_t = [norm_tag(t) for t in out]
        add_t = [t for t in ("onsen", "steam", "indoors") if t not in keys_t]
        out = add_t + out

    # ── Lingerie / underwear-only → private spaces (web resolveSceneCoherence §7 parity) ──
    def _is_intim_tag(k: str) -> bool:
        if re.match(r"^(no_panties|pantyhose|transparent_pantyhose)$", k):
            return False
        return bool(
            re.match(r"^(?:[a-z]+_)?(?:bra|panties)$", k)
            or re.search(
                r"lingerie|babydoll|negligee|chemise|^garter$|garter_belt|underwear_only|panties_aside|panty_pull",
                k,
            )
        )

    _OUTER_LAYER_RE = re.compile(
        r"^(?:[a-z]+_)?(?:dress|coat|jacket|hoodie|uniform|swimsuit|bikini|kimono|serafuku|armor|suit|"
        r"hakama|qipao|china_dress|leotard|nightgown|robe|towel)$|_dress$"
    )
    keys_now = [norm_tag(t) for t in out]
    intim = any(_is_intim_tag(k) for k in keys_now) and not any(_OUTER_LAYER_RE.match(k) for k in keys_now)
    public_hard_setting_re = re.compile(
        r"classroom|(?<![_a-z])school(?![_a-z])|office|laboratory|library|train_station|bus_stop|crosswalk|"
        r"train_interior|\btrain\b|\bbus\b|(?<![_a-z])station(?![_a-z])|cafe|restaurant|convenience_store|"
        r"(?<![_a-z])store(?![_a-z])|bar_\(place\)|bus_interior|hospital|arcade|crowd|platform|"
        r"server_room|gym|mountain|forest|dungeon|desk|computer|kitchen|nightclub|disco|"
        r"beach|park|ocean"
    )
    if intim and current_outfit_scope() != "action" and not current_costume_role() and public_hard_setting_re.search(blob_pub):
        out = [t for t in out if not public_hard_setting_re.search(norm_tag(t))]
        kept_priv = " ".join(norm_tag(t) for t in out)
        if not re.search(
            r"bedroom|hotel|bathroom|shower|living_room|balcony|rooftop|dressing_room|fitting_room|"
            r"photo_studio|boudoir|penthouse|sunroom|loft|closet|pavilion|window_seat|canopy_bed",
            kept_priv,
        ):
            out = _insert_private(out)

    if any(k in ("completely_nude", "nude") for k in ks()):
        out = [t for t in out if not _is_garment_blocking_nude(t)]
        out = [
            t
            for t in out
            if not re.match(
                r"^(partially_nude|topless|topless_male|topless_female|bottomless|nude_cover)$",
                norm_tag(t),
            )
        ]

    if any(re.match(r"^(partially_nude|topless|bottomless|pussy|nipples|breasts_out)$", k) for k in ks()):
        access = set(ks())

        def _keep_exposed(t: str) -> bool:
            k = norm_tag(t)
            if keep_role_tag(t) or _place_key(k) or re.search(r"naked_apron$|shirtless", k):
                return True
            # A bikini is the top. Topless and a vibrator must not delete it.
            if re.search(r"bikini|swimsuit", k):
                return True
            if k in _CLOTHED_ACCESS:
                return True
            opened = ("dress_lift" in access or "clothes_lift" in access) and k not in _CLOTHED_ACCESS and re.search(
                r"(?:^|_)(?:dress|qipao|gown|china_dress|cheongsam)$|_dress$|sundress$", k
            )
            skirt_open = (
                ("skirt_lift" in access or "clothes_lift" in access)
                and k not in _CLOTHED_ACCESS
                and k.endswith("skirt")
            )
            if opened or skirt_open:
                return True
            if "paizuri" in access and re.search(r"(?:^|_)dress$|_dress$|qipao|gown", k) and "coat" not in k:
                return True
            if re.search(
                r"thighhigh|pantyhose|stocking|fishnet|high_heel|boot|pumps|barefoot|choker|ring|bracelet|earring|necklace",
                k,
            ):
                return True
            if re.search(
                r"shirt(?!less)|blouse|t-shirt|tee(?!n)|cargo|hoodie|jacket|sweater|jeans|trousers|crop_top|tank_top|^cotton$",
                k,
            ):
                return False
            if _is_garment_blocking_nude(k) and not re.search(r"pantyhose|boot|heel|stocking|ring", k):
                return False
            return True

        out = [t for t in out if _keep_exposed(t)]

    if "cameltoe" in ks() and any(re.match(r"^(pussy|spread_pussy|clitoris)$", k) for k in ks()):
        if any(k in ("completely_nude", "nude") for k in ks()):
            out = [t for t in out if norm_tag(t) != "cameltoe"]
        else:
            out = [t for t in out if not re.match(r"^(pussy|spread_pussy|clitoris)$", norm_tag(t))]

    kept_room = None
    rooms = []
    for t in out:
        k = norm_tag(t)
        if ROOM_RE.search(k):
            if kept_room is None:
                kept_room = k
                rooms.append(t)
            continue
        rooms.append(t)
    out = rooms
    if kept_room == "kitchen":
        out = [t for t in out if not re.match(r"^(bed|pillow|blanket|bed_sheet|nightstand)$", norm_tag(t))]
    elif kept_room in ("bedroom", "hotel_room"):
        out = [t for t in out if not re.match(r"^(counter|stove|oven|refrigerator|sink)$", norm_tag(t))]

    # A solo keeps one length and one cut. A pair keeps each person's.
    if not _more_than_one(out):
        hair_len = [t for t in out if norm_tag(t) in HAIR_LENGTH]
        if len(hair_len) > 1:
            keep = hair_len[0]
            out = [t for t in out if t == keep or norm_tag(t) not in HAIR_LENGTH]
        hair_st = [t for t in out if norm_tag(t) in HAIR_STYLE_EXCL]
        if len(hair_st) > 1:
            keep = hair_st[0]
            out = [t for t in out if t == keep or norm_tag(t) not in HAIR_STYLE_EXCL]

    holds = [t for t in out if norm_tag(t) == "holding" or norm_tag(t).startswith("holding_")]
    if holds:
        busy = {
            "adjusting_hair",
            "adjusting_clothes",
            "hands_on_hips",
            "arms_crossed",
            "arms_up",
            "heart_hands",
            "waving",
            "salute",
            "hands_in_pockets",
            "hands_up",
            "w_arms",
            "hands_on_own_shoulders",
            "peace_sign",
            "hand_on_own_stomach",
            "hands_on_own_stomach",
            "reading",
            "eating",
            "smoking",
            "pillow_hug",
            "finger_to_mouth",
        }
        out = [t for t in out if norm_tag(t) not in busy]
        if len(holds) > 1:
            keep_h = norm_tag(holds[0])
            out = [
                t
                for t in out
                if not (norm_tag(t) == "holding" or norm_tag(t).startswith("holding_")) or norm_tag(t) == keep_h
            ]
        blob = " ".join(ks())
        casual = bool(re.search(r"street|cityscape|school|office|cafe|bedroom", blob))
        fantasy = bool(re.search(r"\barmor\b|\bcastle\b|\bdungeon\b|\bmilitary\b", blob))
        if casual and not fantasy:
            out = [
                t
                for t in out
                if keep_role_tag(t)
                or (
                    not re.match(r"^holding_(weapon|sword|gun|bow)", norm_tag(t))
                    and not re.search(r"weapon_behind", norm_tag(t))
                )
            ]
        beachy = bool(re.search(r"\bbeach\b|\bocean\b|\bonsen\b|\bpool\b", blob))
        if beachy:
            out = [
                t
                for t in out
                if keep_role_tag(t)
                or not re.match(
                    r"^holding_(notebook|book|paper|briefcase|weapon|sword|gun|cigarette)",
                    norm_tag(t),
                )
            ]

    if re.search(
        r"masturb|fingering|riding_dildo|using_vibrator|object_insertion|vaginal|anal|(?<![_a-z])sex(?![_a-z])",
        " ".join(ks()),
    ):
        out = [
            t
            for t in out
            if norm_tag(t)
            not in {"reading", "eating", "smoking", "pillow_hug", "finger_to_mouth"}
        ]

    blob = " ".join(ks())
    if re.search(r"\bbeach\b|\bocean\b", blob):
        out = [t for t in out if keep_role_tag(t) or not BEACH_HEAVY.search(norm_tag(t))]
    if re.search(r"\bgym\b|weights|locker_room", blob):
        out = [t for t in out if keep_role_tag(t) or not GYM_NOT_SPORT.search(norm_tag(t))]
    if re.search(r"\bonsen\b|bathhouse|hot_spring", blob):
        out = [
            t
            for t in out
            if keep_role_tag(t) or not ONSEN_LINGERIE.search(norm_tag(t)) or keep_scoped_tag(t)
        ]
        out = [t for t in out if not re.match(r"^(holding_cigarette|holding_notebook|holding_book|aiming)$", norm_tag(t))]
    if re.search(r"\bbedroom\b|hotel_room|on_bed", blob):
        out = [
            t
            for t in out
            if keep_role_tag(t)
            or not re.match(r"^(aiming|holding_weapon|holding_sword|holding_gun|holding_staff)$", norm_tag(t))
        ]
    if re.search(r"\bforest\b|\bwoods\b|\bjungle\b", blob):
        out = [
            t
            for t in out
            if (_KEEP_MIRRORS and norm_tag(t) == "looking_at_mirror")
            or not re.match(r"^(looking_at_mirror|holding_tray|swimming)$", norm_tag(t))
        ]
    if re.search(r"\bstreet\b|cityscape|alley", blob):
        out = [t for t in out if not re.match(r"^(holding_tray|seiza|wariza|swimming|floating|fetal_position)$", norm_tag(t))]
    if re.search(r"\bchurch\b|chapel|cathedral|pews|stained_glass", blob):
        out = [t for t in out if not re.match(r"^(curtains|curtain|pillow|blanket|plant|nightstand|bed|on_bed|bed_sheet)$", norm_tag(t))]
    if re.search(r"locker_room|changing_room|fitting_room|dressing_room", blob):
        out = [t for t in out if not re.match(r"^(curtains|curtain|plant|pillow|blanket|on_bed|bed_sheet)$", norm_tag(t))]
    if re.search(r"fitting_room|lecture_hall|cafeteria|bakery|flower_shop|ballroom|wrestling_ring", blob):
        out = [t for t in out if not re.match(r"^(on_bed|pillow|blanket|bed_sheet|nightstand)$", norm_tag(t))]
    if re.search(r"amusement_park|riverbank|veranda", blob):
        out = [t for t in out if not re.match(r"^(on_bed|pillow|blanket|bed_sheet|nightstand)$", norm_tag(t))]

    hang = any(re.match(r"^(dangling_legs|hanging_legs)$", norm_tag(t)) for t in out)
    seated = any(
        re.match(r"^(sitting|seiza|wariza|indian_style|yokozuwari|on_ledge|edge_of_bed|pier)$|^sitting_", norm_tag(t))
        for t in out
    )
    if hang and not seated:
        out = [t for t in out if not re.match(r"^(dangling_legs|hanging_legs)$", norm_tag(t))]

    has_crop = any(norm_tag(t) in FRAMING_CROPS_FEET for t in out)
    has_full = any(norm_tag(t) in FRAMING_SHOWS_FEET for t in out)
    if has_crop and not has_full:
        out = [t for t in out if not re.match(r"^(toes|soles|feet|foot_focus|barefoot_soles)$", norm_tag(t))]

    blob_s = " ".join(norm_tag(t) for t in out)
    solo = (
        (re.search(r"\bsolo\b", blob_s) or (re.search(r"\b1girl\b", blob_s) and not re.search(r"\b1boy\b", blob_s)))
        and not re.search(r"\b1boy\b|\b2boys\b|\b2girls\b|\bcouple\b", blob_s)
    )
    if solo and any(re.match(r"^(sitting_on_lap|sitting_on_person)$", norm_tag(t)) for t in out):
        out = [t for t in out if not re.match(r"^(sitting_on_lap|sitting_on_person)$", norm_tag(t))]
        if not any(re.match(r"^(sitting|seiza|wariza)$|^sitting_", norm_tag(t)) for t in out):
            out.append("sitting")

    outdoor_wild = bool(re.search(r"\bfield\b|meadow|flower_field|\bstreet\b|crosswalk|cityscape|forest|beach|ocean", blob_s))
    bed = bool(re.search(r"\bbedroom\b|hotel_room|on_bed|\bbed\b", blob_s))
    if outdoor_wild and not bed and any(norm_tag(t) == "fetal_position" for t in out):
        out = [t for t in out if norm_tag(t) != "fetal_position"]
        if not any(re.match(r"^(sitting|standing|lying|on_back)$", norm_tag(t)) for t in out):
            out.append("sitting")

    if re.search(r"underwater|under_water|scuba", blob_s):
        out = [
            t
            for t in out
            if not re.match(
                r"^(fire|fog|smoke|rain|umbrella|beach_umbrella|coat|jacket|dress_shirt|blouse|skirt|jeans|pants|hoodie|sweater|god_rays|light_rays|clouds)$",
                norm_tag(t),
            )
            and not (
                re.search(r"_shirt$|_skirt$|_pants$", norm_tag(t))
                and not re.search(r"rash_guard|wetsuit|swimsuit", norm_tag(t))
            )
        ]

    if "beach_umbrella" in {norm_tag(t) for t in out} and not re.search(r"\bbeach\b|\bpool\b|\bpier\b|\bocean\b", blob_s):
        out = [t for t in out if norm_tag(t) != "beach_umbrella"]
    if any(norm_tag(t) == "ashtray" for t in out) and not any(re.search(r"smok|cigarette", norm_tag(t)) for t in out):
        out = [t for t in out if norm_tag(t) != "ashtray"]
    if re.search(r"spaceship|space_station|control_panel", blob_s):
        out = [
            t
            for t in out
            if not re.match(r"^(beach_umbrella|umbrella|sand|ocean|bikini|tennis_uniform|racket)$", norm_tag(t))
        ]
    if re.search(r"\bwaterfall\b|cascade|rapids", blob_s):
        out = [
            t
            for t in out
            if not re.match(
                r"^(tennis_uniform|jersey|racket|tennis_ball|cheerleader|pom_poms|school_uniform)$",
                norm_tag(t),
            )
        ]

    # One outfit silhouette
    def _is_dress(k: str) -> bool:
        return k == "dress" or k.endswith("_dress") or bool(
            re.search(r"sundress|gown|qipao|cheongsam|kimono|yukata|furisode|babydoll|nightgown", k)
        )

    def _is_bot(k: str) -> bool:
        return bool(
            re.match(
                r"^(skirt|miniskirt|jeans|pants|shorts|trousers|leggings|cargo_pants|wide_pants|hotpants|long_skirt|denim_shorts|chinos)$",
                k,
            )
            or re.search(r"_skirt$|_pants$|_shorts$", k)
        )

    def _is_top(k: str) -> bool:
        return bool(
            re.match(r"^(t-shirt|shirt|blouse|hoodie|sweater|tank_top|crop_top|camisole|corset|bustier)$", k)
            or re.search(r"_shirt$|_blouse$|crop_top|tank_top", k)
        )

    dresses = [t for t in out if _is_dress(norm_tag(t))]
    if dresses:
        keep_d = norm_tag(dresses[0])
        out = [
            t
            for t in out
            if (not _is_dress(norm_tag(t)) or norm_tag(t) == keep_d)
            and not _is_bot(norm_tag(t))
            and not (_is_top(norm_tag(t)) and not re.search(r"jacket|coat|cardigan|blazer|hoodie|cape|trench", norm_tag(t)))
        ]
    if any("leotard" in norm_tag(t) for t in out):
        out = [t for t in out if not _is_bot(norm_tag(t))]
    skirt = next((t for t in out if "skirt" in norm_tag(t) and "shirt" not in norm_tag(t)), None)
    pants = next((t for t in out if re.match(r"^(jeans|pants|trousers|cargo_pants|chinos)$|_pants$", norm_tag(t))), None)
    if skirt and pants:
        out = [t for t in out if t != pants]
    coats = [t for t in out if re.match(r"^(coat|jacket|trench_coat|down_jacket|windbreaker)$|_jacket$|_coat$", norm_tag(t))]
    if len(coats) > 1:
        keep_c = norm_tag(coats[0])
        out = [
            t
            for t in out
            if not re.match(r"^(coat|jacket|trench_coat|down_jacket|windbreaker)$|_jacket$|_coat$", norm_tag(t))
            or norm_tag(t) == keep_c
        ]
    if any(re.match(r"^(yukata|kimono|furisode)$", norm_tag(t)) for t in out):
        out = [t for t in out if not re.search(r"thighhigh|pantyhose|stockings|kneehigh|socks", norm_tag(t))]

    # One-piece XOR bikini (aside tags follow the winner)
    bikinis = [t for t in out if "bikini" in norm_tag(t) and "aside" not in norm_tag(t)]
    pieces = [t for t in out if ONE_PIECE_SWIM_RE.search(norm_tag(t))]
    if bikinis and pieces:
        first_b = min(out.index(t) for t in bikinis)
        first_p = min(out.index(t) for t in pieces)
        if first_p <= first_b:
            out = [t for t in out if t not in bikinis and "bikini" not in norm_tag(t)]
        else:
            out = [t for t in out if t not in pieces]

    blob3 = " ".join(norm_tag(t) for t in out)
    solo_girl = (
        (re.search(r"\bsolo\b", blob3) or (re.search(r"\b1girl\b", blob3) and not re.search(r"\b1boy\b", blob3)))
        and not re.search(r"\b1boy\b|\b2boys\b|\bcouple\b", blob3)
    )
    if solo_girl:
        out = [
            t
            for t in out
            if norm_tag(t)
            not in (
                "topless_male",
                "clothed_male_nude_female",
                "clothed_female_nude_male",
                "faceless_male",
                "male_focus",
            )
        ]

    dangling = any(norm_tag(t) == "dangling_legs" for t in out)
    seated = any(
        re.match(r"^(sitting|seiza|wariza|indian_style|yokozuwari|on_ledge|edge_of_bed)$|^sitting_", norm_tag(t))
        for t in out
    )
    if dangling and not seated:
        out = [t for t in out if norm_tag(t) != "dangling_legs"]

    if any(re.search(r"naked_apron$", norm_tag(t)) for t in out):
        out = [
            t
            for t in out
            if re.search(r"naked_apron$|^apron$", norm_tag(t))
            or not re.search(
                r"(?:^|_)(?:shirt|blouse|pants|jeans|hoodie|jacket|sweater|cardigan|dress|skirt|coat|"
                r"turtleneck|overalls|jumpsuit|shorts|vest|uniform)(?:$|_)|(?:^|_)t-shirt$",
                norm_tag(t),
            )
        ]

    blob2 = " ".join(norm_tag(t) for t in out)
    if re.search(r"\b1girl\b", blob2) and re.search(r"\byaoi\b", blob2):
        out = [t for t in out if norm_tag(t) not in ("yaoi", "2boys")]
        if not any(norm_tag(t) in ("1boy", "2girls", "couple") for t in out):
            if "solo" not in {norm_tag(t) for t in out}:
                out.insert(0, "solo")
    if re.search(r"\b1boy\b", blob2) and re.search(r"\byuri\b", blob2):
        out = [t for t in out if norm_tag(t) not in ("yuri", "2girls")]
        if not any(norm_tag(t) in ("1girl", "2boys", "couple") for t in out):
            if "solo" not in {norm_tag(t) for t in out}:
                out.insert(0, "solo")

    # Partner sex: drop solo self-touch (hands are on the partner)
    blob_p = " ".join(norm_tag(t) for t in out)
    if re.search(r"\b1boy\b|\bcouple\b", blob_p) and re.search(
        r"clothed_sex|against_wall|vaginal|anal|mating_press|doggystyle|fellatio|cunnilingus|"
        r"paizuri|\b69\b|cowgirl|missionary|spooning|suspended_congress|handjob|footjob|(?<![_a-z])sex(?![_a-z])",
        blob_p,
    ):
        out = [
            t
            for t in out
            if not re.search(
                r"self_breast|grabbing_own_breast|hand_between_legs|covering_breasts|covering_crotch|"
                r"female_masturbation|hand_on_own_neck|hands?_on_own_shoulder|propping_up|"
                r"hand_on_own_chest|hands?_on_own_chest|lifting_own_clothes|pulling_own_clothes",
                norm_tag(t),
            )
        ]
        if "self_breast_suck" in blob_p or "arms_under_breasts" in blob_p:
            out = [t for t in out if norm_tag(t) != "arms_under_breasts"]

    # Solo: no partner gaze / partner-only poses / male fluids on a lone girl
    blob_s = " ".join(norm_tag(t) for t in out)
    solo = (
        (re.search(r"\bsolo\b", blob_s) or (re.search(r"\b1girl\b", blob_s) and not re.search(r"\b1boy\b", blob_s)))
        and not re.search(r"\b1boy\b|\b2boys\b|\b2girls\b|\bcouple\b", blob_s)
    )
    if solo:
        partner_gaze = {"looking_at_another", "eye_contact", "mutual_gaze", "looking_at_each_other"}
        had_gaze = any(norm_tag(t) in partner_gaze for t in out)
        out = [t for t in out if norm_tag(t) not in partner_gaze and norm_tag(t) != "leg_lock"]
        if had_gaze and not any(norm_tag(t).startswith("looking_") for t in out):
            out.append("looking_at_viewer")
        if re.search(r"\b1girl\b", blob_s) and not re.search(r"\b1boy\b", blob_s):
            out = [
                t
                for t in out
                if not re.match(
                    r"^(precum|penis|erect_penis|testicles|cum_on_tongue|facial|bukkake)$",
                    norm_tag(t),
                )
            ]

    # Studio / plain bg XOR detailed scenery + outdoor weather.
    # A seamless studio backdrop (recording booth is a real room, so exempt)
    # can't have trees, sky, rain, fog or a sunset behind it — drop those and
    # keep the deliberate plain background (matches "studio drops moonlight").
    _plain_studio = any(
        norm_tag(t)
        in (
            "simple_background",
            "studio",
            "white_background",
            "black_background",
            "grey_background",
            "gray_background",
        )
        for t in out
    ) and not any(re.match(r"^(microphone|headphones|recording_studio)$", norm_tag(t)) for t in out)
    if _plain_studio:
        out = [
            t
            for t in out
            if not re.match(
                r"^(detailed_background|beautiful_detailed_background|scenery|layered_depth|"
                r"tree|trees|grass|meadow|flower_field|rain|rainy|raining|heavy_rain|drizzle|"
                r"storm|thunderstorm|snow|snowing|snowfall|blizzard|fog|mist|hazy|haze|overcast|"
                r"clouds|cloudy|cloudy_sky|sunset|sunrise|rainbow|lightning|blue_sky|"
                r"starry_sky|night_sky)$",
                norm_tag(t),
            )
        ]

    # Bound wrists cannot masturbate / hold a toy; presenting can stay with bound arms
    if any(re.match(r"^(bound_arms|bound_wrists)$", norm_tag(t)) for t in out):
        if any(re.search(r"masturb|fingering|vibrator|object_insertion|spreading_own", norm_tag(t)) for t in out):
            out = [t for t in out if not re.match(r"^(bound_arms|bound_wrists)$", norm_tag(t))]
        else:
            out = [t for t in out if not re.search(r"presenting|removed_panties", norm_tag(t))]

    # One self-touch; busy/head arms + self-touch = three arms
    # Crotch / toy acts beat breast-hand acts (otherwise two acts, three arms).
    _SELF_TOUCH = {
        "self_breast_suck",
        "self_fondle",
        "grabbing_own_breast",
        "grabbing_own_breasts",
        "hands_on_own_breasts",
        "breast_grab",
        "nipple_tweak",
        "nipple_stimulation",
        "hand_on_own_crotch",
        "hand_between_legs",
        "using_vibrator",
        "holding_vibrator",
        "riding_dildo",
        "dildo_riding",
        "fingering",
        "female_masturbation",
        "masturbation",
        "spreading_own_pussy",
        "object_insertion",
    }
    _CROTCH_KEEP = {
        "using_vibrator",
        "holding_vibrator",
        "riding_dildo",
        "dildo_riding",
        "fingering",
        "female_masturbation",
        "masturbation",
        "spreading_own_pussy",
        "object_insertion",
        "hand_on_own_crotch",
        "hand_between_legs",
    }
    _BUSY_ARMS = {
        "open_hands",
        "arms_at_sides",
        "hands_on_own_head",
        "arms_up",
        "arms_behind_head",
        "arms_behind_back",
        "arms_crossed",
        "hands_on_hips",
        "heart_hands",
        "waving",
        "salute",
        "hands_in_pockets",
    }
    found_st = [t for t in out if norm_tag(t) in _SELF_TOUCH]
    if len(found_st) > 1:
        crotch = next((t for t in found_st if norm_tag(t) in _CROTCH_KEEP), None)
        toy = next((t for t in found_st if re.search(r"vibrator|dildo|sex_toy", norm_tag(t))), None)
        keep_st = norm_tag(crotch or toy or found_st[0])
        keep_set = {keep_st}
        if keep_st in ("riding_dildo", "dildo_riding", "object_insertion"):
            keep_set |= {
                norm_tag(t)
                for t in found_st
                if norm_tag(t) in ("riding_dildo", "dildo_riding", "object_insertion")
            }
        out = [t for t in out if norm_tag(t) not in _SELF_TOUCH or norm_tag(t) in keep_set]
    if any(norm_tag(t) in _SELF_TOUCH for t in out):
        out = [t for t in out if norm_tag(t) not in _BUSY_ARMS]

    # Nipple acts need an exposed breast — otherwise nipples paint on the shirt
    _NIPPLE_ACT = {
        "self_breast_suck",
        "nipple_tweak",
        "nipple_stimulation",
        "sucking_own_breast",
    }
    _COVER_TOP = re.compile(
        r"shirt|blouse|jacket|hoodie|sweater|dress|coat|jersey|t-shirt|tank_top|sweater|cardigan|vest"
    )
    has_nipple_act = any(norm_tag(t) in _NIPPLE_ACT for t in out)
    has_cover = any(_COVER_TOP.search(norm_tag(t)) for t in out)
    exposed = any(
        re.search(
            r"breasts_out|one_breast_out|open_clothes|open_shirt|shirt_lift|topless|completely_nude|^nude$|naked_shirt|naked_sweater|naked_tabard|breast_curtain_lift",
            norm_tag(t),
        )
        for t in out
    )
    if has_cover and not exposed:
        # covered_nipples on a jacket/shirt = nipples drawn on the fabric
        out = [t for t in out if not re.match(r"^(covered_nipples|covering_nipples|nipples|erect_nipples)$", norm_tag(t))]
    # Anatomy injection later adds breasts_out — never keep covering tags next to it
    if any(re.match(r"^(breasts_out|one_breast_out|topless|completely_nude|nude)$", norm_tag(t)) for t in out):
        out = [
            t
            for t in out
            if not re.match(r"^(covered_nipples|covering_nipples|covering_breasts)$", norm_tag(t))
        ]
    if has_nipple_act:
        out = [t for t in out if not re.match(r"^(covered_nipples|covering_nipples)$", norm_tag(t))]
        implied_top = has_cover or any(norm_tag(t) == "off_shoulder" for t in out)
        if implied_top and not exposed:
            out.append("breasts_out")

    # Genital acts under a dress/skirt need an access tag; tight shots hide them
    if any(
        re.search(
            r"using_vibrator|female_ejaculation|squirting|object_insertion|riding_dildo|"
            r"female_masturbation|male_masturbation|\bmasturbation\b|fingering|spreading_own|"
            r"presenting_pussy|presenting_anus|^presenting$",
            norm_tag(t),
        )
        for t in out
    ):
        has_dress = any(re.search(r"dress|_dress$", norm_tag(t)) for t in out)
        has_skirt = any(re.search(r"skirt|_skirt$", norm_tag(t)) for t in out)
        has_yukata = any(re.match(r"^(yukata|kimono|furisode)$", norm_tag(t)) for t in out)
        access = any(
            re.search(
                r"bottomless|no_panties|panties_aside|panty_pull|dress_lift|skirt_lift|"
                r"clothes_lift|clothing_aside|pants_down|shorts_aside|unzipped|open_fly|"
                r"towel_slip|bikini_aside|swimsuit_aside|pelvic_curtain_aside|pelvic_curtain_lift|completely_nude|^nude$",
                norm_tag(t),
            )
            for t in out
        )
        has_pants = any(
            re.match(
                r"^(jeans|pants|trousers|leggings|cargo_pants|wide_pants|chinos|slacks|hotpants)$",
                norm_tag(t),
            )
            or re.search(r"_pants$", norm_tag(t))
            for t in out
        )
        has_shorts = any(
            re.match(r"^(shorts|denim_shorts|bike_shorts)$", norm_tag(t)) or re.search(r"_shorts$", norm_tag(t))
            for t in out
        )
        has_suit = any(re.match(r"^(bodysuit|latex_bodysuit|leotard|catsuit)$", norm_tag(t)) for t in out)
        has_robe = any(re.match(r"^(hanfu|robe|smock|cloak)$", norm_tag(t)) for t in out)
        has_towel = any(re.match(r"^(naked_towel|towel)$", norm_tag(t)) or re.search(r"naked_towel", norm_tag(t)) for t in out)
        has_swim = any(re.search(r"bikini|swimsuit", norm_tag(t)) and "aside" not in norm_tag(t) for t in out)
        has_curtain = any(re.match(r"^(pelvic_curtain|naked_tabard|loincloth)$", norm_tag(t)) for t in out)
        if not access:
            if has_curtain:
                out.append("pelvic_curtain_aside")
            elif has_dress:
                out.append("dress_lift")
            elif has_skirt:
                out.append("skirt_lift")
            elif has_pants:
                out.append("pants_down")
            elif has_shorts:
                out.append("shorts_aside")
            elif has_suit:
                out.append("clothing_aside")
            elif has_robe:
                out.append("clothes_lift")
            elif has_yukata:
                out.append("clothes_lift")
            elif has_towel:
                out.append("towel_slip")
            elif has_swim:
                out.append(swim_access_tag(out))
        if any(re.match(r"^(medium_shot|upper_body|portrait)$", norm_tag(t)) for t in out):
            out = [t for t in out if not re.match(r"^(medium_shot|upper_body|portrait)$", norm_tag(t))]
            if not any(re.match(r"^(cowboy_shot|full_body)$", norm_tag(t)) for t in out):
                out.append("cowboy_shot" if random.random() < 0.75 else "full_body")

    # yukata/kimono is a wrapped robe — shirt_lift is a western shirt cue (paints lingerie)
    if any(re.match(r"^(yukata|kimono|furisode)$", norm_tag(t)) for t in out):
        if any(norm_tag(t) == "shirt_lift" for t in out):
            out = [t for t in out if norm_tag(t) != "shirt_lift"]
            if not any(norm_tag(t) == "clothes_lift" for t in out):
                out.append("clothes_lift")

    # covering_crotch vs presenting genitals / toys / crotch acts
    if any(
        re.search(
            r"presenting_pussy|spread_pussy|spreading_own|object_insertion|^dildo$|vibrator|"
            r"masturb|fingering|riding_dildo",
            norm_tag(t),
        )
        for t in out
    ):
        out = [t for t in out if norm_tag(t) != "covering_crotch"]

    # naked_shirt / naked_sweater / naked_tabard = wearing only that garment
    out = apply_naked_only_attire(out)

    # Swimwear wins over nude_cover
    if any(re.search(r"swimsuit|bikini|slingshot", norm_tag(t)) for t in out):
        out = [t for t in out if norm_tag(t) != "nude_cover"]

    # One framing / camera shot
    _SHOTS = {
        "cowboy_shot",
        "medium_shot",
        "upper_body",
        "full_body",
        "portrait",
        "close-up",
        "wide_shot",
        "over-the-shoulder_shot",
    }
    found_shots = [t for t in out if norm_tag(t) in _SHOTS]
    if len(found_shots) > 1:
        keep_sh = norm_tag(found_shots[0])
        out = [t for t in out if norm_tag(t) not in _SHOTS or norm_tag(t) == keep_sh]

    # Aesthetics: tight frames fight detailed backgrounds — blur them instead
    keys_t = [norm_tag(t) for t in out]
    tight = any(k in ("portrait", "close-up", "close_up", "upper_body") for k in keys_t)
    if tight:
        out = [
            t
            for t in out
            if not re.match(
                r"^(detailed_background|beautiful_detailed_background|scenery|layered_depth|tree|trees|grass|flower_field|skyline)$",
                norm_tag(t),
            )
        ]
        has_treatment = any(
            re.search(
                r"blurry_background|depth_of_field|bokeh|simple_background|white_background|black_background|"
                r"grey_background|gray_background",
                norm_tag(t),
            )
            for t in out
        )
        if not has_treatment:
            out.append("blurry_background")

    # ahegao XOR glaring
    if any(norm_tag(t) == "ahegao" for t in out):
        out = [t for t in out if norm_tag(t) != "glaring"]

    # Heavy faces only with climax cues — fingering/sex/flashing stay light.
    # SFW open_mouth / tears / tongue_out stay (surprised, crying, playful).
    blob_face = " ".join(norm_tag(t) for t in out)
    if not re.search(
        r"orgasm|squirting|squirt|female_ejaculation|fucked_silly|bukkake|cum_in_|projectile_cum",
        blob_face,
    ):
        nsfw_face_ctx = re.search(
            r"vaginal|anal|fellatio|paizuri|fingering|masturb|clothed_sex|\bsex\b|dildo|vibrator|"
            r"nude|topless|bottomless|flashing|exhibition|breasts_out|handjob|cunnilingus|"
            r"orgasm|ejaculation|squirting|bukkake|cum_|after_sex|pussy|penis|stripping|undressing",
            blob_face,
        )
        _always_heavy = (
            r"^(ahegao|orgasm|orgasm_face|rolling_eyes|cross-eyed|fucked_silly|ecstatic|"
            r"moaning|pleading_eyes|screaming|afterglow|empty_eyes|crazy_eyes|heart-shaped_pupils)$"
        )
        _nsfw_heavy = r"^(tongue_out|saliva|open_mouth|tears|crying)$"
        _drop = f"(?:{_always_heavy})|(?:{_nsfw_heavy})" if nsfw_face_ctx else _always_heavy
        dropped_heavy = any(re.match(_drop, norm_tag(t)) for t in out)
        out = [t for t in out if not re.match(_drop, norm_tag(t))]
        if dropped_heavy and not any(
            re.match(r"^(blush|aroused|embarrassed|flustered|parted_lips|half-closed_eyes|biting_own_lip)$", norm_tag(t))
            for t in out
        ):
            out.append("blush")

    # underwear_only: either already undressed, or stripping (keep clothes)
    if any(norm_tag(t) == "underwear_only" for t in out):
        if any(re.match(r"^(completely_nude|nude)$", norm_tag(t)) for t in out):
            out = [t for t in out if norm_tag(t) != "underwear_only"]
        elif any(re.search(r"stripping|undressing|clothes_lift|shirt_lift", norm_tag(t)) for t in out):
            out = [t for t in out if norm_tag(t) != "underwear_only"]
        elif any(
            re.search(r"kimono|yukata|furisode|bikini|swimsuit|(?:^|_)dress$|_dress$", norm_tag(t))
            for t in out
        ):
            out = [t for t in out if norm_tag(t) != "underwear_only"]
        else:
            out = [
                t
                for t in out
                if not re.search(
                    r"jersey|hoodie|sweater|blouse|shirt|shorts|pants|jeans|skirt|dress|coat|jacket",
                    norm_tag(t),
                )
            ]

    # crotch-hand acts: not stomach, not a bouquet
    if any(
        re.search(
            r"masturbat|fingering|object_insertion|using_vibrator|riding_dildo|hand_on_own_crotch|spreading_own|presenting_pussy",
            norm_tag(t),
        )
        for t in out
    ):
        out = [
            t
            for t in out
            if not re.match(r"^(hand_on_own_stomach|hands_on_own_stomach|bouquet|veil)$", norm_tag(t))
        ]

    # onsen: towel/steam, not bedroom curtains/lamp or street pants; towel wins nude_cover
    if any(re.search(r"onsen|bathhouse|hot_spring", norm_tag(t)) for t in out):
        out = [
            t
            for t in out
            if keep_role_tag(t)
            or (
                not re.match(r"^(curtains|curtain|lamp|bedside_lamp)$", norm_tag(t))
                and (not ONSEN_LINGERIE.search(norm_tag(t)) or keep_scoped_tag(t))
            )
        ]
        if any(norm_tag(t) == "towel" for t in out):
            out = [t for t in out if norm_tag(t) != "nude_cover"]

    # Solo 1girl: never a second copy of the same girl (clone / yuri leak / mirror)
    blob_solo = " ".join(norm_tag(t) for t in out)
    solo_girl = (
        re.search(r"\bsolo\b", blob_solo)
        and re.search(r"\b1girl\b", blob_solo)
        and not re.search(r"\b1boy\b|\b2boys\b|\bcouple\b", blob_solo)
    )
    if solo_girl:
        out = [
            t
            for t in out
            if not re.match(
                r"^(2girls|multiple_girls|twins|clone|yuri|identical_girls|extra_girls)$",
                norm_tag(t),
            )
            and not (norm_tag(t) == "looking_at_mirror" and not _KEEP_MIRRORS)
        ]

    # Glass / mirrors render poorly — keep water reflection
    if any(norm_tag(t) == "against_glass" for t in out):
        out = [t for t in out if norm_tag(t) != "against_glass"]
        if not any(norm_tag(t) == "against_wall" for t in out):
            out.append("against_wall")
    if not _KEEP_MIRRORS:
        out = [t for t in out if not _MIRROR_TAG_RE.match(norm_tag(t))]
    if not any(_WATERISH_RE.search(norm_tag(t)) or norm_tag(t) == "water_reflection" for t in out):
        out = [t for t in out if norm_tag(t) != "reflection"]
    # lamp / candle props and candlelight — user asked to avoid
    out = [
        t
        for t in out
        if not re.match(
            r"^(lamp|bedside_lamp|oil_lamp|desk_lamp|table_lamp|floor_lamp|candles|candle|candlelight)$",
            norm_tag(t),
        )
    ]

    # panties vs completely_nude (aside/pull stay; pantyhose is not panties)
    if any(norm_tag(t) in ("completely_nude", "nude") for t in out):
        out = [
            t
            for t in out
            if "pantyhose" in norm_tag(t)
            or not re.search(r"panties|(?:^|_)panty(?:$|_)", norm_tag(t))
            or re.search(r"aside|pull", norm_tag(t))
        ]

    # House-plant / lived-in pack does not belong in wet rooms, gyms, libraries, thrones
    blob_h = " ".join(norm_tag(t) for t in out)
    if re.search(
        r"onsen|bathhouse|bathtub|bathroom|shower|library|gym|throne|church|arcade|nightclub|laboratory",
        blob_h,
    ):
        out = [
            t
            for t in out
            if not re.match(r"^(plant|clutter|cozy|lived-in|wooden_floor)$", norm_tag(t))
        ]
    if re.search(r"moonlight|full_moon", blob_h) and not re.search(r"\bstreet\b|cityscape|alley|rooftop", blob_h):
        out = [t for t in out if not re.match(r"^(street_lights|city_lights|streetlight)$", norm_tag(t))]

    # Junk / non-Danbooru mush
    out = [
        t
        for t in out
        if not re.match(
            r"^(over-shoulder_gaze|looking_at_phone|lived-in|cozy|clutter|layered_depth)$",
            norm_tag(t),
        )
    ]

    # Nude XOR flashing XOR street clothes
    nude = any(re.match(r"^(completely_nude|nude)$", norm_tag(t)) for t in out)
    if nude:
        out = [
            t
            for t in out
            if not re.match(
                r"^(flashing|upskirt|skirt_lift|clothes_lift|lingerie_only|smock|suit|necktie|hakama|miko|"
                r"cape|cloak|capelet|shield|apron|naked_apron|naked_sweater|naked_tabard|naked_shirt)$",
                norm_tag(t),
            )
            and not re.search(r"_shirt$|_skirt$|_pants$|_jacket$", norm_tag(t))
            and not CUTOUT_OR_SLIT_RE.search(norm_tag(t))
        ]
        # towel or nude, not both
        if any(re.match(r"^(naked_towel|towel)$", norm_tag(t)) for t in out):
            out = [t for t in out if not re.match(r"^(naked_towel|towel)$", norm_tag(t))]

    if any(norm_tag(t) == "lingerie_only" for t in out):
        outer_on = any(
            "lingerie" not in norm_tag(t)
            and re.search(
                r"bikini|swimsuit|(?:^|_)dress$|_dress$|kimono|yukata|furisode|"
                r"(?:^|_)shorts$|_shorts$|(?:^|_)jeans$|(?:^|_)pants$|_pants$|(?:^|_)skirt$|_skirt$",
                norm_tag(t),
            )
            for t in out
        )
        if outer_on:
            out = [t for t in out if norm_tag(t) != "lingerie_only"]
        else:
            out = [
                t
                for t in out
                if not re.match(
                    r"^(miko|hakama|red_hakama|white_shirt|robe|black_robe|smock|suit|necktie|staff)$",
                    norm_tag(t),
                )
            ]

    if any(re.match(r"^(naked_shirt|naked_sweater|naked_tabard)$", norm_tag(t)) for t in out):
        out = [
            t
            for t in out
            if not re.match(r"^(robe|black_robe|hat|staff|coat|jacket)$", norm_tag(t))
        ]

    # One primary body: sex-floor pose beats idle sit/lean
    # leaning_on_object is a modifier, not a primary body (needs a desk/tree/wall)
    sex_pose_now = any(
        norm_tag(t) in _set(load_rules().get("exclusiveSexPos"))
        or norm_tag(t) in _set(load_rules().get("realSexActs"))
        for t in out
    )
    bodies = [
        t
        for t in out
        if not (
            sex_pose_now
            and re.match(r"^(leaning_forward|leaning_back|leaning_to_the_side)$", norm_tag(t))
        )
        and re.match(
            r"^(standing|sitting|lying|on_back|on_side|on_stomach|all_fours|kneeling|squatting|"
            r"seiza|wariza|yokozuwari|reclining|bent_over|straddling|leaning|leaning_on_rail|"
            r"leaning_to_the_side|leaning_forward|leaning_back|fighting_stance|dynamic_pose|"
            r"superhero_landing|contrapposto|jumping|running|on_one_knee|crouching|"
            r"arched_back|floating|walking|stretching|twisted_torso|standing_on_one_leg)$",
            norm_tag(t),
        )
    ]
    if len(bodies) > 1:
        riding = any(re.match(r"^(riding_dildo|dildo_riding)$", norm_tag(t)) for t in out)
        rank = (
            ("straddling", "sitting", "squatting", "kneeling", "on_back", "all_fours", "standing")
            if riding
            else (
                "on_back",
                "all_fours",
                "bent_over",
                "straddling",
                "kneeling",
                "wariza",
                "yokozuwari",
                "seiza",
                "sitting",
                "lying",
                "fighting_stance",
                "superhero_landing",
                "dynamic_pose",
                "jumping",
                "running",
                "on_one_knee",
                "crouching",
                "contrapposto",
                "arched_back",
                "floating",
                "leaning",
                "leaning_forward",
                "leaning_back",
                "leaning_to_the_side",
                "walking",
                "stretching",
                "twisted_torso",
                "standing_on_one_leg",
                "standing",
            )
        )
        keys = [norm_tag(t) for t in bodies]
        prefer = next((k for k in rank if k in keys), keys[0])
        out = [
            t
            for t in out
            if t not in bodies or norm_tag(t) == prefer
        ]
        if prefer == "on_back":
            out = [t for t in out if not re.match(r"^(from_behind)$", norm_tag(t))]

    out = vary_held_character_props(out)

    out = _scene_hygiene(out)
    out = strip_scene_leftovers(out)
    out = apply_parity_extras(out)

    # Specific color garment wins over generic (orange_sweater > sweater)
    specs = {norm_tag(t) for t in out}
    out = [
        t
        for t in out
        if not (
            (norm_tag(t) == "sweater" and any(k.endswith("_sweater") for k in specs))
            or (norm_tag(t) == "skirt" and any(k.endswith("_skirt") for k in specs))
            or (norm_tag(t) == "dress" and any(k.endswith("_dress") for k in specs))
            or (norm_tag(t) == "shirt" and any(k.endswith("_shirt") for k in specs))
        )
    ]
    # Armour worn over a dress is one outfit, not two
    if "armor" in specs and "dress" in {norm_tag(t) for t in out}:
        out = uniq(["armored_dress" if norm_tag(t) == "dress" else t for t in out if norm_tag(t) != "armor"])

    out = _partner_scene_hygiene(out)
    out = apply_partner_clothes(out, warnings)
    out = ensure_paizuri_chest(out)
    out = apply_naked_only_attire(out)
    out = pair_animal_ears_and_tails(out)
    out = ensure_lean_support(out)
    if any(norm_tag(t) == "panty_peek" for t in out):
        if any(re.match(r"^(completely_nude|nude|no_panties|bottomless)$", norm_tag(t)) for t in out) or not any(
            re.search(r"panties|skirt|dress|china_dress|pelvic_curtain", norm_tag(t)) for t in out
        ):
            out = [t for t in out if norm_tag(t) != "panty_peek"]
    out = keep_first_place(out)
    keys_after_place = [norm_tag(t) for t in out]
    if "bedroom" in keys_after_place or "on_bed" in keys_after_place or "hotel_room" in keys_after_place:
        if "cafe" not in keys_after_place:
            out = [t for t in out if norm_tag(t) not in ("coffee", "coffee_cup", "latte", "cream")]
        out = [
            t
            for t in out
            if not re.match(
                r"^(weights|statue|hall|fireworks|sci-fi|disco_lights|gate|handrail)$",
                norm_tag(t),
            )
        ]
        if "church" not in keys_after_place and "chapel" not in keys_after_place:
            out = [t for t in out if norm_tag(t) not in ("veil", "bouquet")]
    if "dungeon" in keys_after_place:
        out = [t for t in out if not re.match(r"^(leaf|flower|window_light)$", norm_tag(t))]
    if any(k in ("beach", "ocean", "lake") for k in keys_after_place) and "pool" not in keys_after_place:
        out = [t for t in out if norm_tag(t) != "against_wall"]
    out = keep_first_outfit_family(out)
    out = strip_canon_costume_clash(out)
    out = strip_orphan_fabrics(out)
    out = strip_offplace_swimwear(out)
    out = recolor_clothes_off_palette(out)
    out = strip_spoken_fx(out)
    out = repair_camera_grammar(out)
    return finish_tags(out)


def repair_camera_grammar(tags: list[str]) -> list[str]:
    """One readable shot. Drop combinations the last sessions kept shipping.

    heart_hands in profile, a hip pose while floating, from_below plus
    low_angle, and holding_food on a rooftop all read as an unstaged roll.
    """
    out = list(tags or [])

    def keys() -> set[str]:
        return {norm_tag(t) for t in out}

    front = {
        "heart_hands",
        "hands_on_own_shoulders",
        "peace_sign",
        "double_v",
        "salute",
        "thumbs_up",
    }
    side_angles = {"profile", "from_behind", "from_side"}
    ks = keys()
    if "v" in ks:
        front = set(front)
        front.add("v")
    if ks & front and ks & side_angles:
        out = [t for t in out if norm_tag(t) not in side_angles]
        ks = keys()
    floor_arms = {"hand_on_own_hip", "hands_on_hips", "hands_in_pockets", "hands_on_own_shoulders"}
    floor_body = {"lying", "on_back", "on_stomach", "on_side", "floating", "swimming", "reclining"}
    if ks & floor_arms and ks & floor_body:
        out = [t for t in out if norm_tag(t) not in floor_arms]
        ks = keys()
    if "standing" in ks and ks & {"floating", "swimming"}:
        out = [t for t in out if norm_tag(t) != "standing"]
        ks = keys()
    if "from_below" in ks and "low_angle" in ks:
        out = [t for t in out if norm_tag(t) != "low_angle"]
        ks = keys()
    if "from_above" in ks and "high_angle" in ks:
        out = [t for t in out if norm_tag(t) != "high_angle"]
        ks = keys()
    if "profile" in ks and "from_side" in ks:
        out = [t for t in out if norm_tag(t) != "from_side"]
        ks = keys()
    wild_food = {"rooftop", "mountain", "landscape", "black_background", "space_station", "underwater"}
    food_ok = {"cafe", "restaurant", "kitchen", "table", "dining_table", "plate"}
    if "holding_food" in ks and (ks & wild_food) and not (ks & food_ok):
        out = [t for t in out if norm_tag(t) != "holding_food"]
        ks = keys()
    leg_point = any(re.search(r"fishnet|thighhigh|pantyhose|miniskirt|microskirt|short_shorts", k) for k in ks)
    if leg_point:
        out = [
            "cowboy_shot" if norm_tag(t) in {"portrait", "close-up", "close_up"} else t
            for t in out
        ]
    return out


def _scene_hygiene(tags: list[str]) -> list[str]:
    """Clothes / pose / act XOR from recent generations (lingerie+no_panties, bodysuit+upskirt…)."""
    out = list(tags or [])
    keys = [norm_tag(t) for t in out]
    blob = " ".join(keys)

    def _is_worn_panty(k: str) -> bool:
        if "pantyhose" in k:
            return False
        return bool(re.search(r"panties|(?:^|_)panty(?:$|_)", k))

    # no_panties XOR worn panties (never pantyhose)
    if "no_panties" in keys:
        out = [
            t
            for t in out
            if not _is_worn_panty(norm_tag(t)) or re.search(r"aside|pull|no_panties", norm_tag(t))
        ]

    # topless = bare chest — bra tags fight it (undressing may pass through bras)
    if any(re.match(r"^topless(?:_female)?$", norm_tag(t)) for t in out) and not re.search(
        r"undressing|stripping", blob
    ):
        out = [t for t in out if not re.match(r"^(?:[a-z]+_)?bra$|^bra_lift$", norm_tag(t))]

    # Exposed-crotch acts vs worn panties: presenting/spreading reads wrong over fabric.
    # Exhibitionism no longer skips the check — bare genitals over worn panties is
    # wrong even when flashing; hard+tease strips exhibitionism later anyway.
    if re.search(
        r"presenting_pussy|presenting_anus|spreading_own_pussy|spread_pussy|(?<![_a-z])pussy(?![_a-z])|"
        r"vaginal|anal",
        blob,
    ):
        keys_now = [norm_tag(t) for t in out]
        has_access = bool(re.search(r"aside|pull|no_panties|bottomless", blob)) or any(
            k in ("completely_nude", "nude") for k in keys_now
        )
        if not has_access:
            out = [t for t in out if not _is_worn_panty(norm_tag(t))]
            add_aside = swim_access_tag(out)
            if not any(norm_tag(t) == add_aside for t in out):
                out.append(add_aside)

    # Skirt acts need a skirt / dress (do not treat "upskirt" as a garment)
    def _is_skirt_garment(k: str) -> bool:
        return bool(
            re.match(r"^(skirt|miniskirt|hakama|kilt)$", k)
            or re.search(r"_skirt$", k)
            or re.match(r"^(dress|sundress|gown|dirndl|peplos|yukata|kimono|china_dress|qipao|cheongsam)$", k)
            or re.search(r"_dress$", k)
        )

    has_skirt = any(_is_skirt_garment(norm_tag(t)) for t in out)
    if any(re.match(r"^(upskirt|skirt_lift|pantyshot)$", norm_tag(t)) for t in out) and not has_skirt:
        out = [t for t in out if not re.match(r"^(upskirt|skirt_lift|pantyshot)$", norm_tag(t))]

    # dress_lift needs a dress
    has_dress = any(
        re.match(r"^(dress|sundress|gown|dirndl|china_dress|qipao|cheongsam|peplos)$", norm_tag(t))
        or re.search(r"_dress$", norm_tag(t))
        for t in out
    )
    if any(norm_tag(t) == "dress_lift" for t in out) and not has_dress:
        out = [t for t in out if norm_tag(t) != "dress_lift"]

    # supporting_weight is a carry / stand — not lying or using a toy
    if re.search(r"on_back|lying|reclining|using_vibrator|riding_dildo|masturb|fingering|\bsex\b|vaginal|anal", blob):
        out = [
            t
            for t in out
            if not re.match(r"^(supporting_weight|princess_carry|carrying|carried|lifted_by_another)$", norm_tag(t))
        ]

    # Solo 1girl never keeps male_masturbation
    solo_girl = (
        re.search(r"\b1girl\b", blob)
        and not re.search(r"\b1boy\b|\b2boys\b|\bcouple\b", blob)
    )
    if solo_girl and "male_masturbation" in keys:
        out = [t for t in out if norm_tag(t) != "male_masturbation"]
        if not any(norm_tag(t) == "female_masturbation" for t in out):
            out.append("female_masturbation")

    # One sex act: hard wins over stacked flashing/upskirt (keep skirt_lift as access)
    hard = any(
        re.search(
            r"riding_dildo|using_vibrator|object_insertion|masturb|fingering|spreading_own|"
            r"vaginal|anal|(?<![_a-z])sex(?![_a-z])",
            k,
        )
        for k in keys
    )
    tease = any(re.match(r"^(flashing|exhibitionism|upskirt)$", k) for k in keys)
    if hard and tease:
        out = [t for t in out if not re.match(r"^(flashing|exhibitionism|upskirt)$", norm_tag(t))]

    # Hands busy with the act — drop idle / wrong-target arm poses (three arms)
    _IDLE_BUSY = (
        r"^(hand_on_own_knee|hands_on_own_knees|hands?_on_own_chest|hands_on_own_ass|"
        r"hand_on_own_ass|hand_on_own_cheek|hands_on_own_cheeks|between_breasts|"
        r"reaching|propping_up|arm_up|arms_behind_back|arms_behind_head|"
        r"arms_crossed|hands_on_hips|hands_on_own_head|arms_up|open_hands|open_hand|"
        r"clenched_hands|waving|peace_sign|hand_on_own_leg|hands_on_own_legs|"
        r"hand_on_own_stomach|hands_on_own_stomach|grabbing_own_breast|grabbing_own_breasts|"
        r"hands_on_own_breasts|self_breast_suck|self_fondle|nipple_tweak|nipple_stimulation|"
        r"breast_grab|grabbing_own_ass|hand_on_own_face|hands_on_own_face|holding_fan|fan)$"
    )
    if any(re.search(r"masturb|fingering|riding_dildo|using_vibrator|object_insertion|spreading_own", k) for k in keys):
        out = [t for t in out if not re.match(_IDLE_BUSY, norm_tag(t))]
    # Vibrator must be in a hand — drop competing grabs
    if any(re.match(r"^(using_vibrator|holding_vibrator)$", norm_tag(t)) for t in out):
        out = [
            t
            for t in out
            if not re.search(
                r"grabbing_own_breast|grabbing_own_ass|hands_on_own_ass|hand_on_own_cheek|reaching|between_breasts|"
                r"hand_on_own_leg|hands_on_own_stomach",
                norm_tag(t),
            )
        ]
        if not any(norm_tag(t) == "holding_vibrator" for t in out):
            out.append("holding_vibrator")

    # One costume family — first garment in the list wins
    families = [
        ("yukata", re.compile(r"^(yukata|kimono|furisode|obi|jinbei)$")),
        ("greek", re.compile(r"^(peplos|toga|chiton|laurel_crown)$")),
        ("maid", re.compile(r"^(maid|maid_headdress)$")),
        ("android", re.compile(r"^(mechanical_parts|joints|cyborg|android|robot_joints)$")),
        ("lab", re.compile(r"^(lab_coat|goggles|safety_goggles)$")),
        ("school", re.compile(r"^(serafuku|school_uniform)$")),
        ("apron", re.compile(r"^(naked_apron)$")),
        ("china", re.compile(r"^(china_dress|qipao|cheongsam|red_china_dress)$")),
        ("dirndl", re.compile(r"^(dirndl)$")),
        ("bodysuit", re.compile(r"^(bodysuit|latex_bodysuit|leotard|catsuit)$")),
    ]
    present = []
    for name, cre in families:
        if any(cre.match(norm_tag(t)) for t in out):
            present.append((name, cre))
    if len(present) > 1:
        keep_re = present[0][1]
        drop_res = [cre for _, cre in present[1:]]
        out = [t for t in out if not any(cre.match(norm_tag(t)) for cre in drop_res)]

    # Rooftop is not a forest
    if re.search(r"\brooftop\b", blob):
        out = [t for t in out if not re.match(r"^(tree|trees|grass|meadow|flower_field)$", norm_tag(t))]

    # lingerie_only is underwear, not a uniform + coat — drop it when a real outer garment is on
    if any(norm_tag(t) == "lingerie_only" for t in out):
        outer_on = any(
            "lingerie" not in norm_tag(t)
            and re.search(
                r"bikini|swimsuit|(?:^|_)dress$|_dress$|kimono|yukata|furisode|"
                r"(?:^|_)shorts$|_shorts$|(?:^|_)jeans$|(?:^|_)pants$|_pants$|(?:^|_)skirt$|_skirt$",
                norm_tag(t),
            )
            for t in out
        )
        if outer_on:
            out = [t for t in out if norm_tag(t) != "lingerie_only"]
        else:
            out = [
                t
                for t in out
                if not re.match(
                    r"^(serafuku|school_uniform|coat|scarf|jacket|hoodie|miko|hakama)$",
                    norm_tag(t),
                )
            ]

    # One front-on camera (from_behind / above stay — sex shots add them later)
    angles = [
        t
        for t in out
        if re.match(
            r"^(straight-on|from_side|profile|three-quarter_view|from_below|from_above|dutch_angle|high_angle|low_angle)$",
            norm_tag(t),
        )
    ]
    if len(angles) > 1:
        keep = norm_tag(angles[0])
        out = [t for t in out if t not in angles or norm_tag(t) == keep]

    # completely_nude wins over bare "nude"
    if any(norm_tag(t) == "completely_nude" for t in out):
        out = [t for t in out if norm_tag(t) != "nude"]

    # looking_back does not work on_back
    if any(norm_tag(t) == "on_back" for t in out):
        out = [t for t in out if norm_tag(t) != "looking_back"]

    # glare fights a soft NSFW face
    if any(re.match(r"^(blush|flustered|aroused|embarrassed|parted_lips)$", norm_tag(t)) for t in out):
        out = [t for t in out if norm_tag(t) != "glaring"]

    # underwater is not a windy sunset, a bathtub, or sitting on the sea floor
    if any(re.search(r"underwater|under_water", norm_tag(t)) for t in out):
        out = [
            t
            for t in out
            if (_KEEP_MIRRORS and _MIRROR_TAG_RE.match(norm_tag(t)))
            or not re.match(
                r"^(wind|golden_hour|sunlight|dappled_sunlight|wariza|seiza|yokozuwari|"
                r"kneeling|sitting|standing|bathtub|bathroom|mirror|looking_at_mirror|"
                r"god_rays|light_rays|clouds)$",
                norm_tag(t),
            )
        ]
        if not any(re.match(r"^(floating|swimming|on_back|spread_legs)$", norm_tag(t)) for t in out):
            out.append("floating")

    out = [t for t in out if norm_tag(t) not in ("alone", "moody_atmosphere")]

    out = _bind_isolated_toys(out)
    out = _bind_drinking(out)
    if any(norm_tag(t) == "hands_in_pockets" for t in out):
        has_pockets = any(
            re.search(r"pants|jeans|shorts|jacket|hoodie|coat|blazer|(?:^|_)suit$|cardigan", norm_tag(t))
            for t in out
        )
        if not has_pockets:
            out = [t for t in out if norm_tag(t) != "hands_in_pockets"]
    if any(norm_tag(t).startswith("leaning") for t in out) and any(
        re.match(r"^(walking|running)$", norm_tag(t)) for t in out
    ):
        out = [t for t in out if not re.match(r"^(walking|running)$", norm_tag(t))]
    out = _lock_riding_pose(out)

    # Completely nude: no bra_lift / clothes_lift leftovers
    if any(re.match(r"^(completely_nude|nude)$", norm_tag(t)) for t in out):
        out = [
            t
            for t in out
            if not re.match(
                r"^(bra_lift|shirt_lift|clothes_lift|skirt_lift|dress_lift|panty_pull|"
                r"lifting_own_clothes|pulling_own_clothes)$",
                norm_tag(t),
            )
        ]

    # on_back faces up — from_behind camera is the wrong side
    if any(norm_tag(t) == "on_back" for t in out):
        out = [t for t in out if norm_tag(t) != "from_behind"]

    # Spreading / fingering in swimwear needs the bottoms aside (one-piece ≠ bikini)
    if any(re.search(r"spreading_own|fingering|masturb|riding_dildo|using_vibrator", norm_tag(t)) for t in out):
        if any(re.search(r"bikini|swimsuit", norm_tag(t)) for t in out) and not any(
            re.search(r"aside|bottomless|no_panties|completely_nude|^nude$", norm_tag(t)) for t in out
        ):
            aside = swim_access_tag(out)
            if not any(norm_tag(t) == aside for t in out):
                out.append(aside)

    # naked_towel is the outfit
    if any(norm_tag(t) == "naked_towel" for t in out):
        out = [
            t
            for t in out
            if norm_tag(t) == "naked_towel"
            or not re.search(r"shirt|blouse|skirt|dress|pants|jeans|hoodie|jacket|stocking|pantyhose", norm_tag(t))
        ]

    # Studio / plain bg is not a forest or a moonlit street
    if any(
        re.match(
            r"^(simple_background|studio|white_background|black_background|grey_background|gray_background)$",
            norm_tag(t),
        )
        for t in out
    ) and not any(re.match(r"^(microphone|headphones|recording_studio)$", norm_tag(t)) for t in out):
        out = [
            t
            for t in out
            if not re.match(
                r"^(tree|trees|grass|meadow|flower_field|scenery|moonlight|full_moon|"
                r"dappled_sunlight|wind|rain|clouds|crowd|crowds)$",
                norm_tag(t),
            )
        ]

    # Junk / non-Danbooru mush
    out = [t for t in out if not re.match(r"^(dynamic_angle|atmospheric)$", norm_tag(t))]

    # Bikini is a top — topless fights it
    if any(re.search(r"bikini|swimsuit", norm_tag(t)) for t in out):
        out = [t for t in out if norm_tag(t) != "topless"]

    crotch_now = any(
        re.search(
            r"riding_dildo|dildo_riding|using_vibrator|object_insertion|fingering|spreading_own|masturb",
            norm_tag(t),
        )
        for t in out
    )
    # Crowd + genital act = extra people / extra limbs
    if crotch_now:
        out = [t for t in out if not re.match(r"^(crowd|crowds|crowded)$", norm_tag(t))]

    # Solo standing fingering from_behind reads as a second person
    if crotch_now and solo_girl:
        if any(norm_tag(t) == "standing" for t in out) and any(norm_tag(t) == "from_behind" for t in out):
            if not any(re.match(r"^(all_fours|bent_over|presenting)$", norm_tag(t)) for t in out):
                out = [t for t in out if norm_tag(t) != "from_behind"]

    # spreading_own_pussy is a front view. from_behind hides the act and
    # the body collapses into a flesh blur (Velma 00009).
    front_spread = any(
        re.match(r"^(spreading_own_pussy|spread_pussy|half-spread_pussy)$", norm_tag(t)) for t in out
    )
    rear_body = any(
        re.match(r"^(all_fours|bent_over|doggystyle|sex_from_behind|prone_bone)$", norm_tag(t)) for t in out
    )
    if front_spread and any(norm_tag(t) == "from_behind" for t in out) and not rear_body:
        out = [t for t in out if norm_tag(t) != "from_behind"]
    if (
        any(norm_tag(t) == "from_behind" for t in out)
        and any(norm_tag(t) == "biting_own_lip" for t in out)
        and not any(norm_tag(t) == "looking_back" for t in out)
    ):
        out = [t for t in out if norm_tag(t) != "biting_own_lip"]

    # Towel covering a genital act needs a slip
    if crotch_now and any(re.match(r"^(naked_towel|towel)$", norm_tag(t)) for t in out):
        if not any(norm_tag(t) == "towel_slip" for t in out):
            out.append("towel_slip")

    # m_legs is a supine M-shape — not sitting / standing / kneeling
    if any(norm_tag(t) == "m_legs" for t in out):
        if any(re.match(r"^(sitting|squatting|standing|kneeling|straddling)$", norm_tag(t)) for t in out):
            out = [t for t in out if norm_tag(t) != "m_legs"]
        elif not any(re.match(r"^(on_back|lying|reclining)$", norm_tag(t)) for t in out):
            out.append("on_back")

    # A microphone names the booth. Worn headphones do not.
    if any(norm_tag(t) == "microphone" for t in out) or any("recording" in norm_tag(t) for t in out):
        out = [t for t in out if norm_tag(t) != "studio"]
        if not any(norm_tag(t) == "recording_studio" for t in out):
            out.append("recording_studio")
        if not any(norm_tag(t) == "indoors" for t in out):
            out.append("indoors")
    # Lingerie and swim rolls were landing on the same booth postcard.
    if current_outfit_scope() in ("swimwear", "lingerie") and (
        any(norm_tag(t) in ("microphone", "recording_studio") for t in out)
        or any("recording" in norm_tag(t) for t in out)
    ):
        out = [
            t
            for t in out
            if norm_tag(t) not in ("microphone", "headphones", "recording_studio", "studio")
            and "recording" not in norm_tag(t)
        ]

    # underwear_only is lingerie, not a bikini / kimono / dress
    if any(
        re.search(r"bikini|swimsuit|kimono|yukata|furisode|(?:^|_)dress$|_dress$", norm_tag(t))
        for t in out
    ):
        out = [t for t in out if norm_tag(t) != "underwear_only"]
    if any(
        re.search(r"bikini|swimsuit|(?:^|_)dress$|_dress$|kimono|yukata", norm_tag(t)) for t in out
    ):
        out = [t for t in out if norm_tag(t) != "nude_cover"]

    has_shorts = any(
        (
            re.match(r"^(shorts|denim_shorts|bike_shorts|hotpants)$", norm_tag(t))
            or re.search(r"_shorts$", norm_tag(t))
        )
        and "aside" not in norm_tag(t)
        for t in out
    )
    if not has_shorts:
        out = [t for t in out if norm_tag(t) != "shorts_aside"]
    has_bra = any(re.search(r"(?:^|_)bra$", norm_tag(t)) for t in out)
    if not has_bra:
        out = [t for t in out if norm_tag(t) != "bra_lift"]
    if any(re.search(r"(?:^|_)(?:yukata|kimono|furisode)$", norm_tag(t)) for t in out) and not any(
        re.match(r"^(naked_tabard|tabard)$", norm_tag(t)) for t in out
    ):
        out = [t for t in out if not re.match(r"^(pelvic_curtain|breast_curtain)", norm_tag(t))]
    if any(re.match(r"^(upskirt|pantyshot)$", norm_tag(t)) for t in out):
        if any(re.match(r"^(medium_shot|upper_body|portrait|close-up)$", norm_tag(t)) for t in out):
            out = [
                t
                for t in out
                if not re.match(r"^(medium_shot|upper_body|portrait|close-up)$", norm_tag(t))
            ]
            if not any(re.match(r"^(cowboy_shot|full_body)$", norm_tag(t)) for t in out):
                out.append("cowboy_shot")
    if (
        any(norm_tag(t) == "from_behind" for t in out)
        and any(norm_tag(t) == "looking_at_viewer" for t in out)
        and not any(norm_tag(t) == "looking_back" for t in out)
    ):
        out.append("looking_back")

    if any(norm_tag(t) == "leaning_forward" for t in out):
        out = [t for t in out if norm_tag(t) != "arms_behind_back"]

    out = _settle_looking_back(out)
    # looking_back is over-the-shoulder. A front camera with that gaze twists the neck.
    if any(norm_tag(t) == "looking_back" for t in out):
        if not any(
            re.match(r"^(from_behind|from_side|over-the-shoulder_shot)$", norm_tag(t)) for t in out
        ):
            out.append("from_behind")
        if not any(norm_tag(t) == "from_behind" for t in out):
            out = [t for t in out if norm_tag(t) != "looking_at_viewer"]
        out = [t for t in out if norm_tag(t) != "profile"]
        out = [t for t in out if not re.match(r"^(from_above|high_angle)$", norm_tag(t))]

    # Floor-sit poses need legs in frame — upper_body hides presenting / riding
    if any(re.match(r"^(yokozuwari|wariza|seiza)$", norm_tag(t)) for t in out):
        if any(re.match(r"^(upper_body|portrait|close-up)$", norm_tag(t)) for t in out):
            out = [t for t in out if not re.match(r"^(upper_body|portrait|close-up)$", norm_tag(t))]
            if not any(re.match(r"^(cowboy_shot|full_body)$", norm_tag(t)) for t in out):
                out.append("cowboy_shot")

    # holding_sex_toy + a crotch/present act while upright → ride it, don't display it unused
    if any(norm_tag(t) == "holding_sex_toy" for t in out) and any(
        re.search(
            r"masturb|fingering|object_insertion|presenting_pussy|presenting_anus|"
            r"spreading_own|^presenting$",
            norm_tag(t),
        )
        for t in out
    ):
        upright_now = any(
            re.match(r"^(sitting|squatting|straddling|wariza|yokozuwari|seiza)$", norm_tag(t)) for t in out
        )
        if upright_now:
            out = [t for t in out if norm_tag(t) != "holding_sex_toy"]
            if not any(re.match(r"^(riding_dildo|dildo_riding)$", norm_tag(t)) for t in out):
                out.append("riding_dildo")
            out = _lock_riding_pose(out)
        else:
            # standing presenting + a unused dildo in hand: drop the prop, keep the act
            out = [t for t in out if norm_tag(t) != "holding_sex_toy"]

    # festival fireworks light the scene — moonlight + snow paints a winter village
    if any(re.match(r"^(festival|fireworks)$", norm_tag(t)) for t in out):
        out = [
            t
            for t in out
            if not re.match(r"^(moonlight|snow|snowfall|blizzard|snowscape|snowing)$", norm_tag(t))
        ]

    # dungeon is a stone room, not a mountain deck or a bedroom
    if any(norm_tag(t) == "dungeon" for t in out):
        out = [
            t
            for t in out
            if not re.match(
                r"^(mountain|landscape|blue_sky|outdoors|on_bed|pillow|blanket|apron|naked_apron)$",
                norm_tag(t),
            )
        ]

    # bottomless is an open crotch — pantyhose/tights/panties fight it
    if any(norm_tag(t) == "bottomless" for t in out):
        out = [
            t
            for t in out
            if norm_tag(t) == "bottomless"
            or re.search(r"aside|pull", norm_tag(t))
            or not (
                re.match(r"^(pantyhose|tights|panties)$", norm_tag(t))
                or re.search(r"_pantyhose$|_tights$|_panties$", norm_tag(t))
            )
        ]

    # dress_lift under a coat never reads
    if any(norm_tag(t) == "dress_lift" for t in out) and any(
        re.search(r"riding_dildo|using_vibrator|masturb|fingering", norm_tag(t)) for t in out
    ):
        out = [t for t in out if not re.match(r"^(coat|jacket|trench_coat)$|_coat$|_jacket$", norm_tag(t))]

    # knees_to_chest is supine; wariza is sitting
    if any(norm_tag(t) == "wariza" for t in out) and any(norm_tag(t) == "knees_to_chest" for t in out):
        out = [t for t in out if norm_tag(t) != "knees_to_chest"]

    return stage_the_shot(out)


def _bind_drinking(tags: list[str]) -> list[str]:
    """Drinking needs a free hand and a cup — not arms_behind_head with no vessel."""
    out = list(tags or [])
    if not any(re.match(r"^(drinking|sipping)$", norm_tag(t)) for t in out):
        return out
    # A walk or a posed arm line already owns the hands. A cup on top of that splits the pose.
    if any(
        re.match(r"^(arms_at_sides|hands_on_own_knees|hand_on_own_knee|walking|running)$", norm_tag(t))
        for t in out
    ):
        return [
            t
            for t in out
            if not re.match(r"^(drinking|sipping|holding_cup|holding_bottle)$", norm_tag(t))
        ]
    out = [
        t
        for t in out
        if not re.match(
            r"^(arms_behind_head|arms_behind_back|hands_on_own_cheeks|hands_on_own_face|"
            r"covering_mouth|hands_in_pockets|arms_crossed|arms_up|hands_up|w_arms|"
            r"hands_on_own_head|hands_on_own_arms|hands_on_own_shoulders|hand_on_own_head|"
            r"hand_on_own_back|adjusting_hair)$",
            norm_tag(t),
        )
    ]
    out = [
        t
        for t in out
        if not re.match(
            r"^(pointing|writing|holding_phone|holding_book|reading|waving|peace_sign|adjusting_hair)$",
            norm_tag(t),
        )
    ]
    if not any(
        re.match(
            r"^(holding_cup|holding_bottle|wine_glass|champagne_flute|cup|mug|"
            r"coffee_cup|tea_cup|sake_cup|beer_mug)$",
            norm_tag(t),
        )
        for t in out
    ):
        out.append("holding_cup")
    return out


def _bind_isolated_toys(tags: list[str]) -> list[str]:
    """Toys must be used. Bare dildo/vibrator draws a prop on the floor."""
    out = list(tags or [])
    noun_re = re.compile(
        r"^(sex_toy|dildo|vibrator|hitachi_magic_wand|magic_wand|suction_cup_dildo|"
        r"rabbit_vibrator|egg_vibrator|bullet_vibrator|remote_control_vibrator|anal_vibrator)$"
    )
    use_re = re.compile(
        r"^(riding_dildo|dildo_riding|using_vibrator|holding_vibrator|holding_dildo|holding_sex_toy)$"
    )
    nouns = [t for t in out if noun_re.match(norm_tag(t))]
    uses = [t for t in out if use_re.match(norm_tag(t))]
    insertion = any(norm_tag(t) == "object_insertion" for t in out)

    recumbent = any(
        re.match(r"^(on_back|lying|reclining|legs_up|m_legs|on_side)$", norm_tag(t)) for t in out
    )
    upright = any(re.match(r"^(sitting|squatting|straddling)$", norm_tag(t)) for t in out)

    # Use-act already present: drop loose nouns (second unused toy)
    if uses:
        out = [t for t in out if not noun_re.match(norm_tag(t))]
        if any(norm_tag(t) == "using_vibrator" for t in out) and not any(
            norm_tag(t) == "holding_vibrator" for t in out
        ):
            out.append("holding_vibrator")
        return out

    # object_insertion: ride only if already upright; supine insertion stays a held toy
    if insertion and not uses:
        out = [t for t in out if not noun_re.match(norm_tag(t))]
        if recumbent and not upright:
            if not any(norm_tag(t) == "holding_dildo" for t in out):
                out.append("holding_dildo")
            return out
        out = [t for t in out if norm_tag(t) != "object_insertion"]
        out.append("riding_dildo")
        return out

    if not nouns:
        return out

    want_dildo = any(re.search(r"dildo|sybian", norm_tag(t)) for t in nouns)
    out = [t for t in out if not noun_re.match(norm_tag(t))]
    if want_dildo:
        if recumbent and not upright:
            out.append("object_insertion")
            if not any(norm_tag(t) == "holding_dildo" for t in out):
                out.append("holding_dildo")
        else:
            out.append("riding_dildo")
    else:
        out.append("using_vibrator")
        out.append("holding_vibrator")
    return out


def _lock_riding_pose(tags: list[str]) -> list[str]:
    """Riding only works upright with open crotch. Closed jeans park the dildo beside her."""
    out = list(tags or [])
    if not any(re.match(r"^(riding_dildo|dildo_riding)$", norm_tag(t)) for t in out):
        return out
    out = [
        t
        for t in out
        if not re.match(
            r"^(on_back|lying|reclining|standing|all_fours|on_stomach|on_side|"
            r"m_legs|legs_up|knees_to_chest|fetal_position|kneeling|on_floor|"
            r"against_wall|walking|running|holding_dildo|holding_sex_toy|from_behind|"
            r"wariza|seiza|yokozuwari|squatting|shorts_aside|pants_down)$",
            norm_tag(t),
        )
    ]
    # Closed bottoms / pantyhose make the model park the dildo in front of her
    out = [
        t
        for t in out
        if not (
            re.match(
                r"^(jeans|pants|trousers|leggings|shorts|denim_shorts|hotpants|chinos|slacks|"
                r"pantyhose|tights|opaque_tights)$",
                norm_tag(t),
            )
            or re.search(r"_pants$|_shorts$|_jeans$|_pantyhose$", norm_tag(t))
        )
    ]
    # Coats hide the insertion — model then paints a floor dildo
    out = [
        t
        for t in out
        if not re.match(r"^(coat|jacket|trench_coat|long_coat)$|_coat$|_jacket$", norm_tag(t))
    ]
    # sitting and straddling together are two pelvises. Riding is a straddle.
    out = [t for t in out if norm_tag(t) != "sitting"]
    if not any(norm_tag(t) == "straddling" for t in out):
        out.append("straddling")
    if not any(
        re.search(
            r"bottomless|no_panties|panties_aside|pelvic_curtain_aside|completely_nude|^nude$|"
            r"naked_shirt|naked_sweater|naked_tabard",
            norm_tag(t),
        )
        for t in out
    ):
        out.append("bottomless")
    # object_insertion forces the dildo in, not standing unused on the floor
    if not any(norm_tag(t) == "object_insertion" for t in out):
        out.append("object_insertion")
    return out


MALE_ONLY_GARMENT_RE = re.compile(
    r"^(gakuran|tuxedo|boxers|boxer_briefs|jockstrap|male_underwear|fundoshi|male_swimwear)$"
)
FEMALE_ONLY_GARMENT_RE = re.compile(
    r"^(blouse|bra|panties|skirt|miniskirt|dress|sundress|serafuku|thighhighs|pantyhose|"
    r"babydoll|lingerie|camisole|cheerleader|qipao|high_heels|pumps|mary_janes)$|"
    r"_skirt$|_dress$|_bra$|_panties$"
)


def _partner_scene_hygiene(tags: list[str]) -> list[str]:
    """Partner scenes: one sex act, one clothing state, boy must stay in the shot."""
    out = xor_imminent_vs_in_progress(list(tags or []))
    keys = [norm_tag(t) for t in out]
    blob = " ".join(keys)
    if not re.search(r"\b1boy\b|\b2boys\b|\bcouple\b", blob):
        return out
    if re.search(r"\bsolo\b", blob) and not re.search(r"\b1boy\b|\bcouple\b", blob):
        return out

    out = [t for t in out if norm_tag(t) != "solo"]
    if not any(norm_tag(t) == "hetero" for t in out) and re.search(r"\b1girl\b", blob) and re.search(r"\b1boy\b", blob):
        out.append("hetero")

    oral = any(
        re.match(r"^(fellatio|cunnilingus|paizuri|irrumatio|deepthroat|imminent_fellatio|\d*69\d*)$", norm_tag(t))
        or norm_tag(t) == "69"
        for t in out
    )
    penetrative = any(
        re.search(
            r"vaginal|anal|doggystyle|missionary|cowgirl|clothed_sex|mating_press|"
            r"spooning|suspended_congress|sex_from_behind|(?<![_a-z])sex(?![_a-z])",
            norm_tag(t),
        )
        for t in out
    )
    manual = any(re.match(r"^(handjob|footjob)$", norm_tag(t)) for t in out)
    partner_sex = oral or penetrative or manual

    if partner_sex:
        out = [
            t
            for t in out
            if not re.match(
                r"^(holding_vibrator|holding_dildo|holding_sex_toy|using_vibrator|"
                r"riding_dildo|dildo_riding|object_insertion|female_masturbation|"
                r"masturbation|fingering)$",
                norm_tag(t),
            )
        ]
        out = [
            t
            for t in out
            if not re.match(
                r"^(hand_on_own_neck|hands?_on_own_shoulder|propping_up|hand_on_own_chest|"
                r"hands?_on_own_chest|grabbing_own_breast|hand_between_legs|covering_crotch|"
                r"lifting_own_clothes|pulling_own_clothes)$",
                norm_tag(t),
            )
        ]

    # 69 is the act — extra fellatio/cunnilingus tags split the pose
    if any(norm_tag(t) == "69" for t in out):
        out = [t for t in out if not re.match(r"^(fellatio|cunnilingus|irrumatio|deepthroat|imminent_fellatio)$", norm_tag(t))]
        oral = True
        if any(re.search(r"cum_in_pussy|after_vaginal", norm_tag(t)) for t in out):
            out = [t for t in out if not re.search(r"cum_in_pussy|after_vaginal", norm_tag(t))]

    # Oral vs penetrative: keep the pose-backed act
    if oral and penetrative:
        posed = any(
            re.match(
                r"^(doggystyle|missionary|cowgirl_position|reverse_cowgirl_position|"
                r"suspended_congress|mating_press|spooning|all_fours)$",
                norm_tag(t),
            )
            for t in out
        )
        if posed:
            out = [
                t
                for t in out
                if not re.match(r"^(fellatio|cunnilingus|paizuri|irrumatio|deepthroat|imminent_fellatio|\d*69\d*|69)$", norm_tag(t))
            ]
            oral = False
        else:
            out = [
                t
                for t in out
                if not re.search(
                    r"vaginal|anal|doggystyle|missionary|cowgirl|clothed_sex|mating_press|"
                    r"spooning|suspended_congress",
                    norm_tag(t),
                )
            ]
            penetrative = False

    if oral and not penetrative:
        out = [t for t in out if not re.search(r"cum_in_pussy|after_vaginal", norm_tag(t))]
    if penetrative and not oral:
        out = [t for t in out if not re.match(r"^(cum_in_mouth|facial)$", norm_tag(t))]

    # Pose lock
    if any(norm_tag(t) == "cunnilingus" for t in out) and not any(norm_tag(t) == "69" for t in out):
        out = [
            t
            for t in out
            if not re.match(r"^(sitting|standing|all_fours|kneeling|squatting)$", norm_tag(t))
        ]
        if not any(re.match(r"^(on_back|lying)$", norm_tag(t)) for t in out):
            out.append("on_back")
        if not any(norm_tag(t) == "spread_legs" for t in out):
            out.append("spread_legs")
        # two outfits on a receiver: keep one
        if any(norm_tag(t) == "naked_towel" for t in out) and any(
            re.search(r"bodysuit|dress|sweater|shirt", norm_tag(t)) for t in out
        ):
            out = [t for t in out if norm_tag(t) != "naked_towel"]

    if any(re.match(r"^(fellatio|irrumatio|deepthroat|imminent_fellatio)$", norm_tag(t)) for t in out) and not any(
        norm_tag(t) == "69" for t in out
    ):
        out = [t for t in out if not re.match(r"^(on_back|lying|all_fours|sitting|standing)$", norm_tag(t))]
        if not any(norm_tag(t) == "kneeling" for t in out):
            out.append("kneeling")
        if any(re.match(r"^(from_above|from_below|straight-on|from_side)$", norm_tag(t)) for t in out):
            keep_a = "from_above"
            out = [
                t
                for t in out
                if not re.match(r"^(from_above|from_below|straight-on)$", norm_tag(t)) or norm_tag(t) == keep_a
            ]
            if not any(norm_tag(t) == "from_above" for t in out):
                out.append("from_above")

    if any(re.match(r"^(doggystyle|sex_from_behind)$", norm_tag(t)) for t in out) or (
        any(norm_tag(t) == "anal" for t in out) and any(norm_tag(t) == "all_fours" for t in out)
    ):
        out = [t for t in out if not re.match(r"^(on_back|sitting|standing|missionary)$", norm_tag(t))]
        if not any(norm_tag(t) == "all_fours" for t in out):
            out.append("all_fours")
        if not any(norm_tag(t) == "from_behind" for t in out):
            out.append("from_behind")

    if any(norm_tag(t) == "69" for t in out):
        out = [t for t in out if not re.match(r"^(standing|sitting|kneeling|all_fours|propping_up)$", norm_tag(t))]
        if not any(re.match(r"^(lying|on_back|on_side)$", norm_tag(t)) for t in out):
            out.append("lying")

    if any(norm_tag(t) == "missionary" for t in out):
        out = [t for t in out if not re.match(r"^(standing|all_fours|sitting|low_angle)$", norm_tag(t))]
        if not any(norm_tag(t) == "on_back" for t in out):
            out.append("on_back")
        if not any(norm_tag(t) == "spread_legs" for t in out):
            out.append("spread_legs")

    if any(norm_tag(t) == "suspended_congress" for t in out):
        out = [t for t in out if not re.match(r"^(on_back|lying|sitting|all_fours|kneeling)$", norm_tag(t))]
        if not any(norm_tag(t) == "standing" for t in out):
            out.append("standing")

    # Spitroast needs two partners. One boy makes the model invent a third body.
    blob_now = " ".join(norm_tag(t) for t in out)
    if any(norm_tag(t) == "spitroast" for t in out) and not re.search(
        r"\b2boys\b|\b2girls\b|\b3boys\b|\bmultiple_boys\b|\bmultiple_girls\b",
        blob_now,
    ):
        out = [t for t in out if norm_tag(t) != "spitroast"]

    # Female-lead: CMNF in the girl chunk means "girl is nude" — drop it if she still has clothes
    girl_clothes = any(
        FEMALE_ONLY_GARMENT_RE.search(norm_tag(t))
        or re.search(
            r"blouse|skirt|dress(?!ing)|bra|sweater|shirt(?!less)|shorts|vest|boots|jacket|hoodie|"
            r"bodysuit|lingerie|coat|yukata|kimono|towel|china_dress|qipao|turtleneck|apron",
            norm_tag(t),
        )
        for t in out
    )
    girl_nude = any(re.match(r"^(completely_nude|nude|naked)$", norm_tag(t)) for t in out)
    female_lead = bool(re.search(r"\bfemale_focus\b", blob)) or (
        re.search(r"\b1girl\b", blob) and not re.search(r"\bmale_focus\b", blob)
    )
    if female_lead:
        if girl_clothes and not girl_nude:
            out = [t for t in out if norm_tag(t) != "clothed_male_nude_female"]
        elif girl_nude:
            out = [t for t in out if norm_tag(t) != "clothed_female_nude_male"]

    return out


_PARTNER_BREAK_TAIL = {
    "1boy",
    "1girl",
    "faceless_male",
    "faceless_female",
    "clothed_female_nude_male",
    "clothed_male_nude_female",
    "nude_male",
    "nude_female",
    "shirtless_male",
    "pale_skin",
    "fair_skin",
    "penis",
    "hetero",
}

_PARTNER_MARK_AFTER = {
    "1girl",
    "2girls",
    "1boy",
    "2boys",
    "couple",
    "female_focus",
    "male_focus",
    "hetero",
    "solo_focus",
    "faceless_male",
    "faceless_female",
}


def ensure_paizuri_chest(tags: list[str]) -> list[str]:
    """Paizuri needs a visible chest — drop blocking coats and expose breasts."""
    if not any(norm_tag(t) == "paizuri" for t in (tags or [])):
        return list(tags or [])
    out = [
        t
        for t in tags
        if not re.match(r"^(coat|long_coat|cloak|trench_coat|down_jacket)$", norm_tag(t))
        and not re.search(r"_coat$", norm_tag(t))
    ]
    # between_breasts is how the act is framed. It is not a bare chest by itself.
    exposed = any(
        re.search(
            r"breasts_out|one_breast_out|topless|completely_nude|^nude$|open_clothes|open_shirt",
            norm_tag(t),
        )
        for t in out
    )
    if not exposed:
        out.append("breasts_out")
        if any(re.search(r"dress(?!ing)|shirt(?!less)|blouse|sweater|hoodie", norm_tag(t)) for t in out):
            if not any(norm_tag(t) == "open_clothes" for t in out):
                out.append("open_clothes")
    return out


def _headcount(tags: list[str]) -> int:
    """How many people the count tags name. 2girls + 2boys is four."""
    girls = boys = 0
    for t in tags or []:
        k = norm_tag(t)
        if k == "6+girls":
            girls = 6
        elif k == "6+boys":
            boys = 6
        else:
            m = re.match(r"^([1-5])(girls?|boys?)$", k)
            if not m:
                continue
            n = int(m.group(1))
            if m.group(2).startswith("girl"):
                girls = n
            else:
                boys = n
    return girls + boys


def _count_named(tags: list[str]) -> int:
    """A name with its series counts as one person. Hair and clothes do not."""
    arr = list(tags or [])
    n = 0
    for i, raw in enumerate(arr):
        text = str(raw or "").strip()
        k = norm_tag(text)
        if not k or text.startswith("("):
            continue
        if re.search(r"_\([^)]+\)$", text):
            n += 1
            continue
        nxt = str(arr[i + 1]).strip() if i + 1 < len(arr) else ""
        if (
            re.match(r"^\([^)]+\)$", nxt)
            and re.match(r"^[a-z0-9_]+$", k)
            and not re.search(r"_(hair|eyes|skin|dress|shirt)$", k)
        ):
            n += 1
    return n


def _more_than_one(tags: list[str]) -> bool:
    """Two named people, or a count of two or more. A solo prompt stays one body."""
    return _headcount(tags) >= 2 or _count_named(tags) >= 2


def _cast_bigger_than_a_couple(tags: list[str]) -> bool:
    """A threesome, an orgy, or any count of three or more is not one faceless partner."""
    if any(_GROUP_META_RE.match(norm_tag(t)) for t in tags or []):
        return True
    return _headcount(tags) >= 3


_GROUP_COUPLE_MARKS = {
    "faceless_male",
    "faceless_female",
    "hetero",
    "female_focus",
    "male_focus",
    "solo_focus",
    "clothed_female_nude_male",
    "clothed_male_nude_female",
    "nude_male",
    "nude_female",
    "shirtless_male",
}


def apply_partner_clothes(tags: list[str], warnings: list[str] | None = None) -> list[str]:
    """Girl-lead clothes stay on the girl; boy does not inherit blouse/vest/shorts.

    Never emit BREAK and never auto-inject penis / pale_skin. Forge CLIP splits
    on BREAK, pads empty chunks across a batch, and pools chunk 0 only — that
    is why partner batches melted into orange/glasses sludge while solo (no
    BREAK) did not. CFNM / nude_male in the main list is enough; orange-hair
    bleed is handled in negatives.
    """
    out = list(tags or [])
    blob = " ".join(norm_tag(t) for t in out)
    has_girl = bool(re.search(r"\b1girl\b|\b2girls\b", blob))
    has_boy = bool(re.search(r"\b1boy\b|\b2boys\b", blob))
    if not has_girl or not has_boy:
        return out
    if _cast_bigger_than_a_couple(out):
        return [t for t in out if norm_tag(t) not in _GROUP_COUPLE_MARKS]
    out = _strip_partner_break(out)
    blob = " ".join(norm_tag(t) for t in out)
    female_lead = bool(re.search(r"\bfemale_focus\b", blob)) or (
        not re.search(r"\bmale_focus\b", blob) and has_girl
    )
    male_lead = bool(re.search(r"\bmale_focus\b", blob)) and not re.search(r"\bfemale_focus\b", blob)
    nsfw = bool(
        re.search(
            r"clothed_sex|against_wall|self_breast|mating_press|doggystyle|vaginal|anal|"
            r"fellatio|cunnilingus|paizuri|handjob|footjob|fingering|irrumatio|\b69\b|cowgirl|missionary|spooning|"
            r"suspended_congress|after_vaginal|\bnude\b|penis|pussy|no_panties|breasts_out|(?<![_a-z])sex(?![_a-z])",
            blob,
        )
    )
    girl_clothes = any(
        FEMALE_ONLY_GARMENT_RE.search(norm_tag(t))
        or re.search(
            r"blouse|skirt|dress(?!ing)|bra|sweater|shirt(?!less)|shorts|vest|boots|jacket|hoodie|"
            r"bodysuit|lingerie|coat|yukata|kimono|towel|china_dress|qipao|turtleneck|apron",
            norm_tag(t),
        )
        for t in out
    )
    girl_nude = any(re.match(r"^(completely_nude|nude|naked)$", norm_tag(t)) for t in out)

    if female_lead and not male_lead:
        out = [t for t in out if not MALE_ONLY_GARMENT_RE.search(norm_tag(t))]
        if not re.search(r"\boffice\b|classroom|school", blob):
            out = [t for t in out if norm_tag(t) != "necktie"]
        monster_partner = bool(
            re.search(
                r"\b(?:orc|goblin|minotaur|tentacles|tentacle_sex|monster|monster_girl|lamia)\b",
                blob,
            )
        )
        extra = [] if monster_partner else ["faceless_male"]
        if girl_clothes and not girl_nude:
            extra.append("clothed_female_nude_male")
            if nsfw:
                extra.append("nude_male")
            elif not any(re.search(r"shirtless_male$", norm_tag(t)) for t in out):
                extra.append("shirtless_male")
        elif nsfw:
            extra.append("nude_male")
        out = _ensure_partner_markers(out, extra)
        if warnings is not None:
            warnings.append("Final: partner clothes — girl keeps the outfit; boy is nude_male (no BREAK).")
    elif male_lead:
        out = [t for t in out if not FEMALE_ONLY_GARMENT_RE.search(norm_tag(t))]
        monster_partner = bool(
            re.search(
                r"\b(?:orc|goblin|minotaur|tentacles|tentacle_sex|monster|monster_girl|lamia)\b",
                blob,
            )
        )
        extra = [] if monster_partner else ["faceless_female"]
        if not girl_nude:
            extra.append("clothed_male_nude_female")
            if nsfw:
                extra.append("nude_female")
        elif nsfw:
            extra.append("nude_female")
        out = _ensure_partner_markers(out, extra)
        if warnings is not None:
            warnings.append("Final: partner clothes — boy keeps the outfit; girl is nude_female (no BREAK).")
    return out


def _strip_partner_break(tags: list[str]) -> list[str]:
    """Drop BREAK and the old boy/girl tail that used to follow it."""
    out: list[str] = []
    skipping = False
    for t in tags:
        k = norm_tag(t)
        if k == "break":
            skipping = True
            continue
        if skipping and k in _PARTNER_BREAK_TAIL:
            continue
        skipping = False
        out.append(t)
    return [t for t in out if norm_tag(t) != "break"]


def _ensure_partner_markers(tags: list[str], extra: list[str]) -> list[str]:
    """Put CFNM / nude_male next to 1boy in the main list (same CLIP chunk)."""
    have = {norm_tag(t) for t in tags}
    add = [t for t in extra if t and norm_tag(t) not in have]
    if not add:
        return tags
    insert_at = 0
    for i, t in enumerate(tags):
        if norm_tag(t) in _PARTNER_MARK_AFTER:
            insert_at = i + 1
    return tags[:insert_at] + add + tags[insert_at:]


def filter_gender_wardrobe(tags: list[str], subject: str) -> list[str]:
    """Strip opposite-gender-only garments from a lead's outfit."""
    out = list(tags or [])
    if subject == "male":
        return [t for t in out if not FEMALE_ONLY_GARMENT_RE.search(norm_tag(t))]
    return [t for t in out if not MALE_ONLY_GARMENT_RE.search(norm_tag(t))]


FRAMING_CROPS_FEET = {
    "close-up",
    "close_up",
    "portrait",
    "upper_body",
    "medium_shot",
    "cowboy_shot",
    "face_focus",
}
FRAMING_SHOWS_FEET = {
    "full_body",
    "wide_shot",
    "very_wide_shot",
    "extreme_wide_shot",
}
_FOOTWEAR_EXACT = {
    "barefoot",
    "no_shoes",
    "sandals",
    "flip-flops",
    "slippers",
    "geta",
    "shoes",
    "sneakers",
    "loafers",
    "mary_janes",
    "pumps",
    "high_heels",
    "platform_footwear",
    "platform_heels",
    "roller_skates",
    "ballet_slippers",
    "boots",
    "ankle_boots",
    "knee_boots",
    "thigh_boots",
    "combat_boots",
    "high_heel_boots",
    "dress_shoes",
}
_FOOTWEAR_RE = re.compile(
    r"(^|_)(shoes?|boots?|sandals?|heels?|loafers?|sneakers?|slippers?|footwear)(_|$)"
)
_SOCK_RE = re.compile(
    r"^(socks|kneehighs|loose_socks|thighhighs|black_thighhighs|white_thighhighs|over-kneehighs|bare_legs)$"
)


def is_footwear_tag(tag: str) -> bool:
    t = norm_tag(tag)
    if not t:
        return False
    if re.search(
        r"thighhigh|pantyhose|stocking|fishnet|socks|kneehigh|leg_warmer|garter_strap|over-knee|stirrup_legwear|toeless_legwear|bare_legs",
        t,
    ):
        return False
    if t in _FOOTWEAR_EXACT:
        return True
    if t.endswith(("_shoes", "_boots", "_sandals", "_heels")):
        return True
    return bool(_FOOTWEAR_RE.search(t))


def strip_isolated_footwear(tags: list[str], warnings: list[str] | None = None) -> list[str]:
    """No floating shoes: crop shots drop footwear; onsen shoes → barefoot only if feet show."""
    if not tags:
        return tags or []
    norms = [norm_tag(t) for t in tags]
    has_crop = any(k in FRAMING_CROPS_FEET for k in norms)
    has_full = any(k in FRAMING_SHOWS_FEET for k in norms)
    out = list(tags)
    if has_crop and not has_full:
        dropped = [t for t in out if is_footwear_tag(t)]
        if dropped:
            out = [t for t in out if not is_footwear_tag(t)]
            if warnings is not None:
                warnings.append(
                    "Final: framing crops feet — removed footwear ("
                    + ", ".join(norm_tag(t) for t in dropped[:6])
                    + ")."
                )
        tight = any(k in ("upper_body", "portrait", "close-up", "close_up", "face_focus") for k in norms)
        if tight:
            socks = [t for t in out if _SOCK_RE.search(norm_tag(t))]
            if socks:
                out = [t for t in out if not _SOCK_RE.search(norm_tag(t))]
            # waist-up: no knees, shorts, or other lower-body-only tags
            lower = {
                "knees_apart",
                "knees_together_feet_apart",
                "knees_up",
                "legs_apart",
                "wide_stance",
                "short_shorts",
                "shorts",
                "jeans",
                "pants",
                "miniskirt",
                "microskirt",
                "bare_legs",
            }
            out = [t for t in out if norm_tag(t) not in lower]
    onsen = any(re.search(r"onsen|bathhouse|hot_spring|sento|ofuro|public_bath", k) for k in norms)
    if onsen:
        out = [
            t
            for t in out
            if keep_role_tag(t) or not (is_footwear_tag(t) and norm_tag(t) not in ("barefoot", "no_shoes"))
        ]
        feet_in_frame = has_full and not has_crop
        if current_costume_role():
            pass
        elif feet_in_frame:
            if not any(norm_tag(t) == "barefoot" for t in out):
                out.append("barefoot")
        else:
            out = [t for t in out if norm_tag(t) not in ("barefoot", "no_shoes")]
    return finish_tags(out)


# Nude / partial scope keeps this set in SFW. Sex acts, genitals, and fluids stay stripped.
_FIGURE_EXPOSURE_KEEP = {
    "nude",
    "completely_nude",
    "partially_nude",
    "topless",
    "topless_female",
    "topless_male",
    "bottomless",
    "nipples",
    "pectorals",
}
# Action scope keeps hero poses when the rest of the prompt is NSFW.
_ACTION_POSE_KEEP = {
    "fighting_stance",
    "dynamic_pose",
    "contrapposto",
    "superhero_landing",
    "jumping",
    "on_one_knee",
    "running",
    "crouching",
    "leaning_forward",
}


def strip_sfw(tags: list[str]) -> list[str]:
    """Full NSFW wall — synced tag set from web buildNsfwWallTags + regex fallback."""
    rx = _re(load_rules().get("sfwExplicit"))
    wall = set(load_rules().get("nsfwWallTags") or [])
    keep_figure = current_outfit_scope() == "nude"
    out = []
    for t in tags or []:
        k = norm_tag(t)
        if keep_role_tag(t):
            out.append(t)
            continue
        if keep_figure and k in _FIGURE_EXPOSURE_KEEP:
            out.append(t)
            continue
        # on_bed is the bed, not a sex act. A plain backdrop still has to leave.
        if k == "on_bed":
            out.append(t)
            continue
        if k in wall:
            continue
        if rx is not None and rx.search(k):
            continue
        if re.search(r"oiled_skin|^oil$|oil_on_body", k):
            continue
        out.append(t)
    return out


# ── Safety: underage-coded tags can never combine with NSFW (web-app parity) ──
UNDERAGE_EXACT = {
    "loli",
    "shota",
    "child",
    "toddler",
    "baby",
    "kids",
    "children",
    "underage",
    "oppai_loli",
    "onee-shota",
    "muscular_child",
    "muscular_loli",
    "muscular_shota",
    "parent_and_child",
    "mother_and_child",
    "father_and_child",
}
UNDERAGE_RE = re.compile(r"(?:^|_)(loli|shota|toddler)s?(?:_|$)")


def has_underage(tags: list[str]) -> bool:
    """Exact set + token-boundary match (gothic_lolita is NOT underage)."""
    for t in tags or []:
        k = norm_tag(t)
        if not k:
            continue
        if k in UNDERAGE_EXACT or UNDERAGE_RE.search(k):
            return True
    return False


def _pubic_hair_for(blob: str) -> str:
    """One hair color can name the bush. White is not blonde, and two colors stay plain."""
    blonde = bool(re.search(r"blonde_hair|yellow_hair|platinum", blob))
    light = bool(re.search(r"white_hair|silver_hair|grey_hair|gray_hair", blob))
    dark = bool(re.search(r"black_hair|dark_hair|dark_skin|brunette|auburn", blob))
    brown = bool(re.search(r"brown_hair|light_brown|chestnut|red_hair|ginger", blob))
    other = bool(re.search(r"purple_hair|pink_hair|blue_hair|green_hair|orange_hair|aqua_hair", blob))
    if sum((blonde, light, dark, brown, other)) != 1:
        return "pubic_hair"
    if blonde:
        return "blonde_pubic_hair"
    if dark:
        return "black_pubic_hair"
    if brown:
        return "brown_pubic_hair"
    return "pubic_hair"


_HARD_CROTCH_ACT_RE = re.compile(
    r"female_masturbation|male_masturbation|masturbation|fingering|using_vibrator|riding_dildo|"
    r"object_insertion|spreading_own_pussy|presenting_pussy|pillow_hump"
)


def ensure_anatomy_from_acts(tags: list[str], warnings: list[str] | None = None) -> list[str]:
    """Flat-list port of web ensureAnatomyFromActs: a hard crotch act never ships
    fully clothed with zero anatomy. Injects pussy/nipples/nudity (+pubic hair
    matched to hair color) for girls, penis for solo males."""
    out = list(tags or [])
    keys = [norm_tag(t) for t in out]
    blob = " ".join(keys)
    if not _HARD_CROTCH_ACT_RE.search(blob):
        return out
    gender = infer_lead_gender(out)
    male = gender == "male"
    girl = not male
    if re.search(r"clothed_sex", blob):
        return out
    added = 0

    def add(tag: str) -> None:
        nonlocal added
        if norm_tag(tag) not in {norm_tag(t) for t in out}:
            out.append(tag)
            added += 1

    if girl:
        # Clothed tease stays clothed: cameltoe instead of bare anatomy.
        only_clothed_tease = norm_tag("clothed_masturbation") in keys and not re.search(
            r"fingering|using_vibrator|riding_dildo|object_insertion|spreading_own|presenting_pussy", blob
        )
        if only_clothed_tease:
            add("cameltoe")
            return finish_tags(out)
        if "cameltoe" not in keys and not re.search(r"pussy|clitoris", blob):
            add("pussy")
            if re.search(
                r"fingering|spreading_own|using_vibrator|riding_dildo|object_insertion|presenting_pussy", blob
            ):
                add("spread_pussy")
        if not re.search(r"nipples|breasts_out", blob):
            add("nipples")
            add("breasts_out")
        if not re.search(r"pubic_hair", blob):
            add(_pubic_hair_for(blob))
    elif not re.search(r"penis|erect_penis", blob):
        add("penis")

    # Nudity fallback: anatomy with zero nude-like / access tag reads as clothes
    # painted over. Existing access (lifts/aside/slip) means the act already reads.
    nudeish = re.search(
        r"completely_nude|^nude$|topless|bottomless|partially_nude|naked_|nude_cover|underwear_only|"
        r"lingerie_only|clothes_lift|shirt_lift|skirt_lift|dress_lift|bra_lift|panties_aside|bikini_aside|"
        r"swimsuit_aside|towel_slip|panty_pull|pants_down|shorts_aside|clothing_aside|open_clothes|no_panties",
        blob,
    )
    if not nudeish:
        # Lingerie already is the outfit. completely_nude deletes the set and
        # leaves only hardware (strappy, latex, chain).
        if current_outfit_scope() == "lingerie":
            add("panties_aside")
        elif current_costume_role():
            add("clothing_aside")
        else:
            add("completely_nude")
    if added and warnings is not None:
        warnings.append("NSFW: act without exposure — added anatomy/nudity tags.")
    return finish_tags(out)


def pick_compatible_position(act: str, wanted: str = "") -> str:
    allowed = [norm_tag(p) for p in positions_for_act(act)]
    if wanted and wanted not in ("(random)", "(none)", ""):
        w = normalize_sex_pos_key(wanted)
        if not allowed or w in allowed:
            return w
        return allowed[0] if allowed else w
    if not allowed:
        return wanted if wanted not in ("(random)", "(none)", None, "") else ""
    return random.choice(allowed)


LOWER_BODY_TAGS = {
    "knees_apart",
    "knees_together_feet_apart",
    "knees_up",
    "legs_apart",
    "wide_stance",
    "short_shorts",
    "shorts",
    "jeans",
    "pants",
    "miniskirt",
    "microskirt",
    "bare_legs",
    "skirt",
    "pleated_skirt",
}
TIGHT_FRAMES = {"upper_body", "portrait", "close-up", "close_up", "face_focus"}
CROP_FRAMES = FRAMING_CROPS_FEET
FULL_FRAMES = FRAMING_SHOWS_FEET

PLACE_ACTION_BAN = {
    "beach": re.compile(r"holding_(notebook|book|paper|briefcase|weapon|sword|gun|cigarette)|aiming"),
    "pool": re.compile(r"holding_(notebook|book|paper|briefcase|weapon|sword|gun)"),
    "onsen": re.compile(
        r"holding_(notebook|book|paper|weapon|sword|gun|cigarette)|airborne|flying|running|jumping|aiming"
    ),
    "street": re.compile(r"holding_(weapon|sword|gun|bow|tray)|aiming|swimming|floating|fetal_position"),
    "classroom": re.compile(r"swimming|airborne|flying|holding_weapon|holding_sword|holding_staff"),
    "library": re.compile(r"swimming|airborne|flying|holding_weapon"),
    "gym": re.compile(r"holding_(notebook|book|briefcase|weapon|sword|gun|staff)|evening_gown"),
    "bedroom": re.compile(r"holding_weapon|holding_sword|holding_gun|holding_staff|aiming|airborne|flying|running"),
    "forest": re.compile(r"looking_at_mirror|holding_tray|aiming|swimming"),
}

PLACE_FRAMING = {
    # Equal crops. Doubling cowboy_shot was making every roll the same waist-up photo.
    "beach": ["cowboy_shot", "medium_shot", "upper_body", "full_body", "portrait"],
    "pool": ["cowboy_shot", "medium_shot", "upper_body", "full_body", "portrait"],
    "onsen": ["cowboy_shot", "medium_shot", "upper_body", "portrait"],
    "street": ["full_body", "cowboy_shot", "medium_shot", "upper_body"],
    "classroom": ["medium_shot", "cowboy_shot", "upper_body", "portrait"],
    "library": ["medium_shot", "upper_body", "cowboy_shot", "portrait"],
    "gym": ["full_body", "cowboy_shot", "medium_shot", "upper_body"],
    "bedroom": ["medium_shot", "upper_body", "cowboy_shot", "portrait"],
    "office": ["medium_shot", "upper_body", "cowboy_shot", "portrait"],
}

DEFAULT_FRAMING_POOL = [
    "cowboy_shot",
    "medium_shot",
    "upper_body",
    "portrait",
    "full_body",
]


def plan_scene(place_blob: str, gender: str = "female") -> dict:
    """Pick-time common sense: framing, legs, holds, clothes coverage."""
    c = infer_scene_contract(place_blob or "", gender)
    pid = c.get("id") or ""
    frames = list(PLACE_FRAMING.get(pid) or DEFAULT_FRAMING_POOL)
    ban = PLACE_ACTION_BAN.get(pid)
    return {
        "id": pid,
        "contract": c,
        "framing_pool": frames,
        "action_ban": ban,
        "prefer_body": list(c.get("preferBody") or []),
    }


def framing_crops_lower(framing: str) -> bool:
    return norm_tag(framing) in TIGHT_FRAMES


def framing_crops_feet(framing: str) -> bool:
    f = norm_tag(framing)
    return f in CROP_FRAMES and f not in FULL_FRAMES


ONSEN_LINGERIE = re.compile(
    r"^(corset|garter_belt|stockings|thighhighs|pantyhose|bra|panties|lingerie|babydoll|teddy|"
    r"fishnet|cheerleader|sneakers|boots|heels|pumps|bustier|thong|ao_dai|swimsuit|bikini|"
    r"negligee|chemise|see-through|blouse|white_shirt|denim_shorts|underwear_only|sportswear|windbreaker|"
    r"cargo_pants|jeans|pants|trousers|wide_pants|jersey|hoodie|sweater|coat|jacket)$|"
    r"lingerie|garter|thong|bustier|negligee|underwear|_shirt$|_shorts$|_bra$|_panties$|_pants$"
)
BEACH_HEAVY = re.compile(
    r"^(wool|cape|coat|cloak|armor|sweater|hoodie|leggings|sneakers|boots|jeans|pants|wide_pants|"
    r"trousers|kimono|obi|serafuku|blazer|suit|jacket|scarf|turtleneck|swimming_cap|goggles|witch_hat|"
    r"track_pants|raincoat|denim_jacket)$|_jacket$"
)
GYM_NOT_SPORT = re.compile(
    r"^(swimsuit|bikini|goggles|swimming_cap|kimono|gown|armor|cheerleader|serafuku|"
    r"coat|jeans|turtleneck|sweater|slippers|hoodie|jacket|cargo_pants|ski_suit|blouse|"
    r"overalls|yukata|peplos|dress)$"
)
SFW_POSE_BAN = {
    "spread_legs",
    "wide_spread_legs",
    "presenting",
    "m_legs",
    "legs_up",
    "legs_over_head",
}


def filter_outfit_tags(tags: list[str], framing: str, place_blob: str = "") -> list[str]:
    out = list(tags)
    if framing_crops_lower(framing):
        out = [t for t in out if norm_tag(t) not in LOWER_BODY_TAGS and not is_footwear_tag(t)]
    elif framing_crops_feet(framing):
        out = [t for t in out if not is_footwear_tag(t)]
    blob = (place_blob or "").lower()
    scope = current_outfit_scope()
    if re.search(r"onsen|bathhouse|hot_spring", blob) and scope not in ("lingerie", "leisure", "nude"):
        out = [
            t
            for t in out
            if keep_role_tag(t) or not ONSEN_LINGERIE.search(norm_tag(t)) or keep_scoped_tag(t)
        ]
    if re.search(r"\bbeach\b|\bocean\b|\bpool\b", blob) and scope not in ("leisure", "lingerie"):
        out = [t for t in out if keep_role_tag(t) or not BEACH_HEAVY.search(norm_tag(t)) or keep_scoped_tag(t)]
    if re.search(r"\bgym\b|weights|locker_room", blob) and scope not in ("swimwear", "lingerie", "leisure"):
        out = [t for t in out if keep_role_tag(t) or not GYM_NOT_SPORT.search(norm_tag(t)) or keep_scoped_tag(t)]
    if (
        scope != "swimwear"
        and re.search(
            r"cafe|clubroom|library|classroom|office|kitchen|living_room|gym|hospital|"
            r"laboratory|train_interior|bedroom|hallway|church|shopping_mall|"
            r"fitting_room|lecture_hall|cafeteria|bakery|flower_shop|ballroom",
            blob,
        )
        and not re.search(r"beach|pool|ocean|underwater|onsen|bath", blob)
    ):
        out = [t for t in out if keep_role_tag(t) or not _SWIM_RE.search(norm_tag(t))]
    return out


def action_allowed(action: str, place_blob: str) -> bool:
    if not action:
        return True
    if keep_role_tag(action):
        return True
    plan = plan_scene(place_blob)
    ban = plan.get("action_ban")
    if ban and ban.search(norm_tag(action)):
        return False
    c = plan.get("contract") or {}
    fre = c.get("forbidActionRe")
    if fre and fre.search(norm_tag(action)):
        return False
    return True


def fashion_ids_for_setting(setting_blob: str, gender: str) -> list[str]:
    c = infer_scene_contract(setting_blob, gender)
    if c.get("fashionIds"):
        return list(c["fashionIds"])
    R = load_rules()
    pairs = R.get("settingFashionMale" if gender == "male" else "settingFashion") or {}
    sid = c.get("id") or ""
    return list(pairs.get(sid) or [])


def lighting_for_setting(setting_blob: str, gender: str = "female") -> list[str]:
    c = infer_scene_contract(setting_blob, gender)
    if c.get("lighting"):
        return list(c["lighting"])
    R = load_rules()
    atm = (R.get("settingAtmosphere") or {}).get(c.get("id") or "") or {}
    return list(atm.get("lighting") or [])


def build_negative(
    mode: str,
    subject: str,
    scenario: str,
    include: bool = True,
    character: str = "",
) -> str:
    if not include:
        return ""
    R = load_rules()
    neg = list((R.get("negatives") or {}).get("baseline") or [])
    extras = (R.get("negatives") or {}).get("extras") or {}
    if mode != "nsfw":
        neg += list(extras.get("noNsfw") or ["nsfw", "nude", "naked"])
        neg += list(extras.get("keepClothes") or [])
    partner = scenario == "partner"
    if partner or scenario in ("yuri", "yaoi"):
        neg += list(extras.get("partnerCrowd") or ["3girls", "3boys", "crowd"])
        neg.append("solo")
        if scenario == "yuri":
            neg += ["1boy", "2boys", "penis"]
        elif scenario == "yaoi":
            neg += ["1girl", "2girls", "pussy"]
        elif subject == "female":
            neg += [
                "1boy skirt",
                "1boy dress",
                "1boy bra",
                "1boy blouse",
                "male wearing female clothes",
                "crossdressing",
            ]
            blob = f"{character} {scenario}".lower()
            if re.search(r"velma|orange_hair|ginger", blob):
                neg += ["orange_skin", "1boy orange_skin", "1boy orange_hair", "orange male"]
        elif subject == "male":
            neg += ["1girl suit", "female wearing male clothes"]
    else:
        neg += list(extras.get("multiPerson") or ["2girls", "2boys", "multiple_girls", "multiple_boys", "couple"])
        if subject == "male":
            neg += list(extras.get("soloMaleBlock") or ["1girl", "2girls", "pussy", "breasts"])
        else:
            neg += list(
                extras.get("soloFemaleBlock")
                or ["1boy", "2boys", "2girls", "twins", "clone", "extra girls", "penis"]
            )
            for extra in ("2girls", "twins", "clone", "extra girls"):
                if extra not in neg:
                    neg.append(extra)
    if subject == "male":
        neg += ["skirt", "bra", "panties", "blouse", "large_breasts"]
    neg += [
        "asymmetric eyes",
        "cross-eyed",
        "extra fingers",
        "two heads",
        "speech bubble",
        "thought bubble",
        "spoken_heart",
        "spoken_blush",
        "spoken_ellipsis",
        "talking",
        "dialogue",
    ]
    if not _KEEP_MIRRORS:
        neg += ["mirror", "looking_at_mirror", "mirror_reflection"]
    return ", ".join(uniq(neg))


_SFW_IN_NSFW_RE = re.compile(
    r"^(reading|eating|sleeping|waking_up|swimming|dancing|flying|jumping|running|walking|"
    r"fighting_stance|holding_book|holding_cup|holding_flower|holding_umbrella|holding_bag|"
    r"holding_camera|holding_microphone|holding_notebook|holding_paper|holding_tray|"
    r"holding_bouquet|yoga|stretching|salute|thumbs_up|peace_sign|heart_hands)$"
)
_SPECIALTY = {
    "eyepatch": re.compile(r"pirate|military|scar|cyberpunk|ninja|assassin|veteran|wounded"),
    "mask": re.compile(r"ninja|assassin|halloween|masquerade|cyberpunk|thief|bandit"),
    "gas_mask": re.compile(r"apocalypse|military|hazmat|cyberpunk"),
    "surgical_mask": re.compile(r"hospital|nurse|medical|lab"),
    "leash": re.compile(r"collar|pet_play|bondage|bdsm"),
    "handcuffs": re.compile(r"police|bondage|bdsm|arrest"),
    "sword": re.compile(r"sword|katana|samurai|knight|armor|fantasy|warrior|blade|sheathed"),
    "katana": re.compile(r"katana|samurai|sword|ronin|japan|blade"),
    "gun": re.compile(r"gun|pistol|rifle|military|police|cyberpunk|action"),
    "cigarette": re.compile(r"smoking|noir|detective|yakuza"),
    "crown": re.compile(r"queen|king|princess|royal|tiara"),
    "tiara": re.compile(r"crown|princess|royal|idol"),
}
_HAIR_COLOR_RE = re.compile(
    r"^(black|white|blonde|brown|red|blue|green|pink|purple|aqua|silver|grey|gray|orange|yellow|turquoise)_hair$"
)
_BREAST_SIZE_RE = re.compile(
    r"^(tiny|small|medium|large|huge|gigantic|bursting|big)_breasts$|^flat_chest$"
)
_BODY_TYPE = {
    "petite",
    "slim",
    "skinny",
    "athletic",
    "curvy",
    "plump",
    "muscular",
    "toned",
    "tall",
    "hourglass",
    "thick",
    "chubby",
}
_MOUTH_FAMILY = {
    "open_mouth",
    "closed_mouth",
    "parted_lips",
    "tongue_out",
    "biting_lip",
    "biting_own_lip",
    "fang",
    "fangs",
}


def strip_sfw_from_nsfw(tags: list[str]) -> list[str]:
    """NSFW-direction mode wall: drop SFW-only activities (web isSfwExclusiveTag)."""
    action = current_outfit_scope() == "action"
    out = []
    for t in tags or []:
        k = norm_tag(t)
        if _SFW_IN_NSFW_RE.match(k) and not (action and k in _ACTION_POSE_KEEP):
            continue
        out.append(t)
    return out


def _keep_first(tags: list[str], pred) -> list[str]:
    kept = None
    out = []
    for t in tags:
        k = norm_tag(t)
        if pred(k):
            if keep_role_tag(t):
                out.append(t)
                continue
            if kept is None:
                kept = k
                out.append(t)
            continue
        out.append(t)
    return out


def apply_parity_extras(tags: list[str]) -> list[str]:
    """Web extras missing from the py port: specialty strip, category dedupe, phone, sleep."""
    out = list(tags or [])
    keys = [norm_tag(t) for t in out]
    blob = " ".join(keys)

    # Specialty accessories without a justifying scene
    drop_sp = []
    for t in out:
        k = norm_tag(t)
        rx = _SPECIALTY.get(k)
        if rx and not rx.search(blob) and not keep_role_tag(t):
            drop_sp.append(k)
    if drop_sp:
        out = [t for t in out if norm_tag(t) not in drop_sp]

    # One person: a weighted size replaces her plain size. Two people each keep theirs.
    pair = _more_than_one(out)
    if not pair and any(
        re.search(r"\b(?:tiny|small|medium|large|huge|gigantic|big)\s+breasts\b|\bflat\s+chest\b", str(t), re.I)
        for t in out
    ):
        out = [
            t
            for t in out
            if "(" in str(t) or not _BREAST_SIZE_RE.match(norm_tag(t))
        ]
    if not pair:
        out = _keep_first(out, lambda k: bool(_HAIR_COLOR_RE.match(k)))
        out = _keep_first(out, lambda k: bool(_BREAST_SIZE_RE.match(k)))
        out = _keep_first(out, lambda k: k in _BODY_TYPE)
    out = _keep_first(out, lambda k: k in _MOUTH_FAMILY)

    keys = [norm_tag(t) for t in out]
    if any(k in ("looking_at_phone", "using_phone", "texting") for k in keys):
        if "holding_phone" not in keys:
            out.append("holding_phone")
    if any(k in ("sleeping", "waking_up") for k in keys):
        out = [
            t
            for t in out
            if not re.match(
                r"^(holding_sword|holding_gun|holding_weapon|holding_bow|fighting_stance|aiming)$",
                norm_tag(t),
            )
        ]
    return out


_NO_SEX_LEAK_RE = re.compile(
    r"^(pussy|penis|erect_penis|spread_pussy|spreading_own_pussy|fingering|anal_fingering|"
    r"female_masturbation|male_masturbation|masturbation|presenting|presenting_pussy|"
    r"presenting_anus|flashing|exhibitionism|shirt_lift|skirt_lift|clothes_lift|bra_lift|"
    r"no_panties|breasts_out|one_breast_out|vaginal|anal|fellatio|cunnilingus|paizuri|"
    r"sex|clothed_sex|cum|pussy_juice|ahegao|orgasm|orgasm_face|riding_dildo|"
    r"using_vibrator|object_insertion|vaginal_object_insertion|anal_object_insertion|"
    r"dildo|vibrator|sex_toy|come_hither|"
    r"covering_breasts|covering_crotch|covering_nipples|bondage|bound_wrists|"
    r"facesitting|mutual_masturbation|anilingus|girl_on_top|arm_grab|kissing_neck|"
    r"grabbing_another's_ass|pussy_focus|ass_focus|spread_ass)$"
)
_SEX_POS_LEAK_RE = re.compile(
    r"^(missionary|cowgirl_position|reverse_cowgirl_position|doggystyle|sex_from_behind|"
    r"mating_press|prone_bone|standing_sex|full_nelson|spitroast|suspended_congress|"
    r"piledriver|amazon_position|spooning|lap_sex|carrying_sex|scissoring|facesitting)$"
)
_ACTION_EXPOSURE_DROP = {
    "completely_nude",
    "partially_nude",
    "topless",
    "topless_female",
    "topless_male",
    "bottomless",
    "nude",
    "nipples",
}


def cohere(
    tags: list[str],
    mode: str = "sfw",
    warnings: list[str] | None = None,
    outfit_scope: str | None = None,
) -> list[str]:
    prev_scope = current_outfit_scope()
    if outfit_scope is not None:
        set_outfit_scope(outfit_scope)
    try:
        return _cohere_body(tags, mode, warnings)
    finally:
        if outfit_scope is not None:
            set_outfit_scope(prev_scope)


def _cohere_body(tags: list[str], mode: str, warnings: list[str] | None) -> list[str]:
    out = list(tags or [])
    # Safety: underage-coded tags block NSFW — strip explicit content instead.
    if mode == "nsfw" and has_underage(out):
        mode = "sfw"
        if warnings is not None:
            warnings.append("Safety: underage-coded tag — NSFW blocked, explicit content stripped.")
    if mode != "nsfw":
        out = strip_sfw(out)
    gender = infer_lead_gender(out)
    out = filter_gender_wardrobe(out, gender)
    if mode == "nsfw":
        out = strip_sfw_from_nsfw(out)
        if current_outfit_scope() == "action":
            out = [
                t
                for t in out
                if not _NO_SEX_LEAK_RE.match(norm_tag(t))
                and not _SEX_POS_LEAK_RE.match(norm_tag(t))
                and norm_tag(t) not in _ACTION_EXPOSURE_DROP
            ]
        out = enforce_flat_list(out, warnings)
        out = ensure_anatomy_from_acts(out, warnings)
        # Late nudity/exposure may have just landed — clear garments it contradicts.
        keys_c = [norm_tag(t) for t in out]
        full_nude = any(k in ("completely_nude", "nude") for k in keys_c)
        exposed = any(k in ("partially_nude", "topless") for k in keys_c)
        if full_nude:
            out = [t for t in out if not _is_garment_blocking_nude(t)]
            out = [
                t
                for t in out
                if not re.match(
                    r"^(bra_lift|shirt_lift|clothes_lift|skirt_lift|dress_lift|panty_pull|lifting_own_clothes)$",
                    norm_tag(t),
                )
            ]
            # The sweater is gone; a leftover `knit` must not stay behind it.
            out = strip_orphan_fabrics(out)
            # breasts_out on an already nude body detaches the chest and drags the navel up.
            out = [t for t in out if norm_tag(t) not in ("breasts_out", "one_breast_out", "navel", "navel_focus")]
        elif exposed:
            # topless / partially_nude: no bras, no covering tops (audit L1).
            # Bottoms/dresses stay — partial exposure is not full nudity.
            out = [
                t
                for t in out
                if not re.match(
                    r"^(?:[a-z]+_)?(?:bra|shirt|blouse|t-shirt|tank_top|crop_top|camisole|sweater|hoodie)$|^bra_lift$",
                    norm_tag(t),
                )
            ]
        return finish_tags(out)
    return enforce_flat_list(out, warnings)
