"""Versioned public analysis records and deterministic offline graph projections.

No model calls, inference, status promotion, implicit latest selection or execution.
"""
from __future__ import annotations

from collections import deque
from html import escape
import json
import re
import unicodedata
from urllib.parse import quote


TEXT_FIELDS = ("purpose", "method", "reason", "scope", "outcome", "revision_reason")
INPUT_FIELDS = ("input_refs", "condition_refs", "counter_refs")
STATUS_LABELS = {"proposed": "已提出·未核验", "needs_evidence": "待证据", "verified": "已登记核验",
                 "disputed": "有争议", "stale": "待重新核对", "invalidated": "已撤回",
                 "planned": "已计划", "blocked": "受阻", "ready": "可开始", "running": "进行中",
                 "completed": "已完成", "failed": "失败", "cancelled": "已取消"}
KIND_LABELS = {"context": "当前范围", "finding": "观察/发现", "hypothesis": "候选解释", "claim": "判断",
               "obligation": "待调查", "unknown": "未知", "relation": "关系", "argument": "论证",
               "analysis_step": "分析环节"}


def key(ref):
    return ref["id"], ref["revision"]


def name(ref):
    return f"{ref[0]}@{ref[1]}"


def validate_record(validator, node, identity, where):
    """Validate declared analysis records (0.1 legacy, 0.2 inquiry/argument extensions)."""
    record = node.get("record")
    loc = where + ".record"
    base_allowed = {"version", *TEXT_FIELDS, *INPUT_FIELDS, "premises", "conclusion_ref", "warrant", "relation"}
    extension_allowed = {"proof_obligation", "inquiry", "argumentation"}
    version = record.get("version") if isinstance(record, dict) else None
    allowed = base_allowed | (extension_allowed if version == "0.2" else set())
    if (not isinstance(record, dict) or not isinstance(version, str)
            or version not in {"0.1", "0.2"} or set(record) - allowed):
        validator.error(loc, "unsupported analysis record shape/version")
        return

    for field in (*TEXT_FIELDS, "warrant"):
        if field in record:
            validator.string(record[field], loc + "." + field)
    raw_uses = node.get("uses", [])
    uses = {key(r) for r in (raw_uses if isinstance(raw_uses, list) else []) if isinstance(r, dict)
            and isinstance(r.get("id"), str) and type(r.get("revision")) is int}

    def reference(ref, place):
        if not isinstance(ref, dict) or set(ref) - {"id", "revision", "locator"}:
            validator.error(place, "expected an exact reference")
        return validator.reference(ref, place)

    def inputs(refs, place, nonempty=False, kinds=None):
        values = validator.array(refs, place)
        if nonempty and not values:
            validator.error(place, "at least one reference is required")
        seen = set()
        for index, ref in enumerate(values):
            target = reference(ref, f"{place}[{index}]")
            if target:
                if target in seen:
                    validator.error(place, "duplicate exact reference")
                if target == identity:
                    validator.error(place, "record cannot use itself as an input")
                if target not in uses:
                    validator.error(place, "record input must be declared in node uses")
                if kinds and target in validator.objects and validator.kinds.get(target[0]) not in kinds:
                    validator.error(place, "expected a reference to " + " or ".join(sorted(kinds)))
                seen.add(target)

    for field in INPUT_FIELDS:
        if field in record:
            inputs(record[field], loc + "." + field)

    argument_fields = {"premises", "conclusion_ref", "warrant"}
    if set(record) & argument_fields:
        if not argument_fields <= set(record):
            validator.error(loc, "argument requires premises, conclusion_ref and warrant together")
        premises = record.get("premises")
        if not isinstance(premises, dict) or set(premises) != {"mode", "refs"}:
            validator.error(loc + ".premises", "expected mode and refs")
        else:
            validator.enum(premises["mode"], {"all", "any"}, loc + ".premises.mode")
            inputs(premises["refs"], loc + ".premises.refs", True)
        conclusion = reference(record.get("conclusion_ref"), loc + ".conclusion_ref")
        if conclusion:
            if conclusion == identity or conclusion in uses:
                validator.error(loc, "conclusion is an output, not this argument's input")
            target = validator.objects.get(conclusion)
            if target:
                if not validator.kinds.get(conclusion[0], "").startswith("semantic:"):
                    validator.error(loc, "conclusion must be a semantic object")
                adopted = target[0].get("uses", [])
                matches = identity and isinstance(adopted, list) and any(
                    isinstance(r, dict) and r.get("id") == identity[0]
                    and r.get("revision") == identity[1] for r in adopted)
                if not matches:
                    validator.error(loc, "conclusion must declare this exact argument in uses")

    if "relation" in record:
        relation = record["relation"]
        if not isinstance(relation, dict) or set(relation) != {"from_ref", "to_ref", "type"}:
            validator.error(loc + ".relation", "expected from_ref, to_ref and type")
        else:
            validator.string(relation["type"], loc + ".relation.type")
            reference(relation["from_ref"], loc + ".relation.from_ref")
            reference(relation["to_ref"], loc + ".relation.to_ref")

    if version == "0.2":
        if "proof_obligation" in record:
            po = record["proof_obligation"]
            place = loc + ".proof_obligation"
            required = {"type", "materiality", "blocking", "success_condition"}
            if not isinstance(po, dict) or set(po) != required:
                validator.error(place, "expected type, materiality, blocking and success_condition")
            else:
                validator.enum(po["type"], {"factual", "causal", "comparative", "normative", "quantitative",
                                              "feasibility", "procedural", "risk"}, place + ".type")
                validator.enum(po["materiality"], {"critical", "material", "non_critical"}, place + ".materiality")
                if type(po["blocking"]) is not bool:
                    validator.error(place + ".blocking", "expected boolean")
                validator.string(po["success_condition"], place + ".success_condition")
            if node.get("kind") != "obligation":
                validator.error(place, "proof_obligation metadata belongs on kind=obligation nodes")

        if "inquiry" in record:
            inquiry = record["inquiry"]
            place = loc + ".inquiry"
            allowed_inquiry = {"question", "purpose", "status", "priority", "owner", "evidence_requirements",
                               "subject_refs", "response_refs"}
            required_inquiry = {"question", "purpose", "status", "priority"}
            if not isinstance(inquiry, dict) or set(inquiry) - allowed_inquiry or not required_inquiry <= set(inquiry):
                validator.error(place, "expected question, purpose, status and priority with supported inquiry fields")
            else:
                for field in ("question", "purpose"):
                    validator.string(inquiry[field], place + "." + field)
                validator.enum(inquiry["status"], {"identified", "issued", "answered", "evidence_pending",
                                                    "resolved", "unavailable", "waived"}, place + ".status")
                validator.enum(inquiry["priority"], {"critical", "high", "normal", "low"}, place + ".priority")
                if "owner" in inquiry:
                    validator.string(inquiry["owner"], place + ".owner")
                if "subject_refs" in inquiry:
                    inputs(inquiry["subject_refs"], place + ".subject_refs", nonempty=True, kinds={"semantic:claim"})
                if "response_refs" in inquiry:
                    inputs(inquiry["response_refs"], place + ".response_refs", nonempty=True,
                           kinds={"source", "artifact", "semantic:finding"})
                if "evidence_requirements" in inquiry:
                    requirements = validator.array(inquiry["evidence_requirements"], place + ".evidence_requirements")
                    for index, item in enumerate(requirements):
                        validator.string(item, f"{place}.evidence_requirements[{index}]")
                if (inquiry.get("status") == "issued" and isinstance(inquiry["question"], str)
                        and not inquiry["question"].strip()):
                    validator.error(place + ".question", "issued inquiry requires a non-empty recorded question")
            if node.get("kind") != "obligation":
                validator.error(place, "inquiry metadata belongs on kind=obligation nodes")

        if "argumentation" in record:
            argumentation = record["argumentation"]
            place = loc + ".argumentation"
            allowed_argumentation = {"scheme_id", "backing_refs", "qualifier", "critical_questions"}
            required_argumentation = {"scheme_id", "critical_questions"}
            if not isinstance(argumentation, dict) or set(argumentation) - allowed_argumentation or not required_argumentation <= set(argumentation):
                validator.error(place, "expected scheme_id and critical_questions; backing_refs/qualifier optional")
            else:
                validator.string(argumentation["scheme_id"], place + ".scheme_id")
                questions = validator.array(argumentation["critical_questions"], place + ".critical_questions")
                for index, item in enumerate(questions):
                    validator.string(item, f"{place}.critical_questions[{index}]")
                if "qualifier" in argumentation:
                    validator.string(argumentation["qualifier"], place + ".qualifier")
                if "backing_refs" in argumentation:
                    inputs(argumentation["backing_refs"], place + ".backing_refs")
                if not argument_fields <= set(record):
                    validator.error(place, "argumentation metadata requires premises, conclusion_ref and warrant")


