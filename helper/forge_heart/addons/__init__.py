"""Extras for one particular Forge extension each. A public copy of the helper can ship without any of these files:
the phone still shows the extension's own controls, just not a screen made for it."""
from __future__ import annotations

import importlib
import pkgutil


def load(forge) -> list:
    found = [importlib.import_module(f"{__name__}.{m.name}") for m in pkgutil.iter_modules(__path__)]
    return [m.Addon(forge) for m in found if hasattr(m, "Addon")]  # packed, the folder beside one is listed as well


class Base:
    name = ""
    packed: dict | None = None  # the extension itself, when it comes with the app: id, name, about, folder, quiet

    def __init__(self, forge):
        self.forge = forge

    def routes(self) -> list[tuple]:
        """(method, path, handler), reached at /fh/addon/<name>/<path> by a paired phone while Forge is on."""
        return []

    async def before_job(self, payload: dict):
        """Runs before a job starts. Returns something to call when it has ended, or None."""
        return None
