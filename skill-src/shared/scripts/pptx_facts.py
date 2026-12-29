"""Read-only, version-bound observations from public slide parts in show order."""
from __future__ import annotations

import hashlib
import json
from io import BytesIO
from pathlib import Path
import posixpath
import re
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from pptx_connections import expected_from_objects, inspect_connections
from pptx_copy_rules import (
    EN_LIMIT_WORDS, RECOMMENDED_MAX, classify_copy, count, count_words,
    detect_language_profile, is_backup_page, resolve_copy_profile, source_exclusion,
    source_footer_ids, split_narrative_and_chrome, verbatim_reason,
)
from pptx_visibility import A, P, Paragraph, drawing_layers, opaque_theme_slots

R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
_MAIN = "ppt/presentation.xml"
_RELS = "ppt/_rels/presentation.xml.rels"
_SLIDE_RE = re.compile(r"ppt/slides/slide(\d+)\.xml")
_INPUT = "inputs/presentation.project.json"
_FORM_SCOPE = "form-only-body.v1"
PPTX_ERRORS = (BadZipFile, ET.ParseError, ValueError, OSError, LookupError, RuntimeError)


def invalid_author_binding(status: str) -> bool:
    """Legacy or standalone exports have no declarations. Stale evidence is different."""
    return status not in {"bound", "no_binding", "no_copy_context"}


def _order(zf: ZipFile, *, allow_legacy=False) -> tuple[list[tuple[str, str]], str, list[str]]:
    names = set(zf.namelist())
    if len(names) != len(zf.namelist()):
        raise ValueError("Duplicate PPTX part name")
    slides = {name for name in names if _SLIDE_RE.fullmatch(name)}
    if allow_legacy and slides and not names.intersection({_MAIN, _RELS}):
        # Only the old low-level XML counter accepts manifest-free fixtures.
        ordered = sorted(slides, key=lambda n: int(n[16:-4]))
        return [("", n) for n in ordered], "unverified_legacy_xml", []
    if not {_MAIN, _RELS} <= names:
        raise ValueError("Missing presentation.xml or presentation.xml.rels")
    pres = ET.fromstring(zf.read(_MAIN))
    refs = ET.fromstring(zf.read(_RELS))
    if (pres.tag != P + "presentation" or refs.tag != _REL + "Relationships"
            or len(pres.findall(P + "sldIdLst")) != 1):
        raise ValueError("Missing or ambiguous public slide list")
    rels = {}
    for rel in refs.findall(_REL + "Relationship"):
        key = rel.get("Id")
        if not key or key in rels:
            raise ValueError("Duplicate/absent presentation relationship ID")
        rels[key] = rel
    rows = []
    ids, parts = set(), set()
    for entry in pres.findall(f"{P}sldIdLst/{P}sldId"):
        sid = entry.get("id", "")
        rel = rels.get(entry.get(R + "id"))
        if (not sid.isdecimal() or int(sid) in ids or rel is None
                or rel.get("TargetMode", "Internal") != "Internal"
                or rel.get("Type") != R[1:-1] + "/slide"):
            raise ValueError(f"Duplicate/invalid slide identity or missing slide relationship: {sid}")
        target = rel.get("Target", "")
        part = posixpath.normpath(posixpath.join("ppt", target)).lstrip("/")
        if part not in names or part in parts or part.startswith("../") or "\\" in target:
            raise ValueError(f"Unresolvable or duplicate public slide part: {part}")
        ids.add(int(sid))
        parts.add(part)
        rows.append((sid, part))
    if not rows:
        raise ValueError("Presentation has no public slides")
    return rows, "presentation_order", sorted(slides - parts)


