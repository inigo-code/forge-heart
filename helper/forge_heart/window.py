"""The app's own window, and the small one in the corner. Each runs by itself: closing it leaves the helper, and your phone, as they were."""
import ctypes
import json
import logging
import os
import threading
import time
from ctypes import wintypes as w
from pathlib import Path

from .store import DATA, read_json, write_json

log = logging.getLogger("window")
ICON = Path(__file__).parent / "page" / "forge-heart.ico"
KEPT = DATA / "window.json"
NIGHT = {"bar": "#16202a", "ink": "#eef2f4", "night": True}
CARD, EDGE = 380, 12

user, dwm = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("dwmapi")
user.GetPropW.restype, user.GetPropW.argtypes = w.HANDLE, [w.HWND, w.LPCWSTR]
user.SetPropW.argtypes = [w.HWND, w.LPCWSTR, w.HANDLE]
user.SetWindowPos.argtypes = [w.HWND, w.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.UINT]
user.FindWindowW.restype, user.FindWindowW.argtypes = w.HWND, [w.LPCWSTR, w.LPCWSTR]
user.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
for name in ("IsIconic", "IsWindowVisible", "SetForegroundWindow", "GetDpiForWindow"):
    getattr(user, name).argtypes = [w.HWND]
user.ShowWindow.argtypes = [w.HWND, ctypes.c_int]
user.GetWindowLongW.argtypes, user.SetWindowLongW.argtypes = [w.HWND, ctypes.c_int], [w.HWND, ctypes.c_int, ctypes.c_long]
dwm.DwmSetWindowAttribute.argtypes = [w.HWND, w.DWORD, ctypes.c_void_p, w.DWORD]
EACH = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
user.EnumWindows.argtypes = [EACH, w.LPARAM]


def mark(kind: str, port: int) -> str:
    return f"ForgeHeart.{kind}.{port}"


def find(kind: str, port: int) -> int:
    """The window that is open already. Its title alone could also be a folder's."""
    hit = []

    @EACH
    def look(hwnd, _):
        if user.GetPropW(hwnd, mark(kind, port)):
            hit.append(hwnd)
        return not hit

    user.EnumWindows(look, 0)
    return hit[0] if hit else 0


def in_view(port: int) -> bool:
    hwnd = find("window", port)
    return bool(hwnd) and not user.IsIconic(hwnd) and bool(user.IsWindowVisible(hwnd))


def close(port: int) -> None:
    for kind in ("window", "corner"):
        if hwnd := find(kind, port):
            user.PostMessageW(hwnd, 0x0010, 0, 0)


def dress(hwnd: int, look: dict) -> None:
    """The title bar in the page's own colours, so the window is one piece."""
    def put(what: int, value: int):
        v = ctypes.c_int(value)
        dwm.DwmSetWindowAttribute(hwnd, what, ctypes.byref(v), 4)

    def colour(text: str) -> int:
        return int(text[5:7] + text[3:5] + text[1:3], 16)

    put(20, int(bool(look.get("night", True))))
    put(35, colour(look["bar"]))
    put(36, colour(look["ink"]))
    put(34, colour(look["bar"]))


def work_area() -> tuple[int, int, int, int]:
    r = w.RECT()
    user.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0)
    return r.left, r.top, r.right, r.bottom


