import {z} from 'zod';

export const qualitySessionSchema = z.object({
  principal_id: z.string(), organization_id: z.string(),
  roles: z.array(z.string()), scopes: z.array(z.string()),
});

export const reviewTaskSchema = z.object({
  task_id: z.string(), target_id: z.string(), target_version: z.number(), generation: z.number(),
  required_role: z.string(), due_at: z.string(), version: z.number(), state: z.string(),
  claimant_id: z.string().nullable().optional(), lease_id: z.string().nullable().optional(),
  lease_expires_at: z.string().nullable().optional(), owner_module: z.string(),
  target_checksum: z.string(), root_run_id: z.string(), cancellation_fence: z.number(),
  root_target_id: z.string().nullable().optional(),
}).passthrough();

export const reviewTaskPageSchema = z.object({
  items: z.array(reviewTaskSchema), next_cursor: z.string().nullable().optional(),
});

export const evidencePreviewSchema = z.object({
  task_id: z.string(), target_id: z.string(), target_version: z.number(), generation: z.number(),
  preview: z.unknown().nullable(), redaction: z.string(),
});

export const decisionReceiptSchema = z.object({
  task_id: z.string(), task_state: z.string(), task_version: z.number(), decision_id: z.string(),
  decision_state: z.string(), outcome_id: z.string(), effect_state: z.string(),
});

export const effectSchema = z.object({
  outcome_id: z.string(), target_id: z.string(), input_binding_hash: z.string(), state: z.string(),
  failure_code: z.string().nullable().optional(), receipt: z.record(z.string(), z.unknown()).nullable().optional(),
}).passthrough();

export const manifestSchema = z.object({
  manifest_id: z.string(), logical_id: z.string(), version: z.number(), organization_id: z.string(),
  root_run_id: z.string(), generation: z.number(), scope_key: z.string(), lifecycle: z.string(),
  groups: z.array(z.record(z.string(), z.unknown())).default([]),
  omissions: z.array(z.record(z.string(), z.unknown())).default([]),
  receipts: z.array(z.record(z.string(), z.unknown())).default([]),
  quality_report_id: z.string(), lineage_root: z.string(), completeness: z.string(),
  workflow_snapshot_id: z.string().optional(), input_root: z.string().optional(), policy_root: z.string().optional(),
}).passthrough();

export const qualityReportSchema = z.object({
  report_id: z.string(), organization_id: z.string(), evaluation_id: z.string(), generation: z.number(),
  per_dimension_scores: z.record(z.string(), z.number()).default({}),
  machine_quality_score_bp: z.number().nullable(), adjudicated_quality_score_bp: z.number().nullable(),
  blocking_failures: z.array(z.unknown()).default([]), unresolved_review_requirements: z.array(z.unknown()).default([]),
  decision: z.string(), gate_reason_codes: z.array(z.string()).default([]), evaluation_state: z.string(),
  report_checksum: z.string(), rule_results_ref: z.record(z.string(), z.unknown()),
}).passthrough();

export const layer2CapabilitiesSchema = z.object({
  status_schema_version: z.string().default('1.0'),
  module_statuses: z.record(z.string(), z.object({
    module_id: z.string(), display_name: z.string(), implementation_status: z.string(),
    runtime_status: z.string(), configured: z.boolean(), worker_ready: z.boolean(),
    verification_status: z.string(), production_status: z.string(),
    blocking_reason: z.string().nullable().optional(), required_action: z.string().nullable().optional(),
  }).passthrough()).default({}),
  status_legend: z.record(z.string(), z.string()).default({}),
  modules: z.record(z.string(), z.unknown()),
  reason_messages_vi: z.record(z.string(), z.string()).default({}),
});

export const semanticArtifactSchema = z.object({
  semantic_id: z.string(), run_id: z.string(), asset_id: z.string(), kind: z.string(),
  fact_type: z.string().nullable(), relation_type: z.string().nullable(), subject: z.string(),
  predicate: z.string(), object: z.string(), confidence_bp: z.number(), polarity: z.string(),
  status: z.string(), review_required: z.boolean(), checksum: z.string(),
  evidence: z.object({reference: z.string(), redaction: z.string(), checksum: z.string()}),
}).passthrough();
export const chunkArtifactSchema = z.object({
  chunk_id: z.string(), run_id: z.string(), asset_id: z.string(), ordinal: z.number(),
  parent_chunk_id: z.string().nullable(), hierarchy_path: z.array(z.string()),
  source_mapping: z.record(z.string(), z.unknown()), token_count: z.number(),
  character_count: z.number(), checksum: z.string(), embedding: z.object({
    status: z.string(), profile: z.string(), execution_kind: z.string(),
    dimension: z.number(), checksum: z.string(),
  }),
}).passthrough();
export const semanticArtifactPageSchema = z.object({items: z.array(semanticArtifactSchema), next_cursor: z.string().nullable().optional()});
export const chunkArtifactPageSchema = z.object({items: z.array(chunkArtifactSchema), next_cursor: z.string().nullable().optional()});

export type QualitySession = z.infer<typeof qualitySessionSchema>;
export type ReviewTask = z.infer<typeof reviewTaskSchema>;
export type Manifest = z.infer<typeof manifestSchema>;
export type QualityReport = z.infer<typeof qualityReportSchema>;
export type SemanticArtifact = z.infer<typeof semanticArtifactSchema>;
export type ChunkArtifact = z.infer<typeof chunkArtifactSchema>;
