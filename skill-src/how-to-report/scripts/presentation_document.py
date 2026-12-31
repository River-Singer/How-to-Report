"""Versioned presentation authoring data, fact evaluation and immutable patches."""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal, InvalidOperation, localcontext
import hashlib
import json
import math
import re


SCHEMA_VERSION = "0.1"
FORMAT = re.compile(r",?\.([0-6])[f%]\Z")
FACT_INTERPOLATION_RE = re.compile(r"\{\{fact:([A-Za-z_][A-Za-z0-9_.:-]*)(?::([^}]+))?\}\}")
VALID_FACT_EPISTEMIC_STATES = frozenset({"scheduled", "window_closed", "executed", "unverified"})
VALID_FACT_MODALITIES = frozenset({"mandatory", "in_principle", "conditional"})
PROTECTED_FIELDS = {"schema_version", "project_id", "revision", "_patch_history"}


def document_hash(document):
    """Hash the actual JSON state, including its revision and patch receipts."""
    try:
        data = json.dumps(document, ensure_ascii=False, sort_keys=True,
                          separators=(",", ":"), allow_nan=False).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ValueError(f"document is not finite JSON: {exc}") from exc
    return hashlib.sha256(data).hexdigest()


def _text(value, where):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{where}: expected nonempty text")


def _number(value, where):
    if type(value) not in (int, float, Decimal):
        raise ValueError(f"{where}: expected a finite number")
    try:
        number = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError(f"{where}: invalid number") from exc
    if not number.is_finite():
        raise ValueError(f"{where}: expected a finite number")
    return number


def _json_number(value, where):
    if value == value.to_integral_value():
        return int(value)
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{where}: result exceeds finite JSON number range")
    return result


def fact_dependencies(document):
    """Return explicit calculation inputs. These are separate from semantic links."""
    facts = document.get("facts", {})
    if not isinstance(facts, dict):
        raise ValueError("facts: expected an object keyed by stable fact ID")
    dependencies = {}
    for identifier, fact in facts.items():
        _text(identifier, "facts ID")
        if not isinstance(fact, dict) or (("value" in fact) == ("derived" in fact)):
            raise ValueError(f"facts.{identifier}: require exactly one of value or derived")
        derived = fact.get("derived")
        dependencies[identifier] = []
        if "derived" in fact:
            if not isinstance(derived, dict) or set(derived) - {"op", "args", "scale"}:
                raise ValueError(f"facts.{identifier}.derived: unsupported expression shape")
            operator = derived.get("op")
            args = derived.get("args")
            if operator not in ("sum", "difference", "product", "ratio"):
                raise ValueError(f"facts.{identifier}.derived.op: unsupported operator")
            if not isinstance(args, list) or not args or not all(isinstance(x, str) and x for x in args):
                raise ValueError(f"facts.{identifier}.derived.args: expected fact IDs")
            if operator in ("difference", "ratio") and len(args) != 2:
                raise ValueError(f"facts.{identifier}: {operator} requires two inputs")
            if "scale" in derived:
                _number(derived["scale"], f"facts.{identifier}.derived.scale")
            dependencies[identifier] = args
    return dependencies


def evaluate_facts(document):
    """Evaluate the bounded declared arithmetic graph using Decimal internally."""
    dependencies = fact_dependencies(document)
    definitions = document.get("facts", {})
    values = {}
    visiting = []

    def evaluate(identifier):
        if identifier in values:
            return values[identifier]
        if identifier not in definitions:
            raise ValueError(f"facts: unknown reference {identifier!r}")
        if identifier in visiting:
            raise ValueError("facts: cyclic calculation " + " -> ".join(visiting + [identifier]))
        visiting.append(identifier)
        fact = definitions[identifier]
        if "value" in fact:
            value = fact["value"]
            if type(value) in (int, float):
                value = _number(value, f"facts.{identifier}.value")
            elif not isinstance(value, str):
                raise ValueError(f"facts.{identifier}.value: expected number or text")
        else:
            expression = fact["derived"]
            args = [_number(evaluate(arg), f"facts.{identifier} input {arg}")
                    for arg in dependencies[identifier]]
            with localcontext() as context:
                context.prec = 40
                operator = expression["op"]
                if operator == "sum":
                    value = sum(args, Decimal(0))
                elif operator == "difference":
                    value = args[0] - args[1]
                elif operator == "product":
                    value = Decimal(1)
                    for arg in args:
                        value *= arg
                else:
                    if args[1] == 0:
                        raise ValueError(f"facts.{identifier}: division by zero")
                    value = args[0] / args[1]
                value *= _number(expression.get("scale", 1), f"facts.{identifier}.scale")
        visiting.pop()
        values[identifier] = value
        return value

    for identifier in definitions:
        evaluate(identifier)
    return {key: _json_number(value, f"facts.{key}") if isinstance(value, Decimal) else value
            for key, value in values.items()}


