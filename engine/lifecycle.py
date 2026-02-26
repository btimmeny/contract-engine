"""Contract lifecycle state machine — validates and executes status transitions."""

from __future__ import annotations

from datetime import datetime

from models.audit import AuditAction, AuditEntry
from models.contract import Amendment, AmendmentCreate, Contract, ContractCreate, ContractStatus, ContractUpdate

# ── Valid State Transitions ───────────────────────────────────────────
# Maps each status to the set of statuses it can transition to.
VALID_TRANSITIONS: dict[ContractStatus, set[ContractStatus]] = {
    ContractStatus.DRAFT: {ContractStatus.UNDER_REVIEW, ContractStatus.TERMINATED},
    ContractStatus.UNDER_REVIEW: {ContractStatus.APPROVED, ContractStatus.DRAFT, ContractStatus.TERMINATED},
    ContractStatus.APPROVED: {ContractStatus.ACTIVE, ContractStatus.DRAFT, ContractStatus.TERMINATED},
    ContractStatus.ACTIVE: {
        ContractStatus.AMENDED, ContractStatus.SUSPENDED,
        ContractStatus.EXPIRED, ContractStatus.TERMINATED,
    },
    ContractStatus.AMENDED: {
        ContractStatus.ACTIVE, ContractStatus.SUSPENDED,
        ContractStatus.EXPIRED, ContractStatus.TERMINATED,
    },
    ContractStatus.SUSPENDED: {ContractStatus.ACTIVE, ContractStatus.TERMINATED},
    ContractStatus.EXPIRED: {ContractStatus.TERMINATED},
    ContractStatus.TERMINATED: set(),  # Terminal state
}


class LifecycleError(Exception):
    """Raised when a lifecycle transition is invalid."""


class LifecycleEngine:
    """Manages contract creation, updates, status transitions, and amendments."""

    def create_contract(self, request: ContractCreate, created_by: str = "system") -> tuple[Contract, AuditEntry]:
        """Create a new contract in DRAFT status."""
        contract = Contract(
            title=request.title,
            contract_type=request.contract_type,
            description=request.description,
            party_ids=request.party_ids,
            parent_contract_id=request.parent_contract_id,
            effective_date=request.effective_date,
            expiration_date=request.expiration_date,
            currency=request.currency,
            total_value=request.total_value,
            metadata=request.metadata,
            created_by=created_by,
        )

        audit = AuditEntry(
            entity_type="contract",
            entity_id=contract.id,
            action=AuditAction.CREATED,
            actor=created_by,
            new_values=contract.model_dump(mode="json"),
        )

        return contract, audit

    def update_contract(
        self, contract: Contract, updates: ContractUpdate, actor: str = "system"
    ) -> tuple[Contract, AuditEntry]:
        """Update mutable fields on a contract. Only allowed in DRAFT or UNDER_REVIEW status."""
        if contract.status not in (ContractStatus.DRAFT, ContractStatus.UNDER_REVIEW):
            raise LifecycleError(
                f"Cannot update contract in '{contract.status}' status. "
                "Only DRAFT and UNDER_REVIEW contracts can be edited."
            )

        previous_values: dict = {}
        new_values: dict = {}

        update_data = updates.model_dump(exclude_none=True)
        for field, value in update_data.items():
            old_value = getattr(contract, field, None)
            if old_value != value:
                previous_values[field] = old_value
                new_values[field] = value

        # Apply updates by creating a new contract with merged data
        contract_data = contract.model_dump()
        contract_data.update(update_data)
        contract_data["updated_at"] = datetime.utcnow()
        updated_contract = Contract(**contract_data)

        audit = AuditEntry(
            entity_type="contract",
            entity_id=contract.id,
            action=AuditAction.UPDATED,
            actor=actor,
            previous_values=previous_values,
            new_values=new_values,
        )

        return updated_contract, audit

    def transition_status(
        self, contract: Contract, new_status: ContractStatus, actor: str = "system", reason: str = ""
    ) -> tuple[Contract, AuditEntry]:
        """Transition a contract to a new status, validating the transition is allowed."""
        allowed = VALID_TRANSITIONS.get(contract.status, set())
        if new_status not in allowed:
            raise LifecycleError(
                f"Cannot transition from '{contract.status}' to '{new_status}'. "
                f"Allowed transitions: {sorted(s.value for s in allowed) if allowed else 'none (terminal state)'}."
            )

        previous_status = contract.status
        contract_data = contract.model_dump()
        contract_data["status"] = new_status
        contract_data["updated_at"] = datetime.utcnow()
        updated_contract = Contract(**contract_data)

        audit = AuditEntry(
            entity_type="contract",
            entity_id=contract.id,
            action=AuditAction.STATUS_CHANGED,
            actor=actor,
            previous_values={"status": previous_status.value},
            new_values={"status": new_status.value},
            details={"reason": reason} if reason else {},
        )

        return updated_contract, audit

    def create_amendment(
        self, contract: Contract, amendment_request: AmendmentCreate
    ) -> tuple[Contract, Amendment, AuditEntry]:
        """Create an amendment to an active contract.

        - Captures the changes
        - Increments contract version
        - Applies the changes
        - Sets status to AMENDED
        """
        if contract.status not in (ContractStatus.ACTIVE, ContractStatus.AMENDED):
            raise LifecycleError(
                f"Cannot amend contract in '{contract.status}' status. Only ACTIVE or AMENDED contracts can be amended."
            )

        old_version = contract.version
        new_version = old_version + 1

        # Build the amendment record
        amendment = Amendment(
            contract_id=contract.id,
            version_before=old_version,
            version_after=new_version,
            reason=amendment_request.reason,
            changes=amendment_request.changes,
            amended_by=amendment_request.amended_by,
        )

        # Apply changes to the contract
        contract_data = contract.model_dump()
        previous_values: dict = {}
        for field, value in amendment_request.changes.items():
            if field in contract_data:
                previous_values[field] = contract_data[field]
                contract_data[field] = value

        contract_data["version"] = new_version
        contract_data["status"] = ContractStatus.AMENDED
        contract_data["updated_at"] = datetime.utcnow()
        amended_contract = Contract(**contract_data)

        audit = AuditEntry(
            entity_type="contract",
            entity_id=contract.id,
            action=AuditAction.AMENDED,
            actor=amendment_request.amended_by,
            previous_values=previous_values,
            new_values=amendment_request.changes,
            details={"reason": amendment_request.reason, "amendment_id": amendment.id, "version": new_version},
        )

        return amended_contract, amendment, audit

    def get_valid_transitions(self, status: ContractStatus) -> list[str]:
        """Return the list of valid next statuses for a given status."""
        return sorted(s.value for s in VALID_TRANSITIONS.get(status, set()))
