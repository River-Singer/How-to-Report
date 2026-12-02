"""Public task-context preferences, independent of measured layout quality.

These are explicit user preferences, not trained weights or aesthetic scores.
An active ID remains callable regardless of its contextual discovery priority.
"""
SCENARIOS = ("daily-report", "architecture", "marketing")
ARCHITECTURE = {"architecture", "hierarchy", "hub", "strategy", "source-house", "source-architecture"}
MARKETING = {"cover", "strategy", "source-spatial", "source-circular"}
PREFERRED_NATIVE_PAGE = "native:business-blue:p0250:page"


def selection_metadata(record):
    kind, family = record.get("kind"), record.get("family", "")
    capacity = record.get("capacity", {})
    maximum = capacity.get("maximum") if isinstance(capacity, dict) else capacity
    fields = record.get("fields")
    numeric_maximum = maximum if type(maximum) in {int, float} else None
    field_count = fields if type(fields) is int else None
    # Source field count is a documented complexity proxy, not semantic topology inference.
    large = (field_count is not None and field_count >= 8) or (
        family in ARCHITECTURE | MARKETING and numeric_maximum is not None and numeric_maximum >= 4)
    if kind == "component" and record.get("id") == "component.topology":
        large = True
    priority = {}
    for scenario in SCENARIOS:
        rank, reason = 0, "一般候选；仍需按实际内容关系与容量选择"
        if record.get("id") == PREFERRED_NATIVE_PAGE:
            rank, reason = -2, "用户明确偏好此原生年度甘特源页；保留源样式，不代表支持自动重排或满足computed新稿条件"
        elif kind in {"wireframe", "grid-pattern"}:
            rank, reason = 1, "结构候选负责父容器的读序、对齐与尺寸；可按结构层筛选"
        elif kind == "template":
            rank, reason = 3, "原结构档案用于追溯；新稿优先查看对应可用设计"
        elif scenario == "daily-report" and large:
            rank, reason = 2, "用户偏好：复杂大拓扑在日常汇报中低优先；复杂度代理为字段数/节点容量，非审美评分"
        elif scenario == "daily-report" and kind in {"template-design", "recipe", "chart"}:
            rank, reason = -1, "优先查看可实例化的设计、组合与图表；依据本页关系、字段含义及容量决定取用"
        elif scenario in {"architecture", "marketing"}:
            preferred = ARCHITECTURE if scenario == "architecture" else MARKETING
            rank = 0 if family in preferred or record.get("id") == "component.topology" else 1
            reason = "显式场景匹配的关系设计优先" if rank == 0 else "当前场景的一般备选，仍可显式调用"
        priority[scenario] = {"rank": rank, "reason": reason}
    return {"selection_priority": priority,
            "topology_complexity": {"large_topology_proxy": large, "source_field_count": field_count,
                "declared_maximum_items": numeric_maximum,
                "layout_scope": "embeddable-with-parent-measurement" if record.get("block_capability", {}).get("executable") else
                                "whole-page" if kind in {"template", "template-design", "page", "native-page"} else "component-or-asset",
                "rule": "source fields >= 8, or declared topology-family capacity >= 4; no inferred edges/aesthetic score"}}


def priority_rank(record, scenario="daily-report"):
    if scenario not in SCENARIOS:
        raise ValueError(f"unknown selection scenario {scenario!r}; expected one of {SCENARIOS}")
    return record.get("selection_priority", selection_metadata(record)["selection_priority"])[scenario]["rank"]
