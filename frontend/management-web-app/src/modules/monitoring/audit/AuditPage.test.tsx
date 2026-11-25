import {cleanup, fireEvent, render, screen, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession} from '../../../shared/api';
import {AuditPage} from './AuditPage';
import {applyFilters, barsOf, outcomeTone, toCsv, traceOf, type AuditEvent} from './auditModel';

const CID = '0a1b2c3d4e5f60718293a4b5c6d7e8f9';
const minutesAgo = (n: number) => new Date(Date.now() - n * 60_000).toISOString();
const ev = (id: string, over: Partial<AuditEvent>): AuditEvent => ({audit_id: id, layer: 'L1', action: 'MANIFEST_PUBLISHED', timestamp: minutesAgo(5), actor: 'operator', resource: `res-${id}`, outcome: 'SUCCEEDED', reason: null, correlation_id: null, ...over} as AuditEvent);
const EVENTS = [
  ev('a1', {action: 'REGISTER_SOURCE', correlation_id: CID, timestamp: minutesAgo(30), reason: 'Nguồn mới'}),
  ev('a2', {layer: 'L2', actor: 'reviewer-01', action: 'REVIEW_DECISION APPROVE', outcome: 'SUCCEEDED', timestamp: minutesAgo(20)}),
  ev('a3', {layer: 'L1', actor: 'system:l1-m03', action: 'VALIDATION_COMPLETED', outcome: 'FAILED', correlation_id: CID, timestamp: minutesAgo(29), reason: 'VALIDATION_AUTH_FAILED'}),
  ev('a4', {layer: 'L4', actor: 'operator', action: 'KNOWLEDGE_QUERY', outcome: 'ACCEPTED', timestamp: minutesAgo(2)}),
];
const SOURCES = {L1: 'CONNECTED', L2: 'PARTIAL', L4: 'IN_PROCESS_RING', L3: 'NOT_EXPOSED'};
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(over: Record<string, (url: URL) => Response> = {}, entry = '/audit') {
  const calls: URL[] = [];
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
    const url = new URL(String(input), 'http://localhost');
    calls.push(url);
    const table: Record<string, (url: URL) => Response> = {
      '/audit': target => {
        const cid = target.searchParams.get('correlation_id');
        return json({items: cid ? EVENTS.filter(item => item.correlation_id === cid) : EVENTS, next_cursor: null, sources: SOURCES});
      },
      ...over,
    };
    const key = Object.keys(table).sort((a, b) => b.length - a.length).find(path => url.pathname.endsWith(path));
    return key ? table[key]!(url) : json({code: 'NOT_MOCKED'}, 404);
  }));
  const router = createMemoryRouter([{path: '/audit', element: <AuditPage />}], {initialEntries: [entry]});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
  return calls;
}

