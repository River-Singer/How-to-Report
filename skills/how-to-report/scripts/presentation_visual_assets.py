"""Project-local visual declarations and observed, immutable SVG/PNG bytes."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path, PureWindowsPath
import re

from svg_asset_validator import (
    ILLUSTRATION_LIMITS,
    ILLUSTRATION_PROFILE,
    LIMITS,
    PROFILE,
    SUPPORTED_PROFILES,
    validate_svg_bytes,
)
from svg_to_pptx.pptx_package.media import render_svg_bytes
from run_store import no_links


def _hash(raw):
    return hashlib.sha256(raw).hexdigest()


def _json_hash(value):
    return _hash(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())


def _object(value, required, optional=()):
    if not isinstance(value, dict) or not set(required) <= set(value) or set(value) - set(required) - set(optional):
        raise ValueError("visual asset object has missing or unknown fields")


def _text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("visual asset requires nonempty text")


def _relative(value):
    _text(value)
    p = Path(value)
    if p.is_absolute() or PureWindowsPath(value).drive or any(x in value for x in (":", "\x00", "\\")) or ".." in p.parts or value.startswith("/"):
        raise ValueError("visual asset path must be a relative local path without traversal")
    if p.suffix.lower() != ".svg":
        raise ValueError("visual asset requires an SVG file")
    return p


def visual_items(document):
    """Validate only the opt-in declaration; no files, state or model calls."""
    assets = document.get("assets", {})
    if not isinstance(assets, dict) or "visual" not in assets:
        return {}
    declaration = assets["visual"]
    _object(declaration, {"version", "items"})
    if declaration["version"] != "0.1" or not isinstance(declaration["items"], list):
        raise ValueError("visual assets require version 0.1 and items array")
    items, paths = {}, {}
    for item in declaration["items"]:
        _object(item, {"id", "version", "type", "path", "sha256", "media_type", "profile",
                       "editability_target", "alt_text", "source", "request"})
        for key in ("id", "type", "sha256", "media_type", "profile", "editability_target", "alt_text"):
            _text(item[key])
        if item["id"] in items or type(item["version"]) is not int or item["version"] < 1:
            raise ValueError("visual assets require unique IDs and positive integer versions")
        if (
            item["type"] not in {"icon", "illustration"}
            or item["media_type"] != "image/svg+xml"
            or item["profile"] not in SUPPORTED_PROFILES
            or item["editability_target"] != "vector_picture"
        ):
            raise ValueError("unsupported visual asset type/profile/editability")
        if not re.fullmatch(r"[a-f0-9]{64}", item["sha256"]):
            raise ValueError("visual asset requires exact lowercase SHA-256")
        path = _relative(item["path"]).as_posix()
        if path.casefold() in paths and paths[path.casefold()] != path:
            raise ValueError("visual asset paths have a case collision")
        paths[path.casefold()] = path
        _object(item["source"], {"kind", "ref"})
        _text(item["source"]["kind"]); _text(item["source"]["ref"])
        if item["source"]["kind"] not in {"supplied", "ai_generated"}:
            raise ValueError("visual source kind is unsupported")
        request = item["request"]
        _object(request, {"purpose", "subject", "must_communicate", "must_not_imply", "composition", "background", "aspect_ratio"}, {"palette", "style"})
        for key in ("purpose", "subject", "composition", "background"):
            _text(request[key])
        for key in ("must_communicate", "must_not_imply"):
            if not isinstance(request[key], list):
                raise ValueError("visual request semantic constraints must be arrays")
            for value in request[key]:
                _text(value)
        import math
        ratio = request["aspect_ratio"]
        if type(ratio) not in {int, float} or not math.isfinite(ratio) or ratio <= 0:
            raise ValueError("visual request aspect_ratio must be finite positive")
        if request["background"] != "transparent":
            raise ValueError("this profile requires a transparent canvas; opaque shapes remain allowed")
        if "style" in request:
            _text(request["style"])
        if "palette" in request:
            if not isinstance(request["palette"], list) or not request["palette"]:
                raise ValueError("visual palette must contain literal colors")
            if any(not isinstance(c, str) or not re.fullmatch(r"#[A-Fa-f0-9]{6}", c) for c in request["palette"]):
                raise ValueError("visual palette requires literal #RRGGBB colors")
        items[item["id"]] = item
    return items


def _declaration(document):
    assets = document.get("assets", {})
    return assets.get("visual") if isinstance(assets, dict) else None


class VisualAssetSnapshot:
    """Lazy reads of actually used assets; publish only after stable()."""
    def __init__(self, document, asset_root):
        self.document = document
        self.declaration = copy.deepcopy(_declaration(document))
        self.items = copy.deepcopy(visual_items(document))
        self.root = Path(asset_root).absolute() if asset_root is not None else None
        self.observed = {}
        self.prepared = {}
        self.uses = []

    def prepare(self, asset_id):
        if not isinstance(asset_id, str) or asset_id not in self.items:
            raise ValueError("unknown visual asset_ref")
        if asset_id in self.prepared:
            return self.prepared[asset_id]
        item = self.items[asset_id]
        if self.root is None:
            raise ValueError("visual assets require an explicit assets root")
        no_links(self.root)
        root = self.root.resolve(strict=True)
        raw_path = self.root / _relative(item["path"])
        no_links(raw_path)
        path = raw_path.resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError("visual asset is not a regular file below asset root")
        profile_limits = ILLUSTRATION_LIMITS if item["profile"] == ILLUSTRATION_PROFILE else LIMITS
        with path.open("rb") as stream:
            raw = stream.read(profile_limits["bytes"] + 1)
        if _hash(raw) != item["sha256"]:
            raise ValueError("visual asset source SHA-256 mismatch")
        svg, validation = validate_svg_bytes(raw, item["profile"])
        width, height = validation["viewBox"][2:]
        if abs(width / height - item["request"]["aspect_ratio"]) > 1e-9:
            raise ValueError("visual request aspect_ratio does not match actual viewBox")
        if "palette" in item["request"]:
            from xml.etree import ElementTree as ET
            palette = {c.upper() for c in item["request"]["palette"]}
            allow_url_paint = item["profile"] == ILLUSTRATION_PROFILE
            def paints(node, inherited):
                style = {**inherited, **{k:v for k,v in node.attrib.items() if k in {"fill", "stroke"}}}
                tag = node.tag.split("}")[-1]
                if tag in {"rect", "circle", "ellipse", "path", "polygon", "polyline", "line"}:
                    keys = ("stroke",) if tag == "line" else ("fill", "stroke")
                    for key in keys:
                        val = style[key]
                        if val == "none":
                            continue
                        if allow_url_paint and isinstance(val, str) and val.strip().lower().startswith("url(#"):
                            continue
                        if val.upper() not in palette:
                            raise ValueError("visual SVG paint is outside its declared palette")
                for child in node:
                    paints(child, style)
            paints(ET.fromstring(svg), {"fill":"#000000", "stroke":"none"})
        png, preview = render_svg_bytes(svg, *validation["preview_size"], max_edge=profile_limits["preview_edge"])
        files = {f"images/{_hash(svg)}.svg": svg,
                 f"images/{_hash(raw)}.source.svg": raw,
                 f"images/{_hash(png)}.png": png}
        result = {"relative": f"images/{_hash(svg)}.svg", "profile": item["profile"], "files": files,
                  "alt_text": item["alt_text"], "receipt": {"id": asset_id, "version": item["version"],
                  "source": copy.deepcopy(item["source"]), "request_sha256": _json_hash(item["request"]),
                  "validation": validation, "preview": preview, "editability": "vector_picture",
                  "semantic_quality": "not_assessed", "visual_quality": "not_assessed"}}
        self.observed[raw_path] = raw
        self.prepared[asset_id] = result
        return result

    def image(self, asset_id, page_id, node_id):
        result = self.prepare(asset_id)
        use = {"asset_id": asset_id, "page_id": page_id, "node_id": node_id}
        if use not in self.uses:
            self.uses.append(use)
        return result

    def receipt(self):
        return {"version": "0.1", "items": [dict(value["receipt"], uses=[u for u in self.uses if u["asset_id"] == key])
                for key, value in sorted(self.prepared.items())],
                "unused_asset_ids": sorted(set(self.items) - set(self.prepared)),
                "semantic_quality": "not_assessed", "visual_quality": "not_assessed"}

    def stable(self):
        if _declaration(self.document) != self.declaration:
            raise ValueError("visual declaration changed during build")
        for path, raw in self.observed.items():
            no_links(path)
            if not path.is_file():
                raise ValueError("visual asset changed during build")
            with path.open("rb") as stream:
                current = stream.read(len(raw) + 1)
            if current != raw:
                raise ValueError("visual asset changed during build")
        return True
