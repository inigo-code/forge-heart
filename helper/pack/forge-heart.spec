# -*- mode: python ; coding: utf-8 -*-
# Built by tools/pack.py. FORGE_HEART_EDITION=public leaves every add-on out.
import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

helper = Path(SPECPATH).parent
public = os.environ.get("FORGE_HEART_EDITION") == "public"
part = helper / "forge_heart"
hidden = [*collect_submodules("uvicorn"), *collect_submodules("forge_heart", filter=lambda n: not (public and n.startswith("forge_heart.addons."))), "webview.platforms.winforms", "webview.platforms.edgechromium", "pystray._win32", "clr"]
datas = [(str(f), "forge_heart/page") for f in (part / "page").iterdir() if f.is_file()] + [(str(part / "page" / "art"), "forge_heart/page/art"), (os.environ["FORGE_HEART_PAGE"], "forge_heart/page/app")]
if not public:
    datas.append((str(part / "addons" / "pack"), "forge_heart/addons/pack"))

a = Analysis([str(helper / "pack" / "start.py")], pathex=[str(helper)], datas=datas, hiddenimports=hidden,
             excludes=["tkinter", "numpy", "pytest", "PyQt5", "PyQt6", "PySide6", "gi", *([f"forge_heart.addons.{f.stem}" for f in (part / "addons").iterdir() if f.stem != "__init__"] if public else [])])
a.datas = [d for d in a.datas if "__pycache__" not in d[0]]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, exclude_binaries=True, name="Forge Heart", console=False, upx=False, icon=str(part / "page" / "forge-heart.ico"), version=str(helper / "pack" / "version.txt"))
coll = COLLECT(exe, a.binaries, a.datas, name="Forge Heart", upx=False)