def record_refs(record):
    result = [r for field in INPUT_FIELDS for r in record.get(field, [])]
    result += record.get("premises", {}).get("refs", [])
    result += record.get("argumentation", {}).get("backing_refs", [])
    inquiry = record.get("inquiry", {})
    result += [r for field in ("subject_refs", "response_refs") for r in inquiry.get(field, [])]
    if "conclusion_ref" in record:
        result.append(record["conclusion_ref"])
    if "relation" in record:
        result += [record["relation"]["from_ref"], record["relation"]["to_ref"]]
    return result


def project(run, semantic, objects=None, *, roots=None):
    """Exact frontier closure, including declared conditions and objections."""
    objects = objects or {key(n): n for n in [*run["sources"], *run["artifacts"], *semantic["nodes"]]}
    domains = {key(n): "asset" for n in [*run["sources"], *run["artifacts"]]}
    domains.update({key(n): "semantic" for n in semantic["nodes"]})
    # Only fields governed by an object's actual contract carry references.
    # Asset metadata may contain arbitrary same-named fields; it is not a node.
    domains.update({identity: "task" for identity in objects if identity not in domains})
    bd = semantic.get("bd", {})
    if roots is None:
        roots = [key(r) for r in [bd.get("context_ref"), *bd.get("focus_refs", []), *bd.get("next_refs", [])] if r]
    queue, selected = deque(roots), {}
    while queue:
        identity = queue.popleft()
        if identity in selected:
            continue
        node = objects[identity]
        selected[identity] = node
        domain = domains[identity]
        refs = list(node.get("uses", [])) if domain != "task" else [
            *node.get("input_refs", []), *node.get("prerequisites", []), *node.get("result_refs", [])]
        if domain == "semantic":
            refs += [*(link["target"] for link in node.get("links", [])), *record_refs(node.get("record", {}))]
        queue.extend(key(r) for r in refs if key(r) not in selected)
    edges = set()
    for identity, node in selected.items():
        domain = domains[identity]
        record = node.get("record", {}) if domain == "semantic" else {}
        for ref in node.get("uses", []) if domain != "task" else []:
            edges.add((identity, key(ref), "版本输入", "dependency"))
        for ref in node.get("input_refs", []) if domain == "task" else []:
            edges.add((identity, key(ref), "任务输入版本", "dependency"))
        for ref in node.get("prerequisites", []) if domain == "task" else []:
            edges.add((key(ref), identity, "任务执行前置", "execution"))
        for ref in node.get("result_refs", []) if domain == "task" else []:
            edges.add((identity, key(ref), "任务声明结果", "execution"))
        for link in node.get("links", []) if domain == "semantic" else []:
            edges.add((identity, key(link["target"]), link["type"], "semantic"))
        for ref in record.get("premises", {}).get("refs", []):
            edges.add((key(ref), identity, "前提", "semantic"))
        if "conclusion_ref" in record:
            edges.add((identity, key(record["conclusion_ref"]), "支持（根据见底稿）", "semantic"))
        for field, label in (("condition_refs", "成立条件"), ("counter_refs", "反证/异议"), ("input_refs", "分析资料")):
            for ref in record.get(field, []):
                edges.add((key(ref), identity, label, "semantic"))
        if "relation" in record:
            relation = record["relation"]
            edges.add((key(relation["from_ref"]), identity, "关系起点", "semantic"))
            edges.add((identity, key(relation["to_ref"]), relation["type"], "semantic"))
        for ref in record.get("argumentation", {}).get("backing_refs", []):
            edges.add((key(ref), identity, "推导根据的支撑", "semantic"))
        inquiry = record.get("inquiry", {})
        for field, label in (("subject_refs", "受质疑的主张"), ("response_refs", "实际答复")):
            for ref in inquiry.get(field, []):
                edges.add((key(ref), identity, label, "semantic"))
    semantic_pairs = {frozenset((a, b)) for a, b, _, kind in edges if kind == "semantic"}
    visible = [edge for edge in edges if edge[3] != "dependency" or frozenset(edge[:2]) not in semantic_pairs]
    return {"objects": dict(sorted(selected.items())), "roots": roots, "edges": sorted(visible),
            "domains": {identity: domains[identity] for identity in selected},
            "context": key(bd["context_ref"]) if bd.get("context_ref") else None}


