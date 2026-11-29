import {z} from 'zod';
import type {Catalog} from '../../../shared/api';

export const QUERY_MODES = ['AUTO', 'STRUCTURED', 'LEXICAL', 'DENSE', 'HYBRID', 'GRAPH', 'LINEAGE'] as const;
export type QueryMode = (typeof QUERY_MODES)[number];
export const KINDS = ['CUSTOMER', 'ORDER', 'TICKET', 'ENTITY', 'ARTIFACT'] as const;
export const OPERATORS = ['EQ', 'IN', 'PREFIX'] as const;
export const MAX_FILTERS = 32;
export const DEADLINE_SECONDS = 30;
export const MAX_HISTORY = 10;

export interface FilterRow {field: string; operator: (typeof OPERATORS)[number]; value: string}
export interface QueryForm {
  purpose: string; mode: QueryMode; text: string; kind: (typeof KINDS)[number]; identifier: string; scopes: string[];
  filters: FilterRow[]; pinned: boolean; topK: number; pageSize: number;
}
export const EMPTY_FORM: QueryForm = {purpose: '', mode: 'AUTO', text: '', kind: 'CUSTOMER', identifier: '', scopes: [], filters: [], pinned: false, topK: 5, pageSize: 20};

export const clamp = (value: number, min: number, max: number) => Math.max(min, Math.min(max, Math.trunc(value) || min));
export const isStructured = (mode: QueryMode) => mode === 'STRUCTURED';

export interface Pin {scope_key: string; manifest_id: string; manifest_version: number; manifest_checksum: string}
/** Pins come from the Layer 3 head the catalogue reports (the same manifest L4 will bind). */
export function pinsFor(catalog: Catalog | undefined, scopes: string[]): {pins: Pin[]; missing: string[]} {
  const pins: Pin[] = [], missing: string[] = [];
  for (const key of scopes) {
    const head = catalog?.items.find(item => item.scope_key === key)?.layer3_head;
    if (head?.manifest_id && head.manifest_version != null && head.manifest_checksum) pins.push({scope_key: key, manifest_id: head.manifest_id, manifest_version: head.manifest_version, manifest_checksum: head.manifest_checksum});
    else missing.push(key);
  }
  return {pins, missing};
}

/** Validation the form can do before sending; the server stays authoritative. */
export function validateForm(form: QueryForm, missingPins: string[]): string | null {
  if (!form.purpose) return 'Chọn purpose trước khi chạy truy vấn.';
  if (form.scopes.length === 0) return 'Chọn ít nhất một scope_keys (tối đa 16).';
  if (isStructured(form.mode) ? !form.identifier.trim() : !form.text.trim()) return isStructured(form.mode) ? 'Nhập identifier cho truy vấn STRUCTURED.' : 'Nhập text_query.';
  if (form.filters.some(row => !row.field.trim() || !row.value.trim())) return 'Mỗi bộ lọc cần cả field và value (hoặc xóa dòng trống).';
  if (form.pinned && missingPins.length) return `Chưa có manifest Layer 3 để ghim cho: ${missingPins.join(', ')}. Dùng snapshot CURRENT.`;
  return null;
}

export function buildRequest(form: QueryForm, organizationId: string, pins: Pin[], requestId: string, deadline: string, cursor: string | null = null): Record<string, unknown> {
  const filters = form.filters.map(row => ({field: row.field.trim(), operator: row.operator, value: row.operator === 'IN' ? [...new Set(row.value.split(',').map(part => part.trim()).filter(Boolean))] : row.value.trim()}));
  return {
    contract: 'data-platform.l4.m01.knowledge-query.v1', schema_version: '1.0', request_id: requestId, organization_id: organizationId, purpose: form.purpose, query_mode: form.mode,
    ...(isStructured(form.mode) ? {structured_query: {kind: form.kind, identifier: form.identifier.trim()}} : {text_query: form.text.trim()}),
    scope_keys: form.scopes, filters, snapshot_selector: form.pinned ? {mode: 'PINNED', pins} : {mode: 'CURRENT'},
    top_k: form.topK, page_size: form.pageSize, ...(cursor ? {cursor} : {}), deadline,
  };
}

const text = z.string();
export const responseSchema = z.looseObject({
  status: text, request_id: text.optional(), correlation_id: text.optional(),
  policy_decision: z.looseObject({decision_id: text, policy_id: text, policy_version: z.union([text, z.number()]).transform(String), policy_checksum: text}).optional(),
  snapshot_bindings: z.array(z.looseObject({scope_key: text, manifest_id: text, manifest_version: z.number(), manifest_checksum: text, receipt_id: text})).default([]),
  results: z.array(z.looseObject({result_id: text, result_type: text, scope_key: text.optional(), payload: z.record(z.string(), z.unknown()).default({}), evidence_ids: z.array(text).default([]), citation_ids: z.array(text).default([])})).default([]),
  evidence: z.array(z.looseObject({evidence_id: text, kind: text, artifact_id: text, artifact_version: z.number(), artifact_checksum: text})).default([]),
  citations: z.array(z.looseObject({citation_id: text, evidence_id: text, locator_type: text, locator: z.record(z.string(), z.unknown()).default({})})).default([]),
  masked_fields: z.array(text).default([]), warnings: z.array(text).default([]), next_cursor: text.nullable().optional(),
});
export type KnowledgeResponse = z.infer<typeof responseSchema>;

