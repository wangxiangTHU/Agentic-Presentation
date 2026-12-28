"""Execution agent contract for initial generation and targeted revisions."""
from agentic_presentation.agents.base import Agent
from agentic_presentation.schemas import ContentIR, DesignIR, SlideIR, CritiqueIR


class ExecutionAgent(Agent[tuple[ContentIR, DesignIR], list[SlideIR]]):
    name = "execution"

    async def run(self, input: tuple[ContentIR, DesignIR]) -> list[SlideIR]:
        raise NotImplementedError(
            "Implement narrative-to-slide planning and stable editable element IDs."
        )

    async def revise(
        self,
        slide: SlideIR,
        critique: CritiqueIR,
        content: ContentIR,
        design: DesignIR,
    ) -> SlideIR | None:
        """Return a revised slide, or None when the critique cannot be safely fixed."""
        raise NotImplementedError("Implement element-targeted revision from critique issues.")
