import {z} from 'zod';

const nullableString = z.string().nullable();

export const m04FieldSchema = z.object({
  field_id: z.string(), canonical_path: z.string(), state: z.string(),
  value_kind: nullableString, display_value: z.unknown(), empty_subtype: nullableString,
  mapping_rule_id: nullableString, transformation_reason: z.string(),
  source_paths: z.array(z.string()), evidence_count: z.number(),
  event_count: z.number(), observation_count: z.number(),
  source_present: z.boolean().optional(), source_type: nullableString.optional(),
  source_value: z.unknown().optional(), change: nullableString.optional(),
}).passthrough();

export const m04ElementSchema = z.object({
  document_element_id: z.string(), element_kind: z.string(), reading_order: z.number(),
  parent_element_id: nullableString, table_row: z.number().nullable(), table_column: z.number().nullable(),
  citation_locator_id: z.string(), text: z.string(), fields: z.array(m04FieldSchema),
  source_kind: nullableString.optional(), source_text: nullableString.optional(),
  text_changed: z.boolean().optional(), text_change_kind: nullableString.optional(),
}).passthrough();

export const m04ReviewReasonSchema = z.object({
  code: z.string(), canonical_path: nullableString.optional(), source_path: nullableString.optional(),
  expected_type: nullableString.optional(), related_source_record_id: nullableString.optional(),
  related_source_id: nullableString.optional(),
}).passthrough();

export const m04OutputSchema = z.object({
  position: z.number(), output_id: z.string(), message_type: z.string(), output_version: z.number(),
  completeness: z.string(), created_at: z.string(), output_checksum: z.string(),
  lineage_root: z.string(), observation_root: z.string(), predecessor_output_id: nullableString,
  normalization_policy: z.string(), mapping_policy: z.string(), input_kind: z.string(),
  field_count: z.number(), state_counts: z.record(z.string(), z.number()),
  fields: z.array(m04FieldSchema), raw: z.record(z.string(), z.unknown()),
  review_reasons: z.array(m04ReviewReasonSchema).default([]),
  source_record_id: z.string().optional(), rejected: z.boolean().optional(),
  rejection_codes: z.array(z.string()).optional(), duplicate_group_ids: z.array(z.string()).optional(),
  values: z.record(z.string(), z.unknown()).optional(),
  document_version_id: z.string().optional(), element_count: z.number().optional(),
  elements: z.array(m04ElementSchema).optional(),
  source_available: z.boolean().optional(), source_document: z.unknown().optional(),
}).passthrough();

const m04BatchContextSchema = z.object({
  run_id: z.string(), step_run_id: z.string(), asset_id: z.string(), asset_display_name: z.string(),
  source_display_name: nullableString.optional(), data_kind: nullableString.optional(),
  artifact_id: z.string(), artifact_checksum: z.string(), batch_id: z.string(),
  output_kind: z.string(), output_count: z.number(), root_checksum: z.string(),
});

export const m04OutputPageSchema = m04BatchContextSchema.extend({
  position_start: z.number(), items: z.array(m04OutputSchema), next_cursor: nullableString.optional(),
  source_included: z.boolean().optional(), source_error: nullableString.optional(),
}).passthrough();

export const m04FieldSummarySchema = z.object({
  canonical_path: z.string(), total: z.number(), valid: z.number(), valid_ratio: z.number(),
  state_counts: z.record(z.string(), z.number()), value_kinds: z.record(z.string(), z.number()),
  mapping_rule_id: nullableString, source_paths: z.array(z.string()), sample_value: z.unknown(),
}).passthrough();

export const m04SummarySchema = m04BatchContextSchema.extend({
  field_observation_count: z.number(), completeness: z.record(z.string(), z.number()),
  rejected: z.number(), rejection_codes: z.record(z.string(), z.number()), duplicate_flagged: z.number(),
  duplicate_primary: z.number().default(0),
  review_reasons: z.array(z.object({
    code: z.string(), path: nullableString, expected_type: nullableString, count: z.number(),
    examples: z.array(z.string()).default([]),
  })).default([]),
  element_count: z.number(), element_kinds: z.record(z.string(), z.number()), text_characters: z.number(),
  fields: z.array(m04FieldSummarySchema),
}).passthrough();

