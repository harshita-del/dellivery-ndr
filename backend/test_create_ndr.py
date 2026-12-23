
import asyncio
import json

from app.integrations.tms.client import TMSClient


async def main():
    print("1. Connecting to TMS...")

    async with TMSClient() as client:
        print("2. Creating a fresh NDR event...")

        payload = {
            "reason_code": "CUSTOMER_NOT_REACHABLE",
            "language": "en",
            "customer_name": "Test Customer",
        }

        response = await client.request(
            "POST",
            "/v1/sandbox/ndr",
            json=payload,
        )

        print("\n3. TMS response:")
        print(json.dumps(response, indent=4, default=str))

        if not isinstance(response, dict):
            raise ValueError("Unexpected TMS response format.")

        awb = response.get("awb")
        ndr_id = response.get("ndr_id")

        # Some API responses may wrap the created record.
        if not awb and isinstance(response.get("data"), dict):
            awb = response["data"].get("awb")
            ndr_id = response["data"].get("ndr_id")

        print("\n4. Created NDR details:")
        print("AWB:", awb)
        print("NDR ID:", ndr_id)

        if not awb:
            print("\nCheck the response above for the AWB field.")
        else:
            print("\nSUCCESS: Fresh NDR created!")


if __name__ == "__main__":
    asyncio.run(main())
