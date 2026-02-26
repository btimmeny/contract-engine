"""Contract CRUD and lifecycle API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from db.store import store
from engine.lifecycle import LifecycleEngine, LifecycleError
from engine.rules import RulesEngine
from events.publisher import ContractEvent, publisher
from models.contract import (
    Amendment,
    AmendmentCreate,
    Contract,
    ContractCreate,
    ContractStatus,
    ContractSummary,
    ContractUpdate,
)

router = APIRouter(prefix="/contracts", tags=["contracts"])

lifecycle = LifecycleEngine()
rules = RulesEngine()

COLLECTION = "contracts"
AMENDMENTS_COLLECTION = "amendments"
AUDIT_COLLECTION = "audit_log"


@router.post("", status_code=201, response_model=Contract)
def create_contract(request: ContractCreate, created_by: str = Query(default="system")):
    """Create a new contract in DRAFT status."""
    contract, audit = lifecycle.create_contract(request, created_by=created_by)

    store.save_model(COLLECTION, contract)
    store.save_model(AUDIT_COLLECTION, audit)

    publisher.publish(ContractEvent(
        event_type="contract.created",
        contract_id=contract.id,
        actor=created_by,
        details={"contract_type": contract.contract_type.value, "title": contract.title},
    ))

    return contract


@router.get("", response_model=list[ContractSummary])
def list_contracts(
    status: ContractStatus | None = Query(default=None),
    contract_type: str | None = Query(default=None),
):
    """List all contracts with optional filtering."""
    all_contracts = store.list_all(COLLECTION)

    if status is not None:
        all_contracts = [c for c in all_contracts if c.get("status") == status.value]
    if contract_type is not None:
        all_contracts = [c for c in all_contracts if c.get("contract_type") == contract_type]

    return [ContractSummary(**c) for c in all_contracts]


@router.get("/{contract_id}", response_model=Contract)
def get_contract(contract_id: str):
    """Get a contract by ID."""
    data = store.get(COLLECTION, contract_id)
    if data is None:
        raise HTTPException(status_code=404, detail=f"Contract {contract_id} not found.")
    return Contract(**data)


@router.patch("/{contract_id}", response_model=Contract)
def update_contract(contract_id: str, updates: ContractUpdate, actor: str = Query(default="system")):
    """Update a contract's mutable fields (only in DRAFT or UNDER_REVIEW)."""
    data = store.get(COLLECTION, contract_id)
    if data is None:
        raise HTTPException(status_code=404, detail=f"Contract {contract_id} not found.")

    contract = Contract(**data)
    try:
        updated, audit = lifecycle.update_contract(contract, updates, actor=actor)
    except LifecycleError as e:
        raise HTTPException(status_code=409, detail=str(e))

    store.save_model(COLLECTION, updated)
    store.save_model(AUDIT_COLLECTION, audit)

    return updated


@router.post("/{contract_id}/transition", response_model=Contract)
def transition_contract(
    contract_id: str,
    new_status: ContractStatus = Query(...),
    actor: str = Query(default="system"),
    reason: str = Query(default=""),
):
    """Transition a contract to a new lifecycle status."""
    data = store.get(COLLECTION, contract_id)
    if data is None:
        raise HTTPException(status_code=404, detail=f"Contract {contract_id} not found.")

    contract = Contract(**data)

    # Run validation if transitioning to review or active
    if new_status == ContractStatus.UNDER_REVIEW:
        errors = rules.validate_for_review(contract)
        actual_errors = [e for e in errors if e.severity == "error"]
        if actual_errors:
            raise HTTPException(status_code=422, detail=[e.to_dict() for e in actual_errors])

    if new_status == ContractStatus.ACTIVE:
        errors = rules.validate_for_activation(contract)
        actual_errors = [e for e in errors if e.severity == "error"]
        if actual_errors:
            raise HTTPException(status_code=422, detail=[e.to_dict() for e in actual_errors])

    try:
        updated, audit = lifecycle.transition_status(contract, new_status, actor=actor, reason=reason)
    except LifecycleError as e:
        raise HTTPException(status_code=409, detail=str(e))

    store.save_model(COLLECTION, updated)
    store.save_model(AUDIT_COLLECTION, audit)

    publisher.publish(ContractEvent(
        event_type=f"contract.{new_status.value}",
        contract_id=contract_id,
        actor=actor,
        details={"previous_status": contract.status.value, "reason": reason},
    ))

    return updated


@router.get("/{contract_id}/transitions", response_model=list[str])
def get_valid_transitions(contract_id: str):
    """Get valid next statuses for a contract."""
    data = store.get(COLLECTION, contract_id)
    if data is None:
        raise HTTPException(status_code=404, detail=f"Contract {contract_id} not found.")

    contract = Contract(**data)
    return lifecycle.get_valid_transitions(contract.status)


@router.post("/{contract_id}/validate")
def validate_contract(contract_id: str):
    """Run validation rules against a contract and return errors/warnings."""
    data = store.get(COLLECTION, contract_id)
    if data is None:
        raise HTTPException(status_code=404, detail=f"Contract {contract_id} not found.")

    contract = Contract(**data)
    errors = rules.validate_contract(contract)
    return {
        "contract_id": contract_id,
        "valid": all(e.severity != "error" for e in errors),
        "issues": [e.to_dict() for e in errors],
    }


@router.post("/{contract_id}/amend", response_model=Amendment)
def amend_contract(contract_id: str, request: AmendmentCreate):
    """Create an amendment to an active contract."""
    data = store.get(COLLECTION, contract_id)
    if data is None:
        raise HTTPException(status_code=404, detail=f"Contract {contract_id} not found.")

    contract = Contract(**data)
    try:
        updated, amendment, audit = lifecycle.create_amendment(contract, request)
    except LifecycleError as e:
        raise HTTPException(status_code=409, detail=str(e))

    store.save_model(COLLECTION, updated)
    store.save_model(AMENDMENTS_COLLECTION, amendment)
    store.save_model(AUDIT_COLLECTION, audit)

    publisher.publish(ContractEvent(
        event_type="contract.amended",
        contract_id=contract_id,
        actor=request.amended_by,
        details={"amendment_id": amendment.id, "reason": request.reason, "version": updated.version},
    ))

    return amendment


@router.get("/{contract_id}/amendments", response_model=list[Amendment])
def list_amendments(contract_id: str):
    """List all amendments for a contract."""
    amendments = store.query(AMENDMENTS_COLLECTION, {"contract_id": contract_id})
    return [Amendment(**a) for a in amendments]


@router.delete("/{contract_id}", status_code=204)
def delete_contract(contract_id: str):
    """Delete a draft contract. Only DRAFT contracts can be deleted."""
    data = store.get(COLLECTION, contract_id)
    if data is None:
        raise HTTPException(status_code=404, detail=f"Contract {contract_id} not found.")

    contract = Contract(**data)
    if contract.status != ContractStatus.DRAFT:
        raise HTTPException(
            status_code=409,
            detail=f"Only DRAFT contracts can be deleted. Current status: {contract.status}.",
        )

    store.delete(COLLECTION, contract_id)
