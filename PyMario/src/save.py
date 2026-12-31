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

# Key under which the progression system stores its section in the save JSON.
PROGRESS_SAVE_KEY = "progress"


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


def load_progress(path: str | Path | None) -> dict:
    """Load the ``progress`` section from save file.

    Returns an empty dict ``{}`` when the file is missing, corrupt, or the
    key is absent — ensuring old saves never crash the game.
    """
    if path is None:
        return {}
    save_path = Path(path).expanduser()
    try:
        if not save_path.is_file():
            return {}
        if save_path.stat().st_size > _MAX_SAVE_BYTES:
            return {}
        with save_path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError, TypeError, UnicodeDecodeError):
        return {}
    if not isinstance(data, dict):
        return {}
    return data.get(PROGRESS_SAVE_KEY, {})


def save_progress(path: str | Path | None, progress_dict: dict) -> bool:
    """Persist a ``progress`` dict into the save file atomically.

    The function reads the existing save (if any), merges the new ``progress``
    data (new keys default, old keys preserved), and writes back atomically.
    Returns ``True`` on success; ``False`` when *path* is ``None`` or on I/O
    error.  The surrounding high-score write is unaffected.
    """
    if path is None:
        return False
    try:
        # Read existing save
        existing = load_high_score(path)  # we only need the file to exist/be valid;
        # but we need the full JSON. Let's re-read raw.
        save_path = Path(path).expanduser()
        if not save_path.is_file():
            # No existing file: create fresh with just progress
            payload: dict = {PROGRESS_SAVE_KEY: progress_dict}
        else:
            # Read full existing JSON
            try:
                with save_path.open("r", encoding="utf-8") as handle:
                    existing_data = json.load(handle)
            except (ValueError, UnicodeDecodeError):
                existing_data = {}
            if not isinstance(existing_data, dict):
                existing_data = {}
            # Merge: keep existing keys, overlay new progress dict
            merged = dict(existing_data)
            merged[PROGRESS_SAVE_KEY] = progress_dict
            payload = merged
        # Atomically write the whole file
        temp_name: str | None = None
        try:
            fd, temp_name = tempfile.mkstemp(
                prefix=f".{save_path.name}.",
                suffix=".tmp",
                dir=str(save_path.parent),
            )
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, indent=2, sort_keys=True)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_name, save_path)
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
    except Exception:  # broad, last resort
        return False
