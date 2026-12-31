"""Derived, measured designs for the 19 active non-overlapping structural templates.

The active templates and prototypes remain immutable. This module produces
ordinary layout authors, not final frames. Re-instantiation is required
after source content changes; every result records the complete source input.
"""
from __future__ import annotations

import copy
import hashlib
from pathlib import Path
from xml.etree import ElementTree as ET

from report_ppt import (DEFAULT_TEMPLATE, TemplateInputError, load_template, use_shared_scripts,
                        validate_document as validate_template)
from presentation_document import evaluate_facts, resolve_value, validate_document
from presentation_library import profile_identity, profile_path
from presentation_palette import describe_palette, label_ink

VERSION = "0.1"
ALGORITHM = "parameter-design-measured-v1"
FAMILIES = ("cover", "toc", "chapter", "kpi", "parallel", "comparison", "image", "ending", "matrix")
RELATIONS = {"cover": "identity", "toc": "ordered-outline", "chapter": "section-transition", "kpi": "independent-metrics",
    "parallel": "peer-groups", "comparison": "paired-same-baseline", "image": "image-and-explanation",
    "ending": "closing-or-actions", "matrix": "row-column-lookup"}
LABELS = {"cover": "封面", "toc": "目录", "chapter": "章节", "kpi": "数值概览", "parallel": "并列内容",
    "comparison": "同基准比较", "image": "图像说明", "ending": "收束与行动", "matrix": "查询矩阵"}


class TemplateDesignError(TemplateInputError):
    def __init__(self, message, report):
        self.report = copy.deepcopy(report)
        super().__init__(message)


def template_design_catalog(identifier=None, *, template_root=DEFAULT_TEMPLATE):
    root, catalog, _ = load_template(template_root)
    records = []
    for fid in FAMILIES:
        if fid not in catalog["families"]:
            continue
        family = catalog["families"][fid]
        for vid, variant in family["variants"].items():
            if variant.get("renderer") == "source-diagram":
                continue
            record = {"id": f"design.{fid}/{vid}", "kind": "template-design", "version": VERSION,
                "source_id": f"template.{fid}/{vid}", "family": fid, "variant": vid,
                "label": LABELS[fid] + " · " + vid, "purpose": LABELS[fid] + "的计算派生设计",
                "relations": [RELATIONS[fid]], "executable": True,
                "capacity": {"maximum": variant.get("capacity"), "minimum": variant.get("min_items", 0),
                             "item_text_limits": copy.deepcopy(variant.get("item_text_limits", {}))},
                "content_schema": copy.deepcopy(family["content_schema"]),
                "source_prototype": "assets/templates/business-blue-v1/templates/prototypes/" + variant["prototype"],
                "geometry": "persistent measured layout; arrow-ring for cycle; containment/brackets for hub and hierarchy; date-derived tracks for gantt",
                "intrinsic": "all text measured at actual track width; graphics use declared aspect constraints",
                "topology": "arrow-ring" if fid == "process" and vid.startswith("cycle") else
                            "center platform with peer containers" if fid == "hub" else "rooted containment tree with brackets" if fid == "hierarchy" else "none",
                "unsupported": ["automatic text rewriting", "automatic pagination", "font shrinking", "semantic reordering"],
                "validation": "geometry preflight is separate from visual acceptance",
                "compile_contract": "instantiate_template_design -> ordinary author -> build --geometry-policy computed"}
            example_content = copy.deepcopy(family["prototype_content"])
            example_content.update(copy.deepcopy(variant.get("prototype_content", {})))
            array_key = family.get("array_key")
            if array_key and isinstance(example_content.get(array_key), list):
                example_content[array_key] = example_content[array_key][:variant["capacity"]]
            record["example"] = {"design_request_version": VERSION, "project_id": "example-" + fid + "-" + vid,
                "brief": {"synthetic": True, "example_scope": "exact source prototype placeholders; not a readability or aesthetic acceptance"},
                "pages": [{"id": fid + "-" + vid, "design": record["id"], "content": example_content, "config": {"show_page_number": False}}]}
            record["block_example"] = {"design_block_version": VERSION, "id": fid + "-" + vid + "-block",
                "design": record["id"], "content": copy.deepcopy(example_content), "config": {"show_page_number": False},
                "include_heading": True, "brief": {"synthetic": True}}
            record["block_contract"] = {"required": ["design_block_version", "id", "design", "content"],
                "optional": ["config", "include_heading", "brief", "facts"], "output": "normal grid block {id,layout}; geometry-free",
                "fit": "body fit is validated only after grid-compose supplies actual parent width",
                "provenance": "block.layout.metadata.template_design_source",
                "source": "source and section_name retained; local heading defaults on; no full-page padding or grow"}
            record["composition_example_ref"] = "assets/design-system/examples/template-design-composition.json"
            if fid == "timeline":
                record["time_scale"] = "ordered milestone baseline; labels are opaque source text, not inferred durations"
            if fid == "chart":
                record["relations"] = [RELATIONS[fid], "chart-asset", "data-chart"]
                record["chart_assets_supported"] = True
                record["chart_asset_contract"] = "Optional content.chart_asset (or config.chart_asset) accepts any executable chart.<id> from presentation_chart_assets.py, paired with content.chart_data (+ optional chart_options) or standard categories/series."
            if fid == "gantt":
                record["content_schema"]["properties"]["tasks"]["minItems"] = 0
                record["empty_state"] = "Empty tasks render only the supplied date axis; original template schema still requires one task."
                record["time_scale"] = "actual inclusive calendar dates; automatic day/ISO-week/month/quarter labels measured at final parent width"
                record["geometry"] = "three template columns with shared plot frame, measured task rows and solid duration bars; no source PPT pixel replay"
                record["intrinsic"] = "template-gantt body measured at actual allocated width; font/content changes remeasure rows and axis"
                record["date_format_scope"] = "legacy parameter template only; derived design always uses complete calendar labels"
                record["owner_column"] = "retained when show_owner=false; text hidden without changing template topology"
            records.append(record)
    if identifier is None:
        return records
    found = next((record for record in records if record["id"] == identifier), None)
    if found is None:
        raise TemplateInputError(f"unsupported template design {identifier!r}")
    return found


