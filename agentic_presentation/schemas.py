"""Typed intermediate representations shared by agents and engines."""
from __future__ import annotations

from enum import StrEnum
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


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
    narrative: list["NarrativeSection"] = Field(default_factory=list)


class NarrativeSection(StrictModel):
    id: str
    title: str
    takeaway: str
    claim_ids: list[str] = Field(default_factory=list)
    slide_purpose: str


class DesignTokens(StrictModel):
    theme_name: str = "editorial"
    background: str = "#F5F4EF"
    foreground: str = "#172B3B"
    accent: str = "#315A91"
    muted: str = "#687681"
    font_family: str = "Aptos"
    title_size: float = 28
    body_size: float = 16


class DesignIR(StrictModel):
    tokens: DesignTokens = Field(default_factory=DesignTokens)
    layout_preferences: list[str] = Field(default_factory=lambda: ["title-and-content"])
    rationale: str = ""


class ElementType(StrEnum):
    TEXT = "text"
    RECT = "rect"
    LINE = "line"


class SlideElement(StrictModel):
    id: str
    type: ElementType
    x: float = Field(ge=0)
    y: float = Field(ge=0)
    width: float = Field(gt=0)
    height: float = Field(gt=0)
    text: str | None = None
    role: str = "body"
    font_size: float | None = None
    color: str | None = None
    fill: str | None = None


class SlideIR(StrictModel):
    slide_id: str
    title: str
    purpose: str
    width: float = 13.333
    height: float = 7.5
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


class CritiqueIR(StrictModel):
    slide_id: str
    issues: list[CritiqueIssue] = Field(default_factory=list)
    passed: bool
    summary: str = ""


class PresentationIR(StrictModel):
    content: ContentIR
    design: DesignIR
    slides: list[SlideIR] = Field(default_factory=list)
