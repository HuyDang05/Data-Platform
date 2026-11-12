"""Append-only M05 policy, schema-assignment and segment-promotion catalog."""

from dataclasses import dataclass
from datetime import UTC, datetime
from math import sqrt
from typing import Any

from data_platform.layer2.entity_resolution.domain import digest
from data_platform.layer2.entity_resolution.infrastructure.gold_evaluator import (
    DeterministicGoldEvaluator,
)
from data_platform.layer2.entity_resolution.public.v1 import (
    EntityResolutionEvaluationV1,
    EntityResolutionPolicyV1,
    EntitySchemaAssignmentV1,
    EntityType,
    FixtureRole,
    GoldFixtureVersionV1,
    PromotionDecision,
    ResolutionFieldBindingV1,
    ResolutionFieldRole,
    ResolutionPolicyRecordV1,
    ResolutionPolicyState,
    SegmentPromotionV1,
)


@dataclass(frozen=True, slots=True)
class ResolvedResolutionPolicy:
    policy: EntityResolutionPolicyV1
    record: ResolutionPolicyRecordV1
    schema: EntitySchemaAssignmentV1
    promotion: SegmentPromotionV1 | None

    @property
    def auto_link_enabled(self) -> bool:
        return (
            self.policy.auto_link_enabled
            and self.record.state == ResolutionPolicyState.AUTO_LINK_PROMOTED
            and self.promotion is not None
            and self.promotion.state == "PROMOTED"
            and self.promotion.policy_checksum == self.policy.policy_checksum
        )


