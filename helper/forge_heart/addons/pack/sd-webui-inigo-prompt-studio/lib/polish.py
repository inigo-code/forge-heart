"""Web-app atmosphere + Perfect Image, ported for the Forge extension.

Mirrors prompt-builder.js enrichAtmosphereDetails + runPerfectImageGuarantee
on a flat tag list (the extension has no section bags).
"""
from __future__ import annotations

import re
from typing import Any

from .engine import current_outfit_scope, finish_tags, norm_tag, uniq

ATMOS_SETTING = {
    "indoor": [
        "shadow",
    ],
    "bedroom": [
        "pillow",
        "blanket",
        "bed_sheet",
        "nightstand",
        "window",
        "curtains",
        "cushion",
        "intimate",
        "shadow",
    ],
    "outdoor": [
        "wind",
        "clouds",
    ],
    "street": [
        "city_lights",
        "streetlight",
        "sign",
        "power_lines",
        "puddle",
        "wet_ground",
        "empty_street",
        "brick_wall",
    ],
    "nature": [
        "tree",
        "grass",
        "moss",
        "petals",
        "fallen_leaves",
        "rock",
        "rocks",
    ],
    "water_outdoor": ["waves", "splash", "water_drop", "reflection", "caustics"],
    "water_still": ["water_drop", "reflection", "caustics", "ripples"],
    "bath": ["steam", "wet", "water_drop", "droplets", "condensation", "reflection"],
    "rain": ["raindrops", "puddle", "wet_ground", "wet", "droplets", "reflection"],
    "night_indoor": ["dimly_lit", "shadow", "moody_atmosphere", "intimate"],
    "night_outdoor": ["dimly_lit", "shadow", "long_shadow", "city_lights"],
    "day_indoor": ["window", "shadow", "sunbeam"],
    "day_outdoor": ["sunbeam", "shadow", "clear_sky"],
    "evening": ["long_shadow", "cinematic"],
    "general": [
        "cinematic",
        "shadow",
    ],
}
ATMOS_LIGHT = {
    "indoor": [
        "cinematic_lighting",
        "soft_lighting",
        "window_light",
        "warm_lighting",
        "dimly_lit",
        "rim_lighting",
        "backlighting",
    ],
    "outdoor_day": [
        "sunlight",
        "dappled_sunlight",
        "natural_lighting",
        "cinematic_lighting",
        "backlighting",
        "god_rays",
    ],
    "outdoor_night": [
        "cinematic_lighting",
        "moonlight",
        "backlighting",
        "neon_lights",
        "street_lights",
        "dimly_lit",
        "cool_lighting",
    ],
    "rain": ["overcast", "dimly_lit", "cool_lighting", "soft_lighting", "cinematic_lighting"],
    "water_outdoor": ["caustics", "sunlight", "backlighting", "soft_lighting"],
    "bath": ["soft_lighting", "dimly_lit", "warm_lighting", "steam", "cinematic_lighting"],
    "evening": [
        "cinematic_lighting",
        "golden_hour",
        "warm_lighting",
        "rim_lighting",
        "backlighting",
    ],
    "general": ["cinematic_lighting", "soft_lighting", "rim_lighting"],
}
INDOOR_FORBIDDEN_ATMOS_RE = re.compile(
    r"^(rocks?|boulder|cliff|hill|valley|stream|moss|grass|sand|dune|tree|trees|fallen_leaves|snowflake|"
    r"icicle|mist|fog|hazy|petals|falling_petals|cherry_blossoms|autumn_leaves|waves|foam|"
    r"splash|water_drop|droplets|puddle|wet_ground|empty_street|streetlight|billboard|"
    r"traffic_light|power_lines|highway|crosswalk|vending_machine|graffiti|scenery|nature|"
    r"landscape|horizon|fireflies|city_lights|neon_glow|path|skyscraper|paint_splatter|"
    r"magic_circle|cables|holographic|crystal)$"
)
BRIGHT_SHAFT_LIGHT_RE = re.compile(r"^(god_rays|crepuscular_rays|bright_sunlight|dappled_sunlight)$")
PRIMARY_BODY = {
    "standing",
    "sitting",
    "lying",
    "on_back",
    "on_stomach",
    "on_side",
    "kneeling",
    "all_fours",
    "squatting",
    "crouching",
    "reclining",
    "seiza",
    "wariza",
    "against_wall",
    # A specific pose is already a body. Do not glue a second "standing" on it.
    "fighting_stance",
    "dynamic_pose",
    "contrapposto",
    "superhero_landing",
    "on_one_knee",
    "walking",
    "running",
    "jumping",
    "arched_back",
    "floating",
    "leaning_forward",
    "leaning_back",
    "leaning_to_the_side",
    "stretching",
    "twisted_torso",
    "standing_on_one_leg",
}
QUALITY_BASE = ["masterpiece", "best quality", "amazing quality", "newest", "absurdres"]

