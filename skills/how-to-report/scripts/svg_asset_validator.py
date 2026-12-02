"""HTR entry to the one runtime-owned static SVG profile."""
from pathlib import Path
import sys

_shared = Path(__file__).resolve().parents[2] / "shared/scripts"
if _shared.is_dir():
    sys.path.insert(0, str(_shared))
from ppt_runtime import _engine_modules

_engine_modules()
from svg_to_pptx.svg_asset_profile import PROFILE, LIMITS, validate_svg_bytes

__all__ = ["PROFILE", "LIMITS", "validate_svg_bytes"]
