"""One registry for schema discovery, validation and dispatch."""

from collections.abc import Callable
from pathlib import Path
from typing import Generic, TypeVar, get_type_hints

from filelock import FileLock
from pydantic import Field, PrivateAttr, ValidationError

from agentic_presentation.schemas import StrictModel

from .academy import get_reference_styles
from .allocation import allocate_deck_layouts
from .art_direction import design_deck
from .atomic import compose_atomic_slide
from .atomic_catalog import find_atomic_layouts
from .atomic_themes import get_theme_tokens
from .automatic import compose_deck
from .cases import find_design_cases, forget_design_case, remember_design_case
from .deck_audit import audit_deck_design
from .deck_vision import refine_deck_design
from .design_grammar import get_composition_advice
from .direction import design_library, recommend_design
from .editions import get_art_directions
from .layouts import get_design_system, query_layouts
from .pages import inspect_slide, put_slide, validate_slide
from .preflight import preflight_canvas
from .quality import apply_slide_patch, get_task_status, record_review, validate_deck
from .rendering import export_pptx, render_deck, render_slide
from .revision import propose_slide_revision
from .source import inspect_source, list_assets
from .vision import refine_slide_design
from .visual import analyze_render
from .workspace import (
    Workspace,
    create_presentation_workspace,
    get_capabilities,
    safe_child,
    workspace,
)

T = TypeVar("T", bound=StrictModel)


class Error(StrictModel):
    code: str
    message: str


class Result(StrictModel, Generic[T]):
    ok: bool
    data: T | None = None
    error: Error | None = None
    images: list[str] = Field(default_factory=list)
    _snapshots: tuple[bytes, ...] = PrivateAttr(default=())

    def capture(self) -> None:
        # Keep the returned pixels tied to their evidence even with concurrent clients.
        self._snapshots = tuple(Path(path).read_bytes() for path in self.images)

    @property
    def snapshots(self) -> tuple[bytes, ...]:
        return self._snapshots


class Tool:
    def __init__(self, fn: Callable):
        self.fn = fn
        types = get_type_hints(fn)
        self.input = types["request"]
        self.output = Result[types["return"]]

    def schema(self) -> dict:
        return {
            "name": self.fn.__name__,
            "description": self.fn.__doc__,
            "inputSchema": self.input.model_json_schema(),
            "outputSchema": self.output.model_json_schema(),
        }

    def invoke(self, root: Path, args: dict) -> Result:
        request = self.input.model_validate(args)
        if isinstance(request, Workspace):
            path = workspace(root, request.workspace_id)
            with FileLock(safe_child(path, ".lock"), timeout=15):
                data = self.fn(path, request)
                result = self.output(ok=True, data=data, images=getattr(data, "images", []))
                result.capture()
                return result
        return self.output(ok=True, data=self.fn(root, request))


TOOLS = {
    fn.__name__: Tool(fn)
    for fn in (
        get_capabilities,
        find_design_cases,
        remember_design_case,
        forget_design_case,
        find_atomic_layouts,
        get_theme_tokens,
        get_reference_styles,
        get_composition_advice,
        get_art_directions,
        compose_atomic_slide,
        design_library,
        recommend_design,
        design_deck,
        create_presentation_workspace,
        list_assets,
        inspect_source,
        get_design_system,
        query_layouts,
        preflight_canvas,
        allocate_deck_layouts,
        compose_deck,
        put_slide,
        inspect_slide,
        validate_slide,
        render_slide,
        render_deck,
        analyze_render,
        audit_deck_design,
        refine_slide_design,
        refine_deck_design,
        export_pptx,
        propose_slide_revision,
        apply_slide_patch,
        record_review,
        validate_deck,
        get_task_status,
    )
}


def invoke(root: Path, name: str, args: dict) -> Result:
    if name not in TOOLS:
        return Result(ok=False, error=Error(code="unknown_tool", message=name))
    try:
        return TOOLS[name].invoke(root.resolve(), args)
    except ValidationError as exc:
        code = "invalid_input"
        msg = " | ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors()[:5])
    except (ValueError, TypeError, FileNotFoundError, ImportError, TimeoutError) as exc:
        code = type(exc).__name__
        msg = str(exc)[:500]
    except Exception as exc:  # noqa: BLE001 - transport boundary for optional backends
        code = "execution_failed"
        msg = f"{type(exc).__name__}: {str(exc)[:400]}"
    return TOOLS[name].output(ok=False, error=Error(code=code, message=msg))
