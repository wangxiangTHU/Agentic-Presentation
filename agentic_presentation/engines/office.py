"""Round trip only locally generated files, never arbitrary uploads."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageStat


def measure_page(slide):
    """For native text frames use the final glyph bounds, in PowerPoint points."""
    data = {}
    for shape in slide.Shapes:
        if shape.Type != 17:
            continue
        t = shape.TextFrame2.TextRange
        if not t.Text.strip():
            continue
        data[shape.Name] = [
            round(v, 3) for v in (t.BoundLeft, t.BoundTop, t.BoundWidth, t.BoundHeight)
        ]
    return data


def _powerpoint(path: Path, outputs: list[Path], size: tuple[int, int]) -> None:
    import pythoncom
    import win32com.client

    pythoncom.CoInitialize()
    try:
        app = win32com.client.DispatchEx("PowerPoint.Application")
        deck = app.Presentations.Open(str(path.resolve()), ReadOnly=True, WithWindow=False)
        try:
            if deck.Slides.Count != len(outputs):
                raise ValueError("PowerPoint page count mismatch")
            pages = []
            for number, output in enumerate(outputs, 1):
                slide = deck.Slides(number)
                slide.Export(str(output), "PNG", *size)
                try:
                    pages.append(measure_page(slide))
                except (AttributeError, RuntimeError, pythoncom.com_error):
                    pages.append(None)
            path.with_suffix(".bounds.json").write_text(json.dumps(pages), encoding="utf8")
        finally:
            deck.Close()
            del deck
        del app
        # PowerPoint may share a running instance with the user. Never quit it.
    finally:
        pythoncom.CoUninitialize()


def _libreoffice(path: Path, outputs: list[Path], size: tuple[int, int]) -> None:
    import pypdfium2 as pdfium

    with tempfile.TemporaryDirectory() as tmp:
        profile = (Path(tmp) / "profile").as_uri()
        subprocess.run(
            [
                "soffice",
                f"-env:UserInstallation={profile}",
                "--headless",
                "--convert-to",
                "pdf",
                "--outdir",
                tmp,
                str(path),
            ],
            stdin=subprocess.DEVNULL,
            check=True,
            capture_output=True,
            timeout=90,
        )
        with pdfium.PdfDocument(Path(tmp) / (path.stem + ".pdf")) as pdf:
            if len(pdf) != len(outputs):
                raise ValueError("LibreOffice page count mismatch")
            for i, output in enumerate(outputs):
                page = pdf[i]
                page.render(scale=size[0] / page.get_width()).to_pil().resize(size).save(output)


def roundtrip(path: Path, outputs: list[Path], size: tuple[int, int], backend: str) -> None:
    if backend == "powerpoint":
        # Keep COM in a short-lived process and bound any Office dialog hang.
        subprocess.run(
            [
                sys.executable,
                "-m",
                "agentic_presentation.engines.office",
                str(path),
                str(size[0]),
                str(size[1]),
                *map(str, outputs),
            ],
            stdin=subprocess.DEVNULL,
            check=True,
            timeout=45 + 3 * len(outputs),
            capture_output=True,
        )
    elif backend == "libreoffice":
        _libreoffice(path, outputs, size)
    else:
        raise ValueError("No supported Office renderer")
    for output in outputs:
        with Image.open(output) as im:
            if im.size != size:
                raise ValueError("Office preview dimensions mismatch")
            im.verify()


def comparison(preview: Path, export: Path, dest: Path) -> float:
    """Left is HTML, right is Office. Normalized mean pixel error is diagnostic."""
    with Image.open(preview) as a, Image.open(export) as b:
        a, b = a.convert("RGB"), b.convert("RGB")
        pair = Image.new("RGB", (a.width * 2, a.height))
        pair.paste(a)
        pair.paste(b, (a.width, 0))
        pair.save(dest)
        means = ImageStat.Stat(ImageChops.difference(a, b)).mean
        return round(sum(means) / (3 * 255), 6)


if __name__ == "__main__":
    _powerpoint(
        Path(sys.argv[1]), [Path(p) for p in sys.argv[4:]], (int(sys.argv[2]), int(sys.argv[3]))
    )
