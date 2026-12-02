"""Opt-in registered production. Reuse asset validators and deterministic lowering."""
from __future__ import annotations

import copy
import hashlib
from pathlib import Path

from report_ppt import DEFAULT_TEMPLATE, TemplateInputError, fingerprint, load_template


class _IdentityScope:
    """One operation phase's byte identity, never a process/global cache.

    Compiler callers can reuse the complete identities they just captured for
    that same phase. Stable checks create a fresh scope after lowering; no file
    timestamp, member list or prior build substitutes for reading bytes.
    """
    def __init__(self, template_root, *, compiler_files=None, template_hash=None):
        from presentation_compiler import _compiler_identity, _tree_identity
        from presentation_library import SYSTEM
        files = dict(_compiler_identity() if compiler_files is None else compiler_files)
        for path in sorted(SYSTEM.rglob("*.json")):
            if path.is_symlink() or getattr(path.lstat(), "st_file_attributes", 0) & 0x400:
                raise ValueError(f"linked registration dependency is unsupported: {path}")
            files["design-system/" + path.relative_to(SYSTEM).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
        tree = _tree_identity(Path(template_root)) if template_hash is None else template_hash
        self.digest = fingerprint({"files": files, "template_tree": tree})

    def identity(self, kind, identifier, wireframe_source=None):
        if kind not in {"grid", "recipe", "template", "wireframe"}:
            raise ValueError("registered production supports grid, recipe, template and wireframe only")
        digest = self.digest
        if kind == "wireframe":
            from presentation_wireframes import validate_definition, definitions
            if not isinstance(wireframe_source, dict):
                raise ValueError("wireframe identity requires its frozen source")
            definition = validate_definition(wireframe_source.get("definition"))
            if identifier != definition["id"] or fingerprint(definition) != wireframe_source.get("definition_sha256"):
                raise ValueError("wireframe identity mismatch")
            if wireframe_source.get("mode") == "builtin" and definitions().get(identifier) != definition:
                raise ValueError("builtin wireframe changed")
            digest = fingerprint({"dependencies": self.digest, "definition": definition, "mode": wireframe_source.get("mode")})
        return {"kind": kind, "id": identifier, "version": "0.1", "sha256": digest}


def identity(kind, identifier, template_root=DEFAULT_TEMPLATE):
    # Public identity requests always read a new complete dependency set.
    return _IdentityScope(template_root).identity(kind, identifier)


def _asset(page):
    if sum(name in page for name in ("grid_source", "recipe_source", "wireframe_source")) + (page.get("kind") == "template") > 1:
        raise ValueError("ambiguous registered source kinds")
    if "wireframe_source" in page:
        from presentation_wireframes import lower_source
        source = page["wireframe_source"]
        lower_source(source, page["id"])
        return "wireframe", source["definition"]["id"], copy.deepcopy(source)
    if isinstance(page.get("grid_source"), dict):
        source = page["grid_source"]
        return "grid", source.get("pattern"), copy.deepcopy(source)
    if page.get("kind") == "template":
        request = copy.deepcopy(page.get("template", {}))
        if not isinstance(request.get("family"), str) or not isinstance(request.get("variant"), str):
            raise ValueError("registered template requires explicit family and variant")
        return "template", f"template.{request.get('family')}/{request.get('variant')}", request
    if isinstance(page.get("recipe_source"), dict):
        request = copy.deepcopy(page["recipe_source"])
        return "recipe", "recipe." + str(request.get("recipe")), request
    raise ValueError(f"{page.get('id')}: no supported reproducible registered source; custom computed layout remains available")


def lock_document(document, *, template_root=DEFAULT_TEMPLATE, tokens=None):
    """Explicitly pin declared assets; no inference from derivation metadata."""
    from presentation_document import validate_document
    from presentation_library import resolve_profile_tokens
    result = copy.deepcopy(document)
    validate_document(result)
    _, _, values = load_template(template_root, resolve_profile_tokens(result, tokens))
    if result.get("brief", {}).get("palette_id") is not None:
        from presentation_palette import apply_palette
        values = apply_palette(values, result["brief"]["palette_id"])
    scope = _IdentityScope(template_root) if result["pages"] else None
    for page in result["pages"]:
        kind, identifier, request = _asset(page)
        page["registration"] = {**scope.identity(kind, identifier, request if kind == "wireframe" else None), "request": request}
    registrations = validate_registered(result, template_root=template_root, values=values,
                                        geometry_policy="computed", _scope=scope)
    stable_registrations(registrations, template_root)
    return result


def stable_registrations(registrations, template_root=DEFAULT_TEMPLATE, *, _scope=None):
    for item in registrations:
        if item["mode"] == "registered":
            asset = item["asset"]
            if _scope is None:
                _scope = _IdentityScope(template_root)
            if _scope.identity(asset["kind"], asset["id"], item.get("wireframe_source")) != asset:
                raise ValueError("registered asset dependencies changed during compilation")


def validate_registered(document, *, template_root=DEFAULT_TEMPLATE, values, geometry_policy, _scope=None):
    """Check declarations against actual assets and reconstructed trees.

    Cached recipe frames are deliberately ignored by the normal computed path.
    Grid trees must still equal trusted lowering. Facts remain in the author and
    are remeasured by the ordinary solver; no candidate reselection happens here.
    """
    from presentation_document import evaluate_facts
    from presentation_compiler import _template_parameters
    from report_ppt import validate_document as validate_template
    from presentation_library import SYSTEM
    from report_ppt import read_json
    result = []
    facts = evaluate_facts(document)
    for index, page in enumerate(document["pages"], 1):
        declaration = page.get("registration")
        if declaration is None:
            result.append({"page_id": page["id"], "mode": "custom", "scope": "computed or legacy geometry; no registered-production attestation"})
            continue
        if geometry_policy != "computed":
            raise ValueError("registered production requires computed geometry")
        if not isinstance(declaration, dict) or set(declaration) != {"kind", "id", "version", "sha256", "request"}:
            raise ValueError("registration requires exact identity and request fields")
        kind, identifier, request = _asset(page)
        if _scope is None:
            _scope = _IdentityScope(template_root)
        expected = _scope.identity(kind, identifier, request if kind == "wireframe" else None)
        if {k: declaration[k] for k in expected} != expected:
            raise ValueError(f"{page['id']}: registered asset identity changed or mismatched")
        if declaration["request"] != request:
            raise ValueError(f"{page['id']}: registered request differs from source; explicitly re-lock after reviewing the input change")
        if kind == "grid":
            from presentation_grid_planner import _check_page, _variants, _tree
            if set(request) != {"page", "pattern", "variant"}:
                raise ValueError("registered grid source requires page, pattern and variant")
            raw_page = request["page"]
            _check_page(raw_page)
            if raw_page["id"] != page["id"] or request["pattern"] not in raw_page["patterns"]:
                raise ValueError("registered grid ID/pattern mismatch")
            variants = dict(_variants(request["pattern"], raw_page))
            if request["variant"] not in variants:
                raise ValueError("registered grid variant is not allowed by its request")
            lowered = _tree(raw_page, request["pattern"], variants[request["variant"]], values)
            if page.get("kind") != "layout" or page.get("layout") != lowered["layout"]:
                raise ValueError("registered grid tree differs from trusted lowering; explicitly remove registration to edit custom layout")
        elif kind == "wireframe":
            from presentation_wireframes import lower_source
            lowered, wireframe_report = lower_source(request, page["id"])
            if page.get("kind") != "layout" or page.get("layout") != lowered["layout"]:
                raise ValueError("registered wireframe tree differs from trusted lowering")
        elif kind == "recipe":
            from presentation_recipes import lower_recipe_page
            if page.get("kind") != "scene" or request.get("id") != page["id"]:
                raise ValueError("registered recipe page ID/kind mismatch")
            lower_recipe_page(request, values, facts, index, len(document["pages"]), schema=read_json(SYSTEM / "recipe-request.schema.json"))
        else:
            root, catalog, _ = load_template(template_root)
            parameters = _template_parameters(request, catalog, facts, "registration.template")
            parameters["id"] = page["id"]
            validate_template({"schema_version": 1, "template_id": catalog["template_id"], "pages": [parameters]}, catalog, root)
        result.append({"page_id": page["id"], "mode": "registered", "asset": expected,
                       "request_sha256": fingerprint(request), "scope": "asset identity, allowed inputs and deterministic lowering; quality not assessed"})
        if kind == "wireframe":
            result[-1]["wireframe_source"] = copy.deepcopy(request)
            result[-1]["wireframe"] = wireframe_report
    return result
