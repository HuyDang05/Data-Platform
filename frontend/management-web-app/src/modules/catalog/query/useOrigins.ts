import {useQueries} from '@tanstack/react-query';
import {z} from 'zod';
import {apiGet, routes, traceLineage, type LineageTrace} from '../../../shared/api';

/**
 * Where an answer's stored artifact came from, resolved through two read-only gateway views:
 * the L3-M04 lineage trace (artifact → M08 manifest → Layer 1 source reference) and the Layer 1
 * asset it names (file name / collection). Both are optional: a viewer without the lineage role
 * or an older artifact simply shows less, never an error.
 */

export interface Origin {
  state: 'loading' | 'ok' | 'unavailable';
  producer: string | null;
  manifest: {version: number | null; completeness: string | null; lifecycle: string | null; verified: boolean} | null;
  source: {assetId: string; provider: string | null; title: string | null; detail: string | null; kind: string | null; verified: boolean} | null;
  supportVerified: number;
}
export interface ArtifactRef {id: string; version: number}

const MAX_ARTIFACTS = 12;
const assetSchema = z.looseObject({identity: z.string(), kind: z.string().nullable().optional(), technical_metadata: z.unknown().optional()});
type Asset = z.infer<typeof assetSchema>;
const str = (value: unknown) => (typeof value === 'string' && value.trim() ? value.trim() : null);
const MIME: Record<string, string> = {'application/pdf': 'PDF', 'text/plain': 'TXT', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document': 'DOCX', 'application/vnd.google-apps.document': 'Google Docs'};

/** File name for a Drive file, `database.collection` for MongoDB, else the identity tail. */
export function assetName(asset: Asset): {title: string; detail: string | null} {
  const meta = asset.technical_metadata && typeof asset.technical_metadata === 'object' ? asset.technical_metadata as Record<string, unknown> : {};
  const mime = str(meta.mime_type);
  const size = typeof meta.size === 'number' ? `${new Intl.NumberFormat('en-GB', {maximumFractionDigits: 1}).format(meta.size / 1024)} KB` : null;
  if (str(meta.name)) return {title: str(meta.name)!, detail: [mime ? MIME[mime] ?? mime.split('/').pop()!.toUpperCase() : null, size].filter(Boolean).join(' · ') || null};
  if (str(meta.collection)) return {title: str(meta.collection)!, detail: str(meta.database) ? `MongoDB · ${str(meta.database)}` : 'MongoDB'};
  const tail = asset.identity.split(/[/.]/).filter(Boolean).pop() ?? asset.identity;
  return {title: tail, detail: asset.kind ?? null};
}

const nodeOf = (trace: LineageTrace | undefined, kind: string) => trace?.nodes.find(node => node.kind === kind);

export function useOrigins(artifacts: readonly ArtifactRef[]): Map<string, Origin> {
  const refs = [...new Map(artifacts.map(item => [`${item.id}@${item.version}`, item])).values()].slice(0, MAX_ARTIFACTS);
  const traces = useQueries({
    queries: refs.map(ref => ({
      queryKey: ['l3-origin', ref.id, ref.version],
      queryFn: ({signal}: {signal: AbortSignal}) => traceLineage({anchor_kind: 'ARTIFACT', anchor_id: `l2-artifact:${ref.id}@${ref.version}`, direction: 'DOWNSTREAM', depth: 2, limit: 20, max_nodes: 20}, signal),
      staleTime: 5 * 60_000, retry: false, refetchOnWindowFocus: false,
    })),
  });
  const assetIds = [...new Set(traces.map(query => str(nodeOf(query.data, 'SOURCE_REFERENCE')?.safe_metadata.source_asset_id)).filter((id): id is string => !!id))];
  const assets = useQueries({
    queries: assetIds.map(id => ({
      queryKey: ['l1-asset-name', id],
      queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.asset(id), {schema: assetSchema, signal}),
      staleTime: 10 * 60_000, retry: false, refetchOnWindowFocus: false,
    })),
  });
  const assetById = new Map(assetIds.map((id, index) => [id, assets[index]]));
  const out = new Map<string, Origin>();
  refs.forEach((ref, index) => {
    const query = traces[index]!;
    const key = `${ref.id}@${ref.version}`;
    if (query.isPending) { out.set(key, {state: 'loading', producer: null, manifest: null, source: null, supportVerified: 0}); return; }
    const trace = query.data;
    if (!trace || trace.status !== 'OK') { out.set(key, {state: 'unavailable', producer: null, manifest: null, source: null, supportVerified: 0}); return; }
    const artifact = trace.nodes.find(node => node.kind === 'ARTIFACT' && node.public_id.startsWith(`l2-artifact:${ref.id}`));
    const manifest = nodeOf(trace, 'MANIFEST'), sourceNode = nodeOf(trace, 'SOURCE_REFERENCE');
    const edgeOk = (kind: string) => trace.edges.some(edge => edge.kind === kind && edge.state === 'VERIFIED');
    const assetId = str(sourceNode?.safe_metadata.source_asset_id);
    const asset = assetId ? assetById.get(assetId)?.data : undefined;
    const name = asset ? assetName(asset) : null;
    out.set(key, {
      state: 'ok',
      producer: str(artifact?.safe_metadata.producer_module),
      manifest: manifest ? {version: manifest.version, completeness: str(manifest.safe_metadata.completeness), lifecycle: str(manifest.safe_metadata.lifecycle), verified: edgeOk('GOVERNED_BY_MANIFEST')} : null,
      source: assetId ? {assetId, provider: str(sourceNode?.safe_metadata.provider), title: name?.title ?? null, detail: name?.detail ?? null, kind: asset?.kind ?? null, verified: edgeOk('SOURCED_FROM')} : null,
      supportVerified: trace.edges.filter(edge => edge.kind === 'SUPPORTED_BY' && edge.state === 'VERIFIED').length,
    });
  });
  return out;
}

export const originKey = (ref: ArtifactRef) => `${ref.id}@${ref.version}`;