def _format(value, specification):
    if specification is None:
        return value
    if specification == "text":
        return str(value)
    number = _number(value, "reference format")
    if specification == "integer":
        return format(number, ",.0f")
    if specification == "number":
        return format(number, ",f").rstrip("0").rstrip(".") if number % 1 else format(number, ",.0f")
    if specification == "percent":
        return format(number, ".1%")
    if not isinstance(specification, str) or not FORMAT.fullmatch(specification):
        raise ValueError(f"unsupported fact format {specification!r}")
    return format(number, specification)


def _template_binding(match, facts):
    """Prefer an exact ID, then split one trailing formatter (IDs can contain ':')."""
    fid, fmt = match.groups()
    if fmt is None and fid not in facts:
        base, sep, suffix = fid.rpartition(":")
        if sep and base in facts and (suffix in ("text", "integer", "number", "percent") or FORMAT.fullmatch(suffix)):
            return base, suffix
    return fid, fmt


def resolve_string_facts(text, facts, *, used_refs=None):
    """Interpolate `{{fact:id}}` or `{{fact:id:format}}` placeholders inside any string."""
    if not isinstance(text, str) or "{{fact:" not in text:
        return text

    def _replace(match):
        fid, fmt = _template_binding(match, facts)
        if fid not in facts:
            raise ValueError(f"unknown fact reference {fid!r} in template {match.group(0)!r}")
        if used_refs is not None:
            used_refs.append(fid)
        val = _format(facts[fid], fmt) if fmt else facts[fid]
        return str(val)

    return FACT_INTERPOLATION_RE.sub(_replace, text)


def resolve_value(value, facts):
    """Resolve exact {ref, format?} values and inline `{{fact:id}}` strings while preserving JSON objects."""
    if isinstance(value, str):
        return resolve_string_facts(value, facts)
    if isinstance(value, dict):
        if "ref" in value and set(value).issubset({"ref", "format"}):
            identifier = value["ref"]
            if not isinstance(identifier, str) or identifier not in facts:
                raise ValueError(f"unknown fact reference {identifier!r}")
            return _format(facts[identifier], value.get("format"))
        return {key: resolve_value(item, facts) for key, item in value.items()}
    if isinstance(value, list):
        return [resolve_value(item, facts) for item in value]
    return value


