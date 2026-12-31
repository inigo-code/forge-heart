"""The door between the phone and Forge. Forge itself keeps answering only on this PC."""
from __future__ import annotations

import asyncio
import base64
import contextlib
import gzip
import hmac
import io
import json
import os
import re
import secrets
import socket
import subprocess
import time
from pathlib import Path
from urllib.parse import quote

import httpx
import psutil
import segno
from starlette.applications import Starlette
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response, StreamingResponse
from starlette.routing import Route

from . import VERSION, addons, place, timed
from .away import Away
from .ask_folder import ask_folder
from .civitai import KINDS, SHELF, Civitai, options
from .downloads import Downloads, Trouble
from .extensions import Extensions
from .forge import Forge
from .install import Setup, set_options
from .jobs import Jobs
from .kept import Prompts
from .library import Damaged, Library, read_saved_text
from .news import News
from .pictures import LARGEST, Gone, Pictures
from .schema import SECRET, Schemas
from .shared import MOST, Shared
from .forges import Search, is_forge, is_other
from .space import Space
from .store import Store, no_room
from .tune import Tuner

COOKIE = "forge_heart"
HOP = {"connection", "keep-alive", "transfer-encoding", "te", "trailer", "upgrade", "proxy-authorization", "proxy-authenticate", "content-length",
       "content-encoding"}

store = Store()
HERE = f"forge_heart_pc_{store.settings['port']}"  # this PC's own window, let in without pairing because it already sits at the PC. Cookies are shared between ports
forge = Forge(store)
schemas = Schemas(forge)
away = Away(store.data / "tools")
library = Library(store, forge)
extra = addons.load(forge)
pictures = Pictures(store.data / "uploads", library)
jobs = Jobs(store, forge, pictures, extra)
shared = Shared(store.data)
prompts = Prompts(store.data)
extensions = Extensions(forge, Path(store.settings.get("tools") or store.data / "tools"), [a.packed for a in extra if a.packed])
civitai = Civitai(store)
downloads = Downloads()
setup = Setup(forge, jobs, extensions)
search = Search()
tuner = Tuner(forge, jobs)
news = News(store)
space = Space(store, forge, library, pictures, jobs, shared, civitai, tuner)
KEY = secrets.token_urlsafe(32)  # a new one each time the helper starts
ME = {"id": "pc", "name": "This PC"}


def fail(code: str, status: int) -> JSONResponse:
    return JSONResponse({"problem": code}, status_code=status)


def tailnet(ip: str) -> bool:
    p = ip.split(".")
    return len(p) == 4 and p[0] == "100" and p[1].isdigit() and 64 <= int(p[1]) <= 127


def local(request: Request) -> bool:
    """The pairing page answers this PC only, and only under its own name (so no web page can reach it)."""
    host = request.headers.get("host", "").rsplit(":", 1)[0]
    return request.client is not None and request.client.host == "127.0.0.1" and host in ("127.0.0.1", "localhost")


def device(request: Request) -> dict | None:
    kind, _, token = request.headers.get("authorization", "").partition(" ")
    if local(request):
        # The cookie only shows pictures and pages. Anything that changes something needs the key, which no other page can send.
        given = token if kind.lower() == "bearer" else request.cookies.get(HERE, "") if request.method == "GET" else ""
        if given and hmac.compare_digest(given.encode(), KEY.encode()):
            return ME
    hit = store.device_for(token) if kind.lower() == "bearer" else None
    if hit and request.client:
        store.via[hit["id"]] = "away" if tailnet(request.client.host) else "home"
    return hit


def squeeze(request: Request, r: Response) -> Response:
    if isinstance(r, JSONResponse) and len(r.body) > 2048 and "gzip" in request.headers.get("accept-encoding", ""):
        r.body = gzip.compress(r.body, 5)
        r.headers["content-encoding"] = "gzip"
        r.headers["content-length"] = str(len(r.body))
    return r


def api(needs_forge: bool = False):
    def wrap(fn):
        async def go(request: Request):
            request.state.device = device(request)
            if request.state.device is None:
                return fail("unpaired", 401)
            if needs_forge and not await forge.up():
                return fail("forge-off", 503)
            try:
                return squeeze(request, await fn(request))
            except Trouble as e:
                return fail(e.code, 409)
            except httpx.HTTPError:
                return fail("forge-off" if not await forge.up(fresh=True) else "forge-error", 502)
            except OSError as e:
                if not no_room(e):
                    raise
                return fail("no-room", 507)
        return go
    return wrap


def pc(fn):
    """Things that change this PC itself, such as installing: only from its own window, never from a phone."""
    async def go(request: Request):
        return await fn(request) if request.state.device is ME else fail("only-here", 403)
    return api()(go)


_addresses: tuple[float, list[dict]] = (0.0, [])


def addresses() -> list[dict]:
    """Where this PC can be reached. Asked for every few seconds, and it hardly ever changes."""
    global _addresses
    if time.time() - _addresses[0] > 8:
        _addresses = (time.time(), find_addresses())
    return _addresses[1]


def find_addresses() -> list[dict]:
    out = []
    port = store.settings["port"]
    up = {n for n, s in psutil.net_if_stats().items() if s.isup}
    for name, addrs in psutil.net_if_addrs().items():
        if name not in up or any(v in name.lower() for v in ("vethernet", "vmware", "virtualbox", "loopback")):
            continue
        for a in addrs:
            if a.family == socket.AF_INET and not a.address.startswith(("127.", "169.254.")):
                out.append({"url": f"http://{a.address}:{port}", "kind": "away" if tailnet(a.address) else "home"})
    return sorted(out, key=lambda a: a["kind"] != "home")


# Open to anyone on the network: says only that a helper is here.
async def hello(request: Request):
    return JSONResponse({"app": "forge-heart-helper", "version": VERSION, "name": socket.gethostname()})


