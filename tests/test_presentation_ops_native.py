"""Self-contained native object, dependency and byte-preservation checks."""
from __future__ import annotations

from io import BytesIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED
import zlib

SCRIPTS = Path(__file__).resolve().parents[1] / "skill-src/how-to-report/scripts"
sys.path.insert(0, str(SCRIPTS))
import presentation_native as native
from presentation_native import A, CT, MC, P, R, REL
from presentation_ops_common import OpsError, OBJECT_FIELDS
import presentation_ops_native as adapter

SLIDE = "ppt/slides/slide2.xml"
RELS = "ppt/slides/_rels/slide2.xml.rels"
LAYOUT = "ppt/slideLayouts/layout.xml"
MASTER = "ppt/slideMasters/master.xml"
CHART = "ppt/charts/chart.xml"
WORKBOOK = "ppt/embeddings/data.xlsx"
NS = (f'xmlns:p="{P}" xmlns:a="{A}" xmlns:r="{R}" xmlns:mc="{MC}" '
      'xmlns:x="urn:fixture" xmlns:p14="http://schemas.microsoft.com/office/powerpoint/2010/main"')
XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n'
MEDIA = "http://schemas.microsoft.com/office/2007/relationships/media"


def relationships(*links):
    rows = []
    for rid, kind, target, *mode in links:
        uri = kind if ":" in kind else f"{R}/{kind}"
        external = ' TargetMode="External"' if mode else ""
        rows.append(f'<Relationship Id="{rid}" Type="{uri}" Target="{target}"{external}/>')
    return (f'<Relationships xmlns="{REL}">' + "".join(rows) + "</Relationships>").encode()


def shape(number, name, text="待处理", *, flags="", locks="", body=None):
    if body is None:
        body = f'<a:r><a:t>{text}</a:t></a:r>'
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{number}" name="{name}" {flags}/>'
            f'<p:cNvSpPr>{locks}</p:cNvSpPr><p:nvPr/></p:nvSpPr><p:spPr/>'
            f'<p:txBody><a:bodyPr/><a:p>{body}</a:p></p:txBody></p:sp>')


def group(number, contents, flags="", locks=""):
    return (f'<p:grpSp><p:nvGrpSpPr><p:cNvPr id="{number}" name="组" {flags}/>'
            f'<p:cNvGrpSpPr>{locks}</p:cNvGrpSpPr><p:nvPr/></p:nvGrpSpPr>'
            f'<p:grpSpPr/>{contents}</p:grpSp>')


def tree(contents, kind="sld", attrs="", extra=""):
    return (XML + f'<p:{kind} {NS} {attrs}><p:cSld><p:spTree><p:nvGrpSpPr>'
            '<p:cNvPr id="1" name="root"/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
            f'<p:grpSpPr/>{contents}</p:spTree></p:cSld>{extra}</p:{kind}>').encode()


def fixture(*, target=None, tail="", attrs="", extra=""):
    target = shape(2, "同名") if target is None else target
    chart = ('<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="4" name="图表"/>'
             '<p:cNvGraphicFramePr/><p:nvPr/></p:nvGraphicFramePr>'
             '<a:graphic><a:graphicData><c:chart xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" '
             'r:id="chart"/></a:graphicData></a:graphic></p:graphicFrame>')
    return {
        "[Content_Types].xml": (f'<Types xmlns="{CT}"><Default Extension="xml" ContentType="application/xml"/>'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xlsx" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"/>'
            '<Default Extension="wav" ContentType="audio/wav"/><Default Extension="png" ContentType="image/png"/>'
            '</Types>').encode(),
        "_rels/.rels": relationships(("main", "officeDocument", "ppt/presentation.xml")),
        "ppt/presentation.xml": (f'<p:presentation {NS}><p:sldIdLst><p:sldId id="256" r:id="a"/>'
            '<p:sldId id="257" r:id="b"/></p:sldIdLst></p:presentation>').encode(),
        "ppt/_rels/presentation.xml.rels": relationships(("a", "slide", "slides/slide1.xml"),
                                                         ("b", "slide", "slides/slide2.xml")),
        "ppt/slides/slide1.xml": tree(shape(2, "同名")),
        "ppt/slides/_rels/slide1.xml.rels": relationships(("layout", "slideLayout", "../slideLayouts/layout.xml")),
        SLIDE: tree(target + shape(3, "页眉", "保留") + chart + tail, attrs=attrs, extra=extra),
        RELS: relationships(("layout", "slideLayout", "../slideLayouts/layout.xml"),
                            ("chart", "chart", "../charts/chart.xml"),
                            ("link", "hyperlink", "https://example.invalid/", True)),
        LAYOUT: tree(shape(35, "版式"), "sldLayout"),
        "ppt/slideLayouts/_rels/layout.xml.rels": relationships(("master", "slideMaster", "../slideMasters/master.xml")),
        MASTER: tree(shape(35, "母版"), "sldMaster"),
        "ppt/slideMasters/unused.xml": tree(shape(35, "无关母版"), "sldMaster"),
        CHART: (f'<c:chartSpace xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" '
                f'xmlns:r="{R}"><c:chart/><c:externalData r:id="sheet"/></c:chartSpace>').encode(),
        "ppt/charts/_rels/chart.xml.rels": relationships(("sheet", "package", "../embeddings/data.xlsx")),
        WORKBOOK: b"fixture opaque workbook bytes",
    }


