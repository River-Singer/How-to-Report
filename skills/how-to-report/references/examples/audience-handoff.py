"""Create two editable author inputs from one synthetic, versioned business finding."""
import argparse
import json
from pathlib import Path
import sys

SKILL = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SKILL / "scripts"))
from presentation_sources import run_identity
from presentation_template_designs import instantiate_template_design
from report_ppt import external_target


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def prepare(directory):
    directory = external_target(directory)
    directory.mkdir(parents=True, exist_ok=False)
    def ref(identifier):
        return {"id": identifier, "revision": 1}
    statements = {
        "claim": ("claim", "甲站八次故障中，六次在一天内恢复"),
        "rule": ("fact", "合同约定一天内恢复。"),
        "limit": ("context", "样本仅含甲站本季的八次故障。"),
        "late": ("finding", "其中两次耗时两天。"),
        "alternative": ("hypothesis", "也可能是受理登记滞后。"),
        "unknown": ("obligation", "超时原因和其他站点表现待核实。")}
    materials = {"contract": "合成合同第4条：服务恢复时限一天。", "log": "合成甲站本季工单，按受理至恢复的天数：1、1、1、1、1、1、2、2。未提供受理前的原始时间或其他站点工单。"}
    for key, content in materials.items():
        (directory / (key + ".txt")).write_text(content, encoding="utf-8")
    nodes = [{**ref(key), "kind": kind, "text": value, "uses": [ref("contract" if key == "rule" else "log")]}
             for key, (kind, value) in statements.items()]
    nodes[0]["uses"].extend(ref(key) for key in statements if key != "claim")
    nodes[0]["record"] = {"version": "0.2", "condition_refs": [ref("limit")], "counter_refs": [ref("late")]}
    nodes[0]["record"]["scope"] = "甲站本季。本样本中的两个例外限制对持续达标的判断。"
    nodes[-1].update(status="needs_evidence")
    run = {"contract_version": "0.1", "run_id": "pilot", "mode": "analyze-first", "work_status": "in_progress",
           "sources": [{**ref(key), "ref": key + ".txt"} for key in materials], "artifacts": [], "checks": [],
           "semantic_ref": "semantic.json"}
    write(directory / "run.json", run)
    write(directory / "semantic.json", {"contract_version": "0.1", "run_id": "pilot", "nodes": nodes,
          "bd": {"version": "0.1", "checkpoint": 1, "owned_ids": list(statements), "context_ref": ref("limit"),
                 "focus_refs": [ref("claim")], "next_refs": [ref("unknown")],
                 "change": {"reason": "Synthetic pilot evidence", "changed_refs": [ref(key) for key in statements]}}})
    identity, _ = run_identity(directory / "run.json", [ref("claim")], "frozen")
    source = {**ref("bd"), "binding": {"kind": "run", "ref": "run.json", "run_id": "pilot", "refs": [ref("claim")],
                                       "selection": "frozen", "sha256": identity["sha256"]}}
    variants = {
        "procurement": ("采购履约负责人", "决定是否要求补充履约核查", "columns-3",
                        [("rule", "late"), ("limit", "alternative"), ("unknown", "补取受理及恢复记录")]),
        "operations": ("站点运维负责人", "确定下一轮工单核查范围", "rows-3",
                       [("limit", "late"), ("alternative", "unknown"), ("rule", "抽取原始受理时间")])}
    roles = {"rule": ("rule", "fact"), "limit": ("qualifier", "fact"), "late": ("counterevidence", "fact"),
             "alternative": ("alternative", "hypothesis"), "unknown": ("open_question", "unknown")}
    for name, (audience, job, variant, pairs) in variants.items():
        bindings = {"title": "claim"}
        items = []
        for i, pair in enumerate(pairs):
            item = {}
            for field, key in zip(("title", "body"), pair):
                if key in statements:
                    bindings[f"items.{i}.{field}"] = key
                item[field] = statements[key][1] if key in statements else key
            items.append(item)
        request = {"design_request_version": "0.1", "project_id": "service-" + name, "sources": [source],
                   "brief": {"audience": audience}, "pages": [{"id": "pilot", "job": job,
                   "design": "design.parallel/" + variant, "content": {"title": statements["claim"][1], "items": items},
                   "config": {"show_page_number": False}}]}
        author, report = instantiate_template_design(request, source_root=directory)
        targets = {m["source_field"]: m["after_id"] for m in report["pages"][0]["mappings"]}
        messages, disclosures = [], []
        for field, key in bindings.items():
            node_id = targets[field]
            messages.append({"node_id": node_id, "role": "primary" if key == "claim" else "supporting",
                             "claim_kind": "synthesis" if key == "claim" else roles[key][1],
                             "semantic_ref": {"source_ref": ref("bd"), "target_ref": ref(key)}, "wording": "verbatim"})
            if key in roles:
                disclosures.append({"role": roles[key][0], "node_id": node_id})
        author["pages"][0]["design_brief"] = {"version": "0.1", "audience_move": job, "messages": messages,
                "audience_handoff": {"claim_node_id": targets["title"], "disclosures": disclosures,
                    "design_relation": "并列合同要求、样本中的例外与待核原因" if name == "procurement" else "依次核对取样范围、竞争解释与原始受理记录"}}
        write(directory / (name + ".json"), author)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    prepare(parser.parse_args().output)
