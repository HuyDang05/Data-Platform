import type {z} from 'zod';
import {healthChecks, type AuditPage, type Catalog, type Health, type Layer3Status} from '../../../shared/api';
import type {CardFailure} from '../../../shared/api/failure';
import {fmt} from '../../../shared/format';
import type {capabilitiesSchema, dashboardSchema, layer2RunsSchema, overviewSchema} from '../../../shared/api/queries';
import type {StatusVariant} from '../../../shared/status/statusMap';
import type {IconName} from '../../../shared/ui/Icon';
import {humanize, platformName} from '../../../shared/labels/platformLabels';

export type Dashboard = z.infer<typeof dashboardSchema>;
export type Overview = z.infer<typeof overviewSchema>;
export type Capabilities = z.infer<typeof capabilitiesSchema>;
export type Layer2Runs = z.infer<typeof layer2RunsSchema>;
export interface Knowledge {runtime_enabled: boolean; snapshot: {capabilities: Record<string, Record<string, unknown>>}}

export {failureOf, type CardFailure} from '../../../shared/api/failure';
export {fmt} from '../../../shared/format';
export {layer3Summary} from '../../../shared/api/layer3Summary';

const READY = new Set(['AVAILABLE', 'READY']);

// ---- Layer 4 summary --------------------------------------------------------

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
  return new Intl.NumberFormat('en-GB', {maximumFractionDigits: 1}).format(ms / 1000);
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

const SOURCE_PROCESSING = new Set(['L2-M02', 'L2-M03', 'L2-M04', 'L2-M05']);

/** Module progress of the current runs (sum of `module_progress` per module). */
export function moduleProgress(runs: Layer2Runs | undefined) {
  const totals = new Map<string, {total: number; succeeded: number; running: number}>();
  for (const run of (runs?.items ?? []).filter(item => item.is_latest_attempt !== false)) {
    for (const [module, value] of Object.entries(run.module_progress ?? {})) {
      // Source-processing modules only: M06-M08 are opened by hand, their pending steps are not "running".
      if (!SOURCE_PROCESSING.has(module)) continue;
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

const HEALTH_NAME: Record<string, string> = {operational_database: 'Database', migration: 'Database schema', broker: 'Task queue'};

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
      items.push({id: `run:${entry.run_id}`, variant: 'danger', icon: 'alert', title: `Processing run ${entry.source_display_name ?? ''} failed`.replace('  ', ' '), description: humanize(entry.message ?? ''), code: 'FAILED_RUN', action: 'View', to: `/pipeline/runs/${entry.run_id}`});
    } else if (entry.kind === 'QUARANTINED_ASSET') {
      items.push({id: 'quarantined', variant: 'warning', icon: 'tri', title: `${fmt(entry.count ?? 0)} assets quarantined`, description: humanize(entry.message ?? ''), code: 'QUARANTINED_ASSET', action: 'View', to: '/pipeline/runs'});
    }
  }
  if (input.overviewFailure?.kind === 'not-configured') {
    items.push({id: 'l2-off', variant: 'warning', icon: 'tri', title: 'Data processing is unavailable', description: '', code: input.overviewFailure.code, action: 'Details', to: '/monitoring/health'});
  }
  for (const [name, check] of input.health ? Object.entries(healthChecks(input.health)) : []) {
    if (['down', 'incompatible'].includes(check.status)) {
      items.push({id: `health:${name}`, variant: 'danger', icon: 'alert', title: `${HEALTH_NAME[name] ?? name} not responding`, description: '', code: check.error_code ?? undefined, action: 'Details', to: '/monitoring/health'});
    }
  }
  if (input.layer3 && input.layer3.integrity_failures > 0) {
    items.push({id: 'l3-integrity', variant: 'danger', icon: 'alert', title: `Knowledge store has ${input.layer3.integrity_failures} integrity errors`, description: 'Resync required', code: 'FAILED_INTEGRITY', action: 'Open Sync', to: '/catalog/storage'});
  }
  for (const [store, state] of Object.entries(input.layer3?.store_health ?? {})) {
    if (state === 'DOWN' || state === 'DEGRADED') items.push({id: `store:${store}`, variant: state === 'DOWN' ? 'danger' : 'warning', icon: 'tri', title: `${platformName(store)} ${state === 'DOWN' ? 'down' : 'degraded'}`, description: '', code: state, action: 'Details', to: '/catalog/storage'});
    if (state === 'NOT_CONFIGURED') items.push({id: `store:${store}`, variant: 'neutral', icon: 'alert', title: `${platformName(store)} not enabled`, description: '', code: 'NOT_CONFIGURED', action: 'Details', to: '/catalog/storage'});
  }
  if ((input.openReviews ?? 0) > 0) {
    items.push({id: 'm08-open', variant: 'review', icon: 'clip', title: `${fmt(input.openReviews)} results awaiting review`, description: '', action: 'Open', to: '/quality/review'});
  }
  const awaiting = input.dashboard?.approval_summary.awaiting_review ?? 0;
  if (awaiting > 0) {
    items.push({id: 'candidates', variant: 'review', icon: 'ok', title: `${fmt(awaiting)} candidates awaiting publish approval`, description: '', action: 'Open', to: '/sources/approvals'});
  }
  for (const module of Object.values(input.capabilities?.module_statuses ?? {})) {
    if (!READY.has(module.runtime_status) && module.blocking_reason) {
      items.push({id: `module:${module.module_id}`, variant: 'warning', icon: 'tri', title: `${platformName(module.module_id)} not ready`, description: humanize(module.required_action ?? ''), code: module.blocking_reason, action: 'Details', to: '/monitoring/health'});
    }
  }
  const knowledge = knowledgeSummary(input.knowledge);
  if (knowledge && !knowledge.enabled) {
    items.push({id: 'l4-off', variant: 'neutral', icon: 'alert', title: 'Knowledge query is disabled', description: '', code: 'L4_RUNTIME_DISABLED', action: 'Details', to: '/catalog/query'});
  }
  for (const name of knowledge?.enabled ? knowledge.missing : []) {
    items.push({id: `l4:${name}`, variant: 'neutral', icon: 'alert', title: `${platformName(name)} unavailable`, description: '', code: String(input.knowledge?.snapshot.capabilities[name]?.reason_code ?? 'NOT_AVAILABLE'), action: 'Details', to: '/monitoring/health'});
  }
  return items.sort((left, right) => ORDER[left.variant] - ORDER[right.variant]);
}