export type M04Field = z.infer<typeof m04FieldSchema>;
export type M04ReviewReason = z.infer<typeof m04ReviewReasonSchema>;

const temporalKinds = new Set(['INSTANT', 'LOCAL_DATETIME', 'OFFSET_DATETIME', 'DATE', 'LOCAL_TIME']);
const invalidFormatLabels: Record<string, string> = {
  EMAIL: 'Email sai định dạng', PHONE: 'SĐT không hợp lệ', MONEY: 'Số tiền sai định dạng',
  INTEGER: 'Số nguyên sai định dạng', DECIMAL: 'Số thập phân sai định dạng',
  CUSTOMER_CODE: 'Mã khách hàng sai định dạng', BOOLEAN: 'Giá trị đúng/sai không hợp lệ',
};

/** Specific Vietnamese label for one M04 review reason. */
export function reviewReasonLabel(reason: M04ReviewReason): string {
  const path = reason.canonical_path && reason.canonical_path !== '/' ? reason.canonical_path : reason.source_path ?? '';
  const field = path ? ` (${path})` : '';
  switch (reason.code) {
    case 'DUPLICATE_REPLAY':
      return `Bản lặp của ${reason.related_source_id ?? 'bản gốc'}`;
    case 'DUPLICATE_KEY_CONFLICT':
      return reason.related_source_id ? `Trùng khóa, khác nội dung với ${reason.related_source_id}` : 'Trùng khóa, khác nội dung';
    case 'INVALID_FORMAT': {
      const kind = reason.expected_type ?? '';
      const label = temporalKinds.has(kind) ? 'Ngày giờ sai định dạng' : invalidFormatLabels[kind] ?? 'Sai định dạng';
      return `${label}${field}`;
    }
    case 'UNMAPPED_ENUM': return `Giá trị ngoài danh mục${field}`;
    case 'UNMAPPED_FIELD': return `Trường lạ ngoài schema${field}`;
    case 'REQUIRED_FIELD_MISSING': return `Thiếu trường bắt buộc${field}`;
    case 'NULL_NOT_ALLOWED': return `Null không được phép${field}`;
    case 'BOUND_EXCEEDED': return `Vượt giới hạn độ dài${field}`;
    case 'TIMEZONE_MISSING': return `Thiếu múi giờ${field}`;
    case 'CURRENCY_AMBIGUOUS': return `Không rõ đơn vị tiền tệ${field}`;
    case 'PHONE_REGION_MISSING': return `SĐT thiếu mã vùng${field}`;
    default: return `${reason.code}${field}`;
  }
}

/** Short explanation shown in tooltips for each review reason code. */
export function reviewReasonHelp(reason: M04ReviewReason): string {
  switch (reason.code) {
    case 'DUPLICATE_REPLAY': return 'Bản ghi đến sau, nội dung trùng hoàn toàn với bản gốc (chỉ khác _id). Bản gốc vẫn được giữ là “Đầy đủ”.';
    case 'DUPLICATE_KEY_CONFLICT': return 'Cùng khóa trùng lặp nhưng nội dung khác nhau; cần người quyết định bản nào đúng.';
    case 'INVALID_FORMAT': return 'Giá trị nguồn không đúng định dạng mà policy yêu cầu; M04 không đoán giá trị.';
    case 'UNMAPPED_ENUM': return 'Giá trị không nằm trong danh mục được policy cho phép.';
    case 'UNMAPPED_FIELD': return 'Bản ghi có trường không có trong schema chuẩn (schema drift).';
    default: return `Mã quan sát M04: ${reason.code}`;
  }
}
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
