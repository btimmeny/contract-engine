"""Microsoft Fabric integration layer — OneLake, Lakehouse, and REST API clients."""

from fabric.auth import get_fabric_token
from fabric.lakehouse import LakehouseClient
from fabric.onelake import OneLakeClient

__all__ = ["get_fabric_token", "LakehouseClient", "OneLakeClient"]
