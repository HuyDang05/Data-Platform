import {cleanup, fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession} from '../../../shared/api';
import {EntitiesPage} from './EntitiesPage';
import {sizeHistogram, sortedCounts} from './entitiesModel';

const READY = {state: 'READY', refreshing: false, stage: '', done: 7, total: 7, error: null, elapsed_seconds: 0, built_at: '2026-11-24T03:14:32Z'};
const SUMMARY = {
  status: READY,
  sources: [{source_display_name: 'Mongo-Commerce', data_kind: 'DATABASE', assets: 10, records: 12000, members: 9000}, {source_display_name: 'Drive-CSKH', data_kind: 'FILE_BYTES', assets: 120, records: 120, members: 118}],
  members_by_type: {CUSTOMER: 5000}, entities_by_type: {CUSTOMER: 3000, ORDER: 4000, TICKET_COMPLAINT: 200, DOCUMENT_MENTION: 118},
  relations_by_type: {PLACED: 4000, MENTIONS: 118}, decisions_by_zone: {AUTO_LINK: 700, NO_LINK: 300}, decision_reasons: {TRUSTED_ID_MATCH: 700, NAME_ONLY: 300},
  size_distribution: {CUSTOMER: {'1': 2000, '2': 800, '7': 200}}, reviews_pending: 441, reviews_approved: 3, reviews_rejected: 1,
  cross_source: {entities_mentioned_in_documents: 118, documents_linked_to_records: 100},
};
const card = (id: string, title: string, over: object = {}) => ({entity_id: id, entity_type: 'CUSTOMER', title, subtitle: 'KH-0001', member_count: 3, sources: ['Mongo-Commerce'], assets: ['customers'], in_review: false, version: 2, relation_summary: [{type: 'PLACED', direction: 'OUT', count: 5}], ...over});
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(over: Record<string, (url: string) => Response> = {}) {
  const urls: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
    const full = String(input);
    const url = full.split('?')[0] ?? '';
    urls.push(full);
    const table: Record<string, (url: string) => Response> = {
      '/explorer/summary': () => json(SUMMARY),
      '/explorer/entities': target => (target.includes('offset=24') ? json({status: READY, items: [card('e3', 'Lê Văn C')], total: 3, next_offset: null}) : json({status: READY, items: [card('e1', 'Nguyễn Văn A', {in_review: true}), card('e2', 'Trần Thị B', {sources: ['Mongo-Commerce', 'Drive-CSKH'], assets: ['c', 'd.pdf']})], total: 3, next_offset: 24})),
      ...over,
    };
    const key = Object.keys(table).find(path => url.endsWith(path));
    return key ? table[key]!(full) : json({code: 'NOT_MOCKED'}, 404);
  }));
  const router = createMemoryRouter([{path: '/outputs/entities', element: <EntitiesPage />}, {path: '*', element: <p>khác</p>}], {initialEntries: ['/outputs/entities']});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
  return urls;
}

beforeEach(() => { localStorage.clear(); resetSession(); sessionStorage.clear(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('Entities page', () => {
  it('shows sources, type counts, charts and the first page of entity cards linking to the detail route', async () => {
    renderPage();
    const sources = await screen.findByRole('region', {name: 'Nguồn tham gia'});
    expect(within(sources).getByText('Mongo-Commerce')).toBeInTheDocument();
    expect(within(sources).getByText('12.000')).toBeInTheDocument();
    const types = screen.getByRole('region', {name: 'Thực thể theo loại'});
    expect(within(types).getByText('4.000')).toBeInTheDocument();
    expect(within(screen.getByRole('region', {name: 'Review'})).getByText('441')).toBeInTheDocument();
    expect(within(screen.getByRole('region', {name: 'Quan hệ theo loại'})).getByText('Khách hàng → Đơn hàng')).toBeInTheDocument();
    expect(within(screen.getByRole('region', {name: 'Quyết định theo vùng'})).getByText('TRUSTED_ID_MATCH')).toBeInTheDocument();
    const card1 = await screen.findByRole('link', {name: 'Nguyễn Văn A'});
    expect(card1).toHaveAttribute('href', '/outputs/entities/e1');
    expect(within(card1).getByText('Đang review')).toBeInTheDocument();
    expect(screen.getByText(/Hiển thị 2 \/ 3 thực thể/)).toHaveTextContent('next_offset=24');
  });

  it('loads more, switches to the table view and sends type, facet and search filters to the API', async () => {
    const urls = renderPage();
    fireEvent.click(await screen.findByRole('button', {name: 'Tải thêm'}));
    expect(await screen.findByRole('link', {name: 'Lê Văn C'})).toBeInTheDocument();
    expect(screen.queryByRole('button', {name: 'Tải thêm'})).toBeNull();
    fireEvent.click(screen.getByRole('radio', {name: 'Bảng'}));
    expect(screen.getByText('Ver')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('radio', {name: /^Đơn hàng/}));
    fireEvent.click(screen.getByRole('button', {name: 'Đang review'}));
    fireEvent.change(screen.getByLabelText('Tìm thực thể'), {target: {value: 'KH-0001'}});
    await waitFor(() => expect(urls.some(url => url.includes('entity_type=ORDER') && url.includes('facet=review') && url.includes('q=KH-0001') && url.includes('offset=0'))).toBe(true));
  });

  it('shows the building progress, the build error and the idle notice instead of the lists', async () => {
    renderPage({'/explorer/summary': () => json({...SUMMARY, status: {...READY, state: 'BUILDING', stage: 'WRITE_INDEX', done: 4, total: 7, elapsed_seconds: 12}})});
    expect(await screen.findByText(/Đang dựng chỉ mục explorer — bước WRITE_INDEX \(4\/7\)/, {}, {timeout: 10000})).toHaveTextContent('· 12s');
    expect(screen.queryByRole('region', {name: 'Danh sách thực thể'})).toBeNull();
    cleanup();
    renderPage({'/explorer/summary': () => json({...SUMMARY, status: {...READY, state: 'ERROR', error: 'L2-M05-EXPLORER-BUILD-FAILED'}})});
    expect(await screen.findByRole('alert')).toHaveTextContent('L2-M05-EXPLORER-BUILD-FAILED');
    cleanup();
    renderPage({'/explorer/summary': () => json({...SUMMARY, status: {...READY, state: 'IDLE'}})});
    expect(await screen.findByText('Chưa dựng chỉ mục explorer.')).toBeInTheDocument();
  });

  it('shows the runtime-off state', async () => {
    renderPage({'/explorer/summary': () => json({code: 'L2_M05_RUNTIME_UNAVAILABLE'}, 503)});
    expect(await screen.findByText('Entity Resolution chưa bật', {}, {timeout: 15000})).toBeInTheDocument();
  });
});

describe('entities model', () => {
  it('buckets member counts and sorts distributions', () => {
    const hist = sizeHistogram({CUSTOMER: {'1': 5, '2': 3, '7': 1, '5': 2}, ORDER: {'1': 4}});
    expect(hist.map(bucket => bucket.total)).toEqual([9, 3, 0, 0, 3]);
    expect(sortedCounts({a: 1, b: 5, c: 0}).map(item => [item.key, item.width])).toEqual([['b', 100], ['a', 20]]);
  });
});
