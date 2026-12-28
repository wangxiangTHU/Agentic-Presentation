"""Deterministic layout checks, including installed font families."""

import shutil
import subprocess
import sys
from functools import lru_cache
from itertools import combinations

from agentic_presentation.schemas import CritiqueIR, CritiqueIssue, SlideIR


@lru_cache(maxsize=128)
def font_available(family: str) -> bool:
    if sys.platform == "win32":
        import winreg

        for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(
                    hive, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts"
                ) as key:
                    for index in range(winreg.QueryInfoKey(key)[1]):
                        name = winreg.EnumValue(key, index)[0].split(" (")[0]
                        if family.casefold() in name.casefold().split(" & "):
                            return True
            except OSError:
                continue
        return False
    if shutil.which("fc-list"):
        names = subprocess.check_output(["fc-list", ":", "family"], timeout=8).decode(
            errors="replace"
        )
        return family.casefold() in names.casefold().replace(",", "\n").splitlines()
    from PIL import ImageFont

    try:
        return ImageFont.truetype(family + ".ttf", 14).getname()[0].casefold() == family.casefold()
    except OSError:
        return False


def validate_slide(slide: SlideIR, *, check_font: bool = True) -> CritiqueIR:
    issues = []

    def issue(code, message, element_id=None):
        issues.append(
            CritiqueIssue(
                code=code, message=message, element_id=element_id, severity="error", blocking=True
            )
        )

    ids = set()
    for el in slide.elements:
        if el.id in ids:
            issue("duplicate_element_id", f"Duplicate ID: {el.id}", el.id)
        ids.add(el.id)
        if el.x + el.width > slide.width + 1e-6 or el.y + el.height > slide.height + 1e-6:
            issue("element_out_of_bounds", "Element exceeds slide boundaries", el.id)
        if el.type == "text" and not (el.text or "").strip():
            issue("empty_text", "Text element is empty", el.id)
        if el.type == "image" and not el.asset:
            issue("missing_asset", "No asset bound", el.id)
    for a, b in combinations(slide.elements, 2):
        if "background" in (a.role, b.role) or a.id in b.over:
            continue
        if (
            min(a.x + a.width, b.x + b.width) - max(a.x, b.x) > 1e-6
            and min(a.y + a.height, b.y + b.height) - max(a.y, b.y) > 1e-6
        ):
            issue("overlap", f"Overlaps {b.id}", a.id)
    if not slide.elements:
        issue("empty_slide", "No elements")
    if check_font:
        for family in sorted(
            {
                el.font_family or slide.tokens.font_family
                for el in slide.elements
                if el.type == "text"
            }
        ):
            if not font_available(family):
                issue("missing_font", family)
    return CritiqueIR(
        slide_id=slide.slide_id, issues=issues, passed=not issues, summary=f"{len(issues)} issue(s)"
    )
