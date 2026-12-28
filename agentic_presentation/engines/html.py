"""Generate self-contained HTML from resolved geometry, with no host scripts."""

import base64
from contextlib import contextmanager
from html import escape
from pathlib import Path

from agentic_presentation.schemas import SlideIR


def html(slide: SlideIR, assets: Path | None) -> str:
    t = slide.tokens
    body = [
        f"""<!doctype html><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:">
<style>
body {{ margin:0; background:{t.background}; font-family:'{t.font_family}'; }}
div,img {{position:absolute;object-fit:contain;white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.2}}
</style>"""
    ]
    for el in slide.elements:
        box = f"left:{el.x}in;top:{el.y}in;width:{el.width}in;height:{el.height}in"
        key = escape(el.id, quote=True)
        if el.type == "image":
            if assets is None:
                # Text preflight only. Absolutely positioned media cannot reflow adjacent text.
                continue
            box += f";object-fit:{el.fit};object-position:{el.focus_x * 100}% {el.focus_y * 100}%"
            data = base64.b64encode((assets / el.asset).read_bytes()).decode("ascii")
            mime = "image/png" if el.asset.lower().endswith(".png") else "image/jpeg"
            body.append(f'<img id="{key}" style="{box}" src="data:{mime};base64,{data}">')
        elif el.type == "rect":
            body.append(
                f'<div id="{key}" style="{box};background:{el.fill};border-radius:{el.radius}in"></div>'
            )
        elif el.type == "text":
            if el.vertical:
                box += ";writing-mode:vertical-rl;text-orientation:upright"
            if el.tracking_em:
                box += f";letter-spacing:{el.tracking_em}em"
            if el.font_family:
                box += f";font-family:'{el.font_family}'"
            heavy = el.bold if el.bold is not None else el.role in ("title", "metric")
            weight = 700 if heavy else 400
            style = f"{box};text-align:{el.align};font-size:{el.font_size}pt;font-weight:{weight};color:{el.color}"
            body.append(f'<div id="{key}" style="{style}">{escape(el.text)}</div>')
        else:
            raise ValueError("Unsupported preview element")
    return "\n".join(body)


@contextmanager
def browser_page(executable: Path, width: float, height: float):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=str(executable))
        try:
            yield browser.new_page(
                viewport={"width": round(width * 96), "height": round(height * 96)},
                offline=True,
            )
        finally:
            browser.close()


def measure_overflow(page, source: str) -> list[str]:
    page.set_content(source, wait_until="load", timeout=15000)
    return page.evaluate("""async () => {
        await document.fonts.ready;
        await Promise.all(Array.from(document.images, i=>i.decode()));
        return [...document.querySelectorAll('div')].filter(el =>
            el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1
        ).map(el => el.id);
    }""")


def png(page) -> bytes:
    """Retry one transient compositor failure without reloading the document."""
    from playwright.sync_api import Error

    try:
        return page.screenshot(type="png")
    except Error as exc:
        if "Unable to capture screenshot" not in str(exc):
            raise
        page.evaluate("() => new Promise(done => requestAnimationFrame(() => done(true)))")
        return page.screenshot(type="png")


def screenshot(source: str, slide: SlideIR, executable: Path) -> tuple[bytes, list[str]]:
    with browser_page(executable, slide.width, slide.height) as page:
        overflow = measure_overflow(page, source)
        return png(page), overflow
