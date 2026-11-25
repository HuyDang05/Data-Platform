import {cleanup, fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession} from '../../../shared/api';
import {assetCounts, diffLines, sanitize, visibleTree, type Asset} from './detailModel';
import {SourceDetailPage} from './SourceDetailPage';

const SRC = '8c1d5e07a3f24b91b6d0c45e92a7f813';
const RUN = '01a1e29f-4d87-77e6-96c6-af3dab1a4b34';
const MANIFEST = '5f0c8a21d4b94e73a6c1e82b07d935f4';
const cfg = (n: number, extra: object = {}) => ({config_version_id: `cfg-${n}`, version_no: n, status: n === 2 ? 'PUBLISHED' : 'SUPERSEDED', source_type: 'MONGODB', endpoint: {srv_host: 'cluster0.x.mongodb.net', database: 'qh'}, scope: {include_collections: ['orders']}, credential_ref_id: '9a3e1d70c2b84f56b8e0d41a7c6f2e93', canonical_hash: 'a'.repeat(64), created_by: 'operator', created_at: `2026-11-1${n}T03:00:00Z`, ...extra});
const asset = (identity: string, kind: string, parent: string | null, state = 'ELIGIBLE') => ({asset_id: `id-${identity}`, kind, identity, parent, technical_metadata: {document_count: 12, password: 'hidden'}, eligibility_state: state, eligibility_reason: 'Đủ điều kiện', fact_origin: 'DISCOVERED', candidate_id: 'cand-1', provenance: {discovery_run_id: RUN}});
const SOURCE = {
  source_id: SRC, source_key: 'qh-commerce-mongo', display_name: 'Quang Huy Commerce', connector_key: 'mongodb', lifecycle: 'ACTIVE', validation_state: 'SUCCEEDED', discovery_state: 'SUCCEEDED', publication_state: 'PUBLISHED',
  technical_owner_id: 'khoa', business_owner_id: 'ha', updated_at: '2026-11-25T02:00:00Z', credential_ref: '9a3e1d70c2b84f56b8e0d41a7c6f2e93', allowed_actions: ['VALIDATE', 'DISCOVER'],
  configuration_versions: [cfg(1), cfg(2, {scope: {include_collections: ['orders', 'customers']}})],
  assets: [asset('qh', 'DATABASE', null), asset('qh/orders', 'COLLECTION', 'qh'), asset('qh/legacy', 'COLLECTION', 'qh', 'NEEDS_REVIEW')],
  activity: [{event_id: 'e1', principal_id: 'operator', action: 'SOURCE_CREATED', result: 'COMMITTED', correlation_id: 'c9b2e41f07a34c58', occurred_at: '2026-11-11T03:00:00Z'}, {event_id: 'e2', principal_id: 'operator', action: 'DISCOVERY_COMPLETED', result: 'SUCCEEDED', occurred_at: '2026-11-24T03:13:02Z'}],
};
const RUNS = [
  {run_id: RUN, source_id: SRC, kind: 'discover', state: 'SUCCEEDED', progress: 100, current_step: 'SUCCEEDED', created_at: '2026-11-24T03:13:02Z', completed_at: '2026-11-24T03:13:14Z', allowed_actions: []},
  {run_id: 'other', source_id: 'zzz', kind: 'validate', state: 'FAILED', progress: 100, created_at: '2026-11-24T03:00:00Z', allowed_actions: []},
];
const MANIFESTS = [{manifest_id: MANIFEST, manifest_version: 3, status: 'CURRENT', published_at: '2026-11-24T03:20:00Z', checksum: 'b'.repeat(64), handoff_state: 'ACTIVE', adapter: {key: 'mongodb', version: '1.2.0'}, assets: [{}, {}]}];
const HANDOFF = {manifest_version: 3, eligible_assets: [{}, {}], config_reference: 'cfg-2', read_reference: {reference_id: 'ref-1234567890abcdef', audience: 'layer2-ingestion', revocation_state: 'ACTIVE', expires_at: '2026-11-25T03:20:00Z'}, delivery_state: 'PENDING_OUTBOX'};
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(handler: (url: string, init?: RequestInit) => Response | undefined = () => undefined, path = `/sources/${SRC}`) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input).split('?')[0] ?? '';
    const custom = handler(url, init);
    if (custom) return custom;
    if (init?.method === 'POST') return json({run_id: RUN, source_id: SRC, kind: 'validate', state: 'QUEUED', progress: 0, created_at: new Date().toISOString(), allowed_actions: ['CANCEL']}, 202);
    if (url.endsWith(`/sources/${SRC}`)) return json(SOURCE);
    if (url.endsWith('/runs') && !url.includes('layer2')) return json({items: RUNS});
    if (url.includes(`/runs/${RUN}`)) return json(RUNS[0]);
    if (url.endsWith('/manifests')) return json({items: MANIFESTS});
    if (url.endsWith('/handoff')) return json(HANDOFF);
    if (url.includes('/layer2/runs')) return json({items: [{run_id: 'l2-run-1', state: 'RUNNING', source_id: SRC, manifest_id: MANIFEST}]});
    return json({code: 'NOT_MOCKED'}, 404);
  });
  vi.stubGlobal('fetch', fetchMock);
  const router = createMemoryRouter([{path: '/sources/:sourceId', element: <SourceDetailPage />}, {path: '*', element: <p>khác</p>}], {initialEntries: [path]});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
  return fetchMock;
}