def package(parts):
    stream = BytesIO()
    with ZipFile(stream, "w", compression=ZIP_DEFLATED) as archive:
        for part, payload in parts.items():
            archive.writestr(part, payload)
        archive.comment = b"keep"
    return stream.getvalue()


def unpack(data):
    with ZipFile(BytesIO(data)) as archive:
        return {part: archive.read(part) for part in archive.namelist()}


def select(index, native_id, page=2):
    obj, = [record for record in index["objects"] if record["page"] == page
            and record["scope"] == "slide" and record["native_id"] == str(native_id)]
    return obj


def operation(obj, text="已关闭", position=0):
    run = obj["runs"][position]
    return {"op": "text.run", "object_id": obj["object_id"], "run_id": run["run_id"],
            "expected_text": run["text"], "text": text}


class NativeProjectionTests(unittest.TestCase):
    def test_tree_root_hiding_and_locks_are_local_to_the_layer(self):
        parts = fixture(tail=group(5, shape(6, "子项")))
        parts[SLIDE] = parts[SLIDE].replace(b'name="root"', b'name="root" hidden="true"')
        data = package(parts)
        index = adapter.inspect_bytes(data, "A")
        leaf = select(index, 6)
        self.assertEqual(leaf["hidden_by"], [SLIDE])
        self.assertTrue(leaf["effective_hidden"])
        self.assertFalse(leaf["hidden"])
        self.assertTrue(leaf["editable"])
        self.assertFalse(any(o["effective_hidden"] for o in index["objects"] if o["part"] != SLIDE))
        edited, _ = adapter.edit_bytes(data, "A", [operation(leaf)], [], {})
        self.assertTrue(select(adapter.inspect_bytes(edited, "A"), 6)["effective_hidden"])
        parts[SLIDE] = parts[SLIDE].replace(
            b"<p:cNvGrpSpPr/>", b'<p:cNvGrpSpPr><a:grpSpLocks noSelect="1"/></p:cNvGrpSpPr>')
        locked = package(parts)
        index = adapter.inspect_bytes(locked, "A")
        self.assertEqual(select(index, 6)["locks"], [{"source": SLIDE, "attribute": "noSelect"}])
        self.assertFalse(select(index, 2)["runs"][0]["editable"])
        self.assertTrue(select(index, 2, page=1)["editable"])
        with self.assertRaises(OpsError) as caught:
            adapter.edit_bytes(locked, "A", [operation(leaf)], [], {})
        self.assertEqual(caught.exception.reason, "native_lock")

    def test_addresses_are_scoped_and_hierarchy_uses_local_indices(self):
        nested = group(5, group(6, shape(7, "内层") + shape(8, "同级")) + shape(9, "外层"), 'hidden="1"')
        data = package(fixture(tail=shape(35, "本页") + nested, attrs='showMasterSp="0"'))
        index = adapter.inspect_bytes(data, "A")
        json.dumps(index, allow_nan=False)
        self.assertEqual(index, adapter.inspect_bytes(data, "A"))
        pages = index["pages"]
        self.assertEqual([p["native_id"] for p in pages], ["256", "257"])
        self.assertEqual([p["relationship_id"] for p in pages], ["a", "b"])
        self.assertEqual([p["page"] for p in pages], [1, 2])
        objects = index["objects"]
        self.assertEqual(len({o["object_id"] for o in objects}), len(objects))
        self.assertTrue(all(set(OBJECT_FIELDS) <= set(o) for o in objects))
        self.assertEqual([o["page"] for o in objects if o["name"] == "同名"], [1, 2])
        self.assertFalse(any(o["name"] == "无关母版" for o in objects))
        repeated = {o["scope"]: o for o in objects if o["page"] == 2 and o["native_id"] == "35"}
        self.assertEqual(set(repeated), {"slide", "slideLayout", "slideMaster"})
        for scope, obj in repeated.items():
            self.assertEqual(obj["inherited"], scope != "slide")
            self.assertEqual(obj["effective_hidden"], obj["inherited"])
            self.assertEqual(obj["editable"], not obj["inherited"])
        outer, inner, leaf, sibling, peer = [select(index, i) for i in range(5, 10)]
        self.assertEqual([o["sibling_index"] for o in (outer, inner, leaf, sibling, peer)], [4, 0, 0, 1, 1])
        self.assertEqual(leaf["ancestor_ids"], [outer["object_id"], inner["object_id"]])
        self.assertEqual(leaf["parent_id"], inner["object_id"])
        self.assertEqual(leaf["hidden_by"], [outer["object_id"]])
        self.assertTrue(leaf["effective_hidden"])
        self.assertFalse(leaf["hidden"])
        self.assertNotEqual(leaf["object_id"], select(adapter.inspect_bytes(data, "B"), 7)["object_id"])

    def test_branch_and_ole_representations_never_bind_as_plain_text(self):
        branches = ('<mc:AlternateContent><mc:Choice Requires="x">' + group(7, shape(8, "候选"))
                    + '</mc:Choice><mc:Fallback>' + group(7, shape(8, "回退"))
                    + '</mc:Fallback></mc:AlternateContent>')
        ole = ('<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="9" name="OLE"/>'
               '<p:cNvGraphicFramePr/><p:nvPr/></p:nvGraphicFramePr><a:graphic><a:graphicData>'
               '<p:oleObj><p:pic><p:nvPicPr><p:cNvPr id="9" name="预览"/></p:nvPicPr></p:pic>'
               '</p:oleObj></a:graphicData></a:graphic></p:graphicFrame>')
        data = package(fixture(tail=branches + ole))
        objects = adapter.inspect_bytes(data, "A")["objects"]
        self.assertEqual([o["name"] for o in objects if o["native_id"] == "9"], ["OLE"])
        groups = [o for o in objects if o["native_id"] == "7"]
        for i, leaf in enumerate(o for o in objects if o["native_id"] == "8"):
            self.assertEqual(leaf["parent_id"], groups[i]["object_id"])
            self.assertEqual(leaf["conditional_branches"][0]["kind"], ["Choice", "Fallback"][i])
            self.assertFalse(leaf["runs"][0]["editable"])
            with self.assertRaises(OpsError) as caught:
                adapter.edit_bytes(data, "A", [operation(leaf)], [], {})
            self.assertEqual(caught.exception.status, "UNSUPPORTED")

    def test_reordered_object_identity_but_new_parent_does_not_match(self):
        old = package(fixture(tail=shape(6, "同级") + group(7, shape(8, "内层"))))
        new = package(fixture(tail=group(7, shape(8, "内层")) + shape(6, "同级")))
        moved = package(fixture(tail=group(9, shape(8, "内层"))))
        leaf = select(adapter.inspect_bytes(old, "A"), 8)
        after = select(adapter.inspect_bytes(new, "A"), 8)
        self.assertEqual(leaf["object_id"], after["object_id"])
        self.assertNotEqual(leaf["binding"], after["binding"])
        with self.assertRaises(OpsError) as caught:
            adapter.edit_bytes(moved, "A", [operation(leaf)], [], {})
        self.assertEqual(caught.exception.status, "CONFLICT")

    def test_multiple_children_in_a_branch_and_cross_branch_target_coverage(self):
        choices = ('<mc:AlternateContent><mc:Choice Requires="x">' + shape(6, "一") + shape(7, "二")
                   + '</mc:Choice><mc:Fallback>' + shape(6, "回退") + '</mc:Fallback></mc:AlternateContent>')
        timing = '<p:timing><p:spTgt spid="6"/></p:timing>'
        data = package(fixture(tail=choices + shape(8, "尾"), extra=timing))
        index = adapter.inspect_bytes(data, "A")
        conditional = [o for o in index["objects"] if o["conditional_branches"]]
        self.assertEqual([o["sibling_index"] for o in conditional], [3, 3, 3])
        self.assertEqual([o["conditional_branches"][0]["sibling_index"] for o in conditional], [0, 1, 0])
        self.assertEqual(select(index, 8)["sibling_index"], 4)
        candidate, _ = adapter.edit_bytes(data, "A", [operation(select(index, 2))], [], {})
        self.assertIn(choices.encode(), unpack(candidate)[SLIDE])
        # Native ID 7 exists only in "Choice" and cannot satisfy a global reference.
        broken = package(fixture(tail=choices, extra=timing.replace('"6"', '"7"')))
        with self.assertRaises(OpsError) as caught:
            adapter.inspect_bytes(broken, "A")
        self.assertEqual(caught.exception.reason, "invalid_animation_target")

    def test_layout_hides_only_master_and_placeholders_keep_native_origin(self):
        placeholder = shape(6, "页号").replace("<p:nvPr/>", '<p:nvPr><p:ph idx="7"/></p:nvPr>')
        parts = fixture(tail=placeholder)
        parts[LAYOUT] = tree(shape(35, "版式"), "sldLayout", attrs='showMasterSp="false"')
        data = package(parts)
        index = adapter.inspect_bytes(data, "A")
        layers = {o["scope"]: o for o in index["objects"] if o["page"] == 2 and o["native_id"] == "35"}
        self.assertEqual(layers["slideMaster"]["hidden_by"], [LAYOUT])
        self.assertFalse(layers["slideLayout"]["effective_hidden"])
        self.assertEqual(select(index, 6)["placeholder"], {"idx": "7"})
        self.assertEqual(select(index, 6)["edit_reason"], "unresolved_placeholder")
        for obj in (*layers.values(), select(index, 6)):
            with self.assertRaises(OpsError) as caught:
                adapter.edit_bytes(data, "A", [operation(obj)], [], {})
            self.assertEqual(caught.exception.status, "UNSUPPORTED")


