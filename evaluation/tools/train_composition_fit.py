"""Reproducible two-block geometry experiments. No customer documents or LLM calls.

Collect and fit are separate commands so the tested engine can be frozen independently
from the ranker. The engine must supply the ordinary computed layout preflight.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import combinations
import json
import math
from pathlib import Path
import platform
from random import Random
import sys
from time import perf_counter
import xml.etree.ElementTree as ET

SCRIPTS = Path(__file__).resolve().parents[2] / "skill-src/how-to-report/scripts"
ARCHIVE_SCRIPTS = Path(__file__).resolve().parents[2] / "archive/ml-experiments/scripts"
if str(ARCHIVE_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(ARCHIVE_SCRIPTS))
TYPES = (
    "status_track", "chevron_flow", "process_flow", "composition_bar",
    "gantt_roadmap", "evidence_table", "decision_matrix", "step_sequence",
    "kpi_strip", "risk_mitigation_rows", "hub_spoke", "interval_timeline",
    "pyramid_tiers", "funnel_flow", "cycle_loop", "maturity_ladder",
)
RATIOS = ((1, 1), None, (3, 2), (2, 3), (2, 1), (1, 2), (4, 3), (3, 4))
SEED = 57291


def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def split_groups():
    """Hold out unordered component pairs, not individual text mutations."""
    pairs = sorted(combinations(sorted(TYPES), 2))
    Random(SEED).shuffle(pairs)
    return {pair: ("train" if i < 3 * len(pairs) // 5 else
                   "dev" if i < 4 * len(pairs) // 5 else "test")
            for i, pair in enumerate(pairs)}


def fixture(kind, slot, count, length, variant):
    """Synthetic labels deliberately vary in density. No example text is read."""
    marks = "甲乙丙丁戊己" if slot == 0 else "壹贰叁肆伍陆"
    stem = ("货品储运抽样复测", "订单转运路线规划", "车间设备周期校验", "门店货架轮换评估")[variant]
    labels = [m + stem[:length - 1] for m in marks[:count]]
    notes = ["复测", "调整顺序", "记录批次", "轮换", "抽样复核", "抽检"][:count]
    b = {"id": f"fixture{slot}", "block": kind,
         "focus_role": ("context", "focal")[slot]}
    entries = list(zip(labels, notes))
    if kind == "status_track":
        b["items"] = [dict(label=t, status="active" if i == 1 else "done", note=n)
                      for i, (t, n) in enumerate(entries)]
    elif kind in ("chevron_flow", "step_sequence"):
        b["stages" if kind == "chevron_flow" else "steps"] = [
            dict(title=t, items=[n]) for t, n in entries]
    elif kind == "process_flow":
        b["nodes"] = [dict(id=f"x{i}", label=t, note=n) for i, (t, n) in enumerate(entries)]
    elif kind == "composition_bar":
        b["parts"] = [dict(label=t, value=15 + i) for i, t in enumerate(labels)]
    elif kind == "gantt_roadmap":
        b.update(start="2024-01-01", end="2024-06-30", tasks=[
            dict(id=f"a{i}", name=t, start=f"2024-0{i}-01", end=f"2024-0{i}-25",
                 owner="车间") for i, t in enumerate(labels, 1)])
    elif kind == "evidence_table":
        b.update(columns=["名称", "计划", "实际"],
                 rows=[[t, str(28 + i), str(25 + i)] for i, t in enumerate(labels)])
    elif kind == "decision_matrix":
        b.update(columns=["记录", "结果"],
                 rows=[dict(label=t, cells=[n, "待查"]) for t, n in entries])
    elif kind == "kpi_strip":
        b["items"] = [dict(label=t, value=str(50 + i), unit="件") for i, t in enumerate(labels)]
    elif kind == "risk_mitigation_rows":
        b["rows"] = [dict(risk=t, impact="延期", action=n) for t, n in entries]
    elif kind == "hub_spoke":
        b.update(hub={"title": "货物周转"}, spokes=[dict(title=t, detail=n) for t, n in entries])
    elif kind == "interval_timeline":
        b["events"] = [dict(label=t, offset=i, action=n) for i, (t, n) in enumerate(entries)]
    elif kind == "pyramid_tiers":
        b["tiers"] = [dict(label=t, detail=n) for t, n in entries]
    elif kind == "funnel_flow":
        b["stages"] = [dict(label=t, value=200 - i * 23, note=n)
                       for i, (t, n) in enumerate(entries)]
    elif kind == "cycle_loop":
        b.update(center={"title": "抽样检查"}, stages=[dict(title=t, detail=n) for t, n in entries])
    elif kind == "maturity_ladder":
        b["levels"] = [dict(level=f"L{i}", title=t, detail=n)
                       for i, (t, n) in enumerate(entries, 1)]
    else:
        raise ValueError(kind)
    return b, labels


def pair_inputs(pair, variant):
    rng = Random(f"{SEED}:{pair}:{variant}")
    slots = pair[::-1] if variant % 2 else pair
    blocks, required = [], []
    for i, kind in enumerate(slots):
        n = rng.randint(3, 4 if variant == 0 or kind == "risk_mitigation_rows" else 5)
        length = (3, 5, 8 if not i else 4, 6 if not i else 9)[variant]
        b, texts = fixture(kind, i, n, length, variant)
        blocks.append(b)
        required.extend(texts)
    return blocks, required


def document(block, theme):
    brief = {"audience": "业务部门", "decision_goal": "复核数据"}
    if theme:
        brief["theme_pack"] = theme
    page = {"id": "trial", "kind": "layout", "section": "main", "intent": "analysis",
            "job": "核对数据", "notes": "汇总抽样记录", "blocks": [
                dict(id="header", block="slide_header", title="运营数据", takeaway="复核本期抽样记录"),
                block, dict(id="source", block="source_footer", text="来源：合成样本")]}
    return {"schema_version": "0.1", "project_id": "geometry_test", "revision": 1,
            "brief": brief, "pages": [page]}


def observe(svg, **_):
    root = ET.fromstring(svg)
    text = "".join("".join(e.itertext()) for e in root.iter() if e.tag.rsplit("}", 1)[-1] == "text")
    return "".join(text.split())


def measure(preflight, doc, required):
    try:
        page = preflight(doc, page_observer=observe)["pages"][0]
    except ValueError as exc:
        return {"valid": False, "stage": "expand", "error": str(exc)[:250]}
    if not page["valid"]:
        return {"valid": False, "stage": page["diagnostic"]["stage"],
                "error": page["error"][:250], "code": page["diagnostic"]["code"]}
    visible = page["measurement"]
    warnings = sum(len(s.get("text_box_warnings", [])) for s in page["canvas_svgs"])
    return {"valid": True, "truncated": visible.count("…") + visible.count("..."),
            "missing": [t for t in required if t not in visible], "warnings": warnings}


def stress_inputs(pair, variant):
    """Out-of-distribution check only. Mixed scripts and altered item counts."""
    blocks, required = [], []
    for slot, kind in enumerate(pair[::-1] if variant else pair):
        count = (3 if slot else 5) if variant else 4
        b, labels = fixture(kind, slot, min(count, 4 if kind == "risk_mitigation_rows" else 5), 4, 0)
        encoded = json.dumps(b, ensure_ascii=False)
        for i, original in enumerate(labels):
            text = f"{'MN'[slot]}{i + 1}机台复验" if variant else f"分区{slot}Q{i + 1}"
            encoded = encoded.replace(original, text)
            required.append(text)
        blocks.append(json.loads(encoded))
    return blocks, required


def run_query(preflight, pair, variant, theme, *, stress=False):
    blocks, required = (stress_inputs if stress else pair_inputs)(pair, variant)
    if not theme:  # Allow classic tokens without a theme-specific role surface.
        for child in blocks:
            child.pop("focus_role")
    for ratios in RATIOS:
        block = dict(id="pair", block="split" if ratios else "stack", items=blocks)
        if stress:
            block["gap"] = (20, 36)[variant] if ratios else (10, 16)[variant]
        if ratios:
            block["ratios"] = list(ratios)
        m = measure(preflight, document(block, theme), required)
        clean = m["valid"] and not (m["truncated"] or m["missing"] or m["warnings"])
        name = ":".join(map(str, ratios)) if ratios else "stack"
        yield {"variant": variant, "layout": name, "block": block,
               "clean": int(clean), "measurement": m}


def measure_group(params):
    scripts, pair, theme, stress = params
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    from presentation_preflight import preflight_document
    return [r for v in range(2 if stress else 4)
            for r in run_query(preflight_document, pair, v, theme, stress=stress)]


def collect(args):
    scripts = args.scripts.resolve()
    sys.path.insert(0, str(scripts))
    from presentation_ui_blocks import UI_BLOCKS
    unknown = set(TYPES) - UI_BLOCKS.keys()
    if unknown:
        raise ValueError(f"engine missing components: {unknown}")
    versions = {p.name: digest(p) for p in sorted(scripts.glob("*.py"))}
    started = perf_counter()
    groups = split_groups()
    counts = Counter()
    out = args.out
    path = out / "measured.jsonl"
    params = [(scripts, pair, args.theme, False) for pair in groups]
    with path.open("w", encoding="utf-8", newline="\n") as stream, ProcessPoolExecutor(args.workers) as pool:
        for num, (pair, rows) in enumerate(zip(groups, pool.map(measure_group, params)), 1):
            partition = groups[pair]
            for row in rows:
                row.update(pair="+".join(pair), partition=partition)
                stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
                counts[partition] += 1
            stream.flush()
            print(f"{num:3d}/{len(groups)}  {sum(counts.values())} measured  "
                  f"{perf_counter() - started:.1f}s", flush=True)
    if versions != {p.name: digest(p) for p in sorted(scripts.glob("*.py"))}:
        raise RuntimeError("oracle changed during data collection")
    save(out / "source.json", dict(seed=SEED, engine=versions, theme=args.theme,
                                   python=platform.python_version(), rows=counts, data=digest(path),
                                   split={"+".join(k): v for k, v in groups.items()}))


def read_samples(out):
    """Verify the frozen manifest and reject damaged or regrouped query sets."""
    sys.path.insert(0, str(SCRIPTS))
    from presentation_composition_fit import composition_features

    source = json.loads((out / "source.json").read_text(encoding="utf-8"))
    path = out / "measured.jsonl"
    if source["data"] != digest(path):
        raise ValueError("data fingerprint mismatch")
    expected = {"+".join(g): split for g, split in split_groups().items()}
    if source["split"] != expected:
        raise ValueError("group definitions have changed")
    rows = defaultdict(list)
    seen = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        group = "+".join(sorted(it["block"] for it in r["block"]["items"]))
        key = group, r["variant"], r["layout"]
        if r["pair"] != group or r["partition"] != expected[group] or key in seen:
            raise ValueError(f"leakage or duplicate: {key}")
        seen.add(key)
        measurement = r["measurement"]
        if measurement.get("code") == "layout_preflight_failed" or "requires " in measurement.get("error", ""):
            raise ValueError(f"check engine or fixture before training: {measurement}")
        clean = measurement["valid"] and not any(measurement.get(flag)
                                                 for flag in ("missing", "truncated", "warnings"))
        if r["clean"] != int(clean):
            raise ValueError(f"label mismatch: {key}")
        features = composition_features(r.pop("block"))
        if not features:
            raise ValueError(f"unsupported training example: {key}")
        r["x"] = features
        rows[r["partition"]].append(r)
    if len(seen) != 4 * len(expected) * len(RATIOS):
        raise ValueError("incomplete dataset")
    return rows, source["data"]


def sigmoid(value):
    return 1.0 / (1.0 + math.exp(-max(-35.0, min(35.0, value))))


def score(weights, row):
    return math.fsum(weights.get(k, 0.0) * v for k, v in row["x"].items())


def train(rows, *, penalty, component_terms, epochs=50):
    """L2 logistic regression by damped, cyclic one-dimensional Newton updates."""
    columns = defaultdict(list)
    logits = [0.0] * len(rows)
    targets = [r["clean"] for r in rows]
    for i, row in enumerate(rows):
        for key, value in row["x"].items():
            if value and (component_terms or "." not in key):
                columns[key].append((i, value))
    weights = dict.fromkeys(sorted(columns), 0.0)
    trace = []
    for epoch in range(epochs):
        for key, weight in weights.items():
            reg = penalty if key != "bias" else 0.0
            grad, curvature = -reg * weight, reg
            for i, x in columns[key]:
                p = sigmoid(logits[i])
                grad += x * (targets[i] - p)
                curvature += x * x * p * (1 - p)
            step = min(1.0, max(-1.0, grad / max(1e-9, curvature)))
            weights[key] += step
            for i, x in columns[key]:
                logits[i] += step * x
        nll = math.fsum(math.log1p(math.exp(-abs(v))) + max(v, 0) - y * v
                        for y, v in zip(targets, logits))
        loss = nll + 0.5 * penalty * math.fsum(w * w for k, w in weights.items() if k != "bias")
        trace.append(dict(epoch=epoch + 1, objective=round(loss, 7), log_loss=round(nll / len(rows), 7)))
    return {k: round(w, 7) for k, w in weights.items()}, trace


def heuristic(row):
    """Prefer compliance with width floors, then minimize worst slot stress."""
    x = row["x"]
    return -10.0 * x["under_min"] - max(x["horizontal"], x["vertical"])


def ranks(rows, scorer):
    queries = defaultdict(list)
    for row in rows:
        queries[row["pair"], row["variant"]].append(row)
    result = {}
    for query, candidates in queries.items():
        ordered = sorted(candidates, key=scorer, reverse=True)
        first = next((i for i, r in enumerate(ordered, 1) if r["clean"]), None)
        result[query] = {"rank": first, "order": [r["layout"] for r in ordered]}
    return result


def summarize(results):
    ks = [v["rank"] for v in results.values()]
    ok = [i for i in ks if i is not None]
    effort = sum(i or len(RATIOS) for i in ks)
    return dict(queries=len(ks), feasible=len(ok), first=ks.count(1), first_two=sum(i <= 2 for i in ok),
                hit1=round(ks.count(1) / max(1, len(ok)), 6),
                hit2=round(sum(i <= 2 for i in ok) / max(1, len(ok)), 6),
                mean_trials=round(effort / len(ks), 6), total_trials=effort)


def evaluate(rows, weights):
    result = summarize(ranks(rows, lambda r: score(weights, r)))
    errors = [score(weights, row) * (1 - 2 * row["clean"]) for row in rows]
    result["log_loss"] = round(math.fsum(math.log1p(math.exp(-abs(e))) + max(e, 0)
                                        for e in errors) / len(rows), 7)
    return result


def baselines(train_rows):
    counts = Counter()
    for r in train_rows:
        counts[r["layout"]] += r["clean"]
    return {"input_order": lambda _: 0.0,
            "global_frequency": lambda r: counts[r["layout"]],
            "slot_pressure": heuristic}


def bootstrap_delta(pred, base):
    """Paired bootstrap over whole held-out pairs, never individual ratios."""
    deltas = defaultdict(list)
    for query, result in pred.items():
        if result["rank"] is not None:
            deltas[query[0]].append(int(result["rank"] == 1) - int(base[query]["rank"] == 1))
    bins = [deltas[k] for k in sorted({k[0] for k in pred})]
    rng = Random(SEED)
    samples = []
    for _ in range(5000):
        chosen = [v for bucket in rng.choices(bins, k=len(bins)) for v in bucket]
        if chosen:
            samples.append(sum(chosen) / len(chosen))
    samples.sort()
    return [round(samples[int(q * len(samples))], 6) for q in (0.025, 0.975)] if samples else []


def describe(rows):
    def reason(r):
        m = r["measurement"]
        if not m["valid"]:
            return m.get("code", m["stage"])
        if m["truncated"]:
            return "ellipsis"
        if m["missing"]:
            return "missing"
        if m["warnings"]:
            return "warnings"
        return "clean"
    return dict(rows=len(rows), groups=len({r["pair"] for r in rows}),
                measurements=dict(Counter(reason(r) for r in rows)),
                layouts={name: sum(r["clean"] for r in rows if r["layout"] == name)
                         for name in sorted({r["layout"] for r in rows})})


def fit(out):
    partitions, data_hash = read_samples(out)
    training, dev, test = [partitions[k] for k in ("train", "dev", "test")]
    dev_base = {k: summarize(ranks(dev, scorer)) for k, scorer in baselines(training).items()}
    rounds = []
    for i, (component_terms, penalty) in enumerate(((False, 2.0), (True, 10.0),
                                                  (True, 2.0), (True, 0.4)), 1):
        params = dict(component_terms=component_terms, penalty=penalty)
        weights, trace = train(training, **params)
        result = dict(round=i, parameters=params, train=evaluate(training, weights),
                      dev=evaluate(dev, weights))
        rounds.append(result)
        print(json.dumps(result), flush=True)
        save(out / f"round-{i}.json", dict(**result, weights=weights, trace=trace, dev_base=dev_base))

    def choice(r):
        m = r["dev"]
        return m["hit1"], m["hit2"], -m["mean_trials"], -m["log_loss"]
    best = max(rounds, key=choice)
    weights, trace = train(training + dev, **best["parameters"])
    save(out / "frozen.json", dict(round=best["round"], parameters=best["parameters"],
                                   weights=weights, trace=trace, data_sha256=data_hash))

    references = {k: ranks(test, s) for k, s in baselines(training + dev).items()}
    final = ranks(test, lambda r: score(weights, r))
    held = {k: summarize(v) for k, v in references.items()}
    held["fit"] = evaluate(test, weights)
    deltas = {k: {"hit1_delta": round(held["fit"]["hit1"] - held[k]["hit1"], 6),
                  "group_bootstrap_95": bootstrap_delta(final, ref)}
              for k, ref in references.items()}
    # A tie or extra total resource cost fails the promotion check.
    promote = all(held["fit"]["first"] > held[k]["first"] and
                  held["fit"]["total_trials"] <= held[k]["total_trials"] for k in references)
    save(out / "held-out.json", [
        dict(pair=pair, variant=v, prediction=final[pair, v],
             baselines={name: values[pair, v] for name, values in references.items()})
        for pair, v in sorted(final)])
    results = dict(data_sha256=data_hash, trainer_sha256=digest(Path(__file__)),
                   corpus={k: describe(rows) for k, rows in partitions.items()},
                   dev_baselines=dev_base, rounds=rounds, selected=best["round"], test=held,
                   test_delta=deltas, promote=promote)
    save(out / "metrics.json", results)
    # Export for deliberate code review. The fit never rewrites the runtime itself.
    params = json.dumps(weights if promote else {}, indent=4, sort_keys=True)
    (out / "weights.inc").write_text(
        f"# Measured dataset SHA-256 {data_hash}\n_WEIGHTS = {params}\n", encoding="utf-8")
    print(json.dumps({"test": held, "promote": promote, "test_delta": deltas}), flush=True)


def stress(args):
    """Audit the embedded weights without estimating or choosing new parameters."""
    sys.path.insert(0, str(SCRIPTS))
    import presentation_composition_fit as model
    out, scripts = args.out, args.scripts.resolve()
    frozen = json.loads((out / "frozen.json").read_text(encoding="utf-8"))
    if not model._WEIGHTS or frozen["weights"] != model._WEIGHTS:
        raise ValueError("the promoted weights must match the frozen model")
    variants = [(scripts, pair, args.theme, True) for pair, split in split_groups().items()
                if split == "test"]
    versions = {p.name: digest(p) for p in sorted(scripts.glob("*.py"))}
    rows = []
    with ProcessPoolExecutor(args.workers) as pool:
        for params, entries in zip(variants, pool.map(measure_group, variants)):
            for r in entries:
                r["pair"] = "+".join(params[1])
                r["score"] = model.predict_composition_fit(r["block"])
                r["x"] = model.composition_features(r["block"])
                if r["score"] is None or r["measurement"].get("code") == "layout_preflight_failed":
                    raise ValueError(f"check support and oracle: {r}")
                rows.append(r)
            print(f"{len(rows)} stress measurements", flush=True)
    if versions != {p.name: digest(p) for p in sorted(scripts.glob("*.py"))}:
        raise RuntimeError("oracle changed during stress test")
    path = out / "stress.jsonl"
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    partitions, _ = read_samples(out)
    scorers = baselines(partitions["train"] + partitions["dev"])
    scorers["fit"] = lambda r: r["score"]
    scores = {k: summarize(ranks(rows, s)) for k, s in scorers.items()}
    save(out / "stress-metrics.json", dict(results=scores, corpus=describe(rows), engine=versions,
                                           theme=args.theme, frozen=digest(out / "frozen.json"),
                                           runtime=digest(Path(model.__file__)), data=digest(path)))
    print(json.dumps(scores), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["collect", "fit", "stress"])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--scripts", type=Path, default=SCRIPTS)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--theme")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.command == "collect":
        collect(args)
    elif args.command == "stress":
        stress(args)
    else:
        fit(args.out)


if __name__ == "__main__":
    main()
