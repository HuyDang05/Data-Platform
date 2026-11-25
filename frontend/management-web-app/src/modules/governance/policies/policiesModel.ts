import type {z} from 'zod';
import type {accessPoliciesSchema} from '../../../shared/api';

export type AccessPolicies = z.infer<typeof accessPoliciesSchema>;
export type AccessPolicy = AccessPolicies['items'][number];

export type Tone = 'success' | 'danger' | 'neutral' | 'review' | 'warning';
export interface Cell {t: string; tone?: Tone; check?: boolean; bold?: boolean}
export type Section =
  | {kind: 'chips'; title: string; items: string[]}
  | {kind: 'kv'; title: string; rows: {k: string; v: string}[]; note?: string}
  | {kind: 'table'; title: string; head: string[]; rows: Cell[][]; note?: string}
  | {kind: 'timeline'; title: string; from: string; until: string; position: number};

export interface PolicyDoc {
  name: string; version: string; state: string; checksum: string | null; source: string; module: string; sections: Section[]; json: string;
}

export type PolicyKey = 'access' | 'm04' | 'm05' | 'm06' | 'm07' | 'm08' | 'ret';
export const GROUPS: {title: string; items: {key: PolicyKey; name: string; module: string}[]}[] = [
  {title: 'Truy cập dữ liệu (L4-M08)', items: [{key: 'access', name: 'Chính sách truy cập tri thức', module: 'L4-M08'}]},
  {title: 'Xử lý Layer 2', items: [
    {key: 'm04', name: 'M04 · Chuẩn hóa', module: 'L2-M04'}, {key: 'm05', name: 'M05 · Entity Resolution', module: 'L2-M05'}, {key: 'm06', name: 'M06 · Ngữ nghĩa', module: 'L2-M06'},
    {key: 'm07', name: 'M07 · Chunking', module: 'L2-M07'}, {key: 'm08', name: 'M08 · Quality bundle', module: 'L2-M08'},
  ]},
  {title: 'Lưu trữ & retention (Layer 3)', items: [{key: 'ret', name: 'Retention / legal hold', module: 'Layer 3'}]},
];

export const ENFORCEMENT: Record<Exclude<PolicyKey, 'ret'>, {code: string; name: string; how: string}[]> = {
  access: [
    {code: 'L4-M08', name: 'Governed Knowledge Access', how: 'Mỗi truy vấn /api/knowledge/v1 được đánh giá theo policy này trước khi truy xuất; kết quả bị che theo obligations.'},
    {code: 'L3-M04', name: 'Catalog & Lineage', how: 'Cung cấp phạm vi (scope) và phân loại dữ liệu để policy so khớp.'},
  ],
  m04: [{code: 'L2-M04', name: 'Normalization', how: 'Áp dụng normalization/mapping policy cho từng loại đầu vào của asset.'}],
  m05: [{code: 'L2-M05', name: 'Entity Resolution', how: 'Quy tắc liên kết thực thể; chỉ liên kết tất định theo định danh khi auto-link tắt.'}],
  m06: [{code: 'L2-M06', name: 'Semantic Enrichment', how: 'Ràng buộc context, policy và schema khi tạo kết quả ngữ nghĩa; rule pack quyết định phần tất định.'}],
  m07: [{code: 'L2-M07', name: 'Chunking & Embedding', how: 'Cắt văn bản theo tham số token và che thông tin nhạy cảm trước khi tạo chỉ mục.'}],
  m08: [{code: 'L2-M08', name: 'Quality gate', how: 'Chấm rule của bundle và quyết định gate PASS / REVIEW_REQUIRED / FAIL cho manifest.'}],
};

export const STATE_TONE = (state: string): Tone => (state === 'ACTIVE' || state === 'APPROVED' ? 'success' : state === 'REVOKED' || state === 'EXPIRED' || state === 'DISABLED' ? 'danger' : state === 'DRAFT' || state === 'NOT_YET_EFFECTIVE' ? 'review' : 'neutral');

const SENSITIVE = /secret|password|credential|api[_-]?key|authorization|private[_-]?key/i;
/** Policy JSON shown in the browser never carries credential-looking keys. */
export function sanitize(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(sanitize);
  if (value && typeof value === 'object') return Object.fromEntries(Object.entries(value as Record<string, unknown>).filter(([key]) => !SENSITIVE.test(key)).map(([key, item]) => [key, sanitize(item)]));
  return value;
}
export const toJson = (value: unknown) => JSON.stringify(sanitize(value), null, 2);

const isRecord = (value: unknown): value is Record<string, unknown> => !!value && typeof value === 'object' && !Array.isArray(value);
const isScalar = (value: unknown): value is string | number | boolean | null => value == null || ['string', 'number', 'boolean'].includes(typeof value);
export const scalarText = (value: unknown): string => (value == null ? '—' : typeof value === 'boolean' ? String(value) : isScalar(value) ? String(value) : JSON.stringify(value));

