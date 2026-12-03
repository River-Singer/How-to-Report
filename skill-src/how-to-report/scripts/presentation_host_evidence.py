"""Typed, artifact-bound PowerPoint observations; no automatic visual verdict."""
from __future__ import annotations

from io import BytesIO
from xml.etree import ElementTree as ET
from zipfile import ZipFile, BadZipFile

from presentation_acceptance import EvidenceFiles, PRODUCTION_POLICY, identity
from run_store import sha
from presentation_native_fill import shape_fill, srgb

SCHEMA = "htr-host-evidence/0.1"
FILL_SCHEMA = "htr-host-evidence/0.2"
P = "http://schemas.openxmlformats.org/presentationml/2006/main"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"


def _text(value, where):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{where} must be nonempty text")


def _pages(value, where):
    if (not isinstance(value, list) or any(type(n) is not int or n < 1 for n in value)
            or len(set(value)) != len(value)):
        raise ValueError(f"{where} must contain unique positive page numbers")
    return set(value)


def _shape_text_lines(raw, part, native_id):
    """Read native paragraphs and their explicit line breaks from one text shape."""
    _text(part, "object part")
    _text(native_id, "native_id")
    try:
        with ZipFile(BytesIO(raw)) as package:
            tree = ET.fromstring(package.read(part))
        shapes = []
        for shape in tree.iter(f"{{{P}}}sp"):
            address = shape.find(f"{{{P}}}nvSpPr/{{{P}}}cNvPr")
            if address is not None and address.get("id") == native_id:
                shapes.append(shape)
        if len(shapes) != 1:
            raise ValueError("edit evidence must identify one native text shape")
        body = shapes[0].find(f"{{{P}}}txBody")
        if body is None:
            raise ValueError("edit target has no editable native text body")
        paragraphs = []
        for paragraph in body.findall(f"{{{A}}}p"):
            lines, chunks = [], []
            for item in paragraph.iter():
                if item.tag == f"{{{A}}}t":
                    chunks.append(item.text or "")
                elif item.tag == f"{{{A}}}br":
                    lines.append("".join(chunks))
                    chunks = []
            lines.append("".join(chunks))
            paragraphs.append(lines)
        return paragraphs
    except (BadZipFile, KeyError, ET.ParseError) as exc:
        raise ValueError(f"cannot inspect saved native edit: {exc}") from exc


def _shape_text(raw, part, native_id):
    return "\n".join(line for paragraph in _shape_text_lines(raw, part, native_id) for line in paragraph)


def _normalized(value):
    if not isinstance(value, str):
        raise ValueError("native edit before/after must be text")
    return value.replace("\r\n", "\n").replace("\r", "\n")


