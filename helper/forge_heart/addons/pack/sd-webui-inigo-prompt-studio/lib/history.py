"""Append generated prompts for agent review (local-workspace, not Netlify)."""
from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

KEEP = 40
LAST_N = 20

# Forge can overlap generate callbacks with /inigo/history POSTs — serialize writes.
_LOCK = threading.Lock()


def _atomic_write(path: Path, text: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _find_dev_data() -> Path:
    return Path(__file__).resolve().parents[1] / "kept"


_DIR = _find_dev_data()
_JSONL = _DIR / "prompt-history.jsonl"
_LAST = _DIR / "prompt-history-last.json"
_APPLY = _DIR / "inigo-last-apply.json"
_ROLLS = _DIR / "recent-rolls.json"
_APPLY_KEYS = ("prompt", "negative", "chunk_pos", "chunk_neg", "user_pos", "user_neg", "seq", "tab")


def paths() -> dict[str, str]:
    return {"dir": str(_DIR), "jsonl": str(_JSONL), "last": str(_LAST), "apply": str(_APPLY)}


def save_apply(data: dict) -> None:
    """Remember user prefix vs last Inigo chunk so Add-in survives a Forge restart."""
    try:
        ensure()
        slim = {k: data.get(k, "" if k != "seq" else 0) for k in _APPLY_KEYS}
        with _LOCK:
            _atomic_write(_APPLY, json.dumps(slim, ensure_ascii=False, indent=2))
    except OSError as e:
        print(f"[Inigo] apply state write failed ({_APPLY}): {e}")


def load_apply() -> dict:
    try:
        if _APPLY.is_file():
            data = json.loads(_APPLY.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return {k: data.get(k, "" if k != "seq" else 0) for k in _APPLY_KEYS}
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def load_rolls(key: str) -> list[str]:
    """Recent pose and place keys, so a Forge restart does not repeat the last roll."""
    try:
        if _ROLLS.is_file():
            data = json.loads(_ROLLS.read_text(encoding="utf-8"))
            val = data.get(key) if isinstance(data, dict) else None
            if isinstance(val, list):
                return [str(x) for x in val if x][-40:]
    except (OSError, json.JSONDecodeError):
        pass
    return []


def save_rolls(key: str, values: list[str]) -> None:
    try:
        ensure()
        data: dict = {}
        if _ROLLS.is_file():
            try:
                cur = json.loads(_ROLLS.read_text(encoding="utf-8"))
                if isinstance(cur, dict):
                    data = cur
            except json.JSONDecodeError:
                data = {}
        data[key] = [str(x) for x in values if x][-40:]
        with _LOCK:
            _atomic_write(_ROLLS, json.dumps(data, ensure_ascii=False))
    except OSError as e:
        print(f"[Inigo] roll memory write failed ({_ROLLS}): {e}")


def ensure() -> Path:
    """Create last.json even before the first generate (so agents can find it)."""
    _DIR.mkdir(parents=True, exist_ok=True)
    if not _LAST.is_file():
        _LAST.write_text(
            json.dumps({"updated": 0, "count": 0, "prompts": []}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    if not _JSONL.is_file():
        _JSONL.write_text("", encoding="utf-8")
    return _LAST


def recent_prompt_texts(n: int = KEEP) -> list[str]:
    """Newest prompts first, including rows that have already left last.json."""
    ensure()
    try:
        lines = [ln for ln in _JSONL.read_text(encoding="utf-8").splitlines() if ln.strip()]
    except OSError:
        return []
    out: list[str] = []
    for ln in reversed(lines[-n:]):
        try:
            row = json.loads(ln)
        except json.JSONDecodeError:
            continue
        prompt = str(row.get("prompt") or "").strip()
        if prompt:
            out.append(prompt)
    return out


def read_last(n: int = LAST_N) -> list[dict]:
    ensure()
    try:
        data = json.loads(_LAST.read_text(encoding="utf-8"))
        return list(data.get("prompts") or [])[:n]
    except (OSError, json.JSONDecodeError):
        return []


def record(*, prompt: str, negative: str = "", mode: str = "sfw", character: str = "", source: str = "extension") -> None:
    if not (prompt or "").strip():
        return
    try:
        ensure()
        row = {
            "ts": int(datetime.now(timezone.utc).timestamp() * 1000),
            "source": source,
            "mode": mode or "sfw",
            "prompt": prompt.strip(),
            "negative": (negative or "").strip(),
            "character": character or "",
        }
        with _LOCK:
            with _JSONL.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            lines = [ln for ln in _JSONL.read_text(encoding="utf-8").splitlines() if ln.strip()]
            if len(lines) > KEEP:
                _atomic_write(_JSONL, "\n".join(lines[-KEEP:]) + "\n")
                lines = lines[-KEEP:]
            last = []
            for ln in reversed(lines[-LAST_N:]):
                try:
                    last.append(json.loads(ln))
                except json.JSONDecodeError:
                    continue
            _atomic_write(
                _LAST,
                json.dumps({"updated": row["ts"], "count": len(last), "prompts": last}, ensure_ascii=False, indent=2),
            )
    except OSError as e:
        print(f"[Inigo] history write failed ({_LAST}): {e}")


# Create the file as soon as Forge (or an audit) imports this module.
try:
    ensure()
except OSError as e:
    print(f"[Inigo] history ensure failed: {e}")
