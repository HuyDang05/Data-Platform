import {cleanup, fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../app/providers';
import {resetSession} from '../../shared/api';
import {SourceListPage} from './SourceListPage';
import {filterSources, NO_FILTERS, publication, relativeTime, sourceKpis} from './sourcesModel';

const ID1 = '8c1d5e07a3f24b91b6d0c45e92a7f813';
const ID2 = '2b7e90c4d1a84f36a5e8b07c63d9f142';
const RUN = '01a1e29f-4d87-77e6-96c6-af3dab1a4b34';
const NOW = Date.parse('2026-11-25T04:00:00Z');
const item = (over: object) => ({source_id: ID1, source_key: 'qh-commerce-mongo', display_name: 'Quang Huy Commerce', connector_key: 'mongodb', lifecycle: 'ACTIVE', validation_state: 'SUCCEEDED', discovery_state: 'SUCCEEDED', last_run: '2026-11-25T03:48:00Z', publication_state: 'PUBLISHED', published_version: 3, technical_owner_id: 'khoa', business_owner_id: 'ha', updated_at: '2026-11-25T02:00:00Z', allowed_actions: ['VALIDATE', 'DISCOVER'], ...over});
const ROWS = [item({}), item({source_id: ID2, source_key: 'qh-cs-drive', display_name: 'CSKH Drive', connector_key: 'google-drive', validation_state: 'FAILED', discovery_state: 'NOT_RUN', publication_state: 'NOT_PUBLISHED', published_version: null, allowed_actions: ['VALIDATE'], technical_owner_id: 'anh'})];
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(list: () => Response, post?: (url: string) => Response) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (init?.method === 'POST') return post ? post(url) : json({run_id: RUN}, 202);
    return url.includes('/sources') ? list() : json({code: 'NOT_MOCKED'}, 404);
  });
  vi.stubGlobal('fetch', fetchMock);
  const router = createMemoryRouter([{path: '/sources', element: <SourceListPage />}, {path: '*', element: <p>khác</p>}], {initialEntries: ['/sources']});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
  return fetchMock;
}

beforeEach(() => { localStorage.clear(); resetSession(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('Source list', () => {
  it('renders real rows, KPIs and publication versions', async () => {
    renderPage(() => json({items: ROWS}));
    expect(await screen.findByText('Quang Huy Commerce')).toBeInTheDocument();
    expect(screen.getByText('Đã publish v3')).toBeInTheDocument();
    expect(screen.getByText('Chưa publish')).toBeInTheDocument();
    const kpis = document.querySelector('.sl__kpis') as HTMLElement;
    expect(within(kpis).getByText('qh-cs-drive')).toBeInTheDocument();
    expect(within(kpis).getByText('Tổng nguồn').nextSibling).toHaveTextContent('2');
    expect(screen.getByText('Hiển thị 2/2')).toBeInTheDocument();
  });

  it('filters by validation and clears', async () => {
    renderPage(() => json({items: ROWS}));
    await screen.findByText('CSKH Drive');
    fireEvent.change(screen.getByLabelText('Validation'), {target: {value: 'FAILED'}});
    expect(screen.queryByText('Quang Huy Commerce')).toBeNull();
    fireEvent.click(screen.getByRole('button', {name: 'Xóa bộ lọc'}));
    expect(screen.getByText('Quang Huy Commerce')).toBeInTheDocument();
  });

  it('sends Validate with an idempotency key only where allowed, then shows the run', async () => {
    const fetchMock = renderPage(() => json({items: ROWS}));
    const row = (await screen.findByText('Quang Huy Commerce')).closest('[role="row"]') as HTMLElement;
    fireEvent.mouseEnter(row);
    expect(within(row).getByRole('button', {name: /Discover/})).toBeInTheDocument();
    fireEvent.click(within(row).getByRole('button', {name: /Validate/}));
    expect(await screen.findByText(/Đã gửi lệnh Validate cho qh-commerce-mongo/)).toBeInTheDocument();
    const post = fetchMock.mock.calls.find(call => (call[1] as RequestInit | undefined)?.method === 'POST')!;
    expect(String(post[0])).toContain(`/sources/${ID1}/actions/validate`);
    expect(new Headers((post[1] as RequestInit).headers).get('Idempotency-Key')).toBeTruthy();
    expect(screen.getByRole('link', {name: 'Theo dõi run'})).toHaveAttribute('href', `/sources/runs/${RUN}`);
    const other = screen.getByText('CSKH Drive').closest('[role="row"]') as HTMLElement;
    fireEvent.mouseEnter(other);
    expect(within(other).queryByRole('button', {name: /Discover/})).toBeNull();
  });

  it('shows the three-step empty state', async () => {
    renderPage(() => json({items: []}));
    expect(await screen.findByText('Chưa có nguồn dữ liệu nào')).toBeInTheDocument();
    expect(screen.getByRole('link', {name: /Tạo nguồn đầu tiên/})).toHaveAttribute('href', '/sources/new');
  });

  it('shows a failed action without hiding the list', async () => {
    renderPage(() => json({items: ROWS}), () => json({code: 'MANAGEMENT_ACTION_INVALID', detail: 'x'}, 422));
    const row = (await screen.findByText('Quang Huy Commerce')).closest('[role="row"]') as HTMLElement;
    fireEvent.mouseEnter(row);
    fireEvent.click(within(row).getByRole('button', {name: /Validate/}));
    await waitFor(() => expect(screen.getByText(/MANAGEMENT_ACTION_INVALID/)).toBeInTheDocument());
    expect(screen.getByText('Quang Huy Commerce')).toBeInTheDocument();
  });
});

describe('model', () => {
  it('derives publication, KPIs, filters and relative time', () => {
    const rows = ROWS as never;
    expect(publication(ROWS[1] as never).code).toBe('NOT_PUBLISHED');
    expect(sourceKpis(rows)).toMatchObject({total: 2, active: 2, published: 1, failedCount: 1});
    expect(filterSources(rows, {...NO_FILTERS, owner: 'anh'})).toHaveLength(1);
    expect(relativeTime('2026-11-25T03:48:00Z', NOW)).toBe('12 phút trước');
    expect(relativeTime(null, NOW)).toBe('—');
  });
});
