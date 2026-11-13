import {CheckCircleOutlined, ClockCircleOutlined, CloseCircleOutlined, CopyOutlined, ExclamationCircleOutlined, InfoCircleOutlined, MinusCircleOutlined, SyncOutlined} from '@ant-design/icons';
import {App, Button, Space, Tag, Tooltip, Typography} from 'antd';
import type {ReactNode} from 'react';
import type {Layer2Run} from './model';

type StateMeta = {label: string; color: string; description: string; icon: ReactNode};

const stateMeta: Record<string, StateMeta> = {
  PLANNED: {label: 'Đã lập kế hoạch', color: 'blue', description: 'Run đã được tạo và đang chờ bắt đầu.', icon: <ClockCircleOutlined />},
  PENDING: {label: 'Chưa chạy', color: 'default', description: 'Bước đang chờ bước phụ thuộc hoàn tất.', icon: <ClockCircleOutlined />},
  READY: {label: 'Sẵn sàng', color: 'blue', description: 'Bước đã đủ điều kiện để giao cho worker.', icon: <ClockCircleOutlined />},
  DISPATCHED: {label: 'Đã giao worker', color: 'processing', description: 'Lệnh đã được giao cho worker xử lý.', icon: <SyncOutlined />},
  RUNNING: {label: 'Đang xử lý', color: 'processing', description: 'Worker đang thực hiện bước này.', icon: <SyncOutlined spin />},
  RETRY_WAIT: {label: 'Chờ thử lại', color: 'gold', description: 'Bước đang chờ trước lần thử tiếp theo.', icon: <ClockCircleOutlined />},
  SUCCEEDED: {label: 'Thành công', color: 'success', description: 'Đã hoàn tất phạm vi được workflow policy bật.', icon: <CheckCircleOutlined />},
  FAILED: {label: 'Thất bại', color: 'error', description: 'Đã dừng do lỗi terminal an toàn.', icon: <CloseCircleOutlined />},
  BLOCKED: {label: 'Blocked', color: 'error', description: 'An upstream terminal state made this dependency unsatisfiable.', icon: <CloseCircleOutlined />},
  QUARANTINED: {label: 'Đã cách ly', color: 'warning', description: 'Nhánh được cách ly để không ảnh hưởng dữ liệu khác.', icon: <ExclamationCircleOutlined />},
  SKIPPED: {label: 'Không áp dụng', color: 'default', description: 'Bước được bỏ qua theo workflow policy hoặc chưa triển khai.', icon: <MinusCircleOutlined />},
  CANCEL_REQUESTED: {label: 'Đang dừng an toàn', color: 'warning', description: 'Hệ thống đang đóng run tại ranh giới an toàn.', icon: <ClockCircleOutlined />},
  CANCELLED: {label: 'Đã dừng', color: 'default', description: 'Run hoặc bước đã được đóng an toàn; output đã commit vẫn được giữ.', icon: <MinusCircleOutlined />},
  AVAILABLE: {label: 'Khả dụng', color: 'success', description: 'Module đã được đăng ký và có thể xử lý.', icon: <CheckCircleOutlined />},
  NOT_REGISTERED: {label: 'Chưa đăng ký worker', color: 'warning', description: 'Module có code nhưng worker chưa được bật trong runtime này.', icon: <ExclamationCircleOutlined />},
  NOT_IMPLEMENTED: {label: 'Route chưa hỗ trợ', color: 'default', description: 'Trạng thái tương thích cho sub-capability/route; không mô tả mức hoàn thành của toàn module.', icon: <InfoCircleOutlined />},
  BLOCKED_CONFIGURATION: {label: 'Thiếu cấu hình', color: 'warning', description: 'Implementation tồn tại nhưng thiếu profile hoặc cấu hình operator.', icon: <ExclamationCircleOutlined />},
  WAITING_REVIEW: {label: 'Chờ review', color: 'gold', description: 'Workflow đang chờ quyết định human review.', icon: <ClockCircleOutlined />},
  WAITING_DEPENDENCY: {label: 'Chờ dependency', color: 'gold', description: 'Workflow đang chờ output hoặc effect tiền nhiệm.', icon: <ClockCircleOutlined />},
  PUBLISHED: {label: 'Đã xuất bản', color: 'success', description: 'Authoritative final manifest đã có durable receipts hợp lệ.', icon: <CheckCircleOutlined />},
  SUPERSEDED: {label: 'Đã thay thế', color: 'default', description: 'Manifest đã được successor published thay thế.', icon: <MinusCircleOutlined />},
  REVOKED: {label: 'Đã thu hồi', color: 'error', description: 'Authoritative visibility đã bị từ chối.', icon: <CloseCircleOutlined />},
  COMMITTING: {label: 'Đang commit', color: 'processing', description: 'External commit hoặc local receipt finalization đang diễn ra.', icon: <SyncOutlined spin />},
};

