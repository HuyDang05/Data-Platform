"""PyMongo-backed catalog client with bounded identity-only MongoDB sampling."""

from __future__ import annotations

from collections.abc import Mapping
from fnmatch import fnmatch
from typing import Any

from pymongo import MongoClient
from pymongo.server_api import ServerApi


class PyMongoMetadataClient:
    def __init__(
        self,
        *,
        srv_host: str,
        database: str,
        username: str,
        password: str,
        auth_source: str,
        include_collections: tuple[str, ...] = (),
        exclude_collections: tuple[str, ...] = (),
        timeout_ms: int = 10_000,
    ) -> None:
        if "://" in srv_host or "@" in srv_host:
            raise ValueError("srv_host must be a credential-free hostname")
        self._database = database
        self._include = include_collections
        self._exclude = exclude_collections
        self._client: MongoClient[Mapping[str, Any]] = MongoClient(
            f"mongodb+srv://{srv_host}",
            username=username,
            password=password,
            authSource=auth_source,
            tls=True,
            retryReads=True,
            serverSelectionTimeoutMS=timeout_ms,
            connectTimeoutMS=timeout_ms,
            socketTimeoutMS=timeout_ms,
            server_api=ServerApi("1"),
        )

    def command(self, name: str) -> Mapping[str, Any]:
        return self._client.admin.command(name)

    def list_database_names(self) -> list[str]:
        # The configured database is the approved discovery boundary. Validation still checks
        # connectivity through admin ping/hello, without enumerating unrelated databases.
        return [self._database]

    def list_collections(self, database: str) -> list[Mapping[str, Any]]:
        if database != self._database:
            return []
        values = list(self._client[database].list_collections())
        return [item for item in values if self._allowed(str(item.get("name", "")))]

    def list_indexes(self, database: str, collection: str) -> list[Mapping[str, Any]]:
        if database != self._database or not self._allowed(collection):
            return []
        return list(self._client[database][collection].list_indexes())

    def sample_ids(self, database: str, collection: str, limit: int = 32) -> list[object]:
        if database != self._database or not self._allowed(collection):
            return []
        bounded = max(1, min(limit, 32))
        cursor = (
            self._client[database][collection]
            .find({}, {"_id": 1})
            .sort("_id", 1)
            .limit(bounded)
        )
        return [document["_id"] for document in cursor if "_id" in document]

    def close(self) -> None:
        self._client.close()

    def _allowed(self, collection: str) -> bool:
        included = not self._include or any(fnmatch(collection, item) for item in self._include)
        excluded = any(fnmatch(collection, item) for item in self._exclude)
        return included and not excluded
