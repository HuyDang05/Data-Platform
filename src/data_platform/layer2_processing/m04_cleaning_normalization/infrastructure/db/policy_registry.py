"""Append-only SQL policy registry with deterministic tenant-scoped resolution."""

from __future__ import annotations

import base64
import json
from collections.abc import Callable
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any, Literal

from sqlalchemy import delete, insert, select, update
from sqlalchemy.orm import Session

from data_platform.layer2_processing.m04_cleaning_normalization.domain.canonicalization import (
    checksum,
)
from data_platform.layer2_processing.m04_cleaning_normalization.domain.schema_drift import (
    ObservedFieldShape,
    SchemaBaseline,
    compare_baseline,
    observe_shapes,
)
from data_platform.layer2_processing.m04_cleaning_normalization.ports import PolicyAssignment
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    MappingPolicyV1,
    NormalizationPolicyV1,
)

from .models import (
    CANONICAL_SCHEMAS,
    DUPLICATE_GROUPS,
    POLICY_ASSIGNMENTS,
    POLICY_HISTORY,
    POLICY_VERSIONS,
    SCHEMA_BASELINE_CANDIDATES,
    SCHEMA_BASELINES,
    VALIDATION_OBSERVATIONS,
)

PolicyKind = Literal["NORMALIZATION", "MAPPING"]
PolicyModel = NormalizationPolicyV1 | MappingPolicyV1


