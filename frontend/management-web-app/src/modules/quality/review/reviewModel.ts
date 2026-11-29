import {z} from 'zod';
import {apiGet, apiRequest, routes, type SessionIdentity} from '../../../shared/api';
import {cardSchema, type Card} from '../../../shared/api/entityCard';
import {reasonLabel, relationLabel, roleLabel} from '../../../shared/labels/entityLabels';

const nullable = z.string().nullable().optional();

// ---- M05: entity-link review groups (explorer/reviews) ------------------------------------------
export const memberSchema = z.looseObject({
  member_id: z.string(), entity_type: z.string(), source_display_name: nullable, asset_display_name: nullable,
  values: z.record(z.string(), z.string()).default({}), states: z.record(z.string(), z.string()).default({}),
  mention: z.looseObject({document_name: nullable, reading_order: z.number().nullable().optional(), text: nullable, value: nullable}).optional(),
});
export type ReviewMember = z.infer<typeof memberSchema>;
export const decisionViewSchema = z.looseObject({action: z.string(), actor_id: nullable, note: nullable, decided_at: nullable, relation_id: nullable});
export const pairSchema = z.looseObject({
  review_requirement_id: z.string(), candidate_kind: nullable, relation_type: nullable, reason_codes: z.array(z.string()).default([]),
  matched: z.array(z.looseObject({left_role: z.string(), right_role: z.string(), value: z.string()})).default([]),
  requirement_count: z.number().optional(), requirement_ids: z.array(z.string()).optional(), status: z.string().default('PENDING'), decision: decisionViewSchema.nullable().optional(),
  sides: z.array(z.looseObject({member: memberSchema, entity: cardSchema.nullable().optional()})).default([]),
});
export type ReviewPair = z.infer<typeof pairSchema>;
export const pairPageSchema = z.looseObject({
  status: z.looseObject({state: z.string()}).optional(), items: z.array(pairSchema).default([]), total: z.number().default(0), counts: z.record(z.string(), z.number()).default({}),
});
export const pairResultSchema = z.looseObject({action: z.string(), requirements: z.number().default(0), created: z.number().default(0), relations_created: z.number().default(0)});

// ---- M08: semantic results that need a person (quality-review/review-items) --------------------
export const itemSchema = z.looseObject({
  requirement_id: z.string(), artifact_id: z.string(), artifact_kind: z.string().default(''), semantic_key: nullable, decision_score_bp: z.number().nullable().optional(),
  support_coverage_bp: z.number().nullable().optional(), reason_codes: z.array(z.string()).default([]), asset_id: z.string().default(''), display_name: nullable,
  state: z.string(), action: nullable, reason: nullable, actor_id: nullable, decided_at: nullable, effect_state: nullable, receipt_state: nullable, result_artifact_id: nullable,
  processors: z.array(z.string()).nullable().optional(), value: z.unknown().optional(), value_details: z.record(z.string(), z.unknown()).nullable().optional(), version: z.number().default(1),
});
export type ReviewItem = z.infer<typeof itemSchema>;
export const itemPageSchema = z.looseObject({total: z.number().default(0), counts: z.record(z.string(), z.number()).default({}), effects: z.record(z.string(), z.number()).default({}), items: z.array(itemSchema).default([])});
export const itemDetailSchema = itemSchema.extend({
  details: z.record(z.string(), z.unknown()).default({}),
  evidence: z.array(z.looseObject({owner: nullable, kind: nullable, object_id: nullable, support_role: nullable, text: nullable, reading_order: z.number().nullable().optional()})).default([]),
});
export type ReviewItemDetail = z.infer<typeof itemDetailSchema>;

