"""Stay / Enable flags that must survive Gradio arg drops and JS races."""
from __future__ import annotations

import json
from pathlib import Path

from .history import _DIR, ensure


_PREFS = _DIR / "inigo-prefs.json"


def prefs_path() -> Path:
    return _PREFS


def load_prefs() -> dict:
    try:
        if _PREFS.is_file():
            data = json.loads(_PREFS.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return {
                    "stay": bool(data.get("stay")),
                    "enabled": bool(data.get("enabled", True)),
                }
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def save_prefs(*, stay=None, enabled=None) -> dict:
    data = load_prefs() or {"stay": False, "enabled": True}
    if stay is not None:
        data["stay"] = bool(stay)
    if enabled is not None:
        data["enabled"] = bool(enabled)
    try:
        ensure()
        _PREFS.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError as e:
        print(f"[Inigo] prefs write failed ({_PREFS}): {e}")
    return data


def stay_is_on(ui_val, last_stay, disk_stay) -> bool:
    """Stay if the checkbox, last JS toggle, or disk says so.

    Gradio AlwaysVisible often drops script args (ui_val false). A Generate-time
    JS read can also post false. Disk + last toggle keep the user's click.
    """
    return bool(ui_val) or bool(last_stay) or bool(disk_stay)


def enabled_is_on(ui_val, last_enabled=None, disk_enabled=None) -> bool:
    """A recorded uncheck stays off. A lone False while still recorded on is a drop.

    Gradio AlwaysVisible often delivers False for a checkbox that is still
    checked. Treating every False as off disabled Inigo at random. A real
    uncheck is saved by the checkbox change and by the JS listener, so disk
    or the last toggle is False before Generate. That recorded off wins.
    An explicit True from the checkbox wins over a stale saved off.
    """
    if ui_val is True:
        return True
    recorded_off = last_enabled is False or disk_enabled is False
    if recorded_off:
        return False
    if ui_val is False:
        return True
    if last_enabled is not None:
        return bool(last_enabled)
    if disk_enabled is not None:
        return bool(disk_enabled)
    return True
