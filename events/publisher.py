"""Event publisher — logs contract events and optionally syncs to OneLake.

Events are always stored in the in-memory event log. When Fabric is enabled,
they're also written to OneLake as JSON files in a 'contract_events' table
for downstream analytics, Data Activator triggers, and Power BI dashboards.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any
from uuid import uuid4

from config import settings

logger = logging.getLogger(__name__)


class ContractEvent:
    """A contract lifecycle event."""

    def __init__(
        self,
        event_type: str,
        contract_id: str,
        actor: str = "system",
        details: dict[str, Any] | None = None,
    ) -> None:
        self.id = f"EVT-{uuid4().hex[:12].upper()}"
        self.event_type = event_type
        self.contract_id = contract_id
        self.actor = actor
        self.details = details or {}
        self.timestamp = datetime.utcnow()

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "event_type": self.event_type,
            "contract_id": self.contract_id,
            "actor": self.actor,
            "details": self.details,
            "timestamp": self.timestamp.isoformat(),
        }


class EventPublisher:
    """Publishes contract events to the in-memory log and optionally to OneLake."""

    def __init__(self) -> None:
        self._events: list[dict[str, Any]] = []
        self._onelake_client = None

    def _get_onelake_client(self):
        """Lazily import OneLake client when Fabric is enabled."""
        if self._onelake_client is None and settings.use_fabric:
            from fabric.onelake import OneLakeClient

            self._onelake_client = OneLakeClient()
        return self._onelake_client

    def publish(self, event: ContractEvent) -> dict[str, Any]:
        """Publish an event — store in memory and optionally sync to OneLake."""
        event_data = event.to_dict()
        self._events.append(event_data)

        logger.info(
            "Event published: %s for contract %s by %s",
            event.event_type,
            event.contract_id,
            event.actor,
        )

        # Sync to OneLake if Fabric is enabled
        client = self._get_onelake_client()
        if client is not None:
            try:
                client.upload_json(
                    table_name="contract_events",
                    filename=f"{event.id}.json",
                    data=event_data,
                )
            except Exception:
                logger.exception("Failed to sync event %s to OneLake", event.id)

        return event_data

    def get_events(self, contract_id: str | None = None) -> list[dict[str, Any]]:
        """Retrieve events, optionally filtered by contract ID."""
        if contract_id is None:
            return list(self._events)
        return [e for e in self._events if e["contract_id"] == contract_id]

    def get_recent(self, limit: int = 50) -> list[dict[str, Any]]:
        """Get the most recent events."""
        return list(reversed(self._events[-limit:]))


# Singleton publisher
publisher = EventPublisher()
