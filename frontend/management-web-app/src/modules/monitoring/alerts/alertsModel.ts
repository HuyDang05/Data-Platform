import type {ModuleStatuses} from '../../pipeline/overview/pipelineModel';
import type {Health, Layer3Status} from '../../../shared/api';
import type {RunStep} from '../../pipeline/run-detail/runDetailModel';
import type {ProcessingRun} from '../../pipeline/runs/processingRunsModel';
import {moduleCode} from '../../pipeline/runs/processingRunsModel';

// ---- model ------------------------------------------------------------------------------------
export type Severity = 'danger' | 'warning' | 'review' | 'neutral';
export const SEVERITY: Record<Severity, {label: string; icon: string; order: number; shape: 'square' | 'round'; dashed: boolean}> = {
  danger: {label: 'Nghiêm trọng', icon: 'alert', order: 0, shape: 'square', dashed: false},
  warning: {label: 'Cảnh báo', icon: 'tri', order: 1, shape: 'square', dashed: false},
  review: {label: 'Chờ người xử lý', icon: 'scan', order: 2, shape: 'round', dashed: false},
  neutral: {label: 'Chưa cấu hình', icon: 'minus', order: 3, shape: 'round', dashed: true},
};

export interface Resource {kind: string; value: string; chip: boolean}
export interface AlertItem {
  id: string; sev: Severity; title: string; code: string; module: string; resources: Resource[]; count: number;
  description: string; evidence: [string, string][]; action: {label: string; to: string}; correlationId?: string;
}

const chip = (kind: string, value: string): Resource => ({kind, value, chip: true});
const text = (kind: string, value: string): Resource => ({kind, value, chip: false});
const mod = (owner: string) => (owner.startsWith('L2-') ? moduleCode(owner) : owner);

export interface AlertInputs {
  runs: readonly ProcessingRun[];
  /** Steps of the failed current runs, keyed by run id. */
  steps: Readonly<Record<string, readonly RunStep[]>>;
  layer1Runs: readonly {run_id: string; source_id?: string; kind: string; state: string; created_at: string; terminal_code?: string | null; error_code?: string | null}[];
  sourceNames: ReadonlyMap<string, string>;
  health: Health | undefined;
  layer3: Layer3Status | undefined;
  capabilities: ModuleStatuses | undefined;
  knowledge: {runtime_enabled: boolean; snapshot: {capabilities: Record<string, Record<string, unknown>>}} | undefined;
  openReviews: number;
  quarantinedAssets: number;
  candidates: readonly {candidate_id: string; source_id: string; state: string; publication_blockers: string[]}[];
}

const FAILED_STEP = new Set(['FAILED']);
const READY_RUNTIME = new Set(['AVAILABLE', 'READY']);

