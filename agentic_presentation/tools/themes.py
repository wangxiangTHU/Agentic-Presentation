"""Built-in designs return ordinary editable tokens, with no runtime dependency on presets."""

from typing import Literal

from agentic_presentation.schemas import DesignTokens, StrictModel


class ThemeRequest(StrictModel):
    theme: Literal["editorial", "harbor", "press", "signal"] = "editorial"


PRESETS = {
    "editorial": DesignTokens(),
    "harbor": DesignTokens(
        theme_name="harbor",
        background="#FAF8F1",
        foreground="#082F32",
        accent="#B84320",
        muted="#70908A",
        inverse_accent="#FFB763",
        title_size=34,
        body_size=19,
        margin=0.72,
        gap=0.28,
        photo_share=0.49,
        display_scale=1.48,
    ),
    "press": DesignTokens(
        theme_name="press",
        background="#FCF3E4",
        foreground="#3A201F",
        accent="#9A3033",
        muted="#9A8176",
        inverse_accent="#F7C48B",
        title_size=32,
        body_size=18,
        margin=0.82,
        gap=0.32,
        photo_share=0.44,
        display_scale=1.50,
    ),
    "signal": DesignTokens(
        theme_name="signal",
        background="#101A30",
        foreground="#F4F8FF",
        accent="#72E4D0",
        muted="#879CB5",
        inverse_accent="#0056B3",
        title_size=35,
        body_size=19,
        margin=0.62,
        gap=0.21,
        photo_share=0.53,
        display_scale=1.32,
    ),
}


def page_tokens(tokens: DesignTokens, tone: str) -> DesignTokens:
    if tone == "base":
        return tokens
    return tokens.model_copy(
        update={
            "foreground": tokens.background,
            "background": tokens.foreground,
            "accent": tokens.inverse_accent,
            "inverse_accent": tokens.accent,
        }
    )
