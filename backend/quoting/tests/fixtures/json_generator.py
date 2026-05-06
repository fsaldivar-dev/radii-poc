"""Synthetic JSON generator for benchmarks and load tests (REQ-0050).

Generates pseudo-realistic screw-silhouette payloads compatible with
``quoting.serializers.JobCreateSerializer``. The module is importable
standalone (no Django settings required).

CLI:
    python -m quoting.tests.fixtures.json_generator --n 10000 -o sample.json
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from typing import Any

# --- Base silhouette: industrial L-bracket with reinforced corner ---
# Each entry is (x, y, segmento). Closed polygon, clockwise from top-left.
_BASE_SILHOUETTE: list[tuple[float, float, str]] = [
    (0.0, 60.0, "wall_top"),       # top-left of vertical wall
    (20.0, 60.0, "wall_top"),      # top-right of vertical wall
    (20.0, 18.0, "wall_right"),    # right edge of wall, going down to fillet
    (28.0, 12.0, "fillet"),        # diagonal reinforced corner
    (60.0, 12.0, "foot_top"),      # top edge of horizontal foot
    (60.0, 0.0, "foot_right"),     # right edge of foot
    (0.0, 0.0, "base"),            # bottom edge
    (0.0, 60.0, "wall_left"),      # left edge, closing back to start
]

_UNITS = ("mm", "cm", "in")
_ESTILOS = ("hex", "phillips", "torx", "slotted", "allen")
_PATRONES_ROSCA = ("M3x0.5", "M4x0.7", "M5x0.8", "M6x1.0", "M8x1.25", "M10x1.5", "1/4-20", "none")
_NOTAS_EJEMPLOS = (
    "aluminio 6061-T6, tolerancia +/-0.05mm, urgente",
    "acero inoxidable 304, acabado pulido, lote 50 piezas",
    "laton C360, roscado conforme ISO, entrega 5 dias",
    "titanio Grado 5, tolerancia +/-0.02mm, certificado de material",
    "acero al carbono 1018, zincado, sin urgencia",
    "aluminio 7075-T6, anodizado negro, tolerancia +/-0.1mm",
    "bronce SAE 660, mecanizado CNC, prototipo unico",
    "acero inoxidable 316L, soldable, especificacion medica",
)


def _interpolate_polygon(
    polygon: list[tuple[float, float, str]], n: int
) -> list[tuple[float, float, str]]:
    """Resample a closed polyline to ``n`` points by linear interpolation
    along its perimeter, with a small jitter for pseudo-realism.

    Optimised for n up to 100k: O(n) with vectorised-style tight loops.
    """
    if n < 3:
        raise ValueError("n must be >= 3")

    # Segment metadata (start xy, delta, length, segmento label).
    segs: list[tuple[float, float, float, float, float, str]] = []
    total = 0.0
    for i in range(len(polygon) - 1):
        x0, y0, label = polygon[i]
        x1, y1, _ = polygon[i + 1]
        dx = x1 - x0
        dy = y1 - y0
        length = (dx * dx + dy * dy) ** 0.5
        segs.append((x0, y0, dx, dy, length, label))
        total += length

    # Walk the perimeter at uniform parameter steps.
    step = total / n
    pts: list[tuple[float, float, str]] = []
    pts_append = pts.append

    walked = 0.0
    seg_idx = 0
    seg_x0, seg_y0, seg_dx, seg_dy, seg_len, seg_label = segs[0]
    for k in range(n):
        target = k * step
        while target > walked + seg_len and seg_idx < len(segs) - 1:
            walked += seg_len
            seg_idx += 1
            seg_x0, seg_y0, seg_dx, seg_dy, seg_len, seg_label = segs[seg_idx]
        t = (target - walked) / seg_len if seg_len > 0 else 0.0
        if t > 1.0:
            t = 1.0
        x = seg_x0 + seg_dx * t
        y = seg_y0 + seg_dy * t
        pts_append((x, y, seg_label))
    return pts


def generate(n: int = 100, seed: int | None = None) -> dict[str, Any]:
    """Generate a synthetic JSON payload with ``n`` silhouette points.

    The output is compatible with ``quoting.serializers.JobCreateSerializer``.
    """
    if n < 3:
        raise ValueError("n must be >= 3")

    rng = random.Random(seed)

    raw = _interpolate_polygon(_BASE_SILHOUETTE, n)
    jitter = 0.05
    rand = rng.random
    puntos = [
        {
            "x": round(x + (rand() - 0.5) * jitter, 4),
            "y": round(y + (rand() - 0.5) * jitter, 4),
            "segmento": label,
        }
        for (x, y, label) in raw
    ]

    return {
        "geometria_2d": {
            "unidad": "mm",
            "puntos_silueta": puntos,
            "estilo_visual": {
                "color_relleno": "#A9A9A9",
                "color_linea": "#454545",
                "grosor_linea": 2,
                "sombreado": True,
            },
            "patron_rosca": {
                "tipo": rng.choice(_PATRONES_ROSCA),
                "frecuencia": rng.choice([8, 10, 12, 16]),
                "amplitud": rng.choice([3, 5, 7]),
            },
        },
        "notas_cliente": rng.choice(_NOTAS_EJEMPLOS),
    }


def _main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="quoting.tests.fixtures.json_generator",
        description="Generate a synthetic Radii quoting JSON payload.",
    )
    parser.add_argument("--n", type=int, required=True, help="Number of silhouette points.")
    parser.add_argument("-o", "--output", required=True, help="Output JSON file path.")
    parser.add_argument("--seed", type=int, default=None, help="Optional RNG seed.")
    args = parser.parse_args(argv)

    payload = generate(n=args.n, seed=args.seed)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(payload, f)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(_main())
