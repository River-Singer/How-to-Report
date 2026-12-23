#!/usr/bin/env python3
"""Local helper to bundle sanitized HTR skills + benchmarks and submit/collect GCP Vertex AI GLM-5.4 eval jobs.

Security:
  - Reads ZAI_API_KEY only from a local untracked env file outside the Git repository.
  - NEVER embeds ZAI_API_KEY into tarballs, GCS objects, or repo files.
  - NEVER uploads corporate/SVW files; only packages public skills + synthetic htr_v2_suite benchmarks.
"""
from __future__ import annotations

import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import time

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SKILLS_DIR = PROJECT_ROOT / "skills"
BD_EXPORT_DIR = PROJECT_ROOT / "business-discovery"
BENCH_DIR = PROJECT_ROOT / "evaluation" / "benchmarks" / "htr_v2_suite"
BD_BENCH_DIR = PROJECT_ROOT / "evaluation" / "benchmarks" / "bd_v1_suite"
RUNNER_PY = Path(__file__).resolve().parent / "gcp_glm_eval_runner.py"
BD_RUNNER_PY = Path(__file__).resolve().parent / "gcp_glm_bd_bench.py"
COM_RENDERER = Path(__file__).resolve().parent / "render_pptx_com.py"

DEFAULT_GCP_PROJECT = "how-to-report-ml-2026"
DEFAULT_GCP_REGION = "us-central1"
DEFAULT_GCS_BUCKET = "gs://htr-ml-research-how-to-report-ml-2026"
DEFAULT_IMAGE_URI = "us-docker.pkg.dev/vertex-ai/training/tf-cpu.2-17.py310:latest"
DEFAULT_GCLOUD = r"D:\Google Clould CLI\google-cloud-sdk\bin\gcloud.cmd"


def load_env_file(env_path: Path) -> dict[str, str]:
    cfg: dict[str, str] = {}
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        cfg[k.strip()] = v.strip()
    return cfg


def build_sanitized_bundle(bundle_path: Path, *, suite: str = "htr") -> Path:
    bundle_path.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(bundle_path, "w:gz") as tf:
        if suite == "bd":
            if not BD_EXPORT_DIR.is_dir():
                raise FileNotFoundError(f"Packaged business-discovery not found: {BD_EXPORT_DIR}. Run package_skills.py export-bd first.")
            for p in sorted(BD_EXPORT_DIR.rglob("*")):
                if "__pycache__" in p.parts or p.suffix in {".pyc", ".pyo"} or "enterprise-templates" in p.parts:
                    continue
                if p.is_file():
                    tf.add(p, arcname=f"skills/business-discovery/{p.relative_to(BD_EXPORT_DIR).as_posix()}")
            for p in sorted(BD_BENCH_DIR.rglob("*")):
                if p.is_file():
                    tf.add(p, arcname=f"benchmarks/bd_v1_suite/{p.relative_to(BD_BENCH_DIR).as_posix()}")
            tf.add(BD_RUNNER_PY, arcname="gcp_glm_bd_bench.py")
        else:
            for skill_name in ("how-to-report", "report-audit"):
                sdir = SKILLS_DIR / skill_name
                if not sdir.is_dir():
                    raise FileNotFoundError(f"Packaged skill not found: {sdir}. Run package_skills.py build first.")
                for p in sorted(sdir.rglob("*")):
                    if "__pycache__" in p.parts or p.suffix in {".pyc", ".pyo"}:
                        continue
                    if "enterprise-templates" in p.parts:
                        continue  # Strictly exclude corporate templates from public GCP bucket
                    if p.is_file():
                        tf.add(p, arcname=f"skills/{skill_name}/{p.relative_to(sdir).as_posix()}")
            for p in sorted(BENCH_DIR.rglob("*")):
                if p.is_file():
                    tf.add(p, arcname=f"benchmarks/htr_v2_suite/{p.relative_to(BENCH_DIR).as_posix()}")
            tf.add(RUNNER_PY, arcname="gcp_glm_eval_runner.py")
    return bundle_path


def run_gcloud(args: list[str], retries: int = 3) -> str:
    gcloud_bin = DEFAULT_GCLOUD if Path(DEFAULT_GCLOUD).is_file() else "gcloud"
    env = dict(os.environ)
    env["CLOUDSDK_METRICS_REQUEST_ATTRIBUTION"] = "agent-skills/1.0 (skill:gcloud; plugin:google-cloud-developer)"
    last_err = None
    for attempt in range(retries):
        res = subprocess.run([gcloud_bin, *args], capture_output=True, text=True, env=env, timeout=300)
        if res.returncode == 0:
            return res.stdout
        last_err = RuntimeError(f"gcloud failed (rc={res.returncode}):\nSTDOUT: {res.stdout}\nSTDERR: {res.stderr}")
        if attempt + 1 < retries and any(k in (res.stderr or "") for k in ("SSLError", "SSLEOFError", "ConnectionReset", "timed out", "UNAVAILABLE")):
            time.sleep(2 ** (attempt + 1))
            continue
        raise last_err
    raise last_err or RuntimeError("gcloud failed")


