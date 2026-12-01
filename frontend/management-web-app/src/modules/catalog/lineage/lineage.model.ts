import type {Catalog, LineageTrace, LineageTraceRequest} from '../../../shared/api';

export type TraceNode = LineageTrace['nodes'][number];
export type TraceEdge = LineageTrace['edges'][number];

export const ANCHOR_KINDS = ['MANIFEST', 'ARTIFACT', 'ENTITY', 'CHUNK', 'CLAIM', 'CATALOG_OBJECT', 'SOURCE_REFERENCE'] as const;
export const DIRECTIONS = [{value: 'BOTH', label: 'Both'}, {value: 'UPSTREAM', label: 'Upstream'}, {value: 'DOWNSTREAM', label: 'Downstream'}] as const;
export type Direction = (typeof DIRECTIONS)[number]['value'];
export const MAX_DEPTH = 4;

export interface TraceParams {kind: LineageTraceRequest['anchor_kind']; anchor: string; direction: Direction; depth: number}

/** Left → right: where data comes from → what is derived from it. */
export const KIND_ORDER = ['L1_MANIFEST', 'SOURCE_REFERENCE', 'L2_RUN', 'EVIDENCE', 'ARTIFACT', 'MANIFEST', 'CATALOG_OBJECT', 'STORE_OBJECT', 'UNKNOWN'] as const;
export const KIND_COLOR: Record<string, string> = {
  L1_MANIFEST: 'oklch(0.58 0.1 250)', SOURCE_REFERENCE: 'oklch(0.6 0.1 200)', L2_RUN: 'oklch(0.6 0.12 160)', EVIDENCE: 'oklch(0.62 0.12 110)',
  ARTIFACT: 'oklch(0.62 0.13 80)', MANIFEST: 'oklch(0.6 0.14 30)', CATALOG_OBJECT: 'oklch(0.58 0.14 320)', STORE_OBJECT: 'oklch(0.55 0.12 285)', UNKNOWN: 'var(--color-text-tertiary)',
};
export const layerOf = (node: TraceNode): string => {
  if (node.kind === 'L1_MANIFEST' || node.kind === 'SOURCE_REFERENCE') return 'L1';
  if (node.kind === 'CATALOG_OBJECT') return 'L3-M04';
  if (node.kind === 'STORE_OBJECT') return String(node.safe_metadata.store_module ?? 'L3');
  return 'L2';
};
export const STATE_TONE: Record<string, string> = {VERIFIED: 'success', PARTIAL: 'warning', MISSING: 'danger', REVOKED: 'neutral', BROKEN: 'danger'};

export function mergeTraces(pages: LineageTrace[]): LineageTrace | undefined {
  const first = pages[0];
  if (!first) return undefined;
  const nodes = new Map<string, TraceNode>();
  const edges = new Map<string, TraceEdge>();
  for (const page of pages) {
    for (const node of page.nodes) if (!nodes.has(node.public_id) || node.catalogued) nodes.set(node.public_id, node);
    for (const edge of page.edges) edges.set(edge.edge_id, edge);
  }
  const last = pages[pages.length - 1]!;
  return {
    ...first, nodes: [...nodes.values()], edges: [...edges.values()], next_cursor: last.next_cursor,
    missing_links: [...new Set(pages.flatMap(page => page.missing_links))].sort(),
    truncated_node_ids: [...new Set(pages.flatMap(page => page.truncated_node_ids))],
    budget: {...last.budget, exhausted: pages.some(page => page.budget.exhausted)},
    completeness: pages.some(page => page.completeness === 'MISSING') ? 'MISSING' : pages.some(page => page.completeness === 'PARTIAL') ? 'PARTIAL' : first.completeness,
  };
}

export const NODE_W = 196;
export const NODE_H = 66;
const COL_GAP = 124;
const ROW_GAP = 18;
const PAD = 16;

export interface PlacedNode {node: TraceNode; x: number; y: number}
export interface PlacedEdge {edge: TraceEdge; d: string; arrow: string; lx: number; ly: number; width: number; dash: string; tone: string}
export interface Layout {width: number; height: number; nodes: PlacedNode[]; edges: PlacedEdge[]}

