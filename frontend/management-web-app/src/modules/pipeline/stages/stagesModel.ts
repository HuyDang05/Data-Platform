import {z} from 'zod';
import {apiGet, routes, type SessionIdentity} from '../../../shared/api';
import {POLL, POLLING_DEFAULTS} from '../../../shared/api/polling';

const nullable = z.string().nullable().optional();
const count = z.record(z.string(), z.number()).default({});

// ---- stages --------------------------------------------------------------------------------
export type StageKey = 'm05' | 'm06' | 'm07' | 'm08';
export interface StageMeta {key: StageKey; n: 1 | 2 | 3 | 4; name: string; code: string; actionLabel: string; subtitle: string; impact: (ctx: {model: boolean; dense: boolean}) => string; lock: string; unit: string}
export const STAGES: readonly StageMeta[] = [
  {key: 'm05', n: 1, name: 'Entity Resolution', code: 'M05', actionLabel: 'Entity Resolution', subtitle: 'readiness theo run · cần ≥ 2 nguồn', unit: 'record/phút', lock: '',
    impact: () => 'Liên kết chéo thực thể giữa các nguồn đã chọn trong một lượt; tạo ứng viên và yêu cầu review cho thực thể chưa chắc chắn.'},
  {key: 'm06', n: 2, name: 'Làm giàu ngữ nghĩa', code: 'M06', actionLabel: 'Làm giàu ngữ nghĩa', subtitle: 'readiness theo run · bindings đã duyệt', unit: 'artifact/phút', lock: 'Cần hoàn tất Entity Resolution (M05) trước.',
    impact: ({model}) => `Làm giàu ngữ nghĩa cho kết quả thực thể bằng quy tắc${model ? ' và Gemini hỗ trợ' : ' (RULE_ONLY)'}; kết quả cần review sẽ chuyển sang Review Workspace.`},
  {key: 'm07', n: 3, name: 'Chunking & Embedding', code: 'M07', actionLabel: 'Chunking & Embedding', subtitle: 'chỉ tài liệu · policy và profile', unit: 'chunk/phút', lock: 'Cần hoàn tất Làm giàu ngữ nghĩa (M06) cho tài liệu trước.',
    impact: ({dense}) => `Cắt tài liệu thành chunk theo policy, rồi (nút bên cạnh) xây chỉ mục BM25${dense ? ' và dense' : ''}.`},
  {key: 'm08', n: 4, name: 'Kiểm định chất lượng', code: 'M08', actionLabel: 'Kiểm định chất lượng', subtitle: 'unit_kind · đầu vào từng module', unit: 'rule/phút', lock: 'Cần hoàn tất Chunking & Embedding (M07) cho tài liệu, hoặc M06 cho bản ghi, trước.',
    impact: () => 'Chấm 18 rule chất lượng trên toàn bộ đầu vào và phát hành manifest chất lượng về Layer 3.'},
];
export const stageMeta = (key: StageKey): StageMeta => STAGES.find(stage => stage.key === key)!;

// ---- schemas ---------------------------------------------------------------------------------
const stepCounts = z.looseObject({steps: z.number().default(0), succeeded: z.number().default(0), running: z.number().default(0), queued: z.number().default(0), not_started: z.number().optional(), failed: z.number().default(0)});
const stepItem = z.looseObject({
  step_run_id: z.string().optional(), asset_display_name: z.string().default(''), state: z.string().default(''),
  error_code: nullable, error_message: nullable,
});
const progressRun = z.looseObject({
  run_id: z.string(), source_display_name: nullable, percent: z.number().default(0),
  running_steps: z.array(stepItem).default([]), failed_steps: z.array(stepItem).default([]), steps: z.array(stepItem).default([]),
  estimate: z.looseObject({queued_behind_other_sources: z.boolean().optional()}).optional(),
});
const modelSchema = z.looseObject({
  status: z.string().default('DISABLED'), provider: nullable, model: nullable, mode: z.string().default('RULE_ONLY'),
  requests_per_minute: z.number().optional(), daily_request_limit: z.number().optional(), max_calls_per_step: z.number().optional(),
  usage: z.record(z.string(), z.number()).optional(),
});
export type ModelInfo = z.infer<typeof modelSchema>;

