"""Reaching this PC from outside the house: puts the official Tailscale on it, opens its sign-in, and says how it's going."""
import asyncio
import contextlib
import json
import logging
import os
import platform
import subprocess
import webbrowser
from pathlib import Path

import httpx

from .downloads import Trouble, fetch

log = logging.getLogger("away")
SITE = "https://pkgs.tailscale.com/stable/"
HOME = Path(os.environ.get("ProgramFiles", "C:\\Program Files")) / "Tailscale"
QUIET = subprocess.CREATE_NO_WINDOW
PHONES = ("android", "iOS")


def signed_by_them(file: Path) -> bool:
    """Windows vouches for the file, and it is Tailscale's own signature."""
    ask = "$s = Get-AuthenticodeSignature -LiteralPath $env:FH_FILE; if ($s.Status -eq 'Valid') { $s.SignerCertificate.Subject }"
    shell = Path(os.environ.get("SystemRoot", "C:\\Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    env = {**os.environ, "FH_FILE": str(file)}
    env.pop("PSModulePath", None)  # another PowerShell's own modules would get in its way
    r = subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-Command", ask], env=env, capture_output=True, text=True, timeout=60, creationflags=QUIET)
    return "O=Tailscale Inc." in r.stdout


class Away:
    def __init__(self, folder: Path):
        self.folder = folder
        self.task: asyncio.Task | None = None
        self.doing = self.problem = ""
        self.done = self.total = 0

    @property
    def exe(self) -> Path:
        return HOME / "tailscale.exe"

    async def ask(self, *words: str) -> str:
        p = await asyncio.create_subprocess_exec(str(self.exe), *words, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=QUIET)
        try:
            return (await asyncio.wait_for(p.communicate(), 8))[0].decode("utf-8", "replace")
        except TimeoutError:
            with contextlib.suppress(ProcessLookupError):
                p.kill()
            return ""

    async def raw(self) -> dict:
        try:
            return json.loads(await self.ask("status", "--json"))
        except (OSError, ValueError):
            return {}

    async def state(self) -> dict:
        out = {"state": "none", "doing": self.doing, "problem": self.problem, "done": self.done, "total": self.total, "account": None, "phones": []}
        if self.exe.is_file() and self.doing not in ("download", "install"):
            s = await self.raw()
            me = s.get("Self") or {}
            out["state"] = {"Running": "on", "Stopped": "paused", "NeedsLogin": "signed-out", "NeedsMachineAuth": "waiting", "NoState": "starting", "Starting": "starting"}.get(s.get("BackendState"), "starting")
            if out["state"] in ("on", "paused"):
                out["account"] = ((s.get("User") or {}).get(str(me.get("UserID"))) or {}).get("LoginName")
                out["phones"] = [{"name": str(p.get("DNSName") or p.get("HostName") or "").split(".")[0].replace("-", " "), "on": bool(p.get("Online"))} for p in (s.get("Peer") or {}).values() if p.get("OS") in PHONES]
        return out

    def begin(self, work, what: str) -> None:
        if self.task and not self.task.done():
            return
        self.doing, self.problem, self.done, self.total = what, "", 0, 0

        async def go():
            try:
                await work()
            except Trouble as e:
                self.problem = e.code
            except httpx.HTTPError:
                self.problem = "offline"
            except Exception:
                log.exception("Tailscale")
                self.problem = "unknown"
            finally:
                self.doing = ""

        self.task = asyncio.create_task(go())

    async def get(self) -> Path:
        kind = {"AMD64": "amd64", "ARM64": "arm64"}.get(platform.machine().upper(), "x86")
        async with httpx.AsyncClient(headers={"User-Agent": "ForgeHeart/1.0"}) as http:
            name = (await http.get(SITE, params={"mode": "json"}, timeout=30, follow_redirects=True)).raise_for_status().json()["MSIs"][kind]

            def tick(done, total):
                self.done, self.total = done, total

            file = await fetch(http, SITE + Path(name).name, self.folder / Path(name).name, tick=tick)
        if not await asyncio.to_thread(signed_by_them, file):
            file.unlink(missing_ok=True)
            raise Trouble("damaged")
        return file

    async def install(self) -> None:
        file = await self.get()
        self.doing = "install"  # Windows asks for permission now, in Tailscale's name
        try:
            p = await asyncio.create_subprocess_exec("msiexec.exe", "/i", str(file), "/passive", "/norestart", "TS_NOLAUNCH=1")
            code = await p.wait()
        finally:
            with contextlib.suppress(OSError):
                file.unlink()
        if code in (1602, 1223, 1625):
            raise Trouble("not-allowed-here")
        if code not in (0, 1641, 3010) or not self.exe.is_file():
            raise Trouble("unknown")
        await self.sign_in()

    async def sign_in(self) -> None:
        """Its sign-in page opens in the browser. Nothing typed there passes through here."""
        self.doing = "sign-in"
        window = HOME / "tailscale-ipn.exe"
        if window.is_file():  # its icon by the clock keeps the connection up
            subprocess.Popen([str(window)], creationflags=QUIET)
        for _ in range(20):
            if (await self.raw()).get("BackendState") not in (None, "NoState"):
                break
            await asyncio.sleep(0.5)
        if (await self.raw()).get("BackendState") == "Running":
            return
        going = await asyncio.create_subprocess_exec(str(self.exe), "up", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=QUIET)
        opened = False
        try:
            for _ in range(600):  # ten minutes to sign in
                s = await self.raw()
                if s.get("BackendState") == "Running":
                    return
                url = str(s.get("AuthURL") or "")
                if not opened and url.startswith("https://login.tailscale.com/"):
                    opened = True
                    await asyncio.to_thread(webbrowser.open, url)
                await asyncio.sleep(1)
            raise Trouble("not-signed-in")
        finally:
            if going.returncode is None:
                with contextlib.suppress(ProcessLookupError):
                    going.kill()
