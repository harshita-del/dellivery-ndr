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