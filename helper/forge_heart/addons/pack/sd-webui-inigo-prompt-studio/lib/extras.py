"""Remaining web-app quality extras: shot↔act, NSFW depth, scope, bias, profiles."""
from __future__ import annotations

import random
import re

from .engine import (
    _CLOTHED_ACCESS,
    _MIRROR_TAG_RE,
    _WATERISH_RE,
    _is_garment_blocking_nude,
    character_palette_colors,
    current_outfit_scope,
    finish_tags,
    framing_crops_feet,
    is_real_garment,
    keep_mirrors,
    keep_scoped_tag,
    load_rules,
    norm_tag,
    split_tags,
)
from .roles import current_costume_role, keep_role_tag

FRAMING = {
    "close-up",
    "close_up",
    "portrait",
    "upper_body",
    "medium_shot",
    "cowboy_shot",
    "full_body",
    "wide_shot",
    "very_wide_shot",
    "extreme_wide_shot",
}
ANGLE = {"from_above", "from_below", "from_side", "from_behind", "pov", "profile", "dutch_angle"}

MODEL_PROFILES = {
    "anime_sdxl": {
        "label": "Anime SDXL",
        "include": "",
        "exclude": "3d, western comic",
    },
    "pony": {
        "label": "Pony / score-style",
        "include": "score_9, score_8_up, score_7_up",
        "exclude": "score_4, score_5, score_6",
    },
    "realistic": {
        "label": "Realistic / photo",
        "include": "photorealistic, realistic",
        "exclude": "anime, cartoon, illustration, drawing, sketch",
    },
    "illustrious": {
        "label": "Illustrious / NoobAI",
        "include": "newest, amazing quality",
        "exclude": "worst quality, low quality, jpeg artifacts, sketch, worst detail",
    },
    "raw": {"label": "Raw (minimal stack)", "include": "", "exclude": ""},
}


def _load_synced_model_profiles() -> None:
    """Model profiles stored in data/engine-rules.json. Hand-mirror with enhancements.js.

    Web fields map: alwaysInclude → include, alwaysExclude → exclude.
    """
    try:
        synced = load_rules().get("modelProfiles") or []
    except Exception:
        return
    if not isinstance(synced, list):
        return
    for p in synced:
        pid = str(p.get("id") or "").strip()
        if not pid:
            continue
        MODEL_PROFILES[pid] = {
            "label": p.get("label") or pid,
            "include": p.get("alwaysInclude") or "",
            "exclude": p.get("alwaysExclude") or "",
        }


_load_synced_model_profiles()

TEASE_ACTS = {
    "presenting",
    "flashing",
    "exhibitionism",
    "clothes_lift",
    "skirt_lift",
    "shirt_lift",
    "covering_breasts",
    "covering_crotch",
    "come_hither",
    "upskirt",
    "bikini_pull",
    "undressing",
    "stripping",
}
# Always climax-only (never SFW-valid).
ALWAYS_HEAVY_FACE = {
    "ahegao",
    "orgasm",
    "orgasm_face",
    "rolling_eyes",
    "cross-eyed",
    "fucked_silly",
    "ecstatic",
    "moaning",
    "pleading_eyes",
    "screaming",
    "afterglow",
    "empty_eyes",
    "crazy_eyes",
    "heart-shaped_pupils",
}
# Heavy on NSFW, but valid SFW (surprised / crying / playful).
NSFW_ONLY_HEAVY_FACE = {
    "tongue_out",
    "saliva",
    "open_mouth",
    "tears",
    "crying",
}
HEAVY_FACE = ALWAYS_HEAVY_FACE | NSFW_ONLY_HEAVY_FACE
CLIMAX_CUE_RE = re.compile(
    r"orgasm|squirting|squirt|female_ejaculation|fucked_silly|bukkake|cum_in_|projectile_cum"
)
LIGHT_NSFW_FACE = [
    "blush",
    "embarrassed",
    "flustered",
    "half-closed_eyes",
    "aroused",
    "parted_lips",
    "biting_own_lip",
]


def pick_nsfw_expression(act: str = "", blob: str = "", bias: str = "balanced") -> str:
    """Light faces for normal NSFW. Heavy / climax faces only on climax cues."""
    text = f"{act} {blob}"
    if CLIMAX_CUE_RE.search(text):
        return random.choice(["ahegao", "orgasm", "open_mouth", "tongue_out", "heavy_breathing", "rolling_eyes"])
    return random.choice(LIGHT_NSFW_FACE)


_NSFW_FACE_CTX_RE = re.compile(
    r"vaginal|anal|fellatio|paizuri|fingering|masturb|clothed_sex|\bsex\b|dildo|vibrator|"
    r"nude|topless|bottomless|flashing|exhibition|breasts_out|handjob|cunnilingus|"
    r"orgasm|ejaculation|squirting|bukkake|cum_|after_sex|pussy|penis|stripping|undressing"
)


def strip_unearned_climax_face(tags: list[str]) -> list[str]:
    """Drop ahegao/moaning on ordinary scenes. SFW open_mouth/tears stay unless NSFW."""
    out = list(tags or [])
    blob = " ".join(norm_tag(t) for t in out)
    if CLIMAX_CUE_RE.search(blob):
        return out
    drop = set(ALWAYS_HEAVY_FACE)
    if _NSFW_FACE_CTX_RE.search(blob):
        drop |= NSFW_ONLY_HEAVY_FACE
    had = any(norm_tag(t) in drop for t in out)
    out = [t for t in out if norm_tag(t) not in drop]
    if had and not any(norm_tag(t) in set(LIGHT_NSFW_FACE) | {"blush"} for t in out):
        out.append("blush")
    return out


HARD_ACTS = {
    "vaginal",
    "anal",
    "fellatio",
    "paizuri",
    "sex",
    "doggystyle",
    "mating_press",
    "female_masturbation",
    "male_masturbation",
    "masturbation",
    "fingering",
    "using_vibrator",
    "riding_dildo",
    "object_insertion",
    "vaginal_object_insertion",
    "anal_object_insertion",
    "anal_fingering",
    "anilingus",
    "facesitting",
    "mutual_masturbation",
    "cunnilingus",
    "handjob",
    "clothed_sex",
    "spreading_own_pussy",
    "presenting_pussy",
}


def _prefs_for(act: str, pos: str, body: str) -> dict:
    R = load_rules()
    out = {"preferFraming": [], "avoidFraming": set(), "preferAngle": [], "avoidAngle": set(), "focus": []}
    for table, key in (
        (R.get("bodyToShot") or {}, norm_tag(body)),
        (R.get("actToShot") or {}, norm_tag(act)),
        (R.get("posToShot") or {}, norm_tag(pos)),
    ):
        block = table.get(key) or {}
        if block.get("framing"):
            out["preferFraming"] = list(block["framing"])
        out["avoidFraming"] |= set(norm_tag(x) for x in (block.get("avoidFraming") or []))
        if block.get("angle"):
            out["preferAngle"] = list(block["angle"])
        out["avoidAngle"] |= set(norm_tag(x) for x in (block.get("avoidAngle") or []))
        if block.get("focus"):
            out["focus"] = list(block["focus"])
    # Fallback when rules not synced yet
    if not out["preferFraming"] and not out["avoidFraming"]:
        fallback = {
            "fellatio": (["upper_body", "cowboy_shot"], {"very_wide_shot"}, ["from_above"], set()),
            "paizuri": (["upper_body", "cowboy_shot"], {"wide_shot"}, ["from_above"], set()),
            "mating_press": (["full_body"], {"close-up", "portrait", "cowboy_shot", "medium_shot"}, ["from_above"], {"from_behind"}),
            "missionary": (["full_body", "cowboy_shot"], {"close-up", "portrait"}, ["from_above"], {"from_behind"}),
            "reverse_cowgirl_position": (["cowboy_shot", "full_body"], {"close-up", "portrait", "medium_shot"}, ["from_behind"], {"from_above", "from_below"}),
            "handjob": (["medium_shot", "cowboy_shot"], {"close-up", "portrait"}, ["from_side"], {"from_behind", "from_below"}),
            "fingering": (["full_body"], {"close-up", "portrait", "cowboy_shot", "medium_shot"}, ["straight-on"], {"from_side", "from_behind", "from_below", "from_above"}),
            "female_masturbation": (["full_body"], {"close-up", "portrait", "cowboy_shot", "medium_shot"}, ["straight-on"], {"from_side", "from_behind", "from_below", "from_above"}),
            "masturbation": (["full_body"], {"close-up", "portrait", "cowboy_shot", "medium_shot"}, ["straight-on"], {"from_side", "from_behind", "from_below", "from_above"}),
            "paizuri": (["medium_shot", "upper_body"], {"close-up", "cowboy_shot"}, ["from_above"], {"from_behind", "from_below"}),
            "doggystyle": (["cowboy_shot", "full_body"], {"close-up", "portrait"}, ["from_behind"], set()),
            "anal": (["cowboy_shot", "full_body"], {"close-up"}, ["from_behind"], set()),
        }
        key = norm_tag(pos) or norm_tag(act)
        if key in fallback:
            prefer, avoid_f, angles, avoid_a = fallback[key]
            out["preferFraming"] = list(prefer)
            out["avoidFraming"] = set(avoid_f)
            out["preferAngle"] = angles
            out["avoidAngle"] = set(avoid_a)
            if key in ("doggystyle", "anal", "sex_from_behind"):
                out["focus"] = ["ass_focus"]
    return out


def align_shot(tags: list[str], act: str = "", pos: str = "", body: str = "") -> list[str]:
    prefs = _prefs_for(act, pos, body)
    out = list(tags)
    blob = " ".join(norm_tag(t) for t in out + [act, pos, body])
    genital = bool(
        re.search(
            r"riding_dildo|using_vibrator|object_insertion|fingering|spreading_own|"
            r"masturb|vaginal|anal|presenting_pussy|presenting_anus|(?<![_a-z])sex(?![_a-z])",
            blob,
        )
    )
    if genital:
        prefs["avoidFraming"] |= {"medium_shot", "upper_body", "portrait", "close-up", "close_up"}
        if not prefs["preferFraming"]:
            prefs["preferFraming"] = ["full_body"]
    # Waist crops and twist cameras run after staging. On a front torso they
    # park the navel between the breasts. Keep the whole figure, level camera.
    torso = bool(
        re.search(
            r"spreading_own|spread_pussy|fingering|female_masturbation|\bmasturbation\b|"
            r"using_vibrator|presenting_pussy|presenting_anus|riding_dildo|dildo_riding",
            blob,
        )
    )
    rear = bool(re.search(r"all_fours|bent_over|doggystyle|sex_from_behind|prone_bone", blob))
    if torso and not rear:
        prefs["avoidFraming"] |= {
            "cowboy_shot",
            "medium_shot",
            "upper_body",
            "portrait",
            "close-up",
            "close_up",
        }
        prefs["preferFraming"] = ["full_body"]
        twist = {
            "from_above",
            "from_below",
            "from_side",
            "profile",
            "three-quarter_view",
            "dutch_angle",
            "high_angle",
            "low_angle",
        }
        prefs["avoidAngle"] |= twist
        prefs["preferAngle"] = [a for a in prefs["preferAngle"] if norm_tag(a) not in twist]
    if not prefs["preferFraming"] and not prefs["avoidFraming"]:
        return tags
    frames = [t for t in out if norm_tag(t) in FRAMING]
    angles = [t for t in out if norm_tag(t) in ANGLE]
    if any(norm_tag(t) in prefs["avoidFraming"] for t in frames):
        out = [t for t in out if norm_tag(t) not in prefs["avoidFraming"]]
        frames = [t for t in out if norm_tag(t) in FRAMING]
    if not frames and prefs["preferFraming"]:
        out.append(random.choice(prefs["preferFraming"][:2] or prefs["preferFraming"]))
    if any(norm_tag(t) in prefs["avoidAngle"] for t in angles):
        out = [t for t in out if norm_tag(t) not in prefs["avoidAngle"]]
        angles = [t for t in out if norm_tag(t) in ANGLE]
    if not angles and prefs["preferAngle"]:
        out.append(prefs["preferAngle"][0])
    for f in prefs.get("focus") or []:
        if f not in {norm_tag(t) for t in out}:
            out.append(f)
    return finish_tags(out)


