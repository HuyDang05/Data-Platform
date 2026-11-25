import {z} from 'zod';
import {apiGet, routes, type SessionIdentity} from '../../../shared/api';
import {POLL, POLLING_DEFAULTS} from '../../../shared/api/polling';
import {isLive, moduleCode, processingRunSchema} from '../runs/processingRunsModel';

const nullable = z.string().nullable().optional();

export const runDetailSchema = processingRunSchema.extend({
  correlation_id: nullable,
  revision: z.number().optional(),
  config_version_id: nullable,
  snapshot_checksum: nullable,
  started_at: nullable,
  finished_at: nullable,
  latest_run_id: nullable,
  cancellation_context: nullable,
});
export type RunDetail = z.infer<typeof runDetailSchema>;

export const stepSchema = z.looseObject({
  step_run_id: z.string(),
  node_key: z.string(),
  asset_id: z.string(),
  asset_display_name: z.string().default(''),
  module_owner: z.string(),
  operation: z.string().default(''),
  activation_mode: z.string().default('ALWAYS'),
  pipeline_order: z.number().default(0),
  state: z.string(),
  attempt: z.number().default(0),
  fencing_token: z.number().nullable().optional(),
  checkpoint_reference_id: nullable,
  effect_receipt_id: nullable,
  output_count: z.number().default(0),
  dependency_node_keys: z.array(z.string()).default([]),
  safe_error_code: nullable,
  safe_error_message: nullable,
  blocked_by_step_run_id: nullable,
  updated_at: nullable,
});
export type RunStep = z.infer<typeof stepSchema>;
const stepPageSchema = z.looseObject({items: z.array(stepSchema), next_cursor: nullable});

export const outputSchema = z.looseObject({
  artifact_id: z.string(),
  artifact_kind: z.string(),
  artifact_version: z.number().default(1),
  checksum_sha256: z.string().default(''),
  module_owner: z.string().default(''),
  step_run_id: z.string().default(''),
  upstream_artifact_ids: z.array(z.string()).default([]),
});
export type RunOutput = z.infer<typeof outputSchema>;
const outputPageSchema = z.looseObject({items: z.array(outputSchema)});

export const assetInfoSchema = z.looseObject({asset_id: z.string(), display_name: z.string().default(''), data_kind: z.string().default('')});
export type AssetInfo = z.infer<typeof assetInfoSchema>;
const assetPageSchema = z.looseObject({items: z.array(assetInfoSchema), next_cursor: nullable});

export const normalizedSummarySchema = z.looseObject({
  output_count: z.number().default(0),
  field_observation_count: z.number().default(0),
  fields: z.array(z.looseObject({canonical_path: z.string(), total: z.number(), state_counts: z.record(z.string(), z.number()).default({})})).default([]),
});
export type NormalizedSummary = z.infer<typeof normalizedSummarySchema>;

const scopeOf = (session: SessionIdentity) => [session.organizationId, session.roles.join(',')] as const;
const PAGE = 200;
const MAX_PAGES = 15;

export interface Paged<T> {items: T[]; truncated: boolean}

export const detailQueries = {
  run: (session: SessionIdentity, runId: string) => ({
    queryKey: ['pipeline', 'run', runId, ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.layer2Run(runId), {schema: runDetailSchema, signal}),
    refetchInterval: (query: {state: {data?: RunDetail}}) => (query.state.data && !isLive(query.state.data.state) ? false as const : POLL.running),
    ...POLLING_DEFAULTS,
  }),
  steps: (session: SessionIdentity, runId: string, live: boolean) => ({
    queryKey: ['pipeline', 'run-steps', runId, ...scopeOf(session)],
    queryFn: async ({signal}: {signal: AbortSignal}): Promise<Paged<RunStep>> => {
      const items: RunStep[] = [];
      let cursor: string | undefined;
      for (let page = 0; page < MAX_PAGES; page += 1) {
        const data = await apiGet(routes.layer2RunSteps(runId), {schema: stepPageSchema, query: {page_size: PAGE, cursor}, signal});
        items.push(...data.items);
        if (!data.next_cursor) return {items, truncated: false};
        cursor = data.next_cursor;
      }
      return {items, truncated: true};
    },
    refetchInterval: live ? POLL.running : (false as const),
    ...POLLING_DEFAULTS,
  }),
  assets: (session: SessionIdentity, runId: string) => ({
    queryKey: ['pipeline', 'run-assets', runId, ...scopeOf(session)],
    queryFn: async ({signal}: {signal: AbortSignal}): Promise<Paged<AssetInfo>> => {
      const items: AssetInfo[] = [];
      let cursor: string | undefined;
      for (let page = 0; page < MAX_PAGES; page += 1) {
        const data = await apiGet(routes.layer2RunAssets(runId), {schema: assetPageSchema, query: {page_size: PAGE, cursor}, signal});
        items.push(...data.items);
        if (!data.next_cursor) return {items, truncated: false};
        cursor = data.next_cursor;
      }
      return {items, truncated: true};
    },
    refetchInterval: false as const,
  }),
  outputs: (session: SessionIdentity, runId: string, enabled: boolean) => ({
    queryKey: ['pipeline', 'run-outputs', runId, ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.layer2RunOutputs(runId), {schema: outputPageSchema, signal}),
    enabled,
    refetchInterval: false as const,
  }),
  normalized: (session: SessionIdentity, runId: string, artifactId: string | null) => ({
    queryKey: ['pipeline', 'run-normalized', runId, artifactId, ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.layer2NormalizedSummary(runId, artifactId ?? ''), {schema: normalizedSummarySchema, signal}),
    enabled: artifactId !== null,
    staleTime: 60_000,
    retry: false,
  }),
};

