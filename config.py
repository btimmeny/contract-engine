"""Application configuration via environment variables."""

from __future__ import annotations

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """All configuration for the contract engine, loaded from env vars / .env file."""

    # ── Application ───────────────────────────────────────────────────
    app_env: str = "development"
    log_level: str = "INFO"

    # ── Local Database (fallback when Fabric is disabled) ─────────────
    database_url: str = "sqlite:///./contract_engine.db"

    # ── Feature Flags ─────────────────────────────────────────────────
    use_fabric: bool = False

    # ── Azure Identity ────────────────────────────────────────────────
    azure_tenant_id: str = ""
    azure_client_id: str = ""
    azure_client_secret: str = ""

    # ── Fabric Workspace & Lakehouse ──────────────────────────────────
    fabric_workspace_id: str = ""
    fabric_lakehouse_id: str = ""
    fabric_sql_endpoint: str = ""

    # ── OneLake Storage ───────────────────────────────────────────────
    onelake_account_name: str = "onelake"
    onelake_filesystem: str = ""

    # ── Fabric API ────────────────────────────────────────────────────
    fabric_api_base_url: str = "https://api.fabric.microsoft.com/v1"

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": False,
    }


# Singleton instance
settings = Settings()
