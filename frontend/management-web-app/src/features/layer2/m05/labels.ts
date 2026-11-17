/** Vietnamese labels for the M05 (entity resolution) read model. */

export const entityTypeMeta: Record<string, {label: string; plural: string; color: string; accent: string}> = {
  CUSTOMER: {label: 'Khách hàng', plural: 'khách hàng', color: 'blue', accent: '#1677ff'},
  ORDER: {label: 'Đơn hàng', plural: 'đơn hàng', color: 'green', accent: '#389e0d'},
  TICKET_COMPLAINT: {label: 'Ticket CSKH', plural: 'ticket', color: 'orange', accent: '#d46b08'},
  DOCUMENT_MENTION: {label: 'Nhắc đến trong PDF', plural: 'mention PDF', color: 'purple', accent: '#722ed1'},
};

export const entityTypeLabel = (type: string) => entityTypeMeta[type]?.label ?? type;

/** Relation label read from the point of view of the entity being viewed. */
export function relationLabel(type: string, direction: 'IN' | 'OUT') {
  const labels: Record<string, {OUT: string; IN: string}> = {
    PLACED: {OUT: 'Đã đặt đơn hàng', IN: 'Được đặt bởi khách hàng'},
    RAISED_BY: {OUT: 'Do khách hàng tạo', IN: 'Ticket CSKH đã gửi'},
    CONCERNS_ORDER: {OUT: 'Liên quan đến đơn hàng', IN: 'Ticket CSKH về đơn này'},
    MENTIONS: {OUT: 'Nhắc đến', IN: 'Được nhắc trong tài liệu PDF'},
  };
  return labels[type]?.[direction] ?? `${type} (${direction === 'OUT' ? '→' : '←'})`;
}

export const relationTypeLabel: Record<string, string> = {
  PLACED: 'Khách hàng → Đơn hàng',
  RAISED_BY: 'Ticket → Khách hàng',
  CONCERNS_ORDER: 'Ticket → Đơn hàng',
  MENTIONS: 'PDF → Khách hàng / đơn / ticket',
};

const roleLabels: Record<string, string> = {
  TRUSTED_IDENTIFIER: 'Mã định danh',
  EMAIL: 'Email',
  PHONE: 'Số điện thoại',
  NAME: 'Họ tên',
  ADDRESS: 'Địa chỉ',
  EVENT_TIME: 'Thời điểm tạo',
  CUSTOMER_REFERENCE: 'Mã khách hàng',
  ORDER_REFERENCE: 'Mã đơn hàng',
  TICKET_NUMBER: 'Mã ticket',
  AMOUNT: 'Tổng tiền',
  MENTION_KEY: 'Khóa mention',
  SUBJECT: 'Chủ đề',
};

export function roleLabel(role: string, entityType?: string) {
  if (role === 'TRUSTED_IDENTIFIER') {
    if (entityType === 'CUSTOMER') return 'Mã khách hàng';
    if (entityType === 'ORDER') return 'Mã đơn hàng';
    if (entityType === 'TICKET_COMPLAINT') return 'Mã ticket';
  }
  return roleLabels[role] ?? role;
}

export const mentionTypeLabel: Record<string, string> = {
  CUSTOMER_CODE: 'Mã khách hàng',
  ORDER_NUMBER: 'Mã đơn hàng',
  TICKET_NUMBER: 'Mã ticket',
  EMAIL: 'Email',
  PHONE: 'Số điện thoại',
};

export const fieldLabels: Record<string, string> = {
  '/source_id': 'ID bản ghi gốc',
  '/source_channel': 'Kênh bán',
  '/channel': 'Kênh',
  '/customer_code': 'Mã khách hàng',
  '/channel_buyer_id': 'ID người mua trên kênh',
  '/full_name': 'Họ tên',
  '/email': 'Email',
  '/phone': 'Số điện thoại',
  '/address': 'Địa chỉ',
  '/membership_tier': 'Hạng thành viên',
  '/status': 'Trạng thái',
  '/data_quality_tags': 'Nhãn chất lượng dữ liệu',
  '/created_at': 'Tạo lúc',
  '/updated_at': 'Cập nhật lúc',
  '/order_id': 'Mã đơn hàng',
  '/total_amount': 'Tổng tiền',
  '/payment_method': 'Thanh toán',
  '/fulfillment_status': 'Giao hàng',
  '/recipient_phone': 'SĐT người nhận',
  '/ticket_id': 'Mã ticket',
  '/category': 'Phân loại',
  '/priority': 'Ưu tiên',
  '/order_refs': 'Đơn liên quan',
  '/description': 'Mô tả',
};

