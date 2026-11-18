"""Deterministic policy-bound M05 runtime engine.

The engine deliberately keeps normalized values in the configured content store. SQL receives
only immutable identities, checksums, scores, safe codes and content references.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from typing import Any, cast

from data_platform.layer2.cleaning_normalization.public.v1 import (
    FieldState,
    NormalizedArtifactV1,
    NormalizedFieldV1,
    NormalizedRecordV1,
    NormalizedValueV1,
)
from data_platform.layer2.entity_resolution.domain import (
    AttributeEvidence,
    Feature,
    Thresholds,
    aggregate,
    digest,
    edit_similarity,
    keyed_block_digest,
    select_attribute,
    token_overlap,
)
from data_platform.layer2.entity_resolution.public.v1 import (
    BlockAdmissionV1,
    CandidateFeatureV1,
    CandidateFeatureVectorV1,
    CandidateKind,
    CanonicalAttributeV1,
    CanonicalEntitySnapshotV1,
    ConflictAssessmentV1,
    ConflictSeverity,
    DecisionZone,
    EntityCandidateV1,
    EntityLinkDecisionV1,
    EntityMembershipV1,
    EntityMemberVersionV1,
    EntityRelationV1,
    EntityResolutionEvaluationV1,
    EntityReviewRequirementV1,
    EntitySchemaAssignmentV1,
    EntityTransitionV1,
    FeatureAvailability,
    MembershipState,
    ResolutionFieldRole,
    TransitionKind,
    TransitionState,
)


@dataclass(frozen=True, slots=True)
class RuntimeProfile:
    member: EntityMemberVersionV1
    assignment_id: str
    segment_id: str
    policy_checksum: str
    source_trust_rank: int
    values: dict[str, str]
    states: dict[str, str]
    evidence: dict[str, str]
    content_checksum: str
    #: role -> every scalar value of a multi-valued reference (e.g. a ticket's
    #: ``order_refs`` array); single-valued roles are read from ``values``.
    references: dict[str, tuple[str, ...]] = dataclass_field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ResolutionRuntimeResult:
    members: tuple[EntityMemberVersionV1, ...]
    candidates: tuple[EntityCandidateV1, ...]
    feature_vectors: tuple[CandidateFeatureVectorV1, ...]
    decisions: tuple[EntityLinkDecisionV1, ...]
    review_requirements: tuple[EntityReviewRequirementV1, ...]
    snapshots: tuple[CanonicalEntitySnapshotV1, ...]
    relations: tuple[EntityRelationV1, ...]
    transitions: tuple[EntityTransitionV1, ...]
    evaluations: tuple[EntityResolutionEvaluationV1, ...]
    policy_checksums: tuple[str, ...]
    #: safe reason code -> normalized outputs explicitly outside the entity model
    out_of_scope: dict[str, int] = dataclass_field(default_factory=dict)
    #: block code -> members whose key was too common to admit candidates
    purged_blocks: dict[str, int] = dataclass_field(default_factory=dict)


def _is_scalar(value: NormalizedValueV1) -> bool:
    return value.value is not None and value.items is None and value.entries is None


def _render_value(field: NormalizedFieldV1) -> str | None:
    if field.state != FieldState.VALID or field.value is None:
        return None
    value = field.value
    if value.value is not None:
        return str(value.value)
    if value.items is not None and all(_is_scalar(item) for item in value.items):
        # Canonical list of scalar members (compared as a whole, referenced
        # element by element through ``_reference_values``).
        return json.dumps(
            [str(item.value) for item in value.items], ensure_ascii=False, separators=(",", ":")
        )
    if value.entries is not None and all(_is_scalar(item) for _, item in value.entries):
        # A flat structure such as an address is compared as its text tokens
        # ("Quận 1 Hà Nội ...") rather than as one opaque JSON token.
        return " ".join(str(item.value) for _, item in value.entries)
    return json.dumps(value.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))


def _reference_values(field: NormalizedFieldV1) -> tuple[str, ...]:
    """Scalar members of a VALID array field, in order and without repeats."""
    value = field.value
    if field.state != FieldState.VALID or value is None or value.items is None:
        return ()
    return tuple(dict.fromkeys(str(item.value) for item in value.items if _is_scalar(item)))


def _role_values(profile: RuntimeProfile, role: str) -> tuple[str, ...]:
    references = profile.references.get(role)
    if references:
        return references
    value = profile.values.get(role)
    return (value,) if value else ()


def _normalize_mention(value: str, normalization: str) -> str:
    if normalization == "UPPER":
        return value.upper()
    if normalization == "LOWER":
        return value.lower()
    if normalization == "PHONE_E164":
        return "+" + "".join(char for char in value if char.isdigit())
    return value


def _profile_payload(profile: RuntimeProfile) -> bytes:
    return json.dumps(
        {
            "values": profile.values,
            "states": profile.states,
            "evidence": profile.evidence,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode()


def _availability(left_state: str | None, right_state: str | None) -> FeatureAvailability:
    states = {left_state, right_state}
    if FieldState.REDACTED.value in states:
        return FeatureAvailability.REDACTED
    if FieldState.INVALID.value in states:
        return FeatureAvailability.INVALID
    if FieldState.UNKNOWN.value in states:
        return FeatureAvailability.UNKNOWN
    if states == {FieldState.VALID.value}:
        return FeatureAvailability.OBSERVED
    return FeatureAvailability.MISSING


class ResolutionRuntimeEngine:
    def __init__(
        self,
        *,
        policy_catalog: Any,
        block_index: Any,
        content_store: Any,
        uow_factory: Any,
        block_key_provider: Callable[[str], bytes] | None = None,
    ) -> None:
        self.policy_catalog = policy_catalog
        self.block_index = block_index
        self.content_store = content_store
        self.uow_factory = uow_factory
        self.block_key_provider = block_key_provider or (
            lambda organization_id: hashlib.sha256(
                f"L2-M05-DEVELOPMENT-BLOCK-KEY\0{organization_id}".encode()
            ).digest()
        )
        #: block code -> number of members whose key in that block was too
        #: common to admit candidates (purged as non-discriminating).
        self.purged_blocks: dict[str, int] = {}
        #: reason code -> normalized outputs outside the entity model (last execute)
        self.out_of_scope: dict[str, int] = {}

    def _out_of_scope_reason(self, output: NormalizedRecordV1 | NormalizedArtifactV1) -> str | None:
        lookup = getattr(self.policy_catalog, "out_of_scope_reason", None)
        if not callable(lookup):
            return None
        return cast(
            str | None, lookup(output.organization_id, output.policy_binding.mapping_policy_id)
        )

    def _resolved(self, output: NormalizedRecordV1 | NormalizedArtifactV1) -> Any:
        source = output.input_binding.source
        return self.policy_catalog.resolve_runtime(
            output.organization_id,
            mapping_policy_id=output.policy_binding.mapping_policy_id,
            mapping_policy_version=output.policy_binding.mapping_policy_version,
            normalization_policy_root=output.policy_binding.normalization_policy_checksum,
            effective_at=output.created_at.isoformat(),
            input_kind=output.input_binding.input_kind.value,
            source_id=str(source.source_id),
            asset_id=source.asset_id,
        )

    def _make_profile(
        self,
        output: NormalizedRecordV1 | NormalizedArtifactV1,
        fields: tuple[NormalizedFieldV1, ...],
        *,
        source_identity: str,
        document_element_id: str | None = None,
        document_version_id: str | None = None,
        citation_locator_id: str | None = None,
        document_reading_order: int | None = None,
        mention_type: str | None = None,
        normalized_identifier_checksum: str | None = None,
        logical_member_id: str | None = None,
        prior_head: dict[str, Any] | None = None,
        derived: dict[str, tuple[str, str]] | None = None,
        derived_references: dict[str, tuple[str, ...]] | None = None,
    ) -> RuntimeProfile:
        """Build one member profile.

        ``derived`` maps a role to ``(value, evidence checksum)`` for values the
        policy derives instead of reading a bound field (document mentions).
        """
        resolved = self._resolved(output)
        schema = resolved.schema
        by_path = {item.canonical_path: item for item in fields}
        values: dict[str, str] = {}
        states: dict[str, str] = {}
        evidence: dict[str, str] = {}
        references: dict[str, tuple[str, ...]] = {}
        for binding in schema.field_bindings:
            role = binding.role.value
            if derived is not None and role in derived:
                values[role], evidence[role] = derived[role]
                states[role] = FieldState.VALID.value
                if derived_references and derived_references.get(role):
                    # Surface form first, then policy aliases: all are lookup keys.
                    references[role] = derived_references[role]
                continue
            bound = by_path.get(binding.canonical_path)
            states[role] = FeatureAvailability.MISSING.value if bound is None else bound.state.value
            if bound is None:
                evidence[role] = digest(
                    "missing-field-evidence", [source_identity, binding.canonical_path]
                )
                continue
            evidence[role] = bound.field_checksum
            rendered = _render_value(bound)
            if rendered is not None:
                values[role] = rendered
            multiple = _reference_values(bound)
            if multiple:
                references[role] = multiple
        logical_member_id = logical_member_id or digest(
            "logical-member",
            [output.organization_id, source_identity, schema.entity_type, schema.assignment_id],
        )
        member_evidence_root = digest(
            "member-evidence", [output.lineage_root, output.observation_root, evidence]
        )
        member_version_id = digest(
            "member-version",
            [
                logical_member_id,
                output.output_id,
                output.output_version,
                output.output_checksum,
                schema.assignment_checksum,
                resolved.policy.policy_checksum,
                output.policy_binding.binding_digest,
                member_evidence_root,
            ],
        )
        predecessor = None
        if isinstance(prior_head, dict):
            predecessor = cast(str | None, prior_head.get("member_version_id"))
            if predecessor == member_version_id:
                predecessor = None
        member_data = {
            "organization_id": output.organization_id,
            "logical_member_id": logical_member_id,
            "member_version_id": member_version_id,
            "entity_type": schema.entity_type,
            "canonical_schema_id": schema.canonical_schema_id,
            "canonical_schema_version": schema.canonical_schema_version,
            "normalized_output_id": digest(
                "member-normalized-output", [output.output_id, source_identity]
            ),
            "normalized_output_version": output.output_version,
            "normalized_output_checksum": output.output_checksum,
            "document_element_id": document_element_id,
            "document_version_id": document_version_id,
            "citation_locator_id": citation_locator_id,
            "document_reading_order": document_reading_order,
            "mention_type": mention_type,
            "normalized_identifier_checksum": normalized_identifier_checksum,
            "evidence_root": member_evidence_root,
            "normalization_policy_root": output.policy_binding.binding_digest,
            "source_id": str(output.input_binding.source.source_id),
            "asset_id": output.input_binding.source.asset_id,
            "manifest_id": str(output.input_binding.source.manifest_id),
            "manifest_version": output.input_binding.source.manifest_version,
            "trust_segment": schema.trust_segment,
            "valid_from": output.created_at,
            "predecessor_member_version_id": predecessor,
        }
        member_checksum = digest("member", member_data)
        member = EntityMemberVersionV1(**member_data, member_checksum=member_checksum)
        content: dict[str, Any] = {"values": values, "states": states, "evidence": evidence}
        if references:
            content["references"] = {key: list(items) for key, items in references.items()}
        body = json.dumps(content, sort_keys=True, separators=(",", ":")).encode()
        content_checksum = hashlib.sha256(body).hexdigest()
        profile = RuntimeProfile(
            member,
            schema.assignment_id,
            schema.segment_id,
            resolved.policy.policy_checksum,
            schema.source_trust_rank,
            values,
            states,
            evidence,
            content_checksum,
            references,
        )
        self.content_store.stage(output.organization_id, content_checksum, body)
        self.content_store.seal(output.organization_id, content_checksum)
        return profile

    def _mention_specs(
        self, output: NormalizedArtifactV1, schema: EntitySchemaAssignmentV1
    ) -> list[tuple[NormalizedArtifactV1, tuple[NormalizedFieldV1, ...], dict[str, Any]]]:
        """One DOCUMENT_MENTION member per identifier found in element text.

        A text block is a citation, not an entity: resolving whole lines made
        unrelated blocks with identical boilerplate look like the same entity
        and never connected a document to the customer/order it names.
        """
        specs: list[tuple[NormalizedArtifactV1, tuple[NormalizedFieldV1, ...], dict[str, Any]]] = []
        mention_role = ResolutionFieldRole.MENTION_KEY.value
        compiled = [(item, re.compile(item.pattern)) for item in schema.mention_extractors]
        for element in output.elements:
            by_path = {item.canonical_path: item for item in element.fields}
            source_element = str(element.source_document_element_id or element.element_checksum)
            source_citation = str(element.source_citation_locator_id or element.citation_locator_id)
            for extractor, pattern in compiled:
                text_field = by_path.get(extractor.source_path)
                text = _render_value(text_field) if text_field is not None else None
                if text_field is None or not text:
                    continue
                occurrences: dict[str, int] = {}
                for match in pattern.finditer(text):
                    normalized = _normalize_mention(match.group(0), extractor.normalization)
                    aliases = tuple(
                        dict.fromkeys(
                            alias
                            for rule in extractor.aliases
                            if (alias := rule.apply(normalized)) is not None
                        )
                    )
                    ordinal = occurrences.get(normalized, 0)
                    occurrences[normalized] = ordinal + 1
                    key = f"{extractor.extractor_id}:{normalized}"
                    evidence = digest(
                        "document-mention-evidence",
                        [
                            text_field.field_checksum,
                            extractor.extractor_id,
                            match.start(),
                            match.end(),
                            normalized,
                        ],
                    )
                    specs.append(
                        (
                            output,
                            (),
                            {
                                "source_identity": digest(
                                    "document-mention-source",
                                    [source_element, extractor.extractor_id, normalized, ordinal],
                                ),
                                "document_element_id": source_element,
                                "document_version_id": output.document_version_id,
                                "citation_locator_id": source_citation,
                                "document_reading_order": element.reading_order,
                                "mention_type": extractor.extractor_id,
                                "normalized_identifier_checksum": hashlib.sha256(
                                    key.encode()
                                ).hexdigest(),
                                "derived": {
                                    extractor.role.value: (normalized, evidence),
                                    mention_role: (key, evidence),
                                },
                                **(
                                    {
                                        "derived_references": {
                                            extractor.role.value: (normalized, *aliases)
                                        }
                                    }
                                    if aliases
                                    else {}
                                ),
                            },
                        )
                    )
        return specs

    def _profiles(
        self, outputs: tuple[NormalizedRecordV1 | NormalizedArtifactV1, ...]
    ) -> tuple[RuntimeProfile, ...]:
        specs: list[
            tuple[
                NormalizedRecordV1 | NormalizedArtifactV1,
                tuple[NormalizedFieldV1, ...],
                dict[str, Any],
            ]
        ] = []
        self.out_of_scope = {}
        for output in outputs:
            reason = self._out_of_scope_reason(output)
            if reason is not None:
                # Declared outside the entity model by the policy catalog (a
                # transaction fact joined by an exact key): not a member.
                self.out_of_scope[reason] = self.out_of_scope.get(reason, 0) + 1
                continue
            if isinstance(output, NormalizedRecordV1):
                if output.rejected:
                    continue
                specs.append((output, output.fields, {"source_identity": output.source_record_id}))
                continue
            resolved = self._resolved(output)
            if resolved.schema.entity_type.value != "DOCUMENT_MENTION":
                raise ValueError("L2-M05-DOCUMENT-SCHEMA-NOT-MENTION")
            if resolved.schema.mention_extractors:
                specs.extend(self._mention_specs(output, resolved.schema))
                continue
            for element in output.elements:
                source_element = str(element.source_document_element_id or element.element_checksum)
                source_citation = str(
                    element.source_citation_locator_id or element.citation_locator_id
                )
                specs.append(
                    (
                        output,
                        element.fields,
                        {
                            "source_identity": source_element,
                            "document_element_id": source_element,
                            "document_version_id": output.document_version_id,
                            "citation_locator_id": source_citation,
                            "document_reading_order": element.reading_order,
                            "mention_type": element.element_kind.value,
                            "normalized_identifier_checksum": (
                                element.extracted_text_checksum or element.element_checksum
                            ),
                        },
                    )
                )
        logical_ids: list[str] = []
        for output, _fields, arguments in specs:
            schema = self._resolved(output).schema
            logical_ids.append(
                digest(
                    "logical-member",
                    [
                        output.organization_id,
                        arguments["source_identity"],
                        schema.entity_type,
                        schema.assignment_id,
                    ],
                )
            )
        heads: dict[str, Any] = {}
        if specs:
            with self.uow_factory() as uow:
                heads = uow.store.get_many(
                    "member_logical_heads", specs[0][0].organization_id, tuple(logical_ids)
                )
        profiles = [
            self._make_profile(
                output,
                fields,
                **arguments,
                logical_member_id=logical_id,
                prior_head=(head if isinstance((head := heads.get(logical_id)), dict) else None),
            )
            for (output, fields, arguments), logical_id in zip(specs, logical_ids, strict=True)
        ]
        return tuple(sorted(profiles, key=lambda item: item.member.member_version_id))

    def _persist_profiles(self, profiles: tuple[RuntimeProfile, ...]) -> None:
        if not profiles:
            return
        organization_id = profiles[0].member.organization_id
        successors: list[tuple[str, Any]] = []
        members: list[tuple[str, Any]] = []
        stored_profiles: list[tuple[str, Any]] = []
        logical_heads: list[tuple[str, Any]] = []
        for profile in profiles:
            if profile.member.organization_id != organization_id:
                raise ValueError("L2-M05-MIXED-ORGANIZATION-PAGE")
            if profile.member.predecessor_member_version_id:
                successors.append(
                    (
                        profile.member.predecessor_member_version_id,
                        {
                            "predecessor_member_version_id": (
                                profile.member.predecessor_member_version_id
                            ),
                            "successor_member_version_id": profile.member.member_version_id,
                        },
                    )
                )
            members.append((profile.member.member_version_id, profile.member))
            stored_profiles.append(
                (
                    profile.member.member_version_id,
                    {
                        "member": profile.member.model_dump(mode="json"),
                        "assignment_id": profile.assignment_id,
                        "segment_id": profile.segment_id,
                        "policy_checksum": profile.policy_checksum,
                        "source_trust_rank": profile.source_trust_rank,
                        "content_checksum": profile.content_checksum,
                    },
                )
            )
            logical_heads.append(
                (
                    cast(str, profile.member.logical_member_id),
                    {"member_version_id": profile.member.member_version_id},
                )
            )
        if successors:
            self._supersede_many(organization_id, tuple(item[0] for item in successors))
        with self.uow_factory() as uow:
            if successors:
                uow.store.upsert_many("member_successors", organization_id, successors)
            uow.store.append_many("members", organization_id, members)
            uow.store.append_many("member_profiles", organization_id, stored_profiles)
            uow.store.upsert_many("member_logical_heads", organization_id, logical_heads)
            uow.commit()

    def _load_profile(self, organization_id: str, member_id: str) -> RuntimeProfile:
        with self.uow_factory() as uow:
            stored = uow.store.get("member_profiles", organization_id, member_id)
        if not isinstance(stored, dict):
            raise ValueError("L2-M05-MEMBER-PROFILE-NOT-FOUND")
        return self._decode_profile(organization_id, stored)

    def _load_profiles(
        self, organization_id: str, member_ids: tuple[str, ...]
    ) -> dict[str, RuntimeProfile]:
        with self.uow_factory() as uow:
            stored_profiles = uow.store.get_many("member_profiles", organization_id, member_ids)
        return {
            member_id: self._decode_profile(organization_id, stored)
            for member_id, stored in stored_profiles.items()
            if isinstance(stored, dict)
        }

    def _decode_profile(self, organization_id: str, stored: dict[str, Any]) -> RuntimeProfile:
        body = json.loads(self.content_store.read(organization_id, stored["content_checksum"]))
        return RuntimeProfile(
            member=EntityMemberVersionV1.model_validate(stored["member"]),
            assignment_id=str(stored["assignment_id"]),
            segment_id=str(stored["segment_id"]),
            policy_checksum=str(stored["policy_checksum"]),
            source_trust_rank=int(stored["source_trust_rank"]),
            values=dict(body["values"]),
            states=dict(body["states"]),
            evidence=dict(body["evidence"]),
            content_checksum=str(stored["content_checksum"]),
            references={
                key: tuple(items) for key, items in dict(body.get("references", {})).items()
            },
        )

    # -- batched blocking-index access ------------------------------------
    # One round trip per page instead of one per member and block: with the
    # persistent (SQL) index a Mongo collection otherwise needs ~10^5 queries.

    def _lookup_many(
        self, organization_id: str, keys: Iterable[str], limit: int
    ) -> dict[str, tuple[str, ...]]:
        unique = tuple(dict.fromkeys(keys))
        batch = getattr(self.block_index, "lookup_many", None)
        if callable(batch):
            return cast(dict[str, tuple[str, ...]], batch(organization_id, unique, limit))
        return {key: self.block_index.lookup(organization_id, key, limit) for key in unique}

    def _add_many(
        self, organization_id: str, entries: list[tuple[str, str, str, str, str]]
    ) -> None:
        if not entries:
            return
        batch = getattr(self.block_index, "add_many", None)
        if callable(batch):
            batch(organization_id, entries)
            return
        for digest_key, member_id, block_code, block_version, evidence_root in entries:
            self.block_index.add(
                organization_id,
                digest_key,
                member_id,
                block_code=block_code,
                block_version=block_version,
                evidence_root=evidence_root,
            )

    def _supersede_many(self, organization_id: str, member_ids: tuple[str, ...]) -> None:
        batch = getattr(self.block_index, "supersede_many", None)
        if callable(batch):
            batch(organization_id, member_ids)
            return
        for member_id in member_ids:
            self.block_index.supersede(organization_id, member_id)

    def _blocks(self, profile: RuntimeProfile, resolved: Any) -> tuple[tuple[str, str, str], ...]:
        organization_key = self.block_key_provider(profile.member.organization_id)
        blocks: set[tuple[str, str, str]] = set()
        for binding in resolved.schema.field_bindings:
            if binding.block_code is None:
                continue
            for value in _role_values(profile, binding.role.value):
                digest_key = keyed_block_digest(organization_key, binding.block_code, value)
                blocks.add((binding.block_code, digest_key, profile.evidence[binding.role.value]))
        return tuple(sorted(blocks))

    @staticmethod
    def _trusted_roles(resolved: Any) -> tuple[str, ...]:
        roles = {ResolutionFieldRole.TRUSTED_IDENTIFIER.value}
        roles.update(item.role.value for item in resolved.schema.field_bindings if item.trusted)
        return tuple(sorted(roles))

    def _trusted_agreement(
        self, left: RuntimeProfile, right: RuntimeProfile, resolved: Any
    ) -> bool:
        """Both members carry the same value for at least one trusted binding."""
        return any(
            left.values.get(role) is not None and left.values.get(role) == right.values.get(role)
            for role in self._trusted_roles(resolved)
        )

    @staticmethod
    def _deterministic_rule(
        resolved: Any,
        kind: CandidateKind,
        *,
        entity_type: Any = None,
        relation_type: Any = None,
    ) -> Any | None:
        for rule in getattr(resolved.policy, "deterministic_rules", ()):
            if rule.candidate_kind != kind:
                continue
            if kind == CandidateKind.SAME_ENTITY and entity_type in rule.entity_types:
                return rule
            if kind == CandidateKind.TYPED_RELATION and relation_type in rule.relation_types:
                return rule
        return None

    def _features(
        self, left: RuntimeProfile, right: RuntimeProfile, resolved: Any, candidate_id: str
    ) -> CandidateFeatureVectorV1:
        items: list[CandidateFeatureV1] = []
        domain_features: list[Feature] = []
        configured_weights = dict(resolved.record.feature_weights)
        for binding in resolved.schema.field_bindings:
            role = binding.role.value
            left_value, right_value = left.values.get(role), right.values.get(role)
            availability = _availability(left.states.get(role), right.states.get(role))
            value: int | None
            if (
                availability != FeatureAvailability.OBSERVED
                or left_value is None
                or right_value is None
            ):
                value = None
            elif binding.role in {ResolutionFieldRole.NAME, ResolutionFieldRole.SUBJECT}:
                value = edit_similarity(left_value, right_value)
            elif binding.role == ResolutionFieldRole.ADDRESS:
                value = token_overlap(left_value, right_value)
            else:
                value = 10_000 if left_value == right_value else 0
            evidence_root = digest(
                "feature-evidence",
                [
                    candidate_id,
                    binding.feature_code,
                    left.evidence.get(role),
                    right.evidence.get(role),
                ],
            )
            weight = configured_weights.get(binding.feature_code, binding.weight_bp)
            contribution = 0 if value is None else value * weight
            items.append(
                CandidateFeatureV1(
                    feature_code=binding.feature_code,
                    feature_version=resolved.policy.feature_version,
                    availability=availability,
                    value_bp=value,
                    categorical_value=None if value is not None else availability.value,
                    weight_bp=weight,
                    contribution=contribution,
                    evidence_root=evidence_root,
                )
            )
            domain_features.append(
                Feature(binding.feature_code, availability, value, weight, evidence_root)
            )
        supplemental = {
            "SOURCE_TRUST": min(left.source_trust_rank, right.source_trust_rank),
            "CROSS_SOURCE_INDEPENDENCE": (
                10_000 if left.member.source_id != right.member.source_id else 0
            ),
            "TEMPORAL_COMPATIBILITY": (
                10_000
                if left.member.valid_from is not None and right.member.valid_from is not None
                else 0
            ),
        }
        existing_codes = {item.feature_code for item in items}
        for code, value in supplemental.items():
            if code not in configured_weights or code in existing_codes:
                continue
            weight = configured_weights[code]
            evidence_root = digest(
                "feature-evidence",
                [candidate_id, code, left.member.evidence_root, right.member.evidence_root],
            )
            items.append(
                CandidateFeatureV1(
                    feature_code=code,
                    feature_version=resolved.policy.feature_version,
                    availability=FeatureAvailability.OBSERVED,
                    value_bp=value,
                    weight_bp=weight,
                    contribution=value * weight,
                    evidence_root=evidence_root,
                )
            )
            domain_features.append(
                Feature(code, FeatureAvailability.OBSERVED, value, weight, evidence_root)
            )
        score, _ = aggregate(tuple(domain_features))
        vector_material = [
            candidate_id,
            resolved.policy.feature_version,
            [item.model_dump(mode="json") for item in items],
            score,
        ]
        return CandidateFeatureVectorV1(
            candidate_id=candidate_id,
            candidate_version=1,
            feature_profile_version=resolved.policy.feature_version,
            features=tuple(items),
            fixed_denominator=10_000,
            pre_conflict_score_bp=score,
            feature_vector_checksum=digest("feature-vector", vector_material),
        )

    def _conflicts(
        self, left: RuntimeProfile, right: RuntimeProfile, resolved: Any
    ) -> tuple[ConflictAssessmentV1, ...]:
        conflicts: list[ConflictAssessmentV1] = []
        if left.member.entity_type != right.member.entity_type:
            conflicts.append(
                ConflictAssessmentV1(
                    conflict_code="INCOMPATIBLE_ENTITY_TYPE",
                    severity=ConflictSeverity.FATAL,
                    rule_version=resolved.policy.conflict_version,
                    evidence_root=digest(
                        "conflict-evidence",
                        [left.member.member_version_id, right.member.member_version_id, "TYPE"],
                    ),
                )
            )
        for role in self._trusted_roles(resolved):
            if (
                left.values.get(role)
                and right.values.get(role)
                and left.values[role] != right.values[role]
            ):
                conflicts.append(
                    ConflictAssessmentV1(
                        conflict_code="TRUSTED_IDENTIFIER_CONFLICT",
                        severity=ConflictSeverity.FATAL,
                        rule_version=resolved.policy.conflict_version,
                        evidence_root=digest(
                            "conflict-evidence",
                            [left.evidence.get(role), right.evidence.get(role), "TRUSTED_ID"],
                        ),
                    )
                )
        # Conflicts a deterministic rule explicitly tolerates for members that
        # agree on a trusted identifier stay recorded as evidence (NONE).
        rule = self._deterministic_rule(
            resolved, CandidateKind.SAME_ENTITY, entity_type=left.member.entity_type
        )
        tolerated: tuple[str, ...] = (
            tuple(rule.tolerated_conflicts)
            if rule is not None and self._trusted_agreement(left, right, resolved)
            else ()
        )
        for review_role in (
            ResolutionFieldRole.NAME,
            ResolutionFieldRole.ADDRESS,
            ResolutionFieldRole.DATE_OF_BIRTH,
        ):
            code = review_role.value
            if (
                left.values.get(code)
                and right.values.get(code)
                and left.values[code] != right.values[code]
                and left.source_trust_rank == right.source_trust_rank
            ):
                conflict_code = f"{code}_TRUST_TIE_CONFLICT"
                conflicts.append(
                    ConflictAssessmentV1(
                        conflict_code=conflict_code,
                        severity=(
                            ConflictSeverity.NONE
                            if conflict_code in tolerated
                            else ConflictSeverity.REVIEWABLE
                        ),
                        rule_version=resolved.policy.conflict_version,
                        evidence_root=digest(
                            "conflict-evidence",
                            [left.evidence.get(code), right.evidence.get(code), "TRUST_TIE"],
                        ),
                    )
                )
        return tuple(conflicts)

    def _decision(
        self,
        candidate: EntityCandidateV1,
        vector: CandidateFeatureVectorV1,
        conflicts: tuple[ConflictAssessmentV1, ...],
        left: RuntimeProfile,
        right: RuntimeProfile,
        resolved: Any,
    ) -> tuple[EntityLinkDecisionV1, EntityReviewRequirementV1 | None]:
        minimum = any(
            left.values.get(role.value) == right.values.get(role.value)
            and left.values.get(role.value) is not None
            for role in resolved.record.minimum_evidence_roles
        )
        thresholds = Thresholds(
            auto_link_bp=resolved.policy.auto_link_threshold_bp,
            review_bp=resolved.policy.review_threshold_bp,
            version=resolved.policy.threshold_version,
            auto_link_enabled=resolved.auto_link_enabled,
        )
        fatal = any(item.severity == ConflictSeverity.FATAL for item in conflicts)
        reviewable = any(item.severity == ConflictSeverity.REVIEWABLE for item in conflicts)
        deterministic = self._deterministic_rule(
            resolved, CandidateKind.SAME_ENTITY, entity_type=left.member.entity_type
        )
        trusted_match = deterministic is not None and self._trusted_agreement(left, right, resolved)
        reasons: tuple[str, ...]
        if fatal:
            zone = DecisionZone.NO_LINK
            reasons = ("FATAL_CONFLICT",)
        elif trusted_match and not reviewable:
            # Deterministic tier: the same authoritative identifier, no
            # disagreement on any trusted identifier and nothing to review.
            zone = DecisionZone.AUTO_LINK
            reasons = (f"DETERMINISTIC_{cast(Any, deterministic).rule_id}",)
        elif trusted_match:
            # Same trusted identifier but e.g. a different name: a person
            # must decide; the score must not silently drop it as NO_LINK.
            zone = DecisionZone.NEEDS_REVIEW
            reasons = ("TRUSTED_IDENTIFIER_MATCH", "REVIEWABLE_CONFLICT")
        elif vector.pre_conflict_score_bp < thresholds.review_bp:
            zone = DecisionZone.NO_LINK
            reasons = ("SCORE_BELOW_REVIEW",)
        elif reviewable or not minimum or not resolved.auto_link_enabled:
            zone = DecisionZone.NEEDS_REVIEW
            reasons = tuple(
                code
                for enabled, code in (
                    (reviewable, "REVIEWABLE_CONFLICT"),
                    (not minimum, "MINIMUM_EVIDENCE_NOT_MET"),
                    (not resolved.auto_link_enabled, "AUTO_LINK_NOT_PROMOTED"),
                )
                if enabled
            )
        elif vector.pre_conflict_score_bp >= thresholds.auto_link_bp:
            zone = DecisionZone.AUTO_LINK
            reasons = ("PROMOTED_POLICY_MATCH",)
        else:
            zone = DecisionZone.NEEDS_REVIEW
            reasons = ("SCORE_REVIEW_ZONE",)
        conflict_root = digest(
            "conflict-root", [item.model_dump(mode="json") for item in conflicts]
        )
        evidence_root = digest(
            "decision-evidence",
            [candidate.candidate_checksum, vector.feature_vector_checksum, conflict_root],
        )
        decision_id = digest(
            "decision-id",
            [candidate.candidate_id, candidate.candidate_version, resolved.policy.policy_checksum],
        )
        decision_material = [
            decision_id,
            zone,
            vector.pre_conflict_score_bp,
            evidence_root,
            reasons,
        ]
        decision = EntityLinkDecisionV1(
            organization_id=candidate.organization_id,
            decision_id=decision_id,
            candidate_id=candidate.candidate_id,
            candidate_version=candidate.candidate_version,
            feature_vector_checksum=vector.feature_vector_checksum,
            conflicts=conflicts,
            pre_conflict_score_bp=vector.pre_conflict_score_bp,
            auto_link_threshold_bp=thresholds.auto_link_bp,
            review_threshold_bp=thresholds.review_bp,
            minimum_evidence_satisfied=minimum,
            decision_zone=zone,
            policy_checksum=resolved.policy.policy_checksum,
            reason_codes=reasons,
            evidence_root=evidence_root,
            decision_checksum=digest("decision", decision_material),
        )
        if zone != DecisionZone.NEEDS_REVIEW:
            return decision, None
        requirement_material = [
            candidate.candidate_checksum,
            vector.feature_vector_checksum,
            conflict_root,
            thresholds.checksum,
            reasons,
        ]
        requirement = EntityReviewRequirementV1(
            organization_id=candidate.organization_id,
            review_requirement_id=digest("review-requirement-id", requirement_material),
            candidate_id=candidate.candidate_id,
            candidate_version=candidate.candidate_version,
            candidate_checksum=candidate.candidate_checksum,
            ordered_member_version_ids=(
                candidate.left_member_version_id,
                candidate.right_member_version_id,
            ),
            feature_vector_checksum=vector.feature_vector_checksum,
            conflict_root=conflict_root,
            threshold_policy_checksum=thresholds.checksum,
            reason_codes=reasons,
            requirement_checksum=digest("review-requirement", requirement_material),
        )
        return decision, requirement

    def _prefetch_entities(self, organization_id: str, member_ids: tuple[str, ...]) -> None:
        """Warm the member->entity and entity->head caches for ``member_ids``."""
        member_cache = getattr(self, "_current_entity_cache", None)
        head_cache = getattr(self, "_entity_head_cache", None)
        if not isinstance(member_cache, dict) or not isinstance(head_cache, dict):
            return
        unknown = tuple(dict.fromkeys(item for item in member_ids if item not in member_cache))
        if unknown:
            with self.uow_factory() as uow:
                heads = uow.store.get_many("member_entity_heads", organization_id, unknown)
            for member_id in unknown:
                value = heads.get(member_id)
                member_cache[member_id] = (
                    str(value["entity_id"]) if isinstance(value, dict) else None
                )
        entity_ids = tuple(
            dict.fromkeys(
                entity_id
                for member_id in member_ids
                if (entity_id := member_cache.get(member_id)) is not None
                and entity_id not in head_cache
            )
        )
        if entity_ids:
            with self.uow_factory() as uow:
                entity_heads = uow.store.get_many("entity_heads", organization_id, entity_ids)
            for entity_id in entity_ids:
                head_cache[entity_id] = entity_heads.get(entity_id)

    def _current_entity(self, organization_id: str, member_id: str) -> str | None:
        cache = getattr(self, "_current_entity_cache", None)
        if isinstance(cache, dict) and member_id in cache:
            return cast(str | None, cache[member_id])
        with self.uow_factory() as uow:
            value = uow.store.get("member_entity_heads", organization_id, member_id)
        entity_id = str(value["entity_id"]) if isinstance(value, dict) else None
        if isinstance(cache, dict):
            cache[member_id] = entity_id
        return entity_id

    @staticmethod
    def _human_decisions(
        store: Any, organization_id: str, candidate_ids: tuple[str, ...]
    ) -> dict[str, Any]:
        """Durable operator review decisions keyed by candidate id."""
        reader = getattr(store, "get_many", None)
        if not callable(reader):
            return {}
        try:
            found = reader("review_decisions", organization_id, candidate_ids)
        except ValueError:  # a store without the review-decision collection
            return {}
        return {
            key: (value.model_dump(mode="json") if hasattr(value, "model_dump") else value)
            for key, value in found.items()
        }

    def _relation_candidate_decision(
        self,
        source: RuntimeProfile,
        target: RuntimeProfile,
        rule: Any,
        resolved: Any,
        input_root: str,
        head: Any | None,
        human: Any | None = None,
    ) -> tuple[
        EntityCandidateV1,
        CandidateFeatureVectorV1,
        EntityLinkDecisionV1,
        EntityReviewRequirementV1 | None,
    ]:
        organization_id = source.member.organization_id
        left, right = sorted((source.member.member_version_id, target.member.member_version_id))
        candidate_id = digest(
            "candidate-id",
            [organization_id, left, right, CandidateKind.TYPED_RELATION, rule.relation_type],
        )
        work_root = digest(
            "relation-work-manifest",
            [input_root, left, right, rule.relation_type, resolved.policy.policy_checksum],
        )
        same_input = (
            isinstance(head, dict)
            and head.get("policy_checksum") == resolved.policy.policy_checksum
            and head.get("work_manifest_root") == work_root
        )
        version = (
            int(head["candidate_version"])
            if same_input
            else int(head["candidate_version"]) + 1
            if isinstance(head, dict)
            else 1
        )
        evidence_root = digest(
            "typed-relation-evidence",
            [
                source.evidence[rule.source_role.value],
                target.evidence[rule.target_role.value],
                rule.relation_type,
            ],
        )
        admission = BlockAdmissionV1(
            block_code=f"{rule.relation_type.value}_BY_{rule.source_role.value}",
            block_version=resolved.policy.blocking_version,
            priority=100,
            evidence_root=evidence_root,
        )
        predecessor_candidate_id = (
            candidate_id if isinstance(head, dict) and not same_input else None
        )
        candidate_material = [
            candidate_id,
            version,
            left,
            right,
            rule.relation_type,
            admission.model_dump(mode="json"),
            0,
            work_root,
            resolved.policy.policy_checksum,
            predecessor_candidate_id,
        ]
        candidate = EntityCandidateV1(
            organization_id=organization_id,
            candidate_id=candidate_id,
            candidate_version=version,
            candidate_kind=CandidateKind.TYPED_RELATION,
            relation_type=rule.relation_type,
            left_member_version_id=left,
            right_member_version_id=right,
            admitted_by=(admission,),
            policy_checksum=resolved.policy.policy_checksum,
            work_manifest_root=work_root,
            predecessor_candidate_id=predecessor_candidate_id,
            candidate_checksum=digest("candidate", candidate_material),
        )
        feature = CandidateFeatureV1(
            feature_code="EXACT_TYPED_REFERENCE",
            feature_version=resolved.policy.feature_version,
            availability=FeatureAvailability.OBSERVED,
            value_bp=10_000,
            weight_bp=10_000,
            contribution=100_000_000,
            evidence_root=evidence_root,
        )
        vector = CandidateFeatureVectorV1(
            candidate_id=candidate_id,
            candidate_version=version,
            feature_profile_version=resolved.policy.feature_version,
            features=(feature,),
            fixed_denominator=10_000,
            pre_conflict_score_bp=10_000,
            feature_vector_checksum=digest(
                "feature-vector", [candidate_id, version, feature.model_dump(mode="json")]
            ),
        )
        deterministic = self._deterministic_rule(
            resolved, CandidateKind.TYPED_RELATION, relation_type=rule.relation_type
        )
        reasons: tuple[str, ...]
        review_outcome_checksum: str | None = None
        if (
            isinstance(human, dict)
            and human.get("candidate_checksum") == candidate.candidate_checksum
            and human.get("action") in {"APPROVE", "REJECT"}
        ):
            # An operator already closed this exact candidate version: honour
            # the durable decision instead of re-opening the same review.
            approved = human["action"] == "APPROVE"
            zone = DecisionZone.AUTO_LINK if approved else DecisionZone.NO_LINK
            reasons = ("HUMAN_REVIEW_APPROVED" if approved else "HUMAN_REVIEW_REJECTED",)
            review_outcome_checksum = str(human["record_checksum"])
        elif rule.review_required:
            zone, reasons = DecisionZone.NEEDS_REVIEW, ("TYPED_RELATION_REVIEW_REQUIRED",)
        elif deterministic is not None:
            # An exact typed reference (order.customer_code == customer code)
            # is the deterministic tier: no probabilistic promotion needed.
            zone, reasons = DecisionZone.AUTO_LINK, (f"DETERMINISTIC_{deterministic.rule_id}",)
        elif not resolved.auto_link_enabled:
            zone, reasons = DecisionZone.NEEDS_REVIEW, ("AUTO_LINK_NOT_PROMOTED",)
        else:
            zone, reasons = DecisionZone.AUTO_LINK, ("PROMOTED_TYPED_RELATION",)
        conflict_root = digest("conflict-root", [])
        decision_id = digest(
            "decision-id", [candidate_id, version, resolved.policy.policy_checksum]
        )
        decision = EntityLinkDecisionV1(
            organization_id=organization_id,
            decision_id=decision_id,
            candidate_id=candidate_id,
            candidate_version=version,
            feature_vector_checksum=vector.feature_vector_checksum,
            conflicts=(),
            pre_conflict_score_bp=10_000,
            auto_link_threshold_bp=resolved.policy.auto_link_threshold_bp,
            review_threshold_bp=resolved.policy.review_threshold_bp,
            minimum_evidence_satisfied=True,
            decision_zone=zone,
            policy_checksum=resolved.policy.policy_checksum,
            review_outcome_checksum=review_outcome_checksum,
            reason_codes=reasons,
            evidence_root=evidence_root,
            decision_checksum=digest("decision", [decision_id, zone, evidence_root, reasons]),
        )
        if zone != DecisionZone.NEEDS_REVIEW:
            return candidate, vector, decision, None
        threshold_checksum = Thresholds(
            auto_link_bp=resolved.policy.auto_link_threshold_bp,
            review_bp=resolved.policy.review_threshold_bp,
            version=resolved.policy.threshold_version,
            auto_link_enabled=resolved.auto_link_enabled,
        ).checksum
        requirement_material = [
            candidate.candidate_checksum,
            vector.feature_vector_checksum,
            conflict_root,
            threshold_checksum,
            reasons,
        ]
        requirement = EntityReviewRequirementV1(
            organization_id=organization_id,
            review_requirement_id=digest("review-requirement-id", requirement_material),
            candidate_id=candidate_id,
            candidate_version=version,
            candidate_checksum=candidate.candidate_checksum,
            ordered_member_version_ids=(left, right),
            feature_vector_checksum=vector.feature_vector_checksum,
            conflict_root=conflict_root,
            threshold_policy_checksum=threshold_checksum,
            reason_codes=reasons,
            requirement_checksum=digest("review-requirement", requirement_material),
        )
        return candidate, vector, decision, requirement

    def _entity_head(self, organization_id: str, entity_id: str) -> str | None:
        with self.uow_factory() as uow:
            value = uow.store.get("entity_heads", organization_id, entity_id)
        if isinstance(value, dict):
            return cast(str | None, value.get("snapshot_id"))
        if isinstance(value, CanonicalEntitySnapshotV1):
            return value.snapshot_id
        return None

    def _attributes(
        self, profiles: tuple[RuntimeProfile, ...], resolved: Any
    ) -> tuple[CanonicalAttributeV1, ...]:
        attributes: list[CanonicalAttributeV1] = []
        for binding in resolved.schema.field_bindings:
            evidence = tuple(
                AttributeEvidence(
                    profile.evidence[binding.role.value],
                    profile.source_trust_rank,
                    int(profile.member.normalized_output_version),
                    profile.member.member_version_id,
                )
                for profile in profiles
                if binding.role.value in profile.values
            )
            if not evidence:
                continue
            selected = select_attribute(evidence, rule_version=resolved.policy.survivorship_version)
            material = [
                binding.canonical_path,
                selected.selected.evidence_id,
                [item.evidence_id for item in selected.alternatives],
                resolved.policy.survivorship_version,
            ]
            attributes.append(
                CanonicalAttributeV1(
                    canonical_path=binding.canonical_path,
                    selected_evidence_id=selected.selected.evidence_id,
                    contributor_evidence_ids=tuple(item.evidence_id for item in evidence),
                    alternative_evidence_ids=tuple(
                        item.evidence_id for item in selected.alternatives
                    ),
                    source_trust_rank=selected.selected.trust_rank,
                    survivorship_rule_id="POLICY_SOURCE_TRUST_VALIDITY_MEMBER",
                    survivorship_rule_version=resolved.policy.survivorship_version,
                    selection_reason="SOURCE_TRUST_AND_VALIDITY",
                    attribute_checksum=digest("canonical-attribute", material),
                )
            )
        return tuple(attributes)

    def _ensure_entity_group(
        self,
        profiles: tuple[RuntimeProfile, ...],
        resolved: Any,
        decision_ids: dict[str, str],
        *,
        inherit_predecessor: bool = True,
    ) -> CanonicalEntitySnapshotV1:
        profile = min(profiles, key=lambda item: item.member.member_version_id)
        organization_id = profile.member.organization_id
        existing_entities: set[str] = set()
        for item in profiles:
            entity_id = self._current_entity(organization_id, item.member.member_version_id)
            if (
                entity_id is None
                and inherit_predecessor
                and item.member.predecessor_member_version_id
            ):
                entity_id = self._current_entity(
                    organization_id, item.member.predecessor_member_version_id
                )
            if entity_id is not None:
                existing_entities.add(entity_id)
        if len(existing_entities) > 1:
            raise ValueError("L2-M05-MERGE-REQUIRES-PROPOSAL")
        existing_entity = next(iter(existing_entities), None)
        entity_digest = digest(
            "entity-id",
            [
                organization_id,
                profile.member.logical_member_id,
                None if inherit_predecessor else profile.member.member_version_id,
            ],
        )
        entity_id = existing_entity or f"ent_{entity_digest[:32]}"
        entity_head_cache = getattr(self, "_entity_head_cache", None)
        if isinstance(entity_head_cache, dict) and entity_id in entity_head_cache:
            current = entity_head_cache[entity_id]
        else:
            with self.uow_factory() as uow:
                current = uow.store.get("entity_heads", organization_id, entity_id)
            if isinstance(entity_head_cache, dict):
                entity_head_cache[entity_id] = current
        if isinstance(current, dict):
            current = CanonicalEntitySnapshotV1.model_validate(current)
        if current is not None and inherit_predecessor:
            remaining_ids = set(current.member_version_ids) - {
                item.member.predecessor_member_version_id
                for item in profiles
                if item.member.predecessor_member_version_id
            }
            for item in profiles:
                if not item.member.predecessor_member_version_id:
                    continue
                for remaining_id in sorted(remaining_ids):
                    remaining = self._load_profile(organization_id, remaining_id)
                    if any(
                        conflict.severity == ConflictSeverity.FATAL
                        for conflict in self._conflicts(item, remaining, resolved)
                    ):
                        raise ValueError("L2-M05-SPLIT-REQUIRES-PROPOSAL")
        incoming_ids = {item.member.member_version_id for item in profiles}
        if isinstance(current, CanonicalEntitySnapshotV1) and incoming_ids.issubset(
            current.member_version_ids
        ):
            return current
        superseded_ids = {
            item.member.predecessor_member_version_id
            for item in profiles
            if item.member.predecessor_member_version_id
        }
        members = tuple(
            sorted(
                incoming_ids
                if current is None
                else incoming_ids | (set(current.member_version_ids) - superseded_ids)
            )
        )
        version = 1 if current is None else current.snapshot_version + 1
        predecessor = None if current is None else current.snapshot_id
        snapshot_id = digest(
            "snapshot-id", [entity_id, version, members, resolved.policy.policy_checksum]
        )
        known_profiles = {item.member.member_version_id: item for item in profiles}
        if current is not None:
            for member_id in members:
                if member_id not in known_profiles:
                    known_profiles[member_id] = self._load_profile(organization_id, member_id)
        attributes = self._attributes(tuple(known_profiles.values()), resolved)
        snapshot_material = [
            entity_id,
            version,
            members,
            [item.attribute_checksum for item in attributes],
            predecessor,
            resolved.policy.policy_checksum,
        ]
        snapshot = CanonicalEntitySnapshotV1(
            organization_id=organization_id,
            entity_id=entity_id,
            entity_type=profile.member.entity_type,
            snapshot_id=snapshot_id,
            snapshot_version=version,
            member_version_ids=members,
            attributes=attributes,
            policy_checksum=resolved.policy.policy_checksum,
            predecessor_snapshot_id=predecessor,
            snapshot_checksum=digest("snapshot", snapshot_material),
        )
        memberships = tuple(
            EntityMembershipV1(
                entity_id=entity_id,
                snapshot_id=snapshot.snapshot_id,
                member_version_id=item.member.member_version_id,
                decision_id=decision_ids.get(
                    item.member.member_version_id,
                    digest("singleton-decision", item.member.member_version_id),
                ),
                state=MembershipState.ACTIVE,
                valid_from=item.member.valid_from,
            )
            for item in profiles
        )
        if resolved.policy.policy_id == "development-m05-resolution":
            self._pending_snapshots.append((snapshot.snapshot_id, snapshot))
            self._pending_entity_heads.append((entity_id, snapshot))
            self._pending_member_entity_heads.extend(
                (
                    item.member.member_version_id,
                    {"entity_id": entity_id, "snapshot_id": snapshot.snapshot_id},
                )
                for item in profiles
            )
            self._pending_memberships.extend(
                (
                    digest("membership", membership.model_dump(mode="json")),
                    membership,
                )
                for membership in memberships
            )
        else:
            with self.uow_factory() as uow:
                uow.store.append("snapshots", organization_id, snapshot.snapshot_id, snapshot)
                uow.store.compare_and_swap(
                    organization_id,
                    entity_id,
                    None if current is None else current.snapshot_checksum,
                    snapshot,
                )
                for item, membership in zip(profiles, memberships, strict=True):
                    member_id = item.member.member_version_id
                    uow.store.upsert(
                        "member_entity_heads",
                        organization_id,
                        member_id,
                        {"entity_id": entity_id, "snapshot_id": snapshot.snapshot_id},
                    )
                    uow.store.append(
                        "memberships",
                        organization_id,
                        digest("membership", membership.model_dump(mode="json")),
                        membership,
                    )
                uow.commit()
        if isinstance(entity_head_cache, dict):
            entity_head_cache[entity_id] = snapshot
        current_entity_cache = getattr(self, "_current_entity_cache", None)
        if isinstance(current_entity_cache, dict):
            for item in profiles:
                current_entity_cache[item.member.member_version_id] = entity_id
        return snapshot

    def execute(
        self, outputs: tuple[NormalizedRecordV1 | NormalizedArtifactV1, ...], input_root: str
    ) -> ResolutionRuntimeResult:
        profiles = self._profiles(outputs)
        profile_by_id = {profile.member.member_version_id: profile for profile in profiles}
        candidates: list[EntityCandidateV1] = []
        vectors: list[CandidateFeatureVectorV1] = []
        decisions: list[EntityLinkDecisionV1] = []
        requirements: list[EntityReviewRequirementV1] = []
        snapshots: dict[str, CanonicalEntitySnapshotV1] = {}
        relations: list[EntityRelationV1] = []
        transitions: list[EntityTransitionV1] = []
        policy_checksums: set[str] = set()
        seen_candidate_ids: set[str] = set()
        conflict_records: list[tuple[str, tuple[Any, ...]]] = []
        self._pending_snapshots: list[tuple[str, Any]] = []
        self._pending_entity_heads: list[tuple[str, Any]] = []
        self._pending_member_entity_heads: list[tuple[str, Any]] = []
        self._pending_memberships: list[tuple[str, Any]] = []

        self._persist_profiles(profiles)
        if profiles:
            organization_id = profiles[0].member.organization_id
            member_ids = tuple(
                dict.fromkeys(
                    member_id
                    for profile in profiles
                    for member_id in (
                        profile.member.member_version_id,
                        profile.member.predecessor_member_version_id,
                    )
                    if member_id is not None
                )
            )
            with self.uow_factory() as uow:
                member_heads = uow.store.get_many(
                    "member_entity_heads", organization_id, member_ids
                )
            self._current_entity_cache = {
                member_id: (str(value["entity_id"]) if isinstance(value, dict) else None)
                for member_id in member_ids
                for value in (member_heads.get(member_id),)
            }
            candidate_entity_ids = tuple(
                {
                    "ent_"
                    + digest(
                        "entity-id",
                        [organization_id, profile.member.logical_member_id, None],
                    )[:32]
                    for profile in profiles
                }
                | {
                    entity_id
                    for entity_id in self._current_entity_cache.values()
                    if entity_id is not None
                }
            )
            with self.uow_factory() as uow:
                self._entity_head_cache = uow.store.get_many(
                    "entity_heads", organization_id, candidate_entity_ids
                )
            for entity_id in candidate_entity_ids:
                self._entity_head_cache.setdefault(entity_id, None)

        output_by_checksum = {
            (output.organization_id, output.output_checksum): output for output in outputs
        }
        resolved_by_member = {
            profile.member.member_version_id: self._resolved(
                output_by_checksum[
                    (profile.member.organization_id, profile.member.normalized_output_checksum)
                ]
            )
            for profile in profiles
        }
        purged_now: dict[str, int] = {}
        # Pass 1 - blocking for the whole page against one index snapshot plus
        # the members admitted earlier in this page (same order semantics as
        # the former one-member-at-a-time lookup/add loop).
        blocked: list[tuple[RuntimeProfile, Any, list[tuple[str, list[BlockAdmissionV1]]]]] = []
        if profiles:
            organization_id = profiles[0].member.organization_id
            page_blocks = [
                (
                    profile,
                    resolved_by_member[profile.member.member_version_id],
                    self._blocks(profile, resolved_by_member[profile.member.member_version_id]),
                )
                for profile in profiles
            ]
            lookup_limit = (
                max(
                    resolved.policy.limits.max_candidates_per_member
                    for _, resolved, _ in page_blocks
                )
                + 1
            )
            indexed = self._lookup_many(
                organization_id,
                (key for _, _, blocks in page_blocks for _, key, _ in blocks),
                lookup_limit,
            )
            admitted_in_page: dict[str, list[str]] = {}
            index_entries: list[tuple[str, str, str, str, str]] = []
            for profile, resolved, blocks in page_blocks:
                policy_checksums.add(resolved.policy.policy_checksum)
                member_id = profile.member.member_version_id
                max_candidates = resolved.policy.limits.max_candidates_per_member
                block_hits: dict[str, list[BlockAdmissionV1]] = {}
                for block_code, digest_key, evidence_root in blocks:
                    sharing = sorted(
                        set(indexed.get(digest_key, ())) | set(admitted_in_page.get(digest_key, ()))
                    )[: max_candidates + 1]
                    others = [other_id for other_id in sharing if other_id != member_id]
                    admitted_in_page.setdefault(digest_key, []).append(member_id)
                    index_entries.append(
                        (
                            digest_key,
                            member_id,
                            block_code,
                            resolved.policy.blocking_version,
                            evidence_root,
                        )
                    )
                    # Block purging: a key shared by more members than one
                    # member may be compared with (e.g. one of 24 synthetic
                    # addresses shared by ~500 records) carries no
                    # discriminating evidence.  It is still indexed but admits
                    # no candidates, instead of failing the whole step.
                    if len(others) > max_candidates:
                        self.purged_blocks[block_code] = self.purged_blocks.get(block_code, 0) + 1
                        purged_now[block_code] = purged_now.get(block_code, 0) + 1
                        continue
                    for other_id in others:
                        block_hits.setdefault(other_id, []).append(
                            BlockAdmissionV1(
                                block_code=block_code,
                                block_version=resolved.policy.blocking_version,
                                priority=100 if block_code.startswith("EXACT") else 50,
                                evidence_root=evidence_root,
                            )
                        )
                ranked = sorted(
                    block_hits.items(),
                    key=lambda item: (-max(admission.priority for admission in item[1]), item[0]),
                )
                # Bounded candidate rank (as ``generate_candidates``): keep the
                # strongest admissions rather than failing the unit.
                blocked.append((profile, resolved, ranked[:max_candidates]))
            self._add_many(organization_id, index_entries)

            # Pass 2 - load every referenced earlier member in one read.
            missing_profile_ids = tuple(
                dict.fromkeys(
                    other_id
                    for _, _, ranked in blocked
                    for other_id, _ in ranked
                    if other_id not in profile_by_id
                )
            )
            if missing_profile_ids:
                profile_by_id.update(self._load_profiles(organization_id, missing_profile_ids))

            pending: list[
                tuple[
                    RuntimeProfile,
                    Any,
                    int,
                    RuntimeProfile,
                    str,
                    str,
                    str,
                    tuple[BlockAdmissionV1, ...],
                ]
            ] = []
            for profile, resolved, ranked in blocked:
                for rank, (other_id, admissions) in enumerate(ranked):
                    other = profile_by_id.get(other_id)
                    if other is None:
                        raise ValueError("L2-M05-MEMBER-PROFILE-NOT-FOUND")
                    if other.member.entity_type != profile.member.entity_type:
                        continue
                    left, right = sorted(
                        (profile.member.member_version_id, other.member.member_version_id)
                    )
                    candidate_id = digest(
                        "candidate-id",
                        [organization_id, left, right, CandidateKind.SAME_ENTITY, None],
                    )
                    if candidate_id in seen_candidate_ids:
                        continue
                    seen_candidate_ids.add(candidate_id)
                    pending.append(
                        (
                            profile,
                            resolved,
                            rank,
                            other,
                            left,
                            right,
                            candidate_id,
                            tuple(admissions),
                        )
                    )
            candidate_heads: dict[str, Any] = {}
            if pending:
                with self.uow_factory() as uow:
                    candidate_heads = uow.store.get_many(
                        "candidate_pair_heads",
                        organization_id,
                        tuple(item[6] for item in pending),
                    )
            page_member_ids = tuple(item.member.member_version_id for item in profiles)
            work_roots: dict[str, str] = {}

            # Pass 3 - features, conflicts and decisions per candidate pair.
            for profile, resolved, rank, other, left, right, candidate_id, admitted in pending:
                policy_checksum = resolved.policy.policy_checksum
                work_root = work_roots.get(policy_checksum)
                if work_root is None:
                    work_root = digest(
                        "work-manifest", [input_root, page_member_ids, policy_checksum]
                    )
                    work_roots[policy_checksum] = work_root
                candidate_head = candidate_heads.get(candidate_id)
                same_candidate_input = (
                    isinstance(candidate_head, dict)
                    and candidate_head.get("policy_checksum") == policy_checksum
                    and candidate_head.get("work_manifest_root") == work_root
                )
                candidate_version = (
                    int(candidate_head["candidate_version"])
                    if same_candidate_input
                    else (
                        int(candidate_head["candidate_version"]) + 1
                        if isinstance(candidate_head, dict)
                        else 1
                    )
                )
                predecessor_candidate_id = (
                    candidate_id
                    if isinstance(candidate_head, dict) and not same_candidate_input
                    else None
                )
                material = [
                    candidate_id,
                    candidate_version,
                    left,
                    right,
                    [item.model_dump(mode="json") for item in admitted],
                    rank,
                    work_root,
                    policy_checksum,
                    predecessor_candidate_id,
                ]
                candidate = EntityCandidateV1(
                    organization_id=organization_id,
                    candidate_id=candidate_id,
                    candidate_version=candidate_version,
                    candidate_kind=CandidateKind.SAME_ENTITY,
                    left_member_version_id=left,
                    right_member_version_id=right,
                    admitted_by=tuple(
                        sorted(admitted, key=lambda item: (-item.priority, item.block_code))
                    ),
                    bounded_rank=rank,
                    policy_checksum=policy_checksum,
                    work_manifest_root=work_root,
                    predecessor_candidate_id=predecessor_candidate_id,
                    candidate_checksum=digest("candidate", material),
                )
                left_profile = profile if profile.member.member_version_id == left else other
                right_profile = other if other.member.member_version_id == right else profile
                vector = self._features(left_profile, right_profile, resolved, candidate_id)
                conflicts = self._conflicts(left_profile, right_profile, resolved)
                decision, requirement = self._decision(
                    candidate, vector, conflicts, left_profile, right_profile, resolved
                )
                candidates.append(candidate)
                if len(candidates) > resolved.policy.limits.max_pairs_per_unit:
                    raise ValueError("L2-M05-PAIR-LIMIT-EXCEEDED")
                vectors.append(vector)
                decisions.append(decision)
                if requirement is not None:
                    requirements.append(requirement)
                conflict_records.append(
                    (
                        digest(
                            "candidate-conflicts",
                            [
                                candidate.candidate_id,
                                candidate.candidate_version,
                                candidate.candidate_checksum,
                                [item.model_dump(mode="json") for item in conflicts],
                            ],
                        ),
                        tuple(conflicts),
                    )
                )

        if candidates:
            organization_id = candidates[0].organization_id
            with self.uow_factory() as uow:
                uow.store.append_many(
                    "candidates",
                    organization_id,
                    tuple(
                        (
                            digest(
                                "candidate-storage-id",
                                item.model_dump(mode="json"),
                            ),
                            item,
                        )
                        for item in candidates
                    ),
                )
                uow.store.upsert_many(
                    "candidate_pair_heads",
                    organization_id,
                    tuple(
                        (
                            item.candidate_id,
                            {
                                "candidate_id": item.candidate_id,
                                "candidate_version": item.candidate_version,
                                "candidate_checksum": item.candidate_checksum,
                                "policy_checksum": item.policy_checksum,
                                "work_manifest_root": item.work_manifest_root,
                            },
                        )
                        for item in candidates
                    ),
                )
                uow.store.append_many(
                    "features",
                    organization_id,
                    tuple(
                        (
                            digest("feature-storage-id", item.model_dump(mode="json")),
                            item,
                        )
                        for item in vectors
                    ),
                )
                uow.store.append_many("conflicts", organization_id, tuple(conflict_records))
                uow.store.append_many(
                    "decisions",
                    organization_id,
                    tuple(
                        (
                            digest("decision-storage-id", item.model_dump(mode="json")),
                            item,
                        )
                        for item in decisions
                    ),
                )
                uow.store.append_many(
                    "review_requirements",
                    organization_id,
                    tuple(
                        (
                            digest(
                                "review-requirement-storage-id",
                                item.model_dump(mode="json"),
                            ),
                            item,
                        )
                        for item in requirements
                    ),
                )
                uow.commit()

        parent = {member_id: member_id for member_id in profile_by_id}

        def find(member_id: str) -> str:
            while parent[member_id] != member_id:
                parent[member_id] = parent[parent[member_id]]
                member_id = parent[member_id]
            return member_id

        decision_ids: dict[str, str] = {}
        for decision, candidate in zip(decisions, candidates, strict=True):
            if decision.decision_zone != DecisionZone.AUTO_LINK:
                continue
            left_root = find(candidate.left_member_version_id)
            right_root = find(candidate.right_member_version_id)
            parent[max(left_root, right_root)] = min(left_root, right_root)
            decision_ids[candidate.left_member_version_id] = decision.decision_id
            decision_ids[candidate.right_member_version_id] = decision.decision_id

        groups: dict[str, list[RuntimeProfile]] = {}
        for profile in profile_by_id.values():
            groups.setdefault(find(profile.member.member_version_id), []).append(profile)
        current_member_ids = {profile.member.member_version_id for profile in profiles}
        if profiles:
            # Earlier members auto-linked with this page join their existing
            # entity: read their entity heads in one round trip, not per member.
            self._prefetch_entities(
                profiles[0].member.organization_id,
                tuple(
                    item.member.member_version_id
                    for grouped_profiles in groups.values()
                    if len(grouped_profiles) > 1
                    for item in grouped_profiles
                ),
            )

        for grouped_profiles in groups.values():
            grouped = tuple(grouped_profiles)
            current_profiles = tuple(
                item for item in grouped if item.member.member_version_id in current_member_ids
            )
            if not current_profiles:
                continue
            profile = current_profiles[0]
            resolved = resolved_by_member[profile.member.member_version_id]
            prior_snapshots_by_member: dict[str, str] = {}
            for item in current_profiles:
                predecessor_id = item.member.predecessor_member_version_id
                if predecessor_id is None:
                    continue
                predecessor_entity = self._current_entity(
                    item.member.organization_id, predecessor_id
                )
                predecessor_snapshot = (
                    self._entity_head(item.member.organization_id, predecessor_entity)
                    if predecessor_entity
                    else None
                )
                if predecessor_snapshot is not None:
                    prior_snapshots_by_member[item.member.member_version_id] = predecessor_snapshot
            try:
                current = self._ensure_entity_group(grouped, resolved, decision_ids)
            except ValueError as error:
                if str(error) == "L2-M05-SPLIT-REQUIRES-PROPOSAL":
                    predecessor_id = next(
                        item.member.predecessor_member_version_id
                        for item in current_profiles
                        if item.member.predecessor_member_version_id
                    )
                    prior_entity = self._current_entity(
                        profile.member.organization_id, predecessor_id
                    )
                    prior_snapshot = (
                        self._entity_head(profile.member.organization_id, prior_entity)
                        if prior_entity
                        else None
                    )
                    if prior_snapshot is None:
                        raise ValueError("L2-M05-SPLIT-SOURCE-SNAPSHOT-NOT-FOUND") from error
                    with self.uow_factory() as uow:
                        prior_head = uow.store.get(
                            "entity_heads",
                            profile.member.organization_id,
                            cast(str, prior_entity),
                        )
                    if isinstance(prior_head, dict):
                        prior_head = CanonicalEntitySnapshotV1.model_validate(prior_head)
                    if not isinstance(prior_head, CanonicalEntitySnapshotV1):
                        raise ValueError("L2-M05-SPLIT-SOURCE-SNAPSHOT-NOT-FOUND") from error
                    material = [
                        prior_snapshot,
                        tuple(sorted(item.member.member_version_id for item in current_profiles)),
                    ]
                    proposal = EntityTransitionV1(
                        organization_id=profile.member.organization_id,
                        transition_id=digest("split-proposal-id", material),
                        transition_kind=TransitionKind.SPLIT,
                        state=TransitionState.PROPOSED,
                        source_snapshot_ids=(prior_snapshot,),
                        anchor_member_version_id=profile.member.member_version_id,
                        added_member_ids=tuple(
                            sorted(item.member.member_version_id for item in current_profiles)
                        ),
                        removed_member_ids=(predecessor_id,),
                        successor_snapshot_ids=(),
                        conservation_checksum=digest("split-conservation", material),
                        transition_checksum=digest("split-proposal", material),
                    )
                    transitions.append(proposal)
                    with self.uow_factory() as uow:
                        uow.store.append(
                            "transitions",
                            proposal.organization_id,
                            proposal.transition_id,
                            proposal,
                        )
                        uow.commit()
                    snapshots[prior_head.snapshot_id] = prior_head
                    continue
                if str(error) != "L2-M05-MERGE-REQUIRES-PROPOSAL":
                    raise
                current = self._ensure_entity_group((profile,), resolved, decision_ids)
                source_snapshots = tuple(
                    sorted(
                        {
                            head
                            for item in grouped
                            if (
                                entity_id := self._current_entity(
                                    item.member.organization_id, item.member.member_version_id
                                )
                            )
                            and (head := self._entity_head(item.member.organization_id, entity_id))
                        }
                    )
                )
                material = [
                    source_snapshots,
                    tuple(sorted(item.member.member_version_id for item in grouped)),
                ]
                proposal = EntityTransitionV1(
                    organization_id=profile.member.organization_id,
                    transition_id=digest("merge-proposal-id", material),
                    transition_kind=TransitionKind.MERGE,
                    state=TransitionState.PROPOSED,
                    source_snapshot_ids=source_snapshots,
                    anchor_member_version_id=profile.member.member_version_id,
                    added_member_ids=tuple(
                        sorted(item.member.member_version_id for item in grouped)
                    ),
                    removed_member_ids=(),
                    successor_snapshot_ids=(),
                    conservation_checksum=digest("merge-conservation", material),
                    transition_checksum=digest("merge-proposal", material),
                )
                transitions.append(proposal)
                with self.uow_factory() as uow:
                    uow.store.append(
                        "transitions", proposal.organization_id, proposal.transition_id, proposal
                    )
                    uow.commit()
            snapshots[current.snapshot_id] = current
            for corrected in current_profiles:
                if not corrected.member.predecessor_member_version_id:
                    continue
                transition_material = [
                    corrected.member.predecessor_member_version_id,
                    corrected.member.member_version_id,
                    prior_snapshots_by_member.get(corrected.member.member_version_id),
                    current.snapshot_id,
                ]
                transition = EntityTransitionV1(
                    organization_id=corrected.member.organization_id,
                    transition_id=digest("correction-transition-id", transition_material),
                    transition_kind=TransitionKind.CORRECTION,
                    state=TransitionState.APPLIED,
                    source_snapshot_ids=(
                        prior_snapshots_by_member.get(
                            corrected.member.member_version_id, current.snapshot_id
                        ),
                    ),
                    anchor_member_version_id=corrected.member.member_version_id,
                    added_member_ids=(corrected.member.member_version_id,),
                    removed_member_ids=(corrected.member.predecessor_member_version_id,),
                    successor_snapshot_ids=(current.snapshot_id,),
                    conservation_checksum=digest("correction-conservation", transition_material),
                    transition_checksum=digest("correction-transition", transition_material),
                )
                transitions.append(transition)
                with self.uow_factory() as uow:
                    uow.store.append(
                        "transitions",
                        transition.organization_id,
                        transition.transition_id,
                        transition,
                    )
                    uow.commit()

        if profiles and self._pending_snapshots:
            organization_id = profiles[0].member.organization_id
            with self.uow_factory() as uow:
                uow.store.append_many("snapshots", organization_id, self._pending_snapshots)
                uow.store.upsert_many("entity_heads", organization_id, self._pending_entity_heads)
                uow.store.upsert_many(
                    "member_entity_heads",
                    organization_id,
                    self._pending_member_entity_heads,
                )
                uow.store.append_many("memberships", organization_id, self._pending_memberships)
                uow.commit()

        entity_by_member = {
            member_id: snapshot.entity_id
            for snapshot in snapshots.values()
            for member_id in snapshot.member_version_ids
        }
        resolved_by_type: dict[str, Any] = {}
        for profile in profiles:
            resolved_by_type[profile.member.entity_type.value] = resolved_by_member[
                profile.member.member_version_id
            ]
        relation_rules: dict[str, tuple[Any, Any]] = {}
        if profiles:
            organization_id = profiles[0].member.organization_id
            current_assignments = getattr(self.policy_catalog, "list_current_assignments", None)
            assignments: Iterable[EntitySchemaAssignmentV1] = (
                current_assignments(organization_id)
                if callable(current_assignments)
                else (
                    EntitySchemaAssignmentV1.model_validate(item)
                    for item in self.policy_catalog.list_assignments(organization_id)
                )
            )
            for assignment in assignments:
                for rule in assignment.relation_rules:
                    resolved = resolved_by_type.get(rule.source_type.value) or resolved_by_type.get(
                        rule.target_type.value
                    )
                    if resolved is None:
                        continue
                    relation_rules[rule.model_dump_json()] = (rule, resolved)

        relation_candidates: list[EntityCandidateV1] = []
        relation_vectors: list[CandidateFeatureVectorV1] = []
        relation_decisions: list[EntityLinkDecisionV1] = []
        relation_requirements: list[EntityReviewRequirementV1] = []
        linked: list[tuple[Any, Any, RuntimeProfile, RuntimeProfile, EntityLinkDecisionV1]] = []

        for rule, rule_policy in relation_rules.values():
            if CandidateKind.TYPED_RELATION not in rule_policy.record.allowed_candidate_kinds:
                continue
            organization_id = profiles[0].member.organization_id
            organization_key = self.block_key_provider(organization_id)
            # Role-specific key space: one relation type can be reached through
            # several references (code, phone, email...).
            block_code = (
                f"RELATION_{rule.relation_type.value}_{rule.source_role.value}"
                f"_{rule.target_role.value}"
            )
            fallback = None if rule.fallback_for_role is None else rule.fallback_for_role.value
            participants: list[tuple[RuntimeProfile, bool, str, tuple[str, ...]]] = []
            for profile in sorted(profiles, key=lambda item: item.member.member_version_id):
                if profile.member.entity_type == rule.source_type:
                    role, is_source = rule.source_role.value, True
                elif profile.member.entity_type == rule.target_type:
                    role, is_source = rule.target_role.value, False
                else:
                    continue
                if fallback is not None and _role_values(profile, fallback):
                    # Fallback rule: a member that carries the authoritative
                    # reference is linked by that reference only.
                    continue
                values = _role_values(profile, role)
                if values:
                    participants.append((profile, is_source, role, values))
            if not participants:
                continue
            keys = {
                value: keyed_block_digest(organization_key, block_code, value)
                for _, _, _, values in participants
                for value in values
            }
            limit = rule_policy.policy.limits.max_candidates_per_member + 1
            indexed = self._lookup_many(organization_id, keys.values(), limit)
            missing_profile_ids = tuple(
                dict.fromkeys(
                    other_id
                    for members in indexed.values()
                    for other_id in members
                    if other_id not in profile_by_id
                )
            )
            if missing_profile_ids:
                profile_by_id.update(self._load_profiles(organization_id, missing_profile_ids))
            relation_admitted: dict[str, list[str]] = {}
            relation_entries: list[tuple[str, str, str, str, str]] = []
            matched_pairs: dict[tuple[str, str], tuple[RuntimeProfile, RuntimeProfile]] = {}
            for profile, is_source, role, values in participants:
                member_id = profile.member.member_version_id
                for value in values:
                    digest_key = keys[value]
                    sharing = sorted(
                        set(indexed.get(digest_key, ()))
                        | set(relation_admitted.get(digest_key, ()))
                    )[:limit]
                    for other_id in sharing:
                        if other_id == member_id:
                            continue
                        other = profile_by_id.get(other_id)
                        if other is None:
                            raise ValueError("L2-M05-MEMBER-PROFILE-NOT-FOUND")
                        source, target = (profile, other) if is_source else (other, profile)
                        if (
                            source.member.entity_type != rule.source_type
                            or target.member.entity_type != rule.target_type
                            or (
                                fallback is not None
                                and (
                                    _role_values(source, fallback) or _role_values(target, fallback)
                                )
                            )
                            or not set(_role_values(source, rule.source_role.value))
                            & set(_role_values(target, rule.target_role.value))
                        ):
                            continue
                        matched_pairs[
                            (source.member.member_version_id, target.member.member_version_id)
                        ] = (source, target)
                    relation_admitted.setdefault(digest_key, []).append(member_id)
                    relation_entries.append(
                        (
                            digest_key,
                            member_id,
                            block_code,
                            rule_policy.policy.blocking_version,
                            profile.evidence[role],
                        )
                    )
            self._add_many(organization_id, relation_entries)
            if len(matched_pairs) > rule_policy.policy.limits.max_pairs_per_unit:
                raise ValueError("L2-M05-RELATION-PAIR-LIMIT-EXCEEDED")
            relation_pairs = tuple(matched_pairs[key] for key in sorted(matched_pairs))
            relation_candidate_ids = tuple(
                digest(
                    "candidate-id",
                    [
                        source.member.organization_id,
                        *sorted(
                            (
                                source.member.member_version_id,
                                target.member.member_version_id,
                            )
                        ),
                        CandidateKind.TYPED_RELATION,
                        rule.relation_type,
                    ],
                )
                for source, target in relation_pairs
            )
            relation_heads: dict[str, Any] = {}
            human_decisions: dict[str, Any] = {}
            if relation_candidate_ids:
                with self.uow_factory() as uow:
                    relation_heads = uow.store.get_many(
                        "candidate_pair_heads", organization_id, relation_candidate_ids
                    )
                    human_decisions = self._human_decisions(
                        uow.store, organization_id, relation_candidate_ids
                    )
            for (source, target), relation_candidate_id in zip(
                relation_pairs, relation_candidate_ids, strict=True
            ):
                if source.member.member_version_id == target.member.member_version_id:
                    continue
                candidate, vector, decision, requirement = self._relation_candidate_decision(
                    source,
                    target,
                    rule,
                    rule_policy,
                    input_root,
                    relation_heads.get(relation_candidate_id),
                    human_decisions.get(relation_candidate_id),
                )
                if candidate.candidate_id in seen_candidate_ids:
                    # The same pair was already admitted through another
                    # reference of the same relation type in this unit.
                    continue
                if len(candidates) >= rule_policy.policy.limits.max_pairs_per_unit:
                    raise ValueError("L2-M05-PAIR-LIMIT-EXCEEDED")
                seen_candidate_ids.add(candidate.candidate_id)
                candidates.append(candidate)
                vectors.append(vector)
                decisions.append(decision)
                relation_candidates.append(candidate)
                relation_vectors.append(vector)
                relation_decisions.append(decision)
                if requirement is not None:
                    requirements.append(requirement)
                    relation_requirements.append(requirement)
                if decision.decision_zone == DecisionZone.AUTO_LINK:
                    linked.append((rule, rule_policy, source, target, decision))

        if linked:
            organization_id = profiles[0].member.organization_id
            self._prefetch_entities(
                organization_id,
                tuple(
                    member.member.member_version_id
                    for _, _, source, target, _ in linked
                    for member in (source, target)
                    if member.member.member_version_id not in entity_by_member
                ),
            )
            proposed: dict[str, EntityRelationV1] = {}
            for rule, rule_policy, source, target, decision in linked:
                source_ref = entity_by_member.get(
                    source.member.member_version_id
                ) or self._current_entity(organization_id, source.member.member_version_id)
                target_ref = entity_by_member.get(
                    target.member.member_version_id
                ) or self._current_entity(organization_id, target.member.member_version_id)
                if source_ref is None or target_ref is None or source_ref == target_ref:
                    continue
                # One relation per (type, source entity, target entity): several
                # members of one entity referencing the same order are the
                # same fact, not several relations.
                identity = [
                    rule.relation_type,
                    source_ref,
                    target_ref,
                    rule_policy.policy.policy_checksum,
                ]
                relation_id = digest("relation-id", identity)
                if relation_id in proposed:
                    continue
                evidence_root = digest(
                    "relation-evidence",
                    [
                        source.evidence[rule.source_role.value],
                        target.evidence[rule.target_role.value],
                        rule_policy.policy.policy_checksum,
                    ],
                )
                proposed[relation_id] = EntityRelationV1(
                    organization_id=organization_id,
                    relation_id=relation_id,
                    relation_type=rule.relation_type,
                    source_ref=source_ref,
                    target_ref=target_ref,
                    decision_id=decision.decision_id,
                    evidence_root=evidence_root,
                    relation_checksum=digest("relation", [*identity, evidence_root]),
                )
            existing_relations: dict[str, Any] = {}
            if proposed:
                with self.uow_factory() as uow:
                    existing_relations = uow.store.get_many(
                        "relations", organization_id, tuple(proposed)
                    )
            relations.extend(
                relation
                for relation_id, relation in proposed.items()
                if relation_id not in existing_relations
            )

        if relation_candidates:
            organization_id = relation_candidates[0].organization_id
            with self.uow_factory() as uow:
                uow.store.append_many(
                    "candidates",
                    organization_id,
                    tuple(
                        (
                            digest(
                                "candidate-storage-id",
                                item.model_dump(mode="json"),
                            ),
                            item,
                        )
                        for item in relation_candidates
                    ),
                )
                uow.store.upsert_many(
                    "candidate_pair_heads",
                    organization_id,
                    tuple(
                        (
                            item.candidate_id,
                            {
                                "candidate_id": item.candidate_id,
                                "candidate_version": item.candidate_version,
                                "candidate_checksum": item.candidate_checksum,
                                "policy_checksum": item.policy_checksum,
                                "work_manifest_root": item.work_manifest_root,
                            },
                        )
                        for item in relation_candidates
                    ),
                )
                uow.store.append_many(
                    "features",
                    organization_id,
                    tuple(
                        (
                            digest("feature-storage-id", item.model_dump(mode="json")),
                            item,
                        )
                        for item in relation_vectors
                    ),
                )
                uow.store.append_many(
                    "decisions",
                    organization_id,
                    tuple(
                        (
                            digest("decision-storage-id", item.model_dump(mode="json")),
                            item,
                        )
                        for item in relation_decisions
                    ),
                )
                uow.store.append_many(
                    "review_requirements",
                    organization_id,
                    tuple(
                        (
                            digest(
                                "review-requirement-storage-id",
                                item.model_dump(mode="json"),
                            ),
                            item,
                        )
                        for item in relation_requirements
                    ),
                )
                uow.commit()
        if relations:
            organization_id = relations[0].organization_id
            with self.uow_factory() as uow:
                uow.store.append_many(
                    "relations",
                    organization_id,
                    tuple((item.relation_id, item) for item in relations),
                )
                uow.commit()

        with self.uow_factory() as uow:
            evaluation_rows = (
                uow.store.list_collection(
                    "evaluations", profiles[0].member.organization_id, limit=500
                )
                if profiles
                else ()
            )
        evaluations = tuple(
            evaluation
            for row in evaluation_rows
            if (evaluation := EntityResolutionEvaluationV1.model_validate(row)).policy_checksum
            in policy_checksums
        )
        return ResolutionRuntimeResult(
            members=tuple(profile.member for profile in profiles),
            candidates=tuple(candidates),
            feature_vectors=tuple(vectors),
            decisions=tuple(decisions),
            review_requirements=tuple(requirements),
            snapshots=tuple(sorted(snapshots.values(), key=lambda item: item.snapshot_id)),
            relations=tuple(relations),
            transitions=tuple(transitions),
            evaluations=evaluations,
            policy_checksums=tuple(sorted(policy_checksums)),
            out_of_scope=dict(self.out_of_scope),
            purged_blocks=purged_now,
        )


__all__ = ["ResolutionRuntimeEngine", "ResolutionRuntimeResult", "RuntimeProfile"]