def resolve_document_fact_bindings(document, facts, *, enforce_strict=False):
    """Resolve `{{fact:id}}` & `{"ref": id}` across all page blocks/notes and audit epistemic bindings.

    Returns `(resolved_document, report)` where `resolved_document` has all fact references in
    page blocks and speaker notes expanded BEFORE UI block lowering so changing a single fact
    value deterministically updates every dependent slide SVG, PPTX slide XML, and speaker note XML.
    """
    raw_facts = document.get("facts") if isinstance(document.get("facts"), dict) else {}
    fact_meta = {}
    for fid, fdef in raw_facts.items():
        if not isinstance(fdef, dict):
            continue
        ep = fdef.get("epistemic_state")
        if ep is not None and ep not in VALID_FACT_EPISTEMIC_STATES:
            raise ValueError(
                f"facts.{fid}.epistemic_state must be one of {sorted(VALID_FACT_EPISTEMIC_STATES)}, got {ep!r}"
            )
        mod = fdef.get("modality")
        if mod is not None and mod not in VALID_FACT_MODALITIES:
            raise ValueError(
                f"facts.{fid}.modality must be one of {sorted(VALID_FACT_MODALITIES)}, got {mod!r}"
            )
        fact_meta[fid] = {
            "epistemic_state": ep,
            "modality": mod,
            "subject": fdef.get("subject"),
            "source_ref": fdef.get("source_ref"),
        }

    out = deepcopy(document)
    brief = out.get("brief") if isinstance(out.get("brief"), dict) else {}
    ledger_unverified = brief.get("execution_ledger_verified") is False
    binding_policy = str(brief.get("fact_binding_policy") or "advisory").strip().lower()

    refs_by_fact = {fid: {"count": 0, "pages": set(), "surfaces": set()} for fid in raw_facts}
    unverified_completion_claims = []

    def _walk_resolve(node, page_id, surface, *, in_blocks=False):
        if isinstance(node, str):
            hits = []
            resolved = resolve_string_facts(node, facts, used_refs=hits)
            for fid in hits:
                if fid in refs_by_fact:
                    refs_by_fact[fid]["count"] += 1
                    refs_by_fact[fid]["pages"].add(page_id)
                    refs_by_fact[fid]["surfaces"].add(surface)
            return resolved
        if isinstance(node, list):
            return [_walk_resolve(x, page_id, surface, in_blocks=in_blocks) for x in node]
        if isinstance(node, dict):
            if "ref" in node and set(node).issubset({"ref", "format"}):
                fid = node["ref"]
                if not isinstance(fid, str) or fid not in facts:
                    raise ValueError(f"unknown fact reference {fid!r}")
                if fid in refs_by_fact:
                    refs_by_fact[fid]["count"] += 1
                    refs_by_fact[fid]["pages"].add(page_id)
                    refs_by_fact[fid]["surfaces"].add(surface)
                # Preserve dict ref for non-block native layout/scene nodes, resolve eagerly inside UI blocks/notes
                if in_blocks or surface == "notes":
                    return _format(facts[fid], node.get("format"))
                return node
            # Check status_track items marking `status == "done"` against unverified/non-executed facts
            btype = str(node.get("block") or node.get("type") or "").removeprefix("ui.")
            if in_blocks and btype == "status_track" and isinstance(node.get("items"), list):
                for idx, st_item in enumerate(node["items"]):
                    if not isinstance(st_item, dict):
                        continue
                    if str(st_item.get("status") or "").strip().lower() == "done":
                        linked_fids = _references(st_item, facts)
                        bad_states = [
                            f"{fid}({fact_meta[fid]['epistemic_state']})"
                            for fid in linked_fids
                            if fid in fact_meta and fact_meta[fid]["epistemic_state"] in {"scheduled", "window_closed", "unverified"}
                        ]
                        if bad_states or ledger_unverified:
                            unverified_completion_claims.append({
                                "page_id": page_id,
                                "block_id": str(node.get("id") or "status_track"),
                                "item_index": idx,
                                "label": str(st_item.get("label") or ""),
                                "reason": (
                                    f"status='done' linked to non-executed fact(s): {bad_states}"
                                    if bad_states
                                    else "status='done' used while brief.execution_ledger_verified is false"
                                ),
                            })
            new_dict = {}
            for k, v in node.items():
                if k == "fact_ref" and isinstance(v, str) and v.strip():
                    fid = v.strip()
                    if fid in refs_by_fact:
                        refs_by_fact[fid]["count"] += 1
                        refs_by_fact[fid]["pages"].add(page_id)
                        refs_by_fact[fid]["surfaces"].add(surface)
                    new_dict[k] = v
                else:
                    new_dict[k] = _walk_resolve(v, page_id, surface, in_blocks=in_blocks)
            return new_dict
        return node

    for page in out.get("pages") or []:
        if not isinstance(page, dict):
            continue
        pid = str(page.get("id") or "")
        if "blocks" in page:
            page["blocks"] = _walk_resolve(page["blocks"], pid, "blocks", in_blocks=True)
        if "layout" in page:
            page["layout"] = _walk_resolve(page["layout"], pid, "layout", in_blocks=False)
        if "elements" in page:
            page["elements"] = _walk_resolve(page["elements"], pid, "elements", in_blocks=False)
        if "template" in page:
            page["template"] = _walk_resolve(page["template"], pid, "template", in_blocks=False)
        if "notes" in page:
            page["notes"] = _walk_resolve(page["notes"], pid, "notes", in_blocks=False)

    per_fact = {}
    bound_count = 0
    unbound_facts = []
    for fid in sorted(raw_facts):
        info = refs_by_fact[fid]
        cnt = info["count"]
        if cnt > 0:
            bound_count += 1
        else:
            unbound_facts.append(fid)
        per_fact[fid] = {
            "value": facts.get(fid),
            "binding_count": cnt,
            "bound_pages": sorted(info["pages"]),
            "surfaces": sorted(info["surfaces"]),
            **fact_meta.get(fid, {}),
        }

    report = {
        "schema": "how-to-report.fact-bindings.v1",
        "policy": binding_policy,
        "total_facts": len(raw_facts),
        "bound_facts": bound_count,
        "unbound_facts": unbound_facts,
        "unverified_completion_claims": unverified_completion_claims,
        "facts": per_fact,
    }
    if unverified_completion_claims and (enforce_strict or binding_policy == "strict"):
        raise ValueError(
            f"unverified completion claim(s) blocked (status='done' without executed evidence): {unverified_completion_claims[:3]}"
        )
    if unbound_facts and binding_policy == "strict":
        raise ValueError(
            f"fact_binding_policy='strict' requires all declared facts to be bound via {{{{fact:<id>}}}} or ref; unbound={unbound_facts}"
        )
    return out, report


