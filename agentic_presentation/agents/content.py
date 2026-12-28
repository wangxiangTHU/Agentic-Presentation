"""Content agent contract and conservative baseline implementation."""
from agentic_presentation.agents.base import Agent
from agentic_presentation.schemas import ContentIR


class ContentAgent(Agent[str, ContentIR]):
    name = "content"

    async def run(self, input: str) -> ContentIR:
        raise NotImplementedError(
            "Connect a structured-output LLM provider to extract claims, provenance, "
            "and narrative sections. Do not silently summarize without source references."
        )
