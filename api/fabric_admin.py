"""Fabric administration API endpoints — workspace info, table management, SQL queries."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from config import settings

router = APIRouter(prefix="/fabric", tags=["fabric"])


def _require_fabric():
    """Raise 503 if Fabric integration is not enabled."""
    if not settings.use_fabric:
        raise HTTPException(
            status_code=503,
            detail="Fabric integration is not enabled. Set USE_FABRIC=true in .env.",
        )


@router.get("/status")
def fabric_status():
    """Check Fabric integration status and configuration."""
    return {
        "enabled": settings.use_fabric,
        "workspace_id": settings.fabric_workspace_id or "(not set)",
        "lakehouse_id": settings.fabric_lakehouse_id or "(not set)",
        "sql_endpoint": settings.fabric_sql_endpoint or "(not set)",
        "onelake_account": settings.onelake_account_name,
    }


@router.get("/lakehouse/info")
def lakehouse_info():
    """Get Lakehouse metadata from Fabric API."""
    _require_fabric()
    from fabric.lakehouse import LakehouseClient

    client = LakehouseClient()
    try:
        info = client.get_lakehouse_info()
        return info
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Fabric API error: {e}")


@router.get("/lakehouse/tables")
def list_lakehouse_tables():
    """List all tables in the Lakehouse."""
    _require_fabric()
    from fabric.lakehouse import LakehouseClient

    client = LakehouseClient()
    try:
        tables = client.list_tables()
        return {"tables": tables}
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Fabric API error: {e}")


@router.get("/lakehouses")
def list_workspace_lakehouses():
    """List all Lakehouses in the workspace."""
    _require_fabric()
    from fabric.lakehouse import LakehouseClient

    client = LakehouseClient()
    try:
        lakehouses = client.list_workspace_lakehouses()
        return {"lakehouses": lakehouses}
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Fabric API error: {e}")


@router.post("/sql")
def run_sql_query(query: str):
    """Run a SQL query against the Lakehouse SQL analytics endpoint."""
    _require_fabric()
    from fabric.lakehouse import LakehouseClient

    client = LakehouseClient()
    try:
        results = client.run_sql_query(query)
        return {"query": query, "results": results}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"SQL query error: {e}")


@router.get("/onelake/files/{table_name}")
def list_onelake_files(table_name: str):
    """List files in a OneLake table directory."""
    _require_fabric()
    from fabric.onelake import OneLakeClient

    client = OneLakeClient()
    try:
        files = client.list_files(table_name)
        return {"table": table_name, "files": files}
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"OneLake error: {e}")