def resolve_text(value, facts):
    """Resolve a text scalar, a parts array, or a styled text wrapper."""
    if isinstance(value, list):
        return "".join(resolve_text(part, facts) for part in value)
    if isinstance(value, dict) and "parts" in value:
        return resolve_text(value["parts"], facts)
    if isinstance(value, dict) and "text" in value:
        return resolve_text(value["text"], facts)
    resolved = resolve_value(value, facts)
    if isinstance(resolved, (str, int, float)) and not isinstance(resolved, bool):
        return str(resolved)
    raise ValueError("text: expected text, a fact reference or a parts array")


def _references(value, facts=None):
    """Read structured refs, and inspect unresolved templates and semantic links on raw input."""
    if isinstance(value, dict):
        if "ref" in value and set(value).issubset({"ref", "format"}):
            yield value["ref"]
        else:
            for key, item in value.items():
                if facts is not None and key == "fact_ref" and isinstance(item, str) and item.strip():
                    yield item.strip()
                else:
                    yield from _references(item, facts)
    elif isinstance(value, list):
        for item in value:
            yield from _references(item, facts)
    elif facts is not None and isinstance(value, str) and "{{fact:" in value:
        for match in FACT_INTERPOLATION_RE.finditer(value):
            yield _template_binding(match, facts)[0]


def _pointer(path):
    if not isinstance(path, str) or not path.startswith("/"):
        raise ValueError("patch path must be a nonempty JSON Pointer")
    tokens = path[1:].split("/")
    if any(re.search(r"~(?![01])", token) for token in tokens):
        raise ValueError(f"invalid JSON Pointer escape: {path}")
    return [token.replace("~1", "/").replace("~0", "~") for token in tokens]


def _read_pointer(document, path):
    value = document
    for token in _pointer(path):
        if isinstance(value, list):
            if not token.isdigit() or str(int(token)) != token or int(token) >= len(value):
                raise ValueError(f"missing JSON Pointer {path}")
            value = value[int(token)]
        elif isinstance(value, dict) and token in value:
            value = value[token]
        else:
            raise ValueError(f"missing JSON Pointer {path}")
    return value


def _locks(document):
    locks = document.get("locks", [])
    if isinstance(locks, dict):
        locks = [{"path": path, "value": value} for path, value in locks.items()]
    if not isinstance(locks, list):
        raise ValueError("locks: expected a path/value list or object")
    seen = set()
    for lock in locks:
        if not isinstance(lock, dict) or "value" not in lock:
            raise ValueError("locks: require path and value")
        path = lock.get("path")
        _pointer(path)
        if path in seen:
            raise ValueError(f"duplicate lock path {path}")
        seen.add(path)
        yield path, lock["value"]


def _visual_uses(document):
    """Locate actual layout image leaves; frozen wireframe inputs are not uses."""
    result = []
    for page in document.get("pages", []):
        allowed = set()
        def layouts(node):
            if not isinstance(node, dict):
                return
            element = node.get("element")
            if node.get("type") == "leaf" and isinstance(element, dict) and element.get("type") == "image":
                allowed.add(id(element))
            for child in node.get("children", []):
                layouts(child)
            if isinstance(element, dict):
                layouts(element.get("interior"))
        if page.get("kind") == "layout":
            layouts(page.get("layout"))
        def visit(value):
            if isinstance(value, dict):
                if "asset_ref" in value:
                    if id(value) not in allowed or "path" in value:
                        raise ValueError("asset_ref requires a layout image leaf without path")
                    ref = value["asset_ref"]
                    if not isinstance(ref, str) or not ref.strip():
                        raise ValueError("image.asset_ref must be a nonempty asset ID")
                    result.append((page["id"], ref))
                for key, child in value.items():
                    if value is not page or key not in {"wireframe_source", "registration"}:
                        visit(child)
            elif isinstance(value, list):
                for child in value:
                    visit(child)
        visit(page)
    return result


def _validate_visual_uses(document):
    assets = document.get("assets")
    declared = isinstance(assets, dict) and "visual" in assets
    uses = _visual_uses(document)
    if declared or uses:
        from presentation_visual_assets import visual_items
        items = visual_items(document)
        for page, ref in uses:
            if ref not in items:
                raise ValueError(f"{page}: unknown visual asset_ref {ref!r}")


def artifact_purpose(brief):
    """Recognise a logic review from older author files as well as explicit intent."""
    purpose = brief.get("artifact_purpose")
    if purpose not in (None, "logic_review", "audience_report"):
        raise ValueError("unsupported artifact_purpose")
    if "logic_edition" in brief:
        if purpose == "audience_report":
            raise ValueError("logic_edition identifies analysis diagrams; use an authored audience report")
        return "logic_review"
    return purpose


