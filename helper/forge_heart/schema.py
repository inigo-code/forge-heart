"""Turns the desktop page's own description of itself into control lists for the phone."""
from __future__ import annotations

import asyncio
import re

from .forge import Forge

FIELDS = {"slider", "checkbox", "dropdown", "textbox", "number", "radio", "checkboxgroup", "colorpicker", "rangeslider"}
SECRET = re.compile(r"api_?key|password|secret|_token$", re.I)
CORE = {
    "txt2img": ["prompt", "negative_prompt", "styles", "n_iter", "batch_size", "cfg_scale", "distilled_cfg_scale", "height", "width",
                "enable_hr", "denoising_strength", "hr_scale", "hr_upscaler", "hr_second_pass_steps", "hr_resize_x", "hr_resize_y",
                "hr_checkpoint_name", "hr_additional_modules", "hr_sampler_name", "hr_scheduler", "hr_prompt", "hr_negative_prompt",
                "hr_cfg", "hr_distilled_cfg", "override_settings"],
}

TITLES = {"controlnet": "ControlNet", "adetailer": "ADetailer", "sd upscale": "SD Upscale", "x/y/z plot": "X/Y/Z plot"}
# Desktop control -> API name. Server folders (batch) are left out: the phone sends its own pictures.
IMG2IMG = {k: k for k in ("styles", "mask_blur", "inpainting_fill", "batch_size", "cfg_scale", "distilled_cfg_scale", "denoising_strength",
                          "height", "width", "resize_mode", "inpaint_full_res", "inpaint_full_res_padding", "override_settings")}
IMG2IMG |= {"prompt": "prompt", "neg_prompt": "negative_prompt", "batch_count": "n_iter", "mask_mode": "inpainting_mask_invert",
            "scale": "scale_by"}


def clean(text) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", str(text or ""))).strip()