export const progressSchema = z.looseObject({
  state: z.string(), percent: z.number().default(0), steps: stepCounts.default({steps: 0, succeeded: 0, running: 0, queued: 0, failed: 0}),
  totals: z.record(z.string(), z.number().nullable()).default({}),
  workload_total: z.number().optional(),
  estimate: z.looseObject({remaining_seconds: z.number().nullable().optional(), records_per_minute: z.number().optional()}).optional(),
  artifacts_by_kind: count, artifacts_by_disposition: count, artifacts_by_tier: count,
  model: modelSchema.optional(),
  embedding_sets: z.record(z.string(), z.looseObject({embedding_set_id: z.string().optional(), vector_count: z.number().default(0), dimension: z.number().default(0), sealed_at: nullable})).default({}),
  runs: z.array(progressRun).default([]),
});
export type StageProgress = z.infer<typeof progressSchema>;

const evaluation = z.looseObject({gate: z.string(), content_score_bp: z.number().nullable().optional(), report_id: z.string().optional()});
const quality = z.looseObject({state: z.string(), phase: z.string().default(''), percent: z.number().default(0), done: z.number().nullable().optional(), total: z.number().nullable().optional(), elapsed_seconds: z.number().default(0), gate: nullable, error: nullable});
export const readinessItemSchema = z.looseObject({
  run_id: z.string(), source_id: nullable, source_display_name: nullable, run_state: z.string().default(''),
  ready: z.boolean().default(false), blocking_reason: nullable, start_mode: nullable, can_refresh_m05: z.boolean().optional(),
  m04_total: z.number().optional(), m04_succeeded: z.number().optional(), m04_failed: z.number().optional(), m05_total: z.number().optional(), m05_started: z.number().optional(), m05_succeeded: z.number().optional(), resumable: z.boolean().optional(),
  m06_total: z.number().optional(), m06_pending: z.number().optional(), m06_succeeded: z.number().optional(),
  documents: z.number().optional(), m07_total: z.number().optional(), m07_succeeded: z.number().optional(),
  unit_kind: nullable, record_collections: z.number().optional(), inputs: z.record(z.string(), z.looseObject({total: z.number(), succeeded: z.number()})).optional(), m08_state: nullable,
  evaluation: evaluation.nullable().optional(), progress: quality.nullable().optional(),
});
export type ReadinessItem = z.infer<typeof readinessItemSchema>;
const binding = z.looseObject({kind: z.string(), object_id: z.string(), version: z.number(), checksum: z.string().default(''), state: z.string().default(''), current: z.boolean().default(false)});
export const readinessSchema = z.looseObject({
  items: z.array(readinessItemSchema).default([]), minimum_sources: z.number().optional(), ready_sources: z.number().optional(), ready_runs: z.number().optional(),
  available: z.boolean().optional(), model: modelSchema.optional(), bindings: z.array(binding).default([]),
  policy: z.looseObject({policy_id: z.string(), version: z.number(), checksum: z.string().default(''), input_mode: z.string().default(''), asset_scope: z.string().default(''), tokenizer: nullable,
    chunk: z.looseObject({min_tokens: z.number(), target_tokens: z.number(), hard_max_tokens: z.number(), overlap_tokens: z.number()}).nullable().optional(), masking: z.array(z.string()).default([])}).nullable().optional(),
  profiles: z.looseObject({lexical: z.looseObject({execution_kind: z.string().default(''), tokenizer: nullable, ready: z.boolean().default(false)}), dense: z.looseObject({ready: z.boolean().default(false), reason: nullable, dimension: z.number().optional(), device: nullable, dtype: nullable, loaded: z.boolean().optional(), model_id: nullable}).nullable()}).nullable().optional(),
  bundle: z.looseObject({bundle_id: z.string(), checksum: z.string().default(''), rules: z.array(z.unknown()).default([]), thresholds: z.looseObject({fail_below_bp: z.number(), pass_from_bp: z.number()})}).nullable().optional(),
});
export type StageReadiness = z.infer<typeof readinessSchema>;

export const startReceiptSchema = z.looseObject({run_ids: z.array(z.string()).optional(), dispatched_steps: z.number().optional(), outcome: z.string().optional()});
export const buildIndexSchema = z.looseObject({chunks: z.number().optional(), chunk_sets: z.number().optional(), dense_configured: z.boolean().optional()});