def validate_host_evidence(state, detail_path, kind):
    """Validate captured files and coverage; declarations do not prove judgment."""
    if kind not in {"target_render", "editability"}:
        raise ValueError("unsupported typed host evidence kind")
    files = EvidenceFiles()
    detail, record = files.json(detail_path)
    artifact = state["artifact"]
    _, original = files.read(artifact["path"])
    if (record.get("schema") not in {SCHEMA, FILL_SCHEMA} or record.get("kind") != kind
            or record.get("policy") != PRODUCTION_POLICY
            or type(record.get("document_revision")) is not int
            or record.get("artifact_sha256") != artifact["sha256"]
            or sha(original) != artifact["sha256"]
            or any(record.get(key) != value for key, value in identity(state).items())):
        raise ValueError("typed host evidence identity/schema/kind mismatch")
    fill_edit = record.get("schema") == FILL_SCHEMA
    if fill_edit and kind != "editability":
        raise ValueError("host evidence 0.2 supports only native fill editability")
    if (record.get("saved_state") != "disk" or record.get("source_unchanged") is not True
            or record.get("source_sha256_after") != artifact["sha256"]):
        raise ValueError("host observation must refer to unchanged on-disk artifact")
    host = record.get("host")
    if not isinstance(host, dict) or host.get("name") != "Microsoft PowerPoint":
        raise ValueError("target host policy requires Microsoft PowerPoint evidence")
    for field in ("version", "build", "platform", "fonts"):
        _text(host.get(field), "host." + field)
    collector = record.get("collector")
    if not isinstance(collector, dict):
        raise ValueError("host evidence requires collector identity")
    _, collector_bytes = files.read(collector.get("path"), detail.parent)
    if sha(collector_bytes) != collector.get("sha256"):
        raise ValueError("host collector bytes changed")
    # A single collector is valid. When a capture declares an additional wrapper
    # or raw observation, those files are part of its evidence, not ignored notes.
    if fill_edit and "native_fill_reader" not in record:
        raise ValueError("native fill evidence requires the exact reader implementation identity")
    attachments = ("wrapper", "observation") + (("native_fill_reader",) if fill_edit else ())
    for name in attachments:
        if name in record:
            attachment = record[name]
            if not isinstance(attachment, dict):
                raise ValueError(f"host {name} must identify a file")
            _, payload = files.read(attachment.get("path"), detail.parent)
            if sha(payload) != attachment.get("sha256"):
                raise ValueError(f"host {name} bytes changed")
    public = artifact.get("provenance", {}).get("pages", [])
    if not public:
        raise ValueError("typed host evidence requires verified artifact page roster")
    required = {p["slide_num"] for p in public}
    if kind == "editability":
        operation = record.get("operation")
        saved = record.get("saved_copy")
        reopened = record.get("reopened")
        if not all(isinstance(x, dict) for x in (operation, saved, reopened)):
            raise ValueError("editability requires operation, saved copy and reopened observation")
        number = operation.get("page")
        if type(number) is not int or number not in required or operation.get("property") != ("solid_fill_srgb" if fill_edit else "text"):
            raise ValueError("edit operation property/version must identify a supported public-page probe")
        page = next(p for p in public if p["slide_num"] == number)
        if operation.get("part") != page["part"]:
            raise ValueError("edit operation part differs from actual public page")
        normalize = (lambda value: srgb(value, canonical=True)) if fill_edit else _normalized
        read_value = shape_fill if fill_edit else _shape_text
        before, after = normalize(operation.get("before")), normalize(operation.get("after"))
        if before == after:
            raise ValueError("edit probe must make an actual property change")
        if read_value(original, operation["part"], operation.get("native_id")) != before:
            raise ValueError("edit before value differs from original native object")
        saved_path, saved_bytes = files.read(saved.get("path"), detail.parent)
        if (saved_path == files.path(artifact["path"]) or sha(saved_bytes) != saved.get("sha256")
                or sha(saved_bytes) == artifact["sha256"]
                or reopened.get("closed_before_reopen") is not True
                or reopened.get("artifact_sha256") != sha(saved_bytes)
                or normalize(reopened.get("fill_srgb" if fill_edit else "text")) != after):
            raise ValueError("edit evidence lacks an isolated saved and reopened changed copy")
        import ppt_runtime
        ppt_runtime._engine_modules()
        from svg_to_pptx.pptx_package.final_binding import package_roster
        _, saved_pages = package_roster(BytesIO(saved_bytes))
        if len(saved_pages) != len(public) or reopened.get("part") != saved_pages[number - 1]["part"]:
            raise ValueError("saved-copy public page differs from reopened evidence")
        if fill_edit and (reopened.get("native_id") != operation.get("native_id")
                          or reopened.get("part") != operation["part"]):
            raise ValueError("fill reopen must identify the same part and native object")
        if read_value(saved_bytes, reopened["part"], reopened.get("native_id")) != after:
            raise ValueError("reopened property differs from saved native object")
        required = {number}
    if (_pages(record.get("requested_pages"), "requested_pages") != required
            or _pages(record.get("succeeded_pages"), "succeeded_pages") != required
            or record.get("failed_pages") != [] or record.get("not_run_pages") != []):
        raise ValueError("host page coverage is incomplete or differs from required scope")
    renders = record.get("renders")
    if not isinstance(renders, list) or len(renders) != len(required):
        raise ValueError("host render count differs from required scope")
    covered = set()
    from PIL import Image, UnidentifiedImageError
    for render in renders:
        if not isinstance(render, dict):
            raise ValueError("render record must be an object")
        number = render.get("page")
        if type(number) is not int or number not in required or number in covered:
            raise ValueError("duplicate or unexpected rendered page")
        covered.add(number)
        _, image_bytes = files.read(render.get("path"), detail.parent)
        if sha(image_bytes) != render.get("sha256"):
            raise ValueError("render image bytes changed")
        try:
            with Image.open(BytesIO(image_bytes)) as image:
                image.load()
                dimensions = image.size
        except (UnidentifiedImageError, OSError, ValueError) as exc:
            raise ValueError(f"host render is not a decodable image: {exc}") from exc
        if (any(type(render.get(k)) is not int or render[k] <= 0 for k in ("width", "height"))
                or dimensions != (render["width"], render["height"])):
            raise ValueError("host image dimensions differ from decoded image")
    return {"schema": record["schema"], "kind": kind, "policy": PRODUCTION_POLICY,
            "artifact_sha256": artifact["sha256"], "pages": sorted(required),
            "scope": "all-public-pages-rendered" if kind == "target_render" else ("isolated-native-freeform-solid-fill-save-reopen"
                     if fill_edit else "isolated-native-text-edit-save-reopen"),
            "visual_quality": "not_assessed", "files": files.finish()}
