"""Fabric Lakehouse client — REST API for managing Lakehouse items and running SQL queries."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from config import settings
from fabric.auth import get_fabric_token

logger = logging.getLogger(__name__)


class LakehouseClient:
    """Client for Fabric Lakehouse REST API operations.

    Covers:
      - Listing and managing Lakehouse tables
      - Running SQL queries via the SQL analytics endpoint
      - Managing Lakehouse items via the Fabric Items API
    """

    def __init__(self) -> None:
        self._base_url = settings.fabric_api_base_url
        self._workspace_id = settings.fabric_workspace_id
        self._lakehouse_id = settings.fabric_lakehouse_id
        self._sql_endpoint = settings.fabric_sql_endpoint

    def _headers(self) -> dict[str, str]:
        """Build authorization headers."""
        token = get_fabric_token()
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }

    # ── Lakehouse Items API ───────────────────────────────────────────

    def list_tables(self) -> list[dict[str, Any]]:
        """List all tables in the Lakehouse."""
        url = f"{self._base_url}/workspaces/{self._workspace_id}/lakehouses/{self._lakehouse_id}/tables"
        with httpx.Client(timeout=30.0) as client:
            resp = client.get(url, headers=self._headers())
            resp.raise_for_status()
            return resp.json().get("data", [])

    def load_table(self, table_name: str, source_path: str, mode: str = "overwrite") -> dict[str, Any]:
        """Load data into a Lakehouse table from a OneLake path.

        Args:
            table_name: Target table name.
            source_path: Relative path in OneLake (e.g., 'Files/staging/contracts.parquet').
            mode: Load mode — 'overwrite' or 'append'.
        """
        url = (
            f"{self._base_url}/workspaces/{self._workspace_id}"
            f"/lakehouses/{self._lakehouse_id}/tables/{table_name}/load"
        )
        payload = {
            "relativePath": source_path,
            "pathType": "File",
            "mode": mode,
        }
        with httpx.Client(timeout=60.0) as client:
            resp = client.post(url, headers=self._headers(), json=payload)
            resp.raise_for_status()
            logger.info("Loaded table %s from %s (mode=%s)", table_name, source_path, mode)
            # Load table returns 202 with no body on success
            return {"status": "accepted", "table": table_name}

    # ── SQL Analytics Endpoint ────────────────────────────────────────

    def run_sql_query(self, query: str) -> list[dict[str, Any]]:
        """Execute a SQL query against the Lakehouse SQL analytics endpoint.

        This uses the Fabric SQL analytics endpoint (TDS-based) via the REST API.
        For production use, consider using pyodbc or SQLAlchemy with the TDS endpoint directly.

        Args:
            query: SQL query string.

        Returns:
            List of result rows as dictionaries.
        """
        if not self._sql_endpoint:
            raise ValueError("FABRIC_SQL_ENDPOINT is not configured. Set it in .env to use SQL queries.")

        # Fabric SQL analytics endpoint via REST
        url = f"{self._base_url}/workspaces/{self._workspace_id}/lakehouses/{self._lakehouse_id}/sqlQuery"
        payload = {"query": query}

        with httpx.Client(timeout=120.0) as client:
            resp = client.post(url, headers=self._headers(), json=payload)
            resp.raise_for_status()
            result = resp.json()
            return result.get("results", [])

    # ── Workspace Info ────────────────────────────────────────────────

    def get_lakehouse_info(self) -> dict[str, Any]:
        """Get metadata about the configured Lakehouse."""
        url = f"{self._base_url}/workspaces/{self._workspace_id}/lakehouses/{self._lakehouse_id}"
        with httpx.Client(timeout=30.0) as client:
            resp = client.get(url, headers=self._headers())
            resp.raise_for_status()
            return resp.json()

    def list_workspace_lakehouses(self) -> list[dict[str, Any]]:
        """List all Lakehouses in the workspace."""
        url = f"{self._base_url}/workspaces/{self._workspace_id}/lakehouses"
        with httpx.Client(timeout=30.0) as client:
            resp = client.get(url, headers=self._headers())
            resp.raise_for_status()
            return resp.json().get("value", [])
