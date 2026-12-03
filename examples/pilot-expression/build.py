"""Build the two-audience pilot example using a frozen source and the ordinary HTR CLI."""
import argparse
import hashlib
import json
from decimal import Decimal
from pathlib import Path
import subprocess
import sys

from verify import verify

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parents[1] / "skills/how-to-report/scripts"
sys.path.insert(0, str(SCRIPTS))
from presentation_library import profile_identity
from presentation_sources import run_identity
from report_calculate import run as calculate
from report_ppt import external_target


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def measure(directory, key, observation, source):
    """Project exactly one month into the ratio adapter, which consumes every CSV row."""
    csv = directory / f"{key}.csv"
    accepted, late = observation["accepted"], observation["late"]
    if any(type(n) is not int for n in (accepted, late)) or not 0 <= late <= accepted or accepted == 0:
        raise ValueError(f"{key}: expected 0 <= late <= accepted and a positive denominator")
    csv.write_text(f"month,late,accepted\n{observation['month']},{late},{accepted}\n", encoding="utf-8")
    spec = {"calculation_version": "0.1", "id": key, "operation": "ratio_of_sums",
            "source": {"id": key + "-counts", "revision": source["revision"], "ref": csv.name,
                       "sha256": hashlib.sha256(csv.read_bytes()).hexdigest()},
            "columns": {"numerator": "late", "denominator": "accepted"},
            "column_units": {"numerator": "单", "denominator": "单"}, "key_columns": ["month"],
            "missing_policy": "error", "decimal_places": 8, "rounding": "half_even",
            "context": {"measure": "超时率", "unit": "比例", "grain": "每月一行", "period": observation["month"],
                        "population": source["scope"] + "当月受理服务单", "filters": "按输入月份取一行",
                        "limitations": source["qualification"]},
            "definition_ref": "source.json#overdue"}
    spec_path = directory / f"{key}-spec.json"
    write(spec_path, spec)
    calculate(spec_path, directory / key)
    result = json.loads((directory / key / "result.json").read_bytes())
    return Decimal(result["values"]["ratio"]["unrounded"]) * 100


def text_leaf(identifier, role, content):
    return {"id": identifier, "type": "leaf", "element": {"type": "text", "role": role, "text": content}}


def snapshot(directory, revision, statements):
    def ref(identifier):
        return {"id": identifier, "revision": revision}

    artifacts = []
    dependencies = []
    for key in ("april", "may"):
        for identifier, path, uses in [
                (key + "-counts", key + ".csv", ["service-log"]),
                (key + "-receipt", key + "/calculation-receipt.json", [key + "-counts"]),
                (key + "-result", key + "/result.json", [key + "-receipt"])]:
            artifacts.append({**ref(identifier), "ref": path, "uses": [ref(i) for i in uses]})
        dependencies.append(ref(key + "-result"))
    nodes = []
    for identifier, (kind, phrase) in statements.items():
        inputs = [ref("service-log")]
        if identifier in ("comparison", "denominator"):
            inputs += dependencies
        if identifier == "recommendation":
            inputs += [ref("comparison"), ref("limit")]
        nodes.append({**ref(identifier), "kind": kind, "text": phrase, "uses": inputs})
    run_id = "synthetic-a-service-pilot"
    write(directory / "semantic.json", {"contract_version": "0.1", "run_id": run_id, "nodes": nodes})
    write(directory / "run.json", {"contract_version": "0.1", "run_id": run_id, "mode": "create",
          "work_status": "in_progress", "semantic_ref": "semantic.json", "artifacts": artifacts, "checks": [],
          "sources": [{**ref("service-log"), "ref": "source.json",
                       "content_hash": hashlib.sha256((directory / "source.json").read_bytes()).hexdigest()}]})
    adopted = [ref(key) for key in statements]
    identity, _ = run_identity(directory / "run.json", adopted, "frozen")
    return {**ref("pilot"), "binding": {"kind": "run", "ref": "run.json", "run_id": run_id,
            "refs": adopted, "selection": "frozen", "sha256": identity["sha256"]}}


