"""Inspect returned reader records against the actual material and prior responses."""
import argparse
import json
from pathlib import Path
import sys

SHARED = Path(__file__).resolve().parents[2] / "shared/scripts"
if SHARED.is_dir():
    sys.path.insert(0, str(SHARED))
from presentation_acceptance import EvidenceFiles
from run_store import sha

STAGES = ("material_only", "confirmed_context", "decision_rehearsal")


def inspect_readback(path):
    files = EvidenceFiles()
    manifest, request = files.json(path)
    def fields(value, keys, label):
        if not isinstance(value, dict) or set(value) != set(keys):
            raise ValueError(f"{label}: expected {sorted(keys)}")
    def text(value, label):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{label}: expected nonempty text")
        return value
    def bound(ref):
        fields(ref, ("path", "sha256"), "evidence reference")
        file, data = files.read(text(ref["path"], "path"), manifest.parent)
        if sha(data) != ref["sha256"]:
            raise ValueError(f"SHA-256 mismatch: {file}")
        return file

    fields(request, ("version", "audience", "decision_task", "material", "context", "responses"), "readback")
    if request["version"] != "0.1":
        raise ValueError("unsupported readback version")
    audience = text(request["audience"], "audience")
    decision = text(request["decision_task"], "decision_task")
    material = bound(request["material"])
    material_digest = request["material"]["sha256"]
    context = request["context"]
    responses = request["responses"]
    if not isinstance(context, list) or not isinstance(responses, list) or len(responses) > len(STAGES):
        raise ValueError("expected a context list and at most three sequential responses")
    previous, reader, records = None, None, []
    context_digests = []
    for item in context:
        fields(item, ("evidence", "confirmed_by"), "confirmed context")
        text(item["confirmed_by"], "confirmed_by")
        bound(item["evidence"])
        digest = item["evidence"]["sha256"]
        if digest == material_digest or digest in context_digests:
            raise ValueError("context must identify distinct additional materials")
        context_digests.append(digest)
    for stage, ref in zip(STAGES, responses):
        _, returned = files.json(bound(ref))
        fields(returned, ("stage", "reader", "reader_kind", "audience", "decision_task", "material_sha256",
                          "context_sha256", "prior_response_sha256", "finding"), "returned response")
        identity = (text(returned["reader"], "reader"), returned["reader_kind"])
        if identity[1] not in ("participant", "independent_reviewer", "author", "simulation", "fixture"):
            raise ValueError("unknown reported reader_kind")
        if reader is not None and reader != identity:
            raise ValueError("comparison requires the same reported reader and role")
        reader = identity
        expected_context = [] if stage == STAGES[0] else context_digests
        if (returned["stage"] != stage or returned["audience"] != audience or returned["decision_task"] != decision
                or returned["material_sha256"] != material_digest or returned["prior_response_sha256"] != previous
                or returned["context_sha256"] != expected_context):
            raise ValueError(f"{stage}: response differs from the declared reading scope or preceding response")
        text(returned["finding"], "finding")
        records.append({**returned, "response": ref, "status": "response_observed"})
        previous = ref["sha256"]
    records.extend({"stage": stage, "status": "not_recorded"} for stage in STAGES[len(records):])
    files.finish()
    return {"version": "0.1", "audience": audience, "decision_task": decision,
            "material": {"path": str(material), "sha256": material_digest},
            "declared_confirmations": context, "stages": records, "independence": "not_verified",
            "business_approval": "not_assessed"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    try:
        print(json.dumps(inspect_readback(parser.parse_args().input), ensure_ascii=False, indent=2))
    except (ValueError, OSError) as error:
        parser.exit(1, str(error) + "\n")
