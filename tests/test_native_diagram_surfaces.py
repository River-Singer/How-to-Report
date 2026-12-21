"""Keep each native diagram's own surface treatment exactly once."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

SOURCE = Path(__file__).resolve().parents[1] / "skill-src"
sys.path[:0] = [str(SOURCE / "how-to-report/scripts"), str(SOURCE / "shared/scripts")]
import presentation_ui_blocks as ui
from presentation_ui_relations import dimension_compare_svg
import presentation_ui_styles as styles
from presentation_ui_vsc_blocks import business_capability_map_svg


class NativeSurfaceTests(unittest.TestCase):
    def check_surface(self, kind, generator, native, **kwargs):
        spec = dict(deepcopy(ui.UI_BLOCKS[kind]["example"]), **kwargs)
        original = deepcopy(spec)
        rendered, *_ = generator(dict(spec, _prefix=spec["id"]), ui._diagram_colors_for(None))
        with patch.object(styles, "apply_svg_surface_skin", wraps=styles.apply_svg_surface_skin) as apply:
            svg = ui.lower_ui_block(spec)["element"]["svg"]
        self.assertEqual(spec, original)
        if native:
            apply.assert_not_called()
            self.assertEqual(svg, rendered)
        else:
            apply.assert_called_once()
            self.assertEqual(apply.call_args.args[0], rendered)
            self.assertEqual(ET.fromstring(svg).get("data-htr-skin-applied"), "1")

    def test_only_column_cards_render_their_own_skin(self):
        kind = "business_capability_map"
        self.check_surface(kind, business_capability_map_svg, True, card_style="dark_header_body")
        for mode in (" Columns ", "rows"):
            self.check_surface(kind, business_capability_map_svg, mode != "rows",
                               layout=mode, style_variant="left_accent_white")

    def test_native_dimension_table_styles_do_not_repaint_header_or_tags(self):
        for style in ("full_grid_white", "bottom_rule_white", "booktabs_academic", "borderless_clean",
                      "header_tinted_zebra"):
            with self.subTest(style=style):
                self.check_surface("dimension_compare", dimension_compare_svg, style != "header_tinted_zebra",
                                   table_style=style, style_variant="header_solid_grid")
        self.check_surface("dimension_compare", dimension_compare_svg, True, style_variant="bottom_rule_white")


if __name__ == "__main__":
    unittest.main()
