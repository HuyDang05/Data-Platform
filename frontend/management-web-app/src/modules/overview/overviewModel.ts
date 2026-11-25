import type {z} from 'zod';
import {healthChecks, isApiError, type AuditPage, type Catalog, type Health, type Layer3Status} from '../../shared/api';
import type {capabilitiesSchema, dashboardSchema, layer2RunsSchema, overviewSchema} from '../../shared/api/queries';
import type {StatusVariant} from '../../shared/status/statusMap';
import type {IconName} from '../../shared/ui/Icon';

export type Dashboard = z.infer<typeof dashboardSchema>;
export type Overview = z.infer<typeof overviewSchema>;
export type Capabilities = z.infer<typeof capabilitiesSchema>;
export type Layer2Runs = z.infer<typeof layer2RunsSchema>;
export interface Knowledge {runtime_enabled: boolean; snapshot: {capabilities: Record<string, Record<string, unknown>>}}

/** How one card should render a failed source: not configured / forbidden / generic error. */
export type CardFailure = {kind: 'not-configured' | 'forbidden' | 'error'; code: string} | null;

export function failureOf(error: unknown): CardFailure {
  if (!error) return null;
  if (!isApiError(error)) return {kind: 'error', code: 'UNKNOWN_ERROR'};
  if (error.kind === 'not-configured') return {kind: 'not-configured', code: error.code};
  if (error.kind === 'forbidden') return {kind: 'forbidden', code: error.code};
  return {kind: 'error', code: error.code};
}

const nf = new Intl.NumberFormat('vi-VN');
export const fmt = (value: number | null | undefined) => (value == null ? '—' : nf.format(value));

const READY = new Set(['AVAILABLE', 'READY']);

// ---- Layer 3 / Layer 4 summaries --------------------------------------------------------
export function layer3Summary(status: Layer3Status | undefined) {
  if (!status) return null;
  const stores = Object.entries(status.store_health);
  const up = stores.filter(([, state]) => state === 'UP').length;
  const code = status.capability !== 'AVAILABLE'
    ? status.capability
    : up === stores.length && status.integrity_failures === 0 ? 'AVAILABLE' : 'DEGRADED';
  const lagMs = status.publish_to_current_lag_ms ?? null;
  return {code, up, total: stores.length, stores, lagMs, integrity: status.integrity_failures};
}

export function knowledgeSummary(knowledge: Knowledge | undefined) {
  if (!knowledge) return null;
  const entries = Object.entries(knowledge.snapshot.capabilities);
  const available = entries.filter(([, value]) => value.state === 'AVAILABLE').map(([name]) => name);
  const missing = entries.filter(([, value]) => value.state !== 'AVAILABLE').map(([name]) => name);
  return {available: available.length, total: entries.length, missing, entries, enabled: knowledge.runtime_enabled};
}

// ---- KPIs ---------------------------------------------------------------------------------
export function lagText(ms: number | null) {
  if (ms == null) return null;
  return new Intl.NumberFormat('vi-VN', {maximumFractionDigits: 1}).format(ms / 1000);
}

/** Last 14 current runs, oldest first, as variants for the KPI spark (real run states only). */
export function runSpark(runs: Layer2Runs | undefined): {variant: StatusVariant; state: string}[] {
  const current = (runs?.items ?? []).filter(item => item.is_latest_attempt !== false);
  return current
    .slice()
    .sort((left, right) => String(left.started_at ?? '').localeCompare(String(right.started_at ?? '')))
    .slice(-14)
    .map(item => ({
      state: item.state,
      variant: item.state === 'SUCCEEDED' ? 'success' : item.state === 'FAILED' ? 'danger' : ['RUNNING', 'PLANNED'].includes(item.state) ? 'running' : 'neutral',
    }));
}

