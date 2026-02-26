"""Party (customer, supplier, internal) data models."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from uuid import uuid4

from pydantic import BaseModel, Field


class PartyRole(StrEnum):
    """Role a party plays in a contract."""

    BUYER = "buyer"
    SELLER = "seller"
    SUPPLIER = "supplier"
    SERVICE_PROVIDER = "service_provider"
    CUSTOMER = "customer"
    INTERNAL = "internal"


class PartyCreate(BaseModel):
    """Request model for creating a party."""

    name: str = Field(..., min_length=1, max_length=300, description="Legal name of the party.")
    role: PartyRole = Field(..., description="Role of the party.")
    contact_email: str | None = Field(default=None, description="Primary contact email.")
    contact_phone: str | None = Field(default=None, description="Primary contact phone.")
    address: str | None = Field(default=None, max_length=1000, description="Mailing address.")
    tax_id: str | None = Field(default=None, description="Tax identification number.")
    external_id: str | None = Field(default=None, description="ID in external ERP system.")


class Party(BaseModel):
    """Full party entity."""

    id: str = Field(default_factory=lambda: f"PTY-{uuid4().hex[:12].upper()}")
    name: str
    role: PartyRole
    contact_email: str | None = None
    contact_phone: str | None = None
    address: str | None = None
    tax_id: str | None = None
    external_id: str | None = None
    active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