def _canonical(value) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def bind_author(binding: dict, author: dict, receipt: dict, snapshot: Path) -> None:
    """Record explicit declarations only for verified source -> SVG -> slide mappings.

    This is an artifact association, never an endorsement of an exemption's
    business justification. A copied/reordered/changed deck loses this binding.
    """
    pages = author.get("pages") or []
    inputs = binding["checked_inputs"]["sources"]
    if _canonical(author) != receipt.get("input_sha256"):
        raise ValueError("Compiled author no longer matches its engine receipt")
    recs = receipt.get("pages", [])
    if (len(pages) != len(recs) or len(recs) != len(binding["public_slides"])
            or len({p["id"] for p in pages}) != len(pages)):
        raise ValueError("Ambiguous author-to-public-slide correspondence")
    bound = []
    for idx, (page, rec) in enumerate(zip(pages, recs), 1):
        svg = rec["svg"]
        if page["id"] != rec["id"] or not inputs.get(svg):
            raise ValueError(f"Checked SVG disagrees with author page {idx}")
        if inputs[svg] != rec["svg_sha256"]:
            # Older Windows builds hashed LF source text but wrote CRLF bytes.
            raw = (snapshot / svg).read_bytes()
            if (hashlib.sha256(raw).hexdigest() != inputs[svg]
                    or hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest() != rec["svg_sha256"]):
                raise ValueError(f"Checked SVG disagrees with author page {idx}")
        row = {"page_id": page["id"], "svg": rec["svg"], "verbatim_reason": verbatim_reason(page),
               "footer_ids": sorted(source_footer_ids(page))}
        if is_backup_page(page):
            row["section"] = "backup"
        if row["verbatim_reason"] == "ui.form_template":
            row["form_scope"] = _FORM_SCOPE
        required = expected_from_objects(rec.get("objects", []))
        if required:
            row["connection_requirements"] = required
        bound.append(row)
    context = {"input_sha256": receipt["input_sha256"], "pages": bound}
    prof = resolve_copy_profile(author)
    if prof != "executive_speech":
        context["copy_profile"] = prof
    binding["copy_context"] = context
    binding["copy_context_sha256"] = _canonical(context)


def _context(binding, digest: str, order, author, zf: ZipFile) -> tuple[list[dict], str]:
    if not binding:
        return [], "no_binding"
    try:
        if binding.get("artifact_sha256") != digest:
            return [], "different_artifact"
        if "copy_context" not in binding and "copy_context_sha256" not in binding:
            return [], "no_copy_context"
        context = binding["copy_context"]
        rows = context["pages"]
        if _canonical(context) != binding.get("copy_context_sha256"):
            return [], "changed_copy_context"
        if author is not None and _canonical(author) != context["input_sha256"]:
            return [], "different_author"
        if (len(rows) != len(order) or len(binding["public_slides"]) != len(order)
                or len({r["page_id"] for r in rows}) != len(rows)):
            return [], "ambiguous_page_count"
        trace = {t["slide_num"]: t["svg"] for t in binding["conversion_trace"]}
        sources = binding["checked_inputs"]["sources"]
        if (binding.get("schema") != "how-to-report.final-binding.v1"
                or len(trace) != len(order) or len(trace) != len(binding["conversion_trace"]) or not sources.get(_INPUT)
                or not sources.get("engine-receipt.json")):
            return [], "unbound_conversion"
        for idx, (_, part) in enumerate(order, 1):
            row = rows[idx - 1]
            record = binding["public_slides"][idx - 1]
            if (record["part"] != part or record["slide_num"] != idx
                    or trace[idx] != row["svg"] or not sources.get(row["svg"])
                    or binding["final_roster"][part]["sha256"] != hashlib.sha256(zf.read(part)).hexdigest()
                    or row["verbatim_reason"] not in (None, "ui.form_template", "verbatim_artifact")
                    or not isinstance(row.get("footer_ids"), list)
                    or not all(isinstance(key, str) and key for key in row["footer_ids"])
                    or not isinstance(row["page_id"], str)
                    or row["page_id"] != Path(row["svg"]).stem.partition("_")[2]):
                return [], "unbound_page"
            if author is not None:
                source = author["pages"][idx - 1]
                expected_sec = "backup" if is_backup_page(source) else None
                if (source["id"] != row["page_id"] or verbatim_reason(source) != row["verbatim_reason"]
                        or sorted(source_footer_ids(source)) != row.get("footer_ids")
                        or (row.get("section") is not None and row.get("section") != expected_sec)):
                    return [], "inconsistent_declaration"
        return rows, "bound"
    except (TypeError, IndexError, ValueError, AttributeError, KeyError):
        return [], "unverified_copy_context"


