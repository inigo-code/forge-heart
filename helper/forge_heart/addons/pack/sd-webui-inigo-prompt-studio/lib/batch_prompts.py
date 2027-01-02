"""Keep one unique Inigo prompt per Forge image.

Forge `setup_prompts()` clones a *string* `p.prompt` across the batch:

    all_prompts = batch_size * n_iter * [p.prompt]

Putting a list on `p.prompt` stops that clone, but it also poisons Hires,
comments.py, ADetailer, LoRA parse, and CLIP — batch_size>1 then melts.

Keep `p.prompt` a string (image #1). Store unique rolls on `all_prompts`
and `_inigo_all_prompts`, then restore after setup_prompts() clones them.
"""
from __future__ import annotations

import re


def prompts_collapsed(current, stored) -> bool:
    """True when Forge (or another script) cloned one prompt over unique rolls."""
    stored = list(stored or [])
    if len(stored) <= 1:
        return False
    if len(set(stored)) <= 1:
        return False
    current = list(current or [])
    if len(current) != len(stored):
        return True
    return len(set(current)) <= 1


def _as_prompt_text(val) -> str:
    if val is None:
        return ""
    if isinstance(val, list):
        return str(val[0]) if val else ""
    return str(val)


def coerce_prompt_strings(p) -> None:
    """p.prompt / p.negative_prompt must stay strings. Lists melt the image."""
    if isinstance(getattr(p, "prompt", None), list):
        lst = list(p.prompt)
        if not getattr(p, "_inigo_all_prompts", None) and lst:
            p._inigo_all_prompts = lst
        p.prompt = _as_prompt_text(lst)
    if isinstance(getattr(p, "negative_prompt", None), list):
        lst = list(p.negative_prompt)
        if not getattr(p, "_inigo_all_negatives", None) and lst:
            p._inigo_all_negatives = lst
        p.negative_prompt = _as_prompt_text(lst)


def serialize_batch_for_unique_prompts(p) -> bool:
    """Run batch_size>1 as n_iter of 1.

    Forge copies p.prompt (image 1) into hr_prompt when Hires is empty, then
    clones it across the batch. Image 2+ get a 2x upscale of a *different*
    scene — that's the orange/glasses melt. Partner scenes (1girl+1boy, two
    different sex acts) melt; solo-to-solo at denoise 0.35 still looks like
    the same character. One image per iteration avoids the clone.
    """
    bs = max(int(getattr(p, "batch_size", 1) or 1), 1)
    n_iter = max(int(getattr(p, "n_iter", 1) or 1), 1)
    if bs <= 1:
        return False
    p._inigo_orig_batch_size = bs
    p._inigo_orig_n_iter = n_iter
    p.batch_size = 1
    p.n_iter = bs * n_iter
    return True


def apply_rolls(p, all_p, all_n) -> None:
    """Write unique rolls onto all_prompts. p.prompt stays a string (first roll)."""
    all_p = list(all_p or [])
    all_n = list(all_n or [""] * len(all_p))
    if len(all_n) < len(all_p):
        all_n = all_n + [all_n[-1] if all_n else ""] * (len(all_p) - len(all_n))
    p._inigo_all_prompts = list(all_p)
    p._inigo_all_negatives = list(all_n)
    p.all_prompts = list(all_p)
    p.all_negative_prompts = list(all_n)
    p.prompt = all_p[0] if all_p else ""
    p.negative_prompt = all_n[0] if all_n else ""
    # Leave Hires boxes empty when the user left them empty.
    # Forge then reuses each first-pass prompt. Do NOT copy user+Inigo into hr_prompt
    # (that fills the Hires textbox and PNG "Hires prompt").
    hr = getattr(p, "hr_prompt", None)
    hr_n = getattr(p, "hr_negative_prompt", None)
    p._inigo_hr_was_empty = _is_empty_prompt(hr)
    p._inigo_hr_neg_was_empty = _is_empty_prompt(hr_n)
    if p._inigo_hr_was_empty:
        p.hr_prompt = ""
    elif isinstance(hr, list):
        p.hr_prompt = str(hr[0]) if hr else ""
    if p._inigo_hr_neg_was_empty:
        p.hr_negative_prompt = ""
    elif isinstance(hr_n, list):
        p.hr_negative_prompt = str(hr_n[0]) if hr_n else ""
    stringify_hr_fields(p)
    install_hr_guard(p)


