"""SVG to PNG conversion for Office compatibility mode."""

from __future__ import annotations

import hashlib
import io
from importlib.metadata import version, PackageNotFoundError
import shutil
import tempfile
from pathlib import Path

# SVG to PNG library detection
# Prefer CairoSVG (better quality), fall back to svglib
PNG_RENDERER: str | None = None

try:
    import cairosvg
    PNG_RENDERER = 'cairosvg'
except (ImportError, OSError):
    try:
        from svglib.svglib import svg2rlg
        from reportlab.graphics import renderPM
        PNG_RENDERER = 'svglib'
    except (ImportError, OSError):
        pass


def render_svg_bytes(svg_bytes: bytes, width: int, height: int) -> tuple[bytes, dict]:
    """Render previously validated closed SVG to bounded transparent RGBA.

    No cache or file IO. Callers must apply their SVG resource/profile checks
    before this function; successful rendering is not semantic validation.
    """
    from PIL import Image
    if not isinstance(svg_bytes, bytes) or not svg_bytes:
        raise ValueError("SVG rendering requires actual bytes")
    if any(type(v) is not int or not 1 <= v <= 1024 for v in (width, height)):
        raise ValueError("SVG preview dimensions must be integers in 1..1024")
    try:
        if PNG_RENDERER == 'cairosvg':
            png = cairosvg.svg2png(bytestring=svg_bytes, output_width=width,
                                  output_height=height, background_color=None)
        elif PNG_RENDERER == 'svglib':
            drawing = svg2rlg(io.BytesIO(svg_bytes))
            if drawing is None or drawing.width <= 0 or drawing.height <= 0:
                raise ValueError("SVG renderer produced no positive drawing")
            drawing.scale(width / drawing.width, height / drawing.height)
            drawing.width, drawing.height = width, height
            # rlPyCairo exposes Cairo's premultiplied ARGB32 pixels as RGBA bytes.
            # PNG stores straight alpha; fix the encoding, preserving genuine white.
            premultiplied = renderPM.drawToPIL(drawing, bg=None, backendFmt="RGBA", backend="rlPyCairo")
            if premultiplied.mode != "RGBA":
                raise ValueError("SVG renderer did not expose its required RGBA buffer")
            straight = Image.frombytes("RGBa", premultiplied.size, premultiplied.tobytes()).convert("RGBA")
            output = io.BytesIO(); straight.save(output, format="PNG"); png = output.getvalue()
        else:
            raise ValueError("No transparent SVG renderer is available")
    except Exception as error:
        # Third-party rendering failures must not escape as an arbitrary
        # backend exception from the optional asset pipeline.
        raise ValueError(
            f"SVG preview renderer {PNG_RENDERER!r} failed: {error}; "
            "install/check runtime/ppt-engine/requirements-svg-assets.txt "
            "for the tested svglib/rlPyCairo path"
        ) from error
    with Image.open(io.BytesIO(png)) as image:
        image.load()
        if image.format != "PNG" or image.size != (width, height) or image.mode != "RGBA":
            raise ValueError("SVG preview must decode as exact-size RGBA PNG")
        bounds = image.getchannel("A").getbbox()
        if bounds is None:
            raise ValueError("SVG preview has no visible pixels")
        versions = {}
        for package in ("CairoSVG", "svglib", "reportlab", "Pillow", "rlPyCairo"):
            try:
                versions[package] = version(package)
            except PackageNotFoundError:
                pass
        observation = {"renderer": PNG_RENDERER, "versions": versions,
            "size": list(image.size), "mode": image.mode, "alpha_bbox": list(bounds),
            "source_sha256": hashlib.sha256(svg_bytes).hexdigest(),
            "png_sha256": hashlib.sha256(png).hexdigest(), "transparent_background_requested": True,
            "alpha_encoding": "straight", "premultiplied_buffer_corrected": PNG_RENDERER == 'svglib',
            "backend": "rlPyCairo" if PNG_RENDERER == 'svglib' else 'cairosvg'}
    return png, observation