def wrap_label(text, width=48):
    rows, row, size = [], "", 0
    for char in text:
        cells = 2 if unicodedata.east_asian_width(char) in {"W", "F"} else 1
        if char in "\r\n" or size + cells > width:
            rows.append(row)
            row, size = "", 0
        if char not in "\r\n":
            row += char
            size += cells
    if row:
        rows.append(row)
    return rows


def xml_text(value):
    # XML 1.0 cannot contain arbitrary JSON control characters.
    clean = "".join(c if c in "\t\n\r" or 0x20 <= ord(c) <= 0xD7FF
                    or 0xE000 <= ord(c) <= 0xFFFD or 0x10000 <= ord(c) <= 0x10FFFF else "�" for c in value)
    return escape(clean)


def label(identity, node, domain="semantic"):
    mode = node.get("record", {}).get("premises", {}).get("mode") if domain == "semantic" else None
    kind = node.get("kind") if domain == "semantic" else "执行任务" if domain == "task" else "来源/产物"
    logic = {"all": "AND 共同前提", "any": "OR 备选支持"}.get(mode, kind)
    status = node.get("status", "未声明验证状态") if domain != "asset" else "来源定位"
    return f"{name(identity)} | {logic} | {status}"


def meaning(node, domain="semantic"):
    mode = node.get("record", {}).get("premises", {}).get("mode") if domain == "semantic" else None
    kind = {"all": "AND 共同前提", "any": "OR 备选支持"}.get(mode)
    if not kind:
        kind = KIND_LABELS.get(node.get("kind"), node.get("kind")) if domain == "semantic" else "执行任务" if domain == "task" else "来源/产物"
    state = node.get("status") if domain != "asset" else None
    return kind + " · " + STATUS_LABELS.get(state, state or "未声明核验状态")