export type Queue = 'm05' | 'm08';
export const PAGE = 100;
const scopeOf = (session: SessionIdentity) => [session.organizationId, session.roles.join(',')] as const;
export const reviewQueries = {
  pairs: (session: SessionIdentity, status: string) => ({
    queryKey: ['quality', 'review', 'm05', status, ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.entityExplorerReviews, {schema: pairPageSchema, query: {status: status || undefined, offset: 0, limit: PAGE}, signal}),
    refetchInterval: 30_000,
  }),
  items: (session: SessionIdentity, state: string) => ({
    queryKey: ['quality', 'review', 'm08', state, ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.qualityReviewItems, {schema: itemPageSchema, query: {state: state || undefined, offset: 0, limit: PAGE}, signal}),
    // Poll quickly while a decision's effect is still being applied to M06.
    refetchInterval: (query: {state: {data?: z.infer<typeof itemPageSchema>}}) => (query.state.data?.items.some(item => item.action && item.effect_state === 'PENDING') ? 3_000 : 15_000),
  }),
  detail: (session: SessionIdentity, requirementId: string) => ({
    queryKey: ['quality', 'review', 'm08', 'detail', requirementId, ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.qualityReviewItem(requirementId), {schema: itemDetailSchema, signal}),
  }),
};
export const decidePair = (id: string, action: 'APPROVE' | 'REJECT', note: string) =>
  apiRequest(routes.entityReviewDecision(id), {method: 'POST', body: {action, note: note.trim()}, schema: pairResultSchema});
export const decideItem = (id: string, action: 'APPROVE' | 'REJECT', reason: string) =>
  apiRequest(routes.qualityReviewDecision(id), {method: 'POST', body: {action, reason: reason.trim()}, schema: z.looseObject({})});
export const reconcileItem = (id: string) => apiRequest(routes.qualityReviewReconcile(id), {method: 'POST', schema: z.looseObject({})});

// ---- labels --------------------------------------------------------------------------------------
export const PAIR_STATUS = ['', 'PENDING', 'APPROVED', 'REJECTED', 'MIXED'] as const;
export const ITEM_STATE = ['', 'OPEN', 'DECIDED'] as const;
export const STATUS_TONE: Record<string, {tone: string; icon: 'check' | 'x' | 'tri' | 'scan'}> = {
  PENDING: {tone: 'review', icon: 'scan'}, OPEN: {tone: 'review', icon: 'scan'}, APPROVED: {tone: 'success', icon: 'check'}, REJECTED: {tone: 'danger', icon: 'x'},
  MIXED: {tone: 'warning', icon: 'tri'}, DECIDED: {tone: 'neutral', icon: 'check'},
};
export const REASON_VI: Record<string, string> = {
  MODEL_ONLY_REQUIRES_REVIEW: 'Chỉ do mô hình tạo, chưa có bằng chứng quy tắc độc lập nên cần người duyệt.',
  HEURISTIC_RULE_REQUIRES_REVIEW: 'Do quy tắc heuristic tạo, độ chắc chắn thấp nên cần người duyệt.',
  LOW_CALIBRATED_SCORE: 'Điểm đã hiệu chỉnh thấp hơn ngưỡng chấp nhận tự động.',
};
export const ERROR_VI: Record<string, string> = {
  'L2-M05-REVIEW-STALE': 'M05 đã đánh giá lại cặp này ở lần chạy sau; hãy tải lại danh sách.',
  'L2-M05-REVIEW-ALREADY-DECIDED': 'Cặp này đã được người khác quyết định trước đó; hãy tải lại danh sách để xem kết quả.',
  'L2-M08-REVIEW-ALREADY-DECIDED': 'Kết quả này đã được người khác quyết định trước đó; hãy tải lại danh sách để xem kết quả.',
  'L2-REVIEW-STALE': 'Kết quả đã thay đổi sau khi bạn mở; hãy tải lại danh sách.',
};
export const STALE_CODES = new Set(['L2-M05-REVIEW-STALE', 'L2-M05-REVIEW-ALREADY-DECIDED', 'L2-M08-REVIEW-ALREADY-DECIDED', 'L2-REVIEW-STALE']);

