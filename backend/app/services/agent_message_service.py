
import hashlib
import re
from datetime import date

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.agents.api_schema import AgentMessageResponse
from app.agents.decision_engine import (
    classify_confirmation,
)
from app.agents.orchestrator import process_message
from app.integrations.tms.client import TMSClient
from app.models.recovery_action import RecoveryAction
from app.services.conversation_service import ConversationService
from app.services.recovery.exceptions import RecoveryConflictError
from app.services.recovery.service import RecoveryService


class AgentMessageService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.conversation_service = ConversationService(db)

    @staticmethod
    def _idempotency_key(
        conversation_id,
        attempt_date: date,
        slot: str,
    ) -> str:
        action_identity = (
            f"reattempt:{attempt_date.isoformat()}:{slot.strip().lower()}"
        )

        digest = hashlib.sha256(
            action_identity.encode("utf-8")
        ).hexdigest()[:20]

        return f"agent-reattempt-{conversation_id}-{digest}"

    @staticmethod
    def _address_idempotency_key(
        conversation_id,
        line1: str,
        landmark: str,
        city: str,
        pincode: str,
    ) -> str:
        action_identity = "|".join(
            " ".join(value.strip().lower().split())
            for value in (line1, landmark, city, pincode)
        )

        digest = hashlib.sha256(
            action_identity.encode("utf-8")
        ).hexdigest()[:20]

        return f"agent-address-{conversation_id}-{digest}"

    async def _find_action(
        self,
        idempotency_key: str,
    ) -> RecoveryAction | None:
        result = await self.db.execute(
            select(RecoveryAction).where(
                RecoveryAction.idempotency_key == idempotency_key
            )
        )

        return result.scalar_one_or_none()

    async def _save_agent_response(
        self,
        conversation,
        context: dict,
        response_message: str,
        *,
        decision: str,
        action: RecoveryAction | None = None,
    ) -> None:
        new_context = {
            **context,
            "last_decision": decision,
        }

        if decision != "awaiting_confirmation":
            for key in (
                "pending_confirmation",
                "pending_intent",
                "collected_fields",
            ):
                new_context.pop(key, None)

        if action is not None:
            new_context.update({
                "last_action_id": str(action.id),
                "last_action_status": action.status,
                "last_action_type": action.action_type,
                "last_action_message": response_message,
            })

        await self.conversation_service.update_context(
            conversation,
            new_context,
        )

        await self.conversation_service.add_message(
            conversation_id=conversation.id,
            sender="agent",
            content=response_message,
        )

        await self.db.commit()

    async def _process_address_confirmation(
        self,
        *,
        shipment,
        conversation,
        context: dict,
        pending: dict,
        tms_api_key: str | None,
    ) -> AgentMessageResponse:
        fields = pending.get("collected_fields") or {}

        line1 = fields.get("new_address")
        landmark = fields.get("new_landmark")
        city = fields.get("new_city")
        pincode = fields.get("new_pincode")

        values = (line1, landmark, city, pincode)

        valid_fields = all(
            isinstance(value, str) and value.strip()
            for value in values
        )

        valid_pincode = (
            isinstance(pincode, str)
            and re.fullmatch(r"\d{6}", pincode.strip()) is not None
        )

        if not valid_fields or not valid_pincode:
            response = (
                "I couldn't process your address update because "
                "some address details are missing or invalid. "
                "Please contact support for assistance."
            )

            await self._save_agent_response(
                conversation,
                context,
                response,
                decision="handoff_required",
            )

            return AgentMessageResponse(
                conversation_id=conversation.id,
                intent="address_update",
                confidence=1.0,
                decision="human_handoff",
                response_message=response,
                missing_fields=[],
                requires_customer_confirmation=False,
            )

        line1 = line1.strip()
        landmark = landmark.strip()
        city = city.strip()
        pincode = pincode.strip()

        idempotency_key = self._address_idempotency_key(
            conversation.id,
            line1,
            landmark,
            city,
            pincode,
        )

        existing_action = await self._find_action(idempotency_key)

        if existing_action is not None:
            return await self._finish_address_action(
                conversation=conversation,
                context=context,
                action=existing_action,
            )

        try:
            async with TMSClient(api_key=tms_api_key) as client:
                recovery_service = RecoveryService(
                    self.db,
                    client,
                )

                action = await recovery_service.correct_address(
                    brand_slug=shipment.brand.slug,
                    awb=shipment.awb,
                    line1=line1,
                    landmark=landmark,
                    city=city,
                    pincode=pincode,
                    idempotency_key=idempotency_key,
                )

        except RecoveryConflictError:
            await self.db.rollback()

            action = await self._find_action(idempotency_key)

            if action is None:
                raise

            return await self._finish_address_action(
                conversation=conversation,
                context=context,
                action=action,
            )

        except ValueError as exc:
            action = await self._find_action(idempotency_key)

            response = (
                f"I couldn't update your delivery address: {exc} "
                "Please check your details or contact support."
            )

            await self._save_agent_response(
                conversation,
                context,
                response,
                decision="validation_failed",
                action=action,
            )

            return AgentMessageResponse(
                conversation_id=conversation.id,
                intent="address_update",
                confidence=1.0,
                decision="validation_failed",
                response_message=response,
                missing_fields=[],
                requires_customer_confirmation=False,
            )

        except httpx.HTTPError:
            action = await self._find_action(idempotency_key)

            if action is None:
                raise

            return await self._finish_address_action(
                conversation=conversation,
                context=context,
                action=action,
            )

        return await self._finish_address_action(
            conversation=conversation,
            context=context,
            action=action,
        )

    async def _finish_address_action(
        self,
        *,
        conversation,
        context: dict,
        action: RecoveryAction,
    ) -> AgentMessageResponse:
        if action.status == "success":
            response = (
                "Your delivery address has been successfully updated."
            )
            decision = "executed"

        elif action.status == "unknown":
            response = (
                "Your address update was submitted, but its final "
                "status could not be verified. Please contact support "
                "before submitting another update."
            )
            decision = "reconciliation_required"

        elif action.status == "pending":
            response = (
                "Your address update is still being processed. "
                "Please contact support for its current status."
            )
            decision = "processing"

        else:
            response = (
                "Your previous address update was not completed. "
                "Please contact our support team before trying again."
            )
            decision = "failed"

        await self._save_agent_response(
            conversation,
            context,
            response,
            decision=decision,
            action=action,
        )

        return AgentMessageResponse(
            conversation_id=conversation.id,
            intent="address_update",
            confidence=1.0,
            decision=decision,
            response_message=response,
            missing_fields=[],
            requires_customer_confirmation=False,
        )

    async def _process_pending_confirmation(
        self,
        *,
        shipment,
        conversation,
        message: str,
        context: dict,
        tms_api_key: str | None,
    ) -> AgentMessageResponse:
        pending = context.get("pending_confirmation") or {}
        intent = pending.get("intent", "unknown")

        confirmation = classify_confirmation(message)

        if confirmation is None:
            if intent == "address_update":
                response = (
                    "Your proposed address update is ready. "
                    "Please reply yes to update your address, "
                    "or no to cancel."
                )

            else:
                response = (
                    "I have your delivery request ready. "
                    "Please reply yes to confirm the scheduled delivery, "
                    "or no to cancel this request."
                )

            await self._save_agent_response(
                conversation,
                context,
                response,
                decision="awaiting_confirmation",
            )

            return AgentMessageResponse(
                conversation_id=conversation.id,
                intent=intent,
                confidence=1.0,
                decision="ask_confirmation",
                response_message=response,
                missing_fields=[],
                requires_customer_confirmation=True,
            )

        if confirmation is False:
            if intent == "address_update":
                response = (
                    "No problem. I haven't changed your delivery address. "
                    "Let me know if you need anything else."
                )

            else:
                response = (
                    "No problem. I haven't scheduled another delivery "
                    "attempt. Let me know if you'd like help with anything else."
                )

            await self._save_agent_response(
                conversation,
                context,
                response,
                decision="declined",
            )

            return AgentMessageResponse(
                conversation_id=conversation.id,
                intent=intent,
                confidence=1.0,
                decision="no_action",
                response_message=response,
                missing_fields=[],
                requires_customer_confirmation=False,
            )

        if intent == "address_update":
            return await self._process_address_confirmation(
                shipment=shipment,
                conversation=conversation,
                context=context,
                pending=pending,
                tms_api_key=tms_api_key,
            )

        if intent != "reattempt":
            response = (
                "I've received your confirmation. "
                "This request needs assistance from our support team "
                "before it can be processed."
            )

            await self._save_agent_response(
                conversation,
                context,
                response,
                decision="handoff_required",
            )

            return AgentMessageResponse(
                conversation_id=conversation.id,
                intent=intent,
                confidence=1.0,
                decision="human_handoff",
                response_message=response,
                missing_fields=[],
                requires_customer_confirmation=False,
            )

        approved_fields = pending.get("collected_fields") or {}

        requested_date = approved_fields.get("requested_date")
        requested_slot = approved_fields.get("requested_slot")

        if not requested_date or not requested_slot:
            raise ValueError(
                "The pending reattempt is missing its approved date or slot."
            )

        try:
            attempt_date = date.fromisoformat(requested_date)
        except (ValueError, TypeError) as exc:
            raise ValueError(
                "The approved delivery date must use YYYY-MM-DD format."
            ) from exc

        slot = str(requested_slot).strip().lower()

        if not slot:
            raise ValueError("The approved delivery slot is invalid.")

        idempotency_key = self._idempotency_key(
            conversation.id,
            attempt_date,
            slot,
        )

        existing_action = await self._find_action(idempotency_key)

        if existing_action is not None:
            status = existing_action.status

            if status == "success":
                response = (
                    "Your delivery reattempt has already been successfully "
                    f"scheduled for {attempt_date.isoformat()}, {slot}."
                )
                decision = "executed"

            elif status == "unknown":
                response = (
                    "Your scheduling request was sent, but its final status "
                    "could not be confirmed. To avoid a duplicate booking, "
                    "please contact our support team for verification."
                )
                decision = "reconciliation_required"

            elif status == "pending":
                response = (
                    "Your delivery scheduling request is still being "
                    "processed. Please contact support if you need an update."
                )
                decision = "processing"

            else:
                response = (
                    "Your earlier scheduling request was not completed. "
                    "Please contact our support team before trying again."
                )
                decision = "failed"

            await self._save_agent_response(
                conversation,
                context,
                response,
                decision=decision,
                action=existing_action,
            )

            return AgentMessageResponse(
                conversation_id=conversation.id,
                intent="reattempt",
                confidence=1.0,
                decision=decision,
                response_message=response,
                missing_fields=[],
                requires_customer_confirmation=False,
            )

        try:
            async with TMSClient(api_key=tms_api_key) as client:
                recovery_service = RecoveryService(
                    self.db,
                    client,
                )

                action = await recovery_service.schedule_reattempt(
                    brand_slug=shipment.brand.slug,
                    awb=shipment.awb,
                    attempt_date=attempt_date,
                    slot=slot,
                    note="Customer-confirmed delivery reattempt via agent",
                    idempotency_key=idempotency_key,
                    conversation_id=conversation.id,
                )

        except RecoveryConflictError:
            await self.db.rollback()

            existing_action = await self._find_action(idempotency_key)

            if existing_action is None:
                raise

            if existing_action.status == "success":
                response = (
                    "Your delivery reattempt has already been successfully "
                    f"scheduled for {attempt_date.isoformat()}, {slot}."
                )
                decision = "executed"

            elif existing_action.status == "unknown":
                response = (
                    "Your scheduling request could not be verified. "
                    "Please contact support to avoid a duplicate booking."
                )
                decision = "reconciliation_required"

            else:
                response = (
                    "A scheduling request already exists. "
                    "Please contact support for its current status."
                )
                decision = "processing"

            await self._save_agent_response(
                conversation,
                context,
                response,
                decision=decision,
                action=existing_action,
            )

            return AgentMessageResponse(
                conversation_id=conversation.id,
                intent="reattempt",
                confidence=1.0,
                decision=decision,
                response_message=response,
                missing_fields=[],
                requires_customer_confirmation=False,
            )

        response = (
            "Your delivery reattempt has been successfully scheduled for "
            f"{attempt_date.isoformat()}, {slot}."
        )

        await self._save_agent_response(
            conversation,
            context,
            response,
            decision="executed",
            action=action,
        )

        return AgentMessageResponse(
            conversation_id=conversation.id,
            intent="reattempt",
            confidence=1.0,
            decision="executed",
            response_message=response,
            missing_fields=[],
            requires_customer_confirmation=False,
        )

    async def process(
        self,
        shipment,
        conversation,
        message: str,
        tms_api_key: str | None = None,
    ) -> AgentMessageResponse:

        await self.conversation_service.add_message(
            conversation_id=conversation.id,
            sender="customer",
            content=message,
        )

        context = dict(conversation.context or {})

        # Never expose stored evaluation credentials to the AI.
        agent_context = {
            key: value
            for key, value in context.items()
            if key != "encrypted_tms_api_key"
        }

        if agent_context.get("pending_confirmation"):
            return await self._process_pending_confirmation(
                shipment=shipment,
                conversation=conversation,
                message=message,
                context=context,
                tms_api_key=tms_api_key,
            )

        result = await run_in_threadpool(
            process_message,
            message,
            agent_context,
        )

        intent_result = result.intent_result
        decision = result.decision

        collected_fields = dict(
            agent_context.get("collected_fields", {})
        )

        extracted_fields = intent_result.model_dump(
            mode="json",
            exclude_none=True,
        )

        for field in (
            "requested_date",
            "requested_slot",
            "new_address",
            "new_landmark",
            "new_city",
            "new_pincode",
        ):
            if field in extracted_fields:
                collected_fields[field] = extracted_fields[field]

        response_message = decision.response_message

        if decision.decision.value == "ask_confirmation":
            new_context = {
                **agent_context,
                "pending_intent": intent_result.intent.value,
                "collected_fields": collected_fields,
                "pending_confirmation": {
                    "intent": intent_result.intent.value,
                    "collected_fields": collected_fields.copy(),
                },
                "last_decision": "ask_confirmation",
            }

        elif decision.decision.value == "ask_details":
            new_context = {
                **agent_context,
                "pending_intent": intent_result.intent.value,
                "collected_fields": collected_fields,
                "last_decision": "ask_details",
            }

        else:
            new_context = {
                key: value
                for key, value in agent_context.items()
                if key not in {
                    "pending_confirmation",
                    "pending_intent",
                    "collected_fields",
                }
            }

            new_context["last_decision"] = decision.decision.value

        # Preserve the encrypted evaluator credential across turns.
        if "encrypted_tms_api_key" in context:
            new_context["encrypted_tms_api_key"] = (
                context["encrypted_tms_api_key"]
            )

        await self.conversation_service.update_context(
            conversation,
            new_context,
        )

        await self.conversation_service.add_message(
            conversation_id=conversation.id,
            sender="agent",
            content=response_message,
        )

        await self.db.commit()

        return AgentMessageResponse(
            conversation_id=conversation.id,
            intent=intent_result.intent.value,
            confidence=intent_result.confidence,
            decision=decision.decision.value,
            response_message=response_message,
            missing_fields=decision.missing_fields,
            requires_customer_confirmation=(
                decision.requires_customer_confirmation
            ),
        )
