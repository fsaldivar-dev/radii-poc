"""TDD tests for backend.quoting.services.geometry — pure stdlib."""
import time
import math
import pytest

from quoting.services.geometry import (
    polygon_area,
    bounding_box,
    perimeter,
    count_segments,
    detect_thread,
)


# ---------- polygon_area ----------

def test_polygon_area_rectangle():
    assert polygon_area([(0, 0), (4, 0), (4, 3), (0, 3)]) == 12


def test_polygon_area_triangle():
    assert polygon_area([(0, 0), (4, 0), (0, 3)]) == pytest.approx(6.0)


def test_polygon_area_concave_screw_silhouette():
    # silueta tornillo: cabeza ancha, cuello, cuerpo, punta — cóncavo, cerrado
    # Half profile mirrored across y axis
    silueta = [
        (-3, 0), (3, 0),     # cabeza top
        (3, -2), (1, -2),    # paso a cuello
        (1, -3), (1, -8),    # cuerpo
        (0, -10),            # punta
        (-1, -8), (-1, -3),  # cuerpo izq
        (-1, -2), (-3, -2),  # cuello izq
    ]
    a = polygon_area(silueta)
    assert a > 0
    # cabeza 6x2 + cuello 2x1 + cuerpo 2x5 + punta triangle(b=2,h=2) = 12+2+10+2
    assert a == pytest.approx(26.0, rel=1e-6)


def test_polygon_area_accepts_generator():
    pts = ((x, y) for x, y in [(0, 0), (4, 0), (4, 3), (0, 3)])
    assert polygon_area(pts) == 12


def test_polygon_area_accepts_dict_points():
    pts = [
        {"x": 0, "y": 0, "segmento": "a"},
        {"x": 4, "y": 0, "segmento": "a"},
        {"x": 4, "y": 3, "segmento": "b"},
        {"x": 0, "y": 3, "segmento": "b"},
    ]
    assert polygon_area(pts) == 12


def test_polygon_area_sign_independent():
    # CW vs CCW — should always return positive area
    ccw = [(0, 0), (4, 0), (4, 3), (0, 3)]
    cw = list(reversed(ccw))
    assert polygon_area(ccw) == polygon_area(cw) == 12


def test_polygon_area_degenerate():
    assert polygon_area([(0, 0), (1, 1)]) == 0
    assert polygon_area([]) == 0


# ---------- bounding_box ----------

def test_bounding_box_rectangle():
    bb = bounding_box([(0, 0), (4, 0), (4, 3), (0, 3)])
    assert bb == {
        "min_x": 0, "min_y": 0,
        "max_x": 4, "max_y": 3,
        "width": 4, "height": 3,
    }


def test_bounding_box_negative_coords():
    bb = bounding_box([(-3, -2), (3, -2), (0, -10)])
    assert bb["min_x"] == -3
    assert bb["min_y"] == -10
    assert bb["max_x"] == 3
    assert bb["max_y"] == -2
    assert bb["width"] == 6
    assert bb["height"] == 8


def test_bounding_box_dict_points():
    bb = bounding_box([{"x": 1, "y": 2}, {"x": 5, "y": 7}])
    assert bb["width"] == 4 and bb["height"] == 5


def test_bounding_box_empty_raises():
    with pytest.raises(ValueError):
        bounding_box([])


# ---------- perimeter ----------

def test_perimeter_rectangle():
    assert perimeter([(0, 0), (4, 0), (4, 3), (0, 3)]) == pytest.approx(14.0)


def test_perimeter_triangle_345():
    assert perimeter([(0, 0), (3, 0), (0, 4)]) == pytest.approx(12.0)


def test_perimeter_single_or_empty():
    assert perimeter([]) == 0
    assert perimeter([(1, 1)]) == 0


# ---------- count_segments ----------

def test_count_segments_basic():
    payload = [
        {"x": 0, "y": 0, "segmento": "cabeza"},
        {"x": 1, "y": 0, "segmento": "cabeza"},
        {"x": 1, "y": 1, "segmento": "cuello"},
        {"x": 2, "y": 1, "segmento": "cuerpo"},
        {"x": 2, "y": 2, "segmento": "cuerpo"},
        {"x": 3, "y": 3, "segmento": "punta"},
    ]
    counts = count_segments(payload)
    assert counts == {"cabeza": 2, "cuello": 1, "cuerpo": 2, "punta": 1}


def test_count_segments_ignores_missing_key():
    payload = [{"x": 0, "y": 0}, {"x": 1, "y": 0, "segmento": "a"}]
    assert count_segments(payload) == {"a": 1}


def test_count_segments_empty():
    assert count_segments([]) == {}


# ---------- detect_thread ----------

def test_detect_thread_present():
    patron = {"paso_mm": 1.5, "vueltas": 10, "longitud_mm": 15}
    out = detect_thread(patron)
    assert out["has_thread"] is True
    assert out["density"] == pytest.approx(10 / 15)


def test_detect_thread_absent_none():
    out = detect_thread(None)
    assert out == {"has_thread": False, "density": 0.0}


def test_detect_thread_absent_empty():
    out = detect_thread({})
    assert out["has_thread"] is False
    assert out["density"] == 0.0


def test_detect_thread_zero_length_safe():
    out = detect_thread({"paso_mm": 1.0, "vueltas": 5, "longitud_mm": 0})
    assert out["has_thread"] is True
    assert out["density"] == 0.0  # safe div


# ---------- performance ----------

def _ring(n):
    # circle approximated with n points — closed polygon
    return [(math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n))
            for i in range(n)]


def test_perf_polygon_area_100k_under_500ms():
    pts = _ring(100_000)
    t0 = time.perf_counter()
    a = polygon_area(pts)
    dt = time.perf_counter() - t0
    assert a > 0
    assert dt < 0.5, f"polygon_area took {dt*1000:.1f}ms (>500ms)"
