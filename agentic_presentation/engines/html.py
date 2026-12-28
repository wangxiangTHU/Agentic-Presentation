"""Generate self-contained HTML from resolved geometry, with no host scripts."""

import base64
from html import escape
from pathlib import Path

from agentic_presentation.schemas import SlideIR


def html(slide: SlideIR, assets: Path) -> str:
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
            data = base64.b64encode((assets / el.asset).read_bytes()).decode("ascii")
            mime = "image/png" if el.asset.lower().endswith(".png") else "image/jpeg"
            body.append(f'<img id="{key}" style="{box}" src="data:{mime};base64,{data}">')
        elif el.type == "rect":
            body.append(f'<div id="{key}" style="{box};background:{el.fill}"></div>')
        elif el.type == "text":
            weight = 700 if el.role in ("title", "metric") else 400
            style = f"{box};font-size:{el.font_size}pt;font-weight:{weight};color:{el.color}"
            body.append(f'<div id="{key}" style="{style}">{escape(el.text)}</div>')
        else:
            raise ValueError("Unsupported preview element")
    return "\n".join(body)


def screenshot(source: str, slide: SlideIR, executable: Path) -> tuple[bytes, list[str]]:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=str(executable))
        try:
            page = browser.new_page(
                viewport={"width": round(slide.width * 96), "height": round(slide.height * 96)},
                offline=True,
            )
            page.set_content(source, wait_until="load", timeout=15000)
            overflow = page.evaluate("""async () => {
                await document.fonts.ready;
                await Promise.all(Array.from(document.images, i=>i.decode()));
                return [...document.querySelectorAll('div')].filter(el =>
                    el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1
                ).map(el => el.id);
            }""")
            return page.screenshot(type="png"), overflow
        finally:
            browser.close()
