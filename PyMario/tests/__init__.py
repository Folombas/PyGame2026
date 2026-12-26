"""Unit test suite for PyMario."""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Force SDL's dummy drivers so the suite runs on headless machines and CI.
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))
