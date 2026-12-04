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
  /** Step counts per module over the WHOLE run, computed by the gateway (never a first page of steps). */
  module_progress: z.record(z.string(), z.looseObject({
    total: z.number(),
    succeeded: z.number(),
    running: z.number().optional(),
    queued: z.number().optional(),
    failed: z.number().optional(),
    skipped: z.number().optional(),
    manual: z.number().optional(),
  })).optional(),
  current_modules: z.array(z.string()).optional(),
});
export const runPageSchema = z.looseObject({items: z.array(runItemSchema)});
export type PipelineRun = z.infer<typeof runItemSchema>;

const scopeOf = (session: SessionIdentity) => [session.organizationId, session.roles.join(',')] as const;

export const pipelineQueries = {
  runs: (session: SessionIdentity) => ({
    queryKey: ['pipeline', 'runs', ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.layer2Runs, {schema: runPageSchema, query: {page_size: 200}, signal}),
    refetchInterval: POLL.running,
    ...POLLING_DEFAULTS,
  }),
};

/** Current attempts only ("run hiện hành"); their counts come with the run list, so there is no per-run request. */
export function currentRuns(runs: readonly PipelineRun[] | undefined): PipelineRun[] {
  return (runs ?? []).filter(run => run.is_latest_attempt);
}

// ---- module catalogue --------------------------------------------------------------------
export const MODULES = [
  {id: 'L2-M01', code: 'M01', name: 'Orchestration', short: 'Orchestration', label: 'Orchestration'},
  {id: 'L2-M02', code: 'M02', name: 'Record reading', short: 'Record reading', label: 'Record reading'},
  {id: 'L2-M03', code: 'M03', name: 'Document extraction', short: 'Extraction', label: 'Document extraction'},
  {id: 'L2-M04', code: 'M04', name: 'Normalization', short: 'Normalization', label: 'Normalization'},
  {id: 'L2-M05', code: 'M05', name: 'Entity resolution', short: 'Linking', label: 'Entity resolution'},
  {id: 'L2-M06', code: 'M06', name: 'Semantic enrichment', short: 'Semantics', label: 'Semantic enrichment'},
  {id: 'L2-M07', code: 'M07', name: 'Chunking & indexing', short: 'Indexing', label: 'Chunking & indexing'},
  {id: 'L2-M08', code: 'M08', name: 'Quality review', short: 'Quality', label: 'Quality review'},
] as const;
export const moduleLink = (code: string): string => (
  code === 'M05' ? '/pipeline/stages' : code === 'M06' ? '/outputs/semantics' : code === 'M07' ? '/outputs/chunks' : code === 'M08' ? '/quality' : '/pipeline/runs'
);

export interface ModuleStatus {runtime_status: string; configured?: boolean; worker_ready?: boolean; implementation_status?: string; production_status?: string; blocking_reason?: string | null; required_action?: string | null; display_name?: string}
export type ModuleStatuses = Record<string, ModuleStatus | undefined>;

export const IMPLEMENTATION_LABEL: Record<string, string> = {IMPLEMENTED: 'Implemented', PLANNED_NOT_IMPLEMENTED: 'Planned', UNSUPPORTED: 'Not supported'};
export const PRODUCTION_LABEL: Record<string, string> = {VERIFIED: 'Verified', PENDING_LIVE_EVIDENCE: 'Awaiting live evidence'};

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
export interface Diagram {nodes: DiagramNode[]; edges: DiagramEdge[]; gates: DiagramGate[]; lanes: {x: number; y: number; text: string}[]}

/** Step counts of one module, summed over the runs of one lane. */
// A type alias (not an interface) so a value also fits the loose `module_progress` schema entry.
export type ModuleCounts = {total: number; succeeded: number; running: number; queued: number; failed: number; skipped: number; manual: number};
const ZERO: ModuleCounts = {total: 0, succeeded: 0, running: 0, queued: 0, failed: 0, skipped: 0, manual: 0};

/**
 * Counts of `module` in one run. `running` = a worker executes a step; `queued` = a step waits for
 * a worker (e.g. behind another run on the single M04 worker). A gateway older than these fields
 * only reports `current_modules`: the module then shows as running, as before.
 */
