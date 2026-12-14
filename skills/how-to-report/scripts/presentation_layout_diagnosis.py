"""Read-only controls for an exhausted two-block auto_layout search.

A control is one full-width item in its original editorial context. It can
explain a failure, never qualify a pair or authorize a split or content edit.
"""

from __future__ import annotations

import hashlib
from copy import deepcopy
from functools import partial
from xml.etree import ElementTree as ET

import presentation_auto_layout as solver
from presentation_copy_budget import (
    VERBATIM_ARTIFACT_BLOCKS,
    _detect_language_profile,
    count_rendered_svg_chars,
)
from report_ppt import fingerprint

# One-sided overestimate margin measured on 593 historical component pairs.
# Missing joint renders are outside that calibration. This is a review hint only.
_COPY_MARGIN = 16
_SHARED = {"slide_header", "source_footer"}


def _repeat_hints(group):
    """Compare only literal prose inside one list. Equal labels need not be redundant."""
    hints = []

    def walk(value, path, fields):
        if isinstance(value, list):
            for n, child in enumerate(value):
                walk(child, f"{path}[{n}]", fields)
        elif isinstance(value, dict):
            for key, child in value.items():
                if key in {"metadata", "style", "source_ref", "data", "options", "alt"}:
                    continue
                name = f"{path}.{key}"
                if key in fields and isinstance(child, list):
                    occurrences = {}
                    for j, text in enumerate(child):
                        # Short captions, numbers, structured records and fact
                        # substitutions cannot establish repeated prose.
                        if isinstance(text, str) and "{{" not in text and sum(c.isalpha() for c in text) >= 8:
                            occurrences.setdefault(text, []).append(j)
                    for indices in occurrences.values():
                        if len(indices) > 1:
                            hints.append({"field": name, "indices": indices})
                walk(child, name, fields)

    for item in group["items"]:
        fields = {"lines", "bullets"}
        if solver._kind(item) == "evidence_table":
            fields.add("notes")
        walk(item, item["id"], fields)
    return hints


def _copy_parts(blocks, root, layout, expected):
    """Recover top-level text owners from this render's layout, never from ID prefixes."""
    owners = {b["id"]: solver._kind(b) for b in blocks}
    nodes = (layout or {}).get("nodes", [])
    parents = {n["id"]: n.get("parent_id") for n in nodes}
    if (
        len(owners) != len(blocks)
        or len(parents) != len(nodes)
        or not owners.keys() <= parents.keys()
        or VERBATIM_ARTIFACT_BLOCKS.intersection(owners.values())
    ):
        return None
    shared, body, seen, rendered = {}, [], set(), set()
    total = 0
    for node in root:
        if node.get("data-pptx-layer") in {"master", "layout"}:
            continue
        words = ["".join(t.itertext()) for t in node.iter() if t.tag.rsplit("}", 1)[-1] == "text"]
        if not words:
            continue
        leaf = node.get("id")
        # Classic wraps individual text leaves in a placeholder. The wrapper
        # alone does not establish ownership, especially for slot-* author IDs.
        if node.get("data-pptx-placeholder") == "body":
            if len(node) != 1 or leaf != "slot-" + node[0].get("id", ""):
                return None
            leaf = node[0].get("id")
        if not leaf or leaf in rendered:
            return None
        rendered.add(leaf)
        owner, path = leaf, set()
        while owner not in owners:
            if owner not in parents or owner in path:
                return None
            path.add(owner)
            owner = parents[owner]
        count = count_rendered_svg_chars(node)
        if not count and owners[owner] != "source_footer":
            return None
        total += count
        seen.add(owner)
        if owners[owner] in _SHARED:
            # Excluded source lines cost zero but must still match exactly.
            shared.setdefault(owner, []).append((leaf, words, count))
        else:
            body.extend(words)
    if (
        total != expected
        or seen != owners.keys()
        or any(n.get("text_ranges") and n["id"] not in rendered for n in nodes)
    ):
        return None
    return shared, body


def _copy_hint(plan, note, snapshots):
    """Compare fresh controls only when no complete paired count exists."""
    if (
        note["first_step"]["code"] != "no_joint_fit_found"
        or note["paired_copy"]["complete"]
        or note.get("scope_check") != "matched_search"
        or note.get("scope_observations") != 2
        or not snapshots
        or len(snapshots) != 2
    ):
        return None
    try:
        counts = [t["metrics"]["rendered_svg_chars"] for t in note["controls"]]
        left, right = (_copy_parts(*snap, n) for snap, n in zip(snapshots, counts, strict=True))
    except (KeyError, ValueError, TypeError, AttributeError):
        # New/partial layout metadata cannot replace the existing diagnosis.
        return None
    if left is None or right is None:
        return None
    shared, first = left
    other, second = right
    if shared != other:
        return None
    lines = [text for marks in shared.values() for _, words, _ in marks for text in words]
    if _detect_language_profile(lines + first + second) != "zh":
        return None
    common = sum(n for marks in shared.values() for _, _, n in marks)
    estimate = sum(counts) - common
    limit = plan["copy_floor"]["limit"]
    if estimate > limit + _COPY_MARGIN:
        return {
            "advisory_only": True,
            "single_rendered_chars": counts,
            "shared_chars": common,
            "estimated_combined_chars": estimate,
            "review_margin_chars": _COPY_MARGIN,
            "limit": limit,
            "review": "合排字数尚未测全。重排前先查重复表述及可合并的说明，保留事实、来源、单位和限定条件。估计值不能证明超限。",
        }
    return None