_ATMO_ROLL = 0


def _stable_hash(s: str) -> int:
    h = 2166136261
    for ch in s or "":
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def _stable_pick(pool: list[str], n: int, seed: str) -> list[str]:
    if not pool or n <= 0:
        return []
    arr = list(pool)
    h = _stable_hash(seed)
    for i in range(len(arr) - 1, 0, -1):
        h = (h * 1664525 + 1013904223) & 0xFFFFFFFF
        j = h % (i + 1)
        arr[i], arr[j] = arr[j], arr[i]
    return arr[: min(n, len(arr))]


def scene_prop_pack(blob: str) -> list[str]:
    """Place-specific props so a forest is not always a tree and a rock."""
    packs: list[str] = []

    def add(rx: str, items: list[str]) -> None:
        if not re.search(rx, blob):
            return
        for tag in items:
            if tag not in packs:
                packs.append(tag)

    add(r"ruins|colosseum|pillar", ["pillar", "rubble", "vines"])
    add(r"dungeon|crypt|catacomb|ossuary", ["torch", "chains", "stone_wall"])
    if re.search(r"\boutdoors\b", blob) and not re.search(r"\bindoors\b", blob):
        add(r"castle|keep|battlement", ["banner", "stone_wall", "flag"])
    else:
        add(r"castle|throne|keep|battlement|great_hall|armory", ["banner", "chandelier", "carpet"])
    add(r"\bcave\b", ["stalactite", "crystals", "bones"])
    add(r"tavern|saloon|fireplace", ["fireplace", "mug", "barrel"])
    add(r"forest|grove|bamboo|treehouse|jungle", ["ferns", "moss", "stream"])
    add(r"meadow|wheat|wildflower|blossom|cherry_blossoms", ["flower", "grass", "petals"])
    add(r"graveyard|tombstone", ["tombstone", "dead_tree", "crow"])
    add(r"snow|glacier|winter", ["pine_tree", "snowflake", "frost"])
    add(r"waterfall|cascade", ["mist", "moss", "stream"])
    add(r"volcano|lava", ["lava", "ash", "ember"])
    add(r"ship|harbor|\bdeck\b|\bsail\b", ["sail", "rope", "seagull"])
    add(r"temple|shrine|altar|torii", ["statue", "stone_lantern", "incense"])
    add(r"market|stall|village", ["stall", "lantern", "crate"])
    add(r"campfire|bonfire|\btent\b|\bcamp\b", ["tent", "campfire", "log"])
    add(r"desert|oasis|pyramid|sphinx", ["sand", "dune", "palm_tree"])
    add(r"swamp|moor", ["dead_tree", "reed", "lily_pad"])
    add(r"canyon|cliff|mountain|fjord", ["cliff", "rock", "valley"])
    add(r"spaceship|space_station|cockpit|hangar", ["hologram", "control_panel", "window"])
    add(r"cityscape|neon|alley|cyber|highway", ["sign", "graffiti", "puddle"])
    add(r"office|meeting_room|elevator", ["window", "desk", "chair"])
    add(r"church|chapel|cathedral", ["pew", "stained_glass", "altar"])
    add(r"ritual|magic_circle", ["magic_circle", "stone", "smoke"])
    add(r"tavern|(?:^|[^a-z_])bar\b|diner|cafe", ["bottle", "glass", "stool"])
    if re.search(r"night|midnight|moonlight", blob) and re.search(r"outdoors", blob):
        wet_night = re.search(r"beach|ocean|pool|lake|lagoon|sandbar|sea|shore", blob)
        cold_night = re.search(r"snow|winter|glacier|blizzard|frost", blob)
        urban_night = re.search(r"city|cityscape|highway|street|alley|rooftop|shopping_mall|\btown\b|overpass", blob)
        night_bits = ["starry_sky"] if (wet_night or cold_night or urban_night) else ["fireflies", "starry_sky"]
        if not re.search(r"moonlight|full_moon", blob):
            night_bits.append("full_moon")
        for tag in night_bits:
            if tag not in packs:
                packs.append(tag)
    return packs


