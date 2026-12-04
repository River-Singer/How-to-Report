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
KIND_LABELS = {"context": "当前范围", "contradiction_frame": "主要矛盾工作假说卡", "finding": "观察/发现",
               "hypothesis": "候选解释", "claim": "判断", "obligation": "待调查", "unknown": "未知",
               "relation": "关系", "argument": "论证", "analysis_step": "分析环节"}
EPISTEMIC_LABELS = {"working_hypothesis": "工作假说（待验证）", "revised_hypothesis": "修订后假说（待验证）",
                    "supported": "已有依据支持", "falsified": "已被证伪"}
FORK_ROLE_LABELS = {"scoping": "尺度定界", "kill_switch": "核心分岔", "terminal": "终点决策",
                    "deferred_detail": "延后细节（不入首轮）"}


def key(ref):
    return ref["id"], ref["revision"]


def name(ref):
    return f"{ref[0]}@{ref[1]}"


def validate_record(validator, node, identity, where):
    """Validate declared analysis records (0.1 legacy, 0.2 inquiry/argument extensions)."""
    record = node.get("record")
    loc = where + ".record"
    base_allowed = {"version", *TEXT_FIELDS, *INPUT_FIELDS, "premises", "conclusion_ref", "warrant", "relation"}
    extension_allowed = {"proof_obligation", "inquiry", "argumentation", "contradiction_frame", "fork_gate", "open_fork"}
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

        def check_single_input(ref, place, kinds=None):
            target = reference(ref, place)
            if target:
                if target == identity:
                    validator.error(place, "record cannot use itself as an input")
                if target not in uses:
                    validator.error(place, "record input must be declared in node uses")
                if kinds and target in validator.objects and validator.kinds.get(target[0]) not in kinds:
                    validator.error(place, "expected a reference to " + " or ".join(sorted(kinds)))
            return target

        def check_decision_flip(flip, place):
            if not isinstance(flip, dict) or set(flip) != {"if_A_then", "if_B_then"}:
                validator.error(place, "expected if_A_then and if_B_then")
            else:
                validator.string(flip["if_A_then"], place + ".if_A_then")
                validator.string(flip["if_B_then"], place + ".if_B_then")

        def check_split_ids(split_ids, place, frame_target=None):
            values = validator.array(split_ids, place)
            if len(values) < 2:
                validator.error(place, "targets_explanation_split requires at least two explanation IDs")
                return
            seen_ids = set()
            for index, item in enumerate(values):
                if validator.string(item, f"{place}[{index}]"):
                    if item in seen_ids:
                        validator.error(place, f"duplicate explanation ID {item}")
                    seen_ids.add(item)
            if frame_target and frame_target in validator.objects:
                frame_node = validator.objects[frame_target][0]
                frame_rec = frame_node.get("record", {}).get("contradiction_frame") if isinstance(frame_node, dict) else None
                exps = frame_rec.get("competing_explanations") if isinstance(frame_rec, dict) else None
                if isinstance(exps, list):
                    known = {e.get("id") for e in exps if isinstance(e, dict) and isinstance(e.get("id"), str)}
                    unknown = sorted(seen_ids - known)
                    if unknown:
                        validator.error(place, "unknown competing_explanations IDs: " + ", ".join(unknown))

        if "inquiry" in record:
            inquiry = record["inquiry"]
            place = loc + ".inquiry"
            allowed_inquiry = {"question", "purpose", "status", "priority", "owner", "evidence_requirements",
                               "subject_refs", "response_refs", "targets_explanation_split", "decision_flip"}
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
                if "targets_explanation_split" in inquiry:
                    check_split_ids(inquiry["targets_explanation_split"], place + ".targets_explanation_split")
                if "decision_flip" in inquiry:
                    check_decision_flip(inquiry["decision_flip"], place + ".decision_flip")
                if (inquiry.get("status") == "issued" and isinstance(inquiry["question"], str)
                        and not inquiry["question"].strip()):
                    validator.error(place + ".question", "issued inquiry requires a non-empty recorded question")
            if node.get("kind") != "obligation":
                validator.error(place, "inquiry metadata belongs on kind=obligation nodes")

        if "contradiction_frame" in record:
            frame = record["contradiction_frame"]
            place = loc + ".contradiction_frame"
            required_frame = {"epistemic_status", "mandate_scale", "candidate_principal_contradiction",
                              "why_it_governs_others", "competing_explanations", "falsifying_observation", "context_ref"}
            if not isinstance(frame, dict) or set(frame) != required_frame:
                validator.error(place, "expected epistemic_status, mandate_scale, candidate_principal_contradiction, "
                                       "why_it_governs_others, competing_explanations, falsifying_observation and context_ref")
            else:
                validator.enum(frame["epistemic_status"],
                               {"working_hypothesis", "revised_hypothesis", "supported", "falsified"},
                               place + ".epistemic_status")
                scale = frame["mandate_scale"]
                scale_fields = {"decision_owner", "decision_question", "scope_boundary", "pass_or_veto_threshold"}
                if not isinstance(scale, dict) or set(scale) != scale_fields:
                    validator.error(place + ".mandate_scale",
                                    "expected decision_owner, decision_question, scope_boundary and pass_or_veto_threshold")
                else:
                    for field in sorted(scale_fields):
                        validator.string(scale[field], f"{place}.mandate_scale.{field}")
                for field in ("candidate_principal_contradiction", "why_it_governs_others", "falsifying_observation"):
                    validator.string(frame[field], place + "." + field)
                explanations = validator.array(frame["competing_explanations"], place + ".competing_explanations")
                if len(explanations) < 2:
                    validator.error(place + ".competing_explanations", "at least two competing explanations are required")
                seen_exp_ids = set()
                for index, exp in enumerate(explanations):
                    ep = f"{place}.competing_explanations[{index}]"
                    if not isinstance(exp, dict) or set(exp) != {"id", "claim", "decision_effect"}:
                        validator.error(ep, "expected id, claim and decision_effect")
                    else:
                        if validator.string(exp["id"], ep + ".id"):
                            if exp["id"] in seen_exp_ids:
                                validator.error(ep + ".id", f"duplicate explanation ID {exp['id']}")
                            seen_exp_ids.add(exp["id"])
                        validator.string(exp["claim"], ep + ".claim")
                        validator.string(exp["decision_effect"], ep + ".decision_effect")
                check_single_input(frame["context_ref"], place + ".context_ref", kinds={"semantic:context"})
            if node.get("kind") != "contradiction_frame":
                validator.error(place, "contradiction_frame metadata belongs on kind=contradiction_frame nodes")

        if "fork_gate" in record:
            fg = record["fork_gate"]
            place = loc + ".fork_gate"
            allowed_fg = {"role", "frame_ref", "targets_explanation_split", "decision_flip", "binds_decision_question"}
            required_fg = {"role", "decision_flip"}
            if not isinstance(fg, dict) or set(fg) - allowed_fg or not required_fg <= set(fg):
                validator.error(place, "expected role and decision_flip with supported fork_gate fields")
            else:
                role = fg["role"]
                validator.enum(role, {"scoping", "kill_switch", "terminal", "deferred_detail"}, place + ".role")
                check_decision_flip(fg["decision_flip"], place + ".decision_flip")
                frame_target = None
                if "frame_ref" in fg:
                    frame_target = check_single_input(fg["frame_ref"], place + ".frame_ref",
                                                      kinds={"semantic:contradiction_frame"})
                elif role in {"kill_switch", "terminal"}:
                    validator.error(place + ".frame_ref", f"fork_gate role={role} requires frame_ref")
                if "targets_explanation_split" in fg:
                    check_split_ids(fg["targets_explanation_split"], place + ".targets_explanation_split", frame_target)
                elif role == "kill_switch":
                    validator.error(place + ".targets_explanation_split",
                                    "fork_gate role=kill_switch requires targets_explanation_split")
                if "binds_decision_question" in fg:
                    validator.string(fg["binds_decision_question"], place + ".binds_decision_question")
                elif role == "terminal":
                    validator.error(place + ".binds_decision_question",
                                    "fork_gate role=terminal requires binds_decision_question")
            if node.get("kind") != "analysis_step":
                validator.error(place, "fork_gate metadata belongs on kind=analysis_step nodes")

        if "open_fork" in record:
            of = record["open_fork"]
            place = loc + ".open_fork"
            allowed_of = {"frame_ref", "question_ref", "branches", "minimal_evidence_checklist", "status"}
            required_of = {"frame_ref", "branches", "minimal_evidence_checklist", "status"}
            if not isinstance(of, dict) or set(of) - allowed_of or not required_of <= set(of):
                validator.error(place, "expected frame_ref, branches, minimal_evidence_checklist and status")
            else:
                check_single_input(of["frame_ref"], place + ".frame_ref", kinds={"semantic:contradiction_frame"})
                if "question_ref" in of:
                    check_single_input(of["question_ref"], place + ".question_ref",
                                       kinds={"semantic:analysis_step", "semantic:obligation"})
                branches = validator.array(of["branches"], place + ".branches")
                if len(branches) < 2:
                    validator.error(place + ".branches", "open_fork requires at least two conditional branches")
                for index, branch in enumerate(branches):
                    bp = f"{place}.branches[{index}]"
                    if not isinstance(branch, dict) or set(branch) != {"condition", "conclusion_effect"}:
                        validator.error(bp, "expected condition and conclusion_effect")
                    else:
                        validator.string(branch["condition"], bp + ".condition")
                        validator.string(branch["conclusion_effect"], bp + ".conclusion_effect")
                checklist = validator.array(of["minimal_evidence_checklist"], place + ".minimal_evidence_checklist")
                if not checklist:
                    validator.error(place + ".minimal_evidence_checklist",
                                    "open_fork requires at least one minimal evidence check item")
                for index, item in enumerate(checklist):
                    cp = f"{place}.minimal_evidence_checklist[{index}]"
                    if not isinstance(item, dict) or set(item) != {"ask_who", "check_what"}:
                        validator.error(cp, "expected ask_who and check_what")
                    else:
                        validator.string(item["ask_who"], cp + ".ask_who")
                        validator.string(item["check_what"], cp + ".check_what")
                validator.enum(of["status"], {"open", "resolved_to_branch"}, place + ".status")
            if node.get("kind") not in {"unknown", "obligation"}:
                validator.error(place, "open_fork metadata belongs on kind=unknown or kind=obligation nodes")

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
    if "contradiction_frame" in record and "context_ref" in record["contradiction_frame"]:
        result.append(record["contradiction_frame"]["context_ref"])
    if "fork_gate" in record and "frame_ref" in record["fork_gate"]:
        result.append(record["fork_gate"]["frame_ref"])
    if "open_fork" in record:
        for field in ("frame_ref", "question_ref"):
            if field in record["open_fork"]:
                result.append(record["open_fork"][field])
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
        roots = [key(r) for r in [bd.get("context_ref"), bd.get("frame_ref"), *bd.get("focus_refs", []), *bd.get("next_refs", [])] if r]
        if bd.get("frame_ref"):
            frame_pair = key(bd["frame_ref"])
            for node in semantic.get("nodes", []):
                of = node.get("record", {}).get("open_fork") if isinstance(node.get("record"), dict) else None
                if (isinstance(of, dict) and of.get("status") == "open"
                        and isinstance(of.get("frame_ref"), dict)
                        and key(of["frame_ref"]) == frame_pair):
                    nkey = key(node)
                    if nkey not in roots:
                        roots.append(nkey)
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
        frame = record.get("contradiction_frame", {})
        if "context_ref" in frame:
            edges.add((key(frame["context_ref"]), identity, "所对应委托", "semantic"))
        fg = record.get("fork_gate", {})
        if "frame_ref" in fg:
            edges.add((key(fg["frame_ref"]), identity, "聚焦主矛盾假说", "semantic"))
        of = record.get("open_fork", {})
        if "frame_ref" in of:
            edges.add((key(of["frame_ref"]), identity, "条件收束于假说", "semantic"))
        if "question_ref" in of:
            edges.add((key(of["question_ref"]), identity, "对应分岔问题", "semantic"))
    semantic_pairs = {frozenset((a, b)) for a, b, _, kind in edges if kind == "semantic"}
    visible = [edge for edge in edges if edge[3] != "dependency" or frozenset(edge[:2]) not in semantic_pairs]
    return {"objects": dict(sorted(selected.items())), "roots": roots, "edges": sorted(visible),
            "domains": {identity: domains[identity] for identity in selected},
            "context": key(bd["context_ref"]) if bd.get("context_ref") else None,
            "frame": key(bd["frame_ref"]) if bd.get("frame_ref") else None}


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


