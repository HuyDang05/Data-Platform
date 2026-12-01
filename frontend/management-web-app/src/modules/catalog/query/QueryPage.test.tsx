import {cleanup, fireEvent, render, screen, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession} from '../../../shared/api';
import {QueryPage} from './QueryPage';
import {buildRequest, EMPTY_FORM, errorDef, locatorText, mergePages, pinsFor, responseSchema, validateForm} from './query.model';

const CAPS = {
  runtime_enabled: true,
  snapshot: {observed_at: '2026-11-24T10:32:05Z', capabilities: {CURATED: {state: 'AVAILABLE', maturity: 'ACCEPTED'}, VECTOR: {state: 'AVAILABLE', maturity: 'ACCEPTED'}, GRAPH: {state: 'UNAVAILABLE', maturity: 'BLOCKED'}}},
  principal: {principal_id: 'operator', organization_id: 'thesis-org', roles: ['support_agent']},
};
const POLICY = {
  source: {kind: 'FILE', file: 'p.json', file_revision: 1, file_checksum: 'x', enforcement_point: 'L4'}, store_access: {store_purpose: null, role_mappings: {}}, knowledge_principal: {organization_id: 'thesis-org', roles: []}, observed_at: '2026-11-24T10:00:00Z',
  items: [{policy_id: 'thesis-org-knowledge-access', revision: 1, checksum: 'c', organization_id: 'thesis-org', effective_from: 'a', effective_until: 'b', active: true, source_kind: 'FILE', purposes: ['CUSTOMER_SUPPORT', 'ANALYTICS'], grants: {scopes: [], modes: [], classifications: [], historical_access: false}, obligations: [], state: 'ACTIVE', enforcement_point: 'L4'}],
};
const CATALOG = {
  items: [{scope_key: 'run-lineage:r1', root_run_id: 'r1', source_id: 's', source_display_name: 'Google Drive', versions: [], head: null, current: null, layer3_head: {status: 'CURRENT', manifest_id: 'm-1234567890abcdef', manifest_version: 2, manifest_checksum: 'e2a56f08c9d14b73aaaa', receipt_id: 'r'}}],
  totals: {scopes: 1, current_manifests: 1, manifest_versions: 1, entries: 0, omissions: 0}, layer3: 'CONNECTED',
};
const RESPONSE = {
  status: 'PARTIAL', request_id: 'req-1', correlation_id: 'cor-1',
  policy_decision: {decision_id: 'dec-1', policy_id: 'thesis-org-knowledge-access', policy_version: '3', policy_checksum: 'abc123abc123'},
  snapshot_bindings: [{scope_key: 'run-lineage:r1', manifest_id: 'm-1234567890abcdef', manifest_version: 2, manifest_checksum: 'ck', receipt_id: 'rcpt-1'}],
  results: [
    {result_id: 'res-1', result_type: 'FACT', scope_key: 'run-lineage:r1', payload: {subject_id: 'rec-0123456789abcdef', predicate: '/full_name', statement: '/full_name = Lan Vũ', value: {kind: 'TEXT', value: 'Lan Vũ'}, claim_kind: 'STRUCTURED_FIELD', wording_strength: 'FACTUAL', lineage_completeness: 'MISSING', gap_codes: ['LINEAGE_REQUIRED']}, evidence_ids: ['E1'], citation_ids: ['C1']},
    {result_id: 'res-2', result_type: 'FACT', scope_key: 'run-lineage:r1', payload: {subject_id: 'rec-0123456789abcdef', predicate: '/phone', statement: '***', value: {kind: 'PHONE', value: '***3399'}, claim_kind: 'STRUCTURED_FIELD', wording_strength: 'FACTUAL', lineage_completeness: 'MISSING', gap_codes: ['LINEAGE_REQUIRED']}, evidence_ids: ['E1'], citation_ids: []},
    {result_id: 'res-3', result_type: 'FACT', scope_key: 'run-lineage:r1', payload: {subject_id: 'ent_d95ceaaa', predicate: 'customer.order_count', statement: 'customer.order_count = 2', value: 2, claim_kind: 'ACCEPTED_FACT', wording_strength: 'FACTUAL', lineage_completeness: 'PARTIAL', gap_codes: ['LINEAGE_PARTIAL']}, evidence_ids: ['E1'], citation_ids: []},
    {result_id: 'res-4', result_type: 'CHUNK', scope_key: 'run-lineage:r1', payload: {chunk_id: 'ch-1', statement: 'Khách hàng đề nghị đổi trả đơn DH-20271.', document_type: 'BIEN_BAN_DOI_TRA', claim_kind: 'DOCUMENT_STATEMENT', lineage_completeness: 'COMPLETE'}, evidence_ids: ['E3'], citation_ids: []},
  ],
  evidence: [{evidence_id: 'E1', kind: 'CURATED', artifact_id: 'art-1', artifact_version: 1, artifact_checksum: 'sum1'}, {evidence_id: 'E3', kind: 'VECTOR', artifact_id: 'art-3', artifact_version: 1, artifact_checksum: 'sum3'}],
  citations: [{citation_id: 'C1', evidence_id: 'E1', locator_type: 'RECORD', locator: {record_id: 'qh_commerce.support_tickets#TK-3115'}}],
  masked_fields: ['/results/1/payload/statement', '/results/1/payload/value'], warnings: ['L4_M07_LINEAGE_INCOMPLETE'], next_cursor: 'cur_8f2a1234567890',
};
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(over: Record<string, (init?: RequestInit) => Response> = {}, entry = '/catalog/query') {
  const calls: {url: string; body: Record<string, unknown>}[] = [];
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input).split('?')[0] ?? '';
    if (init?.method === 'POST' && url.endsWith('/knowledge/query')) calls.push({url, body: JSON.parse(String(init.body))});
    const table: Record<string, (init?: RequestInit) => Response> = {
      '/knowledge/capabilities': () => json(CAPS), '/governance/access-policies': () => json(POLICY), '/catalog/manifests': () => json(CATALOG), '/knowledge/query': () => json(RESPONSE), ...over,
    };
    const key = Object.keys(table).sort((a, b) => b.length - a.length).find(path => url.endsWith(path));
    return key ? table[key]!(init) : json({code: 'NOT_MOCKED'}, 404);
  }));
  const router = createMemoryRouter([{path: '/catalog/query', element: <QueryPage />}, {path: '*', element: <p>khác</p>}], {initialEntries: [entry]});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
  return calls;
}
async function fillAndRun() {
  fireEvent.change(await screen.findByLabelText('Purpose'), {target: {value: 'CUSTOMER_SUPPORT'}});
  fireEvent.change(screen.getByLabelText('Question'), {target: {value: 'đổi trả đơn'}});
  fireEvent.click(await screen.findByRole('button', {name: /run-lineage:r1/}));
  fireEvent.click(screen.getByRole('button', {name: /Run query/}));
}

