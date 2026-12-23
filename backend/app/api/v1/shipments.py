from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.services.shipment_retrieval import ShipmentRetrievalService
from app.schemas.shipment import ShipmentResponse


router = APIRouter(prefix="/shipments", tags=["Shipments"])


@router.get("/{brand_slug}/{awb}", response_model=ShipmentResponse)
async def get_shipment(
    brand_slug: str,
    awb: str,
    db: AsyncSession = Depends(get_db),
):
    service = ShipmentRetrievalService(db)

    shipment = await service.get_shipment(
        brand_slug=brand_slug,
        awb=awb,
    )

    if shipment is None:
        raise HTTPException(
            status_code=404,
            detail="Shipment not found.",
        )

    return shipment