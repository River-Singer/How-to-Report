#!/usr/bin/env python3
"""Check, register or trace a scoped BD–HTR message in an existing reporting Run."""
from __future__ import annotations

import argparse
from collections import deque
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from discovery_state import Snapshot, exact, local_input, owned_locator, read_json
from discovery_graph import public_question
from report_versions import mutate, ref
from run_store import sha
from validate_run import parse_changed

PROTOCOL = "bd-htr-handoff/1"
TYPES = ("challenge", "work_order", "answer", "review", "audit")
BASE = ("run_record_sha256", "inputs_sha256", "semantic_ref")
REPLIES = {"challenge": {"review"}, "work_order": {"challenge"}, "answer": {"challenge", "work_order"},
           "review": {"answer"}, "audit": {"review"}}
ANSWER_STATES = ("answered", "partially_answered", "requires_user", "requires_evidence", "contested", "not_applicable")
DISPOSITIONS = ("resolved", "partially_supported", "contested", "unavailable", "waived", "open")
ACTIONS = ("continue", "user_needed", "audit_ready", "hold", "stop")
AUDITS = ("not_run", "pass", "pass_with_conditions", "rework", "hold", "reject")
MARK = "Registered BD–HTR handoff via " + PROTOCOL


def require(ok, message):
    if not ok:
        raise ValueError(message)


def shape(value, fields, label):
    require(isinstance(value, dict) and set(value) == set(fields.split()), f"{label}: expected fields {fields}")


def string(value, label):
    require(isinstance(value, str) and value.strip(), f"{label}: expected nonempty text")
    return value


def array(value, label, nonempty=False):
    require(isinstance(value, list) and (value or not nonempty), f"{label}: expected {'nonempty ' if nonempty else ''}array")
    return value


def texts(value, label, nonempty=False):
    return [string(x, label) for x in array(value, label, nonempty)]


def choice(value, choices, label):
    require(isinstance(value, str) and value in choices, f"{label}: expected one of {', '.join(choices)}")


def baseline(snapshot):
    summary = snapshot.summary()
    return {field: summary[field] for field in BASE}


def example(kind):
    subject = {"id": "claim-pilot", "revision": 1}
    obligation = {"id": "obligation-benefit", "revision": 1}
    source = {"id": "ledger", "revision": 1, "locator": "试点A，工作量表第3行"}
    payloads = {
        "challenge": {"question": "A组试点前后的总工时怎样变化，哪些变化能追溯到实际支出？", "decision_impact": "决定是否扩大试点",
                      "success_condition": "核对工作量和成本兑现机制", "acceptable_evidence": ["工时原始记录及资源调整记录"],
                      "disconfirming_evidence": ["复核工作抵消节约"], "resolved_parts": [], "reopen_reason": None},
        "work_order": {"objective": "核算试点A实际释放的工时", "domain": ["management-accounting"],
                       "method_selection": {"selected": ["按活动比较工时"], "why_fit": "前后采用相同口径",
                                            "prerequisites_missing": ["工单完整性待确认"]},
                       "context_manifest": {"excluded": ["parent_full_history", "peer_outputs", "unrelated_memory", "unrelated_projects"]},
                       "permissions": {"allowed_tools": ["本地只读核算"], "write_scope": "worker_artifact_only"},
                       "budget": {"max_turns": 2, "max_tool_calls": 3}, "output_contract": ["结论、来源、假设与限制"],
                       "isolation": {"status": "instruction_only", "receipt_ref": None}},
        "answer": {"answers": [{"obligation_ref": obligation, "status": "partially_answered", "information_identity": "estimate",
                                "conclusion": "A组试点观察到局部节时", "evidence_refs": [source],
                                "rationale_summary": "同类工单处理时长下降，是否减支仍未知"}],
                   "method_execution": {"selected": "工作量对照", "input_refs": [source], "summary": "核对同口径工单",
                                        "prerequisites_met": ["同一季度"], "prerequisites_missing": ["对照组"],
                                        "limitations": ["未覆盖其他组"]}, "assumptions": ["同类工单可比"],
                   "counterarguments": ["复核环节可能抵消节时"], "disconfirming_refs": [], "calculations": [],
                   "unknowns": ["年度是否减支"], "limitations": ["仅试点A"], "actual_inquiry": [], "user_questions": []},
        "review": {"dispositions": [{"obligation_ref": obligation, "status": "partially_supported",
                                     "reason": "现有记录支持节时，未证实减支"}], "overclaims": ["不可外推全公司"],
                   "new_questions": ["试点后复核人天如何变化？"], "next_action": "continue"},
        "audit": {"result": "not_run", "independence_receipt_ref": None, "check_ids": [], "method_review": [],
                  "calculation_review": [], "findings": [], "conditions": []},
    }
    parent_type = {"work_order": "challenge", "answer": "challenge", "review": "answer", "audit": "review"}.get(kind)
    return {"protocol": PROTOCOL, "message_id": kind + "-01", "run_id": "example",
            "baseline": {"run_record_sha256": "<baseline>", "inputs_sha256": "<baseline>", "semantic_ref": "<baseline>"},
            "type": kind, "subject_refs": [subject], "proof_refs": [obligation], "source_refs": [source],
            "scope": "A组试点，本季度，工时", "reply_to": {"id": "handoff-" + parent_type + "-01",
            "revision": 1} if parent_type else None, "payload": payloads[kind]}