class InMemoryPolicyCatalog:
    def __init__(self) -> None:
        self.assignments: dict[tuple[str, str, str], EntityResolutionPolicyV1] = {}
        self.policies: dict[
            tuple[str, str], tuple[ResolutionPolicyRecordV1, EntityResolutionPolicyV1]
        ] = {}
        self.schema_assignments: dict[tuple[str, str], EntitySchemaAssignmentV1] = {}
        self.promotions: dict[tuple[str, str, str], SegmentPromotionV1] = {}
        self.evaluations: dict[tuple[str, str], dict[str, Any]] = {}
        self.gold_fixtures: dict[tuple[str, str], tuple[GoldFixtureVersionV1, dict[str, Any]]] = {}

    def assign(
        self,
        organization_id: str,
        input_root: str,
        segment_id: str,
        policy: EntityResolutionPolicyV1,
    ) -> None:
        key = (organization_id, input_root, segment_id)
        existing = self.assignments.get(key)
        if existing is not None and existing != policy:
            raise ValueError("policy assignment is immutable")
        self.assignments[key] = policy

    def resolve(
        self, organization_id: str, input_root: str, segment_id: str
    ) -> EntityResolutionPolicyV1:
        try:
            return self.assignments[(organization_id, input_root, segment_id)]
        except KeyError as error:
            raise ValueError("L2-M05-POLICY-NOT-FOUND") from error

    def register_policy(
        self,
        organization_id: str,
        record: ResolutionPolicyRecordV1,
        policy: EntityResolutionPolicyV1,
    ) -> None:
        if record.policy_checksum != policy.policy_checksum:
            raise ValueError("L2-M05-POLICY-CHECKSUM-MISMATCH")
        key = (organization_id, record.identity)
        existing = self.policies.get(key)
        if existing is not None and existing != (record, policy):
            raise ValueError("policy version is immutable")
        self.policies[key] = (record, policy)

    def register_schema_assignment(
        self, organization_id: str, assignment: EntitySchemaAssignmentV1
    ) -> None:
        if assignment.resolution_policy_id is not None and not any(
            owner == organization_id
            and record.policy_id == assignment.resolution_policy_id
            and record.policy_version == assignment.resolution_policy_version
            for (owner, _), (record, _) in self.policies.items()
        ):
            raise ValueError("L2-M05-ASSIGNMENT-POLICY-NOT-FOUND")
        key = (organization_id, assignment.assignment_id)
        existing = self.schema_assignments.get(key)
        if existing is not None and existing != assignment:
            raise ValueError("schema assignment is immutable")
        self.schema_assignments[key] = assignment

    def activate_policy(
        self, organization_id: str, policy_id: str, policy_version: str
    ) -> ResolutionPolicyRecordV1:
        matches = [
            value
            for (owner, _), value in self.policies.items()
            if owner == organization_id
            and value[0].policy_id == policy_id
            and value[0].policy_version == policy_version
        ]
        if not matches:
            raise ValueError("L2-M05-POLICY-NOT-FOUND")
        prior, policy = matches[-1]
        if prior.state not in {ResolutionPolicyState.DRAFT, ResolutionPolicyState.CALIBRATING}:
            raise ValueError("L2-M05-POLICY-ACTIVATION-STATE-INVALID")
        data = prior.model_dump(
            mode="python", exclude={"identity", "state", "predecessor_checksum"}
        )
        active = ResolutionPolicyRecordV1(
            **data,
            identity=digest("resolution-policy-activation", [prior.identity, "REVIEW_ONLY"]),
            state=ResolutionPolicyState.REVIEW_ONLY,
            predecessor_checksum=prior.policy_checksum,
        )
        self.register_policy(organization_id, active, policy)
        return active

    def record_evaluation(
        self, organization_id: str, evaluation_checksum: str, payload: dict[str, Any]
    ) -> None:
        self.evaluations[(organization_id, evaluation_checksum)] = dict(payload)

    def register_gold_fixture(
        self,
        organization_id: str,
        fixture: GoldFixtureVersionV1,
        labels: dict[str, Any],
    ) -> None:
        if digest("gold-fixture-labels", labels) != fixture.fixture_checksum:
            raise ValueError("L2-M05-GOLD-FIXTURE-CHECKSUM-MISMATCH")
        key = (organization_id, fixture.fixture_checksum)
        value = (fixture, dict(labels))
        existing = self.gold_fixtures.get(key)
        if existing is not None and existing != value:
            raise ValueError("gold fixture version is immutable")
        self.gold_fixtures[key] = value

    def list_gold_fixtures(self, organization_id: str) -> list[dict[str, Any]]:
        return [
            {**fixture.model_dump(mode="json"), "labels": labels}
            for (owner, _), (fixture, labels) in sorted(self.gold_fixtures.items())
            if owner == organization_id
        ]

    def promote(self, organization_id: str, promotion: SegmentPromotionV1) -> None:
        evaluation = self.evaluations.get((organization_id, promotion.evaluation_checksum))
        if promotion.state == "PROMOTED" and (
            evaluation is None
            or not evaluation.get("sample_sufficient")
            or evaluation.get("promotion_decision") != "PROMOTE_AUTO_LINK"
        ):
            raise ValueError("L2-M05-PROMOTION-EVIDENCE-NOT-SATISFIED")
        policy_entry = next(
            (
                value
                for (owner, _), value in reversed(tuple(self.policies.items()))
                if owner == organization_id
                and value[0].policy_checksum == promotion.policy_checksum
            ),
            None,
        )
        if policy_entry is None:
            raise ValueError("L2-M05-PROMOTION-POLICY-NOT-FOUND")
        record, policy = policy_entry
        if promotion.state == "PROMOTED" and not policy.auto_link_enabled:
            raise ValueError("L2-M05-PROMOTION-POLICY-AUTO-LINK-DISABLED")
        key = (organization_id, promotion.segment_id, promotion.policy_checksum)
        existing = self.promotions.get(key)
        if existing is not None and existing != promotion:
            raise ValueError("segment promotion is immutable")
        self.promotions[key] = promotion
        if (
            promotion.state == "PROMOTED"
            and record.state != ResolutionPolicyState.AUTO_LINK_PROMOTED
        ):
            record_data = record.model_dump(
                mode="python", exclude={"identity", "state", "predecessor_checksum"}
            )
            promoted_record = ResolutionPolicyRecordV1.model_validate(
                {
                    **record_data,
                    "identity": digest(
                        "resolution-policy-promotion",
                        [record.identity, promotion.segment_id, promotion.evaluation_checksum],
                    ),
                    "state": ResolutionPolicyState.AUTO_LINK_PROMOTED,
                    "predecessor_checksum": record.policy_checksum,
                }
            )
            self.register_policy(organization_id, promoted_record, policy)

    def evaluate_policy(
        self, organization_id: str, payload: dict[str, Any]
    ) -> EntityResolutionEvaluationV1:
        policy_checksum = str(payload["policy_checksum"])
        policy = next(
            (
                policy
                for (owner, _), (_, policy) in self.policies.items()
                if owner == organization_id and policy.policy_checksum == policy_checksum
            ),
            None,
        )
        if policy is None:
            raise ValueError("L2-M05-EVALUATION-POLICY-NOT-FOUND")
        calibration_fixture = self.gold_fixtures.get(
            (organization_id, str(payload["calibration_fixture_checksum"]))
        )
        held_out_fixture = self.gold_fixtures.get(
            (organization_id, str(payload["held_out_fixture_checksum"]))
        )
        if (
            calibration_fixture is None
            or held_out_fixture is None
            or calibration_fixture[0].role != FixtureRole.CALIBRATION
            or held_out_fixture[0].role != FixtureRole.HELD_OUT
        ):
            raise ValueError("L2-M05-EVALUATION-GOLD-FIXTURE-NOT-REGISTERED")

        def pairs(name: str) -> set[tuple[str, str]]:
            result: set[tuple[str, str]] = set()
            for item in payload.get(name, []):
                left, right = sorted((str(item[0]), str(item[1])))
                result.add((left, right))
            return result

        calibration = {str(item) for item in payload.get("calibration_cluster_ids", [])}
        held_out = {str(item) for item in payload.get("held_out_cluster_ids", [])}
        if calibration != set(calibration_fixture[0].entity_cluster_ids) or held_out != set(
            held_out_fixture[0].entity_cluster_ids
        ):
            raise ValueError("L2-M05-EVALUATION-FIXTURE-BINDING-MISMATCH")
        positive, negative = pairs("positive_pairs"), pairs("negative_pairs")
        if (
            len(positive) != held_out_fixture[0].positive_pair_count
            or len(negative) != held_out_fixture[0].negative_pair_count
        ):
            raise ValueError("L2-M05-EVALUATION-FIXTURE-COUNT-MISMATCH")
        predicted, candidates = pairs("predicted_links"), pairs("candidates")
        metrics = DeterministicGoldEvaluator().evaluate(
            calibration, held_out, positive, negative, predicted, candidates
        )
        precision_denominator = metrics.tp + metrics.fp
        if precision_denominator:
            proportion = metrics.tp / precision_denominator
            z_squared = 1.96**2
            precision_lower_bound_bp = max(
                0,
                min(
                    10_000,
                    round(
                        (
                            proportion
                            + z_squared / (2 * precision_denominator)
                            - 1.96
                            * sqrt(
                                proportion * (1 - proportion) / precision_denominator
                                + z_squared / (4 * precision_denominator**2)
                            )
                        )
                        / (1 + z_squared / precision_denominator)
                        * 10_000
                    ),
                ),
            )
        else:
            precision_lower_bound_bp = 0
        f1_denominator = metrics.precision_bp + metrics.recall_bp
        f1_bp = (
            0
            if f1_denominator == 0
            else round(2 * metrics.precision_bp * metrics.recall_bp / f1_denominator)
        )
        population = len(positive) + len(negative)
        coverage_bp = (
            0 if population == 0 else min(10_000, round(len(candidates) * 10_000 / population))
        )
        segment_id = str(payload["segment_id"])
        gate = next(
            (item for item in policy.promotion_gates if item.segment_id == segment_id), None
        )
        sufficient = (
            gate is not None
            and len(positive) >= gate.minimum_positive_pairs
            and len(negative) >= gate.minimum_negative_pairs
        )
        passes = bool(
            sufficient
            and gate
            and metrics.precision_bp >= gate.minimum_precision_bp
            and precision_lower_bound_bp >= gate.minimum_precision_lower_bound_bp
            and metrics.candidate_recall_bp >= gate.minimum_candidate_recall_bp
            and metrics.candidate_recall_bp >= gate.minimum_auto_or_review_recall_bp
            and metrics.false_merge_bp <= gate.maximum_false_merge_bp
            and metrics.false_split_bp <= gate.maximum_false_split_bp
        )
        decision = PromotionDecision.PROMOTE_AUTO_LINK if passes else PromotionDecision.REVIEW_ONLY
        material = {
            "policy_checksum": policy_checksum,
            "calibration_fixture_checksum": payload["calibration_fixture_checksum"],
            "held_out_fixture_checksum": payload["held_out_fixture_checksum"],
            "segment_id": segment_id,
            "metrics": {
                "tp": metrics.tp,
                "fp": metrics.fp,
                "tn": metrics.tn,
                "fn": metrics.fn,
                "precision_bp": metrics.precision_bp,
                "precision_lower_bound_bp": precision_lower_bound_bp,
                "recall_bp": metrics.recall_bp,
                "f1_bp": f1_bp,
                "candidate_recall_bp": metrics.candidate_recall_bp,
                "auto_or_review_recall_bp": metrics.candidate_recall_bp,
                "coverage_bp": coverage_bp,
                "false_merge_bp": metrics.false_merge_bp,
                "false_split_bp": metrics.false_split_bp,
                "checksum": metrics.checksum,
            },
            "sample_sufficient": sufficient,
            "promotion_decision": decision,
        }
        evaluation_checksum = digest("resolution-evaluation", material)
        evaluation = EntityResolutionEvaluationV1(
            evaluation_id=digest("resolution-evaluation-id", material),
            policy_checksum=policy_checksum,
            calibration_fixture_checksum=str(payload["calibration_fixture_checksum"]),
            held_out_fixture_checksum=str(payload["held_out_fixture_checksum"]),
            segment_id=segment_id,
            candidate_positive_total=len(positive),
            candidate_positive_found=len(candidates & positive),
            tp=metrics.tp,
            fp=metrics.fp,
            tn=metrics.tn,
            fn=metrics.fn,
            precision_numerator=metrics.tp,
            precision_denominator=metrics.tp + metrics.fp,
            recall_numerator=metrics.tp,
            recall_denominator=metrics.tp + metrics.fn,
            precision_bp=metrics.precision_bp,
            precision_lower_bound_bp=precision_lower_bound_bp,
            recall_bp=metrics.recall_bp,
            f1_bp=f1_bp,
            candidate_recall_bp=metrics.candidate_recall_bp,
            auto_or_review_recall_bp=metrics.candidate_recall_bp,
            coverage_bp=coverage_bp,
            pairwise_false_merge_bp=metrics.false_merge_bp,
            pairwise_false_split_bp=metrics.false_split_bp,
            cluster_false_merge_bp=metrics.false_merge_bp,
            cluster_false_split_bp=metrics.false_split_bp,
            sample_sufficient=sufficient,
            promotion_decision=decision,
            reason_codes=("PROMOTION_GATES_PASSED",) if passes else ("REVIEW_ONLY",),
            evaluation_checksum=evaluation_checksum,
        )
        self.record_evaluation(
            organization_id, evaluation_checksum, evaluation.model_dump(mode="json")
        )
        return evaluation

    def resolve_runtime(
        self,
        organization_id: str,
        *,
        mapping_policy_id: str,
        mapping_policy_version: str,
        input_kind: str,
        source_id: str,
        asset_id: str,
        normalization_policy_root: str | None = None,
        effective_at: str | None = None,
    ) -> ResolvedResolutionPolicy:
        matches = [
            assignment
            for (owner, _), assignment in self.schema_assignments.items()
            if owner in {organization_id, "*"}
            and assignment.mapping_policy_id == mapping_policy_id
            and assignment.mapping_policy_version == mapping_policy_version
            and assignment.normalization_policy_root in {None, normalization_policy_root}
            and assignment.input_kind == input_kind
            and assignment.source_id in {source_id, "*"}
            and assignment.asset_id in {asset_id, "*"}
        ]
        if not matches:
            raise ValueError("L2-M05-ENTITY-SCHEMA-ASSIGNMENT-NOT-FOUND")
        matches.sort(
            key=lambda item: (
                item.source_id != source_id,
                item.asset_id != asset_id,
                item.assignment_id,
            )
        )
        schema = matches[0]
        effective_time = datetime.fromisoformat(effective_at) if effective_at else datetime.now(UTC)
        candidates = [
            value
            for (owner, _), value in self.policies.items()
            if owner in {organization_id, "*"}
            and value[0].state
            in {ResolutionPolicyState.REVIEW_ONLY, ResolutionPolicyState.AUTO_LINK_PROMOTED}
            and (value[0].effective_from is None or value[0].effective_from <= effective_time)
            and (value[0].effective_to is None or effective_time < value[0].effective_to)
            and (
                schema.resolution_policy_id is None
                or (
                    value[0].policy_id == schema.resolution_policy_id
                    and value[0].policy_version == schema.resolution_policy_version
                )
            )
        ]
        if not candidates:
            raise ValueError("L2-M05-POLICY-NOT-FOUND")
        candidates.sort(key=lambda item: (item[0].policy_id, item[0].policy_version))
        record, policy = candidates[-1]
        promotion = self.promotions.get(
            (organization_id, schema.segment_id, policy.policy_checksum)
        ) or self.promotions.get(("*", schema.segment_id, policy.policy_checksum))
        return ResolvedResolutionPolicy(policy, record, schema, promotion)

    def list_policies(self, organization_id: str) -> list[dict[str, Any]]:
        return [
            {**record.model_dump(mode="json"), "policy": policy.model_dump(mode="json")}
            for (owner, _), (record, policy) in sorted(self.policies.items())
            if owner == organization_id
        ]

    def list_assignments(self, organization_id: str) -> list[dict[str, Any]]:
        return [
            assignment.model_dump(mode="json")
            for (owner, _), assignment in sorted(self.schema_assignments.items())
            if owner == organization_id
        ]

    def list_promotions(self, organization_id: str) -> list[dict[str, Any]]:
        return [
            promotion.model_dump(mode="json")
            for (owner, _, _), promotion in sorted(self.promotions.items())
            if owner == organization_id
        ]


