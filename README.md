# Agentic Presentation

An agentic system for turning source material into editable, high-quality PowerPoint presentations.

## Scope

This repository focuses on the code required for the core architecture:

- Content Intelligence: source-grounded facts, claims, evidence, and narrative planning.
- Design Intelligence: design tokens, layout decisions, and semantic-to-visual mapping.
- Agent Runtime: four cooperating agents with typed inputs/outputs.
- Slide Engine: editable PPTX generation from a provider-neutral Slide IR.
- Quality Intelligence: deterministic validation and critic-driven revision.

No product UI is included in this stage.

## Architecture

```text
Source
  -> ContentAgent -> ContentIR
  -> DesignAgent -> DesignIR
  -> ExecutionAgent -> SlideIR -> PPTX
  -> CriticAgent -> CritiqueIR
       | issues found
       +---- targeted revision loop ----> SlideIR
```

The orchestrator owns state, execution order, retry budget, and quality gates. Agents return typed artifacts; they do not directly mutate shared state.

## Quick start

Python 3.11+

```bash
python -m pip install -e ".[dev]"
pytest
```

## Current implementation boundary

The initial implementation provides typed IR schemas, agent contracts, orchestration, deterministic layout checks, and a native editable PPTX renderer. Model providers and multimodal visual critique are explicit extension points; no mock model result is presented as a real model capability.

## Development principles

1. Preserve source provenance for factual claims.
2. Separate content decisions from visual decisions.
3. Use stable element IDs so revisions can target individual elements.
4. Prefer deterministic validation for geometric and structural defects.
5. Bound all revision loops.
6. Keep model providers replaceable and testable.

## License

TBD.