class Message:
    def __init__(self, snapshot, value):
        self.snapshot = snapshot
        shape(value, "protocol message_id run_id baseline type subject_refs proof_refs source_refs scope reply_to payload", "envelope")
        require(value["protocol"] == PROTOCOL and value["run_id"] == snapshot.run["run_id"], "protocol or Run does not match")
        self.value = value
        self.kind = value["type"]
        choice(self.kind, TYPES, "type")
        self.id = "handoff-" + string(value["message_id"], "message_id")
        string(value["scope"], "scope")
        self.uses = set()

    def ref(self, value, field, kinds):
        identity = exact(value)
        require(identity in self.snapshot.validator.objects, f"{field}: missing exact version {identity}")
        kind = self.snapshot.validator.kinds[identity[0]]
        require(kind in kinds or ("semantic" in kinds and kind.startswith("semantic:")), f"{field}: wrong object kind {kind}")
        self.uses.add(identity)
        return identity

    def refs(self, values, label, kinds, nonempty=False):
        items = [self.ref(v, label, kinds) for v in array(values, label, nonempty)]
        require(len(set(items)) == len(items), f"{label}: duplicate reference")
        return set(items)

    def sources(self, values):
        keys = set()
        for value in array(values, "source_refs"):
            shape(value, "id revision locator", "source")
            identity = self.ref({k: value[k] for k in ("id", "revision")}, "source", {"source"})
            address = identity, string(value["locator"], "source locator")
            require(address not in keys, "duplicate exact source and locator")
            keys.add(address)
        return keys

    def artifact_bytes(self, ref, label):
        """Only a local, versioned, hash-checked artifact can evidence a prior message or receipt."""
        identity = self.ref(ref, label, {"artifact"})
        record = self.snapshot.validator.objects[identity][0]
        path = owned_locator(self.snapshot.directory, record["ref"])
        raw = self.snapshot.validator.observed.get(path)
        require(raw and record.get("content_hash") == sha(raw), f"{label}: no local pinned artifact bytes")
        return record, raw

    def check_parent(self):
        reply = self.value["reply_to"]
        if reply is None:
            require(self.kind == "challenge", f"{self.kind} requires an exact reply_to message")
            return
        record, raw = self.artifact_bytes(reply, "reply_to")
        previous = read_json(raw)
        parent = Message(self.snapshot, previous)
        require(record.get("version_note") == MARK and record["id"] == parent.id and record["revision"] == 1,
                "reply_to must be a registered handoff in this Run")
        choice(previous.get("type"), sorted(REPLIES[self.kind]), "reply_to type")
        require(previous.get("scope") == self.value["scope"], "reply_to scope mismatch")
        require(self.subjects <= parent.refs(previous["subject_refs"], "parent subjects", {"semantic"}, True) and
                self.proofs <= parent.refs(previous["proof_refs"], "parent obligations", {"semantic:obligation"}, True),
                "reply_to subject or obligation mismatch")
        if parent.kind == "work_order":
            allowed_sources = parent.sources(previous["source_refs"])
            require(self.evidence <= allowed_sources,
                    "answer source version or locator outside the replied-to work_order")

    def receipt(self, ref, purpose, strict):
        _, raw = self.artifact_bytes(ref, purpose + " receipt")
        receipt = read_json(raw)
        fields = "protocol purpose run_id message_id target_ref scope host_context_id worker_context_id controls"
        shape(receipt, fields + (" audit" if purpose == "audit" else ""), "host receipt")
        require(receipt["protocol"] == "bd-htr-execution/1" and receipt["purpose"] == purpose and
                receipt["run_id"] == self.value["run_id"] and receipt["message_id"] == self.value["message_id"] and
                receipt["scope"] == self.value["scope"] and
                exact(receipt["target_ref"]) == exact(self.value["reply_to"]), "receipt belongs to a different execution")
        require(string(receipt["host_context_id"], "host context") != string(receipt["worker_context_id"], "worker context"),
                "independence requires distinct context identities")
        if purpose == "audit":
            attested = receipt["audit"]
            payload = self.value["payload"]
            result_fields = ("result", "method_review", "calculation_review", "findings", "conditions")
            shape(attested, "subject_refs proof_refs source_refs check_ids " + " ".join(result_fields), "host audit result")
            checked = texts(attested["check_ids"], "host audit check_ids")
            require(all(attested[field] == payload[field] for field in result_fields) and
                    sorted(checked) == sorted(payload["check_ids"]) and
                    self.sources(attested["source_refs"]) == self.evidence and
                    self.refs(attested["subject_refs"], "host audit subjects", {"semantic"}, True) == self.subjects and
                    self.refs(attested["proof_refs"], "host audit proofs", {"semantic:obligation"}, True) == self.proofs,
                    "audit subjects, outcome or evidence differ from host receipt")
        controls = receipt["controls"]
        shape(controls, "conversation peer memory write tools_sources", "recorded isolation controls")
        for field, control in controls.items():
            shape(control, "status mechanism evidence_ref", "isolation " + field)
            choice(control["status"], ("verified", "instruction_only", "unavailable"), field + " status")
            string(control["mechanism"], "recorded mechanism for " + field)
            if strict:
                require(control["status"] == "verified", "unverified isolation control: " + field)
            if control["status"] == "verified" or control["evidence_ref"] is not None:
                evidence = control["evidence_ref"]
                shape(evidence, "id revision locator", "isolating mechanism evidence")
                string(evidence["locator"], "host trace locator")
                trace = self.ref({k: evidence[k] for k in ("id", "revision")}, "host trace", {"source", "artifact"})
                require(trace != exact(ref), "isolation receipt cannot attest to itself")
                entry = self.snapshot.validator.objects[trace][0]
                path = self.snapshot.validator.file_ref(entry["ref"], "host trace", owned=False)
                data = self.snapshot.validator.observed.get(path)
                require(data and entry.get("content_hash") == sha(data), "isolation control requires pinned local evidence bytes")

    def validate(self, *, registration=True):
        v = self.value
        if registration:
            require(v["baseline"] == baseline(self.snapshot), "stale or invalid baseline; inspect current Run and reconcile")
        self.subjects = self.refs(v["subject_refs"], "subject_refs", {"semantic"}, True)
        self.proofs = self.refs(v["proof_refs"], "proof_refs", {"semantic:obligation"}, True)
        for identity in self.proofs:
            node = self.snapshot.validator.objects[identity][0]
            subjects = node.get("record", {}).get("inquiry", {}).get("subject_refs", [])
            require(not subjects or self.subjects.intersection(map(exact_subject, subjects)), "obligation belongs to another subject")
        self.evidence = self.sources(v["source_refs"])
        self.check_parent()
        payload = v["payload"]
        expected = example(self.kind)["payload"]
        shape(payload, " ".join(expected), "payload")
        getattr(self, "validate_" + self.kind)(payload)
        if registration:
            outward = self.outward_questions()
            self.snapshot.validator.stable()
            return outward
        return {}

    def outward_questions(self):
        if self.kind == "challenge":
            return {"questions": [public_question(self.value["payload"]["question"])]}
        if self.kind == "review":
            questions = array(self.value["payload"]["new_questions"], "new_questions")
            return {"questions": [public_question(question) for question in questions]}
        return {}

    def validate_challenge(self, p):
        for f in ("decision_impact", "success_condition"):
            string(p[f], f)
        for f in ("acceptable_evidence", "disconfirming_evidence", "resolved_parts"):
            texts(p[f], f)
        if self.value["reply_to"] is not None or p["reopen_reason"] is not None:
            string(p["reopen_reason"], "reopen_reason")

    def validate_work_order(self, p):
        string(p["objective"], "objective")
        texts(p["domain"], "domain", True)
        method = p["method_selection"]
        shape(method, "selected why_fit prerequisites_missing", "method_selection")
        texts(method["selected"], "selected", True)
        string(method["why_fit"], "why_fit")
        texts(method["prerequisites_missing"], "prerequisites_missing")
        shape(p["context_manifest"], "excluded", "context_manifest")
        texts(p["context_manifest"]["excluded"], "excluded")
        permissions = p["permissions"]
        shape(permissions, "allowed_tools write_scope", "permissions")
        texts(permissions["allowed_tools"], "allowed_tools")
        require(permissions["write_scope"] == "worker_artifact_only", "worker output must be confined to an artifact")
        shape(p["budget"], "max_turns max_tool_calls", "budget")
        for n in p["budget"].values():
            require(n is None or type(n) is int and n >= 0, "budget must be a nonnegative integer or null")
        texts(p["output_contract"], "output_contract", True)
        iso = p["isolation"]
        shape(iso, "status receipt_ref", "isolation")
        choice(iso["status"], ("verified", "instruction_only", "unavailable"), "isolation.status")
        if iso["status"] == "verified" or iso["receipt_ref"] is not None:
            self.receipt(iso["receipt_ref"], "specialist", strict=iso["status"] == "verified")

    def by_obligation(self, rows, fields):
        array(rows, "obligation rows", True)
        seen = set()
        for row in rows:
            shape(row, fields, "obligation row")
            obligation = exact(row["obligation_ref"])
            require(obligation in self.proofs and obligation not in seen, "unrequested or duplicate obligation")
            seen.add(obligation)
        require(seen == self.proofs, "missing disposition for a requested obligation")
        return rows

    def validate_answer(self, p):
        for row in self.by_obligation(p["answers"], "obligation_ref status information_identity conclusion evidence_refs rationale_summary"):
            choice(row["status"], ANSWER_STATES, "answer status")
            choice(row["information_identity"], ("fact", "estimate", "inference", "assumption", "preference",
                                                "decision", "testimony", "recommendation", "unknown"), "information_identity")
            for f in ("conclusion", "rationale_summary"):
                string(row[f], f)
            cited = self.sources(row["evidence_refs"])
            require(cited <= self.evidence, "answer evidence locator outside source_refs")
            if row["status"] == "answered" and row["information_identity"] in ("fact", "estimate"):
                require(cited, "a factual or quantitative answer requires a located source")
        method = p["method_execution"]
        shape(method, "selected input_refs summary prerequisites_met prerequisites_missing limitations", "method_execution")
        string(method["selected"], "selected method")
        string(method["summary"], "executed method summary")
        require(self.sources(method["input_refs"]) <= self.evidence, "method inputs outside source_refs")
        for f in ("prerequisites_met", "prerequisites_missing", "limitations"):
            texts(method[f], f)
        require(self.sources(p["disconfirming_refs"]) <= self.evidence, "counterevidence outside source_refs")
        for f in ("assumptions", "counterarguments", "calculations", "unknowns", "limitations", "actual_inquiry", "user_questions"):
            texts(p[f], f)

    def validate_review(self, p):
        for row in self.by_obligation(p["dispositions"], "obligation_ref status reason"):
            choice(row["status"], DISPOSITIONS, "disposition")
            string(row["reason"], "review reason")
        texts(p["overclaims"], "overclaims")
        choice(p["next_action"], ACTIONS, "next_action")

    def validate_audit(self, p):
        result = p["result"]
        choice(result, AUDITS, "audit result")
        for f in ("method_review", "calculation_review", "findings", "conditions"):
            texts(p[f], f)
        checks = texts(p["check_ids"], "check_ids")
        require(len(checks) == len(set(checks)), "duplicate audit check")
        if result == "not_run":
            require(p["independence_receipt_ref"] is None and not checks, "not_run cannot claim an execution receipt or checks")
            return
        self.receipt(p["independence_receipt_ref"], "audit", strict=result in ("pass", "pass_with_conditions"))
        relevant = {i: c for i, c in self.snapshot.validator.checks.items()
                    if exact_subject(c["target"]) in self.subjects and c.get("scope") == self.value["scope"]}
        require(set(checks) <= relevant.keys(), "audit check has different target version or scope")
        if result in ("pass", "pass_with_conditions"):
            require(self.evidence and p["method_review"], "audit pass requires original evidence and method review")
            require({exact_subject(relevant[i]["target"]) for i in checks} == self.subjects and
                    all(c["status"] == "pass" for c in relevant.values()), "audit needs passing scoped checks on every exact subject")
        if result == "pass_with_conditions":
            texts(p["conditions"], "audit conditions", True)


