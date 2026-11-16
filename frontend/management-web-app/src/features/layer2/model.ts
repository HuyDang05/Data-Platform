import {z} from 'zod';

const nullableString = z.string().nullable();

export const layer2RunSchema = z.object({
  run_id: z.string(), root_run_id: z.string(), replay_of_run_id: nullableString,
  correlation_id: z.string(), state: z.string(), completion_label: nullableString,
  workflow_phase: z.string().optional(),
  revision: z.number(), source_id: nullableString, source_display_name: nullableString.optional(),
  manifest_id: nullableString, manifest_version: z.number().nullable(), policy_id: nullableString,
  policy_version: nullableString, deadline_at: z.string(),
  step_counts: z.record(z.string(), z.number()), current_modules: z.array(z.string()),
  asset_count: z.number(), normalized_outputs: z.number(), entity_outputs: z.number(),
  completed_assets: z.number().default(0), failed_assets: z.number().default(0),
  in_progress_assets: z.number().default(0),
  module_progress: z.record(z.string(), z.object({total: z.number(), succeeded: z.number()})).default({}),
  needs_review: z.number(), attempt_number: z.number().default(1), attempt_count: z.number().default(1),
  is_latest_attempt: z.boolean().default(true), is_historical: z.boolean().default(false),
  latest_run_id: z.string().optional(), latest_state: z.string().optional(),
  partial_output_count: z.number().default(0), cancellation_context: nullableString.optional(),
  started_at: nullableString.optional(), updated_at: nullableString.optional(),
  finished_at: nullableString.optional(), duration_seconds: z.number().nullable().optional(),
}).passthrough();

export const layer2PageSchema = z.object({items: z.array(layer2RunSchema), next_cursor: nullableString.optional()});

export const layer2OverviewSchema = z.object({
  total_runs: z.number(), total_attempts: z.number().optional(), running_runs: z.number(),
  failed_runs: z.number(), completed_m01_m05_runs: z.number(), processed_assets: z.number().default(0),
  normalized_outputs: z.number(), entity_outputs: z.number(), needs_review: z.number(),
  quarantined_assets: z.number().default(0), attention: z.array(z.record(z.string(), z.unknown())).default([]),
  runtime: z.record(z.string(), z.string()), completion_label: z.string(),
});

export const layer2ArtifactSchema = z.object({
  schema_version: z.string(), artifact_id: z.string(), artifact_kind: z.string(), artifact_version: z.number(),
  checksum_sha256: z.string(), run_id: z.string(), manifest_id: z.string(), manifest_version: z.number(),
  asset_id: z.string(), asset_display_name: z.string(), step_run_id: z.string(), module_owner: z.string(),
  upstream_artifact_ids: z.array(z.string()).default([]), item_count: z.number().nullable(),
  created_at: nullableString.optional(), is_current_attempt: z.boolean().optional(), history_status: z.string().optional(),
  decision_summary: z.record(z.string(), z.number()).nullable().optional(),
  resolution: z.object({
    mode: z.string(), auto_link_enabled: z.boolean(), snapshots: z.array(z.record(z.string(), z.unknown())),
    decisions: z.array(z.record(z.string(), z.unknown())),
  }).nullable().optional(),
}).passthrough();

export const layer2StepSchema = z.object({
  step_run_id: z.string(), node_key: z.string(), asset_id: z.string(), asset_display_name: z.string(),
  module_owner: z.string(), operation: z.string(), activation_mode: z.string(), pipeline_order: z.number(),
  state: z.string(), attempt: z.number(), output_count: z.number(), outputs: z.array(layer2ArtifactSchema).default([]),
  dependency_node_keys: z.array(z.string()).default([]), safe_error_code: nullableString,
  safe_error_message: nullableString, blocked_by_step_run_id: nullableString.optional(),
  started_at: nullableString, finished_at: nullableString,
  duration_seconds: z.number().nullable(),
}).passthrough();

export const layer2AssetSchema = z.object({
  asset_id: z.string(), display_name: z.string(), provider_asset_id: z.string(), safe_provider_path: z.string(),
  source_display_name: z.string(), data_kind: z.string(), mime_type: nullableString, provider_version: z.string(),
  checksum: nullableString, size: z.number().nullable(), route: z.string(), route_label: z.string(),
  branch_status: z.string(), current_or_failed_module: nullableString,
  step_states: z.record(z.string(), z.string()), step_summary: z.array(z.record(z.string(), z.unknown())),
  output_count: z.number(), normalized_output_count: z.number(), entity_output_count: z.number(),
}).passthrough();

