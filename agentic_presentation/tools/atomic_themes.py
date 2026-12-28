"""Appearance only. No slide roles, media ratios, example decks or preferred layouts."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field

from agentic_presentation.engines.validation import font_available
from agentic_presentation.schemas import Color, Font, StrictModel

ThemeKey = Literal["tech", "stage", "consulting", "magazine"]


class ThemeTokens(StrictModel):
    background: Color
    foreground: Color
    accent: Color
    on_accent: Color
    surface: Color
    secondary: Color
    neutral_bar: Color
    title_font: Font
    body_font: Font
    number_font: Font
    display_pt: int = Field(ge=36, le=60)
    heading_pt: int = Field(ge=26, le=36)
    body_pt: int = Field(ge=16, le=22)
    label_pt: int = Field(ge=13, le=17)
    margin: float = Field(ge=0.55, le=0.9)
    gap: float = Field(ge=0.18, le=0.38)
    radius: float = Field(ge=0, le=0.24)


class TokenQuery(StrictModel):
    theme: ThemeKey | None = None


class TokenLibrary(StrictModel):
    themes: dict[ThemeKey, ThemeTokens]


@lru_cache(maxsize=1)
def fonts():
    def pick(*names):
        return next((name for name in names if font_available(name)), names[-1])

    sans = pick(
        "Microsoft YaHei",
        "Noto Sans CJK SC",
        "PingFang SC",
        "WenQuanYi Zen Hei",
        "Arial",
        "DejaVu Sans",
    )
    serif = pick("SimSun", "Noto Serif CJK SC", "Songti SC", sans)
    return sans, serif, pick("Arial", "DejaVu Sans", sans), pick("Georgia", "DejaVu Serif", sans)


def palettes():
    sans, serif, latin, roman = fonts()

    def palette(colors, faces, points, spacing):
        paper, ink, accent, on_accent, surface, secondary, bar = colors.split()
        title, body, digits = faces
        display, heading, regular, label = points
        margin, gap, radius = spacing
        return ThemeTokens(
            background=paper,
            foreground=ink,
            accent=accent,
            on_accent=on_accent,
            surface=surface,
            secondary=secondary,
            neutral_bar=bar,
            title_font=title,
            body_font=body,
            number_font=digits,
            display_pt=display,
            heading_pt=heading,
            body_pt=regular,
            label_pt=label,
            margin=margin,
            gap=gap,
            radius=radius,
        )

    return {
        "tech": palette(
            "#F5F9FF #0F2246 #1454CD #FFFFFF #E2EDFF #405672 #718FBF",
            (sans, sans, latin),
            (49, 33, 19, 15),
            (0.66, 0.24, 0.14),
        ),
        "stage": palette(
            "#0B1020 #F8FAFF #7DF0CA #091C21 #19243C #B9C9DF #7388AC",
            (sans, sans, latin),
            (54, 35, 20, 16),
            (0.69, 0.29, 0.19),
        ),
        "consulting": palette(
            "#FFFFFF #102840 #004C70 #FFFFFF #E9EFF1 #465A69 #7392A2",
            (sans, sans, latin),
            (44, 31, 18, 14),
            (0.61, 0.22, 0),
        ),
        "magazine": palette(
            "#FBF6EB #2D201B #A23117 #FFF9EE #F1E8D7 #675346 #957967",
            (serif, sans, roman),
            (51, 34, 19, 15),
            (0.83, 0.34, 0),
        ),
    }


def get_theme_tokens(root: Path, request: TokenQuery) -> TokenLibrary:
    """Get pure colors, type, corners and spacing. Keys tech, stage, consulting and magazine work with every atomic layout. Fonts are resolved on this machine."""
    themes = palettes()
    return TokenLibrary(themes={request.theme: themes[request.theme]} if request.theme else themes)