/** Layered layout: one column per node kind present (in KIND_ORDER), nodes stacked by id. */
export function layout(trace: LineageTrace): Layout {
  const kinds = KIND_ORDER.filter(kind => trace.nodes.some(node => (KIND_ORDER as readonly string[]).includes(node.kind) ? node.kind === kind : kind === 'UNKNOWN'));
  const columnOf = (node: TraceNode) => Math.max(0, kinds.indexOf(((KIND_ORDER as readonly string[]).includes(node.kind) ? node.kind : 'UNKNOWN') as (typeof KIND_ORDER)[number]));
  const rows = new Map<number, number>();
  const placed = new Map<string, PlacedNode>();
  for (const node of [...trace.nodes].sort((a, b) => a.public_id.localeCompare(b.public_id))) {
    const column = columnOf(node);
    const row = rows.get(column) ?? 0;
    rows.set(column, row + 1);
    placed.set(node.public_id, {node, x: PAD + column * (NODE_W + COL_GAP), y: PAD + row * (NODE_H + ROW_GAP)});
  }
  const edges: PlacedEdge[] = [];
  for (const edge of trace.edges) {
    const a = placed.get(edge.to_id), b = placed.get(edge.from_id); // to_id is the origin, from_id the derived object
    if (!a || !b) continue;
    const [left, right] = a.x <= b.x ? [a, b] : [b, a];
    const x0 = left.x + NODE_W, y0 = left.y + NODE_H / 2, x1 = right.x, y1 = right.y + NODE_H / 2;
    const same = left.x === right.x;
    const d = same ? `M ${left.x + NODE_W} ${y0} C ${left.x + NODE_W + 50} ${y0}, ${left.x + NODE_W + 50} ${y1}, ${right.x + NODE_W} ${y1}` : `M ${x0} ${y0} C ${x0 + 60} ${y0}, ${x1 - 60} ${y1}, ${x1} ${y1}`;
    const tipX = same ? right.x + NODE_W : x1, tipY = y1;
    const dir = same ? -1 : 1;
    edges.push({
      edge, d, arrow: `${tipX},${tipY} ${tipX - 8 * dir},${tipY - 4} ${tipX - 8 * dir},${tipY + 4}`, lx: (x0 + x1) / 2, ly: (y0 + y1) / 2 - 4, width: edge.required ? 2.4 : 1.4,
      dash: edge.state === 'BROKEN' ? '6 4' : edge.state === 'REVOKED' ? '2 4' : 'none', tone: edge.state === 'BROKEN' ? 'danger' : edge.state === 'REVOKED' ? 'neutral' : 'ok',
    });
  }
  const maxRows = Math.max(1, ...rows.values());
  return {width: PAD * 2 + kinds.length * NODE_W + Math.max(0, kinds.length - 1) * COL_GAP, height: PAD * 2 + maxRows * NODE_H + (maxRows - 1) * ROW_GAP, nodes: [...placed.values()], edges};
}

export interface Adjacent {dir: 'in' | 'ra'; kind: string; other: TraceNode | undefined; otherId: string}
/** Edges touching one node: "vào" = it is derived from the other end, "ra" = the other end derives from it. */
export function adjacent(trace: LineageTrace, nodeId: string): Adjacent[] {
  const byId = new Map(trace.nodes.map(node => [node.public_id, node]));
  const out: Adjacent[] = [];
  for (const edge of trace.edges) {
    if (edge.from_id === nodeId) out.push({dir: 'in', kind: edge.kind, otherId: edge.to_id, other: byId.get(edge.to_id)});
    else if (edge.to_id === nodeId) out.push({dir: 'ra', kind: edge.kind, otherId: edge.from_id, other: byId.get(edge.from_id)});
  }
  return out;
}

export const shortId = (id: string) => (id.length > 30 ? `${id.slice(0, 18)}…${id.slice(-8)}` : id);
/** Where a typed lineage id can be opened in the Control Plane, if anywhere. */
export function linksOf(node: TraceNode): {label: string; to: string}[] {
  const manifest = /^m08-manifest:([^@]+)@/.exec(node.public_id);
  if (manifest) return [{label: 'Open manifest', to: `/catalog/manifests/${encodeURIComponent(manifest[1]!)}`}];
  const source = /^source:([0-9a-f-]{8,})$/i.exec(node.public_id);
  if (source) return [{label: 'Open source', to: `/sources/${encodeURIComponent(source[1]!)}`}];
  return [];
}

export interface DefaultAnchor {kind: 'MANIFEST'; anchor: string; scopeKey: string}
/** Typed anchor id of a scope's current manifest (`m08-manifest:<id>@<version>`). */
export function defaultAnchor(catalog: Catalog | undefined, scopeKey: string | null): DefaultAnchor | null {
  const scopes = catalog?.items ?? [];
  const scope = scopes.find(item => item.scope_key === scopeKey && item.current) ?? scopes.find(item => item.current);
  const current = scope?.current;
  return scope && current && current.version != null ? {kind: 'MANIFEST', anchor: `m08-manifest:${current.manifest_id}@${current.version}`, scopeKey: scope.scope_key} : null;
}

export const STATUS_TEXT: Record<string, string> = {
  OK: 'OK', NOT_FOUND: 'NOT_FOUND', NOT_READY: 'NOT_READY — lineage catalog is not ready', DENIED: 'DENIED — not authorized to read lineage', FAILED: 'FAILED — error reading lineage',
};
export const COMPLETENESS_TONE: Record<string, string> = {COMPLETE: 'success', PARTIAL: 'warning', MISSING: 'danger'};
