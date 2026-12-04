"""Phase 1 tests: principal-contradiction frame, fork_gate, stale_mandate and open_fork."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


PROJECT = Path(__file__).resolve().parents[1]
PACKAGE = PROJECT / "business-discovery"


def ref(identity: str, revision: int = 1) -> dict:
    return {"id": identity, "revision": revision}


class DiscoveryFocusGateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="bd-focus-gate-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.installed = self.root / "bd-skill"
        shutil.copytree(PACKAGE, self.installed)
        self.run_dir = self.root / "run-budget"
        self.source = self.root / "ops-brief.md"
        self.source.write_text("新子公司无收款账户，总经理带现金去柜台缴费；同时正在报明年 IT 运维预算。", encoding="utf-8")

    def cli(self, script: str, *args: str, ok: bool = True) -> dict:
        cmd = [sys.executable, "-I", str(self.installed / "scripts" / script), *args]
        proc = subprocess.run(cmd, cwd=self.root, capture_output=True)
        stdout = proc.stdout.decode("utf-8")
        stderr = proc.stderr.decode("utf-8")
        self.assertEqual(proc.returncode == 0, ok, f"stdout={stdout}\nstderr={stderr}")
        return json.loads(stdout) if ok else {"stderr": stderr, "stdout": stdout}

    def init_run(self, context: str = "为新子公司在线充值和本年度 IT 运维预算准备立项判断") -> dict:
        return self.cli("discovery_state.py", "init", str(self.run_dir), "--run-id", "budget-01", "--context", context)

    def commit(self, proposal: dict, ok: bool = True) -> dict:
        inspected = self.cli("discovery_state.py", "inspect", str(self.run_dir))
        pfile = self.root / f"proposal-{inspected['bd']['checkpoint']}.json"
        pfile.write_text(json.dumps(proposal, ensure_ascii=False, indent=2), encoding="utf-8")
        return self.cli(
            "discovery_state.py", "commit", str(self.run_dir),
            "--proposal", str(pfile),
            "--expect-run-sha256", inspected["run_record_sha256"],
            "--expect-inputs-sha256", inspected["inputs_sha256"],
            ok=ok,
        )

    def make_frame(self, ctx_rev: int = 1, dq: str = "本年度IT运维预算是否批准及增量边界") -> dict:
        return {
            **ref("main-frame", ctx_rev),
            "kind": "contradiction_frame",
            "text": "主矛盾工作假说：新主体能否复用既有收款授权并在原运维合同内完成配置",
            "status": "proposed",
            "uses": [ref("bd-context", ctx_rev), ref("ops-brief")],
            "record": {
                "version": "0.2",
                "contradiction_frame": {
                    "epistemic_status": "working_hypothesis",
                    "mandate_scale": {
                        "decision_owner": "IT预算评审领导",
                        "decision_question": dq,
                        "scope_boundary": "整体运维项目（含既有运维责任与新主体充值变更）",
                        "pass_or_veto_threshold": "增量支出必须超出原运维合同且无低成本复用路径",
                    },
                    "candidate_principal_contradiction": "新主体收款困难受制于跨法人授权边界还是既有系统能力缺失，且是否超出原合同",
                    "why_it_governs_others": "若只需跨法人授权或在合同内配置，定制开发预算归零，下游工时与加班费支线全部作废",
                    "competing_explanations": [
                        {"id": "E1", "claim": "既有系统可复用，仅缺新主体开户/授权且属合同内配置", "decision_effect": "拒绝新增开发预算，走行政开户与既有运维配置"},
                        {"id": "E2", "claim": "老系统单主体硬编码，必须跨法人定制且超原运维合同", "decision_effect": "核定增量开发工作量、计价依据与整体预算占比"},
                    ],
                    "falsifying_observation": "IT多主体能力说明 + 原运维合同SLA清单 + 新主体开户状态",
                    "context_ref": ref("bd-context", ctx_rev),
                },
            },
        }

    def test_step1_scoping_then_step2_focused_and_open_fork_recovery(self):
        init_res = self.init_run()
        self.assertEqual(init_res["focus_review"]["mode"], "legacy_unframed")
        self.assertEqual(init_res["focus_review"]["status"], "missing_contradiction_frame")
        self.assertFalse(init_res["focus_review"]["ready"])

        # Step 1: scoping round with contradiction_frame draft + role=scoping
        frame = self.make_frame()
        scope_q = {
            **ref("q-scope"),
            "kind": "analysis_step",
            "text": "本次申报的是整个年度运维项目预算，还是单为新子公司充值申请增量预算？",
            "uses": [ref("bd-context"), ref("main-frame")],
            "record": {
                "version": "0.2",
                "fork_gate": {
                    "role": "scoping",
                    "frame_ref": ref("main-frame"),
                    "decision_flip": {
                        "if_A_then": "若是整个运维项目，须先交代去掉充值后的原有运维主支出与工作量基线",
                        "if_B_then": "若仅为单项充值追加，复用性与原合同边界直接决定支出是否为零",
                    },
                },
            },
        }
        r1 = self.commit({
            "owned_ids": ["bd-context", "main-frame", "q-scope"],
            "sources": [{**ref("ops-brief"), "file": str(self.source)}],
            "nodes": [frame, scope_q],
            "bd": {
                "context_ref": ref("bd-context"),
                "frame_ref": ref("main-frame"),
                "focus_refs": [ref("q-scope")],
                "next_refs": [],
                "change": {"reason": "首轮尺度定界", "changed_refs": [ref("main-frame"), ref("q-scope")]},
            },
        })
        self.assertEqual(r1["question_output"]["status"], "ready")
        self.assertEqual(r1["focus_review"]["status"], "ready")

        # Step 2: kill_switch -> terminal + open_fork conditional convergence + deferred detail in ledger only
        ks_q = {
            **ref("q-reuse"),
            "kind": "analysis_step",
            "text": "老平台能否通过新主体开户/授权直接复用，所需配置是否在原运维合同SLA范围内？",
            "uses": [ref("bd-context"), ref("main-frame")],
            "links": [{"type": "决定是否存在合同外增量支出", "target": ref("q-decision")}],
            "record": {
                "version": "0.2",
                "fork_gate": {
                    "role": "kill_switch",
                    "frame_ref": ref("main-frame"),
                    "targets_explanation_split": ["E1", "E2"],
                    "decision_flip": {
                        "if_A_then": "可复用且在合同内 -> 增量开发预算归零，直接剪掉开发工时与计价支线",
                        "if_B_then": "无法复用且超合同 -> 进入增量工作量与计价核算",
                    },
                },
            },
        }
        term_q = {
            **ref("q-decision"),
            "kind": "analysis_step",
            "text": "剔除既有合同覆盖项后，原运维主责任与确须新增的变更各凭什么依据支持本年度预算？",
            "uses": [ref("bd-context"), ref("main-frame")],
            "record": {
                "version": "0.2",
                "fork_gate": {
                    "role": "terminal",
                    "frame_ref": ref("main-frame"),
                    "binds_decision_question": "本年度IT运维预算是否批准及增量边界",
                    "decision_flip": {
                        "if_A_then": "主责任与增量边界均有据 -> 可形成带口径的预算申请判断",
                        "if_B_then": "缺少工作量或合同边界依据 -> 缩小申报范围或转入条件化草稿",
                    },
                },
            },
        }
        open_fork_node = {
            **ref("of-reuse"),
            "kind": "unknown",
            "text": "IT 架构与原运维合同尚未核实新主体能否复用既有授权",
            "status": "needs_evidence",
            "uses": [ref("main-frame"), ref("q-reuse")],
            "record": {
                "version": "0.2",
                "open_fork": {
                    "frame_ref": ref("main-frame"),
                    "question_ref": ref("q-reuse"),
                    "branches": [
                        {"condition": "若核实可复用且在合同内（E1）", "conclusion_effect": "取消充值开发预算，仅走行政开户配置"},
                        {"condition": "若核实单主体受限且超合同（E2）", "conclusion_effect": "按确认的合同外人天明细单列增量预算"},
                    ],
                    "minimal_evidence_checklist": [
                        {"ask_who": "IT 架构负责人", "check_what": "老平台多主体账户支持说明与原运维合同 SLA 清单"},
                    ],
                    "status": "open",
                },
            },
        }
        deferred = {
            **ref("q-overtime"),
            "kind": "analysis_step",
            "text": "上线后哪些班次能少付加班费？",
            "uses": [ref("main-frame")],
            "record": {
                "version": "0.2",
                "fork_gate": {
                    "role": "deferred_detail",
                    "frame_ref": ref("main-frame"),
                    "decision_flip": {
                        "if_A_then": "仅在确认需要定制且以节支立项时才用于收益测算",
                        "if_B_then": "否则不影响预算审批主判断",
                    },
                },
            },
        }
        r2 = self.commit({
            "owned_ids": ["bd-context", "main-frame", "q-scope", "q-reuse", "q-decision", "of-reuse", "q-overtime"],
            "sources": [],
            "nodes": [ks_q, term_q, open_fork_node, deferred],
            "bd": {
                "context_ref": ref("bd-context"),
                "frame_ref": ref("main-frame"),
                "focus_refs": [ref("q-reuse")],
                "next_refs": [],
                "change": {
                    "reason": "建立主矛盾分岔路线与条件化收束",
                    "changed_refs": [ref("q-reuse"), ref("q-decision"), ref("of-reuse"), ref("q-overtime")],
                },
            },
        })
        self.assertEqual(r2["question_output"]["status"], "ready")
        self.assertEqual(r2["question_output"]["count"], 2)
        self.assertEqual(r2["focus_review"]["status"], "ready")
        self.assertEqual(len(r2["focus_review"]["open_forks"]), 1)

        # Public discovery.md must display 3-line working hypothesis, decision_flip, and open_fork
        pub_md = (self.run_dir / "discovery.md").read_text(encoding="utf-8")
        self.assertIn("当前主矛盾工作假说（工作假说（待验证））", pub_md)
        self.assertIn("答 A：", pub_md)
        self.assertIn("条件化收束与待补证清单（open_fork）", pub_md)
        self.assertIn("IT 架构负责人", pub_md)
        self.assertNotIn("少付加班费", pub_md)

        # discovery_context.py context must automatically recover frame_ref and open_fork
        ctx = self.cli("discovery_context.py", "context", str(self.run_dir))
        rec_ids = {(r["id"], r["revision"]) for r in ctx["current_state"]["records"]}
        self.assertIn(("main-frame", 1), rec_ids)
        self.assertIn(("of-reuse", 1), rec_ids)

    def test_mandate_change_triggers_stale_mandate_and_blocks_ready(self):
        self.init_run("充值改造能否扩围？")
        frame = self.make_frame(ctx_rev=1, dq="充值改造能否扩围")
        q_term = {
            **ref("q-term"),
            "kind": "analysis_step",
            "text": "在什么错账风险下负责人有理由批准扩围？",
            "uses": [ref("bd-context"), ref("main-frame")],
            "record": {
                "version": "0.2",
                "fork_gate": {
                    "role": "terminal",
                    "frame_ref": ref("main-frame"),
                    "binds_decision_question": "充值改造能否扩围",
                    "decision_flip": {
                        "if_A_then": "风险可控则批准扩围",
                        "if_B_then": "风险不可控则暂停扩围",
                    },
                },
            },
        }
        r1 = self.commit({
            "owned_ids": ["bd-context", "main-frame", "q-term"],
            "sources": [{**ref("ops-brief"), "file": str(self.source)}],
            "nodes": [frame, q_term],
            "bd": {
                "context_ref": ref("bd-context"),
                "frame_ref": ref("main-frame"),
                "focus_refs": [ref("q-term")],
                "next_refs": [],
                "change": {"reason": "初始扩围委托", "changed_refs": [ref("main-frame"), ref("q-term")]},
            },
        })
        self.assertEqual(r1["question_output"]["status"], "ready")

        # Now swap mandate (same-graph-two-goals regression): budget mandate with stale frame@1
        new_ctx = {**ref("bd-context", 2), "kind": "context", "text": "本年度 IT 运维预算支持哪些工作、金额依据是什么？"}
        r2 = self.commit({
            "owned_ids": ["bd-context", "main-frame", "q-term"],
            "sources": [],
            "nodes": [new_ctx],
            "bd": {
                "context_ref": ref("bd-context", 2),
                "frame_ref": ref("main-frame"),
                "focus_refs": [ref("q-term")],
                "next_refs": [],
                "change": {"reason": "委托改为运维预算", "changed_refs": [ref("bd-context", 2)]},
            },
        })
        self.assertEqual(r2["question_output"]["status"], "stale_mandate")
        self.assertEqual(r2["question_output"]["count"], 0)
        self.assertEqual(r2["focus_review"]["status"], "stale_mandate")
        self.assertFalse(r2["focus_review"]["ready"])
        self.assertIn("stale_mandate", (self.run_dir / "discovery.mmd").read_text(encoding="utf-8"))

    def test_terminal_mismatch_and_deferred_in_route_block_ready(self):
        self.init_run()
        frame = self.make_frame(dq="本年度IT运维预算是否批准及增量边界")
        bad_term = {
            **ref("q-bad-term"),
            "kind": "analysis_step",
            "text": "负责人有理由批准扩围吗？",
            "uses": [ref("bd-context"), ref("main-frame")],
            "record": {
                "version": "0.2",
                "fork_gate": {
                    "role": "terminal",
                    "frame_ref": ref("main-frame"),
                    "binds_decision_question": "充值改造能否扩围",
                    "decision_flip": {"if_A_then": "批准扩围", "if_B_then": "不扩围"},
                },
            },
        }
        r1 = self.commit({
            "owned_ids": ["bd-context", "main-frame", "q-bad-term"],
            "sources": [{**ref("ops-brief"), "file": str(self.source)}],
            "nodes": [frame, bad_term],
            "bd": {
                "context_ref": ref("bd-context"),
                "frame_ref": ref("main-frame"),
                "focus_refs": [ref("q-bad-term")],
                "next_refs": [],
                "change": {"reason": "错绑终点", "changed_refs": [ref("main-frame"), ref("q-bad-term")]},
            },
        })
        self.assertEqual(r1["question_output"]["status"], "needs_terminal_binding")
        self.assertEqual(r1["question_output"]["count"], 0)

        # Put a deferred_detail directly into public route -> blocked with needs_fork_gate
        bad_deferred = {
            **ref("q-def"),
            "kind": "analysis_step",
            "text": "客服夜班加班费能省多少？",
            "uses": [ref("main-frame")],
            "record": {
                "version": "0.2",
                "fork_gate": {
                    "role": "deferred_detail",
                    "frame_ref": ref("main-frame"),
                    "decision_flip": {"if_A_then": "省一点", "if_B_then": "不省"},
                },
            },
        }
        r2 = self.commit({
            "owned_ids": ["bd-context", "main-frame", "q-bad-term", "q-def"],
            "sources": [],
            "nodes": [bad_deferred],
            "bd": {
                "context_ref": ref("bd-context"),
                "frame_ref": ref("main-frame"),
                "focus_refs": [ref("q-def")],
                "next_refs": [],
                "change": {"reason": "误放延后细节进路线", "changed_refs": [ref("q-def")]},
            },
        })
        self.assertEqual(r2["question_output"]["status"], "needs_fork_gate")
        self.assertEqual(r2["question_output"]["count"], 0)

    def test_malformed_decision_flip_and_unknown_explanation_id_rejected(self):
        self.init_run()
        frame = self.make_frame()
        # Empty decision_flip rejected before checkpoint write
        bad_flip = {
            **ref("q-bad-flip"),
            "kind": "analysis_step",
            "text": "能否复用老系统？",
            "uses": [ref("main-frame")],
            "record": {
                "version": "0.2",
                "fork_gate": {
                    "role": "kill_switch",
                    "frame_ref": ref("main-frame"),
                    "targets_explanation_split": ["E1", "E2"],
                    "decision_flip": {"if_A_then": "", "if_B_then": "申请预算"},
                },
            },
        }
        err1 = self.commit({
            "owned_ids": ["bd-context", "main-frame", "q-bad-flip"],
            "sources": [{**ref("ops-brief"), "file": str(self.source)}],
            "nodes": [frame, bad_flip],
            "bd": {
                "context_ref": ref("bd-context"),
                "frame_ref": ref("main-frame"),
                "focus_refs": [ref("q-bad-flip")],
                "next_refs": [],
                "change": {"reason": "空翻转", "changed_refs": [ref("main-frame"), ref("q-bad-flip")]},
            },
        }, ok=False)
        self.assertIn("if_A_then", err1["stderr"])

        # Unknown competing_explanations ID rejected before checkpoint write
        bad_split = {
            **ref("q-bad-split"),
            "kind": "analysis_step",
            "text": "能否复用老系统？",
            "uses": [ref("main-frame")],
            "record": {
                "version": "0.2",
                "fork_gate": {
                    "role": "kill_switch",
                    "frame_ref": ref("main-frame"),
                    "targets_explanation_split": ["E1", "E99"],
                    "decision_flip": {"if_A_then": "归零", "if_B_then": "申请预算"},
                },
            },
        }
        err2 = self.commit({
            "owned_ids": ["bd-context", "main-frame", "q-bad-split"],
            "sources": [{**ref("ops-brief"), "file": str(self.source)}],
            "nodes": [frame, bad_split],
            "bd": {
                "context_ref": ref("bd-context"),
                "frame_ref": ref("main-frame"),
                "focus_refs": [ref("q-bad-split")],
                "next_refs": [],
                "change": {"reason": "未知解释ID", "changed_refs": [ref("main-frame"), ref("q-bad-split")]},
            },
        }, ok=False)
        self.assertIn("E99", err2["stderr"])


if __name__ == "__main__":
    unittest.main()