function stepAlerts(run: ProcessingRun, steps: readonly RunStep[]): AlertItem[] {
  const groups = new Map<string, RunStep[]>();
  for (const step of steps) {
    if (!FAILED_STEP.has(step.state) && step.state !== 'RETRY_WAIT') continue;
    const key = `${step.state}|${step.safe_error_code ?? step.state}|${step.module_owner}`;
    groups.set(key, [...(groups.get(key) ?? []), step]);
  }
  const blocked = steps.filter(step => step.state === 'BLOCKED');
  const source = run.source_display_name ?? run.run_id.slice(0, 8);
  const items: AlertItem[] = [];
  for (const [key, list] of groups) {
    const [state, code, owner] = key.split('|') as [string, string, string];
    const first = list[0]!;
    items.push({
      id: `step:${run.run_id}:${key}`, sev: state === 'FAILED' ? 'danger' : 'warning',
      title: state === 'FAILED' ? `Bước ${mod(owner)} thất bại${list.length === 1 ? `: ${first.asset_display_name}` : ` (${list.length} bước)`}` : `Bước ${mod(owner)} chờ retry${list.length === 1 ? `: ${first.asset_display_name}` : ` (${list.length} bước)`}`,
      code, module: mod(owner), count: list.length,
      resources: [chip('step', first.step_run_id), text('asset', list.length === 1 ? first.asset_display_name : `${first.asset_display_name} +${list.length - 1}`)],
      description: first.safe_error_message && first.safe_error_message !== code ? first.safe_error_message : 'Backend không công bố mô tả chi tiết cho mã lỗi này.',
      evidence: [['run_id', run.run_id], ['node_key', first.node_key], ['state', state], ['attempt', String(first.attempt)], ['steps', String(list.length)]],
      action: {label: 'Xem run', to: `/pipeline/runs/${run.run_id}`}, correlationId: typeof run.correlation_id === 'string' ? run.correlation_id : undefined,
    });
  }
  if (blocked.length) {
    items.push({
      id: `blocked:${run.run_id}`, sev: 'warning', title: `${blocked.length} bước bị chặn bởi bước lỗi phía trước`, code: 'BLOCKED_BY_UPSTREAM_FAILURE', module: mod(blocked[0]!.module_owner), count: blocked.length,
      resources: [chip('run', run.run_id), text('source', source)],
      description: 'Các bước phía sau chưa chạy được vì bước phía trước đã lỗi hoặc bị cách ly.',
      evidence: [['run_id', run.run_id], ['state', 'BLOCKED'], ['blocked_steps', String(blocked.length)]],
      action: {label: 'Xem run', to: `/pipeline/runs/${run.run_id}`},
    });
  }
  if (!items.some(item => item.sev === 'danger')) {
    items.unshift({
      id: `run:${run.run_id}`, sev: 'danger', title: `Run ${source} kết thúc do lỗi`, code: 'RUN_FAILED', module: 'M01', count: 1,
      resources: [chip('run', run.run_id), text('source', source)],
      description: 'Attempt hiện hành đã kết thúc với trạng thái FAILED. Mở run để xem bước nào lỗi.',
      evidence: [['run_id', run.run_id], ['state', run.state], ['workflow_phase', run.workflow_phase ?? '—'], ['attempt', String(run.attempt_number)], ['deadline_at', run.deadline_at ?? '—']],
      action: {label: 'Xem run', to: `/pipeline/runs/${run.run_id}`}, correlationId: typeof run.correlation_id === 'string' ? run.correlation_id : undefined,
    });
  }
  return items;
}

