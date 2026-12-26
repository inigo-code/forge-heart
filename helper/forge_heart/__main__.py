"""`helper` answers the phone and the window. `window` opens the app, starting the helper first if it isn't running. `corner` is the small window.
`settle` and `goodbye` are for the packed app: moving in after its files are in place, and moving out."""
import logging
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from .store import DATA, DEFAULTS, read_json

now = {**DEFAULTS, **read_json(DATA / "settings.json", {})}
port = now["port"]
PACKED = getattr(sys, "frozen", False)


def launch(what: str) -> None:
    """Another part of the app, in a program of its own."""
    quiet = subprocess.STARTUPINFO(dwFlags=subprocess.STARTF_USESHOWWINDOW, wShowWindow=4 if what == "corner" else 1)  # 4 is shown, without being switched to
    subprocess.Popen([sys.executable, *([] if PACKED else ["-m", "forge_heart"]), what], cwd=None if PACKED else Path(__file__).resolve().parents[1], creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP, startupinfo=quiet)


def running() -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/fh/hello", timeout=2) as r:
            return b"forge-heart-helper" in r.read()
    except OSError:
        return False


def speak() -> None:
    """Without a console, what goes wrong is kept in a file."""
    DATA.mkdir(parents=True, exist_ok=True)
    if sys.stdout is None:
        path = DATA / "helper.log"
        if path.exists() and path.stat().st_size > 1_000_000:
            path.replace(path.with_suffix(".old.log"))
        sys.stdout = sys.stderr = open(path, "a", encoding="utf-8", buffering=1)
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(name)s: %(message)s")


def show(kind: str) -> None:
    speak()
    if not running():
        # The task starts it outside this window's life; without one, it's started here.
        if PACKED or os.environ.get("FORGE_HEART_DATA") or subprocess.run(["schtasks", "/run", "/tn", "Forge Heart"], creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True).returncode:
            launch("helper")
        for _ in range(60):
            if running():
                break
            time.sleep(0.25)
    from . import window

    window.run(kind, port, launch)


def serve() -> None:
    speak()
    logging.getLogger("httpx").setLevel(logging.WARNING)
    # One that is just closing still answers for a moment. Giving up then would leave none running.
    for _ in range(20):
        if not running():
            break
        time.sleep(0.5)
    else:
        return print("The helper is already running.")
    import uvicorn

    from . import server

    # Closing a connection after the default 5 seconds drops a phone that paused, just as it asks again.
    it = uvicorn.Server(uvicorn.Config(server.app, host=os.environ.get("FORGE_HEART_HOST") or now["host"], port=port, access_log=False, server_header=False, log_level="warning", timeout_keep_alive=75, timeout_graceful_shutdown=3))
    server.at_the_desk(port, launch, lambda: setattr(it, "should_exit", True))
    server.host = it.config.host
    it.run()


def main() -> None:
    what = next((a for a in sys.argv[1:] if not a.startswith("-")), "window" if PACKED else "helper")
    if what in ("window", "open"):
        show("window")
    elif what == "corner":
        show("corner")
    elif what in ("settle", "goodbye") and PACKED:
        from . import place

        speak()
        place.settle(DATA, lambda: place.stop_others(port)) if what == "settle" else place.goodbye(DATA, lambda: place.stop_others(port))
    else:
        serve()


def start() -> None:
    """The packed app's way in. What went wrong is kept in the log, and the window says so in a sentence."""
    speak()
    try:
        main()
    except Exception:
        logging.exception("Forge Heart ended")
        if any(a in ("helper", "corner", "settle") for a in sys.argv[1:]):
            sys.exit(1)
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, "Restart the PC, then open it again.", "Forge Heart couldn’t open", 0x10)
        sys.exit(1)


if __name__ == "__main__":
    main()
