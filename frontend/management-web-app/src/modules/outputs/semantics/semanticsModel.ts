import {z} from 'zod';
import {apiGet, routes, type SessionIdentity} from '../../../shared/api';

const counts = z.record(z.string(), z.number()).default({});
const nullable = z.string().nullable().optional();
const reference = z.looseObject({owner: nullable, object_kind: nullable, object_id: nullable, label: nullable, kind: nullable});

export const summarySchema = z.looseObject({
  artifacts: z.number().default(0), by_kind: counts, by_disposition: counts, by_kind_disposition: counts, by_semantic_key: counts, by_tier: counts.optional(),
  model: z.looseObject({status: z.string(), model: nullable, mode: nullable, provider: nullable}).nullable().optional(),
  policy: z.looseObject({
    object_id: z.string(), version: z.number(), checksum: z.string(), rule_pack: nullable,
    topics: z.array(z.string()).default([]), claims: z.array(z.string()).default([]), document_types: z.array(z.string()).default([]),
    first_response_sla: z.record(z.string(), z.number()).nullable().optional(),
  }).nullable().optional(),
});
export type SemanticSummary = z.infer<typeof summarySchema>;

export const artifactSchema = z.looseObject({
  artifact_id: z.string(), version: z.number().default(1), kind: z.string(), semantic_key: z.string(), disposition: z.string(),
  reason_codes: z.array(z.string()).default([]), score_bp: z.number().nullable().optional(), calibration_state: nullable,
  subject: reference.default({}), linked_entity: reference.nullable().optional(), value: z.unknown().optional(),
  processors: z.array(z.string()).nullable().optional(), details: z.record(z.string(), z.unknown()).default({}),
  evidence: z.array(z.looseObject({owner: nullable, kind: nullable, object_id: nullable, support_role: nullable})).default([]),
  evidence_count: z.number().default(0), created_at: nullable,
});
export type SemanticArtifact = z.infer<typeof artifactSchema>;
export const artifactPageSchema = z.looseObject({items: z.array(artifactSchema), total: z.number().default(0), next_offset: z.number().nullable().optional()});

export const PAGE_SIZE = 50;
export interface ArtifactFilters {kind: string; disposition: string; key: string; subject: string}
export const NO_FILTERS: ArtifactFilters = {kind: '', disposition: '', key: '', subject: ''};
export const isFiltered = (filters: ArtifactFilters) => Object.values(filters).some(Boolean);

const scopeOf = (session: SessionIdentity) => [session.organizationId, session.roles.join(',')] as const;
export const semanticQueries = {
  summary: (session: SessionIdentity) => ({
    queryKey: ['outputs', 'semantics', 'summary', ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.semanticSummary, {schema: summarySchema, signal}),
    refetchInterval: 30_000,
  }),
  page: (session: SessionIdentity, filters: ArtifactFilters, offset: number) => ({
    queryKey: ['outputs', 'semantics', 'artifacts', filters, offset, ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.semanticArtifacts, {
      schema: artifactPageSchema, signal,
      query: {kind: filters.kind || undefined, disposition: filters.disposition || undefined, key: filters.key || undefined, subject: filters.subject || undefined, offset, limit: PAGE_SIZE},
    }),
  }),
};

export const KIND_ORDER = ['SEMANTIC_METADATA', 'ENRICHMENT_VALUE', 'ENTITY_MENTION', 'SEMANTIC_CLAIM', 'RELATIONSHIP_CLAIM', 'DERIVED_ASSESSMENT'] as const;
export const DISPOSITIONS = ['ACCEPTED', 'REVIEW_REQUIRED', 'REJECTED', 'SUPERSEDED'] as const;
export const DISP_CLASS: Record<string, string> = {ACCEPTED: 'success', REVIEW_REQUIRED: 'review', REJECTED: 'danger', SUPERSEDED: 'neutral'};
export const TIER_ORDER = ['DETERMINISTIC', 'CORROBORATED', 'MODEL_ONLY', 'CONFLICT', 'RULE_ONLY', 'HEURISTIC'];
export const TIER_COLOR: Record<string, string> = {
  DETERMINISTIC: 'var(--color-success-fg)', CORROBORATED: 'oklch(0.62 0.14 155)', MODEL_ONLY: 'oklch(0.6 0.13 300)',
  CONFLICT: 'oklch(0.62 0.17 30)', RULE_ONLY: 'oklch(0.62 0.12 250)', HEURISTIC: 'oklch(0.7 0.12 85)',
};

export const fmt = (value: number | null | undefined) => (value == null ? '—' : new Intl.NumberFormat('vi-VN').format(value));