def body(node, domain="semantic"):
    if domain == "asset":
        return "文件定位：" + node["ref"]
    if domain == "task":
        return node["objective"]
    return node.get("text", "正文定位：" + node.get("text_ref", ""))


def public_question(text):
    """Check one explicitly authored question's form. Its premises need a reader."""
    message = "expected one written question ending in ? or ？"
    if not isinstance(text, str):
        raise ValueError(message)
    question = text.strip()
    if (not question.endswith(("?", "？")) or not any(c.isalpha() for c in question)
            or any(unicodedata.category(c) in {"Cc", "Zl", "Zp"} for c in question)
            or re.search(r"[。！？?!](?![”’」』])", question[:-1])):
        raise ValueError(message)
    # A period can end a sentence even without a space between writing systems.
    # Mask ordinary abbreviations before checking likely boundaries; keep text intact.
    boundary_text = re.sub(
        r"(?<![a-z])(?:(?:[a-z]\.)+|(?:mr|mrs|ms|dr|prof|sr|jr|no|vs|etc|inc|ltd|fig|dept|sec)\.)",
        " ", question, flags=re.IGNORECASE | re.ASCII)
    if re.search(r"\.(?=\s|[\u3400-\u9fff]|(?:who|what|when|where|which|why|how)\b)",
                 boundary_text, flags=re.IGNORECASE):
        raise ValueError(message)
    return question


def route_projection(graph):
    """Project an explicitly authored inquiry route; never infer one from facts.

    Open semantic kinds/links already carry these objects. Route links describe
    analysis/knowledge dependencies, not scheduler prerequisites or actual uses.
    The complete exact closure remains available beside this user-facing route.
    """
    steps = {k for k, n in graph["objects"].items() if graph["domains"][k] == "semantic" and n.get("kind") == "analysis_step"}
    roots = [identity for identity in graph["roots"] if identity in steps]
    context = graph["objects"].get(graph["context"], {})
    roots += [key(link["target"]) for link in context.get("links", []) if key(link["target"]) in steps]
    roots = list(dict.fromkeys(roots))
    keep, edges, queue = set(), set(), deque(roots)
    while queue:
        identity = queue.popleft()
        if identity in keep:
            continue
        keep.add(identity)
        for link in graph["objects"][identity].get("links", []):
            target = key(link["target"])
            if target in steps:
                edges.add((identity, target, link["type"], "semantic"))
                queue.append(target)
    return {"objects": {k: n for k, n in graph["objects"].items() if k in keep},
            "roots": roots, "edges": sorted(edges),
            "domains": {k: graph["domains"][k] for k in keep}}


def mermaid_text(value):
    # Numeric entities prevent quotes, brackets, newlines and Mermaid directives
    # from escaping a quoted label. IDs are generated, never user supplied.
    return "".join("�" if ord(c) < 32 and c not in "\n\r" else
                   f"#{ord(c)};" if c in '"<>[]{}|`#&\\\n\r' else c for c in value)


def mermaid(graph, route=False):
    ids = {k: f"n{i}" for i, k in enumerate(graph["objects"])}
    lines = ["flowchart TB"]
    for identity, node in graph["objects"].items():
        domain = graph["domains"][identity]
        text = body(node, domain)
        if route:
            lines.append(f'  %% {ids[identity]}: {mermaid_text(name(identity))}')
        caption = text.strip() if route else text[:140] + chr(10) + meaning(node, domain) + chr(10) + name(identity)
        lines.append(f'  {ids[identity]}["{mermaid_text(caption)}"]')
    for source, target, relation, kind in graph["edges"]:
        arrow = "-.->" if kind == "dependency" else "-->"
        edge_label = "" if route else f'|"{mermaid_text(relation)}"|'
        lines.append(f'  {ids[source]} {arrow}{edge_label} {ids[target]}')
    return "\n".join(lines) + "\n"


