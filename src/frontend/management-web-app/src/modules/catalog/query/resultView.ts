import type {KnowledgeResponse} from './query.model';

/**
 * Turns a GovernedKnowledgeResponseV1 into something a person can read: results grouped by the
 * thing they describe, readable labels and values, short evidence labels (E1, E2…) instead of
 * sha256 ids, and plain-language notes for status, warnings, masking and lineage. Nothing here
 * changes or hides data: every raw field stays reachable in the "Chi tiết kỹ thuật" toggles and the
 * JSON tab.
 */

type Result = KnowledgeResponse['results'][number];

export const FIELD_LABEL: Record<string, string> = {
  full_name: 'Full name', name: 'Name', display_name: 'Display name', phone: 'Phone', email: 'Email', status: 'Status',
  address: 'Address', customer_code: 'Customer ID', customer_id: 'Customer ID', code: 'Key', order_code: 'Order ID',
  order_id: 'Order ID', ticket_code: 'Ticket ID', ticket_id: 'Ticket ID', created_at: 'Created at', updated_at: 'Updated',
  segment: 'Segment', tier: 'Tier', channel: 'Channel', gender: 'Gender', birth_date: 'Date of birth', city: 'City',
  total_amount: 'Total amount', amount: 'Amount', currency: 'Currency', subject: 'Subject', priority: 'Priority',
  category: 'Category', description: 'Description', placed_at: 'Order date', opened_at: 'Opened at', closed_at: 'Closed at',
  district: 'District', province: 'Province', region_label: 'Region', street: 'Street',
  'customer.order_count': 'Order count', 'customer.ticket_count': 'Complaint / ticket count',
  'customer.document_mention_count': 'Document mention count', 'ticket.first_response_minutes': 'First response time (min)',
  'ticket.first_response_sla': 'First response SLA met', 'order.ticket_count': 'Tickets on order',
  membership_tier: 'Membership tier', source_channel: 'Sales channel', marketing_consent: 'Marketing consent', consent_updated_at: 'Consent updated',
  channel_buyer_id: 'Channel buyer ID', fulfillment_status: 'Delivery status', has_return: 'Has return', split_shipment: 'Split shipment',
  policy_version: 'Policy version', payment_method: 'Payment', recipient_full_name: 'Recipient', recipient_phone: 'Recipient phone',
  recipient_address: 'Delivery address', recipient_is_alternate: 'Recipient differs from buyer', order_lines: 'Line items', price_total: 'Total paid',
  price_subtotal: 'Subtotal', price_shipping: 'Shipping fee', price_discount: 'Discount', promotion_discount: 'Promotion', buyer: 'Buyer',
  source_id: 'Source record ID', dataset_id: 'Dataset', dataset_version: 'Dataset version', schema_version: 'Schema version', organization_id: 'Source organization',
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
  if (typeof value === 'boolean') return value ? 'Yes' : 'No';
  if (typeof value === 'number') return new Intl.NumberFormat('en-GB').format(value);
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
const MASK_FIELD_LABEL: Record<string, string> = {statement: 'description', value: 'values'};
export const maskLabel = (fields: readonly string[]) => fields.map(field => MASK_FIELD_LABEL[field] ?? field).join(', ');

export const CLAIM_LABEL: Record<string, string> = {
  STRUCTURED_FIELD: 'Record fields', ACCEPTED_FACT: 'Confirmed facts', DOCUMENT_STATEMENT: 'Document sentence',
  SEMANTIC_RELEVANCE: 'Related passages', GRAPH_RELATION: 'Graph', CATALOG_METADATA: 'Metadata catalog', CONDITIONAL_POLICY: 'Policy conditions',
};
export const LINEAGE_LABEL: Record<string, {text: string; tone: 'success' | 'warning' | 'neutral'}> = {
  COMPLETE: {text: 'Full lineage', tone: 'success'}, PARTIAL: {text: 'Partial lineage', tone: 'warning'},
  MISSING: {text: 'No lineage chain', tone: 'warning'}, NOT_APPLICABLE: {text: 'Not applicable', tone: 'neutral'},
};
export const EVIDENCE_KIND: Record<string, string> = {
  CURATED: 'Curated record', VECTOR: 'Text chunk', GRAPH: 'Graph relation', LINEAGE: 'Origin',
};
export const WARNING_TEXT: Record<string, string> = {
  L4_M07_LINEAGE_INCOMPLETE: 'Some results do not trace back fully to the ingested source. Values still come from quality-checked data; only the lineage trail is incomplete.',
  'L4-M07-LINEAGE-INCOMPLETE': 'Some results do not trace back fully to the ingested source. Values still come from quality-checked data; only the lineage trail is incomplete.',
  SNAPSHOT_PARTIAL: 'A scope\'s manifest is PARTIAL (entries pending review), so the answer may be incomplete.',
  GRAPH_UNAVAILABLE: 'The relation graph could not be queried; relations were skipped.',
  'L4-M03-MORE-RESULTS-AVAILABLE': 'More results are not shown; increase page_size or narrow the query.',
  L4_TEXT_INDEX_UNAVAILABLE_FOR_SCOPE: 'Some selected sources have no text index (record sources such as MongoDB support key lookup only), so text search only runs on document sources.',
  L4_IDENTITY_NOT_FOUND: 'No object with this key exists in the published data of the selected sources.',
  L4_IDENTITY_AMBIGUOUS: 'This key matches multiple objects; specify the kind (customer / order / ticket) or use the full key.',
};
export const warningText = (code: string) => WARNING_TEXT[code] ?? 'Warning returned by knowledge query; see the code for details.';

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
        key, kind: 'chunk', title: documentType ? `Document · ${documentType}` : 'Text chunk', subtitle: text(payload.document_id) ? `document ${short(text(payload.document_id)!)}` : '',
        scopeKey: result.scope_key, rows: [rowFor(CLAIM_LABEL[text(payload.claim_kind) ?? ''] ?? 'Contents', text(payload.statement) ?? text(payload.text) ?? formatValue(payload))],
      });
      return;
    }
    if (result.result_type === 'PATH') {
      const source = isRecord(payload.source) ? payload.source : {}, target = isRecord(payload.target) ? payload.target : {};
      const key = 'paths';
      const group = groups.get(key) ?? {key, kind: 'path' as const, title: 'Graph relations', subtitle: 'Layer 3 · Knowledge Graph', scopeKey: result.scope_key, rows: []};
      const relation = text(payload.relation_type) ?? '';
      group.rows.push(rowFor(RELATION_LABEL[relation] ?? (relation || 'Graph'), `${nodeText(source)} → ${nodeText(target)}`));
      groups.set(key, group);
      return;
    }
    const subject = text(payload.subject_id) ?? text(payload.item_identity);
    if (!subject) {
      groups.set(`other:${result.result_id}`, {key: `other:${result.result_id}`, kind: 'other', title: text(payload.item_kind) ?? 'Other results', subtitle: '', scopeKey: result.scope_key, rows: [rowFor('Contents', formatValue(payload))]});
      return;
    }
    const isEntity = subject.startsWith('ent_');
    const key = `subject:${subject}`;
    const group = groups.get(key) ?? {
      key, kind: isEntity ? 'entity' as const : 'record' as const,
      title: isEntity ? 'Resolved entity' : 'Curated record', subtitle: short(subject), scopeKey: result.scope_key, rows: [],
    };
    const predicate = text(payload.predicate) ?? text(payload.item_kind) ?? 'values';
    group.rows.push(rowFor(fieldLabel(predicate), payload.value !== undefined ? formatValue(payload.value) : formatValue(payload.statement), !isEntity && isTechnicalField(predicate)));
    groups.set(key, group);
  });
  for (const group of groups.values()) {
    if (group.kind !== 'record') continue;
    const named = TITLE_FIELDS.map(field => group.rows.find(row => row.result.payload.predicate === `/${field}` && !row.masked.length)).find(Boolean);
    if (named) group.title = named.value;
  }
  const paths = groups.get('paths');
  if (!paths) return [...groups.values()];
  // A relationship question is answered by its paths: they come first, summarized in words.
  paths.title = pathTitle(paths.rows.map(row => row.result.payload));
  return [paths, ...[...groups.values()].filter(group => group !== paths)];
}

