"""Inigo Prompt: writes scenes, lists the recent ones, and honours its switches."""
from __future__ import annotations

import json
from pathlib import Path

from starlette.requests import Request
from starlette.responses import JSONResponse

from ..downloads import Trouble
from . import Base
from .pack import ages

PACK = Path(__file__).with_name("pack") / "sd-webui-inigo-prompt-studio"
LABELS = {"Subject": "subject", "Mode": "mode", "Character": "character", "Clothes": "outfit_scope", "Scenario": "scenario", "Always include": "always_include",
          "Second character": "partner", "Also in the scene": "cast"}
REFUSED = JSONResponse({"problem": "refused"}, status_code=422)


class Addon(Base):
    name = "inigo"
    packed = {"id": "inigo", "name": "Inigo Prompt", "about": "Writes a scene after your own words, with a character, a place and a pose. A new one for every picture.", "folder": PACK,
              "quiet": {"inigo prompt": {"args": [False, False]}}}  # what keeps it out of the first picture
    _people: dict | None = None

    @property
    def people(self) -> dict:
        if self._people is None:
            self._people = json.loads((PACK / "data" / "characters.json").read_text("utf-8"))
        return self._people

    async def labels(self) -> list[str]:
        """The names of its controls, in the order Forge takes them."""
        for s in (await self.forge.http.get("/sdapi/v1/script-info", timeout=30)).json():
            if s["name"] == "inigo prompt":
                return [a.get("label") for a in s["args"]]
        return []

    def routes(self):
        return [("POST", "scene", self.scene), ("GET", "scenes", self.scenes)]

    async def scene(self, request: Request):
        """Write scene and New pose. Says which part is the person's own words and which part is the scene."""
        asked = await request.json()
        if not ages.allowed(asked, self.people, str(asked.get("current_pos") or "")):
            raise Trouble("adults-only")
        r = await self.forge.http.post("/inigo/generate", json=ages.fit(asked, self.people), timeout=60)
        if r.status_code != 200 or not r.json().get("ok"):
            return REFUSED
        made, last = r.json(), (await self.forge.http.get("/inigo/last-applied", timeout=20)).json()
        out = {"prompt": made["prompt"], "negative": made["negative"]}
        words = last.get("user_pos") or ""
        before, mine, after = out["prompt"].partition(words) if words else ("", "", out["prompt"])
        if last.get("seq") == made.get("seq") and mine == words:  # the join drops repeats, so cut the finished prompt
            # With two people or more, who is there comes before the person's own words.
            out |= {"words": words, "scene": ", ".join(x for x in (before.strip(" ,\n"), after.strip(" ,\n")) if x)}
        return JSONResponse(out)

    async def scenes(self, request: Request):
        """The last scenes it wrote, newest first."""
        r = await self.forge.http.get("/inigo/history", timeout=20)
        if r.status_code != 200:
            return REFUSED
        keep = ("ts", "mode", "character", "prompt", "negative")
        return JSONResponse({"scenes": [{k: s.get(k) for k in keep} for s in r.json().get("prompts") or []]})

    async def before_job(self, payload: dict):
        """It takes "off" for a glitch unless the switch was recorded first, as the desktop page does.
        Records this job's switches, and puts the desktop's own back afterwards."""
        args = ((payload.get("alwayson_scripts") or {}).get("inigo prompt") or {}).get("args") or []
        if len(args) < 2:
            return None
        if args[0]:
            await self.keep_to_adults(payload, args)
        r = await self.forge.http.get("/inigo/prefs")
        if r.status_code != 200:
            return None
        was = {"enabled": r.json().get("enabled", True), "stay": r.json().get("stay", False)}
        await self.forge.http.post("/inigo/prefs", json={"enabled": bool(args[0]), "stay": bool(args[1])})
        return lambda: self.forge.http.post("/inigo/prefs", json=was)

    async def keep_to_adults(self, payload: dict, args: list) -> None:
        """Whichever copy of the extension is in Forge, a revealing scene is only for characters who are adults."""
        at = {LABELS[name]: n for n, name in enumerate(await self.labels()) if name in LABELS and n < len(args)}
        cfg = {k: args[n] for k, n in at.items()}
        if not {"mode", "character", "outfit_scope"} <= at.keys():
            raise Trouble("adults-only")  # it can't be checked, so it isn't made
        if not ages.allowed(cfg, self.people, str(payload.get("prompt") or "")):
            raise Trouble("adults-only")
        new = ages.fit(cfg, self.people)
        for k, n in at.items():
            args[n] = new.get(k, args[n])