def layout(graph, node_height=170):
    """Directed SCC condensation and rank layout; cycles retain all their edges."""
    nodes, edges = graph["objects"], graph["edges"]
    forward, reverse = {k: set() for k in nodes}, {k: set() for k in nodes}
    for a, b, _, _ in edges:
        forward[a].add(b); reverse[b].add(a)
    # Iterative Kosaraju avoids recursion limits on long investigation chains.
    visited, order = set(), []
    for root in nodes:
        stack = [(root, False)]
        while stack:
            current, done = stack.pop()
            if done:
                order.append(current)
            elif current not in visited:
                visited.add(current); stack.append((current, True))
                stack.extend((n, False) for n in sorted(forward[current], reverse=True) if n not in visited)
    component, groups = {}, []
    for root in reversed(order):
        if root in component:
            continue
        index, group, stack = len(groups), [], [root]
        component[root] = index
        while stack:
            current = stack.pop(); group.append(current)
            for other in sorted(reverse[current]):
                if other not in component:
                    component[other] = index; stack.append(other)
        groups.append(sorted(group))
    outgoing, indegree = {i: set() for i in range(len(groups))}, {i: 0 for i in range(len(groups))}
    for a, b, _, _ in edges:
        x, y = component[a], component[b]
        if x != y and y not in outgoing[x]:
            outgoing[x].add(y); indegree[y] += 1
    queue = deque(sorted(i for i, count in indegree.items() if not count))
    rank = {i: 0 for i in outgoing}
    while queue:
        current = queue.popleft()
        for other in sorted(outgoing[current]):
            rank[other] = max(rank[other], rank[current] + 1)
            indegree[other] -= 1
            if not indegree[other]: queue.append(other)
    levels = {k: rank[component[k]] for k in nodes}
    isolated = [k for k in nodes if not forward[k] and not reverse[k]]
    last = max(levels.values(), default=0) if edges else -1
    # Unconnected context/unknowns stay visible, without leading the argument.
    for index, k in enumerate(isolated): levels[k] = last + 1 + index // 3
    rows = {}
    for k in nodes: rows.setdefault(levels[k], []).append(k)
    previous_order = {}
    for row in sorted(rows):
        rows[row].sort(key=lambda k: (sum(previous_order.get(p, 0) for p in reverse[k]) / max(1, len(reverse[k])), k))
        previous_order.update({k: i for i, k in enumerate(rows[row])})
    crossings = {r: sum(1 for a, b, _, _ in edges if levels[a] == r and levels[b] == r + 1) for r in rows}
    positions, row_y, y = {}, {}, 30
    columns = max((len(v) for v in rows.values()), default=1)
    for row in sorted(rows):
        row_y[row] = y
        offset = (columns - len(rows[row])) * 180
        for index, k in enumerate(rows[row]): positions[k] = (30 + offset + index * 360, y)
        row_height = max(node_height[k] for k in rows[row]) if isinstance(node_height, dict) else node_height
        y += row_height + max(80, crossings[row] * 30 + 30)
    long_edges = [e for e in edges if levels[e[1]] != levels[e[0]] + 1]
    width = columns * 360 + 20 + len(long_edges) * 90
    return positions, levels, max(400, width), max(100, y), row_y


