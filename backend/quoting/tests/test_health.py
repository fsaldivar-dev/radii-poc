"""REQ-0004: trivial liveness probe."""
import pytest
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_health_returns_ok():
    client = APIClient()
    response = client.get("/health/")
    assert response.status_code == 200
    assert response.json() == {"ok": True}
