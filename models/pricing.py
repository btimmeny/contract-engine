"""Pricing, payment terms, and discount data models."""

from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum
from uuid import uuid4

from pydantic import BaseModel, Field


class PaymentTermType(StrEnum):
    """Standard payment term types."""

    NET_30 = "net_30"
    NET_60 = "net_60"
    NET_90 = "net_90"
    DUE_ON_RECEIPT = "due_on_receipt"
    MILESTONE = "milestone"
    INSTALLMENT = "installment"
    PREPAID = "prepaid"
    CUSTOM = "custom"


class DiscountType(StrEnum):
    """Types of discounts."""

    PERCENTAGE = "percentage"
    FIXED_AMOUNT = "fixed_amount"
    EARLY_PAYMENT = "early_payment"
    VOLUME = "volume"
    LOYALTY = "loyalty"
    PROMOTIONAL = "promotional"


class PriceTier(BaseModel):
    """A single tier in a volume-based pricing schedule."""

    min_quantity: int = Field(..., ge=0, description="Minimum quantity for this tier.")
    max_quantity: int | None = Field(default=None, description="Maximum quantity (None = unlimited).")
    unit_price: float = Field(..., ge=0, description="Price per unit at this tier.")


class Discount(BaseModel):
    """A discount applied to a price schedule."""

    discount_type: DiscountType
    value: float = Field(..., ge=0, description="Discount value (percentage or amount).")
    description: str = ""
    conditions: str = Field(default="", description="Conditions for the discount to apply.")
    valid_from: date | None = None
    valid_until: date | None = None


class PriceScheduleCreate(BaseModel):
    """Request model for creating a price schedule."""

    contract_id: str = Field(..., description="Contract this schedule belongs to.")
    item_id: str = Field(..., description="Product or service identifier.")
    item_description: str = Field(default="", max_length=500)
    base_unit_price: float = Field(..., ge=0, description="Base price per unit.")
    currency: str = Field(default="USD", max_length=3)
    unit_of_measure: str = Field(default="each", description="Unit of measure (each, hour, kg, etc.).")
    tiers: list[PriceTier] = Field(default_factory=list, description="Volume pricing tiers.")
    discounts: list[Discount] = Field(default_factory=list, description="Applicable discounts.")
    effective_from: date | None = None
    effective_until: date | None = None


class PriceSchedule(BaseModel):
    """Full price schedule entity."""

    id: str = Field(default_factory=lambda: f"PRC-{uuid4().hex[:12].upper()}")
    contract_id: str
    item_id: str
    item_description: str = ""
    base_unit_price: float
    currency: str = "USD"
    unit_of_measure: str = "each"
    tiers: list[PriceTier] = Field(default_factory=list)
    discounts: list[Discount] = Field(default_factory=list)
    effective_from: date | None = None
    effective_until: date | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class PaymentTerms(BaseModel):
    """Payment terms for a contract."""

    id: str = Field(default_factory=lambda: f"PMT-{uuid4().hex[:12].upper()}")
    contract_id: str
    term_type: PaymentTermType
    days_due: int | None = Field(default=None, ge=0, description="Days until payment is due.")
    description: str = ""
    early_payment_discount: Discount | None = None
    late_penalty_rate: float | None = Field(default=None, ge=0, description="Late payment penalty rate (%).")
    created_at: datetime = Field(default_factory=datetime.utcnow)
