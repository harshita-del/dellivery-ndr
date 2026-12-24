
from typing import Any
from datetime import date, datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Brand, Shipment, RecoveryAction
from app.integrations.tms.client import TMSClient
from app.integrations.tms.recovery import TMSRecoveryService
from app.services.recovery.exceptions import (
    RecoveryConflictError,
    ShipmentNotFoundError,
)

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
            raise ShipmentNotFoundError("Shipment not found.")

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

    async def get_action(
        self,
        action_id: str,
    ) -> RecoveryAction | None:

        query = select(RecoveryAction).where(
            RecoveryAction.id == action_id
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

        try:
            await self.db.commit()
            await self.db.refresh(action)

        except IntegrityError as exc:
            await self.db.rollback()
            raise RecoveryConflictError(
                "This idempotency key has already been used."
            ) from exc

        return action

    async def _execute_action(
        self,
        action: RecoveryAction,
        operation,
    ) -> RecoveryAction:

        action_id = action.id

        # Step 1: Execute the external TMS operation.
        try:
            response = await operation()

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

        # Step 2: Reload the action after TMS succeeds.
        action = await self.db.get(
            RecoveryAction,
            action_id,
        )

        if action is None:
            raise RuntimeError(
                "TMS operation succeeded, but recovery action "
                "record could not be found."
            )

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

        try:
            await self.db.commit()
            await self.db.refresh(action)

        except Exception as exc:
            await self.db.rollback()
            raise RuntimeError(
                "TMS operation succeeded, but saving its result "
                "to the database failed. Reconcile before retrying."
            ) from exc

        return action

    async def schedule_reattempt(
        self,
        brand_slug: str,
        awb: str,
        attempt_date: date,
        slot: str,
        note: str,
        idempotency_key: str,
    ) -> RecoveryAction:

        shipment = await self._get_shipment(brand_slug, awb)

        existing = await self._get_existing_action(idempotency_key)

        if existing:
            if (
                existing.shipment_id != shipment.id
                or existing.action_type != "reattempt"
            ):
                raise RecoveryConflictError(
                    "Idempotency key already belongs to another action."
                )

            raise RecoveryConflictError(
                f"This recovery request already exists with status: "
                f"{existing.status}."
            )

        payload = {
            "date": attempt_date.isoformat(),
            "slot": slot,
            "note": note,
        }

        action = await self._create_action(
            shipment=shipment,
            action_type="reattempt",
            idempotency_key=idempotency_key,
            action_payload=payload,
            reason=note,
        )

        return await self._execute_action(
            action,
            lambda: self.tms_recovery.schedule_reattempt(
                awb=awb,
                attempt_date=attempt_date,
                slot=slot,
                note=note,
                idempotency_key=idempotency_key,
            ),
        )

    async def correct_address(
        self,
        brand_slug: str,
        awb: str,
        line1: str,
        landmark: str,
        city: str,
        pincode: str,
        idempotency_key: str,
    ) -> RecoveryAction:

        shipment = await self._get_shipment(brand_slug, awb)

        existing = await self._get_existing_action(idempotency_key)

        if existing:
            if (
                existing.shipment_id != shipment.id
                or existing.action_type != "address"
            ):
                raise RecoveryConflictError(
                    "Idempotency key already belongs to another action."
                )

            raise RecoveryConflictError(
                f"This recovery request already exists with status: "
                f"{existing.status}."
            )

        payload = {
            "line1": line1,
            "landmark": landmark,
            "city": city,
            "pincode": pincode,
        }

        action = await self._create_action(
            shipment=shipment,
            action_type="address",
            idempotency_key=idempotency_key,
            action_payload=payload,
        )

        return await self._execute_action(
            action,
            lambda: self.tms_recovery.correct_address(
                awb=awb,
                line1=line1,
                landmark=landmark,
                city=city,
                pincode=pincode,
                idempotency_key=idempotency_key,
            ),
        )

    async def convert_to_prepaid(
        self,
        brand_slug: str,
        awb: str,
        idempotency_key: str,
    ) -> RecoveryAction:

        shipment = await self._get_shipment(brand_slug, awb)

        existing = await self._get_existing_action(idempotency_key)

        if existing:
            if (
                existing.shipment_id != shipment.id
                or existing.action_type != "prepaid"
            ):
                raise RecoveryConflictError(
                    "Idempotency key already belongs to another action."
                )

            raise RecoveryConflictError(
                f"This recovery request already exists with status: "
                f"{existing.status}."
            )

        action = await self._create_action(
            shipment=shipment,
            action_type="prepaid",
            idempotency_key=idempotency_key,
            action_payload={"mode": "prepaid"},
        )

        return await self._execute_action(
            action,
            lambda: self.tms_recovery.convert_to_prepaid(
                awb=awb,
                idempotency_key=idempotency_key,
            ),
        )

    async def mark_rto(
        self,
        brand_slug: str,
        awb: str,
        reason: str,
        idempotency_key: str,
    ) -> RecoveryAction:

        shipment = await self._get_shipment(brand_slug, awb)

        existing = await self._get_existing_action(idempotency_key)

        if existing:
            if (
                existing.shipment_id != shipment.id
                or existing.action_type != "rto"
            ):
                raise RecoveryConflictError(
                    "Idempotency key already belongs to another action."
                )

            raise RecoveryConflictError(
                f"This recovery request already exists with status: "
                f"{existing.status}."
            )

        action = await self._create_action(
            shipment=shipment,
            action_type="rto",
            idempotency_key=idempotency_key,
            action_payload={"reason": reason},
            reason=reason,
        )

        return await self._execute_action(
            action,
            lambda: self.tms_recovery.mark_rto(
                awb=awb,
                reason=reason,
                idempotency_key=idempotency_key,
            ),
        )

    async def opt_out(
        self,
        brand_slug: str,
        awb: str,
        idempotency_key: str,
    ) -> RecoveryAction:

        shipment = await self._get_shipment(brand_slug, awb)

        existing = await self._get_existing_action(idempotency_key)

        if existing:
            if (
                existing.shipment_id != shipment.id
                or existing.action_type != "opt_out"
            ):
                raise RecoveryConflictError(
                    "Idempotency key already belongs to another action."
                )

            raise RecoveryConflictError(
                f"This recovery request already exists with status: "
                f"{existing.status}."
            )

        action = await self._create_action(
            shipment=shipment,
            action_type="opt_out",
            idempotency_key=idempotency_key,
            action_payload={},
        )

        return await self._execute_action(
            action,
            lambda: self.tms_recovery.opt_out(
                awb=awb,
                idempotency_key=idempotency_key,
            ),
        )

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