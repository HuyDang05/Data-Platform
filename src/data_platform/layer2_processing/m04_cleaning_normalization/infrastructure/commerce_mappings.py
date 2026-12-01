"""Development mapping policies for the thesis commerce MongoDB collections.

The generic development mapping maps a fixed set of camelCase customer fields
(``customerId``, ``fullName`` …) that do not exist in the seeded commerce
dataset, so every business field of every collection was normalized to
``MISSING`` and silently dropped (``unknown_field_action=IGNORE``).

Each collection here has its own versioned canonical schema derived from the
real document shape (snake_case, ISO-8601 UTC instants, integer VND amounts,
nested summaries).  Every top-level source field is mapped, so a field that
appears later is reported as ``UNMAPPED_FIELD`` and sent to review instead of
being dropped.  Enumerations list the governed vocabulary; values outside it
(for example the deliberately corrupt ``UNKNOWN_X`` event type) become
``INVALID`` with an observation rather than being guessed.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from data_platform.layer2_processing.m04_cleaning_normalization.domain.canonicalization import (
    checksum,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    CaseMode,
    EmailOptionsV1,
    IdentifierOptionsV1,
    InputKind,
    MappingPolicyV1,
    MappingRuleV1,
    MoneyOptionsV1,
    NumericOptionsV1,
    PhoneOptionsV1,
    TemporalOptionsV1,
    TextOptionsV1,
    UnknownFieldAction,
    WhitespaceMode,
)

COMMERCE_MAPPING_VERSION = "1.0"
#: Collections of the seeded thesis commerce dataset, in a stable order.
COMMERCE_COLLECTIONS = (
    "carts",
    "channel_customers",
    "order_events",
    "orders",
    "payments",
    "product_listings",
    "promotions",
    "return_requests",
    "shipments",
    "tickets",
)
#: Mongo-backed inputs that a collection mapping applies to.
COMMERCE_INPUT_KINDS = (InputKind.RAW_ENVELOPE_BATCH, InputKind.RAW_ENVELOPE_COLLECTION)

_INSTANT_FORMAT = "%Y-%m-%dT%H:%M:%S%z"
_CHANNELS = ("QH-Market-A", "QH-Market-B", "QH-Web")


def commerce_mapping_policy_id(collection: str, input_kind: InputKind | str) -> str:
    kind = input_kind.value if isinstance(input_kind, InputKind) else input_kind
    return f"development-mongo-{collection.replace('_', '-')}-{kind.lower()}-mapping"


def collection_name(provider_asset_id: str | None) -> str | None:
    """Return the collection of a ``database.collection`` provider asset id."""
    if not provider_asset_id:
        return None
    return provider_asset_id.split(".", 1)[-1]


@dataclass(frozen=True, slots=True)
class _Spec:
    source: str
    canonical: str
    build: Callable[[str, str, str], MappingRuleV1]


def _rule(rule_id: str, source: str, canonical: str, kind: str, **options: object) -> MappingRuleV1:
    return MappingRuleV1.model_validate(
        {
            "rule_id": rule_id,
            "rule_version": COMMERCE_MAPPING_VERSION,
            "source_paths": (source,),
            "canonical_path": canonical,
            "target_kind": kind,
            "transformation_reason": "POLICY_NORMALIZATION",
            **options,
        }
    )


def _field(source: str, canonical: str | None, kind: str, **options: object) -> _Spec:
    target = canonical or "/" + source.strip("/").replace("/", "_")
    return _Spec(
        source,
        target,
        lambda rule_id, path, name: _rule(rule_id, path, name, kind, **options),
    )


def text(source: str, canonical: str | None = None) -> _Spec:
    return _field(
        source,
        canonical,
        "TEXT",
        text_options=TextOptionsV1(whitespace_mode=WhitespaceMode.TRIM_AND_COLLAPSE),
    )


def identifier(source: str, canonical: str | None = None, *, key: int | None = None) -> _Spec:
    options: dict[str, object] = {
        "text_options": TextOptionsV1(whitespace_mode=WhitespaceMode.TRIM_EDGES)
    }
    if key is not None:
        options["duplicate_key_options"] = {"participates": True, "ordinal": key}
    return _field(source, canonical, "TEXT", **options)


def customer_code(source: str = "/customer_code", canonical: str = "/customer_code") -> _Spec:
    return _field(
        source,
        canonical,
        "CUSTOMER_CODE",
        identifier_options=IdentifierOptionsV1(
            trim=True, case_mode=CaseMode.UPPER, pattern=r"QH-CUST-[0-9]{6}"
        ),
    )


def email(source: str = "/email", canonical: str = "/email") -> _Spec:
    return _field(source, canonical, "EMAIL", email_options=EmailOptionsV1())


def phone(source: str = "/phone", canonical: str = "/phone") -> _Spec:
    # The synthetic dataset uses structurally possible VN numbers that are not
    # allocated ranges; the policy states that explicitly instead of failing
    # every contact as invalid.
    return _field(
        source,
        canonical,
        "PHONE",
        phone_options=PhoneOptionsV1(region="VN", validation="POSSIBLE_NUMBER"),
    )


def instant(source: str, canonical: str | None = None) -> _Spec:
    return _field(
        source,
        canonical,
        "INSTANT",
        temporal_options=TemporalOptionsV1(format_string=_INSTANT_FORMAT),
    )


def money(source: str, canonical: str | None = None) -> _Spec:
    return _field(
        source,
        canonical,
        "MONEY",
        money_options=MoneyOptionsV1(scale=0, fixed_currency="VND"),
    )


def integer(source: str, canonical: str | None = None) -> _Spec:
    return _field(source, canonical, "INTEGER", numeric_options=NumericOptionsV1())


def enum(source: str, values: tuple[str, ...], canonical: str | None = None) -> _Spec:
    return _field(source, canonical, "ENUM", enum_map=tuple((value, value) for value in values))


def boolean(source: str, canonical: str | None = None) -> _Spec:
    return _field(source, canonical, "BOOLEAN")


def array(source: str, canonical: str | None = None) -> _Spec:
    return _field(source, canonical, "ARRAY")


def structure(source: str, canonical: str | None = None) -> _Spec:
    return _field(source, canonical, "OBJECT")


def _common(channel_field: str | None = "/source_channel") -> tuple[_Spec, ...]:
    specs = [
        identifier("/_id", "/source_id"),
        identifier("/organization_id"),
        identifier("/dataset_id"),
        identifier("/dataset_version"),
        identifier("/schema_version"),
    ]
    if channel_field is not None:
        specs.append(enum(channel_field, _CHANNELS))
    return tuple(specs)


COMMERCE_SCHEMAS: dict[str, tuple[_Spec, ...]] = {
    "carts": (
        *_common(),
        identifier("/cart_id", key=0),
        customer_code(),
        instant("/created_at"),
        instant("/converted_at"),
        identifier("/converted_order_id"),
        array("/items"),
        enum("/status", ("ACTIVE", "ABANDONED", "CONVERTED", "EXPIRED")),
    ),
    "channel_customers": (
        *_common(),
        customer_code(),
        identifier("/channel_buyer_id", key=0),
        text("/full_name"),
        email(),
        phone(),
        structure("/address"),
        enum("/membership_tier", ("STANDARD", "SILVER", "GOLD")),
        boolean("/marketing_consent"),
        instant("/consent_updated_at"),
        enum("/status", ("ACTIVE", "INACTIVE")),
        array("/data_quality_tags"),
        instant("/created_at"),
        instant("/updated_at"),
    ),
    "order_events": (
        *_common(),
        identifier("/external_event_id"),
        identifier("/idempotency_key", key=0),
        identifier("/aggregate_id"),
        enum("/aggregate_type", ("ORDER",)),
        enum("/event_type", ("ORDER_CREATED", "CONFIRMED", "PACKED", "HANDED_OVER")),
        text("/raw_status"),
        enum(
            "/normalized_status_hint",
            ("ORDER_CREATED", "CONFIRMED", "PACKED", "HANDED_OVER"),
        ),
        integer("/sequence_hint"),
        instant("/event_time"),
        instant("/observed_at"),
        identifier("/payload/order_id"),
        identifier("/payload/payload_checksum", "/payload_checksum"),
    ),
    "orders": (
        *_common(),
        identifier("/order_id", key=0),
        customer_code(),
        text("/full_name"),
        email(),
        phone(),
        structure("/address"),
        structure("/buyer"),
        text("/recipient/full_name"),
        phone("/recipient/phone", "/recipient_phone"),
        structure("/recipient/address"),
        boolean("/recipient/is_alternate"),
        array("/order_lines"),
        money("/total_amount"),
        money("/price_breakdown/subtotal", "/price_subtotal"),
        money("/price_breakdown/shipping", "/price_shipping"),
        money("/price_breakdown/discount", "/price_discount"),
        money("/price_breakdown/total", "/price_total"),
        enum("/price_breakdown/currency", ("VND",), "/currency"),
        money("/promotion_snapshot/discount", "/promotion_discount"),
        identifier("/promotion_snapshot/promo_code", "/promo_code"),
        enum("/payment_summary/method", ("COD", "GATEWAY", "MARKETPLACE"), "/payment_method"),
        enum(
            "/fulfillment_summary/status",
            ("DELIVERED_CLOSED", "IN_TRANSIT", "DELIVERY_FAILED", "CANCELLED"),
            "/fulfillment_status",
        ),
        boolean("/fulfillment_summary/split_shipment", "/split_shipment"),
        boolean("/return_summary/has_return", "/has_return"),
        identifier("/policy_version"),
        enum("/status", ("DELIVERED_CLOSED", "IN_TRANSIT", "DELIVERY_FAILED", "CANCELLED")),
        instant("/created_at"),
        instant("/updated_at"),
    ),
    "payments": (
        *_common(None),
        identifier("/payment_id", key=0),
        identifier("/order_id"),
        identifier("/external_event_id"),
        identifier("/provider_reference"),
        money("/amount"),
        enum("/currency", ("VND",)),
        enum("/method", ("COD", "GATEWAY", "MARKETPLACE")),
        enum("/payment_kind", ("INITIAL", "RELATED")),
        enum(
            "/status",
            ("PENDING", "SETTLED", "ADJUSTED", "REFUND_INITIATED", "REFUND_SETTLED"),
        ),
        identifier("/original_payment_id"),
        identifier("/refund_chain_id"),
        identifier("/refund_reference"),
        identifier("/reconciliation_period"),
        instant("/attempted_at"),
        instant("/settled_at"),
    ),
    "product_listings": (
        *_common("/channel"),
        identifier("/listing_id", key=0),
        identifier("/sku_id"),
        identifier("/style_id"),
        identifier("/supplier_id"),
        text("/brand"),
        text("/color"),
        text("/material"),
        text("/size"),
        identifier("/size_chart_version"),
        enum("/age_group", ("ADULT",)),
        money("/list_price"),
        enum("/currency", ("VND",)),
        enum("/status", ("DRAFT", "ACTIVE", "RETIRED")),
        instant("/valid_from"),
        instant("/valid_to"),
    ),
    "promotions": (
        *_common(None),
        identifier("/promotion_id"),
        identifier("/promo_code"),
        integer("/version"),
        identifier("/predecessor"),
        array("/channel_scope"),
        instant("/effective_interval/from", "/effective_from"),
        instant("/effective_interval/to", "/effective_to"),
        money("/eligibility_rule/minimum_amount", "/minimum_amount"),
        integer("/usage_limit"),
        enum("/approval_role", ("COMMERCIAL_MANAGER",)),
        enum("/status", ("DRAFT", "ACTIVE_APPROVED", "EXPIRED", "DISABLED_RETIRED")),
    ),
    "return_requests": (
        *_common(None),
        identifier("/return_id", key=0),
        identifier("/order_id"),
        identifier("/line_id"),
        enum(
            "/reason",
            (
                "SIZE_COLOR_EXCHANGE",
                "PRODUCT_DEFECT",
                "WRONG_SKU",
                "SHIPPING_DAMAGE",
                "CHANGE_MIND",
                "INELIGIBLE_EVIDENCE",
            ),
        ),
        money("/eligible_amount"),
        money("/refund_amount"),
        enum("/inspection/result", ("SELLABLE", "QUARANTINE"), "/inspection_result"),
        identifier("/policy_version"),
        enum(
            "/status",
            (
                "REQUESTED",
                "EVIDENCE_PENDING",
                "AWAITING_RETURN",
                "RECEIVED",
                "INSPECTION_PENDING",
                "ELIGIBLE_PRELIMINARY",
                "APPROVED",
                "REJECTED_WITH_REASON",
                "EXCHANGE_RESERVED",
                "REFUND_INITIATED",
                "REFUND_SETTLED",
                "CLOSED",
            ),
        ),
        instant("/requested_at"),
    ),
    "shipments": (
        *_common(None),
        identifier("/shipment_id", key=0),
        identifier("/order_id"),
        identifier("/parcel_id"),
        identifier("/tracking_id"),
        identifier("/carrier_code"),
        identifier("/warehouse_id"),
        identifier("/cod_reference"),
        array("/line_ids"),
        instant("/promised_window/from", "/promised_from"),
        instant("/promised_window/to", "/promised_to"),
        enum(
            "/events_summary/status",
            ("PACKED", "IN_TRANSIT", "DELIVERED", "DELIVERY_FAILED"),
            "/events_status",
        ),
        enum("/status", ("PACKED", "IN_TRANSIT", "DELIVERED", "DELIVERY_FAILED")),
    ),
    "tickets": (
        *_common("/channel"),
        identifier("/ticket_id", key=0),
        customer_code(),
        text("/full_name"),
        email(),
        phone(),
        structure("/address"),
        enum(
            "/category",
            (
                "TRACKING",
                "SIZE_EXCHANGE",
                "WRONG_MISSING_SKU",
                "PRODUCT_DEFECT",
                "PAYMENT_REFUND_COD",
                "PRIVACY_CONSENT",
                "SERVICE_FEEDBACK",
            ),
        ),
        enum("/priority", ("NORMAL", "HIGH")),
        enum("/status", ("OPEN", "RESOLVED")),
        text("/description"),
        enum("/owner_employee_role", ("CUSTOMER_SUPPORT",)),
        array("/order_refs"),
        array("/line_refs"),
        array("/evidence_refs"),
        instant("/created_at"),
        instant("/first_response_at"),
        instant("/next_action_at"),
        instant("/updated_at"),
    ),
}


def build_commerce_mapping_policy(collection: str, input_kind: InputKind) -> MappingPolicyV1:
    specs = COMMERCE_SCHEMAS[collection]
    canonical = [spec.canonical for spec in specs]
    if len(canonical) != len(set(canonical)):
        raise ValueError(f"duplicate canonical path in {collection} mapping")
    rules = tuple(
        spec.build(f"{collection}.{spec.canonical.strip('/')}", spec.source, spec.canonical)
        for spec in specs
    )
    data = {
        "policy_id": commerce_mapping_policy_id(collection, input_kind),
        "policy_version": COMMERCE_MAPPING_VERSION,
        "input_kind": input_kind,
        "rules": rules,
        # Every top-level field is mapped; a new field is schema drift that
        # must be observed and reviewed, never silently dropped.
        "unknown_field_action": UnknownFieldAction.OBSERVE_AND_REVIEW,
        "canonical_schema_id": f"commerce-{collection.replace('_', '-')}",
        "canonical_schema_version": COMMERCE_MAPPING_VERSION,
    }
    policy = MappingPolicyV1.model_validate({**data, "policy_checksum": "0" * 64})
    return policy.model_copy(
        update={
            "policy_checksum": checksum(
                "L2-M04-MAPPING-POLICY-V1",
                policy.model_dump(mode="json", exclude={"policy_checksum"}),
            )
        }
    )


__all__ = [
    "COMMERCE_COLLECTIONS",
    "COMMERCE_INPUT_KINDS",
    "COMMERCE_MAPPING_VERSION",
    "COMMERCE_SCHEMAS",
    "build_commerce_mapping_policy",
    "collection_name",
    "commerce_mapping_policy_id",
]
