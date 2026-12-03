"""Check the exported pilot charts, native cells and notes against the frozen source."""
import argparse
from fractions import Fraction
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile


def require(condition, location):
    if not condition:
        raise ValueError("Pilot verification failed at " + location)


def words(element):
    return "".join(node.text or "" for node in element.findall(".//{*}t"))


def verify(directory):
    build = directory / "build"
    exported = json.loads((build / "validation/ppt-export.json").read_bytes())
    artifact = (directory / "pilot.pptx").read_bytes()
    artifact_hash = hashlib.sha256(artifact).hexdigest()
    require(exported["status"] == "pass" and exported["sha256"] == artifact_hash, "exported PPTX bytes")

    def checked_json(name):
        raw = (build / name).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == exported["checked_inputs"]["sources"][name], name)
        return json.loads(raw)

    source_bytes = (directory / "source.json").read_bytes()
    source = json.loads(source_bytes)
    diagnostics = checked_json("content-diagnostics.json")
    rev, scope, months = source["revision"], source["scope"], source["months"]
    source_hash = hashlib.sha256(source_bytes).hexdigest()
    dependencies = checked_json("inputs/sources/manifest.json")["bindings"][0]["closure"]["dependencies"]
    require(any(entry["target"] == {"id": "service-log", "revision": rev} and
                entry["bytes_sha256"] == source_hash for entry in dependencies), "frozen source hash")
    require(diagnostics["revision"] == rev and diagnostics["geometry_policy"] == "computed", "build revision")
    rates = [Fraction(100 * row["late"], row["accepted"]) for row in months]
    delta = rates[1] - rates[0]
    trend = "持平"
    if delta:
        direction = "上升" if delta > 0 else "下降"
        trend = f"{direction}{float(abs(delta)):.1f}个百分点"
    comparison = f"{scope}5月超时率较4月{trend}"
    denominator = f"{scope}5月超时率按当月受理的{months[1]['accepted']}单核算"
    headlines = [comparison, denominator]
    table_rows = [[row["month"], str(row["accepted"]), str(row["late"]), f"{float(rate):.1f}%"]
                  for row, rate in zip(months, rates)]
    notes = []
    with ZipFile(BytesIO(artifact)) as deck:
        def xml(name):
            return ET.fromstring(deck.read(name))

        require(len(xml("ppt/presentation.xml").findall(".//{*}sldId")) == 2, "slide count")
        for index, heading in enumerate(headlines, start=1):
            slide = xml(f"ppt/slides/slide{index}.xml")
            copy = [words(shape) for shape in slide.findall(".//{*}sp")]
            require(heading in copy and comparison in copy and source["qualification"] in copy, f"slide {index} wording")
            contract = diagnostics["pages"][index - 1]["message_contract"]
            for msg in contract["messages"]:
                binding = msg["semantic_ref"]
                require(msg["text"] in copy and msg["semantic"]["status"] == "bytes_verified" and
                        all(r["revision"] == rev for r in binding.values()), f"slide {index} {msg['node_id']}")
            notes.append(words(xml(f"ppt/notesSlides/notesSlide{index}.xml")))
            require(comparison in notes[-1] and source["qualification"] in notes[-1] and
                    source["overdue"] in notes[-1], f"notes {index} scope and change")
            figures = re.findall(r"(\d+月)(\d+)单超时，受理(\d+)单，超时率(\d+\.\d+%)", notes[-1])
            require(figures == [(m, late, total, rate) for m, total, late, rate in table_rows],
                    f"notes {index} monthly figures")
        chart_parts = [p for p in deck.namelist() if re.fullmatch(r"ppt/charts/chart\d+\.xml", p)]
        require(len(chart_parts) == 1, "native chart count")
        chart = xml(chart_parts[0])
        series = chart.findall(".//{*}barChart/{*}ser")
        require(len(series) == 1, "bar series")
        categories = [v.text for v in series[0].findall("./{*}cat//{*}pt/{*}v")]
        values = [Fraction(v.text) for v in series[0].findall("./{*}val//{*}pt/{*}v")]
        require(categories == [row[0] for row in table_rows] and values == rates, "chart labels and values")
        workbook_parts = [p for p in deck.namelist() if p.startswith("ppt/embeddings/") and p.endswith(".xlsx")]
        require(len(workbook_parts) == 1, "embedded workbook")
        with ZipFile(BytesIO(deck.read(workbook_parts[0]))) as workbook:
            sheet = ET.fromstring(workbook.read("xl/worksheets/sheet1.xml"))
            cells = [sheet.findtext(f".//{{*}}c[@r='B{row}']/{{*}}v") for row in (2, 3)]
            require(all(cells) and [Fraction(v) for v in cells] == rates, "workbook B2:B3")
        tables = slide.findall(".//{*}tbl")
        require(len(tables) == 1, "finance native table")
        rows = [[words(c) for c in row.findall("./{*}tc")] for row in tables[0].findall("./{*}tr")]
        require(rows[1:] == table_rows, "finance monthly cells")
    return {"revision": rev, "pptx_sha256": artifact_hash,
            "source_sha256": source_hash,
            "headlines": headlines, "chart_rates_percent": [float(v) for v in values],
            "table_rows": rows[1:], "notes": notes,
            "scope": "Frozen sample figures, notes, visible messages and their exact source revisions"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(json.dumps(verify(parser.parse_args().directory), ensure_ascii=False, indent=2))
