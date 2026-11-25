import {z} from 'zod';
import {apiGet, routes, type SessionIdentity} from '../../../shared/api';
import {POLL, POLLING_DEFAULTS} from '../../../shared/api/polling';
import type {StatusVariant} from '../../../shared/status/statusMap';

const rec = z.record(z.string(), z.unknown());

export const configVersionSchema = z.looseObject({
  config_version_id: z.string(),
  version_no: z.number(),
  status: z.string(),
  source_type: z.string().optional(),
  endpoint: rec.optional(),
  scope: rec.optional(),
  credential_ref_id: z.string().optional(),
  credential_type: z.string().optional(),
  tls_profile_ref: z.string().nullable().optional(),
  adapter_pin: rec.nullable().optional(),
  canonical_hash: z.string().optional(),
  change_summary: z.string().nullable().optional(),
  created_by: z.string().optional(),
  created_at: z.string(),
});
export type ConfigVersion = z.infer<typeof configVersionSchema>;

export const assetSchema = z.looseObject({
  asset_id: z.string(),
  kind: z.string(),
  identity: z.string(),
  parent: z.string().nullable().optional(),
  hierarchy: z.array(rec).optional(),
  technical_metadata: rec.optional(),
  eligibility_state: z.string(),
  eligibility_reason: z.string().optional(),
  fact_origin: z.string().optional(),
  provenance: rec.optional(),
  candidate_id: z.string().optional(),
  candidate_checksum: z.string().optional(),
  policy_version: z.string().optional(),
});
export type Asset = z.infer<typeof assetSchema>;

export const activitySchema = z.looseObject({
  event_id: z.string().optional(),
  principal_id: z.string().optional(),
  action: z.string(),
  result: z.string().optional(),
  reason: z.string().nullable().optional(),
  correlation_id: z.string().optional(),
  occurred_at: z.string(),
});
export type Activity = z.infer<typeof activitySchema>;

export const sourceDetailSchema = z.looseObject({
  source_id: z.string(),
  source_key: z.string(),
  display_name: z.string(),
  connector_key: z.string(),
  lifecycle: z.string(),
  validation_state: z.string(),
  discovery_state: z.string(),
  publication_state: z.string().optional(),
  technical_owner_id: z.string().nullable().optional(),
  business_owner_id: z.string().nullable().optional(),
  updated_at: z.string(),
  credential_ref: z.string().optional(),
  allowed_actions: z.array(z.string()).default([]),
  configuration_versions: z.array(configVersionSchema).default([]),
  assets: z.array(assetSchema).default([]),
  activity: z.array(activitySchema).default([]),
});
export type SourceDetail = z.infer<typeof sourceDetailSchema>;

export const runSchema = z.looseObject({
  run_id: z.string(),
  source_id: z.string().optional(),
  kind: z.string(),
  state: z.string(),
  progress: z.number().default(0),
  current_step: z.string().nullable().optional(),
  created_at: z.string(),
  completed_at: z.string().nullable().optional(),
  allowed_actions: z.array(z.string()).default([]),
});
export type RunItem = z.infer<typeof runSchema>;
export const runsSchema = z.looseObject({items: z.array(runSchema)});

export const manifestSchema = z.looseObject({
  manifest_id: z.string(),
  manifest_version: z.number(),
  status: z.string(),
  published_at: z.string(),
  checksum: z.string(),
  handoff_state: z.string().optional(),
  adapter: rec.nullable().optional(),
  assets: z.array(z.unknown()).default([]),
  provenance: rec.optional(),
  config_version_id: z.string().optional(),
  candidate_id: z.string().optional(),
});
export type ManifestItem = z.infer<typeof manifestSchema>;
export const manifestsSchema = z.looseObject({items: z.array(manifestSchema)});

export const handoffSchema = z.looseObject({
  manifest_version: z.number().optional(),
  source_reference: z.string().optional(),
  config_reference: z.string().optional(),
  eligible_assets: z.array(z.unknown()).default([]),
  read_reference: z.looseObject({
    reference_id: z.string(),
    audience: z.string(),
    allowed_operation: z.string().optional(),
    expires_at: z.string().optional(),
    revocation_state: z.string().optional(),
  }),
  publication_timestamp: z.string().optional(),
  integrity_checksum: z.string().optional(),
  delivery_state: z.string().optional(),
});
export type Handoff = z.infer<typeof handoffSchema>;

export const layer2RunRowsSchema = z.looseObject({
  items: z.array(z.looseObject({run_id: z.string(), state: z.string().optional(), source_id: z.string().nullable().optional(), manifest_id: z.string().nullable().optional()})),
});
export const queuedSchema = z.looseObject({run_id: z.string().optional()});

const scopeOf = (session: SessionIdentity) => [session.organizationId, session.roles.join(',')] as const;

