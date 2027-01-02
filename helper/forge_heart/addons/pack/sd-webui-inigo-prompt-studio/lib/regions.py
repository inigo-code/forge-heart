"""Each person in their own part of the picture, so nobody wears someone else's clothes.
The model reads the whole prompt for the whole picture, and two people who look alike swapped tops and skirts however the prompt
was written. Here every part of the picture also reads a prompt with only its own person in it, and listens mostly to that one.
Everyday scenes only, for two to four known characters named in the prompt. Anything it doesn't know is left as it was."""
from __future__ import annotations

import json
import math
import re
from functools import lru_cache
from pathlib import Path

from . import finish, together
from .engine import load_rules

WHOLE = 0.25  # how much every part still hears of the whole scene, so that it stays one picture
SOFT = 0.06  # how softly one part runs into the next, as a share of the picture's width


@lru_cache(maxsize=1)
def _names() -> frozenset[str]:
    data = json.loads((Path(__file__).resolve().parent.parent / "data" / "characters.json").read_text("utf-8"))
    return frozenset(_plain(c["id"]) for people in data.values() if isinstance(people, list) for c in people if not str(c["id"]).startswith("original"))


@lru_cache(maxsize=1)
def _explicit() -> re.Pattern:
    return re.compile(load_rules()["sfwExplicit"]["__re"])


def _plain(tag) -> str:
    return re.sub(r"\s+", "_", str(tag or "").replace("\\", "").strip().lower())


def split(prompt: str) -> list[str]:
    """One prompt for each person: the scene with only them in it. Empty when there aren't two to four of them."""
    if "[" in prompt or "BREAK" in prompt:  # the person is steering the prompt themselves
        return []
    # A LoRA is already at work in the model by now. Its name is not a word about anyone.
    tags = [t.strip() for t in re.sub(r"<[^<>]*>", ",", prompt).split(",") if t.strip()]
    at = [i for i, t in enumerate(tags) if _plain(t) in _names()]
    if any(_explicit().search(_plain(t)) for t in tags):
        return []
    if not 2 <= len(at) <= 4 or len({_plain(tags[i]) for i in at}) != len(at):
        return []
    table = together.TABLE

    def theirs(tag: str) -> bool:
        k = _plain(tag)
        return k.startswith("(") or finish.worn(k) or bool(re.search(f"{table['colour']}|{table['build']}|{table['body']}|{table['gear']}|^mature_(fe)?male$|_(hair|eyes|eyebrow|earrings)$", k))

    end = at[-1] + 1
    while end < len(tags) and theirs(tags[end]):
        end += 1
    edges = [*at, end]
    return [", ".join([*tags[: at[0]], *tags[a:b], *tags[end:]]) for a, b in zip(edges, edges[1:])]


def _masks(people: int, high: int, wide: int, like):
    """A strip for each person, from left to right, that fades into the next. Together they are always one."""
    import torch

    x = (torch.arange(wide, device=like.device, dtype=torch.float32) + 0.5) / wide
    edge = [torch.sigmoid((x - i / people) / (SOFT / 4)) for i in range(1, people)]
    left, right = [torch.ones_like(x), *edge], [*edge, torch.zeros_like(x)]
    return [(a - b).clamp(0, 1).repeat(high, 1).reshape(1, -1, 1).to(like) for a, b in zip(left, right)]


def patch(unet, parts):
    """parts: what each person's prompt says to the model, one row each."""
    import torch

    def longer(c, n):
        return c if c.shape[1] == n else c.repeat(1, n // c.shape[1], 1)

    def ask(q, context, value, options):
        marks = options["cond_or_uncond"]
        each, n = q.shape[0] // len(marks), math.lcm(context.shape[1], parts.shape[1])
        asked, heard = [], []
        for i, mark in enumerate(marks):
            mine = q[i * each : (i + 1) * each]
            asked.append(mine)
            heard.append(longer(context[i * each : (i + 1) * each], n))
            if mark == 0:  # the prompt, not the box of things to keep out
                for part in parts:
                    asked.append(mine)
                    heard.append(longer(part[None].to(context), n).expand(each, -1, -1))
        heard = torch.cat(heard)
        return torch.cat(asked), heard, heard

    def answer(out, options):
        marks, people = options["cond_or_uncond"], len(parts)
        each = out.shape[0] // sum(1 + people * (mark == 0) for mark in marks)
        h, w = options["original_shape"][-2:]
        scale = max(1, round(math.sqrt(h * w / out.shape[1])))
        high, wide = math.ceil(h / scale), math.ceil(w / scale)
        fits = high * wide == out.shape[1]
        masks = _masks(people, high, wide, out) if fits else []
        result, i = [], 0
        for mark in marks:
            whole = out[i : i + each]
            i += each
            if mark == 0:
                if fits:
                    whole = WHOLE * whole + (1 - WHOLE) * sum(m * out[i + k * each : i + (k + 1) * each] for k, m in enumerate(masks))
                i += people * each
            result.append(whole)
        return torch.cat(result)

    unet = unet.clone()
    unet.set_model_attn2_patch(ask)
    unet.set_model_attn2_output_patch(answer)
    return unet


_said = [None, None]  # the last picture's, so that the same people aren't read twice


def _fits(p) -> bool:
    model = p.sd_model
    known = getattr(model, "is_sdxl", False) or getattr(model, "is_sd1", False)
    return bool(known) and not getattr(p, "_ad_inner", False) and getattr(p, "image_mask", None) is None


def _read(p, prompts) -> list[str]:
    """Have the model read each person's prompt. Returns the prompts, empty when nobody gets a part."""
    prompts = [str(x) for x in prompts or []]
    texts = split(prompts[0]) if prompts and len(set(prompts)) == 1 else []
    kept = getattr(p, "_inigo_parts", None)
    if not texts or (kept and kept[0] == texts):
        return texts
    from modules import devices, prompt_parser
    import torch

    def read(_model, people, *_):
        with torch.inference_mode(), devices.autocast():
            said = p.sd_model.get_learned_conditioning(people)
        # Never kept on the card: what stays there after a picture is missing for the next one.
        return (said["crossattn"] if isinstance(said, dict) else said).cpu()

    people = prompt_parser.SdConditioning(texts, width=p.width, height=p.height)
    p._inigo_parts = (texts, p.get_conds_with_caching(read, people, p.steps, [_said], p.extra_network_data))
    return texts


def prepare(p) -> None:
    """Called before every batch, while the part of the model that reads is about to be used anyway. Reading later pushes the part that
    draws off a small card and back, and how much of it fits then decides the picture: the same seed gave another one each time."""
    if _fits(p):
        _read(p, getattr(p, "prompts", None))


def apply(p) -> int:
    """Called before every sampling. Returns how many people were given their own part."""
    if not _fits(p):
        return 0
    large = bool(getattr(p, "is_hr_pass", False))
    texts = _read(p, (getattr(p, "hr_prompts", None) if large else None) or getattr(p, "prompts", None))
    if texts:
        p.sd_model.forge_objects.unet = patch(p.sd_model.forge_objects.unet, p._inigo_parts[1])
    return len(texts)
