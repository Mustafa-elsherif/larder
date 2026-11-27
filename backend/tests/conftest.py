import sys
from pathlib import Path

# Ensure the repository root is importable as `backend.app...`.
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