def _column(identifier, children, **extra):
    return {"id": identifier, "type": "column", "gap": 16, "align": "stretch", "children": children, **extra}


def _grid(identifier, children, weights, **extra):
    return {"id": identifier, "type": "grid", "gap": 28, "row_gap": 28,
            "columns": [{"fr": value} for value in weights], "align": "stretch", "children": children, **extra}


class _Page:
    def __init__(self, page, content, config, variant, colors, asset_root, template_root, *, read_only=False):
        self.page, self.content, self.config, self.variant = page, content, config, variant
        self.pid, self.colors = page["id"], colors
        self.assets, self.template_root = asset_root, template_root
        self.read_only = read_only
        self.mappings, self.dependencies, self.dormant, self.relationships = [], [], [], []

    def ident(self, path):
        return self.pid + "--" + path.replace(".", "-")

    def provenance(self, record, content, config):
        return {"id": record["id"], "source_id": record["source_id"], "version": VERSION,
                "content": content, "config": copy.deepcopy(config),
                "field_targets": [{"field": binding["source_field"], "object_id": binding["after_id"]}
                                  for binding in self.mappings]}

    def text(self, path, value, role="body", **style):
        identifier = self.ident(path)
        self.mappings.append({"source_field": path, "value": copy.deepcopy(value), "after_id": identifier})
        return {"id": identifier, "type": "leaf", "element": {"type": "text", "text": value,
            "role": role, **({"style": style} if style else {})}}

    def color(self, index):
        return self.colors[index % len(self.colors)]

    def rail(self, path, children, index=0, kind="rail", **extra):
        pad = extra.pop("padding", [18, 12, 8, 12])
        return _column(self.ident(path), children, padding=pad,
            surface={"fill": "none", "accent": {"kind": kind, "color": self.color(index), "thickness": 4, "gap": 12}}, **extra)

    def icon(self, path, key):
        if not key or not self.config.get("show_icons", True):
            if key:
                self.dormant.append(path)
            return None
        if self.assets is None and not self.read_only:
            raise TemplateInputError(f"{path}: nonempty icon_key requires asset_root for portable asset staging")
        from presentation_icons import icon_catalog
        record = icon_catalog(key)
        source = Path(__file__).resolve().parents[1] / record["asset"]
        source_bytes = source.read_bytes()
        svg = ET.fromstring(source_bytes)
        for node in svg.iter():
            if node.tag.rsplit("}", 1)[-1] in {"linearGradient", "radialGradient"}:
                raise TemplateInputError(f"{path}: registered icon contains a gradient; provide a solid vector icon")
            for paint in ("fill", "stroke"):
                if node.get(paint) and node.get(paint) != "none":
                    node.set(paint, self.color(0))
        staged = ET.tostring(svg, encoding="utf-8", xml_declaration=True)
        digest = hashlib.sha256(staged).hexdigest()
        relative = Path("template-design-icons") / (digest + ".svg")
        use_shared_scripts()
        from write_boundary import require_external_write
        if not self.read_only:
            destination = require_external_write(Path(self.assets) / relative)
            destination.parent.mkdir(parents=True, exist_ok=True)
            if destination.exists() and destination.read_bytes() != staged:
                raise TemplateInputError(f"icon asset collision: {destination}")
            if not destination.exists():
                destination.write_bytes(staged)
        self.dependencies.append({"source_field": path, "icon_key": key, "path": relative.as_posix(), "sha256": digest,
            "source_sha256": hashlib.sha256(source_bytes).hexdigest(), "style_change": "same vector geometry, registered primary solid fill/stroke"})
        return {"id": self.ident(path), "type": "leaf", "aspect_ratio": 1,
                "element": {"type": "image", "path": relative.as_posix(), "fit": "contain"}}

    def block(self, path, item, index=0, body_key="body", title=True, kind="rail"):
        parts = ([self.text(path + ".title", item.get("title", ""), "heading")] if title else [])
        parts.append(self.text(path + "." + body_key, item.get(body_key, "")))
        icon = self.icon(path + ".icon_key", item.get("icon_key", ""))
        copy_node = _column(self.ident(path + "-copy"), parts, gap=12)
        if icon:
            copy_node = _grid(self.ident(path + "-with-icon"), [icon, copy_node], [1, 8], gap=14)
        return self.rail(path + "-group", [copy_node], index, kind)

    def topology_node(self, path, item, index, include_body=False):
        identifier = self.ident(path)
        label = item.get("title", "")
        if include_body and item.get("body"):
            label = [label, "\n", item["body"]]
        for field in ("title", "body") if include_body else ("title",):
            self.mappings.append({"source_field": path + "." + field, "value": item.get(field, ""),
                "after_id": self.ident("topology") + "--node--" + identifier + "--label"})
        return {"id": identifier, "label": label, "role": "body", "fill": self.color(index),
                "style": {"color": label_ink(self.color(index))}}

    def body(self, fid, vid):
        c, cfg, v = self.content, self.config, self.variant
        if fid == "cover":
            # Generic cover template visual order: eyebrow (top header) -> hero_title (subtitle, 36-48pt) -> topic (subtopic)
            # Corporate Theme Pack masters are rendered via presentation_svg._render_theme_pack_chrome and stay untouched.
            subject = _column(self.ident("subject"), [self.text("subtitle", c.get("subtitle", ""), "hero"),
                self.text("topic", c.get("topic", ""), "heading")], gap=24)
            meta = _column(self.ident("metadata"), [self.text(k, c.get(k, "")) for k in ("author", "department", "date")], gap=18)
            if vid == "arrow":
                arrow = {"id": self.ident("direction-mark"), "type": "leaf", "aspect_ratio": 1.4,
                    "element": {"type": "shape", "shape": "rightArrow", "fill": self.color(1), "stroke": "none", "role": "decoration"}}
                return _column(self.ident("cover"), [_grid(self.ident("cover-leading"),
                    [self.rail("cover-subject", [subject], kind="rule"), _column(self.ident("cover-mark"), [arrow])], [4, 1], gap=48), meta], gap=44)
            return _grid(self.ident("cover"), [self.rail("cover-subject", [subject], kind="rule"), meta], [3, 1], gap=64)
        if fid == "chapter":
            number = self.text("chapter_number", c["chapter_number"], "hero", color=self.color(0))
            detail = self.text("description", c.get("description", ""), "heading")
            if vid == "band":
                return _column(self.ident("chapter-band"), [self.rail("chapter-number-band", [number], kind="rule", padding=[0, 14, 0, 8]), detail], gap=36)
            return self.rail("chapter-band", [_grid(self.ident("chapter"), [number, detail], [1, 4], gap=48)], kind="rule")
        if fid in {"parallel", "toc", "architecture"}:
            field = "layers" if fid == "architecture" else "items"
            body_key = "description" if fid == "toc" else "body"
            rows = []
            for i, item in enumerate(c[field]):
                path = f"{field}.{i}"
                if fid == "architecture" or (fid == "parallel" and vid == "rows-3") or (fid == "toc" and vid == "list4"):
                    title = self.text(path + ".title", item["title"], "heading")
                    body = self.text(path + "." + body_key, item.get(body_key, ""))
                    icon = self.icon(path + ".icon_key", item.get("icon_key", ""))
                    label = _column(self.ident(path + "-label"), [title], padding=[16, 16, 16, 16], surface={"fill": "surfaceMuted"})
                    detail = _column(self.ident(path + "-detail"), [body], padding=[0, 16, 0, 16])
                    if icon:
                        detail = _grid(self.ident(path + "-icon-detail"), [icon, detail], [1, 12], gap=12)
                    row = _grid(self.ident(path + "-row"), [label, detail], [1, 3], gap=28)
                    panel = self.rail(path + "-rail", [row], i)
                    if fid == "architecture" and vid == "stack-3":
                        panel["padding"][0] += (len(c[field]) - i - 1) * 16
                    rows.append(panel)
                else:
                    rows.append(self.block(path, item, i, body_key, kind="rule"))
            cols = 1 if fid == "architecture" or vid in {"rows-3", "list4"} else (3 if vid in {"columns-3", "grid6"} else 2)
            return _grid(self.ident("groups"), rows, [1] * cols)
        if fid == "kpi":
            metrics = []
            for i, item in enumerate(c["metrics"]):
                path = f"metrics.{i}"
                value = item.get("value")
                decimals = item.get("decimals", cfg["decimals"])
                if isinstance(value, dict) and "ref" in value:
                    display = {**value, "format": f",.{decimals}f"}
                else:
                    display = "" if value is None else format(value, f",.{decimals}f")
                metrics.append(self.rail(path + "-metric", [self.text(path + ".label", item["label"], "heading"),
                    self.text(path + ".value", display, "metric", color=self.color(i)), self.text(path + ".unit", item.get("unit", "")),
                    self.text(path + ".note", item.get("note", ""))], i, "rule", gap=18))
            return _column(self.ident("metrics"), [_grid(self.ident("metric-row"), metrics, [1] * len(metrics)),
                self.text("summary", c.get("summary", ""))], gap=36)
        if fid == "comparison":
            headers = _grid(self.ident("headers"), [self.text(k, c[k], "heading") for k in ("left_heading", "right_heading")], [1, 1])
            rows = []
            for i, item in enumerate(c["pairs"]):
                path = f"pairs.{i}"
                right = _column(self.ident(path + "-right"), [self.text(path + ".solution", item["solution"]),
                    self.text(path + ".action", item.get("action", ""))], gap=16)
                rows.append(self.rail(path + "-pair", [_grid(self.ident(path + "-row"),
                    [self.text(path + ".problem", item["problem"]), right], [1, 1])], i, "rule"))
            return _column(self.ident("comparison"), [headers, *rows], gap=24)
        if fid == "process":
            items = c["steps"]
            if vid.startswith("cycle"):
                nodes = [self.topology_node(f"steps.{i}", item, i) for i, item in enumerate(items)]
                ring = {"id": self.ident("topology"), "type": "leaf", "aspect_ratio": 1,
                        "element": {"type": "component", "component": "topology", "layout": "cycle", "variant": "arrow-ring", "nodes": nodes, "role": "body"}}
                details = [self.block("center", c.get("center", {}), 0)]
                details += [self.block(f"steps.{i}", item, i, title=False) for i, item in enumerate(items)]
                return _grid(self.ident("cycle-body"), [_column(self.ident("ring"), [ring]), _column(self.ident("details"), details, gap=10)], [2, 3], gap=40)
            self.dormant.append("center")
            headings, bodies = [], []
            horizontal = vid == "horizontal-5"
            for i, item in enumerate(items):
                path = f"steps.{i}"
                heading = _column(self.ident(path + "-stage"), [self.text(path + ".title", item["title"], "heading", color=label_ink(self.color(i)))],
                    padding=[18, 16, 18, 16], surface={"fill": self.color(i), "shape": "rect"})
                detail = self.block(path, item, i, title=False)
                if horizontal:
                    headings.append({**heading, "grow": 1, "basis": 0})
                    bodies.append(detail)
                else:
                    headings.append(_grid(self.ident(path + "-step"), [heading, detail], [1, 4], surface={"fill": "none"}))
            if horizontal:
                sequence = {"id": self.ident("sequence"), "type": "row", "gap": 20, "align": "stretch", "connect": "sequence", "children": headings}
                return _column(self.ident("process"), [sequence, _grid(self.ident("bodies"), bodies, [1] * len(items), gap=20)], gap=20)
            sequence = []
            for i, row in enumerate(headings):
                sequence.append(row)
                if i + 1 < len(headings):
                    arrow = {"id": self.ident(f"stage-link-{i}"), "type": "leaf", "width": 16, "height": 24,
                        "element": {"type": "shape", "shape": "downArrow", "fill": self.color(0), "stroke": "none", "role": "decoration"}}
                    track = _column(self.ident(f"stage-link-track-{i}"), [arrow], align="center", gap=0)
                    sequence.append(_grid(self.ident(f"stage-link-row-{i}"), [track,
                        self.text(f"stage-link-spacer-{i}", "")], [1, 4], gap=28))
            return _column(self.ident("process"), sequence, gap=8)
        if fid == "timeline":
            events = []
            for i, item in enumerate(c["events"]):
                path = f"events.{i}"
                marker = _column(self.ident(path + "-time"), [self.text(path + ".time_label", item["time_label"], "heading", color=self.color(0))],
                    padding=[12, 12, 12, 12], surface={"fill": "surfaceMuted"})
                detail = self.block(path, item, i, kind="rule")
                if vid == "vertical-3":
                    events.append(_grid(self.ident(path + "-event"), [marker, detail], [1, 4], surface={"fill": "none"}))
                else:
                    events.append((marker, detail))
            if vid == "vertical-3":
                return _column(self.ident("timeline"), events, connect="sequence", gap=28)
            markers = [{**event[0], "grow": 1, "basis": 0} for event in events]
            return _column(self.ident("timeline"), [{"id": self.ident("time-baseline"), "type": "row", "gap": 24,
                "children": markers, "align": "stretch", "connect": "sequence"},
                _grid(self.ident("events"), [event[1] for event in events], [1] * len(events), gap=24)], gap=20)
        if fid == "strategy":
            mission = _column(self.ident("mission-roof"), [self.text("mission", c["mission"], "heading", color=label_ink(self.color(0)))],
                padding=[24, 24, 24, 20], surface={"fill": self.color(0)})
            pillars = [self.block(f"pillars.{i}", item, i, kind="rule") for i, item in enumerate(c["pillars"])]
            foundation = self.rail("foundation-band", [_grid(self.ident("foundation"), [
                self.text("foundation.title", c.get("foundation", {}).get("title", ""), "heading"),
                self.text("foundation.body", c.get("foundation", {}).get("body", ""))], [1, 4])], kind="rule")
            return _column(self.ident("strategy"), [mission, self.text("vision", c.get("vision", "")),
                _grid(self.ident("pillars"), pillars, [1] * len(pillars), gap=20), foundation], gap=22)
        if fid == "matrix":
            cells = [self.text("corner_label", c.get("corner_label", ""), "heading")]
            cells += [self.text(f"columns.{i}", value, "heading") for i, value in enumerate(c["columns"])]
            rows = [_grid(self.ident("matrix-header"), cells, [1.2] + [1] * len(c["columns"]), padding=[12, 14, 12, 14], surface={"fill": "surfaceMuted"})]
            for i, label in enumerate(c["rows"]):
                row = [self.text(f"rows.{i}", label, "heading")]
                row += [self.text(f"cells.{i}.{j}", value) for j, value in enumerate(c["cells"][i])]
                rows.append(self.rail(f"matrix-row-{i}", [_grid(self.ident(f"matrix-cells-{i}"), row, [1.2] + [1] * len(c["columns"]))], i, "rule"))
            return _column(self.ident("matrix"), rows, gap=12)
        if fid == "hub":
            center = _column(self.ident("center-platform"), [self.text("center.title", c["center"]["title"], "heading", color=label_ink(self.color(0))),
                self.text("center.body", c["center"].get("body", ""), color=label_ink(self.color(0)))],
                gap=12, padding=[24, 20, 24, 20], surface={"fill": self.color(0)})
            peers = []
            for i, item in enumerate(c["nodes"]):
                path = f"nodes.{i}"
                self.relationships.append({"from": "center", "to": path, "relation": "center-spoke", "encoding": "shared platform and contained peer panel"})
                peers.append(self.block(path, item, i, kind="rule"))
            columns = len(peers) if len(peers) <= 4 else 3
            groups = _grid(self.ident("peer-groups"), peers, [1] * columns, gap=28, row_gap=24,
                padding=[16, 12, 16, 12], surface={"fill": "surfaceMuted"})
            # A short stem is positioned by the ordinary column solver. It links
            # the shared platform to the peer plane; panel containment encodes
            # association without fabricating sequential edges among peers.
            stem = {"id": self.ident("shared-stem"), "type": "leaf", "width": 3, "height": 24,
                "element": {"type": "shape", "shape": "rect", "fill": self.color(0), "stroke": "none", "role": "decoration"}}
            return _column(self.ident("hub"), [center, _column(self.ident("hub-link"), [stem], align="center", gap=0), groups], gap=0)
        if fid == "hierarchy":
            root = _column(self.ident("root-platform"), [self.text("root.title", c["root"]["title"], "heading", color=label_ink(self.color(0))),
                self.text("root.body", c["root"]["body"], color=label_ink(self.color(0)))],
                gap=12, padding=[24, 18, 24, 18], surface={"fill": self.color(0)})
            root_icon = self.icon("root.icon_key", c["root"].get("icon_key", ""))
            if root_icon:
                root = _grid(self.ident("root-with-icon"), [root_icon, root], [1, 18], gap=16)
            branches = []
            for i, branch in enumerate(c["branches"]):
                path = f"branches.{i}"
                self.relationships.append({"from": "root", "to": path, "relation": "parent-child", "encoding": "shared root band and branch container"})
                header = self.block(path, branch, i, kind="rule")
                children = []
                for j, child in enumerate(branch.get("children", [])):
                    childpath = f"{path}.children.{j}"
                    self.relationships.append({"from": path, "to": childpath, "relation": "parent-child", "encoding": "child inside its parent bracket"})
                    children.append(self.block(childpath, child, i, kind="rail"))
                parts = [header]
                if children:
                    parts.append(self.rail(path + "-child-bracket", children, i, "bracket", gap=12))
                branches.append(_column(self.ident(path + "-branch"), parts, gap=12,
                    padding=[16, 12, 16, 16], surface={"fill": "surfaceMuted"}))
            return _column(self.ident("hierarchy"), [root, _grid(self.ident("branches"), branches, [1] * len(branches), gap=28)], gap=24)
        if fid == "chart":
            chart_asset = c.get("chart_asset") or cfg.get("chart_asset")
            if chart_asset:
                from presentation_chart_assets import describe_chart_asset
                asset_record = describe_chart_asset(chart_asset)
                if not asset_record.get("executable"):
                    raise TemplateInputError(f"chart asset {chart_asset!r} is not executable")
                if "chart_data" in c:
                    chart_data = copy.deepcopy(c["chart_data"])
                else:
                    chart_data = {"categories": copy.deepcopy(c["categories"]),
                                  "series": copy.deepcopy(c["series"])}
                    if c.get("unit"):
                        chart_data["unit"] = c["unit"]
                chart_element = {"type": "chart", "asset": asset_record["id"], "data": chart_data}
                if c.get("chart_options"):
                    chart_element["options"] = copy.deepcopy(c["chart_options"])
                graphic = {"id": self.ident("chart"), "type": "leaf",
                           "aspect_ratio": 2.8 if vid != "side" else 1.85,
                           "element": chart_element}
                notes = [self.text("unit", c.get("unit", "")), self.text("axis_title", c.get("axis_title", "")),
                         self.text("conclusions", c.get("conclusions", ""))]
                return (_grid(self.ident("chart-and-reading"), [_column(self.ident("graphic"), [graphic]), self.rail("reading", notes)], [3, 1], gap=36)
                        if vid == "side"
                        else _column(self.ident("chart-body"), [graphic, _grid(self.ident("chart-reading"), notes, [1, 2, 6])]))
            graphic = {"id": self.ident("chart"), "type": "leaf", "aspect_ratio": 2.8 if vid != "side" else 2.2,
                "element": {"type": "chart", "chart_type": cfg["chart_type"], "categories": copy.deepcopy(c["categories"]),
                    "series": copy.deepcopy(c["series"]), "show_legend": False,
                    "data_labels": {"show_value": cfg["show_data_labels"]},
                    "style": {"colors": self.colors},
                    "text_roles": {"axis": "body", "legend": "body", "data_label": "body"}}}
            if cfg["chart_type"] in {"pie", "doughnut"}:
                graphic["aspect_ratio"] = 1.3
                graphic["element"].update(show_legend=False, data_labels=False)
                legend = []
                if cfg["show_legend"]:
                    total = sum(c["series"][0]["values"])
                    for i, category in enumerate(c["categories"]):
                        lines = [self.text(f"categories.{i}", category, "heading")]
                        if cfg["show_data_labels"]:
                            value = c["series"][0]["values"][i]
                            lines.append(self.text(f"value_labels.0.{i}", f"{value:g}{c.get('unit', '')} · {100 * value / total:.1f}%"))
                        legend.append(self.rail(f"legend.{i}", lines, i))
                graphic = _grid(self.ident("composition-chart"), [_column(self.ident("plot"), [graphic]),
                    _column(self.ident("legend"), legend or [self.text("legend-hidden", "")])], [3, 2], gap=36)
                self.dormant.extend(["axis_title", "unit (included in value_labels)"])
                return _column(self.ident("composition-reading"), [graphic, self.text("conclusions", c.get("conclusions", ""))], gap=28)
            notes = [self.text("unit", c.get("unit", "")), self.text("axis_title", c.get("axis_title", "")),
                self.text("conclusions", c.get("conclusions", ""))]
            if cfg["show_legend"]:
                legend = [self.rail(f"series.{i}-legend", [self.text(f"series.{i}.name", item["name"])], i, "rule") for i, item in enumerate(c["series"])]
                graphic = _column(self.ident("chart-with-legend"), [graphic,
                    _grid(self.ident("series-legend"), legend, [1] * len(legend), gap=20)], gap=8)
            return _grid(self.ident("chart-and-reading"), [_column(self.ident("graphic"), [graphic]), self.rail("reading", notes)], [3, 1], gap=36) if vid == "side" else _column(self.ident("chart-body"), [graphic, _grid(self.ident("chart-reading"), notes, [1, 2, 6])])
        if fid == "image":
            images = []
            for i, item in enumerate(c.get("images", [])):
                path = f"images.{i}"
                image = {"id": self.ident(path), "type": "leaf", "aspect_ratio": 16 / 9,
                    "element": {"type": "image", "path": item["path"], "fit": cfg.get("image_fit", "contain"),
                        "position": cfg.get("image_position", "xMidYMid"), "alt": item.get("alt", "")}}
                self.dependencies.append({"source_field": path, "path": item["path"], "alt": item.get("alt", "")})
                images.append(_column(self.ident(path + "-figure"), [image, self.text(path + ".caption", item.get("caption", ""))], gap=12))
            sections = [self.block(f"sections.{i}", item, i) for i, item in enumerate(c.get("sections", []))]
            if not images:
                self.dormant.append("images (empty source: no image invented)")
                return _grid(self.ident("image-sections"), sections, [1] * max(1, len(sections)))
            if vid == "hero-right":
                return _grid(self.ident("image-hero"), [_column(self.ident("image-copy"), sections), images[0]], [2, 3], gap=36)
            return _column(self.ident("image-gallery"), [_grid(self.ident("images"), images, [1] * v["capacity"]), _grid(self.ident("sections"), sections, [1] * max(1, len(sections)))])
        if fid == "ending":
            if vid == "thanks":
                self.dormant.append("actions")
                return self.rail("closing", [self.text("closing_message", c["closing_message"], "hero"),
                    self.text("subtitle", c.get("subtitle", ""), "heading"), self.text("contact_info", c.get("contact_info", ""))], kind="rule", gap=36)
            self.dormant.extend(["subtitle", "contact_info"])
            rows = [self.text("closing_message", c["closing_message"], "heading")]
            for i, item in enumerate(c.get("actions", [])):
                path = f"actions.{i}"
                rows.append(self.rail(path + "-row", [_grid(self.ident(path), [self.text(path + ".action", item["action"]),
                    self.text(path + ".owner", item.get("owner", "")), self.text(path + ".date", item.get("date", ""))], [3, 1, 1])], i, "rule"))
            return _column(self.ident("actions"), rows, gap=26)
        if fid == "gantt":
            return self.gantt()
        raise TemplateInputError(f"no design adapter for {fid}/{vid}")

    def gantt(self):
        c, cfg = self.content, self.config
        identifier = self.ident("gantt")
        for key in ("start", "end"):
            self.mappings.append({"source_field": key, "value": c[key], "after_id": identifier + "--period-range"})
        for i, task in enumerate(c["tasks"]):
            for key in ("name", "owner", "progress"):
                visible = key == "name" or (key == "owner" and cfg["show_owner"]) or (key == "progress" and cfg["show_progress"] and task.get(key) is not None)
                if visible and key in task:
                    self.mappings.append({"source_field": f"tasks.{i}.{key}", "value": copy.deepcopy(task[key]),
                                          "after_id": identifier + f"--tasks-{i}-{key}"})
            self.relationships.append({"from": f"tasks.{i}.start", "to": f"tasks.{i}.end",
                                       "relation": "inclusive-date-duration", "encoding": "shared calendar plot and solid duration bar"})
        self.dormant.append("date_format (legacy fixed-period template only; derived design uses complete calendar labels)")
        leaf = {"id": identifier, "type": "leaf", "sizing": "intrinsic", "element": {
            "type": "component", "component": "template-gantt", "variant": "annual-12" if self.variant["periods"] == 12 else "halfyear-6",
            "start": c["start"], "end": c["end"], "tasks": copy.deepcopy(c["tasks"]),
            "show_owner": cfg["show_owner"], "show_progress": cfg["show_progress"], "role": cfg["body_role"]}}
        return _column(self.ident("gantt-body"), [leaf], gap=0)