def validate_document_header(document):
    """Validate document-level invariants without expanding UI blocks across pages.

    Returns (facts, base_identifiers, source_ids) for incremental or per-page validation.
    """
    if not isinstance(document, dict) or document.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("unsupported presentation schema_version")
    _text(document.get("project_id"), "project_id")
    if type(document.get("revision")) is not int or document["revision"] < 1:
        raise ValueError("revision must be a positive integer")
    if not isinstance(document.get("brief"), dict):
        raise ValueError("brief must be an object")
    artifact_purpose(document["brief"])
    if "palette_id" in document["brief"]:
        from presentation_palette import describe_palette
        describe_palette(document["brief"]["palette_id"])
    if "theme_pack" in document["brief"] and document["brief"]["theme_pack"] is not None:
        tp = document["brief"]["theme_pack"]
        if isinstance(tp, str):
            _text(tp, "brief.theme_pack")
        elif isinstance(tp, dict) and "path" in tp and "schema" not in tp:
            _text(tp.get("path"), "brief.theme_pack.path")
        elif isinstance(tp, dict):
            from presentation_theme_pack import validate_theme_pack
            validate_theme_pack(tp)
        else:
            raise ValueError("brief.theme_pack must be a path string or Theme Pack object")
    if "custom_skin" in document["brief"] and document["brief"]["custom_skin"] is not None:
        from presentation_ui_styles import normalize_custom_skin
        normalize_custom_skin(
            document["brief"]["custom_skin"],
            has_locked_theme_pack=bool(document["brief"].get("theme_pack")),
        )
    if not isinstance(document.get("pages"), list):
        raise ValueError("pages must be an array")
    if not isinstance(document.get("sources", []), list):
        raise ValueError("sources must be an array")
    document_hash(document)
    facts = evaluate_facts(document)
    identifiers = set()

    def register(identifier, where):
        _text(identifier, where)
        if identifier in identifiers:
            raise ValueError(f"duplicate object ID {identifier!r} at {where}")
        identifiers.add(identifier)

    for identifier in facts:
        register(identifier, "facts ID")
    source_ids = set()
    valid_trust_tiers = {"L1", "L2", "L3", "L4"}
    for source in document.get("sources", []):
        if not isinstance(source, dict):
            raise ValueError("sources: expected source objects")
        register(source.get("id"), "source ID")
        source_ids.add(source["id"])
        if "trust_tier" in source and source["trust_tier"] is not None:
            tier = str(source["trust_tier"]).strip().upper()
            if tier not in valid_trust_tiers:
                raise ValueError(
                    f"sources.{source['id']}.trust_tier: unsupported {source['trust_tier']!r}; choose from ['L1', 'L2', 'L3', 'L4']"
                )
        if "verified_by_user" in source and not isinstance(source["verified_by_user"], bool):
            raise ValueError(f"sources.{source['id']}.verified_by_user: expected boolean")
        if "source_kind" in source and source["source_kind"] is not None and not isinstance(source["source_kind"], str):
            raise ValueError(f"sources.{source['id']}.source_kind: expected string")
        if source.get("binding") is not None:
            from presentation_sources import validate_binding
            validate_binding(source)
    for identifier, fact in document.get("facts", {}).items():
        reference = fact.get("source_ref")
        if reference is not None:
            source_id = None
            if isinstance(reference, dict):
                source_id = reference.get("id")
            elif isinstance(reference, str):
                source_id = reference.split("#", 1)[0]
            if source_id not in source_ids:
                raise ValueError(f"facts.{identifier}.source_ref: unknown source")
            declared = next(item for item in document.get("sources", []) if item["id"] == source_id)
            if declared.get("binding") is not None or isinstance(reference, dict) and "revision" in reference:
                if (not isinstance(reference, dict) or type(reference.get("revision")) is not int
                        or reference["revision"] != declared.get("revision")):
                    raise ValueError(f"facts.{identifier}.source_ref: exact author source revision mismatch")
    page_ids_seen = set()
    for index, page in enumerate(document["pages"]):
        if not isinstance(page, dict):
            raise ValueError(f"pages[{index}]: expected an object")
        _text(page.get("id"), f"pages[{index}].id")
        pid = page["id"]
        if pid in page_ids_seen or pid in identifiers:
            raise ValueError(f"duplicate object ID {pid!r} at pages[{index}].id")
        page_ids_seen.add(pid)
    for path, expected in _locks(document):
        if document_hash(_read_pointer(document, path)) != document_hash(expected):
            raise ValueError(f"lock does not match current value at {path}")
    return facts, identifiers, source_ids


