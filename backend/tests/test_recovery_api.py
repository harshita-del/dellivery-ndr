
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from app.api.v1.recovery import get_recovery_service
from app.services.recovery.exceptions import (
    RecoveryConflictError,
    ShipmentNotFoundError,
)

def test_reattempt_endpoint_success():
    action = SimpleNamespace(
        id=uuid4(),
        action_type="reattempt",
        status="success",
        reason="Customer available",
        action_payload={"date": "2026-12-26", "slot": "afternoon"},
        external_reference="TMS123",
        executed_at=None,
    )

    service = SimpleNamespace(
        schedule_reattempt=AsyncMock(return_value=action)
    )

    async def override_service():
        return service

    app.dependency_overrides[get_recovery_service] = override_service

    try:
        client = TestClient(app)

        response = client.post(
            "/api/v1/recovery/plum/TEST123/reattempt",
            json={
                "attempt_date": "2026-12-26",
                "slot": "afternoon",
                "note": "Customer available",
                "idempotency_key": "api-test-123",
            },
        )

        assert response.status_code == 200
        assert response.json()["status"] == "success"
        assert response.json()["external_reference"] == "TMS123"
        service.schedule_reattempt.assert_awaited_once()

    finally:
        app.dependency_overrides.clear()


def test_reattempt_endpoint_validation_error():
    service = SimpleNamespace(
        schedule_reattempt=AsyncMock(
            side_effect=ValueError("Invalid recovery request.")
        )
    )

    async def override_service():
        return service

    app.dependency_overrides[get_recovery_service] = override_service

    try:
        client = TestClient(app)

        response = client.post(
            "/api/v1/recovery/plum/INVALID/reattempt",
            json={
                "attempt_date": "2026-12-26",
                "slot": "afternoon",
                "note": "Customer available",
                "idempotency_key": "api-test-456",
            },
        )

        assert response.status_code == 400
        assert response.json()["detail"] == "Invalid recovery request."

    finally:
        app.dependency_overrides.clear()

def test_reattempt_endpoint_conflict():

    service = SimpleNamespace(
        schedule_reattempt=AsyncMock(
            side_effect=RecoveryConflictError(
                "This idempotency key has already been used."
            )
        )
    )

    async def override_service():
        return service

    app.dependency_overrides[get_recovery_service] = override_service

    try:
        client = TestClient(app)

        response = client.post(
            "/api/v1/recovery/plum/TEST123/reattempt",
            json={
                "attempt_date": "2026-12-26",
                "slot": "afternoon",
                "note": "Customer available",
                "idempotency_key": "duplicate-key-123",
            },
        )

        assert response.status_code == 409
        assert response.json()["detail"] == (
            "This idempotency key has already been used."
        )

    finally:
        app.dependency_overrides.clear()

def test_reattempt_endpoint_shipment_not_found():

    service = SimpleNamespace(
        schedule_reattempt=AsyncMock(
            side_effect=ShipmentNotFoundError("Shipment not found.")
        )
    )

    async def override_service():
        return service

    app.dependency_overrides[get_recovery_service] = override_service

    try:
        client = TestClient(app)

        response = client.post(
            "/api/v1/recovery/plum/INVALID/reattempt",
            json={
                "attempt_date": "2026-12-26",
                "slot": "afternoon",
                "note": "Customer available",
                "idempotency_key": "api-test-404",
            },
        )

        assert response.status_code == 404
        assert response.json()["detail"] == "Shipment not found."

    finally:
        app.dependency_overrides.clear()