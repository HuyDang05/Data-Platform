import {z} from 'zod';
import {apiGet, routes, type SessionIdentity} from '../../../shared/api';
import {GROUP_LABEL} from '../overview/overview.model';

const nullable = z.string().nullable().optional();
export const entrySchema = z.looseObject({
  logical_id: z.string(), artifact_id: z.string(), version: z.number().default(1), checksum: z.string().default(''), producer_module: z.string().default(''), size: z.number().default(0),
  source: z.array(z.looseObject({asset_id: z.string(), display_name: nullable})).default([]),
});
export type ManifestEntry = z.infer<typeof entrySchema>;
export const manifestSchema = z.looseObject({
  manifest_id: z.string(), logical_id: z.string(), version: z.number(), lifecycle: nullable, completeness: nullable, checksum: z.string().default(''), scope_key: z.string().default(''),
  root_run_id: nullable, workflow_snapshot_id: nullable, input_root: nullable, policy_root: nullable, lineage_root: nullable, quality_report_id: nullable,
  head: z.looseObject({manifest_id: nullable, revision: z.number().default(0), is_current: z.boolean().default(false)}).nullable().optional(),
  groups: z.array(z.looseObject({kind: z.string(), count: z.number().default(0), entries: z.array(entrySchema).default([])})).default([]),
  omissions: z.looseObject({
    count: z.number().default(0), by_reason: z.record(z.string(), z.number()).default({}),
    items: z.array(z.looseObject({group_kind: z.string(), target_id: z.string(), reason_code: z.string()})).default([]),
  }).default({count: 0, by_reason: {}, items: []}),
});
export type Manifest = z.infer<typeof manifestSchema>;

const scopeOf = (session: SessionIdentity) => [session.organizationId, session.roles.join(',')] as const;
export const manifestQueries = {
  manifest: (session: SessionIdentity, manifestId: string) => ({
    queryKey: ['catalog', 'manifest-detail', manifestId, ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.qualityManifest(manifestId), {schema: manifestSchema, signal}),
    staleTime: 60_000,
  }),
};

export const GROUP_COLOR: Record<string, string> = {
  NORMALIZED_RECORDS: 'oklch(0.62 0.13 250)', NORMALIZED_TEXT: 'oklch(0.62 0.13 200)', ENTITY_RESOLUTION: 'oklch(0.66 0.14 150)',
  SEMANTIC_ARTIFACTS: 'oklch(0.7 0.14 80)', CHUNK_SETS: 'oklch(0.64 0.15 330)', EMBEDDING_SETS: 'oklch(0.55 0.13 285)', OMISSION: 'oklch(0.6 0.02 250)',
};
export const colorOf = (kind: string) => GROUP_COLOR[kind] ?? 'var(--color-text-tertiary)';

/**
 * Which Layer 3 modules receive each manifest group (layer3/materialization.py + route modules):
 * M04/M05/M06 groups → L3-M01 curated, ENTITY_RESOLUTION also → L3-M03 graph, CHUNK/EMBEDDING → L3-M02 vector,
 * and every group is registered in L3-M04 (catalog / lineage).
 */
export const ROUTE_TARGETS: Record<string, string[]> = {
  NORMALIZED_RECORDS: ['L3-M01', 'L3-M04'], NORMALIZED_TEXT: ['L3-M01', 'L3-M04'], ENTITY_RESOLUTION: ['L3-M01', 'L3-M03', 'L3-M04'],
  SEMANTIC_ARTIFACTS: ['L3-M01', 'L3-M04'], CHUNK_SETS: ['L3-M02', 'L3-M04'], EMBEDDING_SETS: ['L3-M02', 'L3-M04'],
};
export const STORE_LABEL: Record<string, string> = {'L3-M01': 'Curated store', 'L3-M02': 'Vector index', 'L3-M03': 'Knowledge graph', 'L3-M04': 'Catalog & lineage', NOMAT: 'Not materialized'};
const STORE_ORDER = ['L3-M01', 'L3-M03', 'L3-M02', 'L3-M04', 'NOMAT'];

export interface SankeyNode {id: string; x: number; y: number; h: number; color: string; label: string; sub: string; anchor: 'start' | 'end'; tx: number; ty: number; ty2: number}
export interface SankeyLink {d: string; w: number; color: string; opacity: number; dash: string; title: string}
export interface Sankey {height: number; nodes: SankeyNode[]; links: SankeyLink[]}

