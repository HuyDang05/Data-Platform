import {cleanup, fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession} from '../../../shared/api';
import {ProfilePage} from './ProfilePage';
import {artifactText, egoNodes, groupHits, hitPath, provenanceOf, type EntityDetail} from './profile.model';

const card = (id: string, title: string, type = 'ORDER', over: object = {}) => ({entity_id: id, entity_type: type, title, subtitle: null, member_count: 1, sources: ['Mongo-Commerce'], assets: ['orders'], in_review: false, version: 1, ...over});
const ENTITY = {
  ...card('c1', 'Nguyễn Văn A', 'CUSTOMER', {subtitle: 'KH-004812', member_count: 2, sources: ['Mongo-Commerce', 'Drive-CSKH'], in_review: true, version: 3}),
  golden: [{role: 'EMAIL', canonical_path: 'customer.email', value: 'a@x.vn', selected_member: 'm1', contributors: 2, distinct_values: 2, rule: 'MOST_TRUSTED'}, {role: 'NAME', canonical_path: 'customer.name', value: 'Nguyễn Văn A', selected_member: 'm1', contributors: 2, distinct_values: 1, rule: 'MOST_TRUSTED'}],
  members: [{member_id: 'm1', entity_type: 'CUSTOMER', source_display_name: 'Mongo-Commerce', asset_display_name: 'customers', values: {EMAIL: 'a@x.vn'}, states: {EMAIL: 'VALID'}, references: {}}, {member_id: 'm2', entity_type: 'DOCUMENT_MENTION', source_display_name: 'Drive-CSKH', asset_display_name: 'CS-0412.pdf', values: {NAME: 'Nguyễn Văn A'}, states: {}, references: {}, mention: {document_name: 'CS-0412.pdf', reading_order: 3, text: 'Khách Nguyễn Văn A yêu cầu hoàn tiền', value: 'Nguyễn Văn A'}}],
  linking: [{zone: 'AUTO_LINK', reason_codes: ['TRUSTED_ID_MATCH'], score_bp: 9800, conflicts: [{code: 'PHONE_MISMATCH', severity: 'WARN'}], matched: [{left_role: 'CUSTOMER_REFERENCE', right_role: 'CUSTOMER_REFERENCE', value: 'KH-004812'}], blocks: ['TRUSTED_IDENTIFIER'], members: ['m1', 'm2']}],
  near_misses: [{zone: 'NO_LINK', reason_codes: [], score_bp: 4000, conflicts: [], matched: [], blocks: [], other_card: card('c9', 'Nguyễn Văn An', 'CUSTOMER')}], near_miss_total: 5,
  relations: [{type: 'PLACED', direction: 'OUT', total: 12, items: [card('o1', 'ORD-1001'), card('o2', 'ORD-1002')]}, {type: 'RAISED_BY', direction: 'IN', total: 1, items: [card('t1', 'TCK-77', 'TICKET_COMPLAINT')]}],
  reviews: [],
};
const FACT = {artifact_id: 'f1', kind: 'ENTITY_ENRICHMENT', semantic_key: 'customer.segment', disposition: 'ACCEPTED', value: {value: 'VIP'}, details: {}, evidence_count: 4, processors: ['RULE']};
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderAt(path: string, over: Record<string, () => Response> = {}) {
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input).split('?')[0] ?? '';
    const table: Record<string, () => Response> = {
      '/explorer/entities/c1': () => json(ENTITY),
      '/profiles/entities/c1': () => json({kind: 'ENTITY', entity: card('c1', 'Nguyễn Văn A', 'CUSTOMER'), facts: [FACT], documents: [{asset_id: 'd1', document_name: 'CS-0412.pdf', topics: [], claims: []}], related: []}),
      '/profiles/documents/d1': () => json({kind: 'DOCUMENT', document: {asset_id: 'd1', document_name: 'CS-0412.pdf', document_type: {artifact_id: 'a1', disposition: 'ACCEPTED', value: {value: 'COMPLAINT'}, details: {}, evidence_count: 1}, summary: {artifact_id: 'a2', disposition: 'REVIEW_REQUIRED', value: {value: 'Khách đòi hoàn tiền đơn ORD-1001'}, details: {}, evidence_count: 2}, topics: [{artifact_id: 'a3', disposition: 'ACCEPTED', value: {value: 'REFUND'}, details: {}, evidence_count: 1}], claims: [{artifact_id: 'a4', disposition: 'ACCEPTED', semantic_key: 'claim', value: null, details: {predicate: 'CASE_CLOSABLE', polarity: 'NEGATIVE'}, evidence_count: 1, processors: ['RULE', 'MODEL']}], artifacts: 4, accepted: 3, review_required: 1}, mentions: [{asset_id: 'd1', identifier: 'KH-004812', line: 3, text: 'x', linked: [card('c1', 'Nguyễn Văn A', 'CUSTOMER')]}, {asset_id: 'd1', identifier: 'ORD-9', line: 5, text: null}]}),
      '/profiles/search': () => json({explorer_ready: true, items: [{kind: 'ENTITY', id: 'c1', title: 'Nguyễn Văn A', subtitle: 'KH-004812', entity_type: 'CUSTOMER'}, {kind: 'DOCUMENT', id: 'd1', title: 'CS-0412.pdf', subtitle: 'Document'}]}),
      ...over,
    };
    const key = Object.keys(table).sort((a, b) => b.length - a.length).find(entry => url.endsWith(entry));
    return key ? table[key]!() : json({code: 'NOT_MOCKED'}, 404);
  }));
  const router = createMemoryRouter([{path: '/outputs/entities/:entityId', element: <ProfilePage />}, {path: '/outputs/documents/:assetId', element: <ProfilePage />}, {path: '*', element: <p>khác</p>}], {initialEntries: [path]});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
  return router;
}