def _copy(paragraphs: list[Paragraph], exemption: str | None, height: int | None, *, section: str | None = None, copy_profile: str | None = None) -> dict:
    tagged_chunks: list[tuple[str, bool]] = []
    small, ellipsis = 0, 0
    excluded = []
    for entry in paragraphs:
        para = entry.element
        runs = []
        for run in para:
            if run.tag == A + "br":
                runs.append((" ", 0))
                continue
            if run.tag not in {A + "r", A + "fld"} or (
                    run.tag == A + "fld" and run.get("type", "").lower() == "slidenum"):
                continue
            text = run.findtext(A + "t", "")
            if not text:
                continue
            props = run.find(A + "rPr")
            size = props.get("sz", "") if props is not None else ""
            runs.append((text, int(size) if size.isdecimal() else 0))
        value = "".join(t for t, _ in runs).strip()
        if not value:
            continue
        box = entry.box
        reason = None if entry.table else source_exclusion(
            value, footer=entry.footer, top=box[1] if box else None, bottom=box[3] if box else None, height=height)
        if reason:
            excluded.append({"native_id": entry.native_id, "reason": reason, "chars": count(value)})
            continue
        in_data_chrome = bool(entry.table) or bool(entry.in_chart)
        tagged_chunks.append((value, in_data_chrome))
        ellipsis += value.count("…") + value.count("...")
        small += sum(count(t) for t, sz in runs if 0 < sz <= 1050)
    part = split_narrative_and_chrome(tagged_chunks)
    chars = part["total_chars"]
    words = part["total_words"]
    narr_chars = part["narrative_chars"]
    narr_words = part["narrative_words"]
    chrome_chars = part["data_chrome_chars"]
    language = detect_language_profile(part["all_chunks"])
    return {"rendered_pptx_chars": chars, "rendered_pptx_words": words,
            "rendered_pptx_narrative_chars": narr_chars, "rendered_pptx_narrative_words": narr_words,
            "rendered_pptx_data_chrome_chars": chrome_chars,
            "language_profile": language, "small_font_chars_le_10_5pt": small,
            "ellipsis_count": ellipsis, "verbatim_reason": exemption, "excluded_copy": excluded,
            **classify_copy(narr_chars, narr_words, language, bool(exemption), section=section, copy_profile=copy_profile)}


def _blockers(page) -> list[dict]:
    if page["slide_hidden"]:
        return []
    details = {k: page[k] for k in ("page_index", "page_id", "slide_part")}
    hits = []
    if page["exceeds_user_200_limit"]:
        limit = int(page.get("char_limit") or RECOMMENDED_MAX)
        narr = int(page.get("rendered_pptx_narrative_chars", page["rendered_pptx_chars"]))
        chrome = int(page.get("rendered_pptx_data_chrome_chars", 0))
        chrome_note = f"（另含图表刻度/表格纯数字 {chrome} 字已分账）" if chrome > 0 else ""
        hits.append({**details, "category": "copy_over_200",
                     "rendered_pptx_chars": page["rendered_pptx_chars"],
                     "rendered_pptx_narrative_chars": narr,
                     "rendered_pptx_data_chrome_chars": chrome,
                     "limit": limit,
                     "summary": f"实际叙事正文 {narr} 字{chrome_note}，超过 {limit} 字，请去重、精简或拆页。"})
    for occurrence in page["occlusions"]:
        target = occurrence["target"]["native_id"]
        covers = ", ".join(m["native_id"] for m in occurrence["masks"])
        hits.append({**details, **occurrence, "category": "text_frame_occluded",
                     "summary": f"文字框 {target} 被后绘实心矩形 {covers} 完整覆盖。将底板置于文字下方或重新排版，再检查实际页图。"})
    connections = page["connections"]
    if page["connection_requirements"] and connections.get("requirements_met") is not True:
        hits.append({**details, "category": "connection_requirements_unmet",
                     "issues": connections.get("issues", []),
                     "summary": "原生连接未满足双端声明。复查两端的目标、站点及实际端点位置。"})
    return hits


