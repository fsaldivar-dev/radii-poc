"""DRF serializers for the quoting app."""
from __future__ import annotations

from numbers import Real
from typing import Any

from rest_framework import serializers

from quoting.models import Job


def _is_number(v: Any) -> bool:
    return isinstance(v, Real) and not isinstance(v, bool)


def _validate_geometry_payload(payload: dict) -> dict:
    """Validate the inner JSON shape and return it unchanged on success."""
    errors: dict[str, Any] = {}

    if not isinstance(payload, dict):
        raise serializers.ValidationError({"payload": "Must be a JSON object."})

    geom = payload.get("geometria_2d")
    if geom is None:
        errors["geometria_2d"] = "This field is required."
    elif not isinstance(geom, dict):
        errors["geometria_2d"] = "Must be an object."
    else:
        puntos = geom.get("puntos_silueta")
        if puntos is None:
            errors["puntos_silueta"] = "This field is required."
        elif not isinstance(puntos, list):
            errors["puntos_silueta"] = "Must be a list."
        elif len(puntos) < 3:
            errors["puntos_silueta"] = "Must contain at least 3 points."
        else:
            point_errors: list[Any] = []
            any_bad = False
            for idx, p in enumerate(puntos):
                if not isinstance(p, dict):
                    point_errors.append({"_": f"Point {idx} must be an object."})
                    any_bad = True
                    continue
                pe: dict[str, str] = {}
                for key in ("x", "y"):
                    if key not in p:
                        pe[key] = "This field is required."
                    elif not _is_number(p[key]):
                        pe[key] = "Must be a number."
                if pe:
                    any_bad = True
                point_errors.append(pe)
            if any_bad:
                errors["puntos_silueta"] = point_errors

    if errors:
        raise serializers.ValidationError(errors)
    return payload


class JobCreateSerializer(serializers.Serializer):
    """Accepts either {"payload": {...}} or the bare payload at top level."""

    payload = serializers.JSONField(required=False)

    def to_internal_value(self, data):
        # Support flat input by wrapping it under "payload".
        if isinstance(data, dict) and "payload" not in data:
            data = {"payload": data}
        return super().to_internal_value(data)

    def validate(self, attrs):
        payload = attrs.get("payload")
        if payload is None:
            raise serializers.ValidationError({"payload": "This field is required."})
        attrs["payload"] = _validate_geometry_payload(payload)
        return attrs

    def create(self, validated_data):
        return Job.objects.create(
            payload=validated_data["payload"],
            status="pending",
            stage="queued",
        )