async def pair(request: Request):
    body = await request.json()
    await asyncio.sleep(0.4)
    token = store.pair(str(body.get("code") or ""), str(body.get("name") or ""))
    if not token:
        return fail("wrong-code", 403)
    return JSONResponse({"token": token, "name": socket.gethostname(), "addresses": addresses()})


@api()
async def status(request: Request):
    s = await forge.state()
    active = next((j for j in jobs.jobs if j["state"] == "working"), None)
    if forge.by:
        s["by"] = forge.by
    out = {"forge": s, "name": socket.gethostname(), "version": VERSION, "addresses": addresses(), "boot": forge.boot, "addons": [a.name for a in extra], "found": is_forge(store.forge_dir) if store.settings["forge_dir"] else False, "setup": setup.state,
           "queued": sum(j["state"] == "queued" for j in jobs.jobs), "working": active and active["id"], "drive": next(iter(await run_in_threadpool(space.drives)), None),
           "latest": news.latest, "bringing": sum(d["state"] in ("waiting", "working") for d in downloads.list)}
    if s["state"] == "on":
        o = forge.options()
        out["checkpoint"], out["preset"] = o.get("sd_model_checkpoint"), o.get("forge_preset")
        out["model"] = json.dumps([o.get(k) for k in ("forge_preset", "forge_additional_modules", "forge_unet_storage_dtype")])  # one word for all three, to see when they change
        with contextlib.suppress(httpx.HTTPError, KeyError, ValueError):
            m = (await forge.http.get("/sdapi/v1/memory", timeout=4)).json()
            out["memory"] = {"gpu": m["cuda"].get("system"), "ram": m["ram"]}
    return JSONResponse(out)


@api()
async def power(request: Request):
    action = request.path_params["action"]
    if tuner.working:
        return fail("tuning", 409)
    if action == "start":
        if not (store.forge_dir / "webui-user.bat").is_file():
            return fail("no-forge", 404)
        await forge.start({k: request.state.device[k] for k in ("id", "name")})
    elif action == "stop":
        if not await run_in_threadpool(forge.stop):
            return fail("not-running", 409)
    else:
        return fail("unknown", 404)
    return JSONResponse(await forge.state())


@api(needs_forge=True)
async def schema(request: Request):
    page = await schemas.get()
    tab = request.path_params["tab"]
    if tab not in ("txt2img", "img2img"):
        return fail("unknown", 404)
    out = await run_in_threadpool(page.tab, tab)
    out["adetailer"] = page.adetailer(tab)
    out["tabs"] = page.tabs()
    cn = await asyncio.gather(forge.http.get("/controlnet/control_types"), forge.http.get("/controlnet/model_list"), return_exceptions=True)
    out["controlnet"] = {"types": cn[0].json().get("control_types", {}), "models": cn[1].json().get("model_list", [])} if not any(isinstance(c, Exception) for c in cn) else None
    names = await asyncio.gather(*(forge.http.get(f"/sdapi/v1/{p}") for p in ("samplers", "schedulers", "upscalers", "latent-upscale-modes", "prompt-styles")))
    samplers, schedulers, upscalers, latent, styles = (n.json() for n in names)
    out["lists"] = {"samplers": [s["name"] for s in samplers], "schedulers": [s["label"] for s in schedulers],
                    "upscalers": [u["name"] for u in upscalers], "latent": [m["name"] for m in latent], "styles": styles}
    out["boot"] = forge.boot
    return JSONResponse(out)


async def preset_values(page, name: str) -> dict:
    """What the desktop page sets, shows and hides for this UI Preset, by control."""
    values = {}
    for cid, update in (await forge.gradio(page.named("forge_ui_preset"), [name])).items():
        c = page.by.get(cid)
        eid = c and c["props"].get("elem_id")
        if eid and isinstance(update, dict):
            values[eid] = {k: v for k, v in update.items() if k in ("value", "visible", "label", "minimum", "maximum", "step")}
        elif eid:
            values[eid] = {"value": update}
    return values


@api(needs_forge=True)
async def preset(request: Request):
    """Switches the UI Preset the way the desktop page does, and returns every value it changes."""
    name = (await request.json()).get("name")
    page = await schemas.get()
    choices = [c[1] if isinstance(c, (list, tuple)) else c for c in page.by[page.elem["forge_ui_preset"]]["props"]["choices"]]
    if name not in choices:
        return fail("unknown", 404)
    values = await preset_values(page, name)
    models = forge.options().get("forge_preset_models", {}).get(name, {})
    ask = {}
    if models.get("checkpoint"):
        ask["sd_model_checkpoint"] = models["checkpoint"]
    if "modules" in models:
        ask["forge_additional_modules"] = models["modules"]
    if ask:
        await forge.http.post("/sdapi/v1/options", json=ask)
    return JSONResponse({"name": name, "values": values, "checkpoint": forge.options().get("sd_model_checkpoint")})


@api(needs_forge=True)
async def presets(request: Request):
    page = await schemas.get()
    p = page.by[page.elem["forge_ui_preset"]]["props"]
    now, o = forge.options().get("forge_preset") or p["value"], forge.options()
    return JSONResponse({"now": now, "names": [[c[0], c[1]] if isinstance(c, (list, tuple)) else [c, c] for c in p["choices"]],
                         "values": await preset_values(page, now), "modules": o.get("forge_additional_modules") or [], "dtype": o.get("forge_unet_storage_dtype") or "Automatic",
                         "dtypes": [c[1] if isinstance(c, (list, tuple)) else c for c in page.by[page.elem["forge_ui_dtype"]]["props"]["choices"]]})