beforeEach(() => { localStorage.clear(); resetSession(); sessionStorage.clear(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('Audit page', () => {
  it('lists events, source chips and filters by actor, outcome and search', async () => {
    renderPage();
    const table = await screen.findByRole('table', {name: 'Danh sách sự kiện'});
    expect(within(table).getAllByRole('row')).toHaveLength(5);
    expect(screen.getByText(/Layer 1 audit — đã kết nối/)).toBeInTheDocument();
    expect(screen.getByText(/Layer 3 audit — không công bố audit/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Actor'), {target: {value: 'reviewer-01'}});
    expect(within(table).getAllByRole('row')).toHaveLength(2);
    fireEvent.click(screen.getByRole('button', {name: 'Xóa bộ lọc'}));
    fireEvent.change(screen.getByLabelText('Kết quả'), {target: {value: 'FAILED'}});
    expect(within(table).getAllByRole('row')).toHaveLength(2);
    fireEvent.click(screen.getByRole('button', {name: 'Xóa bộ lọc'}));
    fireEvent.change(screen.getByLabelText('Tìm'), {target: {value: 'khong-co-id-nay'}});
    expect(await screen.findByText('Không có sự kiện khớp bộ lọc')).toBeInTheDocument();
    expect(screen.getByRole('button', {name: /như correlation_id trên máy chủ/})).toBeInTheDocument();
  });

  it('sends the layer filter and a since bound to the API, and filters by clicking a bar', async () => {
    const calls = renderPage();
    await screen.findByRole('table');
    fireEvent.change(screen.getByLabelText('Layer'), {target: {value: 'L2'}});
    await vi.waitFor(() => expect(calls.some(call => call.searchParams.get('layer') === 'L2')).toBe(true));
    const call = calls.find(item => item.searchParams.get('layer') === 'L2')!;
    expect(call.searchParams.get('since')).toBeTruthy();
    expect(call.searchParams.get('page_size')).toBe('200');
    const bars = (await screen.findAllByRole('button', {pressed: false})).filter(button => /sự kiện$/.test(button.getAttribute('aria-label') ?? ''));
    expect(bars).toHaveLength(24);
    fireEvent.click(bars[23]!);
    expect(bars[23]).toHaveAttribute('aria-pressed', 'true');
  });

  it('opens the correlation trace for an event and filters by its correlation id', async () => {
    const calls = renderPage();
    const table = await screen.findByRole('table');
    fireEvent.click(within(table).getByRole('row', {name: /VALIDATION_COMPLETED/}));
    const dialog = await screen.findByRole('dialog');
    expect(await within(dialog).findByText('REGISTER_SOURCE')).toBeInTheDocument();
    expect(within(dialog).getByText(/2 sự kiện/)).toBeInTheDocument();
    expect(within(dialog).getByText('+0,0 s')).toBeInTheDocument();
    expect(within(dialog).getByText(/Audit không chứa payload nghiệp vụ/)).toBeInTheDocument();
    expect(calls.some(call => call.searchParams.get('correlation_id') === CID)).toBe(true);
  });

  it('exports the visible events as a CSV download', async () => {
    const created: Blob[] = [];
    vi.stubGlobal('URL', Object.assign(URL, {createObjectURL: (blob: Blob) => { created.push(blob); return 'blob:x'; }, revokeObjectURL: () => undefined}));
    renderPage();
    await screen.findByRole('table');
    fireEvent.click(screen.getByRole('button', {name: /Xuất CSV/}));
    expect(await screen.findByText('Đã xuất 4 sự kiện ra CSV')).toBeInTheDocument();
    expect(created).toHaveLength(1);
  });

  it('honours ?correlation_id= from other pages and explains forbidden / not configured', async () => {
    const calls = renderPage({}, `/audit?correlation_id=${CID}`);
    expect(await screen.findByText(/correlation_id/)).toBeInTheDocument();
    await vi.waitFor(() => expect(calls.some(call => call.searchParams.get('correlation_id') === CID)).toBe(true));
    cleanup();
    renderPage({'/audit': () => json({code: 'MANAGEMENT_FORBIDDEN'}, 403)});
    expect(await screen.findByText('Bạn không có quyền xem audit')).toBeInTheDocument();
  });
});

describe('audit model', () => {
  it('classifies outcomes, builds buckets, trace order and CSV with escaped quotes', () => {
    expect(outcomeTone('FAILED')).toBe('danger'); expect(outcomeTone('ACCEPTED')).toBe('running'); expect(outcomeTone('SUCCEEDED')).toBe('success'); expect(outcomeTone(null)).toBe('neutral');
    const now = Date.now();
    const bars = barsOf(EVENTS, '24h', now);
    expect(bars).toHaveLength(24);
    expect(bars.reduce((sum, bar) => sum + bar.total, 0)).toBe(4);
    expect(bars[23]!.total).toBe(4);
    const since = now - 3_600_000;
    expect(applyFilters(EVENTS, {actor: '', action: 'REVIEW_DECISION', outcome: '', q: '', bucket: -1}, since, '24h', now).map(item => item.audit_id)).toEqual(['a2']);
    expect(applyFilters(EVENTS, {actor: '', action: '', outcome: '', q: CID.slice(0, 6), bucket: -1}, since, '24h', now)).toHaveLength(2);
    const trace = traceOf(EVENTS.filter(item => item.correlation_id === CID));
    expect(trace.map(step => step.event.audit_id)).toEqual(['a1', 'a3']);
    expect(trace[1]!.offset).toBe('+60,0 s');
    expect(toCsv([ev('x', {reason: 'có "dấu" nháy'})])).toContain('"có ""dấu"" nháy"');
  });
});