beforeEach(() => { localStorage.clear(); resetSession(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('Source detail', () => {
  it('shows the real identity, badges and overview cards', async () => {
    renderPage();
    expect(await screen.findByRole('heading', {name: 'Quang Huy Commerce'})).toBeInTheDocument();
    expect(screen.getAllByText('qh-commerce-mongo').length).toBeGreaterThan(0);
    expect(screen.getAllByText('Đã publish').length).toBeGreaterThan(0);
    expect(await screen.findByText('v3')).toBeInTheDocument();
    expect(await screen.findByText('PENDING_OUTBOX')).toBeInTheDocument();
    expect(await screen.findByRole('link', {name: /Mở run/})).toHaveAttribute('href', '/pipeline/runs/l2-run-1');
    const donut = screen.getByRole('img', {name: '3 asset'});
    expect(donut).toBeInTheDocument();
    expect(screen.getByText('Đủ điều kiện').nextSibling).toHaveTextContent('2');
  });

  it('starts a validation, tracks it and sends an idempotency key', async () => {
    const fetchMock = renderPage();
    fireEvent.click(await screen.findByRole('button', {name: 'Validate'}));
    await waitFor(() => expect(fetchMock.mock.calls.some(call => (call[1] as RequestInit | undefined)?.method === 'POST')).toBe(true));
    const post = fetchMock.mock.calls.find(call => (call[1] as RequestInit | undefined)?.method === 'POST')!;
    expect(String(post[0])).toContain(`/sources/${SRC}/actions/validate`);
    expect(new Headers((post[1] as RequestInit).headers).get('Idempotency-Key')).toBeTruthy();
    expect(await screen.findByText('Validation')).toBeInTheDocument();
  });

  it('turns a failed run into a danger banner with the terminal code and a result link', async () => {
    renderPage(url => (url.includes(`/runs/${RUN}`) ? json({...RUNS[0], kind: 'validate', state: 'FAILED', current_step: 'MONGO_AUTH_FAILED', progress: 100}) : undefined));
    fireEvent.click(await screen.findByRole('button', {name: 'Validate'}));
    expect(await screen.findByText('MONGO_AUTH_FAILED')).toBeInTheDocument();
    expect(screen.getByText(/Validation thất bại/)).toBeInTheDocument();
    expect(screen.getByRole('link', {name: 'Xem kết quả'})).toHaveAttribute('href', `/sources/runs/${RUN}`);
    fireEvent.click(screen.getByRole('button', {name: 'Đóng'}));
    expect(screen.queryByText('MONGO_AUTH_FAILED')).toBeNull();
  });

  it('lists the source activity newest first with actor and correlation', async () => {
    renderPage(undefined, `/sources/${SRC}?tab=activity`);
    const items = await screen.findAllByText(/^(SOURCE_CREATED|DISCOVERY_COMPLETED)$/);
    expect(items.map(item => item.textContent)).toEqual(['DISCOVERY_COMPLETED', 'SOURCE_CREATED']);
    expect(screen.getByText(/corr c9b2e41f/)).toBeInTheDocument();
    expect(screen.getByRole('link', {name: 'Mở Audit'})).toHaveAttribute('href', `/audit?resource=${SRC}`);
  });

  it('disables actions while a run is active and when the role is missing', async () => {
    renderPage(url => (url.endsWith('/runs') ? json({items: [{...RUNS[0], state: 'RUNNING', progress: 50, completed_at: null, allowed_actions: ['CANCEL']}]}) : url.includes(`/runs/${RUN}`) ? json({...RUNS[0], state: 'RUNNING', progress: 50, completed_at: null, allowed_actions: ['CANCEL']}) : undefined));
    expect(await screen.findByRole('progressbar')).toHaveAttribute('aria-valuenow', '50');
    expect(screen.getByRole('button', {name: 'Hủy'})).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Validate'})).toBeDisabled();
  });

  it('compares two configuration versions and keeps secrets out of the view', async () => {
    renderPage(undefined, `/sources/${SRC}?tab=config`);
    expect(await screen.findByRole('region', {name: 'Cấu hình đã sanitize'})).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'So sánh 2 phiên bản'}));
    const diff = await screen.findByRole('region', {name: 'So sánh cấu hình'});
    expect(within(diff).getAllByText(/customers/).length).toBeGreaterThan(0);
    expect(screen.getByText(/dòng thêm/)).toBeInTheDocument();
  });

  it('opens the asset drawer from the tree without leaking secret metadata', async () => {
    renderPage(undefined, `/sources/${SRC}?tab=assets`);
    fireEvent.click(await screen.findByRole('button', {name: 'Mở rộng'}).catch(() => screen.findByText('orders')));
    fireEvent.click(await screen.findByRole('treeitem', {name: /orders/}));
    expect(await screen.findByText('document_count')).toBeInTheDocument();
    expect(screen.queryByText('password')).toBeNull();
  });

  it('loads the handoff of a manifest on demand', async () => {
    renderPage(undefined, `/sources/${SRC}?tab=manifests`);
    fireEvent.click(await screen.findByRole('button', {name: /v3/}));
    expect(await screen.findByText('layer2-ingestion')).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Xếp hàng xử lý Layer 2'})).toBeEnabled();
  });

  it('shows the not-found state with a way back', async () => {
    renderPage(url => (url.endsWith(`/sources/${SRC}`) ? json({code: 'MANAGEMENT_NOT_FOUND', detail: 'x'}, 404) : undefined));
    expect(await screen.findByText('Không tìm thấy nguồn')).toBeInTheDocument();
    expect(screen.getByRole('link', {name: 'Về danh sách nguồn'})).toHaveAttribute('href', '/sources');
  });
});

describe('detail model', () => {
  const a = (identity: string, parent: string | null): Asset => ({asset_id: identity, kind: 'FILE', identity, parent, eligibility_state: 'ELIGIBLE'});
  it('diffs lines, builds the tree and strips secrets', () => {
    const result = diffLines(['a', 'b', 'c'], ['a', 'c', 'd']);
    expect(result).toMatchObject({added: 1, removed: 1});
    const tree = visibleTree([a('root', null), a('root/x', 'root')], new Set(['root']));
    expect(tree.map(node => node.depth)).toEqual([0, 1]);
    expect(visibleTree([a('root', null), a('root/x', 'root')], new Set()).length).toBe(1);
    expect(assetCounts([a('1', null)]).ELIGIBLE).toBe(1);
    expect(sanitize({endpoint: {host: 'h', password: 'x', nested: {private_key: 'k', ok: 1}}})).toEqual({endpoint: {host: 'h', nested: {ok: 1}}});
  });
});
