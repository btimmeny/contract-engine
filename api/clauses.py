"""Clause library and template management API endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from db.store import store
from engine.template_engine import TemplateEngine
from models.clause import Clause, ClauseCreate, ClauseUpdate, ContractTemplate, TemplateCreate

router = APIRouter(prefix="/clauses", tags=["clauses"])

template_engine = TemplateEngine()

CLAUSE_COLLECTION = "clauses"
TEMPLATE_COLLECTION = "templates"


# ── Clause Library ────────────────────────────────────────────────────


@router.post("", status_code=201, response_model=Clause)
def create_clause(request: ClauseCreate):
    """Add a new clause to the library."""
    clause = Clause(
        title=request.title,
        clause_type=request.clause_type,
        body=request.body,
        mandatory=request.mandatory,
        applicable_contract_types=request.applicable_contract_types,
        variables=request.variables or template_engine.extract_variables(
            Clause(title="", clause_type=request.clause_type, body=request.body)
        ),
    )
    store.save_model(CLAUSE_COLLECTION, clause)
    return clause


@router.get("", response_model=list[Clause])
def list_clauses(
    clause_type: str | None = Query(default=None),
    mandatory: bool | None = Query(default=None),
    contract_type: str | None = Query(default=None),
):
    """List clauses with optional filtering."""
    all_clauses = store.list_all(CLAUSE_COLLECTION)

    if clause_type is not None:
        all_clauses = [c for c in all_clauses if c.get("clause_type") == clause_type]
    if mandatory is not None:
        all_clauses = [c for c in all_clauses if c.get("mandatory") == mandatory]
    if contract_type is not None:
        all_clauses = [
            c for c in all_clauses
            if not c.get("applicable_contract_types") or contract_type in c.get("applicable_contract_types", [])
        ]

    return [Clause(**c) for c in all_clauses]


@router.get("/{clause_id}", response_model=Clause)
def get_clause(clause_id: str):
    """Get a clause by ID."""
    data = store.get(CLAUSE_COLLECTION, clause_id)
    if data is None:
        raise HTTPException(status_code=404, detail=f"Clause {clause_id} not found.")
    return Clause(**data)


@router.patch("/{clause_id}", response_model=Clause)
def update_clause(clause_id: str, updates: ClauseUpdate):
    """Update a clause in the library (creates a new version)."""
    data = store.get(CLAUSE_COLLECTION, clause_id)
    if data is None:
        raise HTTPException(status_code=404, detail=f"Clause {clause_id} not found.")

    clause = Clause(**data)
    clause_data = clause.model_dump()

    update_dict = updates.model_dump(exclude_none=True)
    clause_data.update(update_dict)
    clause_data["version"] = clause.version + 1
    clause_data["updated_at"] = datetime.utcnow()

    # Re-extract variables if body changed
    if "body" in update_dict:
        updated_clause = Clause(**clause_data)
        clause_data["variables"] = template_engine.extract_variables(updated_clause)

    updated = Clause(**clause_data)
    store.save_model(CLAUSE_COLLECTION, updated)
    return updated


@router.delete("/{clause_id}", status_code=204)
def delete_clause(clause_id: str):
    """Soft-delete a clause (marks as inactive)."""
    data = store.get(CLAUSE_COLLECTION, clause_id)
    if data is None:
        raise HTTPException(status_code=404, detail=f"Clause {clause_id} not found.")

    data["active"] = False
    data["updated_at"] = datetime.utcnow().isoformat()
    store.put(CLAUSE_COLLECTION, clause_id, data)


# ── Templates ─────────────────────────────────────────────────────────


@router.post("/templates", status_code=201, response_model=ContractTemplate)
def create_template(request: TemplateCreate):
    """Create a new contract template from clause IDs."""
    # Validate that all clause IDs exist
    for cid in request.clause_ids:
        if store.get(CLAUSE_COLLECTION, cid) is None:
            raise HTTPException(status_code=404, detail=f"Clause {cid} not found.")

    template = ContractTemplate(
        name=request.name,
        contract_type=request.contract_type,
        clause_ids=request.clause_ids,
        description=request.description,
    )
    store.save_model(TEMPLATE_COLLECTION, template)
    return template


@router.get("/templates", response_model=list[ContractTemplate])
def list_templates(contract_type: str | None = Query(default=None)):
    """List all contract templates."""
    templates = store.list_all(TEMPLATE_COLLECTION)
    if contract_type is not None:
        templates = [t for t in templates if t.get("contract_type") == contract_type]
    return [ContractTemplate(**t) for t in templates]


@router.get("/templates/{template_id}", response_model=ContractTemplate)
def get_template(template_id: str):
    """Get a template by ID."""
    data = store.get(TEMPLATE_COLLECTION, template_id)
    if data is None:
        raise HTTPException(status_code=404, detail=f"Template {template_id} not found.")
    return ContractTemplate(**data)


@router.post("/templates/{template_id}/render")
def render_template(template_id: str, variables: dict[str, Any]):
    """Render a template with variable substitution. Returns the assembled contract text."""
    template_data = store.get(TEMPLATE_COLLECTION, template_id)
    if template_data is None:
        raise HTTPException(status_code=404, detail=f"Template {template_id} not found.")

    template = ContractTemplate(**template_data)

    # Load all clauses referenced by the template
    clauses: list[Clause] = []
    for cid in template.clause_ids:
        clause_data = store.get(CLAUSE_COLLECTION, cid)
        if clause_data is not None:
            clauses.append(Clause(**clause_data))

    # Check for missing variables
    missing = template_engine.get_missing_variables(template, clauses, variables)

    rendered = template_engine.render_template(template, clauses, variables)

    return {
        "template_id": template_id,
        "rendered_clauses": rendered,
        "missing_variables": missing,
        "complete": len(missing) == 0,
    }
