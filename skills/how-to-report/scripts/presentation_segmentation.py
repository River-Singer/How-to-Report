"""Cognitive Segmentation Planner — Item 2 Cognitive Presentation Module.

Pure Python 3.10+ stdlib (zero third-party dependencies, `python -I` portable).

Implements two evidence-backed cognitive load safeguards (Sweller / Mayer):
1. Anti-Split-Attention Binding Groups:
   Detects when explanatory callouts, legends, or detached notes are separated
   from the visual target they describe, and returns explicit co-location
   `binding_groups` so labels stay attached to visual marks.
2. Progressive Disclosure Multi-Step Planner:
   When a single slide exceeds cognitive working-memory chunk limits
   (entities > 7, edges > 9, visual blocks > 5, or visible CJK chars > 200),
   proposes a deterministic 2–4 step Progressive Disclosure split plan
   (skeleton -> main flow/metrics -> exceptions/decision) instead of silently
   shrinking fonts or dropping business facts.
"""
from __future__ import annotations

import re
from typing import Any


_CJK_RE = re.compile(r"[\u4e00-\u9fff]")
_LEGEND_REF_RE = re.compile(r"(?:如图|见图|见左|见右|如下表|见下表|图例|注[:：]|see chart|see left|see right|legend|figure\s*\d+)", re.I)


def _count_entities_and_edges(blocks: list[dict[str, Any]]) -> tuple[int, int, list[dict[str, Any]]]:
    """Count visual entities, edges, and candidate binding targets across blocks."""
    entities = 0
    edges = 0
    visual_targets: list[dict[str, Any]] = []

    for idx, blk in enumerate(blocks):
        bid = str(blk.get("id") or f"blk-{idx}")
        btype = str(blk.get("block") or blk.get("type") or "")
        local_e = 0
        local_edges = 0
        for key in ("nodes", "steps", "stages", "items", "cards", "options", "lanes", "rows", "tasks", "bars", "pillars", "segments"):
            val = blk.get(key)
            if isinstance(val, list):
                local_e += len(val)
        for ekey in ("edges", "links", "connections", "arrows", "messages", "dependencies", "branches"):
            evals = blk.get(ekey)
            if isinstance(evals, list):
                local_edges += len(evals)
        # Nested columns/children in split/stack composites
        for ckey in ("columns", "children", "blocks"):
            sub = blk.get(ckey)
            if isinstance(sub, list):
                se, sed, sub_t = _count_entities_and_edges([x for x in sub if isinstance(x, dict)])
                local_e += se
                local_edges += sed
                visual_targets.extend(sub_t)

        entities += local_e
        edges += local_edges
        if btype.startswith(("ui.", "ft.", "chart")) and btype not in {"ui.callout_banner", "callout_banner"}:
            visual_targets.append({
                "block_id": bid,
                "block_type": btype,
                "entity_count": local_e,
                "edge_count": local_edges,
                "has_inline_labels": bool(blk.get("annotations") or blk.get("callouts") or blk.get("data_labels")),
            })
    return entities, edges, visual_targets


def _extract_cjk_chars(node: Any) -> int:
    if isinstance(node, str):
        return len(_CJK_RE.findall(node))
    if isinstance(node, list):
        return sum(_extract_cjk_chars(x) for x in node)
    if isinstance(node, dict):
        skip = {"id", "block", "type", "notes", "speaker_notes", "svg", "metadata", "style", "variant", "color"}
        return sum(_extract_cjk_chars(v) for k, v in node.items() if k not in skip)
    return 0


