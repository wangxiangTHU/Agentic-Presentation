"""Two-column flow and squarified area partitions for native PowerPoint objects.

Adapted to positive, nonempty categories from D3, Mike Bostock and contributors.
See vendor/hierarchy-LICENSE.txt and vendor/sankey-LICENSE.txt.
"""

from math import sqrt


def treemap(values, x, y, w, h):
    """D3 squarify by golden ratio, returning original item indices and exact areas."""
    if min([w, h, *values]) <= 0 or not values:
        raise ValueError("面积图要求正数")
    order = sorted(range(len(values)), key=lambda j: -values[j])
    left = sum(values)
    result = {}
    while order:
        factor = max(w / h, h / w) / (left * ((1 + sqrt(5)) / 2))
        start = values[order[0]]
        subtotal = 0
        best = float("inf")
        for j, i in enumerate(order):
            v = values[i]
            beta = (subtotal + v) ** 2 * factor
            cost = max(start / beta, beta / v)
            if cost > best:
                break
            best = cost
            subtotal += v
            count = j + 1
        across = w < h
        band = (h if across else w) * subtotal / left
        cursor = x if across else y
        for i in order[:count]:
            extent = (w if across else h) * values[i] / subtotal
            result[i] = (cursor, y, extent, band) if across else (x, cursor, band, extent)
            cursor += extent
        if across:
            y += band
            h -= band
        else:
            x += band
            w -= band
        order = order[count:]
        left -= subtotal
    return result


def links(values, top, height, spacing):
    """Single source with one node per sink. Shared scale, centred links and stable order."""
    count = len(values)
    if count < 2 or min(values) <= 0 or spacing < 0 or height <= (count - 1) * spacing:
        raise ValueError("无法按比例绘制流向")
    scale = (height - spacing * (count - 1)) / sum(values)
    origin = top + spacing * (count - 1) / 2
    out = top
    for amount in values:
        width = amount * scale
        yield (origin + width / 2, out + width / 2, width)
        origin += width
        out += width + spacing


def ribbon(x0, x1, a, b, w):
    """Cubic Hermite centreline with horizontal ends and constant vertical thickness."""

    def sample(i, offset):
        t = i / 24
        return (x0 + (x1 - x0) * t, a + (b - a) * t * t * (3 - 2 * t) + offset)

    return [sample(i, -w / 2) for i in range(25)] + [sample(i, w / 2) for i in range(24, -1, -1)]
