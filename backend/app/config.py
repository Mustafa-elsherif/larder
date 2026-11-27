"""Runtime configuration, read from the environment only.

No secret is ever hard-coded or logged. The Gemini key, when present, enables the
hosted assistant backend; without it the service falls back to a local grounded
responder, so the API works the same with or without a key.
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = Path(os.environ.get("LARDER_ARTIFACTS", ROOT / "artifacts"))
DATA = Path(os.environ.get("LARDER_DATA", ROOT.parent / "data"))

# Comma separated list of allowed browser origins for CORS. "*" by default so the
# static GitHub Pages site can call a self-hosted backend out of the box.
ALLOWED_ORIGINS = [
    o.strip() for o in os.environ.get("LARDER_ALLOWED_ORIGINS", "*").split(",") if o.strip()
]

# Assistant backend. The key lives in the environment; it is never returned to the
# client and never written to disk or logs.
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash").strip()
GEMINI_TIMEOUT = float(os.environ.get("GEMINI_TIMEOUT", "20"))

APP_NAME = "Larder"
APP_VERSION = "1.0.0"
