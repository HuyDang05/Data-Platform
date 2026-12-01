import {z} from 'zod';
import {apiGet, routes, type SessionIdentity} from '../../../shared/api';
import {POLL, POLLING_DEFAULTS} from '../../../shared/api/polling';
import {assetSchema} from '../detail/detail.model';

export {ELIGIBILITY, ELIGIBILITY_VARIANT, flatten, formatStamp, sanitize} from '../detail/detail.model';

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
export const CHANGE_LABEL: Record<string, string> = {INITIAL: 'Initial', NO_CHANGE: 'Unchanged', CONFIG_ONLY: 'Config changed', NON_BREAKING: 'Non-breaking', BREAKING: 'Breaking'};
export const ELIGIBILITY_OPTIONS = [['', 'All statuses'], ['ELIGIBLE', 'Eligible'], ['NEEDS_REVIEW', 'Needs review'], ['OUT_OF_SCOPE', 'Out of scope']] as const;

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

/** The fields the naming helpers need; any asset projection (explorer, source detail, approval) has them. */
export interface NamedAsset {identity: string; technical_metadata?: unknown}
const meta = (asset: NamedAsset): Record<string, unknown> => (asset.technical_metadata && typeof asset.technical_metadata === 'object' ? asset.technical_metadata as Record<string, unknown> : {});
const str = (value: unknown) => (typeof value === 'string' && value.trim() ? value.trim() : null);

/** What a person calls the asset: the file name Drive reported, the collection name, else the last identity segment. */
export function assetTitle(asset: NamedAsset): string {
  const m = meta(asset);
  return str(m.name) ?? str(m.collection) ?? str(m.path)?.split('/').filter(Boolean).pop() ?? shortName(asset.identity);
}

const MIME_LABEL: Record<string, string> = {
  'application/pdf': 'PDF', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document': 'Word (DOCX)', 'text/plain': 'Text (TXT)',
  'application/vnd.google-apps.folder': 'Folder', 'application/vnd.google-apps.document': 'Google Docs', 'application/vnd.google-apps.spreadsheet': 'Google Sheets',
  'application/vnd.google-apps.shortcut': 'Shortcut', 'image/png': 'PNG image', 'image/jpeg': 'JPEG image', 'text/csv': 'CSV', 'application/json': 'JSON',
  'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': 'Excel (XLSX)',
};
export const KIND_LABEL: Record<string, string> = {
  FILE: 'File', FOLDER: 'Folder', ROOT: 'Root folder', DRIVE: 'Drive', DATABASE: 'Database', COLLECTION: 'Collection', SOURCE: 'Source',
};
export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const units = ['KB', 'MB', 'GB'];
  let value = bytes / 1024, unit = 0;
  while (value >= 1024 && unit < units.length - 1) { value /= 1024; unit += 1; }
  return `${new Intl.NumberFormat('en-GB', {maximumFractionDigits: value < 10 ? 1 : 0}).format(value)} ${units[unit]}`;
}

/** One short line under the name: file type and size, or the collection's database and document count. */
export function assetSubtitle(asset: NamedAsset): string {
  const m = meta(asset);
  const parts: string[] = [];
  const mime = str(m.mime_type);
  if (mime) parts.push(MIME_LABEL[mime] ?? mime.split('/').pop()!.toUpperCase());
  if (typeof m.size === 'number') parts.push(formatBytes(m.size));
  if (str(m.database) && str(m.collection)) parts.push(`database ${str(m.database)}`);
  if (typeof m.document_count_estimate === 'number') parts.push(`~${new Intl.NumberFormat('en-GB').format(m.document_count_estimate)} records`);
  return parts.join(' · ');
}

/** Layer 1 eligibility reason codes (`asset_policy.py`) in plain words; the code stays in the tooltip/drawer. */
export const REASON_TEXT: Record<string, string> = {
  MIME_ALLOWED_FOR_LAYER2_HANDOFF: 'Ready for processing',
  MONGODB_COLLECTION_HANDOFF_READY: 'Ready for processing',
  MONGODB_TECHNICAL_NODE_NOT_PUBLISHABLE: 'MongoDB technical node, not transferred',
  CONTAINER_NODE_NOT_PUBLISHABLE: 'Container folder only, not transferred',
  SHORTCUT_REQUIRES_REVIEW: 'Shortcut — needs review',
  MIME_METADATA_MISSING: 'Missing format information — needs review',
  MIME_TYPE_UNRECOGNIZED: 'Unrecognized format — needs review',
  GOOGLE_NATIVE_DOCUMENT_UNSUPPORTED_V1: 'Native Google files are not supported yet',
  IMAGE_REQUIRES_LAYER2_OCR_CONTRACT: 'Image — needs OCR, not supported yet',
  STRUCTURED_OR_DUMP_DATA_OUT_OF_SCOPE: 'Tabular/dump data, out of scope',
  CONNECTOR_POLICY_NOT_DEFINED: 'Connector has no policy — needs review',
};
export const reasonText = (code: string | null | undefined) => (code ? REASON_TEXT[code] ?? code.toLowerCase().replace(/_/g, ' ') : '');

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
      entries.set(keyOf(asset.identity), {key: keyOf(asset.identity), kind: 'asset', sourceId, asset, name: assetTitle(asset), children: [], parent: asset.parent && known.has(asset.parent) ? keyOf(asset.parent) : root});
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
    rows.push({entry, depth, open, count: entry.children.length > 0 ? leafs.length : null, mark: review > 0 ? `${review} assets need review` : null});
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
  const parts = ELIG_ORDER.filter(key => (counts[key] ?? 0) > 0).map(key => `${counts[key]} ${key === 'ELIGIBLE' ? 'eligible' : key === 'NEEDS_REVIEW' ? 'review' : 'out'}`);
  return parts.join(' · ') || '—';
}
