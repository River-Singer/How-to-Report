#!/usr/bin/env python3
"""Read-only review of a BD Run, including an optional private feedback draft.

This command displays declared claims, arguments, exact references, method notes,
verification scopes/dispositions and open obligations. A private feedback draft
can include explicitly selected local text. Neither mode modifies the Run.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from html import escape
import json
import re
from pathlib import Path
import sys

sys.dont_write_bytecode = True
SCRIPT = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT))
from discovery_state import Snapshot
from discovery_graph import key, name, project
from discovery_feedback import feedback
from discovery_logic import DEPTHS, project_logic, read_selection


def parse_exact(value: str) -> tuple[str, int]:
    try:
        identity, revision = value.rsplit("@", 1)
        number = int(revision)
    except (ValueError, TypeError) as exc:
        raise argparse.ArgumentTypeError("expected exact <id>@<positive-revision>") from exc
    if not identity.strip() or number < 1 or str(number) != revision:
        raise argparse.ArgumentTypeError("expected exact <id>@<positive-revision>")
    return identity, number


def select_objects(snapshot, requested):
    objects = {identity: node for identity, (node, _) in snapshot.validator.objects.items()}
    for identity in requested:
        if identity not in objects:
            raise ValueError(f"exact object version is absent: {name(identity)}")
    nodes = snapshot.semantic["nodes"]
    roots = list(dict.fromkeys(requested)) if requested else [key(node) for node in nodes]
    requested_set = set(requested)
    # A challenge can arrive after a claim has been published. Only find
    # incoming inquiries that explicitly name a requested exact claim revision.
    inquiries = [key(node) for node in nodes if any(
        key(ref) in requested_set for ref in node.get("record", {}).get("inquiry", {}).get("subject_refs", []))]
    graph = project(snapshot.run, snapshot.semantic, objects, roots=list(dict.fromkeys(roots + inquiries)))
    return graph["objects"], inquiries


def review_flags(node, kind, linked_arguments=None):
    """Return missing-record prompts, never truth/quality verdicts."""
    flags = []
    record = node.get("record", {}) if isinstance(node.get("record"), dict) else {}
    if kind == "claim":
        arguments = linked_arguments or []
        if not arguments:
            flags.append("未找到显式指向该 Claim 的 Argument 记录；确认是否需要公开推导摘要")
        if node.get("status") == "verified" and not node.get("verification_scope"):
            flags.append("Claim 标记为 verified，但节点未声明 verification_scope；不得超出精确 Check.scope 外推")
        if not record.get("counter_refs") and not any(
            isinstance(arg.get("record"), dict) and arg["record"].get("counter_refs") for arg in arguments
        ):
            flags.append("未记录反面材料/异议引用；确认是否已检查，而不是假设不存在")
        if not record.get("condition_refs") and not any(
            isinstance(arg.get("record"), dict) and arg["record"].get("condition_refs") for arg in arguments
        ):
            flags.append("未记录精确成立条件引用；如条件已在 scope/qualifier 中表达，应确保其范围清楚")
    elif kind == "argument":
        for field, label in (("method", "实际方法"), ("reason", "方法选择理由"), ("scope", "适用范围")):
            if not record.get(field):
                flags.append(f"未记录{label}")
        argumentation = record.get("argumentation", {}) if isinstance(record.get("argumentation"), dict) else {}
        if not argumentation.get("qualifier"):
            flags.append("未记录结论限定；确认是否需要说明条件和适用边界")
        if not argumentation.get("critical_questions"):
            flags.append("未记录关键质疑；确认是否检查了重要反例/替代解释")
    elif kind == "obligation":
        inquiry = record.get("inquiry", {}) if isinstance(record.get("inquiry"), dict) else {}
        if not inquiry:
            flags.append("未记录 inquiry；内部识别、实际发问和收到回答应保持不同状态")
        elif inquiry.get("status") == "issued":
            flags.append("inquiry 声明为 issued；需由对话/宿主记录确认问题确实显示给用户")
    return flags


SECTIONS = (
    ("主张", "claims"), ("论证", "arguments"), ("待证明义务与调查", "obligations"),
    ("观察、解释与未知", "findings_hypotheses_unknowns"), ("分析路线及其他认识", "other_semantic"),
    ("来源与产物", "sources_and_artifacts"), ("任务", "tasks"),
)
RECORD_SECTIONS = (
    ("purpose", "目的"), ("method", "方法"), ("reason", "理由"), ("scope", "范围"),
    ("outcome", "所得及剩余未知"), ("revision_reason", "修订理由"), ("input_refs", "分析资料"),
    ("condition_refs", "成立条件"), ("counter_refs", "反证与异议"), ("premises", "前提"),
    ("warrant", "推导根据"), ("conclusion_ref", "结论版本"), ("argumentation", "论证限定与关键质疑"),
    ("proof_obligation", "证明责任与成功条件"), ("inquiry", "调查、答复及进展"), ("relation", "关系"),
)


def build_report(snapshot: Snapshot, requested):
    selected, incoming = select_objects(snapshot, requested)
    summary = snapshot.summary()
    report = {group: [] for _, group in SECTIONS}
    report.update(report_type="bd-proof-carrying-review/1", run={
        field: summary[field] for field in ("run_id", "work_status", "run_record_sha256", "inputs_sha256", "semantic_ref")
    }, selection={"requested_refs": [name(i) for i in requested], "incoming_inquiry_refs": [name(i) for i in incoming],
                  "included_refs": [name(i) for i in selected]},
        review_prompts={}, limits=[
            "未选版本时，以当前 semantic 文件登记的全部节点版本为起点。指定版本时，同时纳入明确指向所选主张版本的调查。",
            "沿对象声明的精确 uses、论证输入与结论、关系端点、语义 links，以及任务的输入、前置与结果展开。历史版本分别显示。",
            "其余反向引用与未声明的关系不在遍历范围内。来源正文、核验详情与外部正文仅显示定位。",
            "结构校验会读取登记的本地材料，指纹标识实际读取的字节。记录完整性提示由声明字段生成，事实、方法和结论仍须实质复核。",
        ])
    checks = defaultdict(list)
    for check_id, check in sorted(snapshot.validator.checks.items()):
        checks[key(check["target"])].append({"check_id": check_id, **{f: check[f] for f in
            ("target", "status", "method", "scope", "detail_ref") if f in check}})

    groups = {"semantic:claim": "claims", "semantic:argument": "arguments", "semantic:obligation": "obligations",
              "source": "sources_and_artifacts", "artifact": "sources_and_artifacts", "task": "tasks"}
    for k in ("finding", "fact", "evidence", "hypothesis", "unknown"):
        groups["semantic:" + k] = "findings_hypotheses_unknowns"
    for identity, node in selected.items():
        full_kind = snapshot.validator.kinds[identity[0]]
        item = {"ref": name(identity), "kind": full_kind.removeprefix("semantic:")}
        if full_kind.startswith("semantic:"):
            fields = ("text", "text_ref", "uses", "links", "record", "status", "verification_scope",
                      "verification_dispositions", "verification_refs")
        elif full_kind == "task":
            fields = ("input_refs", "prerequisites", "result_refs", "status", "objective", "completion")
        else:
            fields = ("uses", "content_hash")
            item["locator"] = node["ref"]
            origin = node.get("origin")
            if isinstance(origin, dict) and "filename" in origin:
                item["filename"] = origin["filename"]
        item.update({field: node[field] for field in fields if field in node})
        item["checks"] = [dict(check, listed_in_verification_refs=check["check_id"] in item.get("verification_refs", []))
                          for check in checks[identity]]
        report[groups.get(full_kind, "other_semantic")].append(item)

    arguments = defaultdict(list)
    for item in report["arguments"]:
        target = item.get("record", {}).get("conclusion_ref")
        if target:
            arguments[name(key(target))].append(item)
    for _, group in SECTIONS:
        for item in report[group]:
            flags = review_flags(item, item["kind"], arguments[item["ref"]])
            if flags:
                report["review_prompts"][item["ref"]] = flags
    snapshot.validator.stable()
    return report


def literal(value):
    if not isinstance(value, str):
        value = json.dumps(value, ensure_ascii=False, indent=2)
    longest = max((len(run) for run in re.findall(r"`+", value)), default=0)
    fence = "`" * max(3, longest + 1)
    return [fence, value, fence, ""]


def caption(value):
    return '<code>' + escape(value).replace("\n", "&#10;").replace("\r", "&#13;").replace("`", "&#96;") + '</code>'


def markdown(report: dict) -> str:
    lines = ["# BD 论证审阅", "", "## 读取范围", ""]
    for label, value in (("Run 与输入指纹", report["run"]), ("请求与实际纳入的精确版本", report["selection"])):
        lines += [label, ""] + literal(value)
    lines += ["- " + text for text in report["limits"]]
    for title, group in SECTIONS:
        if not report[group]:
            continue
        lines += ["", "## " + title, ""]
        for item in report[group]:
            lines += ["### " + caption(item["ref"]), ""]
            for field, label in (("kind", "对象类型"), ("text", "记录"), ("text_ref", "正文定位"), ("status", "状态"),
                                 ("uses", "使用的版本"), ("links", "语义连接"), ("input_refs", "任务输入"),
                                 ("prerequisites", "任务前置"), ("result_refs", "任务结果"), ("objective", "任务目标"),
                                 ("completion", "任务完成条件"),
                                 ("locator", "来源或产物定位"), ("filename", "登记文件名"), ("content_hash", "内容 SHA-256")):
                if item.get(field):
                    lines += [label, ""] + literal(item[field])
            record = item.get("record", {})
            for field, label in RECORD_SECTIONS:
                if field in record:
                    lines += [label, ""] + literal(record[field])
            for field, label in (("verification_scope", "核验范围"), ("verification_refs", "采用的核验"),
                                 ("checks", "针对该版本登记的核验"), ("verification_dispositions", "核验冲突处置")):
                if item.get(field):
                    lines += [label, ""] + literal(item[field])
            prompts = report["review_prompts"].get(item["ref"], [])
            if prompts:
                lines += ["记录完整性提示", "", *["- " + prompt for prompt in prompts], ""]
    return "\n".join(lines).rstrip() + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path, help="现有 BD Run 目录；不会修改")
    parser.add_argument("--ref", action="append", default=[], type=parse_exact,
                        help="论证查看时限制到精确对象；复盘时额外选择纳入底稿的材料版本，例如 finding-001@2")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--format", choices=("json", "markdown"), default="markdown")
    output.add_argument("--feedback", type=Path, metavar="NEW_PRIVATE.md",
                        help="另存单次调查复盘草稿到 Run 及 Skill 之外的新文件，终端仅输出创建回执")
    output.add_argument("--logic-view", type=Path, metavar="SELECTION.json",
                        help="读取指定业务模型的私有同源投影并输出 JSON")
    parser.add_argument("--depth", choices=DEPTHS, help="仅输出所选模型的一种阅读深度")
    args = parser.parse_args(argv)
    if args.depth and args.logic_view is None:
        parser.error("--depth requires --logic-view")
    if args.logic_view is not None and args.ref:
        parser.error("--logic-view takes all exact references from its selection")
    try:
        snapshot = Snapshot(args.run)
        if args.logic_view is not None:
            packet = project_logic(snapshot, read_selection(args.logic_view), args.depth)
            rendered = json.dumps(packet, ensure_ascii=False, indent=2).translate({
                ord("<"): "\\u003c", ord(">"): "\\u003e", ord("&"): "\\u0026",
                0x2028: "\\u2028", 0x2029: "\\u2029"}) + "\n"
        elif args.feedback is not None:
            receipt = feedback(snapshot, args.ref, args.feedback)
            rendered = json.dumps(receipt, indent=2) + "\n"
        else:
            report = build_report(snapshot, args.ref)
            rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n" if args.format == "json" else markdown(report)
        sys.stdout.buffer.write(rendered.encode("utf-8"))
        return 0
    except (OSError, ValueError, KeyError, TypeError, UnicodeError) as exc:
        sys.stderr.buffer.write((json.dumps({"valid": False, "error": str(exc)}, ensure_ascii=False) + "\n").encode("utf-8"))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
