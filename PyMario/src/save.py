"""Optional JSON high-score persistence with atomic writes.

Saving is deliberately best-effort: missing, corrupt or unwritable save files
must never interrupt gameplay. Callers can pass ``path=None`` to disable disk
access entirely (used by tests and headless tooling).
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

SAVE_VERSION = 1
_MAX_SAVE_BYTES = 64 * 1024


def default_save_path() -> Path:
    """Return the default save location, honouring ``PYMARIO_SAVE_PATH``."""
    override = os.environ.get("PYMARIO_SAVE_PATH")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".pymario_save.json"


def load_high_score(path: str | Path | None) -> int:
    """Read the stored high score, returning 0 on any missing/invalid data."""
    if path is None:
        return 0
    save_path = Path(path).expanduser()
    try:
        if not save_path.is_file():
            return 0
        if save_path.stat().st_size > _MAX_SAVE_BYTES:
            return 0
        with save_path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError, TypeError, UnicodeDecodeError):
        return 0
    if not isinstance(data, dict):
        return 0
    score = data.get("high_score", 0)
    if isinstance(score, bool) or not isinstance(score, int) or score < 0:
        return 0
    return score


def save_high_score(path: str | Path | None, high_score: int) -> bool:
    """Atomically persist *high_score* as JSON; return whether it succeeded.

    The payload is written to a temporary file in the target directory,
    flushed and fsynced, then moved into place with :func:`os.replace`. A crash
    or write error therefore leaves any previous save file intact.
    """
    if path is None:
        return False
    try:
        score = max(0, int(high_score))
    except (TypeError, ValueError):
        return False

    target = Path(path).expanduser()
    payload = {"version": SAVE_VERSION, "high_score": score}
    temp_name: str | None = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(
            prefix=f".{target.name}.",
            suffix=".tmp",
            dir=str(target.parent),
        )
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, target)
        temp_name = None
        return True
    except (OSError, ValueError, TypeError):
        return False
    finally:
        if temp_name is not None:
            try:
                os.unlink(temp_name)
            except OSError:
                pass
