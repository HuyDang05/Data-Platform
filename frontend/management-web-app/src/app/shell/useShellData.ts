import {useQuery} from '@tanstack/react-query';
import {useEffect, useMemo, useState, useSyncExternalStore} from 'react';
import type {z} from 'zod';
import {isApiError, type ApiError, type Health, type Layer3Status} from '../../shared/api';
import {capabilitiesSchema, queries} from '../../shared/api/queries';
import {useSession} from '../../shared/api/SessionProvider';
import {statusLabel, type StatusVariant} from '../../shared/status/statusMap';
import type {IconName} from '../../shared/ui/Icon';
import type {BadgeKey} from './navigation';
import {humanize, platformName} from '../../shared/labels/platformLabels';

const READY_RUNTIME = new Set(['AVAILABLE', 'READY']);
const PENDING_CANDIDATE = new Set(['PENDING_APPROVAL', 'READY']);

export type HealthLevel = 'healthy' | 'degraded' | 'unhealthy' | 'offline' | 'loading';

export interface HealthRow {
  key: string;
  icon: IconName;
  name: string;
  ms?: string;
  sub?: string;
  code: string;
  label: string;
}

export interface ShellNotification {
  id: string;
  variant: StatusVariant;
  icon: IconName;
  title: string;
  detail: string;
  link: string;
  linkLabel: string;
  actionable: boolean;
  system: boolean;
}

export interface NavBadge {
  variant: StatusVariant;
  text: string;
  pulse?: boolean;
}

function errorCode(error: unknown): string {
  if (!isApiError(error)) return 'UNAVAILABLE';
  if (error.kind === 'not-configured') return 'NOT_CONFIGURED';
  if (error.kind === 'forbidden') return 'FORBIDDEN';
  return 'UNAVAILABLE';
}

function checkRow(key: string, icon: IconName, name: string, check: {status: string; duration_ms: number; error_code?: string | null} | undefined): HealthRow {
  if (!check) return {key, icon, name, code: 'UNKNOWN', label: '—'};
  return {key, icon, name, sub: check.error_code ?? undefined, code: check.status.toUpperCase(), label: statusLabel(check.status)};
}

export function healthRows(input: {
  health?: Health; healthError: unknown;
  l2?: z.infer<typeof capabilitiesSchema>; l2Error: unknown;
  l3?: Layer3Status; l3Error: unknown;
  l4?: {runtime_enabled: boolean; snapshot: {capabilities: Record<string, Record<string, unknown>>}}; l4Error: unknown;
}): HealthRow[] {
  const {health} = input;
  const rows: HealthRow[] = [
    health
      ? {key: 'api', icon: 'plug', name: 'API server', code: health.status.toUpperCase(), label: statusLabel(health.status)}
      : {key: 'api', icon: 'plug', name: 'API server', code: input.healthError ? 'DOWN' : 'UNKNOWN', label: input.healthError ? 'unreachable' : '—'},
    checkRow('db', 'db', 'Database', health?.checks.operational_database),
    checkRow('migration', 'merge', 'Database schema', health?.checks.migration),
    checkRow('broker', 'zap', 'Task queue', health?.checks.broker),
  ];
  if (input.l2) {
    const modules = Object.values(input.l2.module_statuses);
    const ready = modules.filter(item => READY_RUNTIME.has(item.runtime_status)).length;
    rows.push({key: 'l2', icon: 'logo', name: 'Data processing', code: ready === modules.length ? 'AVAILABLE' : 'PARTIAL', label: `${ready}/${modules.length}`});
  } else {
    const code = input.l2Error ? errorCode(input.l2Error) : 'UNKNOWN';
    rows.push({key: 'l2', icon: 'logo', name: 'Data processing', code, label: code === 'UNKNOWN' ? '—' : statusLabel(code)});
  }
  if (input.l3) {
    const stores = Object.entries(input.l3.store_health);
    const allUp = stores.length > 0 && stores.every(([, state]) => state === 'UP');
    const code = input.l3.capability !== 'AVAILABLE' ? input.l3.capability : allUp && input.l3.integrity_failures === 0 ? 'AVAILABLE' : 'DEGRADED';
    rows.push({key: 'l3', icon: 'pkg', name: 'Knowledge store', code, label: `${stores.filter(([, state]) => state === 'UP').length}/${stores.length}`});
  } else {
    const code = input.l3Error ? errorCode(input.l3Error) : 'UNKNOWN';
    rows.push({key: 'l3', icon: 'pkg', name: 'Knowledge store', code, label: code === 'UNKNOWN' ? '—' : statusLabel(code)});
  }
  if (input.l4) {
    const capabilities = Object.values(input.l4.snapshot.capabilities);
    const available = capabilities.filter(item => item.state === 'AVAILABLE').length;
    const code = !input.l4.runtime_enabled ? 'DISABLED' : available === capabilities.length ? 'AVAILABLE' : 'PARTIAL';
    rows.push({key: 'l4', icon: 'sparkles', name: 'Knowledge Query', code, label: input.l4.runtime_enabled ? `${available}/${capabilities.length}` : 'Off'});
  } else {
    const code = input.l4Error ? errorCode(input.l4Error) : 'UNKNOWN';
    rows.push({key: 'l4', icon: 'sparkles', name: 'Knowledge Query', code, label: code === 'UNKNOWN' ? '—' : statusLabel(code)});
  }
  return rows;
}

