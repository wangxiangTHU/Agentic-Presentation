"""Generate a common-baseline waterfall from checked integer observations."""

from agentic_presentation.schemas import BridgeFrame, BridgeValue, SlideElement


def waterfall(frame: BridgeFrame, data: BridgeValue, ink: str, move: str, total: str):
    running = data.start
    columns = [(data.start_label, str(data.start), 0, running)]
    for step in data.steps:
        end = running + step.delta
        columns.append((step.label, f"{step.delta:+d}" if step.delta else "0", running, end))
        running = end
    columns.append((data.end_label, str(running), 0, running))
    peak = max(max(a, b) for _, _, a, b in columns)
    slot = frame.width / len(columns)
    pad = slot * 0.18
    line = frame.size * 1.55 / 72
    area = frame.height - 2 * line - 0.18
    if area < 0.4 or slot < 0.45:
        raise ValueError("Increase the waterfall frame or use fewer steps")
    baseline = frame.y + frame.height - line - 0.09
    for i, (name, value, a, b) in enumerate(columns):
        left = frame.x + i * slot

        def element(key, kind, x, y, width, height, index=i, **options):
            return SlideElement(
                id=f"{frame.id}.{index}.{key}",
                type=kind,
                x=x,
                y=y,
                width=width,
                height=height,
                over=tuple(frame.over),
                **options,
            )

        for label, text, y in (
            ("metric", value + data.unit, frame.y),
            ("label", name, baseline + 0.09),
        ):
            yield element(
                label,
                "text",
                left,
                y,
                slot,
                line,
                color=ink,
                role=label,
                text=text,
                align="center",
                font_size=frame.size,
            )
        if a != b:
            yield element(
                "bar",
                "rect",
                left + pad,
                baseline - area * max(a, b) / peak,
                slot - 2 * pad,
                area * abs(a - b) / peak,
                role="bar",
                fill=total if i in (0, len(columns) - 1) else move,
            )
        if i < len(columns) - 1:
            # Zero steps have no area. Carry their incoming level to the next step.
            x = left + slot - pad if a != b else left + pad
            yield element(
                "level",
                "rect",
                x,
                baseline - area * b / peak - 0.007,
                left + slot + pad - x,
                0.014,
                fill=ink,
                role="level",
            )
