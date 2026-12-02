"""One DrawingML picture blip with an SVG source and PNG fallback."""
from xml.sax.saxutils import quoteattr


def svg_picture_blip(png_rid, svg_rid, alpha=None):
    if not all(isinstance(rid, str) and rid for rid in (png_rid, svg_rid)) or png_rid == svg_rid:
        raise ValueError("SVG picture requires two distinct image relationships")
    if alpha is not None and (type(alpha) is not int or not 0 <= alpha <= 100000):
        raise ValueError("SVG picture alpha is outside DrawingML range")
    opacity = f'<a:alphaModFix amt="{alpha}"/>' if alpha is not None else ''
    return (f'<a:blip r:embed={quoteattr(png_rid)}>{opacity}<a:extLst>'
        '<a:ext uri="{96DAC541-7B7A-43D3-8B79-37D633B846F1}">'
        '<asvg:svgBlip xmlns:asvg="http://schemas.microsoft.com/office/drawing/2016/SVG/main" '
        f'r:embed={quoteattr(svg_rid)}/></a:ext></a:extLst></a:blip>')