export function overallHealth(health: Health | undefined, healthError: unknown, rows: HealthRow[], l3?: Layer3Status): HealthLevel {
  if (!health) return healthError ? 'offline' : 'loading';
  if (health.status === 'unhealthy') return 'unhealthy';
  const layerProblem = rows.some(row => ['l2', 'l3', 'l4'].includes(row.key) && ['DEGRADED', 'PARTIAL', 'DOWN'].includes(row.code));
  if (health.status === 'degraded' || layerProblem || (l3?.integrity_failures ?? 0) > 0) return 'degraded';
  return 'healthy';
}

export function useShellData() {
  const {session} = useSession();
  const health = useQuery(queries.health());
  const l2 = useQuery(queries.layer2Capabilities(session));
  const l3 = useQuery(queries.layer3Status(session));
  const l4 = useQuery(queries.knowledgeCapabilities(session));
  const overview = useQuery(queries.layer2Overview(session));
  const candidates = useQuery(queries.candidates(session));
  const reviews = useQuery(queries.m08OpenReviews(session));

  const rows = useMemo(() => healthRows({
    health: health.data, healthError: health.error,
    l2: l2.data, l2Error: l2.error,
    l3: l3.data, l3Error: l3.error,
    l4: l4.data, l4Error: l4.error,
  }), [health.data, health.error, l2.data, l2.error, l3.data, l3.error, l4.data, l4.error]);
  const level = overallHealth(health.data, health.error, rows, l3.data);

  const pendingCandidates = candidates.data?.items.filter(item => PENDING_CANDIDATE.has(item.state ?? '')).length ?? 0;
  const openReviews = reviews.data ? (reviews.data.counts.OPEN ?? reviews.data.total) : 0;

  const notifications = useMemo<ShellNotification[]>(() => {
    const items: ShellNotification[] = [];
    for (const entry of overview.data?.attention ?? []) {
      if (entry.kind === 'FAILED_RUN' && entry.run_id) {
        items.push({id: `failed-run:${entry.run_id}`, variant: 'danger', icon: 'alert', title: `Processing run failed — ${entry.source_display_name ?? 'unknown source'}`, detail: humanize(entry.message ?? ''), link: `/pipeline/runs/${entry.run_id}`, linkLabel: 'Open processing run', actionable: true, system: false});
      } else if (entry.kind === 'QUARANTINED_ASSET') {
        items.push({id: `quarantined:${entry.count ?? 0}`, variant: 'warning', icon: 'tri', title: `${entry.count ?? 0} assets safely quarantined`, detail: humanize(entry.message ?? ''), link: '/pipeline/runs', linkLabel: 'View processing runs', actionable: true, system: false});
      }
    }
    if (openReviews > 0) items.push({id: `m08-open:${openReviews}`, variant: 'review', icon: 'clip', title: `${openReviews.toLocaleString('en-GB')} results awaiting review`, detail: '', link: '/quality/review', linkLabel: 'Open Review', actionable: true, system: false});
    if (pendingCandidates > 0) items.push({id: `candidates:${pendingCandidates}`, variant: 'review', icon: 'ok', title: `${pendingCandidates} candidates awaiting publish approval`, detail: '', link: '/sources/approvals', linkLabel: 'Open Approvals', actionable: true, system: false});
    if (l3.data && l3.data.integrity_failures > 0) items.push({id: `l3-integrity:${l3.data.integrity_failures}`, variant: 'danger', icon: 'alert', title: `Knowledge store has ${l3.data.integrity_failures} integrity errors`, detail: 'Resync required', link: '/catalog/storage', linkLabel: 'Open Knowledge Store Sync', actionable: true, system: true});
    for (const code of l3.data?.safe_error_codes ?? []) items.push({id: `l3-code:${code}`, variant: 'warning', icon: 'tri', title: `Knowledge store reported code ${code}`, detail: '', link: '/catalog/storage', linkLabel: 'Open Knowledge Store Sync', actionable: false, system: true});
    for (const row of rows.filter(item => ['db', 'migration', 'broker'].includes(item.key) && ['DOWN', 'INCOMPATIBLE'].includes(item.code))) {
      items.push({id: `health:${row.key}:${row.code}`, variant: 'danger', icon: 'alert', title: `${row.name}: ${row.label}`, detail: row.sub ?? '', link: '/monitoring/health', linkLabel: 'Open System Health', actionable: true, system: true});
    }
    for (const module of Object.values(l2.data?.module_statuses ?? {})) {
      if (!READY_RUNTIME.has(module.runtime_status) && module.blocking_reason) {
        items.push({id: `l2-module:${module.module_id}:${module.blocking_reason}`, variant: 'neutral', icon: 'pkg', title: `${platformName(module.module_id)} not ready`, detail: humanize(module.blocking_reason), link: '/monitoring/health', linkLabel: 'Details', actionable: false, system: true});
      }
    }
    if (l4.data && !l4.data.runtime_enabled) items.push({id: 'l4-disabled', variant: 'neutral', icon: 'sparkles', title: 'Knowledge query is disabled', detail: '', link: '/catalog/query', linkLabel: 'Knowledge Query', actionable: false, system: true});
    return items;
  }, [overview.data, openReviews, pendingCandidates, l3.data, rows, l2.data, l4.data]);

  const badges: Partial<Record<BadgeKey, NavBadge>> = {};
  if (pendingCandidates > 0) badges.publish = {variant: 'review', text: String(pendingCandidates)};
  if ((overview.data?.running_runs ?? 0) > 0) badges.runs = {variant: 'running', text: `${overview.data!.running_runs} running`, pulse: true};
  if (openReviews > 0) badges.review = {variant: 'review', text: openReviews.toLocaleString('en-GB')};
  const dangerCount = notifications.filter(item => item.variant === 'danger').length;
  if (dangerCount > 0) badges.alerts = {variant: 'danger', text: String(dangerCount)};

  const firstSeen = useFirstSeen(notifications.map(item => item.id));

  return {
    health: health.data,
    healthError: health.error as ApiError | null,
    healthUpdatedAt: health.dataUpdatedAt,
    level,
    rows,
    badges,
    notifications,
    firstSeen,
  };
}

