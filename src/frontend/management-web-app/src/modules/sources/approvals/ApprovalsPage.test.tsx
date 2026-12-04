import {cleanup, fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession} from '../../../shared/api';
import {describeFailure, eligibilityCounts, groupCounts, groupOf, nextManifestVersion} from './approvals.model';
import {ApprovalsPage} from './ApprovalsPage';

const S1 = '8c1d5e07a3f24b91b6d0c45e92a7f813';
const S2 = '2b7e90c4d1a84f36a5e8b07c63d9f142';
const C1 = '7d1c0000-0000-4000-8000-000000000001';
const C2 = '9e2d0000-0000-4000-8000-000000000002';
const C3 = 'a3f40000-0000-4000-8000-000000000003';
const sum = (id: string, source: string, state: string, over: object = {}) => ({candidate_id: id, source_id: source, state, change_type: 'NON_BREAKING', created_at: '2026-11-24T03:00:00Z', decision_version: 2, expected_manifest_version: 3, publication_gate: 'READY_FOR_REVIEW', publication_blockers: [], allowed_actions: [], ...over});
const asset = (id: string, identity: string, state: string, over: object = {}) => ({asset_id: id, kind: 'COLLECTION', identity, eligibility_state: state, eligibility_reason: state === 'ELIGIBLE' ? 'MONGODB_COLLECTION_HANDOFF_READY' : 'NEEDS_HUMAN', ...over});
const detail = (over: object = {}) => ({...sum(C1, S1, 'PENDING_APPROVAL', {allowed_actions: ['REVIEW_ASSET', 'REJECT', 'REQUEST_CHANGES']}), assets: [asset('a1', 'qh.orders', 'ELIGIBLE'), asset('a2', 'qh.reviews', 'NEEDS_REVIEW'), asset('a3', 'qh.tmp', 'OUT_OF_SCOPE')], ...over});
const LIST = [sum(C1, S1, 'PENDING_APPROVAL'), sum(C2, S2, 'APPROVED', {allowed_actions: ['PUBLISH']}), sum(C3, S1, 'PUBLISHED')];
const SOURCES = [{source_id: S1, source_key: 'qh-commerce-mongo', display_name: 'Quang Huy Commerce', connector_key: 'mongodb', lifecycle: 'ACTIVE', validation_state: 'SUCCEEDED', discovery_state: 'SUCCEEDED', updated_at: '2026-11-24T00:00:00Z'}, {source_id: S2, source_key: 'qh-cs-drive', display_name: 'CSKH Drive', connector_key: 'google-drive', lifecycle: 'ACTIVE', validation_state: 'SUCCEEDED', discovery_state: 'SUCCEEDED', updated_at: '2026-11-24T00:00:00Z'}];
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(path: string, handler: (url: string, init?: RequestInit) => Response | undefined = () => undefined) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input).split('?')[0] ?? '';
    const custom = handler(url, init);
    if (custom) return custom;
    if (url.endsWith('/candidates')) return json({items: LIST});
    if (url.endsWith(`/candidates/${C1}`)) return json(detail());
    if (url.endsWith(`/candidates/${C2}`)) return json({...sum(C2, S2, 'APPROVED', {allowed_actions: ['PUBLISH']}), assets: [asset('b1', 'drive.root', 'ELIGIBLE')]});
    if (url.endsWith(`/candidates/${C3}`)) return json({...sum(C3, S1, 'PUBLISHED'), assets: [asset('c1', 'qh.orders', 'ELIGIBLE')]});
    if (url.endsWith('/sources')) return json({items: SOURCES});
    if (url.endsWith(`/sources/${S1}/manifests`)) return json({items: [{manifest_id: 'm-4444444444444444', manifest_version: 4, candidate_id: C3, published_at: '2026-11-24T04:00:00Z', checksum: 'd'.repeat(64), handoff_state: 'ACTIVE', status: 'CURRENT'}]});
    if (url.includes('/layer2/runs')) return json({items: [{run_id: 'l2-run-1', manifest_id: 'm-4444444444444444', source_id: S1}]});
    return json({code: 'NOT_MOCKED'}, 404);
  });
  vi.stubGlobal('fetch', fetchMock);
  const router = createMemoryRouter([{path: '/sources/approvals', element: <ApprovalsPage />}, {path: '/sources/approvals/:candidateId', element: <ApprovalsPage />}, {path: '*', element: <p>khác</p>}], {initialEntries: [path]});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
  return fetchMock;
}
const posts = (mock: ReturnType<typeof vi.fn>) => mock.mock.calls.filter(call => (call[1] as RequestInit | undefined)?.method === 'POST');

