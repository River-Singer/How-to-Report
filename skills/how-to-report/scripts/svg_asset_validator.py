"""HTR entry to the one runtime-owned static SVG profile."""
# ppt_runtime resolves its own shared helpers for both source and installed use.
from ppt_runtime import _engine_modules

_engine_modules()
from svg_to_pptx.svg_asset_profile import PROFILE, LIMITS, validate_svg_bytes

__all__ = ["PROFILE", "LIMITS", "validate_svg_bytes"]
