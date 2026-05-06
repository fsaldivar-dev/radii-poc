"""Benchmarks for ``quoting.services.geometry``.

Run with::

    pytest backend/quoting/tests/test_geometry_bench.py --benchmark-only

Filter only benchmarks::

    pytest -m benchmark

Verifies (visually, via the printed table) that runtime scales linearly
with ``n`` for n in {100, 1k, 10k, 100k}. CI regression checking can be
wired with ``--benchmark-compare`` later.
"""
from __future__ import annotations

import math

import pytest

from quoting.services.geometry import (
    bounding_box,
    count_segments,
    perimeter,
    polygon_area,
)


SIZES = [100, 1_000, 10_000, 100_000]


def _ring(n: int):
    return [
        (math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n))
        for i in range(n)
    ]


def _ring_dicts(n: int):
    seg_names = ("cabeza", "cuello", "cuerpo", "punta")
    out = []
    for i in range(n):
        out.append({
            "x": math.cos(2 * math.pi * i / n),
            "y": math.sin(2 * math.pi * i / n),
            "segmento": seg_names[i % 4],
        })
    return out


@pytest.fixture(scope="module")
def rings():
    return {n: _ring(n) for n in SIZES}


@pytest.fixture(scope="module")
def rings_dicts():
    return {n: _ring_dicts(n) for n in SIZES}


@pytest.mark.benchmark(group="polygon_area")
@pytest.mark.parametrize("n", SIZES)
def test_bench_polygon_area(benchmark, rings, n):
    pts = rings[n]
    benchmark(polygon_area, pts)


@pytest.mark.benchmark(group="bounding_box")
@pytest.mark.parametrize("n", SIZES)
def test_bench_bounding_box(benchmark, rings, n):
    pts = rings[n]
    benchmark(bounding_box, pts)


@pytest.mark.benchmark(group="perimeter")
@pytest.mark.parametrize("n", SIZES)
def test_bench_perimeter(benchmark, rings, n):
    pts = rings[n]
    benchmark(perimeter, pts)


@pytest.mark.benchmark(group="count_segments")
@pytest.mark.parametrize("n", SIZES)
def test_bench_count_segments(benchmark, rings_dicts, n):
    pts = rings_dicts[n]
    benchmark(count_segments, pts)
