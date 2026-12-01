import type {Layer3Status, Layer3SyncJob} from '../../../shared/api';

export const MAX_SAMPLES = 20;
export const KPI_DEFS = [
  {key: 'queue_depth', label: 'Pending jobs', unit: 'jobs', tone: 'running'},
  {key: 'retryable_jobs', label: 'Retry wait', unit: 'jobs', tone: 'warning'},
  {key: 'integrity_failures', label: 'Integrity errors', unit: 'errors', tone: 'integrity'},
  {key: 'lag_publish_to_receipt_ms', label: 'Receipt lag', unit: 'seconds', tone: 'running'},
  {key: 'lag_publish_to_current_ms', label: 'Sync lag', unit: 'seconds', tone: 'running'},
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
export const lagSeconds = (ms: number | null | undefined) => (ms == null ? '—' : (ms / 1000).toFixed(1));
export const kpiValue = (status: Layer3Status, key: KpiKey): string => {
  if (key === 'lag_publish_to_receipt_ms') return lagSeconds(status.publish_to_receipt_lag_ms);
  if (key === 'lag_publish_to_current_ms') return lagSeconds(status.publish_to_current_lag_ms);
  return new Intl.NumberFormat('en-GB').format(status[key]);
};

export const CAPABILITY: Record<string, {tone: string; icon: 'check' | 'tri' | 'info' | 'alert' | 'history'; message: string}> = {
  AVAILABLE: {tone: 'success', icon: 'check', message: 'All stores ready; manifests are pulled, checksum-verified and receipted normally.'},
  DEGRADED: {tone: 'warning', icon: 'tri', message: 'Some stores are degraded. Data is still served from stores that are UP.'},
  NOT_CONFIGURED: {tone: 'neutral', icon: 'info', message: 'The knowledge store is not configured in this process (runtime enable setting missing).'},
  NOT_MIGRATED: {tone: 'danger', icon: 'alert', message: 'The knowledge store schema has not been migrated to the required version, so manifests cannot be pulled. Run the migration and refresh.'},
  WAITING_FOR_DEPENDENCY: {tone: 'review', icon: 'history', message: 'The knowledge store is waiting for a dependency (database or external service) before pulling manifests.'},
};
export const capabilityOf = (code: string) => CAPABILITY[code] ?? {tone: 'neutral', icon: 'info' as const, message: 'Capability status reported by the knowledge store.'};

export const STORES: Record<string, {name: string; icon: 'db' | 'search' | 'network' | 'book'; tech: string; desc: string}> = {
  'L3-M01': {name: 'Curated store', icon: 'db', tech: 'PostgreSQL', desc: 'Records, documents, entities and semantics'},
  'L3-M02': {name: 'Vector index', icon: 'search', tech: 'pgvector', desc: 'Keyword and semantic search'},
  'L3-M03': {name: 'Knowledge graph', icon: 'network', tech: 'Neo4j', desc: 'Entities and their relations'},
  'L3-M04': {name: 'Catalog & lineage', icon: 'book', tech: 'PostgreSQL', desc: 'Origin and evidence of data'},
};
export const HEALTH_TONE: Record<string, {tone: string; icon: 'check' | 'tri' | 'x' | 'minus'}> = {
  UP: {tone: 'success', icon: 'check'}, DEGRADED: {tone: 'warning', icon: 'tri'}, DOWN: {tone: 'danger', icon: 'x'}, NOT_CONFIGURED: {tone: 'neutral', icon: 'minus'},
};
export const storeEntries = (status: Layer3Status) => Object.entries(status.store_health).sort(([a], [b]) => a.localeCompare(b)).map(([code, health]) => ({code, health, meta: STORES[code]}));

// ---- Sync progress per manifest ----------------------------------------------------------------
// One L3-M04 job materializes one manifest version; each route writes one artifact into one store.
export interface SyncStoreRow {code: string; name: string; verified: number; total: number; failed: number; percent: number}
export interface SyncRow {
  key: string; source: string; scopeKey: string; version: number; state: string; label: string; tone: 'running' | 'success' | 'danger' | 'warning' | 'neutral' | 'pending';
  percent: number; verified: number; total: number; failed: number; planned: number; stores: SyncStoreRow[]; startedAt: string; updatedAt: string; active: boolean;
}

const PHASE_LABEL: Record<string, string> = {PLANNING: 'Planning', ISSUING: 'Dispatching to store', DISPATCHING: 'Dispatching to store', WAITING: 'Writing to store', DONE: 'Finalizing version'};
const STATE_LABEL: Record<string, {label: string; tone: SyncRow['tone']}> = {
  PENDING: {label: 'Waiting to start', tone: 'pending'},
  COMPLETED: {label: 'Completed', tone: 'success'},
  FAILED_RETRYABLE: {label: 'Transient error · will retry', tone: 'warning'},
  FAILED_INTEGRITY: {label: 'Integrity errors', tone: 'danger'},
  PARTIAL_FAILED: {label: 'Partial failure', tone: 'danger'},
  SUPERSEDED_BEFORE_SYNC: {label: 'Superseded by a newer version', tone: 'neutral'},
  REVOKED: {label: 'Revoked', tone: 'neutral'},
};
const percentOf = (done: number, total: number) => (total > 0 ? Math.min(100, Math.floor((done / total) * 100)) : 0);

/** Rows for the sync-progress card: running jobs first, then the most recently updated. */
export function syncRows(jobs: readonly Layer3SyncJob[], sourceOf: (scopeKey: string) => string | undefined): SyncRow[] {
  return jobs.map(job => {
    const stores = [...job.stores].sort((a, b) => a.store_module.localeCompare(b.store_module)).map(store => ({
      code: store.store_module, name: STORES[store.store_module]?.name ?? store.store_module,
      verified: store.verified, total: store.total, failed: store.failed, percent: percentOf(store.verified, store.total),
    }));
    const verified = stores.reduce((sum, store) => sum + store.verified, 0);
    const total = stores.reduce((sum, store) => sum + store.total, 0);
    const failed = stores.reduce((sum, store) => sum + store.failed, 0);
    const running = job.state === 'RUNNING';
    const known = STATE_LABEL[job.state];
    return {
      key: job.job_id, source: sourceOf(job.scope_key) ?? job.scope_key, scopeKey: job.scope_key, version: job.manifest_version, state: job.state,
      label: running ? PHASE_LABEL[job.phase ?? ''] ?? 'Syncing' : known?.label ?? job.state,
      tone: running ? 'running' : known?.tone ?? 'neutral',
      percent: job.state === 'COMPLETED' ? 100 : percentOf(verified, total), verified, total, failed, planned: job.planned_entry_count,
      stores, startedAt: job.created_at, updatedAt: job.updated_at, active: running || job.state === 'PENDING' || job.state === 'FAILED_RETRYABLE',
    };
  }).sort((a, b) => Number(b.active) - Number(a.active) || b.updatedAt.localeCompare(a.updatedAt));
}

export const CODE_MESSAGE: Record<string, string> = {
  'L3-INTEGRITY-FAILURE': 'Pulled records do not match the manifest checksum; run a REPAIR resync or check the source.',
  'L3-M03-NOT-CONFIGURED': 'Neo4j is not configured in this process; the knowledge graph has not been updated.',
  'L3-RECEIPT-TIMEOUT': 'A store receipt did not arrive in time; the job will be retried automatically.',
};
export const codeTone = (code: string) => (/INTEGRITY|FAIL/.test(code) ? 'danger' : /TIMEOUT/.test(code) ? 'warning' : 'neutral');

export const MODE_LABEL: Record<string, string> = {VERIFY_ONLY: 'Verify', REPAIR: 'Repair', REBUILD_TEST: 'Shadow rebuild'};
export const REASON_LABEL: Record<string, string> = {INTEGRITY_FAILURE_INVESTIGATION: 'Integrity investigation', POST_MIGRATION_CHECK: 'Post-upgrade check', MANUAL_VERIFICATION: 'Manual check'};
export const MODES = [
  {key: 'VERIFY_ONLY', hint: 'Verify only, no data changes.', tone: 'running', impact: 'The knowledge store re-verifies synced data. No data is changed.'},
  {key: 'REPAIR', hint: 'Rewrite drifted records.', tone: 'warning', impact: 'The knowledge store rewrites drifted records. Served data may change; the action is audited.'},
  {key: 'REBUILD_TEST', hint: 'Rebuild in an isolated area for comparison.', tone: 'review', impact: 'The knowledge store performs a trial rebuild in an isolated area for comparison; served data is not affected.'},
] as const;
export type ResyncMode = (typeof MODES)[number]['key'];
export const REASONS = ['INTEGRITY_FAILURE_INVESTIGATION', 'POST_MIGRATION_CHECK', 'MANUAL_VERIFICATION'] as const;

export const RESULT_TONE: Record<string, {tone: string; icon: 'history' | 'refresh' | 'check' | 'x' | 'tri'}> = {
  ACCEPTED: {tone: 'running', icon: 'history'}, RUNNING: {tone: 'running', icon: 'refresh'}, COMPLETED: {tone: 'success', icon: 'check'}, FAILED: {tone: 'danger', icon: 'x'}, REBUILD_NOT_POSSIBLE: {tone: 'warning', icon: 'tri'},
};
export const RESULT_NOTE: Record<string, string> = {
  ACCEPTED: 'The knowledge store accepted the command. The final result appears in the metrics above and in the audit log by resync_id.',
  REBUILD_NOT_POSSIBLE: 'This scope\'s manifest is not eligible for a shadow rebuild (e.g. PARTIAL). Run VERIFY_ONLY or complete quality review first.',
  FAILED: 'The knowledge store reported a resync error. See the audit log by resync_id for details.',
};