def exact_subject(ref):
    return exact({"id": ref["id"], "revision": ref["revision"]})


def registered(message, target, raw):
    snapshot = message.snapshot
    identity = exact(target)
    if message.id in snapshot.validator.kinds:
        existing = snapshot.validator.objects.get(identity)
        require(existing and existing[0].get("version_note") == MARK and existing[0].get("content_hash") == sha(raw),
                "message_id collision with different content or object")
        message.artifact_bytes(target, "replay")
        snapshot.validator.stable()
        try:
            outward = message.outward_questions()
        except ValueError:
            outward = {"questions": [], "question_status": "author_question_needed"}
        return {"valid": True, "state": "already_registered", "artifact_ref": target,
                "scope": "historical_registration_only", **outward}
    return None


def process(directory, path, record):
    path = local_input(path)
    raw = path.read_bytes()
    value = read_json(raw)
    message = Message(Snapshot(directory), value)
    target = {"id": message.id, "revision": 1}
    replay = registered(message, target, raw)
    if replay is not None:
        return replay
    outward = message.validate()
    if not record:
        return {"valid": True, "state": "checked", "artifact_ref": target, **outward}

    def unchanged(view):
        current = Snapshot(directory)
        require(current.run["run_id"] == message.value["run_id"] and baseline(current) == message.value["baseline"],
                "Run or inputs changed; inspect and reconcile")
        require(view.validator.capture(local_input(path)) == raw, "input message changed; inspect and retry")

    try:
        mutate(directory, message.value["baseline"]["run_record_sha256"], "register", identity=message.id, revision=1,
               kind="artifact", file=path, uses=sorted(message.uses), reason=MARK, precondition=unchanged)
    except (ValueError, OSError):
        replay = registered(Message(Snapshot(directory), value), target, raw)
        if replay is not None:
            return replay
        raise
    return {"valid": True, "state": "registered", "artifact_ref": target, **outward}


