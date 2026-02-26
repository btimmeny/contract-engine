"""Audit trail data models."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class AuditAction(StrEnum):
    """Types of auditable actions."""

    CREATED = "created"
    UPDATED = "updated"
    STATUS_CHANGED = "status_changed"
    APPROVED = "approved"
    REJECTED = "rejected"
    AMENDED = "amended"
    TERMINATED = "terminated"
    EXPIRED = "expired"
    CLAUSE_ADDED = "clause_added"
    CLAUSE_REMOVED = "clause_removed"
    OBLIGATION_COMPLETED = "obligation_completed"
    MILESTONE_COMPLETED = "milestone_completed"
    PRICE_UPDATED = "price_updated"
    VIEWED = "viewed"


class AuditEntry(BaseModel):
    """Immutable audit log entry."""

    id: str = Field(default_factory=lambda: f"AUD-{uuid4().hex[:12].upper()}")
    entity_type: str = Field(..., description="Type of entity (contract, clause, party, etc.).")
    entity_id: str = Field(..., description="ID of the entity.")
    action: AuditAction
    actor: str = Field(default="system", description="User or system that performed the action.")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    details: dict[str, Any] = Field(default_factory=dict, description="Action-specific details.")
    previous_values: dict[str, Any] = Field(default_factory=dict, description="Values before the change.")
    new_values: dict[str, Any] = Field(default_factory=dict, description="Values after the change.")
