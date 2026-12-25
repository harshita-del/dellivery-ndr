from typing import Any

from app.integrations.tms.client import TMSClient


class TMSNDRService:
    def __init__(self, client: TMSClient):
        self.client = client

    async def get_ndrs(
        self,
        status: str = "open",
        per_page: int = 50,
        awb: str | None = None,
    ) -> list[dict[str, Any]]:

        if status not in {"open", "closed"}:
            raise ValueError("Status must be 'open' or 'closed'.")

        if not 1 <= per_page <= 50:
            raise ValueError("per_page must be between 1 and 50.")

        all_ndrs = []
        page = 1
        visited_pages = set()

        while page is not None:
            if page in visited_pages:
                raise RuntimeError(
                    f"TMS returned a repeated page number: {page}"
                )

            visited_pages.add(page)

            params = {
                "status": status,
                "page": page,
                "per_page": per_page,
            }

            if awb:
                params["awb"] = awb

            print(f"Fetching TMS NDR page {page}...", flush=True)

            response = await self.client.request(
                "GET",
                "/v1/ndr",
                params=params,
            )

            print(f"TMS NDR page {page} response received.", flush=True)

            if not isinstance(response, dict):
                raise ValueError("Unexpected TMS NDR response format.")

            records = response.get("data", [])

            if not isinstance(records, list):
                raise ValueError("TMS NDR data must be a list.")

            all_ndrs.extend(records)

            page = response.get("next_page")

            print(
                f"Fetched {len(records)} records. Next page: {page}",
                flush=True,
            )

        return all_ndrs