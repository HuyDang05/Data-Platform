"""Policy-driven field normalization with deterministic evidence, events and observations."""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

from data_platform.layer2_processing.m02_ingestion.public.v1 import BsonValueV1
from data_platform.layer2_processing.m04_cleaning_normalization.domain.normalizers import (
    convert_unit,
    normalize_customer_code,
    normalize_email,
    normalize_money,
    normalize_phone,
    normalize_text,
    parse_datetime,
    parse_decimal,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    EmptySubtype,
    FieldState,
    LineageEdgeV1,
    MappingRuleV1,
    NormalizationPolicyV1,
    NormalizedFieldV1,
    NormalizedValueV1,
    ObservationCode,
    ObservationSeverity,
    RawEvidenceReferenceV1,
    TransformationEventV1,
    ValidationObservationV1,
    ValueKind,
)

from .canonicalization import checksum
from .lineage import build_event
from .mapping import map_enum
from .values import classify


@dataclass(frozen=True, slots=True)
class FieldNormalizationResult:
    field: NormalizedFieldV1
    events: tuple[TransformationEventV1, ...]
    edges: tuple[LineageEdgeV1, ...]
    observations: tuple[ValidationObservationV1, ...]


def _observation(
    *,
    organization_id: str,
    scope: str,
    path: str,
    code: ObservationCode,
    evidence_checksum: str,
    policy_checksum: str,
    expected: str | None,
    observed: str | None,
    severity: str,
    review: bool,
) -> ValidationObservationV1:
    material = {
        "organization": organization_id,
        "scope": scope,
        "path": path,
        "code": code.value,
        "expected": expected,
        "observed": observed,
        "evidence": evidence_checksum,
        "policy": policy_checksum,
    }
    identity = checksum("L2-M04-OBSERVATION-ID-V1", material)
    return ValidationObservationV1(
        observation_id=identity,
        code=code,
        severity=ObservationSeverity(severity),
        review_required=review,
        source_path=path,
        expected_type=expected,
        observed_type=observed,
        evidence_checksum=evidence_checksum,
        observation_checksum=checksum("L2-M04-OBSERVATION-V1", material),
    )


def _raw_scalar(raw: BsonValueV1) -> object | None:
    if raw.type == "NULL":
        return None
    if raw.type == "ARRAY":
        return [] if not raw.values else tuple(_raw_scalar(item) for item in raw.values)
    if raw.type == "DOCUMENT":
        return (
            {}
            if not raw.entries
            else tuple((item.key, _raw_scalar(item.value)) for item in raw.entries)
        )
    return raw.value


def _structured_value(raw: BsonValueV1) -> NormalizedValueV1:
    if raw.type == "ARRAY":
        return NormalizedValueV1(
            kind=ValueKind.ARRAY,
            items=tuple(_structured_value(item) for item in raw.values or ()),
        )
    if raw.type == "DOCUMENT":
        return NormalizedValueV1(
            kind=ValueKind.OBJECT,
            entries=tuple((item.key, _structured_value(item.value)) for item in raw.entries or ()),
        )
    if raw.type == "BOOLEAN":
        return NormalizedValueV1(kind=ValueKind.BOOLEAN, value=bool(raw.value))
    if raw.type in {"INT32", "INT64"}:
        return NormalizedValueV1(kind=ValueKind.INTEGER, value=str(raw.value))
    return NormalizedValueV1(kind=ValueKind.TEXT, value=str(raw.value))