def svg(graph, prefix="overview", route=False):
    nodes, edges = graph["objects"], graph["edges"]
    route_rows = {k: wrap_label(n["text"].strip(), 36) for k, n in nodes.items()} if route else {}
    heights = {k: max(76, 32 + 20 * len(route_rows[k])) if route else 170 for k in nodes}
    positions, levels, width, height, _ = layout(graph, heights)
    row_heights = {}
    for identity, level in levels.items():
        row_heights[level] = max(heights[identity], row_heights.get(level, 0))
    if not nodes:
        width = 720
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
             '<title>' + ('BD 问题关系图' if route else
                         'BD 完整关系图；实线为声明关系，虚线为版本输入，不表示证明通过') + '</title>',
             f'<defs><marker id="{prefix}-arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="#65758b"/></marker></defs>',
             '<rect width="100%" height="100%" fill="#f8fafc"/>',
             '<g font-family="system-ui,Segoe UI,Microsoft YaHei,sans-serif" font-size="12">']
    if not nodes:
        parts.append('<text x="24" y="48" fill="#475569">问题图待补写</text>' if route else
                     '<text x="24" y="48" fill="#475569">未声明 BD 调查前沿。</text>')
    tracks, outer = {}, 0
    right = max((x + 330 for x, _ in positions.values()), default=350) + 25
    for index, (a, b, relation, kind) in enumerate(edges):
        x1, y1 = positions[a]; x2, y2 = positions[b]
        node_height = heights[a]
        row_bottom = y1 + row_heights[levels[a]]
        if levels[b] == levels[a] + 1:
            row = levels[a]; track = tracks.get(row, 0); tracks[row] = track + 1
            middle = row_bottom + 22 + track * 30
            d = f'M{x1+160},{y1+node_height} V{middle} H{x2+160} V{y2}'
            tx, ty = (x1+x2)/2+160, middle-6
        else:
            side = right + outer * 90; outer += 1
            # Route long/cyclic edges via row gaps, outside all intervening nodes.
            d = f'M{x1+160},{y1+node_height} V{row_bottom+12} H{side} V{y2-12} H{x2+160} V{y2}'
            tx, ty = side, (y1+y2)/2+node_height/2
        dash = ' stroke-dasharray="4 4"' if kind == "dependency" else ""
        parts += [f'<path d="{d}" fill="none" stroke="#65758b"{dash} marker-end="url(#{prefix}-arrow)"/>']
        if route:
            continue
        caption = wrap_label(relation, 22)[:2]
        parts.append(f'<rect x="{tx-70}" y="{ty-13}" width="140" height="{len(caption)*15+2}" fill="#f8fafc"/>')
        for line, content in enumerate(caption):
            parts.append(f'<text x="{tx}" y="{ty+line*15}" text-anchor="middle" fill="#334155">{xml_text(content)}</text>')
    for index, (identity, node) in enumerate(nodes.items()):
        x, y = positions[identity]
        node_height = heights[identity]
        domain = graph["domains"][identity]
        title = label(identity, node, domain)
        content = body(node, domain)
        rows = route_rows[identity] if route else wrap_label(content, 42)
        tooltip = xml_text(name(identity) + "\n" + content if route else title + "\n" + content)
        parts += [f'<g id="{prefix}-n{index}"><title>{tooltip}</title>',
                  f'<rect x="{x}" y="{y}" width="320" height="{node_height}" rx="8" fill="#fff" stroke="#64748b"/>']
        limit = len(rows) if route else 5
        for row, text in enumerate(rows[:limit]):
            if row == limit - 1 and len(rows) > limit: text = text[:17 if route else 19] + "…"
            anchor = f'x="{x+160}" text-anchor="middle"' if route else f'x="{x+12}"'
            baseline = y + (node_height - min(limit, len(rows)) * 20) / 2 + 16 if route else y + 26
            parts.append(f'<text {anchor} y="{baseline+row*20}" fill="#17243b" font-size="{16 if route else 14}">{xml_text(text)}</text>')
        if not route:
            parts.append(f'<text x="{x+12}" y="{y+136}" fill="#475569">{xml_text(meaning(node, domain))}</text>')
            short_id = name(identity)
            if len(short_id) > 44: short_id = short_id[:41] + "…"
            parts.append(f'<text x="{x+12}" y="{y+156}" fill="#64748b" font-size="10">{xml_text(short_id)}</text>')
        parts.append('</g>')
    parts += ['</g></svg>']
    return "\n".join(parts)


def mandate_review(graph, overview):
    """Compare direct version inputs of published questions to the selected context."""
    current = graph["context"]
    context_ref = {"id": current[0], "revision": current[1]} if current else None
    questions = []
    for identity, step in overview["objects"].items():
        inputs = []
        for ref in step.get("uses", []):
            target = key(ref)
            if graph["domains"][target] != "semantic" or graph["objects"][target].get("kind") != "context":
                continue
            relation = "other_context"
            if target == current:
                relation = "current"
            elif current and target[0] == current[0]:
                relation = "earlier_revision" if target[1] < current[1] else "later_revision"
            inputs.append({"ref": {"id": target[0], "revision": target[1]}, "relation": relation})
        questions.append({"question_ref": {"id": identity[0], "revision": identity[1]}, "context_inputs": inputs})
    return {"context_ref": context_ref, "questions": questions}


def mandate_section(graph, review, detail_ids):
    """One author-side reading of the same review in both working papers."""
    def plain(value):
        # Keep private text in a single raw HTML block even in Markdown.
        return escape(value).replace("\r", "&#13;").replace("\n", "&#10;")

    def record_link(identity):
        return '<a href="#' + detail_ids[identity] + '"><code>' + plain(name(identity)) + '</code></a>'

    context = graph["context"]
    parts = ["<section><h2>委托与公开问题对照</h2>"]
    if context is None:
        return parts[0] + "<p>当前 Run 未指定 BD 委托。</p></section>"
    mandate = graph["objects"][context]
    parts.append("<p>当前记录的委托 " + record_link(context) + "</p><pre>" +
                 plain(body(mandate)) + "</pre>")
    if mandate.get("uses"):
        parts.append("<p>委托记录直接采用的输入</p><ul>")
        for ref in mandate["uses"]:
            identity = key(ref)
            target = graph["objects"][identity]
            location = target.get("ref") if graph["domains"][identity] == "asset" else None
            locators = [plain(value) for value in (location, ref.get("locator")) if value]
            parts.append("<li>" + record_link(identity) + " " + " · ".join(locators) + "</li>")
        parts.append("</ul>")
    if not review["questions"]:
        return "".join(parts) + "<p>本版没有已发布的问句。</p></section>"
    labels = {"current": "当前委托", "earlier_revision": "同一委托的较早版本",
              "later_revision": "同一委托的较晚版本", "other_context": "其他委托标识"}
    parts.append("<p>逐问对照直接采用的委托版本。问题对本次委托的作用须结合实际材料判断。</p>"
                 "<table><thead><tr><th>本版公开问句</th><th>直接采用的委托版本</th></tr></thead><tbody>")
    for question in review["questions"]:
        identity = key(question["question_ref"])
        inputs = [labels[item["relation"]] + " " + record_link(key(item["ref"]))
                  for item in question["context_inputs"]]
        parts.append("<tr><td>" + record_link(identity) + " " +
                     plain(graph["objects"][identity]["text"].strip()) + "</td><td>" +
                     ("<br>".join(inputs) or "未直接记录") + "</td></tr>")
    return "".join(parts) + "</tbody></table></section>"


