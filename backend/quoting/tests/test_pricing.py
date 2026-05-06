"""TDD tests for the deterministic pricing service."""
import pytest

from quoting.services.pricing import (
    compute_quote,
    MATERIALS,
    SETUP_COST,
)


@pytest.fixture
def base_metrics():
    return {
        "area": 10000.0,           # mm^2
        "perimeter": 400.0,        # mm
        "bbox": [100.0, 100.0],    # mm
        "segments_count": 12,
        "thread": {"has_thread": False, "density": 0.0},
    }


def test_quote_base_only_metrics_returns_expected_keys(base_metrics):
    quote = compute_quote(metrics=base_metrics, extraction=None)
    expected_keys = {
        "material_cost",
        "machining_cost",
        "features_cost",
        "setup_cost",
        "total",
        "currency",
        "lead_time_days",
        "breakdown_lines",
    }
    assert expected_keys.issubset(quote.keys())
    assert quote["currency"] == "USD"
    assert quote["setup_cost"] == SETUP_COST
    assert isinstance(quote["breakdown_lines"], list)
    assert len(quote["breakdown_lines"]) >= 4


def test_quote_is_deterministic(base_metrics):
    q1 = compute_quote(metrics=base_metrics, extraction=None)
    q2 = compute_quote(metrics=base_metrics, extraction=None)
    assert q1 == q2


def test_aluminum_costs_more_than_default_steel(base_metrics):
    steel_quote = compute_quote(metrics=base_metrics, extraction=None)
    alu_quote = compute_quote(
        metrics=base_metrics,
        extraction={"material": "aluminum_6061"},
    )
    assert alu_quote["material_cost"] > steel_quote["material_cost"]


def test_tight_tolerance_increases_machining_cost(base_metrics):
    loose = compute_quote(
        metrics=base_metrics,
        extraction={"tolerance_mm": 0.5},
    )
    tight = compute_quote(
        metrics=base_metrics,
        extraction={"tolerance_mm": 0.05},
    )
    assert tight["machining_cost"] > loose["machining_cost"]


def test_thread_detected_adds_features_cost(base_metrics):
    no_thread = compute_quote(metrics=base_metrics, extraction=None)
    threaded_metrics = dict(base_metrics)
    threaded_metrics["thread"] = {"has_thread": True, "density": 1.0}
    threaded = compute_quote(metrics=threaded_metrics, extraction=None)
    assert threaded["features_cost"] > no_thread["features_cost"]
    assert threaded["features_cost"] > 0


def test_quote_works_without_extraction(base_metrics):
    quote = compute_quote(metrics=base_metrics)
    assert quote["total"] > 0
    assert quote["lead_time_days"] >= 5


def test_high_urgency_increases_lead_time_logic(base_metrics):
    # high urgency increases lead time per spec (rush handling +2 days)
    normal = compute_quote(metrics=base_metrics, extraction={"urgency": "low"})
    high = compute_quote(metrics=base_metrics, extraction={"urgency": "high"})
    assert high["lead_time_days"] >= normal["lead_time_days"] + 2


def test_total_equals_sum_of_components(base_metrics):
    q = compute_quote(
        metrics=base_metrics,
        extraction={
            "material": "brass_360",
            "tolerance_mm": 0.2,
            "urgency": "high",
        },
    )
    expected = round(
        q["material_cost"] + q["machining_cost"]
        + q["features_cost"] + q["setup_cost"],
        2,
    )
    assert q["total"] == expected


def test_unknown_material_falls_back_to_default(base_metrics):
    q_default = compute_quote(metrics=base_metrics, extraction=None)
    q_unknown = compute_quote(
        metrics=base_metrics,
        extraction={"material": "unobtainium"},
    )
    assert q_default["material_cost"] == q_unknown["material_cost"]


def test_materials_table_has_required_entries():
    assert "steel_1018" in MATERIALS
    assert "aluminum_6061" in MATERIALS
    assert "brass_360" in MATERIALS