def recorded_message(snapshot, identity):
    entry, _ = snapshot.validator.objects.get(identity, ({}, None))
    require(snapshot.validator.kinds.get(identity[0]) == "artifact" and entry.get("version_note") == MARK,
            "expected an exact registered handoff artifact")
    raw = snapshot.validator.observed.get(owned_locator(snapshot.directory, entry["ref"]))
    require(raw and entry.get("content_hash") == sha(raw), "handoff has no pinned local message")
    message = Message(snapshot, read_json(raw))
    require(identity == (message.id, 1), "handoff bytes belong to a different message")
    return message


def judgment_record(snapshot, identity):
    node = snapshot.validator.objects[identity][0]
    record = node.get("record", {})
    return {"ref": ref(identity), **{k: node[k] for k in ("kind", "text", "text_ref", "status") if k in node},
            **{k: record[k] for k in ("outcome", "revision_reason", "scope", "counter_refs") if k in record}}


def semantic_followups(message):
    """Find exact same-subject revisions reached through declared semantic uses only."""
    validator = message.snapshot.validator
    original = message.subjects | message.proofs
    start = (message.id, 1)
    parent = {start: None}
    pending = deque([start])
    while pending:
        item = pending.popleft()
        for consumer in sorted(validator.dependencies.get(item, ())):
            if consumer in parent or not validator.kinds[consumer[0]].startswith("semantic:"):
                continue
            parent[consumer] = item
            pending.append(consumer)
            earlier = [k for k in sorted(original) if k[0] == consumer[0] and k[1] < consumer[1]]
            if not earlier:
                continue
            path = [consumer]
            while path[-1] != start:
                path.append(parent[path[-1]])
            yield consumer, {"earlier_subject_refs": [ref(k) for k in earlier], "uses_path": [ref(k) for k in path]}


