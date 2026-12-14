"""Visible values in computed UI blocks, independent of where a solver placed them.

A literal is an obligation on one reading of the source. A default, generated
counter, coordinate or style token is not. Display transformations mirror the
renderer's contract rather than searching the SVG for raw input numbers.
"""
from __future__ import annotations

# Ordinary text roles apply at all depths (e.g. both branches of a decision tree).
# Lists of scalars are separate: the columns count in a form is a layout hint.
_PROSE = {
    "art_caption", "ask", "blocker", "caption", "category", "concern", "control_hub",
    "cycle_time", "deadline", "delta", "domain", "eyebrow", "footer_note", "gate", "headline",
    "headline_value", "metric", "objective", "outcome", "placeholder", "question",
    "recommendation", "resource", "response", "review_loop", "sla", "status_badge", "sub",
    "sublabel", "summary", "tag", "takeaway", "threshold", "tier", "topic", "utilization",
    "verdict", "wait_time",
}
_TEXT_LISTS = {
    "actions", "backstage", "badges", "cards", "causes", "cols", "cons", "customer_actions",
    "fields", "frontstage", "headers", "initiatives", "lane_labels", "modules", "opportunities",
    "points", "premises", "pros", "roles", "stages", "strengths", "support_systems", "takeaways",
    "threats", "weaknesses",
}
# Shared names also occur on chart coordinates, style overrides and status enums.
# Only require them where they actually denote text.
_LOCAL = {
    "business_capability_map": {"status"},
    "decision_ask": {"options", "priority"},
    "dimension_compare": {"dimension"},
    "executive_dashboard": {"value"},
    "form_template": {"options", "value"},
    "governance_escalation": {"role", "scope"},
    "hero_backdrop": {"value"},
    "kanban_board": {"wip_limit"},
    "kpi_strip": {"value", "unit"},
    "maturity_ladder": {"level", "description"},
    "milestone_wave": {"phase"},
    "option_cards": {"options"},
    "org_chart": {"role", "headcount"},
    "quadrant_matrix": {"low", "high", "top_left", "top_right", "bottom_left", "bottom_right"},
    "raci_matrix": {"assignments"},
    "sequence_diagram": {"role"},
    "small_multiples": {"unit", "labels"},
    "state_transition": {"guard", "trigger"},
    "swimlane_flow": {"role"},
    "value_matrix": {"x_axis", "y_axis"},
    "workstream_roadmap": {"periods"},
}
_OPTION_LISTS = {"decision_ask", "form_template", "option_cards"}


def has_body_options(kind, value):
    return kind in _OPTION_LISTS and isinstance(value, list)


def is_prose(kind, key, listed):
    if key in _PROSE or (listed and key in _TEXT_LISTS):
        return True
    if key.endswith(("_heading", "_header", "_title", "_label")):
        # These headings have their own conditional display rules.
        return key not in {"notes_heading", "annotations_heading", "include_heading", "series_label", "total_label"}
    if key == "badge":
        return kind in {"chevron_flow", "cycle_loop", "option_cards", "form_template",
                        "spot_card_grid", "editorial_split"}
    return key in _LOCAL.get(kind, ())


def literal(value, kind, key):
    if (kind, key) in (("decision_ask", "priority"), ("raci_matrix", "assignments")):
        return str(value).upper()
    return value


def _amount(value):
    # Fork-path source cards and funnel stage captions use grouping but preserve
    # fractional precision. Text supplied with its own formatting remains text.
    if isinstance(value, str):
        return value
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return f"{value:,}"


def _facet_labels(block):
    from presentation_ui_vsc_blocks import _facet_number

    prefix = block["id"]
    inherited = False
    signed = str(block.get("kind", "")).strip().lower() == "diverging"
    for i, panel in enumerate(block["panels"]):
        inherited |= panel.get("labels") is None
        for j, amount in enumerate(panel["values"]):
            yield f"{prefix}.panels[{i}].values[{j}]", _facet_number(amount, signed)
    if inherited:
        for j, value in enumerate(block.get("categories") or []):
            yield f"{prefix}.categories[{j}]", value


def _bridge_labels(block):
    from presentation_chart_assets import _bridge_number, compute_waterfall_model

    model = compute_waterfall_model(block)
    prefix = block["id"]
    legend = {key for col in model["columns"].values() for key, _, _ in col.segments}
    stated = {s["id"] for s in block["steps"][0].get("segments", [])}
    # A column prints the net amount, not the raw (possibly hidden) segments.
    for i, column in enumerate(model["columns"].values()):
        if "value" in block["steps"][i]:
            yield f"{prefix}.steps[{i}].value", _bridge_number(column.amount, signed=column.kind == "delta")
        if column.series in legend - stated:
            stated.add(column.series)
            yield f"{prefix}.steps[{i}].series_label", block["steps"][i].get("series_label")
    if model["comparisons"] or model["brackets"]:
        yield f"{prefix}.unit", block.get("unit")


def track_labels(block):
    from presentation_ui_diagrams import _STATUS

    visible = {_STATUS.get(str(r.get("status")).lower()) for r in block["items"]}
    for name, value in (block.get("group_labels") or {}).items():
        if name in visible and value:
            yield f"{block['id']}.group_labels.{name}", value
    if block.get("unit"):
        yield f"{block['id']}.unit", block["unit"]


def displays(block, kind):
    """Values with component-specific formatting, inheritance or aggregation."""
    prefix = block["id"]
    if kind == "triage_flow":
        from presentation_triage import bindings
        for path, value, _ in bindings(block):
            yield path, value
    elif kind == "fork_paths":
        source = block["source"]
        if "value" in source:
            yield f"{prefix}.source.value", _amount(source["value"])
            yield f"{prefix}.source.unit", source.get("unit")
    elif kind == "composition_bar":
        from presentation_ui_diagrams import _fmt
        yield f"{prefix}.unit", block.get("unit")
        for idx, part in enumerate(block["parts"]):
            yield f"{prefix}.parts[{idx}].value", _fmt(float(part["value"]))
        if block.get("show_total", True):
            yield f"{prefix}.total_label", block.get("total_label")
            if block.get("total") is not None:
                yield f"{prefix}.total", _fmt(float(block["total"]))
    elif kind == "funnel_flow":
        inherited = False
        for idx, stage in enumerate(block["stages"]):
            yield f"{prefix}.stages[{idx}].value", _amount(stage["value"])
            if "unit" in stage:
                yield f"{prefix}.stages[{idx}].unit", stage["unit"]
            else:
                inherited = True
        if inherited:
            yield f"{prefix}.unit", block.get("unit")
    elif kind == "small_multiples":
        yield from _facet_labels(block)
    elif kind == "budget_bridge":
        yield from _bridge_labels(block)
    elif kind == "swimlane_flow":
        prev = None
        for i, lane in enumerate(block["lanes"]):
            group = lane.get("group")
            if group and group != prev:
                yield f"{prefix}.lanes[{i}].group", group
            prev = group
    elif kind == "organic_split_focus":
        for i, card in enumerate(block["context_cards"]):
            if not card.get("tag"):
                yield f"{prefix}.context_cards[{i}].kicker", card.get("kicker")
    elif kind == "milestone_wave":
        for i, mark in enumerate(block["milestones"]):
            if not mark.get("phase"):
                yield f"{prefix}.milestones[{i}].date", mark.get("date")
    elif kind == "status_track" and not block.get("summary"):
        # The narrow variant replaces this counter with an explicit summary.
        yield from track_labels(block)