def _norm_text(value):
    return re.sub(r"\s+", " ", value.strip()) if isinstance(value, str) else ""


def evaluate_focus(graph, overview, missing_questions=None):
    """Evaluate principal-contradiction framing, fork gates, mandate freshness and open forks."""
    missing_questions = missing_questions or []
    frame_key = graph.get("frame")
    has_focus_objects = frame_key is not None or any(
        graph["domains"].get(identity) == "semantic" and (
            node.get("kind") == "contradiction_frame"
            or "fork_gate" in node.get("record", {})
            or "open_fork" in node.get("record", {})
        )
        for identity, node in graph["objects"].items()
    )
    open_forks = []
    for identity, node in graph["objects"].items():
        if graph["domains"].get(identity) != "semantic":
            continue
        of = node.get("record", {}).get("open_fork")
        if isinstance(of, dict):
            open_forks.append({
                "node_ref": {"id": identity[0], "revision": identity[1]},
                "frame_ref": of.get("frame_ref"),
                "question_ref": of.get("question_ref"),
                "status": of.get("status"),
                "branches": of.get("branches", []),
                "minimal_evidence_checklist": of.get("minimal_evidence_checklist", []),
                "text": node.get("text", ""),
            })
    if not has_focus_objects:
        return {
            "mode": "legacy_unframed",
            "status": "missing_contradiction_frame",
            "ready": False,
            "frame_ref": None,
            "frame_context_relation": None,
            "open_forks": open_forks,
            "issues": [{"code": "missing_contradiction_frame",
                        "message": "未建立 contradiction_frame 工作假说卡；新 BD 调查须先立主要矛盾工作假说并绑定分岔判据"}],
        }

    issues = []
    frame_ref = {"id": frame_key[0], "revision": frame_key[1]} if frame_key else None
    frame_node = graph["objects"].get(frame_key) if frame_key else None
    frame_rec = frame_node.get("record", {}).get("contradiction_frame") if isinstance(frame_node, dict) else None
    frame_context_relation = None

    if frame_key is None or frame_node is None:
        issues.append({"code": "missing_frame_ref",
                       "message": "bd.frame_ref 未指向当前 contradiction_frame 版本"})
    elif not isinstance(frame_rec, dict):
        issues.append({"code": "missing_frame_record", "frame_ref": frame_ref,
                       "message": "bd.frame_ref 指向的节点缺少 record.contradiction_frame 结构"})
    else:
        current_ctx = graph.get("context")
        frame_ctx = key(frame_rec["context_ref"])
        if frame_ctx == current_ctx:
            frame_context_relation = "current"
        elif current_ctx and frame_ctx[0] == current_ctx[0]:
            frame_context_relation = "earlier_revision" if frame_ctx[1] < current_ctx[1] else "later_revision"
        else:
            frame_context_relation = "other_context"
        if frame_context_relation != "current":
            issues.append({
                "code": "stale_mandate",
                "frame_ref": frame_ref,
                "frame_context_ref": frame_rec["context_ref"],
                "current_context_ref": {"id": current_ctx[0], "revision": current_ctx[1]} if current_ctx else None,
                "message": "当前委托版本已变更，原 contradiction_frame 绑定的是旧委托，请重立主矛盾工作假说卡",
            })

    route_steps = overview["objects"]
    for identity, step in route_steps.items():
        qref = {"id": identity[0], "revision": identity[1]}
        fg = step.get("record", {}).get("fork_gate")
        if not isinstance(fg, dict):
            issues.append({"code": "missing_fork_gate", "question_ref": qref,
                           "message": "聚焦模式下每个公开问句必须声明 record.fork_gate 与 decision_flip"})
            continue
        role = fg.get("role")
        if role == "deferred_detail":
            issues.append({"code": "deferred_detail_in_route", "question_ref": qref,
                           "message": "deferred_detail 仅保留在底稿，不得放入首轮公开问题路线"})
        if "frame_ref" in fg and frame_key is not None and key(fg["frame_ref"]) != frame_key:
            issues.append({"code": "stale_frame_ref", "question_ref": qref,
                           "expected_frame_ref": frame_ref, "actual_frame_ref": fg["frame_ref"],
                           "message": "公开问句绑定的是旧版 contradiction_frame"})
        if role in {"kill_switch", "terminal"} and "frame_ref" not in fg:
            issues.append({"code": "missing_frame_binding", "question_ref": qref,
                           "message": f"role={role} 的问句必须绑定当前 contradiction_frame"})

    all_scoping = bool(route_steps) and all(
        isinstance(step.get("record", {}).get("fork_gate"), dict)
        and step["record"]["fork_gate"].get("role") == "scoping"
        for step in route_steps.values()
    )
    if route_steps and not all_scoping and isinstance(frame_rec, dict):
        expected_dq = _norm_text(frame_rec["mandate_scale"]["decision_question"])
        outgoing = {a for a, _, _, _ in overview["edges"]}
        sinks = {k for k in route_steps if k not in outgoing}
        matched_terminal_sink = False
        for identity, step in route_steps.items():
            fg = step.get("record", {}).get("fork_gate")
            if isinstance(fg, dict) and fg.get("role") == "terminal":
                actual_dq = _norm_text(fg.get("binds_decision_question", ""))
                if actual_dq != expected_dq:
                    issues.append({
                        "code": "terminal_decision_mismatch",
                        "question_ref": {"id": identity[0], "revision": identity[1]},
                        "expected_decision_question": frame_rec["mandate_scale"]["decision_question"],
                        "actual_decision_question": fg.get("binds_decision_question", ""),
                        "message": "终点问句绑定的决策问题与当前 mandate_scale.decision_question 不一致",
                    })
                elif identity in sinks:
                    matched_terminal_sink = True
        if not matched_terminal_sink:
            issues.append({
                "code": "missing_terminal_binding",
                "expected_decision_question": frame_rec["mandate_scale"]["decision_question"],
                "message": "非定界问题图缺少绑定当前 mandate_scale.decision_question 的终点问句（role=terminal）",
            })

    codes = {item["code"] for item in issues}
    if codes & {"stale_mandate", "stale_frame_ref"}:
        status = "stale_mandate"
    elif codes & {"missing_frame_ref", "missing_frame_record"}:
        status = "needs_frame"
    elif codes & {"missing_fork_gate", "missing_frame_binding", "deferred_detail_in_route"}:
        status = "needs_fork_gate"
    elif codes & {"missing_terminal_binding", "terminal_decision_mismatch"}:
        status = "needs_terminal_binding"
    elif missing_questions or not route_steps:
        status = "needs_questions"
    else:
        status = "ready"

    return {
        "mode": "focused",
        "status": status,
        "ready": status == "ready",
        "frame_ref": frame_ref,
        "frame_context_relation": frame_context_relation,
        "open_forks": open_forks,
        "issues": issues,
    }


