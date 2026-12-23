from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Brand, Shipment, RecoveryAction
from app.integrations.tms.client import TMSClient
from app.integrations.tms.recovery import TMSRecoveryService


class RecoveryService:
    def __init__(
        self,
        db: AsyncSession,
        client: TMSClient,
    ):
        self.db = db
        self.tms_recovery = TMSRecoveryService(client)

    async def _get_shipment(
        self,
        brand_slug: str,
        awb: str,
    ) -> Shipment:

        query = (
            select(Shipment)
            .join(Brand)
            .where(
                Brand.slug == brand_slug,
                Shipment.awb == awb,
            )
        )

        result = await self.db.execute(query)
        shipment = result.scalar_one_or_none()

        if shipment is None:
            raise ValueError("Shipment not found.")

        return shipment

    async def _get_existing_action(
        self,
        idempotency_key: str,
    ) -> RecoveryAction | None:

        if not idempotency_key or not idempotency_key.strip():
            raise ValueError("An idempotency key is required.")

        query = select(RecoveryAction).where(
            RecoveryAction.idempotency_key == idempotency_key.strip()
        )

        return await self.db.scalar(query)

    async def _create_action(
        self,
        shipment: Shipment,
        action_type: str,
        idempotency_key: str,
        action_payload: dict[str, Any],
        reason: str | None = None,
    ) -> RecoveryAction:

        action = RecoveryAction(
            shipment_id=shipment.id,
            action_type=action_type,
            status="pending",
            reason=reason,
            action_payload=action_payload,
            idempotency_key=idempotency_key.strip(),
        )

        self.db.add(action)

        await self.db.commit()
        await self.db.refresh(action)

        return action

    async def _execute_action(
        self,
        action: RecoveryAction,
        operation,
    ) -> RecoveryAction:

        try:
            response = await operation()

            action.status = "success"
            action.executed_at = datetime.now(timezone.utc)

            if isinstance(response, dict):
                action.action_payload = {
                    **(action.action_payload or {}),
                    "tms_response": response,
                }

                action.external_reference = (
                    response.get("id")
                    or response.get("reference")
            )

            await self.db.commit()
            await self.db.refresh(action)

            return action

        except Exception as exc:
            await self.db.rollback()

            action = await self.db.get(RecoveryAction, action.id)

            if action is not None:
                action.status = "failed"
                action.reason = str(exc)
                action.executed_at = datetime.now(timezone.utc)

                await self.db.commit()

            raise

    async def _execute_action(
        self,
        action: RecoveryAction,
        operation,
    ) -> RecoveryAction:

        action_id = action.id

        try:
            response = await operation()

            action.status = "success"
            action.executed_at = datetime.now(timezone.utc)

            if isinstance(response, dict):
                action.action_payload = {
                    **(action.action_payload or {}),
                    "tms_response": response,
                }

                action.external_reference = (
                    response.get("id")
                    or response.get("reference")
                )

            await self.db.commit()
            await self.db.refresh(action)

            return action

        except Exception as exc:
            await self.db.rollback()

            action = await self.db.get(
                RecoveryAction,
                action_id,
            )

            if action is not None:
                action.status = "failed"
                action.reason = str(exc)
                action.executed_at = datetime.now(timezone.utc)

                await self.db.commit()

            raise