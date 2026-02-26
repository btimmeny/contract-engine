"""Clause and template data models for contract composition."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from uuid import uuid4

from pydantic import BaseModel, Field


class ClauseType(StrEnum):
    """Category of clause."""

    PAYMENT = "payment"
    DELIVERY = "delivery"
    WARRANTY = "warranty"
    LIABILITY = "liability"
    TERMINATION = "termination"
    CONFIDENTIALITY = "confidentiality"
    INDEMNIFICATION = "indemnification"
    FORCE_MAJEURE = "force_majeure"
    GOVERNING_LAW = "governing_law"
    DISPUTE_RESOLUTION = "dispute_resolution"
    INTELLECTUAL_PROPERTY = "intellectual_property"
    CUSTOM = "custom"


class ClauseCreate(BaseModel):
    """Request model for creating a clause in the library."""

    title: str = Field(..., min_length=1, max_length=300, description="Clause title.")
    clause_type: ClauseType = Field(..., description="Category of the clause.")
    body: str = Field(..., min_length=1, description="Clause text. Use {{variable}} for substitution placeholders.")
    mandatory: bool = Field(default=False, description="Whether this clause is mandatory for its contract type.")
    applicable_contract_types: list[str] = Field(
        default_factory=list,
        description="Contract types this clause applies to. Empty means all types.",
    )
    variables: list[str] = Field(
        default_factory=list,
        description="List of variable names used in the clause body (e.g., ['party_name', 'effective_date']).",
    )


class ClauseUpdate(BaseModel):
    """Request model for updating a clause."""

    title: str | None = Field(default=None, min_length=1, max_length=300)
    body: str | None = Field(default=None, min_length=1)
    mandatory: bool | None = None
    applicable_contract_types: list[str] | None = None
    variables: list[str] | None = None


class Clause(BaseModel):
    """Full clause entity in the clause library."""

    id: str = Field(default_factory=lambda: f"CLS-{uuid4().hex[:12].upper()}")
    title: str
    clause_type: ClauseType
    body: str
    mandatory: bool = False
    applicable_contract_types: list[str] = Field(default_factory=list)
    variables: list[str] = Field(default_factory=list)
    version: int = 1
    active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class TemplateCreate(BaseModel):
    """Request model for creating a contract template."""

    name: str = Field(..., min_length=1, max_length=300, description="Template name.")
    contract_type: str = Field(..., description="Contract type this template is for.")
    clause_ids: list[str] = Field(default_factory=list, description="Ordered list of clause IDs.")
    description: str = Field(default="", max_length=2000)


class ContractTemplate(BaseModel):
    """A reusable contract template composed of clauses."""

    id: str = Field(default_factory=lambda: f"TPL-{uuid4().hex[:12].upper()}")
    name: str
    contract_type: str
    clause_ids: list[str] = Field(default_factory=list)
    description: str = ""
    version: int = 1
    active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
