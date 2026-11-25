import {useQuery} from '@tanstack/react-query';
import {useEffect, useMemo, useState, useSyncExternalStore} from 'react';
import {z} from 'zod';
import {
  apiGet, getHealth, getKnowledgeCapabilities, getLayer3Status, isApiError, POLL, POLLING_DEFAULTS, routes,
  type ApiError, type Health, type Layer3Status,
} from '../../shared/api';
import {useSession} from '../../shared/api/SessionProvider';
import type {StatusVariant} from '../../shared/status/statusMap';
import type {IconName} from '../../shared/ui/Icon';
import type {BadgeKey} from './navigation';

// Loose projections of the routes the shell reads (field names = Python projections).
const capabilitiesSchema = z.looseObject({
  module_statuses: z.record(z.string(), z.looseObject({
    module_id: z.string(),
    display_name: z.string().optional(),
    runtime_status: z.string(),
    worker_ready: z.boolean().optional(),
    blocking_reason: z.string().nullable().optional(),
    required_action: z.string().nullable().optional(),
  })),
});
const overviewSchema = z.looseObject({
  running_runs: z.number(),
  failed_runs: z.number(),
  attention: z.array(z.looseObject({
    kind: z.string(),
    run_id: z.string().optional(),
    source_display_name: z.string().nullable().optional(),
    count: z.number().optional(),
    message: z.string().optional(),
  })),
});
const candidatesSchema = z.looseObject({items: z.array(z.looseObject({state: z.string().optional()}))});
const reviewQueueSchema = z.looseObject({total: z.number(), counts: z.record(z.string(), z.number()).default({})});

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
  return {key, icon, name, ms: `${check.duration_ms} ms`, sub: check.error_code ?? undefined, code: check.status.toUpperCase(), label: check.status};
}

