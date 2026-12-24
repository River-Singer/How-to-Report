"""HTR entry to runtime-owned static and illustration SVG profiles."""
# ppt_runtime resolves its own shared helpers for both source and installed use.
from ppt_runtime import _engine_modules

_engine_modules()
from svg_to_pptx.svg_asset_profile import (
    ILLUSTRATION_LIMITS,
    ILLUSTRATION_PROFILE,
    LIMITS,
    PROFILE,
    validate_svg_bytes,
)

SUPPORTED_PROFILES = frozenset({PROFILE, ILLUSTRATION_PROFILE})

__all__ = [
    "PROFILE",
    "ILLUSTRATION_PROFILE",
    "LIMITS",
    "ILLUSTRATION_LIMITS",
    "SUPPORTED_PROFILES",
    "validate_svg_bytes",
]