def _observe(item, blocks, snapshots, *, svg, layout_report=None, **_):
    key = item["id"]
    root = ET.fromstring(svg)
    text, font, body, lost, conflicts = solver._read_marks(root, [key])
    snapshots.append((blocks, root, layout_report))
    return {
        "svg_sha256": hashlib.sha256(svg.encode()).hexdigest(),
        "font_min_pt": round(font, 5),
        "body_min_pt": body,
        "ellipsis": lost,
        "conflicts": conflicts,
        "missing_fields": solver._missing(item, text[key]),
    }


def _controls(document, resolved, plans, p, i, plan, base, options, note):
    if "source_or_fact" in plan["failures"]:
        note["unavailable"] = "source_or_fact"
        return
    if (
        document.get("relations")
        or document.get("locks")
        or "message_architecture" in (document.get("brief") or {})
        or any("design_brief" in page for page in document["pages"])
    ):
        note["unavailable"] = "isolation_may_invalidate_relations_locks_or_message_bindings"
        return
    projected = solver._projection(document, plans, p)
    group = resolved["pages"][p]["blocks"][i]
    expected = plan.get("scope")
    note["scope_observations"] = 0
    snapshots = []
    for n, item in enumerate(group["items"]):
        draft = deepcopy(projected)
        page = draft["pages"][p]
        blocks = page["blocks"]
        # Preserve the raw references. Headers and sources remain on both
        # probes, other flow appears once, on its original side of the pair.
        before = [b for b in blocks[:i] if n == 0 or solver._kind(b) in _SHARED]
        after = [b for b in blocks[i + 1 :] if n == 1 or solver._kind(b) in _SHARED]
        ctrl_item = deepcopy(blocks[i]["items"][n])
        if ctrl_item.get("focus_role") == "equal":
            ctrl_item.pop("focus_role", None)
        page["blocks"] = before + [ctrl_item] + after
        trial = {
            "item_id": item["id"],
            "block": solver._kind(item),
            "focus_role": item.get("focus_role", "equal"),
            "flow_ids": [b["id"] for b in before + after if solver._kind(b) not in _SHARED],
        }
        note["controls"].append(trial)
        if draft.get("facts"):
            try:
                solver.resolve_document_fact_bindings(draft, solver.evaluate_facts(draft), enforce_strict=True)
            except ValueError as exc:
                trial.update(unavailable="isolation_changes_fact_bindings", reason=str(exc))
                continue
        note["preflights"] += 1
        try:
            result = solver.preflight_document(
                draft,
                page_ids=[page["id"]],
                **options,
                page_observer=partial(_observe, item, page["blocks"], snapshots),
            )
        except ValueError as exc:
            solver._failure(trial, str(exc), "expand")
            if trial["code"] == "source_or_fact":
                note["unavailable"] = "source_or_fact"
                return
            if trial["code"] == "invalid_contract" and "invalid_contract" not in plan["failures"]:
                trial["unavailable"] = "isolated_expansion_error"
            continue
        actual = fingerprint([base, result["tokens_sha256"], result["source_bindings"]])
        if expected is not None and actual != expected:
            trial["unavailable"] = "source_or_tokens_changed"
            note["unavailable"] = "source_or_tokens_changed"
            note["scope_check"] = "changed"
            return
        expected = actual
        if result["source_bindings"].get("unverified"):
            note["unverified_sources"] = result["source_bindings"]["unverified"]
        note["scope_observations"] += 1
        note["scope_check"] = (
            "matched_search"
            if plan.get("scope")
            else "matched_controls_only"
            if note["scope_observations"] == len(group["items"])
            else "no_comparator"
        )
        (result_page,) = result["pages"]
        if result_page["page_id"] != page["id"]:
            raise ValueError("single-item observation returned a different page")
        solver._assess(trial, result_page)
        if trial.get("code") == "source_or_fact":
            note["unavailable"] = "source_or_fact"
            return
        if trial.get("code") == "unmeasured":
            trial["unavailable"] = "incomplete_measurement"
    if not any("unavailable" in t for t in note["controls"]):
        n_items = len(group["items"])
        fit_count = sum(t["valid"] for t in note["controls"])
        if n_items == 2:
            note["outcome"] = ("neither_fit", "one_fit", "both_fit")[fit_count]
        elif fit_count == 0:
            note["outcome"] = "none_fit"
        elif fit_count == n_items:
            note["outcome"] = "all_fit"
        else:
            note["outcome"] = "partial_fit"
        if note["outcome"] == "both_fit" and n_items == 2 and not document["pages"][p].get("verbatim_artifact"):
            return snapshots


