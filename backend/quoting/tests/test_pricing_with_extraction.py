"""REQ-0043: pricing.compute_quote uses extraction to enrich the quote."""
from __future__ import annotations

import pytest

from quoting.services.pricing import compute_quote


@pytest.fixture
def base_metrics():
    return {
        "area": 10000.0,
        "perimeter": 400.0,
        "bbox": [100.0, 100.0],
        "segments_count": 12,
        "thread": {"has_thread": False, "density": 0.0},
    }


def test_aluminum_extraction_yields_different_quote_than_steel(base_metrics):
    alu = compute_quote(
        metrics=base_metrics,
        extraction={"material": "aluminio_6061"},
    )
    steel = compute_quote(
        metrics=base_metrics,
        extraction={"material": "acero"},
    )
    none_q = compute_quote(metrics=base_metrics, extraction=None)

    # Aluminum is more expensive per mm^2 than the steel default.
    assert alu["total"] != steel["total"]
    assert alu["total"] != none_q["total"]
    # Steel-named extraction resolves to default steel_1018 like None.
    assert steel["material"] == "steel_1018"
    assert alu["material"] == "aluminum_6061"


def test_extraction_unavailable_uses_defaults_without_failing(base_metrics):
    # Mimic the dict that build_quote builds from an unavailable Extraction:
    # all fields None.
    unavailable_dict = {
        "material": None,
        "tolerance_mm": None,
        "finish": None,
        "deadline": None,
        "urgency": None,
    }
    quote = compute_quote(metrics=base_metrics, extraction=unavailable_dict)
    assert quote["total"] > 0
    assert quote["material"] == "steel_1018"
    assert quote["lead_time_days"] >= 5


def test_breakdown_lines_include_material_when_provided(base_metrics):
    quote = compute_quote(
        metrics=base_metrics,
        extraction={"material": "aluminio 6061"},
    )
    lines = quote["breakdown_lines"]
    # The breakdown should show the resolved material in a Material line.
    assert any(
        line.startswith("Material") and "Aluminio 6061" in line
        for line in lines
    ), lines


def test_breakdown_lines_material_falls_back_to_resolved_when_missing(base_metrics):
    quote = compute_quote(metrics=base_metrics, extraction=None)
    lines = quote["breakdown_lines"]
    # No raw extraction material — should still surface a Material line with the default.
    assert any(line.startswith("Material") and "Acero 1018" in line for line in lines), lines
