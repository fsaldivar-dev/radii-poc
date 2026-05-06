"""Deterministic pricing service for the Radii POC.

Pure-Python module (no Django imports). Computes a CNC-style machining quote
from geometric metrics produced by the geometry pipeline plus an optional
LLM-extracted spec dict.

Inputs
------
metrics : dict
    {
      "area": float (mm^2),
      "perimeter": float (mm),
      "bbox": [w, h] (mm),
      "segments_count": int,
      "thread": {"has_thread": bool, "density": float},
    }
extraction : dict | None
    {
      "material": str,            # one of MATERIALS keys
      "tolerance_mm": float,      # tightest tolerance requested
      "finish": str,              # cosmetic finish (optional)
      "deadline": str,            # ISO date (optional, informational)
      "urgency": str,             # "low" | "normal" | "high"
    }

Formula (deterministic)
-----------------------
Let M  = MATERIALS[material]  (fallback steel_1018 if missing/unknown)
    A  = metrics.area
    P  = metrics.perimeter
    S  = metrics.segments_count
    Tf = tolerance_factor(extraction.tolerance_mm)
        >= 0.5 mm    -> 1.0
        0.1 .. 0.5   -> 1.3
        < 0.1        -> 1.8
        None         -> 1.0

  material_cost  = A * M.price_per_mm2
  machining_cost = (P * 0.02 + S * 0.5) * M.machining_mult * Tf
  features_cost  = thread_cost + finish_cost
        thread_cost  = 8.0 + 4.0 * thread.density  (if thread.has_thread else 0)
        finish_cost  = 5.0 if extraction.finish else 0
  setup_cost     = SETUP_COST  (flat $25)
  total          = round(sum of the four buckets, 2)

Lead time
---------
  base 5 days
    + 2 if urgency == "high"
    - 1 if urgency == "low"  (floor 3)
    + 1 if any tight tolerance (Tf >= 1.3)
    + 1 if thread present
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional


SETUP_COST: float = 25.0
CURRENCY: str = "USD"

MATERIALS: Dict[str, Dict[str, float]] = {
    "steel_1018":     {"price_per_mm2": 0.005, "machining_mult": 1.0},
    "stainless_304":  {"price_per_mm2": 0.018, "machining_mult": 1.4},
    "aluminum_6061":  {"price_per_mm2": 0.012, "machining_mult": 0.8},
    "aluminum_7075":  {"price_per_mm2": 0.018, "machining_mult": 0.85},
    "brass_360":      {"price_per_mm2": 0.025, "machining_mult": 0.9},
    "titanium_g5":    {"price_per_mm2": 0.060, "machining_mult": 2.0},
}
DEFAULT_MATERIAL = "steel_1018"

# Pretty display names (Spanish) per canonical key.
MATERIAL_DISPLAY: Dict[str, str] = {
    "steel_1018":    "Acero 1018",
    "stainless_304": "Acero inoxidable 304",
    "aluminum_6061": "Aluminio 6061-T6",
    "aluminum_7075": "Aluminio 7075-T6",
    "brass_360":     "Latón 360",
    "titanium_g5":   "Titanio Grado 5",
}


def _normalize_material_text(name: str) -> str:
    """Normalize free-form material strings for alias matching."""
    s = name.strip().lower()
    for ch in ("-", "_", "/"):
        s = s.replace(ch, " ")
    return " ".join(s.split())


# Substring tokens (already normalized) → canonical MATERIALS key.
# Order matters: more specific tokens before generic ones.
_MATERIAL_TOKENS: List[tuple[str, str]] = [
    ("aluminio 7075", "aluminum_7075"),
    ("aluminum 7075", "aluminum_7075"),
    ("7075", "aluminum_7075"),
    ("aluminio 6061", "aluminum_6061"),
    ("aluminum 6061", "aluminum_6061"),
    ("6061", "aluminum_6061"),
    ("aluminio", "aluminum_6061"),
    ("aluminum", "aluminum_6061"),
    ("acero inoxidable", "stainless_304"),
    ("inoxidable", "stainless_304"),
    ("stainless", "stainless_304"),
    ("inox", "stainless_304"),
    ("304", "stainless_304"),
    ("acero 1018", "steel_1018"),
    ("steel 1018", "steel_1018"),
    ("1018", "steel_1018"),
    ("acero", "steel_1018"),
    ("steel", "steel_1018"),
    ("titanio", "titanium_g5"),
    ("titanium", "titanium_g5"),
    ("ti6al4v", "titanium_g5"),
    ("laton", "brass_360"),
    ("latón", "brass_360"),
    ("brass", "brass_360"),
]


def _tolerance_factor(tol: Optional[float]) -> float:
    if tol is None:
        return 1.0
    if tol >= 0.5:
        return 1.0
    if tol >= 0.1:
        return 1.3
    return 1.8


def _resolve_material(name: Optional[str]) -> tuple[str, Dict[str, float]]:
    """Map free-form material text to a canonical MATERIALS key.

    Returns (canonical_key, properties). Falls back to DEFAULT_MATERIAL
    when the input is empty or no token matches.
    """
    if name:
        if name in MATERIALS:
            return name, MATERIALS[name]
        normalized = _normalize_material_text(name)
        for token, canonical in _MATERIAL_TOKENS:
            if token in normalized:
                return canonical, MATERIALS[canonical]
    return DEFAULT_MATERIAL, MATERIALS[DEFAULT_MATERIAL]


def _lead_time(extraction: Optional[Dict[str, Any]],
               tol_factor: float,
               has_thread: bool) -> int:
    days = 5
    urgency = (extraction or {}).get("urgency")
    if urgency == "high":
        days += 2
    elif urgency == "low":
        days = max(3, days - 1)
    if tol_factor >= 1.3:
        days += 1
    if has_thread:
        days += 1
    return days


def compute_quote(metrics: Dict[str, Any],
                  extraction: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Compute a deterministic quote from geometry metrics + optional spec.

    See module docstring for the full formula.
    """
    extraction = extraction or {}

    area = float(metrics.get("area", 0.0))
    perimeter = float(metrics.get("perimeter", 0.0))
    segments_count = int(metrics.get("segments_count", 0))
    thread = metrics.get("thread") or {"has_thread": False, "density": 0.0}
    has_thread = bool(thread.get("has_thread", False))
    thread_density = float(thread.get("density", 0.0))

    tol = extraction.get("tolerance_mm")
    tol_factor = _tolerance_factor(tol)

    mat_name, mat = _resolve_material(extraction.get("material"))

    material_cost = area * mat["price_per_mm2"]
    machining_cost = (perimeter * 0.02 + segments_count * 0.5) \
        * mat["machining_mult"] * tol_factor

    thread_cost = (8.0 + 4.0 * thread_density) if has_thread else 0.0
    finish_cost = 5.0 if extraction.get("finish") else 0.0
    features_cost = thread_cost + finish_cost

    setup_cost = SETUP_COST
    total = round(material_cost + machining_cost + features_cost + setup_cost, 2)

    lead_time_days = _lead_time(extraction, tol_factor, has_thread)

    raw_material = extraction.get("material")
    pretty_material = MATERIAL_DISPLAY.get(mat_name, mat_name)
    # If the LLM returned a name we couldn't recognize, surface that fact.
    if raw_material and _normalize_material_text(raw_material) not in _normalize_material_text(pretty_material):
        material_label = f"{pretty_material} (interpretado de «{raw_material}»)"
    else:
        material_label = pretty_material

    # Friendlier human-readable description of tolerance impact.
    if tol_factor >= 1.8:
        tol_note = f"tolerancia muy estricta (±{tol:.2f} mm, +80%)"
    elif tol_factor >= 1.3:
        tol_note = f"tolerancia estricta (±{tol:.2f} mm, +30%)"
    else:
        tol_note = "tolerancia estándar"

    feature_parts: List[str] = []
    if has_thread:
        feature_parts.append(f"roscado (densidad {thread_density:.1f})")
    if extraction.get("finish"):
        feature_parts.append(f"acabado {extraction['finish']}")

    breakdown_lines: List[str] = [
        f"Material · {material_label}: {area:,.1f} mm² × ${mat['price_per_mm2']:.4f}/mm² = ${material_cost:,.2f}",
        f"Mecanizado · {perimeter:,.1f} mm de perímetro, {segments_count:,} segmentos, {tol_note}: ${machining_cost:,.2f}",
    ]
    if features_cost > 0:
        breakdown_lines.append(
            f"Acabados · {' + '.join(feature_parts)}: ${features_cost:,.2f}"
        )
    breakdown_lines.append(f"Preparación de máquina: ${setup_cost:,.2f}")
    breakdown_lines.append(
        f"Total: ${total:,.2f} {CURRENCY} · entrega en {lead_time_days} días"
    )

    return {
        "material": mat_name,
        "material_cost": round(material_cost, 2),
        "machining_cost": round(machining_cost, 2),
        "features_cost": round(features_cost, 2),
        "setup_cost": round(setup_cost, 2),
        "total": total,
        "currency": CURRENCY,
        "lead_time_days": lead_time_days,
        "breakdown_lines": breakdown_lines,
    }