export function runModuleCounts(run: PipelineRun, module: string): ModuleCounts {
  const value = run.module_progress?.[module];
  if (!value) return ZERO;
  const legacy = value.running === undefined && value.queued === undefined;
  return {
    total: value.total,
    succeeded: value.succeeded,
    running: legacy ? Number(run.current_modules?.includes(module) ?? false) : value.running ?? 0,
    queued: value.queued ?? 0,
    failed: value.failed ?? 0,
    skipped: value.skipped ?? 0,
    manual: value.manual ?? 0,
  };
}

const add = (left: ModuleCounts, right: ModuleCounts): ModuleCounts => ({
  total: left.total + right.total, succeeded: left.succeeded + right.succeeded, running: left.running + right.running,
  queued: left.queued + right.queued, failed: left.failed + right.failed, skipped: left.skipped + right.skipped, manual: left.manual + right.manual,
});

/** A run belongs to the record lane when it ingests through M02, to the document lane through M03. */
export function laneOfRun(run: PipelineRun): LaneKey | null {
  if ((run.module_progress?.['L2-M02']?.total ?? 0) > 0) return 'records';
  if ((run.module_progress?.['L2-M03']?.total ?? 0) > 0) return 'documents';
  return null;
}

const STATE_LABEL: Record<string, string> = {SUCCEEDED: 'Success', FAILED: 'Failed', QUARANTINED: 'Quarantined', BLOCKED: 'Blocked', RUNNING: 'Running', QUEUED: 'Queued', PENDING: 'Waiting', DISABLED: 'Off', NOT_CONFIGURED: 'Not configured', AVAILABLE: 'Available', READY: 'Ready', NOT_REGISTERED: 'Not registered', SKIPPED: 'Skipped', CANCELLED: 'Cancelled', PAUSED: 'Paused'};
export const stateText = (code: string) => STATE_LABEL[code] ?? code;

/** Collapse the step counts of one module (within one lane) into the node badge the design shows. */
export function aggregateModule(counts: ModuleCounts, capability: ModuleStatus | undefined): {state: string; text: string; running: boolean; dim: boolean} {
  const runtime = capability?.runtime_status ?? 'NOT_REGISTERED';
  const {total, succeeded, skipped} = counts;
  if (total === 0) return {state: runtime, text: '—', running: false, dim: runtime === 'DISABLED'};
  const text = `${succeeded}/${total} steps`;
  if (counts.failed > 0) return {state: 'FAILED', text, running: false, dim: false};
  if (counts.running > 0) return {state: 'RUNNING', text, running: true, dim: false};
  if (counts.queued > 0) return {state: 'QUEUED', text, running: false, dim: false};
  if (skipped === total) return {state: 'SKIPPED', text, running: false, dim: true};
  if (succeeded + skipped === total) return {state: 'SUCCEEDED', text, running: false, dim: false};
  const started = succeeded + skipped > 0;
  if (!started && (runtime === 'NOT_CONFIGURED' || runtime === 'DISABLED')) return {state: runtime, text, running: false, dim: runtime === 'DISABLED'};
  return {state: 'PENDING', text, running: false, dim: false};
}