class Page:
    def __init__(self, config: dict, info: list):
        self.by = {c["id"]: c for c in config["components"]}
        self.deps = config["dependencies"]
        self.parent: dict[int, int | None] = {}
        stack = [(config["layout"], None)]
        while stack:
            node, parent = stack.pop()
            if "id" in node:
                self.parent[node["id"]] = parent
            for child in node.get("children") or []:
                stack.append((child, node.get("id")))
        self.info = info
        self.cells: dict[tuple[str, str], list[int]] = {}  # (tab, script) -> its controls on the page, in argument order
        self.elem = {c["props"].get("elem_id"): c["id"] for c in config["components"] if c["props"].get("elem_id")}

    def trail(self, cid: int) -> list[str]:
        out, i = [], self.parent.get(cid)
        while i is not None:
            c = self.by.get(i)
            if c and c["type"] in ("tabitem", "accordion") and c["props"].get("label"):
                out.append(clean(c["props"]["label"]))
            i = self.parent.get(i)
        return out[::-1]

    def around(self, cells: list[int]) -> int | None:
        """The smallest box that holds all of these controls."""
        lines = []
        for cid in cells:
            line, i = [], self.parent.get(cid)
            while i is not None:
                line.append(i)
                i = self.parent.get(i)
            lines.append(line)
        return next((b for b in lines[0] if all(b in line for line in lines[1:])), None) if lines else None

    def shown(self, cid: int, within: int | None = None) -> bool:
        """Whether the page shows it. A script that isn't picked is hidden as a whole, so for those look no further than its own box."""
        i = cid
        while i is not None and i != within:
            c = self.by.get(i)
            if c and c["props"].get("visible") is False:
                return False
            i = self.parent.get(i)
        return True

    def field(self, c: dict, within: int | None = None) -> dict:
        p = c["props"]
        f = {"type": c["type"], "label": clean(p.get("label")), "value": p.get("value")}
        for a, b in (("minimum", "min"), ("maximum", "max"), ("step", "step"), ("info", "info"), ("placeholder", "placeholder")):
            if p.get(a) not in (None, ""):
                f[b] = clean(p[a]) if isinstance(p[a], str) else p[a]
        if p.get("choices"):
            f["choices"] = [[clean(x[0]), x[1]] if isinstance(x, (list, tuple)) else [clean(x), x] for x in p["choices"]]
        if p.get("multiselect"):
            f["multi"] = True
        if p.get("allow_custom_value"):
            f["custom"] = True
        if (p.get("lines") or 1) > 1:
            f["lines"] = p["lines"]
        if c["type"] in ("dropdown", "radio") and p.get("type") == "index":
            f["index"] = True  # Forge wants the place in the list, not the words
        if not self.shown(c["id"], within):
            f["hidden"] = True
        return f

    def generate_inputs(self, tab: str) -> list[dict]:
        gen = self.elem[f"{tab}_generate"]
        deps = [d for d in self.deps if any(t[0] == gen for t in d["targets"])]
        return [self.by[i] for i in max(deps, key=lambda d: len(d["inputs"]))["inputs"]]

    def tab(self, tab: str) -> dict:
        inputs = self.generate_inputs(tab)
        at = next(i for i, c in enumerate(inputs) if c["props"].get("elem_id") == "script_list" or c["props"].get("label") == "Script")
        core = {name: self.field(c) for name, c in zip(CORE.get(tab, []), inputs[1:at])}
        if tab == "img2img":
            for c in inputs[1:at]:
                eid = (c["props"].get("elem_id") or "").removeprefix("img2img_")
                if c["type"] in FIELDS and IMG2IMG.get(eid):
                    core[IMG2IMG[eid]] = self.field(c)
        rest = inputs[at + 1:]
        labels = [c["props"].get("label") or "" for c in rest]
        taken = [False] * len(rest)
        scripts = []
        for s in self.info:
            if s["is_img2img"] != (tab == "img2img"):
                continue
            want = [a["label"] for a in s["args"]]
            n = len(want)
            # Controls with no names at all (ControlNet's units) can't be told apart, so they never match by label.
            start = next((i for i in range(len(rest) - n + 1) if labels[i:i + n] == want and not any(taken[i:i + n])), None) if any(want) else None
            args = []
            if start is not None:
                self.cells[tab, s["name"]] = [c["id"] for c in rest[start:start + n]]
            box = self.around(self.cells[tab, s["name"]]) if start is not None and not s["is_alwayson"] else None
            for k, a in enumerate(s["args"]):
                if start is None:
                    f = {"type": "unknown", "label": clean(a["label"]), "value": a["value"]}
                else:
                    c = rest[start + k]
                    taken[start + k] = True
                    f = self.field(c, box)
                    f["group"] = [t for t in self.trail(c["id"])[2:]]
                    f["value"] = a["value"]
                    if self.refreshes(tab, s["name"], k):
                        f["refresh"] = True
                args.append(f)
            title = next((f["group"][0] for f in args if f.get("group")), None) or TITLES.get(s["name"]) or s["name"].capitalize()
            scripts.append({"name": s["name"], "title": title.removesuffix(" Integrated"), "always": s["is_alwayson"], "args": args})
        return {"core": core, "scripts": scripts}

    def under(self, cid: int, box: int) -> bool:
        while cid is not None:
            if cid == box:
                return True
            cid = self.parent.get(cid)
        return False

    def refreshes(self, tab: str, script: str, k: int) -> list[dict]:
        """The page's own actions that reload a script's other lists when control k changes (Subject reloads the characters)."""
        cells = self.cells.get((tab, script)) or []
        if not 0 <= k < len(cells):
            return []
        return [d for d in self.deps if d.get("backend_fn") and any(t[0] == cells[k] and t[1] == "change" for t in d["targets"])
                and set(d["inputs"]) <= set(cells) and any(self.under(c, o) for o in d["outputs"] for c in cells)]

    def updated(self, tab: str, script: str, out: dict) -> dict[int, dict]:
        """What one of those actions changed, by argument number."""
        cells, changed = self.cells[tab, script], {}
        for cid, u in out.items():
            if not isinstance(u, dict) or u.get("__type__") != "update":
                continue
            for k, c in enumerate(cells):
                if c == cid:
                    new = {}
                    if "choices" in u:
                        new["choices"] = [[clean(x[0]), x[1]] if isinstance(x, (list, tuple)) else [clean(x), x] for x in u["choices"]]
                    if "value" in u:
                        new["value"] = u["value"]
                    if "visible" in u:
                        new["hidden"] = not u["visible"]
                    changed.setdefault(k, {}).update(new)
                elif "visible" in u and self.under(c, cid):
                    changed.setdefault(k, {})["hidden"] = not u["visible"]
        return changed

    def adetailer(self, tab: str) -> list[dict]:
        out = []
        head = f"script_{tab}_adetailer_"
        for eid, cid in self.elem.items():
            if eid.startswith(head + "ad_") and not re.search(r"_\d(st|nd|rd|th)$|_[2-9]$", eid) and self.by[cid]["type"] in FIELDS:
                f = self.field(self.by[cid])
                f["label"] = {"ad_prompt": "Prompt", "ad_negative_prompt": "Negative prompt"}.get(f["label"], f["label"].removeprefix("ADetailer "))
                out.append({"key": eid[len(head):], **f, "group": self.trail(cid)[4:]})
        return out

    def settings(self, values: dict) -> list[dict]:
        sections: dict[str, list] = {}
        for eid, cid in self.elem.items():
            c = self.by[cid]
            if not eid.startswith("setting_") or c["type"] not in FIELDS:
                continue
            key = eid[len("setting_"):]
            trail = self.trail(cid)
            f = {"key": key, **self.field(c)}
            if SECRET.search(key):
                f["secret"], f["value"], f["filled"] = True, "", bool(values.get(key))
            elif key in values:
                f["value"] = values[key]
            sections.setdefault(trail[1] if len(trail) > 1 else "Other", []).append(f)
        return [{"title": t, "fields": f} for t, f in sections.items()]

    def tabs(self) -> list[dict]:
        return [{"id": e.removeprefix("tab_"), "title": clean(self.by[i]["props"].get("label"))}
                for e, i in self.elem.items() if e.startswith("tab_") and self.by[i]["type"] == "tabitem" and not self.trail(i)]

    def named(self, elem_id: str, *, event: str = "change") -> dict:
        cid = self.elem[elem_id]
        return next(d for d in self.deps if any(t[0] == cid and t[1] == event for t in d["targets"]))


class Schemas:
    def __init__(self, forge: Forge):
        self.forge = forge
        self.boot = -1
        self.page: Page | None = None
        self.lock = asyncio.Lock()

    async def get(self) -> Page:
        async with self.lock:
            if self.page is None or self.boot != self.forge.boot:
                config, info = await asyncio.gather(self.forge.http.get("/config"), self.forge.http.get("/sdapi/v1/script-info"))
                self.page = await asyncio.to_thread(lambda: Page(config.json(), info.json()))
                self.boot = self.forge.boot
            return self.page
