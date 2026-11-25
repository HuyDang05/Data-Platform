import {z} from 'zod';
import {apiGet, routes, type Catalog, type SessionIdentity} from '../../../shared/api';

type CatalogScope = Catalog['items'][number];
type CatalogVersion = CatalogScope['versions'][number];

const nullable = z.string().nullable().optional();
/** Per-scope breakdown of the current manifest (entries by group, omissions). */
export const manifestSchema = z.looseObject({
  manifest_id: z.string(), version: z.number().optional(), lifecycle: nullable, completeness: nullable, checksum: nullable,
  head: z.looseObject({is_current: z.boolean().default(false)}).nullable().optional(),
  groups: z.array(z.looseObject({kind: z.string(), count: z.number().default(0)})).default([]),
  omissions: z.looseObject({count: z.number().default(0)}).optional(),
});
export type ManifestBreakdown = z.infer<typeof manifestSchema>;

const scopeOf = (session: SessionIdentity) => [session.organizationId, session.roles.join(',')] as const;
export const catalogQueries = {
  manifest: (session: SessionIdentity, manifestId: string) => ({
    queryKey: ['catalog', 'manifest', manifestId, ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.qualityManifest(manifestId), {schema: manifestSchema, signal}),
    staleTime: 60_000,
  }),
};

export const GROUP_LABEL: Record<string, string> = {
  NORMALIZED_RECORDS: 'Bản ghi chuẩn hóa', NORMALIZED_TEXT: 'Văn bản chuẩn hóa', ENTITY_RESOLUTION: 'Thực thể', SEMANTIC_ARTIFACTS: 'Ngữ nghĩa', CHUNK_SETS: 'Chunk', EMBEDDING_SETS: 'Embedding',
};
export const GROUP_COLOR: Record<string, string> = {
  NORMALIZED_RECORDS: 'oklch(0.62 0.13 250)', NORMALIZED_TEXT: 'oklch(0.62 0.13 200)', ENTITY_RESOLUTION: 'oklch(0.66 0.14 150)',
  SEMANTIC_ARTIFACTS: 'oklch(0.7 0.14 80)', CHUNK_SETS: 'oklch(0.64 0.15 330)', EMBEDDING_SETS: 'oklch(0.55 0.13 285)',
};
export const GATE_TONE: Record<string, {tone: string; icon: 'check' | 'scan' | 'x'}> = {PASS: {tone: 'success', icon: 'check'}, REVIEW_REQUIRED: {tone: 'review', icon: 'scan'}, FAIL: {tone: 'danger', icon: 'x'}};

export const fmt = (value: number | null | undefined) => (value == null ? '—' : new Intl.NumberFormat('vi-VN').format(value));
export const scopeName = (scope: CatalogScope) => scope.source_display_name ?? scope.scope_key;
export const monogram = (name: string) => name.split(/[\s_\-.—:]+/).filter(Boolean).slice(0, 2).map(part => part[0]!.toUpperCase()).join('') || '?';
export const when = (iso: string | null | undefined) => (iso ? new Date(iso).toLocaleString('vi-VN', {dateStyle: 'short', timeStyle: 'short'}) : '—');
export const scoreText = (bp: number | null | undefined) => (bp == null ? '—' : `${(bp / 100).toFixed(2).replace('.', ',')}%`);

export interface HistoryRow {scope: CatalogScope; version: CatalogVersion; current: boolean}
/** Every manifest version of every scope (newest scope first), optionally restricted to one scope. */
export function history(catalog: Catalog, scopeKey: string): HistoryRow[] {
  return catalog.items.filter(scope => !scopeKey || scope.scope_key === scopeKey).flatMap(scope => scope.versions.map(version => ({scope, version, current: version.manifest_id === scope.head?.manifest_id})))
    .sort((a, b) => (b.version.evaluated_at ?? '').localeCompare(a.version.evaluated_at ?? ''));
}

export interface GroupSlice {kind: string; label: string; n: number; color: string}
export function groupSlices(manifest: ManifestBreakdown | undefined): GroupSlice[] {
  return (manifest?.groups ?? []).filter(group => group.count > 0).map(group => ({kind: group.kind, label: GROUP_LABEL[group.kind] ?? group.kind, n: group.count, color: GROUP_COLOR[group.kind] ?? 'var(--color-text-tertiary)'}));
}
export const groupTotal = (slices: GroupSlice[]) => slices.reduce((total, slice) => total + slice.n, 0);

export function layer3Chip(scope: CatalogScope, layer3: Catalog['layer3']): {label: string; tone: string} {
  if (layer3 === 'FORBIDDEN') return {label: 'Layer 3: không đủ quyền đọc', tone: 'neutral'};
  if (layer3 === 'NOT_CONFIGURED') return {label: 'Layer 3 chưa bật', tone: 'neutral'};
  const head = scope.layer3_head;
  if (!head) return {label: 'Layer 3: chưa có head', tone: 'warning'};
  const synced = head.manifest_id === scope.head?.manifest_id;
  return {label: `Layer 3 · ${head.status}${head.manifest_version != null ? ` · v${head.manifest_version}` : ''}${synced ? '' : ' · lệch L2'}`, tone: head.status === 'CURRENT' && synced ? 'success' : 'warning'};
}
