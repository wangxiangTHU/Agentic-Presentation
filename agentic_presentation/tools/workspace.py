"""Only the operator chooses the root. Hosts address tasks by opaque IDs."""

import os
import re
import shutil
import sys
from importlib.util import find_spec
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4

from pydantic import Field

from agentic_presentation.schemas import ContentIR, DesignIR, StrictModel

TaskId = Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]
FileName = Annotated[str, Field(pattern=r"^[\w-][\w .-]{0,115}\.[a-zA-Z0-9]{1,8}$")]
Aspect = Literal["16:9", "4:3"]


class Empty(StrictModel):
    pass


class Capabilities(StrictModel):
    pdf: bool
    html_screenshot: bool
    image_response: bool = True
    editable_pptx: bool = True
    free_canvas: bool = True
    max_canvas_layers: int = 80
    pptx_preview: Literal["powerpoint", "libreoffice"] | None
    aspects: tuple[Aspect, ...] = ("16:9", "4:3")
    model_required_by_server: bool = False


def browser_path() -> Path | None:
    if not find_spec("playwright"):
        return None
    configured = os.getenv("PRESENTATION_CHROME")
    if configured:
        return Path(configured) if Path(configured).is_file() else None
    for name in ("chromium", "chromium-browser", "google-chrome", "chrome", "msedge"):
        if path := shutil.which(name):
            return Path(path)
    for path in (
        Path(os.environ.get("ProgramFiles", "C:/Program Files"))
        / "Google/Chrome/Application/chrome.exe",
        Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)"))
        / "Microsoft/Edge/Application/msedge.exe",
        Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
    ):
        if path.is_file():
            return path
    from playwright.sync_api import sync_playwright

    with sync_playwright() as engine:
        path = Path(engine.chromium.executable_path)
        return path if path.is_file() else None


def office_backend() -> Literal["powerpoint", "libreoffice"] | None:
    if shutil.which("soffice") and find_spec("pypdfium2"):
        return "libreoffice"
    if sys.platform == "win32" and find_spec("win32com"):
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"PowerPoint.Application\CLSID"):
                return "powerpoint"
        except OSError:
            pass
    return None


def get_capabilities(root: Path, request: Empty) -> Capabilities:
    """Discover installed dependencies. Rendering also requires a usable local session."""
    return Capabilities(
        pdf=bool(find_spec("pdfplumber")),
        html_screenshot=bool(browser_path()),
        pptx_preview=office_backend(),
    )


class Task(StrictModel):
    slide_count: int = Field(ge=1, le=50, strict=True)
    aspect: Aspect = "16:9"
    language: str = Field(default="en", min_length=1, max_length=32)
    format: Literal["pptx"] = "pptx"
    design: DesignIR = Field(default_factory=DesignIR)
    content: ContentIR | None = None


class Workspace(StrictModel):
    workspace_id: TaskId


class Created(Workspace):
    path: str
    task: Task


def safe_child(folder: Path, name: str) -> Path:
    if (
        not name
        or Path(name).name != name
        or name in {".", ".."}
        or "/" in name
        or "\\" in name
        or ":" in name
        or re.fullmatch(
            r"CON|AUX|PRN|NUL|COM[1-9]|LPT[1-9]", name.split(".")[0].strip(), re.IGNORECASE
        )
    ):
        raise ValueError("Invalid workspace path")
    child = folder / name
    if child.is_symlink() or child.resolve() != folder.resolve() / name:
        raise ValueError("Invalid workspace path")
    return child


def atomic(path: Path, data: bytes) -> None:
    tmp = path.with_name(f".{uuid4().hex}.tmp")
    try:
        tmp.write_bytes(data)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def save(path: Path, model: StrictModel) -> None:
    atomic(path, model.model_dump_json(indent=2).encode())


def create_presentation_workspace(root: Path, request: Task) -> Created:
    """Create a task. Copy your local source files into its assets directory."""
    key = uuid4().hex
    directory = root / key
    directory.mkdir(parents=True)
    for folder in ("assets", "slides", "qa"):
        (directory / folder).mkdir()
    save(directory / "task.json", request)
    return Created(workspace_id=key, path=str(directory), task=request)


def task(folder: Path) -> Task:
    return Task.model_validate_json(safe_child(folder, "task.json").read_bytes())


def workspace(root: Path, key: str) -> Path:
    directory = safe_child(root, key)
    if not directory.is_dir():
        raise FileNotFoundError("Unknown workspace")
    for name in ("assets", "slides", "qa"):
        if not safe_child(directory, name).is_dir():
            raise ValueError(f"Missing workspace directory {name}")
    return directory
