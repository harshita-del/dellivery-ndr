
from typing import Any

from app.integrations.tms.client import TMSClient


class TMSPincodeService:
    def __init__(self, client: TMSClient):
        self.client = client

    async def check_serviceability(
        self,
        pincode: str,
    ) -> dict[str, Any]:

        pincode = pincode.strip()

        if not pincode.isdigit() or len(pincode) != 6:
            raise ValueError("Pincode must contain exactly 6 digits.")

        response = await self.client.request(
            "GET",
            f"/v1/pincodes/{pincode}",
        )

        if not isinstance(response, dict):
            raise ValueError(
                "Unexpected pincode serviceability response."
            )

        return response
