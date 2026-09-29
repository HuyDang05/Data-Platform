"""HTTP quality-report summary. Counts and refs only; no customer field values."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal, Self
from uuid import UUID

from pydantic import Field

from data_platform.layer2.contracts.v1.common import StrictLayer2V1Contract
from data_platform.layer2.domain.run_states import DatasetDisposition
from data_platform.shared.kernel.mapping import as_int, as_str_int_map

FORBIDDEN_QUALITY_SUMMARY_FIELDS = frozenset(
    {
        "payload",
        "event",
        "secret_ref",
        "raw_reference",
        "credential",
        "password",
        "api_key",
        "token",
        "bearer",
        "records",
        "rows",
        "normalized_records",
        "source_rows",
        "email",
        "phone",
        "name",
        "dsn",
        "connection_string",
    }
)


class QualityReportSummaryView(StrictLayer2V1Contract):
    schema_version: Literal["1.0"] = "1.0"
    run_id: UUID
    dataset_disposition: DatasetDisposition
    accepted_count: int = Field(ge=0)
    warning_count: int = Field(ge=0)
    quarantined_count: int = Field(ge=0)
    duplicate_count: int = Field(ge=0)
    policy_version: str
    issue_counts_by_rule: dict[str, int] | None = None
    quality_report_ref: str | None = None
    correlation_id: UUID

    @classmethod
    def from_stored(
        cls,
        *,
        run: Mapping[str, object],
        report: Mapping[str, object],
        quality_report_ref: str | None,
    ) -> Self:
        return cls.model_validate(
            {
                "run_id": run["run_id"],
                "dataset_disposition": DatasetDisposition(str(report["dataset_disposition"])),
                "accepted_count": as_int(report["accepted_count"]),
                "warning_count": as_int(report["warning_count"]),
                "quarantined_count": as_int(report["quarantined_count"]),
                "duplicate_count": as_int(report["duplicate_count"]),
                "policy_version": str(report["policy_version"]),
                "issue_counts_by_rule": as_str_int_map(report.get("issue_counts_by_rule")),
                "quality_report_ref": quality_report_ref,
                "correlation_id": run["correlation_id"],
            }
        )