export interface HeatRow {kind: string; cells: {disposition: string; n: number; pct: number}[]}
/** Rows = kinds that have data; cell shade is relative to the busiest cell of its column. */
export function heatmap(summary: SemanticSummary): HeatRow[] {
  const kinds = [...KIND_ORDER.filter(kind => summary.by_kind[kind] !== undefined), ...Object.keys(summary.by_kind).filter(kind => !(KIND_ORDER as readonly string[]).includes(kind))];
  const value = (kind: string, disposition: string) => summary.by_kind_disposition[`${kind}:${disposition}`] ?? 0;
  const max = Object.fromEntries(DISPOSITIONS.map(d => [d, Math.max(1, ...kinds.map(kind => value(kind, d)))]));
  return kinds.map(kind => ({kind, cells: DISPOSITIONS.map(disposition => {
    const n = value(kind, disposition);
    return {disposition, n, pct: n ? Math.round(8 + 62 * n / max[disposition]!) : 0};
  })}));
}

export function topKeys(summary: SemanticSummary, limit = 12): {key: string; n: number; width: number}[] {
  const entries = Object.entries(summary.by_semantic_key).filter(([, n]) => n > 0).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).slice(0, limit);
  const max = entries[0]?.[1] ?? 1;
  return entries.map(([key, n]) => ({key, n, width: Math.max(3, Math.round(n / max * 100))}));
}

const tierRank = (tier: string) => { const index = TIER_ORDER.indexOf(tier); return index < 0 ? 99 : index; };
export function tierSlices(summary: SemanticSummary): {tier: string; n: number; color: string}[] {
  return Object.entries(summary.by_tier ?? {}).filter(([, n]) => n > 0)
    .sort((a, b) => tierRank(a[0]) - tierRank(b[0]) || a[0].localeCompare(b[0]))
    .map(([tier, n]) => ({tier, n, color: TIER_COLOR[tier] ?? 'var(--color-text-tertiary)'}));
}

export function donutGradient(slices: {n: number; color: string}[]): string {
  const total = slices.reduce((t, s) => t + s.n, 0);
  if (!total) return 'var(--color-neutral-bg)';
  let acc = 0;
  const stops = slices.map(slice => {
    const from = acc / total * 100;
    acc += slice.n;
    const to = acc / total * 100;
    const edge = Math.max(from, to - 0.7);
    return `${slice.color} ${from.toFixed(2)}% ${edge.toFixed(2)}%,var(--color-surface) ${edge.toFixed(2)}% ${to.toFixed(2)}%`;
  });
  return `conic-gradient(${stops.join(',')})`;
}

export const isObject = (value: unknown): value is Record<string, unknown> => typeof value === 'object' && value !== null && !Array.isArray(value);
/** Short single-line text for the grid; objects collapse to JSON, `{value}` wrappers unwrap. */
export function valueText(value: unknown): string {
  if (value == null) return '—';
  if (isObject(value) && Object.keys(value).length === 1 && 'value' in value && !isObject(value.value)) return String(value.value);
  if (isObject(value) || Array.isArray(value)) return JSON.stringify(value);
  return String(value);
}
export const subjectText = (artifact: SemanticArtifact) => artifact.subject.label ?? artifact.subject.object_id ?? '—';
export const scoreText = (bp: number | null | undefined) => (bp == null ? '—' : `${(bp / 100).toFixed(1).replace('.', ',')}%`);
export const processorsOf = (artifact: SemanticArtifact) => (artifact.processors?.length ? artifact.processors : ['RULE']);
export const timeText = (iso: string | null | undefined) => (iso ? new Date(iso).toLocaleTimeString('vi-VN', {hour: '2-digit', minute: '2-digit'}) : '—');
export const rangeText = (offset: number, count: number, total: number) => (total ? `${offset + 1}–${offset + count} / ${fmt(total)}` : '0 kết quả');
export const KIND_LABEL: Record<string, string> = {
  SEMANTIC_METADATA: 'Metadata ngữ nghĩa', ENRICHMENT_VALUE: 'Giá trị tính toán', ENTITY_MENTION: 'Nhắc đến thực thể',
  SEMANTIC_CLAIM: 'Nhận định', RELATIONSHIP_CLAIM: 'Quan hệ', DERIVED_ASSESSMENT: 'Đánh giá suy ra',
};
export const artifactKindLabel = (kind: string) => KIND_LABEL[kind] ?? kind.replace(/_/g, ' ').toLowerCase().replace(/^./, ch => ch.toUpperCase());
export const DISP_LABEL: Record<string, string> = {ACCEPTED: 'Đã chấp nhận', REVIEW_REQUIRED: 'Cần duyệt', REJECTED: 'Bị loại', SUPERSEDED: 'Đã thay thế'};
export const TIER_LABEL: Record<string, string> = {
  DETERMINISTIC: 'Tất định (rule)', CORROBORATED: 'Rule + model khớp', MODEL_ONLY: 'Chỉ model', CONFLICT: 'Rule và model lệch', RULE_ONLY: 'Chỉ rule', HEURISTIC: 'Heuristic',
};

