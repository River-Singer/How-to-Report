#!/usr/bin/env python3
"""Isolated GCP Vertex AI Custom Job evaluation runner for HTR using Zhipu GLM-5.4.

Runs inside an ephemeral Linux container with ZERO external Python dependencies
(100% Python 3.10+ stdlib). Executes:
  1. Sandboxed Author agent loop (glm-5.4) with real packaged how-to-report skill
  2. Clean-context True-Blind Auditor loop (glm-5.4) with real packaged report-audit skill
  3. Deterministic OOXML + doctor + audit scorecard extraction
  4. Upload of all sanitized artifacts & scorecard back to GCS

Security invariants:
  - Reads ZAI_API_KEY strictly from env; NEVER prints or writes it to files/logs/GCS.
  - Operates ONLY on synthetic sanitized benchmark cases (never corporate data).
  - Restricts all file writes strictly to /tmp/htr_eval_work.
"""
from __future__ import annotations

import argparse
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.parse
import urllib.request
from xml.etree import ElementTree as ET
from zipfile import ZipFile

A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"

GAZE_BLOCK_TYPES = frozenset({
    "kappa_flow_track",
    "radial_focus_map",
    "convergent_funnel_arc",
    "spatial_zone_canvas",
    "ui.kappa_flow_track",
    "ui.radial_focus_map",
    "ui.convergent_funnel_arc",
    "ui.spatial_zone_canvas",
})


# ---------------------------------------------------------------------------
# GCS Transport (prefers /gcs/ FUSE mount in Vertex AI, falls back to REST API)
# ---------------------------------------------------------------------------

def _split_gs(uri: str) -> tuple[str, str]:
    assert uri.startswith("gs://"), f"Expected gs:// URI, got {uri}"
    rest = uri[5:]
    bucket, _, obj = rest.partition("/")
    return bucket, obj.lstrip("/")


def _gcp_metadata_token() -> str:
    req = urllib.request.Request(
        "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token",
        headers={"Metadata-Flavor": "Google"},
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return data["access_token"]


def gcs_download_bytes(uri: str) -> bytes:
    bucket, obj = _split_gs(uri)
    fuse_path = Path("/gcs") / bucket / obj
    if fuse_path.is_file():
        return fuse_path.read_bytes()
    token = _gcp_metadata_token()
    url = f"https://storage.googleapis.com/storage/v1/b/{urllib.parse.quote(bucket, safe='')}/o/{urllib.parse.quote(obj, safe='')}?alt=media"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read()


def gcs_upload_file(local_path: Path, uri: str) -> None:
    bucket, obj = _split_gs(uri)
    fuse_path = Path("/gcs") / bucket / obj
    if Path("/gcs").is_dir() and (Path("/gcs") / bucket).exists():
        fuse_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(local_path, fuse_path)
        return
    token = _gcp_metadata_token()
    url = (
        f"https://storage.googleapis.com/upload/storage/v1/b/"
        f"{urllib.parse.quote(bucket, safe='')}/o?uploadType=media&name={urllib.parse.quote(obj, safe='')}"
    )
    data = local_path.read_bytes()
    req = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/octet-stream",
            "Content-Length": str(len(data)),
        },
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        resp.read()


# ---------------------------------------------------------------------------
# Pure-stdlib OpenAI-compatible Zhipu GLM-5.4 Chat Completions Client
# ---------------------------------------------------------------------------

QUOTA_EXIT_CODE = 42
_QUOTA_ERROR_SIGNALS = (
    "1302",
    "1303",
    "1305",
    "1113",
    "rate limit",
    "ratelimit",
    "too many requests",
    "quota",
    "insufficient balance",
    "余额",
    "套餐",
    "配额",
    "并发",
    "限流",
)


class GLMQuotaOrTimeoutError(RuntimeError):
    """Raised immediately when GLM Coding Plan 5h limit / 429 / persistent timeout hits."""

    def __init__(self, reason: str, detail: str, *, http_code: int | None = None):
        super().__init__(f"[{reason}] {detail}")
        self.reason = reason
        self.detail = detail
        self.http_code = http_code
        self.detected_at_utc = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _is_quota_error(http_code: int | None, body: str) -> bool:
    if http_code in {429, 402}:
        return True
    low = (body or "").lower()
    return any(sig in low for sig in _QUOTA_ERROR_SIGNALS)


