"""Models for the quoting app."""
from __future__ import annotations

import uuid
from decimal import Decimal

from django.core.serializers.json import DjangoJSONEncoder
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Job(models.Model):
    STATUS = [
        ("pending", "pending"),
        ("processing", "processing"),
        ("done", "done"),
        ("failed", "failed"),
        ("cancelled", "cancelled"),
    ]
    STAGES = [
        ("queued", "queued"),
        ("parsing", "parsing"),
        ("ai_extraction", "ai_extraction"),
        ("quoting", "quoting"),
        ("finished", "finished"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    status = models.CharField(max_length=16, choices=STATUS, default="pending")
    stage = models.CharField(max_length=32, choices=STAGES, default="queued")
    progress = models.PositiveSmallIntegerField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    file = models.FileField(upload_to="uploads/", null=True, blank=True)
    payload = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:  # pragma: no cover
        return f"Job<{self.id} {self.status}/{self.stage}>"

    # --- Transitions ---------------------------------------------------
    def mark_processing(self) -> None:
        self.status = "processing"
        self.save(update_fields=["status", "updated_at"])

    def mark_done(self) -> None:
        self.status = "done"
        self.stage = "finished"
        self.progress = 100
        self.save(update_fields=["status", "stage", "progress", "updated_at"])

    def mark_cancelled(self) -> None:
        self.status = "cancelled"
        self.save(update_fields=["status", "updated_at"])

    def mark_failed(self, msg: str) -> None:
        self.status = "failed"
        self.error_message = msg or ""
        self.save(update_fields=["status", "error_message", "updated_at"])

    def update_stage(self, stage: str, progress: int) -> None:
        self.stage = stage
        self.progress = progress
        self.save(update_fields=["stage", "progress", "updated_at"])


class Extraction(models.Model):
    """Persisted output of the Ollama requirement extraction step (REQ-0041)."""

    STATUS = [
        ("ok", "ok"),
        ("unavailable", "unavailable"),
        ("skipped", "skipped"),
    ]
    URGENCY = [
        ("low", "low"),
        ("normal", "normal"),
        ("high", "high"),
    ]

    job = models.OneToOneField(
        Job,
        on_delete=models.CASCADE,
        related_name="extraction",
    )
    status = models.CharField(max_length=16, choices=STATUS, default="ok")
    material = models.CharField(max_length=255, null=True, blank=True)
    tolerance_mm = models.FloatField(null=True, blank=True)
    finish = models.CharField(max_length=255, null=True, blank=True)
    deadline = models.DateField(null=True, blank=True)
    urgency = models.CharField(
        max_length=16, choices=URGENCY, null=True, blank=True
    )
    raw_response = models.JSONField(default=dict, blank=True, encoder=DjangoJSONEncoder)
    error_message = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:  # pragma: no cover
        return f"Extraction<job={self.job_id} {self.status}>"


class Quote(models.Model):
    """Persisted pricing result for a Job (REQ-0033).

    OneToOne to Job with related_name="quote" so the BFF picks it up
    automatically via `getattr(job, "quote", None)`.
    """

    job = models.OneToOneField(
        Job,
        on_delete=models.CASCADE,
        related_name="quote",
    )
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    total_price = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    currency = models.CharField(max_length=8, default="USD")
    breakdown = models.JSONField(default=dict, blank=True, encoder=DjangoJSONEncoder)
    lead_time_days = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:  # pragma: no cover
        return f"Quote<job={self.job_id} {self.total_price} {self.currency}>"

    @property
    def breakdown_lines(self) -> list[str]:
        """Convenience accessor used by the BFF."""
        bd = self.breakdown or {}
        return list(bd.get("breakdown_lines") or [])