// ---- step glyph states ------------------------------------------------------------------
export type GlyphKey = 'check' | 'play' | 'history' | 'x' | 'shield' | 'minus' | '';
export interface CellStyle {label: string; glyph: GlyphKey; kind: string}
export const CELL: Record<string, CellStyle> = {
  SUCCEEDED: {label: 'Thành công', glyph: 'check', kind: 'ok'},
  RUNNING: {label: 'Đang chạy', glyph: '', kind: 'run'},
  READY: {label: 'Sẵn sàng', glyph: 'play', kind: 'ready'},
  DISPATCHED: {label: 'Đã điều phối', glyph: '', kind: 'disp'},
  RETRY_WAIT: {label: 'Chờ retry', glyph: 'history', kind: 'retry'},
  PENDING: {label: 'Chờ', glyph: '', kind: 'pending'},
  FAILED: {label: 'Thất bại', glyph: 'x', kind: 'fail'},
  QUARANTINED: {label: 'Cách ly', glyph: 'shield', kind: 'quar'},
  BLOCKED: {label: 'Bị chặn', glyph: '', kind: 'block'},
  SKIPPED: {label: 'Bỏ qua', glyph: 'minus', kind: 'skip'},
  CANCELLED: {label: 'Đã hủy', glyph: 'x', kind: 'skip'},
};
export const cellOf = (state: string): CellStyle => CELL[state] ?? {label: state, glyph: '', kind: 'pending'};
export const isErrorState = (state: string) => state === 'FAILED' || state === 'QUARANTINED' || state === 'RETRY_WAIT';

// ---- grid model --------------------------------------------------------------------------
export interface GridColumn {module: string; id: string; operation: string; ok: number; total: number}
export interface GridRow {assetId: string; name: string; byModule: Map<string, RunStep>}

export function buildGrid(steps: readonly RunStep[]): {columns: GridColumn[]; rows: GridRow[]} {
  const order = new Map<string, number>();
  const operation = new Map<string, string>();
  const rowMap = new Map<string, GridRow>();
  for (const step of steps) {
    order.set(step.module_owner, Math.min(order.get(step.module_owner) ?? Infinity, step.pipeline_order));
    if (!operation.has(step.module_owner)) operation.set(step.module_owner, step.operation);
    const row = rowMap.get(step.asset_id) ?? {assetId: step.asset_id, name: step.asset_display_name || step.asset_id, byModule: new Map()};
    row.byModule.set(step.module_owner, step);
    rowMap.set(step.asset_id, row);
  }
  const modules = [...order.entries()].sort((a, b) => a[1] - b[1] || a[0].localeCompare(b[0])).map(([module]) => module);
  const rows = [...rowMap.values()].sort((a, b) => a.name.localeCompare(b.name));
  const columns = modules.map(module => ({
    module, id: moduleCode(module), operation: operation.get(module) ?? '',
    ok: rows.filter(row => row.byModule.get(module)?.state === 'SUCCEEDED').length,
    total: rows.filter(row => row.byModule.has(module)).length,
  }));
  return {columns, rows};
}

export function filterRows(rows: readonly GridRow[], query: string, onlyErrors: boolean): GridRow[] {
  const q = query.trim().toLowerCase();
  return rows.filter(row => (!q || row.name.toLowerCase().includes(q)) && (!onlyErrors || [...row.byModule.values()].some(step => isErrorState(step.state))));
}