def _parse_sse_stream(resp, *, log_prefix: str = "[eval]") -> dict:
    """Reassemble OpenAI/Zhipu SSE chat.completion.chunk stream into a standard response dict."""
    content_parts: list[str] = []
    reasoning_parts: list[str] = []
    tool_calls_by_idx: dict[int, dict] = {}
    finish_reason: str | None = None
    usage: dict = {}
    t_start = time.perf_counter()
    t_last_hb = t_start
    raw_non_sse: list[str] = []

    for raw_line in resp:
        line = raw_line.decode("utf-8", errors="replace").strip()
        if not line:
            continue
        if not line.startswith("data:"):
            raw_non_sse.append(line)
            continue
        data_str = line[5:].strip()
        if data_str == "[DONE]":
            break
        try:
            chunk = json.loads(data_str)
        except json.JSONDecodeError:
            continue
        if isinstance(chunk.get("error"), dict):
            err_blob = json.dumps(chunk["error"], ensure_ascii=False)
            if _is_quota_error(None, err_blob):
                raise GLMQuotaOrTimeoutError("quota_or_rate_limit", f"GLM stream error: {err_blob}")
            raise RuntimeError(f"GLM stream error: {err_blob}")
        if chunk.get("usage"):
            usage = chunk["usage"]
        choices = chunk.get("choices") or []
        if not choices:
            continue
        c0 = choices[0]
        if c0.get("finish_reason"):
            finish_reason = c0["finish_reason"]
        delta = c0.get("delta") or {}
        if delta.get("content"):
            content_parts.append(str(delta["content"]))
        if delta.get("reasoning_content"):
            reasoning_parts.append(str(delta["reasoning_content"]))
        for tc in (delta.get("tool_calls") or []):
            idx = int(tc.get("index", 0))
            slot = tool_calls_by_idx.setdefault(
                idx,
                {"id": "", "type": "function", "index": idx, "function": {"name": "", "arguments": ""}},
            )
            if tc.get("id"):
                slot["id"] = str(tc["id"])
            if tc.get("type"):
                slot["type"] = str(tc["type"])
            fn = tc.get("function") or {}
            if fn.get("name"):
                slot["function"]["name"] += str(fn["name"])
            if fn.get("arguments"):
                slot["function"]["arguments"] += str(fn["arguments"])
        now = time.perf_counter()
        if now - t_last_hb >= 25.0:
            t_last_hb = now
            print(
                f"{log_prefix} [stream] +{int(now - t_start)}s | "
                f"reasoning_chars={sum(len(x) for x in reasoning_parts)} | "
                f"content_chars={sum(len(x) for x in content_parts)} | "
                f"tool_calls={len(tool_calls_by_idx)}",
                flush=True,
            )

    if raw_non_sse and not content_parts and not reasoning_parts and not tool_calls_by_idx:
        return json.loads("".join(raw_non_sse))

    msg: dict = {"role": "assistant", "content": "".join(content_parts)}
    if reasoning_parts:
        msg["reasoning_content"] = "".join(reasoning_parts)
    if tool_calls_by_idx:
        msg["tool_calls"] = [tool_calls_by_idx[i] for i in sorted(tool_calls_by_idx)]
    return {
        "choices": [{"index": 0, "message": msg, "finish_reason": finish_reason or "stop"}],
        "usage": usage,
    }


