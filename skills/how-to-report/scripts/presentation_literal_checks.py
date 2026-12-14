"""Compare visible values with the marks emitted by the computed UI renderers."""
from __future__ import annotations

import re
from bisect import bisect_right
from collections import defaultdict

_NUMBER = re.compile(r"[+\-−]?\d+(?:,\d{3})*(?:\.\d+)?(?:[eE][+\-]?\d+)?[%‰]?")
_TAG = re.compile(r"-([a-z]+)\d+-\d+$")


class Reading:
    """Disjoint matches, preferring whole marks over substrings in other labels."""

    def __init__(self, lines):
        self.text = "".join(lines)
        self.ends = [0]
        for line in lines:
            self.ends.append(self.ends[-1] + len(line))
        self.cuts = set(self.ends)

    def _number_at(self, i, j):
        # A generated chart tick, a larger quantity or two neighboring cells
        # must not manufacture the expected number by concatenation.
        if self.ends[bisect_right(self.ends, i)] < j:
            return False
        if i not in self.cuts and (self.text[i - 1].isdigit() or self.text[i - 1] in ".,+-−"):
            return False
        if j not in self.cuts:
            following = self.text[j]
            if following.isdigit():
                return False
            if following in ".," and j + 1 not in self.cuts and self.text[j + 1].isdigit():
                return False
        return True

    def consume(self, label):
        numeric = _NUMBER.fullmatch(label)
        pos, score = -1, -1
        i = self.text.find(label)
        while i >= 0:
            j = i + len(label)
            if not numeric or self._number_at(i, j):
                quality = int(i in self.cuts) + int(j in self.cuts)
                if quality > score:
                    pos, score = i, quality
                    if quality == 2:
                        break
            i = self.text.find(label, i + 1)
        if pos < 0:
            return False
        self.text = self.text[:pos] + "\0" * len(label) + self.text[pos + len(label):]
        return True


def _kpi(block, marks, required):
    bid = block["id"]
    if not any(re.fullmatch(r"k\d+-(?:val|label|note|delta)", name) for name in marks):
        return
    for i, _ in enumerate(block["items"]):
        path, key = f"{bid}.items[{i}].", f"k{i + 1}-"
        for attr in ("label", "note", "delta"):
            if path + attr in required and marks[key + attr] != required[path + attr]:
                yield path + attr
        value = required.get(path + "value")
        if value:
            unit = required.get(path + "unit", "")
            if marks[key + "val"] != value + unit:
                yield path + "value"
                if unit:
                    yield path + "unit"


def _table(block, lines):
    """Native table fallback uses ordered, anonymous text elements."""
    bid = block["id"]
    cells = [(f"{bid}.columns[{j}]", c) for j, c in enumerate(block["columns"])]
    for i, row in enumerate(block["rows"]):
        if not isinstance(row, list):
            return
        cells.extend((f"{bid}.rows[{i}][{j}]", c) for j, c in enumerate(row))
    if any(type(v) not in (str, float, int) for _, v in cells):
        return
    texts = [text for name, text in lines if name.startswith(bid + "#text-")]
    # A title or wrapped cell may add extra marks; the generic reader handles those.
    if len(cells) == len(texts):
        for (path, expected), observed in zip(cells, texts):
            if "".join(str(expected).split()) != observed:
                yield path


def _facets(block, body, required):
    """Each panel ends with its ordered value/category pairs, after the common scale."""
    prefix = block["id"]
    sequence = []
    for i, panel in enumerate(block["panels"]):
        path = f"{prefix}.panels[{i}]"
        sequence.append(path + ".title")
        if path + ".summary" in required:
            sequence.append(path + ".summary")
        labels = f"{path}.labels" if panel.get("labels") is not None else f"{prefix}.categories"
        for j, _ in enumerate(panel["values"]):
            sequence.append(f"{path}.values[{j}]")
            if f"{labels}[{j}]" in required:
                sequence.append(f"{labels}[{j}]")
    for index, key in enumerate(reversed(sequence), 1):
        if index > len(body) or required[key] != body[-index][1]:
            yield key
    unit = required.get(prefix + ".unit")
    meta = "".join(text for _, text in body[:-len(sequence)])
    if unit and f"({unit})" not in meta:
        yield prefix + ".unit"


def _quantities(block, kind, body, required):
    """Use generated local roles, excluding decorative percentages and duplicate bars."""
    bid = block["id"]
    roles = defaultdict(list)
    for name, text in body:
        if role := _TAG.search(name):
            roles[role[1]].append(text)
    if not roles:
        return
    if kind in {"fork_paths", "status_track"}:
        field = ".source" if kind == "fork_paths" else ".summary"
        for suffix, tag in ((".value", "sv"), (".unit", "su")):
            key = bid + field + suffix
            if key in required and required[key] != "".join(roles[tag]):
                yield key
        if kind == "status_track" and roles["grp"]:
            from presentation_literal_fields import track_labels

            # A wide track can have both counters and an explicit summary.
            counters = Reading(roles["grp"])
            for key, value in sorted(track_labels(block), key=lambda pair: -len(str(pair[1]))):
                if not counters.consume("".join(str(value).split())):
                    yield key
    elif kind == "composition_bar":
        unit = required.get(bid + ".unit", "")
        for i, _ in enumerate(block["parts"]):
            path = f"{bid}.parts[{i}].value"
            if i >= len(roles["ps"]) or roles["ps"][i].rpartition("·")[0] != required[path] + unit:
                yield path
                if unit:
                    yield bid + ".unit"
    elif kind == "funnel_flow":
        # A narrow stage may put the value on a separate line. Keep both
        # renderings equivalent, with the same ordered stages and units.
        reading = "".join(text for name, text in body if (m := _TAG.search(name)) and m[1] in {"st", "sv"})
        captions = []
        for i, stage in enumerate(block["stages"]):
            path = f"{bid}.stages[{i}]"
            unit_key = path + ".unit" if "unit" in stage else bid + ".unit"
            captions.append(required[path + ".label"] + required[path + ".value"] + required.get(unit_key, ""))
        if reading != "".join(captions):
            yield bid + ".stages"


def scoped_gaps(block, kind, lines, required):
    """Verify identity as well as presence where the renderer provides stable slots."""
    prefix = block["id"] + "--"
    local = defaultdict(str)
    body = []
    for name, text in lines:
        if not name.startswith(prefix):
            continue
        suffix = name[len(prefix):]
        local[suffix] += text
        if suffix.startswith(("art--", "inner--")):
            body.append((suffix, text))
    heading = block["id"] + ".heading"
    if "heading" in local and heading in required and local["heading"] != required[heading]:
        yield heading
    if kind == "kpi_strip":
        yield from _kpi(block, local, required)
    elif kind in {"evidence_table", "stage_table_with_rules"}:
        yield from _table(block, lines)
    elif kind == "small_multiples" and body:
        yield from _facets(block, body, required)
    elif kind in {"composition_bar", "funnel_flow", "fork_paths", "status_track"} and body:
        yield from _quantities(block, kind, body, required)
