"""Standalone Danbooru AutoGen for the Forge extension. No web-app dependency."""
from __future__ import annotations

import json
import random
import re
from pathlib import Path
from typing import Any

from . import ages, finish, together
from .extras import (
    HARD_ACTS,
    TEASE_ACTS,
    act_block_negatives,
    align_shot,
    anti_surreal,
    apply_outfit_scope,
    apply_profile_and_sticky,
    apply_solo_bias,
    apply_tone_exposure,
    enrich_rear_anal,
    pick_action_shot,
    pick_directed_shot,
    pick_figure_exposure,
    pick_figure_shot,
    pick_glamour_recipe,
    pick_nsfw_expression,
    strip_unearned_climax_face,
    parse_profile,
    profile_choices,
    suggest_footwear,
    vary_fashion_dress,
)
from .roles import (
    costume_role_applies,
    fantasy_partner_tags,
    keep_role_tag,
    remember_role_scene,
    role_is_fantasy,
    role_kink_extra,
    role_outfit,
    role_scene,
    set_costume_role,
)
from .polish import enrich_atmosphere
from .polish import perfect_image as run_perfect_image
from .vignettes import PLACE_KEYS, pick_vignette, place_id as vignette_place_id, strip_forbid
from .engine import (
    DEFAULT_FRAMING_POOL,
    FRAMING_CROPS_FEET,
    FRAMING_SHOWS_FEET,
    action_allowed,
    apply_partner_clothes,
    build_negative,
    character_palette_colors,
    cohere,
    current_outfit_scope,
    set_keep_mirrors,
    text_asks_mirror,
    fashion_ids_for_setting,
    filter_gender_wardrobe,
    filter_outfit_tags,
    keep_scoped_tag,
    set_outfit_scope,
    set_own_clothes,
    framing_crops_feet,
    framing_crops_lower,
    infer_scene_contract,
    load_rules,
    is_footwear_tag,
    lighting_for_setting,
    norm_tag,
    pick_compatible_position,
    plan_scene,
    positions_for_act,
    split_tags,
    strip_isolated_footwear,
    costume_block_negatives,
    is_costume_signature,
    is_real_garment,
    palette_clothes_negatives,
    recolor_clothes_off_palette,
    _ALT_BEATS_COSTUME_RE,
)

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# Illustrious / NoobAI / WAI quality stack (not Pony score_9).
# Official paper + Bex/Arctenox: quality last so character/clothes stay in CLIP's first window.
QUALITY = ["masterpiece", "best quality", "amazing quality", "newest", "absurdres"]
LAST_QA: dict = {"enabled": False, "score": None, "grade": "", "fixes": []}
# What the last roll resolved, so New pose can keep the scene when the
# dropdowns are on (random): subject, mode, character, place, outfit.
LAST_ROLL: dict = {}

POSES = {
    "sfw": ["standing", "sitting", "leaning_to_the_side", "walking", "looking_at_viewer"],
    "nsfw": ["sitting", "lying", "on_back", "all_fours", "against_wall", "kneeling"],
}

SETTINGS = {
    "bedroom": ("indoors, bedroom", ["soft_lighting", "warm_lighting", "dimly_lit"]),
    "classroom": ("indoors, classroom, desk", ["window_light", "natural_lighting", "soft_lighting"]),
    "library": ("indoors, library, bookshelf", ["window_light", "soft_lighting"]),
    "office": ("indoors, office, desk", ["fluorescent_lamp", "soft_lighting"]),
    "street": ("outdoors, street, cityscape", ["cinematic_lighting", "rim_lighting"]),
    "beach": ("outdoors, beach, ocean", ["sunlight", "backlighting"]),
    "forest": ("outdoors, forest", ["dappled_sunlight", "volumetric_lighting"]),
    "onsen": ("indoors, onsen, steam, wood", ["soft_lighting", "dimly_lit", "warm_lighting"]),
    "nightclub": ("indoors, nightclub, neon_lights", ["neon_lights", "dimly_lit"]),
    "studio": ("simple_background, studio", ["studio_lighting", "soft_lighting"]),
}

OUTFITS = {
    "female": {
        "sfw": [
            "dress, earrings",
            "blouse, skirt, thighhighs",
            "sweater, jeans",
            "kimono, obi",
            "school_uniform, serafuku",
            "jacket, shirt, pants",
        ],
        "nsfw": ["completely_nude", "lingerie, bra, panties", "open_clothes, shirt"],
    },
    "male": {
        "sfw": ["shirt, pants", "suit, necktie", "jacket, t-shirt, jeans", "gakuran"],
        "nsfw": ["completely_nude", "open_shirt, pants"],
    },
}

NSFW_ACTS = ["vaginal", "sex", "fellatio", "paizuri", "kissing"]
NSFW_POS = ["missionary", "cowgirl_position", "doggystyle", "against_wall", "sitting"]

NEG_BASE = (
    "worst quality, low quality, normal quality, jpeg artifacts, blurry, "
    "bad anatomy, bad hands, extra fingers, missing fingers, extra limbs, "
    "fused fingers, mutated hands, poorly drawn hands, poorly drawn face, "
    "deformed, ugly, watermark, signature, text, username"
)
NEG_SOLO = "1boy, multiple_boys, 2boys, male, penis"
NEG_MALE_SOLO = "1girl, multiple_girls, 2girls"

NONE = ("(none)", "(random)", "", None)

_CHARS: dict[str, list[dict[str, Any]]] | None = None
_POOLS: dict[str, Any] | None = None


def load_pools() -> dict[str, Any]:
    global _POOLS
    if _POOLS is not None:
        return _POOLS
    path = DATA_DIR / "pools.json"
    _POOLS = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    return _POOLS


def load_characters() -> dict[str, list[dict[str, Any]]]:
    global _CHARS
    if _CHARS is not None:
        return _CHARS
    path = DATA_DIR / "characters.json"
    _CHARS = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"female": [], "male": []}
    return _CHARS


def character_choices(subject: str) -> list[str]:
    pool = load_characters().get(subject, [])
    labels = ["(random)"]
    for c in pool:
        labels.append(c.get("label") or c.get("id") or "")
    return [x for x in labels if x]


def _find_char(subject: str, label: str) -> dict[str, Any] | None:
    pool = load_characters().get(subject, [])
    if not label or label == "(random)":
        return random.choice(pool) if pool else None
    for c in pool:
        if c.get("label") == label or c.get("id") == label:
            return c
    return None


# Auto-cast never picks someone whose usual depiction is a child.
_CAST_SKIP = {
    "original",
    "original_male",
    "anya_(spy_x_family)",
    "kamado_nezuko",
    "hinata_hyuuga",
    "midoriya_izuku",
    "gon_freecss",
    "itadori_yuuji",
    "fushiguro_megumi",
    "kamado_tanjirou",
    "eren_yeager",
    "bakugou_katsuki",
    "killua_zoldyck",
    "todoroki_shouto",
    "denji_(chainsaw_man)",
    "ash_ketchum",
    "red_(pokemon)",
    "luffy_monkey_d",
    "naruto_uzumaki",
}
_KEEP_MARK_RE = re.compile(
    r"hime_cut|horns|wings|eyepatch|earrings|ahoge|glasses|scar|halo|fang|freckles|mole|tattoo|"
    r"tail|animal_ears|hair_over_one_eye|hair_ornament|oni|pointy_ears|pointed_ears|heterochromia|"
    r"prosthesis|mechanical|third_eye|stitches|facial_hair|beard|mustache|eyebags|slit_pupils|"
    r"headband|goggles|sunglasses|hair_bun|spiky_hair|flat_top|bob_cut|twintails|drill_hair|hair_tubes|forehead"
)
_SIG_WARDROBE_RE = re.compile(
    r"suit|necktie|bowtie|shirt|blouse|dress|skirt|pants|jeans|jacket|coat|sweater|hoodie|"
    r"bikini|swimsuit|yukata|kimono|lingerie|wool|cotton|silk|satin|knit|serafuku|hakama|maid|"
    r"uniform|vest|plugsuit|cape|cloak|armor|apron|robe|shorts|pleated|glove|boot|hat|leotard|bodysuit"
)


def _people(gender: str) -> list[dict[str, Any]]:
    return [c for c in (load_characters().get(gender) or []) if (c.get("id") or "") not in _CAST_SKIP]


def _gender_of(person: dict[str, Any]) -> str:
    pid = person.get("id") or ""
    for c in load_characters().get("male") or []:
        if c.get("id") == pid:
            return "male"
    return "female"


def _find_named(label: str, prefer: str | None = None) -> dict[str, Any] | None:
    """Match a real name or id. (random) and (none) are not names."""
    text = (label or "").strip()
    if not text or text in ("(none)", "(random)", "none"):
        return None
    order = ("male", "female") if prefer == "male" else ("female", "male")
    for gender in order:
        for c in load_characters().get(gender) or []:
            if c.get("label") == text or c.get("id") == text:
                return c
    return None


def _pick_one(gender: str, used: set[str], grown: bool = False) -> dict[str, Any] | None:
    """Someone at random. For a revealing scene (grown) only a clear adult (lib/ages.py)."""
    pool = [c for c in _people(gender) if (c.get("id") or "") not in used and (not grown or ages.adult(c.get("label"), gender))]
    return random.choice(pool) if pool else None


def _as_labels(value) -> list[str]:
    if value is None:
        return []
    raw = [value] if isinstance(value, str) else list(value) if isinstance(value, (list, tuple)) else []
    out = []
    for item in raw:
        text = str(item or "").strip()
        if text and text not in ("(none)", "(random)", "none"):
            out.append(text)
    return out


def _count_word(kind: str, n: int) -> str:
    if n <= 0:
        return ""
    if n == 1:
        return "1boy" if kind == "boy" else "1girl"
    if n >= 6:
        return "6+boys" if kind == "boy" else "6+girls"
    return f"{n}{'boys' if kind == 'boy' else 'girls'}"


def _lean_signature(char: dict[str, Any]) -> list[str]:
    """Identity marks only. Hair, eyes, skin, and clothes already have their own fields."""
    dupes = set()
    for key in ("hair_color", "hair_length", "hair_style", "eyes", "skin", "body", "breasts"):
        val = char.get(key) or ""
        if val:
            dupes.add(norm_tag(val))
    kept: list[str] = []
    for raw in char.get("signature") or []:
        k = norm_tag(raw)
        if not k or k in {norm_tag(s) for s in kept}:
            continue
        if _SIG_WARDROBE_RE.search(k) and not _KEEP_MARK_RE.search(k):
            continue
        if k in dupes and not re.search(r"hime_cut|ahoge|twintails|drill_hair", k):
            continue
        kept.append(str(raw))
    marks = [s for s in kept if _KEEP_MARK_RE.search(norm_tag(s))]
    rest = [s for s in kept if s not in marks]
    return (marks + rest)[:4]


_FEMALE_SHAPE_RE = re.compile(
    r"^(flat_chest|small_breasts|medium_breasts|large_breasts|huge_breasts|"
    r"gigantic_breasts|bursting_breasts|wide_hips|narrow_waist|thick_thighs|"
    r"huge_ass|belly|pregnant)$"
)
_PROPORTION_RE = re.compile(
    r"^(flat_chest|small_breasts|medium_breasts|large_breasts|huge_breasts|"
    r"gigantic_breasts|bursting_breasts|petite|slim|skinny|athletic|curvy|plump|"
    r"muscular|muscular_female|muscular_male|toned_male|bara|stocky|tall|short|"
    r"thick|hourglass|wide_hips|narrow_waist|thick_thighs|huge_ass|belly|soft_belly|"
    r"abs|broad_shoulders|toned)$"
)


def _proportions_on(flag) -> bool:
    """Missing means on. Only an explicit false turns body tags off."""
    return flag is not False


_HAIR_COLOR_TAG = re.compile(
    r"^(black|white|blonde|brown|red|blue|green|pink|purple|aqua|silver|grey|gray|orange|"
    r"yellow|turquoise|light_brown|dark_blue|platinum_blonde)_hair$"
)
_HAIR_LENGTH_TAG = re.compile(
    r"^(bald|very_short_hair|short_hair|medium_hair|long_hair|very_long_hair|absurdly_long_hair)$"
)
_BREAST_TAG = re.compile(
    r"^(tiny|small|medium|large|huge|gigantic|bursting|big)_breasts$|^flat_chest$"
)
_BUILD_TAG = re.compile(
    r"^(petite|slim|skinny|athletic|curvy|plump|muscular|toned|tall|hourglass|thick|chubby|"
    r"wide_hips|narrow_waist|thick_thighs|huge_ass|belly|soft_belly|abs|broad_shoulders)$"
)
_HAIR_STYLE_WORDS = {
    "twintails", "ponytail", "braid", "hair_bun", "double_bun", "side_ponytail",
    "hime_cut", "ahoge", "drill_hair", "wavy_hair", "straight_hair", "curly_hair", "messy_hair",
}
_YURI_MALE_ACTS = {
    "vaginal", "sex", "clothed_sex", "fellatio", "paizuri", "handjob",
    "irrumatio", "deepthroat", "footjob",
    "double_penetration", "penis_on_face", "imminent_fellatio",
    "imminent_penetration", "imminent_vaginal", "imminent_anal",
    "sumata", "thigh_sex", "thighjob", "intercrural", "sex_from_behind",
    "stealth_sex", "reverse_upright_straddle",
}
_YURI_MALE_POS = {
    "missionary", "cowgirl_position", "reverse_cowgirl_position",
    "mating_press", "prone_bone", "standing_sex", "full_nelson",
    "spitroast", "suspended_congress", "piledriver", "amazon_position",
    "sex_from_behind",
}
_YURI_SAFE_ACTS = ["cunnilingus", "tribadism", "fingering"]
_YURI_SAFE_POS = ["scissoring", "69", "on_bed", "facesitting", "sitting"]


def _cluster_identity(chunk: list[str]) -> list[str]:
    """Name, hair, eyes, skin, mark, then build. Shared scene tags are not in this slice."""
    buckets: dict[str, list[str]] = {
        key: []
        for key in ("id", "series", "color", "length", "style", "eyes", "skin", "mark", "breasts", "build")
    }
    for i, raw in enumerate(chunk):
        text = str(raw)
        k = norm_tag(text)
        if i == 0:
            buckets["id"].append(raw)
        elif text.strip().startswith("("):
            buckets["series"].append(raw)
        elif _HAIR_COLOR_TAG.match(k):
            buckets["color"].append(raw)
        elif _HAIR_LENGTH_TAG.match(k):
            buckets["length"].append(raw)
        elif k.endswith("_hair") or k in _HAIR_STYLE_WORDS:
            buckets["style"].append(raw)
        elif k.endswith("_eyes") or k == "heterochromia":
            buckets["eyes"].append(raw)
        elif k.endswith("_skin") or k == "tan":
            buckets["skin"].append(raw)
        elif _BREAST_TAG.match(k):
            buckets["breasts"].append(raw)
        elif _BUILD_TAG.match(k):
            buckets["build"].append(raw)
        else:
            buckets["mark"].append(raw)
    out: list[str] = []
    for key in ("id", "series", "color", "length", "style", "eyes", "skin", "mark", "breasts", "build"):
        out.extend(buckets[key])
    return out