class NativeEditingTests(unittest.TestCase):
    def test_exact_delta_readback_and_protected_closure(self):
        parts = fixture(tail=shape(5, "另一个"))
        data = package(parts)
        index = adapter.inspect_bytes(data, "A")
        target = select(index, 2)
        protection = [{"page_id": index["pages"][0]["page_id"]},
                      {"object_id": select(index, 3)["object_id"]},
                      {"object_id": select(index, 4)["object_id"], "include_dependencies": True}]
        args = (data, "A", [operation(target)], protection, {"editable_as": "native_text", "allow_loss": False})
        candidate, result = adapter.edit_bytes(*args)
        self.assertEqual(adapter.edit_bytes(*args), (candidate, result))
        self.assertEqual(unpack(data), parts)
        expected = {**parts, SLIDE: parts[SLIDE].replace("待处理".encode(), "已关闭".encode(), 1)}
        self.assertEqual(unpack(candidate), expected)
        self.assertEqual(result["changed_ids"], [target["object_id"]])
        self.assertEqual(result["changed_parts"], [SLIDE])
        self.assertEqual(result["part_delta"], [{"part": SLIDE, "before_sha256": native._hash(parts[SLIDE]),
                                                 "after_sha256": native._hash(expected[SLIDE])}])
        self.assertEqual(set(result["read_set"]["protected_parts"]), {"ppt/slides/slide1.xml", CHART, WORKBOOK})
        self.assertEqual(result["checks"]["visibility"], "not_measured")
        self.assertEqual(result["checks"]["office"], "not_run")
        with ZipFile(BytesIO(candidate)) as archive:
            self.assertEqual(archive.comment, b"keep")
        after = adapter.inspect_bytes(candidate, "A")
        self.assertEqual(after["relationships"], index["relationships"])
        self.assertEqual(after["pages"], index["pages"])
        edited = select(after, 2)
        self.assertEqual(edited["runs"][0]["run_id"], target["runs"][0]["run_id"])
        self.assertEqual(edited["runs"][0]["text"], "已关闭")
        self.assertEqual(select(after, 2, page=1)["runs"][0]["text"], "待处理")
        original, no_change = adapter.edit_bytes(candidate, "A", [operation(edited)], protection, {})
        self.assertEqual(original, candidate)
        self.assertEqual(no_change["changed_parts"], [])
        self.assertEqual(no_change["changed_ids"], [])
        self.assertEqual(no_change["part_delta"], [])

    def test_batch_preserves_link_format_and_other_runs_all_encodings(self):
        body = ('<a:r><a:rPr b="1"><a:hlinkClick r:id="link"/></a:rPr>'
                '<a:t xml:space="preserve"> A &amp; B </a:t></a:r>'
                '<!--保留--><a:r><a:rPr sz="1200"/><a:t>第二</a:t></a:r>'
                '<a:fld id="x" type="slidenum"><a:t>123</a:t></a:fld>'
                '<a:r><a:t>第二</a:t></a:r><a:r><a:t/></a:r>')
        parts = fixture(target=shape(2, "目标", body=body))
        xml = parts[SLIDE].decode()
        for encoding, start in (("utf-8", b""), ("utf-8", b"\xef\xbb\xbf"),
                                ("utf-16-le", b"\xff\xfe"), ("utf-16-be", b"\xfe\xff")):
            with self.subTest(encoding=encoding, start=start):
                source = xml if encoding == "utf-8" else xml.replace("UTF-8", "UTF-16")
                data = package({**parts, SLIDE: start + source.encode(encoding)})
                target = select(adapter.inspect_bytes(data, "A"), 2)
                self.assertEqual(target["relationship_ids"], ["link"])
                self.assertEqual([run["editable"] for run in target["runs"]], [True, True, False, True, True])
                operations = [operation(target, ' <&> "🧩" '), operation(target, "", 1), operation(target, "值", 4)]
                edited, _ = adapter.edit_bytes(data, "A", operations, [], {})
                wanted = (source.replace(" A &amp; B ", ' &lt;&amp;&gt; "🧩" ')
                          .replace("第二", "", 1).replace("<a:t/>", "<a:t>值</a:t>"))
                self.assertEqual(unpack(edited)[SLIDE], start + wanted.encode(encoding))
                output = select(adapter.inspect_bytes(edited, "A"), 2)
                self.assertEqual([r["text"] for r in output["runs"]], [' <&> "🧩" ', "", "123", "第二", "值"])
                self.assertEqual([r["run_id"] for r in output["runs"]], [r["run_id"] for r in target["runs"]])
                with self.assertRaises(OpsError) as caught:
                    adapter.edit_bytes(data, "A", [operation(target, "不改", 2)], [], {})
                self.assertEqual(caught.exception.status, "UNSUPPORTED")

    def test_batch_fails_at_exact_binding(self):
        target = shape(2, "目标", body='<a:r><a:t>一</a:t></a:r><a:r><a:t>二</a:t></a:r>')
        data = package(fixture(target=target, tail=shape(6, "锁", locks='<a:spLocks noTextEdit="1"/>')))
        index = adapter.inspect_bytes(data, "A")
        obj = select(index, 2)
        good = operation(obj, "新值")
        second = operation(obj, "新二", 1)
        cases = [
            ({**second, "run_id": "unknown"}, "CONFLICT", "unknown_run"),
            ({**second, "object_id": "deleted"}, "CONFLICT", "unknown_object"),
            ({**second, "expected_text": "过期"}, "CONFLICT", "expected_text_mismatch"),
            ({**second, "op": "move"}, "UNSUPPORTED", "unsupported_operation"),
            ({**second, "binding": [0]}, "UNSUPPORTED", "unsupported_operation"),
            (good, "INVALID_INPUT", "duplicate_run"),
            (operation(select(index, 6)), "CONFLICT", "native_lock"),
            (operation(select(index, 3)), "UNSUPPORTED", "multiple_text_objects"),
            ({**second, "text": "坏\x08"}, "INVALID_INPUT", "invalid_xml_character"),
            ({**second, "text": "坏\udfff"}, "INVALID_INPUT", "invalid_xml_character"),
            ({**second, "text": "跨\n段"}, "UNSUPPORTED", "structured_text"),
        ]
        for bad, status, reason in cases:
            with self.subTest(reason=reason):
                with self.assertRaises(OpsError) as caught:
                    adapter.edit_bytes(data, "A", [good, bad], [], {})
                error = caught.exception
                self.assertEqual((error.status, error.reason), (status, reason))
                self.assertEqual(error.details["index"], 1)
                self.assertEqual(error.details["object_id"], bad["object_id"])
        self.assertEqual(index, adapter.inspect_bytes(data, "A"))

    def test_native_locks_are_scoped_and_cannot_be_bypassed(self):
        tail = (group(5, shape(6, "子项"), locks='<a:grpSpLocks noSelect="true"/>')
                + shape(7, "单项锁", locks='<a:spLocks noTextEdit="true"/>')
                + shape(8, "只锁移动", locks='<a:spLocks noMove="1" noTextEdit="0"/>'))
        parts = fixture(tail=tail)
        data = package(parts)
        index = adapter.inspect_bytes(data, "A")
        for i in (6, 7):
            obj = select(index, i)
            self.assertTrue(obj["locked"])
            self.assertFalse(obj["runs"][0]["editable"])
            with self.assertRaises(OpsError) as caught:
                adapter.edit_bytes(data, "A", [operation(obj)], [], {})
            self.assertEqual(caught.exception.reason, "native_lock")
        self.assertEqual(select(index, 6)["locks"][0]["source"], select(index, 5)["object_id"])
        self.assertTrue(select(index, 8)["editable"])
        adapter.edit_bytes(data, "A", [operation(select(index, 8))], [], {})
        parts["ppt/presentation.xml"] = parts["ppt/presentation.xml"].replace(
            b"</p:presentation>", b"<p:modifyVerifier/></p:presentation>")
        locked = package(parts)
        self.assertTrue(select(adapter.inspect_bytes(locked, "A"), 2)["locked"])
        with self.assertRaises(OpsError) as caught:
            adapter.edit_bytes(locked, "A", [operation(select(index, 2))], [], {})
        self.assertEqual(caught.exception.reason, "native_lock")

    def test_protect_page_object_group_and_connector_dependencies(self):
        connector = ('<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="8" name="连接"/>'
                     '<p:cNvCxnSpPr><a:stCxn id="6" idx="1"/><a:endCxn id="7" idx="2"/>'
                     '</p:cNvCxnSpPr><p:nvPr/></p:nvCxnSpPr><p:spPr/></p:cxnSp>')
        tail = group(5, shape(6, "始") + shape(7, "终") + connector)
        data = package(fixture(tail=tail))
        index = adapter.inspect_bytes(data, "A")
        leaf = select(index, 6)
        protections = [{"object_id": leaf["object_id"]}, {"page_id": leaf["page_id"]},
                       {"object_id": select(index, 5)["object_id"]},
                       {"object_id": select(index, 8)["object_id"], "include_dependencies": True}]
        for item in protections:
            with self.subTest(protect=item), self.assertRaises(OpsError) as caught:
                adapter.edit_bytes(data, "A", [operation(leaf)], [item], {})
            self.assertEqual(caught.exception.reason, "protected_target")
        with self.assertRaises(OpsError) as caught:
            adapter.edit_bytes(data, "A", [operation(leaf)], [{"page_id": "missing"}], {})
        self.assertEqual(caught.exception.reason, "unknown_protection")
        candidate, _ = adapter.edit_bytes(data, "A", [operation(leaf)],
                                          [{"object_id": select(index, 8)["object_id"]}], {})
        output = adapter.inspect_bytes(candidate, "A")
        self.assertEqual(select(index, 8), select(output, 8))
        self.assertEqual(select(index, 7), select(output, 7))

    def test_reimport_catches_bad_writer_wrong_shape_and_unexpected_package_change(self):
        parts = fixture(tail=shape(5, "同文"))
        data = package(parts)
        edit = operation(select(adapter.inspect_bytes(data, "A"), 2))
        for value in (parts[SLIDE], parts[SLIDE].replace("待处理".encode(), "已关闭".encode()),
                      parts[SLIDE].replace(b'<p:spPr/>', b'<p:spPr foo="1"/>')):
            with self.subTest(size=len(value)), patch.object(adapter, "_replace_text", return_value=value):
                with self.assertRaises(OpsError) as caught:
                    adapter.edit_bytes(data, "A", [edit], [], {})
                self.assertEqual(caught.exception.reason, "unexpected_xml_change")
        for part in (SLIDE, WORKBOOK):
            altered = dict(parts)
            if part == WORKBOOK:
                altered[SLIDE] = altered[SLIDE].replace("待处理".encode(), "已关闭".encode(), 1)
                altered[WORKBOOK] = b"modified"
            with self.subTest(part=part), patch.object(adapter, "_candidate", return_value=package(altered)):
                with self.assertRaises(OpsError) as caught:
                    adapter.edit_bytes(data, "A", [edit], [], {})
                self.assertEqual(caught.exception.reason, "unexpected_part_change")
                self.assertEqual(caught.exception.details["part"], part)

    def test_legacy_snapshot_is_deterministic_and_rechecks_configuration(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "example.pptx"
            source.write_bytes(package(fixture()))
            old = Path(folder) / "legacy"
            native.extract_native_project(source, old)
            source.unlink()
            data, report = adapter.legacy_snapshot(old)
            self.assertEqual(adapter.legacy_snapshot(old / "native-project.json"), (data, report))
            self.assertEqual(len(adapter.inspect_bytes(data, "A")["pages"]), 2)
            preloaded = native._load_project(old)
            manifest = old / "native-project.json"
            manifest.write_bytes(manifest.read_bytes() + b"\n")
            with patch.object(native, "_load_project", return_value=preloaded):
                with self.assertRaises(OpsError) as caught:
                    adapter.legacy_snapshot(old)
            self.assertEqual(caught.exception.reason, "legacy_snapshot_changed")


def media_fixture():
    click = '<a:hlinkClick action="ppaction://media" r:id=""/>'
    picture = (f'<p:pic><p:nvPicPr><p:cNvPr id="10" name="声音">{click}</p:cNvPr>'
               '<p:cNvPicPr/><p:nvPr><a:audioFile r:link="sound"/><p:extLst><p:ext uri="media">'
               '<p14:media r:embed="media"/></p:ext></p:extLst></p:nvPr></p:nvPicPr>'
               '<p:blipFill><a:blip r:embed="image"/></p:blipFill><p:spPr/></p:pic>')
    timing = ('<p:timing><p:tnLst><p:par><p:cTn id="1"><p:childTnLst><p:audio>'
              '<p:cMediaNode><p:cTn id="2"><p:stCondLst><p:cond><p:tn val="1"/></p:cond></p:stCondLst>'
              '</p:cTn><p:tgtEl><p:spTgt spid="10"/></p:tgtEl></p:cMediaNode></p:audio>'
              '<p:set><p:cBhvr><p:cTn id="3"/><p:tgtEl><p:spTgt spid="2"/></p:tgtEl>'
              '</p:cBhvr></p:set></p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>'
              '<p:extLst><p:ext uri="opaque"><x:opaque value="preserve"/></p:ext></p:extLst>')
    parts = fixture(tail=picture, extra=timing)
    additions = relationships(("sound", "audio", "../media/audio.wav"),
                              ("media", MEDIA, "../media/audio.wav"),
                              ("image", "image", "../media/pixel.png"))
    parts[RELS] = parts[RELS].replace(b"</Relationships>", additions.split(b">", 1)[1])
    parts["ppt/media/audio.wav"] = b"opaque sound bytes, no playback claim"

    def chunk(name, value):
        checksum = zlib.crc32(name + value).to_bytes(4, "big")
        return len(value).to_bytes(4, "big") + name + value + checksum

    header = b"\0\0\0\1\0\0\0\1\x08\x02\0\0\0"
    parts["ppt/media/pixel.png"] = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
                                   + chunk(b"IDAT", zlib.compress(b"\0\xff\xff\xff")) + chunk(b"IEND", b""))
    return parts


