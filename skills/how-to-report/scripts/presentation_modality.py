"""Modality Allocation Engine — Item 2 Cognitive Presentation Module.

Pure Python 3.10+ stdlib (zero third-party dependencies, `python -I` portable).

Jointly allocates slide content across four first-class delivery channels:
  1. `on_slide_visual`       — primary diagram / chart / structured visual
  2. `on_slide_text_anchor`  — concise thesis title + takeaway + minimal labels
  3. `speaker_notes`         — first-class spoken/presenter narrative track
  4. `appendix_backup`       — overflow granular tables, proofs, and backup detail

Adapts cleanly to `delivery_mode in ("live_oral", "async_read", "hybrid")`
while strictly honoring the repository's locked `report-standard.md` 200-char
Chinese on-slide ceiling (never loosening hard copy-budget rules).
"""
from __future__ import annotations

import re
from typing import Any


DELIVERY_MODE_PROFILES: dict[str, dict[str, Any]] = {
    "live_oral": {
        "label": "现场口头汇报 (Live Oral Presentation)",
        "on_slide_cjk_target": 120,
        "on_slide_cjk_hard_max": 200,
        "on_slide_en_words_target": 55,
        "speaker_notes_required": True,
        "speaker_notes_min_chars": 45,
        "visual_dominance_target": "high",
        "guidance": (
            "Slide carries thesis + primary visual + key data anchors only; move narrative transitions, "
            "verbal caveats, and Q&A defense into first-class speaker_notes; move dense tables to appendix_backup."
        ),
    },
    "async_read": {
        "label": "异步独立阅读 (Async Self-Contained Read-Ahead)",
        "on_slide_cjk_target": 185,
        "on_slide_cjk_hard_max": 200,
        "on_slide_en_words_target": 95,
        "speaker_notes_required": False,
        "speaker_notes_min_chars": 0,
        "visual_dominance_target": "balanced",
        "guidance": (
            "Slide must stand alone without a presenter: explicit conclusion, source/unit anchor, and decision "
            "condition stay visible on slide (still <= 200 CJK chars); detailed proof tables move to appendix_backup."
        ),
    },
    "hybrid": {
        "label": "现场+会后留档混合 (Hybrid Live + Leave-Behind)",
        "on_slide_cjk_target": 165,
        "on_slide_cjk_hard_max": 200,
        "on_slide_en_words_target": 80,
        "speaker_notes_required": True,
        "speaker_notes_min_chars": 30,
        "visual_dominance_target": "balanced_high",
        "guidance": (
            "Keep on-slide text crisp (<= 165–200 CJK chars) with self-contained takeaway + primary visual; "
            "place presenter pacing, counter-argument prep, and extra examples in first-class speaker_notes."
        ),
    },
}

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")
_EN_WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9'-]*")


def _extract_visible_text(node: Any, out: list[str]) -> None:
    if isinstance(node, str):
        s = node.strip()
        if s:
            out.append(s)
    elif isinstance(node, list):
        for x in node:
            _extract_visible_text(x, out)
    elif isinstance(node, dict):
        skip_keys = {
            "id", "page_id", "block", "type", "intent", "job", "notes", "speaker_notes",
            "appendix_backup", "visual_task", "style", "variant", "theme", "color", "icon",
            "svg", "svg_path", "image_path", "source_ref", "metadata",
        }
        for k, v in node.items():
            if k in skip_keys:
                continue
            _extract_visible_text(v, out)