def _first_step(plan, note):
    controls = note["controls"]
    codes = {t.get("code") for t in [*plan["trials"], *controls] if "unavailable" not in t}
    if (
        "source_or_fact" in codes
        or note.get("unverified_sources")
        or note.get("unavailable") == "source_or_tokens_changed"
    ):
        return {"code": "evidence", "action": "verify_source_or_fact_binding"}
    for code, action in (
        ("symbol_count_domain", "verify_exact_counts_and_unit_without_rounding"),
        ("chart_numeric_domain", "verify_numeric_domain_and_units"),
        ("invalid_contract", "inspect_input_and_expansion_error"),
    ):
        if code in codes:
            return {
                "code": code,
                "action": action,
                "item_ids": [t["item_id"] for t in controls if t.get("code") == code],
            }
    if plan["copy_floor"]["minimum_excess"]:
        return {
            "code": "required_copy_over_limit",
            "action": "review_required_text_preserving_units_and_qualifiers",
            "minimum_excess": plan["copy_floor"]["minimum_excess"],
        }
    if note["outcome"] == "unresolved":
        return {"code": "insufficient_evidence", "action": "review_original_constraints_before_reflow"}
    blocked = [t for t in controls if not t["valid"]]
    if blocked:
        # A failure at full width can be height-dependent. It cannot prove
        # that the input is invalid or that a smaller variant is impossible.
        first = next((t for t in blocked if t["layer"] == "editability"), blocked[0])
        action = {
            "capacity": "review_item_and_flow_capacity",
            "copy": "review_item_and_flow_text_preserving_units_and_qualifiers",
        }.get(first["layer"], first["action"])
        return {
            "code": "single_control_rejected",
            "item_id": first["item_id"],
            "flow_ids": first["flow_ids"],
            "blocker": first["code"],
            "action": action,
        }
    stats = note["paired_copy"]
    if stats["complete"] and stats["over_limit"] == stats["complete"]:
        return {
            "code": "observed_pair_copy_over_limit",
            "action": "review_combined_text_preserving_units_and_qualifiers",
        }
    if "unmeasured" in codes:
        return {"code": "incomplete_measurement", "action": "inspect_renderer_or_resource"}
    # A layer shared by every attempted pair is stronger evidence than the
    # most frequent failure. Mixed failures cannot justify a unique cause.
    layers = set.intersection(
        *({issue["layer"] for issue in [t, *t.get("additional_blockers", ())]} for t in plan["trials"])
    )
    action = "review_alternate_representation_or_semantic_split"
    for layer in ("editability", "visibility", "readability", "capacity"):
        if layer in layers:
            action = solver._ACTION[layer]
            break
    return {"code": "no_joint_fit_found", "action": action, "common_layers": sorted(layers)}


def diagnose_failure(document, resolved, plans, p, i, plan, base, options, note):
    """Annotate an already rejected page; never reuse these observations as cached failures."""
    note["scope"] = "Full-width item and retained flow only. No split, content edit or publication authorized."
    note["copy_policy"] = "Consolidate only verified repetition. Retain facts, sources, units and qualifiers."
    complete = [
        t["metrics"]["rendered_svg_chars"]
        for t in plan["trials"]
        if "metrics" in t and not t["metrics"]["missing_fields"] and not t["metrics"]["ellipsis"]
    ]
    over = sum(n > plan["copy_floor"]["limit"] for n in complete)
    note["paired_copy"] = {
        "trials": len(plan["trials"]),
        "complete": len(complete),
        "over_limit": over,
        "minimum_observed_chars": min(complete, default=None),
    }
    try:
        snapshots = _controls(document, resolved, plans, p, i, plan, base, options, note)
        note["first_step"] = _first_step(plan, note)
        hint = _copy_hint(plan, note, snapshots)
        if hint:
            note["copy_hint"] = hint
        if (
            hint
            or over
            or plan["copy_floor"]["minimum_excess"]
            or any(t.get("layer") == "copy" for t in note["controls"])
        ):
            hints = _repeat_hints(document["pages"][p]["blocks"][i])
            if hints:
                note["repeated_prose_for_review_only"] = hints
    finally:
        # Control-only evidence must not issue its own alternative repair orders.
        for trial in note["controls"]:
            for issue in [trial, *trial.get("additional_blockers", ())]:
                issue.pop("action", None)
            if "diagnostic" in trial:
                trial["diagnostic"] = {k: v for k, v in trial["diagnostic"].items() if k != "suggestions"}
