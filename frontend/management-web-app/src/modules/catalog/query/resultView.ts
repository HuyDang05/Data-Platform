import type {KnowledgeResponse} from './queryModel';

/**
 * Turns a GovernedKnowledgeResponseV1 into something a person can read: results grouped by the
 * thing they describe, readable labels and values, short evidence labels (E1, E2…) instead of
 * sha256 ids, and plain-language notes for status, warnings, masking and lineage. Nothing here
 * changes or hides data: every raw field stays reachable in the "Chi tiết kỹ thuật" toggles and the
 * JSON tab.
 */

type Result = KnowledgeResponse['results'][number];

export const FIELD_LABEL: Record<string, string> = {
  full_name: 'Họ tên', name: 'Tên', display_name: 'Tên hiển thị', phone: 'Điện thoại', email: 'Email', status: 'Trạng thái',
  address: 'Địa chỉ', customer_code: 'Mã khách hàng', customer_id: 'Mã khách hàng', code: 'Mã', order_code: 'Mã đơn hàng',
  order_id: 'Mã đơn hàng', ticket_code: 'Mã ticket', ticket_id: 'Mã ticket', created_at: 'Ngày tạo', updated_at: 'Cập nhật',
  segment: 'Phân khúc', tier: 'Hạng', channel: 'Kênh', gender: 'Giới tính', birth_date: 'Ngày sinh', city: 'Thành phố',
  total_amount: 'Tổng tiền', amount: 'Số tiền', currency: 'Tiền tệ', subject: 'Chủ đề', priority: 'Mức ưu tiên',
  category: 'Phân loại', description: 'Mô tả', placed_at: 'Ngày đặt', opened_at: 'Ngày mở', closed_at: 'Ngày đóng',
  district: 'Quận/huyện', province: 'Tỉnh/thành', region_label: 'Vùng', street: 'Đường',
  'customer.order_count': 'Số đơn hàng', 'customer.ticket_count': 'Số khiếu nại / ticket',
  'customer.document_mention_count': 'Số lần được nhắc trong tài liệu', 'ticket.first_response_minutes': 'Thời gian phản hồi đầu (phút)',
  'ticket.first_response_sla': 'Đạt SLA phản hồi đầu', 'order.ticket_count': 'Số ticket của đơn',
};

/** "/address/district" or "customer.order_count" → readable label. */
export function fieldLabel(predicate: string): string {
  const key = predicate.replace(/^\/+/, '');
  if (FIELD_LABEL[key]) return FIELD_LABEL[key];
  const last = key.split('/').pop() ?? key;
  if (FIELD_LABEL[last]) return FIELD_LABEL[last];
  const words = key.replace(/[/_.]+/g, ' ').trim();
  return words ? words[0]!.toUpperCase() + words.slice(1) : predicate;
}

const isRecord = (value: unknown): value is Record<string, unknown> => !!value && typeof value === 'object' && !Array.isArray(value);

/** Typed value of the composer (`{kind, value, currency, unit, items, entries}`) or a plain scalar → text. */
export function formatValue(value: unknown): string {
  if (value == null) return '—';
  if (typeof value === 'boolean') return value ? 'Có' : 'Không';
  if (typeof value === 'number') return new Intl.NumberFormat('vi-VN').format(value);
  if (typeof value === 'string') return value;
  if (Array.isArray(value)) return value.map(formatValue).join(', ');
  if (!isRecord(value)) return String(value);
  if ('kind' in value || 'entries' in value || 'items' in value) {
    if (isRecord(value.entries) && Object.keys(value.entries).length) {
      return Object.entries(value.entries).map(([key, item]) => `${fieldLabel(key)}: ${formatValue(item)}`).join(' · ');
    }
    if (Array.isArray(value.items) && value.items.length) return value.items.map(formatValue).join(', ');
    const base = value.value == null ? '—' : formatValue(value.value);
    const unit = typeof value.currency === 'string' ? ` ${value.currency}` : typeof value.unit === 'string' ? ` ${value.unit}` : '';
    return base + (base === '—' ? '' : unit);
  }
  return Object.entries(value).map(([key, item]) => `${fieldLabel(key)}: ${formatValue(item)}`).join(' · ');
}

