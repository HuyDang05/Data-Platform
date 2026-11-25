import {z} from 'zod';
import {apiGet, routes, type SessionIdentity} from '../../../shared/api';
import {POLL, POLLING_DEFAULTS} from '../../../shared/api/polling';

const nullableString = z.string().nullable().optional();

export const processingRunSchema = z.looseObject({
  run_id: z.string(),
  root_run_id: z.string(),
  replay_of_run_id: nullableString,
  state: z.string(),
  workflow_phase: z.string().optional(),
  completion_label: nullableString,
  attempt_number: z.number().default(1),
  is_latest_attempt: z.boolean().default(true),
  source_id: nullableString,
  source_display_name: nullableString,
  manifest_id: nullableString,
  manifest_version: z.number().nullable().optional(),
  policy_id: nullableString,
  policy_version: nullableString,
  deadline_at: nullableString,
  step_counts: z.record(z.string(), z.number()).default({}),
  current_modules: z.array(z.string()).default([]),
  asset_count: z.number().default(0),
  completed_assets: z.number().default(0),
  failed_assets: z.number().default(0),
  in_progress_assets: z.number().default(0),
});
export type ProcessingRun = z.infer<typeof processingRunSchema>;
export const processingRunPageSchema = z.looseObject({items: z.array(processingRunSchema)});

export const controlReceiptSchema = z.looseObject({run_id: z.string().optional(), state: z.string().optional(), restart_mode: z.string().nullable().optional()});
export const deleteReceiptSchema = z.looseObject({deleted_attempts: z.number().optional(), root_run_id: z.string().optional()});

export const processingQueries = {
  list: (session: SessionIdentity) => ({
    queryKey: ['pipeline', 'runs-all', session.organizationId, session.roles.join(',')],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.layer2Runs, {schema: processingRunPageSchema, query: {page_size: 200}, signal}),
    refetchInterval: POLL.running,
    ...POLLING_DEFAULTS,
  }),
};

// ---- lineages ----------------------------------------------------------------------------
export interface Lineage {rootRunId: string; latest: ProcessingRun; attempts: ProcessingRun[]}

/** One lineage per root_run_id; attempts ascending, latest = the backend-flagged current attempt. */
export function groupLineages(runs: readonly ProcessingRun[]): Lineage[] {
  const groups = new Map<string, ProcessingRun[]>();
  for (const run of runs) groups.set(run.root_run_id, [...(groups.get(run.root_run_id) ?? []), run]);
  return [...groups.entries()].map(([rootRunId, list]) => {
    const attempts = [...list].sort((a, b) => a.attempt_number - b.attempt_number);
    return {rootRunId, attempts, latest: attempts.find(item => item.is_latest_attempt) ?? attempts[attempts.length - 1]!};
  });
}

// ---- states ------------------------------------------------------------------------------
export const LIVE_STATES = new Set(['PLANNED', 'RUNNING', 'PAUSE_REQUESTED', 'PAUSED', 'CANCEL_REQUESTED']);
export const isLive = (state: string) => LIVE_STATES.has(state);
export const canCancel = (run: ProcessingRun) => isLive(run.state) && run.state !== 'CANCEL_REQUESTED';
export const canRetry = (run: ProcessingRun) => run.state === 'FAILED' || run.state === 'CANCELLED';
export const canRestart = (run: ProcessingRun) => !isLive(run.state);

export const STATE_LABEL: Record<string, string> = {
  PLANNED: 'Xếp hàng', RUNNING: 'Đang chạy', PAUSE_REQUESTED: 'Đang tạm dừng', PAUSED: 'Tạm dừng', CANCEL_REQUESTED: 'Đang hủy',
  SUCCEEDED: 'Thành công', FAILED: 'Thất bại', CANCELLED: 'Đã hủy', QUARANTINED: 'Cách ly',
};
export const stateLabel = (state: string) => STATE_LABEL[state] ?? state;

export type StateFilter = 'ALL' | 'LIVE' | 'SUCCEEDED' | 'FAILED' | 'CANCELLED';
export const STATE_FILTERS: {key: StateFilter; label: string}[] = [
  {key: 'ALL', label: 'Tất cả'}, {key: 'LIVE', label: 'Đang chạy'}, {key: 'SUCCEEDED', label: 'Thành công'}, {key: 'FAILED', label: 'Thất bại'}, {key: 'CANCELLED', label: 'Đã hủy'},
];
export function matchesState(state: string, filter: StateFilter): boolean {
  if (filter === 'ALL') return true;
  if (filter === 'LIVE') return state === 'PLANNED' || state === 'RUNNING' || state === 'PAUSE_REQUESTED' || state === 'PAUSED';
  if (filter === 'FAILED') return state === 'FAILED' || state === 'QUARANTINED';
  if (filter === 'CANCELLED') return state === 'CANCELLED' || state === 'CANCEL_REQUESTED';
  return state === 'SUCCEEDED';
}

