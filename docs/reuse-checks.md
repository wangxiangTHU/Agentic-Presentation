# Reuse checks

Local probes used Python 3.13 on Windows and disposable workspaces. The code
under test stayed outside this package. The decisions below apply to these revisions.

## [PPTAgent](https://github.com/icip-cas/PPTAgent/tree/beadb5eca51531f6c6e6a4074fef8aaf4805d092/skills/pptagent)

The MIT skill's task, snapshot, review and archive helpers ran with Pillow
and PyYAML. Its workflow suite passed 8 of 13 as published. A temporary copy
with the fixture's slide key normalized to the native path passed 13 of 13.
Use stable IDs for persisted keys here.

Importing the pinned pptagent 1.1.37 wheel on Windows hits its POSIX assertion.
An isolated probe used the skill scaffold, a direct Playwright screenshot in
installed Chrome and the wheel's Node converter with Chrome's executable path
set explicitly. The resulting 16:9 file reopened with one editable title.
A test review became stale after the HTML changed. This exercised the evidence
protocol only. It did not run a vision model or the full upstream runtime.
Keep independent rendering and share geometry between HTML and python-pptx.

## [SlideGen](https://github.com/Y-Research-SBU/SlideGen/tree/f9416e4c99e83dfe368d26bb8c74e02889da8b3a/SlidesAgent)

Isolated the two coordinate functions in parse_raw and the outline location
and text/area weighting functions in gen_figure_match from module initialization.
On a generated two-page PDF, pdfplumber extracted a chart, its nearby caption
and a ruled table. Both coordinate helpers produced (20, 60, 170, 150).
The PDFium crop contained the expected bar and the table retained May / 70.
The outline location survived a round trip. Caption association was a local
proximity heuristic. The upstream Docling, Marker, Torch and model-driven
matching pipeline was excluded. Retain page and box provenance and leave
semantic matching to the host. No MIT code was vendored.

## [Dashi](https://github.com/chuspeeism/dashi-ppt-skill/tree/d2b75389ca056a3a8fb5b997b79a098acce0c189/skills/dashi-ppt)

Reviewed page roles, field constraints and canonical content binding. Use
independent contracts and a single source per value. No code, templates or
export package from this project are included.
