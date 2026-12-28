"""Bounded orchestration with explicit quality gates and targeted revision."""
from dataclasses import dataclass, field

from agentic_presentation.schemas import ContentIR, CritiqueIR, DesignIR, PresentationIR, SlideIR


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
    """Coordinates agents without allowing them to mutate shared run state."""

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

        for index, slide in enumerate(state.slides):
            critique = await self.agents.critic.run(slide)
            while (
                not critique.passed
                and state.revision_count < self.max_revisions
                and hasattr(self.agents.execution, "revise")
            ):
                revised = await self.agents.execution.revise(
                    slide, critique, state.content, state.design
                )
                if revised is None:
                    break
                slide = revised
                state.revision_count += 1
                critique = await self.agents.critic.run(slide)
            state.slides[index] = slide
            state.critiques[slide.slide_id] = critique

        return PresentationIR(
            content=state.content,
            design=state.design,
            slides=state.slides,
        )