export const PHASES = ['SOURCE_PROCESSING', 'READY_FOR_ENTITY_RESOLUTION', 'ENTITY_RESOLUTION'] as const;
export const PHASE_TONE: Record<string, 'running' | 'review' | 'success'> = {SOURCE_PROCESSING: 'running', READY_FOR_ENTITY_RESOLUTION: 'review', ENTITY_RESOLUTION: 'success'};

export interface RunFilter {query: string; state: StateFilter; phases: readonly string[]}
export const NO_FILTER: RunFilter = {query: '', state: 'ALL', phases: []};

export function filterLineages(lineages: readonly Lineage[], filter: RunFilter): Lineage[] {
  const query = filter.query.trim().toLowerCase();
  return lineages.filter(({latest, attempts}) => {
    if (!matchesState(latest.state, filter.state)) return false;
    if (filter.phases.length && !filter.phases.includes(latest.workflow_phase ?? 'SOURCE_PROCESSING')) return false;
    if (!query) return true;
    const haystack = [latest.source_display_name, latest.manifest_id, latest.manifest_version ? `v${latest.manifest_version}` : '', ...attempts.map(item => item.run_id)].join(' ').toLowerCase();
    return haystack.includes(query);
  });
}

export function stateCount(lineages: readonly Lineage[], filter: StateFilter): number {
  return lineages.filter(item => matchesState(item.latest.state, filter)).length;
}

// ---- step bar / assets / deadline ---------------------------------------------------------
export interface StepBuckets {done: number; running: number; failed: number; pending: number}
const RUNNING_STEPS = new Set(['READY', 'DISPATCHED', 'RUNNING', 'RETRY_WAIT']);
const FAILED_STEPS = new Set(['FAILED', 'QUARANTINED', 'BLOCKED', 'CANCELLED']);
export function stepBuckets(counts: Record<string, number>): StepBuckets {
  const out = {done: 0, running: 0, failed: 0, pending: 0};
  for (const [state, n] of Object.entries(counts)) {
    if (state === 'SUCCEEDED' || state === 'SKIPPED') out.done += n;
    else if (RUNNING_STEPS.has(state)) out.running += n;
    else if (FAILED_STEPS.has(state)) out.failed += n;
    else out.pending += n;
  }
  return out;
}
export const stepTotal = (buckets: StepBuckets) => buckets.done + buckets.running + buckets.failed + buckets.pending;
export const stepAria = (b: StepBuckets) => `${b.done} bước hoàn tất, ${b.running} đang chạy, ${b.failed} lỗi, ${b.pending} chờ`;

export const moduleCode = (module: string) => module.replace(/^L2-/, '');
export const monogram = (name: string | null | undefined) => (name ?? '?').split(/[\s_-]+/).filter(Boolean).slice(0, 2).map(part => part[0]!.toUpperCase()).join('') || '?';
export const policyText = (run: ProcessingRun) => (run.policy_id ? `${run.policy_id}${run.policy_version ? `@${run.policy_version}` : ''}` : '—');

/** Remaining time for a live run; the deadline of a finished run no longer matters. */
export function deadlineText(run: ProcessingRun, now: number): {text: string; overdue: boolean} {
  if (!run.deadline_at || !isLive(run.state)) return {text: '—', overdue: false};
  const diff = Date.parse(run.deadline_at) - now;
  if (Number.isNaN(diff)) return {text: '—', overdue: false};
  const minutes = Math.round(Math.abs(diff) / 60000);
  const span = minutes < 60 ? `${minutes} phút` : minutes < 1440 ? `${Math.round(minutes / 60)} giờ` : `${Math.round(minutes / 1440)} ngày`;
  return diff < 0 ? {text: `quá hạn ${span}`, overdue: true} : {text: `còn ${span}`, overdue: false};
}

// ---- commands ------------------------------------------------------------------------------
export type RunCommand = 'cancel' | 'retry' | 'restart' | 'delete';
export function describeCommandFailure(code: string, status: number | null): string {
  if (status === 403 || code === 'MANAGEMENT_FORBIDDEN') return 'Phiên hiện tại không có quyền OPERATOR.';
  if (status === 404) return 'Không tìm thấy run — có thể lineage đã bị xóa.';
  if (status === 409) return 'Run đã thay đổi trạng thái; tải lại danh sách rồi thử lại.';
  return `Backend từ chối lệnh (${code}${status ? ` · HTTP ${status}` : ''}).`;
}
