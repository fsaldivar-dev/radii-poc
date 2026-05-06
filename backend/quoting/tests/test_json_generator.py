"""Tests for the synthetic JSON generator (REQ-0050)."""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

from quoting.serializers import JobCreateSerializer
from quoting.tests.fixtures import json_generator


def test_generate_100_points_passes_serializer():
    payload = json_generator.generate(n=100, seed=42)

    geom = payload["geometria_2d"]
    assert geom["unidad"] in {"mm", "cm", "in"}
    assert isinstance(geom["puntos_silueta"], list)
    assert len(geom["puntos_silueta"]) == 100
    for p in geom["puntos_silueta"]:
        assert isinstance(p["x"], float)
        assert isinstance(p["y"], float)
    assert "estilo_visual" in geom
    assert "patron_rosca" in geom
    assert isinstance(payload["notas_cliente"], str)
    assert payload["notas_cliente"]

    serializer = JobCreateSerializer(data=payload)
    assert serializer.is_valid(), serializer.errors


def test_generate_minimum_three_points():
    payload = json_generator.generate(n=3, seed=1)
    assert len(payload["geometria_2d"]["puntos_silueta"]) == 3
    serializer = JobCreateSerializer(data=payload)
    assert serializer.is_valid(), serializer.errors


def test_silhouette_is_closed_polygon_like():
    """First and last point should be close (pseudo-realistic closed silhouette)."""
    payload = json_generator.generate(n=200, seed=7)
    pts = payload["geometria_2d"]["puntos_silueta"]
    first, last = pts[0], pts[-1]
    # Distance between first and last is small relative to range of x.
    xs = [p["x"] for p in pts]
    ys = [p["y"] for p in pts]
    span = max(max(xs) - min(xs), max(ys) - min(ys))
    dist = ((first["x"] - last["x"]) ** 2 + (first["y"] - last["y"]) ** 2) ** 0.5
    assert dist <= span * 0.1


def test_generate_100k_under_one_second():
    t0 = time.perf_counter()
    payload = json_generator.generate(n=100_000, seed=0)
    elapsed = time.perf_counter() - t0
    assert len(payload["geometria_2d"]["puntos_silueta"]) == 100_000
    assert elapsed < 1.0, f"generate(100_000) took {elapsed:.3f}s"


def test_cli_writes_file(tmp_path: Path):
    out = tmp_path / "sample.json"
    cmd = [
        sys.executable,
        "-m",
        "quoting.tests.fixtures.json_generator",
        "--n",
        "500",
        "-o",
        str(out),
    ]
    backend_dir = Path(__file__).resolve().parents[2]
    result = subprocess.run(
        cmd, cwd=backend_dir, capture_output=True, text=True, timeout=30
    )
    assert result.returncode == 0, result.stderr
    assert out.exists()
    data = json.loads(out.read_text())
    assert len(data["geometria_2d"]["puntos_silueta"]) == 500


def test_module_importable_without_django_settings(monkeypatch):
    """The generator module must be importable standalone (no Django dep)."""
    monkeypatch.delenv("DJANGO_SETTINGS_MODULE", raising=False)
    cmd = [
        sys.executable,
        "-c",
        "import quoting.tests.fixtures.json_generator as g; "
        "p = g.generate(n=10, seed=1); "
        "assert len(p['geometria_2d']['puntos_silueta']) == 10",
    ]
    backend_dir = Path(__file__).resolve().parents[2]
    result = subprocess.run(
        cmd, cwd=backend_dir, capture_output=True, text=True, timeout=15
    )
    assert result.returncode == 0, result.stderr
