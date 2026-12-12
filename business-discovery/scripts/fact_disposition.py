#!/usr/bin/env python3
"""Deterministic Same-Source Multi-Scene `fact_disposition` Ledger & Hard Audit Gates.

Pure-stdlib module packaged cleanly into `how-to-report`, `report-audit`, and `business-discovery`.
Enforces three deterministic guarantees when compiling one frozen evidence base `E` into multiple
scene-adapted deliverables `s = (a, d, k, m, t, p, b)`:
  1. Unauthorized Disclosure Leakage Gate (`unauthorized_disclosure_leak`):
     Facts outside `scene_brief.allowed_scopes` (or explicitly marked `excluded_unauthorized`) must
     never appear anywhere across main slides, backup slides, speaker `notes`, or embedded chart/table data.
  2. Same-Page Co-Visible Qualifier Lock (`missing_co_visible_qualifier`):
     Whenever a fact `F1` declares `requires_co_visible: [F2, ...]`, every page visibly showing `F1`
     must visibly display `F2` on THAT EXACT SAME PAGE (hiding `F2` in speaker `notes` or a separate
     `backup` page is blocked).
  3. Complete Fact Disposition Accountability (`incomplete_fact_disposition` & placement consistency):
     Every fact in the frozen evidence registry must carry an explicit disposition
     (`hero | body | backup | omitted_irrelevant | excluded_unauthorized`), non-empty rationale,
     and valid `page_ids` matching the slide section (`main` vs `backup`).

Strictly avoids all `audit_checklist.FORBIDDEN_CHECKLIST_KEYS` so its output can be embedded directly
inside author-side `audit-checklist.json`.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
from typing import Any
from xml.etree import ElementTree as ET

SCENE_BRIEF_SCHEMA = "htr.scene-brief.v1"
FACT_DISPOSITION_SCHEMA = "htr.fact-disposition.v1"

SCENE_BRIEF_FIELDS = (
    "audience_relation",
    "decision_task",
    "prior_knowledge",
    "medium",
    "time_budget_seconds",
    "allowed_scopes",
    "brand_master",
)

VALID_DISPOSITIONS = frozenset({
    "hero",
    "body",
    "backup",
    "omitted_irrelevant",
    "excluded_unauthorized",
})

VISIBLE_DISPOSITIONS = frozenset({"hero", "body", "backup"})

_STRUCTURAL_SKIP_KEYS = frozenset({
    "id", "block", "type", "kind", "intent", "page_role", "section",
    "style", "card_style", "table_style", "flow_style", "tone", "variant",
    "palette_id", "theme_pack", "design", "chart_type", "svg_path", "source_ref",
    "padding", "gap", "justify", "align", "width", "height", "x", "y", "w", "h",
    "ratio", "weights", "col_widths", "row_heights", "color", "accent", "fill", "stroke",
})

_CHART_DATA_KEYS = frozenset({
    "data", "series", "values", "categories", "labels", "rows", "columns", "headers",
    "points", "links", "nodes", "annotations", "callouts", "footnotes", "source",
})

_WS_RE = re.compile(r"\s+")


def _norm_ws(text: str) -> str:
    return _WS_RE.sub(" ", str(text or "")).strip().lower()


def _compact_norm(text: str) -> str:
    """Whitespace-stripped lowercase string for resilient CJK/number token matching (e.g. '2 万元' == '2万元')."""
    return _WS_RE.sub("", str(text or "")).lower()


def _token_in_text(token: str, raw_text: str) -> bool:
    t_norm = _norm_ws(token)
    if not t_norm:
        return False
    if t_norm in _norm_ws(raw_text):
        return True
    t_compact = _compact_norm(token)
    if len(t_compact) >= 2 and t_compact in _compact_norm(raw_text):
        return True
    return False


def _snippet_around(raw_text: str, token: str, radius: int = 36) -> str:
    raw = _WS_RE.sub(" ", str(raw_text or "")).strip()
    if not raw:
        return ""
    idx = raw.lower().find(_norm_ws(token))
    if idx >= 0:
        lo = max(0, idx - radius)
        hi = min(len(raw), idx + len(token) + radius)
        return raw[lo:hi]
    return raw[: min(len(raw), 96)]


def _extract_svg_text(svg_markup: str) -> list[str]:
    out: list[str] = []
    if not isinstance(svg_markup, str) or "<" not in svg_markup:
        return out
    try:
        root = ET.fromstring(svg_markup)
    except ET.ParseError:
        return out
    for el in root.iter():
        if el.tag.endswith("text") or el.tag.endswith("tspan"):
            txt = "".join(el.itertext()).strip()
            if txt:
                out.append(txt)
    return out


def _collect_visible_strings(node: Any, out: list[str]) -> None:
    if isinstance(node, str):
        s = node.strip()
        if s:
            out.append(s)
    elif isinstance(node, (int, float)) and not isinstance(node, bool):
        out.append(str(node))
    elif isinstance(node, list):
        for item in node:
            _collect_visible_strings(item, out)
    elif isinstance(node, dict):
        if node.get("type") == "canvas_svg" and isinstance(node.get("svg"), str):
            out.extend(_extract_svg_text(node["svg"]))
        elif node.get("block") == "custom_svg" and isinstance(node.get("svg"), str):
            out.extend(_extract_svg_text(node["svg"]))
        for k, v in node.items():
            if k in _STRUCTURAL_SKIP_KEYS or k in {"job", "svg"}:
                continue
            _collect_visible_strings(v, out)


def _collect_chart_table_data_strings(node: Any, out: list[str], *, in_data_subtree: bool = False) -> None:
    if isinstance(node, dict):
        bname = str(node.get("block") or node.get("type") or "").lower()
        is_data_block = in_data_subtree or bname in {
            "ft_chart", "chart", "data_table", "evidence_table", "comparison_table",
            "table", "kpi_strip", "metric_strip", "budget_bridge", "bridge_gap",
        }
        for k, v in node.items():
            if k in _STRUCTURAL_SKIP_KEYS or k in {"svg"}:
                continue
            sub_in = is_data_block or (k in _CHART_DATA_KEYS)
            if sub_in:
                if isinstance(v, (str, int, float)) and not isinstance(v, bool):
                    s = str(v).strip()
                    if s:
                        out.append(s)
                else:
                    _collect_chart_table_data_strings(v, out, in_data_subtree=True)
            else:
                _collect_chart_table_data_strings(v, out, in_data_subtree=False)
    elif isinstance(node, list):
        for item in node:
            if in_data_subtree and isinstance(item, (str, int, float)) and not isinstance(item, bool):
                s = str(item).strip()
                if s:
                    out.append(s)
            else:
                _collect_chart_table_data_strings(item, out, in_data_subtree=in_data_subtree)


def _page_section(page: dict) -> str:
    raw_sec = str(page.get("section") or "").strip().lower()
    if (
        raw_sec in {"backup", "appendix"}
        or str(page.get("page_role") or "").strip().lower() in {"backup", "divider"}
        or str(page.get("intent") or "").strip().lower() == "appendix"
    ):
        return "backup"
    return "main"


def validate_scene_brief(scene_brief: Any) -> dict[str, Any]:
    """Validate 7-tuple scene brief `s=(a, d, k, m, t, p, b)` without emitting forbidden verdict keys."""
    if not isinstance(scene_brief, dict) or not scene_brief:
        return {
            "configured": False,
            "audience_relation": None,
            "decision_task": None,
            "prior_knowledge": None,
            "medium": None,
            "time_budget_seconds": None,
            "allowed_scopes": [],
            "brand_master": None,
            "missing_fields": list(SCENE_BRIEF_FIELDS),
            "validation_issues": [],
        }

    issues: list[str] = []
    missing: list[str] = []
    for fld in ("audience_relation", "decision_task", "allowed_scopes"):
        val = scene_brief.get(fld)
        if val is None or (isinstance(val, (str, list)) and len(val) == 0):
            missing.append(fld)

    allowed_raw = scene_brief.get("allowed_scopes")
    allowed_scopes: list[str] = []
    if allowed_raw is not None:
        if not isinstance(allowed_raw, list) or not all(isinstance(x, str) and x.strip() for x in allowed_raw):
            issues.append("scene_brief.allowed_scopes must be a list of non-empty scope strings")
        else:
            allowed_scopes = [x.strip() for x in allowed_raw]

    tb = scene_brief.get("time_budget_seconds")
    tb_clean: int | None = None
    if tb is not None:
        if isinstance(tb, bool) or not isinstance(tb, (int, float)) or tb <= 0:
            issues.append("scene_brief.time_budget_seconds must be a positive number")
        else:
            tb_clean = int(tb)

    return {
        "configured": True,
        "audience_relation": str(scene_brief.get("audience_relation") or "").strip() or None,
        "decision_task": str(scene_brief.get("decision_task") or "").strip() or None,
        "prior_knowledge": str(scene_brief.get("prior_knowledge") or "").strip() or None,
        "medium": str(scene_brief.get("medium") or "").strip() or None,
        "time_budget_seconds": tb_clean,
        "allowed_scopes": allowed_scopes,
        "brand_master": str(scene_brief.get("brand_master") or "").strip() or None,
        "missing_fields": missing,
        "validation_issues": issues,
    }


def _normalize_fact_registry(author_doc: dict) -> tuple[dict[str, dict[str, Any]], list[str]]:
    """Normalize frozen facts from `fact_registry` (list/dict) or rich `facts` (list/dict).

    Unifies `facts.value` with `fact_registry.text` so disclosure scanning never silently
    misses facts authored via `facts.<id>.value`. Returns `(registry, config_errors)`.
    """
    config_errors: list[str] = []
    raw = author_doc.get("fact_registry")
    if raw is None:
        raw = author_doc.get("facts")
    registry: dict[str, dict[str, Any]] = {}

    def _canonical_entry(fid: str, item: dict[str, Any]) -> dict[str, Any]:
        rec = dict(item, id=fid)
        if not str(rec.get("text") or "").strip():
            val = rec.get("value")
            if isinstance(val, (str, int, float)) and not isinstance(val, bool) and str(val).strip():
                rec["text"] = str(val).strip()
        return rec

    if isinstance(raw, list):
        for idx, item in enumerate(raw):
            if isinstance(item, dict) and str(item.get("id") or "").strip():
                fid = str(item["id"]).strip()
                registry[fid] = _canonical_entry(fid, item)
            else:
                config_errors.append(f"fact_registry[{idx}] must be an object with non-empty string id")
    elif isinstance(raw, dict):
        for k, v in raw.items():
            fid = str(k).strip()
            if not fid:
                continue
            if isinstance(v, dict):
                registry[fid] = _canonical_entry(str(v.get("id") or fid).strip(), v)
            elif isinstance(v, (str, int, float)) and not isinstance(v, bool) and str(v).strip():
                registry[fid] = {"id": fid, "text": str(v).strip()}
            else:
                config_errors.append(f"facts.{fid} has unsupported value type {type(v).__name__}")
    elif raw is not None:
        config_errors.append(f"fact_registry/facts must be list or dict, got {type(raw).__name__}")
    return registry, config_errors


def _normalize_fact_disposition(author_doc: dict) -> tuple[dict[str, dict[str, Any]], list[str]]:
    config_errors: list[str] = []
    raw = author_doc.get("fact_disposition")
    out: dict[str, dict[str, Any]] = {}
    if isinstance(raw, list):
        for idx, item in enumerate(raw):
            if isinstance(item, dict) and str(item.get("fact_id") or "").strip():
                fid = str(item["fact_id"]).strip()
                out[fid] = dict(item, fact_id=fid)
            else:
                config_errors.append(f"fact_disposition[{idx}] must be an object with non-empty fact_id")
    elif isinstance(raw, dict):
        for k, v in raw.items():
            fid = str(k).strip()
            if not fid:
                continue
            if isinstance(v, dict):
                out[fid] = dict(v, fact_id=str(v.get("fact_id") or fid).strip())
            else:
                config_errors.append(f"fact_disposition.{fid} must be an object, got {type(v).__name__}")
    elif raw is not None:
        config_errors.append(f"fact_disposition must be list or dict, got {type(raw).__name__}")
    return out, config_errors


def _validate_str_list_field(rec: dict[str, Any], field: str, fid: str, config_errors: list[str]) -> list[str]:
    """Strictly validate list-of-strings fields; non-list/bool/int values emit explicit config_errors."""
    raw = rec.get(field)
    if raw is None:
        return []
    if not isinstance(raw, list):
        config_errors.append(f"fact {fid!r}.{field} must be a list of strings, got {type(raw).__name__} ({raw!r})")
        return []
    out: list[str] = []
    for idx, item in enumerate(raw):
        if isinstance(item, bool) or not isinstance(item, str) or not item.strip():
            config_errors.append(f"fact {fid!r}.{field}[{idx}] must be a non-empty string, got {type(item).__name__} ({item!r})")
            continue
        out.append(item.strip())
    return out


def _is_multi_scene_configured(author_doc: dict, registry: dict[str, dict], disposition: dict[str, dict]) -> bool:
    if disposition:
        return True
    if author_doc.get("fact_registry"):
        return True
    sb = (author_doc.get("brief") or {}).get("scene_brief")
    if isinstance(sb, dict) and (sb.get("allowed_scopes") is not None or sb.get("audience_relation") or sb.get("decision_task")):
        return True
    for rec in registry.values():
        if any(k in rec for k in ("disclosure_scope", "requires_co_visible", "forbidden_tokens", "co_visible_tokens", "co_visible_token_groups")):
            return True
    return False


def _fact_forbidden_tokens(rec: dict[str, Any], fid: str, config_errors: list[str]) -> list[str]:
    toks = _validate_str_list_field(rec, "forbidden_tokens", fid, config_errors)
    if toks:
        return toks
    toks = _validate_str_list_field(rec, "match_tokens", fid, config_errors)
    if toks:
        return toks
    txt = str(rec.get("text") or rec.get("value") or rec.get("summary") or "").strip()
    if len(txt) >= 4:
        return [txt]
    return []


def _check_qualifier_visible(qual_rec: dict[str, Any], visible_text: str, config_errors: list[str] | None = None) -> tuple[bool, list[str]]:
    """Return (is_visible_on_page, missing_token_hints)."""
    fid = str(qual_rec.get("id") or "?")
    errs = config_errors if config_errors is not None else []
    groups = qual_rec.get("co_visible_token_groups")
    if groups is not None:
        if not isinstance(groups, list):
            errs.append(f"fact {fid!r}.co_visible_token_groups must be a list of string lists, got {type(groups).__name__}")
            return False, [f"qualifier:{fid}:invalid_co_visible_token_groups"]
        if groups:
            missing_groups: list[str] = []
            for gidx, grp in enumerate(groups):
                if not isinstance(grp, list) or not grp or any(isinstance(t, bool) or not isinstance(t, str) for t in grp):
                    errs.append(f"fact {fid!r}.co_visible_token_groups[{gidx}] must be a non-empty list of strings")
                    missing_groups.append(f"invalid_group[{gidx}]")
                    continue
                if not any(_token_in_text(tok, visible_text) for tok in grp if tok.strip()):
                    missing_groups.append(" / ".join(tok for tok in grp[:3]))
            return (len(missing_groups) == 0), missing_groups

    tokens = _validate_str_list_field(qual_rec, "co_visible_tokens", fid, errs)
    if not tokens:
        tokens = _validate_str_list_field(qual_rec, "match_tokens", fid, errs)
    if not tokens:
        txt = str(qual_rec.get("text") or qual_rec.get("value") or qual_rec.get("summary") or "").strip()
        if txt:
            tokens = [txt]
    if not tokens:
        return False, [f"qualifier:{fid}:no_tokens_defined"]
    if any(_token_in_text(tok, visible_text) for tok in tokens):
        return True, []
    return False, tokens[:4]


def audit_deck_fact_disposition(author_doc: dict[str, Any]) -> dict[str, Any]:
    """Run deterministic same-source multi-scene hard gates on an `author.json` document.

    Returns a non-verdict structured dictionary strictly free of `audit_checklist.FORBIDDEN_CHECKLIST_KEYS`.
    Explicitly distinguishes `check_state` in {`unconfigured`, `config_error`, `checked`}.
    """
    if not isinstance(author_doc, dict):
        return {
            "schema": FACT_DISPOSITION_SCHEMA,
            "configured": False,
            "check_state": "unconfigured",
            "scene_brief_summary": validate_scene_brief(None),
            "total_facts": 0,
            "disposed_facts": 0,
            "disposition_counts": {k: 0 for k in sorted(VALID_DISPOSITIONS)},
            "fact_ledger": [],
            "unauthorized_leak_hits": [],
            "missing_co_visible_hits": [],
            "incomplete_disposition_facts": [],
            "placement_mismatch_issues": [],
            "config_errors": [],
            "blocking_violation_count": 0,
        }

    sb_raw = (author_doc.get("brief") or {}).get("scene_brief")
    sb_summary = validate_scene_brief(sb_raw)
    allowed_scopes = set(sb_summary["allowed_scopes"])

    registry, reg_errors = _normalize_fact_registry(author_doc)
    disposition, disp_errors = _normalize_fact_disposition(author_doc)
    config_errors: list[str] = list(reg_errors) + list(disp_errors)
    configured = _is_multi_scene_configured(author_doc, registry, disposition) or bool(config_errors)

    disposition_counts = {k: 0 for k in sorted(VALID_DISPOSITIONS)}
    if not configured:
        return {
            "schema": FACT_DISPOSITION_SCHEMA,
            "configured": False,
            "check_state": "unconfigured",
            "scene_brief_summary": sb_summary,
            "total_facts": len(registry),
            "disposed_facts": 0,
            "disposition_counts": disposition_counts,
            "fact_ledger": [],
            "unauthorized_leak_hits": [],
            "missing_co_visible_hits": [],
            "incomplete_disposition_facts": [],
            "placement_mismatch_issues": [],
            "config_errors": [],
            "blocking_violation_count": 0,
        }

    # Pre-extract per-page text surfaces once for O(F * P) deterministic scanning
    pages = [p for p in (author_doc.get("pages") or []) if isinstance(p, dict)]
    page_surfaces: dict[str, dict[str, str]] = {}
    page_sections: dict[str, str] = {}
    for p in pages:
        pid = str(p.get("id") or "").strip()
        if not pid:
            continue
        sec = _page_section(p)
        page_sections[pid] = sec
        vis_chunks: list[str] = []
        _collect_visible_strings(p.get("blocks") or [], vis_chunks)
        data_chunks: list[str] = []
        _collect_chart_table_data_strings(p.get("blocks") or [], data_chunks)
        notes_str = str(p.get("notes") or "")
        job_str = str(p.get("job") or "")
        page_surfaces[pid] = {
            "section": sec,
            "visible_blocks": " ".join(vis_chunks),
            "embedded_chart_table_data": " ".join(data_chunks),
            "speaker_notes": notes_str,
            "page_meta": job_str,
        }

    unauthorized_leak_hits: list[dict[str, Any]] = []
    missing_co_visible_hits: list[dict[str, Any]] = []
    incomplete_disposition_facts: list[dict[str, Any]] = []
    placement_mismatch_issues: list[dict[str, Any]] = []
    fact_ledger: list[dict[str, Any]] = []

    # Check if restricted facts exist while allowed_scopes is empty/unspecified (fail closed!)
    has_restricted_facts = any(
        str(rec.get("disclosure_scope") or "public").strip().lower() != "public"
        for rec in registry.values()
    )
    if has_restricted_facts and not allowed_scopes:
        config_errors.append(
            "restricted non-public facts declared while scene_brief.allowed_scopes is empty or missing; "
            "explicit disclosure permission cannot default to pass"
        )

    # 1. Completeness + Placement + Ledger-level scope authorization checks
    req_cov_by_fact: dict[str, list[str]] = {}
    for fid, rec in registry.items():
        scope = str(rec.get("disclosure_scope") or "public").strip()
        req_cov = _validate_str_list_field(rec, "requires_co_visible", fid, config_errors)
        req_cov_by_fact[fid] = req_cov
        # Eagerly validate keyword fields even on non-excluded facts so malformed bool/int types are never ignored
        _validate_str_list_field(rec, "forbidden_tokens", fid, config_errors)
        _validate_str_list_field(rec, "match_tokens", fid, config_errors)
        _validate_str_list_field(rec, "co_visible_tokens", fid, config_errors)
        disp_entry = disposition.get(fid)
        scope_is_restricted = scope.lower() != "public"
        is_unauthorized = (
            (bool(allowed_scopes) and (scope not in allowed_scopes))
            or (scope_is_restricted and not allowed_scopes)
        )

        if disp_entry is None:
            incomplete_disposition_facts.append({
                "fact_id": fid,
                "issue": "fact present in frozen registry but missing from fact_disposition ledger",
            })
            fact_ledger.append({
                "fact_id": fid,
                "disclosure_scope": scope,
                "disposition": None,
                "reason": "",
                "page_ids": [],
                "requires_co_visible": req_cov,
            })
        else:
            disp_val = str(disp_entry.get("disposition") or "").strip()
            reason = str(disp_entry.get("reason") or "").strip()
            raw_pids = disp_entry.get("page_ids")
            if raw_pids is not None and not isinstance(raw_pids, list):
                config_errors.append(f"fact_disposition.{fid}.page_ids must be a list, got {type(raw_pids).__name__}")
                pids = []
            else:
                pids = [str(x).strip() for x in (raw_pids or []) if str(x).strip()]

            if disp_val not in VALID_DISPOSITIONS:
                incomplete_disposition_facts.append({
                    "fact_id": fid,
                    "issue": f"invalid disposition {disp_val!r}; expected one of {sorted(VALID_DISPOSITIONS)}",
                })
            else:
                disposition_counts[disp_val] += 1

            if not reason:
                incomplete_disposition_facts.append({
                    "fact_id": fid,
                    "issue": "fact_disposition entry requires a non-empty reason",
                })

            fact_ledger.append({
                "fact_id": fid,
                "disclosure_scope": scope,
                "disposition": disp_val or None,
                "reason": reason,
                "page_ids": pids,
                "requires_co_visible": req_cov,
            })

            # Placement checks
            if disp_val in VISIBLE_DISPOSITIONS:
                if not pids:
                    placement_mismatch_issues.append({
                        "fact_id": fid,
                        "disposition": disp_val,
                        "page_id": None,
                        "issue": f"disposition={disp_val!r} requires at least one page_id",
                    })
                for pid in pids:
                    if pid not in page_sections:
                        placement_mismatch_issues.append({
                            "fact_id": fid,
                            "disposition": disp_val,
                            "page_id": pid,
                            "issue": f"referenced page_id {pid!r} does not exist in deck pages",
                        })
                    elif disp_val in {"hero", "body"} and page_sections[pid] == "backup":
                        placement_mismatch_issues.append({
                            "fact_id": fid,
                            "disposition": disp_val,
                            "page_id": pid,
                            "issue": f"disposition={disp_val!r} placed on backup-section page {pid!r}",
                        })
                    elif disp_val == "backup" and page_sections[pid] != "backup":
                        placement_mismatch_issues.append({
                            "fact_id": fid,
                            "disposition": disp_val,
                            "page_id": pid,
                            "issue": f"disposition='backup' placed on main-section page {pid!r}",
                        })
            elif disp_val in {"omitted_irrelevant", "excluded_unauthorized"}:
                if pids:
                    placement_mismatch_issues.append({
                        "fact_id": fid,
                        "disposition": disp_val,
                        "page_id": pids[0],
                        "issue": f"disposition={disp_val!r} must have empty page_ids, got {pids}",
                    })

            if is_unauthorized and disp_val != "excluded_unauthorized":
                unauthorized_leak_hits.append({
                    "fact_id": fid,
                    "disclosure_scope": scope,
                    "allowed_scopes": sorted(allowed_scopes),
                    "page_id": pids[0] if pids else None,
                    "section": page_sections.get(pids[0], "ledger") if pids else "ledger",
                    "leak_surface": "disposition_ledger",
                    "matched_token": f"disposition={disp_val}",
                    "snippet": f"scope={scope!r} not in allowed_scopes={sorted(allowed_scopes)}",
                })

        # 2. Unauthorized Disclosure Leakage Scan across EVERY page surface (main, backup, notes, charts/tables)
        explicitly_excluded = bool(disp_entry and str(disp_entry.get("disposition") or "").strip() == "excluded_unauthorized")
        if is_unauthorized or explicitly_excluded:
            forb_tokens = _fact_forbidden_tokens(rec, fid, config_errors)
            for pid, surf in page_surfaces.items():
                sec = surf["section"]
                surfaces_to_scan = (
                    ("backup_visible_blocks" if sec == "backup" else "main_visible_blocks", surf["visible_blocks"]),
                    ("embedded_chart_table_data", surf["embedded_chart_table_data"]),
                    ("speaker_notes", surf["speaker_notes"]),
                )
                for surf_name, surf_text in surfaces_to_scan:
                    if not surf_text:
                        continue
                    for tok in forb_tokens:
                        if _token_in_text(tok, surf_text):
                            unauthorized_leak_hits.append({
                                "fact_id": fid,
                                "disclosure_scope": scope,
                                "allowed_scopes": sorted(allowed_scopes),
                                "page_id": pid,
                                "section": sec,
                                "leak_surface": surf_name,
                                "matched_token": tok,
                                "snippet": _snippet_around(surf_text, tok),
                            })
                            break  # one hit per (fact, page, surface) is enough to deterministically block

    # Catch disposition entries pointing to unknown fact IDs
    for fid in disposition:
        if fid not in registry:
            incomplete_disposition_facts.append({
                "fact_id": fid,
                "issue": "fact_disposition references unknown fact_id not present in frozen fact registry",
            })

    # 3. Same-Page Co-Visible Qualifier Lock Gate
    for fid, rec in registry.items():
        req_cov = req_cov_by_fact.get(fid, [])
        if not req_cov:
            continue
        # Pages where F1 appears: union of declared visible page_ids + any page visibly matching F1.match_tokens
        active_pages: list[str] = []
        disp_entry = disposition.get(fid)
        if isinstance(disp_entry, dict) and str(disp_entry.get("disposition") or "").strip() in VISIBLE_DISPOSITIONS:
            raw_p = disp_entry.get("page_ids")
            if isinstance(raw_p, list):
                for pid in raw_p:
                    ps = str(pid).strip()
                    if ps in page_surfaces and ps not in active_pages:
                        active_pages.append(ps)
        f1_match_tokens = _validate_str_list_field(rec, "match_tokens", fid, [])
        for pid, surf in page_surfaces.items():
            if pid in active_pages:
                continue
            if any(_token_in_text(tok, surf["visible_blocks"]) for tok in f1_match_tokens):
                active_pages.append(pid)

        for pid in active_pages:
            vis_text = page_surfaces[pid]["visible_blocks"]
            notes_text = page_surfaces[pid]["speaker_notes"]
            for qid in req_cov:
                qrec = registry.get(qid)
                if qrec is None:
                    missing_co_visible_hits.append({
                        "primary_fact_id": fid,
                        "required_qualifier_id": qid,
                        "page_id": pid,
                        "found_in_notes_only": False,
                        "found_in_other_pages": [],
                        "missing_tokens": [f"unknown_qualifier_fact:{qid}"],
                    })
                    continue
                ok_vis, missing_toks = _check_qualifier_visible(qrec, vis_text, config_errors)
                if not ok_vis:
                    in_notes, _ = _check_qualifier_visible(qrec, notes_text)
                    other_pages = [
                        opid for opid, osurf in page_surfaces.items()
                        if opid != pid and _check_qualifier_visible(qrec, osurf["visible_blocks"])[0]
                    ]
                    missing_co_visible_hits.append({
                        "primary_fact_id": fid,
                        "required_qualifier_id": qid,
                        "page_id": pid,
                        "found_in_notes_only": bool(in_notes),
                        "found_in_other_pages": other_pages,
                        "missing_tokens": missing_toks,
                    })

    # Deduplicate config_errors preserving order
    dedup_config_errors = list(dict.fromkeys(config_errors))
    blocking_count = (
        len(unauthorized_leak_hits)
        + len(missing_co_visible_hits)
        + len(incomplete_disposition_facts)
        + len(placement_mismatch_issues)
        + len(sb_summary["validation_issues"])
        + len(dedup_config_errors)
    )
    check_state = "config_error" if (dedup_config_errors or sb_summary["validation_issues"]) else "checked"

    return {
        "schema": FACT_DISPOSITION_SCHEMA,
        "configured": True,
        "check_state": check_state,
        "scene_brief_summary": sb_summary,
        "total_facts": len(registry),
        "disposed_facts": sum(disposition_counts.values()),
        "disposition_counts": disposition_counts,
        "fact_ledger": fact_ledger,
        "unauthorized_leak_hits": unauthorized_leak_hits,
        "missing_co_visible_hits": missing_co_visible_hits,
        "incomplete_disposition_facts": incomplete_disposition_facts,
        "placement_mismatch_issues": placement_mismatch_issues,
        "config_errors": dedup_config_errors,
        "blocking_violation_count": blocking_count,
    }


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    chk = sub.add_parser("check", help="Run deterministic fact_disposition disclosure and co-visible audit on author.json")
    chk.add_argument("--input", required=True, type=Path)
    args = parser.parse_args(argv)
    if args.command == "check":
        doc = json.loads(args.input.read_text(encoding="utf-8-sig"))
        out = audit_deck_fact_disposition(doc)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if out["blocking_violation_count"] == 0 else 2
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
