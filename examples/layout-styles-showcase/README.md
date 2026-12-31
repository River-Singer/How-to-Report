# Layout Style Eigenvalues Showcase (HTR v1.7.0)

Four orthogonal PowerPoint decks compiled from **ONE identical sanitized `author.json`** by switching a single field (`brief.layout_style`):

| Output PPTX | `brief.layout_style` | Visual Eigenvalue Profile |
|---|---|---|
| [`HTR_Style01_Classic_Grid.pptx`](HTR_Style01_Classic_Grid.pptx) | `classic_grid` | Pure `#FFFFFF` canvas · `0px` sharp corners · hairline boxes & left accent rails (Default corporate/JV) |
| [`HTR_Style02_Soft_Capsule_Bento.pptx`](HTR_Style02_Soft_Capsule_Bento.pptx) | `soft_capsule_bento` | Mist-blue `#F3F6FA` canvas · borderless white `rx=18` Bento tiles · stadium pill badges |
| [`HTR_Style03_Heterogeneous_Topology.pptx`](HTR_Style03_Heterogeneous_Topology.pptx) | `heterogeneous_topology` | Chamfered octagonal containers · hexagonal badges · diamond watershed · sweeping κ-curves |
| [`HTR_Style04_Frameless_Swiss.pptx`](HTR_Style04_Frameless_Swiss.pptx) | `frameless_swiss` | Warm archival `#FAF9F5` paper · 90% borderless layout · Swiss editorial hairlines & bare typography |

## Local 10-Second Verification

```bash
python examples/layout-styles-showcase/build_4styles_showcase.py
```

Open any generated `.pptx` in Microsoft PowerPoint or WPS and press **`Ctrl+A`** on any slide: every polygon, rounded Bento tile, Bézier arrow, timeline, table, and text box is **100% native editable DrawingML (`<p:pic> == 0`)**.