const SEEN_KEY = 'dp.control-plane.notifications.seen.v1';
const READ_KEY = 'dp.control-plane.notifications.read.v1';

function readMap(key: string): Record<string, number> {
  try {
    const value: unknown = JSON.parse(globalThis.localStorage?.getItem(key) ?? '{}');
    return value && typeof value === 'object' ? value as Record<string, number> : {};
  } catch {
    return {};
  }
}

function writeMap(key: string, value: Record<string, number>) {
  try {
    globalThis.localStorage?.setItem(key, JSON.stringify(value));
  } catch {
    // Storage blocked: state stays in memory for this tab.
  }
}

/**
 * When each aggregated signal was first observed by this browser (alerts have no server store).
 * A tiny external store: the effect records ids, the hook reads a stable snapshot.
 */
const seenStore = (() => {
  let snapshot: Record<string, number> = readMap(SEEN_KEY);
  const listeners = new Set<() => void>();
  return {
    get: () => snapshot,
    subscribe: (listener: () => void) => { listeners.add(listener); return () => { listeners.delete(listener); }; },
    observe: (ids: string[]) => {
      const now = Date.now();
      const next: Record<string, number> = {};
      ids.forEach(id => { next[id] = snapshot[id] ?? now; });
      const changed = ids.length !== Object.keys(snapshot).length || ids.some(id => snapshot[id] === undefined);
      if (!changed) return;
      snapshot = next;
      writeMap(SEEN_KEY, next);
      listeners.forEach(listener => listener());
    },
  };
})();

function useFirstSeen(ids: string[]): Record<string, number> {
  const signature = ids.join('|');
  useEffect(() => { seenStore.observe(signature ? signature.split('|') : []); }, [signature]);
  return useSyncExternalStore(seenStore.subscribe, seenStore.get, seenStore.get);
}

export function useReadNotifications() {
  const [read, setRead] = useState<Record<string, number>>(() => readMap(READ_KEY));
  const markAll = (ids: string[]) => {
    const next = {...read};
    ids.forEach(id => { next[id] = Date.now(); });
    writeMap(READ_KEY, next);
    setRead(next);
  };
  return {read, markAll};
}