beforeEach(() => { localStorage.clear(); resetSession(); sessionStorage.clear(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('[TC-UI-001][FR-15] Knowledge query page', () => {
  it('shows capabilities, validates the form, then renders the governed response with tabs', async () => {
    const calls = renderPage();
    const caps = await screen.findByRole('list', {name: 'Query capabilities'});
    expect(within(caps).getByText('Profile lookup')).toBeInTheDocument();
    expect(within(caps).getByText('Unavailable')).toBeInTheDocument();
    fireEvent.click(await screen.findByRole('button', {name: /Run query/}));
    expect(await screen.findByText('Select a purpose before running the query.')).toBeInTheDocument();
    await fillAndRun();
    expect(await screen.findByTitle('status: PARTIAL')).toHaveTextContent('Partially answered');
    expect(screen.getByText('L4_M07_LINEAGE_INCOMPLETE')).toBeInTheDocument();
    expect(screen.getByText(/do not trace back fully/)).toBeInTheDocument();
    expect(screen.getByText('Personal data masked in 1 result')).toBeInTheDocument();
    expect(screen.getByText('1/4 traced to origin')).toBeInTheDocument();
    // AUTO over records: an entity dossier, not a list of rows.
    const dossier = screen.getByRole('region', {name: /profile Lan Vũ/});
    expect(within(dossier).getByRole('heading', {name: 'Lan Vũ'})).toBeInTheDocument();
    expect(within(dossier).getByText('***3399')).toBeInTheDocument();
    expect(within(dossier).getByText('masked')).toBeInTheDocument();
    expect(within(screen.getByRole('list', {name: 'Key metrics'})).getByText('Order count')).toBeInTheDocument();
    const body = calls[0]!.body;
    expect(body).toMatchObject({organization_id: 'thesis-org', purpose: 'CUSTOMER_SUPPORT', query_mode: 'AUTO', text_query: 'đổi trả đơn', scope_keys: ['run-lineage:r1'], snapshot_selector: {mode: 'CURRENT'}, top_k: 5, page_size: 20});
    expect(typeof body.request_id).toBe('string'); expect(typeof body.deadline).toBe('string');
    // "#n" opens the audit panel on that raw result.
    expect(screen.queryByRole('tab', {name: /Evidence/})).toBeNull();
    fireEvent.click(within(dossier).getAllByRole('button', {name: '#1'})[0]!);
    expect(await screen.findByRole('tab', {name: /Raw results/})).toHaveAttribute('aria-selected', 'true');
    fireEvent.click(screen.getByRole('button', {name: 'Technical details for result #1'}));
    expect(screen.getByText('No lineage chain')).toBeInTheDocument();
    fireEvent.click(screen.getAllByRole('button', {name: 'E1'})[0]!);
    expect(screen.getByRole('tab', {name: /Evidence/})).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByText('art-1')).toBeInTheDocument();
    expect(screen.getByText('Curated record')).toBeInTheDocument();
    fireEvent.click(screen.getAllByRole('button', {name: '#3'})[0]!);
    expect(screen.getByRole('tab', {name: /Raw results/})).toHaveAttribute('aria-selected', 'true');
    fireEvent.click(screen.getByRole('tab', {name: /Citations/}));
    expect(screen.getByText('qh_commerce.support_tickets#TK-3115')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', {name: /Raw JSON/}));
    expect(screen.getByText(/"policy_decision"/)).toBeInTheDocument();
  });

  it('shows document passages with their source file and opens a mentioned customer', async () => {
    const documents = {
      ...RESPONSE, status: 'ANSWERED', masked_fields: [], warnings: [], next_cursor: null, citations: [],
      results: [{result_id: 'ch-1', result_type: 'CHUNK', scope_key: 'run-lineage:r1', payload: {
        chunk_id: 'ch-1', document_id: 'doc-1', document_type: 'CASE_NOTE', statement: 'Hồ sơ QH-TKT-2026-000065 của khách QH-CUST-000065 về hoàn tiền đơn hàng.',
        ranking: {fused_rank: 1, fused_score: 0.03, lexical_rank: 2, lexical_score: 11.8, dense_rank: 3, dense_score: 0.63}, lineage_completeness: 'PARTIAL', gap_codes: ['SOURCE_PAGE_LOCATOR_UNAVAILABLE'],
      }, evidence_ids: ['E3'], citation_ids: []}],
    };
    const trace = {status: 'OK', completeness: 'COMPLETE', anchor_id: 'l2-artifact:art-3@1', direction: 'DOWNSTREAM', missing_links: [], next_cursor: null, truncated_node_ids: [], budget: {hops: 2, calls: 1, max_calls: 4, max_nodes: 20, exhausted: false},
      nodes: [
        {public_id: 'l2-artifact:art-3@1', kind: 'ARTIFACT', version: 1, checksum: null, state: 'VERIFIED', safe_metadata: {producer_module: 'L2-M07'}, catalogued: true},
        {public_id: 'm08-manifest:m@2', kind: 'MANIFEST', version: 2, checksum: null, state: 'VERIFIED', safe_metadata: {lifecycle: 'PUBLISHED', completeness: 'PARTIAL'}, catalogued: true},
        {public_id: 'source:asset-9', kind: 'SOURCE_REFERENCE', version: 1, checksum: null, state: 'VERIFIED', safe_metadata: {provider: 'google-drive-metadata', source_asset_id: 'asset-9'}, catalogued: true},
      ],
      edges: [{edge_id: 'e1', kind: 'GOVERNED_BY_MANIFEST', from_id: 'a', to_id: 'm', checksum: 'c', state: 'VERIFIED', required: true}, {edge_id: 'e2', kind: 'SOURCED_FROM', from_id: 'a', to_id: 's', checksum: 'c', state: 'VERIFIED', required: true}],
    };
    const asset = {identity: 'gdrive://my-drive/f1', kind: 'FILE', technical_metadata: {name: 'QH-DOC-0117_case_refund.pdf', mime_type: 'application/pdf', size: 33783}};
    const calls = renderPage({'/knowledge/query': () => json(documents), '/layer3/lineage': () => json(trace), '/assets/asset-9': () => json(asset)});
    fireEvent.change(await screen.findByLabelText('Purpose'), {target: {value: 'CUSTOMER_SUPPORT'}});
    fireEvent.click(screen.getByRole('radio', {name: 'Hybrid'}));
    fireEvent.change(screen.getByLabelText('Question'), {target: {value: 'hoàn tiền'}});
    fireEvent.click(await screen.findByRole('button', {name: /run-lineage:r1/}));
    fireEvent.click(screen.getByRole('button', {name: /Run query/}));
    expect(await screen.findByText('Hybrid search')).toBeInTheDocument();
    expect(screen.getByText(/1 chunk in 1 document best matching “hoàn tiền”/)).toBeInTheDocument();
    expect(await screen.findByRole('article', {name: 'QH-DOC-0117_case_refund.pdf'})).toBeInTheDocument();
    expect(screen.getByText('Case note')).toBeInTheDocument();
    expect(screen.getByText('Fused rank')).toBeInTheDocument();
    expect(screen.getAllByText('hoàn').some(node => node.tagName === 'MARK')).toBe(true);
    fireEvent.click(screen.getByRole('button', {name: /Open customer profile QH-CUST-000065/}));
    await vi.waitFor(() => expect(calls).toHaveLength(2));
    expect(calls[1]!.body).toMatchObject({query_mode: 'STRUCTURED', structured_query: {kind: 'CUSTOMER', identifier: 'QH-CUST-000065'}, purpose: 'CUSTOMER_SUPPORT', scope_keys: ['run-lineage:r1']});
  });

  it('explains an empty answer and offers the document search', async () => {
    const calls = renderPage({'/knowledge/query': () => json({...RESPONSE, status: 'NO_MATCH', results: [], evidence: [], citations: [], masked_fields: [], warnings: ['L4_IDENTITY_NOT_FOUND'], next_cursor: null})});
    fireEvent.change(await screen.findByLabelText('Purpose'), {target: {value: 'CUSTOMER_SUPPORT'}});
    fireEvent.click(screen.getByRole('radio', {name: 'Profile'}));
    fireEvent.change(screen.getByLabelText('Key'), {target: {value: 'QH-ORD-2026-000046'}});
    fireEvent.click(await screen.findByRole('button', {name: /run-lineage:r1/}));
    fireEvent.click(screen.getByRole('button', {name: /Run query/}));
    expect(await screen.findByText('Nothing found for “CUSTOMER · QH-ORD-2026-000046”')).toBeInTheDocument();
    expect(screen.getByText(/No object with this key exists/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: /Search “QH-ORD-2026-000046” in documents/}));
    await vi.waitFor(() => expect(calls).toHaveLength(2));
    expect(calls[1]!.body).toMatchObject({query_mode: 'HYBRID', text_query: 'QH-ORD-2026-000046'});
  });

  it('pages with next_cursor and keeps the history', async () => {
    const calls = renderPage();
    await fillAndRun();
    await screen.findByTitle(/^status:/);
    fireEvent.click(screen.getByRole('button', {name: 'Next page'}));
    await vi.waitFor(() => expect(calls).toHaveLength(2));
    expect(calls[1]!.body.cursor).toBe('cur_8f2a1234567890');
    const history = screen.getByRole('region', {name: 'Recent queries'});
    expect(within(history).getByText('đổi trả đơn')).toBeInTheDocument();
    cleanup();
    renderPage();
    expect(within(await screen.findByRole('region', {name: 'Recent queries'})).getByText('đổi trả đơn')).toBeInTheDocument();
  });

  it('builds a STRUCTURED request with PINNED snapshot from the Layer 3 head', async () => {
    const calls = renderPage({}, '/catalog/query?scope=run-lineage%3Ar1');
    fireEvent.change(await screen.findByLabelText('Purpose'), {target: {value: 'ANALYTICS'}});
    fireEvent.click(screen.getByRole('radio', {name: 'Profile'}));
    fireEvent.change(screen.getByLabelText('Key'), {target: {value: 'QH-CUST-003399'}});
    fireEvent.click(screen.getByRole('radio', {name: 'PINNED'}));
    expect(await screen.findByText(/v2 · e2a56f08c9d1/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: /Add/}));
    fireEvent.change(screen.getByLabelText('field'), {target: {value: 'status'}});
    fireEvent.change(screen.getByLabelText('operator'), {target: {value: 'IN'}});
    fireEvent.change(screen.getByLabelText('value'), {target: {value: 'OPEN, CLOSED'}});
    fireEvent.click(screen.getByRole('button', {name: /Run query/}));
    await screen.findByTitle(/^status:/);
    expect(calls[0]!.body).toMatchObject({
      query_mode: 'STRUCTURED', structured_query: {kind: 'CUSTOMER', identifier: 'QH-CUST-003399'}, filters: [{field: 'status', operator: 'IN', value: ['OPEN', 'CLOSED']}],
      snapshot_selector: {mode: 'PINNED', pins: [{scope_key: 'run-lineage:r1', manifest_id: 'm-1234567890abcdef', manifest_version: 2, manifest_checksum: 'e2a56f08c9d14b73aaaa'}]},
    });
    expect(calls[0]!.body.text_query).toBeUndefined();
  });

  it('never leaves the previous answer under a new failure', async () => {
    let fail = false;
    renderPage({'/knowledge/query': () => (fail ? json({code: 'L4_DEADLINE_EXCEEDED', message: 'x', correlation_id: 'corr-1234567890abcdef'}, 504) : json(RESPONSE))});
    await fillAndRun();
    expect(await screen.findByRole('region', {name: /profile Lan Vũ/})).toBeInTheDocument();
    fail = true;
    fireEvent.click(screen.getByRole('button', {name: /Run query/}));
    expect(await screen.findByRole('alert')).toHaveTextContent('Timed out after 30 seconds');
    expect(screen.queryByRole('region', {name: /profile Lan Vũ/})).toBeNull();
  });

  it('explains L4 errors with their code and correlation id', async () => {
    renderPage({'/knowledge/query': () => json({code: 'L4_ACCESS_DENIED', message: 'denied', correlation_id: 'corr-xyz-1234567890'}, 403)});
    await fillAndRun();
    const alert = await screen.findByRole('alert');
    expect(within(alert).getByText('Access denied by policy')).toBeInTheDocument();
    expect(within(alert).getByText('L4_ACCESS_DENIED')).toBeInTheDocument();
    expect(within(alert).getByText(/Purpose: Customer support/)).toBeInTheDocument();
  });

  it('shows the not-configured state when Layer 4 is off', async () => {
    renderPage({'/knowledge/capabilities': () => json({code: 'L4_RUNTIME_DISABLED'}, 503)});
    expect(await screen.findByText('Knowledge query runtime is disabled', {}, {timeout: 15000})).toBeInTheDocument();
  });
});

describe('query model', () => {
  it('validates, builds requests, merges pages and formats locators', () => {
    expect(validateForm(EMPTY_FORM, [])).toMatch(/purpose/);
    expect(validateForm({...EMPTY_FORM, purpose: 'A', scopes: ['s'], text: 'x', pinned: true}, ['s'])).toMatch(/No knowledge store manifest/);
    expect(validateForm({...EMPTY_FORM, purpose: 'A', scopes: ['s'], mode: 'STRUCTURED'}, [])).toMatch(/identifier/);
    const {pins, missing} = pinsFor(CATALOG as never, ['run-lineage:r1', 'x']);
    expect(pins).toHaveLength(1); expect(missing).toEqual(['x']);
    const request = buildRequest({...EMPTY_FORM, purpose: 'A', scopes: ['s'], text: ' hi '}, 'org', [], 'id', 'now', 'cur');
    expect(request).toMatchObject({text_query: 'hi', cursor: 'cur', snapshot_selector: {mode: 'CURRENT'}});
    const first = responseSchema.parse(RESPONSE), next = responseSchema.parse({...RESPONSE, results: [{...RESPONSE.results[0], result_id: 'res-9'}], next_cursor: null});
    const merged = mergePages(first, next);
    expect(merged.results.map(item => item.result_id)).toEqual(['res-1', 'res-2', 'res-3', 'res-4', 'res-9']);
    expect(merged.evidence).toHaveLength(2); expect(merged.next_cursor).toBeNull();
    expect(locatorText('LINE', {document_id: 'd.pdf', line_start: 15, line_end: 19})).toBe('d.pdf:15–19');
  });
});

describe('L4 error states', () => {
  it.each([
    ['L4_AUTH_REQUIRED', 401, 'Authentication required'], ['L4_ACCESS_DENIED', 403, 'Access denied by policy'], ['L4_INVALID_REQUEST', 400, 'Invalid request'], ['L4_BUDGET_EXCEEDED', 422, 'Query budget exceeded'],
    ['L4_RATE_LIMITED', 429, 'Too many requests'], ['L4_SNAPSHOT_UNAVAILABLE', 503, 'Snapshot not ready'], ['L4_STORE_UNAVAILABLE', 503, 'Store temporarily unavailable'], ['L4_DEADLINE_EXCEEDED', 504, 'Timed out after 30 seconds'],
  ])('renders %s with its title and action', async (code, status, title) => {
    expect(errorDef(code).title).toBe(title);
    renderPage({'/knowledge/query': () => json({code, message: 'x', correlation_id: 'corr-1234567890abcdef'}, status)});
    await fillAndRun();
    const alert = await screen.findByRole('alert');
    expect(within(alert).getByText(title)).toBeInTheDocument();
    expect(within(alert).getByText(code)).toBeInTheDocument();
    expect(within(alert).getByRole('button', {name: errorDef(code).action})).toBeInTheDocument();
  });
});