def enrich_rear_anal(tags: list[str], act: str = "", pos: str = "") -> list[str]:
    blob = " ".join(norm_tag(t) for t in list(tags) + [act, pos])
    rear = bool(re.search(r"doggystyle|sex_from_behind|prone_bone|bent_over|all_fours|reverse_cowgirl", blob))
    anal = bool(re.search(r"\banal\b|anilingus", blob))
    sex = bool(re.search(r"\bsex\b|clothed_sex", blob))
    if not (rear and (anal or sex)):
        return tags
    out = [t for t in tags if not re.match(r"^(pussy_focus|navel_focus)$", norm_tag(t))]
    if "ass_focus" not in {norm_tag(t) for t in out}:
        out.append("ass_focus")
    if "from_behind" not in {norm_tag(t) for t in out}:
        out = [t for t in out if not re.match(r"^(from_above|from_below)$", norm_tag(t))]
        out.append("from_behind")
    return finish_tags(out)


def suggest_footwear(place: str, outfit: str, gender: str, framing: str) -> tuple[str, str]:
    """Return (legwear, footwear) suggestions; empty means leave alone."""
    if framing_crops_feet(framing):
        return "", ""
    blob = f"{place} {outfit}".lower()
    if re.search(r"onsen|bathhouse|hot_spring|sento|ofuro", blob):
        return "bare_legs", "barefoot"
    if re.search(r"beach|pool|ocean|swimsuit|bikini", blob):
        return "bare_legs", random.choice(["barefoot", "sandals", "flip-flops", "barefoot"])
    if re.search(r"gym|sport|weights", blob):
        return "bare_legs", "sneakers"
    if gender == "male":
        return "", random.choice(["sneakers", "boots", "loafers", ""])
    return "", ""


def anti_surreal(tags: list[str]) -> list[str]:
    out = list(tags)
    blob = " ".join(norm_tag(t) for t in out)
    if re.search(r"sleeping|waking_up", blob):
        out = [
            t
            for t in out
            if not re.search(
                r"street|stage|pole|beach|forest|classroom|office|dungeon|outdoors|crosswalk",
                norm_tag(t),
            )
        ]
        if not any(re.search(r"bedroom|hotel|on_bed|indoors", norm_tag(t)) for t in out):
            out += ["indoors", "bedroom"]
    if re.search(r"bedroom|hotel_room|on_bed", blob):
        out = [t for t in out if not re.match(r"^(weapon|sword|gun|rifle|pole|stage)$", norm_tag(t))]
    if re.search(r"classroom|library|office", blob):
        out = [t for t in out if not re.match(r"^(pole|spotlight|stage_lights|bikini)$", norm_tag(t))]
    return finish_tags(out)


def apply_solo_bias(act: str, pos: str, scenario: str, bias: str) -> tuple[str, str, list[str]]:
    """Maybe rewrite act/pos and return extra tags for tease/explicit."""
    extra: list[str] = []
    # Suggestive is exposure and a pose. Bias must not promote it into a sex act.
    if scenario == "suggestive":
        return "", "", extra
    if scenario not in ("", "solo") or bias in ("", "balanced", "(random)"):
        return act, pos, extra
    if bias == "tease":
        if act in HARD_ACTS or not act:
            act = random.choice(list(TEASE_ACTS))
        extra += [t for t in ("cleavage", "parted_lips") if t]
    elif bias == "explicit":
        if act in TEASE_ACTS or not act:
            if scenario in ("", "solo", "suggestive"):
                act = random.choice(["masturbation", "fingering", "using_vibrator"])
            else:
                act = random.choice(["vaginal", "female_masturbation", "fellatio", "fingering"])
        if current_outfit_scope() not in ("swimwear", "lingerie", "leisure"):
            extra.append("completely_nude")
    return act, pos, extra


# Exact tags. "sex" must not match clothed_sex or sex_from_behind.
_SEX_VISIBLE = {
    "vaginal",
    "anal",
    "anilingus",
    "cunnilingus",
    "fellatio",
    "paizuri",
    "fingering",
    "tribadism",
    "facesitting",
    "oral",
    "sumata",
    "thigh_sex",
    "thighjob",
    "groping",
    "grinding",
    "licking",
    "sex_from_behind",
    "carrying_sex",
    "lap_sex",
    "doggystyle",
    "masturbation",
    "female_masturbation",
    "male_masturbation",
    "presenting",
    "presenting_pussy",
    "presenting_anus",
    "presenting_ass",
    "spreading_own_pussy",
    "spreading_own_anus",
    "nipple_tweak",
    "nipple_stimulation",
    "using_vibrator",
    "riding_dildo",
    "object_insertion",
    "anal_fingering",
    "vaginal_object_insertion",
    "anal_object_insertion",
    "imminent_penetration",
    "imminent_anal",
    "imminent_vaginal",
    "imminent_fellatio",
    "handjob",
    "footjob",
    "mutual_masturbation",
    "breast_suck",
    "self_breast_suck",
    "sucking_own_breast",
    "pussy_focus",
    "sex",
    "69",
}
_FULL_NUDE = {"completely_nude", "nude"}
_PARTIAL_NUDE = {"partially_nude", "topless", "bottomless", "topless_male", "topless_female"}
_DRESS_RE = re.compile(r"(?:^|_)(?:dress|qipao|gown|china_dress|cheongsam)$|_dress$|sundress$")
_STREET_FOOT_RE = re.compile(r"sneaker|loafer|(?:^|_)(?:shoes?|boots?)(?:_|$)|\bshoes\b|\bboots\b")
_KEEP_FOOT_RE = re.compile(r"heel|pumps|barefoot|sandal|geta|zori")
_BIKINI_RE = re.compile(r"bikini|swimsuit")


def _has(tags: list[str], name: str) -> bool:
    want = norm_tag(name)
    return any(norm_tag(t) == want for t in tags)


def _without(tags: list[str], names: set[str]) -> list[str]:
    return [t for t in tags if norm_tag(t) not in names]


def _unshift(tags: list[str], name: str) -> None:
    if name and not _has(tags, name):
        tags.insert(0, name)


def _append(tags: list[str], name: str) -> None:
    if name and not _has(tags, name):
        tags.append(name)


def _is_dress_tag(tag: str) -> bool:
    k = norm_tag(tag)
    return bool(k) and k not in _CLOTHED_ACCESS and bool(_DRESS_RE.search(k))


def _is_skirt_tag(tag: str) -> bool:
    k = norm_tag(tag)
    return bool(k) and k not in _CLOTHED_ACCESS and k.endswith("skirt")


def _street_foot(tag: str) -> bool:
    k = norm_tag(tag)
    return bool(_STREET_FOOT_RE.search(k)) and not _KEEP_FOOT_RE.search(k)


def _is_street(tag: str) -> bool:
    """A covering garment. Accessories and a costume's own pieces are not street clothes."""
    k = norm_tag(tag)
    if not k or keep_role_tag(tag) or k.startswith("naked_") or k in _CLOTHED_ACCESS:
        return False
    if _is_garment_blocking_nude(k):
        return True
    return bool(re.search(r"sneaker|loafer", k))


def apply_tone_exposure(tags: list[str], bias: str, subject: str = "female") -> list[str]:
    """Open or remove street clothes on a sex-visible act. A closed coat beats a late nude word."""
    src = list(tags or [])
    scope = current_outfit_scope()
    if scope in ("nude", "action"):
        return src
    keys = {norm_tag(t) for t in src}
    worn = "clothed_sex" in keys or "clothed_masturbation" in keys
    if not worn and not any(k in _SEX_VISIBLE for k in keys):
        return src
    female = (subject or "female") != "male"

    if worn:
        out = _without(src, _FULL_NUDE | _PARTIAL_NUDE | {"breasts_out", "nipples", "pussy", "spread_pussy"})
        _append(out, "clothes_lift")
        _append(out, "panties_aside")
        if "clothed_masturbation" in keys:
            _append(out, "cameltoe")
        return out

    if current_costume_role():
        out = [
            t
            for t in src
            if keep_role_tag(t)
            or norm_tag(t).startswith("naked_")
            or norm_tag(t) in _CLOTHED_ACCESS
            or not _is_garment_blocking_nude(t)
        ]
        out = _without(out, _FULL_NUDE)
        _append(out, "clothing_aside")
        if female:
            _append(out, "nipples")
            _append(out, "breasts_out")
        return out

    if scope in ("swimwear", "lingerie", "leisure"):
        out = _without(src, _FULL_NUDE)
        _append(out, "bikini_aside" if scope == "swimwear" else "clothing_aside")
        return out

    tone = (bias or "").strip().lower()
    if tone in ("explicit", "sex", "toy-heavy"):
        nude = True
    elif tone in ("tease", "clothed", "foreplay", "pose-heavy"):
        nude = False
    elif any(_is_street(t) for t in src):
        nude = random.random() < 0.5
    else:
        # Nothing to open. An empty wardrobe stays nude.
        nude = True

    if nude:
        out = [
            t
            for t in src
            if keep_role_tag(t)
            or norm_tag(t).startswith("naked_")
            or norm_tag(t) in _CLOTHED_ACCESS
            or keep_scoped_tag(t)
            or not (_is_garment_blocking_nude(t) or _street_foot(t))
        ]
        out = _without(out, _PARTIAL_NUDE | {"underwear_only"})
        _unshift(out, "completely_nude")
        if female:
            _append(out, "nipples")
            _append(out, "breasts_out")
            _append(out, "pussy")
        return out

    has_dress = any(_is_dress_tag(t) for t in src)
    has_skirt = any(_is_skirt_tag(t) for t in src)

    def _keep_open(tag: str) -> bool:
        k = norm_tag(tag)
        if keep_role_tag(tag) or keep_scoped_tag(tag) or k.startswith("naked_"):
            return True
        if k in _CLOTHED_ACCESS:
            return True
        if _BIKINI_RE.search(k):
            return True
        if has_dress and _is_dress_tag(tag):
            return True
        if not has_dress and has_skirt and _is_skirt_tag(tag):
            return True
        if _street_foot(tag):
            return False
        if _is_garment_blocking_nude(tag):
            return False
        return True

    out = [t for t in src if _keep_open(t)]
    out = _without(out, _FULL_NUDE)
    if has_dress:
        _append(out, "dress_lift")
    elif has_skirt:
        _append(out, "skirt_lift")
    else:
        _append(out, "clothes_lift")
    if any(_BIKINI_RE.search(norm_tag(t)) and "aside" not in norm_tag(t) for t in out):
        _append(out, "bikini_aside")
    _unshift(out, "partially_nude")
    if female:
        _append(out, "breasts_out")
        _append(out, "nipples")
        _append(out, "no_panties")
    return out


_SCOPE_COLORS = [
    "black",
    "white",
    "navy",
    "blue",
    "aqua",
    "green",
    "teal",
    "yellow",
    "pink",
    "hot_pink",
    "purple",
    "lavender",
    "orange",
    "brown",
    "grey",
    "beige",
    "gold",
    "silver",
    "maroon",
    "olive",
    "cream",
]
_SWIM_TEX = [
    "shiny_clothes",
    "wet",
    "wet_skin",
    "wet_clothes",
    "sheer",
    "metallic",
    "matte",
    "crochet",
    "ribbed",
    "ruffled",
    "holographic",
    "iridescent",
]
_LING_TEX = [
    "lace",
    "silk",
    "satin",
    "sheer",
    "see-through",
    "mesh",
    "fishnet",
    "velvet",
    "embroidery",
    "frills",
    "shiny_clothes",
    "lace-trimmed",
    "chiffon",
    "latex",
    "pointelle",
    "holographic",
]
_SWIM_PATTERNS = [
    "checkered",
    "gingham",
    "camouflage",
    "leopard_print",
    "plaid",
    "argyle",
    "animal_print",
    "tropical_print",
    "zebra_print",
    "snake_print",
    "tie-dye",
    "heart_print",
]
_SWIM_HARDWARE = ["o-ring", "zipper", "criss-cross", "multi-strapped", "lace-up", "chain"]
_LING_HARDWARE = ["o-ring", "zipper", "strappy", "harness", "ribbon", "bow", "chain"]
_RECENT_SCOPE_COLOR: list[str] = []
_RECENT_SCOPE_CUT: list[str] = []
_RECENT_SCOPE_KEY: list[str] = []
_RECENT_CUT_FAMILY: list[str] = []
_GARMENT_FAMILY = (
    "school_swimsuit",
    "competition_swimsuit",
    "one-piece_swimsuit",
    "highleg_swimsuit",
    "old-fashioned_swimsuit",
    "slingshot_swimsuit",
    "tankini",
    "monokini",
    "wetsuit",
    "rash_guard",
    "string_bikini",
    "micro_bikini",
    "thong_bikini",
    "frilled_bikini",
    "highleg_bikini",
    "sport_bikini",
    "halterneck_bikini",
    "bandeau_bikini",
    "o-ring_bikini",
    "off-shoulder_bikini",
    "sailor_bikini",
    "bow_bikini",
    "front-tie_bikini_top",
    "multi-strapped_bikini_top",
    "bikini_shorts",
    "maid_bikini",
    "leaf_bikini",
    "shell_bikini",
    "triangle_bikini",
    "bikini",
    "fishnet_bodystocking",
    "bodystocking",
    "chemise",
    "babydoll",
    "teddy",
    "bustier",
    "negligee",
    "bralette",
    "corset",
    "bra",
    "nightgown",
    "robe",
)


