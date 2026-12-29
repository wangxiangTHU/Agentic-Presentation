"""Typed intermediate representations shared by agents and engines."""

from __future__ import annotations

import sys
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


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


class BridgeStep(StrictModel):
    label: str = Field(min_length=1, max_length=24, pattern=r"\S")
    delta: int = Field(strict=True, ge=-(10**9), le=10**9)


class BridgeValue(StrictModel):
    """Exact integer units. Include expected_end to independently reconcile the total."""

    start: int = Field(strict=True, ge=0, le=10**9)
    start_label: str = Field(min_length=1, max_length=24, pattern=r"\S")
    end_label: str = Field(min_length=1, max_length=24, pattern=r"\S")
    unit: str = Field(min_length=1, max_length=10, pattern=r"\S")
    steps: list[BridgeStep] = Field(min_length=1, max_length=6)
    expected_end: int | None = Field(default=None, strict=True, ge=0)

    @model_validator(mode="after")
    def reconcile(self):
        balance = peak = self.start
        for step in self.steps:
            balance += step.delta
            if balance < 0:
                raise ValueError("Bridge balances must stay nonnegative")
            peak = max(peak, balance)
        if peak == 0 or (self.expected_end is not None and balance != self.expected_end):
            raise ValueError("Bridge needs a positive peak and a reconciled end value")
        return self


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


Unit = Annotated[float, Field(ge=0, le=1)]
Paint = Color | Literal["background", "foreground", "accent", "muted", "inverse_accent"]
PointSize = Annotated[float, Field(ge=9, le=200)]


class Subject(StrictModel):
    """Region to preserve in the source photo. Fractions of width/height from top left."""

    left: Unit
    top: Unit
    right: Unit
    bottom: Unit

    @model_validator(mode="after")
    def ordered(self):
        if self.left >= self.right or self.top >= self.bottom:
            raise ValueError("The subject must have positive width and height")
        return self


class Frame(StrictModel):
    """Coordinates in inches from the top left. IDs bind directly to content keys."""

    id: Identifier
    x: float = Field(ge=0, le=20)
    y: float = Field(ge=0, le=20)
    width: float = Field(gt=0, le=20)
    height: float = Field(gt=0, le=20)
    over: list[Identifier] = Field(default_factory=list, max_length=80)
    locked: bool = False


Font = Annotated[str, Field(pattern=r"^[\w -]{1,64}$")]


class TextFrame(Frame):
    unit_scale: float = Field(1, ge=0.42, le=1)
    emphasis: tuple[Copy, Color] | None = None
    vertical: bool = False
    tracking_em: float = Field(0, ge=0, le=0.2)
    font_family: Font | None = None
    kind: Literal["text"]
    size: PointSize
    bold: bool | None = None
    color: Paint | None = None
    align: Literal["left", "center", "right"] = "left"
    grow: bool = False
    balance: bool = False
    keep_together: list[Copy] = Field(default_factory=list, max_length=20)
    min_size: PointSize | None = None

    @model_validator(mode="after")
    def bounded(self):
        if self.min_size is not None and self.min_size > self.size:
            raise ValueError("min_size cannot exceed size")
        return self


class PhotoFrame(Frame, ImagePlacement):
    kind: Literal["image"]
    subject: Subject | None = None


FADE_STOPS = ((0, 1.0), (40, 0.81), (80, 0.12), (100, 0.0))


class Material(StrictModel):
    radial: bool = False
    geometry: Literal["rect", "ellipse", "orbit"] = "rect"
    stops: list[tuple[Unit, Color]] | None = Field(None, min_length=2, max_length=8)
    angle: int = Field(0, ge=0, lt=360)
    shadow: Color | None = None

    @model_validator(mode="after")
    def ordered(self):
        if self.stops and any(a[0] >= b[0] for a, b in zip(self.stops, self.stops[1:])):
            raise ValueError("Gradient positions must increase")
        return self


class Surface(Frame):
    material: Material | None = None

    @model_validator(mode="after")
    def compatible(self):
        if self.material and (
            self.fade_from
            or (
                self.contour
                and (
                    self.material.geometry != "rect"
                    or self.material.radial
                    or self.material.shadow
                    or not self.material.stops
                    or self.radius
                )
            )
        ):
            raise ValueError("Custom contours accept linear gradients only")
        return self

    contour: list[tuple[Unit, Unit]] | None = Field(None, min_length=3, max_length=160)
    opacity: Unit = 1
    fade_from: Literal["left", "right", "top", "bottom"] | None = None
    strength: Unit = 0.9
    radius: float = Field(0, ge=0, le=0.5)
    kind: Literal["rect"]
    fill: Paint


