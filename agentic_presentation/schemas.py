"""Typed intermediate representations shared by agents and engines."""

from __future__ import annotations

import sys
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True, allow_inf_nan=False)


class Evidence(StrictModel):
    source_id: str
    locator: str | None = None
    quote: str | None = None
    confidence: float = Field(default=1.0, ge=0, le=1)


class Claim(StrictModel):
    id: str
    text: str
    claim_type: Literal["fact", "analysis", "forecast", "recommendation"] = "fact"
    evidence: list[Evidence] = Field(default_factory=list)
    requires_verification: bool = False


class ContentIR(StrictModel):
    title: str
    audience: str = "general"
    objective: str
    claims: list[Claim] = Field(default_factory=list)
    source_ids: list[str] = Field(default_factory=list)
    narrative: list[NarrativeSection] = Field(default_factory=list)


class NarrativeSection(StrictModel):
    id: str
    title: str
    takeaway: str
    claim_ids: list[str] = Field(default_factory=list)
    slide_purpose: str


Color = Annotated[str, Field(pattern=r"^#[a-fA-F0-9]{6}$")]
Identifier = Annotated[str, Field(pattern=r"^[a-zA-Z][a-zA-Z0-9_-]{0,47}$")]
Role = Literal[
    "cover",
    "statement",
    "agenda",
    "comparison",
    "timeline",
    "process",
    "metrics",
    "chart",
    "architecture",
    "case",
    "risk",
    "roadmap",
    "conclusion",
    "closing",
]
Kind = Literal["text", "metric", "image", "bar"]
Copy = Annotated[str, Field(min_length=1, max_length=500, pattern=r"\S")]


class BarValue(StrictModel):
    label: str = Field(min_length=1, max_length=25, pattern=r"\S")
    value: float = Field(ge=0, le=1e12, strict=True)


class ImagePlacement(StrictModel):
    """Relative position in the available padding (contain) or overflow (cover)."""

    fit: Literal["contain", "cover"] = "contain"
    focus_x: float = Field(0.5, ge=0, le=1)
    focus_y: float = Field(0.5, ge=0, le=1)


class Component(ImagePlacement):
    id: Identifier
    kind: Kind = "text"
    bind: Identifier


LayoutId = Literal[
    "display",
    "opening",
    "index",
    "rail",
    "spread",
    "matrix",
    "bars-inline",
    "bars-stacked",
    "columns",
    "media-side",
    "media-top",
    "media-pair",
    "photo-cover",
    "photo-inset",
    "photo-left",
    "photo-right",
    "panorama",
    "diptych",
    "triptych",
    "focus",
    "parallel",
    "schedule",
]


class PagePlan(StrictModel):
    """Canonical values. An image binding holds the asset filename."""

    slide_id: Identifier
    title: Annotated[str, Field(min_length=1, max_length=85, pattern=r"\S")]
    purpose: Copy
    role: Role
    layout_id: LayoutId | None = None
    tone: Literal["base", "contrast"] = "base"
    content: dict[Identifier, Copy | BarValue] = Field(default_factory=dict, max_length=6)
    components: list[Component] = Field(default_factory=list, max_length=6)
    source_claim_ids: list[Identifier] = Field(default_factory=list, max_length=30)
    evidence: list[Evidence] = Field(default_factory=list, max_length=30)


class DesignTokens(StrictModel):
    theme_name: str = "editorial"
    inverse_accent: Color = "#F6BD64"
    photo_share: float = Field(0.50, ge=0.38, le=0.60)
    display_scale: float = Field(1.45, ge=1.1, le=1.8)
    background: Color = "#F5F4EF"
    foreground: Color = "#172B3B"
    accent: Color = "#315A91"
    muted: Color = "#687681"
    font_family: str = Field(
        default="DejaVu Sans" if sys.platform.startswith("linux") else "Arial",
        pattern=r"^[\w -]{1,64}$",
    )
    title_size: float = Field(30, ge=20, le=48)
    body_size: float = Field(18, ge=12, le=32)
    margin: float = Field(0.65, ge=0.35, le=1)
    gap: float = Field(0.25, ge=0.12, le=0.4)
    columns: Literal[12] = 12
    line_pt: float = Field(2, ge=1, le=5)
    radius: float = Field(0, ge=0, le=0.2)


class DesignIR(StrictModel):
    tokens: DesignTokens = Field(default_factory=DesignTokens)
    layout_preferences: list[str] = Field(default_factory=lambda: ["title-and-content"])
    rationale: str = ""
    principles: tuple[str, ...] = (
        "One takeaway per slide",
        "Align related values",
        "Reserve whitespace around evidence",
    )
    max_components: int = Field(6, ge=1, le=6)


class ElementType(StrEnum):
    TEXT = "text"
    RECT = "rect"
    LINE = "line"
    IMAGE = "image"


class SlideElement(ImagePlacement):
    id: str
    type: ElementType
    x: float = Field(ge=0)
    y: float = Field(ge=0)
    width: float = Field(gt=0)
    height: float = Field(gt=0)
    text: str | None = None
    role: str = "body"
    align: Literal["left", "center", "right"] = "left"
    font_size: float | None = None
    color: str | None = None
    fill: str | None = None
    asset: str | None = None


class SlideIR(StrictModel):
    slide_id: str
    title: str
    purpose: str
    width: float = Field(13.333, gt=0)
    height: float = Field(7.5, gt=0)
    role: Role = "statement"
    tokens: DesignTokens = Field(default_factory=DesignTokens)
    plan: PagePlan | None = None
    elements: list[SlideElement] = Field(default_factory=list)
    source_claim_ids: list[str] = Field(default_factory=list)


class CritiqueSeverity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class CritiqueIssue(StrictModel):
    code: str
    severity: CritiqueSeverity
    message: str
    element_id: str | None = None
    suggested_fix: str | None = None
    location: str | None = None
    suggested_value: str | None = None
    blocking: bool = False

    @property
    def blocks_delivery(self) -> bool:
        return self.blocking or self.severity == CritiqueSeverity.ERROR


class CritiqueIR(StrictModel):
    slide_id: str
    issues: list[CritiqueIssue] = Field(default_factory=list)
    passed: bool
    summary: str = ""


class PresentationIR(StrictModel):
    content: ContentIR
    design: DesignIR
    slides: list[SlideIR] = Field(default_factory=list)
