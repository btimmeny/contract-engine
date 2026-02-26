"""Reporting, search, and analytics API endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query

from db.store import store
from events.publisher import publisher
from models.audit import AuditEntry
from models.contract import Contract, ContractStatus

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/dashboard")
def dashboard_summary():
    """Get a summary dashboard of all contracts."""
    contracts = store.list_all("contracts")

    status_counts: dict[str, int] = {}
    total_value = 0.0
    type_counts: dict[str, int] = {}

    for c in contracts:
        status = c.get("status", "unknown")
        status_counts[status] = status_counts.get(status, 0) + 1

        ctype = c.get("contract_type", "unknown")
        type_counts[ctype] = type_counts.get(ctype, 0) + 1

        value = c.get("total_value")
        if value is not None:
            total_value += value

    return {
        "total_contracts": len(contracts),
        "by_status": status_counts,
        "by_type": type_counts,
        "total_value": round(total_value, 2),
        "total_parties": store.count("parties"),
        "total_clauses": store.count("clauses"),
        "total_obligations": store.count("obligations"),
        "total_milestones": store.count("milestones"),
    }


@router.get("/search")
def search_contracts(
    q: str = Query(default="", description="Search term (matches title and description)."),
    status: ContractStatus | None = Query(default=None),
    contract_type: str | None = Query(default=None),
    party_id: str | None = Query(default=None),
    min_value: float | None = Query(default=None, ge=0),
    max_value: float | None = Query(default=None, ge=0),
):
    """Search and filter contracts."""
    contracts = store.list_all("contracts")
    results: list[dict[str, Any]] = []

    for c in contracts:
        # Text search
        if q:
            title = (c.get("title") or "").lower()
            desc = (c.get("description") or "").lower()
            if q.lower() not in title and q.lower() not in desc:
                continue

        # Status filter
        if status is not None and c.get("status") != status.value:
            continue

        # Type filter
        if contract_type is not None and c.get("contract_type") != contract_type:
            continue

        # Party filter
        if party_id is not None and party_id not in c.get("party_ids", []):
            continue

        # Value filters
        value = c.get("total_value")
        if min_value is not None and (value is None or value < min_value):
            continue
        if max_value is not None and (value is None or value > max_value):
            continue

        results.append(c)

    return {
        "count": len(results),
        "contracts": [Contract(**r) for r in results],
    }


@router.get("/audit-trail/{entity_id}")
def get_audit_trail(entity_id: str):
    """Get the full audit trail for an entity."""
    all_audits = store.list_all("audit_log")
    trail = [a for a in all_audits if a.get("entity_id") == entity_id]
    trail.sort(key=lambda a: a.get("timestamp", ""))
    return {
        "entity_id": entity_id,
        "entries": [AuditEntry(**a) for a in trail],
    }


@router.get("/events")
def list_events(
    contract_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
):
    """List contract events."""
    if contract_id:
        events = publisher.get_events(contract_id=contract_id)
    else:
        events = publisher.get_recent(limit=limit)
    return {"count": len(events), "events": events}