def _keep_yuri(act: str, pos: str, act_pool: list[str], pos_pool: list[str]) -> tuple[str, str]:
    """A yuri act stays between the women. Vaginal and missionary pull a man into the frame."""
    if norm_tag(act) in _YURI_MALE_ACTS:
        safe_acts = [a for a in act_pool if norm_tag(a) not in _YURI_MALE_ACTS] or list(_YURI_SAFE_ACTS)
        act = _pick_fresh(safe_acts, _RECENT_ACT) or "cunnilingus"
    if norm_tag(pos) in _YURI_MALE_POS:
        safe_pos = [p for p in pos_pool if norm_tag(p) not in _YURI_MALE_POS] or list(_YURI_SAFE_POS)
        pos = _pick_fresh(safe_pos, _RECENT_POSE) or "scissoring"
    return act, pos


def _append_extra(tags: list[str], person: dict[str, Any], gender: str = "female", body_on: bool = True) -> None:
    cid = person.get("id") or ""
    if cid and cid not in tags:
        tags.append(cid)
    raw_cr = person.get("copyright") or ""
    if raw_cr and not _series_already_in_character(cid, raw_cr):
        cr = _copyright(raw_cr)
        if cr and cr not in tags:
            tags.append(cr)
    # Say the hair and the build even when the other person already used the word.
    for key in ("hair_color", "hair_length", "hair_style", "eyes", "skin"):
        val = person.get(key) or ""
        if val:
            tags.append(val)
    sigs = _lean_signature(person)
    if sigs and sigs[0] not in tags:
        tags.append(sigs[0])
    if not body_on:
        return
    male = gender == "male"
    breasts = person.get("breasts") or ""
    if breasts and not male:
        tags.append(breasts)
    for piece in expand_body_tags(person.get("body") or ""):
        if male and _FEMALE_SHAPE_RE.match(norm_tag(piece)):
            continue
        if piece:
            tags.append(piece)


def _pick(seq, empty_ok=False):
    seq = [x for x in seq if x or empty_ok]
    if not seq:
        return ""
    return random.choice(seq)


def _chosen(label: str, pool: list[str], chance: float = 1.0) -> str:
    if label == "(none)":
        return ""
    if label and label not in NONE:
        return label
    if chance < 1.0 and random.random() > chance:
        return ""
    return _pick(pool) if pool else ""


def _copyright(raw: str) -> str:
    raw = (raw or "").strip()
    if not raw:
        return ""
    if raw.startswith("(") and raw.endswith(")"):
        return raw
    return f"({raw})"


def _series_already_in_character(name: str, series: str) -> bool:
    """The character id already carries this series as _(series)."""
    bare = (series or "").strip()
    if len(bare) >= 2 and bare[0] == "(" and bare[-1] == ")":
        inner = bare[1:-1]
        if inner.count("(") == inner.count(")"):
            bare = inner
    bare = bare.replace("\\(", "(").replace("\\)", ")")
    if not bare or bare == "original":
        return False
    needle = f"_({bare})"
    for part in str(name or "").split(","):
        raw = part.strip().replace("\\(", "(").replace("\\)", ")")
        if needle in raw:
            return True
    return False


def _keep_name(tags: list[str], name: str, off=()) -> list[str]:
    """A name that reads like clothing (toga_himiko, tohru_(maidragon)) is dropped by the garment rules: put it back.
    The twin of keepName in the web app."""
    def same(t) -> str:
        return str(t or "").replace("\\", "").strip().lower()

    if not name or name.startswith("original") or not tags or any(same(name) in same(t) for t in tags) or same(name) in {same(t) for t in off}:
        return tags
    at = next((i for i, t in enumerate(tags) if not re.match(r"^(solo|solo_focus|\d\+?(girl|boy)s?|couple|hetero|yuri|yaoi|multiple_(girls|boys))$", same(t))), len(tags))
    return [*tags[:at], name, *tags[at:]]


def _escape_danbooru_qualifiers(tag: str) -> str:
    """Forge reads () as attention. Keep name_(series) as one tag."""
    s = str(tag or "")
    if "_(" not in s or "\\(" in s or "<lora:" in s.lower():
        return s
    return re.sub(r"_\(([^()]*)\)", lambda m: "_\\(" + m.group(1) + "\\)", s)


_RECENT_PLACES: list[str] = []
_RECENT_SCOPE_PLACES: dict[str, list[str]] = {}
_RECENT_PLACE_N = 24
_RECENT_POSE: list[str] = []
_RECENT_ACT: list[str] = []
_RECENT_CHAR_ACT: list[str] = []
_RECENT_FRAME: list[str] = []
_RECENT_ANGLE: list[str] = []
_RECENT_LIGHT: list[str] = []
_RECENT_ATMOS: list[str] = []
_RECENT_SLOT_N = 16


def _place_id(tags: str) -> str:
    blob = (tags or "").lower()
    if re.search(r"simple_background|black_background|grey_background|gray_background|white_background", blob):
        return "studio"
    skip = {"indoors", "outdoors", "detailed_background", "scenery", "nature"}
    bits: list[str] = []
    for raw in (tags or "").split(","):
        k = norm_tag(raw)
        if k and k not in skip and k not in bits:
            bits.append(k)
        if len(bits) >= 4:
            break
    if bits:
        return "|".join(bits)
    pid = vignette_place_id(blob)
    if pid and pid not in ("indoor", "outdoor"):
        return pid
    for key in PLACE_KEYS:
        if re.search(rf"\b{re.escape(key)}\b", blob):
            return key
    return pid or (blob.split(",")[0] if blob else "place").strip()[:40]


_PLACE_FAMILY_SKIP = {
    "indoors",
    "outdoors",
    "detailed_background",
    "scenery",
    "nature",
    "day",
    "night",
    "sunset",
    "sunrise",
    "evening",
    "morning",
    "dusk",
    "dawn",
    "noon",
}
_RECENT_SCENES: list[str] = []


def _place_family(tags: str) -> str:
    """The place itself, not the extra props. beach, ocean, sunset is still beach."""
    for raw in (tags or "").split(","):
        k = norm_tag(raw)
        if k and k not in _PLACE_FAMILY_SKIP:
            return k
    return _place_id(tags)


def _family_of_id(pid: str) -> str:
    for bit in str(pid or "").split("|"):
        if bit and bit not in _PLACE_FAMILY_SKIP:
            return bit
    return str(pid or "")


def _scene_sig(place: str, pose: str, outfit: str) -> str:
    from .extras import outfit_family

    return f"{_place_family(place)}|{norm_tag(pose)}|{outfit_family(outfit)}"


def _scene_seen(place: str, pose: str, outfit: str) -> bool:
    sig = _scene_sig(place, pose, outfit)
    return bool(sig.strip("|")) and sig in _RECENT_SCENES[-18:]


def _note_scene(place: str, pose: str, outfit: str) -> None:
    sig = _scene_sig(place, pose, outfit)
    if not sig.strip("|"):
        return
    _RECENT_SCENES.append(sig)
    del _RECENT_SCENES[:-24]


def _remember_slot(seq: list[str], val: str, n: int) -> None:
    if not val:
        return
    seq.append(val)
    del seq[:-n]