class SqlPolicyRegistry:
    def __init__(self, session_factory: Callable[[], Session]) -> None:
        self._sessions = session_factory

    def create_draft(
        self,
        organization_id: str,
        kind: PolicyKind,
        policy: PolicyModel,
        *,
        created_by: str,
        change_reason: str,
    ) -> None:
        checksum_domain = (
            "L2-M04-NORMALIZATION-POLICY-V1"
            if kind == "NORMALIZATION"
            else "L2-M04-MAPPING-POLICY-V1"
        )
        policy_material = policy.model_dump(mode="json", exclude={"policy_checksum"})
        if checksum(checksum_domain, policy_material) != policy.policy_checksum:
            raise ValueError("L2-M04-POLICY-CHECKSUM-MISMATCH")
        identity = f"{kind}:{policy.policy_id}:{policy.policy_version}"
        body = {
            "kind": kind,
            "policy": policy.model_dump(mode="json"),
            "created_by": created_by,
            "change_reason": change_reason,
            "activated_at": None,
        }
        encoded = json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
        with self._sessions() as session, session.begin():
            exists = session.execute(
                select(POLICY_VERSIONS.c.identity).where(
                    POLICY_VERSIONS.c.organization_id == organization_id,
                    POLICY_VERSIONS.c.identity == identity,
                )
            ).first()
            if exists:
                raise ValueError("L2-M04-POLICY-VERSION-IMMUTABLE")
            session.execute(
                insert(POLICY_VERSIONS).values(
                    organization_id=organization_id,
                    identity=identity,
                    state="DRAFT",
                    checksum=policy.policy_checksum,
                    revision=0,
                    created_at=datetime.now(UTC),
                    safe_payload=encoded,
                )
            )
            if kind == "MAPPING" and isinstance(policy, MappingPolicyV1):
                self._ensure_canonical_schema(session, organization_id, policy)
            self._history(session, organization_id, identity, "CREATED", encoded)

    def list_policies(self, organization_id: str) -> list[dict[str, Any]]:
        with self._sessions() as session:
            rows = (
                session.execute(
                    select(POLICY_VERSIONS).where(
                        POLICY_VERSIONS.c.organization_id == organization_id
                    )
                )
                .mappings()
                .all()
            )
        return [
            {
                "identity": row["identity"],
                "state": row["state"],
                "checksum": row["checksum"],
                "revision": row["revision"],
                "created_at": row["created_at"],
                **{
                    key: value
                    for key, value in json.loads(bytes(row["safe_payload"])).items()
                    if key in {"kind", "created_by", "change_reason", "activated_at"}
                },
                **self._schema_projection(bytes(row["safe_payload"])),
            }
            for row in rows
        ]

    def list_assignments(self, organization_id: str) -> list[dict[str, Any]]:
        with self._sessions() as session:
            rows = (
                session.execute(
                    select(POLICY_ASSIGNMENTS).where(
                        POLICY_ASSIGNMENTS.c.organization_id == organization_id,
                        POLICY_ASSIGNMENTS.c.state == "ACTIVE",
                    )
                )
                .mappings()
                .all()
            )
        return [
            {"assignment_id": row["identity"], **json.loads(bytes(row["safe_payload"]))}
            for row in rows
        ]

    def list_baselines(self, organization_id: str) -> list[dict[str, Any]]:
        with self._sessions() as session:
            rows = (
                session.execute(
                    select(SCHEMA_BASELINES).where(
                        SCHEMA_BASELINES.c.organization_id == organization_id
                    )
                )
                .mappings()
                .all()
            )
            candidates = (
                session.execute(
                    select(SCHEMA_BASELINE_CANDIDATES).where(
                        SCHEMA_BASELINE_CANDIDATES.c.organization_id == organization_id
                    )
                )
                .mappings()
                .all()
            )
        return [
            {
                "baseline_id": row["identity"],
                "state": row["state"],
                "checksum": row["checksum"],
                "candidate": False,
            }
            for row in rows
        ] + [
            {
                "baseline_id": row["identity"],
                "state": row["state"],
                "checksum": row["checksum"],
                "candidate": True,
            }
            for row in candidates
        ]

    @staticmethod
    def _observation_cursor(identity: str) -> str:
        return base64.urlsafe_b64encode(identity.encode()).decode().rstrip("=")

    @staticmethod
    def _decode_observation_cursor(cursor: str) -> str:
        try:
            padded = cursor + "=" * (-len(cursor) % 4)
            identity = base64.urlsafe_b64decode(padded).decode()
        except (ValueError, UnicodeDecodeError) as error:
            raise ValueError("L2-M04-OBSERVATION-CURSOR-INVALID") from error
        if not identity:
            raise ValueError("L2-M04-OBSERVATION-CURSOR-INVALID")
        return identity

    def list_observations(
        self,
        organization_id: str,
        *,
        cursor: str | None = None,
        limit: int = 50,
        run_id: str | None = None,
        source_id: str | None = None,
        asset_id: str | None = None,
        severity: str | None = None,
    ) -> tuple[list[dict[str, Any]], str | None]:
        bounded = max(1, min(limit, 200))
        statement = select(VALIDATION_OBSERVATIONS).where(
            VALIDATION_OBSERVATIONS.c.organization_id == organization_id
        )
        for column, value in (
            (VALIDATION_OBSERVATIONS.c.run_id, run_id),
            (VALIDATION_OBSERVATIONS.c.source_id, source_id),
            (VALIDATION_OBSERVATIONS.c.asset_id, asset_id),
            (VALIDATION_OBSERVATIONS.c.severity, severity),
        ):
            if value is not None:
                statement = statement.where(column == value)
        if cursor is not None:
            statement = statement.where(
                VALIDATION_OBSERVATIONS.c.identity > self._decode_observation_cursor(cursor)
            )
        with self._sessions() as session:
            rows = (
                session.execute(
                    statement.order_by(VALIDATION_OBSERVATIONS.c.identity).limit(bounded + 1)
                )
                .mappings()
                .all()
            )
        has_more = len(rows) > bounded
        rows = rows[:bounded]
        items = [
            {
                "observation_id": row["identity"],
                "run_id": row["run_id"],
                "source_id": row["source_id"],
                "asset_id": row["asset_id"],
                **{
                    key: value
                    for key, value in json.loads(bytes(row["safe_payload"])).items()
                    if key
                    in {
                        "code",
                        "severity",
                        "review_required",
                        "source_path",
                        "expected_type",
                        "observed_type",
                        "affected_count",
                        "evidence_checksum",
                        "observation_checksum",
                    }
                },
            }
            for row in rows
        ]
        next_cursor = (
            self._observation_cursor(str(rows[-1]["identity"])) if has_more and rows else None
        )
        return items, next_cursor

    def delete_observations(self, organization_id: str, run_ids: tuple[str, ...]) -> int:
        if not run_ids:
            return 0
        with self._sessions() as session, session.begin():
            result = session.execute(
                delete(VALIDATION_OBSERVATIONS).where(
                    VALIDATION_OBSERVATIONS.c.organization_id == organization_id,
                    VALIDATION_OBSERVATIONS.c.run_id.in_(run_ids),
                )
            )
            return int(getattr(result, "rowcount", 0) or 0)

    def list_duplicate_groups(self, organization_id: str) -> list[dict[str, Any]]:
        with self._sessions() as session:
            rows = (
                session.execute(
                    select(DUPLICATE_GROUPS).where(
                        DUPLICATE_GROUPS.c.organization_id == organization_id
                    )
                )
                .mappings()
                .all()
            )
        return [
            {
                "group_id": row["identity"],
                "state": row["state"],
                "checksum": row["checksum"],
                "member_count": len(json.loads(bytes(row["safe_payload"]))["member_ids"]),
            }
            for row in rows
        ]

    def record_schema_observation(
        self,
        organization_id: str,
        run_id: str,
        source_id: str,
        asset_id: str,
        records: tuple[dict[str, str], ...],
    ) -> str | None:
        current = observe_shapes(records)
        if not current:
            return None
        baseline: SchemaBaseline | None = None
        with self._sessions() as session, session.begin():
            rows = (
                session.execute(
                    select(SCHEMA_BASELINES).where(
                        SCHEMA_BASELINES.c.organization_id == organization_id,
                        SCHEMA_BASELINES.c.state == "ACTIVE",
                    )
                )
                .mappings()
                .all()
            )
            for row in rows:
                body = json.loads(bytes(row["safe_payload"]))
                if body.get("source_id") == source_id and body.get("asset_id") == asset_id:
                    baseline = SchemaBaseline(
                        baseline_id=row["identity"],
                        version=int(body.get("version", 1)),
                        fields=tuple(
                            ObservedFieldShape(
                                source_path=item["source_path"],
                                observed_types=tuple(item["observed_types"]),
                                occurrence_count=int(item["occurrence_count"]),
                            )
                            for item in body["fields"]
                        ),
                        checksum=row["checksum"],
                    )
                    break
            candidate = compare_baseline(baseline, current, observation_count=len(records))
            if baseline is not None and not candidate.findings:
                return None
            payload = {
                "source_id": source_id,
                "asset_id": asset_id,
                "version": 1 if baseline is None else baseline.version + 1,
                "predecessor_baseline_id": candidate.predecessor_baseline_id,
                "fields": [asdict(item) for item in candidate.fields],
                "findings": [asdict(item) for item in candidate.findings],
            }
            exists = session.execute(
                select(SCHEMA_BASELINE_CANDIDATES.c.identity).where(
                    SCHEMA_BASELINE_CANDIDATES.c.organization_id == organization_id,
                    SCHEMA_BASELINE_CANDIDATES.c.identity == candidate.candidate_id,
                )
            ).first()
            if exists is None:
                session.execute(
                    insert(SCHEMA_BASELINE_CANDIDATES).values(
                        organization_id=organization_id,
                        identity=candidate.candidate_id,
                        state="CANDIDATE",
                        checksum=candidate.checksum,
                        revision=0,
                        created_at=datetime.now(UTC),
                        safe_payload=json.dumps(
                            payload, sort_keys=True, separators=(",", ":")
                        ).encode(),
                    )
                )
            for finding in candidate.findings:
                material = {
                    "candidate": candidate.candidate_id,
                    "run_id": run_id,
                    "source_id": source_id,
                    "asset_id": asset_id,
                    "path": finding.source_path,
                    "code": finding.code,
                    "expected": finding.expected_types,
                    "observed": finding.observed_types,
                }
                observation_id = checksum("L2-M04-DRIFT-OBSERVATION-ID-V1", material)
                observation = {
                    "schema_version": "1.0",
                    "message_type": "VALIDATION_OBSERVATION",
                    "observation_id": observation_id,
                    "run_id": run_id,
                    "source_id": source_id,
                    "asset_id": asset_id,
                    "code": finding.code,
                    "severity": "WARNING",
                    "review_required": True,
                    "source_path": finding.source_path,
                    "expected_type": "|".join(finding.expected_types) or None,
                    "observed_type": "|".join(finding.observed_types) or None,
                    "affected_count": 1,
                    "evidence_checksum": candidate.checksum,
                    "observation_checksum": checksum("L2-M04-DRIFT-OBSERVATION-V1", material),
                }
                observation_body = json.dumps(
                    observation, sort_keys=True, separators=(",", ":")
                ).encode()
                observation_exists = session.execute(
                    select(VALIDATION_OBSERVATIONS.c.identity).where(
                        VALIDATION_OBSERVATIONS.c.organization_id == organization_id,
                        VALIDATION_OBSERVATIONS.c.identity == observation_id,
                    )
                ).first()
                if observation_exists is None:
                    session.execute(
                        insert(VALIDATION_OBSERVATIONS).values(
                            organization_id=organization_id,
                            identity=observation_id,
                            run_id=run_id,
                            source_id=source_id,
                            asset_id=asset_id,
                            severity=observation["severity"],
                            state="ACTIVE",
                            checksum=observation["observation_checksum"],
                            revision=0,
                            created_at=datetime.now(UTC),
                            safe_payload=observation_body,
                        )
                    )
        return candidate.candidate_id

    def decide_baseline(self, organization_id: str, baseline_id: str, action: str) -> None:
        if action not in {"accept", "reject"}:
            raise ValueError("L2-M04-BASELINE-ACTION-INVALID")
        with self._sessions() as session, session.begin():
            candidate = (
                session.execute(
                    select(SCHEMA_BASELINE_CANDIDATES).where(
                        SCHEMA_BASELINE_CANDIDATES.c.organization_id == organization_id,
                        SCHEMA_BASELINE_CANDIDATES.c.identity == baseline_id,
                        SCHEMA_BASELINE_CANDIDATES.c.state == "CANDIDATE",
                    )
                )
                .mappings()
                .first()
            )
            if candidate is None:
                raise ValueError("L2-M04-BASELINE-CANDIDATE-NOT-FOUND")
            if action == "accept":
                active = session.execute(
                    select(SCHEMA_BASELINES.c.identity).where(
                        SCHEMA_BASELINES.c.organization_id == organization_id,
                        SCHEMA_BASELINES.c.identity == baseline_id,
                    )
                ).first()
                if active is None:
                    session.execute(
                        insert(SCHEMA_BASELINES).values(
                            organization_id=organization_id,
                            identity=baseline_id,
                            session_id=candidate["session_id"],
                            state="ACTIVE",
                            checksum=candidate["checksum"],
                            revision=0,
                            created_at=datetime.now(UTC),
                            safe_payload=candidate["safe_payload"],
                        )
                    )
            result = session.execute(
                update(SCHEMA_BASELINE_CANDIDATES)
                .where(
                    SCHEMA_BASELINE_CANDIDATES.c.organization_id == organization_id,
                    SCHEMA_BASELINE_CANDIDATES.c.identity == baseline_id,
                    SCHEMA_BASELINE_CANDIDATES.c.state == "CANDIDATE",
                )
                .values(state="ACCEPTED" if action == "accept" else "REJECTED")
            )
            if getattr(result, "rowcount", 0) != 1:
                raise ValueError("L2-M04-BASELINE-CANDIDATE-NOT-FOUND")

    def activate(
        self, organization_id: str, kind: PolicyKind, policy_id: str, version: str
    ) -> None:
        identity = f"{kind}:{policy_id}:{version}"
        with self._sessions() as session, session.begin():
            row = (
                session.execute(
                    select(POLICY_VERSIONS).where(
                        POLICY_VERSIONS.c.organization_id == organization_id,
                        POLICY_VERSIONS.c.identity == identity,
                    )
                )
                .mappings()
                .first()
            )
            if row is None:
                raise ValueError("L2-M04-POLICY-NOT-FOUND")
            if row["state"] == "RETIRED":
                raise ValueError("L2-M04-POLICY-RETIRED")
            body = json.loads(bytes(row["safe_payload"]))
            body["activated_at"] = datetime.now(UTC).isoformat()
            activated_payload = json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
            session.execute(
                update(POLICY_VERSIONS)
                .where(
                    POLICY_VERSIONS.c.organization_id == organization_id,
                    POLICY_VERSIONS.c.identity == identity,
                )
                .values(
                    state="ACTIVE",
                    revision=int(row["revision"]) + 1,
                    safe_payload=activated_payload,
                )
            )
            if kind == "MAPPING":
                mapping = MappingPolicyV1.model_validate(body["policy"])
                schema_result = session.execute(
                    update(CANONICAL_SCHEMAS)
                    .where(
                        CANONICAL_SCHEMAS.c.organization_id == organization_id,
                        CANONICAL_SCHEMAS.c.identity
                        == f"{mapping.canonical_schema_id}:{mapping.canonical_schema_version}",
                    )
                    .values(state="ACTIVE")
                )
                if getattr(schema_result, "rowcount", 0) != 1:
                    raise ValueError("L2-M04-CANONICAL-SCHEMA-NOT-FOUND")
            self._history(session, organization_id, identity, "ACTIVATED", activated_payload)

    @staticmethod
    def _schema_projection(payload: bytes) -> dict[str, str]:
        body = json.loads(payload)
        policy = body.get("policy", {})
        if body.get("kind") != "MAPPING":
            return {}
        return {
            "canonical_schema_id": str(policy.get("canonical_schema_id", "")),
            "canonical_schema_version": str(policy.get("canonical_schema_version", "")),
        }

    @staticmethod
    def _ensure_canonical_schema(
        session: Session, organization_id: str, mapping: MappingPolicyV1
    ) -> None:
        identity = f"{mapping.canonical_schema_id}:{mapping.canonical_schema_version}"
        schema = {
            "schema_id": mapping.canonical_schema_id,
            "schema_version": mapping.canonical_schema_version,
            "record_category": mapping.input_kind.value,
            "fields": [
                {
                    "canonical_path": rule.canonical_path,
                    "target_kind": rule.target_kind,
                    "required": rule.required,
                    "nullable": rule.null_options.allow_null,
                    "duplicate_key_role": rule.duplicate_key_options.participates,
                    "source_evidence_required": True,
                }
                for rule in mapping.rules
            ],
        }
        encoded = json.dumps(schema, sort_keys=True, separators=(",", ":")).encode()
        schema_checksum = checksum("L2-M04-CANONICAL-SCHEMA-V1", schema)
        existing = (
            session.execute(
                select(CANONICAL_SCHEMAS).where(
                    CANONICAL_SCHEMAS.c.organization_id == organization_id,
                    CANONICAL_SCHEMAS.c.identity == identity,
                )
            )
            .mappings()
            .first()
        )
        if existing is None:
            session.execute(
                insert(CANONICAL_SCHEMAS).values(
                    organization_id=organization_id,
                    identity=identity,
                    state="DRAFT",
                    checksum=schema_checksum,
                    revision=0,
                    created_at=datetime.now(UTC),
                    safe_payload=encoded,
                )
            )
        elif existing["checksum"] != schema_checksum:
            raise ValueError("L2-M04-CANONICAL-SCHEMA-VERSION-IMMUTABLE")

    def assign(self, organization_id: str, **assignment: str) -> str:
        required = {
            "workflow_policy_id",
            "workflow_policy_version",
            "source_id",
            "asset_id",
            "input_kind",
            "normalization_policy_id",
            "normalization_policy_version",
            "mapping_policy_id",
            "mapping_policy_version",
        }
        if set(assignment) != required:
            raise ValueError("L2-M04-POLICY-ASSIGNMENT-INVALID")
        identity = checksum("L2-M04-POLICY-ASSIGNMENT-V1", assignment)
        encoded = json.dumps(assignment, sort_keys=True, separators=(",", ":")).encode()
        with self._sessions() as session, session.begin():
            session.execute(
                insert(POLICY_ASSIGNMENTS).values(
                    organization_id=organization_id,
                    identity=identity,
                    state="ACTIVE",
                    checksum=checksum("L2-M04-POLICY-ASSIGNMENT-CONTENT-V1", assignment),
                    revision=0,
                    created_at=datetime.now(UTC),
                    safe_payload=encoded,
                )
            )
        return identity

    def resolve(
        self,
        organization_id: str,
        workflow_policy_id: str,
        workflow_policy_version: str,
        source_id: str,
        asset_id: str,
        input_kind: str,
        *,
        asset_name: str | None = None,
    ) -> PolicyAssignment:
        # Governed SQL assignments are scoped by source/asset identity only;
        # the provider asset name is a development-catalog convenience.
        del asset_name
        with self._sessions() as session:
            rows = (
                session.execute(
                    select(POLICY_ASSIGNMENTS).where(
                        POLICY_ASSIGNMENTS.c.organization_id == organization_id,
                        POLICY_ASSIGNMENTS.c.state == "ACTIVE",
                    )
                )
                .mappings()
                .all()
            )
            candidates: list[tuple[int, dict[str, str]]] = []
            for row in rows:
                item: dict[str, str] = json.loads(bytes(row["safe_payload"]))
                if (
                    item["workflow_policy_id"] != workflow_policy_id
                    or item["workflow_policy_version"] != workflow_policy_version
                    or item["input_kind"] != input_kind
                ):
                    continue
                scope = (item["source_id"], item["asset_id"])
                priority = {(source_id, asset_id): 0, (source_id, "*"): 1, ("*", "*"): 2}.get(scope)
                if priority is not None:
                    candidates.append((priority, item))
            if not candidates:
                raise ValueError("L2-M04-POLICY-ASSIGNMENT-NOT-FOUND")
            selected = min(candidates, key=lambda value: value[0])[1]
            normalization = self._load(
                session,
                organization_id,
                "NORMALIZATION",
                selected["normalization_policy_id"],
                selected["normalization_policy_version"],
            )
            mapping = self._load(
                session,
                organization_id,
                "MAPPING",
                selected["mapping_policy_id"],
                selected["mapping_policy_version"],
            )
            if not isinstance(normalization, NormalizationPolicyV1) or not isinstance(
                mapping, MappingPolicyV1
            ):
                raise ValueError("L2-M04-POLICY-TYPE-MISMATCH")
            return PolicyAssignment(normalization, mapping)

    @staticmethod
    def _load(
        session: Session,
        organization_id: str,
        kind: PolicyKind,
        policy_id: str,
        version: str,
    ) -> PolicyModel:
        identity = f"{kind}:{policy_id}:{version}"
        row = (
            session.execute(
                select(POLICY_VERSIONS).where(
                    POLICY_VERSIONS.c.organization_id == organization_id,
                    POLICY_VERSIONS.c.identity == identity,
                    POLICY_VERSIONS.c.state == "ACTIVE",
                )
            )
            .mappings()
            .first()
        )
        if row is None:
            raise ValueError("L2-M04-ACTIVE-POLICY-NOT-FOUND")
        payload: dict[str, Any] = json.loads(bytes(row["safe_payload"]))["policy"]
        model = NormalizationPolicyV1 if kind == "NORMALIZATION" else MappingPolicyV1
        return model.model_validate(payload)

    @staticmethod
    def _history(
        session: Session,
        organization_id: str,
        policy_identity: str,
        action: str,
        payload: bytes,
    ) -> None:
        identity = checksum(
            "L2-M04-POLICY-HISTORY-V1",
            {"policy": policy_identity, "action": action, "payload": payload.hex()},
        )
        session.execute(
            insert(POLICY_HISTORY).values(
                organization_id=organization_id,
                identity=identity,
                state=action,
                checksum=checksum("L2-M04-POLICY-HISTORY-CONTENT-V1", payload.hex()),
                revision=0,
                created_at=datetime.now(UTC),
                safe_payload=payload,
            )
        )


__all__ = ["PolicyKind", "SqlPolicyRegistry"]
