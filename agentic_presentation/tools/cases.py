"""Opt-in local design precedents. Store closed vocabulary, never source copy or pixels."""

import re
from collections import Counter
from pathlib import Path
from typing import Literal
from zipfile import BadZipFile

from filelock import FileLock
from pydantic import Field

from agentic_presentation.schemas import StrictModel

from .atomic import Compose, compose_atomic_slide
from .atomic_catalog import AtomicContent, Lookup, find_atomic_layouts
from .atomic_themes import ThemeKey
from .direction import resolve
from .guidebook import AUDIENCES, INDUSTRIES, PURPOSES, RELATIONS
from .pages import Page, inspect
from .quality import status
from .treatments import Treatment, choices
from .workspace import safe_child, save, workspace


class CaseContext(StrictModel):
    industry: str = Field(default="general", max_length=64)
    purpose: str = Field(max_length=64)
    audience: str = Field(max_length=64)
    relationship: str = Field(max_length=64)
    medium: Literal["screen", "handout", "stage"] = "screen"

    def canonical(self):
        return CaseContext(
            industry=resolve(INDUSTRIES, self.industry, "industry"),
            purpose=resolve(PURPOSES, self.purpose, "purpose"),
            audience=resolve(AUDIENCES, self.audience, "audience"),
            relationship=resolve(RELATIONS, self.relationship, "relationship"),
            medium=self.medium,
        )


class Recipe(StrictModel):
    layout: str
    theme: ThemeKey
    treatment: Treatment = "classic"


class DesignCase(Recipe):
    context: CaseContext
    deck_evidence: str = Field(pattern=r"^[0-9a-f]{64}$")


class CaseBook(StrictModel):
    version: Literal[1] = 1
    entries: dict[int, DesignCase] = Field(default_factory=dict, max_length=50)


def book_path(folder: Path) -> Path:
    return safe_child(folder, "design-cases.json")


def read_book(folder: Path) -> CaseBook:
    path = book_path(folder)
    return CaseBook.model_validate_json(path.read_bytes()) if path.is_file() else CaseBook()


class Remember(Page):
    context: CaseContext
    deck_evidence: str = Field(pattern=r"^[0-9a-f]{64}$")
    source: Compose


def remember_design_case(folder: Path, request: Remember) -> DesignCase:
    """Opt in one reviewed atomic page for reuse under this local root. Supply its original
    compose request, context and current deck_evidence. One entry per slide position.
    """
    context = request.context.canonical()
    if not isinstance(request.source.theme, str):
        raise TypeError("Only named themes can be remembered")
    state = status(folder)
    if not state.complete or state.deck_evidence != request.deck_evidence:
        raise ValueError("Requires a complete, current deck and its matching evidence")
    original = compose_atomic_slide(folder, request.source)
    if original.plan != inspect(folder, request.position).slide.plan:
        raise ValueError("Source must reproduce the reviewed plan exactly")
    entry = DesignCase(
        layout=original.layout,
        theme=request.source.theme,
        treatment=request.source.treatment,
        context=context,
        deck_evidence=request.deck_evidence,
    )
    book = read_book(folder)
    book.entries[request.position] = entry
    save(book_path(folder), book)
    return entry


class Forgotten(StrictModel):
    removed: bool


def forget_design_case(folder: Path, request: Page) -> Forgotten:
    """Withdraw one position from local retrieval, including after its evidence expires."""
    book = read_book(folder)
    removed = book.entries.pop(request.position, None)
    if removed:
        save(book_path(folder), book)
    return Forgotten(removed=removed is not None)


class Recall(StrictModel):
    context: CaseContext
    content: AtomicContent
    tags: list[str] = Field(default_factory=list, max_length=12)
    theme: ThemeKey | None = None


class Precedent(Recipe):
    reviewed_decks: int


class Suggestions(StrictModel):
    candidates: list[Precedent]
    skipped_workspaces: int


def find_design_cases(root: Path, request: Recall) -> Suggestions:
    """Suggest opt-in layouts, treatments and themes for matching context and valid new slots.
    Counts are distinct, currently approved workspaces. Never auto-apply a suggestion.
    """
    context = request.context.canonical()
    matches = find_atomic_layouts(
        root, Lookup(content=request.content, tags=request.tags, limit=15)
    )
    eligible = {item.key for item in matches.candidates}
    counts = Counter()
    skipped = 0
    if not eligible or not root.is_dir():
        return Suggestions(candidates=[], skipped_workspaces=0)
    # Do not hold the destination workspace lock while opening a precedent. Recheck
    # all evidence under the source lock and do not expose any workspace identifiers.
    for child in root.iterdir():
        if not re.fullmatch(r"[a-f0-9]{32}", child.name):
            continue
        try:
            folder = safe_child(root, child.name)
            if not book_path(folder).is_file():
                continue
            folder = workspace(root, child.name)
            with FileLock(safe_child(folder, ".lock"), timeout=0):
                cases = [
                    item
                    for item in read_book(folder).entries.values()
                    if item.context == context
                    and item.layout in eligible
                    and item.treatment in choices(item.layout, bool(request.content.image))
                    and request.theme in (None, item.theme)
                ]
                if not cases:
                    continue
                state = status(folder)
                if state.complete:
                    counts.update(
                        {
                            (item.layout, item.theme, item.treatment)
                            for item in cases
                            if item.deck_evidence == state.deck_evidence
                        }
                    )
        except (OSError, ValueError, BadZipFile):
            skipped += 1
    return Suggestions(
        candidates=[
            Precedent(layout=key[0], theme=key[1], treatment=key[2], reviewed_decks=counts[key])
            for key in sorted(counts, key=lambda k: (-counts[k], k))
        ],
        skipped_workspaces=skipped,
    )