/** Taxonomy codes of the development M06 schema (`policy_registry.py`). */
export const TAXONOMY_LABEL: Record<string, string> = {
  CASE_NOTE: 'Ghi chú vụ việc', POLICY_REVIEW_NOTE: 'Ghi chú rà soát chính sách', UNCLASSIFIED: 'Chưa phân loại', SIZE_EXCHANGE: 'Đổi size',
  WRONG_ITEM: 'Giao sai hàng', QUALITY_ISSUE: 'Lỗi chất lượng', COD_RECONCILIATION: 'Đối soát COD', IDENTITY_AMBIGUITY: 'Nhập nhằng danh tính',
  STOCK_DISCREPANCY: 'Lệch tồn kho', REFUND: 'Hoàn tiền', PRIVACY_CONSENT: 'Đồng ý quyền riêng tư', WITHIN_SLA: 'Đạt SLA', BREACHED: 'Vượt SLA', UNKNOWN: 'Không xác định',
};
const KEY_LABEL: Record<string, string> = {
  'document.type': 'Loại tài liệu', 'document.summary': 'Tóm tắt tài liệu', 'ticket.first_response_minutes': 'Thời gian phản hồi đầu',
  'ticket.first_response_sla': 'SLA phản hồi đầu', 'customer.order_count': 'Số đơn hàng', 'customer.ticket_count': 'Số ticket',
  'customer.document_mention_count': 'Số lần được nhắc trong tài liệu', 'relation.placed': 'Quan hệ: khách đặt đơn',
  'relation.raised_by': 'Quan hệ: ticket do khách tạo', 'relation.concerns_order': 'Quan hệ: ticket về đơn hàng',
};
const KEY_PREFIX: [string, string][] = [
  ['document.topic.', 'Chủ đề'], ['document.claim.', 'Nhận định'], ['document.mention.', 'Nhắc đến'], ['document.policy_reference.', 'Tham chiếu chính sách'], ['relation.', 'Quan hệ'],
];
const words = (text: string) => text.replace(/[._]+/g, ' ').trim().toLowerCase();

/** `ticket.first_response_sla` → "SLA phản hồi đầu"; `document.topic.refund` → "Chủ đề · refund". */
export function semanticKeyLabel(key: string): string {
  if (KEY_LABEL[key]) return KEY_LABEL[key];
  const prefix = KEY_PREFIX.find(([start]) => `${key}.`.startsWith(start));
  if (prefix) { const rest = key.slice(prefix[0].length); return rest ? `${prefix[1]} · ${TAXONOMY_LABEL[rest.toUpperCase()] ?? words(rest)}` : prefix[1]; }
  const text = words(key);
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function minutesText(minutes: number): string {
  if (minutes < 60) return `${minutes} phút`;
  const hours = Math.floor(minutes / 60), rest = minutes % 60;
  if (hours < 48) return rest ? `${hours} giờ ${rest} phút` : `${hours} giờ`;
  return `${Math.floor(hours / 24)} ngày ${hours % 24} giờ`;
}

const VALUE_KEY_LABEL: Record<string, string> = {
  conclusion: 'Kết luận', minutes: 'Số phút', priority: 'Ưu tiên', threshold_minutes: 'Ngưỡng', relation_type: 'Quan hệ', label: 'Nhãn', text: 'Nội dung',
  summary: 'Tóm tắt', topic: 'Chủ đề', confidence: 'Độ tin cậy', polarity: 'Chiều', modality: 'Dạng',
};
const scalar = (value: unknown): string => {
  if (value == null) return '—';
  if (typeof value === 'boolean') return value ? 'Có' : 'Không';
  if (typeof value === 'number') return fmt(value);
  if (typeof value === 'string') return TAXONOMY_LABEL[value] ?? value;
  if (Array.isArray(value)) return value.map(scalar).join(', ');
  if (isObject(value)) return Object.entries(value).filter(([, item]) => item != null).map(([key, item]) => `${VALUE_KEY_LABEL[key] ?? words(key)}: ${scalar(item)}`).join(' · ');
  return String(value);
};

/** A semantic value in words: SLA verdicts, durations and taxonomy codes are spelled out; other objects become "Nhãn: giá trị · …". */
export function readableValue(key: string, value: unknown): string {
  const raw = isObject(value) && Object.keys(value).length === 1 && 'value' in value ? value.value : value;
  if (key === 'ticket.first_response_sla' && isObject(raw)) {
    const verdict = raw.conclusion != null ? TAXONOMY_LABEL[String(raw.conclusion)] ?? String(raw.conclusion)
      : typeof raw.met === 'boolean' ? (raw.met ? 'Đạt SLA' : 'Vượt SLA') : 'Chưa kết luận';
    const took = typeof raw.minutes === 'number' ? `phản hồi sau ${minutesText(raw.minutes)}` : 'chưa có thời điểm phản hồi';
    const limit = typeof raw.threshold_minutes === 'number' ? ` (ngưỡng ${minutesText(raw.threshold_minutes)}${raw.priority ? `, ưu tiên ${String(raw.priority)}` : ''})` : '';
    return `${verdict} — ${took}${limit}`;
  }
  if (key === 'ticket.first_response_minutes' && typeof raw === 'number') return minutesText(raw);
  return scalar(raw);
}
export const isRuleOnly =(summary: SemanticSummary) => summary.model?.status !== 'CONFIGURED';