def outfit_family(look: str) -> str:
    """The cut, ignoring color. beige_string_bikini and maroon_string_bikini are one family."""
    blob = (look or "").lower().replace(" ", "_")
    for name in _GARMENT_FAMILY:
        if name in blob:
            return name
    head = blob.split(",")[0].strip()
    return (re.sub(r"^[a-z0-9]+_", "", head) or head)[:40]


def _pick_look(looks: list[str], recent_cuts: list[str]) -> str:
    fams = [outfit_family(x) for x in looks]
    uniq = len(set(fams)) or 1
    ban_n = max(0, min(len(_RECENT_CUT_FAMILY), uniq - 1)) if uniq > 1 else 0
    ban = set(_RECENT_CUT_FAMILY[-ban_n:]) if ban_n else set()
    pool = [x for x in looks if outfit_family(x) not in ban] or list(looks)
    look = _fresh_pick(pool, recent_cuts, max(8, min(14, uniq - 1 if uniq > 1 else 8)))
    fam = outfit_family(look)
    _RECENT_CUT_FAMILY.append(fam)
    del _RECENT_CUT_FAMILY[:-24]
    return look


def _fresh_pick(pool: list[str], recent: list[str], n: int = 8) -> str:
    pool = [x for x in (pool or []) if x]
    if not pool:
        return ""
    uniq_n = len(set(pool))
    ban_n = max(1, min(n, uniq_n - 1)) if uniq_n > 1 else 0
    ban = set(recent[-ban_n:] if ban_n else [])
    fresh = [x for x in pool if x not in ban]
    if fresh:
        pick = random.choice(fresh)
    else:
        last = {v: i for i, v in enumerate(recent)}
        pick = min(pool, key=lambda x: last.get(x, -1))
    recent.append(pick)
    del recent[:- max(n, 12)]
    return pick


def _scope_color(avoid: set[str] | None = None) -> str:
    ban = {norm_tag(c) for c in (avoid or set())}
    pool = [c for c in _SCOPE_COLORS if c not in ban]
    return _fresh_pick(pool or ["black", "white"], _RECENT_SCOPE_COLOR, 8)


_SWIM_FINISHED_RE = re.compile(
    r"leaf|shell|sport_bikini|gingham|scrunch|high-neck|high_neck|school_swimsuit|"
    r"striped|polka_dot|floral|print|checkered|crochet|ribbed|metallic|ruffled|shiny|"
    r"halterneck|frilled_bikini|o-ring|maid_bikini|sarong"
)
_SWIM_PAINT = ("striped", "polka_dot", "floral_print", "gingham", "checkered", "leaf", "shell")


def _one_swim_fabric(bits: list[str]) -> list[str]:
    """One garment story. A finished cut does not grow a second paint word."""
    keys = [norm_tag(b) for b in bits]
    garmentish = [k for k in keys if re.search(r"bikini|swimsuit|swim_trunks", k) and "armor" not in k]
    finished = any(_SWIM_FINISHED_RE.search(k) for k in garmentish)
    drop = set()
    for word in _SWIM_PAINT:
        if word not in keys:
            continue
        needle = "floral" if word == "floral_print" else word
        named = any(needle in k and k != word for k in keys)
        if finished or named:
            drop.add(word)
    kept = [b for b in bits if norm_tag(b) not in drop]
    keys = [norm_tag(b) for b in kept]
    if finished or any(re.search(r"striped|polka_dot|floral|print|gingham|checkered", k) for k in keys):
        kept = [b for b in kept if norm_tag(b) != "matte"]
        keys = [norm_tag(b) for b in kept]
    if any(re.search(r"bikini|swimsuit|swim_trunks", k) and "armor" not in k for k in keys):
        kept = [b for b in kept if norm_tag(b) != "crop_top"]
        keys = [norm_tag(b) for b in kept]
    if any("high-neck" in k or k == "high_neck" for k in keys):
        kept = [b for b in kept if norm_tag(b) != "cleavage"]
    return kept


def compose_scoped_outfit(
    scope: str,
    mode: str,
    gender: str,
    avoid_colors: set[str] | None = None,
    place: str = "",
) -> str:
    """Varied cut + color + texture. Never the same gold_bikini twice in a row."""
    nsfw = mode == "nsfw"
    male = gender == "male"
    color = _scope_color(avoid_colors)
    place_blob = (place or "").lower()
    gym = bool(re.search(r"\bgym\b|locker_room|weights", place_blob))

    if scope == "swimwear":
        if male:
            looks = [
                f"{color}_swim_trunks, swim_trunks, bare_chest, wet",
                f"{color}_board_shorts, board_shorts, bare_chest",
                f"{color}_speedo, speedo, bare_chest, wet_skin",
                "rash_guard, board_shorts, wet",
                f"{color}_jammers, jammers, bare_chest",
            ]
            if nsfw:
                looks += [f"{color}_swim_briefs, swim_briefs, bare_chest, oiled_skin"]
            return _fresh_pick(looks, _RECENT_SCOPE_CUT, 10)
        # WWD / Marie Claire / SI / Danbooru-popular cuts
        looks = [
            f"{color}_string_bikini, string_bikini, bikini, bare_shoulders",
            f"{color}_frilled_bikini, frilled_bikini, bikini, bare_shoulders",
            f"{color}_highleg_bikini, highleg_bikini, bikini, bare_shoulders",
            f"{color}_sport_bikini, sport_bikini, bikini, bare_shoulders",
            f"{color}_halterneck_bikini, halterneck_bikini, bikini, bare_shoulders",
            f"{color}_bandeau_bikini, bandeau_bikini, bikini, strapless_bikini, bare_shoulders",
            f"{color}_bikini, side-tie_bikini_bottom, bikini, bare_shoulders",
            f"{color}_o-ring_bikini, o-ring_bikini, o-ring, bikini, bare_shoulders",
            f"{color}_bikini, bikini_skirt, bikini, bare_shoulders",
            f"{color}_off-shoulder_bikini, off-shoulder_bikini, bikini, bare_shoulders",
            f"{color}_sailor_bikini, sailor_bikini, bikini, bare_shoulders",
            f"{color}_front-tie_bikini_top, front-tie_bikini_top, bikini, bare_shoulders",
            f"{color}_multi-strapped_bikini_top, multi-strapped_bikini_top, bikini, bare_shoulders",
            f"{color}_bikini_shorts, bikini_shorts, bikini, bare_shoulders",
            f"{color}_bow_bikini, bow_bikini, bikini, bare_shoulders",
            f"{color}_highleg_swimsuit, highleg_swimsuit, one-piece_swimsuit, swimsuit",
            f"{color}_one-piece_swimsuit, one-piece_swimsuit, swimsuit, navel_cutout",
            f"{color}_school_swimsuit, school_swimsuit, swimsuit",
            f"{color}_competition_swimsuit, competition_swimsuit, swimsuit",
            f"{color}_tankini, tankini, swimsuit",
            f"{color}_zipper_bikini, zipper, bikini",
            "striped_bikini, bikini, bare_shoulders",
            "polka_dot_bikini, bikini, bare_shoulders",
            "print_bikini, floral_print_bikini, bikini, bare_shoulders",
            "gingham_bikini, bikini, bare_shoulders",
            "checkered_bikini, bikini, bare_shoulders",
            "two-tone_bikini, bikini, bare_shoulders, two-tone",
            f"{color}_bikini, crochet, bikini, bare_shoulders",
            f"{color}_bikini, ribbed, bikini, bare_shoulders",
            f"{color}_bikini, metallic, shiny_clothes, bikini, bare_shoulders",
            "rash_guard, bikini_bottom",
            f"{color}_swimsuit, side_cutout, navel_cutout, one-piece_swimsuit, swimsuit",
            f"{color}_old-fashioned_swimsuit, old-fashioned_swimsuit, swimsuit",
            f"{color}_one-piece_swimsuit, one-shoulder, swimsuit, bare_shoulders",
            f"{color}_competition_swimsuit, racerback, zipper, swimsuit",
            f"{color}_one-piece_swimsuit, ruched, swimsuit",
            f"{color}_bikini, high-waist, bikini, bare_shoulders",
            f"{color}_bikini_shorts, boyleg, bikini, bare_shoulders",
            f"{color}_maid_bikini, maid_bikini, frilled_bikini, bikini",
            "leaf_bikini, bikini, bare_shoulders",
            "shell_bikini, bikini, bare_shoulders",
            f"{color}_bikini, bikini, bare_shoulders",
            f"{color}_school_swimsuit, school_swimsuit, name_tag, swimsuit",
            f"{color}_bikini, scrunch, bikini, bare_shoulders",
            f"{color}_bikini, brazilian, highleg_bikini, bikini",
            f"{color}_triangle_bikini, triangle_bikini, string_bikini, bikini, bare_shoulders",
            f"{color}_one-piece_swimsuit, high-neck, swimsuit",
            f"{color}_one-piece_swimsuit, keyhole, navel_cutout, swimsuit",
            f"{color}_one-piece_swimsuit, plunging_neckline, swimsuit, cleavage",
            f"{color}_one-piece_swimsuit, skirt, swimsuit",
            f"{color}_one-piece_swimsuit, strapless, swimsuit, bare_shoulders",
            "wetsuit, swimsuit, wet",
            f"{color}_bikini, zipper, bikini, bare_shoulders",
            f"{color}_bikini, sarong, bikini, bare_shoulders",
            "white_school_swimsuit, school_swimsuit, swimsuit",
            "navy_school_swimsuit, school_swimsuit, swimsuit",
            f"{color}_school_swimsuit, school_swimsuit, skirt, swimsuit",
            f"{color}_school_swimsuit, highleg_swimsuit, school_swimsuit, swimsuit",
            f"{color}_bikini, wrap, front-tie_bikini_top, bikini, bare_shoulders",
        ]
        if nsfw:
            looks += [
                f"{color}_micro_bikini, micro_bikini, bikini, bare_shoulders",
                f"{color}_thong_bikini, thong_bikini, bikini, bare_shoulders",
                f"{color}_slingshot_swimsuit, slingshot_swimsuit, swimsuit",
                f"{color}_monokini, monokini, swimsuit, underboob",
                f"{color}_g-string, g-string, bikini, bare_shoulders",
                f"{color}_bikini, t-back, thong_bikini, bikini",
                "impossible_clothes, school_swimsuit, swimsuit",
            ]
        if gym:
            looks = [
                f"{color}_sport_bikini, sport_bikini, bikini, bare_shoulders",
                "rash_guard, bikini_bottom",
                f"{color}_competition_swimsuit, competition_swimsuit, swimsuit",
            ]
        look = _pick_look(looks, _RECENT_SCOPE_CUT)
        bits = [t.strip() for t in look.split(",") if t.strip()]
        blob = " ".join(bits)
        functional = bool(
            re.search(r"wetsuit|school_swimsuit|competition_swimsuit|rash_guard|old-fashioned", blob)
        )
        has_print = bool(
            re.search(
                r"striped|polka_dot|floral|print|gingham|checkered|camouflage|leopard|argyle|plaid|animal_print|tropical|zebra|snake|tie-dye|heart_print",
                blob,
            )
        )
        has_tex = bool(re.search(r"metallic|crochet|ribbed|sheer|holographic|iridescent|ruffled|shiny|wet", blob))
        has_hw = bool(re.search(r"o-ring|zipper|criss-cross|multi-strapped|lace-up|chain", blob))
        finished = bool(_SWIM_FINISHED_RE.search(blob))
        added = False
        if not functional and not finished and not has_tex:
            tex = _fresh_pick(_SWIM_TEX, _RECENT_SCOPE_KEY, 8)
            if tex and tex not in blob:
                bits.append(tex)
                blob = " ".join(bits)
                added = True
        if not added and not functional and not finished and not has_print and random.random() < 0.35:
            pat = _fresh_pick(_SWIM_PATTERNS, _RECENT_SCOPE_KEY, 8)
            if pat and pat not in blob:
                bits.append(pat)
                blob = " ".join(bits)
                added = True
        if not added and not functional and not finished and not has_hw and random.random() < 0.3:
            hw = _fresh_pick(_SWIM_HARDWARE, _RECENT_SCOPE_KEY, 6)
            if hw and hw not in blob:
                bits.append(hw)
        if not re.search(r"high-neck|high_neck", blob):
            if nsfw and random.random() < 0.3:
                bits.append(random.choice(["underboob", "sideboob", "cleavage"]))
            elif random.random() < 0.35:
                bits.append("cleavage")
        return ", ".join(dict.fromkeys(_one_swim_fabric(bits)))

    if scope == "lingerie":
        if male:
            looks = [
                f"{color}_boxer_briefs, boxer_briefs, barefoot",
                f"{color}_briefs, briefs, underwear_only, barefoot",
                "open_shirt, briefs, barefoot",
                "robe, open_clothes, underwear, barefoot",
            ]
            return _fresh_pick(looks, _RECENT_SCOPE_CUT, 8)
        # Glamour / Who What Wear / Pour Moi 2026 + Danbooru
        looks = [
            f"{color}_bra, {color}_panties, lace, lingerie, bra, panties",
            f"{color}_bra, {color}_thong, lace-trimmed_bra, lingerie",
            f"{color}_teddy, teddy, lace, lingerie",
            f"{color}_babydoll, babydoll, panties, frills, lingerie",
            f"{color}_chemise, chemise, panties, silk, lingerie",
            f"{color}_bustier, bustier, thong, garter_belt, lingerie",
            f"corset, {color}_panties, garter_belt, stockings, lingerie",
            f"{color}_bra, {color}_panties, see-through, sheer, lingerie",
            "fishnet_bodystocking, lingerie",
            f"{color}_bralette, bralette, panties, lace, lingerie",
            f"strapless_bra, {color}_panties, lingerie",
            f"push-up_bra, {color}_panties, cleavage, lingerie",
            f"{color}_babydoll, babydoll, side-tie_panties, lingerie",
            f"negligee, {color}_panties, silk, lingerie",
            f"{color}_bra, highleg_panties, lingerie, panties",
            f"bodysuit, lingerie, lace, bare_shoulders",
            f"{color}_bra, {color}_panties, satin, lingerie",
            f"maroon_pantyhose, garter_belt, {color}_bra, lingerie",
            f"leopard_print, {color}_bra, panties, lingerie",
            f"shelf_bra, {color}_panties, lingerie",
            f"longline_bra, {color}_panties, lingerie",
            f"g-string, {color}_bra, lingerie",
            f"hipster, {color}_bra, panties, lingerie",
            f"underbust_corset, garter_belt, stockings, lingerie",
            f"white_bra, white_panties, lace, bridal, lingerie",
            f"seamed_stockings, garter_belt, {color}_bra, lingerie",
            f"bunny_leotard, leotard, pantyhose, lingerie",
            f"peignoir, robe, {color}_panties, silk, lingerie",
            f"balconette_bra, {color}_panties, lingerie",
            f"strappy, {color}_bra, panties, lingerie",
            f"{color}_bra, boyshorts, lingerie",
            "bodystocking, lingerie",
            f"{color}_babydoll, open_clothes, panties, lingerie",
            f"thighhighs, {color}_bra, {color}_panties, lingerie",
        ]
        if gym:
            looks = [
                f"{color}_sports_bra, sports_bra, boyshorts, lingerie",
                f"{color}_sports_bra, sports_bra, bike_shorts, lingerie",
            ]
        if nsfw:
            looks += [
                "open-cup_bra, panties, garter_straps, lingerie",
                f"latex, {color}_bra, {color}_panties, shiny_clothes, lingerie",
                "fishnet_bodystocking, barefoot, lingerie",
                "crotchless_panties, garter_belt, bra, lingerie",
                "cupless_bra, panties, lingerie",
                f"pearl_thong, {color}_bra, lingerie",
            ]
        look = _pick_look(looks, _RECENT_SCOPE_CUT)
        bits = [t.strip() for t in look.split(",") if t.strip()]
        tex_pool = [t for t in _LING_TEX if nsfw or t not in ("latex", "holographic")]
        tex = _fresh_pick(tex_pool, _RECENT_SCOPE_KEY, 8)
        blob = " ".join(bits)
        has_tex_already = bool(
            re.search(
                r"lace|silk|satin|sheer|mesh|fishnet|velvet|frills|chiffon|embroidery|pointelle|see-through",
                blob,
            )
        )
        if tex == "fishnet" and re.search(r"stocking|thighhigh|pantyhose|kneehigh|bodystocking", blob):
            tex = ""
        if tex and tex not in blob and not has_tex_already:
            bits.append(tex)
            blob = " ".join(bits)
        if nsfw and random.random() < 0.3:
            hw = _fresh_pick(_LING_HARDWARE, _RECENT_SCOPE_KEY, 6)
            if hw and hw not in blob:
                bits.append(hw)
                blob = " ".join(bits)
        if random.random() < 0.28 and not re.search(r"\bbow\b|strappy|jewelry|choker", blob):
            bits.append(random.choice(["choker", "bow", "strappy"]))
        if random.random() < 0.3:
            bits.append("underwear_only")
        return ", ".join(dict.fromkeys(bits))

    if scope == "leisure":
        if male:
            looks = [
                "hoodie, shorts, slippers",
                "tank_top, shorts",
                "pajamas, slippers",
                "oversized_shirt, shorts",
                "undershirt, shorts",
                f"{color}_robe, robe, shorts",
                "silk, pajama, pants",
            ]
            return _fresh_pick(looks, _RECENT_SCOPE_CUT, 8)
        # Camisole / silk lounge / matching sets (Vogue, Who What Wear, Tellar 2026)
        looks = [
            f"{color}_camisole, camisole, boyshorts, bare_legs, lace-trimmed",
            f"{color}_camisole, frilled_camisole, camisole, panties",
            f"{color}_camisole, camisole, silk, shorts, bare_shoulders",
            f"{color}_tank_top, tank_top, short_shorts",
            f"{color}_tank_top, tank_top, panties",
            "oversized_shirt, shorts, bare_legs",
            f"{color}_hoodie, hoodie, short_shorts, slippers",
            "pajamas, slippers, silk",
            f"{color}_pajamas, pajamas, satin",
            "nightgown, slippers, silk",
            f"{color}_sweater, sweater, shorts, socks, ribbed",
            "slip, silk, bare_shoulders, bare_legs",
            "slip_dress, silk, bare_shoulders",
            f"{color}_tube_top, tube_top, shorts",
            "off_shoulder_sweater, shorts, slippers",
            f"{color}_crop_top, crop_top, shorts",
            "sleepwear, oversized_shirt, bare_legs",
            f"{color}_robe, robe, belt, bare_legs",
            f"{color}_camisole, camisole, wide_pants, bare_shoulders",
            "cardigan, camisole, shorts, slippers",
            f"{color}_camisole, camisole, lace, boyshorts",
            f"{color}_camisole, camisole, ribbed, sleep_shorts",
            f"pajamas, pajama_pants, slippers",
            f"tap_pants, camisole, silk, bare_legs",
            f"bloomers, camisole, frills",
            f"striped_panties, camisole, bare_legs",
            f"thermal, pajama_pants, socks",
            f"camisole, bike_shorts, bare_shoulders",
            f"french_knickers, camisole, lace",
            f"nightshirt, oversized_shirt, bare_legs",
            f"polka_dot_panties, camisole, bare_legs",
            f"{color}_tank_top, camisole, bike_shorts, bare_shoulders",
        ]
        return _fresh_pick(looks, _RECENT_SCOPE_CUT, 12)

    return ""


