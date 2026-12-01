/** Vietnamese labels for the M05 (entity resolution) read model. */

export const entityTypeMeta: Record<string, {label: string; plural: string; color: string; accent: string}> = {
  CUSTOMER: {label: 'Customer', plural: 'customers', color: 'blue', accent: '#1677ff'},
  ORDER: {label: 'Order', plural: 'orders', color: 'green', accent: '#389e0d'},
  TICKET_COMPLAINT: {label: 'Support ticket', plural: 'tickets', color: 'orange', accent: '#d46b08'},
  DOCUMENT_MENTION: {label: 'Mentioned in PDF', plural: 'PDF mentions', color: 'purple', accent: '#722ed1'},
};

export const entityTypeLabel = (type: string) => entityTypeMeta[type]?.label ?? type;

/** Relation label read from the point of view of the entity being viewed. */
export function relationLabel(type: string, direction: 'IN' | 'OUT') {
  const labels: Record<string, {OUT: string; IN: string}> = {
    PLACED: {OUT: 'Placed order', IN: 'Placed by customer'},
    RAISED_BY: {OUT: 'Created by customer', IN: 'Support ticket submitted'},
    CONCERNS_ORDER: {OUT: 'Related to order', IN: 'Support ticket about this order'},
    MENTIONS: {OUT: 'Mentions', IN: 'Mentioned in PDF document'},
  };
  return labels[type]?.[direction] ?? `${type} (${direction === 'OUT' ? '→' : '←'})`;
}

export const relationTypeLabel: Record<string, string> = {
  PLACED: 'Customer → Order',
  RAISED_BY: 'Ticket → Customer',
  CONCERNS_ORDER: 'Ticket → Order',
  MENTIONS: 'PDF → Customer / order / ticket',
};

const roleLabels: Record<string, string> = {
  TRUSTED_IDENTIFIER: 'Identifier',
  EMAIL: 'Email',
  PHONE: 'Phone number',
  NAME: 'Full name',
  ADDRESS: 'Address',
  EVENT_TIME: 'Created at',
  CUSTOMER_REFERENCE: 'Customer ID',
  ORDER_REFERENCE: 'Order ID',
  TICKET_NUMBER: 'Ticket ID',
  AMOUNT: 'Total amount',
  MENTION_KEY: 'Mention key',
  SUBJECT: 'Subject',
};

export function roleLabel(role: string, entityType?: string) {
  if (role === 'TRUSTED_IDENTIFIER') {
    if (entityType === 'CUSTOMER') return 'Customer ID';
    if (entityType === 'ORDER') return 'Order ID';
    if (entityType === 'TICKET_COMPLAINT') return 'Ticket ID';
  }
  return roleLabels[role] ?? role;
}

export const mentionTypeLabel: Record<string, string> = {
  CUSTOMER_CODE: 'Customer ID',
  ORDER_NUMBER: 'Order ID',
  TICKET_NUMBER: 'Ticket ID',
  EMAIL: 'Email',
  PHONE: 'Phone number',
};

export const fieldLabels: Record<string, string> = {
  '/source_id': 'Source record ID',
  '/source_channel': 'Sales channel',
  '/channel': 'Channel',
  '/customer_code': 'Customer ID',
  '/channel_buyer_id': 'Channel buyer ID',
  '/full_name': 'Full name',
  '/email': 'Email',
  '/phone': 'Phone number',
  '/address': 'Address',
  '/membership_tier': 'Membership tier',
  '/status': 'Status',
  '/data_quality_tags': 'Data quality label',
  '/created_at': 'Created',
  '/updated_at': 'Updated at',
  '/order_id': 'Order ID',
  '/total_amount': 'Total amount',
  '/payment_method': 'Payment',
  '/fulfillment_status': 'Delivery',
  '/recipient_phone': 'Recipient phone',
  '/ticket_id': 'Ticket ID',
  '/category': 'Category',
  '/priority': 'Priority',
  '/order_refs': 'Related order',
  '/description': 'Description',
};

/** Record fields worth showing first, per entity type. */
export const keyFields: Record<string, string[]> = {
  CUSTOMER: ['/source_channel', '/customer_code', '/channel_buyer_id', '/full_name', '/email', '/phone', '/address', '/membership_tier', '/data_quality_tags', '/source_id'],
  ORDER: ['/order_id', '/customer_code', '/full_name', '/phone', '/email', '/source_channel', '/total_amount', '/status', '/payment_method', '/created_at', '/source_id'],
  TICKET_COMPLAINT: ['/ticket_id', '/customer_code', '/order_refs', '/category', '/priority', '/status', '/channel', '/created_at', '/source_id'],
};

export function reasonLabel(code: string) {
  const labels: Record<string, string> = {
    DETERMINISTIC_SAME_TRUSTED_IDENTIFIER: 'Auto-merged: trusted identifier match, no conflicts',
    DETERMINISTIC_EXACT_TYPED_REFERENCE: 'Auto-linked: exact key reference',
    FATAL_CONFLICT: 'Not merged: identifiers differ',
    TYPED_RELATION_REVIEW_REQUIRED: 'Needs review: only contact details match (phone / email)',
    TRUSTED_IDENTIFIER_MATCH: 'Identifier match',
    REVIEWABLE_CONFLICT: 'Conflicting information needs review',
    SCORE_BELOW_REVIEW: 'Low similarity score',
    AUTO_LINK_NOT_PROMOTED: 'Probabilistic auto-link not approved',
    MINIMUM_EVIDENCE_NOT_MET: 'Insufficient minimum evidence',
  };
  return labels[code] ?? code;
}

export function conflictLabel(code: string) {
  const labels: Record<string, string> = {
    TRUSTED_IDENTIFIER_CONFLICT: 'Identifiers differ',
    NAME_TRUST_TIE_CONFLICT: 'Names differ',
    ADDRESS_TRUST_TIE_CONFLICT: 'Addresses differ',
    DATE_OF_BIRTH_TRUST_TIE_CONFLICT: 'Dates of birth differ',
  };
  return labels[code] ?? code;
}

export const blockLabel: Record<string, string> = {
  EXACT_IDENTIFIER: 'same customer ID',
  NORMALIZED_EMAIL: 'same email',
  NORMALIZED_PHONE: 'same phone',
  NAME_PREFIX: 'same full name',
  MENTION_KEY: 'same mentioned key',
  EXACT_ORDER_IDENTIFIER: 'same order ID',
  EXACT_TICKET_IDENTIFIER: 'same ticket ID',
};

export const zoneMeta: Record<string, {label: string; color: string}> = {
  AUTO_LINK: {label: 'Auto-linked', color: 'green'},
  NEEDS_REVIEW: {label: 'Needs review', color: 'orange'},
  NO_LINK: {label: 'Not linked', color: 'red'},
};

export const fieldStateLabel: Record<string, string> = {
  VALID: 'Valid', MISSING: 'None', EXPLICIT_NULL: 'Null', EMPTY: 'Empty', INVALID: 'Invalid', REDACTED: 'Hidden',
};

export function formatValue(value: unknown): string {
  if (value === null || value === undefined || value === '') return '—';
  if (Array.isArray(value)) return value.length ? value.map(formatValue).join(', ') : '—';
  if (typeof value === 'object') return Object.values(value as Record<string, unknown>).map(formatValue).join(' · ');
  if (typeof value === 'boolean') return value ? 'Yes' : 'No';
  return String(value);
}