def get_png_renderer_info() -> tuple[str | None, str, str | None]:
    """Get PNG renderer status information.

    Returns:
        (renderer_name, status_text, install_hint) tuple.
    """
    if PNG_RENDERER == 'cairosvg':
        return ('cairosvg', '(full gradient/filter support)', None)
    elif PNG_RENDERER == 'svglib':
        return ('svglib', '(some gradients may be lost)',
                'Install cairosvg for better results: pip install cairosvg')
    else:
        return (None, '(not installed)',
                'Install via: pip install cairosvg or pip install svglib reportlab')


def convert_svg_to_png(
    svg_path: Path,
    png_path: Path,
    width: int | None = None,
    height: int | None = None,
) -> bool:
    """Convert SVG to PNG using the available renderer.

    Args:
        svg_path: SVG file path.
        png_path: Output PNG file path.
        width: Output width in pixels.
        height: Output height in pixels.

    Returns:
        Whether the conversion was successful.
    """
    if PNG_RENDERER is None:
        return False

    try:
        if PNG_RENDERER == 'cairosvg':
            cairosvg.svg2png(
                url=str(svg_path),
                write_to=str(png_path),
                output_width=width,
                output_height=height,
            )
            return True

        elif PNG_RENDERER == 'svglib':
            drawing = svg2rlg(str(svg_path))
            if drawing is None:
                print(f"  Warning: Unable to parse SVG ({svg_path.name})")
                return False
            renderPM.drawToFile(
                drawing,
                str(png_path),
                fmt="PNG",
                configPIL={'quality': 95},
            )
            return True

    except Exception as e:
        print(f"  Warning: SVG to PNG conversion failed ({svg_path.name}): {e}")
        return False

    return False


def _cache_key(svg_path: Path, width: int | None, height: int | None) -> str:
    h = hashlib.sha256()
    with open(svg_path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return f"{h.hexdigest()}_{width or 0}x{height or 0}_{PNG_RENDERER or 'none'}"


def convert_svg_to_png_cached(
    svg_path: Path,
    png_path: Path,
    width: int | None = None,
    height: int | None = None,
    cache_dir: Path | None = None,
) -> bool:
    """Cache-aware SVG→PNG conversion.

    Returns True on success (cache hit or fresh render). Cache key bakes in
    SVG content hash + size + renderer name; switching renderers invalidates
    naturally. Failures are never cached.
    """
    if cache_dir is None:
        return convert_svg_to_png(svg_path, png_path, width, height)

    if PNG_RENDERER is None:
        return False

    try:
        key = _cache_key(svg_path, width, height)
    except OSError as e:
        print(f"  Warning: Failed to hash SVG ({svg_path.name}): {e}")
        return convert_svg_to_png(svg_path, png_path, width, height)

    cached = cache_dir / f"{key}.png"
    if cached.is_file():
        try:
            shutil.copy(cached, png_path)
            return True
        except OSError as e:
            print(f"  Warning: Cache copy failed, re-rendering ({svg_path.name}): {e}")

    cache_dir.mkdir(parents=True, exist_ok=True)
    tmp_fd, tmp_name = tempfile.mkstemp(suffix='.png', dir=str(cache_dir))
    tmp_path = Path(tmp_name)
    import os
    os.close(tmp_fd)

    ok = convert_svg_to_png(svg_path, tmp_path, width, height)
    if not ok:
        try:
            tmp_path.unlink()
        except OSError:
            pass
        return False

    try:
        os.replace(tmp_path, cached)
    except OSError:
        try:
            tmp_path.unlink()
        except OSError:
            pass

    try:
        shutil.copy(cached, png_path)
        return True
    except OSError as e:
        print(f"  Warning: Cache copy failed ({svg_path.name}): {e}")
        return False
