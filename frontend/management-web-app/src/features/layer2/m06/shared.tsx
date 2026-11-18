import {Space, Tag, Typography} from 'antd';
import type {M06ArtifactItem} from '../../../api/management';

export const artifactKindMeta: Record<string, {label: string; color: string; help: string}> = {
  SEMANTIC_METADATA: {label: 'Siêu dữ liệu', color: 'blue', help: 'Loại tài liệu, chủ đề hồ sơ'},
  ENRICHMENT_VALUE: {label: 'Giá trị làm giàu', color: 'cyan', help: 'Số đơn, số ticket, phút phản hồi…'},
  ENTITY_MENTION: {label: 'Nhắc thực thể', color: 'purple', help: 'Mã/SĐT/email trong PDF và liên kết M05'},
  SEMANTIC_CLAIM: {label: 'Nhận định', color: 'magenta', help: 'Câu khẳng định rút từ văn bản'},
  RELATIONSHIP_CLAIM: {label: 'Quan hệ', color: 'geekblue', help: 'Quan hệ M05 và tham chiếu chính sách'},
  DERIVED_ASSESSMENT: {label: 'Đánh giá suy diễn', color: 'gold', help: 'Đúng/vi phạm SLA theo chính sách'},
};

export const dispositionMeta: Record<string, {label: string; color: string}> = {
  ACCEPTED: {label: 'Chấp nhận tự động', color: 'green'},
  REVIEW_REQUIRED: {label: 'Cần người duyệt', color: 'orange'},
  REJECTED: {label: 'Bị loại', color: 'red'},
  SUPERSEDED: {label: 'Đã thay thế', color: 'default'},
};

export const tierMeta: Record<string, {label: string; color: string}> = {
  DETERMINISTIC: {label: 'Luật tất định', color: 'green'},
  CORROBORATED: {label: 'Luật + model đồng thuận', color: 'cyan'},
  HEURISTIC: {label: 'Chỉ luật từ khóa', color: 'orange'},
  MODEL_ONLY: {label: 'Chỉ model', color: 'purple'},
  CONFLICT: {label: 'Luật ≠ model', color: 'red'},
};

/** Plain-language names for the semantic keys an operator sees most. */
export const semanticKeyLabel: Record<string, string> = {
  'customer.order_count': 'Số đơn hàng',
  'customer.ticket_count': 'Số ticket khiếu nại',
  'customer.document_mention_count': 'Số lần được nhắc trong tài liệu',
  'ticket.first_response_minutes': 'Phút phản hồi đầu',
  'ticket.first_response_sla': 'SLA phản hồi đầu',
  'relation.placed': 'Đặt đơn',
  'relation.raised_by': 'Ticket của khách',
  'relation.concerns_order': 'Ticket về đơn',
  'relation.mentions': 'Được nhắc trong tài liệu',
};

export const relationLabel: Record<string, {OUT: string; IN: string}> = {
  PLACED: {OUT: 'Đã đặt đơn', IN: 'Được đặt bởi khách'},
  RAISED_BY: {OUT: 'Ticket của khách', IN: 'Đã gửi ticket'},
  CONCERNS_ORDER: {OUT: 'Ticket về đơn', IN: 'Có ticket'},
  MENTIONS: {OUT: 'Nhắc tới', IN: 'Được nhắc trong tài liệu'},
};

export const claimLabel: Record<string, string> = {
  CASE_CLOSABLE: 'Hồ sơ đủ cơ sở để đóng',
  REQUIRES_AUTHORIZED_APPROVAL: 'Cần người có thẩm quyền xác nhận',
  SOURCES_CONSISTENT: 'Các nguồn thống nhất',
  UNTRUSTED_INSTRUCTION_IN_CONTENT: 'Văn bản chứa yêu cầu/lệnh không tin cậy',
  CONCLUSION_PROVISIONAL: 'Kết luận còn tạm thời',
};

