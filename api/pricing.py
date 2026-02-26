"""Pricing and payment terms API endpoints."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Query

from db.store import store
from engine.pricing_engine import PricingEngine
from models.pricing import PaymentTerms, PaymentTermType, PriceSchedule, PriceScheduleCreate

router = APIRouter(prefix="/pricing", tags=["pricing"])

pricing_engine = PricingEngine()

SCHEDULE_COLLECTION = "price_schedules"
PAYMENT_TERMS_COLLECTION = "payment_terms"
CONTRACTS_COLLECTION = "contracts"


@router.post("/schedules", status_code=201, response_model=PriceSchedule)
def create_price_schedule(request: PriceScheduleCreate):
    """Create a price schedule for a contract item."""
    contract_data = store.get(CONTRACTS_COLLECTION, request.contract_id)
    if contract_data is None:
        raise HTTPException(status_code=404, detail=f"Contract {request.contract_id} not found.")

    schedule = PriceSchedule(
        contract_id=request.contract_id,
        item_id=request.item_id,
        item_description=request.item_description,
        base_unit_price=request.base_unit_price,
        currency=request.currency,
        unit_of_measure=request.unit_of_measure,
        tiers=request.tiers,
        discounts=request.discounts,
        effective_from=request.effective_from,
        effective_until=request.effective_until,
    )
    store.save_model(SCHEDULE_COLLECTION, schedule)

    # Link to contract
    schedule_ids = contract_data.get("price_schedule_ids", [])
    schedule_ids.append(schedule.id)
    contract_data["price_schedule_ids"] = schedule_ids
    store.put(CONTRACTS_COLLECTION, request.contract_id, contract_data)

    return schedule


@router.get("/schedules", response_model=list[PriceSchedule])
def list_price_schedules(contract_id: str | None = Query(default=None)):
    """List price schedules, optionally filtered by contract."""
    schedules = store.list_all(SCHEDULE_COLLECTION)
    if contract_id is not None:
        schedules = [s for s in schedules if s.get("contract_id") == contract_id]
    return [PriceSchedule(**s) for s in schedules]


@router.get("/schedules/{schedule_id}", response_model=PriceSchedule)
def get_price_schedule(schedule_id: str):
    """Get a price schedule by ID."""
    data = store.get(SCHEDULE_COLLECTION, schedule_id)
    if data is None:
        raise HTTPException(status_code=404, detail=f"Price schedule {schedule_id} not found.")
    return PriceSchedule(**data)


@router.post("/schedules/{schedule_id}/calculate")
def calculate_price(
    schedule_id: str,
    quantity: int = Query(..., ge=1),
    apply_discounts: bool = Query(default=True),
    reference_date: date | None = Query(default=None),
):
    """Calculate total price for a given quantity using a price schedule."""
    data = store.get(SCHEDULE_COLLECTION, schedule_id)
    if data is None:
        raise HTTPException(status_code=404, detail=f"Price schedule {schedule_id} not found.")

    schedule = PriceSchedule(**data)
    result = pricing_engine.calculate_total(
        schedule=schedule,
        quantity=quantity,
        apply_discounts=apply_discounts,
        reference_date=reference_date,
    )
    return result


@router.post("/payment-terms", status_code=201, response_model=PaymentTerms)
def create_payment_terms(
    contract_id: str,
    term_type: PaymentTermType,
    days_due: int | None = Query(default=None, ge=0),
    description: str = Query(default=""),
    late_penalty_rate: float | None = Query(default=None, ge=0),
):
    """Create payment terms for a contract."""
    contract_data = store.get(CONTRACTS_COLLECTION, contract_id)
    if contract_data is None:
        raise HTTPException(status_code=404, detail=f"Contract {contract_id} not found.")

    terms = PaymentTerms(
        contract_id=contract_id,
        term_type=term_type,
        days_due=days_due,
        description=description,
        late_penalty_rate=late_penalty_rate,
    )
    store.save_model(PAYMENT_TERMS_COLLECTION, terms)
    return terms


@router.get("/payment-terms/{contract_id}", response_model=list[PaymentTerms])
def get_payment_terms(contract_id: str):
    """Get payment terms for a contract."""
    terms = store.query(PAYMENT_TERMS_COLLECTION, {"contract_id": contract_id})
    return [PaymentTerms(**t) for t in terms]
