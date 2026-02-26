"""Approval workflow data models."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from uuid import uuid4

from pydantic import BaseModel, Field


class ApprovalStatus(StrEnum):
    """Status of an approval chain."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class ApprovalDecision(StrEnum):
    """Decision on an individual approval step."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    DELEGATED = "delegated"


class ApprovalStepCreate(BaseModel):
    """Request model for creating an approval step."""

    approver_id: str = Field(..., description="User or role ID of the approver.")
    approver_name: str = Field(default="", description="Display name of the approver.")
    order: int = Field(..., ge=1, description="Sequence order (1 = first).")
    required: bool = Field(default=True, description="Whether this approval is required.")
    threshold_min: float | None = Field(default=None, ge=0, description="Min contract value to trigger this step.")
    threshold_max: float | None = Field(default=None, ge=0, description="Max contract value for this step.")


class ApprovalStep(BaseModel):
    """An individual approval step in a chain."""

    id: str = Field(default_factory=lambda: f"AST-{uuid4().hex[:12].upper()}")
    approver_id: str
    approver_name: str = ""
    order: int
    required: bool = True
    threshold_min: float | None = None
    threshold_max: float | None = None
    decision: ApprovalDecision = ApprovalDecision.PENDING
    decided_at: datetime | None = None
    comments: str = ""
    delegated_to: str | None = None


class ApprovalChainCreate(BaseModel):
    """Request model for creating an approval chain."""

    contract_id: str = Field(..., description="Contract this approval chain is for.")
    name: str = Field(default="Default Approval", max_length=300)
    steps: list[ApprovalStepCreate] = Field(..., min_length=1, description="Ordered approval steps.")


class ApprovalChain(BaseModel):
    """A complete approval workflow for a contract."""

    id: str = Field(default_factory=lambda: f"ACH-{uuid4().hex[:12].upper()}")
    contract_id: str
    name: str = "Default Approval"
    status: ApprovalStatus = ApprovalStatus.PENDING
    steps: list[ApprovalStep] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    @property
    def current_step(self) -> ApprovalStep | None:
        """Return the next pending step in the chain."""
        for step in sorted(self.steps, key=lambda s: s.order):
            if step.decision == ApprovalDecision.PENDING:
                return step
        return None

    @property
    def is_fully_approved(self) -> bool:
        """Check if all required steps are approved."""
        return all(
            step.decision == ApprovalDecision.APPROVED
            for step in self.steps
            if step.required
        )