def validate_expanded_page(page, *, facts, base_identifiers=None, document=None):
    """Validate one expanded page's intent, layout schema, object IDs, fact refs and visual uses."""
    identifiers = set(base_identifiers or ())

    def register(identifier, where):
        _text(identifier, where)
        if identifier in identifiers:
            raise ValueError(f"duplicate object ID {identifier!r} at {where}")
        identifiers.add(identifier)

    def objects(items, where):
        if not isinstance(items, list):
            raise ValueError(f"{where}: expected an array")
        for index, item in enumerate(items):
            location = f"{where}[{index}]"
            if not isinstance(item, dict):
                raise ValueError(f"{location}: expected an object")
            object_payload(item, location)

    def object_payload(item, location, *, register_id=True):
        if item.get("type") == "table" or "table_payload" in item:
            raise ValueError(f"{location}: table_payload is internal; author a component=table layout leaf")
        if register_id:
            register(item.get("id"), location + ".id")
        for field in ("elements", "children", "components"):
            if field in item:
                objects(item[field], location + "." + field)
        for field in ("layout", "interior"):
            child = item.get(field)
            if isinstance(child, dict):
                object_payload(child, location + "." + field)
        if "element" in item:
            child = item["element"]
            if not isinstance(child, dict):
                raise ValueError(f"{location}.element: expected an object")
            object_payload(child, location + ".element", register_id=False)

    if isinstance(page, dict):
        from presentation_content_diagnostics import validate_page_intent
        validate_page_intent(page)
        if "gaze_pattern" in page or "deductive_hops" in page:
            from presentation_gaze_ir import validate_page_gaze_ir
            lang = (document.get("brief") or {}).get("language") if isinstance(document, dict) else None
            gres = validate_page_gaze_ir(page, language=lang)
            if not gres["valid"]:
                raise ValueError("; ".join(gres["errors"]))
    if isinstance(page, dict) and page.get("kind") == "layout":
        from presentation_layout import validate_layout_page
        validate_layout_page(page)
    object_payload(page, f"pages[{page.get('id', 'page')}]")
    for reference in _references(page):
        if not isinstance(reference, str) or reference not in facts:
            raise ValueError(f"pages: unknown fact reference {reference!r}")
    resolve_value(page, facts)
    if document is not None:
        wrapper = dict(document)
        wrapper["pages"] = [page]
        from presentation_wireframes import validate_source_refs
        validate_source_refs(wrapper)
        _validate_visual_uses(wrapper)
    return identifiers


