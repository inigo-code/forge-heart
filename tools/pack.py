"""Packs the PC app: dist/Forge Heart Setup.exe, which puts it on any Windows 11 PC with one click. Publishes nothing.
Usage: helper/.venv/Scripts/python tools/pack.py [--public]. --public names the public release file."""
import os, re, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
helper, public = root / "helper", "--public" in sys.argv
version = re.search(r'"(.+?)"', (helper / "forge_heart/__init__.py").read_text("utf-8"))[1]
env = {**os.environ, **({"FORGE_HEART_EDITION": "public"} if public else {})}
work = Path(tempfile.mkdtemp(prefix="forge-heart-pack-"))
numbers = tuple(int(n) for n in version.split(".")) + (0,)
rows = {"CompanyName": "Forge Heart", "FileDescription": "Forge Heart", "FileVersion": version, "OriginalFilename": "Forge Heart.exe", "ProductName": "Forge Heart", "ProductVersion": version}
(helper / "pack/version.txt").write_text(f"VSVersionInfo(ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}), kids=[StringFileInfo([StringTable('040904B0', [{', '.join(f'StringStruct({k!r}, {v!r})' for k, v in rows.items())}])]), VarFileInfo([VarStruct('Translation', [1033, 1200])])])", "utf-8")
try:
    env["FORGE_HEART_PAGE"] = str(work / "page")  # build into an isolated page folder
    subprocess.run(["npx.cmd", "tsc", "--noEmit"], cwd=root / "pc", check=True)
    subprocess.run(["npx.cmd", "vite", "build", "--logLevel", "error", "--emptyOutDir", "--outDir", env["FORGE_HEART_PAGE"]], cwd=root / "pc", env=env, check=True)
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN", "--distpath", str(work / "out"), "--workpath", str(work / "build"), str(helper / "pack/forge-heart.spec")], cwd=helper, env=env, check=True)
    app = work / "out/Forge Heart"
    with zipfile.ZipFile(work / "app.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(app.rglob("*")):
            if f.is_file(): z.write(f, f.relative_to(app).as_posix())
    page = helper / "forge_heart/page"
    parts = {"app.zip": work / "app.zip", "head.ttf": page / "Archivo-Head.ttf", "text.ttf": page / "Archivo-Text.ttf", "mark.png": page / "mark.png"}
    facts = work / "facts.cs"
    facts.write_text(f'[assembly: System.Reflection.AssemblyTitle("Forge Heart Setup")]\n[assembly: System.Reflection.AssemblyProduct("Forge Heart")]\n[assembly: System.Reflection.AssemblyVersion("{version}.0")]\n[assembly: System.Reflection.AssemblyFileVersion("{version}.0")]\n', "utf-8")
    out = root / "dist" / ("Forge Heart Setup (public).exe" if public else "Forge Heart Setup.exe")
    out.parent.mkdir(exist_ok=True)
    csc = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    refs = ("System.dll", "System.Core.dll", "System.Drawing.dll", "System.Windows.Forms.dll", "System.IO.Compression.dll", "System.IO.Compression.FileSystem.dll")
    subprocess.run([str(csc), "/nologo", "/codepage:65001", "/target:winexe", "/optimize+", f"/out:{out}", f"/win32icon:{page / 'forge-heart.ico'}", f"/win32manifest:{helper / 'pack/setup.manifest'}", *(f"/r:{r}" for r in refs), *(f"/resource:{p},{n}" for n, p in parts.items()), str(helper / "pack/Setup.cs"), str(facts)], check=True)
    print(out, f"{out.stat().st_size / 1e6:.0f} MB")
finally:
    shutil.rmtree(work, ignore_errors=True)