def _normalized_design(pid, fid, vid, content, config, facts, catalog, root):
    resolved_content = resolve_value(content, facts)
    chart_asset = None
    if fid == "chart" and isinstance(resolved_content, dict):
        chart_asset = resolved_content.get("chart_asset") or (config.get("chart_asset") if isinstance(config, dict) else None)
    if fid == "gantt" and isinstance(resolved_content, dict) and resolved_content.get("tasks") == []:
        catalog = copy.deepcopy(catalog)
        catalog["families"][fid]["content_schema"]["properties"]["tasks"]["minItems"] = 0
    elif fid == "chart" and chart_asset:
        from presentation_chart_assets import describe_chart_asset
        asset_record = describe_chart_asset(chart_asset)
        if not asset_record.get("executable"):
            raise TemplateInputError(f"chart asset {chart_asset!r} is not executable")
        catalog = copy.deepcopy(catalog)
        schema = catalog["families"]["chart"]["content_schema"]
        props = schema["properties"]
        props["chart_asset"] = {"type": "string", "minLength": 1, "maxLength": 64}
        props["chart_data"] = {"type": "object"}
        props["chart_options"] = {"type": "object"}
        if "chart_data" in resolved_content:
            schema["required"] = [field for field in schema.get("required", []) if field not in {"categories", "series"}]
    effective_config = copy.deepcopy(config) if isinstance(config, dict) else {}
    config_chart_asset = effective_config.pop("chart_asset", None) if chart_asset else None
    parameters = {"schema_version": 1, "template_id": catalog["template_id"], "pages": [
        {"id": pid, "family": fid, "variant": vid, "content": resolved_content, "config": effective_config}]}
    validated = validate_template(parameters, catalog, root)["pages"][0]
    if config_chart_asset is not None:
        validated["config"]["chart_asset"] = config_chart_asset
    return validated


