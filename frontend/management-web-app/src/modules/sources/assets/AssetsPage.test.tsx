import {cleanup, fireEvent, render, screen, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession} from '../../../shared/api';
import {AssetsPage} from './AssetsPage';
import {aggregateText, buildTree, countsOf, descendants, latestAssets, visibleKeys, type ExplorerAsset} from './assetsModel';

const S1 = '8c1d5e07a3f24b91b6d0c45e92a7f813';
const S2 = '2b7e90c4d1a84f36a5e8b07c63d9f142';
const asset = (id: string, sourceId: string, identity: string, kind: string, parent: string | null, state: string, over: object = {}) => ({
  asset_id: id, source_id: sourceId, kind, identity, parent, technical_metadata: {document_count_estimate: 1204, password: 'hidden'}, eligibility_state: state,
  eligibility_reason: state === 'ELIGIBLE' ? 'MONGODB_COLLECTION_HANDOFF_READY' : 'IMAGE_REQUIRES_LAYER2_OCR_CONTRACT', fact_origin: 'DISCOVERED', provenance: {discovery_run_id: 'run-123456789abcdef0', connector_key: 'mongodb'},
  candidate_id: `cand-${sourceId.slice(0, 4)}-new`, candidate_checksum: 'c'.repeat(64), candidate_version: 'NON_BREAKING', candidate_created_at: '2026-11-24T03:00:00Z', policy_version: 'asset-eligibility-v1', ...over,
});
const ITEMS = [
  asset('a-db', S1, 'qh_commerce', 'DATABASE', null, 'ELIGIBLE'),
  asset('a-orders', S1, 'qh_commerce.orders', 'COLLECTION', 'qh_commerce', 'ELIGIBLE'),
  asset('a-reviews', S1, 'qh_commerce.reviews', 'COLLECTION', 'qh_commerce', 'NEEDS_REVIEW'),
  asset('a-old', S1, 'qh_commerce.legacy', 'COLLECTION', 'qh_commerce', 'ELIGIBLE', {candidate_id: 'cand-old', candidate_created_at: '2026-11-10T03:00:00Z'}),
  asset('b-root', S2, 'gdrive://my-drive/root', 'ROOT', null, 'ELIGIBLE'),
  asset('b-img', S2, 'gdrive://my-drive/root/logo.png', 'FILE', 'gdrive://my-drive/root', 'OUT_OF_SCOPE'),
];
const SOURCES = [S1, S2].map((id, index) => ({source_id: id, source_key: index ? 'qh-cs-drive' : 'qh-commerce-mongo', display_name: index ? 'qh-cs-drive' : 'qh-commerce-mongo', connector_key: index ? 'google-drive' : 'mongodb', lifecycle: 'ACTIVE', validation_state: 'SUCCEEDED', discovery_state: 'SUCCEEDED', updated_at: '2026-11-24T00:00:00Z'}));
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(path = '/sources/assets', assets: () => Response = () => json({items: ITEMS})) {
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input).split('?')[0] ?? '';
    if (url.endsWith('/assets')) return assets();
    if (url.endsWith('/sources')) return json({items: SOURCES});
    return json({code: 'NOT_MOCKED'}, 404);
  }));
  const router = createMemoryRouter([{path: '/sources/assets', element: <AssetsPage />}, {path: '/sources/assets/:assetId', element: <AssetsPage />}, {path: '*', element: <p>khác</p>}], {initialEntries: [path]});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
}

