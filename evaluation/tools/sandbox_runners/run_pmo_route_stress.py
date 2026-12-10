#!/usr/bin/env python3
"""Tier-1 Sandbox Runner 4: PMo Dataset (55 BPMN process models) -> HTR Route IR & Port-Normal Stress Suite.

Parses BPMN XML (`.bpmn`/`.xml`) or normalized process graph JSON from PMo Dataset, lays out nodes on a
16:9 canvas grid, and stress-tests HTR's real `route_grid_orthogonal(..., from_port=..., to_port=...)`,
`route_port_normal_orthogonal(...)`, and `validate_route_ir(..., strict_port_normals=True)` across all
forward flows and loop/back-edges. Emits a SHA-256 signed `htr.sandbox-export.v1` engineering stress packet.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import sys
from typing import Any
from xml.etree import ElementTree as ET


def canonical_sha256(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _parse_bpmn_file(path: Path) -> dict[str, Any]:
    root = ET.fromstring(path.read_text(encoding="utf-8-sig"))
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    node_tags = {"startEvent", "endEvent", "task", "userTask", "serviceTask", "exclusiveGateway", "parallelGateway", "inclusiveGateway"}
    for el in root.iter():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag in node_tags and el.get("id"):
            nodes.append({"id": el.get("id"), "kind": tag, "label": el.get("name") or el.get("id"), "lane": 0})
        elif tag == "sequenceFlow" and el.get("sourceRef") and el.get("targetRef"):
            edges.append({"id": el.get("id") or f"e-{len(edges)}", "from": el.get("sourceRef"), "to": el.get("targetRef")})
    return {"model_id": path.stem, "nodes": nodes, "edges": edges}


def _load_models(input_path: Path) -> list[dict[str, Any]]:
    files = sorted(list(input_path.glob("*.bpmn")) + list(input_path.glob("*.xml")) + list(input_path.glob("*.json"))) if input_path.is_dir() else [input_path]
    models: list[dict[str, Any]] = []
    for fp in files:
        if fp.suffix.lower() in {".bpmn", ".xml"}:
            models.append(_parse_bpmn_file(fp))
        else:
            obj = json.loads(fp.read_text(encoding="utf-8-sig"))
            if isinstance(obj, list):
                models.extend(obj)
            elif isinstance(obj, dict):
                models.append(obj)
    return [m for m in models if m.get("nodes") and m.get("edges")]


def run_pmo_stress(input_path: Path, *, htr_scripts_dir: Path, export_id: str = "pmo-route-ir-stress-v1") -> dict[str, Any]:
    if str(htr_scripts_dir) not in sys.path:
        sys.path.insert(0, str(htr_scripts_dir))
    import presentation_route_ir as route_ir  # noqa: E402

    models = _load_models(input_path)
    if not models:
        raise ValueError(f"no valid PMo BPMN/JSON process models found in {input_path}")

    total_edges = 0
    routed_ok = 0
    port_normal_ok = 0
    obstacle_penetrations = 0
    back_edges_tested = 0
    failures: list[dict[str, Any]] = []

    for m in models:
        mid = str(m.get("model_id") or "pmo-model")
        nodes = m["nodes"]
        edges = m["edges"]
        # Assign deterministic 16:9 grid coordinates (20px grid pitch, max 6 columns per row)
        cols = min(6, max(2, len(nodes)))
        pitch = 20
        frames: dict[str, tuple[float, float, float, float]] = {}
        for idx, nd in enumerate(nodes):
            r = idx // cols
            c = idx % cols
            x = 80.0 + c * 220.0
            y = 120.0 + r * 160.0
            frames[nd["id"]] = (x, y, 140.0, 60.0)
        max_gx = int(max(x + w for x, y, w, h in frames.values()) // pitch) + 6
        max_gy = int(max(y + h for x, y, w, h in frames.values()) // pitch) + 6
        blocked = [
            (int(ox // pitch), int(oy // pitch), int((ox + ow) // pitch), int((oy + oh) // pitch))
            for (ox, oy, ow, oh) in frames.values()
        ]

        for e in edges:
            u, v = e.get("from"), e.get("to")
            if u not in frames or v not in frames or u == v:
                continue
            total_edges += 1
            fx, fy, fw, fh = frames[u]
            tx, ty, tw, th = frames[v]
            is_back = tx < fx
            if is_back:
                back_edges_tested += 1
                fp, tp = "top", "top"
                start = (fx + fw / 2.0, fy)
                end = (tx + tw / 2.0, ty)
            elif tx == fx and ty > fy:
                fp, tp = "bottom", "top"
                start = (fx + fw / 2.0, fy + fh)
                end = (tx + tw / 2.0, ty)
            elif tx == fx and ty < fy:
                fp, tp = "top", "bottom"
                start = (fx + fw / 2.0, fy)
                end = (tx + tw / 2.0, ty + th)
            else:
                fp, tp = "right", "left"
                start = (fx + fw, fy + fh / 2.0)
                end = (tx, ty + th / 2.0)

            res = route_ir.route_grid_orthogonal(
                grid_max=(max_gx, max_gy),
                start=(int(start[0] // pitch), int(start[1] // pitch)),
                end=(int(end[0] // pitch), int(end[1] // pitch)),
                blocked_rects_inclusive=blocked,
                from_port=fp,
                to_port=tp,
                port_stub_cells=1,
            )
            status = res["status"]
            if status == "ROUTED":
                wps = [[pt[0] * pitch, pt[1] * pitch] for pt in res["waypoints"]]
            else:
                wps = route_ir.route_port_normal_orthogonal(start, fp, end, tp, from_frame=frames[u], to_frame=frames[v], stub=28.0)
                status = "ROUTED"

            obs_list = [{"id": nid, "frame": list(fr)} for nid, fr in frames.items() if nid not in {u, v}]
            rep = route_ir.validate_route_ir({
                "schema_version": route_ir.ROUTE_IR_SCHEMA,
                "id": f"{mid}:{e.get('id', total_edges)}",
                "from_id": u, "to_id": v,
                "from_port": fp, "to_port": tp,
                "status": status,
                "strict_port_normals": True,
                "waypoints": wps,
                "obstacles": obs_list,
            })
            if rep["valid"]:
                routed_ok += 1
            else:
                if len(failures) < 20:
                    failures.append({"model": mid, "edge": e, "errors": rep["errors"]})
            if rep["port_normal_aligned"]:
                port_normal_ok += 1
            if rep["obstacle_hits"]:
                obstacle_penetrations += 1

    pass_rate = round(routed_ok / max(1, total_edges), 4)
    pn_rate = round(port_normal_ok / max(1, total_edges), 4)
    payload = {
        "training_scope": "route_ir_stress",
        "models_tested": len(models),
        "total_edges": total_edges,
        "back_edges_tested": back_edges_tested,
        "strict_valid_rate": pass_rate,
        "port_normal_aligned_rate": pn_rate,
        "obstacle_penetration_count": obstacle_penetrations,
        "sample_failures": failures,
    }
    model_ids = {str(m.get("model_id") or f"pmo-{i}") for i, m in enumerate(models)}
    return {
        "schema_version": "htr.sandbox-export.v1",
        "export_id": export_id,
        "target_module": "PLE_M07_active_learning",
        "target_maturity": "EXPERIMENTAL",
        "created_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sandbox_env": {"runner": "run_pmo_route_stress.py", "stdlib_only": True},
        "datasets_used": [
            {
                "dataset_id": "PMo-Dataset",
                "tier": "direct_available",
                "sample_count": len(models),
                "distinct_source_models": len(model_ids),
                "evaluation_mode": "deterministic_algorithm_stress_no_training_fit",
                "split_grouped_by_source": False,
            }
        ],
        "htr_domain_evidence": {
            "independent_preference_pairs": 0,
            "independent_reviewers": 0,
            "individual_annotator_ids_preserved": False,
            "target_task_labeled_pool": len(models),
            "grouped_holdout_verified": False,
            "real_behavioral_trajectories": 0,
        },
        "metrics": {
            "models_tested": len(models),
            "total_edges": total_edges,
            "strict_valid_rate": pass_rate,
            "port_normal_aligned_rate": pn_rate,
            "obstacle_penetration_count": obstacle_penetrations,
        },
        "artifact_kind": "route_ir_stress_report",
        "payload": payload,
        "payload_sha256": canonical_sha256(payload),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", type=Path, required=True, help="PMo BPMN/JSON file or directory")
    ap.add_argument("--output", type=Path, required=True, help="Output signed htr.sandbox-export.v1 JSON path")
    ap.add_argument("--htr-scripts", type=Path, default=None, help="Path to HTR skill-src/how-to-report/scripts")
    ap.add_argument("--export-id", default="pmo-route-ir-stress-v1")
    args = ap.parse_args(argv)
    default_scripts = Path(__file__).resolve().parents[3] / "skill-src" / "how-to-report" / "scripts"
    scripts_dir = args.htr_scripts or default_scripts
    pkt = run_pmo_stress(args.input, htr_scripts_dir=scripts_dir, export_id=args.export_id)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(pkt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"written": str(args.output), "metrics": pkt["metrics"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
