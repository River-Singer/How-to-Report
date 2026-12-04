"""Synthetic structure/projection tests, not model or business case evaluation."""
from copy import deepcopy
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import patch

import test_discovery_state as state_tests


def ref(identity, revision=1):
    return {"id": identity, "revision": revision}


class DiscoveryGraphTests(unittest.TestCase):
    setUp = state_tests.DiscoveryStateTests.setUp
    inspect = state_tests.DiscoveryStateTests.inspect
    commit = state_tests.DiscoveryStateTests.commit
    read = state_tests.DiscoveryStateTests.read
    bytes = state_tests.DiscoveryStateTests.bytes

    def proposal(self):
        nodes = [
            {**ref("a"), "kind": "finding", "text": "Synthetic observation A", "status": "proposed"},
            {**ref("b"), "kind": "hypothesis", "text": "Synthetic unknown B", "status": "needs_evidence"},
            {**ref("objection"), "kind": "finding", "text": "Synthetic counterevidence", "status": "disputed"},
            {**ref("arg"), "kind": "argument", "text": "Synthetic declared argument",
             "uses": [ref("a"), ref("b"), ref("objection")],
             "record": {"version": "0.1", "premises": {"mode": "all", "refs": [ref("a"), ref("b")]},
                        "conclusion_ref": ref("c"), "warrant": "A and B are jointly proposed grounds, not certified",
                        "condition_refs": [ref("b")], "counter_refs": [ref("objection")],
                        "method": "compare declared conditions", "reason": "Investigate the unresolved connection"}},
            {**ref("c"), "kind": "claim", "text": "Synthetic conditional conclusion", "uses": [ref("arg")]},
            {**ref("next"), "kind": "obligation", "text": "Synthetic inquiry for B", "uses": [ref("b")]}]
        return {"owned_ids": ["bd-context", *(n["id"] for n in nodes)], "sources": [], "nodes": nodes,
                "bd": {"context_ref": ref("bd-context"), "focus_refs": [ref("c")], "next_refs": [ref("next")],
                       "change": {"reason": "Synthetic joint premise fixture", "changed_refs": [ref(n["id"]) for n in nodes]}}}

    def semantic(self):
        return json.loads((self.run / self.read()["semantic_ref"]).read_text(encoding="utf-8"))

    def route_proposal(self):
        proposal = self.proposal()
        steps = [
            {**ref("route-start"), "kind": "analysis_step", "text": "客户在哪个交接环节等待？",
             "links": [{"type": "先形成", "target": ref("route-measure")},
                       {"type": "并行调查", "target": ref("route-options")}]},
            {**ref("route-measure"), "kind": "analysis_step", "text": "交接返工实际占用多少工时？", "status": "needs_evidence",
             "uses": [ref("a"), ref("b"), ref("objection")],
             "record": {"version": "0.1", "method": "按本次问题选择测量方法", "scope": "合成测试的活动范围",
                        "input_refs": [ref("a")], "condition_refs": [ref("b")], "counter_refs": [ref("objection")],
                        "outcome": "条件尚未厘清，暂不推定节约成立"},
             "links": [{"type": "共同输入", "target": ref("route-join")}]},
            {**ref("route-options"), "kind": "analysis_step", "text": "已有权限支持哪种纠正路径？", "uses": [ref("b")],
             "links": [{"type": "共同输入", "target": ref("route-join")}]},
            {**ref("route-join"), "kind": "analysis_step", "text": "哪项改动足以减少客户等待？", "uses": [ref("c")]}]
        proposal["nodes"] += steps
        proposal["owned_ids"] += [n["id"] for n in steps]
        proposal["bd"]["focus_refs"] = [ref("route-start")]
        proposal["bd"]["change"]["changed_refs"] += [ref(n["id"]) for n in steps]
        return proposal

    def graph(self):
        functions = self.helper.render_outputs.__globals__
        snapshot = self.helper.Snapshot(self.run)
        objects = {identity: value[0] for identity, value in snapshot.validator.objects.items()}
        return functions, functions["project"](self.read(), self.semantic(), objects)

    def test_real_outputs_joint_premises_conditions_objection_and_identity(self):
        result = self.commit()
        self.assertEqual(set(result["views"]), {"discovery.md", "discovery.mmd", "discovery.svg", "discovery.html"})
        mmd = (self.run / "discovery.mmd").read_text(encoding="utf-8")
        self.assertIn("问题图待补写", mmd)
        self.assertEqual(result["question_output"]["status"], "needs_questions")
        self.assertNotIn("Synthetic observation", mmd)
        ledger = (self.run / "discovery-ledger.md").read_text(encoding="utf-8")
        for text in ("AND", "共同前提", "objection@1", "成立条件", "反证/异议", "待证据", "版本输入"):
            self.assertIn(text, ledger)
        self.assertIn('-.->', ledger)
        ET.fromstring((self.run / "discovery.svg").read_text(encoding="utf-8"))
        html = (self.run / "discovery-ledger.html").read_text(encoding="utf-8")
        self.assertIn("warrant", html)
        self.assertIn("semantic_sha256", html)
        self.assertNotIn('<script', html)
        self.assertTrue(self.helper.history(self.helper.Snapshot(self.run))["complete"])
        first = self.bytes()
        self.helper.write_view(self.run)
        self.assertEqual(first, self.bytes())

    def test_default_route_branches_join_and_ledger_remain_distinct(self):
        proposal = self.route_proposal()
        proposal["sources"] = [{**ref("source-only"), "file": str(self.source)}]
        proposal["nodes"][0]["uses"] = [ref("source-only")]
        self.commit(proposal)
        functions, graph = self.graph()
        route = functions["route_projection"](graph)
        self.assertEqual(set(route["objects"]), {(n, 1) for n in ("route-start", "route-measure", "route-options", "route-join")})
        self.assertEqual(len(route["edges"]), 4)
        _, levels, _, _, _ = functions["layout"](route, 110)
        self.assertLess(levels[("route-start", 1)], levels[("route-measure", 1)])
        self.assertEqual(levels[("route-measure", 1)], levels[("route-options", 1)])
        self.assertLess(levels[("route-options", 1)], levels[("route-join", 1)])
        mmd = (self.run / "discovery.mmd").read_text(encoding="utf-8")
        self.assertIn("交接返工实际占用多少工时？", mmd)
        self.assertNotIn("待证据", mmd)
        for text in ("source-only", "Synthetic observation A", "版本输入", "arg@1", "-.->"):
            self.assertNotIn(text, mmd)
        drawing = ET.fromstring((self.run / "discovery.svg").read_text(encoding="utf-8"))
        self.assertEqual(len(drawing.findall('.//{http://www.w3.org/2000/svg}g/{http://www.w3.org/2000/svg}g')), 4)
        route_labels = " ".join(element.text or "" for element in drawing.findall('.//{http://www.w3.org/2000/svg}text'))
        self.assertNotIn("待证据", route_labels)
        self.assertNotIn("route-measure", route_labels)
        html = (self.run / "discovery-ledger.html").read_text(encoding="utf-8")
        for text in ("source-only", "Synthetic observation A", "成立条件", "反证与异议", "合成测试的活动范围", "条件尚未厘清", "版本输入"):
            self.assertIn(text, html)
        self.assertIn('<details><summary>完整关系与版本依赖图</summary>', html)
        self.assertNotIn('<details open', html)
        for filename in ("discovery.html", "discovery.md", "discovery.svg", "discovery.mmd"):
            delivered = (self.run / filename).read_text(encoding="utf-8")
            for detail in ("Synthetic observation A", "合成测试的活动范围", "条件尚未厘清", "精确对象与依据"):
                self.assertNotIn(detail, delivered)
        public_html = (self.run / "discovery.html").read_text(encoding="utf-8")
        self.assertIn('id="native-size"', public_html)
        self.assertIn('.scale-switch:checked~.graph svg{max-width:none}', public_html)

    def test_route_return_and_exact_old_revisions_are_preserved_without_task_dag(self):
        proposal = self.route_proposal()
        proposal["nodes"][-1]["links"] = [{"type": "认识不足时返回调查", "target": ref("route-measure")}]
        self.commit(proposal)
        functions, graph = self.graph()
        route = functions["route_projection"](graph)
        _, levels, _, _, _ = functions["layout"](route, 110)
        self.assertEqual(levels[("route-measure", 1)], levels[("route-join", 1)])
        self.assertIn((("route-join", 1), ("route-measure", 1), "认识不足时返回调查", "semantic"), route["edges"])
        second = {"owned_ids": proposal["owned_ids"], "sources": [],
                  "nodes": [{**ref("route-measure", 2), "kind": "analysis_step", "text": "尚未选入当前路线的新解释应如何核实？"}],
                  "bd": {**proposal["bd"], "change": {"reason": "Keep the old explicit route selection", "changed_refs": [ref("route-measure", 2)]}}}
        self.commit(second)
        mmd = (self.run / "discovery.mmd").read_text(encoding="utf-8")
        self.assertIn("route-measure@1", mmd)
        self.assertNotIn("route-measure@2", mmd)
        self.assertNotIn("尚未选入", mmd)

    def test_asset_metadata_is_not_read_as_semantic_or_task_contract(self):
        proposal = self.route_proposal()
        proposal["sources"] = [{**ref("source-only"), "file": str(self.source)}]
        proposal["nodes"][0]["uses"] = [ref("source-only")]
        self.commit(proposal)
        run = self.read()
        run["sources"][0].update(kind="analysis_step", links=None, record=[], text={}, objective=False,
                                 status=["metadata"], input_refs=None, text_ref=False)
        run["artifacts"].append({**ref("artifact-meta"), "ref": run["sources"][0]["ref"],
                                 "links": "metadata", "record": None, "kind": [], "uses": [ref("source-only")]})
        semantic = self.semantic()
        semantic["nodes"][1]["uses"].append(ref("artifact-meta"))
        (self.run / run["semantic_ref"]).write_text(json.dumps(semantic), encoding="utf-8")
        (self.run / "run.json").write_text(json.dumps(run), encoding="utf-8")
        self.helper.write_view(self.run)
        functions, graph = self.graph()
        route = functions["route_projection"](graph)
        self.assertNotIn(("source-only", 1), route["objects"])
        self.assertNotIn(("artifact-meta", 1), route["objects"])
        self.assertIn(("artifact-meta", 1), graph["objects"])
        ET.fromstring((self.run / "discovery.svg").read_text(encoding="utf-8"))
        for field in ("sources", "artifacts"):
            with self.subTest(field=field):
                malformed = deepcopy(run)
                malformed[field][0]["uses"] = [False]
                (self.run / "run.json").write_text(json.dumps(malformed), encoding="utf-8")
                before = self.bytes()
                with self.assertRaisesRegex(ValueError, "invalid Run:.*uses"):
                    self.helper.write_view(self.run)
                self.assertEqual(before, self.bytes())
        (self.run / "run.json").write_text(json.dumps(run), encoding="utf-8")

    def test_historical_steps_used_as_revision_grounds_do_not_join_the_route(self):
        proposal = self.route_proposal()
        self.commit(proposal)
        second = {"owned_ids": proposal["owned_ids"], "sources": [],
                  "nodes": [{**ref("route-start", 2), "kind": "analysis_step", "text": "客户在哪个交接环节等待？",
                             "uses": [ref("route-start")],
                             "record": {"version": "0.1", "input_refs": [ref("route-start")],
                                        "revision_reason": "旧路线仅作为修订依据，不再开展旧分支"},
                             "links": [{"type": "先形成", "target": ref("route-measure")}]}],
                  "bd": {**proposal["bd"], "focus_refs": [ref("route-start", 2)],
                         "change": {"reason": "Explicit new route", "changed_refs": [ref("route-start", 2)]}}}
        self.commit(second)
        functions, graph = self.graph()
        self.assertIn(("route-start", 1), graph["objects"])
        self.assertIn(("route-options", 1), graph["objects"])
        route = functions["route_projection"](graph)
        self.assertIn(("route-start", 2), route["objects"])
        self.assertNotIn(("route-start", 1), route["objects"])
        self.assertNotIn(("route-options", 1), route["objects"])
        mmd = (self.run / "discovery.mmd").read_text(encoding="utf-8")
        self.assertIn("route-start@2", mmd)
        self.assertNotIn("route-start@1", mmd)
        # A context link is also an explicit route entrance; no latest selection.
        context = {**ref("bd-context", 2), "kind": "context", "text": "Synthetic context route selection",
                   "links": [{"type": "本次分析路线", "target": ref("route-start")}]}
        third = {"owned_ids": proposal["owned_ids"], "sources": [], "nodes": [context],
                 "bd": {**proposal["bd"], "context_ref": ref("bd-context", 2), "focus_refs": [ref("c")],
                        "change": {"reason": "Explicitly revisit the old route", "changed_refs": [ref("bd-context", 2)]}}}
        self.commit(third)
        functions, graph = self.graph()
        route = functions["route_projection"](graph)
        self.assertIn(("route-start", 1), route["objects"])
        self.assertNotIn(("route-start", 2), route["objects"])

    def test_selected_legacy_statement_requires_revision_without_partial_route(self):
        proposal = self.route_proposal()
        self.commit(proposal)
        # Historical Run 0.1/record 0.1 remains structurally valid.
        raw = self.semantic()
        next(n for n in raw["nodes"] if n["id"] == "route-options")["text"] = "比较可用方案"
        (self.run / self.read()["semantic_ref"]).write_text(json.dumps(raw), encoding="utf-8")
        state = self.helper.write_view(self.run)
        self.assertEqual(state["question_output"], {"status": "needs_questions", "missing": [ref("route-options")], "count": 0})
        for path in state["views"].values():
            output = Path(path).read_text(encoding="utf-8")
            self.assertNotIn("比较可用方案", output)
            self.assertNotIn("交接返工", output)
        self.assertIn("比较可用方案", Path(state["working_papers"]["discovery-ledger.md"]).read_text(encoding="utf-8"))
        self.assertEqual(state["mandate_review"], {"context_ref": ref("bd-context"), "questions": []})

    def test_same_questions_can_be_reviewed_against_different_mandates(self):
        proposal = self.route_proposal()
        steps = {node["id"]: node for node in proposal["nodes"]}
        steps["route-start"]["uses"] = [ref("bd-context")]
        self.commit(proposal)
        original = self.helper.write_view(self.run)
        def inputs(state, question_id):
            return next(row["context_inputs"] for row in state["mandate_review"]["questions"]
                        if row["question_ref"] == ref(question_id))

        self.assertEqual(inputs(original, "route-start"), [{"ref": ref("bd-context"), "relation": "current"}])
        new_ref = ref("bd-context", 2)
        new_text = "新委托 <scope> & 原始要求"
        other = ref("other-context")
        changes = [{**new_ref, "kind": "context", "text": new_text,
                    "uses": [{**ref("request"), "locator": "委托人原话"}]},
                   {**other, "kind": "context", "text": "另一次讨论"},
                   {**ref("mixed"), "kind": "analysis_step", "text": "哪些工作仍与本次委托有关？",
                    "uses": [ref("bd-context"), new_ref, other]}]
        update = {"owned_ids": proposal["owned_ids"] + [other["id"], "mixed"],
                  "sources": [{**ref("request"), "file": str(self.source)}], "nodes": changes,
                  "bd": {**proposal["bd"], "context_ref": new_ref, "focus_refs": [ref("route-start"), ref("mixed")],
                         "change": {"reason": "新委托保留原来的前提供比较",
                                    "changed_refs": [ref(n["id"], n["revision"]) for n in changes]}}}
        self.commit(update)
        command = [sys.executable, "-X", "utf8", "-I", str(self.package / "scripts/discovery_state.py"), "view", str(self.run)]
        result = subprocess.run(command, check=True, capture_output=True, encoding="utf-8")
        current = json.loads(result.stdout)
        self.assertEqual(current["mandate_review"]["context_ref"], new_ref)
        self.assertEqual(current["question_output"]["status"], "ready")
        earlier = {"ref": ref("bd-context"), "relation": "earlier_revision"}
        self.assertEqual(inputs(current, "route-start"), [earlier])
        self.assertEqual(inputs(current, "route-measure"), [])
        self.assertEqual(inputs(current, "mixed"), [earlier, {"ref": new_ref, "relation": "current"},
                                                  {"ref": other, "relation": "other_context"}])
        for path in current["working_papers"].values():
            paper = Path(path).read_text(encoding="utf-8")
            section = paper.split("<h2>委托与公开问题对照</h2>")[1].split("</section>")[0]
            anchors = re.findall(r'href="#(record-\d+)"', section)
            self.assertTrue(anchors)
            for anchor in anchors:
                self.assertIn(f'id="{anchor}"', paper)
            for text in ("新委托 &lt;scope&gt; &amp; 原始要求", "客户在哪个交接环节等待？", "route-start@1",
                         "同一委托的较早版本", "未直接记录", "其他委托标识", "bd-context@2",
                         "request@1", self.read()["sources"][0]["ref"], "委托人原话"):
                self.assertIn(text, section)
        for path in current["views"].values():
            self.assertNotIn("新委托", Path(path).read_text(encoding="utf-8"))

        update["nodes"] = []
        update["sources"] = []
        update["bd"]["context_ref"] = ref("bd-context")
        update["bd"]["change"] = {"reason": "恢复原委托，保留对照", "changed_refs": []}
        restored = self.commit(update)
        self.assertEqual(inputs(restored, "mixed")[1], {"ref": new_ref, "relation": "later_revision"})

    def test_mandate_locator_and_empty_legacy_frontier(self):
        semantic_file = self.run / self.read()["semantic_ref"]
        raw = self.semantic()
        node = raw["nodes"][0]
        node.pop("text")
        node["text_ref"] = "scope.txt"
        (self.run / "scope.txt").write_text("授权原文不得内联", encoding="utf-8")
        semantic_file.write_text(json.dumps(raw), encoding="utf-8")
        result = self.helper.write_view(self.run)
        self.assertEqual(result["mandate_review"], {"context_ref": ref("bd-context"), "questions": []})
        for path in result["working_papers"].values():
            content = Path(path).read_text(encoding="utf-8")
            self.assertIn("正文定位：scope.txt", content)
            self.assertNotIn("授权原文不得内联", content)
        del raw["bd"]
        semantic_file.write_text(json.dumps(raw), encoding="utf-8")
        result = self.helper.write_view(self.run)
        self.assertEqual(result["mandate_review"], {"context_ref": None, "questions": []})

    def test_route_labels_show_entire_long_question_and_reject_invalid_new_steps(self):
        proposal = self.route_proposal()
        for value in ("判断已完成", "？？？", "审批已通过。为什么？", "Why? Paid", "The rollout was approved. What remains?",
                      "Costs fell 15%. Who signed?", "ROI 已核实.What changed?", "Approved.谁复核？", "第一行\n哪一件？"):
            proposal["nodes"][-1]["text"] = value
            before = self.bytes()
            with self.assertRaisesRegex(ValueError, "analysis_step.*question"):
                self.commit(proposal)
            self.assertEqual(before, self.bytes())
        check = self.helper.public_question
        for q in ("Who paid Dr. Lee?", "Which risk, e.g. FX, matters?", "Does 1.2 exceed the limit?",
                  "试点的 U.S.订单如何归集？", "经办人Dr. Lee 采用的 3.5% 口径是什么？",
                  "“已完成。”指哪道工序？", "¿Quién aprobó el gasto?"):
            self.assertEqual(check(q), q)
        long_question = "同一批" + "比对期间费率及付款条件差异后，" * 12 + "谁承担当期调整？"
        proposal["nodes"][-1]["text"] = long_question
        state = self.commit(proposal)
        self.assertEqual(state["question_output"]["count"], 4)
        self.assertIn(long_question, (self.run / "discovery.mmd").read_text(encoding="utf-8"))
        svg = ET.parse(self.run / "discovery.svg")
        texts = ["".join(t.text for t in group.findall("{*}text")) for group in svg.findall(".//{*}g[@id]")]
        self.assertIn(long_question, texts)

    def test_record_validation_rejects_malformed_and_missing_dependencies_before_writes(self):
        variants = []
        for bad in (None, [], {"version": "99"}, {"version": "0.1", "scenario": "A"}):
            p = self.proposal(); p["nodes"][3]["record"] = bad; variants.append(p)
        for change in (lambda n: n["record"]["premises"].update(mode="xor"),
                       lambda n: n["record"]["premises"].update(refs=[]),
                       lambda n: n["record"]["premises"].update(refs=[ref("a"), ref("a")]),
                       lambda n: n["record"]["premises"].update(refs=[ref("missing")]),
                       lambda n: n.update(uses=[ref("a")]),
                       lambda n: n["record"].pop("warrant"),
                       lambda n: n.update(uses=None),
                       lambda n: n["record"].update(conclusion_ref=ref("arg"))):
            p = self.proposal(); change(p["nodes"][3]); variants.append(p)
        p = self.proposal(); p["nodes"][4]["uses"] = []; variants.append(p)
        before = self.bytes()
        for proposal in variants:
            with self.subTest(proposal=proposal):
                with self.assertRaises(ValueError): self.commit(proposal)
                self.assertEqual(before, self.bytes())

    def test_argument_revision_preserves_facts_and_old_reference_no_latest(self):
        self.commit()
        previous = self.semantic()
        arg = deepcopy(previous["nodes"][4])
        self.assertEqual(arg["id"], "arg")
        arg.update(revision=2)
        arg["record"]["premises"]["mode"] = "any"
        arg["record"]["conclusion_ref"] = ref("c", 2)
        arg["record"]["revision_reason"] = "Only inference revised; facts unchanged"
        claim = {**ref("c", 2), "kind": "claim", "text": "Revised inference", "uses": [ref("arg", 2)]}
        p = {"owned_ids": previous["bd"]["owned_ids"], "sources": [], "nodes": [arg, claim],
             "bd": {"context_ref": ref("bd-context"), "focus_refs": [ref("c", 2)], "next_refs": [ref("next")],
                    "change": {"reason": "Changed relation not facts", "changed_refs": [ref("arg", 2), ref("c", 2)]}}}
        self.commit(p)
        mmd = (self.run / "discovery-ledger.md").read_text(encoding="utf-8")
        self.assertIn("OR", mmd); self.assertIn("a@1", mmd); self.assertNotIn("arg@1", mmd)
        history = self.helper.history(self.helper.Snapshot(self.run))
        self.assertEqual([e["checkpoint"] for e in history["entries"]], [3, 2, 1])
        impact = self.helper.Snapshot(self.run).validator.run(changed=[("arg", 1)])
        self.assertIn(ref("c"), impact["affected"])
        self.assertNotIn(ref("a"), impact["affected"])
        # A later unused revision must not silently replace an exact frontier input.
        p["nodes"] = [{**ref("a", 2), "kind": "finding", "text": "Unselected newer observation"}]
        p["bd"]["change"]["changed_refs"] = [ref("a", 2)]
        self.commit(p)
        mmd = (self.run / "discovery-ledger.md").read_text(encoding="utf-8")
        self.assertIn("a@1", mmd); self.assertNotIn("a@2", mmd)

    def test_semantic_cycles_and_multiple_arguments_do_not_become_execution_edges(self):
        p = self.route_proposal()
        p["nodes"][0]["links"] = [{"type": "competes_with", "target": ref("b")}]
        p["nodes"][1]["links"] = [{"type": "competes_with", "target": ref("a")}]
        p["nodes"][2]["links"] = [{"type": "causal_hypothesis", "target": ref("c")}]
        self.commit(p)
        result = self.helper.Snapshot(self.run).validator.run(changed=[("objection", 1)])
        self.assertIn(ref("arg"), result["affected"])
        self.assertNotIn(ref("a"), result["affected"])
        self.assertEqual(self.semantic()["nodes"][3]["status"], "disputed")

    def test_untrusted_labels_are_inert_in_all_outputs(self):
        p = self.route_proposal()
        attack = '</text><script>alert(1)</script>" ]\n click n0 "javascript:x" ```\x00'
        p["nodes"][0]["text"] = attack
        p["nodes"][3]["record"]["warrant"] = attack
        p["nodes"][-1]["text"] = 'How is "<script>bad</script>" measured?'
        self.commit(p)
        for filename in ("discovery.svg", "discovery.html", "discovery.md"):
            content = (self.run / filename).read_text(encoding="utf-8")
            self.assertNotIn('<script>', content)
        ET.fromstring((self.run / "discovery.svg").read_text(encoding="utf-8"))
        self.assertNotIn('\n click', (self.run / "discovery.mmd").read_text(encoding="utf-8"))

    def test_text_ref_remains_explicit_and_clickable_without_invented_summary(self):
        text = self.run / 'body with spaces.md'
        text.write_text('Exact synthetic source content', encoding='utf-8')
        p = self.proposal()
        p['nodes'][0].pop('text')
        p['nodes'][0]['text_ref'] = text.name
        self.commit(p)
        html = (self.run / 'discovery-ledger.html').read_text(encoding='utf-8')
        self.assertIn('正文未内联', html)
        self.assertIn('href="body%20with%20spaces.md"', html)
        self.assertNotIn('Exact synthetic source content', html)

    def test_mixed_joint_arguments_and_versioned_relation_are_rendered(self):
        p = self.proposal()
        p["nodes"] += [
            {**ref("other-argument"), "kind": "argument", "text": "Alternative declared support",
             "uses": [ref("a"), ref("c")], "record": {"version": "0.1",
             "premises": {"mode": "any", "refs": [ref("a"), ref("c")]}, "warrant": "Synthetic alternative",
             "conclusion_ref": ref("d")}},
            {**ref("d"), "kind": "claim", "text": "Output of mixed AND/OR", "uses": [ref("other-argument")]},
            {**ref("relation"), "kind": "relation", "text": "Declared process relationship",
             "record": {"version": "0.1", "relation": {"from_ref": ref("a"), "to_ref": ref("b"), "type": "handoff"}}}]
        p["owned_ids"] += ["other-argument", "d", "relation"]
        p["bd"]["focus_refs"] = [ref("d"), ref("relation")]
        p["bd"]["change"]["changed_refs"] = [ref(n["id"]) for n in p["nodes"]]
        self.commit(p)
        text = (self.run / "discovery-ledger.md").read_text(encoding="utf-8")
        for part in ("AND", "OR", "arg@1", "other-argument@1", "relation@1", "handoff"):
            self.assertIn(part, text)

    def test_registered_graph_protects_all_views_before_replacement(self):
        run = self.read()
        run["artifacts"].append({**ref("view"), "ref": "discovery.svg"})
        (self.run / "run.json").write_text(json.dumps(run), encoding="utf-8")
        before = self.bytes()
        with self.assertRaisesRegex(ValueError, "registered"):
            self.helper.write_view(self.run)
        self.assertEqual(before, self.bytes())

    def test_history_ignores_orphans_reports_missing_cycle_and_export_boundary(self):
        self.commit()
        orphan = self.run / "checkpoints/9999"
        orphan.mkdir(); (orphan / "semantic.json").write_text('{}')
        current = self.read()
        previous = self.run / Path(current["semantic_ref"]).parent / "previous-run.json"
        original = previous.read_bytes()
        self.assertEqual(len(self.helper.history(self.helper.Snapshot(self.run))["entries"]), 2)
        previous.write_text(json.dumps(current), encoding="utf-8")
        self.assertIn("cycle", self.helper.history(self.helper.Snapshot(self.run))["boundary"])
        previous.write_bytes(original)
        target = self.root / "export"
        result = self.helper.export(self.run, target)
        self.assertFalse(result["history_included"])
        exported = self.helper.history(self.helper.Snapshot(target))
        self.assertFalse(exported["complete"])
        self.assertIn("missing predecessor", exported["boundary"])
        previous.unlink()
        self.assertFalse(self.helper.history(self.helper.Snapshot(self.run))["complete"])

    def test_history_discloses_malformed_change_and_nonconsecutive_predecessor(self):
        self.commit()
        current = self.read()
        previous = self.run / Path(current["semantic_ref"]).parent / "previous-run.json"
        old_run = json.loads(previous.read_text(encoding="utf-8"))
        old_semantic = self.run / old_run["semantic_ref"]
        original = old_semantic.read_bytes()
        original_semantic = json.loads(original)
        variants = []
        for checkpoint in (0, -1, True, 8):
            value = deepcopy(original_semantic)
            value["bd"]["checkpoint"] = checkpoint
            variants.append(value)
        for change in ({}, {"reason": "", "changed_refs": []}, {"reason": "bad ref", "changed_refs": [False]},
                       {"reason": "bad ref", "changed_refs": [{"id": "context", "revision": 0}]}):
            value = deepcopy(original_semantic)
            value["bd"]["change"] = change
            variants.append(value)
        value = deepcopy(original_semantic)
        del value["bd"]
        variants.append(value)
        for value in variants:
            with self.subTest(value=value):
                old_semantic.write_text(json.dumps(value), encoding="utf-8")
                report = self.helper.history(self.helper.Snapshot(self.run))
                self.assertFalse(report["complete"])
                self.assertIn("unavailable history", report["boundary"])
                self.assertEqual(len(report["entries"]), 1)
        old_semantic.write_bytes(original)
        self.assertTrue(self.helper.history(self.helper.Snapshot(self.run))["complete"])

    def test_encoded_semantic_locator_resolves_for_inspect_view_history_and_export(self):
        from urllib.parse import quote
        run = self.read()
        initial = self.run / run["semantic_ref"]
        copied = self.run / "checkpoints/initial # 50%/semantic.json"
        copied.parent.mkdir()
        copied.write_bytes(initial.read_bytes())
        (copied.parent / "manifest.json").write_bytes((initial.parent / "manifest.json").read_bytes())
        run["semantic_ref"] = quote(copied.relative_to(self.run).as_posix(), safe="/") + "#content"
        (self.run / "run.json").write_text(json.dumps(run), encoding="utf-8")
        self.assertTrue(self.inspect()["valid"])
        self.helper.write_view(self.run)
        self.assertTrue(self.helper.history(self.helper.Snapshot(self.run))["complete"])
        target = self.root / "export-encoded"
        result = self.helper.export(self.run, target)
        self.assertFalse(result["history_included"])
        self.assertTrue(self.helper.Snapshot(target).summary()["valid"])
        self.assertEqual((target / copied.relative_to(self.run)).read_bytes(), copied.read_bytes())

    def test_offline_relocated_cli_with_record(self):
        self.commit()
        result = subprocess.run([sys.executable, '-B', '-I', str(self.package / 'scripts/discovery_state.py'),
                                 'view', str(self.run)], cwd=self.root, capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stderr)
        result = subprocess.run([sys.executable, '-B', '-I', str(self.package / 'scripts/validate_run.py'),
                                 str(self.run)], cwd=self.root, capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