def main() -> int:
    ap = argparse.ArgumentParser(description="Submit and collect GCP Vertex AI GLM-5.4 HTR/BD eval job.")
    ap.add_argument("--suite", choices=["htr", "bd"], default="htr", help="Eval suite: htr (slide/audit) or bd (multi-turn BD-Bench)")
    ap.add_argument("--milestone", required=True, help="Milestone tag e.g. m0-baseline, wave1-bd")
    ap.add_argument("--case-id", required=True, help="Case ID e.g. B1, B2, BD1_Fuzzy_PM")
    ap.add_argument("--env-file", required=True, help="Path to untracked local zhipu.env outside repo")
    ap.add_argument("--scratch-dir", required=True, help="Local scratch directory outside repo for job specs & downloads")
    ap.add_argument("--project", default=DEFAULT_GCP_PROJECT)
    ap.add_argument("--region", default=DEFAULT_GCP_REGION)
    ap.add_argument("--bucket", default=DEFAULT_GCS_BUCKET)
    ap.add_argument("--image-uri", default=DEFAULT_IMAGE_URI)
    ap.add_argument("--machine-type", default="n1-standard-4")
    ap.add_argument("--wait", action="store_true", help="Poll until Vertex AI CustomJob completes, then download & COM-render")
    ap.add_argument("--poll-interval", type=int, default=20)
    ap.add_argument("--timeout-s", type=int, default=2700)
    args = ap.parse_args()

    scratch = Path(args.scratch_dir).resolve()
    scratch.mkdir(parents=True, exist_ok=True)
    cfg = load_env_file(Path(args.env_file))
    api_key = cfg.get("ZAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("ZAI_API_KEY missing in env-file")
    model = cfg.get("ZAI_MODEL", "glm-5.4")
    base_url = cfg.get("ZAI_BASE_URL", "https://open.bigmodel.cn/api/paas/v4/")

    run_id = datetime.now().strftime("%Y%m%d-%H%M%S")
    run_tag = f"{args.milestone}-{args.case_id.lower()}-{run_id}"
    bundle_local = scratch / f"bundle-{run_tag}.tar.gz"
    build_sanitized_bundle(bundle_local, suite=args.suite)

    runner_local = BD_RUNNER_PY if args.suite == "bd" else RUNNER_PY
    runner_name = runner_local.name
    bucket = args.bucket.rstrip("/")
    bundle_gcs = f"{bucket}/eval-harness/{run_tag}/htr-eval-bundle.tar.gz"
    runner_gcs = f"{bucket}/eval-harness/{run_tag}/{runner_name}"
    output_gcs = f"{bucket}/eval-runs/{args.milestone}/{args.case_id}/{run_id}"

    print(f"[dispatch] Uploading sanitized bundle ({bundle_local.stat().st_size // 1024} KB) to {bundle_gcs} ...", flush=True)
    run_gcloud(["storage", "cp", str(bundle_local), bundle_gcs, f"--project={args.project}", "--quiet"])
    run_gcloud(["storage", "cp", str(runner_local), runner_gcs, f"--project={args.project}", "--quiet"])

    # Build ephemeral Vertex AI CustomJob YAML config in scratch (NEVER inside repo)
    bucket_name = bucket.removeprefix("gs://")
    runner_fuse = f"/gcs/{bucket_name}/eval-harness/{run_tag}/{runner_name}"
    # Boot command copies runner from /gcs/ (or downloads via metadata token fallback) then executes it
    boot_py = "\n".join([
        "import json, pathlib, shutil, subprocess, sys, urllib.parse, urllib.request",
        f"p = pathlib.Path('{runner_fuse}')",
        f"dst = pathlib.Path('/tmp/{runner_name}')",
        "if p.is_file():",
        "    shutil.copy2(p, dst)",
        "else:",
        "    req_tok = urllib.request.Request('http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token', headers={'Metadata-Flavor': 'Google'})",
        "    tok = json.loads(urllib.request.urlopen(req_tok, timeout=15).read().decode('utf-8'))['access_token']",
        f"    url = 'https://storage.googleapis.com/storage/v1/b/{bucket_name}/o/' + urllib.parse.quote('eval-harness/{run_tag}/{runner_name}', safe='') + '?alt=media'",
        "    dst.write_bytes(urllib.request.urlopen(urllib.request.Request(url, headers={'Authorization': 'Bearer ' + tok}), timeout=60).read())",
        f"rc = subprocess.call([sys.executable, '-u', str(dst), '--bundle-gcs', '{bundle_gcs}', '--case-id', '{args.case_id}', '--output-gcs', '{output_gcs}', '--model', '{model}', '--base-url', '{base_url}'])",
        "sys.exit(rc)",
    ])
    job_spec = {
        "workerPoolSpecs": [
            {
                "machineSpec": {"machineType": args.machine_type},
                "replicaCount": 1,
                "containerSpec": {
                    "imageUri": args.image_uri,
                    "command": ["python3", "-u", "-c", boot_py],
                    "env": [
                        {"name": "ZAI_API_KEY", "value": api_key},
                        {"name": "ZAI_MODEL", "value": model},
                        {"name": "ZAI_BASE_URL", "value": base_url},
                    ],
                },
            }
        ]
    }
    job_yaml = scratch / f"job-{run_tag}.json"
    job_yaml.write_text(json.dumps(job_spec, indent=2), encoding="utf-8")

    print(f"[dispatch] Submitting Vertex AI CustomJob {run_tag} ({args.machine_type}, {model}) ...", flush=True)
    create_out = run_gcloud([
        "ai", "custom-jobs", "create",
        f"--project={args.project}",
        f"--region={args.region}",
        f"--display-name=htr-eval-{run_tag}",
        f"--config={job_yaml}",
        "--format=json(name,state)",
        "--quiet",
    ])
    # Remove local job spec immediately after submission so API key doesn't linger in extra files
    try:
        job_yaml.unlink()
    except OSError:
        pass

    job_info = json.loads(create_out)
    job_name = job_info["name"]
    print(f"[dispatch] Created job: {job_name}", flush=True)

    meta = {
        "job_name": job_name,
        "run_tag": run_tag,
        "milestone": args.milestone,
        "case_id": args.case_id,
        "model": model,
        "output_gcs": output_gcs,
        "state": job_info.get("state"),
    }

    if args.wait:
        t0 = time.perf_counter()
        state = job_info.get("state") or "JOB_STATE_PENDING"
        while state not in {"JOB_STATE_SUCCEEDED", "JOB_STATE_FAILED", "JOB_STATE_CANCELLED", "JOB_STATE_EXPIRED"}:
            if time.perf_counter() - t0 > args.timeout_s:
                raise TimeoutError(f"Job {job_name} timed out after {args.timeout_s}s (last state={state})")
            time.sleep(args.poll_interval)
            desc = json.loads(run_gcloud([
                "ai", "custom-jobs", "describe", job_name,
                f"--project={args.project}",
                f"--region={args.region}",
                "--format=json(state,error)",
                "--quiet",
            ]))
            state = desc.get("state", state)
            print(f"[dispatch] [{int(time.perf_counter() - t0)}s] state={state}", flush=True)
            if desc.get("error"):
                meta["error"] = desc["error"]
        meta["state"] = state

        out_local = scratch / "results" / args.milestone / args.case_id / run_id
        out_local.mkdir(parents=True, exist_ok=True)
        try:
            run_gcloud([
                "storage", "cp", "--recursive", f"{output_gcs}/*", str(out_local),
                f"--project={args.project}", "--quiet",
            ])
            meta["local_dir"] = str(out_local)
            sc_path = out_local / "scorecard.json"
            if sc_path.is_file():
                sc_data = json.loads(sc_path.read_text(encoding="utf-8"))
                meta["scorecard"] = sc_data
                if sc_data.get("quota_blocked"):
                    meta["quota_blocked"] = True
                    print(f"[dispatch] WARNING: GLM 5h Coding Plan QUOTA/TIMEOUT BLOCKED: {sc_data.get('quota_reason')} | {sc_data.get('quota_detail')}", flush=True)
            pptx_local = out_local / "report.pptx"
            if pptx_local.is_file() and COM_RENDERER.is_file():
                png_dir = out_local / "com_pngs"
                com_res = subprocess.run(
                    [sys.executable, str(COM_RENDERER), "--pptx", str(pptx_local), "--out-dir", str(png_dir)],
                    capture_output=True, text=True, timeout=180,
                )
                if com_res.returncode == 0:
                    meta["com_render"] = json.loads(com_res.stdout)
                else:
                    meta["com_render_error"] = com_res.stderr[:400]
        except Exception as exc:
            meta["download_error"] = str(exc)

    print(json.dumps(meta, ensure_ascii=False, indent=2))
    return 0 if meta.get("state") in {None, "JOB_STATE_PENDING", "JOB_STATE_QUEUED", "JOB_STATE_RUNNING", "JOB_STATE_SUCCEEDED"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