_RECENT_GLAMOUR: list[str] = []
# Full packages: pose + hands + legs + crop + angle + gaze + light + face + body extras.
# Cowboy is one option, not the default. looking_back never pairs with from_above.
# Sensual packages. Cleavage is one option, not the default. Cowboy is one crop.
# dutch_angle only with full_body. looking_back only with from_behind or from_side.
# Lights are ones the coherence pass keeps indoors (window_light dies without a window).
_GLAMOUR_LING = [
    {
        "pose": "kneeling",
        "arms": "hands_on_own_thighs",
        "framing": "full_body",
        "angle": "from_above",
        "gaze": "looking_at_viewer",
        "lighting": "warm_lighting",
        "expression": "parted_lips",
        "extras": ["cleavage"],
    },
    {
        "pose": "all_fours",
        "arms": "",
        "framing": "full_body",
        "angle": "from_behind",
        "gaze": "looking_back",
        "lighting": "rim_lighting",
        "expression": "seductive_smile",
        "extras": [],
    },
    {
        "pose": "squatting",
        "arms": "hands_on_own_knees",
        "framing": "full_body",
        "angle": "from_side",
        "gaze": "looking_to_the_side",
        "lighting": "cinematic_lighting",
        "expression": "parted_lips",
        "extras": ["cleavage"],
    },
    {
        "pose": "arched_back",
        "arms": "arms_behind_head",
        "framing": "full_body",
        "angle": "dutch_angle",
        "gaze": "looking_at_viewer",
        "lighting": "backlighting",
        "expression": "half-closed_eyes",
        "extras": [],
    },
    {
        "pose": "sitting",
        "arms": "hand_on_own_thigh",
        "framing": "cowboy_shot",
        "angle": "three-quarter_view",
        "gaze": "looking_down",
        "lighting": "warm_lighting",
        "expression": "half-closed_eyes",
        "extras": ["cleavage"],
    },
    {
        "pose": "leaning_forward",
        "arms": "hand_on_own_knee",
        "framing": "medium_shot",
        "angle": "from_above",
        "gaze": "looking_at_viewer",
        "lighting": "rim_lighting",
        "expression": "parted_lips",
        "extras": [],
    },
    {
        "pose": "standing",
        "arms": "hand_in_own_hair",
        "framing": "cowboy_shot",
        "angle": "from_behind",
        "gaze": "looking_back",
        "lighting": "backlighting",
        "expression": "seductive_smile",
        "extras": [],
    },
    {
        "pose": "contrapposto",
        "arms": "hand_on_own_hip",
        "framing": "full_body",
        "angle": "from_side",
        "gaze": "looking_to_the_side",
        "lighting": "cinematic_lighting",
        "expression": "seductive",
        "extras": ["cleavage"],
    },
    {
        "pose": "lying",
        "arms": "arms_up",
        "framing": "full_body",
        "angle": "from_above",
        "gaze": "looking_afar",
        "lighting": "warm_lighting",
        "expression": "parted_lips",
        "extras": ["on_bed", "pillow"],
        "needs": "bed",
    },
    {
        "pose": "reclining",
        "arms": "arms_behind_head",
        "framing": "cowboy_shot",
        "angle": "from_side",
        "gaze": "looking_at_viewer",
        "lighting": "soft_lighting",
        "expression": "half-closed_eyes",
        "extras": ["on_bed"],
        "needs": "bed",
    },
    {
        "pose": "on_side",
        "arms": "hand_on_own_thigh",
        "framing": "full_body",
        "angle": "from_side",
        "gaze": "looking_at_viewer",
        "lighting": "rim_lighting",
        "expression": "parted_lips",
        "extras": ["on_bed"],
        "needs": "bed",
    },
    {
        "pose": "kneeling",
        "arms": "hands_on_own_thighs",
        "framing": "full_body",
        "angle": "from_below",
        "gaze": "looking_at_viewer",
        "lighting": "cinematic_lighting",
        "expression": "seductive",
        "extras": ["on_bed", "cleavage"],
        "needs": "bed",
    },
    {
        "pose": "sitting",
        "arms": "hand_on_own_cheek",
        "legs": "crossed_legs",
        "framing": "cowboy_shot",
        "angle": "profile",
        "gaze": "looking_ahead",
        "lighting": "warm_lighting",
        "expression": "seductive_smile",
        "extras": [],
    },
    {
        "pose": "walking",
        "arms": "arms_at_sides",
        "framing": "full_body",
        "angle": "from_behind",
        "gaze": "looking_back",
        "lighting": "backlighting",
        "expression": "seductive",
        "extras": [],
    },
    {
        "pose": "on_one_knee",
        "arms": "hand_on_own_knee",
        "framing": "full_body",
        "angle": "from_above",
        "gaze": "looking_at_viewer",
        "lighting": "rim_lighting",
        "expression": "half-closed_eyes",
        "extras": ["cleavage"],
    },
    {
        "pose": "leaning_back",
        "arms": "arms_behind_head",
        "framing": "full_body",
        "angle": "from_below",
        "gaze": "looking_afar",
        "lighting": "cinematic_lighting",
        "expression": "parted_lips",
        "extras": [],
    },
    {
        "pose": "crouching",
        "arms": "hands_on_own_knees",
        "framing": "full_body",
        "angle": "dutch_angle",
        "gaze": "looking_to_the_side",
        "lighting": "warm_lighting",
        "expression": "seductive_smile",
        "extras": [],
    },
    {
        "pose": "stretching",
        "arms": "arms_up",
        "framing": "full_body",
        "angle": "from_side",
        "gaze": "looking_afar",
        "lighting": "warm_lighting",
        "expression": "parted_lips",
        "extras": [],
    },
    {
        "pose": "standing",
        "arms": "hand_on_own_chest",
        "framing": "cowboy_shot",
        "angle": "from_below",
        "gaze": "looking_at_viewer",
        "lighting": "rim_lighting",
        "expression": "seductive",
        "extras": ["cleavage"],
    },
    {
        "pose": "sitting",
        "arms": "hand_on_own_chin",
        "framing": "medium_shot",
        "angle": "three-quarter_view",
        "gaze": "looking_at_viewer",
        "lighting": "soft_lighting",
        "expression": "half-closed_eyes",
        "extras": [],
    },
    {
        "pose": "leaning_to_the_side",
        "arms": "hand_in_own_hair",
        "framing": "full_body",
        "angle": "low_angle",
        "gaze": "looking_afar",
        "lighting": "cinematic_lighting",
        "expression": "seductive_smile",
        "extras": [],
    },
    {
        "pose": "walking",
        "arms": "arm_up",
        "framing": "full_body",
        "angle": "from_side",
        "gaze": "looking_back",
        "lighting": "backlighting",
        "expression": "seductive",
        "extras": [],
    },
    {
        "pose": "contrapposto",
        "arms": "arms_behind_head",
        "framing": "full_body",
        "angle": "high_angle",
        "gaze": "looking_at_viewer",
        "lighting": "rim_lighting",
        "expression": "half-closed_eyes",
        "extras": [],
    },
]
_GLAMOUR_SWIM = [
    {
        "pose": "kneeling",
        "arms": "hands_on_own_thighs",
        "framing": "full_body",
        "angle": "from_above",
        "gaze": "looking_at_viewer",
        "lighting": "sunlight",
        "expression": "parted_lips",
        "extras": [],
        "needs": "water",
    },
    {
        "pose": "arched_back",
        "arms": "arms_behind_head",
        "framing": "full_body",
        "angle": "from_below",
        "gaze": "looking_at_viewer",
        "lighting": "backlighting",
        "expression": "half-closed_eyes",
        "extras": ["cleavage"],
    },
    {
        "pose": "standing",
        "arms": "hand_in_own_hair",
        "framing": "cowboy_shot",
        "angle": "from_behind",
        "gaze": "looking_back",
        "lighting": "golden_hour",
        "expression": "seductive_smile",
        "extras": [],
    },
    {
        "pose": "squatting",
        "arms": "hands_on_own_knees",
        "framing": "full_body",
        "angle": "from_side",
        "gaze": "looking_to_the_side",
        "lighting": "sunlight",
        "expression": "parted_lips",
        "extras": ["wet"],
    },
    {
        "pose": "sitting",
        "arms": "hands_on_own_thighs",
        "framing": "cowboy_shot",
        "angle": "three-quarter_view",
        "gaze": "looking_at_viewer",
        "lighting": "rim_lighting",
        "expression": "seductive",
        "extras": ["cleavage"],
    },
    {
        "pose": "leaning_forward",
        "arms": "hand_on_own_knee",
        "framing": "medium_shot",
        "angle": "from_above",
        "gaze": "looking_at_viewer",
        "lighting": "sunlight",
        "expression": "parted_lips",
        "extras": [],
    },
    {
        "pose": "lying",
        "arms": "arms_up",
        "framing": "full_body",
        "angle": "from_side",
        "gaze": "looking_afar",
        "lighting": "golden_hour",
        "expression": "half-closed_eyes",
        "extras": ["cleavage"],
        "needs": "water",
    },
    {
        "pose": "floating",
        "arms": "arms_behind_head",
        "framing": "full_body",
        "angle": "from_above",
        "gaze": "looking_at_viewer",
        "lighting": "backlighting",
        "expression": "parted_lips",
        "extras": ["wet", "caustics"],
        "needs": "water",
    },
    {
        "pose": "contrapposto",
        "arms": "hand_on_own_hip",
        "framing": "full_body",
        "angle": "dutch_angle",
        "gaze": "looking_to_the_side",
        "lighting": "sunlight",
        "expression": "seductive_smile",
        "extras": [],
    },
    {
        "pose": "walking",
        "arms": "arms_at_sides",
        "framing": "full_body",
        "angle": "from_behind",
        "gaze": "looking_back",
        "lighting": "golden_hour",
        "expression": "seductive",
        "extras": [],
    },
    {
        "pose": "on_one_knee",
        "arms": "hand_on_own_knee",
        "framing": "full_body",
        "angle": "from_side",
        "gaze": "looking_at_viewer",
        "lighting": "rim_lighting",
        "expression": "parted_lips",
        "extras": ["cleavage"],
    },
    {
        "pose": "standing",
        "arms": "adjusting_hair",
        "framing": "cowboy_shot",
        "angle": "profile",
        "gaze": "looking_ahead",
        "lighting": "sunlight",
        "expression": "seductive_smile",
        "extras": [],
    },
    {
        "pose": "crouching",
        "arms": "hands_on_own_knees",
        "framing": "full_body",
        "angle": "from_above",
        "gaze": "looking_at_viewer",
        "lighting": "backlighting",
        "expression": "half-closed_eyes",
        "extras": ["wet"],
    },
    {
        "pose": "reclining",
        "arms": "arms_behind_head",
        "framing": "full_body",
        "angle": "from_side",
        "gaze": "looking_afar",
        "lighting": "golden_hour",
        "expression": "parted_lips",
        "extras": [],
        "needs": "water",
    },
    {
        "pose": "sitting",
        "arms": "hand_on_own_thigh",
        "legs": "crossed_legs",
        "framing": "cowboy_shot",
        "angle": "from_behind",
        "gaze": "looking_back",
        "lighting": "rim_lighting",
        "expression": "seductive_smile",
        "extras": [],
    },
    {
        "pose": "stretching",
        "arms": "arms_up",
        "framing": "full_body",
        "angle": "from_below",
        "gaze": "looking_afar",
        "lighting": "sunlight",
        "expression": "parted_lips",
        "extras": ["wet"],
    },
    {
        "pose": "standing",
        "arms": "hand_on_own_chest",
        "framing": "cowboy_shot",
        "angle": "low_angle",
        "gaze": "looking_at_viewer",
        "lighting": "golden_hour",
        "expression": "seductive",
        "extras": ["cleavage"],
    },
    {
        "pose": "walking",
        "arms": "arm_up",
        "framing": "full_body",
        "angle": "from_side",
        "gaze": "looking_back",
        "lighting": "backlighting",
        "expression": "seductive_smile",
        "extras": [],
    },
    {
        "pose": "sitting",
        "arms": "hand_on_own_chin",
        "framing": "medium_shot",
        "angle": "three-quarter_view",
        "gaze": "looking_at_viewer",
        "lighting": "sunlight",
        "expression": "parted_lips",
        "extras": [],
    },
    {
        "pose": "leaning_back",
        "arms": "arms_up",
        "framing": "full_body",
        "angle": "high_angle",
        "gaze": "looking_at_viewer",
        "lighting": "rim_lighting",
        "expression": "half-closed_eyes",
        "extras": ["wet"],
        "needs": "water",
    },
    {
        "pose": "contrapposto",
        "arms": "hand_in_own_hair",
        "framing": "cowboy_shot",
        "angle": "from_below",
        "gaze": "looking_to_the_side",
        "lighting": "golden_hour",
        "expression": "seductive_smile",
        "extras": ["cleavage"],
    },
    {
        "pose": "jumping",
        "arms": "arms_up",
        "framing": "full_body",
        "angle": "from_below",
        "gaze": "looking_afar",
        "lighting": "sunlight",
        "expression": "parted_lips",
        "extras": ["wet"],
    },
]