class SqlResolutionPolicyCatalog(InMemoryPolicyCatalog):
    """Persistent catalog backed by the M05 unit-of-work safe-payload tables."""

    def __init__(self, uow_factory: Any) -> None:
        super().__init__()
        self._uow_factory = uow_factory
        self._loaded: set[str] = set()

    def _refresh(self, organization_id: str) -> None:
        if organization_id in self._loaded:
            return
        with self._uow_factory() as uow:
            policy_rows = uow.store.list_collection("policy_registry", organization_id, limit=500)
            assignments = uow.store.list_collection(
                "policy_assignments", organization_id, limit=500
            )
            promotions = uow.store.list_collection("segment_promotions", organization_id, limit=500)
            evaluations = uow.store.list_collection("evaluations", organization_id, limit=500)
            fixtures = uow.store.list_collection("gold_fixtures", organization_id, limit=500)
        for row in policy_rows:
            if isinstance(row, dict):
                record = ResolutionPolicyRecordV1.model_validate(row["record"])
                policy = EntityResolutionPolicyV1.model_validate(row["policy"])
                self.policies[(organization_id, record.identity)] = (record, policy)
        for row in assignments:
            if isinstance(row, dict):
                assignment = EntitySchemaAssignmentV1.model_validate(row)
                self.schema_assignments[(organization_id, assignment.assignment_id)] = assignment
        for row in promotions:
            if isinstance(row, dict):
                promotion = SegmentPromotionV1.model_validate(row)
                self.promotions[
                    (organization_id, promotion.segment_id, promotion.policy_checksum)
                ] = promotion
        for row in evaluations:
            if isinstance(row, dict) and row.get("evaluation_checksum"):
                self.evaluations[(organization_id, str(row["evaluation_checksum"]))] = row
        for row in fixtures:
            if isinstance(row, dict):
                fixture = GoldFixtureVersionV1.model_validate(row["fixture"])
                self.gold_fixtures[(organization_id, fixture.fixture_checksum)] = (
                    fixture,
                    dict(row["labels"]),
                )
        self._loaded.add(organization_id)

    def register_policy(
        self,
        organization_id: str,
        record: ResolutionPolicyRecordV1,
        policy: EntityResolutionPolicyV1,
    ) -> None:
        self._refresh(organization_id)
        super().register_policy(organization_id, record, policy)
        with self._uow_factory() as uow:
            uow.store.append(
                "policy_registry",
                organization_id,
                record.identity,
                {
                    "record": record.model_dump(mode="json"),
                    "policy": policy.model_dump(mode="json"),
                },
            )
            uow.commit()

    def register_schema_assignment(
        self, organization_id: str, assignment: EntitySchemaAssignmentV1
    ) -> None:
        self._refresh(organization_id)
        super().register_schema_assignment(organization_id, assignment)
        with self._uow_factory() as uow:
            uow.store.append(
                "policy_assignments",
                organization_id,
                assignment.assignment_id,
                assignment.model_dump(mode="json"),
            )
            uow.commit()

    def activate_policy(
        self, organization_id: str, policy_id: str, policy_version: str
    ) -> ResolutionPolicyRecordV1:
        self._refresh(organization_id)
        return super().activate_policy(organization_id, policy_id, policy_version)

    def record_evaluation(
        self, organization_id: str, evaluation_checksum: str, payload: dict[str, Any]
    ) -> None:
        self._refresh(organization_id)
        super().record_evaluation(organization_id, evaluation_checksum, payload)
        with self._uow_factory() as uow:
            uow.store.append("evaluations", organization_id, evaluation_checksum, dict(payload))
            uow.commit()

    def register_gold_fixture(
        self,
        organization_id: str,
        fixture: GoldFixtureVersionV1,
        labels: dict[str, Any],
    ) -> None:
        self._refresh(organization_id)
        super().register_gold_fixture(organization_id, fixture, labels)
        with self._uow_factory() as uow:
            uow.store.append(
                "gold_fixtures",
                organization_id,
                fixture.fixture_checksum,
                {"fixture": fixture.model_dump(mode="json"), "labels": labels},
            )
            uow.commit()

    def list_gold_fixtures(self, organization_id: str) -> list[dict[str, Any]]:
        self._refresh(organization_id)
        return super().list_gold_fixtures(organization_id)

    def evaluate_policy(
        self, organization_id: str, payload: dict[str, Any]
    ) -> EntityResolutionEvaluationV1:
        self._refresh(organization_id)
        return super().evaluate_policy(organization_id, payload)

    def promote(self, organization_id: str, promotion: SegmentPromotionV1) -> None:
        self._refresh(organization_id)
        super().promote(organization_id, promotion)
        with self._uow_factory() as uow:
            uow.store.append(
                "segment_promotions",
                organization_id,
                promotion.promotion_id,
                promotion.model_dump(mode="json"),
            )
            uow.commit()

    def resolve_runtime(
        self,
        organization_id: str,
        *,
        mapping_policy_id: str,
        mapping_policy_version: str,
        input_kind: str,
        source_id: str,
        asset_id: str,
        normalization_policy_root: str | None = None,
        effective_at: str | None = None,
    ) -> ResolvedResolutionPolicy:
        self._refresh(organization_id)
        return super().resolve_runtime(
            organization_id,
            mapping_policy_id=mapping_policy_id,
            mapping_policy_version=mapping_policy_version,
            input_kind=input_kind,
            source_id=source_id,
            asset_id=asset_id,
            normalization_policy_root=normalization_policy_root,
            effective_at=effective_at,
        )

    def list_policies(self, organization_id: str) -> list[dict[str, Any]]:
        self._refresh(organization_id)
        return super().list_policies(organization_id)

    def list_assignments(self, organization_id: str) -> list[dict[str, Any]]:
        self._refresh(organization_id)
        return super().list_assignments(organization_id)

    def list_promotions(self, organization_id: str) -> list[dict[str, Any]]:
        self._refresh(organization_id)
        return super().list_promotions(organization_id)