/** Aggregate the status APIs into alerts (there is no alert store on the backend). */
export function buildAlerts(input: AlertInputs): AlertItem[] {
  const items: AlertItem[] = [];
  for (const run of input.runs.filter(item => item.is_latest_attempt && item.state === 'FAILED')) items.push(...stepAlerts(run, input.steps[run.run_id] ?? []));

  const latest = new Map<string, AlertInputs['layer1Runs'][number]>();
  for (const run of [...input.layer1Runs].sort((a, b) => a.created_at.localeCompare(b.created_at))) latest.set(`${run.source_id ?? ''}|${run.kind}`, run);
  for (const run of latest.values()) {
    if (run.state !== 'FAILED' && run.state !== 'PARTIAL') continue;
    const code = run.terminal_code ?? run.error_code ?? `${run.kind}_${run.state}`;
    const source = run.source_id ? (input.sourceNames.get(run.source_id) ?? run.source_id.slice(0, 8)) : 'không rõ';
    items.push({
      id: `l1:${run.run_id}`, sev: run.state === 'FAILED' ? 'danger' : 'warning', title: `${run.kind === 'VALIDATE' ? 'Validate' : run.kind === 'DISCOVER' ? 'Discovery' : run.kind} nguồn ${source} ${run.state === 'FAILED' ? 'thất bại' : 'hoàn tất một phần'}`,
      code, module: 'L1', count: 1, resources: [chip(`${run.kind.toLowerCase()} run`, run.run_id), text('source', source)],
      description: run.state === 'FAILED' ? 'Run Layer 1 mới nhất của nguồn này đã thất bại; chạy lại sau khi xử lý nguyên nhân.' : 'Run Layer 1 mới nhất hoàn tất một phần; một số asset bị bỏ qua.',
      evidence: [['kind', run.kind], ['state', run.state], ['run_id', run.run_id], ['created_at', run.created_at]],
      action: {label: 'Xem run L1', to: `/sources/runs/${run.run_id}`},
    });
  }

  if (input.quarantinedAssets > 0) {
    items.push({id: 'quarantined', sev: 'warning', title: `${input.quarantinedAssets} asset được cách ly an toàn`, code: 'QUARANTINED_ASSET', module: 'M03', count: input.quarantinedAssets, resources: [text('assets', String(input.quarantinedAssets))],
      description: 'Tệp không đọc được (ví dụ PDF mã hóa hoặc hỏng) nên được cách ly; các bước sau của asset này bị chặn.', evidence: [['quarantined_assets', String(input.quarantinedAssets)]], action: {label: 'Xem Processing Runs', to: '/pipeline/runs'}});
  }

  if (input.layer3) {
    const l3 = input.layer3;
    if (l3.integrity_failures > 0) {
      items.push({id: 'l3-integrity', sev: 'danger', title: `Layer 3 phát hiện lỗi toàn vẹn (integrity_failures = ${l3.integrity_failures})`, code: 'L3-INTEGRITY-FAILURE', module: 'L3', count: l3.integrity_failures, resources: [],
        description: 'Layer 3 báo bản ghi không khớp checksum với bản đã publish. Kiểm tra receipt ở màn Đồng bộ Layer 3.',
        evidence: [['integrity_failures', String(l3.integrity_failures)], ['queue_depth', String(l3.queue_depth)], ['retryable_jobs', String(l3.retryable_jobs)], ['publish_to_current_lag_ms', String(l3.publish_to_current_lag_ms ?? '—')]], action: {label: 'Xem Layer 3', to: '/catalog/storage'}});
    }
    for (const [store, state] of Object.entries(l3.store_health)) {
      if (state === 'UP') continue;
      const off = state === 'NOT_CONFIGURED';
      items.push({id: `l3-store:${store}:${state}`, sev: off ? 'neutral' : 'danger', title: off ? `${store} chưa cấu hình` : `${store} không khả dụng (${state})`, code: off ? 'NOT_CONFIGURED' : `L3_STORE_${state}`, module: 'L3', count: 1, resources: [text('store', store)],
        description: off ? 'Store chưa có binding trong tiến trình hiện tại; không phải thiếu code.' : 'Store Layer 3 báo trạng thái không bình thường.', evidence: [['store', store], ['state', state]], action: {label: off ? 'Chi tiết' : 'Xem Layer 3', to: off ? '/monitoring/health' : '/catalog/storage'}});
    }
    for (const code of l3.safe_error_codes) {
      items.push({id: `l3-code:${code}`, sev: 'warning', title: `Layer 3 báo mã ${code}`, code, module: 'L3', count: 1, resources: [], description: 'Mã lỗi an toàn do L3-M04 công bố.', evidence: [['safe_error_code', code]], action: {label: 'Xem Layer 3', to: '/catalog/storage'}});
    }
  }

  if (input.health) {
    for (const name of ['operational_database', 'migration', 'broker'] as const) {
      const check = input.health.checks[name];
      if (check.status === 'up' || check.status === 'compatible') continue;
      items.push({id: `health:${name}:${check.status}`, sev: 'danger', title: `${name} ${check.status}`, code: check.error_code ?? `HEALTH_${check.status.toUpperCase()}`, module: 'HLTH', count: 1, resources: [text('check', name)],
        description: 'Health API báo thành phần hạ tầng không đạt.', evidence: [['status', check.status], ['duration_ms', String(check.duration_ms)]], action: {label: 'Xem sức khỏe', to: '/monitoring/health'}, correlationId: input.health.correlation_id});
    }
  }

  for (const module of Object.values(input.capabilities ?? {})) {
    if (!module || READY_RUNTIME.has(module.runtime_status) || !module.blocking_reason) continue;
    const id = (module as {module_id?: string}).module_id ?? '';
    items.push({id: `l2-module:${id}:${module.runtime_status}`, sev: 'neutral', title: `${id} chưa sẵn sàng (${module.runtime_status})`, code: module.runtime_status, module: id ? mod(id) : 'L2', count: 1, resources: [text('module', id)],
      description: module.blocking_reason, evidence: [['runtime_status', module.runtime_status], ['blocking_reason', module.blocking_reason], ['required_action', module.required_action ?? '—']], action: {label: 'Chi tiết', to: '/monitoring/health'}});
  }

  if (input.knowledge) {
    if (!input.knowledge.runtime_enabled) {
      items.push({id: 'l4-disabled', sev: 'neutral', title: 'Layer 4 runtime đang tắt', code: 'L4_RUNTIME_DISABLED', module: 'L4', count: 1, resources: [], description: 'Truy vấn tri thức chưa khả dụng.', evidence: [['runtime_enabled', 'false']], action: {label: 'Chi tiết', to: '/monitoring/health'}});
    } else {
      for (const [name, cap] of Object.entries(input.knowledge.snapshot.capabilities)) {
        if (cap.state === 'AVAILABLE') continue;
        items.push({id: `l4-cap:${name}:${String(cap.state)}`, sev: 'neutral', title: `Năng lực Layer 4 ${name} chưa khả dụng`, code: String(cap.reason_code ?? 'NOT_AVAILABLE'), module: 'L4', count: 1, resources: [text('capability', name)],
          description: 'Knowledge Query sẽ bỏ qua nhánh này.', evidence: [['state', String(cap.state)], ['maturity', String(cap.maturity ?? '—')], ['reason_code', String(cap.reason_code ?? '—')]], action: {label: 'Chi tiết', to: '/monitoring/health'}});
      }
    }
  }

  for (const candidate of input.candidates) {
    if (!candidate.publication_blockers.includes('BUSINESS_OWNER_REQUIRED') || !['PENDING_APPROVAL', 'READY', 'APPROVED'].includes(candidate.state)) continue;
    const source = input.sourceNames.get(candidate.source_id) ?? candidate.source_id.slice(0, 8);
    items.push({id: `owner:${candidate.candidate_id}`, sev: 'warning', title: 'Candidate bị chặn publish: thiếu Business owner', code: 'BUSINESS_OWNER_REQUIRED', module: 'L1', count: 1, resources: [chip('candidate', candidate.candidate_id), text('source', source)],
      description: 'Nguồn chưa có Business owner nên không thể publish manifest.', evidence: [['state', candidate.state], ['publication_blockers', `[${candidate.publication_blockers.join(', ')}]`]], action: {label: 'Mở candidate', to: `/sources/approvals/${candidate.candidate_id}`}});
  }
  const pending = input.candidates.filter(candidate => candidate.state === 'PENDING_APPROVAL' || candidate.state === 'READY').length;
  if (pending > 0) items.push({id: 'candidates-pending', sev: 'review', title: `${pending} candidate chờ duyệt phạm vi`, code: 'CANDIDATE_PENDING', module: 'L1', count: pending, resources: [text('queue', 'candidates')], description: 'Candidate cần được duyệt trước khi publish manifest.', evidence: [['pending', String(pending)]], action: {label: 'Mở Duyệt & Publish', to: '/sources/approvals'}});
  if (input.openReviews > 0) items.push({id: 'review-backlog', sev: 'review', title: `${input.openReviews.toLocaleString('vi-VN')} kết quả chờ người duyệt`, code: 'REVIEW_BACKLOG', module: 'M08', count: input.openReviews, resources: [text('queue', 'M08 OPEN')], description: 'Kết quả cần người duyệt trước khi manifest chất lượng có thể hoàn tất.', evidence: [['open', String(input.openReviews)]], action: {label: 'Mở Review', to: '/quality/review'}});

  return items.sort((a, b) => SEVERITY[a.sev].order - SEVERITY[b.sev].order || b.count - a.count);
}

