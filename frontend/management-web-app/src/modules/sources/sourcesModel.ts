import {z} from 'zod';
import {routes, type SessionIdentity} from '../../shared/api';
import {apiGet} from '../../shared/api/http';
import {POLL, POLLING_DEFAULTS} from '../../shared/api/polling';
import type {StatusVariant} from '../../shared/status/statusMap';

/** `GET /sources` rows (L1-M01). Objects stay loose so new backend fields never break the page. */
export const sourceSchema = z.looseObject({
  source_id: z.string(),
  source_key: z.string(),
  display_name: z.string(),
  connector_key: z.string(),
  connector_name: z.string().optional(),
  lifecycle: z.string(),
  validation_state: z.string(),
  discovery_state: z.string(),
  last_run: z.string().nullable().optional(),
  publication_state: z.string().optional(),
  published_version: z.number().nullable().optional(),
  technical_owner_id: z.string().nullable().optional(),
  business_owner_id: z.string().nullable().optional(),
  updated_at: z.string(),
  allowed_actions: z.array(z.string()).default([]),
});
export type SourceItem = z.infer<typeof sourceSchema>;
export const sourcePageSchema = z.looseObject({items: z.array(sourceSchema), next_cursor: z.string().nullable().optional()});

export const runAcceptedSchema = z.looseObject({run_id: z.string()});

export const sourceListQuery = (session: SessionIdentity) => ({
  queryKey: ['sources', 'list', session.organizationId, session.roles.join(',')],
  queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.sources, {schema: sourcePageSchema, query: {page_size: 200}, signal}),
  refetchInterval: POLL.running,
  ...POLLING_DEFAULTS,
});

export const LIFECYCLE: Record<string, string> = {DRAFT: 'Bản nháp', ACTIVE: 'Đang hiệu lực', DISABLED: 'Đã tắt', ARCHIVED: 'Đã lưu trữ'};
export const VALIDATION: Record<string, string> = {SUCCEEDED: 'Thành công', FAILED: 'Thất bại', RUNNING: 'Đang chạy', QUEUED: 'Xếp hàng', NOT_RUN: 'Chưa chạy'};
export const DISCOVERY: Record<string, string> = {QUEUED: 'Xếp hàng', RUNNING: 'Đang chạy', SUCCEEDED: 'Thành công', PARTIAL: 'Một phần', FAILED: 'Thất bại', CANCELLED: 'Đã hủy', EXPIRED: 'Hết hạn', NOT_RUN: 'Chưa chạy'};

export const CONNECTOR_LABELS: Record<string, string> = {mongodb: 'MongoDB', 'google-drive': 'Google Drive'};

export interface SourceFilters {query: string; connector: string; lifecycle: string; validation: string; discovery: string; owner: string}
export const NO_FILTERS: SourceFilters = {query: '', connector: '', lifecycle: '', validation: '', discovery: '', owner: ''};
export const isFiltered = (filters: SourceFilters) => Object.values(filters).some(value => value.trim() !== '');

export function filterSources(items: readonly SourceItem[], filters: SourceFilters): SourceItem[] {
  const query = filters.query.trim().toLowerCase();
  return items.filter(item =>
    (!filters.connector || item.connector_key === filters.connector)
    && (!filters.lifecycle || item.lifecycle === filters.lifecycle)
    && (!filters.validation || item.validation_state === filters.validation)
    && (!filters.discovery || item.discovery_state === filters.discovery)
    && (!filters.owner || item.technical_owner_id === filters.owner || item.business_owner_id === filters.owner)
    && (!query || `${item.source_key} ${item.display_name}`.toLowerCase().includes(query)));
}

export function publication(item: SourceItem): {code: string; label: string; variant: StatusVariant} {
  const published = item.publication_state === 'PUBLISHED';
  if (!published) return {code: 'NOT_PUBLISHED', label: 'Chưa publish', variant: 'neutral'};
  return {code: 'PUBLISHED', label: item.published_version ? `Đã publish v${item.published_version}` : 'Đã publish', variant: 'success'};
}

export function sourceKpis(items: readonly SourceItem[]) {
  const failed = items
    .filter(item => item.validation_state === 'FAILED')
    .sort((left, right) => String(right.last_run ?? '').localeCompare(String(left.last_run ?? '')));
  return {
    total: items.length,
    active: items.filter(item => item.lifecycle === 'ACTIVE').length,
    latestFailed: failed[0] ?? null,
    failedCount: failed.length,
    published: items.filter(item => item.publication_state === 'PUBLISHED').length,
  };
}

/** "12 phút trước" from an ISO instant; `now` is injected so render stays pure. */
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
  const days = Math.round(hours / 24);
  if (days < 30) return `${days} ngày trước`;
  return new Intl.DateTimeFormat('vi-VN', {day: '2-digit', month: '2-digit', year: 'numeric', timeZone: 'Asia/Ho_Chi_Minh'}).format(new Date(then));
}

export const initials = (item: SourceItem) => (CONNECTOR_LABELS[item.connector_key] ?? item.connector_key).replace(/[^A-Za-z0-9 ]/g, '').split(/\s+/).filter(Boolean).slice(0, 2).map(part => part[0]).join('').toUpperCase() || '··';
