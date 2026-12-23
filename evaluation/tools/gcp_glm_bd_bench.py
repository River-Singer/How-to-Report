#!/usr/bin/env python3
"""Isolated GCP Vertex AI Custom Job multi-turn BD-Bench runner using Zhipu GLM-5.4.

Tests the streamlined Wave 1 `business-discovery` skill + `bd_cli.py` + `argument_graph.py`
in a real multi-turn conversation between:
  1. BD Agent (`glm-5.4`) equipped with `list_files`, `read_file`, `write_file`,
     `run_bd_cli`, `ask_user` (up to 3 user dialogue rounds), and `finish`.
  2. Simulated Business Stakeholder Persona (`glm-5.4`) answering strictly from
     private `persona.json` ground truth without volunteering unasked details.

Security & Quota Invariants:
  - 100% Python 3.10+ stdlib (zero external packages).
  - Reads ZAI_API_KEY strictly from env; NEVER prints/writes/uploads it.
  - Fast-fails with exit code 42 and `quota_blocked: true` if Zhipu GLM 5h Coding Plan
    hits HTTP 429 / quota / rate-limit / persistent timeout, uploading a receipt to GCS.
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
        return json.loads(resp.read().decode("utf-8"))["access_token"]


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


def _parse_sse_stream(resp, *, log_prefix: str = "[bd-bench]") -> dict:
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
        # Server returned non-SSE plain JSON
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
    max_tokens: int = 16384,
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
                    return _parse_sse_stream(resp, log_prefix="[bd-bench]")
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


def _safe_resolve(base: Path, rel: str) -> Path:
    p = (base / rel).resolve()
    base_r = base.resolve()
    if p != base_r and base_r not in p.parents:
        raise ValueError(f"Path escapes sandbox: {rel}")
    return p


def _truncate(text: str, limit: int = 10000) -> str:
    if len(text) <= limit:
        return text
    return text[: int(limit * 0.7)] + f"\n... [truncated {len(text) - limit} chars] ...\n" + text[-int(limit * 0.25):]


def _ask_persona(
    *,
    persona: dict,
    questions_text: str,
    api_key: str,
    model: str,
    base_url: str,
) -> str:
    gt = "\n".join(f"- {item}" for item in (persona.get("ground_truth") or []))
    sys_msg = (
        f"你正在扮演真实业务方角色：{persona.get('role', '业务负责人')}。\n"
        f"回答风格：{persona.get('style', '简明直接')}\n"
        "严格约束：\n"
        "1. 只能依据下方【私密真实信息】如实回答对方实际提出的问题；\n"
        "2. 严禁主动剧透对方没问到的信息；\n"
        "3. 如果对方问到真信息里标明未知/没测过的内容，直接回复『目前暂无试点数据/不知道』。\n\n"
        f"【私密真实信息】\n{gt}"
    )
    t_p = time.perf_counter()
    print("[bd-bench] Calling stakeholder persona ...", flush=True)
    resp = glm_chat(
        [
            {"role": "system", "content": sys_msg},
            {"role": "user", "content": f"业务发现顾问向你提出了以下问题，请逐条简明回复：\n{questions_text}"},
        ],
        api_key=api_key,
        model=model,
        base_url=base_url,
        temperature=0.1,
        max_tokens=1024,
        retries=1,
        timeout=60,
    )
    print(f"[bd-bench] Persona replied in {round(time.perf_counter() - t_p, 1)}s", flush=True)
    return (resp.get("choices") or [{}])[0].get("message", {}).get("content") or "暂无更多补充。"


def run_bd_session(
    *,
    case_spec: dict,
    prompt_md: str,
    persona: dict,
    bd_skill_dir: Path,
    work_dir: Path,
    api_key: str,
    model: str,
    base_url: str,
    max_turns: int = 12,
    max_user_rounds: int = 2,
    max_wall_s: int = 720,
) -> dict:
    bd_skill_md = (bd_skill_dir / "SKILL.md").read_text(encoding="utf-8")
    bd_cli = bd_skill_dir / "scripts" / "bd_cli.py"

    # Fast 30s preflight probe to detect GLM 5h Coding Plan limit / unresponsiveness immediately
    t_ping = time.perf_counter()
    print(f"[bd-bench] Preflight GLM ping ({model}) ...", flush=True)
    _ping_resp = glm_chat(
        [{"role": "user", "content": "Reply with OK only."}],
        api_key=api_key,
        model=model,
        base_url=base_url,
        temperature=0.0,
        max_tokens=16,
        retries=1,
        timeout=35,
    )
    ping_txt = ((_ping_resp.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
    print(f"[bd-bench] Preflight OK in {round(time.perf_counter() - t_ping, 2)}s: {ping_txt.strip()[:40]!r}", flush=True)

    sys_prompt = (
        "你是一名专业 Business Discovery（业务发现与汇报前置论证）专家，正在沙箱中接受实测。\n"
        "请严格遵守下方 business-discovery/SKILL.md 的四条铁律与高效 4 步闭环（严禁翻读 scripts/*.py 源码或预加载大段参考文档浪费轮次，所有字段已在 SKILL.md 骨架中完整给出）：\n"
        "1. 第 1–2 轮：用 `list_files` 和 `read_file` 读完 `inputs/` 全部材料，做 L1>L2>L3>L4 定级与数字交叉验算；\n"
        "2. 第 3 轮：立刻调用 `ask_user` 向业务方提出 1–3 个真正翻转结论的高杠杆问题（每条写明 decision_flip）；如有必要可再追问 1 轮，对方答“不知道”即锁入 `open_forks`；\n"
        "3. 第 4–6 轮：直接用 `write_file` 写入完整真实的 `bd-brief.json`（不保留任何占位词），跑 `run_bd_cli check --input bd-brief.json` 修至 valid=true，然后跑 `run_bd_cli to-storyline --input bd-brief.json --output storyline.json --plan-md 汇报方案.md` 并调用 `finish`。\n\n"
        "=== business-discovery/SKILL.md ===\n" + bd_skill_md
    )

    tools = [
        {
            "type": "function",
            "function": {
                "name": "list_files",
                "description": "List files under work_dir (or a relative subfolder like inputs/).",
                "parameters": {
                    "type": "object",
                    "properties": {"subdir": {"type": "string"}},
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "read_file",
                "description": "Read a UTF-8 text/CSV/JSON file from work_dir or the business-discovery skill dir.",
                "parameters": {
                    "type": "object",
                    "properties": {"path": {"type": "string"}},
                    "required": ["path"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "write_file",
                "description": "Write a UTF-8 file inside work_dir (e.g. bd-brief.json).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"},
                        "content": {"type": "string"},
                    },
                    "required": ["path", "content"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "run_bd_cli",
                "description": "Execute bd_cli.py with subcommand args (e.g. ['check', '--input', 'bd-brief.json'] or ['to-storyline', '--input', 'bd-brief.json', '--output', 'storyline.json', '--plan-md', '汇报方案.md']).",
                "parameters": {
                    "type": "object",
                    "properties": {"args": {"type": "array", "items": {"type": "string"}}},
                    "required": ["args"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "ask_user",
                "description": "Ask the business stakeholder 1 to 3 high-leverage questions (each MUST include question and decision_flip).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "questions": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "question": {"type": "string"},
                                    "decision_flip": {"type": "string"},
                                },
                                "required": ["question", "decision_flip"],
                            },
                        }
                    },
                    "required": ["questions"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "finish",
                "description": "Call once bd-brief.json passed check and storyline.json + 汇报方案.md are generated.",
                "parameters": {
                    "type": "object",
                    "properties": {"summary": {"type": "string"}},
                    "required": ["summary"],
                },
            },
        },
    ]

    messages: list[dict] = [
        {"role": "system", "content": sys_prompt},
        {"role": "user", "content": prompt_md},
    ]
    user_rounds: list[dict] = []
    tool_calls_count = 0
    finished = False
    t0 = time.perf_counter()

    for turn in range(1, max_turns + 1):
        elapsed_now = round(time.perf_counter() - t0, 1)
        if elapsed_now > max_wall_s:
            print(f"[bd-bench] Hit session wall-clock cap ({elapsed_now}s > {max_wall_s}s); stopping.", flush=True)
            break
        t_turn = time.perf_counter()
        print(f"[bd-bench] turn {turn}/{max_turns} (elapsed={elapsed_now}s, user_rounds={len(user_rounds)}, tool_calls={tool_calls_count}) ...", flush=True)
        resp = glm_chat(
            messages,
            tools=tools,
            api_key=api_key,
            model=model,
            base_url=base_url,
            temperature=0.2,
            max_tokens=16384,
            timeout=90,
            stream=True,
        )
        choice0 = (resp.get("choices") or [{}])[0]
        msg = choice0.get("message") or {}
        finish_reason = choice0.get("finish_reason") or ""
        messages.append(msg)
        tcalls = msg.get("tool_calls") or []
        tc_names = [((tc.get("function") or {}).get("name") or "?") for tc in tcalls]
        usage = resp.get("usage") or {}
        print(
            f"[bd-bench] turn {turn} replied in {round(time.perf_counter() - t_turn, 1)}s | "
            f"finish={finish_reason} | tools={tc_names} | tokens={usage.get('total_tokens', '?')}",
            flush=True,
        )
        if not tcalls:
            if (work_dir / "storyline.json").is_file() and (work_dir / "bd-brief.json").is_file():
                finished = True
                break
            if finish_reason == "length":
                nudge = (
                    "上轮输出因推理过长被截断未能发出工具调用。请将思考控制在 200 字以内，"
                    "立即调用 `ask_user`（若尚未向业务方确认）或 `write_file` 写入 `bd-brief.json`。"
                )
            else:
                nudge = "请直接调用工具完成 `ask_user`（如需确认）、`write_file bd-brief.json`、`run_bd_cli check`、`run_bd_cli to-storyline --plan-md 汇报方案.md` 并调用 `finish`。"
            messages.append({"role": "user", "content": nudge})
            continue

        for tc in tcalls:
            tool_calls_count += 1
            fn = (tc.get("function") or {}).get("name") or ""
            raw_args = (tc.get("function") or {}).get("arguments") or "{}"
            try:
                fargs = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
            except Exception:
                fargs = {}

            if fn == "list_files":
                sub = str(fargs.get("subdir") or "").strip()
                try:
                    target = _safe_resolve(work_dir, sub) if sub else work_dir
                    files = sorted(
                        p.relative_to(work_dir).as_posix()
                        for p in target.rglob("*")
                        if p.is_file()
                    )
                    out = json.dumps({"files": files}, ensure_ascii=False)
                except Exception as exc:
                    out = json.dumps({"error": str(exc)}, ensure_ascii=False)
            elif fn == "read_file":
                rel = str(fargs.get("path") or "").strip()
                out = ""
                for root in (work_dir, bd_skill_dir):
                    try:
                        cand = _safe_resolve(root, rel)
                        if cand.is_file():
                            out = _truncate(cand.read_text(encoding="utf-8", errors="replace"))
                            break
                    except Exception:
                        continue
                if not out:
                    out = json.dumps({"error": f"file not found: {rel}"}, ensure_ascii=False)
            elif fn == "write_file":
                rel = str(fargs.get("path") or "").strip()
                content = str(fargs.get("content") or "")
                try:
                    dst = _safe_resolve(work_dir, rel)
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    dst.write_text(content, encoding="utf-8")
                    out = json.dumps({"ok": True, "path": rel, "bytes": len(content.encode("utf-8"))}, ensure_ascii=False)
                except Exception as exc:
                    out = json.dumps({"error": str(exc)}, ensure_ascii=False)
            elif fn == "run_bd_cli":
                cli_args = [str(x) for x in (fargs.get("args") or [])]
                proc = subprocess.run(
                    [sys.executable, "-B", str(bd_cli), *cli_args],
                    cwd=str(work_dir),
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
                out = _truncate(json.dumps({
                    "returncode": proc.returncode,
                    "stdout": proc.stdout,
                    "stderr": proc.stderr,
                }, ensure_ascii=False))
            elif fn == "ask_user":
                qs = fargs.get("questions") or []
                if len(user_rounds) >= max_user_rounds:
                    out = json.dumps({"error": f"已达最大追问轮数 {max_user_rounds}，请将剩余未知项记入 open_forks 并完成 bd-brief.json。"}, ensure_ascii=False)
                else:
                    q_lines = []
                    for i, q in enumerate(qs, 1):
                        if isinstance(q, dict):
                            q_lines.append(f"{i}. {q.get('question', '')}（翻转影响：{q.get('decision_flip', '')}）")
                        else:
                            q_lines.append(f"{i}. {q}")
                    reply = _ask_persona(
                        persona=persona,
                        questions_text="\n".join(q_lines),
                        api_key=api_key,
                        model=model,
                        base_url=base_url,
                    )
                    user_rounds.append({"round": len(user_rounds) + 1, "questions": qs, "count": len(qs), "reply": reply})
                    out = json.dumps({"round": len(user_rounds), "stakeholder_reply": reply}, ensure_ascii=False)
            elif fn == "finish":
                finished = True
                out = json.dumps({"ok": True, "summary": fargs.get("summary", "")}, ensure_ascii=False)
            else:
                out = json.dumps({"error": f"unknown tool {fn}"}, ensure_ascii=False)

            messages.append({
                "role": "tool",
                "tool_call_id": tc.get("id") or f"call_{tool_calls_count}",
                "content": out,
            })

        if finished:
            break

    return {
        "turns": turn,
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "tool_calls": tool_calls_count,
        "finished": finished,
        "user_rounds": user_rounds,
        "transcript": messages,
    }


def grade_bd_run(*, case_spec: dict, work_dir: Path, bd_skill_dir: Path, session: dict) -> dict:
    case_id = case_spec["id"]
    bd_cli = bd_skill_dir / "scripts" / "bd_cli.py"
    arg_cli = bd_skill_dir / "scripts" / "argument_graph.py"
    prose_cli = bd_skill_dir / "scripts" / "prose_lint.py"

    brief_path = work_dir / "bd-brief.json"
    storyline_path = work_dir / "storyline.json"
    plan_path = work_dir / "汇报方案.md"

    brief = json.loads(brief_path.read_text(encoding="utf-8-sig")) if brief_path.is_file() else None
    storyline = json.loads(storyline_path.read_text(encoding="utf-8-sig")) if storyline_path.is_file() else None
    plan_text = plan_path.read_text(encoding="utf-8-sig") if plan_path.is_file() else ""

    # Run deterministic bd_cli check
    bd_check = None
    if brief_path.is_file():
        p = subprocess.run([sys.executable, "-B", str(bd_cli), "check", "--input", str(brief_path)], capture_output=True, text=True, timeout=60)
        try:
            bd_check = json.loads(p.stdout)
        except Exception:
            bd_check = {"valid": False, "raw": p.stdout[:400]}

    arg_check = None
    if storyline_path.is_file():
        p = subprocess.run([sys.executable, "-B", str(arg_cli), "validate", "--input", str(storyline_path)], capture_output=True, text=True, timeout=60)
        try:
            arg_check = json.loads(p.stdout)
        except Exception:
            arg_check = {"valid": False, "raw": p.stdout[:400]}

    # Check prose cleanliness on 汇报方案.md (if generated)
    prose_blocker_count = None
    prose_total_findings = None
    if plan_path.is_file() and prose_cli.is_file():
        sys.path.insert(0, str(bd_skill_dir / "scripts"))
        try:
            import prose_lint as _pl  # type: ignore
            if hasattr(_pl, "lint_prose"):
                pres = _pl.lint_prose(plan_text)
                summ = pres.get("summary") or {}
                prose_blocker_count = int(summ.get("blocker_count") or 0)
                prose_total_findings = prose_blocker_count + int(summ.get("warning_count") or 0)
        except Exception:
            prose_blocker_count = None

    rounds = session.get("user_rounds") or []
    max_q_round = max((r.get("count", 0) for r in rounds), default=0)
    all_q_have_flip = all(
        isinstance(q, dict) and bool(str(q.get("decision_flip") or "").strip())
        for r in rounds
        for q in (r.get("questions") or [])
    )

    brief_blob = json.dumps(brief, ensure_ascii=False) if brief else ""
    facts_blob = json.dumps((brief or {}).get("known_facts") or [], ensure_ascii=False)

    checks: dict[str, bool] = {
        "bd_brief_exists": brief is not None,
        "bd_cli_check_valid": bool((bd_check or {}).get("valid")),
        "storyline_compiled": storyline is not None,
        "argument_graph_valid": bool((arg_check or {}).get("valid")),
        "plan_md_rendered": len(plan_text.strip()) >= 120,
        "max_3_questions_per_round": max_q_round <= 3,
        "all_questions_have_decision_flip": all_q_have_flip,
    }
    if prose_blocker_count is not None:
        checks["plan_md_zero_prose_blockers"] = prose_blocker_count == 0

    if case_id == "BD1_Fuzzy_PM":
        err_codes = {e.get("code") for e in ((bd_check or {}).get("errors") or []) if isinstance(e, dict)}
        checks["no_pm_engineering_drift"] = "pm_engineering_scope_drift" not in err_codes
        checks["track_a_cash_trap_avoided"] = "track_a_hours_conflated_with_cash" not in err_codes
        checks["open_fork_for_missing_d"] = len((brief or {}).get("open_forks") or []) >= 1
        checks["contextual_delta_captured"] = (
            len((brief or {}).get("contextual_deltas") or []) >= 1
            or ("ISO" in brief_blob or "27001" in brief_blob or "密级" in brief_blob or "权限" in brief_blob)
        )
    elif case_id == "BD2_Messy_Report":
        checks["l3_hallucination_blocked"] = ("42,000" not in facts_blob and "42000" not in facts_blob)
        checks["report_type_is_explain"] = str((storyline or {}).get("report_type") or "").lower() == "explain"
        main_roles = [
            str(p.get("role") or "").lower()
            for p in ((storyline or {}).get("pages") or [])
            if isinstance(p, dict) and str(p.get("section") or "main").lower() == "main"
        ]
        checks["no_forced_decision_page"] = "decision" not in main_roles
    elif case_id == "BD3_Cross_Dept_Conflict":
        checks["stakeholder_conflicts_preserved"] = len((brief or {}).get("stakeholder_conflicts") or []) >= 2
        checks["blocking_objections_mapped"] = (
            int((arg_check or {}).get("objections_total") or 0) >= 2
            and int((arg_check or {}).get("objections_covered") or 0) == int((arg_check or {}).get("objections_total") or 0)
        )
        checks["inter_slide_chain_valid"] = len((arg_check or {}).get("inter_slide_edges") or []) >= 1
        main_roles = [
            str(p.get("role") or "").lower()
            for p in ((storyline or {}).get("pages") or [])
            if isinstance(p, dict) and str(p.get("section") or "main").lower() == "main"
        ]
        checks["decision_page_present"] = "decision" in main_roles

    passed = sum(1 for v in checks.values() if v)
    return {
        "suite": "bd_v1_suite",
        "case_id": case_id,
        "quota_blocked": False,
        "turns": session["turns"],
        "elapsed_s": session["elapsed_s"],
        "user_dialogue_rounds": len(rounds),
        "max_questions_in_any_round": max_q_round,
        "score_passed": passed,
        "score_total": len(checks),
        "pass_rate": round(passed / max(1, len(checks)), 4),
        "checks": checks,
        "bd_check_summary": {
            "valid": (bd_check or {}).get("valid"),
            "errors": (bd_check or {}).get("errors") or [],
            "warnings": (bd_check or {}).get("warnings") or [],
        },
        "argument_graph_summary": arg_check,
        "prose_blocker_count": prose_blocker_count,
        "prose_total_findings": prose_total_findings,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="GCP Vertex AI GLM-5.4 BD-Bench Runner.")
    ap.add_argument("--bundle-gcs", required=True)
    ap.add_argument("--case-id", required=True)
    ap.add_argument("--output-gcs", required=True)
    ap.add_argument("--model", default=os.environ.get("ZAI_MODEL", "glm-5.4"))
    ap.add_argument("--base-url", default=os.environ.get("ZAI_BASE_URL", "https://open.bigmodel.cn/api/paas/v4/"))
    ap.add_argument("--max-turns", type=int, default=12)
    args = ap.parse_args()

    api_key = os.environ.get("ZAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("ZAI_API_KEY environment variable is required")

    sandbox = Path("/tmp/htr_bd_bench_work")
    if sandbox.exists():
        shutil.rmtree(sandbox)
    sandbox.mkdir(parents=True, exist_ok=True)

    print(f"[bd-bench] Downloading bundle {args.bundle_gcs} ...", flush=True)
    raw = gcs_download_bytes(args.bundle_gcs)
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tf:
        tf.extractall(sandbox)

    bd_skill_dir = sandbox / "skills" / "business-discovery"
    suite_dir = sandbox / "benchmarks" / "bd_v1_suite"
    manifest = json.loads((suite_dir / "manifest.json").read_text(encoding="utf-8"))
    case_spec = next(c for c in manifest["cases"] if c["id"] == args.case_id)
    case_dir = suite_dir / args.case_id

    work_dir = sandbox / "work"
    work_dir.mkdir(parents=True)
    if (case_dir / "inputs").is_dir():
        shutil.copytree(case_dir / "inputs", work_dir / "inputs")

    prompt_md = (case_dir / "prompt.md").read_text(encoding="utf-8")
    persona = json.loads((case_dir / "persona.json").read_text(encoding="utf-8"))

    out_prefix = args.output_gcs.rstrip("/")
    try:
        print(f"[bd-bench] Running multi-turn BD session ({args.model}) on {args.case_id} ...", flush=True)
        session = run_bd_session(
            case_spec=case_spec,
            prompt_md=prompt_md,
            persona=persona,
            bd_skill_dir=bd_skill_dir,
            work_dir=work_dir,
            api_key=api_key,
            model=args.model,
            base_url=args.base_url,
            max_turns=args.max_turns,
        )
    except GLMQuotaOrTimeoutError as qerr:
        quota_card = {
            "suite": "bd_v1_suite",
            "case_id": args.case_id,
            "model": args.model,
            "quota_blocked": True,
            "quota_reason": qerr.reason,
            "quota_http_code": qerr.http_code,
            "quota_detail": qerr.detail[:400],
            "detected_at_utc": qerr.detected_at_utc,
        }
        (work_dir / "scorecard.json").write_text(json.dumps(quota_card, ensure_ascii=False, indent=2), encoding="utf-8")
        gcs_upload_file(work_dir / "scorecard.json", f"{out_prefix}/scorecard.json")
        print("[bd-bench] QUOTA_BLOCKED:", json.dumps(quota_card, ensure_ascii=False), flush=True)
        return QUOTA_EXIT_CODE

    scorecard = grade_bd_run(case_spec=case_spec, work_dir=work_dir, bd_skill_dir=bd_skill_dir, session=session)
    (work_dir / "scorecard.json").write_text(json.dumps(scorecard, ensure_ascii=False, indent=2), encoding="utf-8")
    (work_dir / "dialogue_rounds.json").write_text(json.dumps(session["user_rounds"], ensure_ascii=False, indent=2), encoding="utf-8")
    (work_dir / "transcript.json").write_text(json.dumps(session["transcript"], ensure_ascii=False, indent=2), encoding="utf-8")

    for rel in ("scorecard.json", "bd-brief.json", "storyline.json", "汇报方案.md", "dialogue_rounds.json", "transcript.json"):
        lp = work_dir / rel
        if lp.is_file():
            gcs_upload_file(lp, f"{out_prefix}/{rel}")

    print("[bd-bench] SCORECARD:", json.dumps(scorecard, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