// ---- charts -----------------------------------------------------------------------------------
export function severityCounts(items: readonly AlertItem[]): Record<Severity, number> {
  const out: Record<Severity, number> = {danger: 0, warning: 0, review: 0, neutral: 0};
  for (const item of items) out[item.sev] += item.sev === 'review' ? item.count : 1;
  return out;
}
export function topCodes(items: readonly AlertItem[], limit = 10): {code: string; n: number; module: string}[] {
  const map = new Map<string, {code: string; n: number; module: string}>();
  for (const item of items.filter(entry => entry.sev !== 'review')) {
    const entry = map.get(item.code) ?? {code: item.code, n: 0, module: item.module};
    entry.n += item.count;
    map.set(item.code, entry);
  }
  return [...map.values()].sort((a, b) => b.n - a.n || a.code.localeCompare(b.code)).slice(0, limit);
}
export function byModule(items: readonly AlertItem[]): {module: string; n: number}[] {
  const map = new Map<string, number>();
  for (const item of items.filter(entry => entry.sev !== 'review')) map.set(item.module, (map.get(item.module) ?? 0) + item.count);
  return [...map.entries()].map(([module, n]) => ({module, n})).sort((a, b) => b.n - a.n);
}
export function donutGradient(parts: readonly {n: number; color: string}[]): string {
  const total = parts.reduce((sum, part) => sum + part.n, 0);
  if (total === 0) return 'var(--color-neutral-bg)';
  let acc = 0;
  const stops = parts.map(part => {
    const from = (acc / total) * 100;
    acc += part.n;
    const to = (acc / total) * 100;
    return `${part.color} ${from.toFixed(2)}% ${(to - 0.6).toFixed(2)}%, var(--color-surface) ${(to - 0.6).toFixed(2)}% ${to.toFixed(2)}%`;
  });
  return `conic-gradient(${stops.join(',')})`;
}
export interface CodeGroup {code: string; message: string; module: string; sev: Severity; n: number; items: AlertItem[]}
export function groupByCode(items: readonly AlertItem[]): CodeGroup[] {
  const map = new Map<string, CodeGroup>();
  for (const item of items.filter(entry => entry.sev !== 'review')) {
    const group = map.get(item.code) ?? {code: item.code, message: item.title, module: item.module, sev: item.sev, n: 0, items: []};
    group.n += item.count;
    group.items.push(item);
    if (SEVERITY[item.sev].order < SEVERITY[group.sev].order) group.sev = item.sev;
    map.set(item.code, group);
  }
  return [...map.values()].sort((a, b) => SEVERITY[a.sev].order - SEVERITY[b.sev].order || b.n - a.n);
}