@api(needs_forge=True)
async def settings(request: Request):
    page = await schemas.get()
    values = forge.options()
    if request.method == "GET":
        return JSONResponse(page.settings(values))
    known = {f["key"] for s in page.settings(values) for f in s["fields"]} | {"sd_model_checkpoint", "forge_additional_modules", "forge_unet_storage_dtype"}
    change = {k: v for k, v in (await request.json()).items() if k in known and not (SECRET.search(k) and v == "")}
    if not change:
        return fail("nothing", 400)
    r = await forge.http.post("/sdapi/v1/options", json=change, timeout=60)
    if r.status_code != 200:
        return fail("refused", 422)
    after = forge.options()
    return JSONResponse({k: after.get(k) for k in change if not SECRET.search(k)})


# Jobs
def out(job: dict) -> dict:
    return {**job, "images": [{**{k: v for k, v in im.items() if k not in ("path", "temp")}, **({"fav": True} if im["path"] in library.favourites else {}), "key": library.key(im["path"]), "name": Path(im["path"]).name} for im in job["images"]]}


@api()
async def job_list(request: Request):
    if request.method == "GET":
        had = request.query_params.get("rev")
        if had == jobs.rev:
            return JSONResponse({"rev": jobs.rev})
        listed = [out(j) for j in jobs.jobs[::-1]]
        return JSONResponse(listed if had is None else {"rev": jobs.rev, "list": listed})  # a phone from before 1.3 knows only the list
    body = await request.json()
    if body.get("kind") not in ("txt2img", "img2img", "extras") or not isinstance(body.get("payload"), dict):
        return fail("unknown", 400)
    if not await forge.up():
        return fail("forge-off", 503)
    if body["kind"] != "extras":
        prompts.add(str(body["payload"].get("prompt") or ""), str(body["payload"].get("negative_prompt") or ""))
    return JSONResponse(out(jobs.add(body["kind"], body["payload"], who(request), body.get("make") if isinstance(body.get("make"), dict) else None)), status_code=201)


def who(request: Request) -> dict:
    return {k: request.state.device[k] for k in ("id", "name")}


@api()
async def job_one(request: Request):
    job = jobs.find(request.path_params["id"])
    if not job:
        return fail("gone", 404)
    if request.method == "DELETE":
        return JSONResponse({"ok": jobs.forget(job["id"])})
    return JSONResponse({**out(job), "rev": jobs.rev, "progress": await jobs.progress(job, int(request.query_params.get("preview", -1)))})


@api()
async def job_do(request: Request):
    jid, action = request.path_params["id"], request.path_params["action"]
    if action == "again":
        new = jobs.again(jid, who(request))
        return JSONResponse(out(new), status_code=201) if new else fail("gone", 404)
    if action in ("first", "back"):
        ok = getattr(jobs, action)(jid)
    elif action in ("stop", "skip"):
        ok = await jobs.stop(jid, skip=action == "skip")
    else:
        return fail("unknown", 404)
    return JSONResponse({"ok": ok}) if ok else fail("gone", 404)


@api()
async def job_asked(request: Request):
    """What Make was set to when it was asked for."""
    kept = jobs.asked(request.path_params["id"]) if jobs.find(request.path_params["id"]) else None
    return JSONResponse({"make": kept.get("make") or {}}) if kept else fail("gone", 404)


@api()
async def watch(request: Request):
    """How the queue stands, for a phone that waits with its app closed. It is answered once something changes, or after a while."""
    q = request.query_params
    until = time.monotonic() + min(float(q.get("wait") or 0), 30)
    while q.get("rev") == jobs.rev and time.monotonic() < until:
        await asyncio.sleep(0.5)
    of = set(q.get("of", "").split(",")[:200])
    busy = [j for j in jobs.jobs if j["state"] in ("queued", "working")]
    ended = [j for j in jobs.jobs if j["id"] in of and j["state"] in ("done", "failed")]
    return JSONResponse({"rev": jobs.rev, "ids": [j["id"] for j in busy], "ready": sum(max(1, len(j["images"])) for j in ended if j["state"] == "done"), "failed": sum(j["state"] == "failed" for j in ended),
                         "held": bool(busy) and not any(j["state"] == "working" for j in busy) and (not await forge.up() or any(d["full"] for d in await run_in_threadpool(space.drives)))})


# Library
@api(needs_forge=True)
async def models(request: Request):
    kind = request.path_params["kind"]
    if kind not in ("loras", "checkpoints", "embeddings", "modules"):
        return fail("unknown", 404)
    return JSONResponse(await library.models(kind, refresh="refresh" in request.query_params))


async def small(path, width: str, exact: bool = False):
    return await asyncio.get_running_loop().run_in_executor(library.painters, library.thumb, path, int(width), exact)


async def picture(path, request: Request):
    width = request.query_params.get("w")
    if width and path.suffix.lower() not in (".mp4", ".webm", ".gif"):
        try:
            path = await small(path, width, "exact" in request.query_params)
        except Damaged:  # the picture itself goes instead: a screen may still draw part of it
            pass
        except OSError as e:
            if not no_room(e):
                raise
    return FileResponse(path, headers={"Cache-Control": "private, max-age=86400"})


@api(needs_forge=True)
async def model_preview(request: Request):
    kind = request.path_params["kind"]
    name = request.query_params.get("name", "")
    path = await library.preview_of(kind, name) if kind in ("loras", "checkpoints", "embeddings") else None
    while path:
        try:
            await small(path, request.query_params.get("w") or "480")
        except Damaged:
            path = await library.without(kind, name, path)
            continue
        except OSError as e:
            if not no_room(e):
                raise
        return await picture(path, request)
    return fail("gone", 404)


@api()
async def gallery(request: Request):
    q = request.query_params
    if "tally" in q:
        return JSONResponse(await run_in_threadpool(library.tally, q["tally"]))
    if "folder" not in q:
        names = list(library.folders())
        at = names.index("extras") + 1 if "extras" in names else len(names)
        return JSONResponse([*names[:at], "favourites", *names[at:]])
    before = float(q["before"]) if q.get("before") else None
    return JSONResponse(await run_in_threadpool(library.gallery, q["folder"], before, min(int(q.get("limit", 60)), 120), q.get("search", ""), "sizes" in q))


