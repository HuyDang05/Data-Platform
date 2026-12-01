"""Close an M05 review requirement with an operator decision.

APPROVE of a typed relation writes the relation exactly as an automatic link
would (same deterministic relation id), REJECT records NO_LINK.  Both write a
successor link decision bound to the review decision checksum, so the audit
trail shows who closed which requirement and why.  Approving a SAME_ENTITY
merge restructures clusters and needs a reviewed transition; it is refused
explicitly instead of being applied half-way.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from data_platform.layer2_processing.m05_entity_resolution.domain import digest
from data_platform.layer2_processing.m05_entity_resolution.ports import UnitOfWorkFactory
from data_platform.layer2_processing.m05_entity_resolution.public.v1 import (
    CandidateKind,
    DecideEntityReviewRequestV1,
    DecisionZone,
    EntityLinkDecisionV1,
    EntityRelationV1,
    EntityReviewAction,
    EntityReviewDecisionV1,
    EntityReviewRequirementV1,
    EntitySchemaAssignmentV1,
    RelationType,
)

HUMAN_APPROVED = "HUMAN_REVIEW_APPROVED"
HUMAN_REJECTED = "HUMAN_REVIEW_REJECTED"


class ReviewDecisionError(ValueError):
    """Safe, stable reason code for an operator review that cannot be applied."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True, slots=True)
class ReviewDecisionOutcome:
    decision: EntityReviewDecisionV1
    created: bool


def _all(store: Any, collection: str, organization_id: str) -> tuple[Any, ...]:
    reader = getattr(store, "list_raw_collection", None)
    if callable(reader):
        return tuple(reader(collection, organization_id))
    return tuple(store.list_collection(collection, organization_id, limit=1_000_000))


def _plain(value: Any) -> dict[str, Any]:
    if hasattr(value, "model_dump"):
        return dict(value.model_dump(mode="json"))
    return dict(value)


def find_review_requirement(
    store: Any, organization_id: str, review_requirement_id: str
) -> EntityReviewRequirementV1 | None:
    for row in _all(store, "review_requirements", organization_id):
        body = _plain(row)
        if body.get("review_requirement_id") == review_requirement_id:
            return EntityReviewRequirementV1.model_validate(body)
    return None


def classify_candidate(
    requirement: EntityReviewRequirementV1,
) -> tuple[CandidateKind, RelationType | None]:
    """Recover the candidate kind from its deterministic identity.

    Candidate ids are digests of (organization, ordered pair, kind, relation
    type); recomputing them avoids scanning every stored candidate.
    """
    left, right = requirement.ordered_member_version_ids[:2]
    organization_id = requirement.organization_id
    if requirement.candidate_id == digest(
        "candidate-id", [organization_id, left, right, CandidateKind.SAME_ENTITY, None]
    ):
        return CandidateKind.SAME_ENTITY, None
    for relation_type in RelationType:
        if requirement.candidate_id == digest(
            "candidate-id",
            [organization_id, left, right, CandidateKind.TYPED_RELATION, relation_type],
        ):
            return CandidateKind.TYPED_RELATION, relation_type
    raise ReviewDecisionError("L2-M05-REVIEW-CANDIDATE-UNKNOWN")


