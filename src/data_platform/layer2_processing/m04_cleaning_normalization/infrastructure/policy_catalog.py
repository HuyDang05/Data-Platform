"""Append-only deterministic policy assignment catalog and development seed."""

from data_platform.layer2_processing.m04_cleaning_normalization.domain.canonicalization import (
    checksum,
)
from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.commerce_mappings import (
    COMMERCE_COLLECTIONS,
    COMMERCE_INPUT_KINDS,
    build_commerce_mapping_policy,
)
from data_platform.layer2_processing.m04_cleaning_normalization.ports import PolicyAssignment
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    CaseMode,
    EmailOptionsV1,
    IdentifierOptionsV1,
    InputKind,
    MappingPolicyV1,
    MappingRuleV1,
    MoneyOptionsV1,
    NormalizationLimitsV1,
    NormalizationPolicyV1,
    NumericOptionsV1,
    PhoneOptionsV1,
    TemporalOptionsV1,
    TextOptionsV1,
    UnknownFieldAction,
    WhitespaceMode,
)

AssignmentKey = tuple[str, str, str, str, str, str]
#: (organization, workflow policy id, workflow policy version, asset name, input kind)
NamedAssignmentKey = tuple[str, str, str, str, str]


class StaticPolicyCatalog:
    def __init__(
        self,
        assignments: dict[AssignmentKey, PolicyAssignment],
        named_assignments: dict[NamedAssignmentKey, PolicyAssignment] | None = None,
    ) -> None:
        self._assignments = dict(assignments)
        self._named = dict(named_assignments or {})

    @classmethod
    def combine(cls, *catalogs: "StaticPolicyCatalog") -> "StaticPolicyCatalog":
        """One catalog serving several workflow policies (e.g. old runs and new ones)."""
        assignments: dict[AssignmentKey, PolicyAssignment] = {}
        named: dict[NamedAssignmentKey, PolicyAssignment] = {}
        for catalog in catalogs:
            assignments.update(catalog._assignments)
            named.update(catalog._named)
        return cls(assignments, named)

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
        """Resolve exact asset, then provider asset name, then wildcard scopes."""
        exact = self._assignments.get(
            (
                organization_id,
                workflow_policy_id,
                workflow_policy_version,
                source_id,
                asset_id,
                input_kind,
            )
        )
        if exact is not None:
            return exact
        if asset_name is not None:
            for owner in (organization_id, "*"):
                named = self._named.get(
                    (owner, workflow_policy_id, workflow_policy_version, asset_name, input_kind)
                )
                if named is not None:
                    return named
        candidates = (
            (
                organization_id,
                workflow_policy_id,
                workflow_policy_version,
                source_id,
                asset_id,
                input_kind,
            ),
            (
                organization_id,
                workflow_policy_id,
                workflow_policy_version,
                source_id,
                "*",
                input_kind,
            ),
            (organization_id, workflow_policy_id, workflow_policy_version, "*", "*", input_kind),
            (
                "*",
                workflow_policy_id,
                workflow_policy_version,
                source_id,
                asset_id,
                input_kind,
            ),
            (
                "*",
                workflow_policy_id,
                workflow_policy_version,
                source_id,
                "*",
                input_kind,
            ),
            ("*", workflow_policy_id, workflow_policy_version, "*", "*", input_kind),
        )
        matches = tuple(self._assignments[key] for key in candidates if key in self._assignments)
        if not matches:
            raise ValueError("L2-M04-POLICY-ASSIGNMENT-NOT-FOUND")
        return matches[0]

    def record_schema_observation(
        self,
        organization_id: str,
        run_id: str,
        source_id: str,
        asset_id: str,
        records: tuple[dict[str, str], ...],
    ) -> str | None:
        del organization_id, run_id, source_id, asset_id, records
        return None


def _rule(rule_id: str, source: str, canonical: str, kind: str, **options: object) -> MappingRuleV1:
    return MappingRuleV1.model_validate(
        {
            "rule_id": rule_id,
            "rule_version": "1.0",
            "source_paths": (f"/{source}",),
            "canonical_path": f"/{canonical}",
            "target_kind": kind,
            "transformation_reason": "POLICY_NORMALIZATION",
            **options,
        }
    )


