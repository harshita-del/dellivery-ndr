
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.ndr import (
    NDRIngestRequest,
    NDRBulkIngestRequest,
)
from app.services.ndr_ingestion import NDRIngestionService
from app.integrations.tms.client import TMSClient


router = APIRouter(prefix="/ndr", tags=["NDR"])


@router.post("/ingest")
async def ingest_ndr(
    payload: NDRIngestRequest,
    db: AsyncSession = Depends(get_db),
):
    service = NDRIngestionService(db)

    try:
        return await service.ingest(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/ingest/bulk")
async def ingest_ndr_bulk(
    payload: NDRBulkIngestRequest,
    db: AsyncSession = Depends(get_db),
):
    service = NDRIngestionService(db)

    return await service.ingest_many(
        [event.model_dump() for event in payload.events]
    )


@router.post("/sync")
async def sync_ndrs_from_tms(
    status: str = Query(default="open"),
    per_page: int = Query(default=50, ge=1, le=100),
    awb: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    service = NDRIngestionService(db)

    try:
        async with TMSClient() as client:
            return await service.sync_from_tms(
                client=client,
                status=status,
                per_page=per_page,
                awb=awb,
            )
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"TMS synchronization failed: {str(exc)}",
        )
