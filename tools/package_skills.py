#!/usr/bin/env python3
"""Build/check HTR, audit and the Git-distributed minimal BD projection.

Static dependency checks cover Markdown inline/reference-definition links outside
fenced code blocks. They do not prove arbitrary Python or host runtime behavior.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
from pathlib import Path, PurePath
import posixpath
import re
import shutil
import stat
import sys
import tempfile
from urllib.parse import unquote, urlsplit


SKILLS = ("how-to-report", "report-audit")
BD_SKILL = "business-discovery"
PACKAGE_VERSION = "0.20.9"
CONTRACT_VERSION = "0.1"
MANIFEST = "bundle-manifest.json"
GENERATOR = "tools/package_skills.py"
CORE_REFERENCES = (
    "references/graph-model.md",
    "references/workspace-contract.md",
    "references/host-capabilities.md",
)
# Only the read-only copy review used by standalone audit generation. Keep
# these canonical HTR sources in the usual dependency scan and manifest.
AUDIT_COPY_SOURCES = (
    "scripts/presentation_copy_budget.py",
    "scripts/presentation_audience_svg.py",
    "scripts/presentation_semantic_compiler.py",
    "scripts/presentation_document.py",
)
# Read-only visual asset rationale & anti-pattern catalog projected to report-audit
# so the independent auditor can verify chart/block when_not_to_use without shipping ppt-engine.
AUDIT_READONLY_EXPERIENCE_PREFIX = "assets/design-system/experience/"
AUDIT_READONLY_OPTIONAL_FILES = (
    "assets/design-system/visual-asset-registry.json",
    "scripts/presentation_experience.py",
)
PROJECT = Path(__file__).resolve().parents[1]


class PackageError(Exception):
    """A source or generated package violates the bounded package contract."""


class DirectoryRecoveryError(PackageError):
    """An in-place rollback failed; its staging backups must be retained."""


def checked_stat(path: Path) -> os.stat_result:
    value = path.lstat()
    if stat.S_ISLNK(value.st_mode) or getattr(value, "st_file_attributes", 0) & 0x400:
        raise PackageError(f"{path}: symlinks/junctions/reparse points are unsupported")
    return value


def require_directory(path: Path) -> None:
    if not stat.S_ISDIR(checked_stat(path).st_mode):
        raise PackageError(f"{path}: expected a directory")


def tree(path: Path) -> tuple[dict[str, bytes], set[str]]:
    """Read a tree without following links, preserving exact relative spelling."""
    require_directory(path)
    files: dict[str, bytes] = {}
    directories: set[str] = set()
    spellings: dict[str, str] = {}

    def visit(directory: Path) -> None:
        for child in sorted(directory.iterdir(), key=lambda item: item.name):
            relative = child.relative_to(path).as_posix()
            folded = relative.casefold()
            previous = spellings.get(folded)
            if previous is not None and previous != relative:
                raise PackageError(f"{path}: case collision: {previous} / {relative}")
            spellings[folded] = relative
            mode = checked_stat(child).st_mode
            if stat.S_ISDIR(mode):
                directories.add(relative)
                visit(child)
            elif stat.S_ISREG(mode):
                files[relative] = child.read_bytes()
            else:
                raise PackageError(f"{child}: only regular files/directories are supported")

    visit(path)
    return files, directories


def merge_payloads(
    skill: str,
    own: tuple[dict[str, bytes], set[str]],
    shared: tuple[dict[str, bytes], set[str]],
) -> dict[str, bytes]:
    files, directories = own
    common, common_directories = shared
    paths = {key.casefold(): (key, "file") for key in files}
    paths.update({key.casefold(): (key, "directory") for key in directories})
    for key, kind in [(key, "file") for key in common] + [
        (key, "directory") for key in common_directories
    ]:
        existing = paths.get(key.casefold())
        if existing and existing != (key, "directory"):
            raise PackageError(f"{skill}/{key}: shared/source collision with {existing[0]}")
        if existing and kind != "directory":
            raise PackageError(f"{skill}/{key}: shared/source file-directory collision")
    result = {**files, **common}
    if any(key.casefold() == MANIFEST.casefold() for key in result):
        raise PackageError(f"{skill}/{MANIFEST}: reserved generated filename")
    return result


def source_tree(path: Path) -> tuple[dict[str, bytes], set[str]]:
    files, directories = tree(path)
    # Tests may import the canonical validator. Interpreter caches are not
    # maintained resources and must never become version-specific payloads.
    return (
        {name: data for name, data in files.items()
         if "__pycache__" not in name.split("/") and not name.endswith((".pyc", ".pyo"))},
        {name for name in directories if "__pycache__" not in name.split("/")},
    )


def markdown_links(text: str) -> list[str]:
    """Bounded Markdown scanner: inline links and reference definitions."""
    lines: list[str] = []
    fence: tuple[str, int] | None = None
    for line in text.splitlines():
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if marker:
            value = marker.group(1)
            if fence is None:
                fence = value[0], len(value)
            elif value[0] == fence[0] and len(value) >= fence[1]:
                fence = None
            continue
        if fence is None:
            lines.append(re.sub(r"(`+).*?\1", "", line))
    prose = "\n".join(lines)
    target = r'(?:<([^>\n]+)>|([^\s()]+(?:\([^()\s]*\)[^\s()]*)?))'
    inline = re.findall(r'!?\[[^\]\n]*\]\(\s*' + target + r'(?:\s+["\'][^\n]*?["\'])?\s*\)', prose)
    definitions = re.findall(r'^\s{0,3}\[[^\]\n]+\]:\s*' + target, prose, re.MULTILINE)
    return [left or right for left, right in inline + definitions]


def local_target(skill: str, document: str, target: str) -> str | None:
    decoded = unquote(target)
    if decoded.startswith("#"):
        return None
    if "\\" in decoded or decoded.startswith(("/", "~")):
        raise PackageError(f"{skill}/{document}: unsupported absolute/local dependency {target}")
    url = urlsplit(decoded)
    if url.scheme in ("http", "https", "mailto"):
        return None
    if url.scheme or url.netloc:
        raise PackageError(f"{skill}/{document}: unsupported local dependency {target}")
    if not url.path:
        return None
    normalized = posixpath.normpath(posixpath.join(posixpath.dirname(document), url.path))
    if normalized == ".." or normalized.startswith("../"):
        raise PackageError(f"{skill}/{document}: reference escapes package: {target}")
    return normalized


def validate_payload(skill: str, payload: dict[str, bytes]) -> None:
    if "SKILL.md" not in payload:
        raise PackageError(f"{skill}/SKILL.md: missing entrypoint")
    entry = payload["SKILL.md"].decode("utf-8-sig")
    frontmatter = re.match(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|$)", entry, re.DOTALL)
    if not frontmatter:
        raise PackageError(f"{skill}/SKILL.md: missing YAML frontmatter")
    # Validate the required simple metadata; the host's Skill validator handles
    # the complete YAML grammar and additional host-specific metadata.
    name = re.search(r"^name:[ \t]*([^\n]+)$", frontmatter.group(1), re.MULTILINE)
    description = re.search(r"^description:[ \t]*(\S.*)$", frontmatter.group(1), re.MULTILINE)
    if not name or name.group(1).strip().strip("\"'") != skill:
        raise PackageError(f"{skill}/SKILL.md: name must equal {skill}")
    if not description or description.group(1).strip() in ('""', "''", "null", "~"):
        raise PackageError(f"{skill}/SKILL.md: nonempty description required")
    if description.group(1).strip() in ("|", ">", "|-", ">-"):
        tail = frontmatter.group(1)[description.end():]
        if not re.match(r"\n[ \t]+\S", tail):
            raise PackageError(f"{skill}/SKILL.md: empty block description")
    direct: set[str] = set()
    for document, content in payload.items():
        if not document.lower().endswith(".md"):
            continue
        for link in markdown_links(content.decode("utf-8-sig")):
            target = local_target(skill, document, link)
            if target is None:
                continue
            if target not in payload:
                raise PackageError(f"{skill}/{document}: missing declared resource {target}")
            if document == "SKILL.md":
                direct.add(target)
    for reference in (() if skill == "business-discovery" else CORE_REFERENCES):
        if reference not in direct:
            raise PackageError(f"{skill}/SKILL.md: missing direct core reference {reference}")
    if "scripts/validate_run.py" not in payload:
        raise PackageError(f"{skill}/scripts/validate_run.py: missing shared validator")


def expected_packages(project: Path) -> dict[str, dict[str, bytes]]:
    source = project / "skill-src"
    require_directory(source)
    common = source_tree(source / "shared")
    sources = {skill: source_tree(source / skill) for skill in SKILLS}
    packages: dict[str, dict[str, bytes]] = {}
    for skill, own in sources.items():
        selected = select_shared(project, skill, own[0], common, htr=sources["how-to-report"][0])
        payload = merge_payloads(skill, own, selected)
        validate_payload(skill, payload)
        manifest = {
            "generated_by": GENERATOR,
            "skill_name": skill,
            "package_version": PACKAGE_VERSION,
            "supported_contract_version": CONTRACT_VERSION,
            "files": {path: hashlib.sha256(data).hexdigest() for path, data in sorted(payload.items())},
        }
        payload[MANIFEST] = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8")
        packages[skill] = payload
    return packages


def select_shared(project, skill, own, common, *, htr=None):
    """Materialize declared roots plus Markdown/Python dependencies, not all shared."""
    profile_path = project / "tools/package_profiles.json"
    if not profile_path.exists():
        return common  # Legacy fixture/source trees have the historical full profile.
    require_directory(profile_path.parent)
    checked_stat(profile_path)
    profiles = json.loads(profile_path.read_text(encoding="utf-8"))
    if not isinstance(profiles, dict) or not isinstance(profiles.get(skill), dict):
        raise PackageError(f"{skill}: missing package resource profile")
    profile = profiles[skill]
    for field in ("shared_prefixes", "shared_files"):
        values = profile.get(field, [])
        if not isinstance(values, list) or any(not isinstance(value, str) or not value
                or value.startswith("/") or ".." in value.split("/") or "\\" in value
                or ":" in value for value in values):
            raise PackageError(f"{skill}: invalid {field} in package resource profile")
    files, _ = common
    if skill == "report-audit" and "scripts/audit_checklist.py" in files:
        helpers = {}
        helper_dirs = {"scripts"}
        for name in AUDIT_COPY_SOURCES:
            if htr is None or name not in htr:
                raise PackageError(f"{skill}: missing copy review dependency how-to-report/{name}")
            helpers[name] = htr[name]
        if htr is not None:
            for name, data in htr.items():
                if name.startswith(AUDIT_READONLY_EXPERIENCE_PREFIX) or name in AUDIT_READONLY_OPTIONAL_FILES:
                    helpers[name] = data
                    for depth in range(1, len(name.split("/"))):
                        helper_dirs.add("/".join(name.split("/")[:depth]))
        files = merge_payloads(skill, common, (helpers, helper_dirs))
    selected = set()
    if skill == "report-audit" and "scripts/audit_checklist.py" in files:
        for name in files:
            if name.startswith(AUDIT_READONLY_EXPERIENCE_PREFIX) or name in AUDIT_READONLY_OPTIONAL_FILES:
                selected.add(name)
    queue = list(own)
    available = {**files, **own}
    for prefix in profile.get("shared_prefixes", []):
        matches = [name for name in files if name.startswith(prefix)]
        if not matches:
            raise PackageError(f"{skill}: shared profile prefix has no resources: {prefix}")
        selected.update(matches)
        queue.extend(matches)
    for name in profile.get("shared_files", []):
        if name not in files:
            raise PackageError(f"{skill}: shared profile resource missing: {name}")
        selected.add(name)
        queue.append(name)
    scanned = set()
    while queue:
        name = queue.pop()
        if name in scanned:
            continue
        scanned.add(name)
        body = available[name]
        dependencies = []
        if name.endswith(".md"):
            dependencies.extend(local_target(skill, name, link)
                                for link in markdown_links(body.decode("utf-8-sig")))
        elif name.endswith(".py"):
            try:
                syntax = ast.parse(body.decode("utf-8-sig"))
            except SyntaxError as error:
                raise PackageError(f"{skill}/{name}: invalid Python") from error
            for node in ast.walk(syntax):
                modules = []
                if isinstance(node, ast.Import):
                    modules = [value.name.split(".")[0] for value in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    modules = [node.module.split(".")[0]]
                for module in modules:
                    target = f"scripts/{module}.py"
                    if target in files:
                        dependencies.append(target)
                # Explicit dynamic module filenames also belong to the closure.
                if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.endswith(".py"):
                    target = "scripts/" + PurePath(node.value).name
                    if target in files:
                        dependencies.append(target)
        for dependency in dependencies:
            if dependency is None:
                continue
            if dependency not in available:
                raise PackageError(f"{skill}/{name}: missing declared resource {dependency}")
            if dependency in files:
                selected.add(dependency)
            queue.append(dependency)
    chosen = {name: files[name] for name in selected}
    directories = {"/".join(name.split("/")[:i]) for name in chosen
                   for i in range(1, len(name.split("/")))}
    return chosen, directories


def expected_bd(project):
    source = project / "skill-src/shared"
    common = source_tree(source)
    entry = project / "tools/package-entries/business-discovery.md"
    checked_stat(entry)
    own = {"SKILL.md": entry.read_bytes()}
    payload = merge_payloads("business-discovery", (own, set()),
                             select_shared(project, "business-discovery", own, common))
    validate_payload("business-discovery", payload)
    manifest = {"generated_by": GENERATOR, "skill_name": "business-discovery",
                "package_version": PACKAGE_VERSION, "supported_contract_version": CONTRACT_VERSION,
                "files": {name: hashlib.sha256(data).hexdigest() for name, data in sorted(payload.items())}}
    payload[MANIFEST] = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8")
    return payload


def expected_release(project: Path) -> dict[str, dict[str, bytes]]:
    """Validate all release inputs before mutating any generated destination."""
    return {**expected_packages(project), BD_SKILL: expected_bd(project)}


def managed_targets(project: Path, packages) -> dict[str, Path]:
    """Fixed output routes; callers cannot turn package keys into arbitrary paths."""
    if set(packages) not in (set(SKILLS), {*SKILLS, BD_SKILL}):
        raise PackageError("release must contain HTR/audit and optionally the minimal BD projection")
    targets = {skill: project / "skills" / skill for skill in SKILLS}
    if BD_SKILL in packages:
        targets[BD_SKILL] = project / BD_SKILL
    return targets


def bounded(path: Path, root: Path) -> None:
    """Check lexical and resolved containment and each existing path component."""
    require_directory(root)
    try:
        parts = path.relative_to(root).parts
        resolved = path.resolve().relative_to(root.resolve())
    except ValueError as error:
        raise PackageError(f"{path}: target is outside {root}") from error
    if not parts or not resolved.parts or ".." in parts:
        raise PackageError(f"{path}: refusing operation on output root or parent traversal")
    current = root
    for part in parts:
        current = current / part
        if os.path.lexists(current):
            checked_stat(current)


def existing_package(path: Path, root: Path, skill_name: str | None = None) -> bool:
    bounded(path, root)
    if not os.path.lexists(path):
        return False
    files, _ = tree(path)
    try:
        manifest = json.loads(files[MANIFEST])
        recognized = (
            isinstance(manifest, dict)
            and manifest.get("generated_by") == GENERATOR
            and manifest.get("skill_name") == (skill_name or path.name)
            and isinstance(manifest.get("files"), dict)
            and isinstance(manifest.get("package_version"), str)
            and isinstance(manifest.get("supported_contract_version"), str)
        )
    except (KeyError, ValueError, TypeError):
        recognized = False
    if not recognized:
        raise PackageError(f"{path}: refusing to replace an unrecognized generated directory")
    return True


def remove_tree(path: Path, root: Path) -> None:
    bounded(path, root)
    tree(path)  # Reject links/reparse points before recursive deletion.
    shutil.rmtree(path)


def replace_contents(
    path: Path, root: Path, snapshot: tuple[dict[str, bytes], set[str]]
) -> None:
    """Replace a checked tree's contents without removing its outer directory.

    Only internal, already validated snapshots are accepted by callers. This is
    a byte/directory transaction, not an ACL or concurrent-reader guarantee.
    """
    bounded(path, root)
    current_files, current_directories = tree(path)
    # Inspect the entire tree before removing anything, then recheck each path.
    for relative in current_files:
        target = path / relative
        bounded(target, root)
        target.unlink()
    for relative in sorted(current_directories, key=lambda name: (-name.count("/"), name)):
        target = path / relative
        bounded(target, root)
        require_directory(target)
        target.rmdir()
    files, directories = snapshot
    for relative in sorted(directories, key=lambda name: (name.count("/"), name)):
        target = path / relative
        bounded(target, root)
        target.mkdir()
    for relative, content in sorted(files.items()):
        target = path / relative
        bounded(target, root)
        target.write_bytes(content)
    if tree(path) != snapshot:
        raise PackageError(f"{path}: installed contents differ from the validated snapshot")


def build_preserving_directories(
    output: Path, staging: Path, present: dict[str, bool], *, targets: dict[str, Path] | None = None
) -> None:
    """Install staged payloads while retaining the managed outer directories.

    Back up all old trees before any destination mutation. Existing managed
    roots are never removed. A failed restore retains all on-disk backups.
    """
    targets = targets or {skill: output / skill for skill in SKILLS}
    root = output.parent  # Includes the separately located Git BD projection.
    previous: dict[str, tuple[dict[str, bytes], set[str]]] = {}
    replacements = {}
    for skill in targets:
        target = targets[skill]
        if existing_package(target, root) != present[skill]:
            raise PackageError(f"{target}: destination changed before directory-preserving build")
        staged = staging / skill
        bounded(staged, root)
        replacements[skill] = tree(staged)
        if present[skill]:
            previous[skill] = tree(target)
    for skill, snapshot in previous.items():
        backup = staging / (skill + ".previous")
        bounded(backup, root)
        backup.mkdir()
        replace_contents(backup, root, snapshot)
    # Backup copying must finish before touching any destination. Detect a
    # changed tree here; this is not a promise of safety against concurrent edits.
    for skill in targets:
        target = targets[skill]
        if existing_package(target, root) != present[skill] or (
            present[skill] and tree(target) != previous[skill]
        ):
            raise PackageError(f"{target}: destination changed while preparing backups")
    changed: list[str] = []
    try:
        for skill in targets:
            target = targets[skill]
            bounded(target, root)
            changed.append(skill)  # Include a partially written destination.
            if not present[skill]:
                target.mkdir()
            replace_contents(target, root, replacements[skill])
    except (OSError, PackageError) as original_error:
        recovery_errors: list[str] = []
        for skill in reversed(changed):
            target = targets[skill]
            try:
                if present[skill]:
                    backup = staging / (skill + ".previous")
                    bounded(backup, root)
                    restore = tree(backup)
                    if restore != previous[skill]:
                        raise PackageError(f"{backup}: recovery snapshot changed")
                    replace_contents(target, root, restore)
                elif os.path.lexists(target):
                    replace_contents(target, root, ({}, set()))
                    bounded(target, root)
                    target.rmdir()  # Only a newly created, now empty root.
            except (OSError, PackageError) as recovery_error:
                recovery_errors.append(f"{skill}: {recovery_error}")
        if recovery_errors:
            raise DirectoryRecoveryError(
                f"Directory-preserving build failed ({original_error}); "
                f"rollback failed: {'; '.join(recovery_errors)}; recovery backups retained at {staging}"
            ) from original_error
        raise


def build(
    project: Path, packages: dict[str, dict[str, bytes]], *, preserve_directories: bool = False
) -> None:
    targets = managed_targets(project, packages)
    output = project / "skills"
    if not os.path.lexists(output):
        output.mkdir()
    require_directory(output)
    for skill in targets:
        existing_package(targets[skill], project)
    staging = Path(tempfile.mkdtemp(prefix=".package-build-", dir=output))
    installed: list[str] = []
    backups: list[str] = []
    cleanup_staging = True
    try:
        for skill, payload in packages.items():
            destination = staging / skill
            destination.mkdir()
            for relative, content in payload.items():
                target = destination / relative
                bounded(target, project)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
        # Validate all destinations again before replacing any package.
        present = {skill: existing_package(targets[skill], project) for skill in targets}
        cleanup_staging = False
        if preserve_directories:
            try:
                build_preserving_directories(output, staging, present, targets=targets)
            except DirectoryRecoveryError:
                raise
            except (OSError, PackageError):
                cleanup_staging = True
                raise
            cleanup_staging = True
            return
        try:
            for skill in targets:
                target = targets[skill]
                backup = staging / (skill + ".previous")
                bounded(target, project)
                bounded(backup, project)
                if present[skill]:
                    try:
                        target.rename(backup)
                    except OSError as error:
                        # winerror is Windows-specific; an ordinary EACCES, a
                        # later rename, or a failed stage install must not enter
                        # this fallback. No old package has moved at this point.
                        if (
                            skill != SKILLS[0]
                            or installed
                            or backups
                            or getattr(error, "winerror", None) not in (5, 32)
                        ):
                            raise
                        print("Package build: Windows directory rename unavailable; preserving managed roots.", file=sys.stderr)
                        try:
                            build_preserving_directories(output, staging, present, targets=targets)
                        except DirectoryRecoveryError:
                            raise  # Keep staging even if a destination exists.
                        except (OSError, PackageError):
                            cleanup_staging = True  # No mutation, or rollback succeeded.
                            raise
                        cleanup_staging = True
                        return
                    backups.append(skill)
                (staging / skill).rename(target)
                installed.append(skill)
        except OSError:
            for skill in reversed(installed):
                remove_tree(targets[skill], project)
            for skill in reversed(backups):
                bounded(targets[skill], project)
                (staging / (skill + ".previous")).rename(targets[skill])
            cleanup_staging = True
            raise
        else:
            cleanup_staging = True
    finally:
        # A failed rollback can leave a new package at the destination. Its
        # existence does not mean the previous package was restored.
        if cleanup_staging:
            remove_tree(staging, output)


def verify_ssot_consistency(project: Path) -> None:
    """Enforce Single-Source-of-Truth parity across live code, registry, SKILL.md, docs, LICENSE & deferred registry."""
    scripts_dir = project / "skill-src" / "how-to-report" / "scripts"
    shared_dir = project / "skill-src" / "shared" / "scripts"
    reg_path = project / "skill-src" / "how-to-report" / "assets" / "design-system" / "visual-asset-registry.json"
    if not (project / "tools" / "package_profiles.json").is_file() or not (project / "README.md").is_file():
        return  # Minimal synthetic test fixture without full repository layout.
    if not reg_path.is_file():
        raise PackageError(f"SSOT registry missing: {reg_path}")
    reg = json.loads(reg_path.read_text(encoding="utf-8"))
    counts = reg.get("counts") or {}

    saved_path = list(sys.path)
    try:
        for p in (str(scripts_dir), str(shared_dir)):
            if p not in sys.path:
                sys.path.insert(0, p)
        import presentation_chart_assets as pca
        import presentation_copy_budget as pcb
        import presentation_executive_templates as pet
        import presentation_template_designs as ptd
        import presentation_ui_blocks as pub
        import presentation_ui_styles as pus

        live_blocks = len(pub.UI_BLOCKS)
        live_diagrams = len(pub.DIAGRAM_BLOCKS)
        live_proto_tpls = len(ptd.template_design_catalog())
        live_exec_tpls = len(pet.EXECUTIVE_PAGE_TEMPLATES)
        live_tpls = live_proto_tpls + live_exec_tpls
        live_charts = len(pca.chart_assets())
        style_cat = pus.style_variants_catalog()
        live_skins = (
            style_cat["table_styles_count"] + style_cat["card_styles_count"]
            + style_cat["flow_styles_count"] + style_cat["chart_styles_count"]
        )
        live_total = live_blocks + live_tpls + live_charts

        if counts.get("ui_block") != live_blocks:
            raise PackageError(f"SSOT drift: registry ui_block={counts.get('ui_block')} != live UI_BLOCKS={live_blocks}")
        if counts.get("page_template") != live_tpls:
            raise PackageError(f"SSOT drift: registry page_template={counts.get('page_template')} != live templates={live_tpls}")
        if counts.get("ft_chart") != live_charts:
            raise PackageError(f"SSOT drift: registry ft_chart={counts.get('ft_chart')} != live charts={live_charts}")
        if len(reg.get("assets") or []) != live_total:
            raise PackageError(f"SSOT drift: len(registry.assets)={len(reg.get('assets') or [])} != live total={live_total}")
        missing_cb = set(pub.DIAGRAM_BLOCKS) - set(pcb.VISUAL_TOPOLOGY_BLOCKS)
        if missing_cb:
            raise PackageError(f"SSOT drift: DIAGRAM_BLOCKS missing in presentation_copy_budget.VISUAL_TOPOLOGY_BLOCKS: {sorted(missing_cb)}")
    finally:
        sys.path[:] = saved_path

    # Check agent-facing contract docs and governance registry for exact SSOT counts and zero stale regressions.
    doc_checks = (
        (project / "skill-src" / "how-to-report" / "SKILL.md", [f"{live_blocks} 积木", f"{live_diagrams} 弹性拓扑", f"{live_tpls} 模板", f"{live_skins} 皮肤"]),
        (project / "README.md", [f"{live_blocks} UI blocks", f"{live_tpls} page templates", f"{live_skins} visual skins", f"{live_charts} FT charts", "LICENSE"]),
        (project / "README_ZH.md", [f"{live_blocks} 个活跃积木", f"{live_tpls} 套整页骨架模板", f"{live_skins} 套正交视觉皮肤", "LICENSE"]),
        (project / "skill-src" / "how-to-report" / "references" / "ppt-handoff.md", [f"{live_blocks} 积木", f"{live_diagrams} 弹性拓扑", f"{live_tpls} 整页模板"]),
        (project / "skill-src" / "how-to-report" / "references" / "ppt-storybook.md", [f"{live_blocks} 个活跃中层积木", f"{live_diagrams} 种弹性拓扑", f"{live_tpls} 套整页骨架模板"]),
    )
    stale_tokens = ("45 积木", "53 积木", "63 积木", "67 积木", "45 个活跃积木", "45 个活跃中层积木")
    for doc_path, required_snippets in doc_checks:
        if not doc_path.is_file():
            raise PackageError(f"SSOT doc missing: {doc_path}")
        txt = doc_path.read_text(encoding="utf-8")
        for snippet in required_snippets:
            if snippet not in txt:
                raise PackageError(f"SSOT doc drift in {doc_path.relative_to(project)}: missing expected count {snippet!r}")
        for stale in stale_tokens:
            if stale in txt:
                raise PackageError(f"SSOT doc drift in {doc_path.relative_to(project)}: stale count {stale!r} still present")

    root_lic = project / "LICENSE"
    shared_lic = project / "skill-src" / "shared" / "LICENSE"
    if not root_lic.is_file() or not shared_lic.is_file():
        raise PackageError("SSOT license drift: both project/LICENSE and skill-src/shared/LICENSE must exist")
    if root_lic.read_bytes() != shared_lic.read_bytes():
        raise PackageError("SSOT license drift: project/LICENSE differs from skill-src/shared/LICENSE")

    deferred = project / "evaluation" / "deferred-work-registry.yaml"
    if deferred.is_file():
        dtxt = deferred.read_text(encoding="utf-8")
        if 'base_version: "v0.36.0"' in dtxt or "53 积木" in dtxt:
            raise PackageError("SSOT drift in evaluation/deferred-work-registry.yaml: still references stale v0.36.0 / 53 积木 baseline")


def check(project: Path, packages: dict[str, dict[str, bytes]]) -> None:
    verify_ssot_consistency(project)
    targets = managed_targets(project, packages)
    output = project / "skills"
    require_directory(output)
    for skill, expected in packages.items():
        bounded(targets[skill], project)
        actual, directories = tree(targets[skill])
        expected_directories = {
            "/".join(path.split("/")[:index])
            for path in expected
            for index in range(1, len(path.split("/")))
        }
        missing = sorted(expected.keys() - actual.keys())
        extra = sorted(actual.keys() - expected.keys())
        changed = sorted(path for path in expected.keys() & actual.keys() if expected[path] != actual[path])
        differences = [
            *(f"missing {path}" for path in missing),
            *(f"unexpected {path}" for path in extra),
            *(f"unexpected directory {path}" for path in sorted(directories - expected_directories)),
            *(f"changed {path}" for path in changed),
        ]
        if differences:
            raise PackageError(f"{skill}: " + "; ".join(differences))


def payload_snapshot(payload):
    directories = {"/".join(name.split("/")[:i]) for name in payload
                   for i in range(1, len(name.split("/")))}
    return payload, directories


def standalone_bd(destination, payload, *, check_only=False):
    destination = Path(destination).absolute()
    if ".." in destination.parts or str(destination).startswith("\\\\"):
        raise PackageError("BD output must be an explicit local path without parent traversal")
    root = destination.parent
    for component in (root, *root.parents):
        require_directory(component)
    present = existing_package(destination, root, "business-discovery")
    expected = payload_snapshot(payload)
    if check_only:
        if not present or tree(destination) != expected:
            raise PackageError(f"{destination}: standalone BD differs from its canonical projection")
        return
    previous = tree(destination) if present else None
    staging = Path(tempfile.mkdtemp(prefix=".bd-export-", dir=root))
    cleanup = True
    try:
        staged = staging / "candidate"
        staged.mkdir()
        replace_contents(staged, root, expected)
        if previous is not None:
            backup = staging / "previous"
            backup.mkdir()
            replace_contents(backup, root, previous)
        if existing_package(destination, root, "business-discovery") != present or (
                present and tree(destination) != previous):
            raise PackageError("BD output changed while preparing replacement")
        try:
            if not present:
                destination.mkdir()
            replace_contents(destination, root, tree(staged))
        except (OSError, PackageError) as original:
            try:
                if previous is not None:
                    replace_contents(destination, root, tree(staging / "previous"))
                else:
                    replace_contents(destination, root, ({}, set()))
                    destination.rmdir()
            except (OSError, PackageError) as recovery:
                cleanup = False
                raise DirectoryRecoveryError(f"BD export failed ({original}); recovery failed ({recovery}); "
                                             f"backup retained at {staging}") from original
            raise
    finally:
        if cleanup:
            remove_tree(staging, root)


def retire_legacy_bd(project):
    """Explicit migration, refusing edited/unrecognized content or active current packages."""
    root = project / "skills"
    target = root / "business-discovery"
    if not existing_package(target, root):
        return
    files, directories = tree(target)
    manifest = json.loads(files[MANIFEST])
    if manifest["package_version"] != "0.13.0":
        raise PackageError("only the known 0.13.0 legacy BD projection can be retired")
    hashes = manifest["files"]
    if set(files) != set(hashes) | {MANIFEST} or any(
            hashlib.sha256(files[name]).hexdigest() != value for name, value in hashes.items()):
        raise PackageError("legacy BD contains changed/unregistered files; preserve it for review")
    _, expected_dirs = payload_snapshot(files)
    if directories != expected_dirs:
        raise PackageError("legacy BD contains unregistered directories")
    # The replacement must already exist and match the current canonical export.
    standalone_bd(project.parent / "business discovery skill", expected_bd(project), check_only=True)
    remove_tree(target, root)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build_command = commands.add_parser("build", help="Build validated self-contained packages")
    build_command.add_argument(
        "--preserve-directories", action="store_true",
        help="Use the existing rollback-capable content transaction without renaming managed roots",
    )
    commands.add_parser("check", help="Compare generated packages with validated source payloads")
    for name in ("export-bd", "check-bd"):
        command = commands.add_parser(name, help="Build/check the independently installable BD projection")
        command.add_argument("--output", type=Path, default=PROJECT.parent / "business discovery skill")
    commands.add_parser("retire-legacy-bd", help="Remove only the unchanged recognized former third package")
    arguments = parser.parse_args()
    try:
        if arguments.command in ("export-bd", "check-bd"):
            payload = expected_bd(PROJECT)
            standalone_bd(arguments.output, payload, check_only=arguments.command == "check-bd")
        elif arguments.command == "retire-legacy-bd":
            retire_legacy_bd(PROJECT)
        else:
            packages = expected_release(PROJECT)
            if arguments.command == "build":
                build(PROJECT, packages, preserve_directories=arguments.preserve_directories)
            else:
                check(PROJECT, packages)
    except (PackageError, OSError, UnicodeError, ValueError) as error:
        print(f"Package {arguments.command} failed: {error}", file=sys.stderr)
        return 1
    label = ("business-discovery standalone projection" if arguments.command in ("export-bd", "check-bd")
             else "unchanged legacy business-discovery projection retired" if arguments.command == "retire-legacy-bd"
             else ", ".join((*SKILLS, BD_SKILL)))
    print(f"Package {arguments.command} passed: {label} ({PACKAGE_VERSION}; contract {CONTRACT_VERSION})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