def enrich_atmosphere(tags: list[str], *, character: str = "", mode: str = "sfw", place: str = "") -> tuple[list[str], list[str]]:
    """Add lean place-matched props/lights. Returns (tags, added)."""
    out = list(tags or [])
    blob = " ".join(norm_tag(t) for t in out)
    indoor = bool(
        re.search(
            r"indoors|bedroom|hotel|bathroom|classroom|kitchen|library|office|living_room|"
            r"locker_room|cafe|on_bed|hospital|laboratory|dungeon|onsen|bathhouse",
            blob,
        )
    )
    outdoor = bool(
        re.search(
            r"outdoors|beach|forest|street|city|park|mountain|rooftop|garden|alley|pier|"
            r"meadow|field|desert|harbor|crosswalk|scenery",
            blob,
        )
    ) and not indoor
    night = bool(re.search(r"night|midnight|dusk|evening|twilight|neon_lights|moonlight|full_moon|dimly_lit", blob))
    day = bool(re.search(r"\bday\b|morning|afternoon|sunrise|daylight|sunny|sunlight|blue_sky", blob)) and not night
    rain = bool(re.search(r"rain|storm|drizzle|wet_ground|puddle", blob))
    bath = bool(re.search(r"bath|shower|onsen|bathtub|bathroom|bathhouse", blob))
    water = bool(re.search(r"beach|ocean|pool|lake|river|underwater|waterfall|shore|seaside", blob))
    bedroom = bool(re.search(r"bedroom|hotel_room|on_bed|bed_sheet|pillow", blob))
    street = (not indoor) and bool(re.search(r"street|city|cityscape|alley|crosswalk|rooftop", blob))
    nature = (not indoor) and bool(re.search(r"forest|mountain|meadow|field|park|garden|tree|bamboo", blob))
    has_window = bool(re.search(r"\bwindow\b|curtains|window_light", blob))

    set_pool: list[str] = []
    light_pool: list[str] = []

    def push(dst: list[str], items: list[str] | None):
        for t in items or []:
            if t and t not in dst:
                dst.append(t)

    if indoor:
        push(set_pool, ATMOS_SETTING["indoor"])
        push(light_pool, ATMOS_LIGHT["indoor"])
        if bedroom:
            push(set_pool, ATMOS_SETTING["bedroom"])
        if bath:
            push(set_pool, ATMOS_SETTING["bath"])
            push(light_pool, ATMOS_LIGHT["bath"])
        if night:
            push(set_pool, ATMOS_SETTING["night_indoor"])
        if day:
            push(set_pool, ATMOS_SETTING["day_indoor"])
            if has_window:
                push(light_pool, ["god_rays", "sunlight", "window_light"])
    elif outdoor:
        push(set_pool, ATMOS_SETTING["outdoor"])
        push(set_pool, ATMOS_SETTING["general"])
        push(light_pool, ATMOS_LIGHT["general"])
        push(light_pool, ATMOS_LIGHT["outdoor_night" if night else "outdoor_day"])
        if street:
            push(set_pool, ATMOS_SETTING["street"])
        if nature:
            push(set_pool, ATMOS_SETTING["nature"])
        open_sea = bool(re.search(r"beach|ocean|\bsea\b|seaside|shore|riverbank|\briver\b", blob))
        still_water = bool(re.search(r"pool|swimming_pool|\blake\b", blob)) and not open_sea
        if open_sea:
            push(set_pool, ATMOS_SETTING["water_outdoor"])
            push(light_pool, ["sunlight", "caustics"])
        if still_water:
            push(set_pool, ATMOS_SETTING["water_still"])
            push(light_pool, ["caustics"])
        if rain:
            push(set_pool, ATMOS_SETTING["rain"])
            push(light_pool, ATMOS_LIGHT["rain"])
        if night:
            push(set_pool, ATMOS_SETTING["night_outdoor"])
        if day:
            push(set_pool, ATMOS_SETTING["day_outdoor"])
        if re.search(r"evening|golden_hour|dusk|sunset", blob):
            push(set_pool, ATMOS_SETTING["evening"])
            push(light_pool, ATMOS_LIGHT["evening"])
    else:
        push(set_pool, ATMOS_SETTING["general"])
        push(light_pool, ATMOS_LIGHT["general"])

    # A place that already names a light does not need a second shadow grade.
    has_keyed_light = bool(
        re.search(
            r"warm_lighting|soft_lighting|cinematic_lighting|dramatic_lighting|rim_lighting|"
            r"backlighting|sunlight|moonlight|candlelight|\btorch\b|window_light|golden_hour|"
            r"daylight|dappled_sunlight|neon_lights|firelight|spotlight|god_rays|natural_lighting|dimly_lit",
            blob,
        )
    )
    # A shrine maiden's clothes or a series called Castlevania say nothing about where the scene is.
    # A city seen from a window puts no street signs in the room.
    here = [norm_tag(t) for t in place.split(",")]
    if {"indoors", "window"} <= set(here):
        here = [t for t in here if t != "cityscape"]
    specific = scene_prop_pack(" ".join(here) if place else blob)
    if specific:
        set_pool = list(specific)
        if outdoor and "wind" not in set_pool:
            set_pool.append("wind")
        if indoor and not has_keyed_light and "shadow" not in set_pool:
            set_pool.append("shadow")

    have = {norm_tag(t) for t in out}
    plain = bool(
        re.search(
            r"simple_background|\bstudio\b|white_background|black_background|grey_background|gray_background",
            blob,
        )
    )
    set_cand = [
        t
        for t in set_pool
        if norm_tag(t) not in have
        and not (indoor and INDOOR_FORBIDDEN_ATMOS_RE.search(norm_tag(t)))
        and not (indoor and night and BRIGHT_SHAFT_LIGHT_RE.search(norm_tag(t)))
        and not (
            plain
            and re.match(
                r"^(detailed_background|beautiful_detailed_background|scenery|layered_depth|"
                r"tree|trees|grass|meadow|flower_field|atmospheric|moonlight|wind|rain|clouds)$",
                norm_tag(t),
            )
        )
        and not (
            bath
            and re.match(r"^(curtains|curtain|pillow|blanket|nightstand|plant|wooden_floor|clutter|cozy|lived-in)$", norm_tag(t))
        )
        and not (
            re.search(r"library|office|gym|onsen|bathhouse|throne|church|laboratory|arcade|nightclub", blob)
            and re.match(r"^(plant|wooden_floor|clutter|cozy|lived-in|curtains)$", norm_tag(t))
        )
        and not re.match(
            r"^(lamp|bedside_lamp|oil_lamp|desk_lamp|table_lamp|floor_lamp|candles|candle|candlelight)$",
            norm_tag(t),
        )
        and not (
            re.search(r"\bagainst_wall\b", blob)
            and re.match(r"^(pillow|blanket|bed_sheet|nightstand|cushion)$", norm_tag(t))
        )
        and not (
            re.search(r"riding_dildo|fingering|masturb|object_insertion|using_vibrator", blob)
            and re.match(r"^(nightstand|statue)$", norm_tag(t))
        )
        and not (has_keyed_light and norm_tag(t) == "shadow")
    ]
    light_cand = [
        t
        for t in light_pool
        if norm_tag(t) not in have
        and not (indoor and night and BRIGHT_SHAFT_LIGHT_RE.search(norm_tag(t)))
        and not (indoor and not has_window and BRIGHT_SHAFT_LIGHT_RE.search(norm_tag(t)))
        and not (indoor and re.match(r"^(neon_lights|street_lights|city_lights)$", norm_tag(t)))
    ]

    existing_lights = sum(
        1
        for k in have
        if not re.search(r"sunglasses|sun_hat|sunburst|eyeshadow", k)
        and re.search(r"light|sun|moon|glow|rays|neon|candle|caustics|backlight|rim_", k)
    )
    existing_atmos = sum(
        1 for k in have if re.search(r"atmospheric|bokeh|depth_of_field|wind|scenery|detailed_background|mist|fog", k)
    )
    rich = indoor or outdoor or bedroom or street or nature or water or bath
    glam = current_outfit_scope() in ("swimwear", "lingerie")
    n_set = 4 if glam and rich else (1 if not rich else (1 if existing_atmos >= 3 else 2))
    # Per-roll nonce: same place + character must NOT repeat identical
    # props/lights every generation (background variety).
    global _ATMO_ROLL
    _ATMO_ROLL += 1
    seed = f"{blob}|{character}|{mode}|{_ATMO_ROLL}"
    add_set = _stable_pick(set_cand, n_set, seed + "|set")
    light_prefer = [
        "sunlight",
        "golden_hour",
        "moonlight",
        "warm_lighting",
        "soft_lighting",
        "window_light",
        "natural_lighting",
        "caustics",
    ]
    if existing_lights:
        add_light = []
    else:
        pick = next((t for t in light_prefer if t in light_cand), None)
        if pick is None:
            pick = next(
                (
                    t
                    for t in light_cand
                    if not re.search(r"cinematic|backlighting|dimly_lit|rim_", norm_tag(t))
                ),
                None,
            )
        add_light = [pick] if pick else []

    # Do not inject blur/DoF/bokeh — they wash character shots.
    if re.search(r"\bagainst_wall\b", blob):
        set_cand = [
            t
            for t in set_cand
            if not re.match(r"^(pillow|blanket|bed_sheet|nightstand|cushion)$", norm_tag(t))
        ]
        add_set = [
            t
            for t in add_set
            if not re.match(r"^(pillow|blanket|bed_sheet|nightstand|cushion)$", norm_tag(t))
        ]
    if re.search(r"riding_dildo|fingering|masturb|object_insertion|using_vibrator", blob):
        set_cand = [t for t in set_cand if not re.match(r"^(nightstand|statue)$", norm_tag(t))]
        add_set = [t for t in add_set if not re.match(r"^(nightstand|statue)$", norm_tag(t))]
    if (
        "blurry_background" in have
        or "bokeh" in have
        or "blurry_background" in add_set
    ):
        add_set = [
            t
            for t in add_set
            if not re.match(r"^(detailed_background|beautiful_detailed_background)$", norm_tag(t))
        ]

    added = [t for t in add_set + add_light if norm_tag(t) not in have]
    out.extend(added)
    return finish_tags(out), added


