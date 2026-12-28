"""Execution agent contract."""
from agentic_presentation.agents.base import Agent
from agentic_presentation.schemas import ContentIR, DesignIR, SlideIR


class ExecutionInput(ContentIR):
    """Reserved for future combined execution context."""


class ExecutionAgent(Agent[tuple[ContentIR, DesignIR], list[SlideIR]]):
    name = "execution"

    async def run(self, input: tuple[ContentIR, DesignIR]) -> list[SlideIR]:
        raise NotImplementedError(
            "Implement narrative-to-slide planning and stable editable element IDs."
        )
