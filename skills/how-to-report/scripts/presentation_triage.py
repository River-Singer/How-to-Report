"""Shared display and verification rules for adjacent conditional-approval records."""
from __future__ import annotations

import re
from collections import defaultdict
from itertools import groupby
from typing import NamedTuple


class Approval(NamedTuple):
    first: int
    last: int
    owner: str
    note_row: int
    note: str

    @property
    def key(self):
        return f"approval-{self.first}-{self.last}"


def field_text(row, key):
    raw = row.get(key)
    return "" if raw is None else str(raw).strip()


def approvals(spec):
    """Preserve the shared-note shorthand, but never assign one of several notes to every row.

    One note for an entire contiguous owner run is the historical group caption.
    Repeated notes on only some rows carry scope, so keep their exact boundaries.
    Set merge_approvers=false for row-specific remarks when just one row has a note.
    Explicit owner IDs, groups or scopes also delimit adjacent runs with identical names.
    """
    tracks = spec["tracks"]
    merge = spec.get("merge_approvers", True)

    def owner(i):
        return field_text(tracks[i], "approver")

    def scope(i):
        row = tracks[i]
        return owner(i), row.get("approver_id"), row.get("group"), row.get("scope")

    def note(i):
        return field_text(tracks[i], "approver_note")

    for _, items in groupby(range(len(tracks)), scope if merge else int):
        rows = list(items)
        stated = [i for i in rows if note(i)]
        if len(stated) <= 1:
            pos = stated[0] if stated else rows[0]
            yield Approval(rows[0], rows[-1], owner(rows[0]), pos, note(pos))
        else:
            for caption, matching in groupby(rows, note):
                indices = list(matching)
                first = indices[0]
                yield Approval(first, indices[-1], owner(first), first, caption)


def approval_codes(group, tracks):
    if group.first == group.last:
        return []
    return [value for row in tracks[group.first:group.last + 1] if (value := field_text(row, "code"))]


def bindings(spec):
    """Each visible literal owns one mark or ordered group of wrapped lines."""
    prefix = spec["id"]
    for key in ("trigger_header", "action_header", "approver_header"):
        if value := field_text(spec, key):
            yield f"{prefix}.{key}", value, key
    for i, row in enumerate(spec["tracks"]):
        for key in ("code", "trigger", "condition", "action", "boundary"):
            if value := field_text(row, key):
                yield f"{prefix}.tracks[{i}].{key}", value, f"row-{i}-{key}"
    for group in approvals(spec):
        lead = f"{prefix}.tracks"
        yield f"{lead}[{group.first}].approver", group.owner, group.key + "-owner"
        if group.note:
            yield f"{lead}[{group.note_row}].approver_note", group.note, group.key + "-note"


_MARK = re.compile(
    r"triage-((?:trigger|action|approver)_header|row-\d+-(?:code|trigger|condition|action|boundary)"
    r"|approval-\d+-\d+-(?:owner|note|codes))-\d+(?:-\d+)?"
)


def verify_bindings(spec, lines):
    """Check ownership before generic substring matching. A shared code strip cannot replace a row."""
    named = defaultdict(list)
    plain = []
    for label, text in lines:
        # Local IDs gain an outer scope and shape counter when lowered to the page.
        found = label != spec["id"] and _MARK.fullmatch(label.rsplit("--", 1)[-1])
        if found:
            named[found[1]].append(text)
        else:
            plain.append((label, text))
    paths, gaps = set(), []
    if named:
        for path, literal, key in bindings(spec):
            paths.add(path)
            if "".join(named.pop(key, ())) != "".join(literal.split()):
                gaps.append(path)
        for group in approvals(spec):
            expected = "·".join(approval_codes(group, spec["tracks"]))
            if "".join(named.pop(group.key + "-codes", ())) != "".join(expected.split()):
                gaps.append(f"{spec['id']}.tracks[{group.first}].code")
        # A deleted note must not survive as a new condition on the same approver.
        for key in named:
            if key.endswith("_header"):
                continue  # Default headings are generated when no copy is supplied.
            _, row, field = key.split("-", 2)
            attr = "approver_note" if key.endswith("-note") else "approver" if key.startswith("approval-") else field
            gaps.append(f"{spec['id']}.tracks[{row}].{attr}")
    return plain, paths, gaps
