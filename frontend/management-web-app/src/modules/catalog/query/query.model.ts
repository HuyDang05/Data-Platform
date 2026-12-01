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
  if (!form.purpose) return 'Select a purpose before running the query.';
  if (form.scopes.length === 0) return 'Select at least one scope (max 16).';
  if (isStructured(form.mode) ? !form.identifier.trim() : !form.text.trim()) return isStructured(form.mode) ? 'Enter an identifier for a STRUCTURED query.' : 'Enter a question.';
  if (form.filters.some(row => !row.field.trim() || !row.value.trim())) return 'Each filter needs both field and value (or remove empty rows).';
  if (form.pinned && missingPins.length) return `No knowledge store manifest to pin for: ${missingPins.join(', ')}. Using the CURRENT snapshot.`;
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
  PARTIAL: 'The query was answered but parts are incomplete (see notes below). Every displayed result still carries verifiable evidence.', NO_MATCH: 'No records match the query in the bound snapshot.',
  INSUFFICIENT_EVIDENCE: 'Candidates found, but not enough evidence to answer.', NEEDS_DISAMBIGUATION: 'The query matches multiple objects; narrow the identifier or filters.',
};

export interface ErrorDef {title: string; tone: string; icon: 'lock' | 'alert' | 'gauge' | 'history' | 'refresh' | 'db'; hint: string; action: string}
export const ERRORS: Record<string, ErrorDef> = {
  L4_AUTH_REQUIRED: {title: 'Authentication required', tone: 'warning', icon: 'lock', hint: 'The session has no valid identity. Check X-Principal-ID/X-Roles in Settings or sign in again.', action: 'Retry'},
  L4_ACCESS_DENIED: {title: 'Access denied by policy', tone: 'danger', icon: 'lock', hint: 'The organization policy does not allow this purpose, mode or scope. Change the purpose or ask an administrator to review the policy.', action: 'Change purpose and retry'},
  L4_POLICY_UNAVAILABLE: {title: 'Policy not ready', tone: 'danger', icon: 'lock', hint: 'Cannot read the active access policy. Open Policies to check.', action: 'Retry'},
  L4_INVALID_REQUEST: {title: 'Invalid request', tone: 'danger', icon: 'alert', hint: 'A field exceeds its limit or is malformed (identifier, filters, scopes). Fix it and resubmit.', action: 'Fix and resubmit'},
  L4_BUDGET_EXCEEDED: {title: 'Query budget exceeded', tone: 'warning', icon: 'gauge', hint: 'top_k × page_size exceeds the budget for this purpose. Reduce top_k or page_size, or narrow the scopes.', action: 'Reduce top_k and retry'},
  L4_RATE_LIMITED: {title: 'Too many requests', tone: 'warning', icon: 'history', hint: 'Query rate limit exceeded. Wait for Retry-After and resubmit.', action: 'Retry later'},
  L4_SNAPSHOT_UNAVAILABLE: {title: 'Snapshot not ready', tone: 'warning', icon: 'refresh', hint: 'The pinned or current manifest has no receipt from the knowledge store yet. Check Knowledge Store Sync or use the CURRENT snapshot.', action: 'Retry'},
  L4_SNAPSHOT_REVOKED: {title: 'Snapshot revoked', tone: 'danger', icon: 'refresh', hint: 'The pinned manifest is no longer valid. Use the CURRENT snapshot or pin again.', action: 'Use CURRENT'},
  L4_PIN_STALE: {title: 'Pinned manifest is stale', tone: 'warning', icon: 'refresh', hint: 'A newer manifest exists for this scope. Re-pin from the catalog.', action: 'Retry'},
  L4_CURSOR_INVALID: {title: 'Invalid page cursor', tone: 'warning', icon: 'alert', hint: 'next_cursor expired or does not match the query. Rerun from the first page.', action: 'Rerun'},
  L4_FILTER_UNSUPPORTED: {title: 'Unsupported filter', tone: 'warning', icon: 'alert', hint: 'A field or operator is not supported in this mode. Remove that filter.', action: 'Fix and resubmit'},
  L4_STORE_UNAVAILABLE: {title: 'Store temporarily unavailable', tone: 'danger', icon: 'db', hint: 'A store required for this query (vector or graph) is DOWN or not configured. Try another mode or check System Health.', action: 'Retry'},
  L4_EVIDENCE_GAP: {title: 'Insufficient evidence', tone: 'warning', icon: 'alert', hint: 'Results could not be bound to evidence and were blocked. Report to the data team with the correlation_id.', action: 'Retry'},
  L4_AUDIT_UNAVAILABLE: {title: 'Audit write failed', tone: 'danger', icon: 'alert', hint: 'The query was blocked because the audit log could not be written.', action: 'Retry'},
  L4_DEADLINE_EXCEEDED: {title: `Timed out after ${DEADLINE_SECONDS} seconds`, tone: 'danger', icon: 'history', hint: `The query did not complete within ${DEADLINE_SECONDS} seconds. Narrow the scopes or filters, reduce top_k and retry.`, action: 'Narrow and retry'},
  L4_INTERNAL_ERROR: {title: 'Knowledge query internal error', tone: 'danger', icon: 'alert', hint: 'Knowledge query hit an unexpected error. Send the correlation_id to an operator.', action: 'Retry'},
};
export const errorDef = (code: string): ErrorDef => ERRORS[code] ?? {title: 'Query failed', tone: 'danger', icon: 'alert', hint: 'Knowledge query returned an undescribed error; see the code below and the audit log.', action: 'Retry'};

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
export const seconds = (ms: number) => (ms / 1000).toFixed(1);