def allocate_modality(
    slide_spec: dict[str, Any],
    *,
    delivery_mode: str = "hybrid",
    audience_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute a four-channel modality allocation & advisory rebalancing plan for one slide."""
    mode = str(delivery_mode or "hybrid").strip().lower()
    if mode not in DELIVERY_MODE_PROFILES:
        mode = "hybrid"
    prof = dict(DELIVERY_MODE_PROFILES[mode])

    # Time-constrained live audiences tighten the soft target (never loosening the 200 hard max)
    time_budget_s = None
    if isinstance(audience_context, dict):
        ct = audience_context.get("current_task") if isinstance(audience_context.get("current_task"), dict) else audience_context
        tb = ct.get("time_budget_seconds") if isinstance(ct, dict) else None
        if isinstance(tb, (int, float)) and tb > 0:
            time_budget_s = int(tb)
            if time_budget_s <= 600 and mode in {"live_oral", "hybrid"}:
                prof["on_slide_cjk_target"] = min(prof["on_slide_cjk_target"], 135)

    visible_parts: list[str] = []
    _extract_visible_text(slide_spec, visible_parts)
    joined = " ".join(visible_parts)
    cjk_chars = len(_CJK_RE.findall(joined))
    en_words = len(_EN_WORD_RE.findall(joined))

    notes_raw = slide_spec.get("speaker_notes") or slide_spec.get("notes") or ""
    if isinstance(notes_raw, list):
        notes_text = " ".join(str(x) for x in notes_raw)
    else:
        notes_text = str(notes_raw or "").strip()
    notes_chars = len(notes_text)

    blocks = [b for b in (slide_spec.get("blocks") or []) if isinstance(b, dict)]
    visual_blocks = [
        str(b.get("block") or b.get("type") or "")
        for b in blocks
        if str(b.get("block") or b.get("type") or "").startswith(("ui.", "ft.", "chart"))
        and str(b.get("block") or "") not in {"ui.callout_banner", "callout_banner"}
    ]
    is_verbatim = any(
        str(b.get("block") or "") in {"ui.form_template", "ui.verbatim_card"} or bool(b.get("verbatim"))
        for b in blocks
    )

    actions: list[str] = []
    shift_to_notes = False
    shift_to_appendix = False

    if not is_verbatim and cjk_chars > prof["on_slide_cjk_hard_max"]:
        shift_to_appendix = True
        shift_to_notes = True
        actions.append(
            f"Visible CJK text ({cjk_chars}) exceeds hard ceiling ({prof['on_slide_cjk_hard_max']}): "
            "compress on-slide text to concise anchors and move detail into speaker_notes / appendix_backup."
        )
    elif not is_verbatim and (cjk_chars > prof["on_slide_cjk_target"] or en_words > prof["on_slide_en_words_target"]):
        shift_to_notes = True
        actions.append(
            f"On-slide copy ({cjk_chars} CJK / {en_words} EN words) exceeds {mode} target "
            f"({prof['on_slide_cjk_target']} CJK / {prof['on_slide_en_words_target']} EN words); offload elaboration to speaker_notes."
        )

    if prof["speaker_notes_required"] and notes_chars < prof["speaker_notes_min_chars"]:
        actions.append(
            f"Delivery mode '{mode}' treats speaker_notes as first-class (current {notes_chars} chars < {prof['speaker_notes_min_chars']}): "
            "populate spoken framing, evidence citation, and boundary caveat in speaker_notes."
        )

    if not visual_blocks and str(slide_spec.get("intent") or "").lower() not in {"cover", "toc", "chapter", "ending", "closing"}:
        actions.append("No primary visual block detected; add one structured diagram/chart in on_slide_visual rather than relying on prose alone.")

    return {
        "advisory_only": True,
        "delivery_mode": mode,
        "time_budget_seconds": time_budget_s,
        "verbatim_exempt": is_verbatim,
        "channels": {
            "on_slide_visual": {
                "visual_blocks": visual_blocks,
                "has_primary_visual": bool(visual_blocks),
                "dominance_target": prof["visual_dominance_target"],
            },
            "on_slide_text_anchor": {
                "cjk_chars": cjk_chars,
                "en_words": en_words,
                "cjk_target": prof["on_slide_cjk_target"],
                "cjk_hard_max": prof["on_slide_cjk_hard_max"],
                "en_words_target": prof["on_slide_en_words_target"],
                "within_target": is_verbatim or (cjk_chars <= prof["on_slide_cjk_target"] and en_words <= prof["on_slide_en_words_target"]),
            },
            "speaker_notes": {
                "first_class": True,
                "required": prof["speaker_notes_required"],
                "current_chars": notes_chars,
                "min_recommended_chars": prof["speaker_notes_min_chars"],
                "populated": notes_chars >= prof["speaker_notes_min_chars"],
                "recommended_slots": ["transition_hook", "evidence_citation", "boundary_or_counterargument", "qa_backup"],
            },
            "appendix_backup": {
                "offload_recommended": shift_to_appendix,
                "candidates": ["granular_rows", "methodology_derivation", "full_source_excerpt"] if shift_to_appendix else [],
            },
        },
        "rebalance_flags": {
            "shift_to_speaker_notes": shift_to_notes,
            "shift_to_appendix_backup": shift_to_appendix,
        },
        "actions": actions,
        "guidance": prof["guidance"],
    }


def audit_deck_modality(
    author: dict[str, Any],
    *,
    delivery_mode: str = "hybrid",
    audience_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run four-channel modality allocation audit across all content pages in a deck."""
    non_content = {"cover", "toc", "chapter", "section", "ending", "closing", "divider"}
    per_page: list[dict[str, Any]] = []
    missing_notes_pages: list[str] = []
    offload_pages: list[str] = []

    for page in author.get("pages") or []:
        if not isinstance(page, dict):
            continue
        pid = str(page.get("id") or "")
        intent = str(page.get("intent") or "").strip().lower()
        if not pid or intent in non_content:
            continue
        alloc = allocate_modality(page, delivery_mode=delivery_mode, audience_context=audience_context)
        per_page.append({"page_id": pid, **alloc})
        if alloc["channels"]["speaker_notes"]["required"] and not alloc["channels"]["speaker_notes"]["populated"]:
            missing_notes_pages.append(pid)
        if alloc["rebalance_flags"]["shift_to_speaker_notes"] or alloc["rebalance_flags"]["shift_to_appendix_backup"]:
            offload_pages.append(pid)

    return {
        "advisory_only": True,
        "delivery_mode": delivery_mode,
        "evaluated_pages": len(per_page),
        "missing_speaker_notes_pages": missing_notes_pages,
        "offload_recommended_pages": offload_pages,
        "pages": per_page,
    }