class Shell:
    """What the page may ask of the window it is in."""

    def __init__(self, kind: str, port: int, launch):
        self.kind, self.port, self.launch = kind, port, launch
        self.kept = read_json(KEPT, {})
        self.look = {**NIGHT, **self.kept.get("look", {})}
        self.form = None
        self.shown = False

    def ready(self, form) -> None:
        """On the window's own thread, just before it is shown."""
        self.form = form
        self.hwnd = hwnd = form.Handle.ToInt32()
        user.SetPropW(hwnd, mark(self.kind, self.port), 1)
        self.scale = user.GetDpiForWindow(hwnd) / 96
        dress(hwnd, self.look)
        import System.Windows.Forms as F
        from System.Drawing import Point, Rectangle, Size

        if self.kind == "corner":
            # Waits below the screen until it has something to show: a hidden page would stand still.
            form.StartPosition = F.FormStartPosition.Manual
            form.Location = Point(0, work_area()[3] + 4000)
            # On top, never in the taskbar, and never taking the keyboard.
            user.SetWindowLongW(hwnd, -20, (user.GetWindowLongW(hwnd, -20) | 0x08000088) & ~0x00040000)
            v = ctypes.c_int(2)
            dwm.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(v), 4)
            return
        at, area = self.kept.get("at"), work_area()
        if at:
            r = Rectangle(*at)
            if any(s.WorkingArea.IntersectsWith(Rectangle(r.X + 40, r.Y, max(1, r.Width - 80), 40)) for s in F.Screen.AllScreens):
                form.StartPosition = F.FormStartPosition.Manual
                form.Location, form.Size = Point(r.X, r.Y), Size(r.Width, r.Height)
        if self.kept.get("full", (area[2] - area[0]) / self.scale < 1700):
            form.WindowState = F.FormWindowState.Maximized
        form.FormClosing += lambda *_: self.keep()

    def keep(self) -> None:
        import System.Windows.Forms as F

        f = self.form
        r = f.Bounds if f.WindowState == F.FormWindowState.Normal else f.RestoreBounds
        self.kept.update(at=[r.X, r.Y, r.Width, r.Height], full=f.WindowState == F.FormWindowState.Maximized)
        write_json(KEPT, self.kept)

    def heard(self, m: dict) -> None:
        if m.get("bar"):
            look = {k: m[k] for k in ("bar", "ink", "night") if k in m}
            if look != self.look:
                self.look = look
                dress(self.hwnd, look)
                if self.kind == "window":
                    self.kept["look"] = look
                    write_json(KEPT, self.kept)
        if m.get("height") and self.kind == "corner":
            self.rise(int(m["height"]))
        if m.get("do") == "open":
            self.launch("window")
            self.form.Close()
        elif m.get("do") == "close":
            self.sink()

    def move(self, start: float, end: float, height: int, then=None) -> None:
        _, _, right, _ = work_area()
        width = round(CARD * self.scale)
        x = right - width - round(EDGE * self.scale)
        bar = user.FindWindowW("Shell_TrayWnd", None)  # it comes out from behind the taskbar

        def go():
            began, took = time.perf_counter(), 0.24
            while True:
                t = min(1.0, (time.perf_counter() - began) / took)
                y = start + (end - start) * (1 - (1 - t) ** 4)
                user.SetWindowPos(self.hwnd, bar if t < 1 else -1, x, round(y), width, height, 0x4010)
                if t >= 1:
                    break
                time.sleep(1 / 90)
            if then:
                then()

        threading.Thread(target=go, daemon=True).start()

    def rise(self, height: int) -> None:
        self.height = h = round(height * self.scale)
        bottom = work_area()[3]
        end = bottom - h - round(EDGE * self.scale)
        if self.shown:
            return self.move(end, end, h)
        self.shown = True
        user.SetWindowPos(self.hwnd, -1, work_area()[2] - round((CARD + EDGE) * self.scale), bottom, round(CARD * self.scale), h, 0x0010)
        user.ShowWindow(self.hwnd, 8)  # shown, without being switched to
        self.move(bottom, end, h)

    def sink(self) -> None:
        bottom = work_area()[3]
        self.move(bottom - self.height - round(EDGE * self.scale), bottom, self.height, then=lambda: user.PostMessageW(self.hwnd, 0x0010, 0, 0))


def run(kind: str, port: int, launch) -> None:
    """Opens one of the two windows and returns once it is closed."""
    if hwnd := find(kind, port):
        if kind == "window":
            if user.IsIconic(hwnd):
                user.ShowWindow(hwnd, 9)
            user.SetForegroundWindow(hwnd)
        return
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("HeartApps.ForgeHeart")
    import webview
    from webview.platforms import edgechromium, winforms

    shell = Shell(kind, port, launch)
    Chrome, Form = edgechromium.EdgeChrome, winforms.BrowserView.BrowserForm
    began, heard = Chrome.on_webview_ready, Chrome.on_script_notify

    def on_ready(self, sender, args):
        began(self, sender, args)
        if args.IsSuccess:
            s = sender.CoreWebView2.Settings
            s.AreDefaultContextMenusEnabled = True  # copy, paste and spelling
            s.IsGeneralAutofillEnabled = s.IsPasswordAutosaveEnabled = False
            s.IsZoomControlEnabled = kind == "window"
            s.IsBuiltInErrorPageEnabled = False

    def on_notify(self, sender, args):
        try:
            m = json.loads(args.get_WebMessageAsJson())
        except ValueError:
            return
        if isinstance(m, dict):
            if isinstance(m.get("fh"), dict):
                try:
                    shell.heard(m["fh"])
                except Exception:
                    log.exception("The page asked for something that didn't work")
            return
        heard(self, sender, args)

    Chrome.on_webview_ready, Chrome.on_script_notify = on_ready, on_notify
    first = []

    def theme(self):  # called at the end of making the window, and whenever Windows changes its look
        if not first:
            first.append(1)
            shell.ready(self)
        else:
            dress(shell.hwnd, shell.look)

    Form.update_title_bar_theme = theme
    if kind == "corner":
        class Card(Form):
            TopMost = property(lambda self: True, lambda self, on: None)  # setting it, to either, switches to the window

            def Show(self):  # the usual way hands every new window the keyboard
                user.ShowWindow(shell.hwnd, 8)
                self.shown.set()

            def on_shown(self, *_):
                pass

        winforms.BrowserView.BrowserForm = Card
    # Repainting from nothing shows as a white flash when a window comes back.
    os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = "--disable-features=ElasticOverscroll,CalculateNativeWinOcclusion --disable-backgrounding-occluded-windows --disk-cache-size=83886080"
    webview.settings["ALLOW_DOWNLOADS"] = True
    page = f"http://127.0.0.1:{port}/"
    common = {"text_select": True, "zoomable": True, "background_color": "#1c2833" if shell.look.get("night", True) else "#e4e9ec"}
    if kind == "window":
        webview.create_window("Forge Heart", page, width=1360, height=840, min_size=(1080, 640), **common)
    else:  # setting a smallest size would switch to the window too
        webview.create_window("Forge Heart", page + "?corner", width=CARD, height=136, min_size=(0, 0), resizable=False, frameless=True, easy_drag=False, focus=False, **common)
    webview.start(gui="edgechromium", icon=str(ICON), private_mode=False, storage_path=str(DATA / "window"))