export const layer2EntitySchema = z.object({projection_kind: z.enum(['CANONICAL_ENTITY', 'M05_BATCH'])}).passthrough();
export const layer2StepPageSchema = z.object({items: z.array(layer2StepSchema), next_cursor: nullableString.optional()});
export const layer2AssetPageSchema = z.object({items: z.array(layer2AssetSchema), next_cursor: nullableString.optional()});
export const layer2ArtifactPageSchema = z.object({items: z.array(layer2ArtifactSchema), next_cursor: nullableString.optional()});
export const layer2EntityPageSchema = z.object({items: z.array(layer2EntitySchema), next_cursor: nullableString.optional()});
export const normalizationPolicySchema = z.object({
  identity: z.string(), state: z.string(), checksum: z.string(), revision: z.number(),
  kind: z.string(), created_by: z.string().optional(), change_reason: z.string().optional(),
  created_at: z.string().or(z.date()).optional(),
}).passthrough();
export const normalizationAssignmentSchema = z.object({
  assignment_id: z.string(), workflow_policy_id: z.string(), workflow_policy_version: z.string(),
  source_id: z.string(), asset_id: z.string(), input_kind: z.string(),
  normalization_policy_id: z.string(), normalization_policy_version: z.string(),
  mapping_policy_id: z.string(), mapping_policy_version: z.string(),
}).passthrough();
export const schemaBaselineSchema = z.object({
  baseline_id: z.string(), state: z.string(), checksum: z.string(), candidate: z.boolean(),
}).passthrough();
export const normalizationPolicyPageSchema = z.object({items: z.array(normalizationPolicySchema)});
export const normalizationAssignmentPageSchema = z.object({items: z.array(normalizationAssignmentSchema)});
export const schemaBaselinePageSchema = z.object({items: z.array(schemaBaselineSchema)});
export const normalizationObservationPageSchema = z.object({items: z.array(z.object({
  observation_id: z.string(), code: z.string(), severity: z.string(), review_required: z.boolean(),
  run_id: z.string(), source_id: z.string(), asset_id: z.string(),
  source_path: z.string(), affected_count: z.number(), evidence_checksum: z.string(),
}).passthrough()), next_cursor: nullableString.optional()});
export const duplicateGroupPageSchema = z.object({items: z.array(z.object({
  group_id: z.string(), state: z.string(), checksum: z.string(), member_count: z.number(),
}).passthrough())});
export const entityResolutionPageSchema = z.object({
  items: z.array(z.record(z.string(), z.unknown())),
  next_cursor: nullableString.optional(),
});
export const platformHealthSchema = z.object({
  environment_profile: z.string(), database_readiness: z.string(),
  artifact_store_readiness: z.string(),
  encryption: z.object({mode: z.string(), key_version: z.string()}),
  m05_index_status: z.string(), worker_recovery_status: z.string(),
  contract_status: z.string(), layer3_handoff_status: z.string(),
  final_publication_blockers: z.array(z.string()),
  live_atlas_e2e: z.string(), live_drive_e2e: z.string(),
  artifact_lifecycle_counts: z.record(z.string(), z.number()), outbox_depth: z.number(),
  oldest_pending_publication: nullableString.optional(), quarantined_artifacts: z.number(),
  reconciliation_anomalies: z.array(z.string()),
  latest_backup: z.record(z.string(), z.unknown()).nullable(),
  module_runtime_status: z.record(z.string(), z.string()),
}).passthrough();
export const publicationArtifactPageSchema = z.object({
  items: z.array(z.record(z.string(), z.unknown())), next_cursor: nullableString.optional(),
});

export type Layer2Run = z.infer<typeof layer2RunSchema>;
export type Layer2Step = z.infer<typeof layer2StepSchema>;
export type Layer2Asset = z.infer<typeof layer2AssetSchema>;
export type Layer2Artifact = z.infer<typeof layer2ArtifactSchema>;
export type Layer2Entity = z.infer<typeof layer2EntitySchema> & Record<string, unknown>;
export type NormalizationPolicy = z.infer<typeof normalizationPolicySchema>;
export type NormalizationAssignment = z.infer<typeof normalizationAssignmentSchema>;
export type SchemaBaseline = z.infer<typeof schemaBaselineSchema>;
export type PlatformHealth = z.infer<typeof platformHealthSchema>;
