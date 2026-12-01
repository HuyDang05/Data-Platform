"""CP00 probe: real target type/cosine/HNSW/sparsevec/nnz/iterative-scan/privilege facts."""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine

from data_platform.layer3_storage.m02_vector_index.infrastructure.db.capabilities import (
    CapabilityReport,
    probe_capabilities,
)
from tests.layer3_storage.support.vector_index_support import postgres_url


@pytest.mark.integration
def test_non_postgres_targets_are_never_claimed_capable() -> None:
    report = probe_capabilities(create_engine("sqlite://"))
    assert report == CapabilityReport("sqlite")
    state = report.state(hnsw_parity_gate_passed=True)
    assert state.status == "UNAVAILABLE" and not state.ready
    assert state.selected_dense_mode("AUTO") == "EXACT"


@pytest.mark.integration
def test_capability_matrix_selects_modes_from_measured_facts_only() -> None:
    base = CapabilityReport("postgresql", "17", True, "0.8.0", True, True, schema_migrated=True)
    assert base.state().dense_mode == "EXACT"
    hnsw = CapabilityReport(
        "postgresql", "17", True, "0.7.4", True, True, hnsw_cosine=True, schema_migrated=True
    )
    assert hnsw.state().dense_mode == "HNSW_BOUNDED_WITH_EXACT_FALLBACK"
    assert hnsw.state().selected_dense_mode("AUTO") == "EXACT"  # parity gate not passed
    iterative = CapabilityReport(
        "postgresql",
        "17",
        True,
        "0.8.0",
        True,
        True,
        hnsw_cosine=True,
        sparsevec=True,
        sparsevec_nnz_1000=True,
        iterative_scan=True,
        schema_migrated=True,
    )
    state = iterative.state(hnsw_parity_gate_passed=True)
    assert state.selected_dense_mode("AUTO") == "HNSW_STRICT_ITERATIVE"
    assert state.sparsevec_enabled
    assert CapabilityReport("postgresql", "17", True, "0.8.0", True, True).state().status == (
        "NOT_MIGRATED"
    )


@pytest.mark.integration
def test_real_target_probe_records_versions_and_capabilities() -> None:
    url = postgres_url()
    if url is None:
        pytest.skip("BLOCKED: no disposable PostgreSQL/pgvector target (CP00)")
    report = probe_capabilities(create_engine(url, hide_parameters=True))
    assert report.dialect == "postgresql" and report.server_version
    assert report.extension_available, "pgvector is not available on the target"
    assert report.vector_1024 and report.cosine_operator
