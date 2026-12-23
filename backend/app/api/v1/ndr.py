
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.ndr import (
    NDRIngestRequest,
    NDRBulkIngestRequest,
)
from app.services.ndr_ingestion import NDRIngestionService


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