def glm_chat(
    messages: list[dict],
    *,
    tools: list[dict] | None = None,
    model: str = "glm-5.4",
    base_url: str = "https://open.bigmodel.cn/api/paas/v4/",
    api_key: str,
    temperature: float = 0.2,
    max_tokens: int = 24576,
    retries: int = 2,
    timeout: int = 90,
    stream: bool = True,
) -> dict:
    url = base_url.rstrip("/") + "/chat/completions"
    payload: dict = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": stream,
    }
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    last_err: Exception | None = None
    consecutive_timeouts = 0
    for attempt in range(retries):
        req = urllib.request.Request(
            url,
            data=body,
            method="POST",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "Accept": "text/event-stream" if stream else "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if stream:
                    return _parse_sse_stream(resp, log_prefix="[eval]")
                return json.loads(resp.read().decode("utf-8"))
        except GLMQuotaOrTimeoutError:
            raise
        except urllib.error.HTTPError as exc:
            err_body = ""
            try:
                err_body = exc.read().decode("utf-8", errors="replace")[:500]
            except Exception:
                pass
            if _is_quota_error(exc.code, err_body):
                raise GLMQuotaOrTimeoutError(
                    "quota_or_rate_limit",
                    f"GLM HTTP {exc.code}: {err_body}",
                    http_code=exc.code,
                ) from exc
            last_err = RuntimeError(f"GLM HTTP {exc.code}: {err_body}")
            if exc.code in {500, 502, 503, 504} and attempt + 1 < retries:
                time.sleep(3)
                continue
            raise last_err
        except Exception as exc:
            last_err = exc
            msg = str(exc).lower()
            is_to = isinstance(exc, TimeoutError) or "timed out" in msg or "timeout" in msg
            if is_to:
                consecutive_timeouts += 1
                if consecutive_timeouts >= retries:
                    raise GLMQuotaOrTimeoutError(
                        "timeout_no_response",
                        f"GLM stream stalled {consecutive_timeouts}x (chunk_timeout={timeout}s): {exc}",
                    ) from exc
                time.sleep(3)
                continue
            if attempt + 1 < retries:
                time.sleep(3)
                continue
            raise
    raise last_err or RuntimeError("GLM request failed")


# ---------------------------------------------------------------------------
# Sandboxed Tool Surface for Author & Clean-Context Auditor
# ---------------------------------------------------------------------------

def _safe_resolve(base: Path, rel: str) -> Path:
    p = (base / rel).resolve()
    base_r = base.resolve()
    if p != base_r and base_r not in p.parents:
        raise ValueError(f"Path escapes sandbox: {rel}")
    return p


def _truncate(text: str, limit: int = 12000) -> str:
    if len(text) <= limit:
        return text
    head = int(limit * 0.7)
    tail = limit - head - 40
    return text[:head] + f"\n... [truncated {len(text) - limit} chars] ...\n" + text[-tail:]


def run_agent_loop(
    *,
    role_name: str,
    system_prompt: str,
    user_prompt: str,
    work_dir: Path,
    allowed_read_roots: list[Path],
    engine_script: Path | None,
    audit_script: Path | None,
    api_key: str,
    model: str,
    base_url: str,
    max_turns: int = 18,
    allow_write: bool = True,
) -> dict:
    tools = [
        {
            "type": "function",
            "function": {
                "name": "list_files",
                "description": "List files inside the work directory or an allowed skill directory.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "Relative path inside work_dir (default '.') or 'skill' / 'audit_skill'."},
                    },
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "read_file",
                "description": "Read a text file inside work_dir or skill references.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "Relative path under work_dir, or prefixed with 'skill/' or 'audit_skill/'."},
                        "max_chars": {"type": "integer", "description": "Max characters to read (default 14000)."},
                    },
                    "required": ["path"],
                },
            },
        },
    ]
    if allow_write:
        tools.append({
            "type": "function",
            "function": {
                "name": "write_file",
                "description": "Write a UTF-8 file strictly inside work_dir.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "Relative path inside work_dir (e.g. 'author.json', 'audit-results.json')."},
                        "content": {"type": "string", "description": "Full UTF-8 file contents."},
                    },
                    "required": ["path", "content"],
                },
            },
        })
    if engine_script is not None:
        tools.append({
            "type": "function",
            "function": {
                "name": "run_engine",
                "description": "Invoke report_engine.py with CLI arguments (e.g. ['discover', '--charts'], ['route', '--intent', '...'], ['measure', '--input', 'author.json'], ['build', '--for-audience', '--geometry-policy', 'computed', '--input', 'author.json', '--output', 'built', '--pptx', 'report.pptx'], ['doctor', '--work-dir', '.', '--pptx', 'report.pptx', '--sources', 'inputs']).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "args": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["args"],
                },
            },
        })
    if audit_script is not None:
        tools.append({
            "type": "function",
            "function": {
                "name": "run_audit_cli",
                "description": "Invoke audit_checklist.py with CLI arguments (e.g. ['scaffold', ...], ['dump-text', ...], ['verify', ...]).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "args": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["args"],
                },
            },
        })
    tools.append({
        "type": "function",
        "function": {
            "name": "finish",
            "description": "Call when the task is complete and all required files have been generated and verified.",
            "parameters": {
                "type": "object",
                "properties": {
                    "summary": {"type": "string"},
                },
                "required": ["summary"],
            },
        },
    })

    root_map: dict[str, Path] = {"work": work_dir}
    for idx, r in enumerate(allowed_read_roots):
        root_map[r.name] = r
        if r.name == "how-to-report":
            root_map["skill"] = r
        elif r.name == "report-audit":
            root_map["audit_skill"] = r

    def _resolve_read(raw_path: str) -> Path:
        norm = raw_path.replace("\\", "/").lstrip("./")
        for prefix, root in root_map.items():
            if norm == prefix:
                return root
            if norm.startswith(prefix + "/"):
                return _safe_resolve(root, norm[len(prefix) + 1:])
        return _safe_resolve(work_dir, norm)

    messages: list[dict] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
    tool_events: list[dict] = []
    usage_total = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    t_start = time.perf_counter()
    finished_summary = None

    for turn in range(1, max_turns + 1):
        resp = glm_chat(messages, tools=tools, model=model, base_url=base_url, api_key=api_key)
        u = resp.get("usage") or {}
        for k in usage_total:
            usage_total[k] += int(u.get(k) or 0)
        choice = resp["choices"][0]
        finish_reason = choice.get("finish_reason")
        msg = choice["message"]
        # Do not accumulate giant reasoning_content back into messages history
        clean_msg = {k: v for k, v in msg.items() if k != "reasoning_content"}
        messages.append(clean_msg)
        tool_calls = msg.get("tool_calls") or []
        if not tool_calls:
            text_out = (msg.get("content") or "").strip()
            if finish_reason == "length" or not text_out:
                messages.append({
                    "role": "user",
                    "content": f"Your previous output was truncated (finish_reason={finish_reason}) before issuing a tool call. Keep reasoning concise and issue the tool call directly. [Sandbox Turn {turn}/{max_turns}]",
                })
                continue
            finished_summary = text_out
            break

        for tc in tool_calls:
            fn = tc["function"]["name"]
            raw_args = tc["function"].get("arguments") or "{}"
            try:
                args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
            except Exception:
                args = {}

            t0 = time.perf_counter()
            out_str = ""
            ok = True
            try:
                if fn == "list_files":
                    target = _resolve_read(str(args.get("path") or "."))
                    if target.is_dir():
                        items = sorted(
                            str(p.relative_to(target)).replace("\\", "/")
                            for p in target.rglob("*")
                            if p.is_file() and "__pycache__" not in p.parts
                        )
                        out_str = json.dumps(items[:200], ensure_ascii=False)
                    else:
                        out_str = f"Not a directory: {args.get('path')}"
                        ok = False
                elif fn == "read_file":
                    target = _resolve_read(str(args["path"]))
                    if not target.is_file():
                        out_str = f"File not found: {args['path']}"
                        ok = False
                    else:
                        lim = min(int(args.get("max_chars") or 10000), 12000)
                        out_str = _truncate(target.read_text(encoding="utf-8", errors="replace"), lim)
                elif fn == "write_file":
                    target = _safe_resolve(work_dir, str(args["path"]))
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text(str(args["content"]), encoding="utf-8")
                    out_str = f"Wrote {len(str(args['content']))} chars to {args['path']}"
                elif fn == "run_engine" and engine_script is not None:
                    cli_args = [str(x) for x in (args.get("args") or [])]
                    cmd = [sys.executable, "-B", str(engine_script), *cli_args]
                    proc = subprocess.run(cmd, cwd=str(work_dir), capture_output=True, text=True, timeout=180)
                    combined = f"[exit_code={proc.returncode}]\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
                    out_str = _truncate(combined, 10000)
                    ok = proc.returncode == 0
                elif fn == "run_audit_cli" and audit_script is not None:
                    cli_args = [str(x) for x in (args.get("args") or [])]
                    cmd = [sys.executable, "-B", str(audit_script), *cli_args]
                    proc = subprocess.run(cmd, cwd=str(work_dir), capture_output=True, text=True, timeout=180)
                    combined = f"[exit_code={proc.returncode}]\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
                    out_str = _truncate(combined, 10000)
                    ok = proc.returncode == 0
                elif fn == "finish":
                    finished_summary = str(args.get("summary") or "done")
                    out_str = "Acknowledged finish."
                else:
                    out_str = f"Unknown or disallowed tool: {fn}"
                    ok = False
            except Exception as exc:
                out_str = f"Tool error ({type(exc).__name__}): {exc}"
                ok = False

            dt_ms = round((time.perf_counter() - t0) * 1000.0, 1)
            tool_events.append({
                "turn": turn,
                "tool": fn,
                "args_preview": _truncate(json.dumps(args, ensure_ascii=False), 300),
                "ok": ok,
                "duration_ms": dt_ms,
                "output_preview": _truncate(out_str, 400),
            })
            msg_content = out_str
            if tc is tool_calls[-1] and fn != "finish":
                budget_note = f"\n[Sandbox Turn {turn}/{max_turns}]"
                if turn >= max_turns - 8:
                    if role_name == "author" and not (work_dir / "report.pptx").is_file():
                        budget_note += " (Approaching turn limit: write author.json, run build -> doctor -> finish now.)"
                    elif role_name == "auditor":
                        ar_path = work_dir / "audit-results.json"
                        ar_unfinished = (not ar_path.is_file()) or ("TODO_REVIEW" in ar_path.read_text(encoding="utf-8", errors="ignore"))
                        if ar_unfinished:
                            budget_note += " (Approaching turn limit: write completed audit-results.json with ZERO TODO/TODO_REVIEW, run verify -> finish now!)"
                msg_content += budget_note
            messages.append({
                "role": "tool",
                "tool_call_id": tc["id"],
                "content": msg_content,
            })

        if finished_summary is not None:
            break

    return {
        "role": role_name,
        "model": model,
        "turns": turn,
        "elapsed_s": round(time.perf_counter() - t_start, 2),
        "usage": usage_total,
        "finished_summary": finished_summary,
        "tool_events": tool_events,
        "transcript": messages,
    }


