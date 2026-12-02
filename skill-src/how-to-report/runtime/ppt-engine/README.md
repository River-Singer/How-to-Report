# How-to-Report PPT technology component

This derivative retains the SVG checker, text estimator, DrawingML converter,
native Chart/Table compiler, structured Master/Layout builder and OOXML helpers
from the local PPT-Master 6.9.0 snapshot. Hugo He copyright and MIT terms are
retained in [LICENSE](LICENSE). Exact copied bytes and derivative changes are
recorded in [provenance.json](provenance.json).

The supported HTR entry is `scripts/ppt_runtime.py` at the enclosing Skill root.
It validates local structured SVG projects and exports a checked native PPTX
with explicit user theme values. The component includes technical geometry and
font-measurement data with their original notices. Visual template catalogs,
icons, themes, example slides and style presets are supplied by the selected
user template outside this component.

Declared text placeholder carriers retain one editable native text frame.
Aligned absolute or relative row baselines preserve authored hard breaks,
blank rows, line spacing, run formatting and the complete slot geometry.

Install the dependencies in [requirements.txt](requirements.txt) for this
production path. The component performs local checking and compilation. Native
PowerPoint rendering/editing and audience review have separate evidence.


Structured export records actual clone/renumber and shared layout promotion
identities. The HTR wrapper reconciles these with the final ZIP and publishes
`<output>.final-binding.json`, referenced by the export receipt. This first
slice resolves non-background layout static promotions only. Conversion traces,
master promotion, placeholders, native replacement and overlays do not acquire
complete final identity merely because an ID or shape name matches. Full
rosters are structural observations; target rendering and editing remain
separate. The append primitive records nested native group IDs, while the
current public structured SVG contract still requires fixed layout atoms.

Ordinary SVG groups apply local opacity after their children composite, using
native `effectDag/alphaModFix`. Nested and single-child opacity scopes remain
separate native groups; inherited fill/stroke opacity and leaf alpha retain
their own meaning. This preserves editable children instead of rasterizing the
group. A two-page PowerPoint probe verified ordinary and nested flat-colour
overlaps and a label edit/save/reopen on the ordinary group.

Non-opaque SVG roots/viewports and anchors are rejected, including zero opacity:
structured master/layout/slide splitting does not provide root isolation.
Group opacity combined with filters or native replacement/restoration carriers
is also outside this support scope and fails the shared preflight. This is not
a claim of arbitrary SVG effect or blend-mode equivalence.

The optional local SVG asset preview and internal SVG-picture PNG fallback also
need a working SVG renderer. Install [requirements-svg-assets.txt](requirements-svg-assets.txt)
in addition to the base requirements for the tested svglib 2.0.2 / ReportLab 5.0.0 /
rlPyCairo 0.4.0 route (`python -m pip install -r requirements-svg-assets.txt`).
Its Pycairo dependency must be usable on the target system. These extras are not
needed by the standalone BD package. A usable CairoSVG installation remains the
existing preferred renderer; each asset receipt records the backend and actual
library versions, and successful preview is still not target-Office acceptance.