def publishable_route(graph):
    overview = route_projection(graph)
    missing = []
    for identity, step in overview["objects"].items():
        try:
            public_question(step.get("text"))
        except ValueError:
            missing.append({"id": identity[0], "revision": identity[1]})
    if missing:
        # Publishing the surviving labels alone would silently change the inquiry.
        overview = {"objects": {}, "roots": [], "domains": {}, "edges": []}
    count = len(overview["objects"])
    return overview, {"status": "ready" if count else "needs_questions", "missing": missing, "count": count}


def render_outputs(run, semantic, run_hash, semantic_hash, history, objects=None):
    graph = project(run, semantic, objects)
    overview, status = publishable_route(graph)
    count = status["count"]
    detail_ids = {identity: f"record-{index}" for index, identity in enumerate(graph["objects"])}
    metadata = {"run_id": run["run_id"], "run_sha256": run_hash, "semantic_sha256": semantic_hash,
                "semantic_ref": run.get("semantic_ref"), "checkpoint": semantic.get("bd", {}).get("checkpoint")}
    mmd = mermaid(overview, route=True)
    drawing = svg(overview, route=True)
    drawing = drawing.replace('>', '><metadata>' + xml_text(json.dumps(metadata, ensure_ascii=False)) + '</metadata>', 1)
    stamp = f"%% Run SHA-256: {run_hash}; semantic SHA-256: {semantic_hash}; checkpoint: {metadata['checkpoint']}\n"
    if not count:
        stamp += "%% 问题图待补写\n"
    mmd = stamp + mmd
    questions = [escape(n["text"].strip()) for n in overview["objects"].values()]
    listing = "<ul>" + "".join("<li>" + q + "</li>" for q in questions) + "</ul>" if count else "<p>问题图待补写</p>"
    source = escape(json.dumps(metadata, ensure_ascii=False, indent=2))
    provenance = "<details><summary>版本与来源</summary><pre>" + source + "</pre></details>"
    markdown = "\n".join(["# BD 问题图", "", "```mermaid", mmd.rstrip(), "```", "", listing, "", provenance, ""])
    html_head = ('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>BD 问题图</title>'
                 '<meta name="viewport" content="width=device-width,initial-scale=1">'
                 '<style>body{font:15px/1.6 system-ui,"Segoe UI","Microsoft YaHei",sans-serif;margin:24px;color:#17243b}'
                 '.graph{overflow:auto}.graph svg{display:block;width:auto;max-width:100%;height:auto}'
                 '.scale-switch:checked~.graph svg{max-width:none}pre{white-space:pre-wrap;overflow-wrap:anywhere}'
                 'summary{cursor:pointer}</style>')
    public_html = (html_head + '<h1>BD 问题图</h1><section><input class="scale-switch" type="checkbox" id="native-size">'
                   '<label for="native-size">原尺寸查看（可滚动）</label><div class="graph">' + drawing +
                   '</div></section>' + listing + provenance + '</html>')
    full_mmd, full_drawing = mermaid(graph), svg(graph, "full")
    review = mandate_review(graph, overview)
    comparison = mandate_section(graph, review, detail_ids)
    lines = ["# BD 分析底稿", "", comparison, "", provenance, "", "```mermaid", full_mmd.rstrip(), "```", ""]
    details = []

    def referenced(title, refs):
        links = []
        for ref in refs:
            identity = key(ref)
            target = graph["objects"][identity]
            caption = body(target, graph["domains"][identity])[:80] + "（" + name(identity) + "）"
            links.append('<a href="#' + detail_ids[identity] + '">' + escape(caption) + '</a>')
        return '<p><strong>' + title + '：</strong>' + '；'.join(links) + '</p>' if links else ''

    for identity, node in graph["objects"].items():
        domain = graph["domains"][identity]
        title = label(identity, node, domain)
        # Escaping also makes Markdown raw HTML and embedded fences inert.
        raw = json.dumps(node, ensure_ascii=False, indent=2)
        lines += ['<a id="' + detail_ids[identity] + '"></a>', "",
                  "### " + escape(title).replace("`", "&#96;"), "", "<pre>" + escape(raw) + "</pre>", ""]
        locator = ""
        if domain == "semantic" and "text_ref" in node:
            href = escape(quote(node["text_ref"], safe="/%#"), quote=True)
            locator = '<p>正文未内联；<a href="' + href + '">读取精确记录的正文文件</a>：' + escape(node["text_ref"]) + '</p>'
            lines += [locator, ""]
        record = node.get("record", {}) if domain == "semantic" else {}
        summary = body(node, domain)[:100] + " · " + meaning(node, domain)
        readable = ''
        for field, heading in (("purpose", "认识目的"), ("method", "采用方法"), ("reason", "选择理由"),
                               ("scope", "适用范围"), ("outcome", "当前所得"), ("revision_reason", "修订依据"),
                               ("warrant", "推导根据")):
            if field in record:
                readable += '<p><strong>' + heading + '：</strong>' + escape(record[field]) + '</p>'
        for field, heading in (("input_refs", "分析资料"), ("condition_refs", "成立条件"), ("counter_refs", "反证与异议")):
            readable += referenced(heading, record.get(field, []))
        if "premises" in record:
            readable += referenced("共同前提 AND" if record["premises"]["mode"] == "all" else "备选支持 OR", record["premises"]["refs"])
        if "proof_obligation" in record:
            po = record["proof_obligation"]
            readable += '<p><strong>证明义务：</strong>' + escape(str(po.get("type"))) + ' / ' + escape(str(po.get("materiality"))) + '；声明阻塞相关判断：' + escape(str(po.get("blocking"))) + '；完成条件：' + escape(po.get("success_condition", "")) + '</p>'
        if "inquiry" in record:
            inquiry = record["inquiry"]
            readable += '<p><strong>调查问题：</strong>' + escape(inquiry.get("question", "")) + '；目的：' + escape(inquiry.get("purpose", "")) + '；状态：' + escape(inquiry.get("status", "")) + '；优先级：' + escape(inquiry.get("priority", "")) + '</p>'
            if inquiry.get("owner"):
                readable += '<p><strong>回答责任方：</strong>' + escape(inquiry["owner"]) + '</p>'
            if inquiry.get("evidence_requirements"):
                readable += '<p><strong>期望材料：</strong>' + escape("；".join(inquiry["evidence_requirements"])) + '</p>'
            readable += referenced("受质疑的主张版本", inquiry.get("subject_refs", []))
            readable += referenced("实际答复依据", inquiry.get("response_refs", []))
        if "argumentation" in record:
            argumentation = record["argumentation"]
            readable += '<p><strong>论证模式：</strong>' + escape(argumentation.get("scheme_id", "")) + '</p>'
            if argumentation.get("qualifier"):
                readable += '<p><strong>结论限定：</strong>' + escape(argumentation["qualifier"]) + '</p>'
            if argumentation.get("critical_questions"):
                readable += '<p><strong>关键质疑：</strong>' + escape("；".join(argumentation["critical_questions"])) + '</p>'
            readable += referenced("推导根据的支撑", argumentation.get("backing_refs", []))
        for link in node.get("links", []) if domain == "semantic" else []:
            readable += referenced(escape(link["type"]), [link["target"]])
        readable += referenced("实际采用的精确版本", node.get("uses", []) if domain != "task" else node.get("input_refs", []))
        details.append('<details><summary>' + escape(summary) + '</summary><div id="' + detail_ids[identity] + '">' +
                       '<p>' + escape(title) + '</p><p>' + escape(body(node, domain)) + '</p>' + locator + readable +
                       '<details><summary>精确记录</summary><pre>' + escape(raw) + '</pre></details></div></details>')
    history_text = json.dumps(history, ensure_ascii=False, indent=2)
    lines += ["## 认识修订记录", "", "<pre>" + escape(history_text) + "</pre>", ""]
    if not graph["objects"]:
        lines += ["未声明BD调查前沿；未按最大版本或目录猜测当前认识。", ""]
    ledger_html = (html_head.replace("BD 问题图", "BD 分析底稿") + '<h1>BD 分析底稿</h1>' + comparison + provenance +
                   '<details><summary>完整关系与版本依赖图</summary><div class="graph">' + full_drawing + '</div></details>' +
                   '<h2>精确对象与依据</h2>' + ''.join(details) +
                   '<h2>认识修订记录</h2><pre>' + escape(history_text) + '</pre></html>')
    documents = {"discovery.md": markdown, "discovery.mmd": mmd, "discovery.svg": drawing, "discovery.html": public_html,
                 "discovery-ledger.md": "\n".join(lines), "discovery-ledger.html": ledger_html}
    return {name: value.encode("utf-8") for name, value in documents.items()}, status, review