def trace_report_pages(snapshot, entry, build_dir, original, followups, answer, answers, reviews):
    from presentation_page_trace import trace_page_sources

    path = owned_locator(snapshot.directory, entry["ref"])
    raw = snapshot.validator.observed.get(path)
    require(raw and entry.get("content_hash") == sha(raw), "report has no pinned local artifact bytes")
    # The same source file can supply several distinct observations. Keep the
    # handoff's locators so an exact file version never implies the same passage.
    evidence = []
    for item in [answer, *reviews]:
        message_ref = ref((item.id, 1))
        evidence.append({"role": item.kind, "target_ref": message_ref})
        # The envelope lists sources for the whole message. Even when the
        # selected review covers fewer obligations, preserve that scope.
        evidence.extend({"role": item.kind + "_source", "message_ref": message_ref, "target_ref": use}
                        for use in item.value["source_refs"])
    for row in answers:
        evidence.extend({"role": "answer_evidence", "obligation_ref": row["obligation_ref"], "target_ref": use}
                        for use in row["evidence_refs"])
    payload = answer.value["payload"]
    for role, uses in (("method_input", payload["method_execution"]["input_refs"]),
                       ("counterevidence", payload["disconfirming_refs"])):
        evidence.extend({"role": role, "target_ref": use} for use in uses)
    refs = {exact_subject(row["target_ref"]) for row in evidence}
    try:
        observed = trace_page_sources(path, build_dir, snapshot.directory, [ref(k) for k in sorted(original)],
                                      [ref(k) for k in sorted(followups)], evidence_refs=[ref(k) for k in sorted(refs)])
    except (KeyError, TypeError, IndexError) as exc:
        raise ValueError(f"invalid presentation build evidence: {exc}") from exc
    require(observed["artifact_sha256"] == entry["content_hash"], "build differs from the registered report bytes")
    locations = {}
    for index, row in enumerate(evidence):
        target = row["target_ref"]
        if "locator" in target:
            locations.setdefault(exact_subject(target), []).append((index, target["locator"]))
    for use in observed["usages"]:
        candidates = locations.get(exact_subject(use["target_ref"]), [])
        if candidates:
            matches = [index for index, locator in candidates if locator == use.get("locator")]
            status = "same_locator_text" if matches else "different_locator_text"
            use["handoff_location"] = {"status": status if "locator" in use else "page_locator_unreported",
                                       "matching_evidence_indices": matches}
    return {**observed, "handoff_evidence": evidence}


