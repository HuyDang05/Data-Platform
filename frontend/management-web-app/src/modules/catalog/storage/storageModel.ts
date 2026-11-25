import type {Layer3Status} from '../../../shared/api';

export const MAX_SAMPLES = 20;
export const KPI_DEFS = [
  {key: 'queue_depth', label: 'Hàng đợi', unit: 'job', tone: 'running'},
  {key: 'retryable_jobs', label: 'Job có thể retry', unit: 'job', tone: 'warning'},
  {key: 'integrity_failures', label: 'Lỗi toàn vẹn', unit: 'lỗi', tone: 'integrity'},
  {key: 'lag_publish_to_receipt_ms', label: 'Publish → receipt', unit: 's', tone: 'running'},
  {key: 'lag_publish_to_current_ms', label: 'Publish → current', unit: 's', tone: 'running'},
] as const;
export type KpiKey = (typeof KPI_DEFS)[number]['key'];
export type Samples = Record<KpiKey, number[]>;
export const EMPTY_SAMPLES: Samples = {queue_depth: [], retryable_jobs: [], integrity_failures: [], lag_publish_to_receipt_ms: [], lag_publish_to_current_ms: []};

/** One more point per poll; history lives only in this browser tab (the API keeps none). */
export function appendSamples(current: Samples, status: Layer3Status): Samples {
  const next: Samples = {...current};
  const read: Record<KpiKey, number | null | undefined> = {
    queue_depth: status.queue_depth, retryable_jobs: status.retryable_jobs, integrity_failures: status.integrity_failures,
    lag_publish_to_receipt_ms: status.publish_to_receipt_lag_ms, lag_publish_to_current_ms: status.publish_to_current_lag_ms,
  };
  for (const {key} of KPI_DEFS) next[key] = [...current[key], read[key] ?? 0].slice(-MAX_SAMPLES);
  return next;
}
export const SPARK = {width: 120, height: 30, pad: 3};
export function sparkPoints(values: readonly number[]): {points: string; last: {x: number; y: number} | null} {
  if (values.length === 0) return {points: '', last: null};
  const max = Math.max(...values, 1), min = Math.min(...values), span = Math.max(1, max - min);
  const step = values.length > 1 ? (SPARK.width - SPARK.pad * 2) / (values.length - 1) : 0;
  const coords = values.map((value, index) => ({x: SPARK.pad + index * step, y: SPARK.height - SPARK.pad - ((value - min) / span) * (SPARK.height - SPARK.pad * 2)}));
  return {points: coords.map(point => `${point.x.toFixed(1)},${point.y.toFixed(1)}`).join(' '), last: coords[coords.length - 1] ?? null};
}
export const lagSeconds = (ms: number | null | undefined) => (ms == null ? '—' : (ms / 1000).toFixed(1).replace('.', ','));
export const kpiValue = (status: Layer3Status, key: KpiKey): string => {
  if (key === 'lag_publish_to_receipt_ms') return lagSeconds(status.publish_to_receipt_lag_ms);
  if (key === 'lag_publish_to_current_ms') return lagSeconds(status.publish_to_current_lag_ms);
  return new Intl.NumberFormat('vi-VN').format(status[key]);
};

export const CAPABILITY: Record<string, {tone: string; icon: 'check' | 'tri' | 'info' | 'alert' | 'history'; message: string}> = {
  AVAILABLE: {tone: 'success', icon: 'check', message: 'Tất cả store sẵn sàng; manifest được kéo, xác minh checksum và ghi receipt bình thường.'},
  DEGRADED: {tone: 'warning', icon: 'tri', message: 'Một số store hoạt động chưa đầy đủ. Dữ liệu vẫn được phục vụ từ các store đang UP.'},
  NOT_CONFIGURED: {tone: 'neutral', icon: 'info', message: 'Layer 3 chưa được cấu hình trong tiến trình này (thiếu cấu hình bật runtime).'},
  NOT_MIGRATED: {tone: 'danger', icon: 'alert', message: 'Schema Layer 3 chưa được migrate lên phiên bản cần thiết nên chưa thể kéo manifest. Hãy chạy migration rồi làm mới.'},
  WAITING_FOR_DEPENDENCY: {tone: 'review', icon: 'history', message: 'Layer 3 đang chờ một phụ thuộc (database hoặc dịch vụ ngoài) sẵn sàng trước khi bắt đầu kéo manifest.'},
};
export const capabilityOf = (code: string) => CAPABILITY[code] ?? {tone: 'neutral', icon: 'info' as const, message: 'Trạng thái capability do Layer 3 báo cáo.'};