export function StatusTag({state, cancellationContext}: {state: string; cancellationContext?: string | null}) {
  const meta = stateMeta[state] ?? {label: state, color: 'default', description: 'Trạng thái kỹ thuật của runtime.', icon: <InfoCircleOutlined />};
  const label = state === 'CANCELLED' && cancellationContext === 'REPLAY_SUPERSEDED'
    ? 'Đã đóng để tạo lần chạy lại'
    : meta.label;
  const description = state === 'CANCELLED' && cancellationContext === 'REPLAY_SUPERSEDED'
    ? 'Attempt này được giữ làm lịch sử sau khi một replay attempt mới được tạo.'
    : meta.description;
  return <Tooltip title={`${description} Mã: ${state}`}><Tag tabIndex={0} color={meta.color} icon={meta.icon}>{label}</Tag></Tooltip>;
}

export const operationLabels: Record<string, string> = {
  INGEST_RECORDS: 'Đọc dữ liệu MongoDB',
  EXTRACT_DOCUMENT: 'Trích xuất nội dung tài liệu',
  NORMALIZE_DATA: 'Làm sạch và chuẩn hóa',
  RESOLVE_ENTITIES: 'Phân giải thực thể',
  EXTRACT_SEMANTICS: 'Trích xuất ngữ nghĩa',
  CHUNK_AND_EMBED: 'Chia đoạn và embedding',
  VALIDATE_QUALITY: 'Kiểm tra chất lượng',
};

export const artifactLabels: Record<string, string> = {
  RAW_ENVELOPE_BATCH: 'Dữ liệu MongoDB thô',
  RAW_ENVELOPE_COLLECTION: 'MongoDB ingestion collection root',
  DOCUMENT_EXTRACTION_BATCH: 'Nội dung tài liệu đã trích xuất',
  NORMALIZATION_BATCH: 'Dữ liệu đã chuẩn hóa',
  ENTITY_RESOLUTION_BATCH: 'Kết quả batch M05',
};

export function OperationLabel({operation}: {operation: string}) {
  return <Tooltip title={`Mã operation: ${operation}`}><span>{operationLabels[operation] ?? operation}</span></Tooltip>;
}

export function ShortId({value, label = 'ID'}: {value?: string | null; label?: string}) {
  const {message} = App.useApp();
  if (!value) return <Typography.Text type="secondary">Không có dữ liệu</Typography.Text>;
  const copy = async () => {
    await navigator.clipboard.writeText(value);
    void message.success(`Đã sao chép ${label}`);
  };
  return <Space size={4}><Typography.Text code>{value.length > 16 ? `${value.slice(0, 8)}…${value.slice(-6)}` : value}</Typography.Text><Tooltip title={`Sao chép ${label}`}><Button type="text" size="small" aria-label={`Sao chép ${label}`} icon={<CopyOutlined />} onClick={() => void copy()} /></Tooltip></Space>;
}

export function HelpLabel({children, help}: {children: ReactNode; help: string}) {
  return <Space size={5}><span>{children}</span><Tooltip title={help}><InfoCircleOutlined tabIndex={0} aria-label={help} /></Tooltip></Space>;
}

export function groupRunLineages(runs: Layer2Run[]) {
  const groups = new Map<string, Layer2Run[]>();
  for (const run of runs) groups.set(run.root_run_id, [...(groups.get(run.root_run_id) ?? []), run]);
  return [...groups.entries()].map(([rootRunId, attempts]) => {
    const ordered = [...attempts].sort((a, b) => a.attempt_number - b.attempt_number);
    return {rootRunId, attempts: ordered, latest: ordered.find(item => item.is_latest_attempt) ?? ordered.at(-1)!};
  });
}

export function terminalStepCount(counts: Record<string, number>) {
  return ['SUCCEEDED', 'FAILED', 'SKIPPED', 'CANCELLED', 'QUARANTINED', 'BLOCKED'].reduce((sum, state) => sum + (counts[state] ?? 0), 0);
}

export function totalStepCount(counts: Record<string, number>) {
  return Object.values(counts).reduce((sum, value) => sum + value, 0);
}