export const detailQueries = {
  source: (session: SessionIdentity, sourceId: string) => ({
    queryKey: ['source', sourceId, ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.source(sourceId), {schema: sourceDetailSchema, signal}),
    refetchInterval: POLL.running,
    ...POLLING_DEFAULTS,
  }),
  runs: (session: SessionIdentity) => ({
    queryKey: ['runs', 'layer1', ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.layer1Runs, {schema: runsSchema, signal}),
    refetchInterval: POLL.running,
    ...POLLING_DEFAULTS,
  }),
  manifests: (session: SessionIdentity, sourceId: string) => ({
    queryKey: ['manifests', sourceId, ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.sourceManifests(sourceId), {schema: manifestsSchema, signal}),
    refetchInterval: POLL.static,
    ...POLLING_DEFAULTS,
  }),
  handoff: (session: SessionIdentity, manifestId: string) => ({
    queryKey: ['handoff', manifestId, ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.manifestHandoff(manifestId), {schema: handoffSchema, signal}),
    retry: false,
    refetchInterval: false as const,
  }),
  layer2Runs: (session: SessionIdentity) => ({
    queryKey: ['layer2-runs', 'for-source', ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.layer2Runs, {schema: layer2RunRowsSchema, query: {page_size: 100}, signal}),
    refetchInterval: POLL.static,
    ...POLLING_DEFAULTS,
  }),
  liveRun: (session: SessionIdentity, runId: string) => ({
    queryKey: ['run', runId, ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.layer1Run(runId), {schema: runSchema, signal}),
    refetchInterval: (query: {state: {data: RunItem | undefined}}) => (query.state.data && !isActive(query.state.data.state) ? false as const : 2000),
    ...POLLING_DEFAULTS,
  }),
};

export const isActive = (state: string) => state === 'QUEUED' || state === 'RUNNING';

export const LIFECYCLE: Record<string, string> = {DRAFT: 'Bản nháp', ACTIVE: 'Đang hiệu lực', DISABLED: 'Đã tắt', ARCHIVED: 'Đã lưu trữ'};
export const RUN_STATE: Record<string, string> = {QUEUED: 'Xếp hàng', RUNNING: 'Đang chạy', SUCCEEDED: 'Thành công', PARTIAL: 'Một phần', FAILED: 'Thất bại', CANCELLED: 'Đã hủy', EXPIRED: 'Hết hạn', NOT_RUN: 'Chưa chạy'};
export const ELIGIBILITY: Record<string, string> = {ELIGIBLE: 'Đủ điều kiện', NEEDS_REVIEW: 'Cần review', OUT_OF_SCOPE: 'Ngoài phạm vi'};
export const ELIGIBILITY_VARIANT: Record<string, StatusVariant> = {ELIGIBLE: 'success', NEEDS_REVIEW: 'review', OUT_OF_SCOPE: 'neutral'};
export const CONFIG_STATUS: Record<string, string> = {DRAFT: 'Bản nháp', VALIDATED: 'Đã xác thực', PUBLISHED: 'Đã publish', SUPERSEDED: 'Đã thay thế', REJECTED: 'Bị từ chối', ACTIVE: 'Đang hiệu lực'};
export const MANIFEST_STATUS: Record<string, string> = {CURRENT: 'Hiện hành', SUPERSEDED: 'Đã thay thế'};

