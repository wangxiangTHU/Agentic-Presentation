"""Render an amount intact, differentiating the unit on its original baseline."""

import re


def metric_runs(text, scale):
    match = re.fullmatch(r"([^0-9]*?)([+−-]?[0-9]+(?:[.,][0-9]+)*)([^0-9]*)", text)
    if not match:
        return [(text, 1.0)]
    return [(s, scale if i != 1 else 1.0) for i, s in enumerate(match.groups()) if s]
