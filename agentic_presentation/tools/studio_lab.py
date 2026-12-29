"""Offline typesetting & saliency analysis shared by the automatic planner."""

from pathlib import Path

from agentic_presentation.engines.html import image_url

ROOT = Path(__file__).resolve().parents[1] / "vendor"
PACKS = {
    "decisions": "decision.min.js",
    "pretext": "pretext-1.0.0.min.js",
    "echarts": "echarts-common-6.1.0.min.js",
    "smartcrop": "smartcrop-2.0.5.js",
}

try:
    import cv2
    import numpy as np
except (ImportError, OSError):
    cv2 = None


class Studio:
    """Use a private measurement page. Slide previews keep their no-script CSP."""

    def __init__(self, browser):
        self.browser = browser
        self.tab = None
        self.loaded = set()
        self.current = None
        self.crops = {}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        if self.tab is not None:
            self.tab.close()

    def call(self, package, method, data):
        from playwright.sync_api import Error

        try:
            if self.tab is None:
                self.tab = self.browser.context.browser.new_page(offline=True)
                self.tab.set_content('<!doctype html><html lang="zh-CN"><body></body></html>')
                self.tab.add_script_tag(path=str(ROOT / "studio.js"))
            if package not in self.loaded:
                self.tab.add_script_tag(path=str(ROOT / PACKS[package]))
                self.loaded.add(package)
            if method == "image":
                return self.tab.evaluate(
                    """async url=>{
                  window.designImage=new Image()
                  designImage.src=url
                  await designImage.decode()
                }""",
                    data,
                )
            return self.tab.evaluate("([name,args])=>window.studioAPI[name](args)", [method, data])
        except (Error, OSError) as error:
            raise ValueError(f"{package} 不可用，{str(error)[:90]}") from error

    def crop(self, folder, frame):
        from .workspace import safe_child

        path = safe_child(folder / "assets", frame)
        if path != self.current:
            self.call("smartcrop", "image", image_url(path))
            self.current = path

    def refine(self, folder, plan, row, trial):
        """Reflow within each original slot. Keep wording, fonts and custom focal points."""
        text = []
        for f in plan.canvas.layers:
            if (
                f.kind == "image"
                and f.fit == "cover"
                and not f.locked
                and not (
                    f.subject
                    or row.subject
                    or row.placement
                    or (f.focus_x, f.focus_y) != (0.5, 0.5)
                )
            ):
                try:
                    src = plan.content[f.id]
                    key = (src, round(f.width / f.height, 4))
                    if key not in self.crops:
                        self.crop(folder, src)
                        self.crops[key] = self.call(
                            "smartcrop", "smartFocus", {"width": f.width, "height": f.height}
                        )
                    point = self.crops[key]
                    f.focus_x = point["x"]
                    f.focus_y = point["y"]
                    if trial.variant == "industrial-ribbon" and f.width / f.height > 2:
                        # The lower third is already occupied by the caption and fade.
                        # Keep extra headroom on very wide crops, preserving manual focus.
                        f.focus_y = min(f.focus_y, 0.18)
                    trial.diagnostics.update(crop_x=round(f.focus_x, 4), crop_y=round(f.focus_y, 4))
                except ValueError:
                    trial.reasons.append("自动取景不可用，保留原始焦点")
            if (
                f.kind != "text"
                or f.locked
                or f.vertical
                or f.tracking_em
                or not f.font_family
                or f.keep_together
            ):
                continue
            copy = plan.title if f.id == "title" else plan.content[f.id]
            if (
                isinstance(copy, str)
                and len(copy) > 6
                and "\n" not in copy
                and any("\u3400" <= ch <= "\u9fff" for ch in copy)
            ):
                text.append(
                    (
                        f,
                        {
                            "text": copy,
                            "size": f.size,
                            "width": f.width * 96,
                            "bold": f.bold,
                            "font": f.font_family,
                        },
                    )
                )
        if not text:
            return
        try:
            proposals = self.call("pretext", "measureCJK", [item for _, item in text])
        except ValueError:
            trial.reasons.append("Pretext 不可用，沿用浏览器预检")
            return
        changed = 0
        benefit = 0
        for (f, req), v in zip(text, proposals, strict=True):
            if v["lines"] < 2 or v["loss"] >= v["old"] - 0.2:
                continue
            width = v["width"] / 96
            # The native renderer can round individual glyph advances differently.
            if not 0.72 * f.width <= width < f.width:
                continue
            pad = (f.width - width) * {"left": 0, "center": 0.5, "right": 1}[f.align]
            f.x += pad
            f.width = width
            changed += 1
            benefit += v["old"] - v["loss"]
        trial.diagnostics.update(
            pretext_checked=len(text), pretext_adjusted=changed, break_gain=round(benefit, 3)
        )


def evaluate_pixels(picture, trial):
    """Bounded layout penalties, not a trained or subjective taste score."""
    if cv2 is None:
        return 0
    gray = cv2.resize(np.asarray(picture), (640, 360), interpolation=cv2.INTER_AREA)
    if gray.ndim == 3:
        gray = cv2.cvtColor(gray, cv2.COLOR_RGB2GRAY)
    edges = cv2.Canny(cv2.GaussianBlur(gray, (3, 3), 0.68), 40, 108, L2gradient=True)
    m = cv2.moments(edges, binaryImage=True)
    if m["m00"] == 0:
        return 0
    cx = m["m10"] / m["m00"] / 640
    cy = m["m01"] / m["m00"] / 360
    blocks = edges.reshape(6, 60, 8, 80).mean(axis=(1, 3)) / 255
    busy = float(np.max(blocks))
    moves = abs(cx - 0.50) + abs(cy - 0.50)
    # Asymmetric hero pages are intentional. Dense text and table pages have separate budgets.
    limit = {"table": 0.30, "steps": 0.26, "chart": 0.25, "dual": 0.25}.get(trial.layout, 0.21)
    penalty = min(3.5, max(0, busy - limit) * 24)
    if trial.group != "structure" and trial.photo_fraction < 0.05:
        penalty += min(3, max(0, moves - 0.28) * 16)
    trial.diagnostics.update(
        edge_mass_x=round(cx, 3),
        edge_mass_y=round(cy, 3),
        peak_edge_fraction=round(busy, 4),
        density_cost=round(penalty, 3),
    )
    return penalty


def photo_cost(tile, trial):
    if cv2 is None or not tile.width or not tile.height:
        return 0
    edges = cv2.Canny(np.asarray(tile), 35, 86, L2gradient=True)
    density = float(np.mean(edges)) / 255
    trial.diagnostics["title_backdrop_edges"] = round(density, 5)
    return min(9, max(0, density - 0.008) * 155)