class PeakFill(StrictModel):
    """Resolve all tied maxima from the current series, including after a patch."""

    kind: Literal["series_peak"]
    peak: Paint
    other: Paint


class BarFrame(Frame):
    """One editable horizontal bar. All bars on this canvas share one scale."""

    kind: Literal["bar"]
    series: Identifier | None = None
    font_family: Font | None = None
    fill: Paint | PeakFill = "accent"
    color: Paint = "foreground"
    size: PointSize = 18
    label_width: float = Field(default=2.2, gt=0, le=12)
    value_width: float = Field(default=1.0, gt=0, le=12)


class BridgeFrame(Frame):
    """Waterfall chart including a starting value, contributions and a computed end."""

    kind: Literal["bridge"]
    size: PointSize = 17
    color: Paint = "foreground"
    fill: Paint = "accent"
    total: Paint = "foreground"


Layer = Annotated[
    TextFrame | PhotoFrame | Surface | BarFrame | BridgeFrame, Field(discriminator="kind")
]


class FreeCanvas(StrictModel):
    """Ordered back to front. Only declared underlays may overlap later layers."""

    layers: list[Layer] = Field(min_length=1, max_length=80)
    background: Paint | None = None
    x_guides: list[float] = Field(default_factory=list, max_length=32)
    y_guides: list[float] = Field(default_factory=list, max_length=32)


class PagePlan(StrictModel):
    """Canonical values. An image binding holds the asset filename."""

    slide_id: Identifier
    title: Annotated[str, Field(min_length=1, max_length=85, pattern=r"\S")]
    purpose: Copy
    role: Role
    layout_id: LayoutId | None = None
    tone: Literal["base", "contrast"] = "base"
    canvas: FreeCanvas | None = None
    content: dict[Identifier, Copy | BarValue | BridgeValue] = Field(
        default_factory=dict, max_length=80
    )
    components: list[Component] = Field(default_factory=list, max_length=6)
    source_claim_ids: list[Identifier] = Field(default_factory=list, max_length=30)
    evidence: list[Evidence] = Field(default_factory=list, max_length=30)

    @model_validator(mode="after")
    def bindings(self):
        if self.canvas is None:
            if any(isinstance(v, BridgeValue) for v in self.content.values()):
                raise ValueError("A waterfall requires a canvas")
            if len(self.content) > 6:
                raise ValueError("Use a canvas for more than six content entries")
            return self
        if self.layout_id or self.components:
            raise ValueError("A canvas supplies all geometry. Omit layout_id and components")
        seen = {}
        bound = set()
        for layer in self.canvas.layers:
            if layer.id in seen:
                raise ValueError(f"Duplicate layer {layer.id}")
            for other in layer.over:
                if seen.get(other) not in ("rect", "image"):
                    raise ValueError(f"{layer.id}: over must name an earlier rectangle or photo")
            seen[layer.id] = layer.kind
            if layer.id == "title" or layer.kind == "rect":
                continue
            bound.add(layer.id)
            value = self.content.get(layer.id)
            if (
                value is None
                or (layer.kind == "bar") != isinstance(value, BarValue)
                or (layer.kind == "bridge") != isinstance(value, BridgeValue)
            ):
                raise ValueError(f"{layer.id}: missing or incompatible content")
            if layer.kind == "image" and not value.lower().endswith((".png", ".jpg", ".jpeg")):
                raise ValueError(f"{layer.id}: expected a PNG or JPEG asset")
        if seen.get("title") != "text" or bound != set(self.content):
            raise ValueError("Provide a title text frame and exactly one layer per content key")
        return self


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
    emphasis: tuple[Copy, Color] | None = None
    unit_scale: float = Field(1, ge=0.42, le=1)
    material: Material | None = None
    contour: list[tuple[Unit, Unit]] | None = Field(None, min_length=3, max_length=160)
    opacity: Unit = 1
    fade_from: Literal["left", "right", "top", "bottom"] | None = None
    strength: Unit = 0.9
    vertical: bool = False
    tracking_em: float = Field(0, ge=0, le=0.2)
    radius: float = Field(0, ge=0, le=0.5)
    font_family: Font | None = None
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
    bold: bool | None = None
    over: tuple[str, ...] = ()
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
