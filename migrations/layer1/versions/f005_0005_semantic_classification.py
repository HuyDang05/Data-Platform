"""Expand Layer 1 catalog for semantic classification runs and proposals.

Revision ID: f005_0005
Revises: f004_0004
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f005_0005"
down_revision: str | None = "f004_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "layer1_catalog"
_OPERATION_TYPES = "('connection_test','discovery','index_document','classify_asset')"
_F004_OPERATION_TYPES = "('connection_test','discovery','index_document')"
_MODES = "('RULE_ONLY','RULE_GLOSSARY','RULE_GLOSSARY_CONTEXT','FULL')"
_STAGES = (
    "('QUEUED','RULES_RUNNING','GLOSSARY_RUNNING','CONTEXT_READY','LLM_RUNNING',"
    "'VALIDATING','SUCCEEDED','PARTIAL_SUCCESS','NEEDS_MORE_CONTEXT','BLOCKED',"
    "'FAILED','CANCEL_REQUESTED','CANCELLED','TIMED_OUT')"
)


def upgrade() -> None:
    op.drop_constraint("ck_operation_runs_states", "operation_runs", schema=SCHEMA)
    op.create_check_constraint(
        "ck_operation_runs_states",
        "operation_runs",
        f"operation_type IN {_OPERATION_TYPES} AND state IN "
        "('queued','starting','running','succeeded','partial_success','failed',"
        "'cancel_requested','cancelled','timed_out') "
        "AND dispatch_state IN ('pending','published','unconfirmed')",
        schema=SCHEMA,
    )
    op.drop_constraint("ck_operation_runs_scope_version", "operation_runs", schema=SCHEMA)
    op.create_check_constraint(
        "ck_operation_runs_scope_version",
        "operation_runs",
        "(operation_type = 'discovery' AND scope_version IS NOT NULL) OR "
        "(operation_type IN ('connection_test','index_document','classify_asset') "
        "AND scope_version IS NULL)",
        schema=SCHEMA,
    )
    op.drop_constraint("ck_operation_requests_type", "operation_requests", schema=SCHEMA)
    op.create_check_constraint(
        "ck_operation_requests_type",
        "operation_requests",
        f"operation_type IN {_OPERATION_TYPES}",
        schema=SCHEMA,
    )

    op.create_table(
        "classification_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("asset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("asset_version", sa.Integer(), nullable=False),
        sa.Column("mode", sa.String(length=32), nullable=False),
        sa.Column("effective_mode", sa.String(length=32), nullable=False),
        sa.Column("degraded_execution", sa.Boolean(), nullable=False),
        sa.Column("stage", sa.String(length=32), nullable=False),
        sa.Column("input_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("policy_version", sa.String(length=128), nullable=False),
        sa.Column("rule_version", sa.String(length=128), nullable=False),
        sa.Column("glossary_version", sa.String(length=128), nullable=False),
        sa.Column("context_package_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("context_fingerprint", sa.String(length=64), nullable=True),
        sa.Column("prompt_template_version", sa.String(length=128), nullable=False),
        sa.Column("output_schema_version", sa.String(length=128), nullable=False),
        sa.Column("llm_provider_profile", sa.String(length=128), nullable=True),
        sa.Column("llm_model_version", sa.String(length=128), nullable=True),
        sa.Column("expanded_retrieval_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("initiated_by", sa.String(length=128), nullable=False),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_classification_runs"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_classification_runs_tenant_id"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "id"],
            [f"{SCHEMA}.operation_runs.tenant_id", f"{SCHEMA}.operation_runs.id"],
            name="fk_classification_runs_operation",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id", "asset_id"],
            [f"{SCHEMA}.data_assets.tenant_id", f"{SCHEMA}.data_assets.id"],
            name="fk_classification_runs_asset",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("asset_version > 0", name="ck_classification_runs_asset_version"),
        sa.CheckConstraint(f"mode IN {_MODES} AND effective_mode IN {_MODES}", name="ck_classification_runs_mode"),
        sa.CheckConstraint(f"stage IN {_STAGES}", name="ck_classification_runs_stage"),
        schema=SCHEMA,
    )
    op.create_table(
        "rule_signals",
        sa.Column("signal_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rule_id", sa.String(length=128), nullable=False),
        sa.Column("rule_version", sa.String(length=128), nullable=False),
        sa.Column("claim_type", sa.String(length=32), nullable=False),
        sa.Column("target_level", sa.String(length=16), nullable=False),
        sa.Column("target_field_path", sa.String(length=256), nullable=True),
        sa.Column("proposed_value", sa.String(length=1024), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("evidence_ref", sa.String(length=128), nullable=False),
        sa.Column("explanation", sa.String(length=2000), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("signal_id", name="pk_rule_signals"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [f"{SCHEMA}.classification_runs.tenant_id", f"{SCHEMA}.classification_runs.id"],
            name="fk_rule_signals_run",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("target_level IN ('ASSET','FIELD')", name="ck_rule_signals_target"),
        sa.CheckConstraint("score >= 0 AND score <= 1", name="ck_rule_signals_score"),
        schema=SCHEMA,
    )
    op.create_table(
        "glossary_candidates",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("term_id", sa.String(length=128), nullable=True),
        sa.Column("term_name", sa.String(length=256), nullable=True),
        sa.Column("term_version", sa.String(length=64), nullable=True),
        sa.Column("match_method", sa.String(length=32), nullable=False),
        sa.Column("match_score", sa.Float(), nullable=False),
        sa.Column("constraint_status", sa.String(length=16), nullable=False),
        sa.Column("snapshot_version", sa.String(length=128), nullable=False),
        sa.Column("unmapped_text", sa.String(length=256), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_glossary_candidates"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [f"{SCHEMA}.classification_runs.tenant_id", f"{SCHEMA}.classification_runs.id"],
            name="fk_glossary_candidates_run",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "match_method IN ('EXACT','NORMALIZED','SYNONYM','ABBREVIATION','ALIAS','FUZZY')",
            name="ck_glossary_candidates_method",
        ),
        sa.CheckConstraint(
            "constraint_status IN ('ACCEPTED','REJECTED','CONFLICT')",
            name="ck_glossary_candidates_status",
        ),
        schema=SCHEMA,
    )
    op.create_table(
        "semantic_claims",
        sa.Column("claim_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("asset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("asset_version", sa.Integer(), nullable=False),
        sa.Column("target_level", sa.String(length=16), nullable=False),
        sa.Column("target_field_path", sa.String(length=256), nullable=True),
        sa.Column("claim_type", sa.String(length=32), nullable=False),
        sa.Column("proposed_value", sa.String(length=1024), nullable=False),
        sa.Column("term_id", sa.String(length=128), nullable=True),
        sa.Column("term_version", sa.String(length=64), nullable=True),
        sa.Column("method", sa.String(length=32), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("confidence_breakdown", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("conflict_severity", sa.String(length=16), nullable=False),
        sa.Column("verification_status", sa.String(length=16), nullable=False),
        sa.Column("explanation", sa.String(length=2000), nullable=False),
        sa.Column("input_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("claim_id", name="pk_semantic_claims"),
        sa.UniqueConstraint("tenant_id", "claim_id", name="uq_semantic_claims_tenant_id"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [f"{SCHEMA}.classification_runs.tenant_id", f"{SCHEMA}.classification_runs.id"],
            name="fk_semantic_claims_run",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "verification_status IN ('UNVERIFIED','PROPOSED','BLOCKED')",
            name="ck_semantic_claims_verification",
        ),
        sa.CheckConstraint("confidence >= 0 AND confidence <= 1", name="ck_semantic_claims_confidence"),
        sa.CheckConstraint("target_level IN ('ASSET','FIELD')", name="ck_semantic_claims_target"),
        schema=SCHEMA,
    )
    op.create_table(
        "evidence_links",
        sa.Column("claim_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_id", sa.String(length=128), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("evidence_kind", sa.String(length=32), nullable=False),
        sa.Column("support_note", sa.String(length=512), nullable=True),
        sa.PrimaryKeyConstraint("claim_id", "evidence_id", name="pk_evidence_links"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "claim_id"],
            [f"{SCHEMA}.semantic_claims.tenant_id", f"{SCHEMA}.semantic_claims.claim_id"],
            name="fk_evidence_links_claim",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "evidence_kind IN ('RULE_SIGNAL','GLOSSARY_TERM','CONTEXT_CHUNK',"
            "'PROFILE_FACT','VERIFIED_ANNOTATION')",
            name="ck_evidence_links_kind",
        ),
        schema=SCHEMA,
    )
    op.create_table(
        "conflict_reports",
        sa.Column("conflict_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("left_ref", sa.String(length=256), nullable=False),
        sa.Column("right_ref", sa.String(length=256), nullable=False),
        sa.Column("left_value", sa.String(length=1024), nullable=False),
        sa.Column("right_value", sa.String(length=1024), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("reason", sa.String(length=256), nullable=False),
        sa.Column("suggested_route", sa.String(length=32), nullable=False),
        sa.PrimaryKeyConstraint("conflict_id", name="pk_conflict_reports"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [f"{SCHEMA}.classification_runs.tenant_id", f"{SCHEMA}.classification_runs.id"],
            name="fk_conflict_reports_run",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("severity IN ('LOW','MEDIUM','HIGH')", name="ck_conflict_reports_severity"),
        schema=SCHEMA,
    )
    op.create_table(
        "safety_decisions",
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("decision", sa.String(length=32), nullable=False),
        sa.Column("detector", sa.String(length=64), nullable=False),
        sa.Column("reason_code", sa.String(length=64), nullable=False),
        sa.Column("cloud_llm_called", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("run_id", name="pk_safety_decisions"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [f"{SCHEMA}.classification_runs.tenant_id", f"{SCHEMA}.classification_runs.id"],
            name="fk_safety_decisions_run",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "decision IN ('ALLOW_LLM','REDACT_AND_CONTINUE','NON_LLM_ONLY','BLOCKED')",
            name="ck_safety_decisions_decision",
        ),
        schema=SCHEMA,
    )
    op.create_table(
        "annotation_proposals",
        sa.Column("proposal_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", sa.String(length=64), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("asset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("asset_version", sa.Integer(), nullable=False),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column("summary_confidence", sa.Float(), nullable=True),
        sa.Column("llm_stage_status", sa.String(length=32), nullable=False),
        sa.Column("route_recommendation", sa.String(length=32), nullable=False),
        sa.Column("route_reason_code", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("proposal_id", name="pk_annotation_proposals"),
        sa.UniqueConstraint("tenant_id", "run_id", name="uq_annotation_proposals_run"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "run_id"],
            [f"{SCHEMA}.classification_runs.tenant_id", f"{SCHEMA}.classification_runs.id"],
            name="fk_annotation_proposals_run",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("state IN ('PROPOSED','BLOCKED')", name="ck_annotation_proposals_state"),
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.execute(
        "DO $$ BEGIN "
        "IF EXISTS (SELECT 1 FROM layer1_catalog.operation_runs "
        "WHERE operation_type = 'classify_asset') OR "
        "EXISTS (SELECT 1 FROM layer1_catalog.classification_runs) THEN "
        "RAISE EXCEPTION 'remove F005 semantic-classification rows before downgrade'; "
        "END IF; END $$"
    )
    op.drop_table("annotation_proposals", schema=SCHEMA)
    op.drop_table("safety_decisions", schema=SCHEMA)
    op.drop_table("conflict_reports", schema=SCHEMA)
    op.drop_table("evidence_links", schema=SCHEMA)
    op.drop_table("semantic_claims", schema=SCHEMA)
    op.drop_table("glossary_candidates", schema=SCHEMA)
    op.drop_table("rule_signals", schema=SCHEMA)
    op.drop_table("classification_runs", schema=SCHEMA)
    op.drop_constraint("ck_operation_requests_type", "operation_requests", schema=SCHEMA)
    op.create_check_constraint(
        "ck_operation_requests_type",
        "operation_requests",
        f"operation_type IN {_F004_OPERATION_TYPES}",
        schema=SCHEMA,
    )
    op.drop_constraint("ck_operation_runs_scope_version", "operation_runs", schema=SCHEMA)
    op.create_check_constraint(
        "ck_operation_runs_scope_version",
        "operation_runs",
        "(operation_type = 'discovery' AND scope_version IS NOT NULL) OR "
        "(operation_type IN ('connection_test','index_document') AND scope_version IS NULL)",
        schema=SCHEMA,
    )
    op.drop_constraint("ck_operation_runs_states", "operation_runs", schema=SCHEMA)
    op.create_check_constraint(
        "ck_operation_runs_states",
        "operation_runs",
        f"operation_type IN {_F004_OPERATION_TYPES} AND state IN "
        "('queued','starting','running','succeeded','partial_success','failed',"
        "'cancel_requested','cancelled','timed_out') "
        "AND dispatch_state IN ('pending','published','unconfirmed')",
        schema=SCHEMA,
    )
