import pytest
from pydantic import ValidationError

from agentic_presentation.schemas import ElementType, SlideElement


def test_rejects_negative_geometry():
    with pytest.raises(ValidationError):
        SlideElement(id="x", type=ElementType.TEXT, x=-1, y=0, width=1, height=1)
