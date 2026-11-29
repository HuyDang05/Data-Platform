import {z} from 'zod';
import {apiGet, routes, type SessionIdentity} from '../../../shared/api';

const counts = z.record(z.string(), z.number()).default({});
const nullable = z.string().nullable().optional();

export const statusSchema = z.looseObject({
  state: z.string(), refreshing: z.boolean().default(false), stage: z.string().default(''), done: z.number().default(0), total: z.number().default(0),
  error: nullable, elapsed_seconds: z.number().default(0), built_at: nullable,
});
export type ExplorerStatus = z.infer<typeof statusSchema>;

export const entityCardSchema = z.looseObject({
  entity_id: z.string(), entity_type: z.string(), title: z.string().default(''), subtitle: nullable, member_count: z.number().default(1),
  sources: z.array(z.string()).default([]), assets: z.array(z.string()).default([]), in_review: z.boolean().default(false), version: z.number().default(1),
  relation_summary: z.array(z.looseObject({type: z.string(), direction: z.string(), count: z.number()})).default([]),
});
export type EntityCard = z.infer<typeof entityCardSchema>;

export const summarySchema = z.looseObject({
  status: statusSchema,
  sources: z.array(z.looseObject({source_display_name: z.string(), data_kind: nullable, assets: z.number().default(0), records: z.number().default(0), members: z.number().default(0)})).default([]),
  members_by_type: counts, entities_by_type: counts, relations_by_type: counts, decisions_by_zone: counts, decision_reasons: counts,
  size_distribution: z.record(z.string(), z.record(z.string(), z.number())).default({}),
  reviews: z.number().optional(), reviews_pending: z.number().optional(), reviews_approved: z.number().optional(), reviews_rejected: z.number().optional(),
  cross_source: z.looseObject({entities_mentioned_in_documents: z.number().default(0), documents_linked_to_records: z.number().default(0)}).optional(),
});
export type EntitySummary = z.infer<typeof summarySchema>;

export const entityPageSchema = z.looseObject({status: statusSchema, items: z.array(entityCardSchema), total: z.number().default(0), next_offset: z.number().nullable().optional()});
export type EntityPage = z.infer<typeof entityPageSchema>;

export const PAGE_SIZE = 24;
const scopeOf = (session: SessionIdentity) => [session.organizationId, session.roles.join(',')] as const;
export interface EntityFilters {type: string; facet: string; q: string}
export const NO_FILTERS: EntityFilters = {type: '', facet: '', q: ''};

export const entityQueries = {
  summary: (session: SessionIdentity) => ({
    queryKey: ['outputs', 'entities', 'summary', ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.entityExplorerSummary, {schema: summarySchema, signal}),
    // The explorer index is rebuilt in the background: poll quickly until READY, then slowly.
    refetchInterval: (query: {state: {data?: EntitySummary}}) => (query.state.data?.status.state === 'READY' ? 60_000 : 3_000),
  }),
  page: (session: SessionIdentity, filters: EntityFilters, offset: number) => ({
    queryKey: ['outputs', 'entities', 'page', filters, offset, ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.entityExplorerEntities, {schema: entityPageSchema, query: {entity_type: filters.type || undefined, facet: filters.facet || undefined, q: filters.q || undefined, offset, limit: PAGE_SIZE}, signal}),
    staleTime: 30_000,
  }),
};