/** Window of a virtualised list: ROWH px rows inside a VIEW px viewport, with an overscan margin. */
export const ROW_HEIGHT = 28;
export const VIEWPORT = 420;
export function windowOf(total: number, scrollTop: number): {start: number; end: number} {
  const start = Math.max(0, Math.floor(scrollTop / ROW_HEIGHT) - 4);
  return {start, end: Math.min(total, start + Math.ceil(VIEWPORT / ROW_HEIGHT) + 8)};
}

export function finalState(row: GridRow): string {
  const states = [...row.byModule.values()].map(step => step.state);
  if (states.includes('FAILED')) return 'FAILED';
  if (states.includes('QUARANTINED')) return 'QUARANTINED';
  if (states.some(state => state === 'RUNNING' || state === 'DISPATCHED' || state === 'RETRY_WAIT' || state === 'READY')) return 'RUNNING';
  if (states.length && states.every(state => state === 'SUCCEEDED' || state === 'SKIPPED')) return 'SUCCEEDED';
  return 'PENDING';
}

// ---- phase stepper -------------------------------------------------------------------------
export interface Phase {label: string; sub: string; state: 'done' | 'cur' | 'fail' | 'todo'; icon: 'check' | 'refresh' | 'x' | 'lock' | 'plus'; dashed: boolean}
export function buildPhases(run: RunDetail, columns: readonly GridColumn[]): Phase[] {
  const source = columns.filter(column => column.module === 'L2-M02' || column.module === 'L2-M03');
  const m04 = columns.find(column => column.module === 'L2-M04');
  const m05 = columns.find(column => column.module === 'L2-M05');
  const sum = (items: readonly GridColumn[]) => ({ok: items.reduce((t, c) => t + c.ok, 0), total: items.reduce((t, c) => t + c.total, 0)});
  const src = sum(source);
  const srcDone = src.total > 0 && src.ok >= src.total;
  const norm = sum(m04 ? [m04] : []);
  const normDone = norm.total > 0 && norm.ok >= norm.total;
  const failed = run.state === 'FAILED';
  const m05Started = Boolean(m05 && m05.ok > 0);
  return [
    {label: 'Nhận manifest', sub: run.manifest_version ? `manifest v${run.manifest_version}` : 'manifest', state: 'done', icon: 'check', dashed: false},
    {label: `Đọc nguồn (${source.map(c => c.id).join(' / ') || 'M02 / M03'})`, sub: `${src.ok}/${src.total}`, state: srcDone ? 'done' : failed ? 'fail' : 'cur', icon: srcDone ? 'check' : failed ? 'x' : 'refresh', dashed: false},
    {label: 'Chuẩn hóa (M04)', sub: `${norm.ok}/${norm.total}`, state: normDone ? 'done' : srcDone && !failed ? 'cur' : 'todo', icon: normDone ? 'check' : 'refresh', dashed: false},
    {label: 'Entity Resolution (M05, cổng tay)', sub: m05Started ? `${m05?.ok}/${m05?.total}` : 'MANUAL', state: m05 && m05.total > 0 && m05.ok >= m05.total ? 'done' : 'todo', icon: m05 && m05.ok >= m05.total && m05.total > 0 ? 'check' : 'lock', dashed: false},
    {label: 'M06 / M07 / M08', sub: 'mở rộng bằng replay', state: 'todo', icon: 'plus', dashed: true},
  ];
}

// ---- DAG -----------------------------------------------------------------------------------
export const DAG_LIMIT = 12;
export function dagAssets(rows: readonly GridRow[]): GridRow[] {
  const priority = rows.filter(row => [...row.byModule.values()].some(step => isErrorState(step.state) || step.state === 'RUNNING'));
  const rest = rows.filter(row => !priority.includes(row));
  return [...priority, ...rest].slice(0, DAG_LIMIT);
}

// ---- normalization summary -------------------------------------------------------------------
export const FIELD_STATES = ['VALID', 'MISSING', 'EXPLICIT_NULL', 'EMPTY', 'UNKNOWN', 'INVALID', 'REDACTED'] as const;
export interface InvalidField {path: string; invalid: number; total: number; segments: {state: string; n: number}[]}
export function topInvalidFields(summary: NormalizedSummary, limit = 10): InvalidField[] {
  return summary.fields
    .map(field => ({path: field.canonical_path, invalid: field.state_counts.INVALID ?? 0, total: field.total, segments: FIELD_STATES.map(state => ({state, n: field.state_counts[state] ?? 0}))}))
    .filter(field => field.invalid > 0)
    .sort((a, b) => b.invalid - a.invalid || a.path.localeCompare(b.path))
    .slice(0, limit);
}