def _field(
    role: ResolutionFieldRole,
    path: str,
    feature: str,
    *,
    block: str | None = None,
    weight: int = 0,
    trusted: bool = False,
    minimum: bool = False,
) -> ResolutionFieldBindingV1:
    return ResolutionFieldBindingV1(
        role=role,
        canonical_path=path,
        feature_code=feature,
        block_code=block,
        weight_bp=weight,
        trusted=trusted,
        minimum_evidence=minimum,
    )


def seed_development_resolution_catalog(catalog: Any, organization_id: str) -> None:
    """Register an explicit review-only development policy; never infer field semantics."""
    policy_data = {
        "policy_id": "development-m05-resolution",
        "policy_version": "1.0",
        "blocking_version": "development-blocking-1",
        "feature_version": "development-features-1",
        "conflict_version": "development-conflicts-1",
        "threshold_version": "development-thresholds-1",
        "survivorship_version": "development-survivorship-1",
        "auto_link_threshold_bp": 9000,
        "review_threshold_bp": 7000,
        "auto_link_enabled": False,
    }
    policy_checksum = digest("resolution-policy", policy_data)
    policy = EntityResolutionPolicyV1.model_validate(
        {**policy_data, "policy_checksum": policy_checksum}
    )
    record = ResolutionPolicyRecordV1(
        identity=digest("resolution-policy-identity", [policy.policy_id, policy.policy_version]),
        policy_id=policy.policy_id,
        policy_version=policy.policy_version,
        policy_checksum=policy_checksum,
        state=ResolutionPolicyState.REVIEW_ONLY,
        feature_weights=(
            ("EXACT_TRUSTED_IDENTIFIER", 5000),
            ("EXACT_EMAIL", 2000),
            ("EXACT_PHONE", 2000),
            ("NAME_SIMILARITY", 500),
            ("ADDRESS_SIMILARITY", 500),
        ),
        minimum_evidence_roles=(
            ResolutionFieldRole.TRUSTED_IDENTIFIER,
            ResolutionFieldRole.EMAIL,
            ResolutionFieldRole.PHONE,
        ),
    )
    catalog.register_policy(organization_id, record, policy)
    record_fields = (
        _field(
            ResolutionFieldRole.TRUSTED_IDENTIFIER,
            "/customer_code",
            "EXACT_TRUSTED_IDENTIFIER",
            block="EXACT_IDENTIFIER",
            weight=5000,
            trusted=True,
            minimum=True,
        ),
        _field(
            ResolutionFieldRole.EMAIL,
            "/email",
            "EXACT_EMAIL",
            block="NORMALIZED_EMAIL",
            weight=2000,
            minimum=True,
        ),
        _field(
            ResolutionFieldRole.PHONE,
            "/phone",
            "EXACT_PHONE",
            block="NORMALIZED_PHONE",
            weight=2000,
            minimum=True,
        ),
        _field(
            ResolutionFieldRole.NAME,
            "/full_name",
            "NAME_SIMILARITY",
            block="NAME_PREFIX",
            weight=500,
        ),
        _field(
            ResolutionFieldRole.ADDRESS,
            "/address",
            "ADDRESS_SIMILARITY",
            block="ADDRESS_TOKEN",
            weight=500,
        ),
        _field(ResolutionFieldRole.EVENT_TIME, "/created_at", "TEMPORAL_COMPATIBILITY"),
    )
    for input_kind, entity_type, fields in (
        ("RAW_ENVELOPE_BATCH", EntityType.CUSTOMER, record_fields),
        ("RAW_ENVELOPE_COLLECTION", EntityType.CUSTOMER, record_fields),
        (
            "DOCUMENT_EXTRACTION_BATCH",
            EntityType.DOCUMENT_MENTION,
            (
                _field(
                    ResolutionFieldRole.MENTION_KEY,
                    "/text",
                    "EXACT_MENTION_IDENTIFIER",
                    block="MENTION_KEY",
                    weight=7000,
                    minimum=True,
                ),
            ),
        ),
    ):
        mapping_policy_id = f"development-{input_kind.lower()}-mapping"
        material = [
            "development-customer-or-document",
            "1.0",
            mapping_policy_id,
            input_kind,
            entity_type,
            [item.model_dump(mode="json") for item in fields],
        ]
        assignment = EntitySchemaAssignmentV1(
            assignment_id=digest("schema-assignment-id", material),
            canonical_schema_id="development-customer-or-document",
            canonical_schema_version="1.0",
            mapping_policy_id=mapping_policy_id,
            mapping_policy_version="1.0",
            resolution_policy_id=policy.policy_id,
            resolution_policy_version=policy.policy_version,
            input_kind=input_kind,
            entity_type=entity_type,
            segment_id=f"development-{entity_type.value.lower()}",
            source_trust_rank=100,
            field_bindings=fields,
            assignment_checksum=digest("schema-assignment", material),
        )
        catalog.register_schema_assignment(organization_id, assignment)


__all__ = [
    "InMemoryPolicyCatalog",
    "ResolvedResolutionPolicy",
    "SqlResolutionPolicyCatalog",
    "seed_development_resolution_catalog",
]
