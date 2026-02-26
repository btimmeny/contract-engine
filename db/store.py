"""In-memory data store with optional OneLake sync.

This provides a simple dict-based store for all entities. When Fabric integration
is enabled (USE_FABRIC=true), writes are also synced to OneLake as JSON files in
Lakehouse Delta table directories. This allows the data to be queried via Fabric
SQL analytics and visualized in Power BI.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from config import settings

logger = logging.getLogger(__name__)


class DataStore:
    """Central data store for all contract engine entities.

    Data is always held in memory for fast access. When Fabric is enabled,
    mutations are also persisted to OneLake.
    """

    def __init__(self) -> None:
        self._collections: dict[str, dict[str, dict[str, Any]]] = {}
        self._onelake_client = None

    def _get_onelake_client(self):
        """Lazily import and build OneLake client (only when Fabric is enabled)."""
        if self._onelake_client is None and settings.use_fabric:
            from fabric.onelake import OneLakeClient

            self._onelake_client = OneLakeClient()
        return self._onelake_client

    def _ensure_collection(self, collection: str) -> dict[str, dict[str, Any]]:
        """Ensure a collection exists and return it."""
        if collection not in self._collections:
            self._collections[collection] = {}
        return self._collections[collection]

    def put(self, collection: str, entity_id: str, data: dict[str, Any]) -> None:
        """Store an entity by ID. Optionally sync to OneLake."""
        coll = self._ensure_collection(collection)
        coll[entity_id] = data

        # Sync to OneLake if Fabric is enabled
        client = self._get_onelake_client()
        if client is not None:
            try:
                client.upload_json(table_name=collection, filename=f"{entity_id}.json", data=data)
            except Exception:
                logger.exception("Failed to sync %s/%s to OneLake", collection, entity_id)

    def get(self, collection: str, entity_id: str) -> dict[str, Any] | None:
        """Retrieve an entity by ID."""
        coll = self._ensure_collection(collection)
        return coll.get(entity_id)

    def list_all(self, collection: str) -> list[dict[str, Any]]:
        """List all entities in a collection."""
        coll = self._ensure_collection(collection)
        return list(coll.values())

    def delete(self, collection: str, entity_id: str) -> bool:
        """Delete an entity by ID. Returns True if found and deleted."""
        coll = self._ensure_collection(collection)
        if entity_id not in coll:
            return False
        del coll[entity_id]

        # Sync deletion to OneLake
        client = self._get_onelake_client()
        if client is not None:
            try:
                client.delete_file(table_name=collection, filename=f"{entity_id}.json")
            except Exception:
                logger.exception("Failed to delete %s/%s from OneLake", collection, entity_id)

        return True

    def query(self, collection: str, filters: dict[str, Any]) -> list[dict[str, Any]]:
        """Simple filter query — match all key-value pairs against entities."""
        results = []
        for entity in self.list_all(collection):
            if all(entity.get(k) == v for k, v in filters.items()):
                results.append(entity)
        return results

    def save_model(self, collection: str, model: BaseModel) -> dict[str, Any]:
        """Convenience: serialize a Pydantic model and store it."""
        data = model.model_dump(mode="json")
        entity_id = data.get("id", "")
        if not entity_id:
            raise ValueError(f"Model must have an 'id' field: {model}")
        data["_updated_at"] = datetime.utcnow().isoformat()
        self.put(collection, entity_id, data)
        return data

    def count(self, collection: str) -> int:
        """Return the number of entities in a collection."""
        return len(self._ensure_collection(collection))


# Singleton store instance
store = DataStore()
