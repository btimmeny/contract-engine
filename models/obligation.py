"""Obligation and milestone tracking data models."""

from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum
from uuid import uuid4

from pydantic import BaseModel, Field


class ObligationStatus(StrEnum):
    """Status of a contractual obligation."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    OVERDUE = "overdue"
    WAIVED = "waived"
    CANCELLED = "cancelled"


class MilestoneCreate(BaseModel):
    """Request model for creating a milestone."""

    contract_id: str = Field(..., description="Contract this milestone belongs to.")
    title: str = Field(..., min_length=1, max_length=300)
    description: str = Field(default="", max_length=2000)
    due_date: date = Field(..., description="Milestone due date.")
    payment_amount: float | None = Field(default=None, ge=0, description="Payment tied to this milestone.")
    deliverables: list[str] = Field(default_factory=list, description="List of deliverable descriptions.")
    responsible_party_id: str | None = Field(default=None, description="Party responsible for this milestone.")


class Milestone(BaseModel):
    """A milestone within a contract."""

    id: str = Field(default_factory=lambda: f"MIL-{uuid4().hex[:12].upper()}")
    contract_id: str
    title: str
    description: str = ""
    due_date: date
    status: ObligationStatus = ObligationStatus.PENDING
    payment_amount: float | None = None
    deliverables: list[str] = Field(default_factory=list)
    responsible_party_id: str | None = None
    completed_date: date | None = None
    completion_notes: str = ""
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class ObligationCreate(BaseModel):
    """Request model for creating an obligation."""

    contract_id: str = Field(..., description="Contract this obligation belongs to.")
    title: str = Field(..., min_length=1, max_length=300)
    description: str = Field(default="", max_length=2000)
    obligation_type: str = Field(default="general", description="Type: delivery, payment, performance, reporting, etc.")
    due_date: date | None = None
    recurring: bool = Field(default=False, description="Whether this obligation recurs.")
    recurrence_interval_days: int | None = Field(default=None, ge=1, description="Days between recurrences.")
    responsible_party_id: str | None = None
    sla_metric: str | None = Field(default=None, description="SLA metric to track (e.g., 'uptime_percent').")
    sla_target: float | None = Field(default=None, description="SLA target value (e.g., 99.9).")


class Obligation(BaseModel):
    """A contractual obligation (delivery, performance, reporting, etc.)."""

    id: str = Field(default_factory=lambda: f"OBL-{uuid4().hex[:12].upper()}")
    contract_id: str
    title: str
    description: str = ""
    obligation_type: str = "general"
    status: ObligationStatus = ObligationStatus.PENDING
    due_date: date | None = None
    recurring: bool = False
    recurrence_interval_days: int | None = None
    responsible_party_id: str | None = None
    sla_metric: str | None = None
    sla_target: float | None = None
    completed_date: date | None = None
    completion_notes: str = ""
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