async def remove(paths: list[Path]) -> list[Path]:
    went = await run_in_threadpool(library.recycle, paths)
    names = {str(p) for p in went}
    for j in jobs.jobs:
        j["images"] = [im for im in j["images"] if im["path"] not in names]
    jobs.save()
    return went


def chosen(body: dict) -> dict[str, Path]:
    """The pictures a device named, leaving out what isn't there or isn't one of Forge's."""
    keys = body.get("keys")
    return {k: p for k in (keys if isinstance(keys, list) else [])[:2000] if isinstance(k, str) and (p := library.open(k))}


@api()
async def remove_files(request: Request):
    """Several pictures at once, to the Recycle Bin."""
    body = await request.json()
    named = await run_in_threadpool(chosen, body)
    went = set(await remove(list(named.values())))
    # One that was already gone is as gone as the rest.
    return JSONResponse({"gone": [k for k in body.get("keys") or [] if named.get(k) in went or k not in named]})


@api()
async def favourite(request: Request):
    body = await request.json()
    named = await run_in_threadpool(chosen, body)
    await run_in_threadpool(library.favourites.put, list(named.values()), bool(body.get("on")))
    jobs.changes += 1  # the queue shows them too
    return JSONResponse({"ok": True})


@api()
async def prompt_list(request: Request):
    return JSONResponse(prompts.list)


@api()
async def prompt_one(request: Request):
    prompts.forget(request.path_params["id"])
    return JSONResponse({"ok": True})


@api()
async def file(request: Request):
    path = library.open(request.path_params["key"])
    if not path:
        return fail("gone", 404)
    if request.method == "DELETE":
        return JSONResponse({"ok": True}) if await remove([path]) else fail("in-use", 409)
    if "info" in request.query_params:
        width, height = await run_in_threadpool(library.measure, path)
        info = await run_in_threadpool(read_saved_text, path)
        took = timed.said(info) or next((im.get("took") for j in jobs.jobs for im in j["images"] if im["path"] == str(path)), None) or (None if info else await run_in_threadpool(timed.of_file, path))
        return JSONResponse({"info": info, "took": took, "fav": path in library.favourites, "name": path.name, "size": path.stat().st_size, "at": path.stat().st_mtime, "width": width, "height": height})
    return await picture(path, request)


@api()
async def tags(request: Request):
    return JSONResponse(await run_in_threadpool(library.find_tags, request.query_params.get("q", "")))


@api()
async def wildcards(request: Request):
    return JSONResponse(library.wildcards())


@api(needs_forge=True)
async def read_info(request: Request):
    """PNG Info: Forge reads the picture and splits its settings, so they can be sent to either page."""
    try:
        path = pictures.path(await request.json())
    except Gone:
        return fail("gone", 404)
    image = base64.b64encode(await run_in_threadpool(path.read_bytes)).decode()
    r = await forge.http.post("/sdapi/v1/png-info", json={"image": image}, timeout=60)
    r.raise_for_status()
    return JSONResponse(r.json())


@api()
async def upload(request: Request):
    """A picture from the phone, kept for three days."""
    raw = bytearray()
    async for part in request.stream():
        raw += part
        if len(raw) > LARGEST:
            return fail("too-big", 413)
    try:
        return JSONResponse(await run_in_threadpool(pictures.keep, bytes(raw)), status_code=201)
    except (OSError, ValueError, SyntaxError) as e:
        if no_room(e):
            raise
        return fail("not-a-picture", 422)


@api()
async def uploaded(request: Request):
    """A picture one device sent, for the others to show."""
    try:
        path = pictures.path({"upload": request.path_params["name"]})
    except Gone:
        return fail("gone", 404)
    return await picture(path, request)


@api()
async def make(request: Request):
    """What Make is set to. A question is answered as soon as something has changed since the asker last heard."""
    if request.method == "GET":
        q = request.query_params
        return JSONResponse(await shared.wait(int(q.get("since") or 0), q.get("of", ""), float(q.get("wait") or 0)))
    raw = await request.body()
    if len(raw) > MOST:
        return fail("too-big", 413)
    body = json.loads(raw)
    new, drop = body.get("set") or {}, body.get("drop") or []
    if body.get("of") not in ("", shared.id) or not isinstance(new, dict) or not isinstance(drop, list):
        return fail("unknown", 409)
    return JSONResponse({"id": shared.id, "rev": shared.change(new, [str(k) for k in drop])})


@api(needs_forge=True)
async def count(request: Request):
    """Forge's own count of a prompt's tokens, as the desktop page shows it."""
    body, tab = await request.json(), request.path_params["tab"]
    page = await schemas.get()
    if tab not in ("txt2img", "img2img"):
        return fail("unknown", 404)
    dep = page.named(f"{tab}_{'negative_' if body.get('negative') else ''}token_button", event="click")
    out = await forge.gradio(dep, [str(body.get("prompt") or ""), int(body.get("steps") or 20), body.get("styles") or []])
    now = re.search(r"(\d+)\s*/\s*(\d+)", str(next(iter(out.values()))))
    return JSONResponse({"count": int(now[1]), "of": int(now[2])} if now else {})


FORWARD = {
    "detect": ("POST", "/controlnet/detect"),
    "unload": ("POST", "/sdapi/v1/unload-checkpoint"), "extensions": ("GET", "/sdapi/v1/extensions"),
}


@api(needs_forge=True)
async def forward(request: Request):
    target = FORWARD.get(request.path_params["what"])
    if not target or target[0] != request.method:
        return fail("unknown", 404)
    body = await request.body()
    if target[0] == "POST" and body:
        try:
            body = json.dumps(await run_in_threadpool(pictures.fill, json.loads(body))).encode()
        except Gone:
            return fail("picture", 404)
    space.touch()  # someone is using it
    r = await forge.http.request(target[0], target[1], content=body, headers={"content-type": "application/json"}, timeout=180)
    if r.status_code >= 400:
        return fail("refused", 422)
    return Response(r.content, media_type=r.headers.get("content-type"))


