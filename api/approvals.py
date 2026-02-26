"""Approval workflow API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from db.store import store
from engine.workflow_engine import WorkflowEngine, WorkflowError
from events.publisher import ContractEvent, publisher
from models.workflow import ApprovalChain, ApprovalChainCreate, ApprovalDecision

router = APIRouter(prefix="/approvals", tags=["approvals"])

workflow_engine = WorkflowEngine()

CHAIN_COLLECTION = "approval_chains"
AUDIT_COLLECTION = "audit_log"
CONTRACTS_COLLECTION = "contracts"


@router.post("", status_code=201, response_model=ApprovalChain)
def create_approval_chain(request: ApprovalChainCreate):
    """Create a new approval chain for a contract."""
    # Verify the contract exists
    contract_data = store.get(CONTRACTS_COLLECTION, request.contract_id)
    if contract_data is None:
        raise HTTPException(status_code=404, detail=f"Contract {request.contract_id} not found.")

    chain = workflow_engine.create_chain(request)
    store.save_model(CHAIN_COLLECTION, chain)

    # Link the chain to the contract
    contract_data["approval_chain_id"] = chain.id
    store.put(CONTRACTS_COLLECTION, request.contract_id, contract_data)

    return chain


@router.get("/{chain_id}", response_model=ApprovalChain)
def get_approval_chain(chain_id: str):
    """Get an approval chain by ID."""
    data = store.get(CHAIN_COLLECTION, chain_id)
    if data is None:
        raise HTTPException(status_code=404, detail=f"Approval chain {chain_id} not found.")
    return ApprovalChain(**data)


@router.get("/contract/{contract_id}", response_model=ApprovalChain | None)
def get_chain_for_contract(contract_id: str):
    """Get the approval chain for a specific contract."""
    chains = store.query(CHAIN_COLLECTION, {"contract_id": contract_id})
    if not chains:
        return None
    return ApprovalChain(**chains[0])


@router.post("/{chain_id}/decide")
def submit_approval_decision(
    chain_id: str,
    step_id: str = Query(...),
    decision: ApprovalDecision = Query(...),
    actor: str = Query(default="system"),
    comments: str = Query(default=""),
):
    """Submit an approval or rejection for a step in the chain."""
    data = store.get(CHAIN_COLLECTION, chain_id)
    if data is None:
        raise HTTPException(status_code=404, detail=f"Approval chain {chain_id} not found.")

    chain = ApprovalChain(**data)

    try:
        updated_chain, audit = workflow_engine.submit_decision(
            chain=chain,
            step_id=step_id,
            decision=decision,
            actor=actor,
            comments=comments,
        )
    except WorkflowError as e:
        raise HTTPException(status_code=409, detail=str(e))

    store.save_model(CHAIN_COLLECTION, updated_chain)
    store.save_model(AUDIT_COLLECTION, audit)

    publisher.publish(ContractEvent(
        event_type=f"approval.{decision.value}",
        contract_id=chain.contract_id,
        actor=actor,
        details={"chain_id": chain_id, "step_id": step_id, "comments": comments},
    ))

    return {
        "chain_id": chain_id,
        "step_id": step_id,
        "decision": decision.value,
        "chain_status": updated_chain.status.value,
    }


@router.post("/{chain_id}/cancel")
def cancel_approval_chain(
    chain_id: str,
    actor: str = Query(default="system"),
    reason: str = Query(default=""),
):
    """Cancel an approval chain."""
    data = store.get(CHAIN_COLLECTION, chain_id)
    if data is None:
        raise HTTPException(status_code=404, detail=f"Approval chain {chain_id} not found.")

    chain = ApprovalChain(**data)

    try:
        updated_chain, audit = workflow_engine.cancel_chain(chain, actor=actor, reason=reason)
    except WorkflowError as e:
        raise HTTPException(status_code=409, detail=str(e))

    store.save_model(CHAIN_COLLECTION, updated_chain)
    store.save_model(AUDIT_COLLECTION, audit)

    return {"chain_id": chain_id, "status": "cancelled"}
