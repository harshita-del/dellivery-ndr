
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Brand, Shipment


class ShipmentRetrievalService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_shipment(
        self,
        brand_slug: str,
        awb: str,
    ) -> Shipment | None:
        query = (
            select(Shipment)
            .join(Brand)
            .where(
                Brand.slug == brand_slug,
                Shipment.awb == awb,
            )
            .options(
                selectinload(Shipment.ndr_events),
                selectinload(Shipment.brand),
            )
        )

        result = await self.db.execute(query)
        return result.scalar_one_or_none()
