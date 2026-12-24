
from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.integrations.tms.client import TMSClient
from app.services.recovery.service import RecoveryService
from app.services.recovery.exceptions import (
    RecoveryConflictError,
    ShipmentNotFoundError,
)

class ReattemptRequest(BaseModel):
    attempt_date: date
    slot: str
    note: str = Field(min_length=1)
    idempotency_key: str = Field(min_length=1)


class AddressCorrectionRequest(BaseModel):
    line1: str = Field(min_length=1)
    landmark: str = Field(min_length=1)
    city: str = Field(min_length=1)
    pincode: str = Field(min_length=6, max_length=6)
    idempotency_key: str = Field(min_length=1)


class PrepaidRequest(BaseModel):
    idempotency_key: str = Field(min_length=1)


class RTORequest(BaseModel):
    reason: str = Field(min_length=1)
    idempotency_key: str = Field(min_length=1)


class OptOutRequest(BaseModel):
    idempotency_key: str = Field(min_length=1)


router = APIRouter(prefix="/recovery", tags=["Recovery"])


async def get_recovery_service(
    db: AsyncSession = Depends(get_db),
):
    async with TMSClient() as client:
        yield RecoveryService(db, client)

@router.post("/{brand_slug}/{awb}/reattempt")
async def schedule_reattempt(
    brand_slug: str,
    awb: str,
    request: ReattemptRequest,
    service: RecoveryService = Depends(get_recovery_service),
):
    try:
        action = await service.schedule_reattempt(
            brand_slug=brand_slug,
            awb=awb,
            attempt_date=request.attempt_date,
            slot=request.slot,
            note=request.note,
            idempotency_key=request.idempotency_key,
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

    except RecoveryConflictError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        )

    except ShipmentNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )  

@router.post("/{brand_slug}/{awb}/address")
async def correct_address(
    brand_slug: str,
    awb: str,
    request: AddressCorrectionRequest,
    service: RecoveryService = Depends(get_recovery_service),
):
    try:
        action = await service.correct_address(
            brand_slug=brand_slug,
            awb=awb,
            line1=request.line1,
            landmark=request.landmark,
            city=request.city,
            pincode=request.pincode,
            idempotency_key=request.idempotency_key,
        )
        return {
            "id": str(action.id),
            "action_type": action.action_type,
            "status": action.status,
            "action_payload": action.action_payload,
            "external_reference": action.external_reference,
            "executed_at": action.executed_at,
        }
    except RecoveryConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc))

    except ShipmentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@router.post("/{brand_slug}/{awb}/prepaid")
async def convert_to_prepaid(
    brand_slug: str,
    awb: str,
    request: PrepaidRequest,
    service: RecoveryService = Depends(get_recovery_service),
):
    try:
        action = await service.convert_to_prepaid(
            brand_slug=brand_slug,
            awb=awb,
            idempotency_key=request.idempotency_key,
        )
        return {
            "id": str(action.id),
            "action_type": action.action_type,
            "status": action.status,
            "action_payload": action.action_payload,
            "external_reference": action.external_reference,
            "executed_at": action.executed_at,
        }
    except RecoveryConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc))

    except ShipmentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/{brand_slug}/{awb}/rto")
async def mark_rto(
    brand_slug: str,
    awb: str,
    request: RTORequest,
    service: RecoveryService = Depends(get_recovery_service),
):
    try:
        action = await service.mark_rto(
            brand_slug=brand_slug,
            awb=awb,
            reason=request.reason,
            idempotency_key=request.idempotency_key,
        )
        return {
            "id": str(action.id),
            "action_type": action.action_type,
            "status": action.status,
            "reason": action.reason,
            "external_reference": action.external_reference,
            "executed_at": action.executed_at,
        }
    except RecoveryConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc))

    except ShipmentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@router.post("/{brand_slug}/{awb}/opt-out")
async def opt_out(
    brand_slug: str,
    awb: str,
    request: OptOutRequest,
    service: RecoveryService = Depends(get_recovery_service),
):
    try:
        action = await service.opt_out(
            brand_slug=brand_slug,
            awb=awb,
            idempotency_key=request.idempotency_key,
        )
        return {
            "id": str(action.id),
            "action_type": action.action_type,
            "status": action.status,
            "external_reference": action.external_reference,
            "executed_at": action.executed_at,
        }
    except RecoveryConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc))

    except ShipmentNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )
    
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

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