def _bust_hr_cache(p) -> None:
    """Forge keeps Hires conds on a *class* cache. Image 2 then reuses image 1."""
    empty = [None, None, None]
    p.cached_hr_c = list(empty)
    p.cached_hr_uc = list(empty)
    try:
        from modules.processing import StableDiffusionProcessingTxt2Img as Txt

        Txt.cached_hr_c = [None, None, None]
        Txt.cached_hr_uc = [None, None, None]
        p.cached_hr_c = Txt.cached_hr_c
        p.cached_hr_uc = Txt.cached_hr_uc
    except Exception:
        pass


def install_hr_guard(p) -> None:
    """Wrap calculate_hr_conds so Hires always encodes THIS image's first-pass roll.

    Forge calls calculate_hr_conds *before* script before_hr, from setup_conds
    and again from sample_hr_pass. Empty Hires copies p.prompt (image 1). Partner
    image 2 then 2x-upscales a different sex scene — orange/glasses melt.
    """
    if getattr(p, "_inigo_hr_guard", False):
        return
    orig = getattr(p, "calculate_hr_conds", None)
    if not callable(orig):
        return

    def guarded_calculate_hr_conds(*_a, **_k):
        stored = list(getattr(p, "_inigo_all_prompts", None) or [])
        stored_n = list(getattr(p, "_inigo_all_negatives", None) or [])
        if stored:
            n = int(getattr(p, "iteration", 0) or 0)
            pin_iteration_prompt(p, n)
            bs = max(int(getattr(p, "batch_size", 1) or 1), 1)
            sl = stored[n * bs : (n + 1) * bs]
            if sl:
                p.hr_prompts = list(sl)
                if getattr(p, "_inigo_hr_was_empty", True):
                    p.all_hr_prompts = list(stored)
            nsl = stored_n[n * bs : (n + 1) * bs] if stored_n else []
            if nsl:
                p.hr_negative_prompts = list(nsl)
                if getattr(p, "_inigo_hr_was_empty", True):
                    p.all_hr_negative_prompts = list(stored_n)
            p.hr_c = None
            p.hr_uc = None
            _bust_hr_cache(p)
        return orig()

    p.calculate_hr_conds = guarded_calculate_hr_conds
    p._inigo_hr_guard = True


def pin_iteration_prompt(p, batch_number=None) -> str:
    """Point p.prompt at THIS image's unique roll.

    Forge's empty-Hires path does `hr_prompt = p.prompt`. p.prompt used to
    stay roll 0 for every n_iter, so image 2's Hires was image 1's first
    pass. Partner sex + a foreign Hires prompt is the orange/glasses melt;
    solo hides it because both rolls are the same girl.
    """
    stored = list(getattr(p, "_inigo_all_prompts", None) or getattr(p, "all_prompts", None) or [])
    stored_n = list(getattr(p, "_inigo_all_negatives", None) or getattr(p, "all_negative_prompts", None) or [])
    if not stored:
        return _as_prompt_text(getattr(p, "prompt", ""))
    bs = max(int(getattr(p, "batch_size", 1) or 1), 1)
    n = int(batch_number if batch_number is not None else (getattr(p, "iteration", 0) or 0))
    idx = max(n, 0) * bs
    if idx >= len(stored):
        idx = 0
    p.prompt = stored[idx]
    if stored_n:
        p.negative_prompt = stored_n[idx] if idx < len(stored_n) else stored_n[0]
    coerce_prompt_strings(p)
    return p.prompt


