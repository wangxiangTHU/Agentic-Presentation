# Implementation boundaries

The supported entry points are the stdio MCP server and the local CLI.
Both use the same typed registry. A host makes all semantic and visual
decisions. The original Python agent contracts and bounded orchestrator
remain optional examples with unimplemented model hooks.

| Area | Available | Limits |
|---|---|---|
| Sources | UTF-8 Markdown and text, one PDF page, ruled tables, embedded image crops, nearby text and source positions | No OCR, vector chart reconstruction, formula recognition or fact checking |
| Design | 14 roles, 12 alternate layouts, semantic tags, typed slots, density limits, one configurable theme and two aspect ratios | The host chooses the design and supplies the content |
| Layout | Content-fit scoring, optional browser measurements, deck-wide allocation, stable IDs and targeted replacement | Up to six components. No automatic rewriting or splitting. The host persists the selected layout |
| Charts | Two to five nonnegative bars in the classic layout, up to six in the smart horizontal layouts, up to five columns, or supplied images | No linked Excel data sheet. A raster chart remains a picture |
| Preview | Offline Chromium screenshot, overflow detection and contact sheets | Font family checks cannot guarantee all glyphs exist |
| Export | Native PPTX text, shapes and pictures, package checks, Office comparison images | Local Office renderer required for complete delivery |
| Review | Input, asset, PNG, HTML and PPTX fingerprints, structured host reviews, fresh validation | A trusted host must actually inspect the images. Pixel differences are diagnostic only |
| Interoperability | Same stdio scenario exercised with Python and JavaScript clients | No model benchmark or compatibility ranking |

Use a local single-user root. The host and operator own the workspace and
review records. File hashes detect changes. They do not authenticate a
reviewer or protect against a writer who can replace the entire workspace.
Only copy source material into the assets directory. Never expose the stdio
server as an unauthenticated network service.