def perfect_image(tags: list[str], *, mode: str = "sfw", subject: str = "female", quality_on: bool = True) -> tuple[list[str], dict[str, Any]]:
    """Polish a flat prompt. Returns (tags, qa)."""
    out = list(tags or [])
    qa: dict[str, Any] = {"enabled": True, "score": 100, "grade": "A", "fixes": []}

    def have():
        return {norm_tag(t) for t in out}

    def has(pat) -> bool:
        if isinstance(pat, str):
            return norm_tag(pat) in have()
        return any(pat.search(norm_tag(t)) for t in out)

    def push_front(t: str, reason: str):
        if not t or norm_tag(t) in have():
            return
        out.insert(0, t)
        qa["fixes"].append(reason)

    def push_end(t: str, reason: str):
        if not t or norm_tag(t) in have():
            return
        out.append(t)
        qa["fixes"].append(reason)

    def drop(pred, reason: str):
        before = len(out)
        kept = [t for t in out if not pred(norm_tag(t))]
        if len(kept) < before:
            out[:] = kept
            qa["fixes"].append(reason)
            qa["score"] -= min(8, before - len(kept))

    if quality_on:
        # Illustrious: quality last so 1girl/character/clothes keep CLIP-L attention.
        for q in QUALITY_BASE:
            if not has(q):
                push_end(q, f"quality:+{q}")
        if not has(re.compile(r"very aesthetic|amazing quality|great composition")):
            push_end("very aesthetic", "beauty:+very aesthetic")
        qn = 0
        nxt = []
        for t in out:
            k = norm_tag(t)
            if re.search(
                r"masterpiece|best quality|highres|absurdres|incredible|newest|very aesthetic|amazing quality|8k|4k",
                k,
            ):
                qn += 1
                if qn > 5:
                    continue
            nxt.append(t)
        out[:] = nxt

    blob = " ".join(norm_tag(t) for t in out)
    if not re.search(r"1girl|1boy|2girls|2boys|solo|no_humans", blob):
        bits = ["solo", "1boy"] if subject == "male" else ["solo", "1girl"]
        for b in reversed(bits):
            push_front(b, f"composition:+{b}")

    if mode != "nsfw" and not any(norm_tag(t) in PRIMARY_BODY or re.match(r"^sitting_|^lying_", norm_tag(t)) for t in out):
        push_end("standing", "pose:+standing")

    if not re.search(r"light|sun|moon|glow|neon|candle|rim|backlit|cinematic|studio|volumetric|god_ray|caustic", blob):
        nightish = bool(re.search(r"night|midnight|dusk|neon|moonlight", blob))
        outdoorish = bool(re.search(r"outdoors|beach|forest|street|park|rooftop|meadow|ocean", blob))
        indoorish = bool(re.search(r"indoors|bedroom|hotel|classroom|library|office|onsen", blob))
        light = "cinematic_lighting"
        if outdoorish and not nightish:
            light = "sunlight"
        elif indoorish and mode == "nsfw":
            light = "soft_lighting"
        push_end(light, f"lighting:+{light}")

    if not re.search(r"looking_|gaze|eye_contact", blob) and not re.search(r"from_behind|facing_away|closed_eyes", blob):
        if re.search(r"portrait|close-up|upper_body|cowboy_shot|medium_shot", blob) or mode == "nsfw":
            push_end("looking_at_viewer", "gaze:+looking_at_viewer")

    # stretching / a one-leg pose is already the body. against_wall still keeps standing.
    # Do not drop a requested standing just because fighting_stance is also present.
    posed = {
        "stretching",
        "twisted_torso",
        "standing_on_one_leg",
        "on_back",
        "lying",
        "on_stomach",
        "on_side",
        "reclining",
        "all_fours",
        "kneeling",
        "crouching",
        "sitting",
        "seiza",
        "wariza",
        "squatting",
    }
    if any(norm_tag(t) in posed or re.match(r"^sitting_|^lying_", norm_tag(t)) for t in out) and any(
        norm_tag(t) == "standing" for t in out
    ):
        drop(lambda k: k == "standing", "pose: kept the other posture — removed standing")

    indoorish = bool(
        re.search(r"indoors|bedroom|bathroom|classroom|library|office|kitchen|hotel|onsen|cafe", blob)
    )
    if indoorish:
        drop(
            lambda k: bool(re.match(r"^(outdoors|beach|ocean|forest|mountain|rooftop|snowfall|blizzard)$", k)),
            "setting: indoor — dropped outdoor",
        )
        drop(lambda k: bool(re.match(r"^(heavy_rain|rain|rainy|drizzle|storm)$", k)), "setting: indoor — dropped rain")

    if mode != "nsfw":
        # Nude scope is a figure study: keep the exposure set, still drop sex.
        figure = current_outfit_scope() == "nude"
        _figure_keep = {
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
        drop(
            lambda k, _keep=_figure_keep, _figure=figure: bool(
                (not (_figure and k in _keep))
                and re.search(
                    r"nude|naked|nipple|pussy|penis|vaginal|fellatio|cum|ahegao|masturbat|dildo|topless|bottomless",
                    k,
                )
            ),
            "SFW: purged residual explicit",
        )

    drop(
        lambda k: bool(
            re.match(
                r"^(cotton|polyester|fabric|masterwork|hd|8k|4k|ultra_detailed|refined_details|high_resolution)$",
                k,
            )
        ),
        "quality: dropped dilution filler",
    )

    if not re.search(r"portrait|close-up|upper_body|cowboy_shot|medium_shot|full_body|wide_shot", " ".join(norm_tag(t) for t in out)):
        push_end("cowboy_shot", "shot:+cowboy_shot")
    wide_re = r"wide_shot|very_wide|extreme_wide"
    if re.search(wide_re, " ".join(norm_tag(t) for t in out)):
        drop(
            lambda k: bool(
                re.match(
                    r"^(wide_shot|very_wide_shot|extreme_wide_shot)$",
                    k,
                )
            ),
            "shot: dropped distant wide framing",
        )
        if not re.search(r"cowboy_shot|medium_shot|upper_body|portrait|full_body", " ".join(norm_tag(t) for t in out)):
            push_end("cowboy_shot", "shot:+cowboy_shot")

    blob2 = " ".join(norm_tag(t) for t in out)
    if not re.search(r"sharp_focus|hard_focus|crisp", blob2):
        push_end("sharp_focus", "beauty:+sharp_focus")

    light_re = re.compile(
        r"^(sunlight|dappled_sunlight|moonlight|backlighting|rim_lighting|cinematic_lighting|"
        r"soft_lighting|volumetric_lighting|god_rays|neon_lights|dimly_lit|warm_lighting|"
        r"cool_lighting|studio_lighting|natural_lighting|window_light|caustics|daylight|golden_hour)$"
    )
    ln = 0
    capped = []
    for t in out:
        if light_re.search(norm_tag(t)):
            ln += 1
            if ln > 4:
                continue
        capped.append(t)
    if ln > 4:
        qa["fixes"].append("light: capped at 4")
    out[:] = capped

    outdoorish = bool(re.search(r"outdoors|beach|forest|street|park|rooftop|meadow|ocean", " ".join(norm_tag(t) for t in out)))
    nightish = bool(re.search(r"night|midnight|dusk|neon|moonlight", " ".join(norm_tag(t) for t in out)))
    if outdoorish and not nightish and not has(re.compile(r"sunlight|dappled_sunlight|god_rays|daylight")):
        push_end("sunlight", "light:+sunlight (outdoor day)")
    if outdoorish and nightish and not has(re.compile(r"cinematic_lighting|moonlight|neon_lights|backlighting")):
        push_end("cinematic_lighting", "light:+cinematic (outdoor night)")

    fixes = qa["fixes"]
    qa["score"] = max(60, min(100, 100 - max(0, 8 - len(fixes)) if not fixes else 100 - min(12, len(fixes))))
    if qa["score"] >= 94:
        qa["grade"] = "A+"
    elif qa["score"] >= 88:
        qa["grade"] = "A"
    elif qa["score"] >= 80:
        qa["grade"] = "B"
    else:
        qa["grade"] = "C"
    return finish_tags(out), qa