def inspect_pptx_facts(pptx: Path | str, *, author=None, bindings=None, expected=None,
                       allow_legacy=False) -> dict:
    """Extract public slide facts once. Never use a checklist as evidence of the current ZIP."""
    path = Path(pptx)
    payload = path.read_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    if bindings is None:
        sidecar = path.with_name(path.name + ".final-binding.json")
        if sidecar.is_file():
            try:
                bindings = json.loads(sidecar.read_text(encoding="utf-8-sig"))
            except (OSError, ValueError):
                bindings = {"invalid": True}
    pages, blockers, advisories = [], [], []
    with ZipFile(BytesIO(payload)) as zf:
        order, mapping, orphans = _order(zf, allow_legacy=allow_legacy)
        bound, link = _context(bindings, digest, order, author, zf)
        if expected is not None and (not isinstance(expected, dict) or not expected
                                     or set(expected) - {part for _, part in order}
                                     or any(not isinstance(items, list) or not items for items in expected.values())):
            raise ValueError("Connection requirements must name public slide parts and nonempty request arrays")
        size = ET.fromstring(zf.read(_MAIN)).find(P + "sldSz") if _MAIN in zf.namelist() else None
        height = int(size.get("cy", "0")) if size is not None else None
        themes = [ET.fromstring(zf.read(name)) for name in zf.namelist()
                  if re.fullmatch(r"ppt/theme/theme(?:Override)?\d+\.xml", name)]
        scheme = opaque_theme_slots(themes)
        doc_copy_profile = resolve_copy_profile(author) if isinstance(author, dict) else (
            resolve_copy_profile((bindings.get("copy_context") or {}).get("copy_profile"))
            if isinstance(bindings, dict) and isinstance(bindings.get("copy_context"), dict)
            else "executive_speech"
        )
        for idx, (native_id, part) in enumerate(order, 1):
            source = bound[idx - 1] if bound else {}
            pid = source.get("page_id", f"slide-{idx:02d}")
            data = zf.read(part)
            slide = ET.fromstring(data)
            if mapping == "presentation_order":
                if slide.tag != P + "sld":
                    raise ValueError(f"Not a slide: {part}")
                if (len(slide.findall(P + "cSld")) != 1
                        or len(slide.findall(f"{P}cSld/{P}spTree")) != 1):
                    raise ValueError(f"Missing or ambiguous shape tree: {part}")
            names = {name for key in source.get("footer_ids", [])
                     for name in (key, f"slot-{key} Placeholder Carrier")}
            visual, paragraphs = drawing_layers(slide, scheme, footer_ids=names)
            required = source.get("connection_requirements")
            supplied = (expected or {}).get(part)
            if supplied is not None and required is not None and supplied != required:
                raise ValueError(f"Connection expectations conflict with the bound author on {part}")
            required = supplied or required
            # Older sidecars recorded the presence of a form, not exclusive body
            # ownership. With a matching author _context rechecks the actual tree.
            # Standalone, drop only this automatic waiver, not other declarations.
            exemption = source.get("verbatim_reason")
            page_section = source.get("section")
            if page_section is None and author is not None and idx - 1 < len(author.get("pages") or []):
                if is_backup_page(author["pages"][idx - 1]):
                    page_section = "backup"
            unknown_form = (author is None and exemption == "ui.form_template"
                            and source.get("form_scope") != _FORM_SCOPE)
            page = {"page_index": idx, "page_id": pid, "native_slide_id": native_id,
                    "slide_part": part, "slide_sha256": hashlib.sha256(data).hexdigest(),
                    "slide_hidden": slide.get("show") in {"false", "0", "off"},
                    **_copy(paragraphs, None if unknown_form else exemption, height, section=page_section, copy_profile=doc_copy_profile), **visual,
                    "connection_requirements": required,
                    "connections": inspect_connections(slide, expected=required)}
            if unknown_form:
                page["unverified_form_scope"] = "matching_author_required"
            pages.append(page)
            if mapping == "presentation_order":
                blockers.extend(_blockers(page))
                if not page["slide_hidden"] and page["language_profile"] == "en" and page["copy_level"] == "over":
                    advisories.append({"page_id": pid, "page_index": idx, "slide_part": part,
                                       "category": "copy_over_words", "limit": EN_LIMIT_WORDS,
                                       "words": page["rendered_pptx_words"]})
    return {"stage": "pptx", "artifact_sha256": digest, "mapping": mapping,
            "author_binding": link, "orphan_slide_parts": orphans, "pages": pages,
            "blockers": blockers, "advisories": advisories, "host_render": "not_measured",
            "scope": "Public slide runs and table text. Exact static frame coverage only. "
                     "Inherited layers, image or chart interiors, glyphs and post-edit behaviour require review."}
