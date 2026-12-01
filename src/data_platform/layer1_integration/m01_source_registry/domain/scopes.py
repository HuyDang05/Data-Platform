"""Framework-free immutable discovery/read scopes."""

from __future__ import annotations

import re
from dataclasses import dataclass
from fnmatch import translate

from data_platform.layer1_integration.m01_source_registry.domain.errors import validation_error


def _items(values: tuple[str, ...], field: str, *, required: bool = False) -> tuple[str, ...]:
    normalized = tuple(dict.fromkeys(value.strip() for value in values if value.strip()))
    if required and not normalized:
        raise validation_error("L1-INVALID-SCOPE", f"{field} must not be empty", field)
    return normalized


def _patterns(values: tuple[str, ...], field: str) -> tuple[str, ...]:
    normalized = _items(values, field)
    for pattern in normalized:
        try:
            re.compile(translate(pattern))
        except re.error as error:
            raise validation_error("L1-INVALID-SCOPE", "invalid pattern", field) from error
    return normalized


def _no_direct_contradiction(
    includes: tuple[str, ...], excludes: tuple[str, ...], field: str
) -> None:
    if set(includes).intersection(excludes):
        raise validation_error("L1-INVALID-SCOPE", "include and exclude contradict", field)


@dataclass(frozen=True, slots=True)
class PostgreSQLScope:
    include_schemas: tuple[str, ...]
    include_relations: tuple[str, ...] = ()
    exclude_relations: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        schemas = _items(self.include_schemas, "scope.include_schemas", required=True)
        includes = _patterns(self.include_relations, "scope.include_relations")
        excludes = _patterns(self.exclude_relations, "scope.exclude_relations")
        _no_direct_contradiction(includes, excludes, "scope.relations")
        object.__setattr__(self, "include_schemas", schemas)
        object.__setattr__(self, "include_relations", includes)
        object.__setattr__(self, "exclude_relations", excludes)


@dataclass(frozen=True, slots=True)
class MongoDBScope:
    database: str
    include_collections: tuple[str, ...] = ()
    exclude_collections: tuple[str, ...] = ()
    id_bson_type: str = "auto"

    def __post_init__(self) -> None:
        if not self.database.strip():
            raise validation_error("L1-INVALID-SCOPE", "database is required", "scope.database")
        includes = _patterns(self.include_collections, "scope.include_collections")
        excludes = _patterns(self.exclude_collections, "scope.exclude_collections")
        _no_direct_contradiction(includes, excludes, "scope.collections")
        if self.id_bson_type not in {"auto", "objectId", "string", "int", "long", "uuid"}:
            raise validation_error(
                "L1-INVALID-SCOPE", "unsupported MongoDB _id BSON type", "scope.id_bson_type"
            )
        object.__setattr__(self, "database", self.database.strip())
        object.__setattr__(self, "include_collections", includes)
        object.__setattr__(self, "exclude_collections", excludes)


@dataclass(frozen=True, slots=True)
class S3Scope:
    bucket: str
    prefixes: tuple[str, ...] = ()
    include_globs: tuple[str, ...] = ()
    exclude_globs: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.bucket.strip():
            raise validation_error("L1-INVALID-SCOPE", "bucket is required", "scope.bucket")
        includes = _patterns(self.include_globs, "scope.include_globs")
        excludes = _patterns(self.exclude_globs, "scope.exclude_globs")
        _no_direct_contradiction(includes, excludes, "scope.globs")
        object.__setattr__(self, "bucket", self.bucket.strip())
        object.__setattr__(self, "prefixes", _items(self.prefixes, "scope.prefixes"))
        object.__setattr__(self, "include_globs", includes)
        object.__setattr__(self, "exclude_globs", excludes)


@dataclass(frozen=True, slots=True)
class GoogleDriveScope:
    root_folder_ids: tuple[str, ...]
    include_mime_types: tuple[str, ...]
    include_shared_drives: bool
    recursive: bool = True
    include_shortcuts: bool = False
    max_depth: int = 20

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "root_folder_ids",
            _items(self.root_folder_ids, "scope.root_folder_ids", required=True),
        )
        object.__setattr__(
            self,
            "include_mime_types",
            _items(self.include_mime_types, "scope.include_mime_types", required=True),
        )
        if not 1 <= self.max_depth <= 100:
            raise validation_error(
                "L1-INVALID-SCOPE", "max_depth must be between 1 and 100", "scope.max_depth"
            )


@dataclass(frozen=True, slots=True)
class RestOpenApiScope:
    allow_methods: tuple[str, ...]
    allow_operations: tuple[str, ...]

    def __post_init__(self) -> None:
        methods = _items(self.allow_methods, "scope.allow_methods", required=True)
        if set(methods) - {"GET", "POST"}:
            raise validation_error(
                "L1-INVALID-SCOPE", "only GET and POST may be declared", "scope.allow_methods"
            )
        object.__setattr__(self, "allow_methods", methods)
        object.__setattr__(
            self,
            "allow_operations",
            _items(self.allow_operations, "scope.allow_operations", required=True),
        )


@dataclass(frozen=True, slots=True)
class McpServerScope:
    allow_resource_uri_patterns: tuple[str, ...] = ()
    allow_tool_names: tuple[str, ...] = ()
    allow_prompt_names: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "allow_resource_uri_patterns",
            _patterns(self.allow_resource_uri_patterns, "scope.allow_resource_uri_patterns"),
        )
        object.__setattr__(
            self, "allow_tool_names", _items(self.allow_tool_names, "scope.allow_tool_names")
        )
        object.__setattr__(
            self, "allow_prompt_names", _items(self.allow_prompt_names, "scope.allow_prompt_names")
        )


Scope = (
    PostgreSQLScope | MongoDBScope | S3Scope | GoogleDriveScope | RestOpenApiScope | McpServerScope
)
