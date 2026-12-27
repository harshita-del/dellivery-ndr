from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
import httpx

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


@pytest.mark.asyncio
async def test_correct_address_success():

    db = AsyncMock()
    db.add = MagicMock()

    db.get = AsyncMock(
        side_effect=lambda model, action_id: db.add.call_args.args[0]
    )

    service = RecoveryService(db, MagicMock())

    shipment = SimpleNamespace(id=uuid4())

    service._get_shipment = AsyncMock(return_value=shipment)
    service._get_existing_action = AsyncMock(return_value=None)

    service.tms_recovery.correct_address = AsyncMock(
        return_value={
            "id": "TMS-ADDR-123",
            "status": "accepted",
        }
    )

    result = await service.correct_address(
        brand_slug="wakefit",
        awb="TEST123",
        line1="House 24, Sector 15",
        landmark="Near City Mall",
        city="Noida",
        pincode="201301",
        idempotency_key="address-test-123",
    )

    assert result.status == "success"
    assert result.action_type == "address"
    assert result.external_reference == "TMS-ADDR-123"

    service.tms_recovery.correct_address.assert_awaited_once_with(
    awb="TEST123",
    line1="House 24, Sector 15",
    landmark="Near City Mall",
    city="Noida",
    pincode="201301",
    idempotency_key="address-test-123",
)

    assert result.action_payload["line1"] == "House 24, Sector 15"
    assert result.action_payload["landmark"] == "Near City Mall"
    assert result.action_payload["city"] == "Noida"
    assert result.action_payload["pincode"] == "201301"

@pytest.mark.asyncio
async def test_duplicate_address_recovery_blocked():

    db = AsyncMock()
    service = RecoveryService(db, MagicMock())

    shipment_id = uuid4()
    shipment = SimpleNamespace(id=shipment_id)

    existing = SimpleNamespace(
        shipment_id=shipment_id,
        action_type="address",
        status="success",
    )

    service._get_shipment = AsyncMock(return_value=shipment)
    service._get_existing_action = AsyncMock(return_value=existing)
    service.tms_recovery.correct_address = AsyncMock()

    with pytest.raises(RecoveryConflictError, match="already exists"):
        await service.correct_address(
            brand_slug="wakefit",
            awb="TEST123",
            line1="House 24",
            landmark="Near City Mall",
            city="Noida",
            pincode="201301",
            idempotency_key="address-test-123",
        )

    service.tms_recovery.correct_address.assert_not_awaited()

@pytest.mark.asyncio
async def test_execute_action_timeout_marks_unknown():

    db = AsyncMock()

    action = SimpleNamespace(
        id=uuid4(),
        status="pending",
        reason=None,
        executed_at=None,
    )

    db.get = AsyncMock(return_value=action)

    service = RecoveryService(db, MagicMock())

    async def timeout_operation():
        raise httpx.ReadTimeout("TMS request timed out")

    with pytest.raises(httpx.ReadTimeout):
        await service._execute_action(action, timeout_operation)

    assert action.status == "unknown"
    assert action.executed_at is not None

    db.rollback.assert_awaited_once()
    db.commit.assert_awaited_once()

@pytest.mark.asyncio
async def test_execute_action_rejection_marks_failed():

    db = AsyncMock()

    action = SimpleNamespace(
        id=uuid4(),
        status="pending",
        reason=None,
        executed_at=None,
    )

    db.get = AsyncMock(return_value=action)

    service = RecoveryService(db, MagicMock())

    request = httpx.Request(
        "POST",
        "https://example.com/address",
    )

    response = httpx.Response(400, request=request)

    error = httpx.HTTPStatusError(
        "TMS rejected address",
        request=request,
        response=response,
    )

    async def rejected_operation():
        raise error

    with pytest.raises(httpx.HTTPStatusError):
        await service._execute_action(action, rejected_operation)

    assert action.status == "failed"
    assert action.executed_at is not None
    assert action.reason == "TMS rejected address"

    db.rollback.assert_awaited_once()
    db.commit.assert_awaited_once()