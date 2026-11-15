import {QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {cleanup, render, screen, waitFor} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {MemoryRouter} from 'react-router-dom';
import {afterEach, expect, it, vi} from 'vitest';
import {getAssets, getConnectors, getLayer2Runs, getManifests, getSources, processLayer2Manifest} from '../../api/management';
import {
  ApprovalDetailPage, ApprovalListPage, AssetExplorerPage, AuditPage, filterAssetsByType,
  RunListPage,
} from './OperationalPages';
import type {Asset} from './model';

const {candidate} = vi.hoisted(() => ({candidate: {
  candidate_id: 'candidate-1', source_id: 'source-1', state: 'READY', publication_gate: 'READY_FOR_REVIEW',
  expected_manifest_version: 0, decision_version: 0, allowed_actions: ['APPROVE'], publication_blockers: [] as string[],
  assets: [{
    asset_id: 'asset-1', source_id: 'source-1', kind: 'COLLECTION', identity: 'product-managements.accounts',
    parent: 'product-managements', hierarchy: [
      {kind: 'DATABASE', identity: 'product-managements'},
      {kind: 'COLLECTION', identity: 'product-managements.accounts'},
    ],
    technical_metadata: {database: 'product-managements', collection: 'accounts'},
    eligibility_state: 'ELIGIBLE', eligibility_reason: 'Metadata matches policy', fact_origin: 'DISCOVERED',
    provenance: {discovery_run_id: 'run-1'}, candidate_id: 'candidate-1', candidate_checksum: 'a'.repeat(64),
    candidate_version: 'INITIAL', candidate_created_at: '2026-10-23T00:00:00Z', policy_version: 'v1',
  }],
}}));

vi.mock('../../api/management', () => ({
  getAssets: vi.fn().mockResolvedValue({items: []}),
  getConnectors: vi.fn().mockResolvedValue({items: []}),
  getSources: vi.fn().mockResolvedValue({items: []}),
  getRuns: vi.fn().mockResolvedValue({items: []}),
  getCandidates: vi.fn().mockResolvedValue({items: []}),
  getCandidate: vi.fn().mockResolvedValue(candidate),
  getManifests: vi.fn().mockResolvedValue({items: []}),
  getLayer2Runs: vi.fn().mockResolvedValue({items: [], next_cursor: null}),
  getAudit: vi.fn().mockResolvedValue({items: []}),
  decideCandidate: vi.fn(),
  reviewCandidateAsset: vi.fn(),
  publishCandidate: vi.fn(),
  processLayer2Manifest: vi.fn(),
}));

function renderPage(page: React.ReactNode) {
  const client = new QueryClient({defaultOptions: {queries: {retry: false}}});
  return render(<MemoryRouter><QueryClientProvider client={client}>{page}</QueryClientProvider></MemoryRouter>);
}

afterEach(cleanup);

it.each([
  [<AssetExplorerPage/>, 'Tài sản & mô hình dữ liệu', 'Chưa có tài sản được discovery'],
  [<RunListPage/>, 'Vận hành / Runs', 'Chưa có run'],
  [<ApprovalListPage/>, 'Phê duyệt publication', 'Không có candidate chờ duyệt'],
  [<AuditPage/>, 'Nhật ký kiểm toán', 'Chưa có audit event'],
])('renders operational empty states', async (page, heading, empty) => {
  renderPage(page);
  expect(screen.getByRole('heading', {name: heading})).toBeInTheDocument();
  expect(await screen.findByText(empty)).toBeInTheDocument();
});

it('renders a readable asset name and hierarchy in candidate review', async () => {
  renderPage(<ApprovalDetailPage/>);

  expect(await screen.findByRole('link', {name: 'accounts'})).toHaveAttribute('href', '/assets/asset-1');
  expect(screen.getByText('product-managements / accounts')).toBeInTheDocument();
  expect(screen.getByText('COLLECTION')).toBeInTheDocument();
  expect(screen.getByText('Quyết định cấp candidate · 1 tài sản')).toBeInTheDocument();
  expect(screen.getByRole('button', {name: 'Phê duyệt candidate'})).toBeInTheDocument();
  expect(screen.getByRole('button', {name: 'Yêu cầu sửa candidate'})).toBeInTheDocument();
  expect(screen.getByRole('button', {name: 'Từ chối candidate'})).toBeInTheDocument();
});

it('builds catalog labels and filters assets by data type and connector', async () => {
  const mongoAsset = candidate.assets[0] as Asset;
  const driveAsset: Asset = {
    ...mongoAsset,
    asset_id: 'asset-2',
    source_id: 'source-2',
    kind: 'FILE' as const,
    identity: 'gdrive://reports/summary.pdf',
    hierarchy: [{kind: 'FILE', identity: 'gdrive://reports/summary.pdf'}],
    technical_metadata: {name: 'summary.pdf'},
  };
  vi.mocked(getAssets).mockResolvedValue({items: [mongoAsset, driveAsset]});
  vi.mocked(getSources).mockResolvedValue({items: [
    {source_id: 'source-1', connector_key: 'mongodb'},
    {source_id: 'source-2', connector_key: 'google-drive'},
  ] as Awaited<ReturnType<typeof getSources>>['items']});
  vi.mocked(getConnectors).mockResolvedValue({items: [
    {key: 'mongodb', native_category: 'NOSQL_DATABASE'},
    {key: 'google-drive', native_category: 'COLLABORATIVE_FILE_STORAGE'},
    {key: 'postgresql', native_category: 'RELATIONAL_DATABASE'},
  ] as Awaited<ReturnType<typeof getConnectors>>['items']});

  const user = userEvent.setup();
  renderPage(<AssetExplorerPage/>);

  expect(await screen.findByRole('link', {name: 'accounts'})).toBeInTheDocument();
  expect(screen.getByRole('link', {name: 'summary.pdf'})).toBeInTheDocument();
  await user.click(screen.getByRole('combobox', {name: /connector/i}));
  expect(await screen.findByRole('option', {name: 'nosql - mongodb'})).toBeInTheDocument();
  expect(await screen.findByRole('option', {name: 'relational - postgresql'})).toBeInTheDocument();
  expect(filterAssetsByType(
    [mongoAsset, driveAsset],
    'nosql - mongodb',
    new Map([['source-1', 'mongodb'], ['source-2', 'google-drive']]),
    new Map([['mongodb', 'nosql'], ['google-drive', 'unstructured file']]),
  )).toEqual([mongoAsset]);
});

it('blocks publication before the request when the source has no business owner', async () => {
  candidate.state = 'APPROVED';
  candidate.publication_gate = 'BUSINESS_OWNER_REQUIRED';
  candidate.allowed_actions = [];
  candidate.publication_blockers = ['BUSINESS_OWNER_REQUIRED'];

  renderPage(<ApprovalDetailPage/>);

  expect(await screen.findByText('Chưa thể publish manifest')).toBeInTheDocument();
  expect(screen.getAllByRole('link', {name: 'chi tiết source'}).at(-1)).toHaveAttribute('href', '/sources/source-1');
  expect(screen.getAllByRole('button', {name: 'Publish manifest'}).at(-1)).toBeDisabled();

  candidate.state = 'READY';
  candidate.publication_gate = 'READY_FOR_REVIEW';
  candidate.allowed_actions = ['APPROVE'];
  candidate.publication_blockers = [];
});

it('enables Layer 2 re-handoff after the source process was deleted', async () => {
  candidate.state = 'PUBLISHED';
  candidate.allowed_actions = [];
  candidate.publication_gate = 'READY_FOR_PUBLICATION';
  vi.mocked(getLayer2Runs).mockResolvedValue({items: [], next_cursor: null});
  vi.mocked(getManifests).mockResolvedValue({items: [{
    manifest_id: 'manifest-current', candidate_id: candidate.candidate_id,
    source_id: candidate.source_id, status: 'CURRENT', manifest_version: 1,
    published_at: '2026-11-15T00:00:00Z', handoff_state: 'ACTIVE', checksum: 'a'.repeat(64),
  }], next_cursor: null} as Awaited<ReturnType<typeof getManifests>>);
  vi.mocked(processLayer2Manifest).mockResolvedValue({manifest_id: 'manifest-current', state: 'QUEUED'});
  const user = userEvent.setup();
  renderPage(<ApprovalDetailPage/>);

  const publishAgain = await screen.findByRole('button', {name: 'Publish lại vào Layer 2'});
  expect(publishAgain).toBeEnabled();
  expect(screen.getByText('Có thể publish lại vào Layer 2')).toBeInTheDocument();
  await user.click(publishAgain);
  await waitFor(() => expect(processLayer2Manifest).toHaveBeenCalledWith('manifest-current'));

  candidate.state = 'READY';
  candidate.allowed_actions = ['APPROVE'];
  candidate.publication_gate = 'READY_FOR_REVIEW';
});

it('keeps publish disabled while the source still has a Layer 2 process', async () => {
  candidate.state = 'PUBLISHED';
  candidate.allowed_actions = [];
  vi.mocked(getLayer2Runs).mockResolvedValue({items: [{
    run_id: 'layer2-run-1', source_id: candidate.source_id,
  }], next_cursor: null} as Awaited<ReturnType<typeof getLayer2Runs>>);
  vi.mocked(getManifests).mockResolvedValue({items: [{
    manifest_id: 'manifest-current', candidate_id: candidate.candidate_id,
    source_id: candidate.source_id, status: 'CURRENT', manifest_version: 1,
    published_at: '2026-11-15T00:00:00Z', handoff_state: 'ACTIVE', checksum: 'a'.repeat(64),
  }], next_cursor: null} as Awaited<ReturnType<typeof getManifests>>);
  renderPage(<ApprovalDetailPage/>);

  expect(await screen.findByText('Source đã có process ở Layer 2')).toBeInTheDocument();
  expect(screen.getByRole('button', {name: /Publish/})).toBeDisabled();

  candidate.state = 'READY';
  candidate.allowed_actions = ['APPROVE'];
});