@api(needs_forge=True)
async def control(request: Request):
    """A ControlNet preprocessor's own sliders, which only the desktop page knows."""
    body, page = await request.json(), await schemas.get()
    head = "txt2img_controlnet_ControlNet-0_controlnet_"
    names = {"res": "preprocessor_resolution_slider", "a": "threshold_A_slider", "b": "threshold_B_slider"}
    if head + "preprocessor_dropdown" not in page.elem:
        return fail("gone", 404)
    cid, want = page.elem[head + "preprocessor_dropdown"], page.elem[head + names["a"]]
    dep = next((d for d in page.deps if any(t[0] == cid and t[1] == "change" for t in d["targets"]) and want in d["outputs"]), None)
    if not dep:
        return JSONResponse({})
    # Its inputs are the preprocessor and Pixel Perfect.
    given = {cid: str(body.get("module") or "None"), page.elem[head + "pixel_perfect_checkbox"]: bool(body.get("pixel"))}
    got = await forge.gradio(dep, [given.get(i) for i in dep["inputs"]])
    keep = {"minimum": "min", "maximum": "max", "step": "step", "label": "label", "value": "value", "visible": "visible"}
    return JSONResponse({k: {b: u[a] for a, b in keep.items() if a in u} for k, n in names.items() if isinstance(u := got.get(page.elem[head + n]), dict)})


@api(needs_forge=True)
async def refresh(request: Request):
    """One control of an extension changed: the lists that depend on it, as the desktop page reloads them."""
    body = await request.json()
    tab, script, k, values = request.path_params["tab"], str(body.get("script")), body.get("changed"), body.get("values")
    page = await schemas.get()
    if (tab, script) not in page.cells and tab in ("txt2img", "img2img"):
        await run_in_threadpool(page.tab, tab)
    cells = page.cells.get((tab, script))
    if not cells or not isinstance(k, int) or not isinstance(values, list) or len(values) != len(cells):
        return fail("unknown", 404)
    at, changed = dict(zip(cells, values)), {}
    for dep in page.refreshes(tab, script, k):
        out = await forge.gradio(dep, [at[i] for i in dep["inputs"]])
        for n, new in page.updated(tab, script, out).items():
            changed.setdefault(n, {}).update(new)
    return JSONResponse({"changed": changed})


# The full desktop page
@api(needs_forge=True)
async def desktop(request: Request):
    return JSONResponse({"path": f"/fh/open/{store.ticket(request.state.device['id'])}"})


async def open_desktop(request: Request):
    cookie = store.redeem(request.path_params["ticket"])
    if not cookie:
        return fail("unpaired", 401)
    r = RedirectResponse("/?__theme=dark", status_code=303)
    r.set_cookie(COOKIE, cookie, httponly=True, samesite="strict", path="/")
    return r


def own_page(request: Request) -> bool:
    """Forge's page inside this PC's window sends things with the cookie alone. The browser itself says which address it came
    from, so a page from anywhere else, another port on this PC included, is turned away."""
    given = request.cookies.get(HERE, "")
    return local(request) and request.headers.get("origin") == f"http://{request.headers.get('host')}" and hmac.compare_digest(given.encode(), KEY.encode())


async def proxy(request: Request):
    if not (store.cookie_ok(request.cookies.get(COOKIE, "")) or device(request) or own_page(request)):
        return fail("unpaired", 401)
    if not await forge.up():
        return fail("forge-off", 503)
    headers = [(k, v) for k, v in request.headers.items() if k not in HOP and k not in ("authorization", "cookie", "accept-encoding")]
    cookies = "; ".join(f"{k}={v}" for k, v in request.cookies.items() if k != COOKIE and not k.startswith("forge_heart_pc"))
    if cookies:
        headers.append(("cookie", cookies))
    url = httpx.URL(forge.base + quote(request.url.path, safe="/%:=@,+~()'!*;$&"), query=request.url.query.encode())
    body = request.stream() if request.method not in ("GET", "HEAD") else None
    if body is not None and (n := request.headers.get("content-length")):
        headers.append(("content-length", n))
    try:
        r = await forge.http.send(forge.http.build_request(request.method, url, headers=headers, content=body, timeout=httpx.Timeout(None, connect=5)), stream=True)
    except httpx.HTTPError:
        return fail("forge-off", 502)
    back = {k: v for k, v in r.headers.items() if k not in HOP}
    return StreamingResponse(r.aiter_bytes(), r.status_code, back, background=BackgroundTask(r.aclose))


# This PC's own window
PAGE = Path(__file__).with_name("page")
WEB = PAGE / "app"
# Civitai's pictures: its picture address sends on to another of its own, which has changed before.
GUARD = {"Cache-Control": "no-store", "X-Frame-Options": "DENY", "Referrer-Policy": "same-origin",
         "Content-Security-Policy": "default-src 'none'; img-src 'self' data: blob: https://*.civitai.com; font-src 'self'; connect-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; frame-src 'self'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'"}


async def home(request: Request):
    # Forge's own page opens inside the window, from the same address.
    if not local(request) or (request.headers.get("sec-fetch-dest") == "iframe" and "__theme" in request.query_params):
        return await proxy(request)
    page = (WEB / "index.html").read_text("utf-8").replace("%KEY%", KEY).replace("%NAME%", quote(socket.gethostname()))
    r = HTMLResponse(page, headers=GUARD)
    r.set_cookie(HERE, KEY, httponly=True, samesite="strict", path="/")
    return r


async def page_file(request: Request):
    """The window's own parts. Nothing private is in them."""
    path = (PAGE / request.path_params["name"]).resolve()
    if not local(request) or not path.is_relative_to(PAGE) or not path.is_file():
        return fail("gone", 404)
    return FileResponse(path, headers={"Cache-Control": "public, max-age=31536000, immutable" if "/assets/" in request.url.path else "no-cache", "X-Content-Type-Options": "nosniff"})