beforeEach(() => { localStorage.clear(); resetSession(); sessionStorage.clear(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('[TC-UI-001][FR-15] Profile 360 — entity', () => {
  it('shows the header, golden record with a conflict warning, ego network and M06 enrichment', async () => {
    renderAt('/outputs/entities/c1');
    expect(await screen.findByRole('heading', {name: 'Nguyễn Văn A'})).toBeInTheDocument();
    expect(screen.getByText('Has pairs pending review')).toBeInTheDocument();
    const golden = screen.getByRole('region', {name: 'Golden record'});
    expect(within(golden).getByText('a@x.vn')).toBeInTheDocument();
    expect(within(golden).getAllByLabelText('Values differ across sources')).toHaveLength(1);
    expect(screen.getByRole('button', {name: /ORD-1001/})).toBeInTheDocument();
    expect(screen.getByRole('button', {name: /TCK-77/})).toBeInTheDocument();
    const enrich = await screen.findByRole('region', {name: 'Semantic enrichment'});
    expect(await within(enrich).findByText('VIP')).toBeInTheDocument();
    expect(within(enrich).getByText('4 evidence')).toBeInTheDocument();
    const mentions = screen.getByRole('region', {name: 'Document mentions'});
    expect(within(mentions).getByRole('link', {name: /CS-0412.pdf/})).toHaveAttribute('href', '/outputs/documents/d1');
  });

  it('lists members with the document excerpt, linking reasons with conflicts and near misses', async () => {
    renderAt('/outputs/entities/c1');
    await screen.findByRole('heading', {name: 'Nguyễn Văn A'});
    fireEvent.click(screen.getByRole('tab', {name: /Members/}));
    expect(screen.getByText(/Khách Nguyễn Văn A yêu cầu hoàn tiền/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', {name: /Why linked/}));
    expect(screen.getByText('score_bp')).toBeInTheDocument();
    expect(screen.getByText('9800')).toBeInTheDocument();
    expect(screen.getByText(/near_miss_total 5/)).toBeInTheDocument();
    expect(screen.getByRole('link', {name: 'Nguyễn Văn An'})).toHaveAttribute('href', '/outputs/entities/c9');
    fireEvent.click(screen.getByRole('tab', {name: /^Review/}));
    expect(screen.getByText('No pairs pending review')).toBeInTheDocument();
  });

  it('shows the not-found / off state of the explorer and M06 independently', async () => {
    renderAt('/outputs/entities/c1', {'/profiles/entities/c1': () => json({code: 'L2-M06-NOT-CONFIGURED'}, 503)});
    expect(await screen.findByRole('heading', {name: 'Nguyễn Văn A'})).toBeInTheDocument();
    expect(await screen.findByText('Semantic enrichment is not enabled', {}, {timeout: 15000})).toBeInTheDocument();
  });

  it('searches profiles and jumps to a document profile', async () => {
    const router = renderAt('/outputs/entities/c1');
    await screen.findByRole('heading', {name: 'Nguyễn Văn A'});
    fireEvent.change(screen.getByRole('combobox', {name: 'Search profiles'}), {target: {value: 'CS'}});
    const option = await screen.findByRole('option', {name: /CS-0412.pdf/}, {timeout: 5000});
    fireEvent.mouseDown(option);
    await waitFor(() => expect(router.state.location.pathname).toBe('/outputs/documents/d1'));
  });
});

describe('Profile 360 — document', () => {
  it('marks what a person accepted apart from what the machine accepted', async () => {
    const reviewed = {artifact_id: 'a9', disposition: 'ACCEPTED', reason_codes: ['MODEL_FINDING', 'HUMAN_REVIEW_ACCEPTED'], value: {value: 'STOCK_DISCREPANCY'}, details: {}, evidence_count: 1};
    renderAt('/outputs/documents/d1', {'/profiles/documents/d1': () => json({kind: 'DOCUMENT', mentions: [], document: {asset_id: 'd1', document_name: 'CS-9.pdf', topics: [reviewed], claims: [], artifacts: 2, accepted: 1, review_required: 0}})});
    expect(await screen.findByText('Accepted by reviewer')).toBeInTheDocument();
    expect(screen.getByText('2 results · 1 accepted (1 by a reviewer) · 0 pending · 1 rejected')).toBeInTheDocument();
  });

  it('shows summary, topics, claims and mentions linked to entities', async () => {
    renderAt('/outputs/documents/d1');
    expect(await screen.findByRole('heading', {name: 'CS-0412.pdf'})).toBeInTheDocument();
    expect(screen.getByText('COMPLAINT')).toBeInTheDocument();
    expect(screen.getByText('Khách đòi hoàn tiền đơn ORD-1001')).toBeInTheDocument();
    expect(screen.getByText(/not yet reviewed/)).toBeInTheDocument();
    expect(screen.getByText('REFUND')).toBeInTheDocument();
    expect(screen.getByText(/CASE_CLOSABLE · NEGATIVE/)).toBeInTheDocument();
    expect(screen.getAllByText('Accepted by model')).toHaveLength(3); // type, topic, claim
    expect(screen.getByText('Pending review')).toBeInTheDocument(); // summary
    expect(screen.getByRole('link', {name: /Open Review/})).toHaveAttribute('href', '/quality/review');
    const mentions = screen.getByRole('region', {name: 'Document mentions'});
    expect(within(mentions).getByRole('link', {name: /Nguyễn Văn A/})).toHaveAttribute('href', '/outputs/entities/c1');
    expect(within(mentions).getByText('not linked')).toBeInTheDocument();
  });
});

describe('profile model', () => {
  it('lays out the ego network, reads artifact text and groups search hits', () => {
    const nodes = egoNodes(ENTITY as unknown as EntityDetail);
    expect(nodes.map(node => [node.id, node.direction])).toEqual([['t1', 'IN'], ['o1', 'OUT'], ['o2', 'OUT']]);
    expect(artifactText({...FACT, value: {value: 'VIP'}} as never)).toBe('VIP');
    expect(artifactText({...FACT, value: 'x'} as never)).toBe('x');
    expect(artifactText(null)).toBe('');
    expect(provenanceOf({...FACT, processors: undefined} as never)).toBe('RULE');
    const hits = [{kind: 'DOCUMENT', id: 'd', title: 'd'}, {kind: 'ENTITY', id: 'e', title: 'e'}] as never;
    expect(groupHits(hits).map(group => group.label)).toEqual(['Entities', 'Document']);
    expect(hitPath({kind: 'DOCUMENT', id: 'a b', title: ''} as never)).toBe('/outputs/documents/a%20b');
  });
});