/** Module progress of the current runs (sum of `module_progress` per module). */
export function moduleProgress(runs: Layer2Runs | undefined) {
  const totals = new Map<string, {total: number; succeeded: number; running: number}>();
  for (const run of (runs?.items ?? []).filter(item => item.is_latest_attempt !== false)) {
    for (const [module, value] of Object.entries(run.module_progress ?? {})) {
      const entry = totals.get(module) ?? {total: 0, succeeded: 0, running: 0};
      entry.total += value.total;
      entry.succeeded += value.succeeded;
      if (['RUNNING', 'PLANNED'].includes(run.state)) entry.running += value.total - value.succeeded;
      totals.set(module, entry);
    }
  }
  return [...totals.entries()]
    .filter(([, value]) => value.total > 0)
    .sort(([left], [right]) => left.localeCompare(right))
    .map(([module, value]) => ({module: module.replace('L2-', ''), ...value}));
}

// ---- Attention ------------------------------------------------------------------------------
export interface AttentionItem {
  id: string;
  variant: Exclude<StatusVariant, 'pending' | 'success' | 'running'>;
  icon: IconName;
  title: string;
  description: string;
  code?: string;
  action: string;
  to: string;
}

const ORDER: Record<AttentionItem['variant'], number> = {danger: 0, warning: 1, review: 2, neutral: 3};

