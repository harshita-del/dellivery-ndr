
import re
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Brand, Shipment, NDREvent
from app.integrations.tms.client import TMSClient
from app.integrations.tms.ndr import TMSNDRService


class NDRIngestionService:
    def __init__(self, db: AsyncSession):
        self.db = db

    @staticmethod
    def _create_slug(name: str) -> str:
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        if not slug:
            raise ValueError("Invalid brand name.")
        return slug

    @staticmethod
    def _parse_timestamp(value: str | None) -> datetime:
        if not value:
            return datetime.now(timezone.utc)

        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))

        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)

        return parsed

    @staticmethod
    def _format_address(address: dict) -> str | None:
        parts = [
            address.get("line1"),
            address.get("landmark"),
            address.get("city"),
            address.get("pincode"),
        ]

        formatted = ", ".join(
            str(part).strip() for part in parts if part
        )
        return formatted or None

    async def ingest(self, payload: dict[str, Any]) -> dict[str, Any]:
        event_id = payload.get("ndr_id")
        awb = payload.get("awb")
        brand_name = payload.get("brand")
        reason = payload.get("reason_code")

        if not all([event_id, awb, brand_name, reason]):
            raise ValueError(
                "NDR event must contain ndr_id, awb, brand and reason_code."
            )

        customer = payload.get("customer") or {}
        address = payload.get("address") or {}

        if not isinstance(customer, dict):
            raise ValueError("Invalid customer data.")

        if not isinstance(address, dict):
            raise ValueError("Invalid address data.")

        async with self.db.begin():
            # Fast duplicate check.
            existing_event = await self.db.scalar(
                select(NDREvent).where(
                    NDREvent.external_event_id == str(event_id)
                )
            )

            if existing_event:
                return {
                    "created": False,
                    "duplicate": True,
                    "event_id": str(existing_event.id),
                    "message": "NDR event already ingested.",
                }

            # Find or create brand safely under concurrent ingestion.
            brand_slug = self._create_slug(str(brand_name))

            brand_insert = (
                insert(Brand)
                .values(
                    name=str(brand_name),
                    slug=brand_slug,
                )
                .on_conflict_do_nothing(
                    index_elements=[Brand.slug]
                )
                .returning(Brand.id)
            )

            brand_id = await self.db.scalar(brand_insert)

            if brand_id is None:
                brand_id = await self.db.scalar(
                    select(Brand.id).where(Brand.slug == brand_slug)
                )

            brand = await self.db.get(Brand, brand_id)

            if brand is None:
                raise RuntimeError("Brand creation or retrieval failed.")

            # Find or create shipment.
            shipment = await self.db.scalar(
                select(Shipment).where(
                    Shipment.brand_id == brand.id,
                    Shipment.awb == str(awb),
                )
            )

            if not shipment:
                shipment = Shipment(
                    brand_id=brand.id,
                    awb=str(awb),
                    external_order_id=None,
                    customer_name=customer.get("name"),
                    customer_phone=customer.get("phone"),
                    delivery_address=self._format_address(address),
                    pincode=address.get("pincode"),
                    payment_mode=str(
                        payload.get("payment_mode") or "UNKNOWN"
                    ).upper(),
                    cod_amount=Decimal(
                        str(payload.get("cod_amount") or 0)
                    ),
                    status="NDR",
                )

                self.db.add(shipment)
                await self.db.flush()

            # Insert event with database-level duplicate protection.
            statement = (
                insert(NDREvent)
                .values(
                    shipment_id=shipment.id,
                    external_event_id=str(event_id),
                    failure_reason=str(reason),
                    attempt_number=int(payload.get("attempt_no") or 1),
                    occurred_at=self._parse_timestamp(
                        payload.get("attempted_at")
                    ),
                    raw_payload=payload,
                )
                .on_conflict_do_nothing(
                    constraint="uq_ndr_events_external_event_id"
                )
                .returning(NDREvent.id)
            )

            inserted_id = await self.db.scalar(statement)

            if inserted_id is None:
                existing_event = await self.db.scalar(
                    select(NDREvent).where(
                        NDREvent.external_event_id == str(event_id)
                    )
                )

                return {
                    "created": False,
                    "duplicate": True,
                    "event_id": (
                        str(existing_event.id) if existing_event else None
                    ),
                    "message": "NDR event already ingested.",
                }

            return {
                "created": True,
                "duplicate": False,
                "event_id": str(inserted_id),
                "shipment_id": str(shipment.id),
                "brand_id": str(brand.id),
                "message": "NDR event ingested successfully.",
            }

    async def ingest_many(
        self,
        payloads: list[dict[str, Any]],
    ) -> dict[str, int]:

        created = 0
        duplicates = 0
        failed = 0

        for payload in payloads:
            try:
                result = await self.ingest(payload)

                if result["created"]:
                    created += 1
                elif result["duplicate"]:
                    duplicates += 1

            except Exception as exc:
                failed += 1
                print(f"NDR ingestion failed: {exc}")

        return {
            "total": len(payloads),
            "created": created,
            "duplicates": duplicates,
            "failed": failed,
        }

    async def sync_from_tms(
        self,
        client: TMSClient,
        status: str = "open",
        per_page: int = 50,
        awb: str | None = None,
    ) -> dict[str, int]:

        print("Fetching NDR events from TMS...")

        tms_service = TMSNDRService(client)

        payloads = await tms_service.get_ndrs(
            status=status,
            per_page=per_page,
            awb=awb,
        )

        print(f"Fetched {len(payloads)} NDR events.")

        return await self.ingest_many(payloads)
