"""Bounded orchestration skeleton with explicit quality gates."""
from dataclasses import dataclass, field
from typing import Awaitable, Callable
from agentic_presentation.schemas import (
    ContentIR, DesignIR, SlideIR, CritiqueIR, PresentationIR
)


@dataclass
class RunState:
    source_text: str
    content: ContentIR | None = None
    design: DesignIR | None = None
    slides: list[SlideIR] = field(default_factory=list)
    critiques: dict[str, CritiqueIR] = field(default_factory=dict)
    revision_count: int = 0


@dataclass
class AgentBundle:
    content: object
    design: object
    execution: object
    critic: object


class Orchestrator:
    def __init__(self, agents: AgentBundle, max_revisions: int = 2):
        if max_revisions < 0:
            raise ValueError("max_revisions must be non-negative")
        self.agents = agents
        self.max_revisions = max_revisions

    async def run(self, source_text: str) -> PresentationIR:
        state = RunState(source_text=source_text)
        state.content = await self.agents.content.run(source_text)
        state.design = await self.agents.design.run(state.content)
        state.slides = await self.agents.execution.run((state.content, state.design))

        for slide in state.slides:
            critique = await self.agents.critic.run(slide)
            state.critiques[slide.slide_id] = critique

        return PresentationIR(
            content=state.content,
            design=state.design,
            slides=state.slides,
        )
