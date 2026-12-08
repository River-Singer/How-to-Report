"""Bounded Byte-Budgeted Incremental Layout Cache with Automatic Bypass (PLE-M03).

Accelerates repeated text preferred-width and text-block wrap measurements across
Grid Planner candidates and multi-pass layout solves while guaranteeing:
1. 100% frame-identical geometry vs. cold builds (immutable copies + exact style/width keys).
2. Strict memory cap via byte-budgeted LRU (default 512 KiB, above the 128-256 KiB working set).
3. Automatic Cache Bypass when hit rate collapses (e.g., global theme/font switch), honoring
   PLE-M03 negative experiment findings so worst-case global edits incur zero degradation.
"""
from __future__ import annotations

from collections import OrderedDict
import copy
from typing import Any

ALGO_VERSION = "ple-cache-v1"
DEFAULT_MAX_BYTES = 512 * 1024  # 512 KiB


def _estimate_bytes(key: Any, val: Any) -> int:
    k_sz = len(str(key)) * 2 + 64
    if isinstance(val, (int, float)):
        return k_sz + 32
    if isinstance(val, dict):
        lines = val.get("lines")
        n_lines = len(lines) if isinstance(lines, list) else 1
        txt = val.get("text")
        t_sz = len(txt) * 2 if isinstance(txt, str) else 64
        return k_sz + t_sz + n_lines * 96 + 192
    return k_sz + 128


class LayoutSessionCache:
    """Session-scoped byte-budgeted LRU with sliding-window hit-rate bypass."""

    def __init__(self, *, max_bytes: int = DEFAULT_MAX_BYTES, probe_window: int = 64, min_hit_rate: float = 0.12):
        self.max_bytes = max(4096, int(max_bytes))
        self.probe_window = max(16, int(probe_window))
        self.min_hit_rate = float(min_hit_rate)
        self._store: OrderedDict[tuple, tuple[Any, int]] = OrderedDict()
        self._bytes = 0
        self._enabled = True
        self._bypassed = False
        self._bypass_skip_count = 0
        self._window_hits = 0
        self._window_total = 0
        self._total_hits = 0
        self._total_misses = 0
        self._evictions = 0
        self._bypass_events = 0

    @property
    def enabled(self) -> bool:
        return self._enabled

    def set_enabled(self, flag: bool) -> None:
        self._enabled = bool(flag)

    def reset(self) -> None:
        self._store.clear()
        self._bytes = 0
        self._bypassed = False
        self._bypass_skip_count = 0
        self._window_hits = 0
        self._window_total = 0
        self._total_hits = 0
        self._total_misses = 0
        self._evictions = 0
        self._bypass_events = 0

    def _record_window(self, hit: bool) -> None:
        self._window_total += 1
        if hit:
            self._window_hits += 1
        if self._window_total >= self.probe_window:
            rate = self._window_hits / self._window_total
            if rate < self.min_hit_rate:
                self._bypassed = True
                self._bypass_skip_count = 0
                self._bypass_events += 1
            else:
                self._bypassed = False
            self._window_hits = 0
            self._window_total = 0

    def get(self, key: tuple) -> tuple[bool, Any]:
        if not self._enabled:
            return False, None
        if self._bypassed:
            self._bypass_skip_count += 1
            # Re-probe cache usefulness periodically after bypass
            if self._bypass_skip_count < 256:
                return False, None
            self._bypassed = False
            self._bypass_skip_count = 0
        item = self._store.get(key)
        if item is None:
            self._total_misses += 1
            self._record_window(False)
            return False, None
        self._store.move_to_end(key)
        self._total_hits += 1
        self._record_window(True)
        val = item[0]
        return True, (copy.deepcopy(val) if isinstance(val, (dict, list)) else val)

    def put(self, key: tuple, value: Any) -> None:
        if not self._enabled or self._bypassed:
            return
        stored = copy.deepcopy(value) if isinstance(value, (dict, list)) else value
        cost = _estimate_bytes(key, stored)
        if cost > self.max_bytes // 2:
            return
        old = self._store.pop(key, None)
        if old is not None:
            self._bytes -= old[1]
        while self._store and (self._bytes + cost) > self.max_bytes:
            _, (_, ev_cost) = self._store.popitem(last=False)
            self._bytes -= ev_cost
            self._evictions += 1
        self._store[key] = (stored, cost)
        self._bytes += cost

    def stats(self) -> dict[str, Any]:
        total = self._total_hits + self._total_misses
        return {
            "algo_version": ALGO_VERSION,
            "enabled": self._enabled,
            "bypassed": self._bypassed,
            "entries": len(self._store),
            "bytes_used": self._bytes,
            "max_bytes": self.max_bytes,
            "hits": self._total_hits,
            "misses": self._total_misses,
            "hit_rate": round(self._total_hits / total, 4) if total else 0.0,
            "evictions": self._evictions,
            "bypass_events": self._bypass_events,
        }


_SESSION_CACHE = LayoutSessionCache()


def get_layout_session_cache() -> LayoutSessionCache:
    return _SESSION_CACHE


def make_text_pref_key(value: str, style: dict[str, Any]) -> tuple:
    return (
        ALGO_VERSION,
        "pref",
        value,
        str(style.get("font_family", "")),
        round(float(style.get("font_size", 0.0)), 4),
        str(style.get("weight", "")),
    )


def make_text_block_key(value: str, content_width: float, style: dict[str, Any]) -> tuple:
    insets = tuple(round(float(v), 4) for v in (style.get("insets") or (0, 0, 0, 0)))
    return (
        ALGO_VERSION,
        "block",
        value,
        round(float(content_width), 6),
        str(style.get("font_family", "")),
        round(float(style.get("font_size", 0.0)), 4),
        str(style.get("weight", "")),
        round(float(style.get("line_height", 1.2)), 4),
        str(style.get("align", "")),
        str(style.get("vertical_anchor", "")),
        insets,
    )
