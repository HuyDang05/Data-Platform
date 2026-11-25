import {z} from 'zod';
import {apiGet, routes, type SessionIdentity} from '../../../shared/api';
import {POLL, POLLING_DEFAULTS} from '../../../shared/api/polling';

export {failureOf, type CardFailure} from '../../../shared/api/failure';
export {fmt} from '../../../shared/format';

export const runItemSchema = z.looseObject({
  run_id: z.string(),
  state: z.string(),
  is_latest_attempt: z.boolean().default(true),
  source_display_name: z.string().nullable().optional(),
  attempt_number: z.number().optional(),
  policy_id: z.string().nullable().optional(),
  policy_version: z.string().nullable().optional(),
  manifest_version: z.number().nullable().optional(),
  started_at: z.string().nullable().optional(),
});
export const runPageSchema = z.looseObject({items: z.array(runItemSchema)});
export type PipelineRun = z.infer<typeof runItemSchema>;

export const stepItemSchema = z.looseObject({
  module_owner: z.string(),
  asset_id: z.string(),
  state: z.string(),
  activation_mode: z.string().optional(),
});
export const stepPageSchema = z.looseObject({items: z.array(stepItemSchema), next_cursor: z.string().nullable().optional()});
export type PipelineStep = z.infer<typeof stepItemSchema>;

const scopeOf = (session: SessionIdentity) => [session.organizationId, session.roles.join(',')] as const;

export const pipelineQueries = {
  runs: (session: SessionIdentity) => ({
    queryKey: ['pipeline', 'runs', ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.layer2Runs, {schema: runPageSchema, query: {page_size: 200}, signal}),
    refetchInterval: POLL.running,
    ...POLLING_DEFAULTS,
  }),
  steps: (session: SessionIdentity, runId: string) => ({
    queryKey: ['pipeline', 'steps', runId, ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.layer2RunSteps(runId), {schema: stepPageSchema, query: {page_size: 200}, signal}),
    refetchInterval: POLL.running,
    ...POLLING_DEFAULTS,
  }),
};

/** Current attempts only ("run hiện hành"), newest first, capped so the diagram never fans out into dozens of requests. */
export const MAX_DIAGRAM_RUNS = 6;
export function currentRuns(runs: readonly PipelineRun[] | undefined): PipelineRun[] {
  return (runs ?? []).filter(run => run.is_latest_attempt).slice(0, MAX_DIAGRAM_RUNS);
}

// ---- module catalogue --------------------------------------------------------------------
export const MODULES = [
  {id: 'L2-M01', code: 'M01', name: 'Orchestrator', short: 'Orchestrator', label: 'Orchestrator'},
  {id: 'L2-M02', code: 'M02', name: 'Ingestion (bản ghi)', short: 'Ingestion', label: 'Ingestion (bản ghi)'},
  {id: 'L2-M03', code: 'M03', name: 'Trích xuất tài liệu', short: 'Trích xuất', label: 'Trích xuất tài liệu'},
  {id: 'L2-M04', code: 'M04', name: 'Chuẩn hóa', short: 'Chuẩn hóa', label: 'Chuẩn hóa'},
  {id: 'L2-M05', code: 'M05', name: 'Entity Resolution', short: 'Entity Res.', label: 'Entity Resolution'},
  {id: 'L2-M06', code: 'M06', name: 'Ngữ nghĩa', short: 'Ngữ nghĩa', label: 'Ngữ nghĩa'},
  {id: 'L2-M07', code: 'M07', name: 'Chunking & Embedding', short: 'Chunk & Embed', label: 'Chunking & Embedding'},
  {id: 'L2-M08', code: 'M08', name: 'Quality gate', short: 'Quality gate', label: 'Quality gate'},
] as const;
export const moduleLink = (code: string): string => (
  code === 'M05' ? '/pipeline/stages' : code === 'M06' ? '/outputs/semantics' : code === 'M07' ? '/outputs/chunks' : code === 'M08' ? '/quality' : '/pipeline/runs'
);

