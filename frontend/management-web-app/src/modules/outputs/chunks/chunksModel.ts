import {z} from 'zod';
import {apiGet, routes, type SessionIdentity} from '../../../shared/api';

const nullable = z.string().nullable().optional();
const labels = z.looseObject({document_type: nullable, topics: z.array(z.string()).default([]), claims: z.array(z.string()).default([]), policies: z.array(z.string()).default([])});

export const embeddingSetSchema = z.looseObject({
  embedding_set_id: z.string(), representation: z.string(), dimension: z.number().default(0), vector_count: z.number().default(0),
  profile_fingerprint: nullable, sealed_at: nullable, terms: z.number().nullable().optional(),
});
export type EmbeddingSet = z.infer<typeof embeddingSetSchema>;

export const summarySchema = z.looseObject({
  documents: z.number().default(0), chunks: z.number().default(0), excluded: z.number().default(0), tokens: z.number().default(0), under_min: z.number().default(0),
  masked: z.number().default(0), with_context: z.number().default(0), chunks_per_document: z.record(z.string(), z.number()).default({}),
  embedding_sets: z.record(z.string(), embeddingSetSchema).default({}),
  profiles: z.looseObject({
    lexical: z.looseObject({ready: z.boolean().default(false)}).nullable().optional(),
    dense: z.looseObject({ready: z.boolean().default(false), reason: nullable, model_id: nullable, dimension: z.number().optional()}).nullable().optional(),
  }).optional(),
});
export type ChunksSummary = z.infer<typeof summarySchema>;

export const documentSchema = z.looseObject({
  asset_id: nullable, display_name: z.string(), chunk_set_id: z.string(), chunks: z.number().default(0), excluded: z.number().default(0), tokens: z.number().default(0),
  under_min: z.number().default(0), masked: z.number().default(0), input_mode: nullable, labels: labels.optional(),
});
export type ChunkedDocument = z.infer<typeof documentSchema>;
export const documentPageSchema = z.looseObject({items: z.array(documentSchema), total: z.number().default(0), next_offset: z.number().nullable().optional()});

export const lineSchema = z.looseObject({element_id: z.string().optional(), line_number: z.number(), role: z.string(), text: z.string().default(''), masked: z.number().default(0)});
export const chunkSchema = z.looseObject({
  chunk_id: z.string(), ordinal: z.number(), token_count: z.number().default(0), under_min_reason: nullable, oversized: z.boolean().default(false),
  section_path: z.array(z.string()).default([]), line_range: z.array(z.number()).nullable().optional(), text: z.string().default(''), header: z.string().default(''),
  stats: z.looseObject({citation_coverage_bp: z.number().default(0), source_coverage_bp: z.number().default(0), masked: z.number().default(0)}).optional(),
  lines: z.array(lineSchema).optional(),
});
export type Chunk = z.infer<typeof chunkSchema>;
export const chunkSetSchema = z.looseObject({
  chunk_set_id: z.string(), display_name: nullable, input_mode: nullable, labels: labels.nullable().optional(),
  chunks: z.array(chunkSchema).default([]),
  exclusions: z.array(z.looseObject({line_number: z.number(), reason_code: z.string(), character_count: z.number().default(0)})).default([]),
});
export type ChunkSet = z.infer<typeof chunkSetSchema>;

export const MODES = ['LEXICAL', 'DENSE', 'HYBRID'] as const;
export type SearchMode = (typeof MODES)[number];
export const hitSchema = z.looseObject({
  rank: z.number(), chunk_id: z.string(), chunk_set_id: z.string(), score: z.number(), lexical_score: z.number().nullable().optional(), dense_score: z.number().nullable().optional(),
  matched_terms: z.array(z.string()).default([]), display_name: nullable, line_range: z.array(z.number()).nullable().optional(), text: nullable,
});
export type SearchHit = z.infer<typeof hitSchema>;
export const searchSchema = z.looseObject({
  query: z.string(), mode: z.string(), available_modes: z.array(z.string()).default([]), reason: nullable, reason_message: nullable,
  unknown_terms: z.array(z.string()).default([]), hits: z.array(hitSchema).default([]),
});
export type SearchResult = z.infer<typeof searchSchema>;

