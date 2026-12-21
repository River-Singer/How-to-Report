"""Exact paint order of a validated window of siblings, from back to front."""
from __future__ import annotations

from functools import cache
from itertools import combinations

from presentation_ops_common import OpsError


MAX_MEMBERS = 16
MAX_STATES = 1 << MAX_MEMBERS


def _predecessors(blocks, edges):
    """A contiguous ordered block acts as one vertex, including for cycle checks."""
    owner = {i: (u, j) for u, block in enumerate(blocks) for j, i in enumerate(block)}
    predecessors = [0] * len(blocks)
    for i, j in edges:
        (left, a), (right, b) = owner[i], owner[j]
        if left != right:
            predecessors[right] |= 1 << blocks[left][0]
        elif a > b:
            return None
    active = sum(1 << block[0] for block in blocks)
    while active:
        rest = sum(1 << block[0] for u, block in enumerate(blocks)
                   if active & (1 << block[0]) and active & predecessors[u])
        if rest == active:
            return None
        active = rest
    return predecessors


def _optimum(n, blocks, predecessors, requestable, budget):
    request_masks = [0] * n
    for i, j in requestable:
        request_masks[j] |= 1 << i
    expanded = 0

    @cache
    def best(remaining: int) -> tuple[int, int, tuple[int, ...]] | None:
        # Each inversion is paid exactly when its later original member is
        # emitted first. The remaining cost depends only on this subset.
        nonlocal expanded
        if not remaining:
            return 0, 0, ()
        if expanded >= budget:
            return None
        expanded += 1
        winner = None
        for u, block in enumerate(blocks):
            if not remaining & (1 << block[0]) or remaining & predecessors[u]:
                continue
            rest = remaining
            grants = flips = 0
            for i in block:
                bit = 1 << i
                inverted = rest & (bit - 1)
                flips += inverted.bit_count()
                grants += (inverted & request_masks[i]).bit_count()
                rest ^= bit
            # Equal lower bounds lose the tie because blocks are sorted by
            # original first position and all suffix costs are nonnegative.
            if winner is not None and (grants, flips) >= winner[:2]:
                continue
            tail = best(rest)
            if tail is None:
                return None
            candidate = grants + tail[0], flips + tail[1], block + tail[2]
            if winner is None or candidate < winner:
                winner = candidate
            if not flips:  # A ready original prefix can only save inversions.
                break
        return winner

    result = best((1 << n) - 1)
    best.cache_clear()
    return result, expanded


def plan_order(order, groups, must_below, can_flip, requestable=(), *, budget=MAX_STATES) -> dict:
    """Validated IDs only. A permission proposal never includes runnable order."""
    ids = tuple(order)
    n = len(ids)
    pos = {key: i for i, key in enumerate(ids)}
    if not 2 <= n <= MAX_MEMBERS or n != len(pos) or type(budget) is not int or not 0 <= budget <= MAX_STATES:
        raise ValueError("invalid layer selection or budget")
    blocks = [tuple(pos[key] for key in group) for group in groups]
    grouped = {k for block in blocks for k in block}
    if any(len(block) != 2 for block in blocks) or len(grouped) != 2 * len(blocks):
        raise ValueError("expected disjoint layer pairs")
    blocks.extend((k,) for k in range(n) if k not in grouped)
    blocks.sort()

    def unordered(pairs):
        return {(min(pos[a], pos[b]), max(pos[a], pos[b])) for a, b in pairs}

    required = {(pos[a], pos[b]) for a, b in must_below}
    allowed = unordered(can_flip)
    optional = unordered(requestable) - allowed
    original = list(combinations(range(n), 2))
    if _predecessors(blocks, required) is None:
        return {"status": "INFEASIBLE", "expanded": 0}
    fixed = set(original) - allowed - optional
    predecessors = _predecessors(blocks, required | fixed)
    if predecessors is None:
        return {"status": "PROTECTED_CONFLICT", "expanded": 0}
    answer, expanded = _optimum(n, blocks, predecessors, optional, budget)
    if answer is None:
        return {"status": "SEARCH_INCOMPLETE", "expanded": expanded}
    grants, cost, path = answer
    rank = {i: k for k, i in enumerate(path)}
    flips = [(i, j) for i, j in original if rank[i] > rank[j]]
    missing = [(i, j) for i, j in flips if (i, j) not in allowed]
    if (len(path) != n or len(rank) != n or len(flips) != cost or len(missing) != grants
            or not optional.issuperset(missing) or any(rank[i] >= rank[j] for i, j in required)
            or any(path[rank[g[0]]:rank[g[0]] + len(g)] != g for g in blocks)):
        raise OpsError("VALIDATION_FAILED", "layer_order_mismatch", stage="solve")
    if missing:
        return {"status": "NEEDS_PERMISSION", "expanded": expanded, "grant_count": grants,
                "needed_permissions": [[ids[i], ids[j]] for i, j in missing], "projected_cost": cost}
    return {"status": "OPTIMAL", "expanded": expanded, "order": [ids[i] for i in path],
            "flips": [[ids[i], ids[j]] for i, j in flips], "cost": cost}