def _design_layout(builder, fid, vid, content, *, page_number=None, include_heading=True):
    body = builder.body(fid, vid)
    if page_number is not None:
        body.update(grow=1, justify="center")
        children = [builder.text("title", content["title"], "title"), body]
    else:
        children = [builder.text("title", content["title"], "heading")] if include_heading else []
        if not include_heading:
            builder.dormant.append("title (caller explicitly disabled local heading)")
        children.append(body)
    footer = [builder.text(field, content[field]) for field in ("section_name", "source")
              if content.get(field) and (field != "source" or builder.config.get("show_source", True))]
    if page_number is None:
        return _column(builder.pid, [*children, *footer], gap=20), body["id"]
    if builder.config.get("show_page_number", True):
        footer.append(builder.text("page_number", str(page_number)))
    if footer:
        children.append(_grid(builder.ident("footer"), footer, [1] * len(footer)))
    return _column(builder.ident("root"), children, gap=36, padding=[48, 28, 48, 28]), body["id"]


def match_measured_design(pid, declaration, layout, *, page_number, facts, catalog, root, palette_id):
    """Check the design against its own rendered container using the same pure layout lowering."""
    fid, vid = declaration["id"].removeprefix("design.").split("/", 1)
    content = declaration["content"]
    try:
        normalized = _normalized_design(pid, fid, vid, content, declaration.get("config", {}), facts, catalog, root)
        builder = _Page({"id": pid}, normalized["content"] if fid == "gantt" else content, normalized["config"],
                        catalog["families"][fid]["variants"][vid], describe_palette(palette_id)["categorical"],
                        None, root, read_only=True)
        has_heading = any(child["id"] == builder.ident("title") for child in layout.get("children", []))
        expected, _ = _design_layout(builder, fid, vid, content, page_number=page_number, include_heading=has_heading)
        if page_number is None:
            from presentation_grid_planner import _block_tree
            expected.pop("id")
            expected = _block_tree({"id": pid, "layout": expected})
    except (KeyError, IndexError, TypeError, ValueError, ArithmeticError):
        return None
    # Evidence annotations may be attached after composition to any bound node.
    # For reusable layout-blocks (page_number is None), parent container/wireframe
    # slots may attach outer-box placement constraints (grow/basis/width/margin/etc.)
    # to the block root without changing the block's internal design structure.
    slot_box_keys = {"width", "height", "min_width", "max_width", "min_height", "max_height",
                     "basis", "grow", "shrink", "align_self", "justify_self", "column_span", "margin"}

    def without_annotations(node, *, strip_slot_box=False):
        excluded = {"metadata", "source_ref", "content_ref", "relation_ref"}
        if strip_slot_box:
            excluded = excluded | slot_box_keys
        result = {key: value for key, value in node.items() if key not in excluded}
        if "children" in node:
            result["children"] = [without_annotations(child) for child in node["children"]]
        if isinstance(node.get("element"), dict):
            result["element"] = without_annotations(node["element"])
        return result

    if expected != without_annotations(layout, strip_slot_box=(page_number is None)):
        return None
    return [{"field": binding["source_field"], "object_id": binding["after_id"]} for binding in builder.mappings]


