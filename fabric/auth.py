"""Azure Identity authentication for Fabric API and OneLake access."""

from __future__ import annotations

import logging

from azure.identity import ClientSecretCredential, DefaultAzureCredential

from config import settings

logger = logging.getLogger(__name__)

# Fabric / OneLake API scope
_FABRIC_SCOPE = "https://api.fabric.microsoft.com/.default"
_STORAGE_SCOPE = "https://storage.azure.com/.default"

_credential: ClientSecretCredential | DefaultAzureCredential | None = None


def _get_credential() -> ClientSecretCredential | DefaultAzureCredential:
    """Build or return a cached Azure credential."""
    global _credential
    if _credential is not None:
        return _credential

    if settings.azure_tenant_id and settings.azure_client_id and settings.azure_client_secret:
        logger.info("Using ClientSecretCredential (service principal).")
        _credential = ClientSecretCredential(
            tenant_id=settings.azure_tenant_id,
            client_id=settings.azure_client_id,
            client_secret=settings.azure_client_secret,
        )
    else:
        logger.info("Using DefaultAzureCredential (managed identity / CLI / env).")
        _credential = DefaultAzureCredential()

    return _credential


def get_fabric_token() -> str:
    """Get a bearer token for Fabric REST API calls."""
    cred = _get_credential()
    token = cred.get_token(_FABRIC_SCOPE)
    return token.token


def get_storage_token() -> str:
    """Get a bearer token for OneLake (ADLS Gen2) operations."""
    cred = _get_credential()
    token = cred.get_token(_STORAGE_SCOPE)
    return token.token
