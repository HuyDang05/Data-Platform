import {cleanup, fireEvent, render, screen, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession} from '../../../shared/api';
import {PoliciesPage} from './PoliciesPage';
import {sanitize, sectionsOf, timelinePosition} from './policiesModel';

const ACCESS = {
  source: {kind: 'FILE', file: 'access-policy.json', file_revision: 1, file_checksum: 'f', enforcement_point: 'L4-M08'},
  items: [{
    policy_id: 'thesis-org-knowledge-access', revision: 1, checksum: 'abc123abc123abc123', organization_id: 'thesis-org', effective_from: '2026-11-23T00:00:00Z', effective_until: '2027-12-31T00:00:00Z', active: true, source_kind: 'FILE',
    purposes: ['ANALYTICS', 'CUSTOMER_SUPPORT'], grants: {scopes: ['run-lineage:r1'], modes: ['STRUCTURED', 'LEXICAL'], classifications: ['PUBLIC'], historical_access: false},
    obligations: [{obligation_id: 'mask-email', kind: 'MASK', method_ref: 'full-mask-v1', required: true}], state: 'ACTIVE', enforcement_point: 'L4-M08',
  }],
  store_access: {store_purpose: null, role_mappings: {support_agent: {curated: ['a'], vector: ['b'], graph: [], pii: false}, data_steward: {curated: ['a'], vector: ['b'], graph: ['c'], pii: true}}},
  knowledge_principal: {organization_id: 'thesis-org', roles: []}, observed_at: '2026-11-24T10:00:00Z',
};
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(over: Record<string, () => Response> = {}, entry = '/governance/policies') {
  const calls: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input).split('?')[0] ?? '';
    calls.push(url);
    const table: Record<string, () => Response> = {
      '/governance/access-policies': () => json(ACCESS),
      '/layer2/normalization/policies': () => json({items: [{policy_id: 'norm-record-v3', kind: 'RECORD', state: 'ACTIVE', version: 3, checksum: 'c3'}, {policy_id: 'norm-text-v3', kind: 'TEXT', state: 'DRAFT', version: 3, checksum: 'c4'}]}),
      '/layer2/normalization/assignments': () => json({items: [{workflow_policy: 'thesis-m01-m08-v1', input_kind: 'NOSQL_RECORD', normalization: 'norm-record-v3'}]}),
      '/layer2/semantic-enrichment/summary': () => json({artifacts: 1, policy: {object_id: 'm06-policy-thesis', version: 2, checksum: 'm6sum', topics: ['đổi trả', 'bảo hành'], api_key: 'LEAK'}}),
      '/layer2/chunking-embedding/readiness': () => json({policy: null, items: []}),
      '/layer2/quality-review/readiness': () => json({code: 'L2-M08-NOT-CONFIGURED'}, 503),
      ...over,
    };
    const key = Object.keys(table).sort((a, b) => b.length - a.length).find(path => url.endsWith(path));
    return key ? table[key]!() : json({code: 'NOT_MOCKED'}, 404);
  }));
  const router = createMemoryRouter([{path: '/governance/policies', element: <PoliciesPage />}], {initialEntries: [entry]});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
  return calls;
}

beforeEach(() => { localStorage.clear(); resetSession(); sessionStorage.clear(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('Policy Center', () => {
  it('shows the access policy structure, JSON and enforcement points', async () => {
    renderPage();
    expect(await screen.findByRole('heading', {name: 'thesis-org-knowledge-access'})).toBeInTheDocument();
    expect(screen.getByText('revision 1')).toBeInTheDocument();
    expect(screen.getByText('mask-email')).toBeInTheDocument();
    expect(screen.getByText('support_agent')).toBeInTheDocument();
    expect(screen.getByText('CUSTOMER_SUPPORT')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', {name: 'JSON'}));
    expect(screen.getByText(/"policy_id": "thesis-org-knowledge-access"/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: /Sao chép JSON/}));
    expect(await screen.findByText('Đã sao chép JSON')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', {name: 'Nơi thực thi'}));
    expect(screen.getByText('Governed Knowledge Access')).toBeInTheDocument();
    expect(screen.getByText(/không tự thực thi/)).toBeInTheDocument();
  });

  it('loads a Layer 2 policy group lazily and sanitizes credential keys', async () => {
    const calls = renderPage();
    await screen.findByRole('heading', {name: 'thesis-org-knowledge-access'});
    expect(calls.some(url => url.endsWith('/semantic-enrichment/summary'))).toBe(false);
    fireEvent.click(screen.getByRole('button', {name: /M04 · Chuẩn hóa/}));
    expect(await screen.findByRole('heading', {name: 'norm-record-v3'})).toBeInTheDocument();
    expect(screen.getByText('thesis-m01-m08-v1')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: /M06 · Ngữ nghĩa/}));
    expect(await screen.findByRole('heading', {name: 'M06 · Ngữ nghĩa'})).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', {name: 'JSON'}));
    expect(screen.getByText(/m06-policy-thesis/)).toBeInTheDocument();
    expect(screen.queryByText(/LEAK/)).toBeNull();
  });

  it('explains unconfigured, unpinned and out-of-scope groups', async () => {
    renderPage();
    await screen.findByRole('heading', {name: 'thesis-org-knowledge-access'});
    fireEvent.click(screen.getByRole('button', {name: /M08 · Quality bundle/}));
    expect(await screen.findByText('Nguồn policy chưa bật', {}, {timeout: 15000})).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: /M07 · Chunking/}));
    expect(await screen.findByText('Chưa có policy để hiển thị')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: /Retention/}));
    expect(await screen.findByText('Retention / legal hold nằm ngoài phạm vi khóa luận')).toBeInTheDocument();
    expect(within(screen.getByRole('navigation', {name: 'Danh mục policy'})).getByText('NGOÀI PHẠM VI')).toBeInTheDocument();
  });

  it('opens a group from ?policy= (old /pipeline/normalization link)', async () => {
    renderPage({}, '/governance/policies?policy=m04');
    expect(await screen.findByRole('heading', {name: 'norm-record-v3'})).toBeInTheDocument();
  });

  it('shows the forbidden state for the access policy', async () => {
    renderPage({'/governance/access-policies': () => json({code: 'MANAGEMENT_FORBIDDEN'}, 403)});
    expect(await screen.findByText('Bạn không có quyền xem policy này')).toBeInTheDocument();
  });
});

describe('policy model', () => {
  it('turns documents into sections, strips secrets and places today on the timeline', () => {
    const sections = sectionsOf('policy', {id: 'x', enabled: true, topics: ['a', 'b'], rules: [{name: 'r1', ok: true}], nested: {deep: {deeper: {k: 1}}}});
    expect(sections.map(section => section.kind)).toEqual(['kv', 'chips', 'table', 'kv']);
    expect(JSON.stringify(sanitize({a: 1, api_key: 'x', n: [{password: 'p', b: 2}]}))).toBe('{"a":1,"n":[{"b":2}]}');
    expect(timelinePosition('2026-01-01', '2026-01-11', Date.parse('2026-01-06'))).toBeCloseTo(0.5);
    expect(timelinePosition('bad', 'bad', 0)).toBe(0);
  });
});