const scopeOf = (session: SessionIdentity) => [session.organizationId, session.roles.join(',')] as const;
export const DOC_LIMIT = 200;
export const chunkQueries = {
  summary: (session: SessionIdentity) => ({
    queryKey: ['outputs', 'chunks', 'summary', ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.chunkingSummary, {schema: summarySchema, signal}),
    refetchInterval: 30_000,
  }),
  documents: (session: SessionIdentity, q: string) => ({
    queryKey: ['outputs', 'chunks', 'documents', q, ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.chunkingDocuments, {schema: documentPageSchema, query: {q: q || undefined, offset: 0, limit: DOC_LIMIT}, signal}),
  }),
  chunkSet: (session: SessionIdentity, id: string) => ({
    queryKey: ['outputs', 'chunks', 'set', id, ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.chunkSet(id), {schema: chunkSetSchema, signal}),
    staleTime: 60_000,
  }),
  search: (session: SessionIdentity, q: string, mode: SearchMode) => ({
    queryKey: ['outputs', 'chunks', 'search', q, mode, ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.chunkSearch, {schema: searchSchema, query: {q, mode, limit: 10}, signal}),
    staleTime: 30_000,
  }),
};

export const fmt = (value: number | null | undefined) => (value == null ? '—' : new Intl.NumberFormat('vi-VN').format(value));
export const ROLE_GLYPH: Record<string, string> = {PRIMARY: 'P', OVERLAP: 'O', DEPENDENCY_CONTEXT: 'D'};
export const ROLE_LABEL: Record<string, string> = {PRIMARY: 'Nội dung chính', OVERLAP: 'Phần gối đầu từ chunk trước', DEPENDENCY_CONTEXT: 'Tiêu đề ngữ cảnh'};
export const percentBp = (bp: number | null | undefined) => (bp == null ? '—' : `${Math.round(bp / 100)}`);
export const rangeOf = (range: number[] | null | undefined) => (range && range.length >= 2 ? `${range[0]}–${range[range.length - 1]}` : '—');
export const scoreText = (value: number | null | undefined) => (value == null ? '—' : value.toFixed(3).replace('.', ','));
/** Embedding set of one representation, if sealed. */
export const setOf = (summary: ChunksSummary, representation: string): EmbeddingSet | undefined => Object.values(summary.embedding_sets).find(item => item.representation === representation);
export const dateText = (iso: string | null | undefined) => (iso ? new Date(iso).toLocaleString('vi-VN') : '—');

/** Documents-per-chunk-count histogram, 1..5 and 6+. */
export function histogram(perDocument: Record<string, number>): {label: string; n: number}[] {
  const buckets = [0, 0, 0, 0, 0, 0];
  for (const [chunks, docs] of Object.entries(perDocument)) {
    const count = Number(chunks);
    if (count >= 1) buckets[Math.min(count, 6) - 1]! += docs;
  }
  return buckets.map((n, index) => ({label: index === 5 ? '6+' : String(index + 1), n}));
}

/** Split text into spans, flagging words that are one of the matched terms. */
export function highlight(text: string, terms: string[]): {t: string; hit: boolean}[] {
  const wanted = new Set(terms.map(term => term.toLowerCase()).filter(term => term && term !== '—'));
  return text.split(/(\s+)/).filter(part => part !== '').map(part => ({t: part, hit: wanted.has(part.toLowerCase().replace(/[.,;:!?()"]/g, ''))}));
}

export function usableModes(summary: ChunksSummary | undefined, result: SearchResult | undefined): Record<SearchMode, boolean> {
  const dense = Boolean(summary?.profiles?.dense?.ready && summary && setOf(summary, 'DENSE_FLOAT32_L2'));
  const listed = result?.available_modes;
  return {LEXICAL: true, DENSE: listed ? listed.includes('DENSE') : dense, HYBRID: listed ? listed.includes('HYBRID') : dense};
}