class PackageChecks(unittest.TestCase):
    def test_valid_empty_media_click_and_control_preserve_actual_links(self):
        parts = media_fixture()
        for blank in (True, False):
            with self.subTest(blank=blank):
                xml = parts[SLIDE] if blank else parts[SLIDE].replace(b' r:id=""', b'')
                data = package({**parts, SLIDE: xml})
                index = adapter.inspect_bytes(data, "A")
                self.assertEqual(index["checks"]["empty_media_markers"], int(blank))
                self.assertEqual(index["pages"][1]["animation_targets"], ["10", "2"])
                self.assertEqual(select(index, 10)["relationship_ids"], ["image", "media", "sound"])
                opaque = {e["part"]: e for e in index["opaque_parts"]}
                self.assertIn("urn:fixture", opaque[SLIDE]["namespaces"])
                self.assertIn("ppt/media/audio.wav", opaque)
                self.assertIn(WORKBOOK, opaque)
                edited, _ = adapter.edit_bytes(data, "A", [operation(select(index, 2))], [], {})
                output = unpack(edited)
                self.assertEqual(output, {**parts, SLIDE: xml.replace("待处理".encode(), "已关闭".encode())})
                reloaded = ET.fromstring(output[SLIDE])
                self.assertEqual(reloaded.find(f".//{{{A}}}hlinkClick").get(f"{{{R}}}id"), "" if blank else None)
                self.assertEqual(reloaded.find(".//{urn:fixture}opaque").get("value"), "preserve")

    def test_broken_relationships_markers_assets_and_animation_targets(self):
        parts = media_fixture()
        for name, old, changed in (
            (SLIDE, b'spid="2"', b'spid="999"'),
            (SLIDE, b'spid="10"', b'spid="99"'),
            (SLIDE, b'spid="10"', b'spid="2"'),
            (SLIDE, b'<p:tn val="1"/>', b'<p:tn val="4"/>'),
            (SLIDE, b'<p:cTn id="2">', b'<p:cTn id="1">'),
            (SLIDE, b'ppaction://media', b'ppaction://unknown'),
            (SLIDE, b'r:id=""', b'r:id="unknown"'),
            (SLIDE, b'r:id=""', b'r:id="chart"'),
            (SLIDE, b'r:link="sound"', b'r:link="image"'),
            (SLIDE, b'r:embed="media"', b'r:embed="missing"'),
            (SLIDE, b'r:embed="image"', b'r:embed="media"'),
            (SLIDE, b'r:embed="image"', b''),
            (SLIDE, b'r:id="chart"', b'r:id="link"'),
            (SLIDE, b'r:id="chart"', b''),
            (CHART, b'r:id="sheet"', b''),
            (RELS, b'Id="image"', b'Id="media"'),
            (RELS, b'../media/audio.wav', b'../media/gone.wav'),
            (RELS, b'../media/audio.wav', b'../slides/slide2.xml'),
            (RELS, b'../media/pixel.png', b'../media/audio.wav'),
            (RELS, b'Id="layout"', b'Id="layout" TargetMode="External"'),
            ("ppt/charts/_rels/chart.xml.rels", b'../embeddings/data.xlsx', b'../slides/slide2.xml'),
            (RELS, b'../charts/chart.xml', b'../slides/slide1.xml'),
            (RELS, b'TargetMode="External"', b'TargetMode="Internal"'),
            ("ppt/media/pixel.png", b'IDAT', b'iDAT'),
        ):
            with self.subTest(name=name, old=old, changed=changed):
                self.assertIn(old, parts[name])
                broken = package({**parts, name: parts[name].replace(old, changed, 1)})
                with self.assertRaises(OpsError) as caught:
                    adapter.inspect_bytes(broken, "A")
                self.assertEqual(caught.exception.status, "VALIDATION_FAILED")
        invalid = fixture(tail=shape(5, "空动作", body='<a:r><a:rPr><a:hlinkClick '
                                      'r:id="" action="ppaction://media"/></a:rPr><a:t>坏</a:t></a:r>'))
        with self.assertRaises(OpsError) as caught:
            adapter.inspect_bytes(package(invalid), "A")
        self.assertEqual(caught.exception.reason, "unbound_media_action")

    def test_structural_ambiguity_and_invalid_xml(self):
        samples = [fixture(tail=shape(2, "重复")), fixture(tail=shape("02", "数字别名")),
                   fixture(tail='<mc:Choice Requires="x">' + shape(7, "无容器") + '</mc:Choice>'),
                   fixture(tail='<mc:AlternateContent>' + shape(7, "无分支") + '</mc:AlternateContent>'),
                   fixture(tail=shape(6, "坏锁", locks='<a:spLocks noTextEdit="enabled"/>')),
                   fixture(tail=shape(7, "坏隐藏", flags='hidden="False"'))]
        parts = fixture()
        for part, payload in (("ppt/presentation.xml", parts["ppt/presentation.xml"].replace(b"257", b"0256")),
                              (SLIDE, parts[SLIDE].replace(b"<p:sld ", b"<!DOCTYPE root><p:sld ")),
                              (SLIDE, parts[SLIDE].replace(b"<p:sld ", b"<x:sld ").replace(b"</p:sld>", b"</x:sld>")),
                              (SLIDE, parts[SLIDE].replace(b"<a:t>", b"<bad:t>")),
                              (SLIDE, parts[SLIDE].replace(b"p:nvSpPr", b"p:nvPicPr")),
                              (SLIDE, parts[SLIDE].replace(b'name="root"', b'name="root" hidden="bad"')),
                              ("../escape.xml", b"<outside/>"),
                              ("[Content_Types].xml", b"<Types/>"),
                              (RELS, parts[RELS].replace(b"<Relationships ", b"<Wrong ").replace(
                                  b"</Relationships>", b"</Wrong>"))):
            samples.append({**parts, part: payload})
        for i, invalid in enumerate(samples):
            with self.subTest(case=i):
                with self.assertRaises(OpsError) as caught:
                    adapter.inspect_bytes(package(invalid), "A")
                self.assertEqual(caught.exception.status, "VALIDATION_FAILED")

    def test_connector_site_bounds_for_rectangle_and_custom_geometry(self):
        connector = ('<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="8" name="连接"/>'
                     '<p:cNvCxnSpPr><a:stCxn id="6" idx="3"/></p:cNvCxnSpPr><p:nvPr/>'
                     '</p:nvCxnSpPr><p:spPr/></p:cxnSp>')
        for geometry, maximum in (('<a:prstGeom prst="rect"/>', 3),
                                  ('<a:custGeom><a:cxnLst><a:cxn/></a:cxnLst></a:custGeom>', 0)):
            with self.subTest(geometry=geometry):
                body = shape(6, "始").replace("<p:spPr/>", "<p:spPr>" + geometry + "</p:spPr>")
                parts = fixture(tail=group(5, body + connector.replace('idx="3"', f'idx="{maximum}"')))
                index = adapter.inspect_bytes(package(parts), "A")
                self.assertEqual(index["checks"]["connection_sites"], "pass")
                self.assertEqual(select(index, 8)["connections"][0]["site_check"], "pass")
                parts[SLIDE] = parts[SLIDE].replace(f'idx="{maximum}"'.encode(), b'idx="999"')
                with self.assertRaises(OpsError) as caught:
                    adapter.inspect_bytes(package(parts), "A")
                self.assertEqual(caught.exception.reason, "invalid_connection_site")
        for geometry in ("", "<a:custGeom><a:cxnLst/></a:custGeom>"):
            body = shape(6, "未知").replace("<p:spPr/>", "<p:spPr>" + geometry + "</p:spPr>")
            parts = fixture(tail=body + connector)
            index = adapter.inspect_bytes(package(parts), "A")
            self.assertEqual(index["checks"]["connection_sites"], "not_fully_verified")

    def test_text_range_animation_and_non_plain_runs_are_explicitly_read_only(self):
        timing = '<p:timing><p:spTgt spid="2"><p:txEl><p:charRg st="0" end="2"/></p:txEl></p:spTgt></p:timing>'
        tail = (shape(5, "字段", body='<a:fld type="slidenum"><a:t>1</a:t></a:fld>')
                + shape(6, "混合", body='<a:r><a:t>前<!--保留-->后</a:t></a:r>')
                + shape(7, "空白", body='<a:r><a:t><![CDATA[保留]]></a:t></a:r>')
                + shape(8, "同片段多值", body='<a:r><a:t>前</a:t><a:t>后</a:t></a:r>'))
        data = package(fixture(extra=timing, tail=tail))
        index = adapter.inspect_bytes(data, "A")
        for i in (2, 5, 6, 7, 8):
            obj = select(index, i)
            self.assertFalse(obj["editable"])
            self.assertTrue(obj["edit_reason"])
            with self.assertRaises(OpsError) as caught:
                adapter.edit_bytes(data, "A", [operation(obj)], [], {})
            self.assertEqual(caught.exception.status, "UNSUPPORTED")
