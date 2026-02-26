"""Obligation and milestone tracking API endpoints."""

from __future__ import annotations

from datetime import date, datetime

from fastapi import APIRouter, HTTPException, Query

from db.store import store
from events.publisher import ContractEvent, publisher
from models.obligation import Milestone, MilestoneCreate, Obligation, ObligationCreate, ObligationStatus

router = APIRouter(prefix="/obligations", tags=["obligations"])

OBLIGATION_COLLECTION = "obligations"
MILESTONE_COLLECTION = "milestones"
CONTRACTS_COLLECTION = "contracts"


# ── Obligations ───────────────────────────────────────────────────────


@router.post("", status_code=201, response_model=Obligation)
def create_obligation(request: ObligationCreate):
    """Create a new contractual obligation."""
    contract_data = store.get(CONTRACTS_COLLECTION, request.contract_id)
    if contract_data is None:
        raise HTTPException(status_code=404, detail=f"Contract {request.contract_id} not found.")

    obligation = Obligation(
        contract_id=request.contract_id,
        title=request.title,
        description=request.description,
        obligation_type=request.obligation_type,
        due_date=request.due_date,
        recurring=request.recurring,
        recurrence_interval_days=request.recurrence_interval_days,
        responsible_party_id=request.responsible_party_id,
        sla_metric=request.sla_metric,
        sla_target=request.sla_target,
    )
    store.save_model(OBLIGATION_COLLECTION, obligation)

    # Link to contract
    obligation_ids = contract_data.get("obligation_ids", [])
    obligation_ids.append(obligation.id)
    contract_data["obligation_ids"] = obligation_ids
    store.put(CONTRACTS_COLLECTION, request.contract_id, contract_data)

    return obligation


@router.get("", response_model=list[Obligation])
def list_obligations(
    contract_id: str | None = Query(default=None),
    status: ObligationStatus | None = Query(default=None),
):
    """List obligations with optional filtering."""
    all_obligations = store.list_all(OBLIGATION_COLLECTION)

    if contract_id is not None:
        all_obligations = [o for o in all_obligations if o.get("contract_id") == contract_id]
    if status is not None:
        all_obligations = [o for o in all_obligations if o.get("status") == status.value]

    return [Obligation(**o) for o in all_obligations]


@router.get("/{obligation_id}", response_model=Obligation)
def get_obligation(obligation_id: str):
    """Get an obligation by ID."""
    data = store.get(OBLIGATION_COLLECTION, obligation_id)
    if data is None:
        raise HTTPException(status_code=404, detail=f"Obligation {obligation_id} not found.")
    return Obligation(**data)


@router.post("/{obligation_id}/complete", response_model=Obligation)
def complete_obligation(
    obligation_id: str,
    notes: str = Query(default=""),
    actor: str = Query(default="system"),
):
    """Mark an obligation as completed."""
    data = store.get(OBLIGATION_COLLECTION, obligation_id)
    if data is None:
        raise HTTPException(status_code=404, detail=f"Obligation {obligation_id} not found.")

    obligation = Obligation(**data)
    if obligation.status == ObligationStatus.COMPLETED:
        raise HTTPException(status_code=409, detail="Obligation is already completed.")

    obligation_data = obligation.model_dump()
    obligation_data["status"] = ObligationStatus.COMPLETED.value
    obligation_data["completed_date"] = date.today().isoformat()
    obligation_data["completion_notes"] = notes
    obligation_data["updated_at"] = datetime.utcnow().isoformat()

    store.put(OBLIGATION_COLLECTION, obligation_id, obligation_data)

    publisher.publish(ContractEvent(
        event_type="obligation.completed",
        contract_id=obligation.contract_id,
        actor=actor,
        details={"obligation_id": obligation_id, "title": obligation.title},
    ))

    return Obligation(**obligation_data)


@router.get("/overdue", response_model=list[Obligation])
def list_overdue_obligations():
    """List all overdue obligations."""
    today = date.today()
    all_obligations = store.list_all(OBLIGATION_COLLECTION)

    overdue = []
    for o in all_obligations:
        due = o.get("due_date")
        status = o.get("status")
        if due and status in (ObligationStatus.PENDING.value, ObligationStatus.IN_PROGRESS.value):
            if date.fromisoformat(due) < today:
                o["status"] = ObligationStatus.OVERDUE.value
                store.put(OBLIGATION_COLLECTION, o["id"], o)
                overdue.append(o)

    return [Obligation(**o) for o in overdue]


# ── Milestones ────────────────────────────────────────────────────────


@router.post("/milestones", status_code=201, response_model=Milestone)
def create_milestone(request: MilestoneCreate):
    """Create a new milestone for a contract."""
    contract_data = store.get(CONTRACTS_COLLECTION, request.contract_id)
    if contract_data is None:
        raise HTTPException(status_code=404, detail=f"Contract {request.contract_id} not found.")

    milestone = Milestone(
        contract_id=request.contract_id,
        title=request.title,
        description=request.description,
        due_date=request.due_date,
        payment_amount=request.payment_amount,
        deliverables=request.deliverables,
        responsible_party_id=request.responsible_party_id,
    )
    store.save_model(MILESTONE_COLLECTION, milestone)
    return milestone


@router.get("/milestones", response_model=list[Milestone])
def list_milestones(contract_id: str | None = Query(default=None)):
    """List milestones with optional contract filter."""
    milestones = store.list_all(MILESTONE_COLLECTION)
    if contract_id is not None:
        milestones = [m for m in milestones if m.get("contract_id") == contract_id]
    return [Milestone(**m) for m in milestones]


@router.post("/milestones/{milestone_id}/complete", response_model=Milestone)
def complete_milestone(
    milestone_id: str,
    notes: str = Query(default=""),
    actor: str = Query(default="system"),
):
    """Mark a milestone as completed."""
    data = store.get(MILESTONE_COLLECTION, milestone_id)
    if data is None:
        raise HTTPException(status_code=404, detail=f"Milestone {milestone_id} not found.")

    milestone = Milestone(**data)
    if milestone.status == ObligationStatus.COMPLETED:
        raise HTTPException(status_code=409, detail="Milestone is already completed.")

    milestone_data = milestone.model_dump()
    milestone_data["status"] = ObligationStatus.COMPLETED.value
    milestone_data["completed_date"] = date.today().isoformat()
    milestone_data["completion_notes"] = notes
    milestone_data["updated_at"] = datetime.utcnow().isoformat()

    store.put(MILESTONE_COLLECTION, milestone_id, milestone_data)

    publisher.publish(ContractEvent(
        event_type="milestone.completed",
        contract_id=milestone.contract_id,
        actor=actor,
        details={"milestone_id": milestone_id, "title": milestone.title},
    ))

    return Milestone(**milestone_data)