/** Record fields worth showing first, per entity type. */
export const keyFields: Record<string, string[]> = {
  CUSTOMER: ['/source_channel', '/customer_code', '/channel_buyer_id', '/full_name', '/email', '/phone', '/address', '/membership_tier', '/data_quality_tags', '/source_id'],
  ORDER: ['/order_id', '/customer_code', '/full_name', '/phone', '/email', '/source_channel', '/total_amount', '/status', '/payment_method', '/created_at', '/source_id'],
  TICKET_COMPLAINT: ['/ticket_id', '/customer_code', '/order_refs', '/category', '/priority', '/status', '/channel', '/created_at', '/source_id'],
};

export function reasonLabel(code: string) {
  const labels: Record<string, string> = {
    DETERMINISTIC_SAME_TRUSTED_IDENTIFIER: 'Tự động gộp: trùng mã định danh tin cậy, không có xung đột',
    DETERMINISTIC_EXACT_TYPED_REFERENCE: 'Tự động liên kết: tham chiếu mã chính xác',
    FATAL_CONFLICT: 'Không gộp: mã định danh khác nhau',
    TYPED_RELATION_REVIEW_REQUIRED: 'Cần người duyệt: chỉ trùng thông tin liên hệ (SĐT / email)',
    TRUSTED_IDENTIFIER_MATCH: 'Trùng mã định danh',
    REVIEWABLE_CONFLICT: 'Có thông tin mâu thuẫn cần xem xét',
    SCORE_BELOW_REVIEW: 'Điểm tương đồng thấp',
    AUTO_LINK_NOT_PROMOTED: 'Auto-link xác suất chưa được phê duyệt',
    MINIMUM_EVIDENCE_NOT_MET: 'Thiếu bằng chứng tối thiểu',
  };
  return labels[code] ?? code;
}

export function conflictLabel(code: string) {
  const labels: Record<string, string> = {
    TRUSTED_IDENTIFIER_CONFLICT: 'Mã định danh khác nhau',
    NAME_TRUST_TIE_CONFLICT: 'Họ tên khác nhau',
    ADDRESS_TRUST_TIE_CONFLICT: 'Địa chỉ khác nhau',
    DATE_OF_BIRTH_TRUST_TIE_CONFLICT: 'Ngày sinh khác nhau',
  };
  return labels[code] ?? code;
}

export const blockLabel: Record<string, string> = {
  EXACT_IDENTIFIER: 'cùng mã khách hàng',
  NORMALIZED_EMAIL: 'cùng email',
  NORMALIZED_PHONE: 'cùng SĐT',
  NAME_PREFIX: 'cùng họ tên',
  MENTION_KEY: 'cùng mã được nhắc',
  EXACT_ORDER_IDENTIFIER: 'cùng mã đơn',
  EXACT_TICKET_IDENTIFIER: 'cùng mã ticket',
};

export const zoneMeta: Record<string, {label: string; color: string}> = {
  AUTO_LINK: {label: 'Tự động liên kết', color: 'green'},
  NEEDS_REVIEW: {label: 'Cần người duyệt', color: 'orange'},
  NO_LINK: {label: 'Không liên kết', color: 'red'},
};

export const fieldStateLabel: Record<string, string> = {
  VALID: 'Hợp lệ', MISSING: 'Không có', EXPLICIT_NULL: 'Rỗng (null)', EMPTY: 'Rỗng', INVALID: 'Không hợp lệ', REDACTED: 'Đã ẩn',
};

export function formatValue(value: unknown): string {
  if (value === null || value === undefined || value === '') return '—';
  if (Array.isArray(value)) return value.length ? value.map(formatValue).join(', ') : '—';
  if (typeof value === 'object') return Object.values(value as Record<string, unknown>).map(formatValue).join(' · ');
  if (typeof value === 'boolean') return value ? 'Có' : 'Không';
  return String(value);
}