function shortRun(id: string) {
  return id.length > 12 ? `${id.slice(0, 4)}…${id.slice(-4)}` : id;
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
      ? {key: 'api', icon: 'plug', name: 'API', code: health.status.toUpperCase(), label: health.status}
      : {key: 'api', icon: 'plug', name: 'API', code: input.healthError ? 'DOWN' : 'UNKNOWN', label: input.healthError ? 'không kết nối' : '—'},
    checkRow('db', 'db', 'PostgreSQL vận hành', health?.checks.operational_database),
    checkRow('migration', 'merge', 'Migration', health?.checks.migration),
    checkRow('broker', 'zap', 'Broker Redis', health?.checks.broker),
  ];
  if (input.l2) {
    const modules = Object.values(input.l2.module_statuses);
    const ready = modules.filter(item => READY_RUNTIME.has(item.runtime_status)).length;
    rows.push({key: 'l2', icon: 'logo', name: 'Layer 2', sub: `${ready}/${modules.length} module sẵn sàng`, code: ready === modules.length ? 'AVAILABLE' : 'PARTIAL', label: `${ready}/${modules.length}`});
  } else {
    const code = input.l2Error ? errorCode(input.l2Error) : 'UNKNOWN';
    rows.push({key: 'l2', icon: 'logo', name: 'Layer 2', code, label: code === 'UNKNOWN' ? '—' : code});
  }
  if (input.l3) {
    const stores = Object.entries(input.l3.store_health);
    const allUp = stores.length > 0 && stores.every(([, state]) => state === 'UP');
    const code = input.l3.capability !== 'AVAILABLE' ? input.l3.capability : allUp && input.l3.integrity_failures === 0 ? 'AVAILABLE' : 'DEGRADED';
    rows.push({key: 'l3', icon: 'pkg', name: 'Layer 3', sub: stores.map(([store, state]) => `${store} ${state}`).join(' · ') || undefined, code, label: code});
  } else {
    const code = input.l3Error ? errorCode(input.l3Error) : 'UNKNOWN';
    rows.push({key: 'l3', icon: 'pkg', name: 'Layer 3', code, label: code === 'FORBIDDEN' ? 'không có quyền' : code === 'UNKNOWN' ? '—' : code});
  }
  if (input.l4) {
    const capabilities = Object.values(input.l4.snapshot.capabilities);
    const available = capabilities.filter(item => item.state === 'AVAILABLE').length;
    const code = !input.l4.runtime_enabled ? 'DISABLED' : available === capabilities.length ? 'AVAILABLE' : 'PARTIAL';
    rows.push({key: 'l4', icon: 'sparkles', name: 'Layer 4', sub: `${available}/${capabilities.length} năng lực AVAILABLE${input.l4.runtime_enabled ? '' : ' · runtime tắt'}`, code, label: `${available}/${capabilities.length}`});
  } else {
    const code = input.l4Error ? errorCode(input.l4Error) : 'UNKNOWN';
    rows.push({key: 'l4', icon: 'sparkles', name: 'Layer 4', code, label: code === 'UNKNOWN' ? '—' : code});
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
  const scope = [session.organizationId, session.principalId, session.roles.join(',')];
  // Retry policy comes from the QueryClient (never retries not-configured / forbidden).
  const poll = POLLING_DEFAULTS;
  const health = useQuery({queryKey: ['shell', 'health'], queryFn: ({signal}) => getHealth(signal), refetchInterval: POLL.health, ...poll});
  const l2 = useQuery({queryKey: ['shell', 'l2-capabilities', ...scope], queryFn: ({signal}) => apiGet(routes.layer2Capabilities, {schema: capabilitiesSchema, signal}), refetchInterval: POLL.static, ...poll});
  const l3 = useQuery({queryKey: ['shell', 'l3-status', ...scope], queryFn: ({signal}) => getLayer3Status(signal), refetchInterval: POLL.health, ...poll});
  const l4 = useQuery({queryKey: ['shell', 'l4-capabilities', ...scope], queryFn: ({signal}) => getKnowledgeCapabilities(signal), refetchInterval: POLL.static, ...poll});
  const overview = useQuery({queryKey: ['shell', 'l2-overview', ...scope], queryFn: ({signal}) => apiGet(routes.layer2Overview, {schema: overviewSchema, signal}), refetchInterval: POLL.static, ...poll});
  const candidates = useQuery({queryKey: ['shell', 'candidates', ...scope], queryFn: ({signal}) => apiGet(routes.candidates, {schema: candidatesSchema, signal}), refetchInterval: POLL.static, ...poll});
  const reviews = useQuery({
    queryKey: ['shell', 'm08-open', ...scope],
    queryFn: ({signal}) => apiGet(routes.qualityReviewItems, {schema: reviewQueueSchema, query: {state: 'OPEN', limit: 1}, signal}),
    refetchInterval: POLL.static,
    ...poll,
  });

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
        items.push({id: `failed-run:${entry.run_id}`, variant: 'danger', icon: 'alert', title: `Run thất bại — ${entry.source_display_name ?? 'nguồn không rõ'}`, detail: `Processing Run ${shortRun(entry.run_id)} · ${entry.message ?? ''}`, link: `/pipeline/runs/${entry.run_id}`, linkLabel: 'Mở run', actionable: true, system: false});
      } else if (entry.kind === 'QUARANTINED_ASSET') {
        items.push({id: `quarantined:${entry.count ?? 0}`, variant: 'warning', icon: 'tri', title: `${entry.count ?? 0} asset được cách ly an toàn`, detail: entry.message ?? '', link: '/pipeline/runs', linkLabel: 'Xem Processing Runs', actionable: true, system: false});
      }
    }
    if (openReviews > 0) items.push({id: `m08-open:${openReviews}`, variant: 'review', icon: 'clip', title: `${openReviews.toLocaleString('vi-VN')} kết quả M06 chờ duyệt`, detail: 'Hàng đợi review M08 · trạng thái OPEN', link: '/quality/review', linkLabel: 'Mở Review Workspace', actionable: true, system: false});
    if (pendingCandidates > 0) items.push({id: `candidates:${pendingCandidates}`, variant: 'review', icon: 'ok', title: `${pendingCandidates} candidate chờ duyệt phạm vi`, detail: 'Layer 1 · duyệt trước khi publish manifest', link: '/sources/approvals', linkLabel: 'Mở Duyệt & Publish', actionable: true, system: false});
    if (l3.data && l3.data.integrity_failures > 0) items.push({id: `l3-integrity:${l3.data.integrity_failures}`, variant: 'danger', icon: 'alert', title: `Layer 3: integrity_failures = ${l3.data.integrity_failures}`, detail: 'Đồng bộ Layer 3 · cần kiểm tra receipt', link: '/catalog/storage', linkLabel: 'Mở Đồng bộ Layer 3', actionable: true, system: true});
    for (const code of l3.data?.safe_error_codes ?? []) items.push({id: `l3-code:${code}`, variant: 'warning', icon: 'tri', title: `Layer 3 báo mã ${code}`, detail: 'Mã lỗi an toàn từ L3-M04', link: '/catalog/storage', linkLabel: 'Mở Đồng bộ Layer 3', actionable: false, system: true});
    for (const row of rows.filter(item => ['db', 'migration', 'broker'].includes(item.key) && ['DOWN', 'INCOMPATIBLE'].includes(item.code))) {
      items.push({id: `health:${row.key}:${row.code}`, variant: 'danger', icon: 'alert', title: `${row.name}: ${row.label}`, detail: row.sub ?? 'Health API', link: '/monitoring/health', linkLabel: 'Mở Sức khỏe hệ thống', actionable: true, system: true});
    }
    for (const module of Object.values(l2.data?.module_statuses ?? {})) {
      if (!READY_RUNTIME.has(module.runtime_status) && module.blocking_reason) {
        items.push({id: `l2-module:${module.module_id}:${module.blocking_reason}`, variant: 'neutral', icon: 'pkg', title: `${module.module_id} chưa sẵn sàng (${module.runtime_status})`, detail: module.blocking_reason, link: '/monitoring/health', linkLabel: 'Chi tiết', actionable: false, system: true});
      }
    }
    if (l4.data && !l4.data.runtime_enabled) items.push({id: 'l4-disabled', variant: 'neutral', icon: 'sparkles', title: 'Layer 4 runtime đang tắt', detail: 'enable_layer4_unified_access_runtime = false', link: '/catalog/query', linkLabel: 'Knowledge Query', actionable: false, system: true});
    return items;
  }, [overview.data, openReviews, pendingCandidates, l3.data, rows, l2.data, l4.data]);

  const badges: Partial<Record<BadgeKey, NavBadge>> = {};
  if (pendingCandidates > 0) badges.publish = {variant: 'review', text: String(pendingCandidates)};
  if ((overview.data?.running_runs ?? 0) > 0) badges.runs = {variant: 'running', text: `${overview.data!.running_runs} đang chạy`, pulse: true};
  if (openReviews > 0) badges.review = {variant: 'review', text: openReviews.toLocaleString('vi-VN')};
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
