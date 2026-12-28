# Implementation boundaries

This document records what is implemented versus intentionally left as an integration point.

| Capability | Status |
|---|---|
| Typed Content IR / Design IR / Slide IR / Critique IR | Implemented |
| Four agent contracts | Implemented as provider-independent interfaces |
| Bounded orchestration | Implemented |
| Targeted revision hook | Implemented as an execution-agent contract |
| Geometry and basic structural validation | Implemented |
| Editable PPTX text and rectangle rendering | Implemented |
| LLM provider integration | Not implemented |
| Document ingestion and source-grounded extraction | Not implemented |
| Design skill retrieval and semantic-to-visual reasoning | Not implemented |
| Image and chart generation | Not implemented |
| Rendered-slide multimodal critique | Not implemented |
| Automatic model-driven revision | Not implemented |

A capability must not be described as working until it has an implementation and an integration test. Agent contracts raising NotImplementedError are deliberate extension points, not simulated intelligence.