def plan_cognitive_segmentation(
    slide_spec: dict[str, Any],
    *,
    entity_ceiling: int = 7,
    edge_ceiling: int = 9,
    block_ceiling: int = 5,
    cjk_ceiling: int = 200,
) -> dict[str, Any]:
    """Compute anti-split-attention binding groups and progressive disclosure split plan."""
    blocks = [b for b in (slide_spec.get("blocks") or []) if isinstance(b, dict)]
    entities, edges, visual_targets = _count_entities_and_edges(blocks)
    cjk_chars = _extract_cjk_chars(slide_spec)
    is_verbatim = any(
        str(b.get("block") or "") in {"ui.form_template", "ui.verbatim_card"} or bool(b.get("verbatim"))
        for b in blocks
    )

    # 1) Anti-split-attention binding analysis
    detached_text_blocks: list[dict[str, Any]] = []
    for idx, blk in enumerate(blocks):
        btype = str(blk.get("block") or blk.get("type") or "")
        if btype in {"ui.callout_banner", "callout_banner", "text", "paragraph", "bullets", "ui.bullet_list", "ui.key_points"}:
            raw_txt = " ".join(str(blk.get(k) or "") for k in ("title", "label", "text", "summary"))
            if isinstance(blk.get("items"), list):
                raw_txt += " " + " ".join(str(x) for x in blk["items"])
            has_cross_ref = bool(_LEGEND_REF_RE.search(raw_txt))
            detached_text_blocks.append({
                "block_id": str(blk.get("id") or f"txt-{idx}"),
                "block_type": btype,
                "explicit_cross_reference": has_cross_ref,
            })

    binding_groups: list[dict[str, Any]] = []
    if visual_targets:
        primary_vt = max(visual_targets, key=lambda t: (t["entity_count"] + t["edge_count"], t["block_id"]))
        bound_ids = [d["block_id"] for d in detached_text_blocks]
        explicit_refs = [d["block_id"] for d in detached_text_blocks if d["explicit_cross_reference"]]
        split_risk = "low"
        if explicit_refs or (len(detached_text_blocks) >= 2 and not primary_vt["has_inline_labels"]):
            split_risk = "high"
        elif len(detached_text_blocks) >= 1 and primary_vt["entity_count"] >= 5 and not primary_vt["has_inline_labels"]:
            split_risk = "medium"
        binding_groups.append({
            "group_id": f"bind-{primary_vt['block_id']}",
            "visual_target_id": primary_vt["block_id"],
            "visual_target_type": primary_vt["block_type"],
            "bound_label_block_ids": bound_ids,
            "explicit_cross_reference_ids": explicit_refs,
            "split_attention_risk": split_risk,
            "co_location_guidance": (
                "Embed short direct data/callout labels adjacent to the target nodes or bars rather than "
                "forcing the reader to scan back and forth between diagram and detached prose/legend."
                if split_risk != "low"
                else "Visual target and text anchor are tightly coupled."
            ),
        })
    else:
        split_risk = "low"

    # 2) Progressive Disclosure multi-step planner
    triggers: list[str] = []
    if not is_verbatim:
        if entities > entity_ceiling:
            triggers.append(f"entity_count({entities}) > cognitive_chunk_ceiling({entity_ceiling})")
        if edges > edge_ceiling:
            triggers.append(f"edge_count({edges}) > cognitive_edge_ceiling({edge_ceiling})")
        if len(blocks) > block_ceiling:
            triggers.append(f"top_level_blocks({len(blocks)}) > block_ceiling({block_ceiling})")
        if cjk_chars > cjk_ceiling:
            triggers.append(f"visible_cjk_chars({cjk_chars}) > hard_limit({cjk_ceiling})")

    recommended = len(triggers) > 0
    steps: list[dict[str, Any]] = []
    if recommended:
        if entities >= entity_ceiling * 2 or edges >= edge_ceiling * 2:
            steps = [
                {"step": 1, "role": "macro_skeleton", "focus": "Show top-level zones / layers / roles only (3–5 anchors) to establish mental frame."},
                {"step": 2, "role": "primary_path", "focus": "Reveal main happy-path flow or core quantitative comparison while dimming background zones."},
                {"step": 3, "role": "exceptions_and_risks", "focus": "Highlight bottlenecks, conditional branches, or blocking dependencies with inline callouts."},
                {"step": 4, "role": "decision_action", "focus": "Lock ownership, threshold trigger, and next milestone; keep granular specs in appendix."},
            ]
        else:
            steps = [
                {"step": 1, "role": "structure_and_baseline", "focus": "Present clean system/process structure with primary quantitative baseline (<= 7 chunks)."},
                {"step": 2, "role": "delta_and_decision", "focus": "Overlay highlighted bottlenecks, exception paths, and decision callout while offloading detail to notes/appendix."},
            ]

    return {
        "advisory_only": True,
        "metrics": {
            "entity_count": entities,
            "edge_count": edges,
            "top_level_block_count": len(blocks),
            "visible_cjk_chars": cjk_chars,
            "verbatim_exempt": is_verbatim,
        },
        "thresholds": {
            "entity_ceiling": entity_ceiling,
            "edge_ceiling": edge_ceiling,
            "block_ceiling": block_ceiling,
            "cjk_ceiling": cjk_ceiling,
        },
        "split_attention_risk": split_risk,
        "binding_groups": binding_groups,
        "progressive_disclosure": {
            "recommended": recommended,
            "trigger_reasons": triggers,
            "step_count": len(steps),
            "steps": steps,
        },
    }
