"""Author a private Markdown working copy from one observed Run."""
from collections import Counter
from html import escape
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

from discovery_graph import evaluate_focus, key, mandate_review, name, project, publishable_route, route_projection
from discovery_state import destination
from run_store import exclusive, sha

TEMPLATE = (Path(__file__).resolve().parents[1] / "knowledge" / "business-discovery"
            / "templates" / "investigation-feedback.md")


def block(title, rows, missing):
    if not rows:
        return f"**{title}**　{missing}"
    # The template is editable Markdown. Keep every recorded value inert, including
    # HTML, markup in object IDs and strings resembling the template's markers.
    records = []
    for row in rows:
        lines = [f"{field}　{value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)}"
                 for field, value in row.items()]
        records.append("<pre>" + escape("\n".join(lines)) + "</pre>")
    return f"**{title}**\n\n" + "\n\n".join(records)


def node_record(node):
    record = node.get("record", {})
    return {"版本": name(key(node)),
            **{field: node[field] for field in ("kind", "text", "text_ref", "status", "uses", "verification_scope",
                                                "verification_refs", "verification_dispositions") if field in node},
            **{field: record[field] for field in ("purpose", "scope", "outcome", "revision_reason", "condition_refs",
                                                   "counter_refs", "proof_obligation", "inquiry") if field in record}}


def material(snapshot, identity, include_text):
    entry = snapshot.validator.objects.get(identity)
    if entry is None:
        raise ValueError(f"exact material version is absent: {name(identity)}")
    node, _ = entry
    kind = snapshot.validator.kinds[identity[0]]
    if kind.startswith("semantic:"):
        return node_record(node)
    if kind not in ("source", "artifact"):
        raise ValueError("--ref for feedback requires a source, artifact or semantic record")
    locator = node["ref"]
    row = {"版本": name(identity), "类型": kind, "登记位置": locator,
           **{field: node[field] for field in ("content_hash", "uses") if field in node}}
    if not include_text:
        return row
    # Only inline explicitly selected text already captured inside the Run.
    # Outside/remote/fragment locators stay locators. Never expand one fragment
    # to the rest of its file. Snapshot reads and hashes follow the Run contract.
    if urlsplit(locator).scheme or "#" in locator:
        return row
    path = (snapshot.directory / unquote(locator)).resolve()
    if not path.is_relative_to(snapshot.directory):
        return row
    raw = snapshot.validator.observed.get(path)
    if raw is None or len(raw) > 128 * 1024:
        return row
    try:
        body = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return row
    if all(ch.isprintable() or ch in "\r\n\t" for ch in body):
        row["明选材料原文（作者核对发言人及上下文）"] = body
    return row


def feedback(snapshot, requested, output):
    output = destination(output)
    if output.suffix.lower() != ".md" or any((p / "run.json").exists() for p in output.parents):
        raise ValueError("feedback requires a new private Markdown file outside Run directories")
    if output.exists() or not output.parent.is_dir():
        raise ValueError("feedback requires a new file in an existing private directory")

    summary = snapshot.summary()
    bd = snapshot.semantic.get("bd", {})
    nodes = snapshot.semantic["nodes"]
    counts = Counter(node["id"] for node in nodes)
    objects = {identity: item for identity, (item, _) in snapshot.validator.objects.items()}
    graph = project(snapshot.run, snapshot.semantic, objects)
    raw_route = route_projection(graph)
    route, route_status = publishable_route(graph)
    focus = evaluate_focus(graph, raw_route, route_status.get("missing", []))
    adopted = mandate_review(graph, route)
    inquiries = [node for node in nodes if "inquiry" in node.get("record", {})]
    responses = [key(ref) for node in inquiries for ref in node["record"]["inquiry"].get("response_refs", [])]
    selected = set(requested)
    material_refs = dict.fromkeys([*responses, *requested])
    revised = [node for node in nodes if node["kind"] != "context" and "inquiry" not in node.get("record", {})
               and (node["kind"] == "claim" or node["revision"] > 1 or counts[node["id"]] > 1
                    or "revision_reason" in node.get("record", {}))]
    route_rows = [{"可见问句": objects[key(item["question_ref"])]["text"], **item} for item in adopted["questions"]]
    sections = {
        "context": block("已登记 · 读取基线", [{
            **{f: summary[f] for f in ("run_id", "semantic_ref", "run_record_sha256", "inputs_sha256")},
            "当前委托版本": bd.get("context_ref"), "checkpoint": bd.get("checkpoint"),
        }], "") + "\n\n" + block("已登记 · 委托各版", [node_record(n) for n in nodes if n["kind"] == "context"],
                                 "本版 semantic 未登记委托。"),
        "responses": block("已登记 · 调查引用的答复及复盘者明选的补充材料", [
            {**material(snapshot, identity, identity in selected),
             "纳入依据": [label for ids, label in ((responses, "inquiry.response_refs"), (selected, "复盘者明选"))
                          if identity in ids]} for identity in material_refs],
            "本版无明确答复引用或明选材料。可在本地对照可用的交谈记录，写明证据位置。"),
        "changes": block("已登记 · 判断及变更版本", [node_record(n) for n in revised],
                         "本版未见此类记录；登记范围外的判断变化未知。"),
        "inquiries": block("已登记 · 调查义务各版及问句", [node_record(n) for n in inquiries],
                           "本版未登记 inquiry。实际是否发问须据可见交谈确认。"),
        "arguments": block("已登记 · 论证及关系", [
            {"版本": name(key(n)), "登记内容": n} for n in nodes
            if n["kind"] in ("argument", "relation") or "premises" in n.get("record", {})
            or "relation" in n.get("record", {})], "本版未登记论证或关系，原材料中的论证仍可人工复核。"),
        "frontier": block("已登记 · 本版工作状态、焦点、待办与最近修订", [{
            "work_status": summary["work_status"],
            **{f: bd[f] for f in ("frame_ref", "focus_refs", "next_refs", "change") if f in bd},
            "focus_review": focus,
        }], ""),
        "route": block("本版可呈现的问题图 · 可能与实际交谈不同", [
            {"问题图状态": route_status}, *route_rows,
            *[{"从": name(a), "至": name(b), "路线关系": relation} for a, b, relation, _ in route["edges"]]], ""),
    }
    draft = re.sub(r"<!-- bd:(\w+) -->", lambda m: sections[m[1]], TEMPLATE.read_text(encoding="utf-8"))
    raw = draft.encode("utf-8")
    snapshot.validator.stable()
    exclusive(output, raw)
    return {"state": "private_draft_created", "run_record_sha256": summary["run_record_sha256"],
            "inputs_sha256": summary["inputs_sha256"], "draft_sha256": sha(raw)}