/** `/results/{i}/payload/{field}` pointers → result index → masked fields. */
export function maskedByResult(maskedFields: readonly string[]): Map<number, string[]> {
  const out = new Map<number, string[]>();
  for (const pointer of maskedFields) {
    const match = /^\/results\/(\d+)\/payload\/([^/]+)/.exec(pointer);
    if (!match) continue;
    const index = Number(match[1]);
    out.set(index, [...new Set([...(out.get(index) ?? []), match[2]!])]);
  }
  return out;
}
const MASK_FIELD_LABEL: Record<string, string> = {statement: 'mô tả', value: 'giá trị'};
export const maskLabel = (fields: readonly string[]) => fields.map(field => MASK_FIELD_LABEL[field] ?? field).join(', ');

export const CLAIM_LABEL: Record<string, string> = {
  STRUCTURED_FIELD: 'Trường của bản ghi', ACCEPTED_FACT: 'Sự thật đã xác nhận (M06)', DOCUMENT_STATEMENT: 'Câu trong tài liệu',
  SEMANTIC_RELEVANCE: 'Đoạn văn liên quan', GRAPH_RELATION: 'Quan hệ', CATALOG_METADATA: 'Metadata catalog', CONDITIONAL_POLICY: 'Điều kiện policy',
};
export const LINEAGE_LABEL: Record<string, {text: string; tone: 'success' | 'warning' | 'neutral'}> = {
  COMPLETE: {text: 'Nguồn gốc đầy đủ', tone: 'success'}, PARTIAL: {text: 'Nguồn gốc một phần', tone: 'warning'},
  MISSING: {text: 'Chưa có chuỗi nguồn gốc', tone: 'warning'}, NOT_APPLICABLE: {text: 'Không áp dụng', tone: 'neutral'},
};
export const EVIDENCE_KIND: Record<string, string> = {
  CURATED: 'Bản ghi đã chuẩn hóa · L3-M01', VECTOR: 'Đoạn văn bản · L3-M02', GRAPH: 'Quan hệ đồ thị · L3-M03', LINEAGE: 'Nguồn gốc · L3-M04',
};
export const WARNING_TEXT: Record<string, string> = {
  L4_M07_LINEAGE_INCOMPLETE: 'Một số kết quả chưa truy được chuỗi nguồn gốc đầy đủ về Layer 1. Giá trị vẫn lấy từ dữ liệu đã kiểm định; chỉ phần lineage bị thiếu.',
  'L4-M07-LINEAGE-INCOMPLETE': 'Một số kết quả chưa truy được chuỗi nguồn gốc đầy đủ về Layer 1. Giá trị vẫn lấy từ dữ liệu đã kiểm định; chỉ phần lineage bị thiếu.',
  SNAPSHOT_PARTIAL: 'Manifest của một phạm vi đang ở trạng thái PARTIAL (còn mục chờ duyệt), nên câu trả lời có thể chưa đủ.',
  GRAPH_UNAVAILABLE: 'Không truy vấn được đồ thị quan hệ; phần quan hệ bị bỏ qua.',
  'L4-M03-MORE-RESULTS-AVAILABLE': 'Còn kết quả chưa hiển thị; tăng page_size hoặc thu hẹp truy vấn.',
};
export const warningText = (code: string) => WARNING_TEXT[code] ?? 'Cảnh báo do Layer 4 trả về; xem mã để biết chi tiết.';

/** Pipeline bookkeeping fields of a source record: kept, but folded away from the business view. */
const TECHNICAL_FIELDS = new Set([
  'source_id', 'source_system', 'source_channel', 'source_record_reference', 'source_asset_id', 'schema_version', 'dataset_id', 'dataset_version',
  'record_id', '_id', 'id', 'checksum', 'batch_id', 'ingested_at', 'ingestion_id', 'run_id', 'lineage_id', 'version', 'tenant_id', 'organization_id',
]);
export const isTechnicalField = (predicate: string) => TECHNICAL_FIELDS.has(predicate.replace(/^\/+/, '').split('/')[0] ?? '');