beforeEach(() => { localStorage.clear(); resetSession(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('[TC-UI-001][FR-15] Approvals', () => {
  it('groups candidates into the four tabs with real counts', async () => {
    renderPage('/sources/approvals');
    const list = await screen.findByRole('complementary', {name: 'Candidates'});
    expect(await within(list).findByText('Quang Huy Commerce')).toBeInTheDocument();
    expect(within(list).getByRole('tab', {name: /Pending review/})).toHaveTextContent('1');
    fireEvent.click(within(list).getByRole('tab', {name: /Approved, not published/}));
    expect(await within(list).findByText('CSKH Drive')).toBeInTheDocument();
    expect(screen.getByText('Select a candidate to view details')).toBeInTheDocument();
  });

  it('blocks approval until NEEDS_REVIEW assets are classified, with a reason for the review', async () => {
    const mock = renderPage(`/sources/approvals/${C1}`);
    const approve = await screen.findByRole('button', {name: 'Approve'});
    expect(approve).toBeDisabled();
    expect(screen.getByText(/Still/).textContent).toContain('1');
    fireEvent.click(screen.getByRole('button', {name: 'Mark out of scope'}));
    const group = screen.getByRole('group', {name: 'Mark out of scope'});
    expect(within(group).getByRole('button', {name: 'Confirm'})).toBeDisabled();
    fireEvent.change(within(group).getByRole('textbox'), {target: {value: 'Ảnh cần OCR'}});
    fireEvent.click(within(group).getByRole('button', {name: 'Confirm'}));
    await waitFor(() => expect(posts(mock)).toHaveLength(1));
    const [url, init] = posts(mock)[0]!;
    expect(String(url)).toContain(`/candidates/${C1}/assets/a2/review`);
    expect(JSON.parse(String((init as RequestInit).body))).toEqual({decision: 'OUT_OF_SCOPE', reason: 'Ảnh cần OCR', expected_version: 2});
  });

  it('approves with the decision_version and the reason', async () => {
    let approved = false;
    const mock = renderPage(`/sources/approvals/${C1}`, (url, init) => {
      if (init?.method === 'POST' && url.endsWith('/actions/approve')) { approved = true; return json(detail({state: 'APPROVED', decision_version: 3, allowed_actions: ['PUBLISH'], assets: [asset('a1', 'qh.orders', 'ELIGIBLE')]})); }
      if (url.endsWith(`/candidates/${C1}`)) return json(approved ? detail({state: 'APPROVED', decision_version: 3, allowed_actions: ['PUBLISH'], assets: [asset('a1', 'qh.orders', 'ELIGIBLE')]}) : detail({allowed_actions: ['APPROVE'], assets: [asset('a1', 'qh.orders', 'ELIGIBLE')]}));
      return undefined;
    });
    await screen.findByRole('button', {name: 'Approve'});
    fireEvent.change(screen.getByPlaceholderText(/State the basis of the decision/), {target: {value: 'Phạm vi đúng'}});
    await waitFor(() => expect(screen.getByRole('button', {name: 'Approve'})).toBeEnabled());
    fireEvent.click(screen.getByRole('button', {name: 'Approve'}));
    await waitFor(() => expect(posts(mock)).toHaveLength(1));
    expect(JSON.parse(String((posts(mock)[0]![1] as RequestInit).body))).toEqual({reason: 'Phạm vi đúng', expected_version: 2});
    expect(await screen.findByText(/Publish v4/)).toBeInTheDocument();
  });

  it('publishes an approved candidate after confirmation and shows the receipt', async () => {
    const mock = renderPage(`/sources/approvals/${C2}`, (url, init) => (init?.method === 'POST' && url.endsWith('/actions/publish') ? json({receipt_id: 'rcpt-1234567890abcdef', candidate_id: C2, manifest_id: 'm-9999999999999999', manifest_version: 4, published_at: '2026-11-25T01:00:00Z', replayed: false, handoff: {delivery_state: 'PENDING_OUTBOX', integrity_checksum: 'e'.repeat(64)}}) : undefined));
    fireEvent.click(await screen.findByRole('button', {name: 'Publish v4'}));
    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).getByText(/record reading → normalization/)).toBeInTheDocument();
    fireEvent.click(within(dialog).getByRole('button', {name: 'Publishing'}));
    expect(await screen.findByText('Publish receipt')).toBeInTheDocument();
    expect(screen.getByText('PENDING_OUTBOX')).toBeInTheDocument();
    const [, init] = posts(mock)[0]!;
    expect(new Headers((init as RequestInit).headers).get('Idempotency-Key')).toBeTruthy();
    expect(JSON.parse(String((init as RequestInit).body)).expected_version).toBe(3);
  });

  it('shows the stale-version conflict with a reload button', async () => {
    renderPage(`/sources/approvals/${C2}`, (url, init) => (init?.method === 'POST' ? json({code: 'M03-STALE-CANDIDATE', detail: 'x'}, 409) : undefined));
    fireEvent.click(await screen.findByRole('button', {name: 'Publish v4'}));
    fireEvent.click(within(await screen.findByRole('dialog')).getByRole('button', {name: 'Publishing'}));
    expect(await screen.findByText('The candidate was changed by someone else')).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Reload'})).toBeInTheDocument();
  });

  it('builds a receipt for an already published candidate from its manifest', async () => {
    renderPage(`/sources/approvals/${C3}`);
    expect(await screen.findByText('Publish receipt')).toBeInTheDocument();
    expect(screen.getByText('v4')).toBeInTheDocument();
    expect(await screen.findByRole('link', {name: 'Track processing run'})).toHaveAttribute('href', '/pipeline/runs/l2-run-1');
  });

  it('blocks publish and links to the source when the business owner is missing', async () => {
    renderPage(`/sources/approvals/${C2}`, url => (url.endsWith(`/candidates/${C2}`) ? json({...sum(C2, S2, 'APPROVED', {publication_blockers: ['BUSINESS_OWNER_REQUIRED'], publication_gate: 'BUSINESS_OWNER_REQUIRED', allowed_actions: []}), assets: []}) : undefined));
    expect(await screen.findByText('Cannot publish: Business owner missing.')).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Publish v4'})).toBeDisabled();
    expect(screen.getByRole('link', {name: 'Edit owner →'})).toHaveAttribute('href', `/sources/${S2}`);
  });
});

describe('approvals model', () => {
  it('groups states, counts assets and maps failures', () => {
    expect(groupOf('PENDING_APPROVAL')).toBe('pending');
    expect(groupOf('NEEDS_CHANGES')).toBe('rejected');
    expect(groupCounts(LIST as never).published).toBe(1);
    expect(eligibilityCounts(detail().assets as never)).toEqual({ELIGIBLE: 1, NEEDS_REVIEW: 1, OUT_OF_SCOPE: 1});
    expect(nextManifestVersion({expected_manifest_version: 3})).toBe(4);
    expect(describeFailure('M03-STALE-CANDIDATE', 409).conflict).toBe(true);
    expect(describeFailure('M03-ELIGIBILITY-REVIEW-REQUIRED', 409)).toMatchObject({conflict: false});
  });
});