def instantiate_template_design(request, *, template_root=DEFAULT_TEMPLATE, tokens=None, profile="report-14pt", asset_root=None, source_root=None):
    """Validate original contracts, derive persistent layouts and preflight them.

    Nonempty package icons are staged byte-for-byte under asset_root, without
    overwriting differing files. Pass that root to subsequent build commands.
    Failure exposes ``error.report`` and never returns a partial valid author.
    """
    report = {"design_version": VERSION, "algorithm": ALGORITHM, "valid": False, "pages": [],
              "visual_acceptance": "not_assessed", "scope": "source contract, content provenance, geometry and renderer preflight"}
    try:
        if not isinstance(request, dict) or request.get("design_request_version") != VERSION:
            raise TemplateInputError("design_request_version must be 0.1")
        if not isinstance(request.get("pages"), list) or not request["pages"]:
            raise TemplateInputError("pages must be a nonempty array")
        root, catalog, values = load_template(template_root, tokens or profile_path(profile))
        author = {"schema_version": "0.1", "project_id": request["project_id"], "revision": request.get("revision", 1),
            "brief": copy.deepcopy(request.get("brief", {})), "facts": copy.deepcopy(request.get("facts", {})),
            "sources": copy.deepcopy(request.get("sources", [])), "pages": []}
        author["brief"]["design_profile"] = profile_identity(profile)
        author["brief"].setdefault("palette_id", "classic")
        # Verify adopted evidence before staging any icon or other derived asset.
        # The source root is independent of the output assets directory.
        validate_document(author)
        from presentation_sources import SourceSnapshot
        source_snapshot = SourceSnapshot(author, source_root)
        palette = describe_palette(author["brief"]["palette_id"])
        facts = evaluate_facts(author)
        usage = []
        for page_index, raw in enumerate(request["pages"], 1):
            record = template_design_catalog(raw["design"], template_root=template_root)
            fid, vid = record["family"], record["variant"]
            content = copy.deepcopy(raw["content"])
            normalized = _normalized_design(raw["id"], fid, vid, content, raw.get("config", {}), facts, catalog, root)
            config = normalized["config"]
            # Gantt dates/progress are geometry inputs. Keep original refs in provenance;
            # re-instantiation is required when these values change.
            adapter_content = normalized["content"] if fid == "gantt" else content
            builder = _Page(raw, adapter_content, config, catalog["families"][fid]["variants"][vid], palette["categorical"], asset_root, root)
            layout, body_id = _design_layout(builder, fid, vid, content, page_number=page_index)
            page = {"id": raw["id"], "kind": "layout", "layout_version": "0.1", "job": raw.get("job", record["purpose"]),
                "layout": layout, "content_diagnostics": {"region_node_id": body_id},
                "template_design_source": builder.provenance(record, content, raw.get("config", {}))}
            if "notes" in raw:
                page["notes"] = copy.deepcopy(raw["notes"])
            author["pages"].append(page)
            usage.append({"page_id": raw["id"], "design_id": raw["design"], "source_id": record["source_id"]})
            report["pages"].append({"page_id": raw["id"], "design_id": raw["design"], "source_id": record["source_id"],
                "capacity": record["capacity"], "mappings": builder.mappings, "asset_dependencies": builder.dependencies,
                "dormant_source_fields": builder.dormant, "source_content": content, "source_config": copy.deepcopy(raw.get("config", {})),
                "relationships": builder.relationships,
                "relation": record["relations"][0], "time_scale": record.get("time_scale")})
            if fid == "gantt" and not content["tasks"]:
                report["pages"][-1]["empty_state"] = {"tasks": 0, "meaning": "date axis only; no task or progress fact invented",
                    "original_before_constraint": "legacy content.tasks minItems=1 rejects its own empty prototype"}
        author["brief"]["template_design_usage"] = usage
        validate_document(author)
        from presentation_preflight import preflight_document
        report["preflight"] = preflight_document(author, template_root=template_root, tokens=tokens,
                                                 asset_root=asset_root, source_root=source_root)
        source_snapshot.stable()
        report["valid"] = report["preflight"]["valid"]
        if not report["valid"]:
            hint = ""
            if any(p.get("design_id") == "design.cover/split" for p in report.get("pages", [])):
                hint = " (design.cover/split: keep topic <= 28 CJK chars and use intuitive hero_title + eyebrow aliases)"
            raise TemplateDesignError(f"derived design exceeds a measured geometry or rendering constraint{hint}", report)
        return author, report
    except TemplateDesignError:
        raise
    except (ValueError, TypeError, KeyError, OSError) as exc:
        report["error"] = str(exc)
        raise TemplateDesignError(str(exc), report) from exc


