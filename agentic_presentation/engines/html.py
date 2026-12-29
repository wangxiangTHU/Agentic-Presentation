"""Generate self-contained HTML from resolved geometry, with no host scripts."""

import base64
from contextlib import contextmanager
from html import escape
from pathlib import Path

from agentic_presentation.schemas import FADE_STOPS, SlideIR


def image_url(path: Path) -> str:
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    return f"data:{mime};base64,{data}"


def html(slide: SlideIR, assets: Path | None, *, defer_media=False) -> str:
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
            if assets is None and not defer_media:
                # Text preflight only. Absolutely positioned media cannot reflow adjacent text.
                continue
            box += f";object-fit:{el.fit};object-position:{el.focus_x * 100}% {el.focus_y * 100}%"
            if defer_media:
                body.append(f'<img id="{key}" style="{box}">')
            else:
                body.append(f'<img id="{key}" style="{box}" src="{image_url(assets / el.asset)}">')
        elif el.type == "rect":
            if el.contour:
                vertices = ",".join(f"{100 * x:.4f}% {100 * y:.4f}%" for x, y in el.contour)
                box += f";clip-path:polygon({vertices})"
            if el.opacity < 1:
                box += f";opacity:{el.opacity}"
            fill = el.fill
            if el.fade_from:
                target = {"left": "right", "right": "left", "top": "bottom", "bottom": "top"}[
                    el.fade_from
                ]
                stops = ",".join(
                    f"{el.fill}{round(el.strength * opacity * 255):02x} {at}%"
                    for at, opacity in FADE_STOPS
                )
                fill = f"linear-gradient(to {target},{stops})"
            radius = f"{el.radius}in"
            if mat := el.material:
                if mat.geometry != "rect":
                    radius = "50%"
                if mat.stops:
                    stops = ",".join(f"{color} {pos * 100}%" for pos, color in mat.stops)
                    fill = f"linear-gradient({mat.angle + 90}deg,{stops})"
                    if mat.radial:
                        fill = f"radial-gradient(ellipse 85% 85% at 30% 72%,{stops})"
                if mat.geometry == "orbit":
                    box += f";box-sizing:border-box;border:1px dashed {el.fill}"
                    fill = "transparent"
                if mat.shadow:
                    box += f";box-shadow:0 9px 22px {mat.shadow}30"
            body.append(
                f'<div id="{key}" style="{box};background:{fill};border-radius:{radius}"></div>'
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
            phrase = escape(el.text)
            if el.unit_scale < 1 and not el.emphasis:
                from .type_runs import metric_runs

                phrase = "".join(
                    f'<span style="font-size:{scale}em">{escape(part)}</span>'
                    for part, scale in metric_runs(el.text, el.unit_scale)
                )
            if el.emphasis:
                word, tone = el.emphasis
                left, found, right = el.text.partition(word)
                phrase = (
                    escape(left)
                    + f'<span style="color:{tone}">{escape(found)}</span>'
                    + escape(right)
                )
            body.append(f'<div id="{key}" style="{style}">{phrase}</div>')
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


def measure_overflow(page, source: str, *, single_image=None) -> list[str]:
    page.set_content(source, wait_until="load", timeout=15000)
    if single_image is not None:
        page.evaluate(
            """src=>{for(const [i,img] of Array.from(document.images).entries()){
            img.src=Array.isArray(src)?src[i]:src
        }}""",
            single_image,
        )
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
