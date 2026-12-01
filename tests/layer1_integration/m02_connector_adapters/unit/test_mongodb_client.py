"""Executable evidence for the scoped PyMongo Atlas metadata client."""

from __future__ import annotations

import pytest

from data_platform.layer1_integration.m02_connector_adapters.infrastructure import mongodb


class _Admin:
    def command(self, name: str) -> dict[str, object]:
        return {"ok": 1, "command": name}


class _Collection:
    def __init__(self, name: str) -> None:
        self._name = name

    def list_indexes(self) -> list[dict[str, object]]:
        return [{"name": f"{self._name}_id", "key": {"_id": 1}}]

    def find(self, _query: object, projection: object) -> _Cursor:
        assert projection == {"_id": 1}
        return _Cursor([{"_id": "order-1"}, {"_id": "order-2"}])


class _Cursor(list[dict[str, object]]):
    def sort(self, key: str, direction: int) -> _Cursor:
        assert (key, direction) == ("_id", 1)
        return self

    def limit(self, value: int) -> _Cursor:
        return _Cursor(self[:value])


class _Database:
    def list_collections(self) -> list[dict[str, object]]:
        return [
            {"name": "orders", "options": {"validator": {"status": {"$type": "string"}}}},
            {"name": "internal-log", "options": {}},
        ]

    def __getitem__(self, name: str) -> _Collection:
        return _Collection(name)


class _MongoClient:
    last_args: tuple[tuple[object, ...], dict[str, object]] | None = None

    def __init__(self, *args: object, **kwargs: object) -> None:
        type(self).last_args = (args, kwargs)
        self.admin = _Admin()
        self.closed = False

    def __getitem__(self, name: str) -> _Database:
        return _Database()

    def close(self) -> None:
        self.closed = True


def test_atlas_client_builds_tls_srv_connection_and_enforces_scope(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(mongodb, "MongoClient", _MongoClient)
    client = mongodb.PyMongoMetadataClient(
        srv_host="cluster0.example.mongodb.net",
        database="sales",
        username="reader",
        password="not-returned",  # noqa: S106
        auth_source="admin",
        include_collections=("orders",),
        exclude_collections=("internal-*",),
    )

    assert client.command("ping")["ok"] == 1
    assert client.list_database_names() == ["sales"]
    assert [item["name"] for item in client.list_collections("sales")] == ["orders"]
    assert client.list_collections("other") == []
    assert client.list_indexes("sales", "orders")[0]["name"] == "orders_id"
    assert client.sample_ids("sales", "orders", limit=1) == ["order-1"]
    assert client.sample_ids("other", "orders") == []
    assert _MongoClient.last_args is not None
    args, options = _MongoClient.last_args
    assert args == ("mongodb+srv://cluster0.example.mongodb.net",)
    assert options["tls"] is True
    assert options["username"] == "reader"
    client.close()


@pytest.mark.parametrize("host", ("mongodb+srv://cluster.example", "user@cluster.example"))
def test_atlas_client_rejects_uri_or_credentials_in_host(host: str) -> None:
    with pytest.raises(ValueError, match="credential-free"):
        mongodb.PyMongoMetadataClient(
            srv_host=host,
            database="sales",
            username="reader",
            password="secret",  # noqa: S106
            auth_source="admin",
        )