/** "Trang kế": keep the first page's decision/bindings, append results, dedupe evidence and citations. */
export function mergePages(first: KnowledgeResponse, next: KnowledgeResponse): KnowledgeResponse {
  const uniq = <T,>(items: T[], key: (item: T) => string) => [...new Map(items.map(item => [key(item), item])).values()];
  return {
    ...next, policy_decision: first.policy_decision ?? next.policy_decision, snapshot_bindings: uniq([...first.snapshot_bindings, ...next.snapshot_bindings], item => item.scope_key),
    results: uniq([...first.results, ...next.results], item => item.result_id), evidence: uniq([...first.evidence, ...next.evidence], item => item.evidence_id),
    citations: uniq([...first.citations, ...next.citations], item => item.citation_id), masked_fields: [...new Set([...first.masked_fields, ...next.masked_fields])], warnings: [...new Set([...first.warnings, ...next.warnings])],
    request_id: first.request_id ?? next.request_id, correlation_id: first.correlation_id ?? next.correlation_id,
  };
}

export const STATUS_TONE: Record<string, {tone: string; icon: 'check' | 'tri' | 'minus' | 'scan' | 'search'; label: string}> = {
  ANSWERED: {tone: 'success', icon: 'check', label: 'ANSWERED'}, PARTIAL: {tone: 'warning', icon: 'tri', label: 'PARTIAL'}, NO_MATCH: {tone: 'neutral', icon: 'minus', label: 'NO_MATCH'},
  INSUFFICIENT_EVIDENCE: {tone: 'review', icon: 'scan', label: 'INSUFFICIENT_EVIDENCE'}, NEEDS_DISAMBIGUATION: {tone: 'review', icon: 'search', label: 'NEEDS_DISAMBIGUATION'},
};
export const STATUS_NOTE: Record<string, string> = {
  PARTIAL: 'Layer 4 trả lời được nhưng có phần chưa đầy đủ (xem ghi chú bên dưới). Mọi kết quả hiển thị vẫn có bằng chứng kiểm được.', NO_MATCH: 'Không có bản ghi khớp truy vấn trong snapshot đã gắn.',
  INSUFFICIENT_EVIDENCE: 'Có ứng viên nhưng chưa đủ bằng chứng để trả lời.', NEEDS_DISAMBIGUATION: 'Truy vấn khớp nhiều đối tượng; hãy thu hẹp identifier hoặc bộ lọc.',
};

