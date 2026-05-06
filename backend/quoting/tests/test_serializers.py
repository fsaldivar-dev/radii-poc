"""Tests for JobCreateSerializer (REQ-0011)."""
from __future__ import annotations

import pytest

from quoting.serializers import JobCreateSerializer


VALID_GEOM = {
    "geometria_2d": {
        "puntos_silueta": [
            {"x": 0, "y": 0},
            {"x": 10, "y": 0},
            {"x": 10, "y": 10},
            {"x": 0, "y": 10},
        ]
    },
    "notas_cliente": "Tornillo simple",
}


pytestmark = pytest.mark.django_db


def test_valid_payload_nested():
    s = JobCreateSerializer(data={"payload": VALID_GEOM})
    assert s.is_valid(), s.errors
    job = s.save()
    assert job.payload == VALID_GEOM
    assert job.status == "pending"
    assert job.stage == "queued"


def test_valid_payload_flat():
    s = JobCreateSerializer(data=VALID_GEOM)
    assert s.is_valid(), s.errors
    job = s.save()
    assert job.payload["geometria_2d"]["puntos_silueta"][0]["x"] == 0


def test_missing_geometria_2d():
    s = JobCreateSerializer(data={"payload": {"notas_cliente": "x"}})
    assert not s.is_valid()
    # Either at top-level "geometria_2d" or nested in payload errors
    flat = str(s.errors)
    assert "geometria_2d" in flat


def test_too_few_points():
    bad = {
        "geometria_2d": {
            "puntos_silueta": [{"x": 0, "y": 0}, {"x": 1, "y": 1}]
        }
    }
    s = JobCreateSerializer(data={"payload": bad})
    assert not s.is_valid()
    assert "puntos_silueta" in str(s.errors)


def test_point_missing_x_or_y():
    bad = {
        "geometria_2d": {
            "puntos_silueta": [
                {"x": 0, "y": 0},
                {"x": 1},
                {"x": 2, "y": 2},
            ]
        }
    }
    s = JobCreateSerializer(data={"payload": bad})
    assert not s.is_valid()
    assert "y" in str(s.errors) or "x" in str(s.errors)


def test_notas_cliente_optional():
    payload = {
        "geometria_2d": {
            "puntos_silueta": [
                {"x": 0, "y": 0},
                {"x": 1, "y": 0},
                {"x": 0, "y": 1},
            ]
        }
    }
    s = JobCreateSerializer(data={"payload": payload})
    assert s.is_valid(), s.errors


def test_optional_fields_accepted():
    payload = {
        "geometria_2d": {
            "puntos_silueta": [
                {"x": 0, "y": 0},
                {"x": 1, "y": 0},
                {"x": 0, "y": 1},
            ]
        },
        "unidad": "mm",
        "estilo_visual": "industrial",
        "patron_rosca": "M8",
    }
    s = JobCreateSerializer(data={"payload": payload})
    assert s.is_valid(), s.errors


def test_non_numeric_point_coords():
    bad = {
        "geometria_2d": {
            "puntos_silueta": [
                {"x": "abc", "y": 0},
                {"x": 1, "y": 0},
                {"x": 0, "y": 1},
            ]
        }
    }
    s = JobCreateSerializer(data={"payload": bad})
    assert not s.is_valid()