def restore_if_collapsed(p) -> bool:
    """Put unique rolls back after setup_prompts() if they were cloned."""
    stored = getattr(p, "_inigo_all_prompts", None)
    stored_n = getattr(p, "_inigo_all_negatives", None)
    if not stored:
        return False
    if not prompts_collapsed(getattr(p, "all_prompts", None), stored):
        return False
    styled_p, styled_n = _apply_styles(p, stored, stored_n or [""] * len(stored))
    p.all_prompts = styled_p
    p.all_negative_prompts = styled_n
    p.prompt = styled_p[0] if styled_p else ""
    p.negative_prompt = styled_n[0] if styled_n else ""
    coerce_prompt_strings(p)
    stringify_hr_fields(p)
    sync_hr_from_rolls(p)
    return True


def _is_empty_prompt(val) -> bool:
    if val is None or val == "":
        return True
    if isinstance(val, list):
        return not any(str(x).strip() for x in val)
    return False


def stringify_hr_fields(p) -> None:
    """comments.py does re.sub() on hr_prompt — never leave a list there.

    If the user left Hires empty, put it back to "" after setup_prompts()
    copies p.prompt into it, so the Hires textbox / PNG field stay blank.
    """
    hr = getattr(p, "hr_prompt", None)
    if isinstance(hr, list):
        p.all_hr_prompts = [str(x) for x in hr]
        p.hr_prompt = "" if getattr(p, "_inigo_hr_was_empty", False) else (str(hr[0]) if hr else "")
    elif getattr(p, "_inigo_hr_was_empty", False):
        p.hr_prompt = ""
    hr_n = getattr(p, "hr_negative_prompt", None)
    if isinstance(hr_n, list):
        p.all_hr_negative_prompts = [str(x) for x in hr_n]
        p.hr_negative_prompt = (
            "" if getattr(p, "_inigo_hr_neg_was_empty", False) else (str(hr_n[0]) if hr_n else "")
        )
    elif getattr(p, "_inigo_hr_neg_was_empty", False):
        p.hr_negative_prompt = ""


def _hr_is_cloned(p, all_p) -> bool:
    """True when Hires still has image-1's prompt on every slot."""
    hr_all = list(getattr(p, "all_hr_prompts", None) or [])
    if not all_p or len(all_p) <= 1:
        return False
    if len(set(all_p)) <= 1:
        return False
    if not hr_all:
        return True
    if len(hr_all) != len(all_p):
        return True
    if len(set(hr_all)) <= 1:
        return True
    return False


def sync_hr_from_rolls(p) -> None:
    """Hires must use each image's own first-pass roll, not image 1's prompt.

    Source of truth is `_inigo_all_prompts` (the unique rolls), not the live
    `all_prompts` list which setup_prompts() may have cloned back to image 1.
    """
    stored = getattr(p, "_inigo_all_prompts", None)
    stored_n = getattr(p, "_inigo_all_negatives", None)
    all_p = list(stored or getattr(p, "all_prompts", None) or [])
    all_n = list(stored_n or getattr(p, "all_negative_prompts", None) or [""] * len(all_p))
    empty = bool(getattr(p, "_inigo_hr_was_empty", False)) or _is_empty_prompt(getattr(p, "hr_prompt", None))
    cloned = _hr_is_cloned(p, all_p)
    if not empty and not cloned:
        return
    if not getattr(p, "enable_hr", False) and getattr(p, "all_hr_prompts", None) is None:
        p.hr_prompt = ""
        if getattr(p, "_inigo_hr_neg_was_empty", False):
            p.hr_negative_prompt = ""
        return
    if not all_p:
        return
    p.all_hr_prompts = list(all_p)
    p.all_hr_negative_prompts = list(all_n)
    p.hr_prompt = ""
    if getattr(p, "_inigo_hr_neg_was_empty", True) or empty:
        p.hr_negative_prompt = ""