def trace(directory, selected_message, selected_report, build_dir=None):
    require(build_dir is None or selected_report is not None, "--build-dir requires an exact --report ID@REV")
    snapshot = Snapshot(directory)
    validator = snapshot.validator
    message = recorded_message(snapshot, selected_message)
    require(message.kind in ("answer", "review"), "expected registered answer or review")
    # Its baseline belonged to the moment of registration.
    message.validate(registration=False)
    messages = [message]
    if message.kind == "answer":
        # Only registered reviews replying to this answer can carry its disposition.
        for consumer in sorted(validator.dependencies.get(selected_message, ())):
            entry = validator.objects[consumer][0]
            if validator.kinds[consumer[0]] == "artifact" and entry.get("version_note") == MARK:
                review = recorded_message(snapshot, consumer)
                if review.kind == "review" and exact(review.value["reply_to"]) == selected_message:
                    review.validate(registration=False)
                    messages.append(review)
    answer = message
    if message.kind == "review":
        answer = recorded_message(snapshot, exact(message.value["reply_to"]))
        answer.validate(registration=False)
    answer_payload = answer.value["payload"]
    result = {"run_id": snapshot.run["run_id"], "baseline": baseline(snapshot),
              "selected_message": ref(selected_message), "original_subject_refs": message.value["subject_refs"],
              "original_proof_refs": message.value["proof_refs"], "scope": message.value["scope"],
              "original_records": [judgment_record(snapshot, key) for key in sorted(message.subjects | message.proofs)],
              "answer_ref": ref((answer.id, 1)),
              "answers": [row for row in answer_payload["answers"] if exact(row["obligation_ref"]) in message.proofs],
              "answer_context": {k: v for k, v in answer_payload.items() if k not in ("answers", "disconfirming_refs")},
              "answer_disconfirming_refs": answer_payload["disconfirming_refs"],
              "reviews": [], "report": None}
    followups = {}
    for item in messages:
        if item.kind == "review":
            result["reviews"].append({"ref": ref((item.id, 1)), **item.value["payload"]})
        for identity, adoption in semantic_followups(item):
            if identity not in followups:
                followups[identity] = {**judgment_record(snapshot, identity), "adoptions": []}
            followups[identity]["adoptions"].append(adoption)
    result["followups"] = list(followups.values())
    if selected_report is not None:
        entry, _ = validator.objects.get(selected_report, ({}, None))
        require(validator.kinds.get(selected_report[0]) == "artifact" and entry and entry.get("version_note") != MARK,
                "expected an exact report artifact distinct from a handoff message")
        original = message.subjects | message.proofs
        ids = {key[0] for key in original}
        matches = []
        for use in entry.get("uses", []):
            version = exact_subject(use)
            if version[0] in ids:
                match = "other_revision"
                if version in followups:
                    match = "traced_revision"
                elif version in original:
                    match = "original"
                matches.append({"target": use, "relation": match})
        result["report"] = {"ref": ref(selected_report), "artifact_locator": entry["ref"],
                            "direct_subject_uses": matches}
        if build_dir is not None:
            result["report"]["page_trace"] = trace_report_pages(
                snapshot, entry, build_dir, original, followups, answer, result["answers"],
                [item for item in messages if item.kind == "review"])
            result["report"]["content_hash"] = entry["content_hash"]
            result["report"]["registered_origin"] = entry.get("origin")
    result["coverage"] = "registered replies, explicit semantic uses and direct report dependencies; wording and business outcomes unassessed"
    if build_dir is not None:
        result["coverage"] = ("registered replies, explicit semantic uses, direct report dependencies and "
                              "message bindings observed in the selected build; unbound wording, interpretation "
                              "and business outcomes unassessed")
    validator.stable()
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    contract = commands.add_parser("contract")
    contract.add_argument("type", nargs="?", choices=TYPES)
    trace_cmd = commands.add_parser("trace", help="follow a registered reply through declared revisions and report uses")
    trace_cmd.add_argument("run", type=Path)
    trace_cmd.add_argument("--message", type=parse_changed, required=True, metavar="ID@REV")
    trace_cmd.add_argument("--report", type=parse_changed, metavar="ID@REV")
    trace_cmd.add_argument("--build-dir", type=Path, help="verify page bindings against the selected registered PPTX")
    for name in ("baseline", "check", "record"):
        sub = commands.add_parser(name)
        sub.add_argument("run", type=Path)
        if name != "baseline":
            sub.add_argument("--input", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "contract":
            result = example(args.type) if args.type else {"protocol": PROTOCOL, "types": TYPES}
        elif args.command == "trace":
            result = trace(args.run, args.message, args.report, args.build_dir)
        elif args.command == "baseline":
            snapshot = Snapshot(args.run)
            result = {"run_id": snapshot.run["run_id"], "baseline": baseline(snapshot)}
        else:
            result = process(args.run, args.input, args.command == "record")
    except (OSError, ValueError) as error:
        sys.stderr.buffer.write((json.dumps({"valid": False, "error": str(error)}, ensure_ascii=False) + "\n").encode())
        return 1
    sys.stdout.buffer.write((json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
