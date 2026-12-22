#!/usr/bin/env python3
"""Export real 1920x1080 PNG slides from a .pptx file using Windows PowerPoint COM.

Read-only verification helper for local host visual checks after GCP sandbox builds.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys


def export_pptx_via_powerpoint_com(pptx_path: Path, out_dir: Path, width: int = 1920, height: int = 1080) -> dict:
    pptx_abs = pptx_path.resolve()
    out_abs = out_dir.resolve()
    if not pptx_abs.is_file():
        raise FileNotFoundError(f"PPTX not found: {pptx_abs}")
    out_abs.mkdir(parents=True, exist_ok=True)
    # Clean stale slide PNGs in out_abs
    for old in out_abs.glob("*.png"):
        old.unlink()

    ps_script = f"""
$ErrorActionPreference = 'Stop'
$ppt = $null
$pres = $null
try {{
    $ppt = New-Object -ComObject PowerPoint.Application
    $pres = $ppt.Presentations.Open('{str(pptx_abs).replace("'", "''")}', $true, $false, $false)
    $count = $pres.Slides.Count
    for ($i = 1; $i -le $count; $i++) {{
        $slide = $pres.Slides.Item($i)
        $fname = ('slide_{{0:D2}}.png' -f $i)
        $dest = Join-Path '{str(out_abs).replace("'", "''")}' $fname
        $slide.Export($dest, 'PNG', {int(width)}, {int(height)})
    }}
    Write-Output ("EXPORTED_SLIDES=" + $count)
}} finally {{
    if ($pres -ne $null) {{ $pres.Close() }}
    if ($ppt -ne $null) {{ $ppt.Quit() }}
    [System.GC]::Collect()
    [System.GC]::WaitForPendingFinalizers()
}}
"""
    res = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
        capture_output=True,
        text=True,
        timeout=180,
    )
    if res.returncode != 0:
        raise RuntimeError(f"PowerPoint COM export failed (rc={res.returncode}): {res.stderr.strip() or res.stdout.strip()}")
    pngs = sorted(str(p) for p in out_abs.glob("slide_*.png"))
    return {
        "status": "ok",
        "renderer": "powerpoint_com",
        "pptx": str(pptx_abs),
        "out_dir": str(out_abs),
        "slide_count": len(pngs),
        "files": pngs,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Export .pptx slides to 1920x1080 PNGs via PowerPoint COM.")
    ap.add_argument("--pptx", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1080)
    args = ap.parse_args()
    info = export_pptx_via_powerpoint_com(Path(args.pptx), Path(args.out_dir), args.width, args.height)
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