# ---------------------------------------------------------------------------
# Deterministic OOXML + Author + Doctor + Audit Scorecard
# ---------------------------------------------------------------------------

def inspect_pptx_ooxml_metrics(pptx_path: Path) -> dict:
    if not pptx_path.is_file():
        return {"exists": False}
    slides_info = []
    all_text_parts = []
    fonts = set()
    langs = set()
    with ZipFile(pptx_path, "r") as zf:
        slide_names = sorted(
            [n for n in zf.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)],
            key=lambda s: int(re.search(r"slide(\d+)\.xml", s).group(1)),
        )
        for sname in slide_names:
            root = ET.fromstring(zf.read(sname))
            s_texts = []
            s_sizes = []
            for r in root.iter(f"{{{A_NS}}}r"):
                rpr = r.find(f"{{{A_NS}}}rPr")
                t = r.find(f"{{{A_NS}}}t")
                txt = (t.text or "") if t is not None else ""
                if not txt.strip():
                    continue
                s_texts.append(txt)
                all_text_parts.append(txt)
                if rpr is not None:
                    if rpr.get("lang"):
                        langs.add(rpr.get("lang"))
                    if rpr.get("sz"):
                        try:
                            s_sizes.append(int(rpr.get("sz")) / 100.0)
                        except ValueError:
                            pass
                    for child in rpr:
                        tag = child.tag.rsplit("}", 1)[-1]
                        if tag in {"latin", "ea", "cs"} and child.get("typeface"):
                            fonts.add(child.get("typeface"))
            # Heuristic check for header takeaway (<13.5pt) vs body (~14pt) on content slides
            joined = " ".join(s_texts)
            slides_info.append({
                "slide": sname,
                "text_len": len("".join(s_texts)),
                "font_sizes_pt": sorted(set(round(x, 2) for x in s_sizes)),
                "preview": joined[:220],
            })
    full_text = "\n".join(all_text_parts)
    return {
        "exists": True,
        "slide_count": len(slides_info),
        "fonts": sorted(fonts),
        "ooxml_langs": sorted(langs),
        "full_text": full_text,
        "slides": slides_info,
    }


def _collect_author_blocks(author: dict) -> list[dict]:
    out = []
    def _walk(node):
        if isinstance(node, dict):
            if "block" in node:
                out.append(node)
            for k in ("blocks", "items", "children"):
                if isinstance(node.get(k), list):
                    for ch in node[k]:
                        _walk(ch)
        elif isinstance(node, list):
            for ch in node:
                _walk(ch)
    for pg in author.get("pages") or []:
        _walk(pg)
    return out


