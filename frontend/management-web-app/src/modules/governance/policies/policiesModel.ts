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
  {title: 'Data access', items: [{key: 'access', name: 'Knowledge access', module: ''}]},
  {title: 'Data processing', items: [
    {key: 'm04', name: 'Normalization', module: ''}, {key: 'm05', name: 'Entity resolution', module: ''}, {key: 'm06', name: 'Semantic enrichment', module: ''},
    {key: 'm07', name: 'Chunking & indexing', module: ''}, {key: 'm08', name: 'Quality review', module: ''},
  ]},
];

export const ENFORCEMENT: Record<Exclude<PolicyKey, 'ret'>, {code: string; name: string; how: string}[]> = {
  access: [
    {code: 'L4', name: 'Knowledge Query', how: 'Every query is checked against this policy before reading data; sensitive fields are masked as required.'},
    {code: 'L3-M04', name: 'Data Catalog', how: 'Provides data sources and classification levels to match against the policy.'},
  ],
  m04: [{code: 'L2-M04', name: 'Normalization', how: 'Defines how fields are normalized and mapped for each input data kind.'}],
  m05: [{code: 'L2-M05', name: 'Entity resolution', how: 'Defines when two records are considered the same customer, order or ticket.'}],
  m06: [{code: 'L2-M06', name: 'Semantic enrichment', how: 'Defines which topics, claims and relations are extracted, and the rules applied.'}],
  m07: [{code: 'L2-M07', name: 'Chunking & indexing', how: 'Defines chunk length and masking of sensitive data before indexing.'}],
  m08: [{code: 'L2-M08', name: 'Quality review', how: 'Scoring rules and pass / review / fail thresholds applied before publishing.'}],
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
    if (value.length === 0) return [{kind: 'kv', title, rows: [{k: '—', v: 'empty'}]}];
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

const date = (iso: string) => (iso ? new Date(iso).toLocaleDateString('en-GB') : '—');
export function timelinePosition(from: string, until: string, now: number): number {
  const a = Date.parse(from), b = Date.parse(until);
  if (!Number.isFinite(a) || !Number.isFinite(b) || b <= a) return 0;
  return Math.max(0, Math.min(1, (now - a) / (b - a)));
}

export function accessDocs(data: AccessPolicies, now: number): {item: AccessPolicy; doc: PolicyDoc}[] {
  const roleRows = Object.entries(data.store_access.role_mappings).map(([role, grants]) => [
    {t: role, bold: true}, ...(['curated', 'vector', 'graph'] as const).map(store => ({t: grants[store].length ? grants[store].join(', ') : 'no', check: grants[store].length > 0})), {t: grants.pii ? 'allowed' : 'no', check: grants.pii},
  ] as Cell[]);
  return data.items.map(item => ({
    item,
    doc: {
      name: item.policy_id, version: `Version ${item.revision}`, state: item.state, checksum: item.checksum, source: item.source_kind, module: 'Data access',
      sections: [
        {kind: 'timeline', title: 'Effective', from: date(item.effective_from), until: date(item.effective_until), position: timelinePosition(item.effective_from, item.effective_until, now)},
        {kind: 'chips', title: 'Allowed purposes', items: item.purposes},
        {kind: 'kv', title: 'Granted roles', rows: [{k: 'Sources', v: `${item.grants.scopes.length} sources`}, {k: 'Query modes', v: item.grants.modes.join(', ') || '—'}, {k: 'Classification', v: item.grants.classifications.join(', ') || '—'}, {k: 'Historical reads', v: item.grants.historical_access ? 'Yes' : 'No'}]},
        {kind: 'table', title: 'Masking requirements', head: ['Requirement', 'Kind', 'Masking method', 'Required'], rows: item.obligations.map(ob => [{t: ob.obligation_id, bold: true}, {t: ob.kind, tone: 'review'}, {t: ob.method_ref ?? '—'}, {t: ob.required ? 'required' : 'optional', tone: ob.required ? 'danger' : 'neutral'}])},
        {kind: 'table', title: 'Role permissions', head: ['Role', 'Profile', 'Search', 'Graph', 'View unmasked data'], rows: roleRows},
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
    name, version: versionRaw == null ? '' : `Version ${String(versionRaw)}`, state, checksum: checksumOf(head), source: 'OWNER', module: ENFORCEMENT[key][0]!.name,
    sections: parts.flatMap(part => sectionsOf(part.title, part.value)), json: toJson(Object.fromEntries(parts.map(part => [part.title, part.value]))),
  };
}
export const listItems = (page: unknown): unknown[] => (isRecord(page) && Array.isArray(page.items) ? page.items : []);
export const headOf = (items: unknown[]): unknown => items.find(item => isRecord(item) && (item.state === 'ACTIVE' || item.is_current === true)) ?? items[0] ?? null;
export const nameOf = (head: unknown, fallback: string) => (isRecord(head) ? idOf(head) : fallback);
