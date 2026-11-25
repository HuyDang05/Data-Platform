import {z} from 'zod';
import {apiGet, routes, type SessionIdentity} from '../../../shared/api';
import {POLL, POLLING_DEFAULTS} from '../../../shared/api/polling';
import {assetSchema} from '../detail/detailModel';

export {ELIGIBILITY, ELIGIBILITY_VARIANT, flatten, formatStamp, sanitize} from '../detail/detailModel';

export const explorerAssetSchema = assetSchema.extend({
  source_id: z.string(),
  candidate_version: z.string().optional(),
  candidate_created_at: z.string().optional(),
  warnings: z.array(z.string()).optional(),
});
export type ExplorerAsset = z.infer<typeof explorerAssetSchema>;
export const assetPageSchema = z.looseObject({items: z.array(explorerAssetSchema)});

const scopeOf = (session: SessionIdentity) => [session.organizationId, session.roles.join(',')] as const;

export const assetQueries = {
  list: (session: SessionIdentity) => ({
    queryKey: ['assets', 'explorer', ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.assets, {schema: assetPageSchema, signal}),
    refetchInterval: POLL.static,
    ...POLLING_DEFAULTS,
  }),
};

export const ELIG_ORDER = ['ELIGIBLE', 'NEEDS_REVIEW', 'OUT_OF_SCOPE'] as const;
export const ELIG_COLOR: Record<string, string> = {ELIGIBLE: 'var(--color-success-fg)', NEEDS_REVIEW: 'var(--color-review-fg)', OUT_OF_SCOPE: 'var(--color-neutral-fg)'};
export const CHANGE_LABEL: Record<string, string> = {INITIAL: 'Ban đầu', NO_CHANGE: 'Không đổi', CONFIG_ONLY: 'Đổi cấu hình', NON_BREAKING: 'Không phá vỡ', BREAKING: 'Phá vỡ'};
export const ELIGIBILITY_OPTIONS = [['', 'Mọi eligibility'], ['ELIGIBLE', 'Đủ điều kiện'], ['NEEDS_REVIEW', 'Cần review'], ['OUT_OF_SCOPE', 'Ngoài phạm vi']] as const;

/** The explorer shows the newest candidate of every source only (older candidates repeat the same assets). */
export function latestAssets(assets: readonly ExplorerAsset[]): ExplorerAsset[] {
  const newest = new Map<string, {candidate: string; at: string}>();
  for (const asset of assets) {
    const at = asset.candidate_created_at ?? '';
    const known = newest.get(asset.source_id);
    if (!known || at > known.at) newest.set(asset.source_id, {candidate: asset.candidate_id ?? '', at});
  }
  return assets.filter(asset => newest.get(asset.source_id)?.candidate === (asset.candidate_id ?? ''));
}

export interface TreeEntry {
  key: string;
  kind: 'source' | 'asset';
  sourceId: string;
  asset: ExplorerAsset | null;
  name: string;
  children: string[];
  parent: string | null;
}

export interface Tree {entries: Map<string, TreeEntry>; roots: string[]}

export const sourceKey = (sourceId: string) => `src:${sourceId}`;
export const shortName = (identity: string) => identity.split(/[/:]/).filter(Boolean).pop() ?? identity;

/** Source → parent/identity hierarchy of the assets (identity is unique within a source). */
export function buildTree(assets: readonly ExplorerAsset[], sourceNames: ReadonlyMap<string, string>): Tree {
  const entries = new Map<string, TreeEntry>();
  const roots: string[] = [];
  const bySource = new Map<string, ExplorerAsset[]>();
  for (const asset of assets) bySource.set(asset.source_id, [...(bySource.get(asset.source_id) ?? []), asset]);
  for (const [sourceId, list] of bySource) {
    const root = sourceKey(sourceId);
    entries.set(root, {key: root, kind: 'source', sourceId, asset: null, name: sourceNames.get(sourceId) ?? `${sourceId.slice(0, 8)}…`, children: [], parent: null});
    roots.push(root);
    const keyOf = (identity: string) => `${sourceId}|${identity}`;
    const known = new Set(list.map(asset => asset.identity));
    for (const asset of list) {
      entries.set(keyOf(asset.identity), {key: keyOf(asset.identity), kind: 'asset', sourceId, asset, name: shortName(asset.identity), children: [], parent: asset.parent && known.has(asset.parent) ? keyOf(asset.parent) : root});
    }
    for (const asset of list) {
      const entry = entries.get(keyOf(asset.identity))!;
      entries.get(entry.parent!)!.children.push(entry.key);
    }
  }
  return {entries, roots};
}

