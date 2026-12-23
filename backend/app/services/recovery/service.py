from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Brand, Shipment, RecoveryAction
from app.integrations.tms.client import TMSClient
from app.integrations.tms.recovery import TMSRecoveryService


class RecoveryService:
    def __init__(
        self,
        db: AsyncSession,
        client: TMSClient,
    ):
        self.db = db
        self.tms_recovery = TMSRecoveryService(client)