def validate_document(document, *, _preexpanded_doc=None):
    """Validate common authoring invariants. Scene details belong to the compiler."""
    facts, identifiers, _ = validate_document_header(document)
    first_seen: dict[str, str] = {}

    def register(identifier, where):
        _text(identifier, where)
        if identifier in identifiers:
            prev = first_seen.get(identifier, "header/facts/sources")
            raise ValueError(
                f"duplicate object ID {identifier!r} at {where} "
                f"(first defined at {prev}; object IDs must be globally unique across all pages — "
                f"prefix block IDs with each page id, e.g. 'p2-{identifier}')"
            )
        identifiers.add(identifier)
        first_seen[identifier] = where

    def objects(items, where):
        if not isinstance(items, list):
            raise ValueError(f"{where}: expected an array")
        for index, item in enumerate(items):
            location = f"{where}[{index}]"
            if not isinstance(item, dict):
                raise ValueError(f"{location}: expected an object")
            object_payload(item, location)

    def object_payload(item, location, *, register_id=True):
        if item.get("type") == "table" or "table_payload" in item:
            raise ValueError(f"{location}: table_payload is internal; author a component=table layout leaf")
        if register_id:
            register(item.get("id"), location + ".id")
        for field in ("elements", "children", "components"):
            if field in item:
                objects(item[field], location + "." + field)
        # A leaf's ID belongs to its layout node; the element payload has no
        # independent identity. Topology interiors use the same layout tree.
        for field in ("layout", "interior"):
            child = item.get(field)
            if isinstance(child, dict):
                object_payload(child, location + "." + field)
        if "element" in item:
            child = item["element"]
            if not isinstance(child, dict):
                raise ValueError(f"{location}.element: expected an object")
            object_payload(child, location + ".element", register_id=False)

    if _preexpanded_doc is not None:
        expanded_doc = _preexpanded_doc
    else:
        from presentation_ui_blocks import expand_ui_blocks_in_document
        resolved_for_expand, _ = resolve_document_fact_bindings(document, facts, enforce_strict=False)
        expanded_doc, _ = expand_ui_blocks_in_document(resolved_for_expand)
    for page in expanded_doc["pages"]:
        if isinstance(page, dict):
            from presentation_content_diagnostics import validate_page_intent
            validate_page_intent(page)
            if "gaze_pattern" in page or "deductive_hops" in page:
                from presentation_gaze_ir import validate_page_gaze_ir
                lang = (document.get("brief") or {}).get("language") if isinstance(document, dict) else None
                gres = validate_page_gaze_ir(page, language=lang)
                if not gres["valid"]:
                    raise ValueError("; ".join(gres["errors"]))
        if isinstance(page, dict) and page.get("kind") == "layout":
            from presentation_layout import validate_layout_page
            validate_layout_page(page)
    objects(expanded_doc["pages"], "pages")
    relations = document.get("relations", [])
    if not isinstance(relations, list):
        raise ValueError("relations must be an array")
    for relation in relations:
        if not isinstance(relation, dict):
            raise ValueError("relations: expected relation objects")
        register(relation.get("id"), "relation ID")
        _text(relation.get("type"), "relation.type")
    from presentation_message_contract import validate_message_contract
    bound_pages, _, _ = validate_message_contract(document)
    for page_id, (_, brief, targets) in bound_pages.items():
        covered = {node for m in brief["messages"] for node in [m["node_id"], *m.get("preserve_node_ids", [])]}
        for identifier in covered:
            if targets[identifier]["type"] == "topology_label":
                register(identifier, f"topology label on {page_id}")
    for relation in relations:
        if ("from" in relation) != ("to" in relation):
            raise ValueError(f"relation {relation['id']}: require both from and to")
        for endpoint in ("from", "to"):
            if endpoint in relation:
                target = relation[endpoint]
                if not isinstance(target, str) or target not in identifiers:
                    raise ValueError(f"relation {relation['id']}.{endpoint}: unknown object ID {target!r}")
    for reference in _references(expanded_doc["pages"]):
        if not isinstance(reference, str) or reference not in facts:
            raise ValueError(f"pages: unknown fact reference {reference!r}")
    resolve_value(expanded_doc["pages"], facts)
    from presentation_wireframes import validate_source_refs
    validate_source_refs(expanded_doc)
    _validate_visual_uses(expanded_doc)


def _apply_operation(document, operation):
    if not isinstance(operation, dict) or operation.get("op") not in ("add", "replace", "remove", "test"):
        raise ValueError("patch requires add, replace, remove or test operations")
    tokens = _pointer(operation.get("path"))
    if tokens[0] in PROTECTED_FIELDS:
        raise ValueError(f"patch cannot change managed field {tokens[0]}")
    action = operation["op"]
    if action != "remove" and "value" not in operation:
        raise ValueError(f"patch {action} requires value")
    if action == "test":
        if document_hash(_read_pointer(document, operation["path"])) != document_hash(operation["value"]):
            raise ValueError(f"patch test failed at {operation['path']}")
        return
    parent = document
    for token in tokens[:-1]:
        if isinstance(parent, list):
            if not token.isdigit() or str(int(token)) != token or int(token) >= len(parent):
                raise ValueError(f"missing patch parent {operation['path']}")
            parent = parent[int(token)]
        elif isinstance(parent, dict) and token in parent:
            parent = parent[token]
        else:
            raise ValueError(f"missing patch parent {operation['path']}")
    key = tokens[-1]
    if isinstance(parent, list):
        if key == "-" and action == "add":
            parent.append(deepcopy(operation["value"]))
            return
        if not key.isdigit() or str(int(key)) != key:
            raise ValueError(f"invalid array index at {operation['path']}")
        index = int(key)
        if index > len(parent) or (index == len(parent) and action != "add"):
            raise ValueError(f"missing patch index {operation['path']}")
        if action == "add":
            parent.insert(index, deepcopy(operation["value"]))
        elif action == "replace":
            parent[index] = deepcopy(operation["value"])
        else:
            del parent[index]
    elif isinstance(parent, dict):
        if key not in parent and action != "add":
            raise ValueError(f"missing patch path {operation['path']}")
        if action == "remove":
            del parent[key]
        else:
            parent[key] = deepcopy(operation["value"])
    else:
        raise ValueError(f"patch parent is not a container: {operation['path']}")


