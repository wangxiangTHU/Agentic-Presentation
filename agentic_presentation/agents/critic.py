"""Critic agent contract; deterministic checks remain separate."""
from agentic_presentation.agents.base import Agent
from agentic_presentation.schemas import CritiqueIR, SlideIR


class CriticAgent(Agent[SlideIR, CritiqueIR]):
    name = "critic"

    async def run(self, input: SlideIR) -> CritiqueIR:
        raise NotImplementedError(
            "Connect multimodal visual inspection after rendering; do not claim "
            "visual quality from Slide IR alone."
        )