export function durationText(startIso: string | null | undefined, endIso: string | null | undefined, now?: number): string {
  if (!startIso) return '—';
  const start = Date.parse(startIso);
  const end = endIso ? Date.parse(endIso) : now;
  if (Number.isNaN(start) || end === undefined || Number.isNaN(end)) return '—';
  const seconds = Math.max(0, (end - start) / 1000);
  if (seconds < 60) return `${new Intl.NumberFormat('vi-VN', {maximumFractionDigits: 1}).format(seconds)} s`;
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes} phút ${Math.round(seconds % 60)} s`;
  return `${Math.floor(minutes / 60)} giờ ${minutes % 60} phút`;
}

export function relativeTime(iso: string | null | undefined, now: number): string {
  if (!iso) return '—';
  const then = Date.parse(iso);
  if (Number.isNaN(then)) return '—';
  const seconds = Math.max(0, Math.round((now - then) / 1000));
  if (seconds < 60) return 'vừa xong';
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes} phút trước`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} giờ trước`;
  return `${Math.round(hours / 24)} ngày trước`;
}

const stamp = new Intl.DateTimeFormat('vi-VN', {year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false, timeZone: 'Asia/Ho_Chi_Minh'});
export const formatStamp = (iso: string | null | undefined) => (iso && !Number.isNaN(Date.parse(iso)) ? stamp.format(new Date(iso)) : '—');

// ---- configuration view -----------------------------------------------------------------

const SENSITIVE = /password|secret|token|private_key|service_account|raw_payload|content/i;

/** Remove anything that looks like a secret; the gateway already sanitizes, this is defence in depth. */
export function sanitize(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(sanitize);
  if (value && typeof value === 'object') {
    return Object.fromEntries(Object.entries(value as Record<string, unknown>).filter(([key]) => !SENSITIVE.test(key)).map(([key, item]) => [key, sanitize(item)]));
  }
  return value;
}

export function configView(version: ConfigVersion) {
  return sanitize({
    version_no: version.version_no,
    status: version.status,
    source_type: version.source_type,
    endpoint: version.endpoint ?? {},
    scope: version.scope ?? {},
    tls_profile_ref: version.tls_profile_ref ?? null,
    adapter_pin: version.adapter_pin ?? null,
  });
}

export const configLines = (version: ConfigVersion) => JSON.stringify(configView(version), null, 2).split('\n');

export interface DiffRow {left: {n: number; kind: 'same' | 'del' | 'none'; text: string}; right: {n: number; kind: 'same' | 'add' | 'none'; text: string}}

/** Line diff by longest common subsequence — enough for the small sanitized config documents. */
export function diffLines(before: readonly string[], after: readonly string[]): {rows: DiffRow[]; added: number; removed: number} {
  const m = before.length;
  const n = after.length;
  const table: number[][] = Array.from({length: m + 1}, () => new Array<number>(n + 1).fill(0));
  for (let i = m - 1; i >= 0; i -= 1) {
    for (let j = n - 1; j >= 0; j -= 1) {
      table[i]![j] = before[i] === after[j] ? table[i + 1]![j + 1]! + 1 : Math.max(table[i + 1]![j]!, table[i]![j + 1]!);
    }
  }
  const rows: DiffRow[] = [];
  let i = 0;
  let j = 0;
  let added = 0;
  let removed = 0;
  while (i < m || j < n) {
    if (i < m && j < n && before[i] === after[j]) {
      rows.push({left: {n: i + 1, kind: 'same', text: before[i]!}, right: {n: j + 1, kind: 'same', text: after[j]!}});
      i += 1; j += 1;
    } else if (j < n && (i === m || table[i]![j + 1]! >= table[i + 1]![j]!)) {
      rows.push({left: {n: 0, kind: 'none', text: ''}, right: {n: j + 1, kind: 'add', text: after[j]!}});
      j += 1; added += 1;
    } else {
      rows.push({left: {n: i + 1, kind: 'del', text: before[i]!}, right: {n: 0, kind: 'none', text: ''}});
      i += 1; removed += 1;
    }
  }
  return {rows, added, removed};
}

// ---- assets -----------------------------------------------------------------------------

export interface TreeNode {asset: Asset; depth: number; children: number; open: boolean}

export function assetCounts(assets: readonly Asset[]) {
  const counts = {ELIGIBLE: 0, NEEDS_REVIEW: 0, OUT_OF_SCOPE: 0} as Record<string, number>;
  for (const asset of assets) counts[asset.eligibility_state] = (counts[asset.eligibility_state] ?? 0) + 1;
  return counts;
}

/** Flatten the parent/identity hierarchy into visible rows (only expanded branches). */
export function visibleTree(assets: readonly Asset[], expanded: ReadonlySet<string>): TreeNode[] {
  const identities = new Set(assets.map(asset => asset.identity));
  const children = new Map<string, Asset[]>();
  const roots: Asset[] = [];
  for (const asset of assets) {
    if (asset.parent && identities.has(asset.parent)) children.set(asset.parent, [...(children.get(asset.parent) ?? []), asset]);
    else roots.push(asset);
  }
  const rows: TreeNode[] = [];
  const walk = (asset: Asset, depth: number) => {
    const kids = children.get(asset.identity) ?? [];
    const open = expanded.has(asset.identity);
    rows.push({asset, depth, children: kids.length, open});
    if (open) kids.forEach(kid => walk(kid, depth + 1));
  };
  roots.forEach(root => walk(root, 0));
  return rows;
}

export const defaultExpanded = (assets: readonly Asset[]): Set<string> => {
  const identities = new Set(assets.map(asset => asset.identity));
  const parents = new Set(assets.filter(asset => asset.parent && identities.has(asset.parent)).map(asset => asset.parent as string));
  const roots = assets.filter(asset => !asset.parent || !identities.has(asset.parent));
  return new Set(roots.filter(root => parents.has(root.identity)).map(root => root.identity));
};

export function flatten(value: unknown, prefix = ''): {k: string; v: string}[] {
  if (!value || typeof value !== 'object') return [];
  return Object.entries(value as Record<string, unknown>)
    .filter(([key]) => !SENSITIVE.test(key))
    .flatMap(([key, item]) => {
      const path = prefix ? `${prefix}.${key}` : key;
      if (item && typeof item === 'object' && !Array.isArray(item)) return flatten(item, path);
      return [{k: path, v: Array.isArray(item) ? (item.length ? item.map(String).join(', ') : '—') : item == null ? '—' : String(item)}];
    });
}

export const adapterPin = (pin: Record<string, unknown> | null | undefined) => (pin && pin.key ? `${String(pin.key)}@${String(pin.version ?? '?')}` : '—');

export function pickLayer2Run(rows: z.infer<typeof layer2RunRowsSchema>['items'], sourceId: string, manifestId: string | undefined) {
  return rows.find(row => manifestId && row.manifest_id === manifestId) ?? rows.find(row => row.source_id === sourceId) ?? null;
}