def build_development_policy_catalog(
    organization_id: str,
    *,
    workflow_policy_id: str = "default-processing-policy",
    workflow_policy_version: str = "1.0",
) -> StaticPolicyCatalog:
    """Seed a conservative, versioned policy; runtime never invents field semantics."""
    normalization_data = {
        "policy_id": "development-normalization",
        "policy_version": "1.0",
        "unicode_mode": "NFC",
        "whitespace_mode": "TRIM_AND_COLLAPSE",
        "case_mode": "PRESERVE",
        "dependency_versions": (("phonenumbers", "9.0.41"), ("idna", "3.20")),
        # Local demo collections legitimately contain more than 10,000
        # records/observations in one immutable M02 collection artifact.
        # Keep a finite guard while allowing that supported development flow.
        "limits": NormalizationLimitsV1(
            max_events_per_batch=100_000,
            max_observations_per_batch=100_000,
            max_duplicate_candidates=100_000,
        ),
    }
    normalization = NormalizationPolicyV1.model_validate(
        {**normalization_data, "policy_checksum": "0" * 64}
    )
    normalization = normalization.model_copy(
        update={
            "policy_checksum": checksum(
                "L2-M04-NORMALIZATION-POLICY-V1",
                normalization.model_dump(mode="json", exclude={"policy_checksum"}),
            )
        }
    )
    rules = (
        _rule("mongo-id", "_id", "source_id", "TEXT"),
        _rule(
            "customer-code",
            "customerId",
            "customer_code",
            "CUSTOMER_CODE",
            identifier_options=IdentifierOptionsV1(trim=True, case_mode=CaseMode.UPPER),
            required=True,
            duplicate_key_options={"participates": True, "ordinal": 0},
        ),
        _rule(
            "full-name",
            "fullName",
            "full_name",
            "TEXT",
            text_options=TextOptionsV1(whitespace_mode=WhitespaceMode.TRIM_AND_COLLAPSE),
        ),
        _rule(
            "email",
            "emailAddress",
            "email",
            "EMAIL",
            email_options=EmailOptionsV1(),
            duplicate_key_options={"participates": True, "ordinal": 1},
        ),
        _rule(
            "phone",
            "phone",
            "phone",
            "PHONE",
            phone_options=PhoneOptionsV1(region="VN"),
            duplicate_key_options={"participates": True, "ordinal": 2},
        ),
        _rule(
            "created-at",
            "createdAt",
            "created_at",
            "INSTANT",
            temporal_options=TemporalOptionsV1(format_string="%Y-%m-%dT%H:%M:%S%z"),
        ),
        _rule(
            "balance",
            "balance",
            "balance",
            "MONEY",
            money_options=MoneyOptionsV1(
                decimal_separator=",", grouping_separator=".", scale=2, fixed_currency="VND"
            ),
        ),
        _rule(
            "currency", "currency", "currency", "ENUM", enum_map=(("VND", "VND"), ("USD", "USD"))
        ),
        _rule(
            "status",
            "status",
            "status",
            "ENUM",
            enum_map=(("active", "ACTIVE"), ("inactive", "INACTIVE")),
        ),
        _rule("legacy-name", "name", "name", "TEXT"),
        _rule("legacy-active", "active", "active", "BOOLEAN"),
        _rule("legacy-score", "score", "score", "INTEGER", numeric_options=NumericOptionsV1()),
        _rule("legacy-tags", "tags", "tags", "ARRAY"),
        _rule("document-text", "text", "text", "TEXT"),
    )
    assignments: dict[AssignmentKey, PolicyAssignment] = {}
    for kind in InputKind:
        mapping_data = {
            "policy_id": f"development-{kind.value.lower()}-mapping",
            "policy_version": "1.0",
            "input_kind": kind,
            "rules": rules,
            # Development mappings are intentionally partial. Unmapped source
            # fields remain in immutable upstream evidence but are not emitted
            # as tens of thousands of duplicate review observations.
            "unknown_field_action": UnknownFieldAction.IGNORE,
            # A canonical schema version has one record category. Reusing one
            # identity across Mongo batch/collection and document inputs makes
            # the SQL registry correctly reject the later policy as an
            # immutable-schema conflict.
            "canonical_schema_id": f"development-{kind.value.lower()}",
            "canonical_schema_version": "1.0",
        }
        mapping = MappingPolicyV1.model_validate({**mapping_data, "policy_checksum": "0" * 64})
        mapping = mapping.model_copy(
            update={
                "policy_checksum": checksum(
                    "L2-M04-MAPPING-POLICY-V1",
                    mapping.model_dump(mode="json", exclude={"policy_checksum"}),
                )
            }
        )
        assignments[
            (
                organization_id,
                workflow_policy_id,
                workflow_policy_version,
                "*",
                "*",
                kind.value,
            )
        ] = PolicyAssignment(normalization, mapping)
    # Collection-specific canonical schemas for the seeded commerce dataset.
    # The generic mapping above remains the fallback for unknown assets.
    named: dict[NamedAssignmentKey, PolicyAssignment] = {
        (
            organization_id,
            workflow_policy_id,
            workflow_policy_version,
            collection,
            input_kind.value,
        ): PolicyAssignment(normalization, build_commerce_mapping_policy(collection, input_kind))
        for collection in COMMERCE_COLLECTIONS
        for input_kind in COMMERCE_INPUT_KINDS
    }
    return StaticPolicyCatalog(assignments, named)


__all__ = [
    "AssignmentKey",
    "NamedAssignmentKey",
    "StaticPolicyCatalog",
    "build_development_policy_catalog",
]
