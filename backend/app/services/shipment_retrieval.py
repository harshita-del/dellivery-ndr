from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Brand, Shipment


class ShipmentRetrievalService:
    def __init__(self, db: AsyncSession):
        self.db = db