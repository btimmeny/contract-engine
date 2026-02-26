"""Contract data models — core entity for the contract engine."""

from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class ContractStatus(StrEnum):
    """Contract lifecycle states."""

    DRAFT = "draft"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    ACTIVE = "active"
    AMENDED = "amended"
    EXPIRED = "expired"
    TERMINATED = "terminated"
    SUSPENDED = "suspended"


class ContractType(StrEnum):
    """Supported contract types."""

    SALES = "sales"
    PURCHASE = "purchase"
    SERVICE = "service"
    MASTER_AGREEMENT = "master_agreement"
    FRAMEWORK = "framework"
    NDA = "nda"
    SLA = "sla"


class ContractCreate(BaseModel):
    """Request model for creating a new contract."""

    title: str = Field(..., min_length=1, max_length=500, description="Contract title.")
    contract_type: ContractType = Field(..., description="Type of contract.")
    description: str = Field(default="", max_length=5000, description="Detailed description.")
    party_ids: list[str] = Field(default_factory=list, description="IDs of parties involved.")
    parent_contract_id: str | None = Field(
        default=None, description="Parent contract ID for sub-contracts (e.g., SOW under MSA).",
    )
    effective_date: date | None = Field(default=None, description="Contract effective date.")
    expiration_date: date | None = Field(default=None, description="Contract expiration date.")
    currency: str = Field(default="USD", max_length=3, description="Contract currency (ISO 4217).")
    total_value: float | None = Field(default=None, ge=0, description="Total contract value.")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional key-value metadata.")


class ContractUpdate(BaseModel):
    """Request model for updating an existing contract."""

    title: str | None = Field(default=None, min_length=1, max_length=500)
    description: str | None = Field(default=None, max_length=5000)
    party_ids: list[str] | None = None
    effective_date: date | None = None
    expiration_date: date | None = None
    currency: str | None = Field(default=None, max_length=3)
    total_value: float | None = Field(default=None, ge=0)
    metadata: dict[str, Any] | None = None


class Contract(BaseModel):
    """Full contract entity."""

    id: str = Field(default_factory=lambda: f"CTR-{uuid4().hex[:12].upper()}")
    title: str
    contract_type: ContractType
    status: ContractStatus = ContractStatus.DRAFT
    description: str = ""
    party_ids: list[str] = Field(default_factory=list)
    parent_contract_id: str | None = None
    version: int = 1
    effective_date: date | None = None
    expiration_date: date | None = None
    currency: str = "USD"
    total_value: float | None = None
    clause_ids: list[str] = Field(default_factory=list)
    obligation_ids: list[str] = Field(default_factory=list)
    price_schedule_ids: list[str] = Field(default_factory=list)
    approval_chain_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    created_by: str = "system"


class ContractSummary(BaseModel):
    """Lightweight contract view for listings."""

    id: str
    title: str
    contract_type: ContractType
    status: ContractStatus
    party_ids: list[str]
    effective_date: date | None
    expiration_date: date | None
    total_value: float | None
    version: int
    created_at: datetime


class AmendmentCreate(BaseModel):
    """Request model for creating a contract amendment."""

    reason: str = Field(..., min_length=1, max_length=2000, description="Reason for amendment.")
    changes: dict[str, Any] = Field(..., description="Field-level changes to apply.")
    amended_by: str = Field(default="system", description="User who initiated the amendment.")


class Amendment(BaseModel):
    """Record of a contract amendment."""

    id: str = Field(default_factory=lambda: f"AMD-{uuid4().hex[:12].upper()}")
    contract_id: str
    version_before: int
    version_after: int
    reason: str
    changes: dict[str, Any]
    amended_by: str = "system"
    created_at: datetime = Field(default_factory=datetime.utcnow)