def align_hr_batch(p, batch_number: int = 0) -> None:
    """Point this iteration's hr_prompts at the unique rolls (pre-Hires)."""
    pin_iteration_prompt(p, batch_number)
    sync_hr_from_rolls(p)
    rolls = list(getattr(p, "_inigo_all_prompts", None) or getattr(p, "all_prompts", None) or [])
    empty = bool(getattr(p, "_inigo_hr_was_empty", False)) or _is_empty_prompt(getattr(p, "hr_prompt", None))
    cloned = _hr_is_cloned(p, rolls)
    if empty or cloned:
        stored = rolls or list(getattr(p, "all_hr_prompts", None) or [])
        if stored:
            p.all_hr_prompts = list(stored)
    else:
        stored = list(getattr(p, "all_hr_prompts", None) or rolls)
    if not stored:
        return
    bs = max(int(getattr(p, "batch_size", 1) or 1), 1)
    n = int(batch_number) if batch_number is not None else int(getattr(p, "iteration", 0) or 0)
    start = n * bs
    sl = stored[start : start + bs]
    if sl:
        p.hr_prompts = sl
    stored_n = list(
        getattr(p, "_inigo_all_negatives", None)
        or getattr(p, "all_hr_negative_prompts", None)
        or getattr(p, "all_negative_prompts", None)
        or []
    )
    if empty or cloned:
        if stored_n:
            p.all_hr_negative_prompts = list(stored_n)
    if stored_n:
        nsl = stored_n[start : start + bs]
        if nsl:
            p.hr_negative_prompts = nsl


def refresh_hr_conds(p) -> None:
    """Re-parse LoRAs and rebuild Hires conds after aligning prompts."""
    align_hr_batch(p, getattr(p, "iteration", 0) or 0)
    hr_prompts = getattr(p, "hr_prompts", None)
    if not hr_prompts:
        return
    try:
        from modules import extra_networks

        parsed, extra = extra_networks.parse_prompts(list(hr_prompts))
        p.hr_prompts = parsed
        p.hr_extra_network_data = extra
    except Exception:
        pass
    p.hr_c = None
    p.hr_uc = None
    _bust_hr_cache(p)
    calc = getattr(p, "calculate_hr_conds", None)
    if callable(calc):
        calc()


def write_batch_slice(p, prompts, batch_number: int) -> None:
    """Copy this iteration's unique prompts into the live batch list."""
    all_p = getattr(p, "_inigo_all_prompts", None) or getattr(p, "all_prompts", None)
    if not prompts or not all_p:
        return
    start = int(batch_number if batch_number is not None else 0) * len(prompts)
    for i, _ in enumerate(prompts):
        idx = start + i
        if idx < len(all_p):
            prompts[i] = all_p[idx]
    p.prompts = prompts
    negs = getattr(p, "negative_prompts", None)
    all_n = getattr(p, "_inigo_all_negatives", None) or getattr(p, "all_negative_prompts", None)
    if negs is None or not all_n:
        return
    for i, _ in enumerate(negs):
        idx = start + i
        if idx < len(all_n):
            negs[i] = all_n[idx]
    p.negative_prompts = negs


def drop_networks(p) -> None:
    """Take <lora:name:1> out of what the model is about to read, as Forge does. Writing the batch again had put it back, so the LoRA
    worked and its name was read as words as well. What is saved with the picture comes from all_prompts and keeps it."""
    prompts = getattr(p, "prompts", None)
    for i, text in enumerate(prompts or []):
        prompts[i] = re.sub(r"<\w+:[^>]+>", "", str(text))


def _apply_styles(p, prompts, negatives):
    styles = getattr(p, "styles", None) or []
    try:
        from modules import shared

        apply_pos = getattr(shared.prompt_styles, "apply_styles_to_prompt", None)
        apply_neg = getattr(shared.prompt_styles, "apply_negative_styles_to_prompt", None)
        if apply_pos:
            prompts = [apply_pos(x, styles) for x in prompts]
        if apply_neg:
            negatives = [apply_neg(x, styles) for x in negatives]
    except Exception:
        pass
    return list(prompts), list(negatives)
