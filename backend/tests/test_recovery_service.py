from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from sqlalchemy.exc import IntegrityError
from app.services.recovery.service import RecoveryService
from app.services.recovery.exceptions import RecoveryConflictError

@pytest.mark.asyncio
async def test_schedule_reattempt_success():

    db = AsyncMock()
    db.add = MagicMock()

    db.get = AsyncMock(
    side_effect=lambda model, action_id: db.add.call_args.args[0]
)
    
    client = MagicMock()
    service = RecoveryService(db, client)

    shipment = SimpleNamespace(id=uuid4())

    service._get_shipment = AsyncMock(return_value=shipment)
    service._get_existing_action = AsyncMock(return_value=None)

    service.tms_recovery.schedule_reattempt = AsyncMock(
        return_value={"id": "TMS123", "status": "accepted"}
    )

    result = await service.schedule_reattempt(
        brand_slug="plum",
        awb="TEST123",
        attempt_date=date(2026, 12, 26),
        slot="afternoon",
        note="Customer available",
        idempotency_key="test-reattempt-123",
    )

    assert result.status == "success"
    assert result.external_reference == "TMS123"
    assert db.commit.await_count == 2


@pytest.mark.asyncio
async def test_duplicate_recovery_blocked():

    db = AsyncMock()
    client = MagicMock()

    service = RecoveryService(db, client)

    shipment_id = uuid4()

    shipment = SimpleNamespace(id=shipment_id)

    existing = SimpleNamespace(
        shipment_id=shipment_id,
        action_type="reattempt",
        status="success",
    )

    service._get_shipment = AsyncMock(return_value=shipment)
    service._get_existing_action = AsyncMock(return_value=existing)

    service.tms_recovery.schedule_reattempt = AsyncMock()

    with pytest.raises(RecoveryConflictError, match="already exists"):
        await service.schedule_reattempt(
            brand_slug="plum",
            awb="TEST123",
            attempt_date=date(2026, 12, 26),
            slot="afternoon",
            note="Customer available",
            idempotency_key="test-reattempt-123",
        )

    service.tms_recovery.schedule_reattempt.assert_not_awaited()

@pytest.mark.asyncio
async def test_create_action_handles_duplicate_idempotency_key():

    db = AsyncMock()
    db.add = MagicMock()

    db.commit.side_effect = IntegrityError(
        "INSERT INTO recovery_actions",
        {},
        Exception("duplicate key"),
    )

    service = RecoveryService(db, MagicMock())

    shipment = SimpleNamespace(id=uuid4())

    with pytest.raises(
    RecoveryConflictError,
    match="idempotency key has already been used",
):
        await service._create_action(
            shipment=shipment,
            action_type="reattempt",
            idempotency_key="duplicate-key-123",
            action_payload={"slot": "afternoon"},
        )

    db.add.assert_called_once()
    db.rollback.assert_awaited_once()

@router.get("/actions/{action_id}")
async def get_recovery_action(
    action_id: UUID,
    service: RecoveryService = Depends(get_recovery_service),
):
    action = await service.get_action(str(action_id))

    if action is None:
        raise HTTPException(
            status_code=404,
            detail="Recovery action not found.",
        )

    return {
        "id": str(action.id),
        "action_type": action.action_type,
        "status": action.status,
        "reason": action.reason,
        "action_payload": action.action_payload,
        "external_reference": action.external_reference,
        "executed_at": action.executed_at,
    }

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