// ---- Activity -------------------------------------------------------------------------------
export function activityRows(page: AuditPage | undefined, limit = 10) {
  return (page?.items ?? []).slice(0, limit).map(item => ({
    id: item.audit_id,
    time: new Intl.DateTimeFormat('en-GB', {hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false, timeZone: 'Asia/Ho_Chi_Minh'}).format(new Date(item.timestamp)),
    date: item.timestamp,
    action: item.action,
    outcome: item.outcome ?? null,
    layer: item.layer,
    actor: item.actor ?? null,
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

// ---- Recent processing runs -----------------------------------------------------------------
/** Latest attempts, newest first, with overall step progress. */
export function recentRuns(runs: Layer2Runs | undefined, limit: number) {
  return (runs?.items ?? [])
    .filter(item => item.is_latest_attempt !== false)
    .slice()
    .sort((left, right) => String(right.started_at ?? '').localeCompare(String(left.started_at ?? '')))
    .slice(0, limit)
    .map(item => {
      const parts = Object.values(item.module_progress ?? {});
      const total = parts.reduce((sum, part) => sum + part.total, 0);
      const done = parts.reduce((sum, part) => sum + part.succeeded, 0);
      return {id: item.run_id, name: item.source_display_name ?? item.run_id.slice(0, 8), state: item.state, startedAt: item.started_at ?? null, done, total};
    });
}

/** "5 min ago" relative to the last refresh (no wall clock read during render). */
export function relativeTime(iso: string, now: number): string {
  const minutes = Math.max(0, Math.round((now - new Date(iso).getTime()) / 60000));
  if (minutes < 1) return 'just now';
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} h ago`;
  return `${Math.round(hours / 24)} d ago`;
}