export const STORES: Record<string, {name: string; icon: 'db' | 'search' | 'network' | 'book'; tech: string; desc: string}> = {
  'L3-M01': {name: 'Curated Data Store', icon: 'db', tech: 'PostgreSQL · schema layer3_curated', desc: 'Bản ghi và văn bản đã chuẩn hóa, kết quả thực thể, ngữ nghĩa'},
  'L3-M02': {name: 'Vector Index', icon: 'search', tech: 'pgvector · schema layer3_vector', desc: 'Chỉ mục BM25 và vector embedding của chunk'},
  'L3-M03': {name: 'Knowledge Graph', icon: 'network', tech: 'Neo4j AuraDB', desc: 'Đồ thị thực thể và quan hệ'},
  'L3-M04': {name: 'Metadata, Evidence & Lineage', icon: 'book', tech: 'PostgreSQL · schema layer3_catalog', desc: 'Metadata, bằng chứng và lineage của manifest'},
};
export const HEALTH_TONE: Record<string, {tone: string; icon: 'check' | 'tri' | 'x' | 'minus'}> = {
  UP: {tone: 'success', icon: 'check'}, DEGRADED: {tone: 'warning', icon: 'tri'}, DOWN: {tone: 'danger', icon: 'x'}, NOT_CONFIGURED: {tone: 'neutral', icon: 'minus'},
};
export const storeEntries = (status: Layer3Status) => Object.entries(status.store_health).sort(([a], [b]) => a.localeCompare(b)).map(([code, health]) => ({code, health, meta: STORES[code]}));

export const CODE_MESSAGE: Record<string, string> = {
  'L3-INTEGRITY-FAILURE': 'Bản ghi sau khi kéo không khớp checksum của manifest; cần Resync REPAIR hoặc kiểm tra nguồn.',
  'L3-M03-NOT-CONFIGURED': 'Neo4j chưa được cấu hình trong tiến trình này; đồ thị tri thức chưa được cập nhật.',
  'L3-RECEIPT-TIMEOUT': 'Receipt của một store chưa về trong thời hạn; job sẽ được retry tự động.',
};
export const codeTone = (code: string) => (/INTEGRITY|FAIL/.test(code) ? 'danger' : /TIMEOUT/.test(code) ? 'warning' : 'neutral');

export const MODES = [
  {key: 'VERIFY_ONLY', hint: 'Chỉ kiểm tra checksum và receipt, không ghi thay đổi.', tone: 'running', impact: 'Layer 3 chỉ kiểm tra checksum và receipt của manifest đã chọn. Không có dữ liệu nào bị thay đổi.'},
  {key: 'REPAIR', hint: 'Sửa các bản ghi sai lệch bằng cách ghi lại từ manifest.', tone: 'warning', impact: 'Layer 3 sẽ ghi lại các bản ghi sai lệch từ manifest. Dữ liệu đang phục vụ có thể thay đổi; hành động được ghi vào Audit.'},
  {key: 'REBUILD_TEST', hint: 'Dựng lại thử nghiệm trong vùng tách biệt.', tone: 'review', impact: 'Layer 3 dựng lại thử nghiệm trong vùng tách biệt để so sánh; không ảnh hưởng dữ liệu đang phục vụ.'},
] as const;
export type ResyncMode = (typeof MODES)[number]['key'];
export const REASONS = ['INTEGRITY_FAILURE_INVESTIGATION', 'POST_MIGRATION_CHECK', 'MANUAL_VERIFICATION'] as const;

export const RESULT_TONE: Record<string, {tone: string; icon: 'history' | 'refresh' | 'check' | 'x' | 'tri'}> = {
  ACCEPTED: {tone: 'running', icon: 'history'}, RUNNING: {tone: 'running', icon: 'refresh'}, COMPLETED: {tone: 'success', icon: 'check'}, FAILED: {tone: 'danger', icon: 'x'}, REBUILD_NOT_POSSIBLE: {tone: 'warning', icon: 'tri'},
};
export const RESULT_NOTE: Record<string, string> = {
  ACCEPTED: 'Layer 3 đã nhận lệnh. Kết quả cuối cùng hiện ở số liệu bên trên và trong Audit theo resync_id.',
  REBUILD_NOT_POSSIBLE: 'Manifest của scope này không đủ điều kiện dựng lại thử nghiệm (ví dụ trạng thái PARTIAL). Hãy chạy VERIFY_ONLY hoặc hoàn tất M08 trước.',
  FAILED: 'Layer 3 báo lỗi khi resync. Xem Audit theo resync_id để biết chi tiết.',
};
