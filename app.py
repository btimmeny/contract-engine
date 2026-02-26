"""
FastAPI application — Contract Engine for ERP with Microsoft Fabric integration.

Provides a complete contract lifecycle management system with:
  - Contract CRUD and lifecycle state machine
  - Clause library and template engine
  - Pricing engine with volume tiers and discounts
  - Approval workflows
  - Obligation and milestone tracking
  - Audit trail
  - Microsoft Fabric / OneLake integration for analytics
"""

from __future__ import annotations

import logging

from dotenv import load_dotenv
from fastapi import FastAPI

from api.approvals import router as approvals_router
from api.clauses import router as clauses_router
from api.contracts import router as contracts_router
from api.fabric_admin import router as fabric_router
from api.obligations import router as obligations_router
from api.parties import router as parties_router
from api.pricing import router as pricing_router
from api.reports import router as reports_router
from config import settings

load_dotenv()

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    datefmt="%H:%M:%S",
)

app = FastAPI(
    title="Contract Engine",
    description=(
        "Contract lifecycle engine for ERP — manages contracts, clauses, pricing, "
        "approvals, obligations, and integrates with Microsoft Fabric for analytics."
    ),
    version="0.1.0",
)

# ── Register Routers ─────────────────────────────────────────────────
app.include_router(contracts_router)
app.include_router(parties_router)
app.include_router(clauses_router)
app.include_router(pricing_router)
app.include_router(approvals_router)
app.include_router(obligations_router)
app.include_router(reports_router)
app.include_router(fabric_router)


# ── Health Check ─────────────────────────────────────────────────────

@app.get("/health")
def health():
    """Health check endpoint."""
    return {
        "status": "ok",
        "service": "contract-engine",
        "version": "0.1.0",
        "fabric_enabled": settings.use_fabric,
    }
