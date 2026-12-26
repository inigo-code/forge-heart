"""The packed app's place on this PC: the Start menu, starting with Windows, letting phones in, and leaving again without a trace.
From the project folder, setup.ps1 does this instead."""
from __future__ import annotations

import base64
import ctypes
import json
import os
import re
import shutil
import subprocess
import sys
import time
import winreg
from pathlib import Path

from . import VERSION

NAME, KEY, QUIET = "Forge Heart", "ForgeHeart", subprocess.CREATE_NO_WINDOW
PACKED = getattr(sys, "frozen", False)
EXE = Path(sys.executable)
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
GONE = rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{KEY}"
SHELL = Path(os.environ.get("SystemRoot", "C:\\Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
MENU = Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs" / f"{NAME}.lnk"


def powershell(text: str, **env) -> subprocess.CompletedProcess:
    around = {k: v for k, v in os.environ.items() if k != "PSModulePath"} | {k: str(v) for k, v in env.items()}
    return subprocess.run([str(SHELL), "-NoProfile", "-NonInteractive", "-EncodedCommand", coded(text)], env=around, capture_output=True, text=True, timeout=120, creationflags=QUIET)


def coded(text: str) -> str:
    return base64.b64encode(text.encode("utf-16-le")).decode()


# Starting with Windows. It shows in Task Manager's own list of what starts, where it can be turned off as well.
def starts() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as k:
            return str(EXE).lower() in winreg.QueryValueEx(k, KEY)[0].lower()
    except OSError:
        return False


def start_with_windows(on: bool) -> None:
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as k:
        if on:
            winreg.SetValueEx(k, KEY, 0, winreg.REG_SZ, f'"{EXE}" helper')
        else:
            try:
                winreg.DeleteValue(k, KEY)
            except FileNotFoundError:
                pass


# Letting phones in
def rule(port: int) -> str:
    """Only the home network and Tailscale's own range can reach it. Windows blocks a program for good when its own question
    about it was closed, and that would win over this, so such a block goes."""
    return (f"$ErrorActionPreference = 'Stop'; Get-NetFirewallRule -DisplayName '{NAME}' -ErrorAction SilentlyContinue | Remove-NetFirewallRule; "
            f"New-NetFirewallRule -DisplayName '{NAME}' -Direction Inbound -Action Allow -Protocol TCP -LocalPort {int(port)} -RemoteAddress LocalSubnet,100.64.0.0/10 -Profile Any | Out-Null; "
            f"Get-NetFirewallApplicationFilter -Program '{str(EXE).replace(chr(39), chr(39) * 2)}' -ErrorAction SilentlyContinue | Get-NetFirewallRule | Where-Object Action -eq Block | Remove-NetFirewallRule")


def as_admin(script: str) -> bool:
    """Windows asks. True when it was allowed and worked."""
    r = powershell(f"try {{ $p = Start-Process -FilePath $env:FH_SHELL -Verb RunAs -Wait -PassThru -WindowStyle Hidden -ArgumentList '-NoProfile','-EncodedCommand','{coded(script)}'; exit $p.ExitCode }} catch {{ exit 5 }}", FH_SHELL=SHELL)
    return r.returncode == 0


def let_in(port: int) -> bool:
    return as_admin(rule(port))


# Moving in
def before() -> Path | None:
    """Where the version that ran from its project folder keeps its things."""
    r = subprocess.run(["schtasks", "/query", "/tn", NAME, "/xml"], capture_output=True, creationflags=QUIET)
    text = r.stdout.decode("utf-16" if r.stdout[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8", "replace") if not r.returncode else ""
    if m := re.search(r"<WorkingDirectory>(.*?)</WorkingDirectory>", text):
        folder = Path(m[1].replace("&amp;", "&")) / "data"
        return folder if (folder / "settings.json").is_file() else None
    return None


KEEP = ("window", "tools", "*.log", "*.tmp", "tags")


def carry_over(old: Path, new: Path) -> bool:
    """Paired phones, the queue and every choice, copied. The old ones stay where they are."""
    if (new / "settings.json").exists() or old.resolve() == new.resolve():
        return False
    shutil.copytree(old, new, ignore=shutil.ignore_patterns(*KEEP), dirs_exist_ok=True)
    return True


def settle(data: Path, stop) -> None:
    """After the files are in place. Running it again does no harm."""
    if old := before():
        subprocess.run(["schtasks", "/end", "/tn", NAME], capture_output=True, creationflags=QUIET)
        stop()
        carry_over(old, data)
        subprocess.run(["schtasks", "/delete", "/tn", NAME, "/f"], capture_output=True, creationflags=QUIET)
    settings = data / "settings.json"
    if not settings.exists():  # phones come in once Windows has been asked, not before
        data.mkdir(parents=True, exist_ok=True)
        settings.write_text(json.dumps({"host": "127.0.0.1"}), encoding="utf-8")
    fresh = not installed()
    powershell("$s = (New-Object -ComObject WScript.Shell).CreateShortcut($env:FH_LINK); $s.TargetPath = $env:FH_EXE; $s.Arguments = ''; $s.WorkingDirectory = Split-Path $env:FH_EXE; "
               "$s.IconLocation = $env:FH_EXE; $s.Description = 'Make pictures with Forge Neo'; $s.Save()", FH_LINK=MENU, FH_EXE=EXE)
    if fresh:
        start_with_windows(True)
    size = sum(f.stat().st_size for f in EXE.parent.rglob("*") if f.is_file()) // 1024
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, GONE) as k:
        for n, v in {"DisplayName": NAME, "DisplayVersion": VERSION, "DisplayIcon": str(EXE), "InstallLocation": str(EXE.parent), "UninstallString": f'"{EXE}" goodbye'}.items():
            winreg.SetValueEx(k, n, 0, winreg.REG_SZ, v)
        for n, v in {"EstimatedSize": size, "NoModify": 1, "NoRepair": 1}.items():
            winreg.SetValueEx(k, n, 0, winreg.REG_DWORD, v)


def installed() -> bool:
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CURRENT_USER, GONE))
        return True
    except OSError:
        return False


def goodbye(data: Path, stop) -> None:
    """From Windows' own list of apps. Forge, its models and every picture stay."""
    if ctypes.windll.user32.MessageBoxW(None, "Forge, your models and your pictures stay where they are.", f"Remove {NAME}?", 0x4 | 0x20 | 0x100 | 0x10000) != 6:
        return
    stop()
    start_with_windows(False)
    (data / "civitai.key").unlink(missing_ok=True)  # a key has no business staying behind
    MENU.unlink(missing_ok=True)
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, GONE)
    except OSError:
        pass
    here = EXE.parent
    if (here / "_internal").is_dir():  # only ever its own folder
        cmd = Path(os.environ.get("SystemRoot", "C:\\Windows")) / "System32/cmd.exe"  # once this has closed, its folder can go
        subprocess.Popen(f'"{cmd}" /d /s /c "ping -n 4 127.0.0.1 >nul & rd /s /q "{here}""', cwd=here.parent, creationflags=QUIET)


def stop_others(port: int) -> None:
    """Ends this app's own running parts, and nothing else."""
    import psutil

    from .window import close

    close(port)
    mine = [p for p in psutil.process_iter(["exe", "pid"]) if p.info["exe"] and os.path.normcase(p.info["exe"]) == os.path.normcase(str(EXE)) and p.pid not in (os.getpid(), os.getppid())] if PACKED else []
    for p in mine:
        try:
            p.terminate()
        except psutil.Error:
            pass
    psutil.wait_procs(mine, timeout=8)
    for _ in range(40):  # until the port is free
        if not any(c.laddr.port == port and c.status == "LISTEN" for c in psutil.net_connections("tcp")):
            return
        time.sleep(0.25)