export interface ErrorDef {title: string; tone: string; icon: 'lock' | 'alert' | 'gauge' | 'history' | 'refresh' | 'db'; hint: string; action: string}
export const ERRORS: Record<string, ErrorDef> = {
  L4_AUTH_REQUIRED: {title: 'Cần xác thực', tone: 'warning', icon: 'lock', hint: 'Phiên không có danh tính hợp lệ. Kiểm tra X-Principal-ID/X-Roles trong Thiết lập hoặc đăng nhập lại.', action: 'Thử lại'},
  L4_ACCESS_DENIED: {title: 'Policy từ chối truy cập', tone: 'danger', icon: 'lock', hint: 'Policy của tổ chức không cho phép purpose, chế độ hoặc scope này. Đổi purpose hoặc nhờ quản trị viên xem lại policy.', action: 'Đổi purpose rồi thử lại'},
  L4_POLICY_UNAVAILABLE: {title: 'Policy chưa sẵn sàng', tone: 'danger', icon: 'lock', hint: 'Không đọc được policy truy cập đang hiệu lực. Mở Trung tâm chính sách để kiểm tra.', action: 'Thử lại'},
  L4_INVALID_REQUEST: {title: 'Yêu cầu không hợp lệ', tone: 'danger', icon: 'alert', hint: 'Một trường vượt giới hạn hoặc sai định dạng (identifier, bộ lọc, scope). Sửa rồi gửi lại.', action: 'Sửa và gửi lại'},
  L4_BUDGET_EXCEEDED: {title: 'Vượt ngân sách truy vấn', tone: 'warning', icon: 'gauge', hint: 'top_k × page_size vượt ngân sách cho purpose này. Giảm top_k hoặc page_size, thu hẹp scope_keys.', action: 'Giảm top_k rồi thử lại'},
  L4_RATE_LIMITED: {title: 'Gửi quá nhanh', tone: 'warning', icon: 'history', hint: 'Đã vượt giới hạn truy vấn. Chờ theo Retry-After rồi gửi lại.', action: 'Thử lại sau'},
  L4_SNAPSHOT_UNAVAILABLE: {title: 'Snapshot chưa sẵn sàng', tone: 'warning', icon: 'refresh', hint: 'Manifest được ghim hoặc manifest hiện hành chưa có receipt từ Layer 3. Kiểm tra Đồng bộ Layer 3 hoặc chọn snapshot CURRENT.', action: 'Thử lại'},
  L4_SNAPSHOT_REVOKED: {title: 'Snapshot đã bị thu hồi', tone: 'danger', icon: 'refresh', hint: 'Manifest đã ghim không còn hiệu lực. Chọn snapshot CURRENT hoặc ghim lại.', action: 'Dùng CURRENT'},
  L4_PIN_STALE: {title: 'Manifest ghim đã cũ', tone: 'warning', icon: 'refresh', hint: 'Scope đã có manifest mới hơn manifest được ghim. Ghim lại từ catalog.', action: 'Thử lại'},
  L4_CURSOR_INVALID: {title: 'Con trỏ trang không hợp lệ', tone: 'warning', icon: 'alert', hint: 'next_cursor đã hết hạn hoặc không khớp truy vấn. Chạy lại từ trang đầu.', action: 'Chạy lại'},
  L4_FILTER_UNSUPPORTED: {title: 'Bộ lọc không được hỗ trợ', tone: 'warning', icon: 'alert', hint: 'Một field hoặc toán tử không dùng được với chế độ này. Bỏ bộ lọc đó.', action: 'Sửa và gửi lại'},
  L4_STORE_UNAVAILABLE: {title: 'Store tạm thời không khả dụng', tone: 'danger', icon: 'db', hint: 'Một store cần cho truy vấn (vector hoặc graph) đang DOWN hoặc chưa cấu hình. Thử chế độ khác hoặc xem Sức khỏe hệ thống.', action: 'Thử lại'},
  L4_EVIDENCE_GAP: {title: 'Thiếu bằng chứng', tone: 'warning', icon: 'alert', hint: 'Kết quả không thể gắn bằng chứng nên bị chặn. Báo bộ phận dữ liệu kèm correlation_id.', action: 'Thử lại'},
  L4_AUDIT_UNAVAILABLE: {title: 'Không ghi được audit', tone: 'danger', icon: 'alert', hint: 'Truy vấn bị chặn vì không ghi được nhật ký audit.', action: 'Thử lại'},
  L4_DEADLINE_EXCEEDED: {title: `Quá thời hạn ${DEADLINE_SECONDS} giây`, tone: 'danger', icon: 'history', hint: `Truy vấn không hoàn tất trong ${DEADLINE_SECONDS} giây. Thu hẹp scope hoặc bộ lọc, giảm top_k rồi thử lại.`, action: 'Thu hẹp và thử lại'},
  L4_INTERNAL_ERROR: {title: 'Lỗi nội bộ Layer 4', tone: 'danger', icon: 'alert', hint: 'Layer 4 gặp lỗi không dự kiến. Gửi correlation_id cho người vận hành.', action: 'Thử lại'},
};
export const errorDef = (code: string): ErrorDef => ERRORS[code] ?? {title: 'Truy vấn thất bại', tone: 'danger', icon: 'alert', hint: 'Layer 4 trả lỗi chưa có mô tả; xem mã bên dưới và Audit.', action: 'Thử lại'};

export const RESULT_ICON: Record<string, 'clip' | 'file' | 'merge'> = {FACT: 'clip', CHUNK: 'file', PATH: 'merge'};
export const payloadText = (value: unknown): string => (typeof value === 'string' ? value : value == null ? '—' : typeof value === 'object' ? JSON.stringify(value) : String(value));
export const locatorText = (type: string, locator: Record<string, unknown>): string => {
  const get = (key: string) => payloadText(locator[key]);
  if (type === 'LINE') return `${get('document_id')}:${get('line_start')}–${get('line_end')}`;
  if (type === 'PAGE') return `${get('document_id')} · trang ${get('page')}`;
  if (type === 'SPAN') return `${get('document_id')} · ${get('start')}–${get('end')} (${get('offset_unit')})`;
  if (type === 'RECORD') return get('record_id');
  if (type === 'PATH') return get('path_id');
  return JSON.stringify(locator);
};
export const longText = (payload: Record<string, unknown>) => (typeof payload.text === 'string' ? payload.text : null);

export interface HistoryItem {mode: QueryMode; q: string; status: string}
export const seconds = (ms: number) => (ms / 1000).toFixed(1).replace('.', ',');