export interface FactRow {index: number; label: string; value: string; masked: string[]; technical: boolean; result: Result}
export interface ResultGroup {
  key: string;
  kind: 'record' | 'entity' | 'chunk' | 'path' | 'other';
  title: string;
  subtitle: string;
  scopeKey: string | undefined;
  rows: FactRow[];
}

const TITLE_FIELDS = ['full_name', 'name', 'display_name', 'customer_code', 'code', 'order_code', 'ticket_code'];
const text = (value: unknown) => (typeof value === 'string' ? value : undefined);
const short = (id: string) => (id.length > 16 ? `${id.slice(0, 10)}…${id.slice(-4)}` : id);

/** One group per described subject (record, entity, document chunk, relation), in order of first appearance. */
export function groupResults(response: KnowledgeResponse): ResultGroup[] {
  const masked = maskedByResult(response.masked_fields);
  const groups = new Map<string, ResultGroup>();
  response.results.forEach((result, index) => {
    const payload = result.payload;
    const rowFor = (label: string, value: string, technical = false): FactRow => ({index, label, value, masked: masked.get(index) ?? [], technical, result});
    if (result.result_type === 'CHUNK') {
      const key = `chunk:${result.result_id}`;
      const documentType = text(payload.document_type);
      groups.set(key, {
        key, kind: 'chunk', title: documentType ? `Tài liệu · ${documentType}` : 'Đoạn văn bản', subtitle: text(payload.document_id) ? `document ${short(text(payload.document_id)!)}` : '',
        scopeKey: result.scope_key, rows: [rowFor(CLAIM_LABEL[text(payload.claim_kind) ?? ''] ?? 'Nội dung', text(payload.statement) ?? text(payload.text) ?? formatValue(payload))],
      });
      return;
    }
    if (result.result_type === 'PATH') {
      const source = isRecord(payload.source) ? payload.source : {}, target = isRecord(payload.target) ? payload.target : {};
      const key = 'paths';
      const group = groups.get(key) ?? {key, kind: 'path' as const, title: 'Quan hệ trong đồ thị', subtitle: 'Layer 3 · Knowledge Graph', scopeKey: result.scope_key, rows: []};
      group.rows.push(rowFor(text(payload.relation_type) ?? 'Quan hệ', `${text(source.entity_type) ?? '?'} ${short(text(source.stable_id) ?? '')} → ${text(target.entity_type) ?? '?'} ${short(text(target.stable_id) ?? '')}`));
      groups.set(key, group);
      return;
    }
    const subject = text(payload.subject_id) ?? text(payload.item_identity);
    if (!subject) {
      groups.set(`other:${result.result_id}`, {key: `other:${result.result_id}`, kind: 'other', title: text(payload.item_kind) ?? 'Kết quả khác', subtitle: '', scopeKey: result.scope_key, rows: [rowFor('Nội dung', formatValue(payload))]});
      return;
    }
    const isEntity = subject.startsWith('ent_');
    const key = `subject:${subject}`;
    const group = groups.get(key) ?? {
      key, kind: isEntity ? 'entity' as const : 'record' as const,
      title: isEntity ? 'Thực thể đã hợp nhất' : 'Bản ghi đã chuẩn hóa', subtitle: short(subject), scopeKey: result.scope_key, rows: [],
    };
    const predicate = text(payload.predicate) ?? text(payload.item_kind) ?? 'giá trị';
    group.rows.push(rowFor(fieldLabel(predicate), payload.value !== undefined ? formatValue(payload.value) : formatValue(payload.statement), !isEntity && isTechnicalField(predicate)));
    groups.set(key, group);
  });
  for (const group of groups.values()) {
    if (group.kind !== 'record') continue;
    const named = TITLE_FIELDS.map(field => group.rows.find(row => row.result.payload.predicate === `/${field}` && !row.masked.length)).find(Boolean);
    if (named) group.title = named.value;
  }
  return [...groups.values()];
}