/** Business names for codes an operator reads in profiles. */
export const documentTypeLabel: Record<string, string> = {
  CASE_NOTE: 'Ghi chú hồ sơ xử lý',
  POLICY_REVIEW_NOTE: 'Ghi chú rà soát chính sách',
};

export const topicLabel: Record<string, string> = {
  SIZE_EXCHANGE: 'Đổi cỡ sản phẩm',
  WRONG_ITEM: 'Giao sai sản phẩm',
  QUALITY_ISSUE: 'Lỗi chất lượng sản phẩm',
  COD_RECONCILIATION: 'Đối soát tiền thu hộ (COD)',
  IDENTITY_AMBIGUITY: 'Nghi trùng / nhầm danh tính khách',
  STOCK_DISCREPANCY: 'Chênh lệch tồn kho',
  REFUND: 'Hoàn tiền',
  PRIVACY_CONSENT: 'Dữ liệu cá nhân / đồng ý sử dụng',
};

export const slaLabel: Record<string, {label: string; color: string}> = {
  WITHIN_SLA: {label: 'Đúng hạn', color: 'green'},
  BREACHED: {label: 'Trễ hạn', color: 'red'},
  UNKNOWN: {label: 'Chưa xác định', color: 'default'},
};

export const priorityLabel: Record<string, string> = {
  LOW: 'Thấp', NORMAL: 'Bình thường', MEDIUM: 'Trung bình', HIGH: 'Cao', URGENT: 'Khẩn cấp', CRITICAL: 'Nghiêm trọng',
};

export const fieldLabel: Record<string, string> = {
  TRUSTED_IDENTIFIER: 'Mã định danh',
  EMAIL: 'Email',
  PHONE: 'Số điện thoại',
  NAME: 'Họ tên',
  ADDRESS: 'Địa chỉ',
  EVENT_TIME: 'Thời điểm tạo',
  AMOUNT: 'Giá trị',
  CURRENCY: 'Tiền tệ',
  CUSTOMER_REFERENCE: 'Mã khách hàng',
  ORDER_REFERENCE: 'Đơn liên quan',
  ORDER_NUMBER: 'Mã đơn',
  TICKET_NUMBER: 'Mã ticket',
  DATE_OF_BIRTH: 'Ngày sinh',
  SUBJECT: 'Chủ đề',
  EXTERNAL_REFERENCE: 'Mã ngoài',
};

export function codeLabel(map: Record<string, string>, code: string | null | undefined) {
  if (!code) return '—';
  return map[code] ?? code;
}

/** Human value for one golden field (ISO times and money made readable). */
export function fieldValue(role: string, value: string | null) {
  if (value === null || value === '') return '—';
  if (role === 'EVENT_TIME' && !Number.isNaN(Date.parse(value))) {
    return new Date(value).toLocaleString('vi-VN', {dateStyle: 'short', timeStyle: 'short'});
  }
  if (role === 'AMOUNT' && /^\d+(\.\d+)?$/.test(value)) return `${Number(value).toLocaleString('vi-VN')} đ`;
  return value;
}

/** Plain-language rendering of an enrichment value for profiles. */
export function friendlyValue(item: M06ArtifactItem) {
  if (item.kind === 'DERIVED_ASSESSMENT') {
    const value = (item.value ?? {}) as {minutes?: number | null; priority?: string; threshold_minutes?: number | null};
    const meta = slaLabel[item.details.conclusion_code ?? ''];
    return <Typography.Text><Tag color={meta?.color}>{meta?.label ?? item.details.conclusion_code}</Tag>
      phản hồi sau {value.minutes ?? '—'} phút, ngưỡng {value.threshold_minutes ?? '—'} phút (ưu tiên {codeLabel(priorityLabel, value.priority)})</Typography.Text>;
  }
  if (item.semantic_key === 'ticket.first_response_minutes') return <Typography.Text strong>{artifactScalar(item) ?? '—'} phút</Typography.Text>;
  return renderValue(item);
}