// ---- observation history (browser only) ---------------------------------------------------------
export interface Seen {first: number; last: number; sev: Severity; title: string; code: string; module: string}
export interface History {seen: Record<string, Seen>; hidden: Record<string, number>}
export const EMPTY_HISTORY: History = {seen: {}, hidden: {}};
export const RESOLVED_TTL_MS = 24 * 3600_000;
export const HIDE_MS = 3600_000;
const KEY = 'dp.control-plane.alerts.v1';

export function loadHistory(): History {
  try {
    const value: unknown = JSON.parse(globalThis.localStorage?.getItem(KEY) ?? 'null');
    if (value && typeof value === 'object' && 'seen' in value && 'hidden' in value) return value as History;
  } catch {
    // Storage blocked or corrupt: start empty.
  }
  return EMPTY_HISTORY;
}
export function saveHistory(history: History) {
  try {
    globalThis.localStorage?.setItem(KEY, JSON.stringify(history));
  } catch {
    // Storage blocked: history stays in memory for this tab.
  }
}

/** Record this observation: alerts present are (re)stamped, absent ones keep their last-seen time and expire after 24 h. */
export function observe(history: History, alerts: readonly AlertItem[], now: number): History {
  const seen: Record<string, Seen> = {};
  for (const [id, entry] of Object.entries(history.seen)) if (now - entry.last <= RESOLVED_TTL_MS) seen[id] = entry;
  for (const alert of alerts) {
    const previous = seen[alert.id];
    seen[alert.id] = {first: previous?.first ?? now, last: now, sev: alert.sev, title: alert.title, code: alert.code, module: alert.module};
  }
  const hidden: Record<string, number> = {};
  for (const [id, until] of Object.entries(history.hidden)) if (until > now) hidden[id] = until;
  return {seen, hidden};
}
export const hideAlert = (history: History, id: string, now: number): History => ({...history, hidden: {...history.hidden, [id]: now + HIDE_MS}});
export const isHidden = (history: History, id: string, now: number) => (history.hidden[id] ?? 0) > now;

export interface ResolvedRow {id: string; sev: Severity; title: string; code: string; module: string; note: string}
export function resolvedRows(history: History, alerts: readonly AlertItem[], now: number, time: (ms: number) => string): ResolvedRow[] {
  const current = new Set(alerts.map(alert => alert.id));
  const rows: ResolvedRow[] = [];
  for (const [id, entry] of Object.entries(history.seen)) {
    const hidden = isHidden(history, id, now);
    if (current.has(id) && !hidden) continue;
    rows.push({id, sev: entry.sev, title: entry.title, code: entry.code, module: entry.module, note: hidden ? 'Đã ẩn 1 giờ' : `Hết xuất hiện lúc ${time(entry.last)}`});
  }
  return rows.sort((a, b) => (history.seen[b.id]?.last ?? 0) - (history.seen[a.id]?.last ?? 0));
}
