from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.integrations.tms.client import TMSClient
from app.services.recovery.service import RecoveryService

from datetime import date

from pydantic import BaseModel, Field


class ReattemptRequest(BaseModel):
    attempt_date: date
    slot: str
    note: str = Field(min_length=1)
    idempotency_key: str = Field(min_length=1)


class AddressCorrectionRequest(BaseModel):
    line1: str = Field(min_length=1)
    landmark: str = Field(min_length=1)
    city: str = Field(min_length=1)
    pincode: str = Field(min_length=6, max_length=6)
    idempotency_key: str = Field(min_length=1)


class PrepaidRequest(BaseModel):
    idempotency_key: str = Field(min_length=1)


class RTORequest(BaseModel):
    reason: str = Field(min_length=1)
    idempotency_key: str = Field(min_length=1)


class OptOutRequest(BaseModel):
    idempotency_key: str = Field(min_length=1)