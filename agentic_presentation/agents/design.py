"""Design agent contract."""
from agentic_presentation.agents.base import Agent
from agentic_presentation.schemas import ContentIR, DesignIR


class DesignAgent(Agent[ContentIR, DesignIR]):
    name = "design"

    async def run(self, input: ContentIR) -> DesignIR:
        raise NotImplementedError(
            "Implement design-system selection and semantic-to-visual decisions."
        )
