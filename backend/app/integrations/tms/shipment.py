from typing import Any

from app.integrations.tms.client import TMSClient


class TMSShipmentService:
    def __init__(self, client: TMSClient):
        self.client = client

    async def get_shipment(self, awb: str) -> dict[str, Any]:
        if not awb or not awb.strip():
            raise ValueError("AWB cannot be empty.")

        response = await self.client.request(
            "GET",
            f"/v1/shipments/{awb.strip()}",
        )

        if not isinstance(response, dict):
            raise ValueError("Unexpected shipment response format.")

        return response