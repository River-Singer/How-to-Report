"""Measured title/legend positions for generated charts; no data geometry."""
from presentation_palette import classic_style
from report_ppt import TemplateInputError


def chart_chrome(bounds, title, labels, text_style, position="bottom", *, allow_top=False):
    from text_measure import measure_text
    x, y, width, height = bounds
    policy = classic_style("chart")
    allowed_pos = (set(policy["legend_positions"]) | {"top", "none"}) if allow_top else set(policy["legend_positions"])
    if not isinstance(position, str) or position not in allowed_pos:
        raise TemplateInputError("chart legend_position must be bottom or right" if not allow_top else "chart legend_position must be bottom, top, right or none")
    if title is not None and (not isinstance(title, str) or not title.strip()):
        raise TemplateInputError("chart title must be nonempty text when supplied")
    size = max(policy["minimum_font_px"], text_style["font_size"])
    style = {**text_style, "font_size": size}
    def measured(text):
        return measure_text(str(text), size=size, family=style["font_family"], weight=str(style["weight"]))
    top = size * 2 if title else 0
    if title and measured(title) > width:
        raise TemplateInputError("chart title exceeds its container; shorten it or enlarge the container")
    result = {"style": style, "top": top, "bottom": 0, "right": 0, "legend": [],
              "title": {"text": title, "x": x + width / 2, "y": y + size} if title else None}
    if labels and position != "none":
        widths = [measured(label) + size * 1.5 for label in labels]
        if position in {"bottom", "top"}:
            total = sum(widths) + size * (len(labels) - 1)
            if total > width:
                raise TemplateInputError("chart legend exceeds width; use right placement or enlarge its container")
            if position == "bottom":
                result["bottom"] = size * 2
                baseline = y + height - size * .5
            else:
                baseline = y + top + size * 1.1
                result["top"] = top + size * 2
            left = x + (width - total) / 2
            for label, advance in zip(labels, widths):
                result["legend"].append({"text": str(label), "x": left, "y": baseline,
                                         "text_width": advance - size * 1.5})
                left += advance + size
        else:
            extent = max(widths) + size
            block_height = len(labels) * size * 1.5
            if extent >= width or block_height > height - top:
                raise TemplateInputError("chart right legend exceeds its container")
            result["right"] = extent
            baseline = y + top + (height - top - block_height) / 2 + size
            for index, label in enumerate(labels):
                result["legend"].append({"text": str(label), "x": x + width - extent + size / 2,
                                         "y": baseline + index * size * 1.5,
                                         "text_width": measured(label)})
    if result["top"] + result["bottom"] >= height:
        raise TemplateInputError("chart title and legend consume chart height")
    return result


def render_chrome(parent, chrome, colors):
    from presentation_svg import _role_text, svg_node
    style, size = chrome["style"], chrome["style"]["font_size"]
    if chrome["title"]:
        item = chrome["title"]
        _role_text(parent, item["text"], item["x"], item["y"], style, "middle")
    for index, item in enumerate(chrome["legend"]):
        svg_node("rect", {"x": item["x"], "y": item["y"] - size * .7,
                          "width": size * .65, "height": size * .65,
                          "fill": colors[index % len(colors)]}, parent)
        _role_text(parent, item["text"], item["x"] + size, item["y"], style)
