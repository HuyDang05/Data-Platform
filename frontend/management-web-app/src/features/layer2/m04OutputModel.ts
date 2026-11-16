import {z} from 'zod';

const nullableString = z.string().nullable();

export const m04FieldSchema = z.object({
  field_id: z.string(), canonical_path: z.string(), state: z.string(),
  value_kind: nullableString, display_value: z.unknown(), empty_subtype: nullableString,
  mapping_rule_id: nullableString, transformation_reason: z.string(),
  source_paths: z.array(z.string()), evidence_count: z.number(),
  event_count: z.number(), observation_count: z.number(),
}).passthrough();

export const m04ElementSchema = z.object({
  document_element_id: z.string(), element_kind: z.string(), reading_order: z.number(),
  parent_element_id: nullableString, table_row: z.number().nullable(), table_column: z.number().nullable(),
  citation_locator_id: z.string(), text: z.string(), fields: z.array(m04FieldSchema),
}).passthrough();

export const m04OutputSchema = z.object({
  position: z.number(), output_id: z.string(), message_type: z.string(), output_version: z.number(),
  completeness: z.string(), created_at: z.string(), output_checksum: z.string(),
  lineage_root: z.string(), observation_root: z.string(), predecessor_output_id: nullableString,
  normalization_policy: z.string(), mapping_policy: z.string(), input_kind: z.string(),
  field_count: z.number(), state_counts: z.record(z.string(), z.number()),
  fields: z.array(m04FieldSchema), raw: z.record(z.string(), z.unknown()),
  source_record_id: z.string().optional(), rejected: z.boolean().optional(),
  rejection_codes: z.array(z.string()).optional(), duplicate_group_ids: z.array(z.string()).optional(),
  values: z.record(z.string(), z.unknown()).optional(),
  document_version_id: z.string().optional(), element_count: z.number().optional(),
  elements: z.array(m04ElementSchema).optional(),
}).passthrough();

const m04BatchContextSchema = z.object({
  run_id: z.string(), step_run_id: z.string(), asset_id: z.string(), asset_display_name: z.string(),
  source_display_name: nullableString.optional(), data_kind: nullableString.optional(),
  artifact_id: z.string(), artifact_checksum: z.string(), batch_id: z.string(),
  output_kind: z.string(), output_count: z.number(), root_checksum: z.string(),
});

export const m04OutputPageSchema = m04BatchContextSchema.extend({
  position_start: z.number(), items: z.array(m04OutputSchema), next_cursor: nullableString.optional(),
}).passthrough();

export const m04FieldSummarySchema = z.object({
  canonical_path: z.string(), total: z.number(), valid: z.number(), valid_ratio: z.number(),
  state_counts: z.record(z.string(), z.number()), value_kinds: z.record(z.string(), z.number()),
  mapping_rule_id: nullableString, source_paths: z.array(z.string()), sample_value: z.unknown(),
}).passthrough();

export const m04SummarySchema = m04BatchContextSchema.extend({
  field_observation_count: z.number(), completeness: z.record(z.string(), z.number()),
  rejected: z.number(), rejection_codes: z.record(z.string(), z.number()), duplicate_flagged: z.number(),
  element_count: z.number(), element_kinds: z.record(z.string(), z.number()), text_characters: z.number(),
  fields: z.array(m04FieldSummarySchema),
}).passthrough();

export type M04Field = z.infer<typeof m04FieldSchema>;
export type M04Element = z.infer<typeof m04ElementSchema>;
export type M04Output = z.infer<typeof m04OutputSchema>;
export type M04OutputPage = z.infer<typeof m04OutputPageSchema>;
export type M04FieldSummary = z.infer<typeof m04FieldSummarySchema>;
export type M04Summary = z.infer<typeof m04SummarySchema>;

/** Render a canonical display value (string, boolean, list, object) as text. */
export function formatM04Value(value: unknown): string {
  if (value === null || value === undefined) return '';
  if (typeof value === 'string') return value;
  if (typeof value === 'number' || typeof value === 'boolean') return String(value);
  return JSON.stringify(value);
}