export function buildDiagram(input: {runs: readonly PipelineRun[]; capabilities: ModuleStatuses; totalRuns: number | undefined; totalAttempts: number | undefined}): Diagram {
  const {runs, capabilities} = input;
  const sum = (members: readonly PipelineRun[], module: string) => members.reduce((acc, run) => add(acc, runModuleCounts(run, module)), ZERO);
  const laneRuns = (lane: LaneKey) => runs.filter(run => laneOfRun(run) === lane);
  const present = new Set<LaneKey>(runs.map(laneOfRun).filter((lane): lane is LaneKey => lane !== null));
  const shown: LaneKey[] = present.size ? (['records', 'documents'] as LaneKey[]).filter(lane => present.has(lane)) : ['records', 'documents'];
  const nodes: DiagramNode[] = [];
  const edges: DiagramEdge[] = [];
  const gates: DiagramGate[] = [];
  const head = (x: number, y: number) => `${x - 8},${y - 5} ${x},${y} ${x - 8},${y + 5}`;
  const make = (id: string, x: number, y: number, code: string, w: number, agg: ReturnType<typeof aggregateModule>, stepsText?: string): DiagramNode => {
    const meta = MODULES.find(item => item.code === code);
    const name = meta?.short ?? code;
    return {id, x, y, w, code, name, state: agg.state, stateLabel: stateText(agg.state), steps: stepsText ?? agg.text, running: agg.running, dim: agg.dim, to: moduleLink(code), aria: meta?.label ?? name};
  };

  nodes.push(make('m01', X.m01, YM, 'M01', W, aggregateModule(ZERO, capabilities['L2-M01']), input.totalRuns === undefined ? '—' : `${input.totalRuns} runs`));
  const m08Counts = sum(runs, 'L2-M08');
  const m08 = make('m08', X.m08, YM, 'M08', 96, aggregateModule(m08Counts, capabilities['L2-M08']));
  nodes.push(m08);

  for (const lane of shown) {
    const y = lane === 'records' ? Y1 : Y2;
    const cy = CENTER[lane];
    const owners = [lane === 'records' ? 'L2-M02' : 'L2-M03', 'L2-M04', 'L2-M05', 'L2-M06', 'L2-M07'];
    const members = laneRuns(lane);
    const laneNodes = owners.map((owner, index) => {
      const code = owner.slice(3);
      const counts = sum(members, owner);
      const node = make(`${lane}-${code}`, COLUMNS[index] ?? 0, y, code, W, aggregateModule(counts, capabilities[owner]));
      nodes.push(node);
      if (index >= 2 && counts.manual > 0) gates.push({id: `${lane}-${code}`, x: (COLUMNS[index] ?? 0) - 19, y: cy});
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
  if (m08Counts.manual > 0) gates.push({id: 'm08', x: 861, y: CENTER.mid});
  edges.push({d: `M${X.m08 + 96} ${CENTER.mid} H${X.out - 2}`, head: head(X.out, CENTER.mid), running: false, dim: false});
  nodes.push({id: 'out', x: X.out, y: YM, w: 80, code: '', name: 'Knowledge store', state: 'PENDING', stateLabel: 'Waiting', steps: 'after quality review', running: false, dim: false, to: '/catalog', aria: 'Manifest to knowledge store'});
  return {
    nodes, edges, gates,
    lanes: shown.map(lane => ({x: X.c2, y: lane === 'records' ? 0 : 99, text: lane === 'records' ? 'Records (MongoDB)' : 'Documents (Google Drive)'})),
  };
}

// ---- KPIs, module table, capabilities ---------------------------------------------------
export interface Kpi {label: string; value: string; sub: string; tone?: 'running' | 'danger'}
export function kpisOf(overview: {total_runs: number; total_attempts: number; running_runs: number; failed_runs: number; processed_assets: number; entity_outputs: number; quarantined_assets: number}, runningSource?: string): Kpi[] {
  return [
    {label: 'Processing runs', value: String(overview.total_runs), sub: ''},
    {label: 'Running', value: String(overview.running_runs), sub: runningSource ?? '', tone: overview.running_runs ? 'running' : undefined},
    {label: 'Failed', value: String(overview.failed_runs), sub: '', tone: overview.failed_runs ? 'danger' : undefined},
    {label: 'Processed assets', value: String(overview.processed_assets), sub: ''},
    {label: 'Entities', value: String(overview.entity_outputs), sub: ''},
    {label: 'Quarantined assets', value: String(overview.quarantined_assets), sub: '', tone: overview.quarantined_assets ? 'danger' : undefined},
  ];
}

export const workerCode = (status: ModuleStatus | undefined) => (status?.worker_ready ? 'AVAILABLE' : status?.runtime_status === 'DISABLED' ? 'DISABLED' : 'NOT_CONFIGURED');
export const workerLabel = (status: ModuleStatus | undefined) => (status?.worker_ready ? 'Ready' : status?.runtime_status === 'DISABLED' ? 'Off' : 'Not ready');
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
  if (m02?.length) groups.push({code: 'M02', title: 'Records', rows: m02.map(item => ({name: item.provider ?? item.source_family ?? '—', status: item.status}))});
  const m03 = data['L2-M03'];
  if (m03?.length) groups.push({code: 'M03', title: 'Documents', rows: m03.map(item => ({name: item.capability, status: item.status}))});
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