_RECENT_GLAMOUR_CAM: list[str] = []
# Replacements stay a real photograph. looking_back keeps a rear or side camera.
# dutch_angle is never paired with cowboy_shot.
_GLAMOUR_CAMERAS = [
    ("full_body", "from_side", "looking_to_the_side"),
    ("full_body", "from_behind", "looking_back"),
    ("cowboy_shot", "from_behind", "looking_back"),
    ("cowboy_shot", "three-quarter_view", "looking_at_viewer"),
    ("full_body", "dutch_angle", "looking_afar"),
    ("medium_shot", "from_above", "looking_at_viewer"),
    ("cowboy_shot", "from_side", "looking_back"),
    ("full_body", "from_above", "looking_afar"),
    ("cowboy_shot", "profile", "looking_ahead"),
    ("cowboy_shot", "from_below", "looking_to_the_side"),
    ("full_body", "three-quarter_view", "looking_at_viewer"),
    ("medium_shot", "from_side", "looking_ahead"),
    ("full_body", "low_angle", "looking_afar"),
    ("full_body", "high_angle", "looking_at_viewer"),
    ("cowboy_shot", "from_side", "looking_back"),
    ("full_body", "from_side", "looking_back"),
    ("medium_shot", "three-quarter_view", "looking_at_viewer"),
    ("cowboy_shot", "high_angle", "looking_at_viewer"),
    ("full_body", "profile", "looking_ahead"),
    ("cowboy_shot", "from_below", "looking_at_viewer"),
    ("full_body", "from_below", "looking_afar"),
    ("medium_shot", "from_side", "looking_back"),
]


_FULL_BODY_GLAMOUR = {
    "all_fours",
    "squatting",
    "crouching",
    "walking",
    "jumping",
    "stretching",
    "contrapposto",
    "on_one_knee",
    "lying",
    "kneeling",
    "reclining",
    "floating",
}


def _rotate_glamour_camera(rec: dict) -> dict:
    """Don't ship the same crop+angle again while another staging is free.

    A looking_back recipe stays on from_behind or from_side. Swapping it for
    from_below + looking_at_viewer was how every glamour roll became the same photo.
    A squat, crawl, or stride stays full_body. from_above looks at the viewer.
    """
    pose = str(rec.get("pose") or "")
    needs_full = pose in _FULL_BODY_GLAMOUR
    if needs_full:
        rec["framing"] = "full_body"
    if str(rec.get("gaze") or "") == "looking_down" and str(rec.get("angle") or "") in (
        "from_above",
        "high_angle",
    ):
        rec["gaze"] = "looking_at_viewer"
    cur = f"{rec.get('framing') or ''}|{rec.get('angle') or ''}"
    recent = set(_RECENT_GLAMOUR_CAM[-8:])
    if cur in recent:
        gaze = str(rec.get("gaze") or "")
        for framing, angle, alt_gaze in _GLAMOUR_CAMERAS:
            if f"{framing}|{angle}" in recent:
                continue
            if framing == "cowboy_shot" and angle == "dutch_angle":
                continue
            if needs_full and framing in ("cowboy_shot", "medium_shot"):
                continue
            if gaze == "looking_back" and alt_gaze != "looking_back":
                continue
            rec["framing"] = framing
            rec["angle"] = angle
            if gaze != "looking_back":
                rec["gaze"] = alt_gaze
            break
    if needs_full:
        rec["framing"] = "full_body"
    if str(rec.get("gaze") or "") == "looking_down" and str(rec.get("angle") or "") in (
        "from_above",
        "high_angle",
    ):
        rec["gaze"] = "looking_at_viewer"
    arms = str(rec.get("arms") or "")
    angle = str(rec.get("angle") or "")
    if re.search(r"heart_hands|hands_on_own_shoulders|peace_sign|salute|thumbs_up", arms) and re.search(
        r"profile|from_behind|from_side", angle
    ):
        rec["angle"] = "three-quarter_view"
        rec["gaze"] = "looking_at_viewer"
    _RECENT_GLAMOUR_CAM.append(f"{rec.get('framing') or ''}|{rec.get('angle') or ''}")
    del _RECENT_GLAMOUR_CAM[:-16]
    return rec


_GLAMOUR_MEMORY = False


def _ensure_glamour_memory() -> None:
    global _GLAMOUR_MEMORY
    if _GLAMOUR_MEMORY:
        return
    _GLAMOUR_MEMORY = True
    try:
        from .history import load_rolls

        saved = load_rolls("glamour")
        if saved and not _RECENT_GLAMOUR:
            _RECENT_GLAMOUR.extend(saved[-20:])
    except Exception:
        pass


