"""Inigo Prompt — keeps the Forge prompt box and adds a scene after BREAK."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import gradio as gr
from fastapi import Request
from fastapi.responses import JSONResponse

from modules import script_callbacks, scripts

EXT_ROOT = Path(__file__).resolve().parent.parent
if str(EXT_ROOT) not in sys.path:
    sys.path.insert(0, str(EXT_ROOT))

from lib.history import ensure as ensure_history  # noqa: E402
from lib.history import load_apply, recent_prompt_texts, save_apply  # noqa: E402
from lib.history import paths as history_paths  # noqa: E402
from lib.history import read_last as read_history  # noqa: E402
from lib.history import record as record_history  # noqa: E402
from lib.prefs import enabled_is_on, load_prefs, save_prefs, stay_is_on  # noqa: E402
from lib.addin import (  # noqa: E402
    append_scene,
    attach_activation_loras,
    reconcile_chunk_with_user,
    restore_saved_loras,
    split_keeping_atoms,
    user_part as _user_part,
)
from lib import ages, regions, together  # noqa: E402
from lib.autogen import LAST_QA, LAST_ROLL, load_characters  # noqa: E402
from lib.batch_prompts import (  # noqa: E402
    align_hr_batch,
    apply_rolls,
    coerce_prompt_strings,
    install_hr_guard,
    pin_iteration_prompt,
    refresh_hr_conds,
    restore_if_collapsed,
    serialize_batch_for_unique_prompts,
    stringify_hr_fields,
    sync_hr_from_rolls,
    drop_networks,
    write_batch_slice,
)
from lib.engine import (  # noqa: E402
    UNDERAGE_RE,
    current_outfit_scope,
    finish_tags,
    has_underage,
    norm_tag,
    set_outfit_scope,
    split_tags,
    strip_sfw,
)
from lib.autogen import (  # noqa: E402
    act_choices,
    action_choices,
    angle_choices,
    arms_choices,
    bdsm_choices,
    build_prompt,
    character_choices,
    cast_character_choices,
    expression_choices,
    fluids_choices,
    framing_choices,
    gaze_choices,
    legs_choices,
    lighting_choices,
    model_profile_choices,
    nsfw_bias_choices,
    nudity_choices,
    outfit_scope_choices,
    outfit_choices,
    story_genre_choices,
    pose_choices,
    position_choices,
    scenario_choices,
    setting_choices,
    toy_choices,
)
from lib.roles import costume_role_choices  # noqa: E402

PROMPTS = {
    "txt2img_prompt": None,
    "txt2img_neg_prompt": None,
    "img2img_prompt": None,
    "img2img_neg_prompt": None,
}

SFW_PART_LABELS = [
    "Quality",
    "Character",
    "Appearance",
    "Outfit",
    "Pose",
    "Action",
    "Setting",
    "Camera",
    "Lighting",
    "Expression",
]
NSFW_PART_LABELS = [
    "NSFW act",
    "Fluids",
    "Toy",
    "BDSM",
    "Nudity",
]
PART_LABELS = SFW_PART_LABELS + NSFW_PART_LABELS
PART_KEYS = {
    "Quality": "quality",
    "Character": "character",
    "Appearance": "appearance",
    "Outfit": "outfit",
    "Pose": "pose",
    "Action": "action",
    "Setting": "setting",
    "Camera": "camera",
    "Lighting": "lighting",
    "Expression": "expression",
    "NSFW act": "nsfw",
    "Fluids": "fluids",
    "Toy": "toy",
    "BDSM": "bdsm",
    "Nudity": "nudity",
}
NSFW_INC_KEYS = ("nsfw", "fluids", "toy", "bdsm", "nudity")

# ui() return order — before_process / process must stay in this order
UI_KEYS = [
    "enabled",
    "stay",
    "subject",
    "mode",
    "character",
    "setting",
    "pose",
    "arms",
    "legs",
    "action",
    "framing",
    "angle",
    "gaze",
    "lighting",
    "expression",
    "outfit",
    "scenario",
    "act",
    "position",
    "fluids",
    "toy",
    "bdsm",
    "nudity",
    "add_in",
    "include_neg",
    "parts",
    "atmosphere",
    "perfect_image",
    "outfit_scope",
    "nsfw_bias",
    "model_profile",
    "always_include",
    "always_exclude",
    "use_default_outfit",
    "story_scenes",
    "story_genre",
    "costume_role",
    "partner",
    "cast",
    "body_proportions",
    "together",
]

LAST = {
    "enabled": True,
    "stay": False,
    "stay_src": "",
    "prompt": "",
    "negative": "",
    "chunk_pos": "",
    "chunk_neg": "",
    "user_pos": "",
    "user_neg": "",
    "tab": "txt2img",
    "seq": 0,
}
try:
    _saved_apply = load_apply()
    if _saved_apply.get("prompt") or _saved_apply.get("chunk_pos"):
        LAST.update(_saved_apply)
except Exception:
    pass
try:
    # Gradio Stay defaults off each launch — don't revive a previous session.
    save_prefs(stay=False)
except Exception:
    pass
try:
    _ENABLED_DEFAULT = bool(load_prefs().get("enabled", True))
except Exception:
    _ENABLED_DEFAULT = True


def _flag(val, default=False) -> bool:
    if val is None:
        return bool(default)
    if isinstance(val, (list, tuple)):
        val = val[0] if val else default
    if isinstance(val, str):
        return val.strip().lower() in ("1", "true", "yes", "on")
    return bool(val)


def _want_stay(cfg: dict) -> bool:
    # Never let a late JS "stay:false" (bad DOM read on Generate) veto a checked box.
    disk = False
    try:
        disk = bool(load_prefs().get("stay"))
    except Exception:
        disk = False
    return stay_is_on(_flag(cfg.get("stay")), _flag(LAST.get("stay")), disk)


def _want_enabled(cfg: dict) -> bool:
    # Unchecked is False and must win over the saved "enabled": true pref.
    # None means Gradio did not send the arg at all.
    if isinstance(cfg, dict) and "enabled" in cfg and cfg.get("enabled") is not None:
        ui = _flag(cfg.get("enabled"), False)
    else:
        ui = None
    last = LAST.get("enabled") if LAST.get("stay_src") in ("js", "ui") else None
    disk = None
    try:
        prefs = load_prefs()
        if prefs and "enabled" in prefs:
            disk = bool(prefs.get("enabled"))
    except Exception:
        disk = None
    return enabled_is_on(ui, last, disk)


def _after_component(component, **kwargs):
    eid = kwargs.get("elem_id") or getattr(component, "elem_id", None)
    if eid in PROMPTS:
        PROMPTS[eid] = component


def _walk_blocks(block):
    if block is None:
        return
    eid = getattr(block, "elem_id", None)
    if eid in PROMPTS:
        PROMPTS[eid] = block
    for ch in getattr(block, "children", None) or []:
        _walk_blocks(ch)
    blocks = getattr(block, "blocks", None)
    if isinstance(blocks, dict):
        for ch in blocks.values():
            _walk_blocks(ch)


def _inc(parts, mode: str = "sfw") -> dict:
    selected = set(parts or [])
    # Gradio may send a single string
    if isinstance(parts, str):
        selected = {parts} if parts else set()
    out = {v: (k in selected) for k, v in PART_KEYS.items()}
    out["negative"] = True
    if mode != "nsfw":
        for k in NSFW_INC_KEYS:
            out[k] = False
    else:
        # CheckboxGroup often still has SFW-only labels (choices never expanded).
        # If no NSFW include was offered, treat them as on.
        nsfw_labels = ("NSFW act", "Fluids", "Toy", "BDSM", "Nudity")
        if not any(k in selected for k in nsfw_labels):
            for k in NSFW_INC_KEYS:
                out[k] = True
    return out


_UNDERAGE_EXACT = {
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
    "parent_and_child",
    "mother_and_child",
    "father_and_child",
}


def _wall_pasted(tags: list[str], mode: str) -> list[str]:
    """Underage block, and the NSFW wall when mode is not nsfw.

    Order of the surviving tags stays. This does not cohere or reorder.
    """
    if not tags:
        return []
    if has_underage(tags):
        print("[inigo] safety: underage-coded tag in pasted text — explicit content stripped")
        tags = [
            t
            for t in tags
            if not UNDERAGE_RE.search(norm_tag(t)) and norm_tag(t) not in _UNDERAGE_EXACT
        ]
        return strip_sfw(tags)
    if mode != "nsfw":
        return strip_sfw(tags)
    return list(tags)


def _verbatim_or_walled(text: str, mode: str, safety: bool) -> str:
    """Leave the string as written unless a safety wall has to remove a tag."""
    raw = (text or "").strip().strip(",")
    if not raw or not safety:
        return raw
    atoms = split_keeping_atoms(raw)
    walled = _wall_pasted(atoms, mode)
    if [norm_tag(t) for t in walled] == [norm_tag(t) for t in atoms]:
        return raw
    return ", ".join(walled)


def _join(user: str, chunk: str, mode: str = "sfw", safety: bool = True, outfit_scope: str = "") -> str:
    # One person: the user's words stay in front, byte for byte, unless a
    # safety wall removes a tag. Two people: append_scene puts their names
    # ahead of that prefix and drops body words the prefix already used.
    # Cohere already ran on the generated scene alone inside build_prompt.
    # Running it again on user+scene was reordering their prefix, dropping
    # their tags, and turning "(Dutch tilt:1.6)" into a dutch_angle rewrite.
    prev_scope = current_outfit_scope()
    if outfit_scope:
        set_outfit_scope(outfit_scope)
    try:
        user_out = _verbatim_or_walled(user, mode, safety)
        chunk_out = _verbatim_or_walled(chunk, mode, safety)
    finally:
        set_outfit_scope(prev_scope)
    # The prefix stays verbatim. Only the generated scene yields.
    chunk_out = reconcile_chunk_with_user(user_out, chunk_out)
    return append_scene(user_out, chunk_out)


def _make(
    cfg: dict,
    current_pos: str = "",
    current_neg: str = "",
    tab: str = "txt2img",
    *,
    frozen_user_pos=None,
    frozen_user_neg=None,
):
    pins: dict = {}
    if cfg.get("pose_only"):
        # Keep the last roll's character, place and outfit when those dropdowns
        # are on (random); otherwise New pose rolled a whole new scene.
        same = LAST_ROLL.get("subject") == (cfg.get("subject") or "female") and LAST_ROLL.get(
            "mode"
        ) == (cfg.get("mode") or "sfw")
        if same:
            if (cfg.get("character") or "(random)") == "(random)" and LAST_ROLL.get("character"):
                cfg["character"] = LAST_ROLL["character"]
            if (cfg.get("setting") or "(random)") == "(random)" and LAST_ROLL.get("place"):
                pins["pin_place"] = LAST_ROLL["place"]
            if (cfg.get("outfit") or "(random)") == "(random)" and LAST_ROLL.get("outfit"):
                pins["pin_outfit"] = LAST_ROLL["outfit"]
        for key in (
            "pose",
            "arms",
            "legs",
            "action",
            "framing",
            "angle",
            "gaze",
            "lighting",
            "expression",
            "act",
            "position",
            "fluids",
        ):
            cfg[key] = "(random)"
    # Revealing scenes are only for characters who are clearly adults (lib/ages.py).
    # Judged on the user's own words, not on the last scene still in the box.
    people = load_characters()
    own = frozen_user_pos if frozen_user_pos is not None else _user_part(
        current_pos or "", LAST.get("prompt") or "", LAST.get("chunk_pos") or "", LAST.get("user_pos") or ""
    )
    cfg = ages.fit(cfg, people, own or "")
    inc = _inc(cfg.get("parts"), cfg.get("mode") or "sfw")
    inc["negative"] = bool(cfg.get("include_neg", True))
    scope = str(cfg.get("outfit_scope") or "any")
    scenario_label = str(cfg.get("scenario") or "(random)")
    # Suggestive with no garment scope is a figure study, including Mode=sfw.
    if scenario_label == "suggestive" and scope not in ("swimwear", "lingerie", "leisure", "action"):
        scope = "nude"
    # Swim/lingerie/action/nude own the whole scene. Leftover Gradio dropdowns
    # (nightclub, sitting, holding_phone, cowboy) froze mediocre recipes,
    # and Story scenes overwrote pose/framing with arcade/gym leftover.
    glam = scope in ("swimwear", "lingerie", "action", "nude") or scenario_label == "suggestive"
    # A couple is two clear adults. Beside anyone else named in the prompt, they are friends.
    company = str(cfg.get("together") or "Friends")
    if together.asked(company) == "couple" and not ages.couple(cfg, people, own or ""):
        company = "Friends"
    roll = lambda who: build_prompt(  # noqa: E731
        subject=cfg.get("subject") or "female",
        mode=cfg.get("mode") or "sfw",
        character_label=who,
        setting_key="(random)" if glam else (cfg.get("setting") or "(random)"),
        pose_label="(random)" if glam else (cfg.get("pose") or "(random)"),
        arms_label="(random)" if glam else (cfg.get("arms") or "(random)"),
        legs_label="(random)" if glam else (cfg.get("legs") or "(random)"),
        action_label="(random)" if glam else (cfg.get("action") or "(random)"),
        framing_label="(random)" if glam else (cfg.get("framing") or "(random)"),
        angle_label="(random)" if glam else (cfg.get("angle") or "(random)"),
        gaze_label="(random)" if glam else (cfg.get("gaze") or "(random)"),
        lighting_label="(random)" if glam else (cfg.get("lighting") or "(random)"),
        outfit_label=cfg.get("outfit") or "(random)",
        scenario_label=cfg.get("scenario") or "(random)",
        act_label=cfg.get("act") or "(random)",
        position_label=cfg.get("position") or "(random)",
        fluids_label=cfg.get("fluids") or "(random)",
        toy_label=cfg.get("toy") or "(none)",
        bdsm_label=cfg.get("bdsm") or "(none)",
        nudity_label=cfg.get("nudity") or "(random)",
        expr_label="(random)" if glam else (cfg.get("expression") or "(random)"),
        include=inc,
        atmosphere=bool(cfg.get("atmosphere", True)),
        perfect_image=bool(cfg.get("perfect_image", True)),
        outfit_scope=scope,
        nsfw_bias=str(cfg.get("nsfw_bias") or "balanced"),
        model_profile=str(cfg.get("model_profile") or "illustrious"),
        always_include=str(cfg.get("always_include") or ""),
        always_exclude=str(cfg.get("always_exclude") or ""),
        use_default_outfit=bool(cfg.get("use_default_outfit", True)),
        story_scenes=False if glam else _flag(cfg.get("story_scenes"), True),
        story_genre=str(cfg.get("story_genre") or "any"),
        costume_role=str(cfg.get("costume_role") or ""),
        partner_label=str(cfg.get("partner") or "(none)"),
        cast_labels=cfg.get("cast") if cfg.get("cast") is not None else [],
        body_proportions=_flag(cfg.get("body_proportions"), True),
        together_label=company,
        **pins,
    )
    chunk_pos, chunk_neg = ages.scene(roll, {**cfg, "outfit_scope": scope}, people, LAST_ROLL, pins, own or "")
    add_in = bool(cfg.get("add_in", True))
    include_neg = bool(cfg.get("include_neg", True))
    if frozen_user_pos is not None:
        user_pos = frozen_user_pos
        user_neg = frozen_user_neg if frozen_user_neg is not None else ""
    else:
        user_pos = _user_part(
            current_pos or "",
            LAST.get("prompt") or "",
            LAST.get("chunk_pos") or "",
            LAST.get("user_pos") or "",
        )
        user_neg = _user_part(
            current_neg or "",
            LAST.get("negative") or "",
            LAST.get("chunk_neg") or "",
            LAST.get("user_neg") or "",
        )
    try:
        user_pos = restore_saved_loras(user_pos or "", recent_prompt_texts())
        user_pos = attach_activation_loras(user_pos)
    except Exception as e:
        print("[Inigo] lora restore:", e)
    if add_in:
        _mode = cfg.get("mode") or "sfw"
        pos = _join(
            user_pos,
            chunk_pos,
            mode=_mode,
            safety=True,
            outfit_scope=scope,
        )
        neg = _join(user_neg, chunk_neg, safety=False) if include_neg else user_neg
    else:
        pos = chunk_pos
        neg = chunk_neg if include_neg else (current_neg or "")
        user_pos, user_neg = "", ""
    LAST.update(
        prompt=pos,
        negative=neg,
        chunk_pos=chunk_pos,
        chunk_neg=chunk_neg if include_neg else "",
        user_pos=user_pos,
        user_neg=user_neg,
        tab=tab,
        seq=int(LAST.get("seq") or 0) + 1,
    )
    try:
        record_history(
            prompt=pos,
            negative=neg,
            mode=str(cfg.get("mode") or "sfw"),
            character=str(cfg.get("character") or ""),
            source="extension",
        )
    except Exception as e:
        print("[Inigo] history record:", e)
    try:
        save_apply(LAST)
    except Exception:
        pass
    return pos, neg


def _cfg_from_args(*args) -> dict:
    cfg = {}
    for i, key in enumerate(UI_KEYS):
        cfg[key] = args[i] if i < len(args) else None
    return cfg


def _dd(choices, value, label, eid, **kwargs):
    kw = dict(choices=choices, value=value, label=label, elem_id=eid, allow_custom_value=True)
    kw.update(kwargs)
    return gr.Dropdown(**kw)


def _refresh_mode(subject, mode):
    nsfw = mode == "nsfw"
    vis = gr.update(visible=nsfw)
    # Never shrink choices — Gradio 4 often cannot add CheckboxGroup options later.
    # NSFW labels stay in the list; SFW mode just unchecks them.
    part_value = list(PART_LABELS) if nsfw else list(SFW_PART_LABELS)
    return (
        gr.update(choices=pose_choices(subject, mode), value="(random)"),
        gr.update(choices=arms_choices(subject, mode), value="(random)"),
        gr.update(choices=legs_choices(subject, mode), value="(random)"),
        gr.update(choices=action_choices(subject, mode), value="(random)"),
        gr.update(choices=expression_choices(mode), value="(random)"),
        gr.update(choices=outfit_choices(subject, mode), value="(random)"),
        vis,  # nsfw_head
        vis,  # nsfw_row1
        vis,  # nsfw_row2
        vis,  # nsfw_row3
        vis,  # nsfw_row4
        gr.update(choices=list(PART_LABELS), value=part_value),
    )


def _refresh_subject(subject, mode):
    return (gr.update(choices=character_choices(subject), value="(random)"),) + _refresh_mode(subject, mode)


def _refresh_scenario(scenario):
    return (
        gr.update(choices=act_choices(scenario), value="(random)"),
        gr.update(choices=position_choices(scenario), value="(random)"),
        gr.update(choices=fluids_choices(scenario), value="(random)"),
    )


def _api_generate(body: dict) -> dict:
    tab = body.get("tab") or "txt2img"
    cfg = {k: body.get(k) for k in UI_KEYS}
    cfg["add_in"] = bool(body.get("add_in", True))
    cfg["include_neg"] = bool(body.get("include_neg", True))
    raw_parts = body.get("parts")
    if not raw_parts:
        cfg["parts"] = list(PART_LABELS) if (cfg.get("mode") or "sfw") == "nsfw" else list(SFW_PART_LABELS)
    else:
        cfg["parts"] = raw_parts
    cfg["pose_only"] = bool(body.get("pose_only"))
    pos, neg = _make(cfg, body.get("current_pos") or "", body.get("current_neg") or "", tab)
    qa = dict(LAST_QA)
    return {
        "prompt": pos,
        "negative": neg,
        "tab": tab,
        "ok": True,
        "len": len(pos or ""),
        "seq": LAST.get("seq") or 0,
        "qa": qa,
    }


def _on_app_started(demo, app):
    try:
        _walk_blocks(demo)
    except Exception as e:
        print("[Inigo] walk blocks:", e)
    print("[Inigo] prompt components:", {k: bool(v) for k, v in PROMPTS.items()})
    try:
        last_path = ensure_history()
        print(f"[Inigo] history → {last_path}")
    except Exception as e:
        print("[Inigo] history ensure:", e)

    _CORS = {
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type",
        "Vary": "Origin",
    }

    def _own_page(origin: str) -> bool:
        """Only pages on this computer may read or add to the prompt history."""
        return bool(re.fullmatch(r"https?://(127\.0\.0\.1|localhost|\[::1\])(:\d+)?", origin.lower()))

    def _cors(req: Request | None = None) -> dict:
        origin = ""
        if req is not None:
            origin = str(req.headers.get("origin") or "")
        if origin and _own_page(origin):
            return {**_CORS, "Access-Control-Allow-Origin": origin}
        return {}

    @app.get("/inigo/last-applied")
    def _last_applied():
        return JSONResponse(LAST)

    @app.options("/inigo/history")
    def _history_opt(req: Request):
        return JSONResponse({}, headers=_cors(req))

    @app.get("/inigo/history")
    def _history_get(req: Request):
        return JSONResponse(
            {"ok": True, **history_paths(), "count": len(read_history()), "prompts": read_history()},
            headers=_cors(req),
        )

    @app.post("/inigo/history")
    async def _history_post(req: Request):
        origin = str(req.headers.get("origin") or "")
        if origin and not _own_page(origin):
            return JSONResponse({"ok": False}, status_code=403)
        try:
            body = await req.json()
        except Exception:
            body = {}
        if not isinstance(body, dict):
            body = {}
        record_history(
            prompt=str(body.get("prompt") or "")[:8000],
            negative=str(body.get("negative") or "")[:4000],
            mode=str(body.get("mode") or "sfw")[:16],
            character=str(body.get("character") or "")[:120],
            source=str(body.get("source") or "web")[:32],
        )
        return JSONResponse({"ok": True, **history_paths()}, headers=_cors(req))

    @app.post("/inigo/prefs")
    async def _prefs(req: Request):
        try:
            body = await req.json()
        except Exception:
            body = {}
        if not isinstance(body, dict):
            body = {}
        if "stay" in body:
            LAST["stay"] = _flag(body.get("stay"))
            LAST["stay_src"] = "js"
        if "enabled" in body:
            LAST["enabled"] = _flag(body.get("enabled"), True)
            LAST["stay_src"] = "js"
        if body.get("tab"):
            LAST["tab"] = str(body.get("tab"))
        try:
            save_prefs(stay=LAST.get("stay"), enabled=LAST.get("enabled"))
        except Exception:
            pass
        print(f"[Inigo] prefs stay={LAST.get('stay')} enabled={LAST.get('enabled')}")
        return JSONResponse({"ok": True, "stay": LAST.get("stay"), "enabled": LAST.get("enabled")})

    @app.get("/inigo/prefs")
    def _prefs_get():
        disk = {}
        try:
            disk = load_prefs()
        except Exception:
            disk = {}
        return JSONResponse(
            {
                "ok": True,
                "stay": bool(LAST.get("stay") if LAST.get("stay_src") == "js" else disk.get("stay", LAST.get("stay"))),
                "enabled": LAST.get("enabled", disk.get("enabled", True)),
            }
        )

    @app.post("/inigo/generate")
    async def _generate(req: Request):
        try:
            body = await req.json()
        except Exception:
            body = {}
        if not isinstance(body, dict):
            body = {}
        try:
            return JSONResponse(_api_generate(body))
        except Exception as e:
            print("[Inigo] generate API error:", e)
            return JSONResponse({"ok": False, "error": str(e), "prompt": "", "negative": ""}, status_code=500)


class Script(scripts.Script):
    sorting_priority = -1000

    def title(self):
        return "Inigo Prompt"

    def show(self, is_img2img):
        return scripts.AlwaysVisible

    def ui(self, is_img2img):
        tab = "img2img" if is_img2img else "txt2img"
        pos_comp = PROMPTS.get(f"{tab}_prompt")
        neg_comp = PROMPTS.get(f"{tab}_neg_prompt")

        # Visual groups are not UI_KEYS order. elem_ids and the return list stay fixed.
        with gr.Accordion("Inigo Prompt", open=True, elem_id=f"inigo_acc_{tab}"):
            with gr.Row():
                character = _dd(character_choices("female"), "(random)", "Character", f"inigo_character_{tab}")
                setting = _dd(setting_choices(), "(random)", "Place", f"inigo_setting_{tab}")
            with gr.Row():
                partner = _dd(
                    cast_character_choices(),
                    "(none)",
                    "Second character",
                    f"inigo_partner_{tab}",
                )
                cast = _dd(
                    cast_character_choices(),
                    [],
                    "Also in the scene",
                    f"inigo_cast_{tab}",
                    multiselect=True,
                )
                together_pick = _dd(
                    together.CHOICES,
                    "Friends",
                    "Together",
                    f"inigo_together_{tab}",
                    allow_custom_value=False,
                    info="In an everyday scene. A couple is two adults, of any pairing.",
                )
            with gr.Row():
                subject = gr.Radio(
                    ["female", "male"],
                    value="female",
                    label="Subject",
                    elem_id=f"inigo_subject_{tab}",
                )
                mode = gr.Radio(
                    ["sfw", "nsfw"],
                    value="sfw",
                    label="Mode",
                    elem_id=f"inigo_mode_{tab}",
                )
            with gr.Row():
                outfit_scope = _dd(
                    outfit_scope_choices(),
                    "any",
                    "Clothes",
                    f"inigo_scope_{tab}",
                )
                costume_role = _dd(
                    costume_role_choices(),
                    "(none)",
                    "Costume role",
                    f"inigo_role_{tab}",
                )
            with gr.Row():
                enabled = gr.Checkbox(
                    value=_ENABLED_DEFAULT,
                    label="Use Inigo",
                    elem_id=f"inigo_enabled_{tab}",
                )
                stay = gr.Checkbox(
                    value=False,
                    label="Keep this scene",
                    elem_id=f"inigo_stay_{tab}",
                )
            with gr.Row():
                btn = gr.Button("Write scene", elem_id=f"inigo_put_{tab}")
                btn_pose = gr.Button("New pose", elem_id=f"inigo_newpose_{tab}")
            gr.HTML(
                value='<p class="inigo-status" id="inigo_status_line_'
                + tab
                + '">Generate rolls a new scene for each image. Write scene fills the box and does not start a job.</p>',
                elem_id=f"inigo_status_{tab}",
            )

            with gr.Accordion("Lock a detail", open=False, elem_id=f"inigo_more_{tab}"):
                gr.HTML(
                    '<p class="inigo-note">Anything other than (random) stays on every roll. (random) picks again.</p>',
                    elem_id=f"inigo_note_lock_{tab}",
                )
                with gr.Row():
                    pose = _dd(pose_choices("female", "sfw"), "(random)", "Pose", f"inigo_pose_{tab}")
                    arms = _dd(arms_choices("female", "sfw"), "(random)", "Arms / hands", f"inigo_arms_{tab}")
                    legs = _dd(legs_choices("female", "sfw"), "(random)", "Legs", f"inigo_legs_{tab}")
                with gr.Row():
                    action = _dd(action_choices("female", "sfw"), "(random)", "Action", f"inigo_action_{tab}")
                    expression = _dd(expression_choices("sfw"), "(random)", "Expression", f"inigo_expr_{tab}")
                with gr.Row():
                    framing = _dd(framing_choices(), "(random)", "Shot", f"inigo_framing_{tab}")
                    angle = _dd(angle_choices(), "(random)", "Angle", f"inigo_angle_{tab}")
                    gaze = _dd(gaze_choices(), "(random)", "Gaze", f"inigo_gaze_{tab}")
                with gr.Row():
                    lighting = _dd(lighting_choices(), "(random)", "Lighting", f"inigo_light_{tab}")
                    outfit = _dd(outfit_choices("female", "sfw"), "(random)", "Specific outfit", f"inigo_outfit_{tab}")

                nsfw_head = gr.Markdown(
                    "**NSFW scene** — who, act, position, extras",
                    visible=False,
                    elem_id=f"inigo_nsfwhead_{tab}",
                )
                with gr.Row(visible=False, elem_id=f"inigo_nsfwrow1_{tab}") as nsfw_row1:
                    scenario = _dd(scenario_choices(), "(random)", "Scenario", f"inigo_scen_{tab}")
                with gr.Row(visible=False, elem_id=f"inigo_nsfwrow2_{tab}") as nsfw_row2:
                    act = _dd(act_choices(), "(random)", "NSFW act", f"inigo_act_{tab}")
                    position = _dd(position_choices(), "(random)", "NSFW position", f"inigo_npos_{tab}")
                with gr.Row(visible=False, elem_id=f"inigo_nsfwrow3_{tab}") as nsfw_row3:
                    fluids = _dd(fluids_choices(), "(random)", "Fluids", f"inigo_fluid_{tab}")
                    toy = _dd(toy_choices(), "(none)", "Toy", f"inigo_toy_{tab}")
                with gr.Row(visible=False, elem_id=f"inigo_nsfwrow4_{tab}") as nsfw_row4:
                    bdsm = _dd(bdsm_choices(), "(none)", "BDSM", f"inigo_bdsm_{tab}")
                    nudity = _dd(nudity_choices(), "(random)", "Nudity", f"inigo_nude_{tab}")

            with gr.Accordion("Scene rules", open=False, elem_id=f"inigo_rules_{tab}"):
                gr.HTML(
                    '<p class="inigo-note">Story scenes run for everyday clothes. A costume role, swimwear, lingerie, action, or nude picks its own scene.</p>',
                    elem_id=f"inigo_note_rules_{tab}",
                )
                story_scenes = gr.Checkbox(
                    value=True,
                    label="Story scenes",
                    info="Place, clothes, pose, and act are chosen as one scene.",
                    elem_id=f"inigo_story_{tab}",
                )
                use_default_outfit = gr.Checkbox(
                    value=True,
                    label="Character's own clothes",
                    info="Ignored when a costume role is set, and for swimwear, lingerie, leisure, and nude.",
                    elem_id=f"inigo_defaultfit_{tab}",
                )
                with gr.Row():
                    atmosphere = gr.Checkbox(
                        value=True,
                        label="Place details",
                        info="Props and light that match the place.",
                        elem_id=f"inigo_atmos_{tab}",
                    )
                    perfect_image = gr.Checkbox(
                        value=True,
                        label="Polish the shot",
                        info="Tightens quality, framing, and light on the generated scene.",
                        elem_id=f"inigo_perfect_{tab}",
                    )
                body_proportions = gr.Checkbox(
                    value=True,
                    label="Body proportions",
                    info="Breast size, build, hips, thighs, and belly from the character.",
                    elem_id=f"inigo_body_{tab}",
                )
                with gr.Row():
                    nsfw_bias = _dd(
                        nsfw_bias_choices(),
                        "balanced",
                        "NSFW tone",
                        f"inigo_bias_{tab}",
                    )
                    model_profile = _dd(
                        model_profile_choices(),
                        "illustrious: Illustrious / NoobAI",
                        "Model",
                        f"inigo_profile_{tab}",
                    )
                    story_genre = _dd(
                        story_genre_choices(),
                        "any",
                        "Story genre",
                        f"inigo_genre_{tab}",
                    )

            with gr.Accordion("Your prompt box", open=False, elem_id=f"inigo_box_{tab}"):
                gr.HTML(
                    '<p class="inigo-note">Keep my prompt leaves your style and LoRAs in place and adds the scene after BREAK. Turn it off only when the box should become the scene alone.</p>',
                    elem_id=f"inigo_note_box_{tab}",
                )
                with gr.Row():
                    add_in = gr.Checkbox(
                        value=True,
                        label="Keep my prompt, add the scene",
                        elem_id=f"inigo_addin_{tab}",
                    )
                    include_neg = gr.Checkbox(
                        value=True,
                        label="Write the negative box",
                        elem_id=f"inigo_incneg_{tab}",
                    )
                with gr.Row():
                    always_include = gr.Textbox(
                        value="",
                        label="Always include",
                        placeholder="extra tags, comma separated",
                        elem_id=f"inigo_always_{tab}",
                        lines=1,
                    )
                    always_exclude = gr.Textbox(
                        value="",
                        label="Always exclude",
                        placeholder="tags to drop, comma separated",
                        elem_id=f"inigo_exclude_{tab}",
                        lines=1,
                    )
                parts = gr.CheckboxGroup(
                    choices=list(PART_LABELS),
                    value=list(SFW_PART_LABELS),
                    label="Parts to write",
                    info="Uncheck a part to leave it out of the generated scene. Your own text is left as it is.",
                    elem_id=f"inigo_parts_{tab}",
                )

        mode_outs = [
            pose,
            arms,
            legs,
            action,
            expression,
            outfit,
            nsfw_head,
            nsfw_row1,
            nsfw_row2,
            nsfw_row3,
            nsfw_row4,
            parts,
        ]
        subject.change(
            fn=_refresh_subject,
            inputs=[subject, mode],
            outputs=[character] + mode_outs,
        )
        mode.change(
            fn=_refresh_mode,
            inputs=[subject, mode],
            outputs=mode_outs,
        )
        scenario.change(fn=_refresh_scenario, inputs=[scenario], outputs=[act, position, fluids])

        def _toggle_on(e):
            on = bool(e)
            LAST["enabled"] = on
            LAST["stay_src"] = "ui"
            try:
                save_prefs(enabled=on)
            except Exception:
                pass
            return gr.update(interactive=on), gr.update(interactive=on)

        enabled.change(fn=_toggle_on, inputs=[enabled], outputs=[btn, btn_pose])

        # Apply / New pose are handled once in javascript (single /inigo/generate).
        # Gradio must not also roll a prompt or the box and the image diverge.
        print(f"[Inigo] {tab} Apply/New pose → JS /inigo/generate (single roll)")
        if pos_comp is None or neg_comp is None:
            print(f"[Inigo] {tab} main prompt comps not captured (JS still writes boxes)")

        return [
            enabled,
            stay,
            subject,
            mode,
            character,
            setting,
            pose,
            arms,
            legs,
            action,
            framing,
            angle,
            gaze,
            lighting,
            expression,
            outfit,
            scenario,
            act,
            position,
            fluids,
            toy,
            bdsm,
            nudity,
            add_in,
            include_neg,
            parts,
            atmosphere,
            perfect_image,
            outfit_scope,
            nsfw_bias,
            model_profile,
            always_include,
            always_exclude,
            use_default_outfit,
            story_scenes,
            story_genre,
            costume_role,
            partner,
            cast,
            body_proportions,
            together_pick,
        ]

    def before_process(self, p, *args):
        if getattr(p, "_inigo_all_prompts", None) and hasattr(p, "batch_index"):
            # ADetailer calls this again on a copy of the picture it has just finished. A new scene here was never drawn, but it went
            # into the recent prompts and the Scene box showed it in place of the real one.
            return
        cfg = _cfg_from_args(*args)
        enabled = _want_enabled(cfg)
        stay = _want_stay(cfg)
        LAST["enabled"] = enabled
        if LAST.get("stay_src") != "js":
            LAST["stay"] = stay
        if not enabled:
            print("[Inigo] before_process skip — disabled")
            return
        if stay:
            print(
                f"[Inigo] before_process skip — Stay on this prompt "
                f"(ui={_flag(cfg.get('stay'))} last={_flag(LAST.get('stay'))})"
            )
            return
        n = max(int(getattr(p, "n_iter", 1) or 1) * int(getattr(p, "batch_size", 1) or 1), 1)
        existing = list(getattr(p, "all_prompts", None) or [])
        if existing:
            n = max(n, len(existing))
        # setup_prompts() clones a string prompt; a list of user text is the add-in base.
        raw_pos = getattr(p, "prompt", "")
        if isinstance(raw_pos, list):
            raw_pos = raw_pos[0] if raw_pos else ""
        raw_neg = getattr(p, "negative_prompt", "")
        if isinstance(raw_neg, list):
            raw_neg = raw_neg[0] if raw_neg else ""
        base_pos = raw_pos or (existing[0] if existing else "")
        base_neg = raw_neg or ""
        tab = "img2img" if getattr(p, "init_images", None) else "txt2img"
        # Resolve the user prefix once. Re-deriving inside the loop lets LAST.chunk
        # drift so image 2+ of a batch glue the leftover scene back on.
        user_pos = _user_part(
            base_pos,
            LAST.get("prompt") or "",
            LAST.get("chunk_pos") or "",
            LAST.get("user_pos") or "",
        )
        user_neg = _user_part(
            base_neg,
            LAST.get("negative") or "",
            LAST.get("chunk_neg") or "",
            LAST.get("user_neg") or "",
        )
        try:
            user_pos = restore_saved_loras(user_pos or "", recent_prompt_texts())
            user_pos = attach_activation_loras(user_pos)
        except Exception as e:
            print("[Inigo] lora restore:", e)
        all_p, all_n = [], []
        first_chunk_pos = first_chunk_neg = ""
        for i in range(n):
            pos, neg = _make(
                cfg,
                base_pos,
                base_neg,
                tab,
                frozen_user_pos=user_pos,
                frozen_user_neg=user_neg,
            )
            all_p.append(pos)
            all_n.append(neg)
            if i == 0:
                first_chunk_pos = LAST.get("chunk_pos") or ""
                first_chunk_neg = LAST.get("chunk_neg") or ""
        apply_rolls(p, all_p, all_n)
        if serialize_batch_for_unique_prompts(p):
            print(
                f"[Inigo] batch_size {getattr(p, '_inigo_orig_batch_size', '?')} "
                f"→ n_iter={p.n_iter} × batch_size=1 (Hires cannot clone image-1 onto image-2)"
            )
        # Box / /inigo/last-applied show image #1 (matches p.main_prompt after setup).
        LAST.update(
            prompt=all_p[0],
            negative=all_n[0],
            chunk_pos=first_chunk_pos,
            chunk_neg=first_chunk_neg,
            user_pos=user_pos,
            user_neg=user_neg,
            batch=n,
            unique=len(set(all_p)),
        )
        try:
            save_apply(LAST)
        except Exception:
            pass
        print(
            f"[Inigo] before_process set {n} unique prompt(s) "
            f"({len(all_p[0])} chars first) seq={LAST.get('seq')}"
        )

    def _align_unique(self, p, batch_number=0):
        """Once rolls exist, keep Hires on this image even if Gradio args glitch."""
        if not getattr(p, "_inigo_all_prompts", None):
            return False
        coerce_prompt_strings(p)
        stringify_hr_fields(p)
        restore_if_collapsed(p)
        pin_iteration_prompt(p, batch_number)
        sync_hr_from_rolls(p)
        write_batch_slice(
            p,
            getattr(p, "prompts", None),
            batch_number,
        )
        align_hr_batch(p, batch_number)
        install_hr_guard(p)
        return True

    def process(self, p, *args):
        # Runs after setup_prompts(), before comments.py. prompt/hr_prompt must be strings.
        coerce_prompt_strings(p)
        stringify_hr_fields(p)
        if not getattr(p, "_inigo_all_prompts", None):
            return
        if restore_if_collapsed(p):
            n = len(getattr(p, "all_prompts", None) or [])
            print(f"[Inigo] process restored {n} unique prompts (setup_prompts had collapsed them)")
        coerce_prompt_strings(p)
        stringify_hr_fields(p)
        sync_hr_from_rolls(p)
        install_hr_guard(p)

    def before_process_batch(self, p, *args, **kwargs):
        n = kwargs.get("batch_number", 0)
        if not self._align_unique(p, n):
            return
        prompts = kwargs.get("prompts") or getattr(p, "prompts", None)
        write_batch_slice(p, prompts, n)
        print(f"[Inigo] batch {n} prompt pinned ({len(str(getattr(p, 'prompt', '') or ''))} chars)")

    def process_batch(self, p, *args, **kwargs):
        n = kwargs.get("batch_number", 0)
        self._align_unique(p, n)
        prompts = kwargs.get("prompts") or getattr(p, "prompts", None)
        write_batch_slice(p, prompts, n)
        drop_networks(p)
        try:
            if self._everyday(*args):
                regions.prepare(p)
        except Exception as exc:
            print(f"[Inigo] own parts not ready yet: {exc!r}")

    def process_before_every_sampling(self, p, *args, **kwargs):
        self._own_parts(p, *args)
        if not getattr(p, "_inigo_all_prompts", None):
            return
        n = getattr(p, "iteration", 0) or 0
        try:
            self._align_unique(p, n)
            if getattr(p, "is_hr_pass", False):
                refresh_hr_conds(p)
                print(f"[Inigo] hires sampling roll {n}")
        except Exception as exc:
            print(f"[Inigo] process_before_every_sampling failed: {exc!r}")

    @staticmethod
    def _everyday(*args) -> bool:
        cfg = _cfg_from_args(*args)
        return bool(_want_enabled(cfg)) and (cfg.get("mode") or "sfw") == "sfw"

    def _own_parts(self, p, *args):
        """Two or more named people in an everyday scene each get their own part of the picture (lib/regions.py)."""
        try:
            if not self._everyday(*args):
                return
            people = regions.apply(p)
            if people:
                print(f"[Inigo] {people} people, each in their own part of the picture")
        except Exception as exc:
            print(f"[Inigo] own parts skipped: {exc!r}")

    def before_hr(self, p, *args):
        if not getattr(p, "_inigo_all_prompts", None):
            return
        try:
            n = getattr(p, "iteration", 0) or 0
            self._align_unique(p, n)
            refresh_hr_conds(p)
            print(
                f"[Inigo] before_hr aligned Hires to roll {n} "
                f"({len(str(getattr(p, 'prompt', '') or ''))} chars)"
            )
        except Exception as exc:
            print(f"[Inigo] before_hr failed: {exc!r}")


script_callbacks.on_after_component(_after_component)
script_callbacks.on_app_started(_on_app_started)