def _pick_fresh(pool: list[str], recent: list[str]) -> str:
    pool = [x for x in (pool or []) if x]
    if not pool:
        return ""
    for cut in (len(recent), max(0, len(recent) // 2), 1, 0):
        ban = set(recent[-cut:] if cut else [])
        fresh = [x for x in pool if x not in ban]
        if fresh:
            return _pick(fresh)
    return _pick(pool)


def _pool_settings() -> list[tuple[str, list[str]]]:
    pools = load_pools()
    lights_fallback = ["soft_lighting"]
    extra = list(pools.get("lighting") or [])[:8] or lights_fallback
    out: list[tuple[str, list[str]]] = []
    for g in pools.get("settings") or []:
        lights = SETTINGS.get(g.get("id") or "", (None, extra))[1] or extra
        for loc in g.get("locations") or []:
            tags = loc.get("tags") or ""
            if tags:
                out.append((tags, list(lights)))
    return out


_PLACES_LOADED = False


def _ensure_place_memory() -> None:
    global _PLACES_LOADED
    if _PLACES_LOADED:
        return
    _PLACES_LOADED = True
    try:
        from .history import load_rolls

        saved = load_rolls("places")
        if saved and not _RECENT_PLACES:
            _RECENT_PLACES.extend(saved[-_RECENT_PLACE_N:])
    except Exception:
        pass


def _remember_place(tags: str, scope: str = "") -> None:
    _ensure_place_memory()
    pid = _place_id(tags)
    _RECENT_PLACES.append(pid)
    del _RECENT_PLACES[:-_RECENT_PLACE_N]
    key = (scope or "any").strip().lower() or "any"
    seq = _RECENT_SCOPE_PLACES.setdefault(key, [])
    seq.append(pid)
    del seq[:-_RECENT_PLACE_N]
    try:
        from .history import save_rolls

        save_rolls("places", _RECENT_PLACES)
    except Exception:
        pass


# Exact tag match. A name of 4+ letters also hits a compound tag (pool → wading_pool).
_PLACE_KIND: dict[str, dict[str, set[str]]] = {
    "home": {
        "yes": {
            "bedroom", "living_room", "kitchen", "balcony", "hotel", "hotel_room", "cafe",
            "apartment", "bathroom", "sunroom", "garden", "park", "bookstore", "patio",
            "picnic", "window_seat", "meadow", "loft",
        },
        "no": {"dungeon", "hospital", "arcade", "nightclub", "warehouse", "gym", "alley", "highway"},
    },
    "lingerie": {
        "yes": {
            "bedroom", "hotel", "hotel_room", "bathroom", "shower", "living_room", "balcony",
            "rooftop", "dressing_room", "fitting_room", "photo_studio", "vanity", "boudoir",
            "penthouse", "sunroom", "loft", "closet", "pavilion", "window_seat", "canopy_bed",
        },
        "no": {
            "recording_studio", "microphone", "headphones", "hospital", "gym", "arcade",
            "classroom", "library", "server_room", "crowd", "mountain", "forest", "dungeon",
            "kitchen", "desk", "nightclub", "disco", "onsen", "bathhouse", "pool", "beach",
            "ocean", "street", "alley", "warehouse", "school", "cafe", "office",
            "castle", "throne", "ruins", "temple", "cave", "keep", "battlement",
            "great_hall", "armory",
        },
    },
    "water": {
        "yes": {
            "beach", "pool", "ocean", "onsen", "bathhouse", "underwater", "pier", "hot_spring",
            "lake", "river", "riverbank", "shore", "lagoon", "yacht", "waterfall", "wading_pool",
            "jacuzzi", "harbor", "grotto", "cabana", "boardwalk", "cenote", "tide_pool",
            "sandbar", "cove", "cruise_ship", "hot_tub", "shallow_water", "jungle",
        },
        "no": {"classroom", "office", "hospital", "bedroom", "kitchen", "nightclub", "library", "dungeon", "warehouse"},
    },
    "action": {
        "yes": {
            "rooftop", "alley", "street", "ruins", "castle", "gym", "temple", "mountain",
            "dungeon", "forest", "bridge", "city", "cityscape", "desert", "park", "shrine",
            "dojo", "arena", "warehouse", "parking_garage", "cliff", "highway", "overpass",
            "torii", "skyscraper",
        },
        "no": {
            "bedroom", "bathroom", "kitchen", "onsen", "bathhouse", "cafe", "classroom",
            "office", "hospital", "recording_studio", "beach", "pool", "hotel", "hotel_room",
            "boudoir", "shower", "dressing_room",
        },
    },
    "figure": {
        "yes": {
            "photo_studio", "studio", "rooftop", "forest", "beach", "ruins", "bedroom",
            "balcony", "mountain", "temple", "park", "lake", "onsen", "greenhouse", "cliff",
            "garden", "loft", "shrine", "waterfall", "meadow", "boudoir", "sunroom",
            "pavilion", "lagoon",
        },
        "no": {
            "recording_studio", "microphone", "classroom", "office", "hospital", "arcade",
            "casino", "nightclub", "crowd", "warehouse", "parking_garage", "highway", "dungeon",
        },
    },
}
_KIND_ALIAS = {
    "lingerie_place": "lingerie",
    "action_place": "action",
    "figure_place": "figure",
}


def _place_tag_list(tags: str) -> list[str]:
    out: list[str] = []
    for raw in (tags or "").split(","):
        k = raw.strip().lower().replace(" ", "_")
        if k:
            out.append(k)
    return out


def _tag_hits(tag: str, name: str) -> bool:
    if tag == name:
        return True
    if len(name) < 4:
        return False
    return name in tag.split("_")


def _has_place_tag(tags: str, names: set[str]) -> bool:
    listed = _place_tag_list(tags)
    for name in names:
        for tag in listed:
            if _tag_hits(tag, name):
                return True
    return False


def _place_matches_kind(tags: str, kind: str) -> bool:
    kind = _KIND_ALIAS.get(kind, kind)
    spec = _PLACE_KIND.get(kind)
    if not spec:
        return True
    if spec["no"] and _has_place_tag(tags, spec["no"]):
        return False
    if spec["yes"] and not _has_place_tag(tags, spec["yes"]):
        return False
    return True


def _resolve_setting(setting_key: str, outfit_scope: str = "any", story_genre: str = "") -> tuple[str, list[str]]:
    _ensure_place_memory()
    pools = load_pools()
    lights_fallback = ["soft_lighting"]
    scope = (outfit_scope or "").strip().lower()
    genre = (story_genre or "").strip().lower()
    prefer = ""
    if genre == "cozy" or scope == "leisure":
        prefer = "home"
    elif scope == "lingerie":
        prefer = "lingerie"
    elif scope == "swimwear":
        prefer = "water"
    elif scope == "action":
        prefer = "action"
    elif scope == "nude":
        prefer = "figure"
    mem_key = scope if scope and scope != "any" else (prefer or "any")
    if setting_key and setting_key not in NONE and ": " in setting_key:
        want = setting_key.split(": ", 1)[1]
        for g in pools.get("settings") or []:
            for loc in g.get("locations") or []:
                if loc.get("label") == want and loc.get("tags"):
                    lights = SETTINGS.get(g.get("id") or "", (None, lights_fallback))[1]
                    extra = list(pools.get("lighting") or [])
                    tags = _scrub_place(loc["tags"])
                    _remember_place(tags, mem_key)
                    return tags, lights or extra[:8] or lights_fallback
    if setting_key in SETTINGS:
        tags, lights = SETTINGS[setting_key]
        tags = _scrub_place(tags)
        _remember_place(tags, mem_key)
        return tags, lights
    pool = _pool_settings()
    if not pool:
        tags, lights = SETTINGS[_pick(list(SETTINGS.keys()))]
        tags = _scrub_place(tags)
        _remember_place(tags, mem_key)
        return tags, lights
    if prefer:
        all_pref = [item for item in pool if _place_matches_kind(item[0], prefer)]
        src = all_pref or pool
    else:
        src = pool
    ids = [_place_id(item[0]) for item in src]
    uniq_n = len(set(ids)) or 1
    # Ban places this scope already used, and places any scope just delivered.
    # A lingerie bedroom and a home bedroom were both allowed, so the picture repeated.
    scope_recent = _RECENT_SCOPE_PLACES.get(mem_key, [])
    global_recent = list(_RECENT_PLACES)
    ban_n = max(0, min(len(scope_recent), uniq_n - 1))
    ban = set(scope_recent[-ban_n:]) if ban_n else set()
    g_ban_n = max(0, min(len(global_recent), uniq_n - 1))
    if g_ban_n:
        ban |= set(global_recent[-g_ban_n:])
    fam_uniq = len({_place_family(item[0]) for item in src}) or 1
    fam_ban_n = max(0, min(len(scope_recent), fam_uniq - 1)) if fam_uniq > 1 else 0
    fam_ban = {_family_of_id(x) for x in scope_recent[-fam_ban_n:]} if fam_ban_n else set()
    g_fam_n = max(0, min(len(global_recent), fam_uniq - 1)) if fam_uniq > 1 else 0
    if g_fam_n:
        fam_ban |= {_family_of_id(x) for x in global_recent[-g_fam_n:]}
    id_fresh = [item for item in src if _place_id(item[0]) not in ban]
    fresh = [item for item in id_fresh if _place_family(item[0]) not in fam_ban]
    candidates = fresh or id_fresh or src
    tags, lights = _pick(candidates)
    tags = _scrub_place(tags)
    _remember_place(tags, mem_key)
    return tags, lights


_SFW_LEWD_OUTFIT = re.compile(
    r"micro_bikini|slingshot_swimsuit|thong_bikini|oiled_skin|naked_apron|underwear_only"
)


def _outfits_for_styles(subject: str, mode: str, style_ids: list[str]) -> list[dict]:
    nsfw = mode == "nsfw"
    wanted = set(style_ids or [])
    out = []
    for o in load_pools().get("outfits") or []:
        g = o.get("gender") or "female"
        style = str(o.get("style") or "")
        if subject == "male" and g != "male" and not style.startswith("m_"):
            continue
        if subject != "male" and (g == "male" or style.startswith("m_")):
            continue
        if (not nsfw) and o.get("nsfw"):
            continue
        if (not nsfw) and _SFW_LEWD_OUTFIT.search(o.get("tags") or ""):
            continue
        if wanted and style not in wanted and not any(style.startswith(w) for w in wanted):
            continue
        out.append(o)
    return out


def _resolve_outfit(subject: str, mode: str, outfit_label: str, sk_tags: str, char, use_default_outfit: bool = True) -> str:
    nsfw = mode == "nsfw"
    if outfit_label and outfit_label not in NONE:
        for o in load_pools().get("outfits") or []:
            if o.get("label") == outfit_label and o.get("tags"):
                return o["tags"]
    # Shared with the web app: checkbox ON → canon outfit; OFF → place-matched fashion.
    # Outfit dropdown and outfit_scope still win (caller applies scope after this).
    if use_default_outfit and char and char.get("default_outfit"):
        bits = filter_outfit_tags(split_tags(char["default_outfit"]), "", sk_tags)
        if bits:
            return ", ".join(bits)
    styles = fashion_ids_for_setting(sk_tags, subject)
    paired = _outfits_for_styles(subject, mode, styles)
    if not paired:
        fallback = ["m_casual"] if subject == "male" else ["casual", "modern"]
        paired = _outfits_for_styles(subject, mode, fallback)
    if paired:
        picked = _pick(paired)
        return picked.get("tags") or ""
    outfits = OUTFITS[subject]["nsfw" if nsfw else "sfw"]
    return _pick(outfits)


def _ensure_place_outfit(tags: list[str], subject: str, mode: str, place: str, framing: str, story) -> list[str]:
    """Place filters may strip every garment and leave only hood/bare_shoulders."""
    if any(is_real_garment(t) for t in tags):
        return tags
    scope = current_outfit_scope()
    if scope == "nude":
        return tags
    if scope in ("swimwear", "lingerie", "leisure"):
        bits = filter_gender_wardrobe(
            split_tags(apply_outfit_scope("", scope, "nsfw" if mode == "nsfw" else "sfw", subject, place=place)),
            subject,
        )
        bits = [t for t in bits if t and not is_costume_signature(t)]
        if any(is_real_garment(t) for t in bits):
            return list(tags) + [t for t in bits if t and t not in tags]
    raw = _resolve_outfit(subject, mode, "(random)", place, None, False)
    bits = filter_gender_wardrobe(filter_outfit_tags(split_tags(raw), framing, place), subject)
    bits = strip_forbid(bits, story, keep=keep_scoped_tag)
    bits = [t for t in bits if t and not is_costume_signature(t)]
    if not any(is_real_garment(t) for t in bits):
        blob = (place or "").lower()
        if re.search(r"beach|pool|ocean|underwater", blob):
            bits = ["bikini"] if subject != "male" else ["swim_trunks"]
        elif re.search(r"onsen|bathhouse|hot_spring", blob):
            bits = ["towel"]
        elif re.search(r"gym|locker", blob):
            bits = ["sports_bra", "bike_shorts"] if subject != "male" else ["tank_top", "shorts"]
        else:
            bits = ["sweater", "skirt"] if subject != "male" else ["shirt", "pants"]
        filtered = filter_outfit_tags(bits, framing, place)
        # A framing/place filter must never strip the last-resort garment to
        # nothing — that reintroduces the accidental-nudity case we guard against.
        bits = filtered if any(is_real_garment(t) for t in filtered) else bits
    return list(tags) + [t for t in bits if t and t not in tags]


def _pool(key: str, fallback: list[str] | None = None) -> list[str]:
    return list(load_pools().get(key) or fallback or [])


_BAD_GLASS_MIRROR = {
    "against_glass",
    "looking_at_mirror",
    "mirror",
    "mirror_reflection",
    "hand_mirror",
    "bathroom_mirror",
}
_BAD_LAMP_CANDLE = {
    "lamp",
    "bedside_lamp",
    "oil_lamp",
    "desk_lamp",
    "table_lamp",
    "floor_lamp",
    "candles",
    "candle",
    "candlelight",
}
_BAD_JUNK = {"dynamic_angle", "atmospheric"}


def _no_glass(seq: list[str]) -> list[str]:
    ban = _BAD_GLASS_MIRROR | _BAD_LAMP_CANDLE | _BAD_JUNK
    return [x for x in (seq or []) if norm_tag(x) not in ban]


def _scrub_place(tags: str) -> str:
    ban = _BAD_GLASS_MIRROR | _BAD_LAMP_CANDLE
    bits = [
        t.strip()
        for t in (tags or "").split(",")
        if t.strip() and norm_tag(t) not in ban
    ]
    return ", ".join(bits)


_SFW_UGLY_POSE = {
    "sitting_on_lap",
    "sitting_on_person",
    "all_fours",
    "fetal_position",
    "standing_split",
    "prone",
    "lying_on_stomach",
    "hunched_over",
    "slouching",
    "handstand",
}

# A locked standing pose loses to any of these in the body rank, the
# sit-over-stand rule, or the quality sink. Random legs and actions must not
# offer them when the pose dropdown is already standing.
_FIGHTS_STANDING_RE = re.compile(
    r"^(sitting|seiza|wariza|indian_style|yokozuwari|straddling|lotus_position|sitting_sideways|"
    r"lying|on_back|on_stomach|on_side|all_fours|kneeling|squatting|crouching|reclining|"
    r"bent_over|leaning|leaning_on_rail|leaning_to_the_side|leaning_forward|leaning_back|"
    r"fighting_stance|dynamic_pose|superhero_landing|contrapposto|jumping|running|"
    r"on_one_knee|arched_back|floating|walking|stretching|twisted_torso|standing_on_one_leg|"
    r"curled_up|fetal_position|sleeping|tiptoes)$|^sitting_"
)


def _fights_locked_standing(tag: str) -> bool:
    k = norm_tag(tag or "")
    if not k or k == "standing":
        return False
    if _FIGHTS_STANDING_RE.match(k):
        return True
    # A specific upright that is also a primary body sorts ahead of standing
    # and the body rule then deletes the locked pose.
    return k in set(load_rules().get("primaryBody") or [])


def _pose_pool(subject: str, mode: str) -> list[str]:
    nsfw = mode == "nsfw"
    if subject == "male":
        raw = _pool("poseMaleNsfw" if nsfw else "poseMaleSfw", POSES["nsfw" if nsfw else "sfw"])
    else:
        raw = _pool("poseNsfw" if nsfw else "poseSfw", POSES["nsfw" if nsfw else "sfw"])
    raw = _no_glass(raw)
    if not nsfw:
        raw = [p for p in raw if p not in _SFW_UGLY_POSE]
    return raw


def _toy_use_act(toy: str) -> str:
    """Map a toy noun to a use-act. Empty = worn-in-place (plug), never a loose prop."""
    k = norm_tag(toy)
    if re.search(r"dildo|sybian", k) or k in ("object_insertion", "dildo_riding"):
        return "riding_dildo"
    if re.search(r"vibrator|hitachi|wand|egg_vibrator|bullet", k) or k == "sex_toy":
        return "using_vibrator"
    return ""


def _list_pool(base: str, subject: str, mode: str) -> list[str]:
    nsfw = mode == "nsfw"
    male = subject == "male"
    keys = []
    if male:
        keys.append(f"{base}Male{'Nsfw' if nsfw else 'Sfw'}")
    keys.append(f"{base}{'Nsfw' if nsfw else 'Sfw'}")
    for k in keys:
        got = _pool(k)
        if got:
            return _no_glass(got)
    return []


def _apply_role_nsfw_partner(tags: list[str], subject: str, costume_role: str) -> list[str]:
    """Fantasy roles meet a monster. Every role partner scene gets one kink cluster."""
    out = list(tags)
    fantasy = role_is_fantasy(costume_role)
    monster_re = re.compile(r"\b(?:orc|goblin|minotaur|tentacles|tentacle_sex|monster|monster_girl|lamia)\b")
    kink_ids = {"bondage", "bound_wrists", "creampie", "stomach_bulge", "torn_clothes"}
    monster = any(monster_re.search(norm_tag(t)) for t in out)
    kink = any(norm_tag(t) in kink_ids for t in out)
    if fantasy and not monster:
        pack = fantasy_partner_tags("male" if subject == "male" else "female")
    elif not kink:
        pack = role_kink_extra()
    else:
        pack = []
    tentacles = any(norm_tag(t) in {"tentacles", "tentacle_sex"} for t in list(out) + list(pack))
    if fantasy:
        drop = {"faceless_male", "faceless_female"}
        if tentacles:
            drop.update({"1boy", "2boys"})
        out = [t for t in out if norm_tag(t) not in drop]
        if not any(norm_tag(t) == "couple" for t in out):
            out.append("couple")
    have = {norm_tag(t) for t in out}
    add = [t for t in pack if norm_tag(t) not in have]
    insert_at = 0
    for i, t in enumerate(out):
        if norm_tag(t) in {
            "1girl", "1boy", "2girls", "2boys", "couple",
            "female_focus", "male_focus", "hetero", "solo_focus",
        }:
            insert_at = i + 1
    return out[:insert_at] + add + out[insert_at:]


# One stored body id expands to Danbooru tags. fit_thick is athletic plus
# thick thighs. The coined id is not a tag and it is not a LoRA.
# hourglass is a stored id. The Danbooru tag draws a glass timer, so the
# prompt gets wide hips and a narrow waist.
_BODY_PACKAGES = {
    "petite": ("petite", []),
    "slim": ("slim", ["narrow_waist"]),
    "skinny": ("skinny", []),
    "athletic": ("athletic", ["narrow_waist"]),
    "curvy": ("curvy", ["wide_hips", "narrow_waist", "thick_thighs"]),
    "hourglass": ("", ["wide_hips", "narrow_waist", "thick_thighs"]),
    "thick": ("thick", ["thick_thighs", "wide_hips", "huge_ass"]),
    "fit_thick": ("athletic", ["thick_thighs", "wide_hips", "narrow_waist"]),
    "plump": ("plump", ["thick_thighs", "wide_hips", "huge_ass", "belly"]),
    "muscular": ("muscular", ["abs"]),
    "muscular_female": ("muscular_female", ["abs"]),
    "muscular_male": ("muscular_male", ["abs", "broad_shoulders"]),
    "bara": ("bara", ["broad_shoulders"]),
    "stocky": ("stocky", ["broad_shoulders"]),
    "tall": ("tall", []),
    "short": ("short", []),
    "toned_male": ("toned_male", []),
}
_THIN_BODY_SKIPS_MATURE = {"petite", "skinny", "short"}


# When the position is random, roll among scenes that can be built out.
# A locked position still wins. A costume role keeps its own preference.
_PLANNED_SEX_POS = {
    "anal": [
        "doggystyle",
        "sex_from_behind",
        "prone_bone",
        "bent_over",
        "cowgirl_position",
        "missionary",
        "standing_sex",
    ],
    "vaginal": [
        "missionary",
        "cowgirl_position",
        "doggystyle",
        "sex_from_behind",
        "standing_sex",
        "mating_press",
        "reverse_cowgirl_position",
    ],
    "sex": [
        "missionary",
        "doggystyle",
        "cowgirl_position",
        "standing_sex",
        "sex_from_behind",
        "mating_press",
    ],
    "fellatio": ["kneeling", "sitting", "on_bed"],
    "deepthroat": ["kneeling", "sitting", "on_bed"],
    "irrumatio": ["kneeling", "sitting", "on_bed"],
    "paizuri": ["sitting", "kneeling", "lying"],
    "cunnilingus": ["lying", "on_back", "spread_legs"],
}


def expand_body_tags(val: str) -> list[str]:
    out: list[str] = []
    for part in str(val or "").split(","):
        k = norm_tag(part)
        if not k:
            continue
        pack = _BODY_PACKAGES.get(k)
        bits = [pack[0], *pack[1]] if pack else [k]
        for bit in bits:
            if bit and bit not in out:
                out.append(bit)
    return out


# Include → NSFW off. The final cohere can put breasts_out back on a covered
# nipple act (a raincoat counts as a coat), so this runs before the clothing
# safety net and again after the last cohere.
_NSFW_INCLUDE_OFF_RE = re.compile(
    r"vibrator|dildo|masturb|fingering|riding_dildo|object_insertion|"
    r"spreading_own|holding_sex_toy|holding_vibrator|holding_dildo|"
    r"presenting|hand_between|hand_on_own_crotch|covering_crotch|"
    r"shirt_lift|skirt_lift|panty_pull|hump|flashing|exhibition|"
    r"clothes_lift|breasts_out|upskirt|pulling_own",
)


def _strip_nsfw_when_include_off(tags: list[str]) -> list[str]:
    return [t for t in tags if not _NSFW_INCLUDE_OFF_RE.search(norm_tag(t))]


_GROUP_SCENE = {"group_sex", "orgy", "threesome"}
_COMPANION_ACTS = {
    "mixed": ["fellatio", "paizuri", "handjob", "cunnilingus"],
    "yuri": ["cunnilingus", "tribadism", "fingering"],
    "yaoi": ["fellatio", "handjob", "anal"],
}


def _ensure_group_companion(tags: list[str], girls: int, boys: int) -> list[str]:
    """One extra act for a group, plus people looking at each other."""
    keys = {norm_tag(t) for t in tags}
    if not (keys & _GROUP_SCENE):
        return tags
    if girls and boys:
        pool = _COMPANION_ACTS["mixed"]
    elif boys:
        pool = _COMPANION_ACTS["yaoi"]
    else:
        pool = _COMPANION_ACTS["yuri"]
    already = [a for a in pool if norm_tag(a) in keys]
    missing = [a for a in pool if norm_tag(a) not in keys]
    if len(already) < 2 and missing:
        recent = {norm_tag(a) for a in _RECENT_ACT[-16:]}
        fresh = [a for a in missing if norm_tag(a) not in recent]
        pick = _pick(fresh or missing)
        if pick:
            tags.append(pick)
            _remember_slot(_RECENT_ACT, pick, _RECENT_SLOT_N)
            keys.add(norm_tag(pick))
    if "looking_at_another" not in keys:
        tags.append("looking_at_another")
    return tags


def build_prompt(
    *,
    subject: str = "female",
    mode: str = "sfw",
    character_label: str = "(random)",
    setting_key: str = "(random)",
    pose_label: str = "(random)",
    arms_label: str = "(random)",
    legs_label: str = "(random)",
    action_label: str = "(random)",
    framing_label: str = "(random)",
    angle_label: str = "(random)",
    gaze_label: str = "(random)",
    lighting_label: str = "(random)",
    outfit_label: str = "(random)",
    scenario_label: str = "(random)",
    act_label: str = "(random)",
    position_label: str = "(random)",
    fluids_label: str = "(random)",
    toy_label: str = "(none)",
    bdsm_label: str = "(none)",
    nudity_label: str = "(random)",
    expr_label: str = "(random)",
    include: dict[str, bool] | None = None,
    atmosphere: bool = True,
    perfect_image: bool = True,
    outfit_scope: str = "any",
    nsfw_bias: str = "balanced",
    model_profile: str = "illustrious",
    always_include: str = "",
    always_exclude: str = "",
    use_default_outfit: bool = True,
    story_scenes: bool = True,
    story_genre: str = "any",
    costume_role: str = "",
    pin_place: str = "",
    pin_outfit: str = "",
    partner_label: str = "(none)",
    cast_labels=None,
    body_proportions: bool | None = None,
    together_label: str = "Friends",
) -> tuple[str, str]:
    inc = {
        "quality": True,
        "character": True,
        "appearance": True,
        "outfit": True,
        "pose": True,
        "action": True,
        "setting": True,
        "camera": True,
        "lighting": True,
        "nsfw": True,
        "expression": True,
        "fluids": True,
        "toy": True,
        "bdsm": True,
        "nudity": True,
        "negative": True,
    }
    if include:
        inc.update({k: bool(v) for k, v in include.items()})
    body_on = _proportions_on(body_proportions)
    pair_identity = False
    set_keep_mirrors(False)
    set_keep_mirrors(text_asks_mirror(always_include))

    subject = "male" if subject == "male" else "female"
    nsfw = mode == "nsfw"
    set_outfit_scope(outfit_scope)
    set_costume_role("")
    named_partner_now = str(partner_label or "(none)") not in ("", "(none)", "none")
    # A couple is two clear adults, so someone picked at random is one too.
    couple = together.asked(together_label) == "couple" and not nsfw and (named_partner_now or bool(_as_labels(cast_labels)))
    if couple and character_label in NONE:
        character_label = random.choice(sorted(ages.ADULTS[subject]))
    char = _find_char(subject, character_label) if inc["character"] or inc["appearance"] or inc["outfit"] else None

    tags: list[str] = []
    scenario = scenario_label if scenario_label not in NONE else ""
    if nsfw and scenario_label in NONE:
        # A locked character + yuri/yaoi paints two copies of the same person.
        locked_char = bool(char) and character_label not in NONE
        fantasy_bias = costume_role_applies(costume_role, outfit_scope) and role_is_fantasy(costume_role)
        if fantasy_bias:
            pool = ["partner", "partner", "partner", "partner", "solo", "suggestive"]
            scenario = _pick(pool)
        elif subject == "female":
            pool = ["solo", "partner", "solo", "partner", "suggestive"]
            if not locked_char:
                pool.append("yuri")
            scenario = _pick(pool)
        else:
            pool = ["solo", "partner", "solo", "suggestive"]
            if not locked_char:
                pool.append("yaoi")
            scenario = _pick(pool)
    if subject == "female" and scenario == "yaoi":
        scenario = "partner"
    if subject == "male" and scenario == "yuri":
        scenario = "partner"
    # Suggestive is a real choice in either mode: nude/partial, no sex act.
    # Other scenarios still require Mode=nsfw.
    if not nsfw and scenario != "suggestive":
        scenario = ""
    if scenario == "suggestive" and outfit_scope not in ("swimwear", "lingerie", "leisure", "action"):
        outfit_scope = "nude"
        set_outfit_scope("nude")
    role_on = costume_role_applies(costume_role, outfit_scope)
    set_costume_role(costume_role if role_on else "")
    # Story vignettes also use outfitScope "nude" for a naked scene that still has a sex act.
    # The no-sex figure study is only the scope the user (or suggestive) asked for.
    requested_scope = outfit_scope

    lead_id = (char or {}).get("id") or ""
    used_ids = {lead_id} if lead_id else set()
    extras: list[tuple[dict[str, Any], str]] = []

    def _add_person(person: dict[str, Any] | None) -> None:
        if not person:
            return
        pid = person.get("id") or ""
        if not pid or pid in used_ids or pid in _CAST_SKIP:
            return
        used_ids.add(pid)
        extras.append((person, _gender_of(person)))

    partner_text = str(partner_label or "(none)")
    named_partner = partner_text not in ("", "(none)", "(random)", "none")
    named_cast = _as_labels(cast_labels)
    # In an everyday scene a random second character is anyone, of either gender.
    anyone = not nsfw and partner_text == "(random)"
    if scenario in ("yuri", "yaoi", "partner", "group") or named_partner or named_cast or anyone:
        if scenario == "yuri":
            want = "female"
        elif scenario == "yaoi":
            want = "male"
        elif scenario == "partner":
            want = "female" if subject == "male" else "male"
        else:
            want = "male" if subject == "male" else "female"
        def _fits(person: dict[str, Any] | None) -> dict[str, Any] | None:
            if not person or scenario not in ("yuri", "yaoi"):
                return person
            if _gender_of(person) != want:
                return None
            return person

        grown = nsfw or couple or scenario == "suggestive" or outfit_scope in ages.BARE
        if partner_text == "(random)":
            _add_person(_pick_one(random.choice(("female", "male")) if anyone else want, used_ids, grown))
        elif named_partner:
            _add_person(_fits(_find_named(partner_text, prefer=want)))
        for label in named_cast:
            _add_person(_fits(_find_named(label)))
        if nsfw and scenario == "group":
            while len(extras) < 2:
                genders = (["male"] if subject == "male" else ["female"]) + [g for _, g in extras]
                if "female" in genders and "male" not in genders:
                    nxt = _pick_one("male", used_ids, grown)
                elif "male" in genders and "female" not in genders:
                    nxt = _pick_one("female", used_ids, grown)
                else:
                    nxt = _pick_one("female", used_ids, grown) or _pick_one("male", used_ids, grown)
                if not nxt:
                    break
                _add_person(nxt)

    cast_girls = (0 if subject == "male" else 1) + sum(1 for _, g in extras if g != "male")
    cast_boys = (1 if subject == "male" else 0) + sum(1 for _, g in extras if g == "male")
    cast_total = cast_girls + cast_boys
    want_sex = nsfw and scenario not in ("", "suggestive", "solo")

    if inc["character"]:
        if extras or scenario == "group":
            comp: list[str] = []
            if cast_girls:
                comp.append(_count_word("girl", cast_girls))
            if cast_boys:
                comp.append(_count_word("boy", cast_boys))
            if cast_total >= 3 and want_sex:
                comp.append("group_sex")
                if cast_total >= 4:
                    comp.append("orgy")
                if cast_total == 3 and cast_girls == 2 and cast_boys == 1:
                    comp += ["threesome", "ffm_threesome"]
                elif cast_total == 3 and cast_girls == 1 and cast_boys == 2:
                    comp += ["threesome", "mmf_threesome"]
                elif cast_total == 3:
                    comp.append("threesome")
                elif cast_total == 4:
                    comp.append("foursome")
                if cast_boys == 0:
                    comp.append("yuri")
                if cast_girls == 0:
                    comp.append("yaoi")
                if cast_girls >= 3:
                    comp.append("multiple_girls")
                if cast_boys >= 3:
                    comp.append("multiple_boys")
            elif cast_total == 2 and want_sex:
                if cast_girls == 2:
                    comp += ["yuri", "couple", "female_focus"]
                elif cast_boys == 2:
                    comp += ["yaoi", "couple", "male_focus"]
                else:
                    comp += ["couple", "hetero", "male_focus" if subject == "male" else "female_focus"]
            elif cast_girls >= 3:
                comp.append("multiple_girls")
            elif cast_boys >= 3:
                comp.append("multiple_boys")
            tags += comp
        elif scenario == "yuri":
            tags += ["2girls", "couple", "yuri"]
        elif scenario == "yaoi":
            tags += ["2boys", "couple", "yaoi"]
        elif scenario == "partner":
            if subject == "male":
                tags += ["1boy", "1girl", "couple", "male_focus", "faceless_female"]
            else:
                tags += ["1girl", "1boy", "couple", "female_focus", "faceless_male"]
        else:
            tags += ["solo", "1boy"] if subject == "male" else ["solo", "1girl"]

    if char and inc["character"]:
        cid = char.get("id") or ""
        if cid:
            tags.append(cid)
        raw_cr = char.get("copyright") or ""
        if raw_cr and not _series_already_in_character(cid, raw_cr):
            cr = _copyright(raw_cr)
            if cr:
                tags.append(cr)
        for feat in char.get("features") or []:
            if not feat:
                continue
            if subject == "male" and _FEMALE_SHAPE_RE.match(norm_tag(feat)):
                continue
            if not body_on and _PROPORTION_RE.match(norm_tag(feat)):
                continue
            tags.append(feat)
        sigs = _lean_signature(char)
        if not use_default_outfit or role_on or outfit_scope in ("swimwear", "lingerie", "leisure", "nude"):
            sigs = [s for s in sigs if keep_role_tag(s) or not is_costume_signature(s)]
            # Bare "striped" is a shirt pattern. It paints the replacement outfit.
            # Hair that is actually striped (Mitsuri) keeps the word.
            hair_striped = any(
                norm_tag(s) in ("two-tone_hair", "striped_hair", "multicolored_hair")
                for s in (char.get("signature") or [])
            ) or "two-tone" in norm_tag(char.get("hair_style") or "")
            if not hair_striped:
                sigs = [s for s in sigs if norm_tag(s) != "striped"]
        if subject == "male":
            sigs = [s for s in sigs if not _FEMALE_SHAPE_RE.match(norm_tag(s))]
        if not body_on:
            sigs = [s for s in sigs if not _PROPORTION_RE.match(norm_tag(s))]
        for sig in sigs[:4]:
            if sig and sig not in tags:
                tags.append(sig)

    if char and inc["appearance"]:
        for key in ("body", "breasts", "skin", "hair_color", "hair_length", "hair_style", "eyes"):
            val = char.get(key) or ""
            if not body_on and key in ("body", "breasts"):
                continue
            if val and subject == "male" and key == "breasts":
                continue
            if not val:
                continue
            pieces = expand_body_tags(val) if key == "body" else [val]
            if subject == "male":
                pieces = [p for p in pieces if not _FEMALE_SHAPE_RE.match(norm_tag(p))]
            for piece in pieces:
                if piece and piece not in tags:
                    tags.append(piece)
        if subject == "male":
            chest = char.get("maleChest") or ""
            if chest and chest not in tags:
                tags.append(chest)

    pair_identity = bool(extras and char and inc.get("character"))
    if pair_identity:
        cid = (char or {}).get("id") or ""
        if cid in tags:
            at = tags.index(cid)
            tags[at:] = _cluster_identity(tags[at:])
        if (
            subject == "female"
            and "mature_female" not in {norm_tag(t) for t in tags}
            and (nsfw or outfit_scope in ("swimwear", "lingerie", "nude"))
        ):
            lead_tags = tags[tags.index(cid):] if cid in tags else tags
            if not any(norm_tag(t) in _THIN_BODY_SKIPS_MATURE for t in lead_tags):
                tags.append("mature_female")
    if inc["character"]:
        for person, gender in extras:
            _append_extra(tags, person, gender, body_on)

    # Illustrious is trained on Danbooru ratings. Pony uses score_*/rating_*.
    _prof = parse_profile(model_profile)
    rating_tag = ""
    if _prof not in ("pony", "realistic"):
        if nsfw:
            rating_tag = "explicit"
        elif char:
            # `general` in the first CLIP window flattens Illustrious toward
            # catalog stock. Character shots use `sensitive` and the tag is
            # appended with quality, not beside the name.
            rating_tag = "sensitive"
        else:
            rating_tag = "general"
        if not pair_identity and subject == "female" and "mature_female" not in {norm_tag(t) for t in tags}:
            thin_body = any(norm_tag(t) in _THIN_BODY_SKIPS_MATURE for t in tags)
            if (nsfw or outfit_scope in ("swimwear", "lingerie", "nude")) and not thin_body:
                tags.append("mature_female")

    if pin_place:
        place, lights = pin_place, []
    else:
        place, lights = _resolve_setting(setting_key, outfit_scope, story_genre)
        if outfit_scope == "lingerie" and not _place_matches_kind(place, "lingerie_place"):
            place, lights = _resolve_setting("(random)", "lingerie", story_genre)
        if outfit_scope == "swimwear" and not _place_matches_kind(place, "water"):
            place, lights = _resolve_setting("(random)", "swimwear", story_genre)
    contract = infer_scene_contract(place, subject)
    plan = plan_scene(place, subject)
    # Glamour scopes own pose+camera+place. Story vignettes were injecting
    # arcade/gym/dancing leftover on top of lingerie.
    # A selected costume role owns the scene. A vignette outfit scope (nude,
    # swimwear, leisure) used to turn the role off for that roll only, so the
    # next generation had the costume again. That is the "lost between
    # generations" drop.
    story = None
    if (
        story_scenes
        and not role_on
        and outfit_scope not in ("swimwear", "lingerie", "action", "nude")
        and scenario != "suggestive"
    ):
        story = pick_vignette(place, mode, scenario, subject, genre=story_genre)
    if story:
        LAST_QA["story"] = story.get("label") or story.get("id") or ""
    else:
        LAST_QA["story"] = ""
    if contract.get("lighting"):
        lights = list(contract["lighting"])
    extra_lights = lighting_for_setting(place, subject)
    if extra_lights:
        lights = extra_lights
    if story and story.get("lighting"):
        story_lights = [t for t in story["lighting"] if t and not re.search(r"lamp|candle", t)]
        if story_lights:
            lights = story_lights

    # Framing first — clothes, legs, and props follow the crop
    # (no forced full_body: pools are beauty-weighted; user choice still wins)
    frame_pool = plan.get("framing_pool") or DEFAULT_FRAMING_POOL
    if story and story.get("framing") and framing_label in NONE:
        frame_pool = list(story["framing"])
    if outfit_scope in ("swimwear", "lingerie", "leisure") and framing_label in NONE:
        frame_pool = [f for f in frame_pool if f not in ("portrait", "close-up")] or [
            "cowboy_shot",
            "medium_shot",
            "full_body",
        ]
    framing = _chosen(framing_label, frame_pool) if framing_label not in NONE else _pick_fresh(frame_pool, _RECENT_FRAME)

    used_default = bool(use_default_outfit and char and char.get("default_outfit")) and not role_on
    if used_default and story and story.get("forbid"):
        ban = set(story["forbid"])
        bits = split_tags(char.get("default_outfit") or "")
        if any(norm_tag(t) in ban for t in bits):
            used_default = False
    if (
        story
        and not role_on
        and story.get("outfitScope")
        # SFW keeps a figure-study nude only when the user picked that scope;
        # a bath story's "nude" scope let bottomless/nipples through the SFW wall.
        and not (mode != "nsfw" and story.get("outfitScope") == "nude")
        and outfit_scope in ("any", "", None)
        and outfit_label in NONE
        and not used_default
    ):
        outfit_scope = story["outfitScope"]
        set_outfit_scope(outfit_scope)
    role_scene_pick = {}
    if not costume_role_applies(costume_role, outfit_scope):
        role_on = False
        set_costume_role("")
    else:
        role_on = True
        set_costume_role(costume_role)
        if setting_key in NONE and outfit_scope != "action":
            role_scene_pick = role_scene(costume_role) or {}
            remember_role_scene(
                ",".join(
                    part
                    for part in (
                        role_scene_pick.get("place"),
                        role_scene_pick.get("pose"),
                        role_scene_pick.get("expression"),
                        role_scene_pick.get("light"),
                    )
                    if part
                )
            )
            if role_scene_pick.get("place") and not pin_place:
                place = role_scene_pick["place"]
                contract = infer_scene_contract(place, subject)
                plan = plan_scene(place, subject)
    own = used_default and not pin_outfit and outfit_label in NONE and outfit_scope in ("", "any", "(random)", None)
    set_own_clothes(split_tags(char.get("default_outfit")) if own else ())
    outfit = pin_outfit or _resolve_outfit(subject, mode, outfit_label, place, char, use_default_outfit and not role_on)
    if story and outfit_label in NONE and story.get("fashionIds") and not used_default and not pin_outfit:
        ids = story.get("fashionIdsMale") if subject == "male" else story.get("fashionIds")
        if ids:
            paired = _outfits_for_styles(subject, mode, list(ids))
            if paired:
                outfit = _pick(paired).get("tags") or outfit
    LAST_ROLL.clear()
    LAST_ROLL.update(
        subject=subject,
        mode=mode,
        character=(char or {}).get("label") or (char or {}).get("id") or "",
        place=place,
        outfit=outfit,
    )
    outfit = apply_outfit_scope(
        outfit,
        outfit_scope,
        "nsfw" if nsfw else "sfw",
        subject,
        avoid_colors=character_palette_colors(char),
        place=place,
    )
    if role_on:
        outfit = role_outfit(costume_role, subject)
    elif outfit_scope in ("", "any", "(random)") and not used_default and outfit_label in NONE:
        outfit = vary_fashion_dress(outfit, avoid_colors=character_palette_colors(char))
    outfit_bits = filter_gender_wardrobe(filter_outfit_tags(split_tags(outfit), framing, place), subject)
    outfit_bits = strip_forbid(outfit_bits, story, keep=keep_scoped_tag)
    outfit = ", ".join(outfit_bits)
    if requested_scope == "nude":
        outfit_bits = [
            t
            for t in outfit_bits
            if not is_footwear_tag(t)
            and not re.search(r"thighhigh|pantyhose|socks|kneehigh|bare_legs|garter", norm_tag(t))
        ]
        if not any(norm_tag(t) == "barefoot" for t in outfit_bits):
            outfit_bits.append("barefoot")
    lw_sug, fw_sug = suggest_footwear(place, outfit, subject, framing)
    if requested_scope == "nude":
        lw_sug, fw_sug = "", ""
    if lw_sug and not role_on:
        outfit_bits = [t for t in outfit_bits if not re.search(r"thighhigh|pantyhose|socks|kneehigh|bare_legs", norm_tag(t))]
        outfit_bits.append(lw_sug)
    if fw_sug and not role_on:
        outfit_bits = [t for t in outfit_bits if not is_footwear_tag(t)]
        outfit_bits.append(fw_sug)
    outfit = ", ".join(outfit_bits)

    pose_pool = _pose_pool(subject, mode)
    if outfit_scope in ("swimwear", "lingerie", "leisure") and pose_label in NONE:
        sensual_pose = [
            "sitting",
            "standing",
            "leaning_forward",
            "arched_back",
            "contrapposto",
            "reclining",
            "on_side",
            "looking_back",
        ]
        pose_pool = [p for p in sensual_pose if p in pose_pool] + [p for p in pose_pool if p not in sensual_pose]
        if not pose_pool:
            pose_pool = sensual_pose
    if story and story.get("pose") and pose_label in NONE:
        pose_pool = list(story["pose"]) or pose_pool
    if contract.get("preferBody") and pose_label in NONE:
        prefer = [p for p in contract["preferBody"] if p in pose_pool] or list(contract["preferBody"])
        pose = _pick_fresh(prefer, _RECENT_POSE)
    else:
        pose = _chosen(pose_label, pose_pool) if pose_label not in NONE else _pick_fresh(pose_pool, _RECENT_POSE)
    if contract.get("preferBody") and pose and pose not in contract["preferBody"]:
        if pose_label in NONE:
            pose = _pick(list(contract["preferBody"])) or pose
    if contract.get("id") == "onsen" and pose in ("walking", "all_fours", "airborne", "flying"):
        pose = "sitting"
    if not nsfw and pose in ("spread_legs", "presenting", "m_legs"):
        pose = "standing"
    place_l = (place or "").lower()
    if pose in ("sitting_on_lap", "sitting_on_person") and scenario not in ("partner", "yuri", "yaoi"):
        pose = "sitting"
    if pose == "fetal_position" and re.search(r"field|meadow|street|forest|beach", place_l) and "bed" not in place_l:
        pose = "sitting"
    if pose == "floating" and re.search(r"street|cityscape|crosswalk", place_l):
        pose = "standing"
    if pose == "floating" and re.search(r"waterfall|cascade|rapids", place_l) and not re.search(
        r"pool|ocean|\bsea\b|lake|underwater|beach", place_l
    ):
        pose = "standing"

    arms = _chosen(arms_label, _list_pool("arms", subject, mode), chance=0.7)
    if framing_crops_lower(framing) or (framing_crops_feet(framing) and legs_label in NONE):
        legs = "" if legs_label in NONE else _chosen(legs_label, [])
        if framing_crops_lower(framing):
            legs = ""
    else:
        legs = _chosen(legs_label, _list_pool("legs", subject, mode), chance=0.45)
    if legs in ("hanging_legs", "dangling_legs") and pose not in (
        "sitting",
        "seiza",
        "wariza",
        "sitting_sideways",
    ):
        legs = ""

    act_pool = [a for a in _list_pool("action", subject, mode) if action_allowed(a, place)]
    # Sex acts belong to Include → "NSFW act", not the pose Action checkbox
    if nsfw:
        act_pool = [
            a
            for a in act_pool
            if not re.search(
                r"masturb|finger|dildo|vibrator|insertion|flashing|exhibition|upskirt|"
                r"spreading_own|presenting_pussy|(^|_)sex$|vaginal|anal|fellatio|paizuri",
                a or "",
            )
        ]
    _PROP_ACT_BAN = re.compile(
        r"drinking|holding_cup|holding_book|holding_paper|holding_phone|eating|reading|"
        r"^v$|peace_sign|heart_hands|clenched_hands|holding_notebook|holding_tray|"
        r"holding_weapon|aiming|writing|holding_bottle|stretching|dancing"
    )
    if outfit_scope in ("swimwear", "lingerie"):
        act_pool = [a for a in act_pool if a and not _PROP_ACT_BAN.search(a)]
    if story and action_label in NONE:
        # Never dump the story sex act into pose Action — that bypasses the NSFW include toggle
        story_acts = [] if nsfw else story.get("actionSfw")
        if outfit_scope in ("swimwear", "lingerie") and story_acts:
            story_acts = [a for a in story_acts if a and not _PROP_ACT_BAN.search(a)]
        if story_acts:
            picked_act = _pick([a for a in story_acts if a])
            action = picked_act
        else:
            action = _chosen(
                action_label,
                act_pool,
                chance=0.12 if outfit_scope in ("swimwear", "lingerie") else (0.35 if nsfw else 0.4),
            )
    else:
        action = _chosen(
            action_label,
            act_pool,
            chance=0.12 if outfit_scope in ("swimwear", "lingerie") else (0.35 if nsfw else 0.4),
        )
    if action and action.startswith("holding_") and arms in (
        "adjusting_hair",
        "adjusting_clothes",
        "hands_on_hips",
        "arms_crossed",
        "arms_up",
    ):
        arms = ""
    angle_pool = _pool(
        "angle",
        ["three-quarter_view", "from_side", "straight-on", "from_above", "from_below", "from_behind"],
    )
    angle = _chosen(angle_label, angle_pool, chance=0.65) if angle_label not in NONE else _pick_fresh(angle_pool, _RECENT_ANGLE)
    gaze_pool = _no_glass(
        _pool(
            "gaze",
            ["looking_at_viewer", "looking_to_the_side", "looking_back", "looking_down", "looking_afar"],
        )
    )
    if not nsfw:
        gaze_pool = [g for g in gaze_pool if g not in ("glaring", "looking_at_phone")]
    if outfit_scope in ("swimwear", "lingerie", "leisure") and gaze_label in NONE:
        gaze_pool = ["looking_at_viewer", "looking_back", "looking_to_the_side"] + list(gaze_pool)
    gaze = _chosen(
        gaze_label,
        gaze_pool,
    )
    if pose in ("all_fours",) or "from_behind" in (pose or "") or "looking_back" in (pose or ""):
        if gaze_label in NONE:
            gaze = "looking_back"

    directed_shot = None
    if (
        not nsfw
        and outfit_scope not in ("swimwear", "lingerie", "action", "nude")
        and pose_label in NONE
        and arms_label in NONE
        and framing_label in NONE
        and angle_label in NONE
        and gaze_label in NONE
    ):
        directed_shot = pick_directed_shot(place, action or "")
        pose = directed_shot.get("pose") or pose
        arms = directed_shot.get("arms") or ""
        if legs_label in NONE and "legs" in directed_shot:
            legs = directed_shot.get("legs") or ""
        if directed_shot.get("framing"):
            framing = directed_shot["framing"]
        angle = directed_shot.get("angle") or ""
        if directed_shot.get("gaze"):
            gaze = directed_shot["gaze"]
        if framing_crops_lower(framing):
            legs = ""
        if action and str(action).startswith("holding_"):
            arms = ""

    glam_rec = None
    action_rec = None
    figure_rec = None
    if outfit_scope in ("swimwear", "lingerie"):
        glam_rec = pick_glamour_recipe(outfit_scope, "nsfw" if nsfw else "sfw", place)
        if pose_label in NONE and _scene_seen(place, glam_rec.get("pose") or "", outfit):
            alt = pick_glamour_recipe(
                outfit_scope,
                "nsfw" if nsfw else "sfw",
                place,
                avoid_poses={glam_rec.get("pose") or ""},
            )
            if alt.get("pose") and not _scene_seen(place, alt.get("pose") or "", outfit):
                glam_rec = alt
        rec = glam_rec
        pose = rec.get("pose") or pose
        if rec.get("arms") is not None:
            arms = rec.get("arms") or ""
        if "legs" in rec:
            legs = rec.get("legs") or ""
        if rec.get("framing"):
            framing = rec["framing"]
        angle = rec.get("angle") or ""
        if rec.get("gaze"):
            gaze = rec["gaze"]
        action = rec.get("action") or ""
    elif requested_scope == "action":
        action_rec = pick_action_shot(place)
        rec = action_rec
        pose = rec.get("pose") or pose
        arms = rec.get("arms") or ""
        legs = ""
        if rec.get("framing"):
            framing = rec["framing"]
        angle = rec.get("angle") or ""
        if rec.get("gaze"):
            gaze = rec["gaze"]
        action = ""
    elif requested_scope == "nude":
        figure_rec = pick_figure_shot(place)
        rec = figure_rec
        pose = rec.get("pose") or pose
        arms = rec.get("arms") or ""
        legs = ""
        if rec.get("framing"):
            framing = rec["framing"]
        angle = rec.get("angle") or ""
        if rec.get("gaze"):
            gaze = rec["gaze"]
        action = ""

    if (
        role_scene_pick.get("pose")
        and pose_label in NONE
        and requested_scope not in ("action", "swimwear", "lingerie", "nude")
        and outfit_scope not in ("swimwear", "lingerie")
    ):
        pose = role_scene_pick["pose"]
        if arms_label in NONE:
            arms = ""

    if pose_label in NONE and _scene_seen(place, pose, outfit):
        for alt in pose_pool or []:
            if alt and alt != pose and not _scene_seen(place, alt, outfit):
                pose = alt
                break
    # A random pose must not keep a gaze or crop that only fit the previous one.
    # A locked pose, gaze, crop, or arm line stays.
    if (
        gaze_label in NONE
        and pose in ("lying", "jumping", "reclining", "floating", "on_back")
        and gaze == "looking_back"
    ):
        gaze = "looking_at_viewer"
        if angle_label in NONE and angle in ("from_behind", "over-the-shoulder_shot"):
            angle = "from_side"
    if (
        framing_label in NONE
        and pose in ("kneeling", "reclining", "floating")
        and framing in ("cowboy_shot", "medium_shot")
        and (requested_scope in ("swimwear", "lingerie") or outfit_scope in ("swimwear", "lingerie"))
    ):
        framing = "full_body"
    if arms_label in NONE and pose == "leaning_forward" and arms == "arms_behind_back":
        arms = "hand_on_own_knee"
    _note_scene(place, pose, outfit)

    # A locked standing pose must not pick up a random leg or action that the
    # body rank or the quality sink would use to delete standing.
    if pose_label not in NONE and norm_tag(pose) == "standing":
        if legs_label in NONE and _fights_locked_standing(legs):
            legs = ""
        if action_label in NONE and _fights_locked_standing(action):
            action = ""

    # Illustrious CLIP order: identity → clothes → pose/camera → place → light.
    # Setting-before-outfit was making nightclub/crowd outrank the garment.
    if inc["outfit"]:
        tags += [t.strip() for t in outfit.split(",") if t.strip()]
    if inc["pose"] and pose:
        tags.append(pose)
        if arms:
            tags.append(arms)
        if legs:
            tags.append(legs)
        if glam_rec:
            for extra in glam_rec.get("extras") or []:
                if extra and extra not in tags and norm_tag(extra) not in ("navel", "navel_focus"):
                    tags.append(extra)
    if inc.get("action", True) and action:
        if nsfw and not inc.get("nsfw", True) and re.search(
            r"masturb|finger|dildo|vibrator|insertion|flashing|exhibition|upskirt|spreading_own|(^|_)sex$|vaginal|anal",
            action,
        ):
            action = ""
        if action:
            tags.append(action)
    if inc["camera"]:
        if framing:
            tags.append(framing)
        if angle:
            tags.append(angle)
        if gaze:
            tags.append(gaze)
    if inc["setting"]:
        tags += [t.strip() for t in place.split(",") if t.strip()]
    if inc["lighting"]:
        package_rec = glam_rec or action_rec or figure_rec
        if package_rec and package_rec.get("lighting") and lighting_label in NONE:
            light = package_rec["lighting"]
        elif (
            role_scene_pick.get("light")
            and lighting_label in NONE
            and requested_scope not in ("action", "swimwear", "lingerie", "nude")
            and outfit_scope not in ("swimwear", "lingerie", "leisure")
        ):
            light = role_scene_pick["light"]
        else:
            light_pool = lights or _pool("lighting", ["soft_lighting"])
            if outfit_scope in ("swimwear", "lingerie", "leisure") and lighting_label in NONE:
                light_pool = [
                    "rim_lighting",
                    "backlighting",
                    "window_light",
                    "cinematic_lighting",
                    "soft_lighting",
                    "golden_hour",
                ] + list(light_pool)
            light = _chosen(lighting_label, light_pool) if lighting_label not in NONE else _pick_fresh(
                light_pool, _RECENT_LIGHT
            )
        if light:
            tags.append(light)
            _remember_slot(_RECENT_LIGHT, light, 6)
    # Character signature clothes (cape, wool, witch_hat) must still match the place
    tags = filter_gender_wardrobe(filter_outfit_tags(tags, framing, place), subject)
    tags = strip_forbid(tags, story, keep=keep_scoped_tag)
    if inc.get("outfit", True) and not used_default:
        has_dress = any(re.search(r"dress|gown|qipao|sundress|pinafore", norm_tag(t)) for t in tags)
        tags = [
            t
            for t in tags
            if keep_role_tag(t)
            or (has_dress and norm_tag(t) in {"silk", "satin", "wool", "knit"})
            or not is_costume_signature(t)
        ]
        tags = _ensure_place_outfit(tags, subject, mode, place, framing, story)
        tags = recolor_clothes_off_palette(tags, char)
    # CFNM / nude_male in the main list (no BREAK — partner BREAK melts Forge batches)
    if scenario in ("partner", "yuri", "yaoi", "group"):
        tags = apply_partner_clothes(tags)

    if outfit_scope == "nude":
        have = {norm_tag(t) for t in tags}
        if not (have & {"completely_nude", "topless", "bottomless", "partially_nude", "nude"}):
            tags.append(pick_figure_exposure())
            have.add(norm_tag(tags[-1]))
        chest = bool(have & {"completely_nude", "topless", "partially_nude", "nude", "topless_female", "topless_male"})
        if chest and subject == "male" and "pectorals" not in have:
            tags.append("pectorals")
        elif chest and subject != "male" and "nipples" not in have:
            tags.append("nipples")

    act = ""
    if nsfw and inc["nsfw"]:
        if scenario == "suggestive":
            # Description is nude/pose/expression only. No lift, flash, or present.
            act_pool = []
            pos_pool = []
        elif scenario == "solo":
            act_pool = _pool("soloActs", NSFW_ACTS)
            pos_pool = _pool("soloPositions", NSFW_POS)
        elif scenario == "yuri":
            act_pool = [a for a in _pool("partnerActs", NSFW_ACTS) if norm_tag(a) not in _YURI_MALE_ACTS]
            act_pool = act_pool or list(_YURI_SAFE_ACTS)
            pos_pool = [p for p in _pool("partnerPositions", NSFW_POS) if norm_tag(p) not in _YURI_MALE_POS]
            pos_pool = pos_pool or list(_YURI_SAFE_POS)
        elif scenario == "yaoi":
            act_pool = [a for a in _pool("partnerActs", NSFW_ACTS) if a not in ("cunnilingus", "paizuri", "tribadism")]
            act_pool = act_pool or ["fellatio", "anal", "kissing", "handjob"]
            pos_pool = _pool("partnerPositions", NSFW_POS)
        elif scenario == "group":
            if cast_boys == 0:
                act_pool = ["cunnilingus", "tribadism", "kissing", "fingering"]
            elif cast_girls == 0:
                act_pool = ["anal", "fellatio", "handjob", "kissing"]
            else:
                act_pool = ["vaginal", "anal", "spitroast", "fellatio", "cunnilingus"]
            pos_pool = ["doggystyle", "missionary", "cowgirl_position", "standing_sex", "on_bed"]
        else:
            act_pool = _pool("partnerActs", NSFW_ACTS)
            pos_pool = _pool("partnerPositions", NSFW_POS)

        if story:
            story_nsfw = (
                story.get("nsfwActPartner")
                if scenario in ("partner", "yuri", "yaoi", "group")
                else story.get("nsfwActSolo")
            )
            pre_story_acts = list(act_pool)
            if story_nsfw:
                overlap = [a for a in act_pool if a in story_nsfw]
                tease_bias = nsfw_bias in ("tease", "clothed") or scenario == "suggestive"
                if overlap and tease_bias:
                    act_pool = overlap
                elif overlap:
                    hard_overlap = [a for a in overlap if a in HARD_ACTS]
                    flash_overlap = [a for a in overlap if a in TEASE_ACTS]
                    hard_pool = [a for a in act_pool if a in HARD_ACTS]
                    # Keep flashing as a valid NSFW pick; don't collapse the pool to tease-only.
                    mixed = hard_overlap + flash_overlap
                    if hard_overlap:
                        act_pool = mixed
                    elif hard_pool:
                        act_pool = hard_pool + flash_overlap
                    else:
                        act_pool = overlap
            story_pos = (
                story.get("nsfwPosPartner")
                if scenario in ("partner", "yuri", "yaoi", "group")
                else story.get("nsfwPosSolo")
            )
            pre_story_pos = list(pos_pool)
            if story_pos:
                pos_overlap = [p for p in pos_pool if p in story_pos]
                if pos_overlap:
                    pos_pool = pos_overlap
            recent_pos = {norm_tag(p) for p in _RECENT_POSE[-8:]}
            if recent_pos and pos_pool and all(norm_tag(p) in recent_pos for p in pos_pool):
                wider_pos = [p for p in pre_story_pos if norm_tag(p) not in recent_pos]
                if wider_pos:
                    pos_pool = wider_pos

        # A mixed group keeps a shared act. An all-women or all-men group does not.
        if subject == "male" and not (scenario == "group" and cast_girls > 0):
            act_pool = [
                a
                for a in act_pool
                if a not in ("female_masturbation", "cunnilingus", "paizuri", "vaginal", "vaginal_object_insertion")
            ]
        elif not (scenario == "group" and cast_boys > 0):
            act_pool = [a for a in act_pool if a != "male_masturbation"]
        outfit_blob = " ".join(norm_tag(t) for t in tags)
        if not re.search(
            r"skirt|_skirt$|dress|_dress$|hakama|kilt|gown|dirndl|peplos|yukata|kimono",
            outfit_blob,
        ):
            act_pool = [a for a in act_pool if a not in ("upskirt", "skirt_lift", "pantyshot")]

        recent_acts = {norm_tag(a) for a in _RECENT_ACT[-16:]}
        if (
            story
            and recent_acts
            and act_pool
            and all(norm_tag(a) in recent_acts for a in act_pool)
        ):
            # A one-act vignette used to defeat the recent-act ban. Open the
            # pool again, but stay on sex acts. Soft tags (humping, kissing)
            # are not a different photograph.
            tease_now = nsfw_bias in ("tease", "clothed") or scenario == "suggestive"

            def _fresh_acts(src: list[str]) -> list[str]:
                picked = [a for a in src if norm_tag(a) not in recent_acts]
                if subject == "male" and not (scenario == "group" and cast_girls > 0):
                    picked = [
                        a
                        for a in picked
                        if a
                        not in (
                            "female_masturbation",
                            "cunnilingus",
                            "paizuri",
                            "vaginal",
                            "vaginal_object_insertion",
                        )
                    ]
                elif not (scenario == "group" and cast_boys > 0):
                    picked = [a for a in picked if a != "male_masturbation"]
                if not re.search(
                    r"skirt|_skirt$|dress|_dress$|hakama|kilt|gown|dirndl|peplos|yukata|kimono",
                    outfit_blob,
                ):
                    picked = [a for a in picked if a not in ("upskirt", "skirt_lift", "pantyshot")]
                return picked

            if tease_now:
                wider_acts = _fresh_acts([a for a in pre_story_acts if a in TEASE_ACTS])
            else:
                wider_acts = _fresh_acts([a for a in pre_story_acts if a in HARD_ACTS])
                if not wider_acts:
                    wider_acts = _fresh_acts([a for a in pre_story_acts if a in TEASE_ACTS])
            if wider_acts:
                act_pool = wider_acts

        if role_on and scenario == "partner" and act_label in NONE:
            prefer_acts = ["anal", "sex"] if subject == "male" else ["vaginal", "anal", "sex", "double_penetration"]
            narrowed = [a for a in act_pool if a in prefer_acts]
            if narrowed:
                act_pool = narrowed

        # Nude scope, action scope, and suggestive never take a sex act,
        # even when the act dropdown or an explicit bias still holds one.
        no_sex = scenario == "suggestive" or requested_scope in ("nude", "action")
        if no_sex:
            act = ""
            pos = ""
            bias_extra = []
        else:
            if scenario == "yuri":
                act_pool = [a for a in act_pool if norm_tag(a) not in _YURI_MALE_ACTS] or list(_YURI_SAFE_ACTS)
                pos_pool = [p for p in pos_pool if norm_tag(p) not in _YURI_MALE_POS] or list(_YURI_SAFE_POS)
            cid_key = norm_tag((char or {}).get("id") or "")
            if cid_key and act_label in NONE and act_pool:
                banned_acts = {
                    item.split("|", 1)[1]
                    for item in _RECENT_CHAR_ACT[-12:]
                    if item.startswith(cid_key + "|") and "|" in item
                }
                if banned_acts:
                    fresh_for_char = [a for a in act_pool if norm_tag(a) not in banned_acts]
                    if fresh_for_char:
                        act_pool = fresh_for_char
            act = _chosen(act_label, act_pool) if act_label not in NONE else _pick_fresh(act_pool, _RECENT_ACT)
            allowed = positions_for_act(act) if act else []
            if scenario == "yuri" and isinstance(allowed, list) and allowed:
                allowed = [p for p in allowed if norm_tag(p) not in _YURI_MALE_POS] or list(_YURI_SAFE_POS)
            if (
                role_on
                and scenario == "partner"
                and position_label in NONE
                and isinstance(allowed, list)
                and allowed
            ):
                prefer_pos = [
                    p
                    for p in allowed
                    if re.search(r"mating_press|doggystyle|prone_bone|against_wall|full_nelson|cowgirl|suspended", p or "")
                ]
                if prefer_pos:
                    allowed = prefer_pos
            if allowed and position_label in NONE and not (role_on and scenario == "partner"):
                planned = [
                    p
                    for p in _PLANNED_SEX_POS.get(norm_tag(act), [])
                    if p in allowed
                ]
                if len(planned) >= 3:
                    allowed = planned
            if allowed:
                pos = pick_compatible_position(act, position_label)
                if position_label in NONE and pos:
                    pos = _pick_fresh(allowed if isinstance(allowed, list) else [pos], _RECENT_POSE) or pos
            else:
                pos = _chosen(position_label, pos_pool) if position_label not in NONE else _pick_fresh(pos_pool, _RECENT_POSE)
            act, pos, bias_extra = apply_solo_bias(act, pos, scenario, nsfw_bias)
        if not act and not no_sex:
            hard_pool = [a for a in act_pool if a in HARD_ACTS]
            flash_pool = [a for a in act_pool if a in TEASE_ACTS]
            if subject == "male":
                hard_pool = [a for a in hard_pool if a not in ("female_masturbation", "cunnilingus", "paizuri", "vaginal", "vaginal_object_insertion")]
            else:
                hard_pool = [a for a in hard_pool if a != "male_masturbation"]
            if hard_pool or flash_pool:
                act = _pick(hard_pool + flash_pool) if (hard_pool and flash_pool) else _pick(hard_pool or flash_pool)
                allowed = positions_for_act(act) if act else []
                if allowed and position_label in NONE:
                    planned = [p for p in _PLANNED_SEX_POS.get(norm_tag(act), []) if p in allowed]
                    if len(planned) >= 3:
                        allowed = planned
                if allowed:
                    pos = pick_compatible_position(act, position_label if position_label not in NONE else "(random)")
                    if position_label in NONE and isinstance(allowed, list):
                        pos = _pick_fresh(allowed, _RECENT_POSE) or pos
        if scenario == "yuri" and not no_sex:
            act, pos = _keep_yuri(act, pos, act_pool, pos_pool)
        if act:
            tags.append(act)
        if pos:
            tags.append(pos)
        if re.search(r"riding_dildo|dildo_riding", act or ""):
            tags = [
                t
                for t in tags
                if not re.match(
                    r"^(on_back|lying|reclining|standing|all_fours|kneeling|on_floor|m_legs|legs_up)$",
                    norm_tag(t),
                )
            ]
            if not any(re.match(r"^(sitting|squatting)$", norm_tag(t)) for t in tags):
                pos = _pick_fresh(["sitting", "squatting"], _RECENT_POSE) or "sitting"
                tags.append(pos)
            if "straddling" not in {norm_tag(t) for t in tags}:
                tags.append("straddling")
            if "object_insertion" not in {norm_tag(t) for t in tags}:
                tags.append("object_insertion")
        tags += bias_extra
        # SFW leftover action (supporting_weight, idle / breast hands) must not stack on the sex act
        if act and re.search(r"masturb|finger|dildo|vibrator|sex|vaginal|anal|insertion|spreading_own", act):
            tags = [
                t
                for t in tags
                if not re.match(
                    r"^(supporting_weight|hand_on_own_knee|hands_on_own_knees|hands?_on_own_chest|"
                    r"hands_on_own_ass|hand_on_own_ass|hand_on_own_cheek|between_breasts|reaching|"
                    r"propping_up|arm_up|arms_behind_back|arms_crossed|hands_on_hips|"
                    r"hands_on_own_head|arms_up|open_hands|open_hand|clenched_hands|waving|peace_sign|"
                    r"hand_on_own_leg|hands_on_own_legs|hand_on_own_stomach|hands_on_own_stomach|"
                    r"grabbing_own_breast|grabbing_own_breasts|hands_on_own_breasts|self_breast_suck|"
                    r"self_fondle|nipple_tweak|nipple_stimulation|breast_grab|hand_on_own_face|"
                    r"hands_on_own_face|holding_fan|fan)$",
                    norm_tag(t),
                )
            ]
            # Closed pants / robes need a visible access tag (per-tag, not blob)
            access = any(
                re.search(
                    r"bottomless|no_panties|panties_aside|panty_pull|dress_lift|skirt_lift|"
                    r"clothes_lift|clothing_aside|pants_down|shorts_aside|unzipped|"
                    r"towel_slip|bikini_aside|completely_nude|^nude$",
                    norm_tag(t),
                )
                for t in tags
            )
            if not access:
                if any(
                    re.match(
                        r"^(jeans|pants|trousers|leggings|cargo_pants|wide_pants|chinos|slacks|hotpants)$",
                        norm_tag(t),
                    )
                    or re.search(r"_pants$", norm_tag(t))
                    for t in tags
                ):
                    tags.append("pants_down")
                elif any(
                    re.match(r"^(shorts|denim_shorts|bike_shorts)$", norm_tag(t)) or re.search(r"_shorts$", norm_tag(t))
                    for t in tags
                ):
                    tags.append("shorts_aside")
                elif any(re.match(r"^(bodysuit|latex_bodysuit|leotard|catsuit)$", norm_tag(t)) for t in tags):
                    tags.append("clothing_aside")
                elif any(re.match(r"^(hanfu|robe|smock|cloak)$", norm_tag(t)) for t in tags):
                    tags.append("clothes_lift")
                elif any(re.match(r"^(naked_towel|towel)$", norm_tag(t)) for t in tags):
                    tags.append("towel_slip")
                elif any(re.match(r"^(yukata|kimono|furisode)$", norm_tag(t)) for t in tags):
                    tags.append("clothes_lift")
            tags = [t for t in tags if norm_tag(t) != "covering_crotch"]
        # yukata/kimono never uses shirt_lift (western shirt cue → lingerie)
        if any(re.match(r"^(yukata|kimono|furisode)$", norm_tag(t)) for t in tags):
            if any(norm_tag(t) == "shirt_lift" for t in tags):
                tags = [t for t in tags if norm_tag(t) != "shirt_lift"]
                if not any(norm_tag(t) == "clothes_lift" for t in tags):
                    tags.append("clothes_lift")
        # dungeon is stone, not a mountain bedroom
        if any(norm_tag(t) == "dungeon" for t in tags):
            tags = [
                t
                for t in tags
                if not re.match(r"^(on_bed|mountain|landscape|blue_sky|outdoors|apron|naked_apron)$", norm_tag(t))
            ]
        # Nipple/breast-hand acts cannot share the arms with hands-on-head (three arms)
        if any(re.search(r"self_breast|nipple_tweak|nipple_stimulation", norm_tag(t)) for t in tags):
            tags = [
                t
                for t in tags
                if not re.match(
                    r"^(hands_on_own_head|arms_up|arms_behind_head|arms_behind_back|arms_crossed|hands_on_hips|heart_hands|open_hands)$",
                    norm_tag(t),
                )
            ]

        if not no_sex and inc.get("nudity", True):
            # Hard clothing scopes already picked a garment — random nude would XOR it away.
            hard_scope = outfit_scope in ("swimwear", "lingerie", "leisure")
            if (hard_scope and nudity_label in NONE) or (role_on and nudity_label in NONE):
                nude = ""
            else:
                nude = _chosen(nudity_label, _pool("nudity", ["completely_nude", "topless", "underwear_only"]), chance=0.55)
            if nude:
                tags.append(nude)
            elif "completely_nude" in outfit and subject == "female":
                tags.append("nipples")
            elif "completely_nude" in outfit and subject == "male":
                tags.append("pectorals")

        if not no_sex and inc.get("fluids", True) and fluids_label != "(none)":
            hard_now = bool(
                act
                and (
                    act in HARD_ACTS
                    or re.search(r"masturb|finger|dildo|vibrator|sex|vaginal|anal|insertion|spreading_own", act)
                )
            )
            fpool = _pool("fluidsSolo" if scenario == "solo" else "fluidsPartner", _pool("fluidsAll"))
            if scenario == "yuri" or (scenario == "group" and cast_boys == 0):
                fpool = [
                    f
                    for f in fpool
                    if not re.search(
                        r"cum|creampie|facial|bukkake|precum",
                        f or "",
                    )
                ]
            if scenario == "yaoi" or (scenario == "group" and cast_girls == 0):
                fpool = [f for f in fpool if not re.search(r"pussy_juice|cum_in_pussy|female_ejaculation", f or "")]
            if not hard_now and fluids_label in NONE:
                fpool = [f for f in fpool if re.search(r"sweat|saliva|pussy_juice|\bwet\b", f)]
            if act and re.search(r"fellatio|cunnilingus|irrumatio|paizuri|\b69\b", act):
                fpool = [f for f in fpool if not re.search(r"cum_in_pussy|after_vaginal", f)]
            elif act and re.search(r"vaginal|anal|doggystyle|missionary|cowgirl|clothed_sex|suspended_congress", act):
                fpool = [f for f in fpool if not re.search(r"cum_in_mouth|facial", f)]
            fluid = _chosen(
                fluids_label,
                fpool,
                chance=0.4 if hard_now else (0.12 if fpool else 0),
            )
            if fluid:
                tags.append(fluid)

        if not no_sex and inc.get("toy", True) and toy_label != "(none)":
            # Never emit a bare toy noun — models park it next to her unused.
            # Pick a use-act instead (riding / holding a vibrator).
            # Partner sex already uses the boy — a toy replaces him or sits unused.
            partner_sex_now = scenario in ("partner", "yuri", "yaoi", "group") and bool(
                act
                and re.search(
                    r"vaginal|anal|fellatio|cunnilingus|paizuri|\b69\b|doggystyle|missionary|"
                    r"cowgirl|clothed_sex|mating_press|spooning|suspended_congress|(?<![_a-z])sex(?![_a-z])",
                    act,
                )
            )
            already_use = bool(re.search(r"riding_dildo|using_vibrator|holding_vibrator|holding_dildo", act or ""))
            if not already_use and not partner_sex_now:
                toy = _chosen(toy_label, _pool("toys"), chance=0.28 if toy_label in NONE else 1.0)
                if toy:
                    use = _toy_use_act(toy)
                    if use:
                        if act:
                            tags = [t for t in tags if norm_tag(t) != act]
                        act = use
                        tags.append(act)
                        if use == "riding_dildo":
                            tags = [
                                t
                                for t in tags
                                if not re.match(
                                    r"^(on_back|lying|reclining|standing|all_fours|kneeling|on_floor|"
                                    r"m_legs|legs_up|spread_legs)$",
                                    norm_tag(t),
                                )
                            ]
                            pos = _pick_fresh(["sitting", "squatting"], _RECENT_POSE) or "sitting"
                            tags.append(pos)
                            if "straddling" not in {norm_tag(t) for t in tags}:
                                tags.append("straddling")
                            if "object_insertion" not in {norm_tag(t) for t in tags}:
                                tags.append("object_insertion")
                        elif use == "using_vibrator" and "holding_vibrator" not in {norm_tag(t) for t in tags}:
                            tags.append("holding_vibrator")
                        tags = [
                            t
                            for t in tags
                            if not re.match(
                                r"^(hand_on_own_leg|hands_on_own_stomach|grabbing_own_breast|"
                                r"grabbing_own_breasts|self_breast_suck|self_fondle|holding_fan|fan)$",
                                norm_tag(t),
                            )
                        ]
                    elif re.search(r"butt_plug|anal_beads|anal_tail", toy):
                        tags.append(toy)

        if not no_sex and inc.get("bdsm", True) and bdsm_label != "(none)":
            mark = _chosen(bdsm_label, _pool("bdsm"), chance=0.12 if bdsm_label in NONE else 1.0)
            if mark:
                tags.append(mark)

    if inc.get("expression", True) and expr_label not in ("(none)", ""):
        if nsfw:
            if (
                role_scene_pick.get("expression")
                and expr_label in NONE
                and requested_scope not in ("action", "swimwear", "lingerie", "nude")
                and outfit_scope not in ("swimwear", "lingerie", "leisure")
            ):
                expr = role_scene_pick["expression"]
            else:
                package_face = (action_rec or figure_rec or {}) if expr_label in NONE else {}
                expr = package_face.get("expression") if package_face else (
                    expr_label if expr_label not in NONE else pick_nsfw_expression(act, " ".join(tags), nsfw_bias)
                )
            # Leftover dropdown moaning/ahegao is still unearned without a climax cue
            if expr:
                tags.append(expr)
            tags = strip_unearned_climax_face(tags)
        else:
            _ugly = {
                "anger_vein",
                "blank_eyes",
                "glaring",
                "shocked",
                "screaming",
                "nosebleed",
                "crazy_eyes",
                "exhausted",
                "sobbing",
                "empty_eyes",
                "crying",
                "tears",
                "scared",
                "evil_smile",
                "blush_stickers",
                "streaming_tears",
                "crying_with_eyes_open",
                "wide-eyed",
                "full-face_blush",
                "nervous_sweating",
                "yawning",
                "sleepy",
                "bored",
                "sulking",
                "annoyed",
                "tired",
                "tearing_up",
                "angry",
                "sad",
                "frown",
                "nervous_smile",
                "raised_eyebrow",
                "moaning",
                "orgasm_face",
                "ahegao",
            }
            _beauty = [
                "smile",
                "light_smile",
                "shy",
                "blush",
                "light_blush",
                "ear_blush",
                "seductive_smile",
                "serene",
                "serene_expression",
                "pensive",
                "half-closed_eyes",
                "wink",
                "flustered",
                "embarrassed",
                "nose_blush",
                "happy",
                "seductive",
                "curious",
                "smug",
                "confident",
            ]
            raw = [e for e in _pool("sfwExpr") if e not in _ugly]
            beauty = [e for e in _beauty if e in raw] or raw
            expr_pool = beauty if (expr_label in NONE and beauty) else raw
            if outfit_scope in ("swimwear", "lingerie", "leisure") and expr_label in NONE:
                erotic_face = [
                    "seductive_smile",
                    "seductive",
                    "half-closed_eyes",
                    "blush",
                    "parted_lips",
                    "shy",
                    "light_smile",
                ]
                expr_pool = [e for e in erotic_face if e in raw] * 3 + list(expr_pool)
            if (
                role_scene_pick.get("expression")
                and expr_label in NONE
                and requested_scope not in ("action", "swimwear", "lingerie", "nude")
                and outfit_scope not in ("swimwear", "lingerie", "leisure")
            ):
                expr = role_scene_pick["expression"]
            elif glam_rec and glam_rec.get("expression") and expr_label in NONE:
                expr = glam_rec["expression"]
            elif (action_rec or figure_rec) and expr_label in NONE:
                expr = (action_rec or figure_rec).get("expression") or ""
            elif directed_shot and directed_shot.get("expression") and expr_label in NONE:
                expr = directed_shot["expression"]
            else:
                expr = _chosen(expr_label, expr_pool, chance=0.7 if outfit_scope in ("swimwear", "lingerie", "leisure") else 0.55)
            if expr:
                tags.append(expr)

    if inc.get("quality", True):
        have_q = {norm_tag(t) for t in tags}
        if rating_tag and norm_tag(rating_tag) not in have_q:
            tags.append(rating_tag)
            have_q.add(norm_tag(rating_tag))
        for q in QUALITY:
            if norm_tag(q) not in have_q:
                tags.append(q)
                have_q.add(norm_tag(q))

    if role_on and scenario == "partner":
        tags = _apply_role_nsfw_partner(tags, subject, costume_role)
    # A closed coat is weighted before a late nude word. Open or remove it first.
    if nsfw and scenario != "suggestive" and requested_scope not in ("nude", "action"):
        tags = apply_tone_exposure(tags, nsfw_bias, subject)
    out = cohere(tags, mode="nsfw" if nsfw else "sfw")
    if nsfw:
        out = strip_unearned_climax_face(out)
    shot = {t.lower() for t in out}
    feet_ok = bool(shot & FRAMING_SHOWS_FEET) and not (shot & FRAMING_CROPS_FEET)
    if feet_ok and contract.get("footwear") and inc.get("outfit", True):
        if contract["footwear"] not in shot:
            out.append(contract["footwear"])
            out = cohere(out, mode="nsfw" if nsfw else "sfw")
    out = strip_isolated_footwear(out)
    # Shot ↔ act / rear anal / anti-surreal (web parity)
    nsfw_act = ""
    nsfw_pos = ""
    locked_body = pose or ""
    if nsfw:
        # last hard act/pos still on the list
        from .engine import normalize_sex_pos_key

        for t in out:
            k = norm_tag(t)
            if k in (
                "vaginal",
                "anal",
                "fellatio",
                "paizuri",
                "handjob",
                "cunnilingus",
                "sex",
                "fingering",
                "female_masturbation",
                "riding_dildo",
                "using_vibrator",
                "spreading_own_pussy",
                "masturbation",
                "presenting_pussy",
                "object_insertion",
                "holding_sex_toy",
            ):
                nsfw_act = k
            pos_k = normalize_sex_pos_key(k)
            if pos_k in (
                "missionary",
                "mating_press",
                "doggystyle",
                "cowgirl_position",
                "reverse_cowgirl_position",
                "against_wall",
                "sex_from_behind",
                "standing_sex",
                "prone_bone",
                "69",
            ):
                nsfw_pos = pos_k
    locked_body = next(
        (
            t
            for t in out
            if re.match(
                r"^(sitting|squatting|straddling|on_back|kneeling|standing|all_fours|lying)$",
                norm_tag(t),
            )
        ),
        pose or "",
    )
    out = align_shot(out, act=nsfw_act, pos=nsfw_pos, body=locked_body)
    out = enrich_rear_anal(out, act=nsfw_act, pos=nsfw_pos)
    out = anti_surreal(out)
    char_id = str((char or {}).get("id") or character_label or "")
    qa = {"enabled": False, "score": None, "grade": "", "fixes": []}
    if atmosphere and inc.get("setting", True):
        out, added = enrich_atmosphere(out, character=char_id, mode="nsfw" if nsfw else "sfw")
        if added:
            out = cohere(out, mode="nsfw" if nsfw else "sfw")
            out = strip_isolated_footwear(out)
    if perfect_image:
        out, qa = run_perfect_image(
            out,
            mode="nsfw" if nsfw else "sfw",
            subject=subject,
            quality_on=bool(inc.get("quality", True)),
        )
        out = cohere(out, mode="nsfw" if nsfw else "sfw")
        out = strip_isolated_footwear(out)
    if nsfw:
        out = strip_unearned_climax_face(out)
    if nsfw and not inc.get("nsfw", True):
        out = _strip_nsfw_when_include_off(out)
    story_keep = LAST_QA.get("story") or ""
    LAST_QA.clear()
    LAST_QA.update(qa)
    if story_keep:
        LAST_QA["story"] = story_keep
    out, _pre_neg = apply_profile_and_sticky(
        out,
        "",
        profile=parse_profile(model_profile),
        always_include=always_include,
        always_exclude=always_exclude,
    )
    if always_include:
        out = cohere(out, mode="nsfw" if nsfw else "sfw")
        out = strip_isolated_footwear(out)
        if nsfw:
            out = strip_unearned_climax_face(out)
    # Final clothed safety net: the cohere passes above (and an excluded outfit
    # category) can leave a person with no garment — accidental nudity, worst in
    # SFW. Re-dress a clothed subject when nothing real is left and the scene is
    # not deliberately nude. Fires regardless of the outfit toggle, mirroring the
    # web builder.
    _nude_intent = any(
        re.search(
            r"^(nude|completely_nude|partially_nude|topless|bottomless|naked|"
            r"nude_female|nude_male|no_clothes|underwear_only|convenient_censoring)$|"
            r"spreading_own|presenting_pussy|presenting_anus|no_panties|breasts_out",
            norm_tag(t),
        )
        for t in out
    )
    _is_person = not any(norm_tag(t) == "no_humans" for t in out)
    if _is_person and not _nude_intent and not any(is_real_garment(t) for t in out):
        out = _ensure_place_outfit(
            out, subject, "nsfw" if nsfw else "sfw", place, framing, story
        )
    # Shot align and the clothing safety net run after cohere. Commit again.
    out = cohere(out, mode="nsfw" if nsfw else "sfw")
    out = strip_isolated_footwear(out)
    if nsfw:
        out = strip_unearned_climax_face(out)
    if nsfw and not inc.get("nsfw", True):
        out = _strip_nsfw_when_include_off(out)
    neg = build_negative(
        mode="nsfw" if nsfw else "sfw",
        subject=subject,
        scenario=scenario or "",
        include=bool(inc.get("negative", True)),
        character=char_id,
    )
    if _pre_neg:
        neg = f"{neg}, {_pre_neg}" if neg else _pre_neg
    block = act_block_negatives(out)
    if char:
        alt = any(_ALT_BEATS_COSTUME_RE.search(norm_tag(t)) for t in out)
        if alt or not used_default:
            pal = costume_block_negatives(char, out) + palette_clothes_negatives(char, out)
            # Always attach — include_neg off still painted purple_hair onto every garment.
            if pal:
                extra = ", ".join(dict.fromkeys(pal))
                neg = f"{neg}, {extra}" if neg else extra
    if block and inc.get("negative", True):
        extra = ", ".join(dict.fromkeys(block))
        neg = f"{neg}, {extra}" if neg else extra
    if requested_scope in ("nude", "action") or scenario == "suggestive":
        _sex_leak = re.compile(
            r"^(pussy|penis|erect_penis|spread_pussy|spreading_own_pussy|fingering|"
            r"female_masturbation|male_masturbation|masturbation|presenting|presenting_pussy|"
            r"presenting_anus|flashing|exhibitionism|shirt_lift|skirt_lift|clothes_lift|bra_lift|"
            r"no_panties|breasts_out|one_breast_out|vaginal|anal|fellatio|cunnilingus|paizuri|"
            r"sex|clothed_sex|cum|pussy_juice|ahegao|orgasm|orgasm_face|riding_dildo|"
            r"using_vibrator|object_insertion|dildo|vibrator|sex_toy|come_hither|"
            r"covering_breasts|covering_crotch|bondage|bound_wrists)$"
        )
        out = [t for t in out if not _sex_leak.match(norm_tag(t))]
        if outfit_scope == "action":
            out = [
                t
                for t in out
                if norm_tag(t)
                not in {
                    "completely_nude",
                    "partially_nude",
                    "topless",
                    "bottomless",
                    "nude",
                    "nipples",
                }
            ]
    if want_sex and requested_scope not in ("nude", "action") and scenario != "suggestive":
        out = _ensure_group_companion(out, cast_girls, cast_boys)
    _remember_slot(_RECENT_POSE, locked_body or pose, _RECENT_SLOT_N)
    _remember_slot(_RECENT_ACT, act, _RECENT_SLOT_N)
    cid_key = norm_tag((char or {}).get("id") or "")
    if act and cid_key:
        _remember_slot(_RECENT_CHAR_ACT, f"{cid_key}|{norm_tag(act)}", 24)
    _remember_slot(_RECENT_FRAME, framing, 8)
    _remember_slot(_RECENT_ANGLE, angle, 8)
    set_outfit_scope("")
    set_costume_role("")
    set_keep_mirrors(False)
    if char and inc["character"] and not nsfw:
        out = _keep_name(out, str(char.get("id") or ""), split_tags(always_exclude))
    if extras and inc["character"] and not nsfw and scenario != "suggestive" and requested_scope not in ("nude", "lingerie", "leisure"):
        picked = (pose_label, arms_label, legs_label, action_label, framing_label, angle_label, gaze_label, expr_label, always_include)
        grown = (char is None or ages.adult(char.get("label"), subject)) and all(ages.adult(p.get("label"), g) for p, g in extras)
        out = together.write(
            out,
            together.asked(together_label),
            cast_girls,
            cast_boys,
            adults=grown,
            keep=[t for label in picked if label and label not in NONE for t in split_tags(label)],
        )
        named = [(p, g) for p, g in [(char, subject), *extras] if p and p.get("id")]
        mixed = len(extras) > 1 and cast_girls and cast_boys
        out = together.looks(
            out,
            [{"id": p["id"], "hair": p.get("hair_color"), "eyes": p.get("eyes"), "outfit": p.get("default_outfit"), "woman": bool(mixed and g == "female" and ages.adult(p.get("label"), g))} for p, g in named],
            clothes=use_default_outfit and not role_on and bool(inc.get("outfit", True)),
            adults=grown,
            own=bool(own),
            keep=split_tags(always_include),
        )
        neg = together.keep_out(neg, out, cast_girls, cast_boys, keep=split_tags(always_exclude))
    if not nsfw:
        picked = (pose_label, arms_label, legs_label, action_label, framing_label, gaze_label, expr_label, outfit_label, setting_key, always_include)
        out = finish.write(
            out,
            people=1 + len(extras),
            boy=subject == "male",
            complete=not own and not role_on and not pin_outfit and outfit_label in NONE and requested_scope in ("", "any", "(random)", None) and bool(inc.get("outfit", True)),
            own=split_tags(char.get("default_outfit")) if own and inc.get("outfit", True) else (),
            keep=[t for label in picked if label and label not in NONE for t in split_tags(label)],
            off=split_tags(always_exclude),
        )
        neg = finish.keep_out(neg, out, keep=split_tags(always_exclude))
    set_own_clothes()
    out = [_escape_danbooru_qualifiers(t) for t in out]
    return ", ".join(out), neg


def setting_choices() -> list[str]:
    loc_labels = []
    for g in load_pools().get("settings") or []:
        for loc in g.get("locations") or []:
            lab = loc.get("label") or ""
            if lab:
                loc_labels.append(f"{g.get('label') or g.get('id')}: {lab}")
    if loc_labels:
        return ["(random)"] + loc_labels
    return ["(random)"] + list(SETTINGS.keys())


def pose_choices(subject: str = "female", mode: str = "sfw") -> list[str]:
    return ["(random)"] + _pose_pool(subject, mode)


def arms_choices(subject: str = "female", mode: str = "sfw") -> list[str]:
    return ["(random)", "(none)"] + _list_pool("arms", subject, mode)


def legs_choices(subject: str = "female", mode: str = "sfw") -> list[str]:
    return ["(random)", "(none)"] + _list_pool("legs", subject, mode)


def action_choices(subject: str = "female", mode: str = "sfw") -> list[str]:
    return ["(random)", "(none)"] + _list_pool("action", subject, mode)


def framing_choices() -> list[str]:
    return ["(random)", "(none)"] + _pool("framing", ["cowboy_shot", "medium_shot", "upper_body"])


def angle_choices() -> list[str]:
    return ["(random)", "(none)"] + _pool("angle", ["from_side", "from_above", "from_below"])


def gaze_choices() -> list[str]:
    return ["(random)", "(none)"] + _no_glass(
        _pool("gaze", ["looking_at_viewer", "looking_to_the_side", "looking_back"])
    )


def lighting_choices() -> list[str]:
    return ["(random)", "(none)"] + _pool("lighting", ["soft_lighting", "cinematic_lighting", "sunlight"])


def outfit_choices(subject: str = "female", mode: str = "sfw") -> list[str]:
    nsfw = mode == "nsfw"
    labels = ["(random)"]
    for o in load_pools().get("outfits") or []:
        g = o.get("gender") or "female"
        style = str(o.get("style") or "")
        if subject == "male" and g != "male" and not style.startswith("m_"):
            continue
        if subject != "male" and (g == "male" or style.startswith("m_")):
            continue
        if (not nsfw) and o.get("nsfw"):
            continue
        labels.append(o.get("label") or o.get("tags") or "")
    return [x for x in labels if x]


def cast_character_choices() -> list[str]:
    labels = ["(none)", "(random)"]
    seen = set(labels)
    for subject in ("female", "male"):
        for c in load_characters().get(subject) or []:
            label = c.get("label") or c.get("id") or ""
            if label and label not in seen:
                seen.add(label)
                labels.append(label)
    return labels


def scenario_choices() -> list[str]:
    base = _pool("scenarios") or ["solo", "partner", "suggestive"]
    for extra in ("yuri", "yaoi", "group"):
        if extra not in base:
            base.append(extra)
    return ["(random)"] + base


def act_choices(scenario: str = "(random)") -> list[str]:
    if scenario == "solo":
        return ["(random)", "(none)"] + _pool("soloActs", NSFW_ACTS)
    if scenario == "group":
        return ["(random)", "(none)"] + [
            "vaginal",
            "anal",
            "spitroast",
            "fellatio",
            "cunnilingus",
            "tribadism",
            "handjob",
            "kissing",
            "double_penetration",
            "gangbang",
        ]
    if scenario in ("partner", "yuri", "yaoi"):
        return ["(random)", "(none)"] + _pool("partnerActs", NSFW_ACTS)
    if scenario == "suggestive":
        return ["(none)"]
    return ["(random)", "(none)"] + _pool("acts", NSFW_ACTS)


def position_choices(scenario: str = "(random)") -> list[str]:
    if scenario == "solo":
        return ["(random)", "(none)"] + _pool("soloPositions", NSFW_POS)
    if scenario == "group":
        return ["(random)", "(none)"] + [
            "doggystyle",
            "missionary",
            "cowgirl_position",
            "standing_sex",
            "on_bed",
        ]
    if scenario in ("partner", "yuri", "yaoi"):
        return ["(random)", "(none)"] + _pool("partnerPositions", NSFW_POS)
    if scenario == "suggestive":
        return ["(none)"]
    return ["(random)", "(none)"] + _pool("positions", NSFW_POS)


def fluids_choices(scenario: str = "(random)") -> list[str]:
    if scenario == "solo":
        return ["(random)", "(none)"] + _pool("fluidsSolo")
    if scenario in ("partner", "yuri", "yaoi", "group"):
        return ["(random)", "(none)"] + _pool("fluidsPartner")
    return ["(random)", "(none)"] + _pool("fluidsAll")


def toy_choices() -> list[str]:
    return ["(none)", "(random)"] + _pool("toys")


def bdsm_choices() -> list[str]:
    return ["(none)", "(random)"] + _pool("bdsm")


def nudity_choices() -> list[str]:
    return ["(random)", "(none)"] + _pool("nudity")


def outfit_scope_choices() -> list[str]:
    return ["any", "swimwear", "lingerie", "leisure", "nude", "action"]


def story_genre_choices() -> list[str]:
    return ["any", "cozy"]


def nsfw_bias_choices() -> list[str]:
    return ["balanced", "tease", "explicit"]


def model_profile_choices() -> list[str]:
    return profile_choices()


def expression_choices(mode: str = "sfw") -> list[str]:
    if mode == "nsfw":
        return ["(random)", "(none)"] + _pool("nsfwExpr")
    return ["(random)", "(none)"] + _pool("sfwExpr")
