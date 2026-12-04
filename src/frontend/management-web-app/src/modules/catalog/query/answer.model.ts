import type {KnowledgeResponse} from './query.model';
import {ENTITY_TYPE_LABEL, fieldLabel, formatValue, isTechnicalField, RELATION_LABEL} from './resultView';

/**
 * The answer a person reads, built from a GovernedKnowledgeResponseV1 (2026-11-30).
 *
 * Every query mode gets its own shape: an entity dossier (STRUCTURED / AUTO), a relation map
 * (GRAPH), ranked document passages (LEXICAL / DENSE / HYBRID) and a provenance trail (LINEAGE).
 * Nothing is invented: every value points back to its result number (#n), and fields the policy
 * masked stay masked. Raw results, evidence and JSON remain in the audit panel.
 */

type Result = KnowledgeResponse['results'][number];
export type Presentation = 'dossier' | 'graph' | 'documents' | 'lineage' | 'empty';
export type Kind = 'CUSTOMER' | 'ORDER' | 'TICKET';

const isRecord = (value: unknown): value is Record<string, unknown> => !!value && typeof value === 'object' && !Array.isArray(value);
const str = (value: unknown) => (typeof value === 'string' && value.trim() ? value.trim() : undefined);
const TEXT_MODES = new Set(['LEXICAL', 'DENSE', 'HYBRID']);

export function presentationOf(mode: string, response: KnowledgeResponse): Presentation {
  if (!response.results.length) return 'empty';
  const has = (type: string) => response.results.some(result => result.result_type === type);
  if (mode === 'LINEAGE') return 'lineage';
  if (mode === 'GRAPH') return 'graph';
  if (TEXT_MODES.has(mode) || !has('FACT')) return has('CHUNK') ? 'documents' : has('PATH') ? 'graph' : 'dossier';
  return 'dossier';
}

/** The composer's typed value (`{kind, value, entries, items}`) as plain JS. */
export function plain(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(plain);
  if (!isRecord(value) || !('kind' in value)) return value;
  if (isRecord(value.entries)) return Object.fromEntries(Object.entries(value.entries).map(([key, item]) => [key, plain(item)]));
  if (Array.isArray(value.items)) return value.items.map(plain);
  return value.value ?? null;
}