export const fmt = (value: number | null | undefined) => (value == null ? '—' : new Intl.NumberFormat('vi-VN').format(value));
export const pctBp = (bp: number | null | undefined) => (bp == null ? '—' : `${(bp / 100).toFixed(1).replace('.', ',')}%`);
export const timeText = (iso: string | null | undefined) => (iso ? new Date(iso).toLocaleString('vi-VN', {dateStyle: 'short', timeStyle: 'short'}) : '—');
export const isMerge = (pair: ReviewPair) => pair.candidate_kind === 'SAME_ENTITY';
export const isPending = (pair: ReviewPair) => pair.status === 'PENDING';
export const itemOpen = (item: ReviewItem) => item.state === 'OPEN';
export const pairTitle = (pair: ReviewPair) => `${pair.candidate_kind ?? 'LINK'}${pair.relation_type ? ` · ${pair.relation_type}` : ''}`;
const CANDIDATE_LABEL: Record<string, string> = {TYPED_RELATION: 'Liên kết quan hệ', SAME_ENTITY: 'Có phải cùng một thực thể?', MERGE: 'Gộp hai thực thể', LINK: 'Liên kết'};
/** "Liên kết quan hệ · Đã đặt đơn hàng" — the code form (`pairTitle`) stays in the tooltip. */
export const pairHeading = (pair: ReviewPair) => {
  const kind = CANDIDATE_LABEL[pair.candidate_kind ?? 'LINK'] ?? pair.candidate_kind ?? 'Liên kết';
  return pair.relation_type ? `${kind} · ${relationLabel(pair.relation_type, 'OUT')}` : kind;
};
export const STATUS_VI: Record<string, string> = {PENDING: 'Chờ duyệt', OPEN: 'Chờ duyệt', APPROVED: 'Đã chấp nhận', REJECTED: 'Đã bác bỏ', MIXED: 'Kết quả lẫn', DECIDED: 'Đã quyết định'};
export {roleLabel};
export const sideTitle = (side: ReviewPair['sides'][number]) => side.entity?.title || side.member.mention?.value || side.member.asset_display_name || side.member.member_id;
export const monogram = (name: string | null | undefined) => (name ?? '?').split(/[\s_\-.]+/).filter(Boolean).slice(0, 2).map(part => part[0]!.toUpperCase()).join('') || '?';
export const matchedLabel = (left: string, right: string) => `${roleLabel(left)} ↔ ${roleLabel(right)}`;
export const reasonText = (code: string) => reasonLabel(code);
export const itemLabel = (item: ReviewItem) => `${item.semantic_key ?? item.artifact_kind}: ${valueShort(item.value)}`;
export const itemTitle = (item: ReviewItem) => item.semantic_key ?? item.artifact_kind;

export function valueShort(value: unknown): string {
  if (value == null) return '—';
  if (typeof value === 'object') {
    const object = value as Record<string, unknown>;
    if (Object.keys(object).length === 1 && 'value' in object && typeof object.value !== 'object') return String(object.value);
    return JSON.stringify(value);
  }
  return String(value);
}
export const valueJson = (value: unknown) => (typeof value === 'object' && value !== null ? JSON.stringify(value, null, 2) : '');

export function searchPairs(items: ReviewPair[], q: string): ReviewPair[] {
  const needle = q.trim().toLowerCase();
  if (!needle) return items;
  return items.filter(pair => [pairTitle(pair), ...pair.reason_codes, ...pair.sides.map(sideTitle), ...pair.matched.map(match => match.value)].join(' ').toLowerCase().includes(needle));
}
export function searchItems(items: ReviewItem[], q: string): ReviewItem[] {
  const needle = q.trim().toLowerCase();
  if (!needle) return items;
  return items.filter(item => [itemLabel(item), item.display_name ?? '', item.semantic_key ?? '', ...item.reason_codes].join(' ').toLowerCase().includes(needle));
}

/** Split an evidence line into plain / highlighted segments around the model's quote. */
export function highlightQuote(text: string, quote: string): {t: string; hit: boolean}[] {
  const needle = quote.trim().toLowerCase();
  if (!needle) return [{t: text, hit: false}];
  const at = text.toLowerCase().indexOf(needle);
  if (at < 0) return [{t: text, hit: false}];
  return [{t: text.slice(0, at), hit: false}, {t: text.slice(at, at + needle.length), hit: true}, {t: text.slice(at + needle.length), hit: false}].filter(part => part.t);
}
export function quoteOf(item: ReviewItem | ReviewItemDetail): string {
  const extras = item.value_details ?? {};
  const raw = extras.quote ?? extras.model_quote ?? (item as ReviewItemDetail).details?.quote;
  return typeof raw === 'string' ? raw : '';
}

export type {Card};
