# Third-party notices

## Humanizer-zh editing guidance

`references/audience-copy.md` adapts selected editing principles from [op7418/Humanizer-zh](https://github.com/op7418/Humanizer-zh/blob/f4518a8eab97b8bfebc66a89d34320a89bef6930/SKILL.md), commit `f4518a8eab97b8bfebc66a89d34320a89bef6930` (retrieved 2026-10-30 UTC). The upstream file identifies its basis as blader/humanizer v3.0.0 and Humanizer-zh PR 39. The retrieved SKILL.md SHA-256 is `95627fd4437d886f98032ccc62d79136e6310f1fc04e354bb86431795ff206df`.

Adaptation scope: preserve facts and certainty, match the intended register, edit concrete expression problems rather than applying a word blacklist, retain valid exceptions, and compare the rewrite with its source. These principles are integrated into the existing reporting and audit steps. The external Skill's tool declarations, full pattern catalogue, examples and execution workflow are not installed. The teaching examples in audience-copy.md were written for this project with complete synthetic inputs.

The adapted method is self-contained in this package; the links above are provenance, not runtime reading dependencies. The original research archive is not required to use it. These notices describe source reuse, not a claim of tested model quality or endorsement by the original authors.

MIT License

Copyright (c) 2026 歸藏

Upstream humanizer copyright retained:

Copyright (c) 2025 Siqi Chen

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.


## Offline professional and reasoning sources (0.9.0)

The [Knowledge source manifest](knowledge/sources/manifest.json) and [method-source manifest](references/method-sources/sources/manifest.json) specify each source, original URL, attribution, acquisition representation, actual reading scope, reuse terms and SHA-256. Their README/index explain the limits. Existing source bytes and identities are retained; new representations do not silently replace prior archives. Source links provide provenance, not a runtime network dependency or evidence about the user's project.

Contains public sector information licensed under the Open Government Licence v3.0. New Crown texts are attributed to HM Treasury (Business Cases2026 and separately archived October Green Book PDF), Cabinet Office (Should Cost Modelling2021), and the UK Government (GovS005, Data Ownership Model2026, GovS011 Communications2023). The [OGLv3.0 terms](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) apply; logos and separately protected third-party material are excluded. Complete text acquisition is not complete reading, and PDF extraction may lose layout.

NIST CSF2.0, SP800-207 and Privacy Framework1.0 retain National Institute of Standards and Technology attribution and the [NIST copyright/disclaimer conditions](https://www.nist.gov/copyrights-disclaimers), including third-party exceptions and applicable overseas rights. This package does not claim universal copyright freedom, security certification or NIST endorsement. GAO-20-195G is represented only by selected U.S. government-authored passages; the full local PDF was not acquired. NASA Systems Engineering Handbook §6.8 continues to use its unchanged existing original summary; the research section archive is not duplicated under a new URL identity. SBA Plan your business is government main text under [SBA reproduction conditions](https://www.sba.gov/about-sba/open-government/about-the-sba-gov-website/); linked publications/assets are not included.

Shiyang Yu and Frank Zenker, *Schemes, Critical Questions, and Complete Argument Evaluation*, Argumentation34:469–498 (2020), is included as full extracted text from the [archived PDF](https://d-nb.info/121098167X/34) under [CC BY4.0](https://creativecommons.org/licenses/by/4.0/). The extraction converts layout to text; it is not a translation, and actual reading covered only the recorded sections. Their unchanged earlier abstract/introduction summary remains a separate representation with its original identity.

New MIT course, April Dunford positioning, Huthwaite sales, Gordon et al advertising-measurement, Lord et al, Mitchell et al, and Scopelliti et al resources are original concise project summaries, not full-source redistribution or translations. Underlying authors/publishers retain rights. Commercial training/provider claims are not adopted as verified effectiveness. Existing audience-value/contribution notes retain their original scope, including abstract-only terminal-publication evidence; no new full-paper claim is made. Existing Google SRE CC BY-NC-ND4.0 restrictions and all earlier source conditions remain unchanged. No source grants project-specific authorization or endorses this product; method design and package checks do not establish model behavior.


## Bundled PPT technology component (`runtime/ppt-engine`)

The `how-to-report` package includes a derived technical PPTX/SVG compilation engine under `runtime/ppt-engine/` (SVG checker, text measurement helpers, DrawingML/OOXML converter, and native Chart/Table compilers), adapted from [hugohe3/ppt-master](https://github.com/hugohe3/ppt-master) (v6.9.0, commit `b243a950e9f85998705551fb1b77c6459573ff39`). Upstream template libraries, example slides, visual themes, and standalone CLI workflows are not redistributed; exact file hashes and local adaptations are tracked in `runtime/ppt-engine/provenance.json`.

- Upstream PPT-Master copyright and MIT License (Copyright (c) 2025-2026 Hugo He) remain intact in `runtime/ppt-engine/LICENSE`.
- Bundled OOXML preset shape definitions under `runtime/ppt-engine/scripts/pptx_shapes/data/` retain their original Apache 2.0 and Open-XML-SDK MIT notices (`LICENSE-APACHE-2.0.txt`, `LICENSE-OPEN-XML-SDK-MIT.txt`, and `NOTICE.md`).
- The How-to-Report Non-Commercial Source-Available License (`LICENSE`) governs original How-to-Report materials and does not restrict rights granted under these upstream open-source licenses with respect to the third-party components alone.
