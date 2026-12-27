from unittest.mock import AsyncMock, MagicMock

import pytest

from app.integrations.tms.recovery import TMSRecoveryService
from app.integrations.tms.pincode import TMSPincodeService

def make_service():
    client = MagicMock()
    client.request = AsyncMock(
        return_value={"id": "TMS-ADDR-123"}
    )

    service = TMSRecoveryService(client)

    service.shipment_service.get_shipment = AsyncMock(
        return_value={
            "status": "NDR",
            "payment_mode": "COD",
            "opted_out": False,
            "next_attempt": None,
        }
    )

    service.pincode_service.check_serviceability = AsyncMock(
        return_value={
            "valid": True,
            "serviceable": True,
        }
    )

    return client, service


@pytest.mark.asyncio
async def test_correct_address_success():
    client, service = make_service()

    result = await service.correct_address(
        awb="TEST123",
        line1="House 24, Sector 15",
        landmark="Near City Mall",
        city="Noida",
        pincode="201301",
        idempotency_key="address-test-123",
    )

    assert result == {"id": "TMS-ADDR-123"}

    service.shipment_service.get_shipment.assert_awaited_once_with(
        "TEST123"
    )

    service.pincode_service.check_serviceability.assert_awaited_once_with(
        "201301"
    )

    client.request.assert_awaited_once_with(
        "POST",
        "/v1/shipments/TEST123/address",
        json={
            "line1": "House 24, Sector 15",
            "landmark": "Near City Mall",
            "city": "Noida",
            "pincode": "201301",
        },
        idempotency_key="address-test-123",
    )


@pytest.mark.asyncio
async def test_invalid_pincode_format_rejected():
    client, service = make_service()

    with pytest.raises(
        ValueError,
        match="exactly 6 digits",
    ):
        await service.correct_address(
            awb="TEST123",
            line1="House 24",
            landmark="Near City Mall",
            city="Noida",
            pincode="20130",
            idempotency_key="address-test-124",
        )

    client.request.assert_not_awaited()


@pytest.mark.asyncio
async def test_unserviceable_pincode_rejected():
    client, service = make_service()

    service.pincode_service.check_serviceability = AsyncMock(
        return_value={
            "valid": True,
            "serviceable": False,
        }
    )

    with pytest.raises(
        ValueError,
        match="Delivery is not available",
    ):
        await service.correct_address(
            awb="TEST123",
            line1="House 24",
            landmark="Near City Mall",
            city="Noida",
            pincode="201301",
            idempotency_key="address-test-125",
        )

    client.request.assert_not_awaited()


@pytest.mark.asyncio
async def test_invalid_pincode_format_rejected():
    client, service = make_service()

    # Restore the actual pincode validator instead of using its mock.
    service.pincode_service = TMSPincodeService(client)

    with pytest.raises(
        ValueError,
        match="exactly 6 digits",
    ):
        await service.correct_address(
            awb="TEST123",
            line1="House 24",
            landmark="Near City Mall",
            city="Noida",
            pincode="20130",
            idempotency_key="address-test-124",
        )

    client.request.assert_not_awaited()

@pytest.mark.asyncio
async def test_ineligible_shipment_rejected():
    client, service = make_service()

    service.shipment_service.get_shipment = AsyncMock(
        return_value={
            "status": "DELIVERED",
            "payment_mode": "COD",
            "opted_out": False,
            "next_attempt": None,
        }
    )

    with pytest.raises(
        ValueError,
        match="no longer eligible",
    ):
        await service.correct_address(
            awb="TEST123",
            line1="House 24",
            landmark="Near City Mall",
            city="Noida",
            pincode="201301",
            idempotency_key="address-test-127",
        )

    service.pincode_service.check_serviceability.assert_not_awaited()
    client.request.assert_not_awaited()


@pytest.mark.asyncio
async def test_opted_out_customer_cannot_update_address():
    client, service = make_service()

    service.shipment_service.get_shipment = AsyncMock(
        return_value={
            "status": "NDR",
            "payment_mode": "COD",
            "opted_out": True,
            "next_attempt": None,
        }
    )

    with pytest.raises(
        ValueError,
        match="Customer has opted out",
    ):
        await service.correct_address(
            awb="TEST123",
            line1="House 24",
            landmark="Near City Mall",
            city="Noida",
            pincode="201301",
            idempotency_key="address-test-128",
        )

    service.pincode_service.check_serviceability.assert_not_awaited()
    client.request.assert_not_awaited()