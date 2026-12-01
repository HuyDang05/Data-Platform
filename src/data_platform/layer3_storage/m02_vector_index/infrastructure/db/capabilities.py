"""CP00 probe: PostgreSQL/pgvector version, types, HNSW, sparsevec, iterative scan, grants.

The probe never claims a capability from documentation; every flag comes from the live target.
Probe objects are created in a rolled-back transaction, so a probe leaves no state behind.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from sqlalchemy import Engine, text

from data_platform.layer3_storage.m02_vector_index.ports import CapabilityState

from .models import LAYER3_VECTOR_SCHEMA


def _version_tuple(value: str | None) -> tuple[int, ...]:
    if not value:
        return ()
    parts = []
    for item in value.split("."):
        digits = "".join(char for char in item if char.isdigit())
        parts.append(int(digits or 0))
    return tuple(parts)


@dataclass(frozen=True, slots=True)
class CapabilityReport:
    dialect: str
    server_version: str | None = None
    extension_available: bool = False
    extension_version: str | None = None
    vector_1024: bool = False
    cosine_operator: bool = False
    hnsw_cosine: bool = False
    sparsevec: bool = False
    sparsevec_nnz_1000: bool = False
    iterative_scan: bool = False
    schema_create_privilege: bool = False
    schema_migrated: bool = False
    errors: tuple[str, ...] = field(default=())

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    def state(self, *, hnsw_parity_gate_passed: bool = False) -> CapabilityState:
        if self.dialect != "postgresql" or not self.vector_1024 or not self.cosine_operator:
            return CapabilityState("UNAVAILABLE")
        if not self.schema_migrated:
            return CapabilityState("NOT_MIGRATED", pgvector_version=self.extension_version)
        mode = (
            "HNSW_STRICT_ITERATIVE"
            if self.hnsw_cosine and self.iterative_scan
            else "HNSW_BOUNDED_WITH_EXACT_FALLBACK"
            if self.hnsw_cosine
            else "EXACT"
        )
        return CapabilityState(
            "AVAILABLE",
            dense_mode=mode,  # type: ignore[arg-type]
            hnsw_parity_gate_passed=hnsw_parity_gate_passed and self.hnsw_cosine,
            sparsevec_enabled=self.sparsevec and self.sparsevec_nnz_1000,
            pgvector_version=self.extension_version,
        )


def probe_capabilities(engine: Engine) -> CapabilityReport:
    if engine.dialect.name != "postgresql":
        return CapabilityReport(engine.dialect.name)
    errors: list[str] = []
    values: dict[str, Any] = {"dialect": "postgresql"}
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            values["server_version"] = connection.execute(text("SHOW server_version")).scalar()
            available = connection.execute(
                text(
                    "SELECT default_version, installed_version FROM pg_available_extensions "
                    "WHERE name = 'vector'"
                )
            ).one_or_none()
            values["extension_available"] = available is not None
            values["extension_version"] = None if available is None else available[1]
            version = _version_tuple(values["extension_version"])
            values["schema_create_privilege"] = bool(
                connection.execute(
                    text(
                        "SELECT has_schema_privilege(current_user, :schema, 'CREATE') "
                        "FROM pg_namespace WHERE nspname = :schema"
                    ),
                    {"schema": LAYER3_VECTOR_SCHEMA},
                ).scalar()
            )
            values["schema_migrated"] = (
                connection.execute(
                    text("SELECT to_regclass(:name)"),
                    {"name": f"{LAYER3_VECTOR_SCHEMA}.m02_dense_vectors"},
                ).scalar()
                is not None
            )
            if values["extension_version"]:
                checks = {
                    "vector_1024": (
                        "SELECT array_length(('[' || array_to_string("
                        "array_fill(0.5::float4, ARRAY[1024]), ',') || ']')"
                        "::vector(1024)::real[], 1) = 1024"
                    ),
                    "cosine_operator": (
                        "SELECT abs(('[1,0]'::vector <=> '[0,1]'::vector) - 1) < 1e-6"
                    ),
                }
                for name, statement in checks.items():
                    try:
                        with connection.begin_nested():
                            values[name] = bool(connection.execute(text(statement)).scalar())
                    except Exception as error:
                        errors.append(f"{name}:{type(error).__name__}")
                try:
                    with connection.begin_nested():
                        connection.execute(
                            text("CREATE TEMP TABLE m02_probe (embedding vector(3))")
                        )
                        connection.execute(
                            text(
                                "CREATE INDEX ON m02_probe USING hnsw (embedding vector_cosine_ops)"
                            )
                        )
                        values["hnsw_cosine"] = True
                except Exception as error:
                    errors.append(f"hnsw_cosine:{type(error).__name__}")
                if version >= (0, 7):
                    try:
                        with connection.begin_nested():
                            nnz = connection.execute(
                                text(
                                    "SELECT '{1:1.5,3:2.5}/4000'::sparsevec IS NOT NULL, "
                                    # ``\:`` keeps SQLAlchemy from reading ':1' as a bind.
                                    "('{' || string_agg(i || '\\:1', ',') || '}/5000')::sparsevec "
                                    "IS NOT NULL FROM generate_series(1, 1000) i"
                                )
                            ).one()
                            values["sparsevec"] = bool(nnz[0])
                            values["sparsevec_nnz_1000"] = bool(nnz[1])
                    except Exception as error:
                        errors.append(f"sparsevec:{type(error).__name__}")
                if version >= (0, 8):
                    try:
                        with connection.begin_nested():
                            connection.execute(
                                text(
                                    "SELECT set_config('hnsw.iterative_scan', 'strict_order', true)"
                                )
                            )
                            values["iterative_scan"] = True
                    except Exception as error:
                        errors.append(f"iterative_scan:{type(error).__name__}")
        finally:
            transaction.rollback()
    return CapabilityReport(**values, errors=tuple(errors))


__all__ = ["CapabilityReport", "probe_capabilities"]
