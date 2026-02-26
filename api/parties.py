"""Party management API endpoints."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, HTTPException, Query

from db.store import store
from models.party import Party, PartyCreate, PartyRole

router = APIRouter(prefix="/parties", tags=["parties"])

COLLECTION = "parties"


@router.post("", status_code=201, response_model=Party)
def create_party(request: PartyCreate):
    """Create a new party (customer, supplier, etc.)."""
    party = Party(
        name=request.name,
        role=request.role,
        contact_email=request.contact_email,
        contact_phone=request.contact_phone,
        address=request.address,
        tax_id=request.tax_id,
        external_id=request.external_id,
    )
    store.save_model(COLLECTION, party)
    return party


@router.get("", response_model=list[Party])
def list_parties(role: PartyRole | None = Query(default=None)):
    """List all parties with optional role filter."""
    all_parties = store.list_all(COLLECTION)
    if role is not None:
        all_parties = [p for p in all_parties if p.get("role") == role.value]
    return [Party(**p) for p in all_parties]


@router.get("/{party_id}", response_model=Party)
def get_party(party_id: str):
    """Get a party by ID."""
    data = store.get(COLLECTION, party_id)
    if data is None:
        raise HTTPException(status_code=404, detail=f"Party {party_id} not found.")
    return Party(**data)


@router.patch("/{party_id}", response_model=Party)
def update_party(party_id: str, request: PartyCreate):
    """Update a party."""
    data = store.get(COLLECTION, party_id)
    if data is None:
        raise HTTPException(status_code=404, detail=f"Party {party_id} not found.")

    party = Party(**data)
    updated_data = party.model_dump()
    updated_data.update(request.model_dump(exclude_none=True))
    updated_data["updated_at"] = datetime.utcnow()
    updated = Party(**updated_data)
    store.save_model(COLLECTION, updated)
    return updated


@router.delete("/{party_id}", status_code=204)
def deactivate_party(party_id: str):
    """Deactivate a party (soft delete)."""
    data = store.get(COLLECTION, party_id)
    if data is None:
        raise HTTPException(status_code=404, detail=f"Party {party_id} not found.")

    data["active"] = False
    data["updated_at"] = datetime.utcnow().isoformat()
    store.put(COLLECTION, party_id, data)