// ---- labels ---------------------------------------------------------------------------------------
export const TYPE_ORDER = ['CUSTOMER', 'ORDER', 'TICKET_COMPLAINT', 'DOCUMENT_MENTION'] as const;
export const TYPE_META: Record<string, {label: string; plural: string; color: string; icon: string}> = {
  CUSTOMER: {label: 'Khách hàng', plural: 'khách hàng', color: 'var(--color-layer-1, #2563eb)', icon: 'user'},
  ORDER: {label: 'Đơn hàng', plural: 'đơn hàng', color: 'var(--color-success-fg)', icon: 'pkg'},
  TICKET_COMPLAINT: {label: 'Ticket CSKH', plural: 'ticket', color: 'var(--color-warning-fg)', icon: 'clip'},
  DOCUMENT_MENTION: {label: 'Nhắc đến trong PDF', plural: 'mention PDF', color: 'var(--color-review-fg)', icon: 'file'},
};
export const typeLabel = (type: string) => TYPE_META[type]?.label ?? type;
export const RELATION_LABEL: Record<string, string> = {PLACED: 'Khách hàng → Đơn hàng', RAISED_BY: 'Ticket → Khách hàng', CONCERNS_ORDER: 'Ticket → Đơn hàng', MENTIONS: 'PDF → Khách hàng / đơn / ticket'};
export function relationText(type: string, direction: string): string {
  const labels: Record<string, {OUT: string; IN: string}> = {
    PLACED: {OUT: 'Đã đặt đơn hàng', IN: 'Được đặt bởi khách hàng'}, RAISED_BY: {OUT: 'Do khách hàng tạo', IN: 'Ticket CSKH đã gửi'},
    CONCERNS_ORDER: {OUT: 'Liên quan đến đơn hàng', IN: 'Ticket CSKH về đơn này'}, MENTIONS: {OUT: 'Nhắc đến', IN: 'Được nhắc trong tài liệu PDF'},
  };
  return labels[type]?.[direction === 'IN' ? 'IN' : 'OUT'] ?? `${type} (${direction === 'OUT' ? '→' : '←'})`;
}
export const FACETS = [
  {value: 'merged', label: 'Gộp từ nhiều hồ sơ'}, {value: 'in_documents', label: 'Được nhắc trong PDF'}, {value: 'review', label: 'Đang review'}, {value: 'conflicts', label: 'Bị chặn gộp nhầm'},
] as const;
export const ZONES: Record<string, {label: string; color: string}> = {
  AUTO_LINK: {label: 'Tự động liên kết', color: 'var(--color-success-fg)'}, REVIEW: {label: 'Cần duyệt', color: 'var(--color-review-fg)'}, NEEDS_REVIEW: {label: 'Cần duyệt', color: 'var(--color-review-fg)'}, NO_LINK: {label: 'Không liên kết', color: 'var(--color-danger-fg)'},
};

// ---- derived view data ------------------------------------------------------------------------------
export const sum = (values: Record<string, number> | undefined) => Object.values(values ?? {}).reduce((total, value) => total + value, 0);
export const fmt = (value: number | null | undefined) => (value == null ? '—' : new Intl.NumberFormat('vi-VN').format(value));
export const monogram = (name: string) => name.split(/[\s_\-.]+/).filter(Boolean).slice(0, 2).map(part => part[0]!.toUpperCase()).join('') || '?';

export function sortedCounts(values: Record<string, number>, limit = 99): {key: string; n: number; width: number}[] {
  const entries = Object.entries(values).filter(([, n]) => n > 0).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).slice(0, limit);
  const max = entries[0]?.[1] ?? 1;
  return entries.map(([key, n]) => ({key, n, width: Math.max(3, Math.round(n / max * 100))}));
}

export interface HistBucket {label: string; total: number; segments: {type: string; n: number}[]}
/** Entities by member count (1, 2, 3, 4, 5+), stacked by entity type. */
export function sizeHistogram(distribution: Record<string, Record<string, number>>): HistBucket[] {
  const labels = ['1', '2', '3', '4', '5+'];
  return labels.map((label, index) => {
    const segments = TYPE_ORDER.map(type => {
      let n = 0;
      for (const [size, count] of Object.entries(distribution[type] ?? {})) {
        const value = Number(size);
        const bucket = value >= 5 ? 4 : value - 1;
        if (bucket === index) n += count;
      }
      return {type, n};
    });
    return {label, total: segments.reduce((total, item) => total + item.n, 0), segments};
  });
}

export const readyState = (summary: EntitySummary | undefined) => summary?.status.state === 'READY';
export const buildPercent = (status: ExplorerStatus) => (status.total ? Math.round(status.done * 100 / status.total) : 0);
export function mergeFilters(current: EntityFilters, patch: Partial<EntityFilters>): EntityFilters {
  return {...current, ...patch};
}