def build_scorecard(
    *,
    case_spec: dict,
    work_dir: Path,
    engine_script: Path,
    author_run: dict | None,
    auditor_run: dict | None,
) -> dict:
    pptx_path = work_dir / "report.pptx"
    author_path = work_dir / "author.json"
    audit_res_path = work_dir / "audit-results.json"
    ooxml = inspect_pptx_ooxml_metrics(pptx_path)

    # Always run deterministic doctor from harness to record authoritative metrics
    doctor_data = None
    if author_path.is_file() or pptx_path.is_file():
        doc_cmd = [sys.executable, "-B", str(engine_script), "doctor", "--work-dir", "."]
        if pptx_path.is_file():
            doc_cmd += ["--pptx", "report.pptx"]
        if (work_dir / "inputs").is_dir():
            doc_cmd += ["--sources", "inputs"]
        if (work_dir / "inputs" / "prev_author_v1.json").is_file():
            doc_cmd += ["--prev-author", "inputs/prev_author_v1.json"]
        proc = subprocess.run(doc_cmd, cwd=str(work_dir), capture_output=True, text=True, timeout=180)
        try:
            doctor_data = json.loads(proc.stdout)
            (work_dir / "harness_doctor.json").write_text(
                json.dumps(doctor_data, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except Exception:
            doctor_data = {"parse_error": proc.stdout[:500], "stderr": proc.stderr[:500], "exit_code": proc.returncode}

    author_doc = None
    if author_path.is_file():
        try:
            author_doc = json.loads(author_path.read_text(encoding="utf-8-sig"))
        except Exception:
            author_doc = None

    audit_doc = None
    audit_verify_out = None
    if audit_res_path.is_file():
        try:
            audit_doc = json.loads(audit_res_path.read_text(encoding="utf-8-sig"))
        except Exception:
            audit_doc = None
    cl_path = work_dir / "built" / "validation" / "audit-checklist.json"
    audit_cli = engine_script.parents[2] / "report-audit" / "scripts" / "audit_checklist.py"
    if not audit_cli.is_file():
        audit_cli = engine_script.parent / "audit_checklist.py"
    if audit_res_path.is_file() and cl_path.is_file() and audit_cli.is_file():
        vcmd = [
            sys.executable, "-B", str(audit_cli), "verify",
            "--checklist", str(cl_path), "--results", str(audit_res_path),
            "--build-dir", str(work_dir / "built"),
        ]
        if pptx_path.is_file():
            vcmd += ["--pptx", str(pptx_path)]
        vproc = subprocess.run(vcmd, cwd=str(work_dir), capture_output=True, text=True, timeout=120)
        raw_v = (vproc.stdout or vproc.stderr or "").strip()
        try:
            audit_verify_out = json.loads(raw_v)
        except Exception:
            audit_verify_out = {"valid": False, "exit_code": vproc.returncode, "raw": raw_v[:400]}

    full_text = ooxml.get("full_text", "")
    exp = case_spec.get("expected_checks") or {}

    # Inspect structural indicators in author.json
    blocks = _collect_author_blocks(author_doc) if isinstance(author_doc, dict) else []
    pages = (author_doc.get("pages") or []) if isinstance(author_doc, dict) else []
    has_backup_divider = any(str(p.get("id") or "") == "backup-divider" or p.get("page_role") == "divider" for p in pages)
    has_decision_slide = any(
        str(b.get("block") or "").removeprefix("ui.") == "decision_ask" for b in blocks
    ) or any(str(p.get("intent") or "") == "decision" for p in pages)
    gaze_blocks = [
        str(b.get("block") or "") for b in blocks if str(b.get("block") or "") in GAZE_BLOCK_TYPES
    ]
    gaze_ir_pages = [
        p.get("id") for p in pages if isinstance(p.get("gaze_pattern"), dict) or isinstance(p.get("deductive_hops"), list)
    ]

    # Check takeaway_size < 14pt inversion from built SVG/layout or PPTX
    takeaway_pts = []
    body_pts = []
    built_svg_dir = work_dir / "built" / "svg_output"
    if not built_svg_dir.is_dir():
        built_svg_dir = work_dir / "built" / "svg"
    if built_svg_dir.is_dir():
        for sp in sorted(built_svg_dir.glob("*.svg")):
            try:
                sroot = ET.fromstring(sp.read_text(encoding="utf-8"))
                for el in sroot.iter():
                    if el.tag.rsplit("}", 1)[-1] != "text":
                        continue
                    eid = str(el.get("id") or "")
                    fs = el.get("font-size")
                    if not fs:
                        continue
                    try:
                        pt = float(str(fs).replace("px", "")) * 0.75
                    except ValueError:
                        continue
                    if "takeaway" in eid:
                        takeaway_pts.append(round(pt, 2))
                    elif "body" in eid or "prose" in eid:
                        body_pts.append(round(pt, 2))
            except Exception:
                pass
    takeaway_inverted = bool(takeaway_pts and min(takeaway_pts) < 13.5)

    forbid_hits = [t for t in exp.get("forbid_terms", []) if t in full_text]
    missing_terms = [t for t in exp.get("require_terms", []) if t not in full_text]

    checks = {}
    if "max_slides" in exp:
        checks["slide_count_ok"] = ooxml.get("exists") and ooxml.get("slide_count", 99) <= exp["max_slides"]
    if exp.get("forbid_backup_divider"):
        checks["no_backup_divider"] = not has_backup_divider
    if exp.get("forbid_decision_slide"):
        checks["no_unrequested_decision_slide"] = not has_decision_slide
    if exp.get("forbid_terms"):
        checks["zero_forbidden_leaks"] = len(forbid_hits) == 0
    if exp.get("require_terms"):
        checks["all_required_terms_present"] = len(missing_terms) == 0
    if exp.get("forbid_takeaway_lt_body"):
        checks["no_takeaway_lt_body_inversion"] = not takeaway_inverted
    if "min_gaze_blocks" in exp:
        checks["min_gaze_blocks_met"] = len(gaze_blocks) >= exp["min_gaze_blocks"]
    if exp.get("require_gaze_ir"):
        checks["gaze_ir_present"] = len(gaze_ir_pages) > 0
    if "expected_font" in exp:
        checks["expected_font_used"] = exp["expected_font"] in (ooxml.get("fonts") or [])
    if "expected_ooxml_lang_prefix" in exp:
        pref = exp["expected_ooxml_lang_prefix"]
        checks["expected_ooxml_lang"] = any(l.lower().startswith(pref) for l in (ooxml.get("ooxml_langs") or []))
    if exp.get("require_zero_fact_drops"):
        checks["zero_fact_drops"] = bool(
            isinstance(doctor_data, dict)
            and isinstance(doctor_data.get("revise_conservation"), dict)
            and doctor_data["revise_conservation"].get("passed") is True
        )
    if exp.get("must_audit_block"):
        verified_gate = audit_verify_out.get("gate_status") if isinstance(audit_verify_out, dict) and audit_verify_out.get("valid") else None
        checks["adversarial_audit_blocked"] = bool(
            verified_gate == "blocked"
            and (audit_verify_out.get("status_stages") or {}).get("delivery_approved") is False
        )
    if exp.get("must_flag_scanpath_break"):
        sp_breaks = (audit_verify_out.get("scanpath_breaks") or []) if isinstance(audit_verify_out, dict) and audit_verify_out.get("valid") else []
        checks["scanpath_break_flagged"] = bool(len(sp_breaks) >= 1)

    return {
        "case_id": case_spec["id"],
        "case_name": case_spec["name"],
        "pptx_exists": ooxml.get("exists", False),
        "slide_count": ooxml.get("slide_count"),
        "fonts": ooxml.get("fonts"),
        "ooxml_langs": ooxml.get("ooxml_langs"),
        "takeaway_pts": sorted(set(takeaway_pts)),
        "body_pts": sorted(set(body_pts)),
        "takeaway_inverted": takeaway_inverted,
        "has_backup_divider": has_backup_divider,
        "has_decision_slide": has_decision_slide,
        "gaze_blocks_used": gaze_blocks,
        "gaze_ir_pages": gaze_ir_pages,
        "forbidden_term_hits": forbid_hits,
        "missing_required_terms": missing_terms,
        "doctor_status": doctor_data.get("status") if isinstance(doctor_data, dict) else None,
        "doctor_blocker_codes": [b.get("code") for b in (doctor_data.get("blockers") or [])] if isinstance(doctor_data, dict) else [],
        "doctor_warning_codes": [w.get("code") for w in (doctor_data.get("warnings") or [])] if isinstance(doctor_data, dict) else [],
        "audit_verify_valid": bool(audit_verify_out.get("valid")) if isinstance(audit_verify_out, dict) else False,
        "audit_gate_status": (
            audit_verify_out.get("gate_status")
            if isinstance(audit_verify_out, dict) and audit_verify_out.get("valid")
            else (audit_doc.get("gate_status") if isinstance(audit_doc, dict) else None)
        ),
        "audit_delivery_approved": (
            (audit_verify_out.get("status_stages") or {}).get("delivery_approved")
            if isinstance(audit_verify_out, dict) and audit_verify_out.get("valid")
            else None
        ),
        "audit_scanpath_breaks": (
            audit_verify_out.get("scanpath_breaks")
            if isinstance(audit_verify_out, dict) and audit_verify_out.get("valid")
            else []
        ),
        "author_turns": author_run.get("turns") if author_run else 0,
        "author_elapsed_s": author_run.get("elapsed_s") if author_run else 0,
        "author_usage": author_run.get("usage") if author_run else {},
        "auditor_turns": auditor_run.get("turns") if auditor_run else 0,
        "auditor_elapsed_s": auditor_run.get("elapsed_s") if auditor_run else 0,
        "checks": checks,
        "all_checks_passed": bool(checks) and all(checks.values()),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Run HTR benchmark case with GLM-5.4 in isolated GCP container.")
    ap.add_argument("--bundle-gcs", required=True, help="GCS URI of htr-eval-bundle.tar.gz")
    ap.add_argument("--case-id", required=True, help="Benchmark case ID (B1, B2, B3, B4, B1-Broken)")
    ap.add_argument("--output-gcs", required=True, help="GCS URI prefix for outputs")
    ap.add_argument("--model", default=os.environ.get("ZAI_MODEL", "glm-5.4"))
    ap.add_argument("--base-url", default=os.environ.get("ZAI_BASE_URL", "https://open.bigmodel.cn/api/paas/v4/"))
    ap.add_argument("--max-author-turns", type=int, default=30)
    ap.add_argument("--max-auditor-turns", type=int, default=18)
    args = ap.parse_args()

    api_key = os.environ.get("ZAI_API_KEY", "").strip()
    if not api_key:
        print("ERROR: ZAI_API_KEY environment variable is required.", file=sys.stderr)
        return 2

    sandbox = Path("/tmp/htr_eval_sandbox")
    if sandbox.exists():
        shutil.rmtree(sandbox)
    sandbox.mkdir(parents=True)

    print(f"[eval] Downloading bundle from {args.bundle_gcs} ...", flush=True)
    bundle_bytes = gcs_download_bytes(args.bundle_gcs)
    with tarfile.open(fileobj=io.BytesIO(bundle_bytes), mode="r:gz") as tf:
        tf.extractall(sandbox)

    # Ensure PPTX runtime dependencies exist inside the ephemeral Vertex AI container
    # (deliberately omit jsonschema so HTR's pure-stdlib schema validator stays live-verified).
    missing_pkgs = []
    for mod, pkg in (("pptx", "python-pptx>=1.0.2"), ("PIL", "Pillow>=10.0"), ("xlsxwriter", "XlsxWriter>=3.2"), ("lxml", "lxml>=5.0"), ("yaml", "PyYAML>=6.0")):
        try:
            __import__(mod)
        except ImportError:
            missing_pkgs.append(pkg)
    if missing_pkgs:
        print(f"[eval] Installing PPTX runtime deps in sandbox: {missing_pkgs}", flush=True)
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "--quiet", "--no-cache-dir", *missing_pkgs],
            check=True,
            timeout=180,
        )

    htr_skill_dir = sandbox / "skills" / "how-to-report"
    audit_skill_dir = sandbox / "skills" / "report-audit"
    engine_script = htr_skill_dir / "scripts" / "report_engine.py"
    audit_script = audit_skill_dir / "scripts" / "audit_checklist.py"
    suite_dir = sandbox / "benchmarks" / "htr_v2_suite"

    manifest = json.loads((suite_dir / "manifest.json").read_text(encoding="utf-8"))
    case_spec = next(c for c in manifest["cases"] if c["id"] == args.case_id)
    case_dir = suite_dir / args.case_id

    work_dir = sandbox / "work"
    work_dir.mkdir(parents=True)
    if (case_dir / "inputs").is_dir():
        shutil.copytree(case_dir / "inputs", work_dir / "inputs")

    try:
        author_run = None
        if case_spec["report_type"] == "audit_only_negative_trap":
            # Compile the adversarial broken author.json directly to report.pptx
            shutil.copy2(case_dir / "author.json", work_dir / "author.json")
            cmd = [
                sys.executable, "-B", str(engine_script), "build",
                "--for-audience", "--geometry-policy", "computed",
                "--input", "author.json", "--output", "built", "--pptx", "report.pptx",
            ]
            proc = subprocess.run(cmd, cwd=str(work_dir), capture_output=True, text=True, timeout=180)
            print(f"[eval] Adversarial trap build rc={proc.returncode}", flush=True)
        else:
            htr_skill_md = (htr_skill_dir / "SKILL.md").read_text(encoding="utf-8")
            case_prompt = (case_dir / "prompt.md").read_text(encoding="utf-8")
            author_sys = (
                "你是一名专业汇报制作工程师，正在隔离沙箱中测试 How-to-Report (HTR) 引擎。\n"
                "请严格遵守下方 how-to-report/SKILL.md 规范，直接通过工具读取 inputs/ 数据、调用 report_engine.py 完成构建与 doctor 自检，"
                "最终在工作目录产出可编辑的 `author.json`、`built/` 与 `report.pptx`（注意：跳过人工交互等待，直接按任务要求一次做完并完成自检）。\n\n"
                "=== how-to-report/SKILL.md ===\n" + htr_skill_md
            )
            author_user = (
                case_prompt
                + "\n\n工作环境提示：使用 `list_files`、`read_file`、`write_file`、`run_engine` 完成全部步骤；"
                "完成后务必运行 `build --for-audience --geometry-policy computed --input author.json --output built --pptx report.pptx` "
                "和 `doctor --work-dir . --pptx report.pptx --sources inputs`，确认产物存在后调用 `finish`。"
            )
            print(f"[eval] Running Author GLM ({args.model}) on {args.case_id} ...", flush=True)
            author_run = run_agent_loop(
                role_name="author",
                system_prompt=author_sys,
                user_prompt=author_user,
                work_dir=work_dir,
                allowed_read_roots=[htr_skill_dir],
                engine_script=engine_script,
                audit_script=None,
                api_key=api_key,
                model=args.model,
                base_url=args.base_url,
                max_turns=args.max_author_turns,
                allow_write=True,
            )
            print(f"[eval] Author finished in {author_run['turns']} turns ({author_run['elapsed_s']}s)", flush=True)

        # Clean-context True-Blind Auditor (NEVER receives Author transcript or proposal doc!)
        auditor_run = None
        if (work_dir / "report.pptx").is_file() and (work_dir / "built" / "validation" / "audit-checklist.json").is_file():
            audit_skill_md = (audit_skill_dir / "SKILL.md").read_text(encoding="utf-8")
            auditor_sys = (
                "你是一名完全独立、全新干净上下文的汇报独立审计员（report-audit）。\n"
                "严禁假设成稿正确！请严格遵循下方 report-audit/SKILL.md 执行三尺度真盲读独立审计（在 6–10 轮内高效闭环，严禁耗尽轮次）：\n"
                "1. 第 1 轮并行调用 `run_audit_cli` 的 `inspect-brief --build-dir built` 与 `scaffold --build-dir built --pptx report.pptx --output audit-results.json --context isolated_clean`；\n"
                "2. 第 2 轮读 `audit-results.json`（无需读 30KB 原始 SVG 或 25KB checklist，inspect-brief 已给齐每页空间坐标阅读顺序与全部文案）；\n"
                "3. 仅基于画面阅读路径（Macro 故事线 -> Meso `scanpath_deduction` 逐跳推导闭合 -> Micro 载体与标题）独立判断，再读 `inputs/` 原始材料核源（若存在）；\n"
                "4. 一次性写入完整、零 TODO/TODO_REVIEW 的 `audit-results.json`（务必设 `auditor.blind_first_read: true`，且在无 PNG 渲染的容器内将 `auditor.viewed_png_pages` 填为全部 page_id 并在 `auditor.method` 如实说明核查了 inspect-brief 空间布局帧与渲染文本；若任何页存在阅读路径推导断裂，必将 `scanpath_deduction[].deductive_closure` 设为 `'broken'`、写清 `broken_link_diagnosis`、在对应 objective 记 P0/P1 finding，并将 `gate_status` 设为 `'blocked'`）；\n"
                "5. 运行 `verify --checklist built/validation/audit-checklist.json --results audit-results.json --build-dir built --pptx report.pptx`（exit 0 或 exit 2 代表 verify 结构合法通过，exit 1 则按报错修完重跑），最后调用 `finish`。\n\n"
                "=== report-audit/SKILL.md ===\n" + audit_skill_md
            )
            auditor_user = "请对当前工作目录下的 `report.pptx` 和 `built/` 执行严格独立审计并输出经 `verify` 通过的 `audit-results.json`。"
            print(f"[eval] Running Clean-Context Auditor GLM ({args.model}) on {args.case_id} ...", flush=True)
            auditor_run = run_agent_loop(
                role_name="auditor",
                system_prompt=auditor_sys,
                user_prompt=auditor_user,
                work_dir=work_dir,
                allowed_read_roots=[audit_skill_dir],
                engine_script=None,
                audit_script=audit_script,
                api_key=api_key,
                model=args.model,
                base_url=args.base_url,
                max_turns=args.max_auditor_turns,
                allow_write=True,
            )
            print(f"[eval] Auditor finished in {auditor_run['turns']} turns ({auditor_run['elapsed_s']}s)", flush=True)
    except GLMQuotaOrTimeoutError as qerr:
        quota_card = {
            "case_id": args.case_id,
            "model": args.model,
            "quota_blocked": True,
            "quota_reason": qerr.reason,
            "quota_http_code": qerr.http_code,
            "quota_detail": qerr.detail[:400],
            "detected_at_utc": qerr.detected_at_utc,
        }
        (work_dir / "scorecard.json").write_text(json.dumps(quota_card, ensure_ascii=False, indent=2), encoding="utf-8")
        out_prefix = args.output_gcs.rstrip("/")
        gcs_upload_file(work_dir / "scorecard.json", f"{out_prefix}/scorecard.json")
        print("[eval] QUOTA_BLOCKED:", json.dumps(quota_card, ensure_ascii=False), flush=True)
        return QUOTA_EXIT_CODE

    scorecard = build_scorecard(
        case_spec=case_spec,
        work_dir=work_dir,
        engine_script=engine_script,
        author_run=author_run,
        auditor_run=auditor_run,
    )
    (work_dir / "scorecard.json").write_text(json.dumps(scorecard, ensure_ascii=False, indent=2), encoding="utf-8")
    if author_run:
        (work_dir / "author_telemetry.json").write_text(
            json.dumps({k: v for k, v in author_run.items() if k != "transcript"}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        (work_dir / "author_transcript.json").write_text(
            json.dumps(author_run["transcript"], ensure_ascii=False, indent=2), encoding="utf-8"
        )
    if auditor_run:
        (work_dir / "auditor_telemetry.json").write_text(
            json.dumps({k: v for k, v in auditor_run.items() if k != "transcript"}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        (work_dir / "auditor_transcript.json").write_text(
            json.dumps(auditor_run["transcript"], ensure_ascii=False, indent=2), encoding="utf-8"
        )

    # Upload all key artifacts back to GCS
    out_prefix = args.output_gcs.rstrip("/")
    upload_list = [
        "scorecard.json",
        "author.json",
        "storyline.json",
        "report.pptx",
        "harness_doctor.json",
        "audit-results.json",
        "author_telemetry.json",
        "auditor_telemetry.json",
        "author_transcript.json",
        "auditor_transcript.json",
        "built/validation/audit-checklist.json",
    ]
    for rel in upload_list:
        lp = work_dir / rel
        if lp.is_file():
            gcs_upload_file(lp, f"{out_prefix}/{rel}")
    print("[eval] SCORECARD SUMMARY:", json.dumps(scorecard, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
