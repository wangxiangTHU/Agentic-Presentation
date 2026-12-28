"""Deterministic slide geometry and structural validation."""
from agentic_presentation.schemas import CritiqueIR, CritiqueIssue, CritiqueSeverity, SlideIR


def validate_slide(slide: SlideIR) -> CritiqueIR:
    issues: list[CritiqueIssue] = []
    ids: set[str] = set()
    for element in slide.elements:
        if element.id in ids:
            issues.append(CritiqueIssue(
                code="duplicate_element_id", severity=CritiqueSeverity.ERROR,
                message=f"Duplicate element id: {element.id}", element_id=element.id
            ))
        ids.add(element.id)
        if element.x + element.width > slide.width or element.y + element.height > slide.height:
            issues.append(CritiqueIssue(
                code="element_out_of_bounds", severity=CritiqueSeverity.ERROR,
                message="Element exceeds slide boundaries.", element_id=element.id,
                suggested_fix="Resize or reposition this element."
            ))
        if element.type == "text" and not (element.text or "").strip():
            issues.append(CritiqueIssue(
                code="empty_text", severity=CritiqueSeverity.WARNING,
                message="Text element is empty.", element_id=element.id
            ))
    return CritiqueIR(
        slide_id=slide.slide_id,
        issues=issues,
        passed=not any(i.severity == CritiqueSeverity.ERROR for i in issues),
        summary=f"{len(issues)} issue(s) detected."
    )