class DecideEntityReview:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        list_assignments: Callable[[str], Iterable[EntitySchemaAssignmentV1]],
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._uow_factory = uow_factory
        self._list_assignments = list_assignments
        self._clock = clock or (lambda: datetime.now(UTC))

    def __call__(self, request: DecideEntityReviewRequestV1) -> ReviewDecisionOutcome:
        organization_id = request.organization_id
        with self._uow_factory() as uow:
            store = uow.store
            requirement = find_review_requirement(
                store, organization_id, request.review_requirement_id
            )
            if requirement is None:
                raise ReviewDecisionError("L2-M05-REVIEW-NOT-FOUND")
            prior = store.get("review_decisions", organization_id, requirement.candidate_id)
            if prior is not None:
                existing = EntityReviewDecisionV1.model_validate(_plain(prior))
                if existing.action != request.action:
                    raise ReviewDecisionError("L2-M05-REVIEW-ALREADY-DECIDED")
                return ReviewDecisionOutcome(existing, False)
            kind, relation_type = classify_candidate(requirement)
            if kind == CandidateKind.SAME_ENTITY and request.action == EntityReviewAction.APPROVE:
                raise ReviewDecisionError("L2-M05-REVIEW-MERGE-NOT-SUPPORTED")
            head = store.get("candidate_pair_heads", organization_id, requirement.candidate_id)
            if not isinstance(head, dict):
                raise ReviewDecisionError("L2-M05-REVIEW-CANDIDATE-UNKNOWN")
            if (
                head.get("candidate_checksum") != requirement.candidate_checksum
                or int(head.get("candidate_version", 0)) != requirement.candidate_version
            ):
                # A later M05 run re-evaluated this pair; the requirement is stale.
                raise ReviewDecisionError("L2-M05-REVIEW-STALE")
            policy_checksum = str(head["policy_checksum"])
            member_ids = tuple(requirement.ordered_member_version_ids[:2])
            relation_id: str | None = None
            relation: EntityRelationV1 | None = None
            if (
                kind == CandidateKind.TYPED_RELATION
                and request.action == EntityReviewAction.APPROVE
            ):
                if relation_type is None:  # classify_candidate always sets it here
                    raise ReviewDecisionError("L2-M05-REVIEW-CANDIDATE-UNKNOWN")
                relation = self._relation(
                    store,
                    organization_id,
                    requirement,
                    relation_type,
                    member_ids,
                    policy_checksum,
                )
                relation_id = relation.relation_id
            decided_at = self._clock()
            reason = (
                HUMAN_APPROVED if request.action == EntityReviewAction.APPROVE else HUMAN_REJECTED
            )
            original_decision_id = digest(
                "decision-id",
                [requirement.candidate_id, requirement.candidate_version, policy_checksum],
            )
            link_decision_id = digest(
                "human-review-decision-id",
                [requirement.review_requirement_id, request.action.value],
            )
            record_material = [
                organization_id,
                requirement.review_requirement_id,
                requirement.requirement_checksum,
                request.action.value,
                request.actor_id,
                request.note,
                decided_at.isoformat(),
                link_decision_id,
                relation_id,
            ]
            record_checksum = digest("review-decision", record_material)
            record = EntityReviewDecisionV1(
                organization_id=organization_id,
                review_decision_id=digest("review-decision-id", record_material),
                review_requirement_id=requirement.review_requirement_id,
                candidate_id=requirement.candidate_id,
                candidate_version=requirement.candidate_version,
                candidate_checksum=requirement.candidate_checksum,
                candidate_kind=kind,
                relation_type=relation_type,
                ordered_member_version_ids=member_ids,
                action=request.action,
                actor_id=request.actor_id,
                note=request.note,
                decided_at=decided_at,
                link_decision_id=link_decision_id,
                relation_id=relation_id,
                record_checksum=record_checksum,
            )
            evidence_root = digest(
                "human-review-evidence", [requirement.requirement_checksum, record_checksum]
            )
            zone = (
                DecisionZone.AUTO_LINK
                if request.action == EntityReviewAction.APPROVE
                else DecisionZone.NO_LINK
            )
            link_decision = EntityLinkDecisionV1(
                organization_id=organization_id,
                decision_id=link_decision_id,
                candidate_id=requirement.candidate_id,
                candidate_version=requirement.candidate_version,
                feature_vector_checksum=requirement.feature_vector_checksum,
                conflicts=(),
                pre_conflict_score_bp=10_000 if kind == CandidateKind.TYPED_RELATION else 0,
                auto_link_threshold_bp=9_000,
                review_threshold_bp=7_000,
                minimum_evidence_satisfied=True,
                decision_zone=zone,
                policy_checksum=policy_checksum,
                review_outcome_checksum=record_checksum,
                reason_codes=(reason,),
                evidence_root=evidence_root,
                predecessor_decision_id=original_decision_id,
                decision_checksum=digest(
                    "decision", [link_decision_id, zone, evidence_root, (reason,)]
                ),
            )
            store.append(
                "decisions",
                organization_id,
                digest("decision-storage-id", link_decision.model_dump(mode="json")),
                link_decision,
            )
            if (
                relation is not None
                and store.get("relations", organization_id, relation.relation_id) is None
            ):
                store.append("relations", organization_id, relation.relation_id, relation)
            store.append("review_decisions", organization_id, requirement.candidate_id, record)
            uow.commit()
            return ReviewDecisionOutcome(record, True)

    def _relation(
        self,
        store: Any,
        organization_id: str,
        requirement: EntityReviewRequirementV1,
        relation_type: RelationType,
        member_ids: tuple[str, ...],
        policy_checksum: str,
    ) -> EntityRelationV1:
        profiles = store.get_many("member_profiles", organization_id, member_ids)
        types: dict[str, str] = {}
        for member_id in member_ids:
            stored = profiles.get(member_id)
            if not isinstance(stored, dict):
                raise ReviewDecisionError("L2-M05-REVIEW-MEMBER-NOT-FOUND")
            types[member_id] = str(stored["member"]["entity_type"])
        rule = next(
            (
                rule
                for assignment in self._list_assignments(organization_id)
                for rule in assignment.relation_rules
                if rule.relation_type == relation_type
                and {rule.source_type.value, rule.target_type.value} == set(types.values())
            ),
            None,
        )
        if rule is None:
            raise ReviewDecisionError("L2-M05-REVIEW-RELATION-RULE-NOT-FOUND")
        source_member = next(item for item in member_ids if types[item] == rule.source_type.value)
        target_member = next(
            item
            for item in member_ids
            if types[item] == rule.target_type.value and item != source_member
        )
        heads = store.get_many("member_entity_heads", organization_id, member_ids)
        source_ref = heads.get(source_member, {}).get("entity_id")
        target_ref = heads.get(target_member, {}).get("entity_id")
        if not source_ref or not target_ref:
            raise ReviewDecisionError("L2-M05-REVIEW-ENTITY-NOT-FOUND")
        if source_ref == target_ref:
            raise ReviewDecisionError("L2-M05-REVIEW-SELF-RELATION")
        identity = [relation_type, source_ref, target_ref, policy_checksum]
        relation_id = digest("relation-id", identity)
        evidence_root = digest(
            "human-review-relation-evidence",
            [requirement.requirement_checksum, requirement.candidate_checksum],
        )
        return EntityRelationV1(
            organization_id=organization_id,
            relation_id=relation_id,
            relation_type=relation_type,
            source_ref=str(source_ref),
            target_ref=str(target_ref),
            decision_id=digest(
                "human-review-decision-id",
                [requirement.review_requirement_id, EntityReviewAction.APPROVE.value],
            ),
            evidence_root=evidence_root,
            relation_checksum=digest("relation", [*identity, evidence_root]),
        )


__all__ = [
    "HUMAN_APPROVED",
    "HUMAN_REJECTED",
    "DecideEntityReview",
    "ReviewDecisionError",
    "ReviewDecisionOutcome",
    "classify_candidate",
    "find_review_requirement",
]