// ---- routes / queries ------------------------------------------------------------------------
const READINESS = {m05: routes.entityResolutionReadiness, m06: routes.semanticReadiness, m07: routes.chunkingReadiness, m08: routes.qualityReadiness} as const;
const PROGRESS = {m05: routes.entityResolutionProgress, m06: routes.semanticProgress, m07: routes.chunkingProgress} as const;
export const START_ROUTE = {m05: routes.entityResolutionStart, m06: routes.semanticStart, m07: routes.chunkingStart, m08: routes.qualityStart} as const;
export const BUILD_INDEX_ROUTE = routes.chunkingBuildIndex;
const scopeOf = (session: SessionIdentity) => [session.organizationId, session.roles.join(',')] as const;

export const stageQueries = {
  readiness: (session: SessionIdentity, key: StageKey) => ({
    queryKey: ['pipeline', 'stage-readiness', key, ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(READINESS[key], {schema: readinessSchema, signal}),
    refetchInterval: POLL.running,
    ...POLLING_DEFAULTS,
  }),
  progress: (session: SessionIdentity, key: Exclude<StageKey, 'm08'>) => ({
    queryKey: ['pipeline', 'stage-progress', key, ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(PROGRESS[key], {schema: progressSchema, signal}),
    refetchInterval: POLL.stageProgress,
    ...POLLING_DEFAULTS,
  }),
};

// ---- readiness table ---------------------------------------------------------------------------
export interface Cell {text?: string; badge?: {code: string; label: string}; mono: boolean}
export interface ReadinessRow {runId: string; source: string; ready: boolean; reason: string; cells: Cell[]}
export interface Table {heads: string[]; rows: ReadinessRow[]}
const t = (text: string, mono = true): Cell => ({text, mono});
const frac = (a: number | undefined, b: number | undefined) => `${a ?? 0}/${b ?? 0}`;
const GATE_LABEL: Record<string, string> = {PASS: 'PASS', REVIEW_REQUIRED: 'REVIEW_REQUIRED', FAIL: 'FAIL'};
const pct = (bp: number | null | undefined) => (bp == null ? '' : ` · ${(bp / 100).toFixed(2).replace('.', ',')}%`);

export function tableOf(key: StageKey, data: StageReadiness | undefined, reasons: Record<string, string>): Table {
  const items = data?.items ?? [];
  const describe = (item: ReadinessItem) => (item.ready ? '—' : item.blocking_reason ? (reasons[item.blocking_reason] ?? item.blocking_reason) : 'Chưa đủ điều kiện');
  const build = (heads: string[], cells: (item: ReadinessItem) => Cell[]): Table => ({
    heads,
    rows: items.map(item => ({runId: item.run_id, source: item.source_display_name ?? item.source_id ?? item.run_id.slice(0, 8), ready: item.ready, reason: describe(item), cells: cells(item)})),
  });
  const state = (item: ReadinessItem): Cell => ({badge: {code: item.run_state, label: item.run_state}, mono: false});
  if (key === 'm05') return build(['run_state', 'M04 xong/tổng', 'M04 lỗi', 'M05 bắt đầu/tổng', 'Resumable'], item => [state(item), t(frac(item.m04_succeeded, item.m04_total)), t(String(item.m04_failed ?? 0)), t(frac(item.m05_started, item.m05_total)), t(item.resumable ? 'Có' : 'Không', false)]);
  if (key === 'm06') return build(['run_state', 'M05 xong/tổng', 'M06 chờ/xong', 'start_mode'], item => [state(item), t(frac(item.m05_succeeded, item.m05_total)), t(`${item.m06_pending ?? 0}/${item.m06_succeeded ?? 0}`), t(item.start_mode ?? '—')]);
  if (key === 'm07') return build(['run_state', 'Tài liệu', 'M06 xong/tổng', 'M07 xong/tổng', 'start_mode'], item => [state(item), t(String(item.documents ?? 0)), t(frac(item.m06_succeeded, item.m06_total)), t(frac(item.m07_succeeded, item.m07_total)), t(item.start_mode ?? '—')]);
  return build(['run_state', 'unit_kind', 'Tài liệu / collection', 'Đầu vào module', 'm08_state', 'start_mode', 'Đánh giá gần nhất'], item => [
    state(item), t(item.unit_kind ?? '—'), t(`${item.documents ?? '—'} / ${item.record_collections ?? '—'}`),
    t(Object.entries(item.inputs ?? {}).map(([module, value]) => `${module.replace(/^L2-/, '')} ${value.succeeded}/${value.total}`).join(' · ') || '—', false),
    t(item.m08_state ?? 'NOT_STARTED'), t(item.start_mode ?? '—'),
    item.evaluation ? {badge: {code: item.evaluation.gate === 'PASS' ? 'SUCCEEDED' : item.evaluation.gate === 'FAIL' ? 'FAILED' : 'REVIEW_REQUIRED', label: `${GATE_LABEL[item.evaluation.gate] ?? item.evaluation.gate}${pct(item.evaluation.content_score_bp)}`}, mono: false} : t('—'),
  ]);
}

export const readyRuns = (data: StageReadiness | undefined) => (data?.items ?? []).filter(item => item.ready);
export const minimumSelection = (key: StageKey, data: StageReadiness | undefined) => (key === 'm05' ? Math.max(2, data?.minimum_sources ?? 2) : 1);

// ---- stage state / locking ------------------------------------------------------------------------
export type StageState = 'LOCKED' | 'RUNNING' | 'DONE' | 'FAILED' | 'READY' | 'IDLE' | 'OFF';
export interface StageSnapshot {key: StageKey; state: StageState; percent: number; ready: number; sub: string; failure?: {code: string} | null}

/** Normalised progress of one stage; M08 has no progress route, its runs carry `progress` in the readiness items. */
export function progressOf(key: StageKey, progress: StageProgress | undefined, readiness: StageReadiness | undefined): {state: string; percent: number; counts: {steps: number; succeeded: number; running: number; queued: number; failed: number}} | null {
  if (key !== 'm08') {
    if (!progress) return null;
    const c = progress.steps;
    return {state: progress.state, percent: progress.percent, counts: {steps: c.steps, succeeded: c.succeeded, running: c.running, queued: c.queued, failed: c.failed}};
  }
  const live = (readiness?.items ?? []).map(item => item.progress).filter((item): item is NonNullable<ReadinessItem['progress']> => Boolean(item));
  if (live.length === 0) return null;
  const running = live.filter(item => item.state === 'RUNNING').length;
  const failed = live.filter(item => item.state === 'FAILED').length;
  const succeeded = live.filter(item => item.state === 'SUCCEEDED').length;
  const percent = live.reduce((total, item) => total + item.percent, 0) / live.length;
  return {state: failed ? (running ? 'RUNNING_WITH_FAILURES' : 'FAILED') : running ? 'RUNNING' : 'SUCCEEDED', percent, counts: {steps: live.length, succeeded, running, queued: 0, failed}};
}

export function snapshotOf(meta: StageMeta, previous: StageSnapshot | null, progress: ReturnType<typeof progressOf>, readiness: StageReadiness | undefined, error: boolean): StageSnapshot {
  const ready = readyRuns(readiness).length;
  const base = {key: meta.key, percent: progress?.percent ?? 0, ready};
  if (error) return {...base, state: 'OFF', sub: 'Chưa cấu hình trong tiến trình hiện tại'};
  const state = progress?.state;
  if (state === 'RUNNING' || state === 'RUNNING_WITH_FAILURES') return {...base, state: 'RUNNING', sub: `${Math.round(base.percent)}% · đang chạy`};
  if (state === 'FAILED') return {...base, state: 'FAILED', sub: 'Có bước lỗi — xem phần tiến độ'};
  if (state === 'SUCCEEDED') return {...base, state: 'DONE', sub: 'Đã hoàn tất — có thể chạy lại'};
  const previousDone = previous === null || previous.state === 'DONE' || previous.state === 'RUNNING';
  if (!previousDone && ready === 0) return {...base, state: 'LOCKED', sub: meta.lock};
  return {...base, state: ready > 0 ? 'READY' : 'IDLE', sub: ready > 0 ? 'Đủ điều kiện để bắt đầu' : 'Chưa có run sẵn sàng'};
}

export const TAB_BADGE: Record<StageState, {code: string; label: string}> = {
  LOCKED: {code: 'NOT_CONFIGURED', label: 'Bị khóa'}, RUNNING: {code: 'RUNNING', label: 'Đang chạy'}, DONE: {code: 'SUCCEEDED', label: 'Hoàn tất'},
  FAILED: {code: 'FAILED', label: 'Có lỗi'}, READY: {code: 'PENDING', label: 'Sẵn sàng'}, IDLE: {code: 'NOT_STARTED', label: 'Chưa sẵn sàng'}, OFF: {code: 'NOT_CONFIGURED', label: 'Chưa bật'},
};

// ---- progress panel ---------------------------------------------------------------------------------
export interface RunProgress {runId: string; source: string; percent: number; note: string; running: string[]; failed: {code: string; message: string}[]}
export function runProgressOf(key: StageKey, progress: StageProgress | undefined, readiness: StageReadiness | undefined, selected: ReadonlySet<string>): RunProgress[] {
  if (key === 'm08') {
    return (readiness?.items ?? []).filter(item => item.progress).map(item => ({runId: item.run_id, source: item.source_display_name ?? item.run_id.slice(0, 8), percent: item.progress!.percent, note: item.progress!.state === 'SUCCEEDED' ? 'hoàn tất' : item.progress!.state === 'FAILED' ? 'lỗi' : 'đang chạy', running: item.progress!.state === 'RUNNING' ? [`M08 · ${item.progress!.phase}`] : [], failed: item.progress!.error ? [{code: 'M08', message: item.progress!.error}] : []}));
  }
  return (progress?.runs ?? []).filter(run => selected.size === 0 || selected.has(run.run_id) || run.percent > 0).map(run => {
    const running = (run.running_steps.length ? run.running_steps : run.steps.filter(step => step.state === 'RUNNING')).map(step => `${key.toUpperCase()} · ${step.asset_display_name}`);
    const failed = (run.failed_steps.length ? run.failed_steps : run.steps.filter(step => step.state === 'FAILED' || step.state === 'QUARANTINED' || step.state === 'BLOCKED')).map(step => ({code: step.error_code ?? step.state, message: step.error_message ?? step.asset_display_name}));
    return {runId: run.run_id, source: run.source_display_name ?? run.run_id.slice(0, 8), percent: run.percent, note: run.estimate?.queued_behind_other_sources ? 'xếp hàng sau nguồn khác' : run.percent >= 100 ? 'hoàn tất' : run.percent > 0 ? 'đang chạy' : 'chờ', running, failed};
  });
}

export const M08_PHASES: readonly [string, string][] = [
  ['READ_RUN', 'Đọc run'], ['READ_M07', 'Đọc chunk'], ['READ_M06', 'Đọc kết quả ngữ nghĩa'], ['READ_M06_BODIES', 'Đọc nội dung kết quả'], ['READ_M05', 'Đọc thực thể'],
  ['READ_M04', 'Đọc dữ liệu chuẩn hóa'], ['INTAKE', 'Tiếp nhận review'], ['EVALUATE', 'Chấm 18 rule'], ['PUBLISH', 'Phát hành manifest'],
];
/** Index of the current M08 phase (9 = all done) across the running runs; null when no run reports progress. */
export function m08PhaseIndex(readiness: StageReadiness | undefined): number | null {
  const live = (readiness?.items ?? []).map(item => item.progress).filter((item): item is NonNullable<ReadinessItem['progress']> => Boolean(item));
  if (live.length === 0) return null;
  if (live.every(item => item.state === 'SUCCEEDED')) return M08_PHASES.length;
  const running = live.find(item => item.state === 'RUNNING') ?? live[0]!;
  const index = M08_PHASES.findIndex(([code]) => code === running.phase);
  return index < 0 ? 0 : index;
}

export function formatDuration(seconds: number | null | undefined): string {
  if (seconds == null) return '—';
  const whole = Math.max(0, Math.round(seconds));
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, '0')}`;
}

export function distribution(values: Record<string, number>): {key: string; n: number; width: number}[] {
  const entries = Object.entries(values).filter(([, n]) => n > 0).sort((a, b) => b[1] - a[1]);
  const max = entries[0]?.[1] ?? 1;
  return entries.map(([key, n]) => ({key, n, width: Math.round(n / max * 100)}));
}

export function describeStartFailure(code: string, status: number | null, reasons: Record<string, string>): string {
  if (status === 403 || code === 'MANAGEMENT_FORBIDDEN') return 'Phiên hiện tại không có quyền OPERATOR.';
  if (reasons[code]) return reasons[code]!;
  return `Backend từ chối lệnh (${code}${status ? ` · HTTP ${status}` : ''}).`;
}
