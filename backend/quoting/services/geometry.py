"""Pure-Python geometry service for the Radii POC.

Stdlib only. No Django, no numpy. Importable standalone.

Input convention: a sequence (or generator) of points, where each point is
either a 2-tuple ``(x, y)`` or a mapping with ``x`` / ``y`` keys (and an
optional ``segmento`` label, as produced by ``geometria_2d.puntos_silueta``).
"""

from __future__ import annotations

import math
from collections import Counter
from typing import Any, Dict, Iterable, Mapping, Tuple


Point = Tuple[float, float]


def _xy(p: Any) -> Point:
    """Normalize a point to ``(x, y)``."""
    if isinstance(p, Mapping):
        return (p["x"], p["y"])
    # assume indexable / tuple-like
    return (p[0], p[1])


def polygon_area(points: Iterable[Any]) -> float:
    """Signed-shoelace area, returned as absolute value.

    Accepts any iterable of points (list, tuple, generator). Treats the
    polygon as closed by wrapping the last vertex back to the first.
    Returns 0.0 for fewer than 3 points.
    """
    it = iter(points)
    try:
        first = _xy(next(it))
    except StopIteration:
        return 0.0

    fx, fy = first
    px, py = fx, fy
    s = 0.0
    n = 1
    for p in it:
        x, y = _xy(p)
        s += px * y - x * py
        px, py = x, y
        n += 1
    if n < 3:
        return 0.0
    # close polygon: last -> first
    s += px * fy - fx * py
    return abs(s) * 0.5


def bounding_box(points: Iterable[Any]) -> Dict[str, float]:
    """Axis-aligned bounding box.

    Returns ``{min_x, min_y, max_x, max_y, width, height}``. Raises
    ``ValueError`` on an empty input.
    """
    it = iter(points)
    try:
        x0, y0 = _xy(next(it))
    except StopIteration:
        raise ValueError("bounding_box: at least one point required")

    min_x = max_x = x0
    min_y = max_y = y0
    for p in it:
        x, y = _xy(p)
        if x < min_x:
            min_x = x
        elif x > max_x:
            max_x = x
        if y < min_y:
            min_y = y
        elif y > max_y:
            max_y = y
    return {
        "min_x": min_x,
        "min_y": min_y,
        "max_x": max_x,
        "max_y": max_y,
        "width": max_x - min_x,
        "height": max_y - min_y,
    }


def perimeter(points: Iterable[Any], *, closed: bool = True) -> float:
    """Sum of segment lengths along the point list.

    If ``closed`` (default), the last point is connected back to the first.
    Returns 0 for fewer than 2 points.
    """
    it = iter(points)
    try:
        first = _xy(next(it))
    except StopIteration:
        return 0.0

    fx, fy = first
    px, py = fx, fy
    total = 0.0
    n = 1
    for p in it:
        x, y = _xy(p)
        total += math.hypot(x - px, y - py)
        px, py = x, y
        n += 1
    if n < 2:
        return 0.0
    if closed:
        total += math.hypot(fx - px, fy - py)
    return total


def count_segments(points: Iterable[Any]) -> Dict[str, int]:
    """Count occurrences of each ``segmento`` label."""
    c: Counter = Counter()
    for p in points:
        if isinstance(p, Mapping):
            seg = p.get("segmento")
            if seg is not None:
                c[seg] += 1
    return dict(c)


def detect_thread(patron_rosca: Any) -> Dict[str, float]:
    """Detect threading metadata.

    ``patron_rosca`` is the dict-like ``patron_rosca`` block from the input
    payload (or ``None``). Returns ``{has_thread, density}`` where
    ``density`` is ``vueltas / longitud_mm`` (safe-divide -> 0 on zero
    length).
    """
    if not patron_rosca or not isinstance(patron_rosca, Mapping):
        return {"has_thread": False, "density": 0.0}
    vueltas = patron_rosca.get("vueltas", 0) or 0
    longitud = patron_rosca.get("longitud_mm", 0) or 0
    paso = patron_rosca.get("paso_mm", 0) or 0
    has = bool(paso or vueltas)
    density = (vueltas / longitud) if longitud else 0.0
    return {"has_thread": has, "density": density}
