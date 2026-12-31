#!/usr/bin/env python3
"""Discover presentation assets, compile author documents, and retain revisions."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from report_ppt import DEFAULT_TEMPLATE, external_target, load_template, read_json, use_shared_scripts
from presentation_assets import asset_summary, inventory_assets, query_assets
import presentation_ops
from presentation_ops import execute_operation as execute_operation
from presentation_ops_common import OpsError, SCHEMA as OPS_SCHEMA, is_managed_header, is_managed_target


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")


def write_new_json(destination, value):
    """Publish a new result without replacing an existing file."""
    destination = external_target(destination)
    data = encoded(value)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("xb") as stream:
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            destination.unlink(missing_ok=True)
            raise
    return destination


def _pid_is_alive(pid: int) -> bool:
    if not isinstance(pid, int) or pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            handle = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
            if not handle:
                return False
            try:
                exit_code = ctypes.c_ulong()
                if ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                    return exit_code.value == 259  # STILL_ACTIVE
                return True
            finally:
                ctypes.windll.kernel32.CloseHandle(handle)
        except Exception:
            return True
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


def _try_reclaim_stale_lock(lock_path: Path, max_age_seconds: float = 600.0) -> bool:
    """Reclaim a lock file ONLY when it carries our own JSON metadata and its PID is dead or expired."""
    try:
        raw = lock_path.read_bytes()
        meta = json.loads(raw.decode("utf-8"))
    except (OSError, ValueError):
        return False
    if not isinstance(meta, dict) or meta.get("owner") != "htr-control":
        return False
    pid = meta.get("pid")
    ts = meta.get("ts")
    now = dt.datetime.now(dt.timezone.utc).timestamp()
    expired = isinstance(ts, (int, float)) and (now - float(ts)) > max_age_seconds
    dead = isinstance(pid, int) and not _pid_is_alive(pid)
    if dead or expired:
        try:
            lock_path.unlink(missing_ok=True)
            return True
        except OSError:
            return False
    return False


def mutate_control(path, expected, transform):
    """Serialize cooperating writers and retain the exact previous state."""
    path = external_target(path)
    history = external_target(path.parent / (path.stem + "-history"))
    lock_path = external_target(path.with_name(path.name + ".lock"))
    temporary = external_target(path.with_name("." + path.name + "-" + uuid.uuid4().hex + ".tmp"))
    try:
        lock = lock_path.open("xb")
    except FileExistsError:
        if not _try_reclaim_stale_lock(lock_path):
            raise
        lock = lock_path.open("xb")
    try:
        with lock:
            lock.write(encoded({
                "owner": "htr-control",
                "pid": os.getpid(),
                "ts": dt.datetime.now(dt.timezone.utc).timestamp(),
            }))
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if digest != expected:
            raise ValueError("stale control SHA-256, inspect the current state before retrying")
        current = json.loads(raw.decode("utf-8"))
        updated = transform(current)
        data = encoded(updated)
        history.mkdir(exist_ok=True)
        previous = external_target(history / (digest + ".json"))
        if previous.exists():
            if previous.read_bytes() != raw:
                raise ValueError("control history does not match its recorded identity")
        else:
            with previous.open("xb") as stream:
                stream.write(raw)
        with temporary.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("control changed during the operation")
        os.replace(temporary, path)
        return updated
    finally:
        temporary.unlink(missing_ok=True)
        lock_path.unlink(missing_ok=True)


def controller_action(state, action):
    import presentation_controller as controller
    action = dict(action)
    name = action.pop("action", None)
    allowed = {"reserve_call", "record_call", "start_repair", "sync_document", "bind_artifact",
               "record_check", "record_finding", "resolve_finding", "upgrade_policy"}
    if name not in allowed:
        raise ValueError("unknown control action")
    return getattr(controller, name)(state, **action)


class _EngineParser(argparse.ArgumentParser):
    """Keep legacy usage diagnostics and give ops callers JSON even on bad flags."""

    def error(self, message):
        if self.prog.endswith(" ops") or getattr(self, "ops_errors", False):
            raise OpsError("INVALID_INPUT", "invalid_arguments", stage="request", error=message)
        super().error(message)


def parser():
    result = _EngineParser(description=__doc__)
    result.add_argument("--template", type=Path, default=DEFAULT_TEMPLATE)
    result.add_argument(
        "--trace-out",
        type=Path,
        default=None,
        help="Optional external path to write an htr.execution-trace.v1 telemetry receipt",
    )
    commands = result.add_subparsers(dest="command", required=True)
    commands.add_parser("capabilities")
    ops = commands.add_parser("ops", allow_abbrev=False,
                              help="Execute one versioned native presentation request")
    ops.add_argument("--request", type=Path, required=True, action="append", metavar="REQUEST.json",
                     help=f"One UTF-8 {OPS_SCHEMA} JSON request. Relative paths use the current directory.")
    logic = commands.add_parser("logic-author", help="Draw selected BD models for a logic review")
    logic.add_argument("--run", required=True, type=Path)
    logic.add_argument("--model", required=True, action="append", type=Path, help="Pinned bd-logic-selection/1, repeatable")
    logic.add_argument("--edition", required=True, type=Path, help="Reading tasks, order and authored headlines")
    logic.add_argument("--output", required=True, type=Path, help="New author document outside the Run")
    audience = commands.add_parser("report-author", help="Bind BD sources to freely authored audience slides")
    audience.add_argument("--run", required=True, type=Path)
    audience.add_argument("--model", required=True, action="append", type=Path, help="Pinned BD selection, repeatable")
    audience.add_argument("--input", required=True, type=Path, help="Computed author draft with bound page messages")
    audience.add_argument("--output", required=True, type=Path, help="New author document outside the Run")
    audience.add_argument("--assets", type=Path, help="Asset root; defaults to the draft's directory")
    audience.add_argument("--tokens", type=Path)
    checkpoint = commands.add_parser("checkpoint", help="Read the current page, version-bound evidence and declared work")
    checkpoint.add_argument("--pptx", required=True, type=Path)
    checkpoint.add_argument("--build-dir", type=Path, help="Computed project directory that exported this PPTX")
    checkpoint.add_argument("--author", type=Path, help="Compare a current author document with the compiled snapshot")
    checkpoint.add_argument("--run", type=Path, help="Reconcile an adopted Run with the frozen source closure")
    checkpoint.add_argument("--controller", type=Path, help="Inspect checks registered for this author and artifact")
    checkpoint.add_argument("--audit-return", type=Path, help="Verify an audit return for the exact PPTX bytes")
    checkpoint.add_argument("--page", help="Author page ID, or OOXML slide part for an artifact-only view")
    checkpoint.add_argument("--node", help="Focus on one observed message node of the selected author page")
    checkpoint.add_argument("--review", action="append", choices=("pagination", "content"), default=[],
                            help="Inspect a review question explicitly requested for this handoff")
    source_identity = commands.add_parser("source-identity", help="Inspect exact Run source closure identity without mutating it")
    source_identity.add_argument("--run", required=True, type=Path)
    source_identity.add_argument("--ref", required=True, action="append", dest="refs")
    source_identity.add_argument("--selection", choices=("current", "frozen"), required=True)
    catalog_import = commands.add_parser("catalog-import", help="Atomize native projects into an engine asset catalog")
    catalog_import.add_argument("--sources", required=True, type=Path)
    catalog_import.add_argument("--output", required=True, type=Path)
    catalog = commands.add_parser("catalog", help="Discover native pages, groups and atoms")
    catalog.add_argument("identifier", nargs="?")
    catalog.add_argument("--catalog", type=Path, help="Additional native catalog; installed assets are always available")
    catalog.add_argument("--query")
    catalog.add_argument("--kind")
    catalog.add_argument("--source")
    catalog.add_argument("--offset", type=int, default=0)
    catalog.add_argument("--limit", type=int, default=50)
    catalog.add_argument("--include-hidden", action="store_true")
    catalog_build = commands.add_parser("catalog-build", help="Instantiate registered native assets using engine layout")
    catalog_build.add_argument("--catalog", type=Path, help="Additional native catalog; defaults to installed assets")
    catalog_build.add_argument("--request", required=True, type=Path)
    catalog_build.add_argument("--pptx", required=True, type=Path)
    palettes = commands.add_parser("palettes", help="Discover global semantic colour standards and provenance")
    palettes.add_argument("identifier", nargs="?")
    charts = commands.add_parser("chart-assets", help="Discover data chart contracts and readiness")
    charts.add_argument("identifier", nargs="?")
    charts.add_argument("--category")
    charts.add_argument("--query", default="")
    charts.add_argument("--executable", choices=("true", "false"))
    charts.add_argument("--offset", type=int, default=0)
    charts.add_argument("--limit", type=int, default=50)
    charts.add_argument("--full", action="store_true", help="Return full verbose data_schema/options_schema/provenance")
    chart_build = commands.add_parser("chart-build", help="Compile registered chart data through computed layout")
    chart_build.add_argument("--request", required=True, type=Path)
    chart_build.add_argument("--output", required=True, type=Path)
    chart_build.add_argument("--pptx", type=Path)
    storybook = commands.add_parser("storybook-export", help="Export an offline engine component browser")
    storybook.add_argument("--catalog", type=Path)
    storybook.add_argument("--output", required=True, type=Path)
    storybook.add_argument("--title", default="PPT Storybook")
    native_import = commands.add_parser("native-import", help="Extract a PPTX into a self-contained native configuration")
    native_import.add_argument("--input", required=True, type=Path)
    native_import.add_argument("--output", required=True, type=Path)
    native_import.add_argument("--slides", nargs="+", type=int,
                               help="1-based review focus; all slides and dependencies remain in the project")
    native_inspect = commands.add_parser("native-inspect", help="Validate and summarize a native project without writing")
    native_inspect.add_argument("--project", required=True, type=Path)
    native_build = commands.add_parser("native-build", help="Reconstruct a PPTX from native configuration")
    native_build.add_argument("--project", required=True, type=Path)
    native_build.add_argument("--pptx", required=True, type=Path)
    atoms = commands.add_parser("atoms", help="Start a computed author document or inspect one insertable layout node")
    atoms.add_argument("identifier", nargs="?")
    components = commands.add_parser("components")
    components.add_argument("name", nargs="?")
    components.add_argument("--tokens", type=Path)
    layouts = commands.add_parser("layouts")
    layouts.add_argument("name", nargs="?")
    layouts.add_argument("--tokens", type=Path)
    patterns = commands.add_parser("grid-patterns", help="Describe executable grid patterns and their semantic contracts")
    patterns.add_argument("identifier", nargs="?")
    designs = commands.add_parser("designs", help="Discover derived template designs, their sources and actual layout capabilities")
    designs.add_argument("identifier", nargs="?")
    designs.add_argument("--offset", type=int, default=0)
    designs.add_argument("--limit", type=int, default=20)
    designs.add_argument("--scenario", choices=("daily-report", "architecture", "marketing"), default="daily-report")
    design_compose = commands.add_parser("design-compose", help="Derive a persistent author from declared template design content")
    design_compose.add_argument("--input", required=True, type=Path)
    design_compose.add_argument("--output", required=True, type=Path)
    design_compose.add_argument("--report", required=True, type=Path)
    design_compose.add_argument("--output-template", type=Path)
    design_compose.add_argument("--tokens", type=Path)
    design_compose.add_argument("--profile", default="report-14pt")
    design_compose.add_argument("--assets", type=Path)
    design_block = commands.add_parser("design-block", help="Compile a reusable derived layout block for a parent grid or layout")
    design_block.add_argument("--input", required=True, type=Path)
    design_block.add_argument("--output", required=True, type=Path)
    design_block.add_argument("--report", required=True, type=Path)
    design_block.add_argument("--tokens", type=Path)
    design_block.add_argument("--profile", default="report-14pt")
    design_block.add_argument("--assets", type=Path)
    grid_compose = commands.add_parser("grid-compose", help="Measure declared grid candidates and save a computed author document")
    grid_compose.add_argument("--input", required=True, type=Path)
    grid_compose.add_argument("--output", required=True, type=Path)
    grid_compose.add_argument("--report", required=True, type=Path)
    grid_compose.add_argument("--tokens", type=Path)
    grid_compose.add_argument("--profile")
    grid_compose.add_argument("--assets", type=Path)
    wireframe_compose = commands.add_parser("wireframe-compose", help="Instantiate a finite structure prototype with computed layout")
    wireframe_compose.add_argument("--input", required=True, type=Path)
    wireframe_compose.add_argument("--output", required=True, type=Path)
    wireframe_compose.add_argument("--report", required=True, type=Path)
    wireframe_compose.add_argument("--tokens", type=Path)
    wireframe_compose.add_argument("--profile")
    wireframe_compose.add_argument("--assets", type=Path)
    visual = commands.add_parser("visual-validate", help="Validate and preview local SVG declarations into a new directory")
    visual.add_argument("--input", required=True, type=Path)
    visual.add_argument("--output", required=True, type=Path)
    visual.add_argument("--assets", type=Path)
    visual.add_argument("--asset", action="append", dest="asset_ids")
    preflight = commands.add_parser("layout-preflight", help="Measure and validate layout without building a project or PPTX")
    preflight.add_argument("--input", required=True, type=Path)
    preflight.add_argument("--page", action="append", dest="page_ids")
    preflight.add_argument("--output", type=Path)
    preflight.add_argument("--tokens", type=Path)
    preflight.add_argument("--assets", type=Path)
    preflight.add_argument("--geometry-policy", choices=("computed", "legacy-replay"), default="computed")
    paginate = commands.add_parser("paginate", help="Measure permitted group intervals and paginate without dropping content")
    paginate.add_argument("--input", required=True, type=Path)
    paginate.add_argument("--output", required=True, type=Path)
    paginate.add_argument("--report", required=True, type=Path)
    paginate.add_argument("--tokens", type=Path)
    paginate.add_argument("--profile")
    paginate.add_argument("--assets", type=Path)
    measure = commands.add_parser("measure-layout", help="Measure solved flow, rendered paint and bounded layer overlap through normal preflight")
    measure.add_argument("--input", required=True, type=Path)
    measure.add_argument("--report", required=True, type=Path)
    measure.add_argument("--page", action="append", dest="page_ids")
    measure_style = measure.add_mutually_exclusive_group()
    measure_style.add_argument("--tokens", type=Path)
    measure_style.add_argument("--profile")
    measure.add_argument("--assets", type=Path)
    measure.add_argument("--geometry-policy", choices=("computed", "legacy-replay"), default="computed")
    measure.add_argument("--trace-out", type=Path, default=argparse.SUPPRESS)
    quality = commands.add_parser("layout-quality", help="Compare equivalent computed authors with measured metrics and explicit unknowns")
    quality.add_argument("--input", required=True, type=Path)
    quality.add_argument("--output", required=True, type=Path)
    quality.add_argument("--tokens", type=Path)
    quality.add_argument("--assets", type=Path)
    icons = commands.add_parser("icons")
    icons.add_argument("key", nargs="?")
    icons.add_argument("--tokens", type=Path)
    icons.add_argument("--query", default="")
    icons.add_argument("--offset", type=int, default=0)
    icons.add_argument("--limit", type=int, default=20)
    typography = commands.add_parser("typography")
    typography_source = typography.add_mutually_exclusive_group()
    typography_source.add_argument("--tokens", type=Path)
    typography_source.add_argument("--profile")
    typography.add_argument("--example", action="store_true")
    library = commands.add_parser("library")
    library.add_argument("identifier", nargs="?")
    for field in ("kind", "relationship", "status", "query", "layer"):
        library.add_argument("--" + field)
    library.add_argument("--executable", choices=("true", "false"))
    library.add_argument("--offset", type=int, default=0)
    library.add_argument("--limit", type=int, default=20)
    library.add_argument("--scenario", choices=("daily-report", "architecture", "marketing"), default="daily-report")
    compose = commands.add_parser("compose")
    compose.add_argument("--input", required=True, type=Path)
    compose.add_argument("--output", required=True, type=Path)
    compose.add_argument("--profile")
    compose.add_argument("--tokens", type=Path)
    compose.add_argument("--assets", type=Path)
    inventory = commands.add_parser("inventory")
    inventory.add_argument("--family")
    inventory.add_argument("--variants", action="store_true")
    inventory.add_argument("--offset", type=int, default=0)
    inventory.add_argument("--limit", type=int, default=20)
    query = commands.add_parser("query")
    query.add_argument("--task", default="")
    query.add_argument("--limit", type=int, default=5)
    query.add_argument("--variants", action="store_true")
    query.add_argument("--scenario", choices=("daily-report", "architecture", "marketing"), default="daily-report")
    describe = commands.add_parser("describe")
    describe.add_argument("family")
    describe.add_argument("--variant")
    for name in ("validate", "facts", "build", "patch", "control-init", "production-lock"):
        command = commands.add_parser(name)
        command.add_argument("--input", required=True, type=Path)
        if name in {"build", "patch", "control-init", "production-lock"}:
            command.add_argument("--output", required=True, type=Path)
    commands.choices["production-lock"].add_argument("--tokens", type=Path)
    build = commands.choices["build"]
    build.add_argument("--assets", type=Path)
    build.add_argument("--tokens", type=Path)
    build.add_argument("--pptx", type=Path)
    build.add_argument("--overwrite", action="store_true", help="Cleanly replace existing --output build dir and --pptx file before building")
    build.add_argument("--safe-fallback", action="store_true", help="If --pptx is locked by PowerPoint (PermissionError), cleanly write a timestamped sibling fallback .pptx instead of failing")
    build.add_argument("--doctor", action="store_true", help="Run post-build deterministic doctor (OOXML + grounding + BD checks) atomically in the same call")
    build.add_argument("--sources", nargs="*", type=Path, default=[], help="Optional source files/dirs passed to --doctor")
    build.add_argument("--render-pngs", action="store_true", help="Render each SVG slide to PNG under <output>/validation/previews")
    build.add_argument("--for-audience", action="store_true", help="Apply audience design rules and checked-slide copy and occlusion gates before publication")
    build.add_argument("--allow-text-wall", action="store_true", help="Waive only the pure-text-wall rule when the user explicitly requires pure text")
    build.add_argument("--geometry-policy", choices=("computed", "legacy-replay"), default="computed")
    build.add_argument("--trace-out", type=Path, default=argparse.SUPPRESS)
    patch = commands.choices["patch"]
    patch.add_argument("--patch", required=True, type=Path)
    patch.add_argument("--expected-revision", required=True, type=int)
    patch.add_argument("--operation-id", required=True)
    patch.add_argument("--unlock-path", action="append", default=[], help="JSON Pointer path explicitly authorized to override a lock (repeatable)")
    initial = commands.choices["control-init"]
    initial.add_argument("--validation-policy", choices=("legacy", "production-v1"), default="production-v1")
    initial.add_argument("--max-calls", type=int, default=40)
    initial.add_argument("--max-repairs", type=int, default=2)
    initial.add_argument("--max-seconds", type=float, default=1800)
    initial.add_argument("--required-check", action="append", default=[])
    control = commands.add_parser("control")
    control.add_argument("--state", required=True, type=Path)
    control.add_argument("--expected-sha256", required=True)
    control.add_argument("--action", required=True, type=Path)
    status = commands.add_parser("status")
    status.add_argument("--state", required=True, type=Path)
    status.add_argument("--input", type=Path)
    ui_blocks = commands.add_parser("ui-blocks", help="List or describe the curated mid-level Storybook UI blocks (incl. argument & topology diagrams) and visual Contact Sheets")
    ui_blocks.add_argument("identifier", nargs="?")
    ui_blocks.add_argument("--group", choices=("skeleton", "budget", "activity", "architecture", "diagram", "topology", "roadmap"))
    ui_blocks.add_argument("--sheets", action="store_true")
    ui_blocks.add_argument("--full", action="store_true", help="Include full verbose example schemas for all blocks in list mode")
    theme_extract = commands.add_parser("theme-extract", help="Extract a portable Corporate Master Theme Pack from a company PPTX template")
    theme_extract.add_argument("--pptx", required=True, type=Path)
    theme_extract.add_argument("--output", required=True, type=Path)
    theme_extract.add_argument("--id")
    theme_extract.add_argument("--label")
    theme_extract.add_argument("--confidentiality")
    theme_extract.add_argument("--aliases", default="", help="Comma-separated enterprise names/aliases for natural-language matching")
    theme_extract.add_argument("--scenarios", default="", help="Comma-separated reporting scenarios this template serves")
    tpl_cmd = commands.add_parser("templates", help="[Primary] List or resolve installed enterprise/scenario PPT Theme Packs under assets/enterprise-templates/")
    tpl_cmd.add_argument("--query", default="", help="Optional enterprise name, alias, or scenario keyword to resolve")
    # --- Phase 3: 5 Primary Front-Door CLI Verbs (discover / draft / measure / build / audit) ---
    discover = commands.add_parser("discover", help="[Primary] Discover UI blocks, Contact Sheets, FT charts, page templates and Theme Packs")
    discover.add_argument("identifier", nargs="?")
    discover.add_argument("--group", choices=("skeleton", "budget", "activity", "architecture", "diagram", "topology", "roadmap"))
    discover.add_argument("--sheets", action="store_true")
    discover.add_argument("--templates", action="store_true", help="List active page templates callable via ui.template_design")
    discover.add_argument("--enterprise-templates", action="store_true", help="List installed enterprise/scenario PPT Theme Packs under assets/enterprise-templates/")
    discover.add_argument("--charts", action="store_true", help="List FT Visual Vocabulary charts and features callable via ui.ft_chart")
    discover.add_argument("--icons", action="store_true", help="List semantic vector icons usable via icon field or <icon/> macro")
    discover.add_argument("--styles", action="store_true", help="List table, card, flow and chart styles")
    discover.add_argument("--rationale", action="store_true", help="Lazily retrieve top 2-5 Asset Rationale cards (why a visual form exists, encoding mechanism, misleading inferences)")
    discover.add_argument("--cases", action="store_true", help="Lazily retrieve 1-3 non-authoritative Experience Cases (analogies only; facts never transfer)")
    discover.add_argument("--category", default="", help="Filter --charts by FT category or --icons by icon category (business/finance/analytics/tech/process/governance/strategy/ops)")
    discover.add_argument("--logic", default="", help="Filter UI blocks by logic relation, usage scenario, or pairing keyword")
    discover.add_argument("--query", default="")
    discover.add_argument("--theme-pack", type=Path)
    discover.add_argument("--slot-width", type=float, default=None, help="Optional slot width in px to attach pre-authoring capacity_at_slot")
    discover.add_argument("--slot-height", type=float, default=None, help="Optional slot height in px to attach pre-authoring capacity_at_slot")
    discover.add_argument("--split", default="", help="Optional split ratio preset (e.g. '3:2' or '1:1') for pre-authoring capacity_at_slot")
    discover.add_argument("--full", action="store_true", help="Return full verbose catalog fields instead of compact high-signal summaries")
    cap_cmd = commands.add_parser("capacity", help="[Primary] Pre-authoring slot width, item count, and ZH/EN char budget introspection for UI blocks & split/stack plans")
    cap_cmd.add_argument("identifier", nargs="?", help="UI block ID (e.g. ui.gantt_roadmap or gantt_roadmap)")
    cap_cmd.add_argument("--blocks", default="", help="Comma-separated 1..4 block IDs to preview together in a slide plan (e.g. ui.gantt_roadmap,ui.callout_banner)")
    cap_cmd.add_argument("--mode", choices=("single", "split", "stack"), default="", help="Slide composition mode for --blocks (defaults to split when 2+ blocks)")
    cap_cmd.add_argument("--split", default="", help="Split ratios like '3:2', '1:1', '2:1:1'")
    cap_cmd.add_argument("--slot-index", type=int, default=0, help="0-based column index when evaluating a single block under --split")
    cap_cmd.add_argument("--slot-width", type=float, default=None, help="Explicit inner slot width in px (default 1180 full content width)")
    cap_cmd.add_argument("--slot-height", type=float, default=None, help="Explicit inner slot height in px (default 496 main body height)")
    cap_cmd.add_argument("--items", type=int, default=None, help="Planned item/column/row count to compute per-item char budgets")
    cap_cmd.add_argument("--focus-role", choices=("focal", "context"), default=None)
    cap_cmd.add_argument("--chart", default="", help="Optional chart asset ID when inspecting ui.ft_chart (e.g. chart.waterfall)")
    cap_cmd.add_argument("--language", choices=("zh", "en", "mixed"), default="zh")
    cap_cmd.add_argument("--all", action="store_true", help="Summarize slot-width suitability across all curated UI blocks")
    route = commands.add_parser("route", help="[Primary] Route an abstract reporting idea (or full storyline.json) to visual topologies / FT charts / custom_svg + elastic variants")
    route.add_argument("--intent", default="", help="Describe what one slide needs to prove, explain, or compare (including exact dimensions like '6列5行泳道')")
    route.add_argument("--storyline", type=Path, help="Plan visuals and check declared focal/context pairs without measuring or rendering")
    route.add_argument("--data-shape", default="", help="Optional data/logic shape hint (e.g. swimlane/two_dim_share/time_series/correlation/matrix/physical)")
    route.add_argument("--used", default="", help="Comma-separated list of visual blocks already used on earlier slides to prevent template monotony")
    route.add_argument("--top-k", type=int, default=4)
    route.add_argument("--features-json", default="", help="Optional JSON string or path providing Kleene 3-valued semantic features for VSC hard gates")
    route.add_argument("--audience-json", default="", help="Optional legacy audience preset name, JSON string, or path for audience_profile prior")
    route.add_argument("--audience-context-json", default="", help="Optional Audience Context v1 JSON string or path (natural language + task constraints, no personality_score)")
    route.add_argument("--bd-context-json", default="", help="Optional JSON string or path providing upstream BD context vector")
    route.add_argument("--comparison-group", default="", help="Optional comparison_group_id for cross-slide isomorphic series consistency exemption")
    route.add_argument("--prev-comparison-group", default="", help="Previous slide's comparison_group_id for cross-slide consistency check")
    route.add_argument("--density", choices=("auto", "low", "medium", "high"), default="auto", help="Page density hint for algorithmic visual skin selection")
    route.add_argument("--has-theme-pack", action="store_true", help="Flag indicating a corporate Theme Pack is bound for skin harmony")
    route.add_argument("--theme-dark-canvas", action="store_true", help="Flag indicating dark content canvas to block low-contrast skins")
    route.add_argument("--deck-skin-lock", default="", help="Deck-level skin lock JSON or skin name to enforce cross-slide skin coherence")
    route.add_argument("--delivery-mode", choices=("live_oral", "async_read", "hybrid"), default="hybrid", help="Presentation delivery modality for Item 2 Modality Allocation")
    route.add_argument("--emit-gate-signals", type=Path, default=None, help="Optional output path to emit htr.gate-signals.v1 JSON for BD handoff triage")
    route.add_argument("--full", action="store_true", help="Return full verbose VSC telemetry payload instead of compact ~3 KB summary")
    route.add_argument("--trace-out", type=Path, default=argparse.SUPPRESS)
    draft = commands.add_parser("draft", help="[Primary] Scaffold a page.blocks author draft, compile storyline.json -> author.json, bind a BD Run, or extract a corporate Theme Pack")
    draft.add_argument("--init", action="store_true", help="Scaffold a visual starter page.blocks author.json")
    draft.add_argument("--storyline-template", action="store_true", help="Scaffold an editable storyline.json blueprint (cover -> summary -> diagnosis -> debate -> decision)")
    draft.add_argument("--storyline", type=Path, help="Compile a storyline, measuring supplied blocks with auto_layout and leaving other visuals as examples")
    draft.add_argument("--auto-layout", type=Path, metavar="INTENT_JSON", help="Measure focal/context pairs or 2-3 items with a declared relation before build")
    draft.add_argument("--prior-report", type=Path, help="Previous auto-layout report for matching failures only")
    draft.add_argument("--report", type=Path, help="New JSON report path. Required for --auto-layout. Storylines with supplied pairs default to <output-stem>.layout.json")
    draft.add_argument("--output", required=True, type=Path)
    draft.add_argument("--project-id", default="new-report")
    draft.add_argument("--audience", default="决策班子")
    draft.add_argument("--theme-pack", type=str)
    draft.add_argument("--run", type=Path, help="Bind BD Run directory (delegates to report-author)")
    draft.add_argument("--model", action="append", type=Path, default=[])
    draft.add_argument("--input", type=Path)
    draft.add_argument("--assets", type=Path)
    draft.add_argument("--tokens", type=Path)
    draft.add_argument("--extract-theme", type=Path, help="Extract corporate Theme Pack from PPTX")
    draft.add_argument("--id")
    draft.add_argument("--label")
    draft.add_argument("--confidentiality")
    draft.add_argument("--aliases", default="", help="Comma-separated enterprise aliases for --extract-theme")
    draft.add_argument("--scenarios", default="", help="Comma-separated reporting scenarios for --extract-theme")
    measure = commands.add_parser("measure", help="[Primary] Fast read-only layout, canvas_svg 9pt, and overflow preflight")
    measure.add_argument("--input", required=True, type=Path)
    measure.add_argument("--page", action="append", default=[])
    measure.add_argument("--assets", type=Path)
    measure.add_argument("--tokens", type=Path)
    measure.add_argument("--geometry-policy", choices=("computed", "legacy-replay"), default="computed")
    measure.add_argument("--fail-fast", action="store_true", help="Stop on the first UI-block or validation error instead of collecting all page/block errors")
    measure.add_argument("--compact", action="store_true", help="Return <3KB O(1) error & copy-budget index instead of full geometry/SVG dump")
    measure.add_argument("--cache-dir", type=Path, default=None, help="Optional external directory for bypass-safe per-page preflight caching")
    measure.add_argument("--trace-out", type=Path, default=argparse.SUPPRESS)
    schema_cmd = commands.add_parser("schema", help="[Primary] O(1) batch schema lookup for multiple UI blocks and/or FT charts in one compact call")
    schema_cmd.add_argument("identifiers", nargs="+", help="Comma- or space-separated block/chart IDs (e.g. chart.doughnut,ui.section_band,ui.structured_list_card,ui.paired_evidence_card)")
    schema_cmd.add_argument("--full", action="store_true", help="Emit verbose schemas with avoid notes and full option keys (auto-compacts when >=4 IDs)")
    schema_cmd.add_argument("--canvas-metrics", action="store_true", help="Include 16:9 report-14pt px<->pt typography conversion table for exact SVG/native alignment")
    deliver_cmd = commands.add_parser("deliver", help="[Primary] Single-shot delivery pipeline: build --overwrite --safe-fallback --for-audience --doctor + optional PowerPoint COM PNG/contact-sheet + fresh audit-checklist.json")
    deliver_cmd.add_argument("--input", required=True, type=Path, help="Author JSON path")
    deliver_cmd.add_argument("--output", type=Path, default=Path("built"), help="Build output directory (default: built)")
    deliver_cmd.add_argument("--pptx", required=True, type=Path, help="Target PPTX path")
    deliver_cmd.add_argument("--assets", type=Path)
    deliver_cmd.add_argument("--tokens", type=Path)
    deliver_cmd.add_argument("--sources", nargs="*", type=Path, default=[], help="Optional source files/dirs passed to doctor")
    deliver_cmd.add_argument("--prev-author", type=Path, default=None, help="Optional previous author.json for incremental revise conservation check")
    deliver_cmd.add_argument("--geometry-policy", choices=("computed", "legacy-replay"), default="computed")
    deliver_cmd.add_argument("--allow-text-wall", action="store_true")
    deliver_cmd.add_argument("--com", action="store_true", help="Run Windows PowerPoint COM verification + slide PNG export + 4-column contact sheet")
    deliver_cmd.add_argument("--png-dir", type=Path, default=None, help="Directory for PowerPoint COM slide PNGs (default: <output>/com_pngs)")
    deliver_cmd.add_argument("--contact-sheet", type=Path, default=None, help="Optional contact sheet PNG path (default: <output>/contact_sheet.png when --com)")
    deliver_cmd.add_argument("--checklist", type=Path, default=None, help="Audit checklist output path (default: <output>/validation/audit-checklist.json)")
    deliver_cmd.add_argument("--trace-out", type=Path, default=argparse.SUPPRESS)
    insp_cmd = commands.add_parser("inspect-inputs", help="[Primary] O(1) zero-pathfinding profiler for inputs/ (.xlsx/.csv/.json/.geojson/.md/.pptx)")
    insp_cmd.add_argument("paths", nargs="+", type=Path, help="Input directory or file paths to profile in one call")
    chk_svg = commands.add_parser("check-svg", help="[Primary] Pre-build SVG validator: exact scale, required_min_svg_font_px, clipping, and text overlaps")
    chk_svg.add_argument("--svg", required=True, type=Path, help="SVG file path to validate")
    chk_svg.add_argument("--slot-width", type=float, default=580.0, help="Target layout slot width in px (default 580)")
    chk_svg.add_argument("--slot-height", type=float, default=440.0, help="Target layout slot height in px (default 440)")
    chk_svg.add_argument("--min-pt", type=float, default=9.0, help="Minimum scaled font floor in pt (default 9.0)")
    chk_svg.add_argument("--card-radius", type=float, default=None, help="Optional max card corner radius from active tokens.shape.cardRadius (e.g. 0 for sharp 90-degree tokens)")
    chk_svg.add_argument("--allow-gradient", action="store_true", help="Allow <linearGradient>/<radialGradient> (ONLY for cover or hero_backdrop; body diagrams must stay flat solid)")
    geo_svg = commands.add_parser("geojson-svg", help="[Primary] 1-shot GeoJSON + scatter points -> Classic native SVG with automatic check-svg")
    geo_svg.add_argument("--geojson", required=True, type=Path, help="Input GeoJSON FeatureCollection path")
    geo_svg.add_argument("--points", default="", help="Optional JSON file path or inline JSON list of {lon, lat, r?, emphasis?, label?, color?}")
    geo_svg.add_argument("--output", required=True, type=Path, help="Output SVG path (e.g. assets/map.svg)")
    geo_svg.add_argument("--width", type=float, default=360.0)
    geo_svg.add_argument("--height", type=float, default=260.0)
    geo_svg.add_argument("--rdp-tol", type=float, default=0.004)
    geo_svg.add_argument("--title", default="")
    geo_svg.add_argument("--legend", default="")
    geo_svg.add_argument("--slot-width", type=float, default=320.0)
    geo_svg.add_argument("--slot-height", type=float, default=220.0)
    geo_svg.add_argument("--min-pt", type=float, default=9.0)
    audit = commands.add_parser("audit", help="[Primary] Generate or verify lightweight 2-file Audit JSON (audit-checklist.json & audit-results.json)")
    audit.add_argument("--build-dir", type=Path)
    audit.add_argument("--pptx", type=Path)
    audit.add_argument("--checklist", type=Path)
    audit.add_argument("--results", type=Path)
    audit.add_argument("--preview-dir", type=Path)
    audit.add_argument("--write-checklist", type=Path)
    audit.add_argument("--trace-out", type=Path, default=argparse.SUPPRESS)
    audit_scaf = commands.add_parser("audit-scaffold", help="[Primary] Generate a hash-bound, verdict-free audit-results.json skeleton from audit-checklist.json")
    audit_scaf.add_argument("--build-dir", type=Path)
    audit_scaf.add_argument("--checklist", type=Path)
    audit_scaf.add_argument("--pptx", type=Path)
    audit_scaf.add_argument("--context", choices=("isolated_clean", "constrained_host_self_check"), default="isolated_clean")
    audit_scaf.add_argument("--output", type=Path)
    dump_text = commands.add_parser("dump-text", help="[Primary] Extract clean per-slide rendered visible text from built/svg_output/*.svg or a .pptx archive")
    dump_text.add_argument("--build-dir", type=Path, default=None)
    dump_text.add_argument("--pptx", type=Path, default=None)
    dump_text.add_argument("--include-master-layer", action="store_true")
    dump_text.add_argument("--output", type=Path)
    refresh = commands.add_parser("refresh", help="Refresh author document facts/charts from linked external Excel (.xlsx) or CSV ranges")
    refresh.add_argument("--input", required=True, type=Path)
    refresh.add_argument("--output", required=True, type=Path)
    refresh.add_argument("--data-root", type=Path, help="Base directory for relative data_links paths (defaults to input directory)")
    doctor = commands.add_parser("doctor", help="[Primary] Unified deterministic self-diagnosis & performance profiling across author.json, PPTX OOXML, and sources")
    doctor.add_argument("--work-dir", type=Path, help="Working directory to auto-discover author.json, built/, *.pptx, and sources/")
    doctor.add_argument("--author", type=Path, help="Explicit author.json path")
    doctor.add_argument("--pptx", type=Path, help="Explicit built .pptx path for real OOXML inspection")
    doctor.add_argument("--route-min-radius", type=float, metavar="PX",
                        help="Require a positive minimum bend radius for native curves in the saved PPTX (96 dpi pixels)")
    doctor.add_argument("--route-text-clearance", type=float, metavar="PX",
                        help="Check saved native connectors against third-party text frames with a nonnegative gap in layout pixels")
    doctor.add_argument("--build-dir", type=Path, help="Explicit build output directory")
    doctor.add_argument("--sources", nargs="*", type=Path, default=[], help="Optional source files/dirs for deterministic year/scope/numeric grounding")
    doctor.add_argument("--prev-author", type=Path, default=None, help="Previous confirmed author.json for incremental revise fact-conservation diff")
    doctor.add_argument("--no-preflight", action="store_true", help="Skip live layout preflight (faster OOXML-only or static inspection)")
    doctor.add_argument("--profile", action="store_true", help="Include detailed stage timing & performance bottleneck hints")
    doctor.add_argument("--output", type=Path, help="Optional path to write JSON diagnostic report")
    doctor.add_argument("--trace-out", type=Path, default=argparse.SUPPRESS)
    check_prose = commands.add_parser("check-prose", help="[Primary] Deterministic linter for non-PPT written reports (汇报方案.md, executive memos, summaries)")
    check_prose.add_argument("--input", required=True, type=Path, help="Markdown or plain-text written report path")
    check_prose.add_argument("--lang", choices=("auto", "zh", "en", "de"), default="auto")
    check_prose.add_argument("--exclude", action="append", default=[], help="User-excluded topic/term (repeatable)")
    check_prose.add_argument("--preserve-term", action="append", default=[], help="Official source term exempt from slogan check")
    check_prose.add_argument("--brief", type=Path, help="Optional brief/storyline JSON carrying exclusions, language, preserved_terms")
    check_prose.add_argument("--sources", nargs="*", type=Path, default=[], help="Optional source files/dirs for deterministic grounding")
    check_prose.add_argument("--personal-review", action="store_true", help="Allow up to 3 occurrences of 本人 for personal reviews")
    check_prose.add_argument("--output", type=Path, help="Optional path to write JSON lint report")
    check_prose.add_argument("--trace-out", type=Path, default=argparse.SUPPRESS)
    trace_cmd = commands.add_parser(
        "trace-lineart",
        help="Trace raster line-art (JPG/PNG) into 2026-12-21 benchmark-grade Cubic Bezier SVG (3-tone layered_ink default, transparent open_curves, or single-layer contour) and optional 0-bitmap native PowerPoint (.pptx)",
    )
    trace_cmd.add_argument("--input", required=True, type=Path, help="Input raster line-art image path (JPG/PNG)")
    trace_cmd.add_argument("--output", required=True, type=Path, help="Output Cubic Bezier SVG path")
    trace_cmd.add_argument("--pptx", type=Path, default=None, help="Optional output native editable 0-bitmap PowerPoint (.pptx) path")
    trace_cmd.add_argument(
        "--mode",
        choices=("layered_ink", "open_curves", "contour", "centerline"),
        default="layered_ink",
        help="Vectorization mode: 'layered_ink' (default, 3-tone sub-pixel Marching Squares preserving soft graphite wisps + primary ink + deep accents + double-stroke brushwork), 'open_curves' (2x upscaled transparent variable-width 4-tone open curves + solid ink accents, 0 white masks), 'contour' (fast 1-layer sub-pixel contour), or 'centerline' (uniform-width CAD schematics)",
    )
    trace_cmd.add_argument("--threshold", default="auto", help="Grayscale ink cutoff 0-255 or 'auto' (default: auto)")
    trace_cmd.add_argument("--min-area", type=float, default=1.5, help="Contour mode: drop micro dust loops with area < N px^2 (default: 1.5)")
    trace_cmd.add_argument("--bg-color", default="#FFFFFF", help="Background cutout fill for layered_ink/contour modes (default: #FFFFFF)")
    trace_cmd.add_argument("--max-hole-pixels", type=int, default=12, help="Centerline mode only: fill enclosed ink pinholes <= N px (default: 12)")
    trace_cmd.add_argument("--stroke-width", type=float, default=1.8, help="Centerline mode only: uniform stroke width in viewBox px (default: 1.8)")
    trace_cmd.add_argument("--stroke-color", default="auto", help="Ink hex color or 'auto' (default: auto)")
    trace_cmd.add_argument("--max-dim", type=int, default=1400, help="Resize longest image edge down to <= N px before tracing (default: 1400)")
    trace_cmd.add_argument("--max-paths", type=int, default=3000, help="Keep up to N native PowerPoint shapes within illustration budget (default: 3000)")
    trace_cmd.add_argument("--error-tol", type=float, default=None, help="Optional Cubic Bezier fit error tolerance in px (mode-optimized default if omitted)")
    trace_cmd.add_argument("--trace-out", type=Path, default=argparse.SUPPRESS)
    return result


def _inline_svg_relative_images(svg_text: str, svg_dir: Path) -> str:
    """Inline relative local image hrefs as base64 data URIs ONLY for Playwright HTML preview snapshots."""
    import base64
    import mimetypes
    import re as _re

    def _sub(match):
        attr, quote, href = match.group(1), match.group(2), match.group(3)
        if not href or href.startswith(("data:", "http://", "https://", "file://", "#")):
            return match.group(0)
        cand = (svg_dir / href).resolve()
        if not cand.is_file():
            return match.group(0)
        mime, _ = mimetypes.guess_type(str(cand))
        mime = mime or ("image/svg+xml" if cand.suffix.lower() == ".svg" else "image/png")
        b64 = base64.b64encode(cand.read_bytes()).decode("ascii")
        return f'{attr}={quote}data:{mime};base64,{b64}{quote}'

    return _re.sub(r'((?:xlink:)?href)=(["\'])([^"\']+)\2', _sub, svg_text)


def _render_slide_pngs(project: Path, pptx_path: Path | None = None):
    """3-Tier Pluggable Host Render Adapter into validation/previews/.

    Priority:
      1. Windows PowerPoint COM (fidelity='host_exact') when pptx_path exists on Windows.
      2. LibreOffice headless PDF + pdftoppm (fidelity='host_approx') when pptx_path exists.
      3. Playwright / cairosvg SVG preview fallback (explicitly tagged fidelity='svg_preview_only').
    """
    preview_dir = project / "validation" / "previews"
    preview_dir.mkdir(parents=True, exist_ok=True)
    rendered: list[str] = []

    # Tier 1: Native Windows PowerPoint COM (exact host rendering)
    if pptx_path is not None and Path(pptx_path).is_file() and sys.platform == "win32":
        try:
            abs_pptx = str(Path(pptx_path).resolve()).replace("'", "''")
            abs_out = str(preview_dir.resolve()).replace("'", "''")
            ps = (
                "$ErrorActionPreference='Stop'; "
                "$ppt = New-Object -ComObject PowerPoint.Application; "
                f"$pres = $ppt.Presentations.Open('{abs_pptx}', -1, 0, 0); "
                "try { $i=0; foreach($s in $pres.Slides){ $i++; "
                f"$s.Export('{abs_out}\\slide-' + $i.ToString('00') + '.png', 'PNG', 1920, 1080) }} "
                "finally { $pres.Close(); $ppt.Quit() }"
            )
            proc = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=120)
            com_files = sorted(str(p) for p in preview_dir.glob("slide-*.png"))
            if proc.returncode == 0 and com_files:
                return {
                    "status": "ok",
                    "renderer": "powerpoint_com",
                    "fidelity": "host_exact",
                    "dir": str(preview_dir),
                    "files": com_files,
                }
        except Exception:
            pass

    # Tier 2: LibreOffice headless + pdftoppm (cross-platform office layout approximation)
    if pptx_path is not None and Path(pptx_path).is_file():
        soffice = shutil.which("soffice") or shutil.which("libreoffice")
        pdftoppm = shutil.which("pdftoppm")
        if soffice and pdftoppm:
            try:
                lo_dir = preview_dir / "_lo_tmp"
                lo_dir.mkdir(parents=True, exist_ok=True)
                subprocess.run(
                    [soffice, "--headless", "--convert-to", "pdf", "--outdir", str(lo_dir), str(Path(pptx_path).resolve())],
                    capture_output=True, text=True, check=True, timeout=120,
                )
                pdfs = sorted(lo_dir.glob("*.pdf"))
                if pdfs:
                    subprocess.run(
                        [pdftoppm, "-png", "-r", "150", str(pdfs[0]), str(preview_dir / "slide")],
                        capture_output=True, text=True, check=True, timeout=120,
                    )
                    lo_files = sorted(str(p) for p in preview_dir.glob("slide-*.png"))
                    if lo_files:
                        return {
                            "status": "ok",
                            "renderer": "libreoffice_pdftoppm",
                            "fidelity": "host_approx",
                            "dir": str(preview_dir),
                            "files": lo_files,
                        }
            except Exception:
                pass

    # Tier 3: SVG preview fallback (explicitly marked svg_preview_only — NOT host PPTX proof)
    svgs = sorted((project / "svg_output").glob("*.svg"))
    pw_err = None
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                page = browser.new_page(viewport={"width": 1280, "height": 720})
                for idx, svg in enumerate(svgs, 1):
                    inlined = _inline_svg_relative_images(svg.read_text(encoding="utf-8"), svg.parent)
                    html = f'<!doctype html><html><body style="margin:0;width:1280px;height:720px;overflow:hidden">{inlined}</body></html>'
                    page.set_content(html, wait_until="load")
                    dst = preview_dir / f"slide-{idx:02d}.png"
                    page.screenshot(path=str(dst))
                    rendered.append(str(dst))
            finally:
                browser.close()
        return {
            "status": "ok",
            "renderer": "playwright",
            "fidelity": "svg_preview_only",
            "advisory": "SVG preview only; verify with PowerPoint COM or LibreOffice before final executive sign-off.",
            "dir": str(preview_dir),
            "files": rendered,
        }
    except Exception as exc:
        pw_err = str(exc)
        rendered = []
    try:
        import cairosvg
        for idx, svg in enumerate(svgs, 1):
            dst = preview_dir / f"slide-{idx:02d}.png"
            inlined = _inline_svg_relative_images(svg.read_text(encoding="utf-8"), svg.parent).encode("utf-8")
            cairosvg.svg2png(
                bytestring=inlined,
                write_to=str(dst),
                output_width=1280,
                output_height=720,
            )
            rendered.append(str(dst))
        return {
            "status": "ok",
            "renderer": "cairosvg",
            "fidelity": "svg_preview_only",
            "advisory": "SVG preview only; verify with PowerPoint COM or LibreOffice before final executive sign-off.",
            "fallback_reason": pw_err,
            "dir": str(preview_dir),
            "files": rendered,
        }
    except Exception as cairo_exc:
        return {
            "status": "unavailable",
            "fidelity": "none",
            "reason": f"host COM/LibreOffice unavailable; playwright failed ({pw_err}); cairosvg fallback failed ({cairo_exc})",
            "dir": str(preview_dir),
            "files": [],
        }


def _import_audit_checklist():
    use_shared_scripts()
    import audit_checklist
    return audit_checklist


def build_author(source, args, *, asset_root=None):
    """Use the same compiler/export path for authored decks and registered chart stories."""
    import shutil as _shutil
    out_target = external_target(args.output)
    overwrite = bool(getattr(args, "overwrite", False))
    if overwrite and out_target.exists():
        if out_target.is_dir():
            _shutil.rmtree(out_target)
        else:
            out_target.unlink()
    fallback_used = False
    original_pptx = None
    if args.pptx:
        target = external_target(args.pptx)
        binding_sidecar = Path(str(target) + ".final-binding.json")
        safe_fallback = bool(getattr(args, "safe_fallback", False))
        if target.exists() or binding_sidecar.exists():
            if overwrite:
                try:
                    target.unlink(missing_ok=True)
                    binding_sidecar.unlink(missing_ok=True)
                except PermissionError:
                    if not safe_fallback:
                        raise
                    from datetime import datetime
                    original_pptx = str(target.resolve())
                    stamp = datetime.now().strftime("%H%M%S")
                    target = target.with_name(f"{target.stem}_fallback_{stamp}{target.suffix}")
                    args.pptx = target
                    binding_sidecar = Path(str(target) + ".final-binding.json")
                    target.unlink(missing_ok=True)
                    binding_sidecar.unlink(missing_ok=True)
                    fallback_used = True
            elif target.exists():
                raise ValueError("PPTX output already exists")
    pre_base = Path(asset_root).resolve() if asset_root else (Path(source).resolve().parent if isinstance(source, (str, Path)) else None)
    for_audience = getattr(args, "for_audience", False)
    import presentation_compiler as compiler
    import ppt_runtime
    existed_before = args.output.exists()
    receipt = compiler.build_project(source, args.output, template_root=args.template,
                                     tokens=args.tokens, asset_root=asset_root,
                                     geometry_policy=args.geometry_policy, for_audience=for_audience,
                                     allow_text_wall=getattr(args, "allow_text_wall", False),
                                     defer_svg_gate=bool(args.pptx))
    project = args.output.resolve()
    result = {"project": str(project), "project_id": receipt["project_id"],
              "revision": receipt["revision"], "page_count": receipt["page_count"],
              "input_sha256": receipt["input_sha256"], "runtime_sha256": receipt["runtime_sha256"],
              "tokens_sha256": receipt["tokens_sha256"], "geometry_policy": receipt["geometry_policy"],
              "receipt_ref": str(project / "engine-receipt.json"), "object_map_ref": str(project / "object-map.json")}
    if "artifact_purpose" in receipt:
        result["artifact_purpose"] = receipt["artifact_purpose"]
    if "pagination_review" in receipt:
        result["pagination_review"] = receipt["pagination_review"]
    if "asset_usage" in receipt:
        result["asset_usage"] = receipt["asset_usage"]
    if args.pptx:
        try:
            check = ppt_runtime.check_project(args.output)
            inspection = ppt_runtime.export_project(args.output, args.pptx, args.output / "tokens.json",
                                                    for_audience=for_audience)
        except Exception:
            if not existed_before and project.is_dir():
                _shutil.rmtree(project, ignore_errors=True)
            raise
        facts = inspection["audience_observations"]
        result["audience_gate"] = {"stage": facts["stage"], "enforced": for_audience,
                                   "author_binding": facts["author_binding"], "blockers": facts["blockers"]}
        result.update(pptx=str(args.pptx.resolve()), check_status=check["status"],
                      check_ref=str(project / "validation" / "ppt-check.json"),
                      inspection={"status": inspection["status"], "counts": inspection["counts"],
                                  "detail_ref": str(project / "validation" / "ppt-export.json")})
        if fallback_used:
            result["fallback_used"] = True
            result["original_requested_pptx"] = original_pptx
        if receipt["geometry_policy"] == "computed":
            result["checkpoint_command"] = [sys.executable, "-B", str(Path(__file__).resolve()), "checkpoint",
                                            "--build-dir", str(project), "--pptx", str(args.pptx.resolve())]
    preview_dir = None
    if getattr(args, "render_pngs", False):
        preview_info = _render_slide_pngs(project, pptx_path=args.pptx.resolve() if args.pptx else None)
        result["previews"] = preview_info
        if preview_info["status"] == "ok":
            preview_dir = Path(preview_info["dir"])
    # Auto-emit lightweight author-unfilled audit-checklist.json under validation/ (outside runtime fingerprint).
    copy_review = None
    copy_review_error = None
    try:
        from presentation_copy_budget import copy_budget
        authored = read_json(project / "inputs" / "presentation.project.json")
        if isinstance(authored, dict) and isinstance(authored.get("pages"), list):
            diag_path = project / "content-diagnostics.json"
            diag_pages = read_json(diag_path).get("pages", []) if diag_path.is_file() else None
            copy_review = copy_budget(
                authored, pre_base, layout_pages=diag_pages,
                pptx_path=args.pptx.resolve() if args.pptx else None,
            )
            result["copy_budget"] = {"standard": copy_review["standard"],
                                     "over_limit_pages": copy_review["over_limit_pages"],
                                     "exceeds_user_200_pages": copy_review.get("exceeds_user_200_pages", []),
                                     "rendered_svg_over_200_pages": copy_review.get("rendered_svg_over_200_pages", []),
                                     "rendered_over_200_pages": copy_review.get("rendered_over_200_pages", []),
                                     "rendered_over_260_pages": copy_review.get("rendered_over_260_pages", []),
                                     "ellipsis_truncation_pages": copy_review.get("ellipsis_truncation_pages", []),
                                     "voice_flagged_pages": copy_review["voice_flagged_pages"],
                                     "hard_voice_leak_pages": copy_review.get("hard_voice_leak_pages", []),
                                     "spot_svg_embedded_text_pages": copy_review.get("spot_svg_embedded_text_pages", []),
                                     "focus_flagged_pages": copy_review["focus_flagged_pages"],
                                     "visual_flagged_pages": copy_review["visual_flagged_pages"],
                                     "accent_color_abuse_pages": copy_review["accent_color_abuse_pages"],
                                     "cover_inverted_pages": copy_review.get("cover_inverted_pages", []),
                                     "layout_crushed_pages": copy_review["layout_crushed_pages"],
                                     "body_underfill_pages": copy_review.get("body_underfill_pages", []),
                                     "void_flagged_pages": copy_review["void_flagged_pages"],
                                     "crowding_flagged_pages": copy_review["crowding_flagged_pages"],
                                     "orthogonality_flagged_pages": copy_review["orthogonality_flagged_pages"],
                                     "deck_visual_flags": copy_review["deck_visual_flags"],
                                     "visual_variety_score": copy_review["visual_variety_score"],
                                     "advice": copy_review["advice"]}
    except (OSError, ValueError, TypeError, KeyError, RuntimeError) as exc:
        copy_review = None
        copy_review_error = f"{type(exc).__name__}: {exc}"
        result["copy_review_error"] = copy_review_error
    audit_mod = _import_audit_checklist()
    checklist = audit_mod.build_audit_checklist(
        project,
        pptx_path=args.pptx.resolve() if args.pptx else None,
        preview_dir=preview_dir,
        copy_review=copy_review,
        copy_review_error=copy_review_error,
    )
    checklist_path = project / "validation" / "audit-checklist.json"
    checklist_path.parent.mkdir(parents=True, exist_ok=True)
    checklist_path.write_text(json.dumps(checklist, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    result["audit_checklist_ref"] = str(checklist_path)
    result["a8_triggered_pages"] = checklist["a8_triggered_pages"]
    if getattr(args, "doctor", False):
        from presentation_doctor import run_doctor
        doc_rep = run_doctor(
            author_path=Path(source).resolve() if isinstance(source, (str, Path)) else None,
            pptx_path=args.pptx.resolve() if args.pptx else None,
            build_dir=project,
            source_paths=getattr(args, "sources", None) or None,
            prev_author_path=getattr(args, "prev_author", None),
            for_audience=for_audience,
            run_preflight=False,
        )
        doc_blockers = list(doc_rep.get("blockers") or [])
        doc_warnings = list(doc_rep.get("warnings") or [])
        result["doctor"] = {
            "status": doc_rep.get("status"),
            "blocking_count": len(doc_blockers),
            "warning_count": len(doc_warnings),
            "blocking_findings": doc_blockers[:10],
            "warning_findings": doc_warnings[:10],
            "top_actions": list((doc_rep.get("summary") or {}).get("top_actions") or [])[:6],
        }
    return result


def request_for_saved_author(input_path, output_path):
    """Preserve bound local sources when the saved author has a new base directory."""
    request = read_json(input_path)
    from presentation_sources import rebase_source_bindings
    rebase_source_bindings(request, input_path.parent, output_path.parent)
    return request


def _layout_destinations(output, report_path, trace=None):
    paths = [external_target(path) for path in (output, report_path, trace) if path is not None]
    for i, path in enumerate(paths):
        if any(path == other or path in other.parents or other in path.parents for other in paths[:i]):
            raise ValueError("auto-layout destinations must be distinct and outside one another")
        if path.exists():
            raise ValueError(f"output already exists: {path}")
    return paths[0], paths[1]


def _layout_receipt(args, output, assets):
    measure = [sys.executable, "-B", str(Path(__file__).resolve()), "--template", str(args.template.resolve()),
               "measure", "--input", str(output), "--assets", str(assets), "--geometry-policy", "computed"]
    if args.tokens:
        measure.extend(["--tokens", str(args.tokens.resolve())])
    return {"geometry_policy": "computed", "asset_root": str(assets), "measure_command": measure}


def _draft_auto_layout(args):
    if args.report is None:
        raise ValueError("draft --auto-layout requires a new --report path")
    if any((args.init, args.storyline_template, args.storyline, args.run, args.extract_theme, args.input, args.model)):
        raise ValueError("--auto-layout cannot be combined with another draft mode or --input/--model")
    output, report_path = _layout_destinations(args.output, args.report, getattr(args, "trace_out", None))
    request = request_for_saved_author(args.auto_layout, output)
    if args.theme_pack:
        if not isinstance(request, dict) or not isinstance(request.get("brief", {}), dict):
            raise ValueError("--theme-pack requires an author document and object brief")
        brief = request.setdefault("brief", {})
        if brief.get("theme_pack") is not None and brief["theme_pack"] != args.theme_pack:
            raise ValueError("--theme-pack conflicts with brief.theme_pack")
        brief["theme_pack"] = args.theme_pack
    prior = read_json(args.prior_report) if args.prior_report else None
    if args.prior_report and not isinstance(prior, dict):
        raise ValueError("--prior-report must contain a JSON object")
    from presentation_auto_layout import AutoLayoutError, solve_auto_layout
    assets = (args.assets or args.auto_layout.parent).resolve()
    try:
        author, report = solve_auto_layout(request, template_root=args.template, tokens=args.tokens,
                                           asset_root=assets, source_root=args.auto_layout.parent, prior=prior)
    except AutoLayoutError as exc:
        write_new_json(report_path, exc.report)
        raise
    write_new_json(report_path, report)
    write_new_json(output, author)
    return {"mode": "auto_layout", "valid": True, "output": str(output), "report": str(report_path),
            "page_count": len(author["pages"]), **_layout_receipt(args, output, assets)}


def _draft_storyline(args):
    from presentation_storyline_bridge import (
        compile_storyline_to_author,
        has_storyline_layout,
    )

    request = read_json(args.storyline)
    output, report_path = args.output, args.report
    extra = {}
    if has_storyline_layout(request):
        from presentation_auto_layout import AutoLayoutError
        if any((args.init, args.storyline_template, args.run, args.extract_theme, args.input, args.model)):
            raise ValueError("--storyline cannot be combined with another draft mode or --input/--model")
        output, report_path = _layout_destinations(
            output, report_path or output.with_suffix(".layout.json"), getattr(args, "trace_out", None))
        assets = (args.assets or args.storyline.parent).resolve()
        prior = read_json(args.prior_report) if args.prior_report else None
        if args.prior_report and not isinstance(prior, dict):
            raise ValueError("--prior-report must contain a JSON object")
        try:
            author, report = compile_storyline_to_author(
                request, theme_pack=args.theme_pack, template_root=args.template, tokens=args.tokens,
                asset_root=assets, source_root=args.storyline.parent, output_root=output.parent,
                prior=prior,
            )
        except AutoLayoutError as exc:
            from presentation_layout import LayoutError

            write_new_json(report_path, exc.report)
            raise LayoutError({"path": "storyline", "reason": str(exc), "code": exc.report.get("code", "no_layout"),
                               "report": str(report_path), "author_written": False}) from exc
        write_new_json(report_path, report)
        extra.update(_layout_receipt(args, output, assets), report=str(report_path),
                     unverified_source_ref_pages=report["unverified_source_ref_pages"],
                     semantic_quality=(report.get("auto_layout") or {}).get("semantic_quality", "not_assessed"))
        path = write_new_json(output, author)
    else:
        if args.prior_report:
            raise ValueError("--prior-report requires --auto-layout or a storyline with a declared pair")
        author, report = compile_storyline_to_author(request, theme_pack=args.theme_pack, template_root=args.template)
        path = write_new_json(output, author)
        if report_path:
            report_path = write_new_json(report_path, report)
    if report_path:
        extra["report_output"] = str(report_path)
    return {"mode": "storyline_compiled_author", "valid": True, "output": str(path),
            "supplied_pages": report["supplied_pages"], "example_pages": report["example_pages"],
            "page_count": len(author["pages"]), "storyline_audit": report["storyline_audit"],
            "deck_visual_summary": report["deck_visual_summary"], "pages": report["pages"],
            "next_steps": report["next_steps"], **extra}


def _legacy_target(path):
    target = external_target(path)
    if is_managed_target(target):
        raise ValueError("managed native projects and their SQLite sidecars require ops")
    return target


def _write_gate_signals(path, signals):
    # Routing may have taken time since the CLI preflight. Preserve the legacy
    # overwrite behavior for ordinary reports without truncating before checking.
    target = _legacy_target(path)
    if not target.exists():
        return write_new_json(target, signals)
    with target.open("r+b") as stream:
        if is_managed_header(stream.read(72)):
            raise ValueError("managed native projects require ops")
        stream.seek(0)
        stream.write(encoded(signals))
        stream.truncate()
    return target


def _guard_legacy_outputs(args):
    """Old commands have no authority to replace a managed DB or its journal."""
    fields = ["output", "report", "output_template", "trace_out", "write_checklist", "emit_gate_signals"]
    if args.command in {"native-build", "build", "catalog-build", "chart-build"}:
        fields.append("pptx")
    if args.command == "control":
        fields.append("state")
    for field in fields:
        path = getattr(args, field, None)
        if path is not None:
            _legacy_target(path)


def execute(args):
    if args.command == "ops":
        if len(args.request) != 1 or args.trace_out is not None or args.template != DEFAULT_TEMPLATE:
            return presentation_ops.failure(OpsError(
                "INVALID_INPUT", "invalid_arguments", stage="request",
                expected="ops --request REQUEST.json"))
        return presentation_ops.execute_file(args.request[0])
    _guard_legacy_outputs(args)
    if args.command == "report-author":
        from presentation_logic_author import compose_report_author
        assets = (args.assets or args.input.parent).resolve()
        author = compose_report_author(args.run, args.model, args.input, args.output, template_root=args.template,
                                      asset_root=assets, tokens=args.tokens)
        path = write_new_json(args.output, author)
        command = [sys.executable, "-B", str(Path(__file__).resolve()), "--template", str(args.template.resolve()),
                   "build", "--for-audience", "--input", str(path), "--geometry-policy", "computed",
                   "--assets", str(assets), "--output", str(path.with_suffix(".build")),
                   "--pptx", str(path.with_suffix(".pptx"))]
        if args.tokens:
            command.extend(["--tokens", str(args.tokens.resolve())])
        return {"valid": True, "artifact_purpose": "audience_report", "output": str(path),
                "page_count": len(author["pages"]), "geometry_policy": "computed", "build_command": command}
    if args.command == "logic-author":
        from presentation_logic_author import compose_logic_author
        author = compose_logic_author(args.run, args.model, args.edition, args.output, template_root=args.template)
        path = write_new_json(args.output, author)
        return {"valid": True, "artifact_purpose": "logic_review", "output": str(path),
                "page_count": len(author["pages"]), "geometry_policy": "computed"}
    if args.command == "checkpoint":
        from presentation_checkpoint import checkpoint
        return checkpoint(args.pptx, args.build_dir, author_path=args.author, run=args.run,
                          controller=args.controller, audit_return=args.audit_return, page=args.page,
                          node=args.node, reviews=args.review)
    if args.command == "source-identity":
        from presentation_sources import run_identity, _path
        from validate_run import parse_changed
        try:
            refs = [{"id": k[0], "revision": k[1]} for k in (parse_changed(text) for text in args.refs)]
        except argparse.ArgumentTypeError as exc:
            raise ValueError(str(exc)) from exc
        result, view = run_identity(_path(str((args.run / "run.json").absolute()), None), refs, args.selection)
        view.validator.stable()
        return result
    if args.command == "layout-quality":
        from presentation_layout_quality import rank_layout_candidates, LayoutQualityError
        if external_target(args.output).exists():
            raise ValueError("layout quality report must be a new path")
        try:
            report = rank_layout_candidates(read_json(args.input), template_root=args.template,
                tokens=args.tokens, asset_root=args.assets or args.input.parent)
        except LayoutQualityError as exc:
            write_new_json(args.output, exc.report)
            raise
        write_new_json(args.output, report)
        return {"valid": report["valid"], "status": report["status"], "ranking": report.get("ranking"),
                "selected": report.get("selected"), "report": str(args.output.resolve()),
                "scope": "measured hard constraints then transparent Pareto/lexicographic comparison; unknown is not zero and no human aesthetic verdict is implied"}
    if args.command == "paginate":
        from presentation_pagination import paginate_document, PaginationError
        targets = [external_target(path) for path in (args.output, args.report)]
        if targets[0] == targets[1] or any(path.exists() for path in targets):
            raise ValueError("pagination author and report must be distinct new paths")
        try:
            request = request_for_saved_author(args.input, args.output)
            author, report = paginate_document(request, template_root=args.template,
                tokens=args.tokens, profile=args.profile, asset_root=args.assets or args.input.parent, source_root=args.input.parent)
        except PaginationError as exc:
            write_new_json(args.report, exc.report)
            raise
        write_new_json(args.report, report)
        write_new_json(args.output, author)
        return {"valid": True, "status": report.get("status"), "optimal": report.get("optimal_within_declared_constraints", False),
                "output": str(args.output.resolve()), "report": str(args.report.resolve()),
                "asset_root": str((args.assets or args.input.parent).resolve()),
                "next_command": ["python", str(Path(__file__).resolve()), "--template", str(args.template),
                                 "build", "--input", str(args.output.resolve()), "--output", "NEW_BUILD_DIRECTORY",
                                 "--geometry-policy", "computed", "--assets", str((args.assets or args.input.parent).resolve())],
                "page_count": len(author["pages"]), "geometry_policy": "computed",
                "scope": "optimality only within declared merge regions, candidates and evaluated budget; no semantic or aesthetic verdict"}
    if args.command == "measure-layout":
        from presentation_measurement import measure_document
        from presentation_library import profile_path
        if external_target(args.report).exists():
            raise ValueError("measurement report must be a new path")
        report = measure_document(args.input, template_root=args.template,
            tokens=profile_path(args.profile) if args.profile else args.tokens, page_ids=args.page_ids,
            asset_root=args.assets or args.input.parent, geometry_policy=args.geometry_policy)
        write_new_json(args.report, report)
        return {"valid": report["valid"], "report": str(args.report.resolve()), "scope": report["scope"],
                "timings_ms": report.get("timings_ms"),
                "pages": [{"page_id": page["page_id"], "valid": page["valid"],
                           "flow": {key: value for key, value in page.get("measurement", {}).get("flow", {}).items() if key in {"available", "required", "slack"}},
                           "diagnostic": page.get("diagnostic")} for page in report["pages"]]}
    if args.command == "design-block":
        from presentation_designs import compose_design_block
        targets = [external_target(path) for path in (args.output, args.report)]
        if targets[0] == targets[1] or any(path.exists() for path in targets):
            raise ValueError("block and report destinations must be distinct new paths")
        try:
            block, report = compose_design_block(read_json(args.input), template_root=args.template,
                tokens=args.tokens, profile=args.profile, asset_root=args.assets or args.output.parent)
        except ValueError as exc:
            if isinstance(getattr(exc, "report", None), dict):
                write_new_json(args.report, exc.report)
            raise
        write_new_json(args.report, report)
        write_new_json(args.output, block)
        return {"valid": True, "output": str(args.output.resolve()), "report": str(args.report.resolve()),
                "parent_measurement": "required: insert block into grid-compose pages[].groups[].blocks; build the resulting author with computed geometry",
                "asset_root": str((args.assets or args.output.parent).resolve())}
    if args.command == "designs":
        from presentation_designs import design_catalog
        if args.identifier:
            return design_catalog(args.identifier, template_root=args.template)
        if args.offset < 0 or not 1 <= args.limit <= 100:
            raise ValueError("designs offset must be nonnegative and limit must be 1..100")
        records = design_catalog(template_root=args.template)
        from presentation_selection import selection_metadata, priority_rank
        records = [{**record, **selection_metadata(record)} for record in records]
        records.sort(key=lambda record: (priority_rank(record, args.scenario), record["id"]))
        return {"total": len(records), "offset": args.offset, "limit": args.limit,
                "next_offset": args.offset + args.limit if args.offset + args.limit < len(records) else None,
                "items": records[args.offset:args.offset + args.limit],
                "scenario": args.scenario,
                "sort_scope": "explicit task-context priority then stable ID; not an aesthetic score",
                "count_scope": "active derived versions only; physically removed IDs remain tombstones, not selectable designs; do not add originals to claim independent designs"}
    if args.command == "design-compose":
        from presentation_designs import compose_design_document
        destinations = [args.output, args.report] + ([args.output_template] if args.output_template else [])
        resolved = [external_target(path) for path in destinations]
        if len(set(resolved)) != len(resolved) or any(a in b.parents or b in a.parents for i, a in enumerate(resolved) for b in resolved[i + 1:]):
            raise ValueError("author, report and derived template destinations must be distinct and outside one another")
        if any(path.exists() for path in resolved):
            raise ValueError("design output destinations must not already exist")
        assets = args.assets or args.output.parent
        request = request_for_saved_author(args.input, args.output)
        try:
            author, report = compose_design_document(request, template_root=args.template,
                output_template=args.output_template, tokens=args.tokens, profile=args.profile,
                asset_root=assets, source_root=args.input.parent)
        except ValueError as exc:
            if isinstance(getattr(exc, "report", None), dict):
                write_new_json(args.report, exc.report)
            raise
        write_new_json(args.report, report)
        write_new_json(args.output, author)
        return {"valid": True, "output": str(args.output.resolve()), "report": str(args.report.resolve()),
                "page_count": len(author["pages"]), "geometry_policy": "computed",
                "build_template": report["build_template"], "asset_root": str(assets.resolve()),
                "next_command": ["python", str(Path(__file__).resolve()), "--template", report["build_template"],
                                 "build", "--input", str(args.output.resolve()), "--output", "NEW_BUILD_DIRECTORY",
                                 "--assets", str(assets.resolve()), "--geometry-policy", "computed"],
                "recompose": report["recompose"]}
    if args.command == "grid-patterns":
        from presentation_grid_planner import grid_pattern_catalog
        return grid_pattern_catalog(args.identifier)
    if args.command == "grid-compose":
        from presentation_grid_planner import plan_grid_document, GridPlanningError
        for destination in (args.output, args.report):
            if external_target(destination).exists():
                raise ValueError(f"output already exists: {destination}")
        if args.output.resolve() == args.report.resolve():
            raise ValueError("author and report destinations must differ")
        try:
            author, report = plan_grid_document(read_json(args.input), template_root=args.template,
                                                tokens=args.tokens, profile=args.profile,
                                                asset_root=args.assets or args.input.parent)
        except GridPlanningError as exc:
            write_new_json(args.report, exc.report)
            raise
        write_new_json(args.report, report)
        write_new_json(args.output, author)
        return {"valid": True, "output": str(args.output.resolve()), "report": str(args.report.resolve()),
                "page_count": len(author["pages"]), "geometry_policy": "computed"}
    if args.command == "visual-validate":
        from presentation_compiler import preview_visual_assets
        return preview_visual_assets(args.input, args.output, args.assets, args.asset_ids)
    if args.command == "wireframe-compose":
        from presentation_wireframes import compose_wireframe_document
        for destination in (args.output, args.report):
            if external_target(destination).exists():
                raise ValueError(f"output already exists: {destination}")
        if args.output.resolve() == args.report.resolve():
            raise ValueError("author and report destinations must differ")
        author, report = compose_wireframe_document(read_json(args.input), template_root=args.template,
                                                   tokens=args.tokens, profile=args.profile,
                                                   asset_root=args.assets or args.input.parent)
        write_new_json(args.report, report)
        write_new_json(args.output, author)
        return {"valid": True, "output": str(args.output.resolve()), "report": str(args.report.resolve()),
                "page_count": len(author["pages"]), "geometry_policy": "computed"}
    if args.command == "layout-preflight":
        from presentation_preflight import preflight_document
        result = preflight_document(args.input, template_root=args.template, tokens=args.tokens,
                                    page_ids=args.page_ids, asset_root=args.assets, geometry_policy=args.geometry_policy)
        if args.output:
            write_new_json(args.output, result)
        return result
    if args.command == "catalog-import":
        from presentation_native_catalog import build_native_catalog
        sources = read_json(args.sources)
        if isinstance(sources, dict):
            if set(sources) != {"sources"}:
                raise ValueError("catalog sources object requires only sources")
            sources = sources["sources"]
        if not isinstance(sources, list):
            raise ValueError("catalog sources must be a list")
        return build_native_catalog(sources, args.output)
    if args.command == "catalog":
        from presentation_native_catalog import list_native_assets, describe_native_asset
        if args.identifier:
            return describe_native_asset(args.catalog, args.identifier)
        return list_native_assets(args.catalog, query=args.query, kind=args.kind, source=args.source,
                                  offset=args.offset, limit=args.limit, include_hidden=args.include_hidden)
    if args.command == "catalog-build":
        from presentation_native_catalog import instantiate_native_assets
        request = read_json(args.request)
        if not isinstance(request, dict) or set(request) - {"asset_ids", "columns", "texts"} or "asset_ids" not in request:
            raise ValueError("catalog request requires asset_ids and optional columns/texts; arbitrary geometry is not accepted")
        return instantiate_native_assets(args.catalog, request["asset_ids"], args.pptx,
                                         columns=request.get("columns"), texts=request.get("texts"))
    if args.command == "palettes":
        from presentation_palette import palette_catalog, describe_palette
        if args.identifier:
            return describe_palette(args.identifier)
        records = palette_catalog()
        return {"total": len(records), "items": records}
    if args.command == "chart-assets":
        from presentation_chart_assets import chart_assets, describe_chart_asset
        if args.identifier:
            desc = describe_chart_asset(args.identifier)
            if getattr(args, "full", False):
                return desc
            ex = desc.get("example") or {}
            opt_props = (desc.get("options_schema") or {}).get("properties") or {}
            return {
                "id": desc.get("id"),
                "label": desc.get("label"),
                "label_cn": desc.get("label_cn"),
                "categories": desc.get("categories"),
                "executable": desc.get("executable"),
                "use_cases": desc.get("use_cases"),
                "avoid": desc.get("avoid"),
                "thinkcell_features": desc.get("thinkcell_features"),
                "options_keys": sorted(opt_props.keys()),
                "usage_in_page_blocks": {
                    "id": "main-chart",
                    "block": "ft_chart",
                    "asset": desc.get("id"),
                    "data": ex.get("data", {}),
                    "options": ex.get("options", {}),
                },
                "limitations": desc.get("limitations"),
                "full_hint": "Pass `--full` for complete JSON schemas and provenance.",
            }
        if args.offset < 0 or not 1 <= args.limit <= 100:
            raise ValueError("chart-assets offset must be nonnegative and limit 1..100")
        if len(args.query) > 256:
            raise ValueError("chart-assets query must be at most 256 characters")
        wanted = None if args.executable is None else args.executable == "true"
        terms = args.query.casefold().split()
        records = [r for r in chart_assets() if
                   (wanted is None or r["executable"] == wanted) and
                   (args.category is None or args.category in r["categories"]) and
                   all(t in json.dumps(r, ensure_ascii=False).casefold() for t in terms)]
        sliced = records[args.offset:args.offset + args.limit]
        if getattr(args, "full", False):
            return {"total": len(records), "offset": args.offset, "limit": args.limit, "items": sliced}
        return {
            "total": len(records), "offset": args.offset, "limit": args.limit,
            "tip": "Run `chart-assets chart.<id>` for exact fields & example, or `--full` for full schemas.",
            "items": [
                {"id": r["id"], "label": r.get("label_cn") or r["label"], "categories": r["categories"], "family": r["family"]}
                for r in sliced
            ],
        }
    if args.command == "chart-build":
        from presentation_chart_assets import chart_story
        request = read_json(args.request)
        if not isinstance(request, dict) or set(request) - {"asset", "data", "options", "palette_id"} or not {"asset", "data"} <= set(request):
            raise ValueError("chart request requires asset/data and optional options/palette_id")
        author = chart_story(request["asset"], data=request["data"], options=request.get("options"))
        if "palette_id" in request:
            author["brief"]["palette_id"] = request["palette_id"]
        args.tokens, args.assets, args.geometry_policy = None, None, "computed"
        return build_author(author, args, asset_root=args.request.parent)
    if args.command == "storybook-export":
        from presentation_storybook import build_storybook
        return build_storybook(args.catalog, args.output, template=args.template, title=args.title)
    if args.command == "native-import":
        from presentation_native import extract_native_project
        return extract_native_project(args.input, args.output, slides=args.slides)
    if args.command == "native-inspect":
        from presentation_native import inspect_native_project
        return inspect_native_project(args.project)
    if args.command == "native-build":
        from presentation_native import rebuild_native_project
        return rebuild_native_project(args.project, args.pptx)
    if args.command == "atoms":
        from presentation_library import author_atoms
        return author_atoms(args.identifier)
    if args.command == "library":
        from presentation_library import library
        return library(args.template, identifier=args.identifier, kind=args.kind, scenario=args.scenario, layer=args.layer,
                       relationship=args.relationship, status=args.status, query=args.query or "",
                       executable=None if args.executable is None else args.executable == "true",
                       offset=args.offset, limit=args.limit)
    if args.command == "compose":
        target = external_target(args.output)
        if target.exists():
            raise ValueError("author output already exists")
        from presentation_recipes import compose_document
        author = compose_document(read_json(args.input), template_root=args.template, source_root=args.input.parent,
                                  tokens=args.tokens, profile=args.profile,
                                  asset_root=args.assets or args.input.parent)
        output = write_new_json(args.output, author)
        return {"output": str(output), "project_id": author["project_id"], "revision": author["revision"],
                "page_count": len(author["pages"]), "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
                "design_profile": author["brief"]["design_profile"],
                "recipe_usage": author["brief"]["recipe_usage"], "validation": "normal compiler measured all lowered scenes"}
    if args.command == "capabilities":
        from presentation_composition import COMPONENTS
        from presentation_multi_visual import RELATIONS
        counts = presentation_ops.asset_counts(args.template)
        summary = (f"{counts['ui_blocks_count']} ui.* blocks, "
                   f"{counts['diagram_blocks_count']} diagram blocks within that set, "
                   f"{counts['ft_charts_count']} FT charts via ui.ft_chart, "
                   f"{counts['semantic_icons_count']} semantic icons")
        return {"schema_version": "0.1", "author_document": "0.1",
                "operations": {"schema": OPS_SCHEMA, "cli": "ops --request REQUEST.json",
                               "python": "report_engine.execute_operation(request)",
                               "discover": {"schema": OPS_SCHEMA, "action": "capabilities"}},
                "page_kinds": ["scene", "template", "layout"],
                "logic_author": "logic-author --run DIR --model SELECTOR [--model SELECTOR ...] --edition EDITION --output NEW_AUTHOR",
                "report_author": "report-author --run DIR --model SELECTOR [--model SELECTOR ...] --input AUDIENCE_DRAFT --output NEW_AUTHOR",
                "checkpoint": "checkpoint --pptx FILE [--build-dir DIR] [--author FILE] [--run DIR] [--controller FILE] [--audit-return FILE] [--page ID] [--node ID] [--review pagination|content]",
                "new_author": {"primary_front_door": ["route", "discover", "draft --storyline", "draft --init", "measure", "build --for-audience --render-pngs", "audit"],
                               "assets": counts,
                               "preferred_page_format": f"page.blocks ({summary}, ui.custom_svg, split+stack, automatic bottom-pinned source_footer)",
                               "start": "draft --init --output author.json",
                               "storyline_bridge": "Put each supplied auto_layout focal/context pair in pages[i].blocks. route --storyline storyline.json plans only. draft --storyline storyline.json --output author.json measures pairs and identifies remaining examples.",
                               "auto_layout": "draft --auto-layout intent.json --output author.json --report layout.json (one focal and one context block or 2-3 items with a declared relation, no dimensions)",
                               "auto_layout_relations": sorted(RELATIONS),
                               "route_visuals": "route --intent '<slide argument>' --used '<earlier blocks>' (or route --storyline storyline.json for whole-deck planning)",
                               "legacy_low_level": "atoms (only for custom engine extensions or legacy compatibility; do NOT hand-author raw text-only layout grids for audience decks)",
                               "layout_contract": "layouts [name]",
                               "bd_handoff": "Use report-author to bind selected models to your own audience draft. Use logic-author when the requested artifact is a diagram of the analysis.",
                               "compile": "build --for-audience --input author.json --geometry-policy computed --output built --pptx report.pptx --render-pngs"},
                "storybook": {"export": "storybook-export --catalog CATALOG --output NEW_SITE",
                    "native_discovery": "catalog [ID] [--catalog ADDITIONAL_CATALOG] [--kind page|group|atom]",
                    "native_import": "catalog-import --sources SOURCES_JSON --output NEW_CATALOG",
                    "native_build": "catalog-build [--catalog ADDITIONAL_CATALOG] --request REQUEST_JSON --pptx NEW_PPTX",
                    "chart_discovery": "chart-assets [ID] [--category TYPE] [--executable true]",
                    "palette_discovery": "palettes [ID]; author brief.palette_id or chart request palette_id",
                    "chart_build": "chart-build --request REQUEST_JSON --output NEW_PROJECT [--pptx NEW_PPTX]",
                    "new_author_rule": f"For new audience decks, author via `route` + `draft --init` + `page.blocks` ({summary}, ui.custom_svg). Low-level `atoms` and raw `layout` trees are retained only for custom layout extensions.",
                    "offline_browser": "search, source-region/engine previews, parameter requests; generation via normal CLI"},
                "native_roundtrip": {
                    "import": "native-import --input SOURCE_PPTX --output NEW_PROJECT [--slides 4]",
                    "inspect": "native-inspect --project PROJECT",
                    "build": "native-build --project PROJECT --pptx NEW_PPTX",
                    "scope": "full-package XML configuration replay with native geometry/text edits; no automatic reflow",
                    "source_required_for_rebuild": False,
                    "acceptance": "requires same-renderer visual comparison and target-operation evidence"},
                "geometry_policy": {"default": "computed", "historical_reproduction": "--geometry-policy legacy-replay",
                                    "computed_sources": ["layout tree", "parameterized template", "saved recipe_source replay"],
                                    "raw_scene_frames": "rejected in computed mode"},
                "layouts": {"command": "layouts [name] [--tokens PATH]", "layout_version": "0.1",
                            "source": "persistent author tree, re-solved on each build", "output": "layout/*.report.json and *.scene.json"},
                "layout_preflight": {"command": "layout-preflight --input AUTHOR [--page ID] [--output NEW_REPORT]",
                                     "scope": "same layout/component/text-fit/profile-floor path; stage timings and constraint deficits; no project/PPTX export"},
                "grid_patterns": {"discover": "grid-patterns [grid.ID]",
                                  "compose": "grid-compose --input REQUEST --output NEW_AUTHOR --report NEW_REPORT [--profile ID] [--tokens PATH] [--assets PATH]",
                                  "scope": "explicit semantic groups and finite declared candidates; persistent layout tree; no global pagination"},
                "icons": "icons [key] [--query TEXT] [--offset N --limit N] [--tokens PATH]",
                "design_preferences": {"automatic_fill": "solid", "gradient": "lowest preference",
                                       "scope": "layout/topology defaults; no general design scoring optimizer"},
                "scene_elements": ["text", "shape", "chart", "image", "connector", "group", "component"],
                "components": {"command": "components [name] [--tokens PATH]", "contract": "0.1",
                               "names": list(COMPONENTS)},
                "typography": {"command": "typography [--tokens PATH | --profile report-14pt] [--example]",
                               "units": "SVG px; named profile also reports native pt", "global_field": "brief.design_profile"},
                "visual_assets": "visual-validate --input AUTHOR --output NEW_DIRECTORY [--assets ROOT] [--asset ID]; computed layout image.asset_ref",
                "wireframes": "wireframe-compose --input REQUEST --output NEW_AUTHOR --report NEW_REPORT; library --layer wireframe",
                "library": "library [ID] [--layer LAYER] [--kind KIND] [--relationship TYPE] [--status STATUS] [--query TEXT] [--offset N --limit N]",
                "template_designs": {"discovery": "designs [design.ID] [--offset N --limit N]; library --kind template-design",
                                     "compose": "design-compose --input REQUEST --output AUTHOR --report REPORT [--output-template NEW_TEMPLATE] [--assets ASSETS]",
                                     "block": "design-block --input REQUEST --output BLOCK --report REPORT; insert BLOCK into grid-compose groups[].blocks",
                                     "scope": "derived versions of preserved prototypes; source content changes require recompose; block_capability declares actual embedding support; generated author uses normal computed build"},
                "pagination": {"build_command": "build --input PAGINATION_REQUEST --output NEW_PROJECT --geometry-policy computed [--pptx NEW_PPTX]", "command": "paginate --input REQUEST --output AUTHOR --report REPORT [--assets DIR] [--tokens TOKENS | --profile ID]",
                               "scope": "explicit merge regions, bounded interval evaluation and minimum page count within declared constraints; budget exhaustion is reported"},
                "measurement": "measure-layout --input AUTHOR --report REPORT [--page ID] [--tokens TOKENS | --profile ID] [--assets DIR]",
                "layout_quality": "layout-quality --input REQUEST --output REPORT [--tokens TOKENS] [--assets DIR]; optional measured candidate comparison, existing compact grid default unchanged",
                "compose": "compose --input REQUEST --output NEW_AUTHOR [--profile report-14pt] [--tokens PATH]",
                "asset_discovery": {"inventory": "inventory [--variants] [--family ID] [--offset N] [--limit N]",
                                    "query": "query --task TEXT [--variants] [--limit N]",
                                    "detail": "describe FAMILY [--variant ID]",
                                    "match_method": "declared metadata word and Chinese-bigram overlap"},
                "workflow": "host-driven, checks and budgets cover registered operations",
                "template": str(args.template), "native_editing": "requires target-operation evidence"}
    if args.command == "components":
        from presentation_composition import component_catalog
        _, _, values = load_template(args.template, args.tokens)
        return component_catalog(args.name, values)
    if args.command == "layouts":
        from presentation_layout import layout_catalog
        _, _, values = load_template(args.template, args.tokens)
        return layout_catalog(args.name, values)
    if args.command == "icons":
        from presentation_icons import icon_catalog
        _, _, values = load_template(args.template, args.tokens)
        return icon_catalog(args.key, values, offset=args.offset, limit=args.limit, query=args.query)
    if args.command == "typography":
        if args.profile:
            from presentation_text_profile import describe_text_profile, text_profile_story
            return text_profile_story(args.profile) if args.example else describe_text_profile(args.profile)
        if args.example:
            raise ValueError("typography --example requires --profile")
        from presentation_typography import typography_catalog
        _, _, values = load_template(args.template, args.tokens)
        return typography_catalog(values)
    if args.command == "inventory":
        return inventory_assets(args.template, family=args.family, variants=args.variants,
                                offset=args.offset, limit=args.limit)
    if args.command == "query":
        return query_assets(args.template, args.task, args.limit, variants=args.variants, scenario=args.scenario)
    if args.command == "describe":
        if args.variant:
            from presentation_source_designs import _require_active
            _require_active(f"design.{args.family}/{args.variant}")
        root, catalog, _ = load_template(args.template)
        if args.family not in catalog["families"] and not args.variant:
            from presentation_ui_blocks import UI_BLOCKS, ui_block_catalog
            key_norm = str(args.family or "").strip().removeprefix("ui.")
            if key_norm in {"split", "stack"}:
                fake = argparse.Namespace(command="ui-blocks", identifier=key_norm, sheets=False, group=None, full=False)
                return execute(fake)
            if str(args.family or "").strip().startswith(("chart.", "ft_chart:")):
                fake = argparse.Namespace(command="ui-blocks", identifier=str(args.family).strip(), sheets=False, group=None, full=False)
                return execute(fake)
            if key_norm in UI_BLOCKS:
                return {
                    "resolved_as": "ui_block",
                    "hint": f"Resolved UI block 'ui.{key_norm}' directly (equivalent to `ui-blocks {key_norm}` / `discover {key_norm}`)",
                    **ui_block_catalog(key_norm),
                }
            raise KeyError(
                f"Unknown template family {args.family!r}. Available families: {sorted(catalog['families'])}. "
                f"For UI blocks or FT charts, use `discover <id>` or `ui-blocks <id>`."
            )
        family = catalog["families"][args.family]
        if args.variant:
            return {"family": args.family, "variant": args.variant,
                    "definition": family["variants"][args.variant],
                    "prototype_content": family.get("prototype_content", {})}
        return {**asset_summary(root, catalog, args.family, family), "definition": family}
    if args.command == "control":
        state = mutate_control(args.state, args.expected_sha256,
                               lambda current: controller_action(current, read_json(args.action)))
        import presentation_controller as controller
        return {"state": str(args.state), "sha256": hashlib.sha256(args.state.read_bytes()).hexdigest(),
                "release": controller.evaluate_release(state)}
    if args.command == "status":
        import presentation_controller as controller
        state = read_json(args.state)
        result = controller.evaluate_release(state, read_json(args.input) if args.input else None)
        result["state_sha256"] = hashlib.sha256(args.state.read_bytes()).hexdigest()
        return result
    if args.command == "ui-blocks":
        from presentation_ui_blocks import ui_block_catalog, CONTACT_SHEETS, VERSION as UI_VERSION
        if args.identifier:
            ident = str(args.identifier).strip()
            if ident in {"split", "ui.split"}:
                return {
                    "id": "ui.split", "block_id": "split", "kind": "layout-container",
                    "label": "水平非对称分栏容器（2–4 列，支持内嵌 stack 纵向叠加）",
                    "required_fields": ["id", "block", "items"],
                    "optional_fields": ["ratios", "gap", "column_gap", "focus_role"],
                    "example": {
                        "id": "main-split", "block": "split", "ratios": [60, 40],
                        "items": [
                            {"id": "left-focal", "block": "ft_chart", "focus_role": "focal", "asset": "chart.waterfall", "data": {}, "options": {}},
                            {"id": "right-stack", "block": "stack", "focus_role": "context", "items": [
                                {"id": "r-top", "block": "callout_banner", "label": "结论", "text": "..."},
                                {"id": "r-bot", "block": "evidence_table", "columns": ["项", "值"], "rows": [["A", "10"]]},
                            ]},
                        ],
                    },
                }
            if ident in {"stack", "ui.stack"}:
                return {
                    "id": "ui.stack", "block_id": "stack", "kind": "layout-container",
                    "label": "纵向叠加容器（2–4 块，可置于页内或 split 子栏中）",
                    "required_fields": ["id", "block", "items"],
                    "optional_fields": ["gap", "focus_role"],
                    "example": {
                        "id": "right-stack", "block": "stack", "gap": 12,
                        "items": [
                            {"id": "top-blk", "block": "kpi_strip", "items": [{"label": "指标", "value": "100"}]},
                            {"id": "bot-blk", "block": "callout_banner", "label": "说明", "text": "..."},
                        ],
                    },
                }
            if ident.startswith("chart.") or ident.startswith("ft_chart:"):
                from presentation_chart_assets import describe_chart_asset
                cid = ident.removeprefix("ft_chart:")
                cdesc = describe_chart_asset(cid)
                ex = cdesc.get("example") or {}
                return {
                    "id": cdesc.get("id", cid), "resolved_as": "ui.ft_chart",
                    "label": cdesc.get("label_cn") or cdesc.get("label"),
                    "usage_in_page_blocks": {
                        "id": "main-chart", "block": "ft_chart", "asset": cdesc.get("id", cid),
                        "data": ex.get("data", {}), "options": ex.get("options", {}),
                    },
                    "options_hint": cdesc.get("thinkcell_features", []),
                }
            from presentation_ui_blocks import UI_BLOCKS
            if ident.removeprefix("ui.") not in UI_BLOCKS:
                from presentation_chart_assets import chart_assets, describe_chart_asset
                chart_ids = {r["id"] for r in chart_assets()}
                cand_chart = f"chart.{ident}"
                if cand_chart in chart_ids:
                    cdesc = describe_chart_asset(cand_chart)
                    ex = cdesc.get("example") or {}
                    return {
                        "id": cdesc.get("id", cand_chart), "resolved_as": "ui.ft_chart",
                        "label": cdesc.get("label_cn") or cdesc.get("label"),
                        "usage_in_page_blocks": {
                            "id": "main-chart", "block": "ft_chart", "asset": cdesc.get("id", cand_chart),
                            "data": ex.get("data", {}), "options": ex.get("options", {}),
                        },
                        "options_hint": cdesc.get("thinkcell_features", []),
                    }
            return ui_block_catalog(ident)
        if args.sheets:
            return {"version": UI_VERSION, "contact_sheets": CONTACT_SHEETS}
        blocks = ui_block_catalog()
        if args.group:
            blocks = [b for b in blocks if b["group"] == args.group]
        if getattr(args, "full", False):
            return {"version": UI_VERSION, "count": len(blocks), "contact_sheets": CONTACT_SHEETS, "blocks": blocks}
        return {
            "version": UI_VERSION,
            "count": len(blocks),
            "tip": "Run `ui-blocks <block_id>` for exact fields & example, or pass `--full` for all verbose schemas.",
            "blocks": [
                {"id": b["id"], "group": b["group"], "label": b["label"], "required": b["required_fields"]}
                for b in blocks
            ],
        }
    if args.command == "theme-extract":
        from presentation_theme_pack import extract_theme_pack
        aliases = [a.strip() for a in str(getattr(args, "aliases", "") or "").split(",") if a.strip()]
        scenarios = [s.strip() for s in str(getattr(args, "scenarios", "") or "").split(",") if s.strip()]
        pack, manifest = extract_theme_pack(
            args.pptx, args.output,
            pack_id=args.id, label=args.label, confidentiality=args.confidentiality,
            aliases=aliases or None, scenarios=scenarios or None,
        )
        return {
            "manifest": str(manifest),
            "id": pack["id"],
            "label": pack["label"],
            "aliases": pack.get("aliases", []),
            "scenarios": pack.get("scenarios", []),
            "source_pptx": pack["source_pptx"],
            "theme_slots": pack["theme_slots"],
            "fonts": pack["fonts"],
            "role_backgrounds": pack["role_backgrounds"],
            "chrome": pack["chrome"],
            "body_guardrails": pack["body_guardrails"],
        }
    if args.command == "templates":
        from presentation_theme_pack import ENTERPRISE_TEMPLATES_DIR, list_enterprise_templates, resolve_enterprise_template
        items = list_enterprise_templates()
        query = str(getattr(args, "query", "") or "").strip()
        resolved = resolve_enterprise_template(query) if query else None
        return {
            "templates_dir": str(ENTERPRISE_TEMPLATES_DIR),
            "count": len(items),
            "query": query or None,
            "matched_path": str(resolved) if resolved else None,
            "templates": items,
            "usage": "在 storyline.json 或 author.json 的 brief.theme_pack 中直接填模板 ID 或中文别名（如 \"<企业名>\"）即可自动套用；若目录为空，可用 `draft --extract-theme <企业模板.pptx> --output <dir> --aliases \"...\"` 提取并放入 assets/enterprise-templates/<id>/。",
        }
    if args.command == "discover":
        from presentation_ui_blocks import (
            CONTACT_SHEETS, FT_CHART_SHEETS, ICON_CONTACT_SHEET,
            VERSION as UI_VERSION, ui_block_catalog,
        )
        if getattr(args, "enterprise_templates", False):
            from presentation_theme_pack import ENTERPRISE_TEMPLATES_DIR, list_enterprise_templates
            items = list_enterprise_templates()
            return {"templates_dir": str(ENTERPRISE_TEMPLATES_DIR), "count": len(items), "templates": items}
        if args.theme_pack:
            from presentation_theme_pack import load_theme_pack
            pack, pack_dir = load_theme_pack(str(args.theme_pack))
            return {"theme_pack": pack, "pack_dir": str(pack_dir) if pack_dir else None}
        if getattr(args, "rationale", False):
            from presentation_experience import search_asset_rationales
            return search_asset_rationales(
                query=args.query or getattr(args, "logic", "") or (args.identifier or ""),
                limit=5,
            )
        if getattr(args, "cases", False):
            from presentation_experience import search_experience_cases
            return search_experience_cases(
                query=args.query or getattr(args, "logic", "") or (args.identifier or ""),
                limit=3,
            )
        if args.identifier:
            from presentation_experience import get_asset_rationale
            if args.identifier.startswith("ui.") or args.identifier in {b["block_id"] for b in ui_block_catalog()}:
                record = dict(ui_block_catalog(args.identifier))
                if getattr(args, "slot_width", None) is not None or getattr(args, "slot_height", None) is not None or getattr(args, "split", ""):
                    from presentation_capacity import block_capacity, parse_split_ratios, slot_geometry
                    ratios = parse_split_ratios(args.split) if args.split else None
                    sw, sh = slot_geometry(split_ratios=ratios, slot_index=0)
                    if args.slot_width is not None:
                        sw = float(args.slot_width)
                    if args.slot_height is not None:
                        sh = float(args.slot_height)
                    record["capacity_at_slot"] = block_capacity(record["block_id"], slot_width=sw, slot_height=sh)
                rat = get_asset_rationale(record.get("id") or args.identifier)
                if rat:
                    record["rationale"] = rat
                return record
            from presentation_library import library
            res = library(args.template, identifier=args.identifier)
            if isinstance(res, dict):
                rat = get_asset_rationale(args.identifier)
                if rat:
                    res = dict(res)
                    res["rationale"] = rat
            return res
        if args.sheets:
            return {"version": UI_VERSION, "contact_sheets": CONTACT_SHEETS, "ft_chart_sheets": FT_CHART_SHEETS,
                    "icon_contact_sheet": ICON_CONTACT_SHEET}
        if getattr(args, "styles", False):
            from presentation_ui_styles import style_variants_catalog
            from presentation_layout_styles import layout_style_catalog
            cat = style_variants_catalog()
            cat["layout_styles"] = layout_style_catalog()
            return cat
        if getattr(args, "icons", False):
            from presentation_icons import semantic_icon_catalog
            return semantic_icon_catalog(category=getattr(args, "category", ""), query=args.query)
        if getattr(args, "charts", False):
            from presentation_chart_assets import chart_assets
            from presentation_chart_thinkcell import FT_CATEGORIES_CN
            items = chart_assets()
            cat = getattr(args, "category", "").strip().lower()
            if cat:
                items = [c for c in items if cat in c["categories"]]
            if args.query:
                q = args.query.lower()
                items = [c for c in items if q in json.dumps(c, ensure_ascii=False).lower()]
            return {
                "count": len(items),
                "ft_categories": FT_CATEGORIES_CN,
                "ft_chart_sheets": FT_CHART_SHEETS,
                "usage": "Use directly in page.blocks via {\"id\": \"...\", \"block\": \"ft_chart\", \"asset\": \"chart.<id>\", \"data\": {...}, \"options\": {...}}",
                "charts": [
                    {
                        "id": c["id"], "label": c["label"], "label_cn": c.get("label_cn", c["label"]),
                        "categories": c["categories"], "categories_cn": c.get("categories_cn", []),
                        "family": c["family"], "thinkcell_features": c.get("thinkcell_features", []),
                        "reference_line_kinds": c.get("reference_line_kinds", []),
                    }
                    for c in items
                ],
            }
        if args.templates:
            from presentation_executive_templates import executive_page_template_catalog
            from presentation_template_designs import template_design_catalog
            proto_items = template_design_catalog(template_root=args.template)
            exec_items = executive_page_template_catalog()
            items = [
                *[{"id": t["id"], "family": t["family"], "label": t["label"],
                   "relations": t["relations"], "capacity": t["capacity"], "source": "prototype"} for t in proto_items],
                *[{"id": t["id"], "family": t["family"], "label": t["label"],
                   "relations": t["relations"], "capacity": t.get("capacity", "computed"), "source": "executive_computed"} for t in exec_items],
            ]
            if args.query:
                q = args.query.lower()
                items = [t for t in items if q in json.dumps(t, ensure_ascii=False).lower()]
            return {
                "count": len(items),
                "prototype_templates_count": len(proto_items),
                "executive_templates_count": len(exec_items),
                "usage": "Use inside page.blocks via {\"id\": \"...\", \"block\": \"template_design\", \"design\": \"<id>\", \"content\": {...}}",
                "variant_guidance": f"{len(proto_items)} prototype structural templates enforce fixed capacities; {len(exec_items)} computed executive body templates auto-reflow. Need multi-dimensional custom variants? Use elastic ui.* blocks + split/stack or ui.custom_svg.",
                "template_designs": items,
            }
        blocks = ui_block_catalog()
        if args.group:
            blocks = [b for b in blocks if b["group"] == args.group]
        if getattr(args, "logic", ""):
            lq = args.logic.lower()
            blocks = [
                b for b in blocks
                if lq in json.dumps(
                    [b["label"], b["purpose"], b["logic_relation"], b["when_to_use"], b["when_not_to_use"], b["pair_with"], b["focus_cue"], b["relations"]],
                    ensure_ascii=False,
                ).lower()
            ]
        if args.query:
            q = args.query.lower()
            blocks = [b for b in blocks if q in json.dumps(b, ensure_ascii=False).lower()]
            from presentation_library import library
            lib_hits = library(args.template, query=args.query, limit=10)
        else:
            lib_hits = None
        if getattr(args, "full", False) or args.query or getattr(args, "logic", ""):
            ui_list = [{
                "id": b["id"], "group": b["group"], "tier": b.get("tier", 2), "label": b["label"],
                "logic_relation": b["logic_relation"], "elastic_variants": b.get("elastic_variants"),
                "when_to_use": b.get("when_to_use", []), "when_not_to_use": b.get("when_not_to_use", []),
                "focus_cue": b.get("focus_cue"), "highlight_key": b.get("highlight_key"),
                "hardcoded_copy": b.get("hardcoded_copy"), "max_items": b.get("max_items"),
                "required": b["required_fields"], "optional": b.get("optional_fields", []),
            } for b in blocks]
        else:
            ui_list = [f"{b['id']} ({b['group']}): {b['label']}" for b in blocks]
        out = {
            "version": UI_VERSION,
            **presentation_ops.asset_counts(args.template),
            "ui_blocks_count": len(blocks),
            "composites": ["split (2..4 horizontal columns with ratios)", "stack (2..4 vertical stacked blocks inside a split column)"],
            "contact_sheets": CONTACT_SHEETS,
            "ft_chart_sheets": FT_CHART_SHEETS,
            "icon_contact_sheet": ICON_CONTACT_SHEET,
            "ui_blocks": ui_list,
        }
        if lib_hits is not None:
            out["library_matches"] = lib_hits.get("items", [])
        return out
    if args.command == "trace-lineart":
        import tempfile as _tf
        from PIL import Image as _PILImage
        from presentation_curve_fit import (
            trace_lineart_grid,
            trace_lineart_isocontour_grid,
            trace_lineart_multitone_grid,
            trace_lineart_open_curves_grid,
        )

        src_img = args.input.resolve()
        if not src_img.is_file():
            raise ValueError(f"trace-lineart input image not found: {src_img}")
        im_rgb = _PILImage.open(src_img).convert("RGB")
        orig_w, orig_h = im_rgb.size
        max_dim = max(64, int(args.max_dim))
        if max(orig_w, orig_h) > max_dim:
            scale = max_dim / float(max(orig_w, orig_h))
            im_rgb = im_rgb.resize(
                (max(1, round(orig_w * scale)), max(1, round(orig_h * scale))),
                _PILImage.Resampling.LANCZOS,
            )
        im = im_rgb.convert("L")
        w, h = im.size
        hist = im.histogram()
        total_px = w * h
        cum = 0
        median_gray = 255
        for g_val, cnt in enumerate(hist):
            cum += cnt
            if cum * 2 >= total_px:
                median_gray = g_val
                break
        trace_mode = str(getattr(args, "mode", "layered_ink") or "layered_ink").strip().lower()
        if str(args.threshold).strip().lower() == "auto":
            if trace_mode == "contour":
                thr = 185 if median_gray >= 230 else max(95, min(195, median_gray - 50))
            else:
                thr = 214 if median_gray >= 230 else max(110, min(220, median_gray - 35))
        else:
            thr = max(1, min(254, int(float(args.threshold))))

        raw_bytes = im.tobytes()
        ink_hex = str(args.stroke_color).strip()
        if not ink_hex or ink_hex.lower() == "auto":
            rgb_bytes = im_rgb.tobytes()
            sampled = None
            for cutoff in (min(95, max(40, int(thr * 0.55))), min(140, max(70, int(thr * 0.78))), thr):
                rs = gs = bs = cnt_px = 0
                for idx_px, g_val in enumerate(raw_bytes):
                    if g_val < cutoff:
                        rs += rgb_bytes[idx_px * 3]
                        gs += rgb_bytes[idx_px * 3 + 1]
                        bs += rgb_bytes[idx_px * 3 + 2]
                        cnt_px += 1
                if cnt_px >= 50:
                    sampled = f"#{rs // cnt_px:02X}{gs // cnt_px:02X}{bs // cnt_px:02X}"
                    break
            ink_hex = sampled or "#232129"

        gray_grid = [list(raw_bytes[y * w : (y + 1) * w]) for y in range(h)]
        bg_color = str(getattr(args, "bg_color", "#FFFFFF") or "#FFFFFF")

        if trace_mode == "layered_ink":
            shift = 0.0 if median_gray >= 230 else max(-80.0, min(0.0, float(median_gray - 245)))
            lvls = (
                max(60.0, min(245.0, float(thr))),
                max(40.0, min(220.0, 166.0 + shift)),
                max(25.0, min(180.0, 116.0 + shift)),
            )
            traced = trace_lineart_multitone_grid(
                gray_grid,
                levels=lvls,
                palette=("#726F7A", "#232129", "#121117"),
                bg_color=bg_color,
                max_shapes=max(1, int(args.max_paths)),
                error_tol=float(args.error_tol) if args.error_tol is not None else None,
            )
        elif trace_mode == "open_curves":
            traced = trace_lineart_open_curves_grid(
                gray_grid,
                upscale=2,
                threshold=float(thr),
                max_paths=max(1, int(args.max_paths)),
                error_tol=float(args.error_tol) if args.error_tol is not None else 0.48,
            )
        elif trace_mode == "contour":
            traced = trace_lineart_isocontour_grid(
                gray_grid,
                level=float(thr),
                ink_color=ink_hex,
                bg_color=bg_color,
                min_area=max(0.0, float(getattr(args, "min_area", 1.5))),
                max_shapes=max(1, int(args.max_paths)),
                error_tol=float(args.error_tol) if args.error_tol is not None else 0.45,
            )
        else:
            bin_grid = [
                [1 if raw_bytes[y * w + x] < thr else 0 for x in range(w)]
                for y in range(h)
            ]
            traced = trace_lineart_grid(
                bin_grid,
                max_hole_pixels=max(0, int(args.max_hole_pixels)),
                stroke_color=ink_hex,
                stroke_width=float(args.stroke_width),
                max_paths=max(1, int(args.max_paths)),
                error_tol=float(args.error_tol) if args.error_tol is not None else 0.85,
            )
        out_svg = args.output.resolve()
        out_svg.parent.mkdir(parents=True, exist_ok=True)
        out_svg.write_text(traced["svg"], encoding="utf-8")
        mode_notes = {
            "layered_ink": "3-tone stratified sub-pixel Marching Squares + pocket tone sampling + Cubic Bezier (preserves double-stroke brushwork, soft pencil wisps, and deep dark accents). Geometric vectorization, not generative redrawing.",
            "open_curves": "2x upscaled transparent variable-width 4-tone open Cubic Bezier curves + solid dark accents (0 white masks, preserves double-stroke brushwork). Geometric vectorization, not generative redrawing.",
            "contour": "Single-layer sub-pixel Marching Squares contour-fill + Cubic Bezier. Geometric vectorization, not generative redrawing.",
            "centerline": "Uniform-width centerline vectorization for CAD/technical schematics. Geometric vectorization, not generative redrawing.",
        }
        res = {
            "valid": True,
            "mode": f"trace_lineart_{trace_mode}",
            "trace_mode": trace_mode,
            "input": str(src_img),
            "output_svg": str(out_svg),
            "source_size": [orig_w, orig_h],
            "traced_size": [w, h],
            "threshold": thr,
            "ink_color": ink_hex,
            "shape_count": traced.get("shape_count", traced["stroke_count"]),
            "stroke_count": traced["stroke_count"],
            "cubic_count": traced["cubic_count"],
            "line_count": traced["line_count"],
            "command_count": traced["command_count"],
            "one_seg_stub_ratio": traced["one_seg_stub_ratio"],
            "note": mode_notes.get(trace_mode, mode_notes["layered_ink"]),
        }
        for opt_k in ("skeleton_pixels", "max_depth", "layers", "open_curves", "solid_accents", "upscale"):
            if opt_k in traced:
                res[opt_k] = traced[opt_k]
        if args.pptx is not None:
            import presentation_compiler as _compiler
            import ppt_runtime as _ppt_rt
            out_pptx = args.pptx.resolve()
            out_pptx.parent.mkdir(parents=True, exist_ok=True)
            preserve_groups = (trace_mode == "layered_ink")
            ungroup_root = not preserve_groups
            doc = {
                "schema_version": "0.1",
                "project_id": f"trace-lineart-{out_svg.stem}",
                "revision": 1,
                "brief": {"audience": "视觉验证", "palette_id": "classic", "design_profile": "report-14pt"},
                "sources": [],
                "facts": {},
                "pages": [{
                    "id": "p1-lineart",
                    "kind": "layout",
                    "layout_version": "0.1",
                    "layout": {
                        "id": "root",
                        "type": "column",
                        "padding": 24,
                        "children": [{
                            "id": "lineart-canvas",
                            "type": "leaf",
                            "height": 672,
                            "element": {
                                "type": "canvas_svg",
                                "svg": traced["svg"],
                                "role": "illustration",
                                "render_mode": "native",
                                "fit": "contain",
                                "ungroup_root": ungroup_root,
                                "preserve_layer_groups": preserve_groups,
                            },
                        }],
                    },
                }],
            }
            with _tf.TemporaryDirectory(prefix="htr_trace_") as tmpd:
                built_dir = Path(tmpd) / "built"
                author_json = Path(tmpd) / "author.json"
                author_json.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
                _compiler.build_project(
                    author_json,
                    built_dir,
                    template_root=args.template,
                    tokens=None,
                    asset_root=out_svg.parent,
                    geometry_policy="computed",
                    for_audience=False,
                    defer_svg_gate=True,
                )
                check = _ppt_rt.check_project(built_dir)
                _ppt_rt.export_project(built_dir, out_pptx, built_dir / "tokens.json", for_audience=False)
            res["output_pptx"] = str(out_pptx)
            res["pptx_check_status"] = check.get("status")
            res["pptx_bytes"] = out_pptx.stat().st_size if out_pptx.is_file() else 0
        return res
    if args.command == "route":
        if getattr(args, "storyline", None):
            from presentation_storyline_bridge import plan_storyline
            result = plan_storyline(read_json(args.storyline), template_root=args.template)
            result.pop("_compiled_plans", None)
            return result
        if not str(args.intent or "").strip():
            raise ValueError("route requires either --intent '...' or --storyline storyline.json")
        from presentation_visual_router import route_visual
        used_list = [x.strip() for x in str(args.used or "").split(",") if x.strip()]

        def _parse_opt_json(raw_val, allow_plain_str=False):
            s = str(raw_val or "").strip()
            if not s:
                return None
            if s.startswith("{") or s.startswith("["):
                return json.loads(s)
            p = Path(s)
            try:
                if p.is_file():
                    return json.loads(p.read_text(encoding="utf-8"))
            except OSError:
                pass
            return s if allow_plain_str else json.loads(s)

        aud_ctx_parsed = _parse_opt_json(getattr(args, "audience_context_json", ""))
        routed = route_visual(
            args.intent,
            data_shape=args.data_shape,
            used_blocks=used_list,
            top_k=args.top_k,
            features=_parse_opt_json(getattr(args, "features_json", "")),
            audience_profile=_parse_opt_json(getattr(args, "audience_json", ""), allow_plain_str=True),
            audience_context=aud_ctx_parsed,
            bd_context=_parse_opt_json(getattr(args, "bd_context_json", "")),
            comparison_group_id=getattr(args, "comparison_group", "") or None,
            prev_comparison_group=getattr(args, "prev_comparison_group", "") or None,
            density=getattr(args, "density", "auto"),
            has_theme_pack=bool(getattr(args, "has_theme_pack", False)),
            theme_dark_canvas=bool(getattr(args, "theme_dark_canvas", False)),
            deck_skin_lock=_parse_opt_json(getattr(args, "deck_skin_lock", ""), allow_plain_str=True),
        )
        from presentation_modality import allocate_modality
        from presentation_vrc import classify_visual_task
        routed["vrc_plan"] = classify_visual_task(args.intent, data_shape=args.data_shape)
        routed["modality_profile"] = allocate_modality(
            {"intent": args.intent, "blocks": []},
            delivery_mode=getattr(args, "delivery_mode", "hybrid"),
            audience_context=aud_ctx_parsed,
        )
        emit_signals_path = getattr(args, "emit_gate_signals", None)
        if emit_signals_path is not None:
            use_shared_scripts()
            import bd_htr_handoff
            norm_aud = (routed.get("semantic_compiler") or {}).get("audience_context")
            eff_aud = norm_aud if (isinstance(norm_aud, dict) and norm_aud.get("active")) else aud_ctx_parsed
            signals = bd_htr_handoff.build_htr_signal_packet(routed, audience_context=eff_aud)
            sig_dest = _write_gate_signals(emit_signals_path, signals)
            routed["gate_signals_output"] = str(sig_dest)
        if not getattr(args, "full", False) and emit_signals_path is None:
            from presentation_visual_router import compact_route_payload
            return compact_route_payload(routed)
        return routed
    if args.command == "draft":
        if args.auto_layout:
            return _draft_auto_layout(args)
        if getattr(args, "storyline", None):
            return _draft_storyline(args)
        if args.prior_report:
            raise ValueError("--prior-report requires --auto-layout or a storyline with a declared pair")
        if getattr(args, "storyline_template", False):
            from presentation_storyline_bridge import storyline_template
            tpl = storyline_template(project_id=args.project_id, audience=args.audience)
            path = write_new_json(args.output, tpl)
            return {"mode": "storyline_template", "valid": True, "output": str(path), "page_count": len(tpl["pages"])}
        if args.extract_theme:
            from presentation_theme_pack import extract_theme_pack
            aliases = [a.strip() for a in str(getattr(args, "aliases", "") or "").split(",") if a.strip()]
            scenarios = [s.strip() for s in str(getattr(args, "scenarios", "") or "").split(",") if s.strip()]
            pack, manifest = extract_theme_pack(
                args.extract_theme, args.output,
                pack_id=args.id, label=args.label, confidentiality=args.confidentiality,
                aliases=aliases or None, scenarios=scenarios or None,
            )
            return {"mode": "theme_pack", "manifest": str(manifest), "id": pack["id"], "label": pack["label"],
                    "aliases": pack.get("aliases", []), "scenarios": pack.get("scenarios", []),
                    "theme_slots": pack["theme_slots"], "fonts": pack["fonts"], "role_backgrounds": pack["role_backgrounds"]}
        if args.run:
            if not args.model or not args.input:
                raise ValueError("draft --run requires --model and --input")
            from presentation_logic_author import compose_report_author
            assets = (args.assets or args.input.parent).resolve()
            author = compose_report_author(args.run, args.model, args.input, args.output, template_root=args.template,
                                          asset_root=assets, tokens=args.tokens)
            path = write_new_json(args.output, author)
            return {"mode": "bd_bound_author", "valid": True, "output": str(path), "page_count": len(author["pages"])}
        if args.init:
            from presentation_library import profile_identity
            brief = {"audience": args.audience, "design_profile": profile_identity()}
            if args.theme_pack:
                brief["theme_pack"] = args.theme_pack
            else:
                brief["palette_id"] = "classic"
            starter_page = {
                "id": "p1-overview", "kind": "layout", "intent": "summary",
                "gap": 12,
                "job": "交代本场核心结论、关键指标快照与状态卡点",
                "notes": "请用书面口播交代核心结论、关键依据、卡点影响与本场需定事项。",
                "blocks": [
                    {"id": "hdr", "block": "slide_header", "kicker": "汇报主题", "title": "当前盘面与判断",
                     "takeaway": "先写核心判断", "takeaway_highlight": "核心判断"},
                    {"id": "kpi", "block": "kpi_strip", "items": [
                        {"label": "核心指标", "value": "85%", "unit": "达成", "highlight": True},
                        {"label": "剩余窗口", "value": "2", "unit": "工作日"},
                        {"label": "唯一卡点", "value": "1", "unit": "项滞后"},
                    ]},
                    {"id": "ban", "block": "callout_banner", "label": "核心依据",
                     "text": "请换为真实事实与主图示（多页用 draft --storyline）。"},
                    {"id": "ft", "block": "source_footer", "text": "来源：真实出处。"},
                ],
            }
            if not args.theme_pack:
                starter_page["padding"] = [50, 26, 50, 22]
            starter = {
                "schema_version": "0.1", "project_id": args.project_id, "revision": 1,
                "brief": brief, "sources": [], "facts": {},
                "pages": [starter_page],
            }
            path = write_new_json(args.output, starter)
            return {"mode": "scaffold", "valid": True, "output": str(path), "page_count": 1}
        raise ValueError("draft requires one of --init, --storyline, --storyline-template, --auto-layout, --run, or --extract-theme")
    if args.command == "capacity":
        from presentation_capacity import block_capacity, parse_split_ratios, plan_slide_capacity, slot_geometry
        from presentation_ui_blocks import UI_BLOCKS
        ratios = parse_split_ratios(args.split) if args.split else None
        if args.all:
            sw = float(args.slot_width) if args.slot_width is not None else 1180.0
            sh = float(args.slot_height) if args.slot_height is not None else 496.0
            items = [
                {
                    "id": c["id"], "group": c["group"], "archetype": c["archetype"],
                    "min_comfortable_width_px": c["min_comfortable_width_px"],
                    "fit_verdict": c["fit_verdict"],
                    "recommended_items": c["item_bounds"]["recommended_items"],
                    "max_items_at_slot": c["item_bounds"]["max_items_at_slot"],
                    "item_label_zh": c["field_char_budgets"]["item_label_single_line"]["zh_chars"],
                    "split_suitability": c["split_suitability"],
                }
                for c in (block_capacity(k, slot_width=sw, slot_height=sh, language=args.language) for k in sorted(UI_BLOCKS))
            ]
            return {"count": len(items), "slot_width_px": sw, "slot_height_px": sh, "language": args.language, "blocks": items}
        if args.blocks:
            block_ids = [b.strip() for b in args.blocks.split(",") if b.strip()]
            mode = args.mode or ("single" if len(block_ids) == 1 else "split")
            return plan_slide_capacity(block_ids, mode=mode, ratios=ratios, language=args.language)
        if not args.identifier:
            raise ValueError("capacity requires a block identifier (e.g. ui.gantt_roadmap), --blocks, or --all")
        sw, sh = slot_geometry(split_ratios=ratios, slot_index=args.slot_index, focus_role=None)
        if args.slot_width is not None:
            sw = float(args.slot_width)
        if args.slot_height is not None:
            sh = float(args.slot_height)
        return block_capacity(
            args.identifier,
            slot_width=sw,
            slot_height=sh,
            item_count=args.items,
            language=args.language,
            focus_role=args.focus_role,
            chart_asset=args.chart or None,
        )
    if args.command == "measure":
        from presentation_preflight import preflight_document
        from presentation_copy_budget import copy_budget
        collect_all = not bool(getattr(args, "fail_fast", False))
        result = preflight_document(
            args.input, template_root=args.template, tokens=args.tokens,
            page_ids=args.page or None, asset_root=args.assets or args.input.parent,
            geometry_policy=args.geometry_policy,
            collect_all_errors=collect_all,
            cache_dir=getattr(args, "cache_dir", None),
            for_audience=(args.tokens is None),
        )
        if isinstance(result, dict):
            authored_doc = None
            try:
                authored_doc = read_json(args.input)
                budget = copy_budget(
                    authored_doc,
                    (args.assets or args.input.parent).resolve(),
                    layout_pages=result.get("pages"),
                )
            except Exception as exc:
                budget = {"status": "partial_unavailable", "reason": str(exc), "pages": []}
            # Build block-id -> block-type lookup & catch cross-page duplicate authored block IDs upfront
            # (previously collect_all_errors=True skipped validate_document, hiding dup 'h'/'f' until build!).
            block_types_by_page: dict[str, dict[str, str]] = {}
            dup_id_pages: dict[str, list[str]] = {}
            if isinstance(authored_doc, dict) and isinstance(authored_doc.get("pages"), list):
                def _walk_authored_blocks(node: Any, pid_s: str, bmap: dict[str, str], seen_on_page: set[str]) -> None:
                    if isinstance(node, dict):
                        bid_v = node.get("id")
                        bname_v = node.get("block")
                        if isinstance(bid_v, str) and bid_v.strip():
                            bid_s = bid_v.strip()
                            if isinstance(bname_v, str) and bname_v.strip():
                                bmap[bid_s] = bname_v.strip()
                            if bid_s not in seen_on_page:
                                seen_on_page.add(bid_s)
                                dup_id_pages.setdefault(bid_s, []).append(pid_s)
                        for k_c in ("items", "blocks", "left", "right", "columns"):
                            if isinstance(node.get(k_c), list):
                                for ch in node[k_c]:
                                    _walk_authored_blocks(ch, pid_s, bmap, seen_on_page)
                    elif isinstance(node, list):
                        for ch in node:
                            _walk_authored_blocks(ch, pid_s, bmap, seen_on_page)
                for apg in authored_doc["pages"]:
                    if not isinstance(apg, dict) or not apg.get("id"):
                        continue
                    pid_s = str(apg["id"])
                    bmap: dict[str, str] = {}
                    seen_p: set[str] = set()
                    _walk_authored_blocks(apg.get("blocks") or [], pid_s, bmap, seen_p)
                    block_types_by_page[pid_s] = bmap
            if args.page and isinstance(budget.get("pages"), list):
                selected = set(args.page)
                budget["pages"] = [p for p in budget["pages"] if p["page_id"] in selected]
                for key, page_ids in budget.items():
                    if key.endswith("_pages") and isinstance(page_ids, list):
                        budget[key] = [pid for pid in page_ids if pid in selected]
                # Deck-level consistency and variety remain whole-deck observations.
                budget["main_page_count"] = sum(p.get("section") != "backup" for p in budget["pages"])
                budget["backup_page_count"] = len(budget["pages"]) - budget["main_page_count"]
            result["copy_budget"] = budget
            err_summary = []
            for pg in result.get("pages") or []:
                if isinstance(pg, dict) and pg.get("valid") is False:
                    diag = pg.get("diagnostic") or {}
                    entry = {
                        "page_id": pg.get("page_id"),
                        "code": diag.get("code"),
                        "stage": diag.get("stage"),
                        "node_id": diag.get("node_id"),
                        "reason": diag.get("reason") or diag.get("error") or pg.get("error"),
                        **{k: diag[k] for k in (
                            "overflow_px", "effective_pt", "minimum_pt", "text_excerpt",
                            "required_min_svg_font_px", "raw_font_px", "scale",
                            "too_small_count", "overflow_count", "edge", "shift_svg_px", "offending_texts",
                        ) if k in diag},
                    }
                    if diag.get("code") == "canvas_svg_text_too_small" and isinstance(diag.get("required_min_svg_font_px"), (int, float)):
                        entry["recovery_hint"] = (
                            f"Scale={diag.get('scale')}: increase SVG <text> font-size to >= {diag['required_min_svg_font_px']}px "
                            f"for all {diag.get('too_small_count', 1)} offending label(s), or shrink viewBox / enlarge slot."
                        )
                    elif diag.get("code") == "canvas_svg_text_overflow" and isinstance(diag.get("shift_svg_px"), (int, float)):
                        entry["recovery_hint"] = (
                            f"Move {diag.get('overflow_count', 1)} offending label(s) inward from the {diag.get('edge', 'slot')} edge "
                            f"by >= {diag['shift_svg_px']} SVG viewBox units (or shorten text / run check-svg)."
                        )
                    if diag.get("code") == "layout_overflow" and isinstance(diag.get("overflow_px"), (int, float)):
                        ov = float(diag["overflow_px"])
                        raw_causes = [str(c) for c in (diag.get("causes") or []) if isinstance(c, str)]
                        block_roots = []
                        for cid in raw_causes:
                            root_id = cid.split("--", 1)[0]
                            if root_id and root_id not in block_roots and not any(k in root_id.lower() for k in ("hdr", "header", "foot")):
                                block_roots.append(root_id)
                        if block_roots:
                            entry["bottleneck_blocks"] = block_roots[:6]
                        ch_h = diag.get("child_heights_px")
                        if isinstance(ch_h, dict) and ch_h:
                            body_h = {k: v for k, v in ch_h.items() if not any(t in k.lower() for t in ("hdr", "header", "foot"))}
                            ranked_h = dict(sorted((body_h or ch_h).items(), key=lambda kv: kv[1], reverse=True)[:(5 if getattr(args, "compact", False) else 8)])
                            entry["child_heights_px"] = ranked_h
                            if isinstance(diag.get("available"), (int, float)):
                                entry["available_height_px"] = round(float(diag["available"]), 1)
                            tallest = next(iter(ranked_h.items()), None)
                            if getattr(args, "compact", False):
                                culprit = f" Tallest block: {tallest[0]} ({tallest[1]}px)." if tallest else ""
                            else:
                                culprit = f" Tallest block: {tallest[0]} ({tallest[1]}px); heights={ranked_h}." if tallest else ""
                        else:
                            culprit = f" Participating body blocks: {block_roots[:5]}." if block_roots else ""
                        pid_cur = str(pg.get("page_id") or "")
                        bmap_cur = block_types_by_page.get(pid_cur) or {}
                        tallest_id = tallest[0].split("--", 1)[0] if (isinstance(ch_h, dict) and ch_h and tallest) else (block_roots[0] if block_roots else "")
                        tallest_kind = bmap_cur.get(tallest_id, "")
                        is_cross_axis = "cross-axis width" in str(diag.get("reason") or "").lower()
                        if is_cross_axis and (tallest_kind == "section_band" or "band" in str(diag.get("node_id") or "").lower()):
                            knob_hint = "Set `columns: 2` on section_band (for 4 entries) or move section_band out of narrow split column."
                        elif tallest_kind in {"chevron_flow", "cycle_loop", "step_sequence", "input_platform_output", "anchor_feature_grid", "equation_synthesis", "bipolar_watershed", "chat_dialogue"}:
                            target_h = max(140, int((tallest[1] if tallest else 240) - ov - 8))
                            knob_hint = f"Set `compact: true` or `max_height: {target_h}` on `{tallest_id}` ({tallest_kind}), trim bullets, or set `page.gap: 6`."
                        elif tallest_kind == "paired_evidence_card":
                            knob_hint = f"Set `compact: true`, lower `image_height` (e.g. 140), or use `orientation: 'context_top'` on `{tallest_id}`."
                        elif tallest_kind == "evidence_table":
                            knob_hint = f"Shorten wrapping cells in `{tallest_id}` (evidence_table), remove duplicate stacked block above it, or move detail to backup."
                        elif tallest_kind == "split":
                            knob_hint = f"Set `compact: true` / `image_height` on children inside `{tallest_id}` (split), or drop a redundant stacked block / verdict_strip."
                        else:
                            knob_hint = "Set `compact: true` on diagram/card blocks, lower `image_height`, reduce `page.gap`, or remove redundant stacked blocks."
                        if getattr(args, "compact", False):
                            entry["recovery_hint"] = f"Overflow {ov:.1f}px.{culprit} {knob_hint}"
                        else:
                            entry["recovery_hint"] = (
                                f"Vertical overflow of {ov:.1f}px.{culprit} {knob_hint} "
                                "(or raise chart aspect_ratio >=2.0 / split vertically stacked blocks side-by-side)."
                            )
                    err_summary.append(entry)
            # Emit early cross-page duplicate block ID diagnostics so authors fix 'h'/'f' in turn 1 instead of at build
            selected_set = set(args.page) if args.page else None
            for dup_bid, dup_pids in sorted(dup_id_pages.items()):
                if len(dup_pids) > 1 and (selected_set is None or any(p in selected_set for p in dup_pids)):
                    result["valid"] = False
                    err_summary.append({
                        "page_id": dup_pids[1],
                        "code": "duplicate_object_id",
                        "stage": "document_validation",
                        "node_id": dup_bid,
                        "reason": f"duplicate object ID '{dup_bid}' reused across {len(dup_pids)} pages: {dup_pids[:6]}",
                        "recovery_hint": f"Prefix block ID '{dup_bid}' with each page_id (e.g. '{dup_pids[0]}-{dup_bid}', '{dup_pids[1]}-{dup_bid}') so all IDs are globally unique.",
                    })
            budget_by_pid = {
                str(cpg.get("page_id")): cpg
                for cpg in (budget.get("pages") or [])
                if isinstance(cpg, dict) and cpg.get("page_id")
            }
            def _ranked_blocks_for(pid_str: str) -> list[dict]:
                cpg = budget_by_pid.get(pid_str) or {}
                by_b = cpg.get("by_block_chars") if isinstance(cpg.get("by_block_chars"), dict) else {}
                return [{"block_id": k, "chars": v} for k, v in sorted(by_b.items(), key=lambda kv: kv[1], reverse=True)[:5]]

            flagged_copy_pids: set[str] = set()
            for pg in result.get("pages") or []:
                if not isinstance(pg, dict):
                    continue
                obs_b = (pg.get("audience_observations") or {}).get("blockers") or []
                for blk in obs_b:
                    if isinstance(blk, dict) and blk.get("category") == "copy_over_200":
                        pid = str(pg.get("page_id") or "")
                        flagged_copy_pids.add(pid)
                        narr = blk.get("rendered_svg_narrative_chars", blk.get("rendered_svg_chars"))
                        lim = blk.get("limit", 200)
                        ranked = _ranked_blocks_for(pid)
                        if getattr(args, "compact", False):
                            err_summary.append({
                                "page_id": pid,
                                "code": "copy_over_limit",
                                "stage": "rendered_svg",
                                "narrative_chars": narr,
                                "limit": lim,
                                "by_block_ranked": ranked[:3],
                                "recovery_hint": f"Trim >= {max(1, int(narr or 0) - int(lim or 200))} chars (move detail to page.notes; keep slide_header).",
                            })
                        else:
                            top_hint = f" Heaviest blocks: {ranked[:3]}." if ranked else ""
                            err_summary.append({
                                "page_id": pid,
                                "code": "copy_over_limit",
                                "stage": "rendered_svg",
                                "narrative_chars": narr,
                                "data_chrome_chars": blk.get("rendered_svg_data_chrome_chars", 0),
                                "limit": lim,
                                "by_block_ranked": ranked,
                                "recovery_hint": (
                                    f"Rendered slide exceeds audience narrative gate ({narr} > {lim} chars).{top_hint} "
                                    "Trim redundant body/callout prose (keep slide_header intact) before build --for-audience."
                                ),
                            })
            for cpg in (budget.get("pages") or []):
                if isinstance(cpg, dict) and cpg.get("exceeds_user_200_limit") and str(cpg.get("page_id")) not in flagged_copy_pids:
                    pid = str(cpg.get("page_id") or "")
                    ranked = _ranked_blocks_for(pid)
                    narr_v = cpg.get("effective_narrative_chars", cpg.get("narrative_chars"))
                    lim_v = cpg.get("char_limit", 200)
                    if getattr(args, "compact", False):
                        err_summary.append({
                            "page_id": pid,
                            "code": "copy_over_limit",
                            "stage": "copy_budget",
                            "narrative_chars": narr_v,
                            "limit": lim_v,
                            "by_block_ranked": ranked[:3],
                            "recovery_hint": f"Trim >= {max(1, int(narr_v or 0) - int(lim_v or 200))} chars (move detail to page.notes; keep slide_header).",
                        })
                    else:
                        top_hint = f" Heaviest blocks: {ranked[:3]}." if ranked else ""
                        err_summary.append({
                            "page_id": pid,
                            "code": "copy_over_limit",
                            "stage": "copy_budget",
                            "narrative_chars": narr_v,
                            "data_chrome_chars": cpg.get("data_chrome_chars", 0),
                            "limit": lim_v,
                            "by_block_ranked": ranked,
                            "recovery_hint": (
                                f"Page exceeds narrative budget ({narr_v} > "
                                f"{lim_v} chars).{top_hint} Trim redundant body/callout prose before build --for-audience."
                            ),
                        })
            if getattr(args, "compact", False):
                pages_summary = []
                for pg in result.get("pages") or []:
                    if not isinstance(pg, dict):
                        continue
                    pid = str(pg.get("page_id") or "")
                    cpg = budget_by_pid.get(pid) or {}
                    diag = pg.get("diagnostic") if isinstance(pg.get("diagnostic"), dict) else {}
                    pages_summary.append({
                        "page_id": pid,
                        "valid": pg.get("valid"),
                        "narrative_chars": cpg.get("effective_narrative_chars", cpg.get("narrative_chars")),
                        "limit": cpg.get("char_limit"),
                        **({"overflow_px": round(float(diag["overflow_px"]), 1)} if isinstance(diag.get("overflow_px"), (int, float)) else {}),
                    })
                return {
                    "valid": result.get("valid"),
                    "compact": True,
                    "errors_summary": err_summary,
                    "pages_summary": pages_summary,
                }
            result = {
                "valid": result.get("valid"),
                "errors_summary": err_summary,
                **{k: v for k, v in result.items() if k != "valid"},
            }
        return result
    if args.command == "inspect-inputs":
        from presentation_zero_path import inspect_inputs
        return inspect_inputs(list(args.paths))
    if args.command == "check-svg":
        from presentation_zero_path import check_svg
        return check_svg(
            args.svg,
            slot_width=float(args.slot_width),
            slot_height=float(args.slot_height),
            min_pt=float(args.min_pt),
            card_radius=(float(args.card_radius) if args.card_radius is not None else None),
            allow_gradient=bool(getattr(args, "allow_gradient", False)),
        )
    if args.command == "geojson-svg":
        from presentation_zero_path import geojson_to_svg
        return geojson_to_svg(
            args.geojson,
            args.output,
            points_spec=args.points or None,
            width=float(args.width),
            height=float(args.height),
            rdp_tol=float(args.rdp_tol),
            title=str(args.title or ""),
            legend=str(args.legend or ""),
            slot_width=float(args.slot_width),
            slot_height=float(args.slot_height),
            min_pt=float(args.min_pt),
        )
    if args.command == "schema":
        from presentation_ui_blocks import ui_block_catalog
        from presentation_chart_assets import describe_chart_asset, IMPLEMENTED as CHART_IMPL
        raw_tokens: list[str] = []
        for tok in args.identifiers:
            raw_tokens.extend(t.strip() for t in str(tok).split(",") if t.strip())
        compact_batch = (len(raw_tokens) >= 4) and (not bool(getattr(args, "full", False)))

        def _slim_example(obj):
            if not compact_batch:
                return obj
            if isinstance(obj, list):
                return [_slim_example(x) for x in obj[:3]]
            if isinstance(obj, dict):
                return {k: _slim_example(v) for k, v in obj.items()}
            if isinstance(obj, str) and len(obj) > 48:
                return obj[:45] + "..."
            return obj

        ui_by_name = {b["block_id"]: b for b in ui_block_catalog()}
        _CONTAINER_SCHEMAS = {
            "split": {
                "id": "ui.split",
                "kind": "layout-container",
                "purpose": "横向双栏/多栏分列容器（推荐非对称比例如 [60, 40]）",
                "required_fields": ["items"],
                "optional_fields": ["ratios", "gap", "align", "align_heights"],
                "example": {"id": "s1", "block": "split", "ratios": [60, 40], "gap": 20, "items": ["<left_block>", "<right_block>"]},
            },
            "stack": {
                "id": "ui.stack",
                "kind": "layout-container",
                "purpose": "纵向堆叠容器（用于 split 单栏内竖排 2 个子块）",
                "required_fields": ["items"],
                "optional_fields": ["gap", "ratios"],
                "example": {"id": "st1", "block": "stack", "gap": 14, "items": ["<top_block>", "<bottom_block>"]},
            },
            "cover": {
                "id": "design.cover/split",
                "kind": "page-template",
                "purpose": "标准高管封面页骨架（放在 pages[0]，page.kind='layout', page.intent='cover'）",
                "required_fields": ["design", "content"],
                "example": {"id": "p0-cover", "kind": "layout", "intent": "cover", "page_role": "cover", "justify": "center", "blocks": [{"id": "cover-tpl", "block": "template_design", "design": "design.cover/split", "content": {"eyebrow": "专题汇报", "hero_title": "主标题", "topic": "副主题", "author": "汇报团队", "date": "2026-12"}}]},
            },
            "author": {
                "id": "author.json",
                "kind": "document-envelope",
                "purpose": "完整 author.json 顶层结构（schema_version='0.1'；每页通过 page.notes 写 PPT 演讲备注；design_profile='report-14pt' 默认已全局锁定 tokens.shape.cardRadius=0 全直角）",
                "required_fields": ["schema_version", "project_id", "revision", "brief", "pages"],
                "optional_fields": ["sources", "facts"],
                "example": {"schema_version": "0.1", "project_id": "slug", "revision": 1, "brief": {"language": "zh-CN", "report_type": "decision", "audience": "管理层", "palette_id": "classic", "design_profile": "report-14pt"}, "sources": [], "facts": {}, "pages": [{"id": "p1", "kind": "layout", "intent": "summary", "notes": "本页演讲备注与细节展开（自动写入 PPT 备注栏）", "blocks": [{"id": "p1-h", "block": "slide_header", "kicker": "01", "title": "结论标题", "takeaway": "判断句"}, {"id": "p1-f", "block": "source_footer", "text": "来源：..."}]}]},
            },
            "page": {
                "id": "author.page",
                "kind": "document-envelope",
                "purpose": "单页结构与演讲备注契约：在 page 对象顶层写 `notes` 字符串即自动写入 PowerPoint 演讲备注与 notes/*.md",
                "required_fields": ["id", "kind", "intent", "blocks"],
                "optional_fields": ["notes", "page_role", "section", "justify", "padding", "gap", "gaze_pattern", "deductive_hops"],
                "example": {"id": "p1", "kind": "layout", "intent": "analysis", "section": "main", "notes": "四步详细操作步骤与口径说明...", "blocks": ["<slide_header>", "<content_block>", "<source_footer>"]},
            },
            "brief": {
                "id": "author.brief",
                "kind": "document-envelope",
                "purpose": "全稿配置、跨文化双轨、术语一致与字数分档契约（design_profile='report-14pt' 默认全直角 cardRadius=0；中文党政/国企上行设 discourse_profile='zh_institutional' + header_mode='zh_nominal_topic'；术语表写 glossary:[{canonical,forbidden}]）",
                "required_fields": ["audience"],
                "optional_fields": [
                    "language", "report_type", "discourse_profile", "header_mode", "copy_profile",
                    "layout_style", "palette_id", "design_profile", "glossary", "compliance_guardrails", "theme_pack", "custom_skin",
                ],
                "enums": {
                    "report_type": ["explain", "proposal", "diagnosis", "decision", "governance", "advisory"],
                    "discourse_profile": ["default", "zh_institutional", "en_executive"],
                    "header_mode": ["topic_plus_takeaway", "zh_nominal_topic", "en_kicker_action"],
                    "copy_profile": ["executive_speech", "advisory_readahead", "playbook_manual"],
                    "layout_style": ["classic_grid", "soft_capsule_bento", "heterogeneous_topology", "frameless_swiss"],
                },
                "example": {
                    "language": "zh-CN", "report_type": "explain",
                    "discourse_profile": "zh_institutional", "header_mode": "zh_nominal_topic",
                    "copy_profile": "executive_speech", "audience": "管理层",
                    "palette_id": "classic", "design_profile": "report-14pt",
                    "glossary": [{"canonical": "统一规范称谓", "forbidden": ["旧称1", "旧称2"]}],
                    "compliance_guardrails": {"forbidden_terms": [], "boundary_rules": [], "audience_mandates": []},
                },
            },
            "geojson-svg": {
                "id": "cli.geojson-svg",
                "kind": "cli-helper",
                "purpose": "一步将 GeoJSON + 点集 JSON 编译为原生可编辑矢量地图 SVG（自动调 check-svg）",
                "cli": "report_engine.py geojson-svg --geojson inputs/map.geojson --points pts.json --output assets/map.svg --title \"Title\"",
                "points_schema": [{"lon": 121.20, "lat": 31.29, "value": 92115, "label": "Hub (92k)", "emphasis": True}],
            },
        }
        _CONTAINER_SCHEMAS["design.cover/split"] = _CONTAINER_SCHEMAS["cover"]
        _CONTAINER_SCHEMAS["author.json"] = _CONTAINER_SCHEMAS["author"]
        for _alias in ("page.layout", "slide", "notes", "speaker_notes", "author.notes"):
            _CONTAINER_SCHEMAS[_alias] = _CONTAINER_SCHEMAS["page"]
        for _alias in ("tokens", "tokens.shape", "cardRadius", "card_radius", "design_profile", "custom_skin", "layout_style", "discourse_profile", "header_mode", "copy_profile", "glossary", "compliance_guardrails"):
            _CONTAINER_SCHEMAS[_alias] = _CONTAINER_SCHEMAS["brief"]
        # Map intuitive semantic block aliases directly to first-class UI blocks
        _UI_SEMANTIC_ALIASES = {
            **{k: "image_card" for k in ("image", "photo", "photo_card", "image_panel", "image_figure", "figure_card", "screenshot_frame", "media_card")},
            **{k: "image_gallery" for k in ("gallery", "photo_grid", "image_grid", "media_strip", "photo_strip")},
            **{k: "step_sequence" for k in ("workflow_strip", "step_ribbon", "numbered_steps", "quad_flow", "process_steps")},
            **{k: "composition_bar" for k in ("comparison_bars", "metric_compare", "bar_compare", "mini_bars")},
            **{k: "kpi_strip" for k in ("stat_cards", "kpi_compare")},
            **{k: "evidence_table" for k in ("comparison_table", "matrix_table")},
            **{k: "chat_dialogue" for k in ("chat", "chat_window", "bubble_chat", "dialogue", "conversation", "chat_mapping")},
            **{k: "folder_anatomy" for k in ("dir_tree", "directory_tree", "file_tree", "skill_folder")},
            **{k: "two_phase_loop" for k in ("workflow_loop", "adversarial_loop", "verification_loop")},
            **{k: "bipolar_watershed" for k in ("double_edged", "watershed", "bilateral_balance", "pros_cons_target", "double_edged_sword")},
            **{k: "equation_synthesis" for k in ("formula_diagram", "equation_diagram", "composition_formula", "formula_roadmap")},
            **{k: "anchor_feature_grid" for k in ("anchor_grid", "feature_grid", "milestone_features", "platform_features")},
            **{k: "input_platform_output" for k in ("three_stage_pipeline", "ipo_pipeline", "review_pipeline")},
        }
        ui_names = set(ui_by_name.keys())
        items_out = []
        errors_out = []
        seen_ids: set[str] = set()
        for raw_id in raw_tokens[:20]:
            norm = raw_id.strip()
            bare = norm.removeprefix("ui.")
            if bare in _UI_SEMANTIC_ALIASES and _UI_SEMANTIC_ALIASES[bare] in ui_by_name:
                bare = _UI_SEMANTIC_ALIASES[bare]
                norm = f"ui.{bare}"
            if bare in _CONTAINER_SCHEMAS and not norm.startswith("chart."):
                ent = _CONTAINER_SCHEMAS[bare]
                if ent["id"] not in seen_ids:
                    seen_ids.add(ent["id"])
                    items_out.append(ent)
                continue
            is_chart = norm.startswith("chart.") or (bare not in ui_names)
            if not is_chart:
                info = ui_by_name[bare]
                if info["id"] in seen_ids:
                    continue
                seen_ids.add(info["id"])
                purp = str(info.get("purpose") or "")
                items_out.append({
                    "id": info["id"],
                    "kind": "ui-block",
                    "purpose": (purp[:48] + "...") if (compact_batch and len(purp) > 50) else purp,
                    "required_fields": info.get("required_fields", []),
                    "optional_fields": info.get("optional_fields", []),
                    "example": _slim_example(info.get("example")),
                })
                continue
            try:
                cinfo = describe_chart_asset(norm)
                d_schema = cinfo.get("data_schema") or {}
                req_keys = list(d_schema.get("required", [])) if isinstance(d_schema, dict) else []
                prop_keys = list((d_schema.get("properties") or {}).keys()) if isinstance(d_schema, dict) else []
                if not prop_keys and isinstance(d_schema, dict) and isinstance(d_schema.get("oneOf"), list):
                    for branch in d_schema["oneOf"]:
                        if isinstance(branch, dict):
                            for k in (branch.get("properties") or {}).keys():
                                if k not in prop_keys:
                                    prop_keys.append(k)
                            for k in branch.get("required") or []:
                                if k not in req_keys:
                                    req_keys.append(k)
                opt_keys = sorted(((cinfo.get("options_schema") or {}).get("properties") or {}).keys())
                raw_ex = cinfo.get("example") if isinstance(cinfo.get("example"), dict) else {}
                block_ex = {
                    "id": "ch1",
                    "block": "ft_chart",
                    "asset": cinfo["id"],
                    "aspect_ratio": 1.8,
                    "data": _slim_example(raw_ex.get("data", {})),
                    "options": _slim_example(raw_ex.get("options", {})),
                }
                c_entry = {
                    "id": cinfo["id"],
                    "kind": "ft_chart",
                    "family": cinfo.get("family"),
                    "required_data_keys": req_keys,
                    "data_keys": prop_keys,
                    "option_keys": opt_keys,
                    "example": block_ex,
                }
                if not compact_batch:
                    c_entry["categories"] = cinfo.get("categories", [])
                    c_entry["avoid"] = cinfo.get("avoid")
                items_out.append(c_entry)
            except Exception as exc:
                # Try UI block fallback if user omitted prefix and fuzzy matched
                import difflib as _dl
                cand_ui = _dl.get_close_matches(norm.removeprefix("ui."), sorted(ui_names), n=3, cutoff=0.45)
                cand_ch = _dl.get_close_matches(norm.removeprefix("chart."), sorted(CHART_IMPL), n=3, cutoff=0.45)
                low_q = norm.lower()
                extra_img = ["ui.image_card", "ui.image_gallery"] if any(k in low_q for k in ("img", "image", "photo", "pic", "media", "screen", "gallery", "figure")) else []
                suggestions = list(dict.fromkeys(extra_img + [f"chart.{c}" for c in cand_ch] + [f"ui.{u}" for u in cand_ui]))
                errors_out.append({
                    "query": raw_id,
                    "error": str(exc),
                    "did_you_mean": suggestions,
                })
        include_canvas_metrics = bool(getattr(args, "canvas_metrics", False)) or any(
            it.get("id") == "ui.custom_svg" for it in items_out
        )
        canvas_contract = {
            "slide_px": [1280, 720],
            "usable_content_width_px": 1180,
            "pt_per_px_16x9": 0.75,
            "px_per_pt_16x9": 1.3333,
            "standard_svg_font_px": {
                "section_heading_16_8pt": 22.4,
                "card_title_14pt": 18.7,
                "body_12pt": 16.0,
                "tag_11pt": 14.7,
                "hard_floor_9pt": 12.0,
            },
            "prefer_native_primitives_first": [
                "ui.section_band (aligned 一、/二、/三、 sibling spines)",
                "ui.structured_list_card (macro container + numbered bold-lead micro list)",
                "ui.paired_evidence_card (1-to-1 photo/UI screenshot + isomorphic caption card)",
            ],
        }
        return {
            "valid": len(errors_out) == 0,
            "count": len(items_out),
            **({"compact": True} if compact_batch else {}),
            **({"errors": errors_out} if errors_out else {}),
            "schemas": items_out,
            **({"canvas_typography_contract": canvas_contract} if include_canvas_metrics else {}),
            "valid_page_intents": ["cover", "summary", "analysis", "comparison", "process", "architecture", "decision", "section", "appendix"],
            "common_icons": ["server", "database", "shield", "search", "truck", "team", "clock", "gear", "trend-up", "trend-down", "warning", "check", "building", "briefcase", "calendar", "document"],
            "chart_option_enums": {
                "chart_style": ["consulting_minimal", "finance_audit", "exec_highlight", "corporate_theme"],
                "highlight_tone": ["focus", "risk"],
                "number_format": ["auto", "comma", "percent", "pp", "currency", "signed"],
                "favorable_direction": ["higher", "lower"],
                "label_content": ["value", "percent", "both"],
                "legend_position": ["right", "bottom", "none"],
            },
        }
    if args.command == "refresh":
        from presentation_data_links import refresh_document_links
        import presentation_document as document
        source_doc = read_json(args.input)
        document.validate_document(source_doc)
        base_dir = (args.data_root or args.input.parent).resolve()
        updated_doc, receipt = refresh_document_links(source_doc, base_dir)
        document.validate_document(updated_doc)
        out_path = write_new_json(args.output, updated_doc)
        return {"valid": True, "output": str(out_path), "receipt": receipt}
    if args.command == "audit":
        audit_mod = _import_audit_checklist()
        if args.results:
            cl_source = args.checklist or (args.build_dir / "validation" / "audit-checklist.json" if args.build_dir else None)
            if cl_source is None:
                raise ValueError("audit --results requires --checklist or --build-dir")
            return audit_mod.verify_audit_results(cl_source, args.results, build_dir=args.build_dir, pptx_path=args.pptx)
        if not args.build_dir:
            raise ValueError("audit requires --build-dir (or --checklist + --results)")
        checklist = audit_mod.build_audit_checklist(args.build_dir, pptx_path=args.pptx, preview_dir=args.preview_dir)
        if args.write_checklist:
            path = write_new_json(args.write_checklist, checklist)
            return {"valid": True, "checklist_path": str(path), "page_count": checklist["page_count"],
                    "a8_triggered_pages": checklist["a8_triggered_pages"]}
        return checklist
    if args.command == "audit-scaffold":
        audit_mod = _import_audit_checklist()
        cl_source = args.checklist or (args.build_dir / "validation" / "audit-checklist.json" if args.build_dir else None)
        if cl_source is None:
            raise ValueError("audit-scaffold requires --checklist or --build-dir")
        scaffold = audit_mod.build_audit_scaffold(
            cl_source,
            build_dir=args.build_dir,
            pptx_path=args.pptx,
            context=args.context,
        )
        if args.output:
            path = write_new_json(args.output, scaffold)
            return {
                "valid": True,
                "scaffold_path": str(path),
                "pages_covered": len(scaffold["pages_covered"]),
                "a8_triggered_pages": [p["page_id"] for p in (scaffold["objectives"].get("A8_cognitive_translation", {}).get("page_checks") or [])],
                "next_step": "Fill all TODO_REVIEW statuses, viewed_png_pages, and A8 critical_distortion booleans after genuine blind read + PNG review, then run `report_engine.py audit --checklist ... --results ...`.",
            }
        return scaffold
    if args.command == "dump-text":
        if args.build_dir is not None:
            audit_mod = _import_audit_checklist()
            dumped = audit_mod.extract_rendered_slide_texts(
                args.build_dir,
                include_master_layer=bool(getattr(args, "include_master_layer", False)),
            )
        elif args.pptx is not None and args.pptx.is_file():
            import xml.etree.ElementTree as _ET
            from zipfile import ZipFile as _ZF
            _ns = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
            pages_out = []
            with _ZF(args.pptx, "r") as _zf:
                slides = sorted(
                    [n for n in _zf.namelist() if n.startswith("ppt/slides/slide") and n.endswith(".xml")],
                    key=lambda s: int("".join(ch for ch in Path(s).stem if ch.isdigit()) or 0),
                )
                for idx, sn in enumerate(slides, 1):
                    root = _ET.fromstring(_zf.read(sn))
                    lines = ["".join(t.text or "" for t in p.findall(".//a:t", _ns)).strip() for p in root.findall(".//a:p", _ns)]
                    lines = [ln for ln in lines if ln]
                    pages_out.append({"page_index": idx, "page_id": f"slide-{idx:02d}", "line_count": len(lines), "lines": lines})
            dumped = {"source": str(args.pptx), "page_count": len(pages_out), "pages": pages_out}
        else:
            raise ValueError("dump-text requires --build-dir <dir> or --pptx <file.pptx>")
        if args.output:
            path = write_new_json(args.output, dumped)
            return {"valid": True, "output": str(path), "page_count": dumped["page_count"]}
        return dumped
    if args.command == "doctor":
        from presentation_doctor import run_doctor
        report = run_doctor(
            work_dir=args.work_dir,
            author_path=args.author,
            pptx_path=args.pptx,
            build_dir=args.build_dir,
            source_paths=args.sources or None,
            prev_author_path=getattr(args, "prev_author", None),
            for_audience=True,
            run_preflight=not bool(args.no_preflight),
            include_profile=bool(args.profile),
            route_min_radius=args.route_min_radius,
            route_text_clearance=args.route_text_clearance,
        )
        if args.output:
            path = write_new_json(args.output, report)
            report = dict(report, report_path=str(path))
        return report
    if args.command == "check-prose":
        use_shared_scripts()
        import prose_lint
        if not args.input.is_file():
            raise ValueError(f"prose input file not found: {args.input}")
        exclusions = list(args.exclude or [])
        preserved = list(args.preserve_term or [])
        lang = args.lang
        if args.brief and args.brief.is_file():
            bdoc = read_json(args.brief)
            brief_obj = bdoc.get("brief") if isinstance(bdoc.get("brief"), dict) else bdoc
            if isinstance(brief_obj, dict):
                for item in brief_obj.get("exclusions") or []:
                    if isinstance(item, str) and item.strip():
                        exclusions.append(item.strip())
                for item in brief_obj.get("preserved_terms") or []:
                    if isinstance(item, str) and item.strip():
                        preserved.append(item.strip())
                if lang == "auto" and isinstance(brief_obj.get("language"), str) and brief_obj["language"].strip():
                    lang = brief_obj["language"].strip().lower()[:2]
        src_texts = prose_lint._load_source_texts(args.sources) if args.sources else None
        report = prose_lint.lint_prose(
            args.input.read_text(encoding="utf-8-sig"),
            target_lang=lang,
            exclusions=exclusions,
            preserved_terms=preserved,
            source_texts=src_texts,
            personal_review=bool(args.personal_review),
        )
        if args.output:
            path = write_new_json(args.output, report)
            report = dict(report, report_path=str(path))
        return report

    import presentation_document as document
    if args.command == "build":
        return build_author(args.input, args, asset_root=args.assets or args.input.parent)
    if args.command == "deliver":
        build_ns = argparse.Namespace(
            input=args.input,
            output=args.output,
            pptx=args.pptx,
            assets=args.assets,
            template=getattr(args, "template", None) or DEFAULT_TEMPLATE,
            tokens=args.tokens,
            overwrite=True,
            safe_fallback=True,
            doctor=True,
            sources=list(args.sources or []),
            prev_author=getattr(args, "prev_author", None),
            render_pngs=False,
            for_audience=True,
            allow_text_wall=bool(getattr(args, "allow_text_wall", False)),
            geometry_policy=args.geometry_policy,
        )
        b_res = build_author(args.input, build_ns, asset_root=args.assets or args.input.parent)
        actual_pptx = Path(b_res.get("actual_pptx_path") or b_res.get("pptx") or args.pptx)
        pptx_sha = hashlib.sha256(actual_pptx.read_bytes()).hexdigest() if actual_pptx.is_file() else None
        out_dir = Path(args.output)
        cl_path = Path(args.checklist) if args.checklist else (out_dir / "validation" / "audit-checklist.json")
        embedded_images: list[dict] = []
        checklist_written = None
        try:
            use_shared_scripts()
            import audit_checklist as _ac
            eff_assets = (args.assets or args.input.parent).resolve()
            cl_obj = _ac.build_audit_checklist(
                out_dir,
                pptx_path=actual_pptx if actual_pptx.is_file() else None,
                asset_root=eff_assets,
            )
            cl_path.parent.mkdir(parents=True, exist_ok=True)
            cl_path.write_text(json.dumps(cl_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            checklist_written = str(cl_path)
            embedded_images = list(cl_obj.get("embedded_images") or [])
        except Exception as _exc:
            checklist_written = f"error: {_exc}"

        com_summary = None
        contact_out = None
        if bool(getattr(args, "com", False)) and actual_pptx.is_file():
            png_dir = Path(args.png_dir) if args.png_dir else (out_dir / "com_pngs")
            contact_out = Path(args.contact_sheet) if args.contact_sheet else (out_dir / "contact_sheet.png")
            ps_candidates = [
                Path(__file__).resolve().parents[3] / "tools" / "verify_powerpoint_com.ps1",
                Path(__file__).resolve().parents[2] / "tools" / "verify_powerpoint_com.ps1",
                Path.cwd() / "tools" / "verify_powerpoint_com.ps1",
            ]
            ps_script = next((p for p in ps_candidates if p.is_file()), None)
            if ps_script is None:
                com_summary = {"skipped": True, "reason": "verify_powerpoint_com.ps1 not found"}
            else:
                import subprocess as _sp
                com_json = out_dir / "validation" / "com_verify.json"
                cmd = [
                    "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps_script),
                    "-PptxPath", str(actual_pptx.resolve()),
                    "-OutputJson", str(com_json.resolve()),
                    "-ExportPngDir", str(png_dir.resolve()),
                    "-ContactSheetPath", str(contact_out.resolve()),
                ]
                proc = _sp.run(cmd, stdin=_sp.DEVNULL, capture_output=True, text=True, check=False)
                com_summary = {
                    "returncode": proc.returncode,
                    "stdout_tail": (proc.stdout or "").strip().splitlines()[-3:],
                    **({"stderr_tail": (proc.stderr or "").strip().splitlines()[-3:]} if proc.returncode != 0 else {}),
                    "png_dir": str(png_dir),
                    "contact_sheet_path": str(contact_out) if contact_out.is_file() else None,
                    "com_json": str(com_json) if com_json.is_file() else None,
                }
        doc_rep = b_res.get("doctor") if isinstance(b_res.get("doctor"), dict) else {}
        doc_blockers = list(doc_rep.get("blocking_findings") or doc_rep.get("blockers") or [])
        doc_block_cnt = int(doc_rep.get("blocking_count", len(doc_blockers)))
        doc_warn_cnt = int(doc_rep.get("warning_count", len(doc_rep.get("warning_findings") or doc_rep.get("warnings") or [])))
        cb_rep = b_res.get("copy_budget") if isinstance(b_res.get("copy_budget"), dict) else {}
        com_ok = True if com_summary is None else (com_summary.get("skipped") is True or com_summary.get("returncode") == 0)
        return {
            "valid": bool(b_res.get("check_status") == "pass" and doc_block_cnt == 0 and com_ok),
            "check_status": b_res.get("check_status"),
            "actual_pptx_path": str(actual_pptx),
            "pptx_sha256": pptx_sha,
            "build_dir": str(out_dir),
            "checklist_path": checklist_written,
            "doctor_status": doc_rep.get("status"),
            "doctor_blockers": doc_blockers,
            "doctor_warnings_count": doc_warn_cnt,
            "copy_budget_summary": {
                "copy_profile": cb_rep.get("copy_profile") or (b_res.get("copy_profile") if isinstance(b_res.get("copy_profile"), str) else None),
                "exceeds_user_200_pages": cb_rep.get("exceeds_user_200_pages") or [],
                "voice_flagged_pages": cb_rep.get("voice_flagged_pages") or [],
                "focus_flagged_pages": cb_rep.get("focus_flagged_pages") or [],
            },
            "embedded_images_count": len(embedded_images),
            "embedded_images": embedded_images,
            **({"com_verify": com_summary} if com_summary is not None else {}),
        }
    source = read_json(args.input)
    document.validate_document(source)
    if args.command == "validate":
        return {"valid": True, "project_id": source["project_id"], "revision": source["revision"],
                "pages": len(source["pages"])}
    if args.command == "facts":
        return {"facts": document.evaluate_facts(source)}
    if args.command == "patch":
        updated = document.apply_patch_to_document(
            source, read_json(args.patch),
            args.expected_revision, args.operation_id,
            unlock_paths=tuple(getattr(args, "unlock_path", ()) or ()),
        )
        output = write_new_json(args.output, updated)
        return {"output": str(output), "revision": updated["revision"],
                "sha256": hashlib.sha256(output.read_bytes()).hexdigest()}
    if args.command == "production-lock":
        from presentation_registration import lock_document
        locked = lock_document(source, template_root=args.template, tokens=args.tokens)
        output = write_new_json(args.output, locked)
        return {"output": str(output), "pages": len(locked["pages"]), "production": "registered"}
    if args.command == "control-init":
        import presentation_controller as controller
        state = controller.new_control_state(source, max_calls=args.max_calls,
                                             max_repairs=args.max_repairs, max_seconds=args.max_seconds,
                                             required_checks=args.required_check or None, validation_policy=args.validation_policy)
        output = write_new_json(args.output, state)
        return {"state": str(output), "sha256": hashlib.sha256(output.read_bytes()).hexdigest()}
    raise ValueError("unknown engine command")


def _collect_trace_versions():
    policy_path = Path(__file__).resolve().parent.parent / "assets" / "design-system" / "visual-policy.json"
    policy_ver = None
    if policy_path.is_file():
        raw = policy_path.read_bytes()
        try:
            _pdoc = json.loads(raw.decode("utf-8"))
            ver = _pdoc.get("policy_version") or _pdoc.get("version") or "unknown"
        except (ValueError, KeyError):
            ver = "unknown"
        policy_ver = f"{ver}@{hashlib.sha256(raw).hexdigest()[:12]}"
    asset_ver = None
    try:
        from presentation_ui_blocks import UI_BLOCKS
        names = sorted(UI_BLOCKS.keys())
        asset_ver = f"ui_blocks:{len(names)}@{hashlib.sha256(json.dumps(names).encode('utf-8')).hexdigest()[:12]}"
    except Exception:
        asset_ver = None
    return policy_ver, asset_ver


def _summarize_trace_outcome(command, result):
    if not isinstance(result, dict):
        return {"valid": None}
    summary = {"valid": result.get("valid", True)}
    if "gate_status" in result:
        summary["gate_status"] = result["gate_status"]
    if command == "route":
        prim = result.get("primary_recommendation")
        if isinstance(prim, dict):
            summary["top_candidate"] = prim.get("target")
            summary["top_score"] = prim.get("score")
            summary["top_gate_status"] = prim.get("gate_status")
            summary["top_warning_count"] = len(prim.get("policy_warnings") or [])
        sc = result.get("semantic_compiler") or {}
        if isinstance(sc, dict):
            summary["vsc_blocked_count"] = len(sc.get("blocked_candidates") or [])
            summary["vsc_not_assessable_count"] = len(sc.get("not_assessable_summary") or [])
            missing = []
            for item in sc.get("not_assessable_summary") or []:
                for mf in (item.get("missing_evidence_fields") or item.get("missing_fields") or []):
                    if mf not in missing:
                        missing.append(mf)
            summary["vsc_missing_fields"] = missing
    if "copy_budget" in result and isinstance(result["copy_budget"], dict):
        cb = result["copy_budget"]
        summary["over_limit_pages"] = list(cb.get("over_limit_pages") or [])
        summary["voice_flagged_pages"] = list(cb.get("voice_flagged_pages") or [])
        summary["archetype_flagged_pages"] = list(cb.get("archetype_flagged_pages") or [])
    return summary


def _write_execution_trace(trace_path, args, result):
    input_hashes = {}
    for field in ("input", "storyline", "pptx", "checklist", "results", "run"):
        val = getattr(args, field, None)
        if isinstance(val, Path) and val.is_file():
            input_hashes[field] = hashlib.sha256(val.read_bytes()).hexdigest()
    policy_ver, asset_ver = _collect_trace_versions()
    result_bytes = encoded(result)
    trace = {
        "schema": "htr.execution-trace.v1",
        "timestamp_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "command": args.command,
        "input_hashes": input_hashes,
        "policy_version": policy_ver,
        "asset_registry_version": asset_ver,
        "outcome_summary": _summarize_trace_outcome(args.command, result),
        "result_sha256": hashlib.sha256(result_bytes).hexdigest(),
    }
    write_new_json(trace_path, trace)


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    argv = sys.argv[1:] if argv is None else list(argv)
    engine = parser()
    engine.ops_errors = argv[:1] == ["ops"]
    try:
        args = engine.parse_args(argv)
        result = execute(args)
        if args.command == "ops":
            print(json.dumps(result, ensure_ascii=False, allow_nan=False))
            return 0 if result["status"] == "OK" else 1
        trace_out = getattr(args, "trace_out", None)
        if trace_out is not None:
            _write_execution_trace(trace_out, args, result)
        if args.command == "inspect-inputs" or (isinstance(result, dict) and result.get("compact") is True and args.command in {"schema", "measure"}):
            print(json.dumps(result, ensure_ascii=False, separators=(",", ":"), allow_nan=False))
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
        if isinstance(result, dict):
            if args.command in {"doctor", "check-prose"} and result.get("status") == "blocked":
                return 2
            if result.get("valid") is False:
                return 1
            if args.command == "audit" and result.get("gate_status") == "blocked":
                return 2
        return 0
    except OpsError as exc:
        print(json.dumps(presentation_ops.failure(exc), ensure_ascii=False, allow_nan=False))
        return 1
    except (ValueError, KeyError, TypeError, OSError) as exc:
        result = {"valid": False, "error": str(exc)}
        if isinstance(getattr(exc, "report", None), dict) and "pagination_request_version" in exc.report:
            result["pagination"] = {k: exc.report[k] for k in ("status", "budget", "search_complete", "constraints", "error") if k in exc.report}
        if isinstance(getattr(exc, "diagnostic", None), dict):
            result["diagnostic"] = exc.diagnostic
        print(json.dumps(result, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