/** Generic, lossless view of a policy document: scalars → key/value, string lists → chips, object lists → table. */
export function sectionsOf(title: string, value: unknown, depth = 0): Section[] {
  if (Array.isArray(value)) {
    if (value.length === 0) return [{kind: 'kv', title, rows: [{k: '—', v: 'trống'}]}];
    if (value.every(isScalar)) return [{kind: 'chips', title, items: value.map(scalarText)}];
    const rows = value.filter(isRecord);
    const head = [...new Set(rows.flatMap(row => Object.keys(row).filter(key => isScalar(row[key]))))].slice(0, 7);
    return [{kind: 'table', title, head, rows: rows.map(row => head.map(key => ({t: scalarText(row[key]), bold: key === head[0], ...(typeof row[key] === 'boolean' ? {check: row[key] as boolean} : {})})))}];
  }
  if (!isRecord(value)) return [{kind: 'kv', title, rows: [{k: title, v: scalarText(value)}]}];
  const scalars = Object.entries(value).filter(([, item]) => isScalar(item));
  const nested = Object.entries(value).filter(([, item]) => !isScalar(item));
  const out: Section[] = [];
  if (scalars.length) out.push({kind: 'kv', title, rows: scalars.map(([k, v]) => ({k, v: scalarText(v)}))});
  for (const [key, item] of nested) {
    if (depth >= 2 && isRecord(item)) out.push({kind: 'kv', title: `${title} · ${key}`, rows: Object.entries(item).map(([k, v]) => ({k, v: scalarText(v)}))});
    else out.push(...sectionsOf(depth === 0 ? key : `${title} · ${key}`, item, depth + 1));
  }
  return out;
}

const date = (iso: string) => (iso ? new Date(iso).toLocaleDateString('vi-VN') : '—');
export function timelinePosition(from: string, until: string, now: number): number {
  const a = Date.parse(from), b = Date.parse(until);
  if (!Number.isFinite(a) || !Number.isFinite(b) || b <= a) return 0;
  return Math.max(0, Math.min(1, (now - a) / (b - a)));
}

export function accessDocs(data: AccessPolicies, now: number): {item: AccessPolicy; doc: PolicyDoc}[] {
  const roleRows = Object.entries(data.store_access.role_mappings).map(([role, grants]) => [
    {t: role, bold: true}, ...(['curated', 'vector', 'graph'] as const).map(store => ({t: grants[store].length ? grants[store].join(', ') : 'không', check: grants[store].length > 0})), {t: grants.pii ? 'được phép' : 'không', check: grants.pii},
  ] as Cell[]);
  return data.items.map(item => ({
    item,
    doc: {
      name: item.policy_id, version: `revision ${item.revision}`, state: item.state, checksum: item.checksum, source: item.source_kind, module: 'Truy cập dữ liệu · L4-M08',
      sections: [
        {kind: 'timeline', title: 'Hiệu lực', from: date(item.effective_from), until: date(item.effective_until), position: timelinePosition(item.effective_from, item.effective_until, now)},
        {kind: 'chips', title: 'purposes', items: item.purposes},
        {kind: 'kv', title: 'grants', rows: [{k: 'scopes', v: item.grants.scopes.join(' · ') || '—'}, {k: 'modes', v: item.grants.modes.join(', ') || '—'}, {k: 'classifications', v: item.grants.classifications.join(', ') || '—'}, {k: 'historical_access', v: String(item.grants.historical_access)}]},
        {kind: 'table', title: 'obligations', head: ['id', 'Loại', 'Profile', 'Bắt buộc'], rows: item.obligations.map(ob => [{t: ob.obligation_id, bold: true}, {t: ob.kind, tone: 'review'}, {t: ob.method_ref ?? '—'}, {t: ob.required ? 'bắt buộc' : 'tuỳ chọn', tone: ob.required ? 'danger' : 'neutral'}])},
        {kind: 'table', title: 'Ánh xạ vai trò → quyền store', head: ['Vai trò', 'curated', 'vector', 'graph', 'pii'], rows: roleRows, note: 'Dấu ✓ = vai trò được truy cập store; gạch ngang = không có quyền. “pii” = xem dữ liệu chưa che.'},
      ],
      json: toJson(item),
    },
  }));
}

const idOf = (record: Record<string, unknown>) => String(record.policy_id ?? record.identity ?? record.object_id ?? record.bundle_id ?? record.id ?? '—');
export const checksumOf = (value: unknown): string | null => (isRecord(value) ? (value.checksum ?? value.policy_checksum ?? null) as string | null : null);

export function genericDoc(key: Exclude<PolicyKey, 'access' | 'ret'>, name: string, parts: {title: string; value: unknown}[], head: unknown): PolicyDoc {
  const record = isRecord(head) ? head : {};
  const versionRaw = record.version ?? record.policy_version;
  const state = typeof record.state === 'string' ? record.state : 'ACTIVE';
  return {
    name, version: versionRaw == null ? `${parts.length} nhóm dữ liệu` : `v${String(versionRaw)}`, state, checksum: checksumOf(head), source: 'OWNER', module: `Xử lý Layer 2 · ${ENFORCEMENT[key][0]!.code}`,
    sections: parts.flatMap(part => sectionsOf(part.title, part.value)), json: toJson(Object.fromEntries(parts.map(part => [part.title, part.value]))),
  };
}
export const listItems = (page: unknown): unknown[] => (isRecord(page) && Array.isArray(page.items) ? page.items : []);
export const headOf = (items: unknown[]): unknown => items.find(item => isRecord(item) && (item.state === 'ACTIVE' || item.is_current === true)) ?? items[0] ?? null;
export const nameOf = (head: unknown, fallback: string) => (isRecord(head) ? idOf(head) : fallback);