def _affected_pages(before, after):
    old_facts = evaluate_facts(before)
    new_facts = evaluate_facts(after)
    changed = {key for key in old_facts.keys() | new_facts.keys()
               if old_facts.get(key) != new_facts.get(key)
               or before.get("facts", {}).get(key) != after.get("facts", {}).get(key)}
    # Preserve dependency impact even if a calculation's numeric value did not
    # change (e.g. an input's source changed) or the patch rewired the graph.
    dependents = {}
    for document in (before, after):
        for identifier, inputs in fact_dependencies(document).items():
            for source in inputs:
                dependents.setdefault(source, set()).add(identifier)
    pending = list(changed)
    while pending:
        for identifier in dependents.get(pending.pop(), ()):
            if identifier not in changed:
                changed.add(identifier)
                pending.append(identifier)
    old_pages = {page["id"]: page for page in before["pages"]}
    global_change = any(before.get(key) != after.get(key)
                        for key in ("brief", "theme", "sources", "relations", "output_contract"))
    old_assets, new_assets = before.get("assets"), after.get("assets")
    visual_pages = set()
    if old_assets != new_assets:
        if isinstance(old_assets, dict) and isinstance(new_assets, dict) and {k:v for k,v in old_assets.items() if k != "visual"} == {k:v for k,v in new_assets.items() if k != "visual"}:
            from presentation_visual_assets import visual_items
            old_items, new_items = visual_items(before), visual_items(after)
            changed_assets = {key for key in old_items.keys() | new_items.keys() if old_items.get(key) != new_items.get(key)}
            visual_pages = {page for document in (before, after) for page, ref in _visual_uses(document) if ref in changed_assets}
        else:
            global_change = True
    affected = []
    for index, page in enumerate(after["pages"]):
        old = old_pages.get(page["id"])
        position_changed = index >= len(before["pages"]) or before["pages"][index]["id"] != page["id"]
        if (global_change or page["id"] in visual_pages or position_changed or old != page
                or changed and (not changed.isdisjoint(_references(old, old_facts))
                                or not changed.isdisjoint(_references(page, new_facts)))):
            affected.append(page["id"])
    affected.extend(page["id"] for page in before["pages"] if page["id"] not in {p["id"] for p in after["pages"]})
    return affected


def apply_patch_to_document(document, operations, expected_revision, operation_id, *, unlock_paths=()):
    """Apply an optimistic, immutable JSON-Pointer patch and retain replay receipts."""
    validate_document(document)
    if type(expected_revision) is not int or expected_revision < 1:
        raise ValueError("expected_revision must be a positive integer")
    _text(operation_id, "operation_id")
    if not isinstance(operations, list) or not operations:
        raise ValueError("operations must be a nonempty array")
    if not isinstance(unlock_paths, (list, tuple)) or not all(isinstance(x, str) for x in unlock_paths):
        raise ValueError("unlock_paths must contain JSON Pointers")
    request_hash = document_hash({"operations": operations, "expected_revision": expected_revision,
                                  "unlock_paths": list(unlock_paths)})
    history = document.get("_patch_history", [])
    if not isinstance(history, list):
        raise ValueError("invalid patch history")
    for index, entry in enumerate(history):
        if entry.get("operation_id") == operation_id:
            if entry.get("request_hash") != request_hash:
                raise ValueError("operation_id already used for a different patch")
            if "result_snapshot" not in entry:
                raise ValueError(f"operation_id {operation_id!r} snapshot was compacted; inspect current revision {document['revision']}")
            result = deepcopy(entry["result_snapshot"])
            result["_patch_history"] = deepcopy(history[:index + 1])
            return result
    if document["revision"] != expected_revision:
        raise ValueError(f"revision conflict: expected {expected_revision}, current {document['revision']}")
    result = deepcopy(document)
    for operation in operations:
        _apply_operation(result, operation)
    remaining_locks = dict(_locks(result))
    for path, value in _locks(document):
        if path not in unlock_paths:
            if path not in remaining_locks or document_hash(remaining_locks[path]) != document_hash(value):
                raise ValueError(f"patch violates lock definition at {path}")
            if document_hash(_read_pointer(result, path)) != document_hash(value):
                raise ValueError(f"patch violates lock at {path}")
    result["revision"] += 1
    validate_document(result)
    snapshot = {key: deepcopy(value) for key, value in result.items() if key != "_patch_history"}
    receipt = {"operation_id": operation_id, "request_hash": request_hash,
               "input_revision": expected_revision, "result_revision": result["revision"],
               "affected_pages": _affected_pages(document, result),
               "result_sha256": document_hash(snapshot),
               "result_snapshot": snapshot}
    # Bound full result_snapshot retention to the most recent 8 patches to prevent O(N^2) JSON bloat
    new_history = deepcopy(history) + [receipt]
    max_snapshots = 8
    if len(new_history) > max_snapshots:
        for old in new_history[:-max_snapshots]:
            if "result_snapshot" in old:
                old.setdefault("result_sha256", document_hash(old["result_snapshot"]))
                old.pop("result_snapshot", None)
    result["_patch_history"] = new_history
    return result