def instantiate_template_design_block(request, *, template_root=DEFAULT_TEMPLATE, tokens=None,
                                      profile="report-14pt", asset_root=None):
    """Return a geometry-free grid block; its parent supplies the actual width.

    This validates the original content contract, not fit in an unknown parent.
    Feed the returned block to a grid-compose group, then run computed build.
    """
    report = {"design_block_version": VERSION, "valid": False, "geometry": "not_measured_parent_width",
              "visual_acceptance": "not_assessed", "scope": "original content contract and reusable body declaration"}
    try:
        if not isinstance(request, dict) or request.get("design_block_version") != VERSION:
            raise TemplateInputError("design_block_version must be 0.1")
        if type(request.get("include_heading", True)) is not bool:
            raise TemplateInputError("include_heading must be boolean")
        identifier = request["id"]
        root, catalog, _ = load_template(template_root, tokens or profile_path(profile))
        record = template_design_catalog(request["design"], template_root=template_root)
        fid, vid = record["family"], record["variant"]
        content = copy.deepcopy(request["content"])
        facts = evaluate_facts({"facts": copy.deepcopy(request.get("facts", {}))})
        normalized = _normalized_design(identifier, fid, vid, content, request.get("config", {}), facts, catalog, root)
        palette_id = request.get("brief", {}).get("palette_id", "classic")
        categorical = request.get("palette_categorical")
        if not (isinstance(categorical, list) and categorical):
            categorical = describe_palette(palette_id)["categorical"]
        builder = _Page({"id": identifier}, normalized["content"] if fid == "gantt" else content,
            normalized["config"], catalog["families"][fid]["variants"][vid], categorical, asset_root, root)
        subtree, _ = _design_layout(builder, fid, vid, content, include_heading=request.get("include_heading", True))
        provenance = builder.provenance(record, content, request.get("config", {}))
        subtree["metadata"] = {"template_design_source": provenance}
        subtree.pop("id")
        block = {"id": identifier, "layout": subtree}
        report.update(valid=True, design_id=record["id"], source_id=record["source_id"], capacity=record["capacity"],
            source_content=content, mappings=builder.mappings, relationships=builder.relationships,
            asset_dependencies=builder.dependencies, dormant_source_fields=builder.dormant,
            design_profile=profile_identity(profile), palette_id=palette_id,
            facts=copy.deepcopy(request.get("facts", {})),
            next_step="Insert block into a grid-compose group; preserve declared facts in that request; measure at actual parent width.")
        return block, report
    except (ValueError, TypeError, KeyError, OSError) as exc:
        report["error"] = str(exc)
        raise TemplateDesignError(str(exc), report) from exc