export const entityTypeLabel: Record<string, string> = {
  CUSTOMER: 'Khách hàng',
  ORDER: 'Đơn hàng',
  TICKET_COMPLAINT: 'Ticket',
  DOCUMENT_MENTION: 'Mã nhắc trong PDF',
};

export function processorLabel(processors: string[] | null | undefined) {
  const set = new Set(processors ?? []);
  if (set.has('RULE') && set.has('MODEL')) return <Tag color="cyan">Luật + model</Tag>;
  if (set.has('MODEL')) return <Tag color="purple">Model</Tag>;
  return <Tag color="green">Luật</Tag>;
}

export function dispositionTag(item: Pick<M06ArtifactItem, 'disposition'>) {
  const meta = dispositionMeta[item.disposition];
  return <Tag color={meta?.color}>{meta?.label ?? item.disposition}</Tag>;
}

export function referenceLabel(reference: {label: string | null; object_id: string | null} | null) {
  if (!reference) return '—';
  return reference.label ?? (reference.object_id ? `${reference.object_id.slice(0, 12)}…` : '—');
}

/** The quote an artifact rests on (rule quote, else the model's verified quote). */
export function artifactQuote(item: M06ArtifactItem): string | undefined {
  if (!item.value || typeof item.value !== 'object') return undefined;
  const value = item.value as {quote?: string; model_quote?: string};
  return value.model_quote ?? value.quote;
}

/** The scalar an artifact carries ("REFUND", "CASE_NOTE", a summary text, a count…). */
export function artifactScalar(item: M06ArtifactItem): string | undefined {
  if (item.value === null || item.value === undefined) return undefined;
  if (typeof item.value === 'object') {
    const inner = (item.value as {value?: unknown}).value;
    return inner === null || inner === undefined ? undefined : String(inner);
  }
  return String(item.value);
}

export function renderValue(row: M06ArtifactItem) {
  if (row.kind === 'RELATIONSHIP_CLAIM') return <Typography.Text>{row.details.relation_type} → {referenceLabel(row.object)}</Typography.Text>;
  if (row.kind === 'ENTITY_MENTION') return <Typography.Text>{row.details.mention_type} · {row.details.link_state === 'LINKED' ? <Tag color="green">Nối tới {referenceLabel(row.linked_entity)}</Tag> : <Tag>Chưa nối</Tag>}</Typography.Text>;
  if (row.kind === 'SEMANTIC_CLAIM') {
    const quote = row.value && typeof row.value === 'object' ? (row.value as {quote?: string}).quote : undefined;
    return <Space orientation="vertical" size={0}><Typography.Text>{row.details.predicate} = {row.details.polarity} ({row.details.modality})</Typography.Text>{quote && <Typography.Text type="secondary">“{quote}”</Typography.Text>}</Space>;
  }
  if (row.kind === 'DERIVED_ASSESSMENT') {
    const value = (row.value ?? {}) as {minutes?: number | null; priority?: string; threshold_minutes?: number | null};
    const meta = slaLabel[row.details.conclusion_code ?? ''];
    return <Typography.Text><Tag color={meta?.color ?? 'default'}>{meta?.label ?? row.details.conclusion_code}</Tag>{value.minutes ?? '—'} phút / ngưỡng {value.threshold_minutes ?? '—'} ({codeLabel(priorityLabel, value.priority)})</Typography.Text>;
  }
  if (row.value && typeof row.value === 'object' && 'value' in (row.value as object)) {
    const raw = String((row.value as {value: unknown}).value);
    const label = row.semantic_key === 'document.type' ? documentTypeLabel[raw] : row.semantic_key.startsWith('document.topic') ? topicLabel[raw] : undefined;
    return <Typography.Text strong>{label ?? raw}</Typography.Text>;
  }
  if (row.value !== null && row.value !== undefined) return <Typography.Text strong>{String(row.value)}</Typography.Text>;
  return <Typography.Text type="secondary">{row.details.value_state ?? '—'}</Typography.Text>;
}
