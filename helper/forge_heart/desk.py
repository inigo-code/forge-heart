"""What the helper shows on this PC by itself: its icon by the clock, and the small window while a phone is making something."""
import asyncio
import ctypes
import logging
import threading
from pathlib import Path

from . import window

log = logging.getLogger("desk")
MARK = Path(__file__).parent / "page" / "mark.png"


def in_the_way() -> bool:
    """A game, a film or a talk fills the screen."""
    now = ctypes.c_int()
    ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(now))
    return now.value in (2, 3, 4)


class Desk:
    def __init__(self, store, forge, jobs, port: int, launch, leave):
        self.store, self.forge, self.jobs, self.port, self.launch, self.leave = store, forge, jobs, port, launch, leave
        self.icon = None
        self.state = "off"
        self.busy = False

    def from_phone(self) -> bool:
        def phone(by):
            return bool(by) and by.get("id") != "pc"

        going = ("working",) if self.state == "off" else ("queued", "working")  # with Forge off, what waits may wait for days
        return any(j["state"] in going and phone(j.get("by")) for j in self.jobs.jobs) or (self.state == "starting" and phone(self.forge.by))

    async def run(self) -> None:
        self.loop = asyncio.get_running_loop()
        try:
            self.tray()
        except Exception:
            log.exception("No icon by the clock")
        turn = 0
        while True:
            try:
                if turn % 3 == 0:
                    state = (await self.forge.state())["state"]
                    if state != self.state:
                        self.state = state
                        self.fresh()
                turn += 1
                busy = self.from_phone()
                if busy and not self.busy and self.store.settings.get("corner", True) and not window.in_view(self.port) and not in_the_way():
                    self.launch("corner")
                self.busy = busy
            except Exception:
                log.exception("Looking after the desk")
            await asyncio.sleep(1)

    # The icon by the clock

    def tray(self) -> None:
        import pystray
        from PIL import Image

        for ordinal, value in ((135, 1), (136, None)):  # its menu follows Windows' dark look
            fn = ctypes.windll.uxtheme[ordinal]
            fn(value) if value is not None else fn()
        item, line = pystray.MenuItem, pystray.Menu.SEPARATOR
        self.icon = pystray.Icon("forge-heart", Image.open(MARK).convert("RGBA").resize((64, 64), Image.LANCZOS), "Forge Heart", pystray.Menu(
            item("Open Forge Heart", lambda: self.launch("window"), default=True),
            line,
            item(lambda _: {"off": "Start Forge", "starting": "Stop Forge", "stopping": "Forge is stopping"}.get(self.state, "Stop Forge"), self.power, enabled=lambda _: self.state != "stopping"),
            item("Show the small window", self.corner, checked=lambda _: self.store.settings.get("corner", True)),
            line,
            item("Quit", self.quit),
        ))
        threading.Thread(target=self.icon.run, daemon=True).start()

    def fresh(self) -> None:
        if self.icon:
            self.icon.title = {"on": "Forge Heart, Forge is on", "starting": "Forge Heart, Forge is starting"}.get(self.state, "Forge Heart, Forge is off")
            self.icon.update_menu()

    def power(self) -> None:
        if self.state == "off":
            asyncio.run_coroutine_threadsafe(self.forge.start({"id": "pc", "name": "This PC"}), self.loop)
        else:
            self.loop.run_in_executor(None, self.forge.stop)

    def corner(self) -> None:
        self.store.set("corner", not self.store.settings.get("corner", True))
        self.icon.update_menu()

    def quit(self) -> None:
        window.close(self.port)
        self.end()
        self.leave()

    def end(self) -> None:
        if self.icon:
            icon, self.icon = self.icon, None
            icon.stop()
