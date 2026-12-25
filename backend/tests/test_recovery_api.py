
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

def test_address_endpoint_success():
    action = SimpleNamespace(
        id=uuid4(),
        action_type="address",
        status="success",
        action_payload={"line1": "New Street"},
        external_reference="TMS456",
        executed_at=None,
    )

    service = SimpleNamespace(
        correct_address=AsyncMock(return_value=action)
    )

    async def override_service():
        return service

    app.dependency_overrides[get_recovery_service] = override_service

    try:
        client = TestClient(app)

        response = client.post(
            "/api/v1/recovery/plum/TEST123/address",
            json={
                "line1": "New Street",
                "landmark": "Near Market",
                "city": "Delhi",
                "pincode": "110001",
                "idempotency_key": "address-test-123",
            },
        )

        assert response.status_code == 200
        assert response.json()["action_type"] == "address"
        assert response.json()["external_reference"] == "TMS456"
        service.correct_address.assert_awaited_once()

    finally:
        app.dependency_overrides.clear()

def test_prepaid_endpoint_success():
    action = SimpleNamespace(
        id=uuid4(),
        action_type="prepaid",
        status="success",
        action_payload={"mode": "prepaid"},
        external_reference="TMS789",
        executed_at=None,
    )

    service = SimpleNamespace(
        convert_to_prepaid=AsyncMock(return_value=action)
    )

    async def override_service():
        return service

    app.dependency_overrides[get_recovery_service] = override_service

    try:
        client = TestClient(app)

        response = client.post(
            "/api/v1/recovery/plum/TEST123/prepaid",
            json={
                "idempotency_key": "prepaid-test-123",
            },
        )

        assert response.status_code == 200
        assert response.json()["action_type"] == "prepaid"
        assert response.json()["external_reference"] == "TMS789"
        service.convert_to_prepaid.assert_awaited_once()

    finally:
        app.dependency_overrides.clear()

def test_rto_endpoint_success():
    action = SimpleNamespace(
        id=uuid4(),
        action_type="rto",
        status="success",
        reason="Customer refused delivery",
        external_reference="TMS999",
        executed_at=None,
    )

    service = SimpleNamespace(
        mark_rto=AsyncMock(return_value=action)
    )

    async def override_service():
        return service

    app.dependency_overrides[get_recovery_service] = override_service

    try:
        client = TestClient(app)

        response = client.post(
            "/api/v1/recovery/plum/TEST123/rto",
            json={
                "reason": "Customer refused delivery",
                "idempotency_key": "rto-test-123",
            },
        )

        assert response.status_code == 200
        assert response.json()["action_type"] == "rto"
        assert response.json()["reason"] == "Customer refused delivery"
        assert response.json()["external_reference"] == "TMS999"
        service.mark_rto.assert_awaited_once()

    finally:
        app.dependency_overrides.clear()

def test_opt_out_endpoint_success():
    action = SimpleNamespace(
        id=uuid4(),
        action_type="opt_out",
        status="success",
        external_reference="TMS555",
        executed_at=None,
    )

    service = SimpleNamespace(
        opt_out=AsyncMock(return_value=action)
    )

    async def override_service():
        return service

    app.dependency_overrides[get_recovery_service] = override_service

    try:
        client = TestClient(app)

        response = client.post(
            "/api/v1/recovery/plum/TEST123/opt-out",
            json={
                "idempotency_key": "opt-out-test-123",
            },
        )

        assert response.status_code == 200
        assert response.json()["action_type"] == "opt_out"
        assert response.json()["external_reference"] == "TMS555"
        service.opt_out.assert_awaited_once()

    finally:
        app.dependency_overrides.clear()

def test_get_recovery_action_success():
    action_id = uuid4()

    action = SimpleNamespace(
        id=action_id,
        action_type="reattempt",
        status="success",
        reason="Customer available",
        action_payload={"slot": "afternoon"},
        external_reference="TMS123",
        executed_at=None,
    )

    service = SimpleNamespace(
        get_action=AsyncMock(return_value=action)
    )

    async def override_service():
        return service

    app.dependency_overrides[get_recovery_service] = override_service

    try:
        client = TestClient(app)
        response = client.get(
            f"/api/v1/recovery/actions/{action_id}"
        )

        assert response.status_code == 200
        assert response.json()["id"] == str(action_id)
        assert response.json()["status"] == "success"
        assert response.json()["external_reference"] == "TMS123"

        service.get_action.assert_awaited_once_with(str(action_id))

    finally:
        app.dependency_overrides.clear()


def test_get_recovery_action_not_found():
    action_id = uuid4()

    service = SimpleNamespace(
        get_action=AsyncMock(return_value=None)
    )

    async def override_service():
        return service

    app.dependency_overrides[get_recovery_service] = override_service

    try:
        client = TestClient(app)
        response = client.get(
            f"/api/v1/recovery/actions/{action_id}"
        )

        assert response.status_code == 404
        assert response.json()["detail"] == "Recovery action not found."

    finally:
        app.dependency_overrides.clear()


def test_get_recovery_action_invalid_uuid():
    client = TestClient(app)

    response = client.get(
        "/api/v1/recovery/actions/not-a-valid-uuid"
    )

    assert response.status_code == 422