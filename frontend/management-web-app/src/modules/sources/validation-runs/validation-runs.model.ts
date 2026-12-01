import {z} from 'zod';
import {apiGet, routes, type SessionIdentity} from '../../../shared/api';
import {POLL, POLLING_DEFAULTS} from '../../../shared/api/polling';
import {runSchema, type RunItem} from '../detail/detail.model';
import {statusLabel} from '../../../shared/status/statusMap';

export {formatStamp, isActive, RUN_STATE} from '../detail/detail.model';
export type {RunItem};

export const runPageSchema = z.looseObject({items: z.array(runSchema)});
export const candidateRowsSchema = z.looseObject({
  items: z.array(z.looseObject({candidate_id: z.string(), source_id: z.string().optional(), state: z.string().optional()})),
});
export const retriedSchema = z.looseObject({run_id: z.string().optional()});

const scopeOf = (session: SessionIdentity) => [session.organizationId, session.roles.join(',')] as const;

export const runsQueries = {
  list: (session: SessionIdentity) => ({
    queryKey: ['runs', 'layer1', 'page', ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.layer1Runs, {schema: runPageSchema, signal}),
    // Poll fast only while something is still moving; otherwise fall back to the static cadence.
    refetchInterval: (query: {state: {data: {items: RunItem[]} | undefined}}) => (query.state.data?.items.some(run => run.state === 'QUEUED' || run.state === 'RUNNING') ? POLL.running : POLL.static),
    ...POLLING_DEFAULTS,
  }),
  candidates: (session: SessionIdentity) => ({
    queryKey: ['candidates', 'for-runs', ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.candidates, {schema: candidateRowsSchema, signal}),
    refetchInterval: POLL.static,
    ...POLLING_DEFAULTS,
  }),
};

export const STATE_ORDER = ['QUEUED', 'RUNNING', 'SUCCEEDED', 'PARTIAL', 'FAILED', 'CANCELLED', 'EXPIRED'] as const;
export const STATE_COLOR: Record<string, string> = {
  QUEUED: 'var(--color-neutral-fg)', RUNNING: 'var(--color-primary)', SUCCEEDED: 'var(--color-success-fg)', PARTIAL: 'var(--color-warning-fg)',
  FAILED: 'var(--color-danger-fg)', CANCELLED: 'var(--color-text-disabled)', EXPIRED: 'var(--color-warning-border)',
};
export const KIND_LABEL: Record<string, string> = {validate: 'Validation', discover: 'Discovery'};

export interface RunFilters {kind: string; state: string; source: string}
export const NO_FILTERS: RunFilters = {kind: '', state: '', source: ''};
export const isFiltered = (filters: RunFilters) => Object.values(filters).some(Boolean);

export function filterRuns(runs: readonly RunItem[], filters: RunFilters): RunItem[] {
  return runs.filter(run => (!filters.kind || run.kind === filters.kind) && (!filters.state || run.state === filters.state) && (!filters.source || run.source_id === filters.source));
}

export function stateCounts(runs: readonly RunItem[]): {state: string; n: number}[] {
  return STATE_ORDER.map(state => ({state, n: runs.filter(run => run.state === state).length}));
}

export function runStats(runs: readonly RunItem[], now: number) {
  const day = 24 * 3600 * 1000;
  const durations = runs
    .filter(run => run.completed_at)
    .map(run => Date.parse(run.completed_at as string) - Date.parse(run.created_at))
    .filter(value => Number.isFinite(value) && value >= 0)
    .sort((a, b) => a - b);
  const mid = Math.floor(durations.length / 2);
  const median = durations.length === 0 ? null : durations.length % 2 ? durations[mid]! : (durations[mid - 1]! + durations[mid]!) / 2;
  return {
    running: runs.filter(run => run.state === 'RUNNING' || run.state === 'QUEUED').length,
    failed24h: runs.filter(run => run.state === 'FAILED' && now - Date.parse(run.created_at) <= day).length,
    medianMs: median,
  };
}