/** Relation types of L3-M03 in plain words (the code stays in the technical detail). */
export const RELATION_LABEL: Record<string, string> = {
  PLACED: 'Placed', RAISED_BY: 'Created by customer', CONCERNS_ORDER: 'Order related', MENTIONS: 'Mentioned in documents',
  COREFERS_WITH: 'Same entity', MENTIONS_POLICY: 'Mentions policy',
};
export const ENTITY_TYPE_LABEL: Record<string, string> = {CUSTOMER: 'Customer', ORDER: 'Order', TICKET_COMPLAINT: 'Ticket', DOCUMENT_MENTION: 'Mentioned in documents'};
const COUNT_NOUN: Record<string, [string, string]> = {ORDER: ['order', 'orders'], TICKET_COMPLAINT: ['ticket', 'tickets'], CUSTOMER: ['customer', 'customers'], DOCUMENT_MENTION: ['document mention', 'document mentions']};

/** "Order QH-ORD-0006657" when Layer 4 resolved the business code, else the short entity id. */
export function nodeText(node: Record<string, unknown>): string {
  const type = text(node.entity_type) ?? '';
  return `${ENTITY_TYPE_LABEL[type] ?? (type || '?')} ${text(node.label) ?? short(text(node.stable_id) ?? '')}`;
}

export interface GraphNode {id: string; type: string; typeLabel: string; name: string}
export interface GraphLink {node: GraphNode; relation: string; relationLabel: string; outgoing: boolean; index: number}
export interface RelationGraph {anchor: GraphNode; links: GraphLink[]}

/** "Liên kết với 2 đơn hàng · 1 ticket": the neighbours of the anchor, counted by type. */
export function pathTitle(payloads: readonly Record<string, unknown>[]): string {
  const ids = new Map<string, number>();
  payloads.forEach(payload => {
    for (const end of ['source', 'target'] as const) {
      const node = isRecord(payload[end]) ? payload[end] : {};
      const id = text(node.stable_id);
      if (id) ids.set(id, (ids.get(id) ?? 0) + 1);
    }
  });
  // The anchor is the node every path touches; the others are what it is linked to.
  const anchor = [...ids.entries()].sort((a, b) => b[1] - a[1])[0]?.[0];
  const counts = new Map<string, Set<string>>();
  payloads.forEach(payload => {
    for (const end of ['source', 'target'] as const) {
      const node = isRecord(payload[end]) ? payload[end] : {};
      const id = text(node.stable_id), type = text(node.entity_type) ?? '';
      if (id && (payloads.length === 1 ? end === 'target' : id !== anchor)) counts.set(type, (counts.get(type) ?? new Set()).add(id));
    }
  });
  const parts = [...counts.entries()].map(([type, set]) => `${set.size} ${COUNT_NOUN[type]?.[set.size === 1 ? 0 : 1] ?? type.toLowerCase()}`);
  return parts.length ? `Linked to ${parts.join(' · ')}` : 'Graph relations';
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