export function attentionItems(input: {
  overview?: Overview; overviewFailure: CardFailure;
  dashboard?: Dashboard;
  openReviews?: number;
  health?: Health;
  capabilities?: Capabilities;
  layer3?: Layer3Status;
  knowledge?: Knowledge;
}): AttentionItem[] {
  const items: AttentionItem[] = [];
  for (const entry of input.overview?.attention ?? []) {
    if (entry.kind === 'FAILED_RUN' && entry.run_id) {
      items.push({id: `run:${entry.run_id}`, variant: 'danger', icon: 'alert', title: `Run ${entry.source_display_name ?? ''} kết thúc do lỗi`.replace('  ', ' '), description: `Processing Run ${entry.run_id.slice(0, 4)}…${entry.run_id.slice(-4)} · ${entry.message ?? ''}`, code: 'FAILED_RUN', action: 'Xem run', to: `/pipeline/runs/${entry.run_id}`});
    } else if (entry.kind === 'QUARANTINED_ASSET') {
      items.push({id: 'quarantined', variant: 'warning', icon: 'tri', title: `Có ${fmt(entry.count ?? 0)} asset được cách ly an toàn`, description: entry.message ?? '', code: 'QUARANTINED_ASSET', action: 'Xem', to: '/pipeline/runs'});
    }
  }
  if (input.overviewFailure?.kind === 'not-configured') {
    items.push({id: 'l2-off', variant: 'warning', icon: 'tri', title: 'Layer 2 runtime không khả dụng', description: 'Management API trả 503 · các thẻ Layer 2 tạm ẩn', code: input.overviewFailure.code, action: 'Chi tiết', to: '/monitoring/health'});
  }
  for (const [name, check] of input.health ? Object.entries(healthChecks(input.health)) : []) {
    if (['down', 'incompatible'].includes(check.status)) {
      items.push({id: `health:${name}`, variant: 'danger', icon: 'alert', title: `Health: ${name} ${check.status}`, description: `Kiểm tra phụ thuộc · ${check.duration_ms} ms`, code: check.error_code ?? undefined, action: 'Chi tiết', to: '/monitoring/health'});
    }
  }
  if (input.layer3 && input.layer3.integrity_failures > 0) {
    items.push({id: 'l3-integrity', variant: 'danger', icon: 'alert', title: `Layer 3: integrity_failures = ${input.layer3.integrity_failures}`, description: 'Có job lưu trữ lỗi toàn vẹn — cần resync', code: 'FAILED_INTEGRITY', action: 'Mở Đồng bộ', to: '/catalog/storage'});
  }
  for (const [store, state] of Object.entries(input.layer3?.store_health ?? {})) {
    if (state === 'DOWN' || state === 'DEGRADED') items.push({id: `store:${store}`, variant: state === 'DOWN' ? 'danger' : 'warning', icon: 'tri', title: `${store} ${state === 'DOWN' ? 'ngừng' : 'suy giảm'}`, description: 'Sức khỏe store Layer 3', code: state, action: 'Chi tiết', to: '/catalog/storage'});
    if (state === 'NOT_CONFIGURED') items.push({id: `store:${store}`, variant: 'neutral', icon: 'alert', title: `${store} chưa cấu hình`, description: 'Store Layer 3 không chạy trong tiến trình hiện tại', code: 'NOT_CONFIGURED', action: 'Chi tiết', to: '/catalog/storage'});
  }
  if ((input.openReviews ?? 0) > 0) {
    items.push({id: 'm08-open', variant: 'review', icon: 'clip', title: `${fmt(input.openReviews)} kết quả M06 cần duyệt trước khi manifest COMPLETE`, description: 'Hàng đợi review M08 · trạng thái OPEN', action: 'Mở Review', to: '/quality/review'});
  }
  const awaiting = input.dashboard?.approval_summary.awaiting_review ?? 0;
  if (awaiting > 0) {
    items.push({id: 'candidates', variant: 'review', icon: 'ok', title: `${fmt(awaiting)} candidate chờ duyệt phạm vi`, description: 'Layer 1 · duyệt trước khi publish manifest', action: 'Mở Duyệt', to: '/sources/approvals'});
  }
  for (const module of Object.values(input.capabilities?.module_statuses ?? {})) {
    if (!READY.has(module.runtime_status) && module.blocking_reason) {
      items.push({id: `module:${module.module_id}`, variant: 'warning', icon: 'tri', title: `${module.module_id} ${module.display_name ?? ''} chưa sẵn sàng`.trim(), description: module.required_action ?? `Runtime: ${module.runtime_status}`, code: module.blocking_reason, action: 'Chi tiết', to: '/monitoring/health'});
    }
  }
  const knowledge = knowledgeSummary(input.knowledge);
  if (knowledge && !knowledge.enabled) {
    items.push({id: 'l4-off', variant: 'neutral', icon: 'alert', title: 'Layer 4 runtime đang tắt', description: 'Truy vấn tri thức chưa khả dụng', code: 'L4_RUNTIME_DISABLED', action: 'Chi tiết', to: '/catalog/query'});
  }
  for (const name of knowledge?.enabled ? knowledge.missing : []) {
    items.push({id: `l4:${name}`, variant: 'neutral', icon: 'alert', title: `Năng lực Layer 4 ${name} chưa khả dụng`, description: 'Knowledge Query sẽ bỏ qua nhánh này', code: String(input.knowledge?.snapshot.capabilities[name]?.reason_code ?? 'NOT_AVAILABLE'), action: 'Chi tiết', to: '/monitoring/health'});
  }
  return items.sort((left, right) => ORDER[left.variant] - ORDER[right.variant]);
}

// ---- Activity -------------------------------------------------------------------------------
export function activityRows(page: AuditPage | undefined) {
  return (page?.items ?? []).slice(0, 10).map(item => ({
    id: item.audit_id,
    time: new Intl.DateTimeFormat('vi-VN', {hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false, timeZone: 'Asia/Ho_Chi_Minh'}).format(new Date(item.timestamp)),
    date: item.timestamp,
    action: item.action,
    outcome: item.outcome ?? null,
    layer: item.layer,
    resource: item.resource ?? null,
    correlation: item.correlation_id ?? null,
  }));
}

// ---- Quality gates per source (from the catalog) ---------------------------------------------
export function qualityGates(catalog: Catalog | undefined) {
  return (catalog?.items ?? []).map(scope => ({
    scope: scope.scope_key,
    name: scope.source_display_name ?? scope.scope_key.replace('run-lineage:', '').slice(0, 8),
    gate: scope.current?.gate ?? null,
    completeness: scope.current?.completeness ?? null,
  }));
}