def pick_glamour_recipe(scope: str, mode: str, place: str = "", avoid_poses: set | None = None) -> dict:
    """One coherent pose+camera+light+face package. Swim/lingerie must not recycle drinking + cowboy."""
    _ensure_glamour_memory()
    recipes = list(_GLAMOUR_SWIM if scope == "swimwear" else _GLAMOUR_LING)
    blob = (place or "").lower()
    beddish = bool(re.search(r"bedroom|hotel|on_bed", blob))
    water = bool(
        re.search(
            r"beach|pool|ocean|onsen|bath|pier|underwater|lake|river|shore|yacht|waterfall|lagoon|jacuzzi|harbor|grotto|cabana|boardwalk|cenote|tide_pool|sandbar|cove|cruise_ship|hot_tub|shallow_water|jungle",
            blob,
        )
    )
    out = []
    for r in recipes:
        needs = r.get("needs") or ""
        if needs == "bed" and not beddish:
            continue
        if needs == "water" and not water:
            continue
        if (
            r["pose"] == "floating"
            and re.search(r"waterfall|cascade|rapids", blob)
            and not re.search(r"pool|ocean|\bsea\b|lake|underwater|beach", blob)
        ):
            continue
        if r["pose"] in ("lying", "reclining", "on_side", "on_back") and not beddish and not (
            scope == "swimwear" and water
        ):
            continue
        if r["pose"] in ("wariza", "seiza", "kneeling") and water and needs != "water":
            continue
        if r["pose"] in ("walking", "jumping", "running") and re.search(
            r"(?:^|[^a-z])(?:shower|bathtub|window_seat|vanity|closet|bathroom|on_bed|canopy_bed)(?:[^a-z]|$)|(?:^|[^a-z])bed(?:[^a-z]|$)",
            blob,
        ):
            continue
        out.append(r)
    pool = out or recipes
    keys = [
        f"{r['pose']}|{r.get('arms') or ''}|{r['framing']}|{r.get('angle') or ''}|{r.get('gaze') or ''}"
        for r in pool
    ]
    if avoid_poses:
        banned_pose = {norm_tag(p) for p in avoid_poses if p}
        avoided = [k for k in keys if k.split("|", 1)[0] not in banned_pose]
        if avoided:
            keys = avoided
    pose_names = [k.split("|", 1)[0] for k in keys]
    pose_uniq = len(set(pose_names)) or 1
    pose_ban_n = max(0, min(len(_RECENT_GLAMOUR), pose_uniq - 1)) if pose_uniq > 1 else 0
    recent_poses = {k.split("|", 1)[0] for k in _RECENT_GLAMOUR[-pose_ban_n:]} if pose_ban_n else set()
    pose_fresh = [k for k in keys if k.split("|", 1)[0] not in recent_poses]
    keys = pose_fresh or keys
    last = _RECENT_GLAMOUR[-2:]
    if len(last) == 2:
        a0 = last[0].split("|")[3] if last[0].count("|") >= 3 else ""
        a1 = last[1].split("|")[3] if last[1].count("|") >= 3 else ""
        if a0 and a0 == a1:
            angled = [k for k in keys if (k.split("|")[3] if k.count("|") >= 3 else "") != a0]
            if angled:
                keys = angled
    key = _fresh_pick(keys, _RECENT_GLAMOUR, 16)
    try:
        from .history import save_rolls

        save_rolls("glamour", _RECENT_GLAMOUR)
    except Exception:
        pass
    rec = next(
        (
            r
            for r in pool
            if f"{r['pose']}|{r.get('arms') or ''}|{r['framing']}|{r.get('angle') or ''}|{r.get('gaze') or ''}"
            == key
        ),
        pool[0],
    )
    picked = dict(rec)
    picked["action"] = ""
    picked["extras"] = list(rec.get("extras") or [])
    return _rotate_glamour_camera(picked)


_RECENT_DIRECTED: list[str] = []
_DIRECTED_SHOTS = [
    {"pose": "walking", "arms": "", "framing": "full_body", "angle": "from_side", "gaze": "looking_ahead", "expression": "serene"},
    {"pose": "standing", "arms": "hand_in_own_hair", "framing": "cowboy_shot", "angle": "from_behind", "gaze": "looking_back", "expression": "smug"},
    {"pose": "sitting", "arms": "hand_on_own_thigh", "legs": "crossed_legs", "framing": "medium_shot", "angle": "three-quarter_view", "gaze": "looking_at_viewer", "expression": "confident"},
    {"pose": "contrapposto", "arms": "arms_crossed", "framing": "cowboy_shot", "angle": "from_side", "gaze": "looking_to_the_side", "expression": "confident"},
    {"pose": "sitting", "arms": "hands_on_own_thighs", "framing": "medium_shot", "angle": "from_above", "gaze": "looking_down", "expression": "pensive"},
    {"pose": "standing", "arms": "adjusting_hair", "framing": "portrait", "angle": "profile", "gaze": "looking_ahead", "expression": "serene"},
    {"pose": "leaning_forward", "arms": "arms_behind_back", "framing": "upper_body", "angle": "straight-on", "gaze": "looking_at_viewer", "expression": "light_smile"},
    {"pose": "walking", "arms": "arms_at_sides", "framing": "full_body", "angle": "dutch_angle", "gaze": "looking_to_the_side", "expression": "smug"},
    {"pose": "standing", "arms": "hands_in_pockets", "framing": "cowboy_shot", "angle": "from_side", "gaze": "looking_afar", "expression": "pensive"},
    {"pose": "kneeling", "arms": "hands_on_own_thighs", "framing": "medium_shot", "angle": "from_above", "gaze": "looking_at_viewer", "expression": "light_smile", "needs": "floor"},
    {"pose": "contrapposto", "arms": "arms_crossed", "framing": "upper_body", "angle": "three-quarter_view", "gaze": "looking_to_the_side", "expression": "half-closed_eyes"},
    {"pose": "standing", "arms": "arms_behind_back", "framing": "full_body", "angle": "from_side", "gaze": "looking_afar", "expression": "serene"},
    {"pose": "sitting", "arms": "hand_on_own_cheek", "legs": "crossed_legs", "framing": "cowboy_shot", "angle": "from_side", "gaze": "looking_at_viewer", "expression": "light_smile", "needs": "seat"},
    {"pose": "standing", "arms": "hand_on_own_cheek", "framing": "portrait", "angle": "straight-on", "gaze": "looking_at_viewer", "expression": "confident"},
    {"pose": "crouching", "arms": "hands_on_own_knees", "framing": "full_body", "angle": "from_above", "gaze": "looking_down", "expression": "curious", "needs": "floor"},
    {"pose": "reclining", "arms": "arms_behind_head", "framing": "medium_shot", "angle": "from_side", "gaze": "looking_afar", "expression": "half-closed_eyes", "needs": "bed"},
    {"pose": "walking", "arms": "", "framing": "full_body", "angle": "from_behind", "gaze": "looking_back", "expression": "serene"},
    {"pose": "leaning_back", "arms": "arms_crossed", "framing": "cowboy_shot", "angle": "from_side", "gaze": "looking_afar", "expression": "pensive", "needs": "wall"},
    {"pose": "dynamic_pose", "arms": "arm_up", "framing": "full_body", "angle": "dutch_angle", "gaze": "looking_to_the_side", "expression": "confident"},
    {"pose": "on_one_knee", "arms": "hand_on_own_knee", "framing": "full_body", "angle": "from_above", "gaze": "looking_down", "expression": "serious", "needs": "floor"},
    {"pose": "leaning_to_the_side", "arms": "hand_in_own_hair", "framing": "cowboy_shot", "angle": "three-quarter_view", "gaze": "looking_afar", "expression": "light_smile"},
    {"pose": "standing", "arms": "arms_crossed", "framing": "medium_shot", "angle": "profile", "gaze": "looking_ahead", "expression": "serene"},
    {"pose": "sitting", "arms": "arms_crossed", "framing": "upper_body", "angle": "from_side", "gaze": "looking_to_the_side", "expression": "pensive", "needs": "seat"},
    {"pose": "running", "arms": "arms_at_sides", "framing": "full_body", "angle": "from_side", "gaze": "looking_ahead", "expression": "smug"},
    {"pose": "crouching", "arms": "", "framing": "cowboy_shot", "angle": "from_side", "gaze": "looking_ahead", "expression": "curious", "needs": "floor"},
    {"pose": "contrapposto", "arms": "arms_behind_back", "framing": "full_body", "angle": "from_behind", "gaze": "looking_back", "expression": "confident"},
    {"pose": "leaning_forward", "arms": "hands_on_own_knees", "framing": "full_body", "angle": "from_above", "gaze": "looking_down", "expression": "pensive"},
    {"pose": "sitting", "arms": "hand_on_own_thigh", "framing": "cowboy_shot", "angle": "from_side", "gaze": "looking_at_viewer", "expression": "light_smile", "needs": "seat"},
    {"pose": "stretching", "arms": "arms_up", "framing": "full_body", "angle": "from_side", "gaze": "looking_afar", "expression": "serene"},
    {"pose": "standing", "arms": "hand_on_own_chest", "framing": "medium_shot", "angle": "from_below", "gaze": "looking_at_viewer", "expression": "confident"},
    {"pose": "standing", "arms": "hands_clasped", "framing": "cowboy_shot", "angle": "profile", "gaze": "looking_ahead", "expression": "serene"},
    {"pose": "standing", "arms": "adjusting_clothes", "framing": "full_body", "angle": "three-quarter_view", "gaze": "looking_down", "expression": "light_smile"},
    {"pose": "walking", "arms": "arm_up", "framing": "full_body", "angle": "low_angle", "gaze": "looking_ahead", "expression": "confident"},
    {"pose": "contrapposto", "arms": "hand_in_own_hair", "framing": "full_body", "angle": "high_angle", "gaze": "looking_afar", "expression": "pensive"},
    {"pose": "leaning_forward", "arms": "hand_on_own_knee", "framing": "cowboy_shot", "angle": "over-the-shoulder_shot", "gaze": "looking_back", "expression": "smug"},
    {"pose": "sitting", "arms": "hand_on_own_chin", "framing": "medium_shot", "angle": "from_below", "gaze": "looking_at_viewer", "expression": "curious", "needs": "seat"},
    {"pose": "standing", "arms": "arms_behind_head", "framing": "full_body", "angle": "from_behind", "gaze": "looking_back", "expression": "serene"},
    {"pose": "kneeling", "arms": "hands_clasped", "framing": "cowboy_shot", "angle": "from_side", "gaze": "looking_ahead", "expression": "serene", "needs": "floor"},
    {"pose": "dynamic_pose", "arms": "outstretched_arms", "framing": "full_body", "angle": "low_angle", "gaze": "looking_afar", "expression": "confident"},
    {"pose": "leaning_back", "arms": "hand_on_own_chest", "framing": "cowboy_shot", "angle": "from_below", "gaze": "looking_at_viewer", "expression": "light_smile"},
    {"pose": "walking", "arms": "hands_in_pockets", "framing": "full_body", "angle": "over-the-shoulder_shot", "gaze": "looking_back", "expression": "pensive"},
    {"pose": "standing", "arms": "hand_up", "framing": "portrait", "angle": "three-quarter_view", "gaze": "looking_at_viewer", "expression": "light_smile"},
    {"pose": "on_one_knee", "arms": "hand_on_own_chest", "framing": "full_body", "angle": "from_side", "gaze": "looking_ahead", "expression": "serious", "needs": "floor"},
    {"pose": "twisted_torso", "arms": "arm_up", "framing": "cowboy_shot", "angle": "from_side", "gaze": "looking_back", "expression": "confident"},
    {"pose": "standing_on_one_leg", "arms": "arms_up", "framing": "full_body", "angle": "from_below", "gaze": "looking_afar", "expression": "smug"},
    {"pose": "against_wall", "arms": "arms_behind_back", "framing": "cowboy_shot", "angle": "from_side", "gaze": "looking_to_the_side", "expression": "pensive", "needs": "wall"},
    {"pose": "crouching", "arms": "hand_on_own_chin", "framing": "full_body", "angle": "high_angle", "gaze": "looking_to_the_side", "expression": "curious", "needs": "floor"},
    {"pose": "sitting", "arms": "arms_behind_head", "framing": "full_body", "angle": "dutch_angle", "gaze": "looking_afar", "expression": "confident", "needs": "seat"},
]