beforeEach(() => { localStorage.clear(); resetSession(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('Asset explorer', () => {
  it('builds the tree from the newest candidate per source and shows aggregate counts', async () => {
    renderPage();
    const tree = await screen.findByRole('tree');
    expect(await within(tree).findByText('qh-commerce-mongo')).toBeInTheDocument();
    expect(within(tree).getByText('qh-cs-drive')).toBeInTheDocument();
    expect(screen.getByText(/Danh sách rút gọn · 5 asset của 2 nguồn/)).toBeInTheDocument();
    fireEvent.click(within(tree).getByRole('treeitem', {name: /qh-commerce-mongo/}));
    fireEvent.click(await within(tree).findByRole('treeitem', {name: /^qh_commerce/}));
    const table = screen.getByRole('region', {name: 'Danh sách asset'});
    expect((await within(table).findAllByText('qh_commerce.orders')).length).toBeGreaterThan(0);
    expect(within(table).queryAllByText('qh_commerce.legacy')).toHaveLength(0);
    expect(within(table).getAllByText('Collection sẵn sàng chuyển sang Layer 2').length).toBeGreaterThan(0);
    expect(within(table).getAllByText('~1.204 bản ghi').length).toBeGreaterThan(0);
  });

  it('filters tree and table by eligibility', async () => {
    renderPage();
    await within(await screen.findByRole('tree')).findByText('qh-commerce-mongo');
    fireEvent.change(screen.getByLabelText('Eligibility'), {target: {value: 'NEEDS_REVIEW'}});
    const tree = screen.getByRole('tree');
    expect(await within(tree).findByText('qh_commerce.reviews')).toBeInTheDocument();
    expect(within(tree).queryByText('qh_commerce.orders')).toBeNull();
    expect(within(tree).queryByText('qh-cs-drive')).toBeNull();
  });

  it('opens the drawer for a leaf with candidate link, provenance and no secrets', async () => {
    renderPage('/sources/assets/a-reviews');
    const drawer = await screen.findByRole('dialog');
    expect(await within(drawer).findByText('document_count_estimate')).toBeInTheDocument();
    expect(within(drawer).queryByText('password')).toBeNull();
    expect(within(drawer).getByRole('link', {name: 'Mở candidate để duyệt'})).toHaveAttribute('href', '/sources/approvals/cand-8c1d-new');
    fireEvent.click(within(drawer).getByRole('tab', {name: 'Provenance'}));
    expect(within(drawer).getByText('asset-eligibility-v1')).toBeInTheDocument();
    fireEvent.click(within(drawer).getByRole('tab', {name: /Cảnh báo/}));
    expect(within(drawer).getByText(/IMAGE_REQUIRES_LAYER2_OCR_CONTRACT/)).toBeInTheDocument();
    fireEvent.click(within(drawer).getByRole('tab', {name: 'Candidate'}));
    expect(within(drawer).getByText('NON_BREAKING')).toBeInTheDocument();
  });

  it('shows a not-found state for an unknown asset and a retryable error', async () => {
    renderPage('/sources/assets/unknown');
    expect(await screen.findByText('Không tìm thấy asset')).toBeInTheDocument();
  });

  it('shows a retryable error state', async () => {
    renderPage('/sources/assets', () => json({code: 'GATEWAY_FAILED'}, 400));
    expect(await screen.findByText('Không tải được danh sách asset', {}, {timeout: 15000})).toBeInTheDocument();
    expect(screen.getByRole('button', {name: /Thử lại/})).toBeInTheDocument();
  });
});

describe('assets model', () => {
  const items = ITEMS as unknown as ExplorerAsset[];
  it('keeps the newest candidate, counts leaves and filters ancestors', () => {
    const latest = latestAssets(items);
    expect(latest).toHaveLength(5);
    const tree = buildTree(latest, new Map([[S1, 'qh-commerce-mongo']]));
    const root = `src:${S1}`;
    expect(countsOf(descendants(tree, root))).toEqual({ELIGIBLE: 1, NEEDS_REVIEW: 1, OUT_OF_SCOPE: 0});
    expect(aggregateText({ELIGIBLE: 3, NEEDS_REVIEW: 1, OUT_OF_SCOPE: 0})).toBe('3 đủ · 1 review');
    const keep = visibleKeys(tree, '', 'NEEDS_REVIEW');
    expect(keep?.has(root)).toBe(true);
    expect(keep?.has(`${S1}|qh_commerce.orders`)).toBe(false);
    expect(visibleKeys(tree, '', '')).toBeNull();
  });
});