export function descendants(tree: Tree, key: string): TreeEntry[] {
  const out: TreeEntry[] = [];
  const walk = (current: string) => {
    for (const child of tree.entries.get(current)?.children ?? []) {
      const entry = tree.entries.get(child)!;
      out.push(entry);
      walk(child);
    }
  };
  walk(key);
  return out;
}

export function countsOf(entries: readonly TreeEntry[]): Record<string, number> {
  const counts: Record<string, number> = {ELIGIBLE: 0, NEEDS_REVIEW: 0, OUT_OF_SCOPE: 0};
  for (const entry of entries) {
    if (entry.asset && entry.children.length === 0) counts[entry.asset.eligibility_state] = (counts[entry.asset.eligibility_state] ?? 0) + 1;
  }
  return counts;
}

/** Keys visible after search + eligibility filtering: matching assets plus all their ancestors. */
export function visibleKeys(tree: Tree, query: string, eligibility: string): Set<string> | null {
  const text = query.trim().toLowerCase();
  if (!text && !eligibility) return null;
  const keep = new Set<string>();
  for (const entry of tree.entries.values()) {
    if (entry.kind !== 'asset' || !entry.asset) continue;
    const textOk = !text || `${entry.asset.identity} ${entry.name}`.toLowerCase().includes(text);
    const eligOk = !eligibility || entry.asset.eligibility_state === eligibility;
    if (textOk && eligOk) {
      let cursor: string | null = entry.key;
      while (cursor && !keep.has(cursor)) { keep.add(cursor); cursor = tree.entries.get(cursor)?.parent ?? null; }
    }
  }
  return keep;
}

export interface TreeRow {entry: TreeEntry; depth: number; open: boolean; count: number | null; mark: string | null}

export function treeRows(tree: Tree, expanded: ReadonlySet<string>, keep: Set<string> | null): TreeRow[] {
  const rows: TreeRow[] = [];
  const walk = (key: string, depth: number) => {
    if (keep && !keep.has(key)) return;
    const entry = tree.entries.get(key)!;
    const kids = entry.children.filter(child => !keep || keep.has(child));
    const open = (keep !== null && kids.length > 0) || expanded.has(key);
    const leafs = descendants(tree, key).filter(item => item.children.length === 0 && item.asset);
    const review = leafs.filter(item => item.asset?.eligibility_state === 'NEEDS_REVIEW').length;
    rows.push({entry, depth, open, count: entry.children.length > 0 ? leafs.length : null, mark: review > 0 ? `${review} asset cần review` : null});
    if (open) kids.forEach(child => walk(child, depth + 1));
  };
  tree.roots.forEach(root => walk(root, 0));
  return rows;
}

export function ancestorsOf(tree: Tree, key: string): string[] {
  const out: string[] = [];
  let cursor = tree.entries.get(key)?.parent ?? null;
  while (cursor) { out.push(cursor); cursor = tree.entries.get(cursor)?.parent ?? null; }
  return out;
}

export function aggregateText(counts: Record<string, number>): string {
  const parts = ELIG_ORDER.filter(key => (counts[key] ?? 0) > 0).map(key => `${counts[key]} ${key === 'ELIGIBLE' ? 'đủ' : key === 'NEEDS_REVIEW' ? 'review' : 'ngoài'}`);
  return parts.join(' · ') || '—';
}
