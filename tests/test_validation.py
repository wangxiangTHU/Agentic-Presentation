from agentic_presentation.engines.validation import validate_slide
from agentic_presentation.schemas import ElementType, SlideElement, SlideIR


def test_detects_out_of_bounds_element():
    slide = SlideIR(
        slide_id="s1",
        title="Test",
        purpose="test",
        elements=[
            SlideElement(
                id="e1", type=ElementType.TEXT, x=12, y=1, width=2, height=1, text="overflow"
            )
        ],
    )
    result = validate_slide(slide)
    assert not result.passed
    assert result.issues[0].code == "element_out_of_bounds"


def test_valid_slide_passes():
    slide = SlideIR(
        slide_id="s1",
        title="Test",
        purpose="test",
        elements=[
            SlideElement(
                id="title", type=ElementType.TEXT, x=1, y=1, width=8, height=1, text="Hello"
            )
        ],
    )
    assert validate_slide(slide).passed