const number = (value: unknown): number | undefined => {
  const n = typeof value === 'number' ? value : typeof value === 'string' && /^-?\d+(\.\d+)?$/.test(value.trim()) ? Number(value) : NaN;
  return Number.isFinite(n) ? n : undefined;
};
export const money = (value: unknown, currency = 'VND') => {
  const n = number(value);
  if (n === undefined) return value == null ? '—' : String(value);
  return currency === 'VND' ? `${new Intl.NumberFormat('en-GB').format(n)} ₫` : `${new Intl.NumberFormat('en-GB').format(n)} ${currency}`;
};
export function when(value: unknown): string | undefined {
  const text = str(value);
  if (!text || !/^\d{4}-\d{2}-\d{2}T/.test(text)) return undefined;
  const date = new Date(text);
  return Number.isNaN(date.getTime()) ? undefined : date.toLocaleString('en-GB', {day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit'});
}

// ---------------------------------------------------------------- vocabulary
export const STATUS_LABEL: Record<string, {text: string; tone: 'success' | 'warning' | 'danger' | 'neutral' | 'running'}> = {
  ACTIVE: {text: 'Active', tone: 'success'}, INACTIVE: {text: 'Inactive', tone: 'neutral'}, BLOCKED: {text: 'Locked', tone: 'danger'},
  DELIVERED_CLOSED: {text: 'Delivered · closed', tone: 'success'}, DELIVERED: {text: 'Delivered', tone: 'success'}, COMPLETED: {text: 'Completed', tone: 'success'},
  SHIPPED: {text: 'Out for delivery', tone: 'running'}, IN_TRANSIT: {text: 'In transit', tone: 'running'}, PROCESSING: {text: 'Processing', tone: 'running'},
  PENDING: {text: 'Pending', tone: 'warning'}, CANCELLED: {text: 'Cancelled', tone: 'neutral'}, RETURNED: {text: 'Returned', tone: 'warning'},
  REFUNDED: {text: 'Refunded', tone: 'warning'}, OPEN: {text: 'Open', tone: 'warning'}, IN_PROGRESS: {text: 'Processing', tone: 'running'},
  RESOLVED: {text: 'Resolved', tone: 'success'}, CLOSED: {text: 'Closed', tone: 'neutral'}, ESCALATED: {text: 'Escalated', tone: 'danger'},
};
export const statusOf = (raw: string) => STATUS_LABEL[raw] ?? {text: raw, tone: 'neutral' as const};
const TIER_LABEL: Record<string, string> = {PLATINUM: 'Platinum tier', GOLD: 'Gold tier', SILVER: 'Silver tier', BRONZE: 'Bronze tier', STANDARD: 'Standard tier'};
const PAYMENT_LABEL: Record<string, string> = {COD: 'Cash on delivery (COD)', BANK_TRANSFER: 'Bank transfer', CARD: 'Card', E_WALLET: 'E-wallet', WALLET: 'E-wallet'};
export const DOC_TYPE_LABEL: Record<string, string> = {CASE_NOTE: 'Case note', POLICY_REVIEW_NOTE: 'Policy review note'};
export const KIND_OF_TYPE: Record<string, Kind> = {CUSTOMER: 'CUSTOMER', ORDER: 'ORDER', TICKET_COMPLAINT: 'TICKET', TICKET: 'TICKET'};
const TYPE_OF_KIND: Record<Kind, string> = {CUSTOMER: 'CUSTOMER', ORDER: 'ORDER', TICKET: 'TICKET_COMPLAINT'};
const CODE_KEY: Record<Kind, string[]> = {CUSTOMER: ['customer_code', 'customer_id'], ORDER: ['order_id', 'order_code'], TICKET: ['ticket_id', 'ticket_code']};

// ---------------------------------------------------------------- business codes
export interface BusinessCode {code: string; kind: Kind | null; label: string}
const CODE_PATTERN = /\bQH-(CUST|ORD|TKT|SKU|SUP|SHP|PAY|LST|WH|DOC)-[A-Z0-9-]*\d\b/g;
const CODE_KIND: Record<string, Kind> = {CUST: 'CUSTOMER', ORD: 'ORDER', TKT: 'TICKET'};
const CODE_LABEL: Record<string, string> = {CUST: 'Customer', ORD: 'Order', TKT: 'Ticket', SKU: 'Product', SUP: 'Supplier', SHP: 'Shipment', PAY: 'Payment', LST: 'Listing', WH: 'Kho', DOC: 'Document'};

/** QH-… business codes mentioned in a text, customers/orders/tickets first (they can be opened). */
export function extractCodes(text: string): BusinessCode[] {
  const seen = new Map<string, BusinessCode>();
  for (const match of text.matchAll(CODE_PATTERN)) {
    if (!seen.has(match[0])) seen.set(match[0], {code: match[0], kind: CODE_KIND[match[1]!] ?? null, label: CODE_LABEL[match[1]!] ?? 'Key'});
  }
  const order = ['CUSTOMER', 'ORDER', 'TICKET'];
  return [...seen.values()].sort((a, b) => (a.kind ? order.indexOf(a.kind) : 9) - (b.kind ? order.indexOf(b.kind) : 9));
}

// ---------------------------------------------------------------- masking
/** `/results/{i}/payload/…` pointers → result index → the masked payload paths (after `/payload`). */
export function maskedPaths(maskedFields: readonly string[]): Map<number, string[]> {
  const out = new Map<number, string[]>();
  for (const pointer of maskedFields) {
    const match = /^\/results\/(\d+)\/payload(\/.*)$/.exec(pointer);
    if (match) out.set(Number(match[1]), [...(out.get(Number(match[1])) ?? []), match[2]!]);
  }
  return out;
}

// ---------------------------------------------------------------- dossier
export interface Field {key: string; label: string; text: string; raw: unknown; masked: boolean; maskedKeys: string[]; index: number}
export interface DossierRow {key: string; label: string; text: string; masked: boolean; index: number; differs?: {text: string; index: number}[]}
export interface DossierSection {key: string; title: string; icon: 'user' | 'shield' | 'history' | 'pkg' | 'info' | 'db'; rows: DossierRow[]}
export interface Stat {key: string; label: string; value: string; hint: string; index: number | null; tone?: 'muted'}
export interface SourceRecord {index: number; subject: string; reference: string; channel?: string; created?: string; updated?: string; fieldCount: number; scopeKey?: string}
export interface Party {title: string; name?: string; nameMasked?: boolean; code?: BusinessCode; lines: {label: string; text: string; masked: boolean}[]; index: number}
export interface OrderLine {sku: string; quantity: string; unitPrice: string; total: string; id: string}
export interface Payment {rows: {label: string; text: string; strong?: boolean; negative?: boolean}[]; method?: string; index: number}
export interface Derived {key: string; label: string; text: string; index: number; explanation: string}
export interface Dossier {
  kind: Kind | null; typeLabel: string; title: string; code: string | null; status: {raw: string; text: string; tone: string} | null;
  badges: string[]; location: string | null; sentence: string; stats: Stat[]; sections: DossierSection[]; records: SourceRecord[];
  derived: Derived[]; parties: Party[]; lines: OrderLine[]; payment: Payment | null; related: BusinessCode[]; technical: DossierRow[];
  entity: {id: string; version: number | null; index: number} | null; resultCount: number;
}

const SKIP = new Set(['dataset_id', 'dataset_version', 'schema_version', 'organization_id']);
/** Keys that belong to one source record, not to the merged entity (shown in the records table). */
const RECORD_KEYS = new Set(['source_id', 'channel_buyer_id', 'created_at', 'updated_at', 'consent_updated_at']);
const DERIVED_EXPLAIN: Record<string, string> = {
  'customer.order_count': 'Semantic enrichment counts orders that entity resolution linked to this customer',
  'customer.ticket_count': 'Semantic enrichment counts complaint tickets that entity resolution linked to this customer',
  'customer.document_mention_count': 'Semantic enrichment counts how often Drive documents mention this customer (cross-source link)',
  'order.ticket_count': 'Semantic enrichment counts tickets that mention this order',
};
const SECTION_KEYS: Record<Kind, {key: string; title: string; icon: DossierSection['icon']; keys: string[]}[]> = {
  CUSTOMER: [
    {key: 'contact', title: 'Contact & address', icon: 'user', keys: ['phone', 'email', 'address']},
    {key: 'account', title: 'Account', icon: 'shield', keys: ['membership_tier', 'status', 'source_channel', 'marketing_consent', 'created_at', 'updated_at', 'consent_updated_at']},
  ],
  ORDER: [
    {key: 'state', title: 'Order status', icon: 'history', keys: ['status', 'fulfillment_status', 'has_return', 'split_shipment', 'source_channel', 'policy_version', 'created_at', 'updated_at']},
  ],
  TICKET: [
    {key: 'ticket', title: 'Ticket content', icon: 'info', keys: ['subject', 'category', 'priority', 'status', 'channel', 'description', 'opened_at', 'closed_at', 'created_at', 'updated_at']},
  ],
};
const ORDER_CONSUMED = new Set(['buyer', 'recipient_full_name', 'recipient_phone', 'recipient_address', 'recipient_is_alternate', 'order_lines', 'price_subtotal', 'price_shipping', 'price_discount', 'promotion_discount', 'price_total', 'total_amount', 'payment_method', 'currency']);

const keyOf = (result: Result) => String(result.payload.predicate ?? '').replace(/^\/+/, '');
const show = (value: unknown, key = ''): string => {
  if (typeof value === 'boolean') return value ? 'Yes' : 'No';
  if (key.endsWith('_at')) return when(value) ?? formatValue(value);
  if (key === 'membership_tier' && typeof value === 'string') return TIER_LABEL[value] ?? value;
  if (key === 'payment_method' && typeof value === 'string') return PAYMENT_LABEL[value] ?? value;
  if ((key === 'status' || key === 'fulfillment_status') && typeof value === 'string') return statusOf(value).text;
  if (isRecord(value)) {
    const parts = ['street', 'ward', 'district', 'province', 'city'].map(part => str(value[part])).filter(Boolean);
    if (parts.length) return parts.join(', ') + (str(value.region_label) ? ` (${str(value.region_label)})` : '');
    return Object.entries(value).map(([k, v]) => `${fieldLabel(k)}: ${show(v, k)}`).join(' · ');
  }
  if (Array.isArray(value)) return value.map(item => show(item)).join(', ');
  return value == null || value === '' ? '—' : String(value);
};

function fieldsOf(response: KnowledgeResponse): {fields: Field[]; derived: Field[]; entity: Dossier['entity']; entityType: string | null} {
  const masks = maskedPaths(response.masked_fields);
  const fields: Field[] = [], derived: Field[] = [];
  let entity: Dossier['entity'] = null, entityType: string | null = null;
  response.results.forEach((result, index) => {
    if (result.result_type !== 'FACT') return;
    const payload = result.payload;
    const record = isRecord(payload.record) ? payload.record : null;
    if (record && str(record.entity_id)) {
      entity = {id: str(record.entity_id)!, version: number(record.entity_version) ?? null, index};
      entityType = str(record.entity_type) ?? entityType;
      return;
    }
    const key = keyOf(result);
    if (!key) return;
    const paths = masks.get(index) ?? [];
    const maskedKeys = paths.map(path => /^\/value\/entries\/([^/]+)/.exec(path)?.[1]).filter((item): item is string => !!item);
    const raw = plain(payload.value);
    const field: Field = {key, label: fieldLabel(key), text: show(raw, key), raw, masked: paths.some(path => path === '/value/value' || path === '/value'), maskedKeys, index};
    if (payload.claim_kind === 'ACCEPTED_FACT' || /^[a-z_]+\.[a-z_]+$/.test(key)) derived.push(field);
    else fields.push(field);
  });
  return {fields, derived, entity, entityType};
}

const subjectOf = (response: KnowledgeResponse, index: number) => String(response.results[index]?.payload.subject_id ?? '');

/** Everything Layer 4 returned about one entity, arranged as a dossier. */
export function buildDossier(response: KnowledgeResponse, askedKind?: string): Dossier {
  const {fields, derived, entity, entityType} = fieldsOf(response);
  const has = (key: string) => fields.some(field => field.key === key);
  const kind: Kind | null = (entityType && KIND_OF_TYPE[entityType]) || (askedKind && askedKind in CODE_KEY ? askedKind as Kind : null)
    || (has('order_id') ? 'ORDER' : has('ticket_id') ? 'TICKET' : has('customer_code') ? 'CUSTOMER' : null);
  // Source records (one per curated record the entity was merged from), in first-seen order.
  const bySubject = new Map<string, Field[]>();
  for (const field of fields) {
    const subject = subjectOf(response, field.index);
    bySubject.set(subject, [...(bySubject.get(subject) ?? []), field]);
  }
  const valueOf = (subjectFields: Field[], key: string) => subjectFields.find(field => field.key === key);
  const records: SourceRecord[] = [...bySubject.entries()].map(([subject, list]) => ({
    index: list[0]!.index, subject, reference: str(valueOf(list, 'source_id')?.raw) ?? str(valueOf(list, 'channel_buyer_id')?.raw) ?? subject.slice(0, 12),
    channel: str(valueOf(list, 'source_channel')?.raw), created: valueOf(list, 'created_at')?.text, updated: valueOf(list, 'updated_at')?.text, fieldCount: list.length,
    scopeKey: response.results[list[0]!.index]?.scope_key,
  }));
  // Merge the records: one row per key, flagging keys whose value differs between records.
  const merged = new Map<string, DossierRow>();
  for (const field of fields) {
    const row = merged.get(field.key);
    if (!row) { merged.set(field.key, {key: field.key, label: field.label, text: field.text, masked: field.masked, index: field.index}); continue; }
    if (row.text !== field.text) row.differs = [...(row.differs ?? [{text: row.text, index: row.index}]), {text: field.text, index: field.index}];
  }
  const pick = (key: string) => merged.get(key);
  const codeRow = kind ? CODE_KEY[kind].map(pick).find(Boolean) : undefined;
  const code = codeRow?.text ?? null;
  const nameRow = pick('full_name') ?? pick('name') ?? pick('display_name') ?? pick('subject');
  const statusRow = pick('status') ?? pick('fulfillment_status');
  const statusRaw = statusRow ? String(fields.find(field => field.index === statusRow.index)?.raw ?? statusRow.text) : null;
  const addressField = fields.find(field => field.key === 'address');
  const address = isRecord(addressField?.raw) ? addressField!.raw : null;
  const location = address ? [str(address.district), str(address.province)].filter(Boolean).join(', ') || null : null;
  const used = new Set<string>([...(kind ? CODE_KEY[kind] : []), 'full_name', 'name', 'display_name']);
  const sections: DossierSection[] = [];
  for (const spec of kind ? SECTION_KEYS[kind] : []) {
    const rows = spec.keys.map(key => pick(key)).filter((row): row is DossierRow => !!row && !(records.length > 1 && RECORD_KEYS.has(row.key) && row.differs))
      // A fulfilment status equal to the order status says nothing new.
      .filter(row => !(row.key === 'fulfillment_status' && row.text === pick('status')?.text));
    spec.keys.forEach(key => used.add(key));
    if (rows.length) sections.push({key: spec.key, title: spec.title, icon: spec.icon, rows});
  }
  // Order: buyer, recipient, lines and payment get their own blocks.
  const parties: Party[] = [], lines: OrderLine[] = [];
  let payment: Payment | null = null;
  if (kind === 'ORDER') {
    // The order repeats its buyer's contact at top level: shown once, in the buyer block.
    [...ORDER_CONSUMED, 'customer_code', 'email', 'phone', 'address'].forEach(key => used.add(key));
    const buyer = fields.find(field => field.key === 'buyer');
    if (buyer && isRecord(buyer.raw)) {
      const b = buyer.raw, hidden = (key: string) => buyer.maskedKeys.includes(key) || String(b[key] ?? '').startsWith('***');
      const customer = str(b.customer_code);
      parties.push({
        title: 'Buyer', name: str(b.full_name), index: buyer.index, code: customer ? {code: customer, kind: 'CUSTOMER', label: 'Customer'} : undefined,
        lines: [['phone', 'Phone'], ['email', 'Email'], ['address', 'Address'], ['source_channel', 'Channel']].filter(([key]) => b[key!] != null)
          .map(([key, label]) => ({label: label!, text: show(b[key!], key), masked: hidden(key!)})),
      });
    }
    const recipientName = fields.find(field => field.key === 'recipient_full_name');
    if (recipientName) {
      const alternate = fields.find(field => field.key === 'recipient_is_alternate')?.raw === true;
      parties.push({
        title: alternate ? 'Recipient (different from buyer)' : 'Recipient', name: recipientName.text, index: recipientName.index,
        lines: [['recipient_phone', 'Phone'], ['recipient_address', 'Address']].map(([key, label]) => fields.find(field => field.key === key) && {label: label!, field: fields.find(field => field.key === key)!})
          .filter((item): item is {label: string; field: Field} => !!item).map(({label, field}) => ({label, text: field.text, masked: field.masked})),
      });
    }
    const orderLines = fields.find(field => field.key === 'order_lines');
    if (orderLines && Array.isArray(orderLines.raw)) {
      for (const line of orderLines.raw) {
        if (!isRecord(line)) continue;
        lines.push({id: str(line.line_id) ?? '', sku: str(line.sku_id) ?? '—', quantity: show(line.quantity), unitPrice: money(line.unit_price), total: money(line.line_total)});
      }
    }
    const value = (key: string) => fields.find(field => field.key === key);
    const currency = str(value('currency')?.raw) ?? 'VND';
    const totalField = value('price_total') ?? value('total_amount');
    if (totalField) {
      const rows: Payment['rows'] = [];
      const add = (key: string, label: string, negative = false) => { const f = value(key); if (f && (number(f.raw) ?? 0) !== 0) rows.push({label, text: `${negative ? '−' : ''}${money(f.raw, currency)}`, negative}); };
      add('price_subtotal', 'Subtotal'); add('price_shipping', 'Shipping fee'); add('price_discount', 'Discount', true); add('promotion_discount', 'Promotion', true);
      rows.push({label: 'Total paid', text: money(totalField.raw, currency), strong: true});
      payment = {rows, method: value('payment_method')?.text, index: totalField.index};
    }
  }
  // Remaining business fields and the technical ones.
  const other: DossierRow[] = [], technical: DossierRow[] = [];
  for (const row of merged.values()) {
    if (used.has(row.key) || (records.length > 1 && RECORD_KEYS.has(row.key) && row.differs)) continue;
    if (SKIP.has(row.key) || isTechnicalField(row.key)) technical.push(row);
    else other.push(row);
  }
  if (other.length) sections.push({key: 'other', title: 'Other details', icon: 'db', rows: other});
  const derivedRows: Derived[] = derived.map(field => ({key: field.key, label: field.label, text: field.text, index: field.index, explanation: DERIVED_EXPLAIN[field.key] ?? 'Accepted semantic facts about this entity'}));
  // Codes of other entities the record names (the buyer's customer code, an order of a ticket…).
  const related = new Map<string, BusinessCode>();
  for (const field of fields) for (const found of extractCodes(typeof field.raw === 'string' ? field.raw : field.text)) if (found.kind && found.code !== code) related.set(found.code, found);
  parties.forEach(party => party.code && related.delete(party.code.code));
  const typeLabel = kind ? ENTITY_TYPE_LABEL[TYPE_OF_KIND[kind]] ?? kind : 'Entity';
  const status = statusRaw ? {raw: statusRaw, ...statusOf(statusRaw)} : null;
  const badges = [pick('membership_tier')?.text, ...new Set(records.map(record => record.channel).filter(Boolean))].filter((item): item is string => !!item);
  const stats = statsOf(kind, derivedRows, records, {payment, lines, fields});
  const title = kind !== 'ORDER' && nameRow && !nameRow.masked ? nameRow.text : code ?? typeLabel;
  const dossier: Dossier = {
    kind, typeLabel, title, code, status, badges, location, sentence: '', stats, sections, records, derived: derivedRows, parties, lines, payment,
    related: [...related.values()], technical, entity, resultCount: response.results.length,
  };
  dossier.sentence = dossierSentence(dossier, fields);
  return dossier;
}

function statsOf(kind: Kind | null, derived: Derived[], records: SourceRecord[], order: {payment: Payment | null; lines: OrderLine[]; fields: Field[]}): Stat[] {
  const stat = (key: string, label: string, hint: string): Stat | null => {
    const hit = derived.find(item => item.key === key);
    return hit ? {key, label, value: hit.text, hint, index: hit.index} : null;
  };
  if (kind === 'CUSTOMER') {
    return [
      stat('customer.order_count', 'Order', 'Semantic enrichment counted from resolved relations'),
      stat('customer.ticket_count', 'Complaint tickets', 'Semantic enrichment counted from resolved relations'),
      stat('customer.document_mention_count', 'Mentioned in documents', 'Cross-source link Drive ↔ Mongo'),
      {key: 'records', label: records.length > 1 ? 'Resolved channel profiles' : 'Source records', value: String(records.length), hint: 'Entity resolution merges records of the same customer', index: records[0]?.index ?? null, tone: 'muted' as const},
    ].filter((item): item is Stat => !!item);
  }
  if (kind === 'ORDER') {
    const out: Stat[] = [];
    const total = order.payment?.rows.find(row => row.strong);
    if (total && order.payment) out.push({key: 'total', label: 'Total paid', value: total.text, hint: order.payment.method ?? '', index: order.payment.index});
    if (order.lines.length) out.push({key: 'lines', label: 'Line items', value: String(order.lines.length), hint: `${order.lines.reduce((sum, line) => sum + (number(line.quantity) ?? 0), 0)} products`, index: order.fields.find(field => field.key === 'order_lines')?.index ?? null});
    const ret = order.fields.find(field => field.key === 'has_return');
    if (ret) out.push({key: 'return', label: 'Returns', value: ret.raw === true ? 'Yes' : 'No', hint: 'per order record', index: ret.index, tone: ret.raw === true ? undefined : 'muted'});
    const tickets = stat('order.ticket_count', 'Related tickets', 'Semantic enrichment counted from relations');
    if (tickets) out.push(tickets);
    return out;
  }
  return derived.map(item => ({key: item.key, label: item.label, value: item.text, hint: item.explanation, index: item.index}));
}

/** "1 order", "2 orders". */
function plural(n: number | string, one: string, many: string): string {
  return `${n} ${Number(n) === 1 ? one : many}`;
}

function dossierSentence(d: Dossier, fields: Field[]): string {
  const derived = (key: string) => d.derived.find(item => item.key === key)?.text;
  const parts: string[] = [];
  if (d.kind === 'CUSTOMER') {
    const name = d.title !== d.code ? `${d.title} (${d.code ?? '—'})` : d.code ?? d.title;
    let head = `Customer ${name}`;
    if (d.status) head += ` is ${d.status.text.toLowerCase()}`;
    const tier = d.badges.find(badge => badge.endsWith(' tier'));
    if (tier) head += `${d.status ? ',' : ' is'} ${tier}`;
    if (d.location) head += `${d.status || tier ? ',' : ''} based in ${d.location}`;
    parts.push(`${head}.`);
    if (d.records.length > 1) parts.push(`Profile resolved from ${d.records.length} channel records${d.badges.length > (tier ? 1 : 0) ? ` (${d.badges.filter(b => b !== tier).join(', ')})` : ''}.`);
    const facts: string[] = [];
    const orders = derived('customer.order_count'), tickets = derived('customer.ticket_count'), mentions = derived('customer.document_mention_count');
    if (orders) facts.push(plural(orders, 'order', 'orders'));
    if (tickets) facts.push(tickets === '0' ? 'no complaint tickets' : plural(tickets, 'complaint ticket', 'complaint tickets'));
    if (mentions && mentions !== '0') facts.push(`mentioned ${plural(mentions, 'time', 'times')} in Drive documents`);
    if (facts.length) parts.push(`${facts[0]![0]!.toUpperCase()}${facts.join(', ').slice(1)}.`);
  } else if (d.kind === 'ORDER') {
    const buyer = d.parties.find(party => party.code)?.code?.code;
    const total = d.payment?.rows.find(row => row.strong)?.text;
    let head = `Order ${d.code ?? ''}`.trim();
    if (buyer) head += ` placed by customer ${buyer}`;
    if (total) head += `, worth ${total}`;
    if (d.payment?.method) head += `, paid by ${d.payment.method[0]!.toLowerCase()}${d.payment.method.slice(1)}`;
    parts.push(`${head}.`);
    const state: string[] = [];
    if (d.status) state.push(`Status: ${d.status.text.toLowerCase()}`);
    if (d.lines.length) state.push(plural(d.lines.length, 'line item', 'line items'));
    const ret = fields.find(field => field.key === 'has_return');
    if (ret) state.push(ret.raw === true ? 'has a return request' : 'no returns');
    if (state.length) parts.push(`${state.join('; ')}.`);
  } else {
    parts.push(`${d.typeLabel} ${d.code ?? d.title}: ${fields.length} normalized fields${d.derived.length ? `, ${d.derived.length} inferred facts` : ''}.`);
  }
  return parts.join(' ');
}

// ---------------------------------------------------------------- relations
export interface Neighbour {id: string; type: string; typeLabel: string; code: string | null; kind: Kind | null; relation: string; relationLabel: string; outgoing: boolean; index: number}
export interface RelationGroup {relation: string; title: string; items: Neighbour[]}
const RELATION_GROUP_TITLE: Record<string, string> = {PLACED: 'Orders placed', RAISED_BY: 'Complaint tickets', CONCERNS_ORDER: 'Related orders', MENTIONS: 'Mentioned in documents', COREFERS_WITH: 'Same entity', MENTIONS_POLICY: 'Policies mentioned'};
const COUNT_NOUN: Record<string, [string, string]> = {ORDER: ['order', 'orders'], TICKET_COMPLAINT: ['complaint ticket', 'complaint tickets'], CUSTOMER: ['customer', 'customers'], DOCUMENT_MENTION: ['document chunk mentioning it', 'document chunks mentioning it']};

/** The anchor (node every path touches) and its neighbours grouped by relation. */
export function relationsOf(response: KnowledgeResponse): {anchor: {id: string; type: string; code: string | null} | null; groups: RelationGroup[]; sentence: string} {
  const paths = response.results.map((result, index) => ({result, index})).filter(({result}) => result.result_type === 'PATH');
  if (!paths.length) return {anchor: null, groups: [], sentence: ''};
  const node = (value: unknown) => (isRecord(value) ? value : {});
  const touches = new Map<string, number>();
  paths.forEach(({result}) => [node(result.payload.source), node(result.payload.target)].forEach(end => { const id = str(end.stable_id); if (id) touches.set(id, (touches.get(id) ?? 0) + 1); }));
  const anchorId = [...touches.entries()].sort((a, b) => b[1] - a[1])[0]![0];
  let anchor: {id: string; type: string; code: string | null} | null = null;
  const groups = new Map<string, RelationGroup>();
  for (const {result, index} of paths) {
    const source = node(result.payload.source), target = node(result.payload.target);
    const outgoing = str(source.stable_id) === anchorId;
    const self = outgoing ? source : target, other = outgoing ? target : source;
    anchor ??= {id: anchorId, type: str(self.entity_type) ?? '', code: str(self.label) ?? null};
    const relation = str(result.payload.relation_type) ?? 'RELATED';
    const type = str(other.entity_type) ?? '';
    const group = groups.get(relation) ?? {relation, title: RELATION_GROUP_TITLE[relation] ?? RELATION_LABEL[relation] ?? relation, items: []};
    group.items.push({
      id: str(other.stable_id) ?? '', type, typeLabel: ENTITY_TYPE_LABEL[type] ?? type, code: str(other.label) ?? null, kind: KIND_OF_TYPE[type] ?? null,
      relation, relationLabel: RELATION_LABEL[relation] ?? relation, outgoing, index,
    });
    groups.set(relation, group);
  }
  const counts = new Map<string, Set<string>>();
  for (const group of groups.values()) for (const item of group.items) counts.set(item.type, (counts.get(item.type) ?? new Set()).add(item.id));
  const list = [...counts.entries()].map(([type, ids]) => (COUNT_NOUN[type] ? plural(ids.size, ...COUNT_NOUN[type]!) : `${ids.size} ${type.toLowerCase()}`));
  const subject = anchor ? `${ENTITY_TYPE_LABEL[anchor.type] ?? 'Entity'} ${anchor.code ?? anchor.id.slice(0, 12)}` : 'The entity';
  const joined = list.length > 1 ? `${list.slice(0, -1).join(', ')} and ${list[list.length - 1]}` : list[0] ?? '';
  return {anchor, groups: [...groups.values()], sentence: `${subject} linked to ${joined} in the knowledge graph.`};
}

// ---------------------------------------------------------------- documents
export interface Score {rank: number; score: number}
export interface DocumentHit {
  index: number; rank: number; chunkId: string; documentId: string; typeLabel: string; text: string; truncated: boolean;
  lexical?: Score; dense?: Score; fused?: Score; relevance: number; codes: BusinessCode[]; artifact: {id: string; version: number} | null;
  scopeKey?: string; pageUnknown: boolean;
}
export interface DocumentGroup {documentId: string; typeLabel: string; hits: DocumentHit[]; artifact: {id: string; version: number} | null}

const score = (ranking: Record<string, unknown>, name: string): Score | undefined => {
  const rank = number(ranking[`${name}_rank`]), value = number(ranking[`${name}_score`]);
  return rank !== undefined && value !== undefined ? {rank, score: value} : undefined;
};

export function documentHits(response: KnowledgeResponse, mode: string): DocumentGroup[] {
  const vector = new Map(response.evidence.filter(item => item.kind === 'VECTOR').map(item => [item.evidence_id, {id: item.artifact_id, version: item.artifact_version}]));
  const hits: DocumentHit[] = [];
  response.results.forEach((result, index) => {
    if (result.result_type !== 'CHUNK') return;
    const payload = result.payload;
    const ranking = isRecord(payload.ranking) ? payload.ranking : {};
    const text = str(payload.statement) ?? '';
    const lexical = score(ranking, 'lexical'), dense = score(ranking, 'dense'), fused = score(ranking, 'fused');
    const primary = mode === 'LEXICAL' ? lexical : mode === 'DENSE' ? dense : fused ?? dense ?? lexical;
    const documentType = str(payload.document_type);
    hits.push({
      index, rank: primary?.rank ?? hits.length + 1, chunkId: str(payload.chunk_id) ?? result.result_id, documentId: str(payload.document_id) ?? result.result_id,
      typeLabel: documentType ? DOC_TYPE_LABEL[documentType] ?? documentType : 'Document', text: text.replace(/…$/, ''), truncated: text.endsWith('…'),
      lexical, dense, fused, relevance: primary?.score ?? 0, codes: extractCodes(text), scopeKey: result.scope_key,
      artifact: result.evidence_ids.map(id => vector.get(id)).find(Boolean) ?? null,
      pageUnknown: Array.isArray(payload.gap_codes) && payload.gap_codes.includes('SOURCE_PAGE_LOCATOR_UNAVAILABLE'),
    });
  });
  const top = Math.max(...hits.map(hit => hit.relevance), 0) || 1;
  hits.forEach(hit => { hit.relevance = hit.relevance / top; });
  hits.sort((a, b) => a.rank - b.rank);
  const groups = new Map<string, DocumentGroup>();
  for (const hit of hits) {
    const group = groups.get(hit.documentId) ?? {documentId: hit.documentId, typeLabel: hit.typeLabel, hits: [], artifact: hit.artifact};
    group.hits.push(hit);
    groups.set(hit.documentId, group);
  }
  return [...groups.values()];
}

const fold = (text: string) => text.normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd').replace(/Đ/g, 'D').toLowerCase();
const STOP = new Set(['and', 'của', 'cho', 'các', 'những', 'một', 'là', 'yes', 'không', 'được', 'với', 'trong', 'về', 'theo', 'khi', 'thì', 'đã', 'bị', 'gì', 'nào', 'này', 'đó', 'ở', 'từ', 'the', 'and', 'for'].map(fold));
export const queryTerms = (query: string) => [...new Set(fold(query).split(/[^a-z0-9-]+/).filter(term => term.length > 1 && !STOP.has(term)))];

export interface Segment {text: string; hit: boolean}
/** Text split into marked / unmarked parts on the query terms (accent- and case-insensitive). */
export function highlight(text: string, terms: readonly string[]): Segment[] {
  if (!terms.length || !text) return [{text, hit: false}];
  const folded = fold(text);
  const marks = new Array<boolean>(text.length).fill(false);
  const tokenRe = /[A-Za-z0-9À-ỹ-]+/g;
  // `fold` keeps length for Vietnamese letters, so offsets in the folded text map back 1:1.
  if (folded.length === text.length) {
    for (const match of folded.matchAll(tokenRe)) if (terms.includes(match[0])) marks.fill(true, match.index!, match.index! + match[0].length);
  }
  const out: Segment[] = [];
  for (let i = 0; i < text.length;) {
    let j = i;
    while (j < text.length && marks[j] === marks[i]) j += 1;
    out.push({text: text.slice(i, j), hit: marks[i]!});
    i = j;
  }
  return out;
}

/** The ~`size` characters around the densest cluster of query terms (whole text when short). */
export function snippet(text: string, terms: readonly string[], size = 360): {text: string; cut: boolean} {
  if (text.length <= size) return {text, cut: false};
  const folded = fold(text);
  let best = 0, bestHits = -1;
  for (let start = 0; start < text.length - size / 2; start += 40) {
    const window = folded.slice(start, start + size);
    const hits = terms.reduce((total, term) => total + (window.split(term).length - 1), 0);
    if (hits > bestHits) { best = start; bestHits = hits; }
  }
  let start = best === 0 ? 0 : text.lastIndexOf(' ', best) + 1;
  if (start < 0) start = 0;
  const end = Math.min(text.length, start + size);
  const cutEnd = text.lastIndexOf(' ', end);
  return {text: `${start > 0 ? '…' : ''}${text.slice(start, end < text.length && cutEnd > start ? cutEnd : end)}${end < text.length ? ' …' : ''}`, cut: true};
}

// ---------------------------------------------------------------- lineage
export interface TrailGroup {artifact: {id: string; version: number}; store: string; storeLabel: string; label: string; results: number[]; complete: number; partial: number; missing: number}
const STORE_OF: Record<string, {store: string; label: string}> = {CURATED: {store: 'L3-M01', label: 'Curated store'}, VECTOR: {store: 'L3-M02', label: 'Vector index'}, GRAPH: {store: 'L3-M03', label: 'Knowledge graph'}};

/** Results grouped by the stored artifact they were read from (the start of each provenance trail). */
export function lineageTrails(response: KnowledgeResponse): TrailGroup[] {
  const byEvidence = new Map(response.evidence.map(item => [item.evidence_id, item]));
  const groups = new Map<string, TrailGroup>();
  response.results.forEach((result, index) => {
    const stored = result.evidence_ids.map(id => byEvidence.get(id)).find(item => item && item.kind in STORE_OF);
    if (!stored) return;
    const key = `${stored.artifact_id}@${stored.artifact_version}`;
    const group = groups.get(key) ?? {artifact: {id: stored.artifact_id, version: stored.artifact_version}, ...STORE_OF[stored.kind]!, storeLabel: STORE_OF[stored.kind]!.label, label: '', results: [], complete: 0, partial: 0, missing: 0};
    group.results.push(index);
    const state = String(result.payload.lineage_completeness ?? '');
    if (state === 'COMPLETE') group.complete += 1; else if (state === 'PARTIAL') group.partial += 1; else group.missing += 1;
    groups.set(key, group);
  });
  for (const group of groups.values()) {
    const first = response.results[group.results[0]!]!;
    const claim = String(first.payload.claim_kind ?? '');
    const record = isRecord(first.payload.record) ? first.payload.record : null;
    group.label = claim === 'ACCEPTED_FACT' ? `Inferred facts: ${group.results.map(i => fieldLabel(keyOf(response.results[i]!))).join(', ')}`
      : record ? `Resolved entity ${ENTITY_TYPE_LABEL[str(record.entity_type) ?? ''] ?? ''}`.trim()
      : first.result_type === 'CHUNK' ? 'Document chunk' : first.result_type === 'PATH' ? 'Graph relation'
      : `${new Set(group.results.map(i => String(response.results[i]!.payload.subject_id ?? ''))).size} source records · ${group.results.length} fields`;
  }
  return [...groups.values()];
}

/**
 * Counts of lineage completeness over the results of one type (all when omitted). `toFile` counts
 * passages traced to their source file whose only gap is the missing page locator.
 */
export function lineageCounts(response: KnowledgeResponse, type?: string) {
  const results = response.results.filter(result => !type || result.result_type === type);
  const out = {complete: 0, partial: 0, missing: 0, toFile: 0, total: results.length};
  for (const result of results) {
    const state = String(result.payload.lineage_completeness ?? '');
    const gaps = Array.isArray(result.payload.gap_codes) ? result.payload.gap_codes : [];
    if (state === 'COMPLETE') out.complete += 1; else if (state === 'PARTIAL') out.partial += 1; else out.missing += 1;
    if (state === 'COMPLETE' || (state === 'PARTIAL' && gaps.length > 0 && gaps.every(code => code === 'SOURCE_PAGE_LOCATOR_UNAVAILABLE'))) out.toFile += 1;
  }
  return out;
}

// ---------------------------------------------------------------- headline
export const PRESENTATION: Record<Presentation, {title: string; icon: 'user' | 'network' | 'file' | 'branch' | 'search'; tone: string; what: string}> = {
  dossier: {title: 'Entity profile', icon: 'user', tone: 'dossier', what: 'Normalized records and semantic facts, merged per resolved entity'},
  graph: {title: 'Relation map', icon: 'network', tone: 'graph', what: 'Direct neighbours in the knowledge graph'},
  documents: {title: 'Related document chunks', icon: 'file', tone: 'documents', what: 'Passages from the document index'},
  lineage: {title: 'Lineage', icon: 'branch', tone: 'lineage', what: 'Verification chain from the answer back to the ingested source'},
  empty: {title: 'No results', icon: 'search', tone: 'empty', what: ''},
};
export const TEXT_MODE: Record<string, {title: string; what: string}> = {
  LEXICAL: {title: 'Keyword search', what: 'BM25 ranking: chunks containing your exact words (and synonyms) rank first'},
  DENSE: {title: 'Semantic search', what: 'Embedding similarity (bge-m3): finds chunks with the same meaning, no word overlap needed'},
  HYBRID: {title: 'Hybrid search', what: 'Fuses the keyword and semantic rankings with RRF: chunks strong in both rank first'},
  AUTO: {title: 'Related document chunks', what: 'Knowledge query picks the best search mode for the question'},
};