def pick_directed_shot(place: str = "", action: str = "") -> dict:
    """One photograph: body, hands, crop, angle, and gaze chosen together.

    Independent rolls were shipping the same cowboy / from_below / hip stack.
    Swim and lingerie keep their own recipes.
    """
    blob = (place or "").lower()
    bed = bool(re.search(r"bedroom|hotel|on_bed|\bbed\b", blob))
    water = bool(re.search(r"beach|pool|ocean|onsen|bath|underwater|lake|river|waterfall", blob))
    hold = bool(re.match(r"holding_", action or ""))
    pool = []
    for shot in _DIRECTED_SHOTS:
        needs = shot.get("needs") or ""
        if needs == "bed" and not bed:
            continue
        if needs == "floor" and water:
            continue
        if needs == "seat" and water:
            continue
        if needs == "wall" and water:
            continue
        if hold and shot.get("arms") and shot.get("arms") != "arms_at_sides":
            continue
        pool.append(shot)
    if not pool:
        pool = [s for s in _DIRECTED_SHOTS if not s.get("needs")]
    picked = _pick_unrepeated(pool, _RECENT_DIRECTED, 16)
    if hold:
        picked["arms"] = ""
    return picked


def _pick_unrepeated(shots: list[dict], recent: list[str], window: int = 10) -> dict:
    """Skip a photograph already used, a pose used in the last three, and an angle twice in a row.

    The key is pose|framing|angle|gaze. Remembering only the pose name let
    full_body + from_below + looking_at_viewer return on every new pose.
    """

    def key_of(shot: dict) -> str:
        return "|".join(
            str(shot.get(part) or "") for part in ("pose", "framing", "angle", "gaze")
        )

    def angle_of(key: str) -> str:
        parts = key.split("|")
        return parts[2] if len(parts) > 2 else ""

    banned = set(recent[-window:])
    recent_poses = {k.split("|", 1)[0] for k in recent[-5:]}
    last = recent[-2:]
    streak = ""
    if len(last) == 2 and angle_of(last[0]) and angle_of(last[0]) == angle_of(last[1]):
        streak = angle_of(last[0])
    fresh = [
        s
        for s in shots
        if key_of(s) not in banned
        and str(s.get("pose") or "") not in recent_poses
        and (not streak or str(s.get("angle") or "") != streak)
    ]
    if not fresh:
        fresh = [s for s in shots if key_of(s) not in banned and str(s.get("pose") or "") not in recent_poses]
    if not fresh:
        fresh = [s for s in shots if key_of(s) not in banned] or list(shots)
    picked = dict(random.choice(fresh))
    recent.append(key_of(picked))
    del recent[:-16]
    return picked


_RECENT_ACTION: list[str] = []
# Hero packages. No invented weapon — a sword only stays if the character already has one.
# dutch_angle only with full_body. looking_back only with from_behind or from_side.
_ACTION_SHOTS = [
    {"pose": "fighting_stance", "arms": "clenched_hands", "framing": "full_body", "angle": "from_side", "gaze": "looking_at_viewer", "expression": "serious", "lighting": "rim_lighting"},
    {"pose": "fighting_stance", "arms": "clenched_hands", "framing": "cowboy_shot", "angle": "from_below", "gaze": "looking_at_viewer", "expression": "determined", "lighting": "backlighting"},
    {"pose": "fighting_stance", "arms": "", "framing": "full_body", "angle": "dutch_angle", "gaze": "looking_to_the_side", "expression": "serious", "lighting": "cinematic_lighting"},
    {"pose": "fighting_stance", "arms": "arm_up", "framing": "medium_shot", "angle": "three-quarter_view", "gaze": "looking_ahead", "expression": "confident", "lighting": "sunlight"},
    {"pose": "dynamic_pose", "arms": "arm_up", "framing": "full_body", "angle": "from_below", "gaze": "looking_afar", "expression": "confident", "lighting": "rim_lighting"},
    {"pose": "dynamic_pose", "arms": "", "framing": "full_body", "angle": "from_side", "gaze": "looking_ahead", "expression": "serious", "lighting": "cinematic_lighting"},
    {"pose": "dynamic_pose", "arms": "", "framing": "cowboy_shot", "angle": "from_behind", "gaze": "looking_back", "expression": "determined", "lighting": "backlighting"},
    {"pose": "dynamic_pose", "arms": "outstretched_arms", "framing": "upper_body", "angle": "three-quarter_view", "gaze": "looking_to_the_side", "expression": "confident", "lighting": "sunlight"},
    {"pose": "contrapposto", "arms": "hand_on_own_hip", "framing": "cowboy_shot", "angle": "three-quarter_view", "gaze": "looking_to_the_side", "expression": "confident", "lighting": "rim_lighting"},
    {"pose": "contrapposto", "arms": "arms_crossed", "framing": "upper_body", "angle": "from_side", "gaze": "looking_afar", "expression": "smug", "lighting": "cinematic_lighting"},
    {"pose": "contrapposto", "arms": "", "framing": "full_body", "angle": "from_behind", "gaze": "looking_back", "expression": "serious", "lighting": "backlighting"},
    {"pose": "superhero_landing", "arms": "clenched_hands", "framing": "full_body", "angle": "from_above", "gaze": "looking_at_viewer", "expression": "determined", "lighting": "backlighting"},
    {"pose": "superhero_landing", "arms": "", "framing": "full_body", "angle": "dutch_angle", "gaze": "looking_at_viewer", "expression": "serious", "lighting": "cinematic_lighting"},
    {"pose": "superhero_landing", "arms": "arm_up", "framing": "cowboy_shot", "angle": "from_side", "gaze": "looking_ahead", "expression": "determined", "lighting": "rim_lighting"},
    {"pose": "on_one_knee", "arms": "clenched_hands", "framing": "full_body", "angle": "from_side", "gaze": "looking_ahead", "expression": "serious", "lighting": "sunlight"},
    {"pose": "on_one_knee", "arms": "", "framing": "cowboy_shot", "angle": "from_below", "gaze": "looking_at_viewer", "expression": "determined", "lighting": "rim_lighting"},
    {"pose": "jumping", "arms": "arm_up", "framing": "full_body", "angle": "from_below", "gaze": "looking_afar", "expression": "confident", "lighting": "cinematic_lighting"},
    {"pose": "jumping", "arms": "", "framing": "full_body", "angle": "from_side", "gaze": "looking_ahead", "expression": "serious", "lighting": "backlighting"},
    {"pose": "running", "arms": "arms_at_sides", "framing": "full_body", "angle": "from_behind", "gaze": "looking_back", "expression": "serious", "lighting": "rim_lighting"},
    {"pose": "running", "arms": "", "framing": "cowboy_shot", "angle": "from_side", "gaze": "looking_ahead", "expression": "determined", "lighting": "sunlight"},
    {"pose": "crouching", "arms": "hands_on_own_knees", "framing": "full_body", "angle": "from_above", "gaze": "looking_to_the_side", "expression": "serious", "lighting": "cinematic_lighting"},
    {"pose": "crouching", "arms": "clenched_hands", "framing": "cowboy_shot", "angle": "three-quarter_view", "gaze": "looking_at_viewer", "expression": "determined", "lighting": "backlighting"},
    {"pose": "leaning_forward", "arms": "clenched_hands", "framing": "cowboy_shot", "angle": "from_side", "gaze": "looking_at_viewer", "expression": "serious", "lighting": "rim_lighting"},
    {"pose": "leaning_forward", "arms": "", "framing": "full_body", "angle": "from_below", "gaze": "looking_to_the_side", "expression": "confident", "lighting": "cinematic_lighting"},
    {"pose": "fighting_stance", "arms": "outstretched_arms", "framing": "full_body", "angle": "low_angle", "gaze": "looking_ahead", "expression": "determined", "lighting": "cinematic_lighting"},
    {"pose": "fighting_stance", "arms": "", "framing": "cowboy_shot", "angle": "over-the-shoulder_shot", "gaze": "looking_back", "expression": "serious", "lighting": "rim_lighting"},
    {"pose": "dynamic_pose", "arms": "arm_up", "framing": "full_body", "angle": "high_angle", "gaze": "looking_down", "expression": "confident", "lighting": "backlighting"},
    {"pose": "dynamic_pose", "arms": "clenched_hands", "framing": "full_body", "angle": "profile", "gaze": "looking_ahead", "expression": "serious", "lighting": "sunlight"},
    {"pose": "jumping", "arms": "outstretched_arms", "framing": "full_body", "angle": "dutch_angle", "gaze": "looking_to_the_side", "expression": "determined", "lighting": "cinematic_lighting"},
    {"pose": "running", "arms": "arm_up", "framing": "full_body", "angle": "low_angle", "gaze": "looking_ahead", "expression": "serious", "lighting": "rim_lighting"},
    {"pose": "superhero_landing", "arms": "", "framing": "full_body", "angle": "from_side", "gaze": "looking_to_the_side", "expression": "confident", "lighting": "backlighting"},
    {"pose": "crouching", "arms": "", "framing": "full_body", "angle": "profile", "gaze": "looking_ahead", "expression": "serious", "lighting": "sunlight"},
    {"pose": "leaning_forward", "arms": "arm_up", "framing": "cowboy_shot", "angle": "from_below", "gaze": "looking_at_viewer", "expression": "determined", "lighting": "cinematic_lighting"},
    {"pose": "on_one_knee", "arms": "arm_up", "framing": "full_body", "angle": "over-the-shoulder_shot", "gaze": "looking_back", "expression": "serious", "lighting": "rim_lighting"},
    {"pose": "contrapposto", "arms": "hand_on_own_chest", "framing": "full_body", "angle": "high_angle", "gaze": "looking_afar", "expression": "smug", "lighting": "sunlight"},
]


def pick_action_shot(place: str = "") -> dict:
    """One hero photograph. Pose, crop, and camera are chosen together."""
    del place
    picked = _pick_unrepeated(_ACTION_SHOTS, _RECENT_ACTION, 16)
    picked["action"] = ""
    return picked


_RECENT_FIGURE: list[str] = []
_FIGURE_EXPOSURE = ("completely_nude", "topless", "bottomless", "partially_nude")
# Art-nude / pinup. Full figure, no spread, no all-fours, no sex pose.
_FIGURE_SHOTS = [
    {"pose": "standing", "arms": "arms_behind_head", "framing": "full_body", "angle": "from_side", "gaze": "looking_afar", "expression": "serene", "lighting": "soft_lighting"},
    {"pose": "contrapposto", "arms": "hand_on_own_hip", "framing": "full_body", "angle": "three-quarter_view", "gaze": "looking_at_viewer", "expression": "confident", "lighting": "rim_lighting"},
    {"pose": "standing", "arms": "arms_at_sides", "framing": "full_body", "angle": "profile", "gaze": "looking_ahead", "expression": "serene", "lighting": "warm_lighting"},
    {"pose": "sitting", "arms": "hand_on_own_thigh", "framing": "full_body", "angle": "from_side", "gaze": "looking_down", "expression": "pensive", "lighting": "soft_lighting"},
    {"pose": "kneeling", "arms": "hands_on_own_thighs", "framing": "full_body", "angle": "from_above", "gaze": "looking_at_viewer", "expression": "serene", "lighting": "backlighting"},
    {"pose": "contrapposto", "arms": "arm_up", "framing": "full_body", "angle": "dutch_angle", "gaze": "looking_to_the_side", "expression": "confident", "lighting": "cinematic_lighting"},
    {"pose": "standing", "arms": "hand_in_own_hair", "framing": "full_body", "angle": "from_behind", "gaze": "looking_back", "expression": "serene", "lighting": "golden_hour"},
    {"pose": "arched_back", "arms": "arms_behind_head", "framing": "full_body", "angle": "from_below", "gaze": "looking_at_viewer", "expression": "serene", "lighting": "rim_lighting"},
    {"pose": "reclining", "arms": "arms_behind_head", "framing": "full_body", "angle": "from_side", "gaze": "looking_afar", "expression": "pensive", "lighting": "warm_lighting"},
    {"pose": "leaning_forward", "arms": "arms_at_sides", "framing": "full_body", "angle": "from_above", "gaze": "looking_down", "expression": "serene", "lighting": "cinematic_lighting"},
    {"pose": "on_one_knee", "arms": "hand_on_own_knee", "framing": "full_body", "angle": "three-quarter_view", "gaze": "looking_to_the_side", "expression": "confident", "lighting": "backlighting"},
    {"pose": "walking", "arms": "arms_at_sides", "framing": "full_body", "angle": "from_behind", "gaze": "looking_back", "expression": "serene", "lighting": "golden_hour"},
    {"pose": "crouching", "arms": "hands_on_own_knees", "framing": "full_body", "angle": "from_above", "gaze": "looking_down", "expression": "pensive", "lighting": "soft_lighting"},
    {"pose": "sitting", "arms": "arms_behind_back", "framing": "full_body", "angle": "dutch_angle", "gaze": "looking_afar", "expression": "serene", "lighting": "rim_lighting"},
    {"pose": "kneeling", "arms": "arms_behind_head", "framing": "full_body", "angle": "from_below", "gaze": "looking_at_viewer", "expression": "confident", "lighting": "cinematic_lighting"},
    {"pose": "leaning_back", "arms": "hand_in_own_hair", "framing": "full_body", "angle": "from_side", "gaze": "looking_ahead", "expression": "pensive", "lighting": "backlighting"},
    {"pose": "stretching", "arms": "arms_up", "framing": "full_body", "angle": "from_below", "gaze": "looking_afar", "expression": "serene", "lighting": "soft_lighting"},
    {"pose": "standing", "arms": "hand_on_own_chest", "framing": "full_body", "angle": "low_angle", "gaze": "looking_at_viewer", "expression": "confident", "lighting": "rim_lighting"},
    {"pose": "contrapposto", "arms": "arms_behind_head", "framing": "full_body", "angle": "high_angle", "gaze": "looking_down", "expression": "pensive", "lighting": "warm_lighting"},
    {"pose": "walking", "arms": "arm_up", "framing": "full_body", "angle": "over-the-shoulder_shot", "gaze": "looking_back", "expression": "serene", "lighting": "golden_hour"},
    {"pose": "sitting", "arms": "hand_on_own_chin", "framing": "full_body", "angle": "three-quarter_view", "gaze": "looking_at_viewer", "expression": "serene", "lighting": "soft_lighting"},
    {"pose": "kneeling", "arms": "hands_clasped", "framing": "full_body", "angle": "profile", "gaze": "looking_ahead", "expression": "pensive", "lighting": "backlighting"},
    {"pose": "leaning_to_the_side", "arms": "hand_in_own_hair", "framing": "full_body", "angle": "from_side", "gaze": "looking_afar", "expression": "confident", "lighting": "cinematic_lighting"},
    {"pose": "dynamic_pose", "arms": "outstretched_arms", "framing": "full_body", "angle": "low_angle", "gaze": "looking_to_the_side", "expression": "serene", "lighting": "rim_lighting"},
]