export interface ModuleStatus {runtime_status: string; configured?: boolean; worker_ready?: boolean; implementation_status?: string; production_status?: string; blocking_reason?: string | null; required_action?: string | null; display_name?: string}
export type ModuleStatuses = Record<string, ModuleStatus | undefined>;

export const IMPLEMENTATION_LABEL: Record<string, string> = {IMPLEMENTED: 'Đã triển khai', PLANNED_NOT_IMPLEMENTED: 'Kế hoạch', UNSUPPORTED: 'Không hỗ trợ'};
export const PRODUCTION_LABEL: Record<string, string> = {VERIFIED: 'Đã xác minh', PENDING_LIVE_EVIDENCE: 'Chờ bằng chứng live'};

// ---- diagram -----------------------------------------------------------------------------
const W = 104;
const X = {m01: 0, c2: 142, c3: 284, c4: 426, c5: 568, c6: 710, m08: 880, out: 1000} as const;
const Y1 = 16, Y2 = 116, YM = 66;
const CENTER = {records: Y1 + 36, documents: Y2 + 36, mid: YM + 36} as const;
const COLUMNS = [X.c2, X.c3, X.c4, X.c5, X.c6];
export const DIAGRAM = {width: 1080, height: 206};

export type LaneKey = 'records' | 'documents';
export interface DiagramNode {id: string; x: number; y: number; w: number; code: string; name: string; state: string; stateLabel: string; steps: string; running: boolean; dim: boolean; to: string; aria: string}
export interface DiagramEdge {d: string; head: string; running: boolean; dim: boolean}
export interface DiagramGate {id: string; x: number; y: number}
export interface Diagram {nodes: DiagramNode[]; edges: DiagramEdge[]; gates: DiagramGate[]; lanes: {x: number; y: number; text: string}[]; truncated: boolean}

const FAILED = new Set(['FAILED', 'QUARANTINED', 'BLOCKED']);
const RUNNING = new Set(['RUNNING', 'DISPATCHED', 'PAUSE_REQUESTED', 'CANCEL_REQUESTED']);
const STATE_LABEL: Record<string, string> = {SUCCEEDED: 'Thành công', FAILED: 'Thất bại', QUARANTINED: 'Cách ly', BLOCKED: 'Bị chặn', RUNNING: 'Đang chạy', PENDING: 'Chờ', DISABLED: 'Tắt', NOT_CONFIGURED: 'Chưa cấu hình', AVAILABLE: 'Khả dụng', READY: 'Sẵn sàng', NOT_REGISTERED: 'Chưa đăng ký', SKIPPED: 'Bỏ qua', CANCELLED: 'Đã hủy', PAUSED: 'Tạm dừng'};
export const stateText = (code: string) => STATE_LABEL[code] ?? code;

/** Collapse the steps of one module (within one lane) into the node badge the design shows. */
export function aggregateModule(steps: readonly PipelineStep[], capability: ModuleStatus | undefined): {state: string; text: string; running: boolean; dim: boolean} {
  const runtime = capability?.runtime_status ?? 'NOT_REGISTERED';
  if (steps.length === 0) return {state: runtime, text: '—', running: false, dim: runtime === 'DISABLED'};
  const succeeded = steps.filter(step => step.state === 'SUCCEEDED').length;
  const running = steps.some(step => RUNNING.has(step.state));
  const failed = steps.some(step => FAILED.has(step.state));
  const text = `${succeeded}/${steps.length} bước`;
  if (failed) return {state: 'FAILED', text, running: false, dim: false};
  if (running) return {state: 'RUNNING', text, running: true, dim: false};
  if (succeeded === steps.length) return {state: 'SUCCEEDED', text, running: false, dim: false};
  const started = steps.some(step => step.state !== 'PENDING');
  if (!started && (runtime === 'NOT_CONFIGURED' || runtime === 'DISABLED')) return {state: runtime, text, running: false, dim: runtime === 'DISABLED'};
  return {state: 'PENDING', text, running: false, dim: false};
}

export function assetLanes(steps: readonly PipelineStep[]): Map<string, LaneKey> {
  const lanes = new Map<string, LaneKey>();
  for (const step of steps) {
    if (step.module_owner === 'L2-M02') lanes.set(step.asset_id, 'records');
    else if (step.module_owner === 'L2-M03' && !lanes.has(step.asset_id)) lanes.set(step.asset_id, 'documents');
  }
  return lanes;
}