export function summary(response: KnowledgeResponse) {
  const groups = groupResults(response);
  const count = (kind: ResultGroup['kind']) => groups.filter(group => group.kind === kind).reduce((total, group) => total + group.rows.length, 0);
  const lineageGaps = response.results.filter(result => ['PARTIAL', 'MISSING'].includes(text(result.payload.lineage_completeness) ?? '')).length;
  return {
    groups, fields: count('record'), facts: count('entity'), chunks: count('chunk'), paths: count('path'), other: count('other'),
    lineageGaps, maskedResults: maskedByResult(response.masked_fields),
  };
}

/** Scopes searched vs scopes that actually produced at least one result. */
export function sourceCoverage(response: KnowledgeResponse) {
  const searched = response.snapshot_bindings.map(binding => binding.scope_key);
  const answered = [...new Set(response.results.map(result => result.scope_key).filter((key): key is string => !!key))];
  return {searched, answered};
}

const PROFILE_TITLE: Record<string, string> = {CUSTOMER: 'Tóm tắt khách hàng', ORDER: 'Tóm tắt đơn hàng', TICKET: 'Tóm tắt ticket'};
/** Business fields shown on the profile card, in display order (first match wins across sources). */
const PROFILE_FIELDS = [
  'customer_code', 'customer_id', 'order_code', 'order_id', 'ticket_code', 'ticket_id', 'code', 'status', 'phone', 'email', 'address', 'segment', 'tier', 'subject', 'priority', 'category',
  'total_amount', 'amount', 'placed_at', 'opened_at', 'closed_at', 'created_at',
  'customer.order_count', 'customer.ticket_count', 'customer.document_mention_count', 'order.ticket_count', 'ticket.first_response_minutes', 'ticket.first_response_sla',
];
const NAME_FIELDS = ['full_name', 'name', 'display_name'];
export interface ProfileItem {key: string; label: string; value: string; masked: boolean; index: number; derived: boolean}
export interface Profile {heading: string; name: string | null; items: ProfileItem[]}

/**
 * A one-glance card for an entity question: the business fields of the curated records plus the
 * facts derived about the entity (e.g. order count), each still pointing to its result number.
 * Returns null when the answer has no record/entity rows to summarise.
 */
export function profile(groups: readonly ResultGroup[], kind: string | undefined): Profile | null {
  const rows = groups.filter(group => group.kind === 'record' || group.kind === 'entity').flatMap(group => group.rows.map(row => ({row, derived: group.kind === 'entity'})));
  if (!rows.length) return null;
  const keyOf = (row: FactRow) => String(row.result.payload.predicate ?? '').replace(/^\/+/, '');
  const pick = (key: string) => rows.find(({row}) => keyOf(row) === key && !row.masked.length) ?? rows.find(({row}) => keyOf(row) === key);
  const nameRow = NAME_FIELDS.map(pick).find(item => item && !item.row.masked.length);
  const items = PROFILE_FIELDS.map(key => {
    const hit = pick(key);
    return hit ? {key, label: hit.row.label, value: hit.row.value, masked: hit.row.masked.length > 0, index: hit.row.index, derived: hit.derived} : null;
  }).filter((item, position, all): item is ProfileItem => item !== null && all.findIndex(other => other?.label === item.label) === position);
  if (!nameRow && items.length < 2) return null;
  return {heading: PROFILE_TITLE[kind ?? ''] ?? 'Tóm tắt đối tượng', name: nameRow?.row.value ?? null, items};
}

/** E1, E2… for evidence and C1, C2… for citations, in response order. */
export function shortLabels(response: KnowledgeResponse) {
  const evidence = new Map(response.evidence.map((item, index) => [item.evidence_id, `E${index + 1}`]));
  const citations = new Map(response.citations.map((item, index) => [item.citation_id, `C${index + 1}`]));
  const usedBy = new Map<string, number[]>();
  response.results.forEach((result, index) => {
    for (const id of [...result.evidence_ids, ...result.citation_ids]) usedBy.set(id, [...(usedBy.get(id) ?? []), index + 1]);
  });
  return {evidence, citations, usedBy};
}
