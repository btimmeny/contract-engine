"""OneLake client — read/write files and Delta tables to Fabric Lakehouse via ADLS Gen2 API."""

from __future__ import annotations

import json
import logging
from typing import Any

from azure.identity import ClientSecretCredential, DefaultAzureCredential
from azure.storage.filedatalake import DataLakeServiceClient

from config import settings

logger = logging.getLogger(__name__)


class OneLakeClient:
    """Client for OneLake file operations (ADLS Gen2 protocol).

    OneLake path convention:
        https://onelake.dfs.fabric.microsoft.com/<workspace_id>/<lakehouse_id>/Tables/<table_name>/
    """

    def __init__(self) -> None:
        self._service_client: DataLakeServiceClient | None = None

    def _get_service_client(self) -> DataLakeServiceClient:
        """Lazily build the DataLakeServiceClient."""
        if self._service_client is not None:
            return self._service_client

        account_url = f"https://{settings.onelake_account_name}.dfs.fabric.microsoft.com"

        if settings.azure_tenant_id and settings.azure_client_id and settings.azure_client_secret:
            credential: ClientSecretCredential | DefaultAzureCredential = ClientSecretCredential(
                tenant_id=settings.azure_tenant_id,
                client_id=settings.azure_client_id,
                client_secret=settings.azure_client_secret,
            )
        else:
            credential = DefaultAzureCredential()

        self._service_client = DataLakeServiceClient(account_url=account_url, credential=credential)
        return self._service_client

    def _get_filesystem_client(self):
        """Get the filesystem client for the configured workspace."""
        svc = self._get_service_client()
        filesystem_name = settings.onelake_filesystem or settings.fabric_workspace_id
        return svc.get_file_system_client(file_system=filesystem_name)

    def _lakehouse_path(self, table_name: str) -> str:
        """Build the Lakehouse table path."""
        return f"{settings.fabric_lakehouse_id}/Tables/{table_name}"

    def upload_json(self, table_name: str, filename: str, data: dict[str, Any] | list[dict[str, Any]]) -> str:
        """Upload a JSON file to a Lakehouse table directory.

        Args:
            table_name: Target Delta table name.
            filename: Name of the JSON file (e.g., 'CTR-ABC123.json').
            data: Data to serialize as JSON.

        Returns:
            The full OneLake path of the uploaded file.
        """
        fs_client = self._get_filesystem_client()
        dir_path = self._lakehouse_path(table_name)
        directory_client = fs_client.get_directory_client(dir_path)

        # Ensure the directory exists
        directory_client.create_directory()

        file_client = directory_client.get_file_client(filename)
        content = json.dumps(data, default=str).encode("utf-8")
        file_client.upload_data(content, overwrite=True)

        full_path = f"{dir_path}/{filename}"
        logger.info("Uploaded %s to OneLake: %s", filename, full_path)
        return full_path

    def download_json(self, table_name: str, filename: str) -> dict[str, Any] | list[dict[str, Any]]:
        """Download and parse a JSON file from a Lakehouse table directory."""
        fs_client = self._get_filesystem_client()
        dir_path = self._lakehouse_path(table_name)
        file_client = fs_client.get_file_client(f"{dir_path}/{filename}")

        download = file_client.download_file()
        content = download.readall().decode("utf-8")
        return json.loads(content)

    def list_files(self, table_name: str) -> list[str]:
        """List files in a Lakehouse table directory."""
        fs_client = self._get_filesystem_client()
        dir_path = self._lakehouse_path(table_name)
        paths = fs_client.get_paths(path=dir_path)
        return [p.name.split("/")[-1] for p in paths if not p.is_directory]

    def delete_file(self, table_name: str, filename: str) -> None:
        """Delete a file from a Lakehouse table directory."""
        fs_client = self._get_filesystem_client()
        dir_path = self._lakehouse_path(table_name)
        file_client = fs_client.get_file_client(f"{dir_path}/{filename}")
        file_client.delete_file()
        logger.info("Deleted %s from OneLake table %s", filename, table_name)