def pick_figure_exposure() -> str:
    return random.choice(_FIGURE_EXPOSURE)


def pick_figure_shot(place: str = "") -> dict:
    """Nude or partial figure study. Pose only — the caller adds the exposure tag."""
    del place
    picked = _pick_unrepeated(_FIGURE_SHOTS, _RECENT_FIGURE, 16)
    picked["action"] = ""
    return picked


_DRESS_TYPES = [
    "sundress", "shirt_dress", "slip_dress", "wrap_dress", "sweater_dress", "bodycon_dress",
    "cocktail_dress", "evening_gown", "mini_dress", "maxi_dress", "ball_gown", "qipao",
    "pinafore", "off-shoulder_dress", "halter_dress", "sheath_dress", "tea_dress", "empire_dress",
    "corset_dress", "pleated_dress", "frilled_dress", "strapless_dress", "sleeveless_dress",
    "pencil_dress", "a-line_dress", "turtleneck_dress", "hoodie_dress", "jumper_dress",
    "sailor_dress", "skater_dress", "gown", "china_dress", "long_dress", "short_dress",
]
_DRESS_COLORS = [
    "black", "white", "navy", "blue", "aqua", "green", "teal", "yellow", "pink", "purple",
    "orange", "brown", "grey", "beige", "gold", "silver", "red", "dark_red", "pale_blue",
    "light_purple", "dark_pink", "light_blue", "dark_blue", "light_green", "dark_green",
    "violet", "hot_pink", "cream", "lavender", "maroon", "olive",
]
_DRESS_TEX = [
    "lace", "silk", "satin", "velvet", "chiffon", "linen", "denim", "leather", "knit", "ribbed",
    "embroidered", "sequin", "sheer", "cotton", "wool", "frilled", "pleated", "crochet", "tulle",
    "organza", "suede", "shiny_clothes", "ruffled", "lace-trimmed", "brocade", "mesh", "pointelle",
    "holographic", "iridescent",
]
_RECENT_DRESS_TYPE: list[str] = []
_RECENT_DRESS_COLOR: list[str] = []
_RECENT_DRESS_TEX: list[str] = []
_STRONG_COSTUME_RE = re.compile(
    r"armor|serafuku|maid|plugsuit|uniform|bikini|swimsuit|lingerie|hakama|bodysuit|leotard|knight"
)
_DRESS_TOKEN_RE = re.compile(r"(?:dress|gown|sundress|qipao|pinafore|china_dress)$")


def _dedupe_tags(tags: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for tag in tags:
        key = norm_tag(tag)
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(tag)
    return out


def compose_fashion_dress(avoid_colors=None) -> dict:
    """One uncolored silhouette, one color prefix, one texture."""
    ban: set[str] = set()
    for color in avoid_colors or []:
        raw = norm_tag(color)
        if raw.endswith("_hair"):
            raw = raw[: -len("_hair")]
        if raw:
            ban.add(raw)
    colors = [c for c in _DRESS_COLORS if c not in ban] or ["black", "white"]
    dtype = _fresh_pick(_DRESS_TYPES, _RECENT_DRESS_TYPE, 12)
    color = _fresh_pick(colors, _RECENT_DRESS_COLOR, 10)
    texture = _fresh_pick(_DRESS_TEX, _RECENT_DRESS_TEX, 10)
    colored = dtype if dtype.startswith(color + "_") else f"{color}_{dtype}"
    return {"type": dtype, "color": color, "texture": texture, "tags": [colored, texture]}


def vary_fashion_dress(outfit: str, avoid_colors=None) -> str:
    """Replace a generic dress, or sometimes a thin look, with type + color + texture.

    A strong costume (armor, maid, bikini, uniform) is left alone. An explicit
    dropdown pick must not call this.
    """
    bits = split_tags(outfit)
    if not bits:
        return ", ".join(compose_fashion_dress(avoid_colors)["tags"])
    if any(_STRONG_COSTUME_RE.search(norm_tag(tag)) for tag in bits):
        return outfit or ""
    made = compose_fashion_dress(avoid_colors)["tags"]
    made_keys = {norm_tag(tag) for tag in made}
    dress_at = [i for i, tag in enumerate(bits) if _DRESS_TOKEN_RE.search(norm_tag(tag))]
    if dress_at:
        drop = set(dress_at)
        kept = [tag for i, tag in enumerate(bits) if i not in drop and norm_tag(tag) not in made_keys]
        return ", ".join(_dedupe_tags(made + kept))
    if random.random() >= 0.42:
        return outfit or ""
    kept = [tag for tag in bits if not is_real_garment(tag) and norm_tag(tag) not in made_keys]
    return ", ".join(_dedupe_tags(made + kept))


def apply_outfit_scope(
    outfit: str,
    scope: str,
    mode: str,
    gender: str,
    avoid_colors: set[str] | None = None,
    place: str = "",
) -> str:
    if scope in ("", "any", "(random)"):
        return outfit
    if scope == "nude":
        # Figure study in either mode. No sex act is attached by this scope.
        del mode
        return pick_figure_exposure()
    if scope in ("swimwear", "lingerie", "leisure"):
        return compose_scoped_outfit(scope, mode, gender, avoid_colors, place)
    if scope == "action":
        # Street / sport clothes. A random lingerie roll was relocating the
        # hero shot into a bedroom and then deleting the pose.
        male = str(gender or "").lower() == "male"
        looks = (
            [
                "jacket, pants, boots",
                "t-shirt, jeans, sneakers",
                "hoodie, shorts, sneakers",
                "tank_top, pants, boots",
                "leather_jacket, pants, boots",
                "vest, shirt, pants, gloves",
            ]
            if male
            else [
                "jacket, shorts, boots, fingerless_gloves",
                "leather_jacket, pants, boots",
                "bodysuit, boots, gloves",
                "tank_top, bike_shorts, sneakers",
                "crop_top, leggings, sneakers",
                "hoodie, shorts, sneakers",
                "turtleneck, pants, boots",
                "coat, shirt, pants, boots",
                "vest, shirt, pants, gloves",
                "sleeveless_shirt, shorts, boots",
            ]
        )
        return _fresh_pick(looks, _RECENT_SCOPE_CUT, 8)
    return outfit


def act_block_negatives(tags: list[str]) -> list[str]:
    """Negatives that stop the model inventing unused toys, jeans-on-riding, extra hands."""
    keys = {norm_tag(t) for t in (tags or [])}
    extra: list[str] = []
    riding = bool(keys & {"riding_dildo", "dildo_riding"})
    crotch = riding or bool(
        keys
        & {
            "using_vibrator",
            "fingering",
            "female_masturbation",
            "masturbation",
            "spreading_own_pussy",
            "object_insertion",
        }
    )
    if riding:
        extra += [
            "jeans",
            "pants",
            "shorts",
            "denim",
            "pantyhose",
            "tights",
            "holding_dildo",
            "holding_sex_toy",
        ]
    if crotch:
        extra += ["grabbing_own_breast", "grabbing_own_ass", "hands_on_own_breasts", "self_breast_suck"]
    if not (keys & {"bound_wrists", "bound_arms", "bondage", "restrained"}):
        extra += ["bound_wrists", "bondage"]
    asked_mirror = keep_mirrors() or any(_MIRROR_TAG_RE.match(k) for k in keys)
    if not asked_mirror:
        extra += ["mirror", "looking_at_mirror", "mirror_reflection"]
    if not any(_WATERISH_RE.search(k) or k == "water_reflection" for k in keys):
        extra.append("reflection")
    extra += [
        "overexposed",
        "underexposed",
        "blurry",
        "out of focus",
        "foggy",
        "hazy",
        "soft focus",
    ]
    blob = " ".join(keys)
    if "kitchen" in keys:
        extra += ["bedroom", "bed", "pillow", "on_bed", "bathroom"]
    if re.search(r"underwater|under_water", blob):
        extra += ["bathtub", "bathroom", "bedroom", "on_bed"]
    if "nightclub" in keys:
        extra += ["bedroom", "bed", "kitchen"]
    if "beach" in keys:
        extra += ["bedroom", "bathtub", "kitchen"]
    if "mountain" in keys or "landscape" in keys:
        extra += ["bedroom", "cityscape", "rooftop"]
    if "dungeon" in keys:
        extra += ["mountain", "landscape", "blue_sky", "outdoors", "bedroom", "on_bed", "apron"]
    if "festival" in keys or "fireworks" in keys:
        extra += ["snow", "snowfall", "snowscape", "snowing"]
    if keys & {"simple_background", "grey_background", "gray_background", "studio"}:
        extra += ["bedroom", "shop", "convenience_store", "bed"]
    if "bathhouse" in keys:
        extra += ["bedroom", "bed", "on_bed"]
    return extra


def apply_profile_and_sticky(
    tags: list[str],
    negative: str,
    *,
    profile: str = "illustrious",
    always_include: str = "",
    always_exclude: str = "",
) -> tuple[list[str], str]:
    prof = MODEL_PROFILES.get(profile) or MODEL_PROFILES.get("illustrious") or MODEL_PROFILES["anime_sdxl"]
    include = split_tags((prof.get("include") or "") + "," + (always_include or ""))
    exclude = split_tags((prof.get("exclude") or "") + "," + (always_exclude or ""))
    out = list(tags)
    pony_front = profile == "pony" or any(norm_tag(t).startswith("score_") for t in include)
    have = {norm_tag(x) for x in out}
    for t in include:
        k = norm_tag(t)
        if t and k not in have:
            if pony_front:
                out.insert(0, t)
            else:
                out.append(t)
            have.add(k)
    if exclude:
        drop = {norm_tag(t) for t in exclude}
        out = [t for t in out if norm_tag(t) not in drop]
        neg_bits = [t for t in exclude if t]
        if neg_bits:
            negative = ", ".join([negative] + neg_bits) if negative else ", ".join(neg_bits)
    return finish_tags(out), negative


def profile_choices() -> list[str]:
    return [f"{k}: {v['label']}" for k, v in MODEL_PROFILES.items()]


def parse_profile(label: str) -> str:
    if not label or label in ("(random)", "(none)"):
        return "illustrious"
    key = label.split(":", 1)[0].strip()
    return key if key in MODEL_PROFILES else "illustrious"
