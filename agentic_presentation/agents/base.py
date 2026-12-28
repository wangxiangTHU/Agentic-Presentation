"""Agent contracts. Implementations should be stateless where possible."""
from abc import ABC, abstractmethod
from typing import Generic, TypeVar

I = TypeVar("I")
O = TypeVar("O")


class Agent(ABC, Generic[I, O]):
    name: str

    @abstractmethod
    async def run(self, input: I) -> O:
        """Execute one bounded unit of work."""
