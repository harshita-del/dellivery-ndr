from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.services.shipment_retrieval import ShipmentRetrievalService


@pytest.mark.asyncio
async def test_get_shipment_found():
    shipment = MagicMock()
    shipment.awb = "DLV0E65100001"

    db = AsyncMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = shipment
    db.execute.return_value = result

    service = ShipmentRetrievalService(db)

    response = await service.get_shipment(
        brand_slug="plum",
        awb="DLV0E65100001",
    )

    assert response is shipment
    db.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_get_shipment_not_found():
    db = AsyncMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = None
    db.execute.return_value = result

    service = ShipmentRetrievalService(db)

    response = await service.get_shipment(
        brand_slug="plum",
        awb="INVALID123",
    )

    assert response is None
    db.execute.assert_awaited_once()