def normalize_field(
    *,
    organization_id: str,
    scope: str,
    source_identity: str,
    source_path: str,
    raw: BsonValueV1 | None,
    rule: MappingRuleV1,
    policy: NormalizationPolicyV1,
    policy_binding_checksum: str,
    evidence: RawEvidenceReferenceV1,
) -> FieldNormalizationResult:
    raw_material = None if raw is None else raw.model_dump(mode="json", exclude_none=True)
    before_checksum = checksum("L2-M04-RAW-V1", raw_material)
    field_id = checksum(
        "L2-M04-FIELD-ID-V2",
        {
            "scope": scope,
            "source": source_identity,
            "path": rule.canonical_path,
            "rule": rule.rule_id,
        },
    )
    raw_value = None if raw is None else _raw_scalar(raw)
    classified = classify(
        present=raw is not None,
        raw=raw_value,
        unknown_tokens=frozenset(rule.null_options.unknown_sentinels),
    )
    observations: list[ValidationObservationV1] = []
    events: list[TransformationEventV1] = []
    value: NormalizedValueV1 | None = None
    state = classified.state
    empty_subtype: EmptySubtype | None = classified.empty_subtype
    reasons: tuple[str, ...] = ()
    if rule.redaction_options.redact and raw is not None:
        state = FieldState.REDACTED
        reasons = ("REDACTION",)
        observations.append(
            _observation(
                organization_id=organization_id,
                scope=scope,
                path=source_path,
                code=ObservationCode.REDACTED_FIELD,
                evidence_checksum=before_checksum,
                policy_checksum=policy_binding_checksum,
                expected=rule.target_kind,
                observed=raw.type,
                severity="INFO",
                review=False,
            )
        )
    elif state == FieldState.MISSING and rule.required:
        observations.append(
            _observation(
                organization_id=organization_id,
                scope=scope,
                path=source_path,
                code=ObservationCode.REQUIRED_FIELD_MISSING,
                evidence_checksum=before_checksum,
                policy_checksum=policy_binding_checksum,
                expected=rule.target_kind,
                observed=None,
                severity="ERROR",
                review=True,
            )
        )
    elif state == FieldState.EXPLICIT_NULL and not rule.null_options.allow_null:
        state = FieldState.INVALID
        observations.append(
            _observation(
                organization_id=organization_id,
                scope=scope,
                path=source_path,
                code=ObservationCode.NULL_NOT_ALLOWED,
                evidence_checksum=before_checksum,
                policy_checksum=policy_binding_checksum,
                expected=rule.target_kind,
                observed="NULL",
                severity="ERROR",
                review=True,
            )
        )
    elif state == FieldState.VALID and raw is not None:
        try:
            kind = ValueKind(rule.target_kind)
            scalar = raw_value
            if kind == ValueKind.TEXT:
                text_options = rule.text_options
                normalized, reasons = normalize_text(
                    str(scalar),
                    unicode_mode=(
                        text_options.unicode_mode
                        if text_options and text_options.unicode_mode
                        else policy.unicode_mode
                    ),
                    whitespace_mode=(
                        text_options.whitespace_mode
                        if text_options and text_options.whitespace_mode
                        else policy.whitespace_mode
                    ),
                    case_mode=(
                        text_options.case_mode
                        if text_options and text_options.case_mode
                        else policy.case_mode
                    ),
                )
                if (
                    text_options
                    and text_options.max_length
                    and len(normalized) > text_options.max_length
                ):
                    raise ValueError("BOUND_EXCEEDED")
                if not normalized:
                    state, empty_subtype = FieldState.EMPTY, EmptySubtype.ZERO_LENGTH
                else:
                    value = NormalizedValueV1(kind=kind, value=normalized)
            elif kind == ValueKind.EMAIL:
                normalized = normalize_email(str(scalar))
                if rule.email_options and rule.email_options.lowercase_local_part:
                    local, domain = normalized.rsplit("@", 1)
                    normalized = f"{local.lower()}@{domain}"
                value, reasons = (
                    NormalizedValueV1(kind=kind, value=normalized),
                    ("EMAIL_NORMALIZED",),
                )
            elif kind == ValueKind.PHONE:
                normalized = normalize_phone(
                    str(scalar),
                    region=None if rule.phone_options is None else rule.phone_options.region,
                    require_valid=(
                        rule.phone_options is None
                        or rule.phone_options.validation == "VALID_NUMBER"
                    ),
                )
                value, reasons = NormalizedValueV1(kind=kind, value=normalized), ("PHONE_E164",)
            elif kind == ValueKind.CUSTOMER_CODE:
                identifier_options = rule.identifier_options
                normalized = normalize_customer_code(
                    str(scalar), strip_edges=bool(identifier_options and identifier_options.trim)
                )
                if identifier_options:
                    if identifier_options.case_mode.value == "UPPER":
                        normalized = normalized.upper()
                    elif identifier_options.case_mode.value == "LOWER":
                        normalized = normalized.lower()
                    elif identifier_options.case_mode.value == "CASEFOLD":
                        normalized = normalized.casefold()
                    if (
                        identifier_options.pattern
                        and re.match(f"(?:{identifier_options.pattern})\\Z", normalized) is None
                    ):
                        raise ValueError("INVALID_CUSTOMER_CODE")
                value, reasons = (
                    NormalizedValueV1(kind=kind, value=normalized),
                    ("IDENTIFIER_NORMALIZED",),
                )
            elif kind in {ValueKind.INSTANT, ValueKind.OFFSET_DATETIME, ValueKind.LOCAL_DATETIME}:
                if rule.temporal_options is None:
                    raise ValueError("TIMEZONE_MISSING")
                instant, local = parse_datetime(
                    str(scalar),
                    format_string=rule.temporal_options.format_string,
                    timezone_name=rule.temporal_options.timezone_name,
                    fold=rule.temporal_options.fold,
                )
                rendered = instant if kind == ValueKind.INSTANT else local
                value, reasons = NormalizedValueV1(kind=kind, value=rendered), ("TEMPORAL_PARSED",)
            elif kind in {ValueKind.DECIMAL, ValueKind.INTEGER}:
                numeric_options = rule.numeric_options
                number = parse_decimal(
                    str(scalar),
                    decimal_separator=(
                        "." if numeric_options is None else numeric_options.decimal_separator
                    ),
                    grouping_separator=(
                        None if numeric_options is None else numeric_options.grouping_separator
                    ),
                    scale=None if numeric_options is None else numeric_options.scale,
                )
                rendered = format(number, "f")
                if kind == ValueKind.INTEGER and number != number.to_integral_value():
                    raise ValueError("INVALID_DECIMAL")
                value, reasons = NormalizedValueV1(kind=kind, value=rendered), ("NUMERIC_PARSED",)
            elif kind == ValueKind.MONEY:
                money_options = rule.money_options
                if money_options is None:
                    raise ValueError("CURRENCY_AMBIGUOUS")
                number = parse_decimal(
                    str(scalar),
                    decimal_separator=money_options.decimal_separator,
                    grouping_separator=money_options.grouping_separator,
                    scale=money_options.scale,
                )
                rendered, currency = normalize_money(number, money_options.fixed_currency)
                value, reasons = (
                    NormalizedValueV1(kind=kind, value=rendered, currency=currency),
                    ("MONEY_NORMALIZED",),
                )
            elif kind == ValueKind.QUANTITY:
                quantity_options = rule.quantity_options
                if quantity_options is None:
                    raise ValueError("UNIT_UNKNOWN")
                number = parse_decimal(
                    str(scalar), decimal_separator=quantity_options.decimal_separator
                )
                converted = convert_unit(
                    number,
                    source_unit=quantity_options.source_unit,
                    target_unit=quantity_options.target_unit,
                    multiplier=Decimal(quantity_options.multiplier),
                    offset=Decimal(quantity_options.offset),
                    source_dimension=quantity_options.dimension,
                    target_dimension=quantity_options.dimension,
                )
                value = NormalizedValueV1(
                    kind=kind,
                    value=format(converted, "f"),
                    unit=quantity_options.target_unit,
                )
                reasons = ("UNIT_CONVERTED",)
            elif kind == ValueKind.ENUM:
                mapped, error = map_enum(rule, str(scalar))
                if error:
                    raise ValueError(error)
                value, reasons = NormalizedValueV1(kind=kind, value=mapped), ("ENUM_MAPPED",)
            elif kind in {ValueKind.ARRAY, ValueKind.OBJECT, ValueKind.BOOLEAN}:
                value = _structured_value(raw)
            else:
                value = NormalizedValueV1(kind=kind, value=str(scalar))
        except (ValueError, TypeError) as error:
            state, value = FieldState.INVALID, None
            code_text = str(error)
            code = {
                "TIMEZONE_MISSING": ObservationCode.TIMEZONE_MISSING,
                "PHONE_REGION_MISSING": ObservationCode.PHONE_REGION_MISSING,
                "CURRENCY_AMBIGUOUS": ObservationCode.CURRENCY_AMBIGUOUS,
                "UNIT_UNKNOWN": ObservationCode.UNIT_UNKNOWN,
                "UNIT_INCOMPATIBLE": ObservationCode.UNIT_INCOMPATIBLE,
                "UNMAPPED_ENUM": ObservationCode.UNMAPPED_ENUM,
                "BOUND_EXCEEDED": ObservationCode.BOUND_EXCEEDED,
                "AMBIGUOUS_NUMERIC_SEPARATOR": ObservationCode.LOCALE_AMBIGUOUS,
            }.get(code_text, ObservationCode.INVALID_FORMAT)
            observations.append(
                _observation(
                    organization_id=organization_id,
                    scope=scope,
                    path=source_path,
                    code=code,
                    evidence_checksum=before_checksum,
                    policy_checksum=policy_binding_checksum,
                    expected=rule.target_kind,
                    observed=raw.type,
                    severity=rule.observation_severity,
                    review=rule.review_required,
                )
            )
    after_checksum = checksum(
        "L2-M04-NORMALIZED-V1", None if value is None else value.model_dump(mode="json")
    )
    for ordinal, reason in enumerate(reasons):
        events.append(
            build_event(
                field_id=field_id,
                rule_id=rule.rule_id,
                rule_version=rule.rule_version,
                reason_code=reason,
                ordinal=ordinal,
                before_checksum=before_checksum,
                after_checksum=after_checksum,
            )
        )
    edges = tuple(
        edge
        for event in events
        for edge in (
            LineageEdgeV1(
                source_node_id=f"evidence:{before_checksum}",
                target_node_id=f"event:{event.event_id}",
                edge_kind="SOURCE_TO_EVENT",
                ordinal=event.ordinal,
            ),
            LineageEdgeV1(
                source_node_id=f"event:{event.event_id}",
                target_node_id=f"field:{field_id}",
                edge_kind="EVENT_TO_FIELD",
                ordinal=event.ordinal,
            ),
        )
    )
    field_material = {
        "id": field_id,
        "path": rule.canonical_path,
        "state": state.value,
        "value": None if value is None else value.model_dump(mode="json"),
        "events": [event.event_checksum for event in events],
        "observations": [item.observation_checksum for item in observations],
    }
    field = NormalizedFieldV1(
        field_id=field_id,
        canonical_path=rule.canonical_path,
        state=state,
        value=value if state == FieldState.VALID else None,
        empty_subtype=empty_subtype,
        evidence=(evidence,),
        mapping_rule_id=rule.rule_id,
        transformation_reason=rule.transformation_reason,
        event_ids=tuple(event.event_id for event in events),
        observation_ids=tuple(item.observation_id for item in observations),
        field_checksum=checksum("L2-M04-FIELD-V2", field_material),
    )
    return FieldNormalizationResult(field, tuple(events), edges, tuple(observations))


__all__ = ["FieldNormalizationResult", "normalize_field"]