def prepare(raw, directory):
    source = json.loads(raw)
    revision = source["revision"]
    months = source["months"]
    if [m["month"] for m in months] != ["4月", "5月"]:
        raise ValueError("This example expects one April and one May row, in order.")
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "source.json").write_bytes(raw)
    keys = ("april", "may")
    rates = [measure(directory, key, m, source) for key, m in zip(keys, months)]
    # This small example prints exact rates to one decimal. Refuse unsupported precision.
    if any(rate != rate.quantize(Decimal("0.1")) for rate in rates):
        raise ValueError("This example needs rates expressible to one decimal percent.")
    scope = source["scope"]
    change = rates[1] - rates[0]
    direction = "上升" if change > 0 else "下降"
    trend = f"{direction}{abs(change):.1f}个百分点" if change else "持平"
    title = f"{scope}5月超时率较4月{trend}"
    rule = f"超时率 = {source['overdue']}的服务单数 ÷ 当月受理服务单数。"
    limit = source["qualification"]
    decision = "建议暂缓扩大试点，先核实两个月在相近轮班和客群下的表现。"
    finance_title = f"{scope}5月超时率按当月受理的{months[1]['accepted']}单核算"
    statements = {"comparison": ("synthesis", title), "denominator": ("fact", finance_title),
                  "rule": ("fact", rule), "limit": ("synthesis", limit),
                  "recommendation": ("recommendation", decision)}
    adopted = snapshot(directory, revision, statements)
    author_ref = {"id": adopted["id"], "revision": revision}
    facts = {}
    rows = []
    for key, m in zip(keys, months):
        for field in ("accepted", "late"):
            facts[f"{key}-{field}"] = {"value": m[field], "source_ref": author_ref}
        rate = f"{key}-percent"
        facts[rate] = {"derived": {"op": "ratio", "args": [f"{key}-late", f"{key}-accepted"], "scale": 100}}
        rows.append([m["month"], {"ref": key + "-accepted"}, {"ref": key + "-late"},
                     {"parts": [{"ref": rate, "format": ".1f"}, "%"]}])
    detail = "；".join(f"{m['month']}{m['late']}单超时，受理{m['accepted']}单，超时率{p:.1f}%"
                      for m, p in zip(months, rates)) + "。"
    caption = f"{scope}服务单  ·  {source['received']}签收  ·  {source['meeting']}试点复核"
    chart = {"id": "rate-chart", "type": "leaf", "height": 245, "element": {
        "type": "chart", "chart_type": "bar", "series": [{"name": "超时率（%）", "color": "secondary",
        "values": [{"ref": key + "-percent"} for key in keys]}], "categories": [m["month"] for m in months],
        "axes": {"value": {"minimum": 0, "maximum": 100}}, "data_labels": {"show_value": True, "font_size": 20},
        "style": {"axis_font_size": 20}}}
    table = {"id": "counts-table", "type": "leaf", "sizing": "intrinsic", "element": {
        "type": "component", "component": "table", "columns": ["受理月份", "受理总数（单）", "超时单数（单）", "超时率"],
        "rows": rows, "font_size": 21, "padding": 16, "column_alignments": ["left", "right", "right", "right"]}}

    def page(identifier, audience, job, headline_id, content, notes, bindings):
        messages = []
        for node_id, key in bindings:
            messages.append({"node_id": node_id, "role": "primary" if key == headline_id else "supporting",
                             "claim_kind": statements[key][0], "wording": "verbatim", "semantic_ref": {
                                 "source_ref": author_ref, "target_ref": {"id": key, "revision": revision}}})
        messages[0]["preserve_node_ids"] = [f"{identifier}-limit"]
        children = [text_leaf(identifier + "-audience", "body", audience + "  /  " + caption),
                    text_leaf(identifier + "-title", "title", statements[headline_id][1]), *content]
        return {"id": identifier, "kind": "layout", "layout_version": "0.1", "job": job, "notes": notes,
                "layout": {"id": identifier + "-page", "type": "column", "padding": [60, 42, 60, 36],
                           "gap": 22, "children": children},
                "design_brief": {"version": "0.1", "audience_move": job, "messages": messages}}

    operations = page("ops", "运营负责人", "判断超时表现，并决定现有观察是否足以扩大试点", "comparison",
        [text_leaf("chart-label", "heading", "超时服务单占当月受理量的比例（%）"), chart,
         text_leaf("ops-decision", "heading", decision), text_leaf("ops-limit", "body", limit)],
        f"{scope}{source['overdue']}记为超时。{detail}{title}。{limit}{decision}",
        [("ops-title", "comparison"), ("ops-limit", "limit"), ("ops-decision", "recommendation")])
    finance = page("finance", "财务复核", "定位各月的分母和分子，复算超时率并确认解释边界", "denominator",
        [text_leaf("finance-rule", "heading", rule), table, text_leaf("finance-comparison", "body", title),
         text_leaf("finance-limit", "body", limit)],
        f"请按各月受理的{scope}服务单逐行复算。{rule}{detail}{title}。{limit}",
        [("finance-title", "denominator"), ("finance-rule", "rule"), ("finance-limit", "limit"),
         ("finance-comparison", "comparison")])
    architecture = {"version": "0.1", "communication_intent": ["判断是否扩试点", "提供逐月复算依据"],
                    "audience_outcome": "运营可判断扩围依据，财务可复算同一观察。",
                    "top_level_messages": [{"page_id": p["id"], "node_id": p["id"] + "-title"}
                                           for p in (operations, finance)]}
    author = {"schema_version": "0.1", "project_id": "service-pilot", "revision": revision, "sources": [adopted],
              "brief": {"audience": "运营负责人及财务复核人员", "synthetic": True, "palette_id": "classic",
                        "design_profile": profile_identity(), "message_architecture": architecture},
              "facts": facts, "pages": [operations, finance]}
    write(directory / "author.json", author)


def record_delivery(directory):
    result = verify(directory)
    write(directory / "value-check.json", result)
    run = json.loads((directory / "run.json").read_bytes())
    author = json.loads((directory / "author.json").read_bytes())
    revision = result["revision"]
    author_ref = {"id": "audience-author", "revision": revision}
    deck_ref = {"id": "audience-deck", "revision": revision}
    run["artifacts"] += [{**author_ref, "ref": "author.json", "uses": author["sources"][0]["binding"]["refs"],
                          "content_hash": hashlib.sha256((directory / "author.json").read_bytes()).hexdigest()},
                         {**deck_ref, "ref": "pilot.pptx", "content_hash": result["pptx_sha256"], "uses": [author_ref]}]
    run["checks"].append({"id": "exported-values", "target": deck_ref, "status": "pass",
                          "method": "Recalculate monthly rates and read OOXML, embedded workbook and messages",
                          "scope": result["scope"], "detail_ref": "value-check.json"})
    run["work_status"] = "completed"
    write(directory / "run.json", run)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=HERE / "source.json")
    parser.add_argument("--output", type=Path, required=True, help="New external directory")
    args = parser.parse_args()
    out = external_target(args.output)
    prepare(args.source.read_bytes(), out)
    subprocess.run([sys.executable, "-B", str(SCRIPTS / "report_engine.py"), "build",
                    "--geometry-policy", "computed", "--input", str(out / "author.json"),
                    "--output", str(out / "build"), "--pptx", str(out / "pilot.pptx")], check=True)
    record_delivery(out)