export function buildDiagram(input: {steps: readonly PipelineStep[]; stepsTruncated: boolean; capabilities: ModuleStatuses; totalRuns: number | undefined; totalAttempts: number | undefined}): Diagram {
  const {steps, capabilities} = input;
  const laneOf = assetLanes(steps);
  const present = new Set<LaneKey>(laneOf.values());
  const shown: LaneKey[] = present.size ? (['records', 'documents'] as LaneKey[]).filter(lane => present.has(lane)) : ['records', 'documents'];
  const nodes: DiagramNode[] = [];
  const edges: DiagramEdge[] = [];
  const gates: DiagramGate[] = [];
  const head = (x: number, y: number) => `${x - 8},${y - 5} ${x},${y} ${x - 8},${y + 5}`;
  const make = (id: string, x: number, y: number, code: string, w: number, agg: ReturnType<typeof aggregateModule>, stepsText?: string): DiagramNode => {
    const meta = MODULES.find(item => item.code === code);
    const name = meta?.short ?? code;
    return {id, x, y, w, code, name, state: agg.state, stateLabel: stateText(agg.state), steps: stepsText ?? agg.text, running: agg.running, dim: agg.dim, to: moduleLink(code), aria: `${code} ${meta?.label ?? name}`};
  };

  nodes.push(make('m01', X.m01, YM, 'M01', W, aggregateModule([], capabilities['L2-M01']), input.totalRuns === undefined ? '—' : `${input.totalRuns} run · ${input.totalAttempts ?? input.totalRuns} attempt`));
  const m08Steps = steps.filter(step => step.module_owner === 'L2-M08');
  const m08 = make('m08', X.m08, YM, 'M08', 96, aggregateModule(m08Steps, capabilities['L2-M08']));
  nodes.push(m08);

  for (const lane of shown) {
    const y = lane === 'records' ? Y1 : Y2;
    const cy = CENTER[lane];
    const owners = [lane === 'records' ? 'L2-M02' : 'L2-M03', 'L2-M04', 'L2-M05', 'L2-M06', 'L2-M07'];
    const laneSteps = steps.filter(step => laneOf.get(step.asset_id) === lane);
    const laneNodes = owners.map((owner, index) => {
      const code = owner.slice(3);
      const own = laneSteps.filter(step => step.module_owner === owner);
      const node = make(`${lane}-${code}`, COLUMNS[index] ?? 0, y, code, W, aggregateModule(own, capabilities[owner]));
      nodes.push(node);
      if (index >= 2 && own.some(step => step.activation_mode === 'MANUAL')) gates.push({id: `${lane}-${code}`, x: (COLUMNS[index] ?? 0) - 19, y: cy});
      return node;
    });
    edges.push({d: `M${X.m01 + W} ${CENTER.mid} H123 V${cy} H${X.c2 - 2}`, head: head(X.c2, cy), running: false, dim: false});
    laneNodes.forEach((node, index) => {
      const next = laneNodes[index + 1];
      if (!next) return;
      edges.push({d: `M${node.x + W} ${cy} H${next.x - 2}`, head: head(next.x, cy), running: next.running, dim: next.dim});
    });
    const last = laneNodes[laneNodes.length - 1];
    if (last) edges.push({d: `M${last.x + W} ${cy} H842 V${CENTER.mid}${lane === 'records' ? ` H${X.m08 - 2}` : ''}`, head: lane === 'records' ? head(X.m08, CENTER.mid) : '0,0 0,0 0,0', running: false, dim: last.dim});
  }
  if (m08Steps.some(step => step.activation_mode === 'MANUAL')) gates.push({id: 'm08', x: 861, y: CENTER.mid});
  edges.push({d: `M${X.m08 + 96} ${CENTER.mid} H${X.out - 2}`, head: head(X.out, CENTER.mid), running: false, dim: false});
  nodes.push({id: 'out', x: X.out, y: YM, w: 80, code: '', name: 'Manifest → Layer 3', state: 'PENDING', stateLabel: 'Chờ', steps: 'sau M08', running: false, dim: false, to: '/catalog', aria: 'Manifest tới Layer 3'});
  return {
    nodes, edges, gates,
    lanes: shown.map(lane => ({x: X.c2, y: lane === 'records' ? 0 : 99, text: lane === 'records' ? 'Bản ghi (MongoDB)' : 'Tài liệu (Google Drive)'})),
    truncated: input.stepsTruncated,
  };
}