@pc
async def phones(request: Request):
    code, urls = store.pairing_code(), addresses()
    link = "forgeheart://pair?code=" + code + "".join("&at=" + quote(u["url"], safe="") for u in urls)
    buf = io.BytesIO()
    segno.make(link, error="m").save(buf, kind="svg", border=0, dark="#15212c", light=None, xmldecl=False, svgclass=None, omitsize=True)
    return JSONResponse({"code": code, "qr": buf.getvalue().decode(), "addresses": urls, "open": store.settings["host"] != "127.0.0.1", "phones": [{"id": d["id"], "name": d["name"], "paired": d["paired"], "seen": store.seen.get(d["id"]), "via": store.via.get(d["id"])} for d in store.devices]})


@pc
async def away_from_home(request: Request):
    if request.method == "POST":
        what = (await request.json()).get("do")
        if what == "install" and not away.exe.is_file():
            away.begin(away.install, "download")
        elif what in ("install", "sign-in") and away.exe.is_file():
            away.begin(away.sign_in, "sign-in")
        await asyncio.sleep(0)
    out = await away.state()
    if out["state"] == "on" and not any(p["on"] for p in out["phones"]):
        buf = io.BytesIO()
        segno.make("https://play.google.com/store/apps/details?id=com.tailscale.ipn", error="m").save(buf, kind="svg", border=0, dark="#15212c", light=None, xmldecl=False, svgclass=None, omitsize=True)
        out["qr"] = buf.getvalue().decode()
    return JSONResponse(out)


@pc
async def forget(request: Request):
    return JSONResponse({"ok": store.forget(request.path_params["id"])})


@pc
async def folder(request: Request):
    """Where Forge is, when it wasn't found by itself."""
    path = Path(str((await request.json()).get("folder") or "").strip().strip('"') or "?")

    def near() -> list[Path]:
        """The folder itself, or the ones in it when the folder around Forge was chosen."""
        with contextlib.suppress(OSError):
            return [f for f in [path, *(d for d in path.iterdir() if d.is_dir())] if is_forge(f)] if path.is_absolute() else []
        return []
    there = await run_in_threadpool(near)
    neo = [f for f in there if not is_other(f)]
    if not neo:
        return fail("other-forge" if there else "not-forge", 422)
    if len(neo) > 1 and neo[0] != path:
        return fail("many-forges", 422)
    if store.settings["forge_dir"] and is_forge(store.forge_dir) and store.forge_dir != neo[0] and await forge.up():
        return fail("forge-on", 409)
    store.set("forge_dir", str(neo[0]))
    return JSONResponse({"ok": True})


@pc
async def forges(request: Request):
    """Every Forge Neo on this PC. The first question starts the look; it goes on by itself."""
    again = request.method == "POST"
    await run_in_threadpool(search.start, again)
    return JSONResponse(await run_in_threadpool(search.out, store.forge_dir if store.settings["forge_dir"] else None))


@pc
async def choose_folder(request: Request):
    """Opens Windows' own window for choosing a folder, and says which one it was."""
    b = await request.json()
    return JSONResponse({"folder": await asyncio.to_thread(ask_folder, str(b.get("title") or "Choose a folder")[:80], str(b.get("start") or ""))})


@pc
async def show(request: Request):
    """Shows a picture, or one of Forge's folders, in Windows' own file window."""
    body = await request.json()
    if key := body.get("key"):
        path = library.open(str(key))
    elif body.get("what") in SHELF.values():
        kind = next(k for k, (f, _) in KINDS.items() if SHELF.get(f) == body["what"])
        path = await library.path_of(body["what"], str(body["name"])) if body.get("name") else civitai.roots(kind)[0]
    elif body.get("what") == "bin":
        subprocess.Popen("explorer.exe shell:RecycleBinFolder")
        return JSONResponse({"ok": True})
    else:
        path = {"extensions": extensions.root, "forge": store.forge_dir, "models": store.forge_dir / "models", "pictures": next(iter(library.folders().values()), None)}.get(body.get("what")) or library.folders().get(str(body.get("folder")))
    if not path or not path.exists():
        return fail("gone", 404)
    subprocess.Popen(f'explorer.exe /select,"{path}"' if path.is_file() else f'explorer.exe "{path}"')
    return JSONResponse({"ok": True})


MINE = {"start_with_window": False, "corner": True, "corner_picture": True, "ease": True, "news": True}  # this PC's own choices, with what they start as


@pc
async def mine(request: Request):
    if request.method == "POST":
        for k, v in (await request.json()).items():
            if k in MINE and isinstance(v, bool):
                store.set(k, v)
            elif k == "with_windows" and place.PACKED and isinstance(v, bool):
                place.start_with_windows(v)
    return JSONResponse({**{k: store.settings.get(k, v) for k, v in MINE.items()}, **({"with_windows": place.starts()} if place.PACKED else {})})


@api()
async def space_page(request: Request):
    return JSONResponse({"drives": await run_in_threadpool(space.drives), "parts": await run_in_threadpool(space.parts)})


# Phones come in through one door, which Windows has to open.
host, wider = "", None


@pc
async def let_in(request: Request):
    global wider
    port = store.settings["port"]
    if not await asyncio.to_thread(place.let_in, port):
        return fail("not-allowed-here", 403)
    store.set("host", "0.0.0.0")
    if host == "127.0.0.1" and not wider:  # answering this PC only so far. The same app now answers the home network as well.
        import uvicorn

        wider = uvicorn.Server(uvicorn.Config(app, host="0.0.0.0", port=port, lifespan="off", access_log=False, server_header=False, log_level="warning", timeout_keep_alive=75))
        wider.task = asyncio.create_task(wider._serve())
    return JSONResponse({"ok": True})


