from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.entities import Shipment, Brand, NDREvent
from app.models.recovery_action import RecoveryAction


router = APIRouter(prefix="/ops", tags=["Operations"])


@router.get("/dashboard")
async def get_ops_dashboard(
    db: AsyncSession = Depends(get_db),
):
    total_shipments = await db.scalar(
        select(func.count(Shipment.id))
    )

    total_ndrs = await db.scalar(
        select(func.count(NDREvent.id))
    )

    successful_recoveries = await db.scalar(
        select(func.count(RecoveryAction.id)).where(
            RecoveryAction.status == "success"
        )
    )

    pending_recoveries = await db.scalar(
        select(func.count(RecoveryAction.id)).where(
            RecoveryAction.status == "pending"
        )
    )

    failed_recoveries = await db.scalar(
        select(func.count(RecoveryAction.id)).where(
            RecoveryAction.status == "failed"
        )
    )

    recent_query = (
        select(
            Shipment.awb,
            Shipment.customer_name,
            Shipment.status,
            Brand.name.label("brand_name"),
            func.count(NDREvent.id).label("ndr_count"),
        )
        .join(Brand, Shipment.brand_id == Brand.id)
        .outerjoin(NDREvent, NDREvent.shipment_id == Shipment.id)
        .group_by(
            Shipment.id,
            Shipment.awb,
            Shipment.customer_name,
            Shipment.status,
            Brand.name,
        )
        .order_by(Shipment.updated_at.desc())
        .limit(10)
    )

    result = await db.execute(recent_query)
    recent_shipments = [
        {
            "awb": row.awb,
            "customer_name": row.customer_name,
            "status": row.status,
            "brand": row.brand_name,
            "ndr_count": row.ndr_count,
        }
        for row in result
    ]

    return {
        "metrics": {
            "total_shipments": total_shipments or 0,
            "total_ndrs": total_ndrs or 0,
            "successful_recoveries": successful_recoveries or 0,
            "pending_recoveries": pending_recoveries or 0,
            "failed_recoveries": failed_recoveries or 0,
        },
        "recent_shipments": recent_shipments,
    }