import type {AuditPage} from '../../../shared/api';

export type AuditEvent = AuditPage['items'][number];
export type Preset = '1h' | '24h' | '7d';
export const PRESETS: {key: Preset; label: string; ms: number; buckets: number}[] = [
  {key: '1h', label: '1 giờ', ms: 3_600_000, buckets: 12}, {key: '24h', label: '24 giờ', ms: 86_400_000, buckets: 24}, {key: '7d', label: '7 ngày', ms: 7 * 86_400_000, buckets: 14},
];
export const presetOf = (key: Preset) => PRESETS.find(item => item.key === key)!;
export const LAYERS = ['L1', 'L2', 'L4'] as const;
export const PAGE_SIZE = 200;
export const ROW_LIMIT = 100;

export type OutcomeTone = 'success' | 'running' | 'danger' | 'neutral';
export function outcomeTone(outcome: string | null | undefined): OutcomeTone {
  const value = (outcome ?? '').toUpperCase();
  if (/FAIL|ERROR|DENIED|REVOKED/.test(value)) return 'danger';
  if (/ACCEPT|PENDING|REQUEST|RUNNING/.test(value)) return 'running';
  if (/SUCCEED|SUCCESS|APPROVE|COMPLETE|OK|ALLOW/.test(value)) return 'success';
  return 'neutral';
}
export const TONE_COLOR: Record<OutcomeTone, string> = {success: 'var(--color-success-fg)', running: 'var(--color-running-fg)', danger: 'var(--color-danger-fg)', neutral: 'var(--color-neutral-fg, var(--color-text-tertiary))'};
export const TONE_LABEL: Record<OutcomeTone, string> = {success: 'Thành công', running: 'Đã nhận / đang chạy', danger: 'Thất bại', neutral: 'Khác'};

export interface Filters {actor: string; action: string; outcome: string; q: string; bucket: number}
export const EMPTY_FILTERS: Filters = {actor: '', action: '', outcome: '', q: '', bucket: -1};

/** `action` filter matches the verb only ("REVIEW_DECISION APPROVE" → "REVIEW_DECISION"). */
export const verbOf = (action: string) => action.split(' ')[0] ?? action;
export const actorOf = (event: AuditEvent) => event.actor ?? '—';
const stamp = (event: AuditEvent) => Date.parse(event.timestamp);

export function applyFilters(events: AuditEvent[], filters: Filters, since: number, preset: Preset, now: number): AuditEvent[] {
  const q = filters.q.trim().toLowerCase();
  const {ms, buckets} = presetOf(preset), size = ms / buckets;
  return events.filter(event => {
    const time = stamp(event);
    if (time < since) return false;
    if (filters.actor && event.actor !== filters.actor) return false;
    if (filters.action && verbOf(event.action) !== filters.action) return false;
    if (filters.outcome && (event.outcome ?? '—') !== filters.outcome) return false;
    if (filters.bucket >= 0 && bucketOf(time, now, size, buckets) !== filters.bucket) return false;
    if (q && !`${event.correlation_id ?? ''} ${event.resource ?? ''} ${event.action} ${actorOf(event)} ${event.request_id ?? ''}`.toLowerCase().includes(q)) return false;
    return true;
  });
}

/** 0 = oldest bucket … buckets-1 = the one that ends "now". */
export const bucketOf = (time: number, now: number, size: number, buckets: number) => Math.max(0, Math.min(buckets - 1, buckets - 1 - Math.floor((now - time) / size)));

export interface Bar {index: number; total: number; segs: {tone: OutcomeTone; n: number}[]; label: string; from: number; to: number}
export function barsOf(events: AuditEvent[], preset: Preset, now: number): Bar[] {
  const {ms, buckets} = presetOf(preset), size = ms / buckets;
  const bars: Bar[] = Array.from({length: buckets}, (_, index) => ({index, total: 0, segs: [], label: '', from: now - (buckets - index) * size, to: now - (buckets - index - 1) * size}));
  for (const event of events) {
    const time = stamp(event);
    if (time < now - ms || time > now) continue;
    const bar = bars[bucketOf(time, now, size, buckets)]!;
    const tone = outcomeTone(event.outcome), seg = bar.segs.find(item => item.tone === tone);
    if (seg) seg.n += 1; else bar.segs.push({tone, n: 1});
    bar.total += 1;
  }
  for (const bar of bars) bar.label = preset === '7d' ? new Date(bar.to - 1).toLocaleDateString('vi-VN', {day: '2-digit', month: '2-digit'}) : new Date(bar.to - 1).toLocaleTimeString('vi-VN', {hour: '2-digit', minute: '2-digit'});
  return bars;
}
export const rangeText = (bar: Bar) => `${new Date(bar.from).toLocaleString('vi-VN', {dateStyle: 'short', timeStyle: 'short'})} – ${new Date(bar.to).toLocaleString('vi-VN', {dateStyle: 'short', timeStyle: 'short'})}`;

export const whenText = (iso: string) => (Number.isNaN(Date.parse(iso)) ? iso : new Date(iso).toLocaleString('vi-VN', {day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit'}));
export const shortId = (id: string | null | undefined) => (id ? (id.length > 14 ? `${id.slice(0, 8)}…${id.slice(-4)}` : id) : '—');
export const initials = (actor: string) => actor.replace('system:', '').slice(0, 2).toUpperCase() || '?';

export const optionsOf = (events: AuditEvent[], pick: (event: AuditEvent) => string) => [...new Set(events.map(pick))].filter(value => value && value !== '—').sort();

const csvCell = (value: string) => `"${value.replaceAll('"', '""')}"`;
export function toCsv(events: AuditEvent[]): string {
  const head = 'timestamp,layer,module,actor,action,resource,outcome,reason,correlation_id,request_id';
  return [head, ...events.map(event => [event.timestamp, event.layer, event.module ?? '', actorOf(event), event.action, event.resource ?? '', event.outcome ?? '', event.reason ?? '', event.correlation_id ?? '', event.request_id ?? ''].map(csvCell).join(','))].join('\n');
}

/** Trace of one correlation id: oldest first with offsets relative to the first event. */
export function traceOf(events: AuditEvent[]) {
  const sorted = [...events].sort((a, b) => stamp(a) - stamp(b) || a.audit_id.localeCompare(b.audit_id));
  const t0 = sorted[0] ? stamp(sorted[0]) : 0;
  return sorted.map((event, index) => ({event, offset: index === 0 ? '+0,0 s' : `+${((stamp(event) - t0) / 1000).toFixed(1).replace('.', ',')} s`}));
}
export const SOURCE_STATE: Record<string, {label: string; on: boolean}> = {
  CONNECTED: {label: 'đã kết nối', on: true}, PARTIAL: {label: 'kết nối một phần', on: true}, IN_PROCESS_RING: {label: 'vòng đệm trong tiến trình', on: true}, NOT_EXPOSED: {label: 'không công bố audit', on: false}, NOT_CONFIGURED: {label: 'chưa kết nối', on: false},
};
export const SOURCE_NAME: Record<string, string> = {L1: 'Layer 1 audit', L2: 'Quyết định review Layer 2', L3: 'Layer 3 audit', L4: 'Layer 4 audit'};