export function medianText(ms: number | null): string {
  if (ms === null) return '—';
  const seconds = ms / 1000;
  if (seconds < 60) return `${new Intl.NumberFormat('en-GB', {maximumFractionDigits: 1}).format(seconds)} s`;
  return `${Math.floor(seconds / 60)} min ${Math.round(seconds % 60)} s`;
}

const time = new Intl.DateTimeFormat('en-GB', {hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false, timeZone: 'Asia/Ho_Chi_Minh'});
const date = new Intl.DateTimeFormat('en-GB', {day: '2-digit', month: '2-digit', timeZone: 'Asia/Ho_Chi_Minh'});
export function timeParts(iso: string | null | undefined): {t: string; d: string} {
  if (!iso || Number.isNaN(Date.parse(iso))) return {t: '—', d: ''};
  return {t: time.format(new Date(iso)), d: date.format(new Date(iso))};
}

export interface Outcome {tone: 'success' | 'danger' | 'warning' | 'neutral'; title: string; text: string; code?: string; candidateLink?: boolean}

/** Operator hint by terminal code (codes are backend-defined; match by meaning, never invent a code). */
export function hintFor(code: string | null | undefined, state: string): string {
  const value = (code ?? '').toUpperCase();
  if (state === 'EXPIRED' || /EXPIRED|TTL|DEADLINE/.test(value)) return 'No worker picked up the run before its deadline, so it expired. Check the worker queue and start a new run.';
  if (state === 'CANCELLED' || /CANCEL/.test(value)) return 'The run was cancelled; no results were written.';
  if (/AUTH|CREDENTIAL|PERMISSION|DENIED/.test(value)) return 'The source rejected the credentials or read permission. Update credential_ref / re-share access with the source, then rerun.';
  if (/TIMEOUT/.test(value)) return 'Timed out talking to the source. Narrow the scope or check source latency, then retry.';
  if (state === 'PARTIAL') return 'The run only partially completed (some assets were skipped). Check the exit code, fix it and retry to fetch the rest.';
  return 'Look up the correlation_id in the audit log for detailed logs.';
}

export function outcomeFor(run: RunItem, hasCandidate: boolean): Outcome {
  const code = run.current_step && run.current_step !== run.state ? run.current_step : undefined;
  switch (run.state) {
    case 'QUEUED': return {tone: 'neutral', title: 'Queued', text: 'The run is waiting for a worker. This page refreshes automatically.'};
    case 'RUNNING': return {tone: 'neutral', title: 'Running', text: 'This page refreshes every few seconds until the run finishes.'};
    case 'SUCCEEDED':
      return run.kind === 'discover' && hasCandidate
        ? {tone: 'success', title: 'Candidate created — awaiting review', text: 'The asset candidate is awaiting approval and publication before entering data processing.', candidateLink: true}
        : {tone: 'success', title: run.kind === 'discover' ? 'Discovery completed' : 'Validation succeeded', text: run.kind === 'discover' ? 'No candidates are awaiting review for this source.' : 'The connection to the source is valid. You can run Discovery.'};
    case 'PARTIAL': return {tone: 'warning', title: 'Partially completed', text: hintFor(code, run.state), ...(code ? {code} : {}), candidateLink: run.kind === 'discover' && hasCandidate};
    case 'FAILED': return {tone: 'danger', title: 'Run failed', text: hintFor(code, run.state), ...(code ? {code} : {})};
    case 'EXPIRED': return {tone: 'warning', title: 'Run expired', text: hintFor(code, run.state), ...(code ? {code} : {})};
    case 'CANCELLED': return {tone: 'neutral', title: 'Run cancelled', text: hintFor(code, run.state), ...(code ? {code} : {})};
    default: return {tone: 'neutral', title: run.state, text: 'Look up the correlation_id in the audit log.'};
  }
}

export function phasesFor(run: RunItem): {label: string; done: boolean; current: boolean}[] {
  const finished = !(run.state === 'QUEUED' || run.state === 'RUNNING');
  return [
    {label: 'Queued', done: true, current: run.state === 'QUEUED'},
    {label: 'Running', done: run.state !== 'QUEUED', current: run.state === 'RUNNING'},
    {label: finished ? statusLabel(run.state) : 'Results', done: finished, current: finished},
  ];
}