// ---- KPIs, module table, capabilities ---------------------------------------------------
export interface Kpi {label: string; value: string; sub: string; tone?: 'running' | 'danger'}
export function kpisOf(overview: {total_runs: number; total_attempts: number; running_runs: number; failed_runs: number; processed_assets: number; entity_outputs: number; quarantined_assets: number}, runningSource?: string): Kpi[] {
  return [
    {label: 'Run hiện hành', value: String(overview.total_runs), sub: `tổng attempt ${overview.total_attempts}`},
    {label: 'Đang chạy', value: String(overview.running_runs), sub: runningSource ? `run ${runningSource}` : 'run đang xử lý', tone: overview.running_runs ? 'running' : undefined},
    {label: 'Thất bại', value: String(overview.failed_runs), sub: 'ở run hiện hành', tone: overview.failed_runs ? 'danger' : undefined},
    {label: 'Asset đã xử lý', value: String(overview.processed_assets), sub: ''},
    {label: 'Output thực thể', value: String(overview.entity_outputs), sub: ''},
    {label: 'Asset cách ly', value: String(overview.quarantined_assets), sub: '', tone: overview.quarantined_assets ? 'danger' : undefined},
  ];
}

export const workerCode = (status: ModuleStatus | undefined) => (status?.worker_ready ? 'AVAILABLE' : status?.runtime_status === 'DISABLED' ? 'DISABLED' : 'NOT_CONFIGURED');
export const workerLabel = (status: ModuleStatus | undefined) => (status?.worker_ready ? 'Sẵn sàng' : status?.runtime_status === 'DISABLED' ? 'Tắt' : 'Chưa sẵn sàng');
export const hasBlock = (status: ModuleStatus | undefined) => Boolean(status?.blocking_reason || status?.required_action);

export interface CapabilityRow {name: string; status: string}
export interface CapabilityGroup {code: string; title: string; rows: CapabilityRow[]}
export const capabilityLabel = (status: string) => IMPLEMENTATION_LABEL[status] ?? status;
const modulesSchema = z.looseObject({
  'L2-M02': z.array(z.looseObject({provider: z.string().optional(), source_family: z.string().optional(), status: z.string()})).optional(),
  'L2-M03': z.array(z.looseObject({capability: z.string(), status: z.string()})).optional(),
});
export function capabilityGroups(modules: unknown): CapabilityGroup[] {
  const parsed = modulesSchema.safeParse(modules);
  if (!parsed.success) return [];
  const data = parsed.data;
  const groups: CapabilityGroup[] = [];
  const m02 = data['L2-M02'];
  if (m02?.length) groups.push({code: 'M02', title: 'Ingestion', rows: m02.map(item => ({name: item.provider ?? item.source_family ?? '—', status: item.status}))});
  const m03 = data['L2-M03'];
  if (m03?.length) groups.push({code: 'M03', title: 'Trích xuất', rows: m03.map(item => ({name: item.capability, status: item.status}))});
  return groups;
}

export interface PolicyUse {id: string; version: string | null; runs: number}
/** Workflow policies actually referenced by the current runs (the backend exposes no policy catalogue). */
export function policiesInUse(runs: readonly PipelineRun[]): PolicyUse[] {
  const map = new Map<string, PolicyUse>();
  for (const run of runs) {
    if (!run.policy_id) continue;
    const key = `${run.policy_id}@${run.policy_version ?? ''}`;
    const entry = map.get(key) ?? {id: run.policy_id, version: run.policy_version ?? null, runs: 0};
    entry.runs += 1;
    map.set(key, entry);
  }
  return [...map.values()];
}