def publishable_route(graph):
    overview = route_projection(graph)
    missing = []
    for identity, step in overview["objects"].items():
        try:
            public_question(step.get("text"))
        except ValueError:
            missing.append({"id": identity[0], "revision": identity[1]})
    focus = evaluate_focus(graph, overview, missing)
    if missing:
        # Publishing the surviving labels alone would silently change the inquiry.
        overview = {"objects": {}, "roots": [], "domains": {}, "edges": []}
    if focus["mode"] == "focused" and focus["status"] != "ready":
        overview = {"objects": {}, "roots": [], "domains": {}, "edges": []}
        return overview, {"status": focus["status"], "missing": missing, "count": 0, "focus_issues": focus["issues"]}
    count = len(overview["objects"])
    return overview, {"status": "ready" if count else "needs_questions", "missing": missing, "count": count}


def render_outputs(run, semantic, run_hash, semantic_hash, history, objects=None):
    graph = project(run, semantic, objects)
    raw_overview = route_projection(graph)
    overview, status = publishable_route(graph)
    focus = evaluate_focus(graph, raw_overview, status.get("missing", []))
    count = status["count"]
    detail_ids = {identity: f"record-{index}" for index, identity in enumerate(graph["objects"])}
    metadata = {"run_id": run["run_id"], "run_sha256": run_hash, "semantic_sha256": semantic_hash,
                "semantic_ref": run.get("semantic_ref"), "checkpoint": semantic.get("bd", {}).get("checkpoint")}
    mmd = mermaid(overview, route=True)
    drawing = svg(overview, route=True)
    drawing = drawing.replace('>', '><metadata>' + xml_text(json.dumps(metadata, ensure_ascii=False)) + '</metadata>', 1)
    stamp = f"%% Run SHA-256: {run_hash}; semantic SHA-256: {semantic_hash}; checkpoint: {metadata['checkpoint']}\n"
    if not count:
        if status["status"] == "stale_mandate":
            stamp += "%% 委托已变更，原主矛盾假说卡已过期（stale_mandate），请重立 contradiction_frame 后再提问\n"
        elif status["status"] != "needs_questions":
            stamp += f"%% 聚焦门控未通过（{status['status']}），请补齐主矛盾假说卡或分岔判据\n"
        else:
            stamp += "%% 问题图待补写\n"
    mmd = stamp + mmd
    frame_md_parts, frame_html_parts = [], []
    if focus["mode"] == "focused" and focus["frame_ref"]:
        fk = key(focus["frame_ref"])
        fnode = graph["objects"].get(fk, {})
        frec = fnode.get("record", {}).get("contradiction_frame") if isinstance(fnode, dict) else None
        if isinstance(frec, dict):
            ep_label = EPISTEMIC_LABELS.get(frec["epistemic_status"], frec["epistemic_status"])
            scale = frec["mandate_scale"]
            exps_md = "；".join(f"`{e['id']}` {e['claim']} → {e['decision_effect']}" for e in frec["competing_explanations"])
            exps_html = "；".join(
                f"<code>{escape(e['id'])}</code> {escape(e['claim'])} → {escape(e['decision_effect'])}"
                for e in frec["competing_explanations"]
            )
            frame_md_parts = [
                f"## 当前主矛盾工作假说（{ep_label}）",
                "",
                f"- **委托尺度**：决策人 `{scale['decision_owner']}` ｜ 决策问题：{scale['decision_question']} ｜ 范围：{scale['scope_boundary']} ｜ 门槛：{scale['pass_or_veto_threshold']}",
                f"- **候选主要矛盾**：{frec['candidate_principal_contradiction']}（支配理由：{frec['why_it_governs_others']}）",
                f"- **竞争解释分岔**：{exps_md}",
                "",
            ]
            frame_html_parts = [
                f"<section><h2>当前主矛盾工作假说（{escape(ep_label)}）</h2><ul>"
                f"<li><strong>委托尺度：</strong>决策人 {escape(scale['decision_owner'])} ｜ 决策问题：{escape(scale['decision_question'])} ｜ 范围：{escape(scale['scope_boundary'])} ｜ 门槛：{escape(scale['pass_or_veto_threshold'])}</li>"
                f"<li><strong>候选主要矛盾：</strong>{escape(frec['candidate_principal_contradiction'])}（支配理由：{escape(frec['why_it_governs_others'])}）</li>"
                f"<li><strong>竞争解释分岔：</strong>{exps_html}</li>"
                f"</ul></section>"
            ]
    if count:
        items_html = []
        for node in overview["objects"].values():
            q_html = escape(node["text"].strip())
            fg = node.get("record", {}).get("fork_gate") if focus["mode"] == "focused" else None
            if isinstance(fg, dict):
                role_label = FORK_ROLE_LABELS.get(fg.get("role"), fg.get("role", ""))
                flip = fg.get("decision_flip", {})
                q_html += (
                    f" <small>［{escape(role_label)}］</small>"
                    f"<br><small>答 A：{escape(flip.get('if_A_then', ''))} ｜ 答 B：{escape(flip.get('if_B_then', ''))}</small>"
                )
            items_html.append("<li>" + q_html + "</li>")
        listing = "<ul>" + "".join(items_html) + "</ul>"
    elif status["status"] == "stale_mandate":
        listing = "<p>委托已变更，原主矛盾假说卡已过期（stale_mandate），请重立 contradiction_frame 后再提问。</p>"
    elif status["status"] != "needs_questions":
        listing = f"<p>聚焦门控未通过（{escape(status['status'])}），请补齐主矛盾假说卡或分岔判据。</p>"
    else:
        listing = "<p>问题图待补写</p>"
    open_fork_md, open_fork_html = [], []
    if focus["mode"] == "focused" and focus["open_forks"]:
        open_fork_md.append("## 条件化收束与待补证清单（open_fork）")
        open_fork_md.append("")
        of_li = []
        for item in focus["open_forks"]:
            branch_str = "；".join(f"{b['condition']} → {b['conclusion_effect']}" for b in item["branches"])
            check_str = "；".join(f"找 {c['ask_who']} 核查：{c['check_what']}" for c in item["minimal_evidence_checklist"])
            open_fork_md.append(f"- **{item['text'] or name(key(item['node_ref']))}**（`{item['status']}`）：{branch_str} ｜ 最小取证：{check_str}")
            of_li.append(
                f"<li><strong>{escape(item['text'] or name(key(item['node_ref'])))}</strong>（<code>{escape(str(item['status']))}</code>）："
                f"{escape(branch_str)}<br><small>最小取证：{escape(check_str)}</small></li>"
            )
        open_fork_md.append("")
        open_fork_html.append("<section><h2>条件化收束与待补证清单（open_fork）</h2><ul>" + "".join(of_li) + "</ul></section>")
    source = escape(json.dumps(metadata, ensure_ascii=False, indent=2))
    provenance = "<details><summary>版本与来源</summary><pre>" + source + "</pre></details>"
    markdown = "\n".join(["# BD 问题图", "", *frame_md_parts, "```mermaid", mmd.rstrip(), "```", "", listing, "", *open_fork_md, provenance, ""])
    html_head = ('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>BD 问题图</title>'
                 '<meta name="viewport" content="width=device-width,initial-scale=1">'
                 '<style>body{font:15px/1.6 system-ui,"Segoe UI","Microsoft YaHei",sans-serif;margin:24px;color:#17243b}'
                 '.graph{overflow:auto}.graph svg{display:block;width:auto;max-width:100%;height:auto}'
                 '.scale-switch:checked~.graph svg{max-width:none}pre{white-space:pre-wrap;overflow-wrap:anywhere}'
                 'summary{cursor:pointer}</style>')
    public_html = (html_head + '<h1>BD 问题图</h1>' + ''.join(frame_html_parts) +
                   '<section><input class="scale-switch" type="checkbox" id="native-size">'
                   '<label for="native-size">原尺寸查看（可滚动）</label><div class="graph">' + drawing +
                   '</div></section>' + listing + ''.join(open_fork_html) + provenance + '</html>')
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
            if inquiry.get("targets_explanation_split"):
                readable += '<p><strong>区分竞争解释：</strong>' + escape(" vs ".join(inquiry["targets_explanation_split"])) + '</p>'
            if inquiry.get("decision_flip"):
                flip = inquiry["decision_flip"]
                readable += '<p><strong>反事实翻转：</strong>答 A → ' + escape(flip.get("if_A_then", "")) + '；答 B → ' + escape(flip.get("if_B_then", "")) + '</p>'
            readable += referenced("受质疑的主张版本", inquiry.get("subject_refs", []))
            readable += referenced("实际答复依据", inquiry.get("response_refs", []))
        if "contradiction_frame" in record:
            cf = record["contradiction_frame"]
            scale = cf.get("mandate_scale", {})
            readable += (
                '<p><strong>假说状态：</strong>' + escape(EPISTEMIC_LABELS.get(cf.get("epistemic_status"), str(cf.get("epistemic_status")))) + '</p>'
                '<p><strong>委托尺度：</strong>决策人 ' + escape(scale.get("decision_owner", "")) + ' ｜ 决策问题：' + escape(scale.get("decision_question", "")) +
                ' ｜ 范围：' + escape(scale.get("scope_boundary", "")) + ' ｜ 门槛：' + escape(scale.get("pass_or_veto_threshold", "")) + '</p>'
                '<p><strong>候选主要矛盾：</strong>' + escape(cf.get("candidate_principal_contradiction", "")) + '</p>'
                '<p><strong>支配理由：</strong>' + escape(cf.get("why_it_governs_others", "")) + '</p>'
                '<p><strong>竞争解释：</strong>' + escape("；".join(f"{e['id']}: {e['claim']} -> {e['decision_effect']}" for e in cf.get("competing_explanations", []))) + '</p>'
                '<p><strong>关键证伪观察：</strong>' + escape(cf.get("falsifying_observation", "")) + '</p>'
            )
            if "context_ref" in cf:
                readable += referenced("绑定委托版本", [cf["context_ref"]])
        if "fork_gate" in record:
            fg = record["fork_gate"]
            flip = fg.get("decision_flip", {})
            readable += '<p><strong>提问角色：</strong>' + escape(FORK_ROLE_LABELS.get(fg.get("role"), str(fg.get("role")))) + '</p>'
            if fg.get("targets_explanation_split"):
                readable += '<p><strong>区分竞争解释：</strong>' + escape(" vs ".join(fg["targets_explanation_split"])) + '</p>'
            readable += '<p><strong>反事实翻转：</strong>答 A → ' + escape(flip.get("if_A_then", "")) + '；答 B → ' + escape(flip.get("if_B_then", "")) + '</p>'
            if fg.get("binds_decision_question"):
                readable += '<p><strong>绑定终点决策问题：</strong>' + escape(fg["binds_decision_question"]) + '</p>'
            if "frame_ref" in fg:
                readable += referenced("绑定主矛盾假说卡", [fg["frame_ref"]])
        if "open_fork" in record:
            of = record["open_fork"]
            readable += (
                '<p><strong>条件化分岔状态：</strong>' + escape(str(of.get("status", ""))) + '</p>'
                '<p><strong>条件分支：</strong>' + escape("；".join(f"{b['condition']} -> {b['conclusion_effect']}" for b in of.get("branches", []))) + '</p>'
                '<p><strong>最小取证清单：</strong>' + escape("；".join(f"问 {c['ask_who']} / 查 {c['check_what']}" for c in of.get("minimal_evidence_checklist", []))) + '</p>'
            )
            if "frame_ref" in of:
                readable += referenced("所属主矛盾假说卡", [of["frame_ref"]])
            if "question_ref" in of:
                readable += referenced("对应分岔问题", [of["question_ref"]])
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
    return {name: value.encode("utf-8") for name, value in documents.items()}, status, review, focus