# Launch options
SWITCHES = [("--cuda-malloc", "Quicker memory", "Asks the graphics card’s own memory manager"), ("--cuda-stream", "Move models in the background", "Loads the next part while this one works"),
            ("--pin-shared-memory", "Keep models ready in memory", "Faster on cards with little memory. Uses more of the PC’s own"), ("--xformers", "xFormers", "Another way to save graphics memory")]


@pc
async def launch(request: Request):
    now = options(store.forge_dir)
    if request.method == "POST":
        if tuner.working:
            return fail("tuning", 409)
        body = await request.json()
        known = [s[0] for s in SWITCHES]
        rest = body["rest"].split("\n") if isinstance(body.get("rest"), str) else None
        on = [k for k in known if (body.get("switches") or {}).get(k, k in now)]
        others = [a for a in now if a not in known] if rest is None else [a.strip() for a in rest if a.strip()]
        if not all(a in others for a in ("--api",)):  # without it nothing here could speak to Forge
            others = ["--api", *others]
        await run_in_threadpool(set_options, store.forge_dir, [*others, *on])
        forge.asked = time.time()
        now = options(store.forge_dir)
    return JSONResponse({"switches": [{"id": k, "name": n, "about": a, "on": k in now} for k, n, a in SWITCHES], "rest": [a for a in now if a not in [s[0] for s in SWITCHES]], "restart": bool(forge.asked and (forge.since() or 1e12) < forge.asked)})


@pc
async def tune(request: Request):
    if request.method == "POST":
        what = (await request.json()).get("do")
        if not is_forge(store.forge_dir):
            return fail("no-forge", 404)
        if setup.caring and setup.caring["state"] == "working":
            return fail("busy", 409)
        if what == "check":
            tuner.check()
        elif what == "cancel":
            await tuner.cancel()
        elif what in ("use", "back"):
            await run_in_threadpool(getattr(tuner, what))
        else:
            return fail("unknown", 400)
    return JSONResponse(await run_in_threadpool(tuner.look))


# Extensions
@pc
async def extension_list(request: Request):
    if request.method == "POST":
        body = await request.json()
        name = await (extensions.add_packed(str(body["packed"])) if body.get("packed") else extensions.install(str(body.get("url") or "")))
        return JSONResponse({"name": name, "restart": extensions.waiting()}, status_code=201)
    if "check" in request.query_params:
        await extensions.check()
    return JSONResponse({"list": await extensions.installed(), "packed": extensions.offered(), "restart": extensions.waiting()})


@pc
async def extension_known(request: Request):
    return JSONResponse(await extensions.known(setup.http, "fresh" in request.query_params))


@pc
async def extension_one(request: Request):
    name, body = request.path_params["name"], await request.json() if request.method == "POST" else {}
    if request.method == "DELETE":
        await extensions.remove(name)
    elif body.get("update"):
        await extensions.update(name)
    elif isinstance(body.get("on"), bool):
        await extensions.switch(name, body["on"])
    return JSONResponse({"ok": True, "restart": extensions.waiting()})


# Models from Civitai
@pc
async def civitai_key(request: Request):
    if request.method == "POST":
        await civitai.connect(str((await request.json()).get("key") or ""))
    elif request.method == "DELETE":
        civitai.vault.write("")
    return JSONResponse({"filled": civitai.vault.filled})  # whether there is one, never what it is


@api()  # a phone may look and bring models in. The key is given on this PC only
async def civitai_search(request: Request):
    q = request.query_params
    return JSONResponse(await civitai.search(q.get("q", ""), q.get("kind", "LORA"), q.get("base", ""), q.get("sort", "most"), q.get("mature") == "1", q.get("cursor", "")))


@api()
async def civitai_places(request: Request):
    return JSONResponse(await run_in_threadpool(civitai.places, request.query_params.get("kind", "LORA")))


@api()
async def download_list(request: Request):
    if request.method == "GET":
        return JSONResponse(downloads.out())
    b = await request.json()
    civitai._auth()
    vid, kind, place = int(b["version"]), str(b.get("kind")), str(b.get("place") or "0")

    async def work(entry, tick):
        await civitai.bring(vid, place, entry, tick)
        shelf = SHELF.get(KINDS.get(kind, ("",))[0])
        if shelf and await forge.up():
            with contextlib.suppress(httpx.HTTPError):
                await library.models(shelf, refresh=True)
                entry["shelf"] = shelf

    if any(d["version"] == vid and d["state"] in ("waiting", "working") for d in downloads.list):
        return fail("busy", 409)
    return JSONResponse(downloads.add({"version": vid, "kind": kind, "name": str(b.get("name") or "")[:160], "picture": str(b.get("picture") or "")}, work), status_code=201)


@api()
async def download_one(request: Request):
    wid = request.path_params["id"]
    return JSONResponse({"ok": downloads.stop(wid) if request.method == "DELETE" else downloads.again(wid)})


# Setting Forge up, and looking after it
@pc
async def setup_state(request: Request):
    if request.method == "GET":
        return JSONResponse({**setup.out(), **({**await run_in_threadpool(setup.look), "packed": extensions.offered()} if "look" in request.query_params else {})})
    b = await request.json()
    what = b.get("do")
    if what == "begin":
        await run_in_threadpool(setup.store.data.mkdir, parents=True, exist_ok=True)
        setup.begin(str(b.get("folder") or ""), str(b.get("model") or "none"), str(b.get("own") or ""), [str(u) for u in b.get("extensions") or []], [str(u) for u in b.get("packed") or []])
    elif what == "go":
        setup.go()
    elif what == "pause":
        await setup.pause()
    elif what == "forget":
        setup.forget()
    return JSONResponse(setup.out())


@pc
async def setup_log(request: Request):
    """What the installer is saying, for someone who wants to see. Anything shaped like a key is left out."""
    text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", setup.tail(n=12000))
    return JSONResponse({"lines": [SECRET_VALUE.sub(r"\1…", x) for x in re.split(r"[\r\n]+", text) if x.strip()][-120:]})