/** Sankey of entry counts: manifest groups (left) → Layer 3 stores (right); grey dashed branch = omission. */
export function sankey(manifest: Manifest): Sankey {
  const MINW = 2, GAP = 14, X0 = 204, X1 = 756;
  const groups = manifest.groups.filter(group => group.count > 0).map(group => ({kind: group.kind, n: group.count}));
  const omission = manifest.omissions.count;
  const flows: {from: string; to: string; n: number}[] = [];
  for (const group of groups) for (const target of ROUTE_TARGETS[group.kind] ?? ['L3-M04']) flows.push({from: group.kind, to: target, n: group.n});
  if (omission > 0) flows.push({from: 'OMISSION', to: 'NOMAT', n: omission});
  const left = [...groups.map(group => group.kind), ...(omission > 0 ? ['OMISSION'] : [])];
  const right = STORE_ORDER.filter(id => flows.some(flow => flow.to === id));
  const total = flows.reduce((sum, flow) => sum + flow.n, 0);
  const scale = Math.min(0.13, 320 / Math.max(1, total));
  const width = (n: number) => Math.max(MINW, n * scale);
  const place = (ids: string[], key: 'from' | 'to') => {
    let y = 8;
    const out: Record<string, {y: number; h: number; off: number; n: number}> = {};
    for (const id of ids) {
      const mine = flows.filter(flow => flow[key] === id);
      const h = mine.reduce((total, flow) => total + width(flow.n), 0);
      out[id] = {y, h, off: 0, n: mine.reduce((total, flow) => total + flow.n, 0)};
      y += h + GAP;
    }
    return {out, end: y};
  };
  const L = place(left, 'from');
  const R = place(right, 'to');
  const links: SankeyLink[] = flows.map(flow => {
    const w = width(flow.n), a = L.out[flow.from]!, b = R.out[flow.to]!;
    const y0 = a.y + a.off + w / 2, y1 = b.y + b.off + w / 2;
    a.off += w; b.off += w;
    const isOmission = flow.from === 'OMISSION';
    return {d: `M ${X0} ${y0.toFixed(1)} C ${X0 + 260} ${y0.toFixed(1)}, ${X1 - 260} ${y1.toFixed(1)}, ${X1} ${y1.toFixed(1)}`, w, color: colorOf(flow.from), opacity: isOmission ? 0.7 : 0.42, dash: isOmission ? '5 4' : 'none', title: `${flow.from} → ${flow.to}: ${flow.n}`};
  });
  const node = (id: string, pos: {y: number; h: number; n: number}, isLeft: boolean): SankeyNode => {
    const h = Math.max(MINW, pos.h), mid = pos.y + Math.max(8, h / 2);
    return {id, x: isLeft ? 190 : 756, y: pos.y, h, color: isLeft ? colorOf(id) : id === 'NOMAT' ? colorOf('OMISSION') : 'var(--color-primary)', label: isLeft ? GROUP_LABEL[id] ?? id : STORE_LABEL[id] ?? id, sub: `${pos.n.toLocaleString('en-GB')} entries`, anchor: isLeft ? 'end' : 'start', tx: isLeft ? 182 : 778, ty: mid - 2, ty2: mid + 11};
  };
  return {height: Math.ceil(Math.max(L.end, R.end)) + 4, links, nodes: [...left.map(id => node(id, L.out[id]!, true)), ...right.map(id => node(id, R.out[id]!, false))]};
}

export const fmt = (value: number | null | undefined) => (value == null ? '—' : new Intl.NumberFormat('en-GB').format(value));
export function sizeText(bytes: number): string {
  if (bytes >= 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  return `${(bytes / 1024).toFixed(1)} KB`;
}
export const shortHash = (value: string) => (value.length > 22 ? `${value.slice(0, 12)}…${value.slice(-8)}` : value);
export const assetsOf = (entry: ManifestEntry) => entry.source.map(source => source.display_name ?? source.asset_id).join(', ') || '— (run level)';
export const filterEntries = (entries: ManifestEntry[], q: string) => {
  const needle = q.trim().toLowerCase();
  return needle ? entries.filter(entry => `${entry.logical_id} ${assetsOf(entry)}`.toLowerCase().includes(needle)) : entries;
};

export const SEALS = ['checksum', 'input_root', 'policy_root', 'lineage_root', 'workflow_snapshot_id', 'root_run_id'] as const;
export const sealRows = (manifest: Manifest): {key: string; value: string}[] => SEALS.map(key => ({key, value: String(manifest[key] ?? '')})).filter(row => row.value);

/** Sanitised projection for the JSON tab: seals and counts, never entry payloads. */
export function projection(manifest: Manifest): Record<string, unknown> {
  return {
    manifest_id: manifest.manifest_id, logical_id: manifest.logical_id, version: manifest.version, lifecycle: manifest.lifecycle, completeness: manifest.completeness,
    scope_key: manifest.scope_key, head: manifest.head ?? null, quality_report_id: manifest.quality_report_id ?? null,
    seal: Object.fromEntries(sealRows(manifest).map(row => [row.key, row.value])),
    groups: manifest.groups.map(group => ({kind: group.kind, count: group.count})),
    omission: {count: manifest.omissions.count, by_reason: manifest.omissions.by_reason},
  };
}
