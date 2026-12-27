from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.services.agent_message_service import AgentMessageService


@pytest.mark.asyncio
async def test_ambiguous_reply_keeps_confirmation_pending():
    db = MagicMock()
    service = AgentMessageService(db)

    context = {
        "pending_confirmation": {
            "intent": "reattempt",
            "collected_fields": {
                "requested_date": "2026-12-28",
                "requested_slot": "afternoon",
            },
        },
        "encrypted_tms_api_key": "secret",
    }
    conversation = SimpleNamespace(id=uuid4(), context=context)

    service.conversation_service.add_message = AsyncMock()
    service.conversation_service.update_context = AsyncMock()
    db.commit = AsyncMock()

    response = await service._process_pending_confirmation(
        conversation=conversation,
        context=context,
        shipment=SimpleNamespace(id=uuid4()),
        message="I need to think about it.",
        tms_api_key="secret",
    )

    assert response.requires_customer_confirmation is True
    updated_context = service.conversation_service.update_context.await_args.args[1]
    assert "pending_confirmation" in updated_context
    assert updated_context["encrypted_tms_api_key"] == "secret"


@pytest.mark.asyncio
async def test_negative_reply_clears_pending_confirmation():
    db = MagicMock()
    service = AgentMessageService(db)

    context = {
        "pending_confirmation": {
            "intent": "reattempt",
            "collected_fields": {
                "requested_date": "2026-12-28",
                "requested_slot": "afternoon",
            },
        },
        "pending_intent": "reattempt",
        "collected_fields": {"requested_date": "2026-12-28"},
        "encrypted_tms_api_key": "secret",
    }
    conversation = SimpleNamespace(id=uuid4(), context=context)

    service.conversation_service.add_message = AsyncMock()
    service.conversation_service.update_context = AsyncMock()
    db.commit = AsyncMock()

    response = await service._process_pending_confirmation(
        conversation=conversation,
        context=context,
        shipment=SimpleNamespace(id=uuid4()),
        message="No, thanks.",
        tms_api_key="secret",
    )

    assert response.decision == "no_action"
    updated_context = service.conversation_service.update_context.await_args.args[1]
    assert "pending_confirmation" not in updated_context
    assert "pending_intent" not in updated_context
    assert "collected_fields" not in updated_context
    assert updated_context["encrypted_tms_api_key"] == "secret"

@pytest.mark.asyncio
async def test_successful_action_clears_pending_confirmation():
    db = MagicMock()
    service = AgentMessageService(db)

    context = {
        "pending_confirmation": {"intent": "reattempt"},
        "pending_intent": "reattempt",
        "collected_fields": {"requested_date": "2026-12-28"},
        "encrypted_tms_api_key": "secret",
    }

    conversation = SimpleNamespace(id=uuid4(), context=context)

    action = SimpleNamespace(
        id=uuid4(),
        status="success",
        action_type="reattempt",
    )

    service.conversation_service.update_context = AsyncMock()
    service.conversation_service.add_message = AsyncMock()
    db.commit = AsyncMock()

    await service._save_agent_response(
        conversation,
        context,
        "Your delivery has been scheduled.",
        decision="executed",
        action=action,
    )

    updated_context = (
        service.conversation_service.update_context.await_args.args[1]
    )

    assert "pending_confirmation" not in updated_context
    assert "pending_intent" not in updated_context
    assert "collected_fields" not in updated_context
    assert updated_context["encrypted_tms_api_key"] == "secret"
    assert updated_context["last_action_status"] == "success"

def make_address_test_setup(pincode="201301"):
    db = MagicMock()
    service = AgentMessageService(db)

    service.conversation_service.update_context = AsyncMock()
    service.conversation_service.add_message = AsyncMock()
    db.commit = AsyncMock()

    fields = {
        "new_address": "House 24, Sector 15",
        "new_landmark": "Near City Mall",
        "new_city": "Noida",
        "new_pincode": pincode,
    }

    context = {
        "pending_confirmation": {
            "intent": "address_update",
            "collected_fields": fields,
        },
        "pending_intent": "address_update",
        "collected_fields": fields,
    }

    conversation = SimpleNamespace(
        id=uuid4(),
        context=context,
    )

    shipment = SimpleNamespace(
        awb="TEST123",
        brand=SimpleNamespace(slug="wakefit"),
    )

    return db, service, conversation, shipment, context


@pytest.mark.asyncio
async def test_confirmed_address_update_executes_recovery(
    monkeypatch,
):
    db, service, conversation, shipment, context = (
        make_address_test_setup()
    )

    action = SimpleNamespace(
        id=uuid4(),
        status="success",
        action_type="address",
    )

    calls = []

    class FakeTMSClient:
        def __init__(self, api_key=None):
            self.api_key = api_key

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    class FakeRecoveryService:
        def __init__(self, db, client):
            self.db = db

        async def correct_address(self, **kwargs):
            calls.append(kwargs)
            return action

    monkeypatch.setattr(
        "app.services.agent_message_service.TMSClient",
        FakeTMSClient,
    )
    monkeypatch.setattr(
        "app.services.agent_message_service.RecoveryService",
        FakeRecoveryService,
    )

    db.execute = AsyncMock(
        return_value=SimpleNamespace(
            scalar_one_or_none=lambda: None
        )
    )

    response = await service._process_pending_confirmation(
        shipment=shipment,
        conversation=conversation,
        message="Yes, confirm",
        context=context,
        tms_api_key="test-key",
    )

    assert response.decision == "executed"
    assert response.requires_customer_confirmation is False
    assert len(calls) == 1

    assert calls[0]["line1"] == "House 24, Sector 15"
    assert calls[0]["landmark"] == "Near City Mall"
    assert calls[0]["city"] == "Noida"
    assert calls[0]["pincode"] == "201301"
    assert calls[0]["awb"] == "TEST123"


@pytest.mark.asyncio
async def test_address_update_rejects_invalid_pincode():
    db, service, conversation, shipment, context = (
        make_address_test_setup("20130")
    )

    db.execute = AsyncMock()

    response = await service._process_pending_confirmation(
        shipment=shipment,
        conversation=conversation,
        message="Yes, confirm",
        context=context,
        tms_api_key="test-key",
    )

    assert response.decision == "human_handoff"
    db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_existing_address_action_is_not_submitted_again():
    db, service, conversation, shipment, context = (
        make_address_test_setup()
    )

    existing_action = SimpleNamespace(
        id=uuid4(),
        status="success",
        action_type="address",
    )

    db.execute = AsyncMock(
        return_value=SimpleNamespace(
            scalar_one_or_none=lambda: existing_action
        )
    )

    response = await service._process_pending_confirmation(
        shipment=shipment,
        conversation=conversation,
        message="Yes, confirm",
        context=context,
        tms_api_key="test-key",
    )

    assert response.decision == "executed"
    assert db.execute.await_count == 1