SECRET_VALUE = re.compile(r"((?:api[_-]?key|token|password|secret|bearer)[\"']?\s*[:= ]\s*[\"']?)[\w.-]{8,}", re.I)


@pc
async def version(request: Request):
    if request.method == "POST":
        b = await request.json()
        if b.get("do") == "remove":
            await setup.remove(bool(b.get("keep", True)))
            return JSONResponse({"ok": True})
        if b.get("do") not in ("update", "back", "repair"):
            return fail("unknown", 400)
        if setup.jobs and any(j["state"] in ("queued", "working") for j in jobs.jobs):
            return fail("making", 409)
        if tuner.working:
            return fail("tuning", 409)
        setup.care(b["do"])
    return JSONResponse(await setup.version("check" in request.query_params))


desk = None


def at_the_desk(port: int, launch, leave) -> None:
    """The icon by the clock and the small window, for a helper that runs on its own."""
    global desk
    from .desk import Desk

    if not os.environ.get("FORGE_HEART_NO_DESK"):
        desk = Desk(store, forge, jobs, port, launch, leave)


@contextlib.asynccontextmanager
async def life(app):
    tasks = [asyncio.create_task(jobs.run()), asyncio.create_task(space.run()), *([asyncio.create_task(desk.run())] if desk else [])]
    await asyncio.to_thread(tuner.recover)
    yield
    await tuner.cancel()
    for t in tasks:
        t.cancel()
    if desk:
        desk.end()
    if wider:
        wider.should_exit = True
    if setup.state == "working":
        await setup.pause()
    await forge.http.aclose()


G, P, D = ["GET"], ["POST"], ["GET", "DELETE"]
app = Starlette(lifespan=life, routes=[
    Route("/fh/hello", hello, methods=G), Route("/fh/pair", pair, methods=P), Route("/fh/status", status, methods=G),
    Route("/fh/forge/{action}", power, methods=P), Route("/fh/schema/{tab}", schema, methods=G),
    Route("/fh/preset", presets, methods=G), Route("/fh/preset", preset, methods=P),
    Route("/fh/settings", settings, methods=["GET", "POST"]),
    Route("/fh/jobs", job_list, methods=["GET", "POST"]), Route("/fh/jobs/{id}", job_one, methods=D),
    Route("/fh/watch", watch, methods=G), Route("/fh/jobs/{id}/asked", job_asked, methods=G), Route("/fh/jobs/{id}/{action}", job_do, methods=P),
    Route("/fh/models/{kind}", models, methods=G), Route("/fh/models/{kind}/preview", model_preview, methods=G),
    Route("/fh/gallery", gallery, methods=G), Route("/fh/file/{key}", file, methods=D), Route("/fh/files/remove", remove_files, methods=P),
    Route("/fh/favourite", favourite, methods=P), Route("/fh/prompts", prompt_list, methods=G), Route("/fh/prompts/{id}", prompt_one, methods=["DELETE"]),
    Route("/fh/tags", tags, methods=G), Route("/fh/wildcards", wildcards, methods=G), Route("/fh/info", read_info, methods=P),
    Route("/fh/upload", upload, methods=P), Route("/fh/upload/{name}", uploaded, methods=G), Route("/fh/make", make, methods=["GET", "POST"]), Route("/fh/count/{tab}", count, methods=P),
    Route("/fh/refresh/{tab}", refresh, methods=P), Route("/fh/control", control, methods=P),
    *(Route(f"/fh/addon/{a.name}/{path}", api(needs_forge=True)(fn), methods=[method]) for a in extra for method, path, fn in a.routes()),
    Route("/fh/ask/{what}", forward, methods=["GET", "POST"]),
    Route("/fh/desktop", desktop, methods=P), Route("/fh/open/{ticket}", open_desktop, methods=G),
    Route("/fh/phones", phones, methods=G), Route("/fh/phones/{id}", forget, methods=["DELETE"]), Route("/fh/let-in", let_in, methods=P), Route("/fh/away", away_from_home, methods=["GET", "POST"]), Route("/fh/folder", folder, methods=P), Route("/fh/forges", forges, methods=["GET", "POST"]), Route("/fh/choose-folder", choose_folder, methods=P), Route("/fh/show", show, methods=P),
    Route("/fh/mine", mine, methods=["GET", "POST"]), Route("/fh/space", space_page, methods=G), Route("/fh/launch", launch, methods=["GET", "POST"]), Route("/fh/tune", tune, methods=["GET", "POST"]), Route("/fh/version", version, methods=["GET", "POST"]),
    Route("/fh/extensions", extension_list, methods=["GET", "POST"]), Route("/fh/extensions-known", extension_known, methods=G), Route("/fh/extensions/{name}", extension_one, methods=["POST", "DELETE"]),
    Route("/fh/civitai/key", civitai_key, methods=["GET", "POST", "DELETE"]), Route("/fh/civitai/search", civitai_search, methods=G), Route("/fh/civitai/places", civitai_places, methods=G),
    Route("/fh/downloads", download_list, methods=["GET", "POST"]), Route("/fh/downloads/{id}", download_one, methods=["POST", "DELETE"]),
    Route("/fh/setup", setup_state, methods=["GET", "POST"]), Route("/fh/setup/log", setup_log, methods=G),
    Route("/fh/page/{name:path}", page_file, methods=G), Route("/", home, methods=["GET", "HEAD"]),
    Route("/{path:path}", proxy, methods=["GET", "HEAD", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"]),
])
if os.environ.get("FORGE_HEART_DEV"):  # the app's web preview on this PC, while it is being built
    from starlette.middleware.cors import CORSMiddleware

    app.add_middleware(CORSMiddleware, allow_origin_regex=r"http://localhost:\d+", allow_methods=["*"], allow_headers=["*"])
