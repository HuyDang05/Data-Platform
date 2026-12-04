import {cleanup, fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession, type Catalog, type LineageTrace} from '../../../shared/api';
import {LineagePage} from './LineagePage';
import {adjacent, defaultAnchor, layout, linksOf, mergeTraces} from './lineage.model';

const node = (id: string, kind: string, over: object = {}) => ({public_id: id, kind, version: 2, checksum: 'a'.repeat(64), state: 'VERIFIED', safe_metadata: {}, catalogued: true, ...over});
const edge = (id: string, kind: string, from: string, to: string, over: object = {}) => ({edge_id: id, kind, from_id: from, to_id: to, checksum: 'b'.repeat(64), state: 'VERIFIED', required: true, missing_reason: null, ...over});
const MANIFEST = 'm08-manifest:mid1@2';
const TRACE = {
  status: 'OK', completeness: 'PARTIAL', anchor_id: MANIFEST, direction: 'BOTH',
  nodes: [node(MANIFEST, 'MANIFEST'), node('l2-artifact:art1@1', 'ARTIFACT', {safe_metadata: {semantic_key: 'document.topic'}}), node('source:5e8d1f40-aaaa-bbbb-cccc-111122223333', 'SOURCE_REFERENCE'), node('l3:L3-M01:SEMANTIC_ARTIFACTS:x', 'STORE_OBJECT', {catalogued: false, version: null, checksum: null, state: null, safe_metadata: {store_module: 'L3-M01'}})],
  edges: [edge('e1', 'GOVERNED_BY_MANIFEST', 'l2-artifact:art1@1', MANIFEST), edge('e2', 'SOURCED_FROM', 'l2-artifact:art1@1', 'source:5e8d1f40-aaaa-bbbb-cccc-111122223333', {state: 'BROKEN', missing_reason: 'SOURCE_GONE'}), edge('e3', 'MATERIALIZED_FROM', 'l3:L3-M01:SEMANTIC_ARTIFACTS:x', 'l2-artifact:art1@1', {required: false})],
  missing_links: ['SOURCE_GONE'], next_cursor: 'cur1', truncated_node_ids: [MANIFEST], budget: {hops: 2, calls: 3, max_calls: 24, max_nodes: 300, exhausted: false},
};
const CATALOG = {items: [{scope_key: 'run-lineage:r1', root_run_id: 'r1', source_id: 's', source_display_name: 'Drive', versions: [], head: null, current: {manifest_id: 'mid1', version: 2, lifecycle: 'PUBLISHED', completeness: 'COMPLETE', report_id: null, gate: 'PASS', evaluated_at: null, manifest_stats: {}}}], totals: {scopes: 1, current_manifests: 1, manifest_versions: 1, entries: 1, omissions: 0}, layer3: 'CONNECTED'};
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(over: Record<string, (init?: RequestInit) => Response> = {}, path = '/catalog/lineage') {
  const calls: {url: string; body: string}[] = [];
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input).split('?')[0] ?? '';
    calls.push({url, body: String(init?.body ?? '')});
    const table: Record<string, (init?: RequestInit) => Response> = {
      '/catalog/manifests': () => json(CATALOG),
      '/layer3/status': () => json({capability: 'AVAILABLE', queue_depth: 0, retryable_jobs: 0, integrity_failures: 0, store_health: {}, safe_error_codes: []}),
      '/layer3/lineage': init => json(String(init?.body).includes('cur1') ? {...TRACE, nodes: [node('evidence:ev1', 'EVIDENCE')], edges: [edge('e4', 'SUPPORTED_BY', 'l2-artifact:art1@1', 'evidence:ev1')], next_cursor: null, missing_links: []} : TRACE),
      ...over,
    };
    const key = Object.keys(table).sort((a, b) => b.length - a.length).find(entry => url.endsWith(entry));
    return key ? table[key]!(init) : json({code: 'NOT_MOCKED'}, 404);
  }));
  const router = createMemoryRouter([{path: '/catalog/lineage', element: <LineagePage />}, {path: '*', element: <p>khác</p>}], {initialEntries: [path]});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
  return calls;
}

beforeEach(() => { localStorage.clear(); resetSession(); sessionStorage.clear(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('[TC-UI-001][FR-15] Lineage page', () => {
  it('traces the current manifest of the scope, draws nodes and edges and summarises completeness', async () => {
    const calls = renderPage({}, '/catalog/lineage?scope=run-lineage%3Ar1');
    const graph = await screen.findByRole('region', {name: 'Lineage graph'});
    expect(await within(graph).findByRole('button', {name: /MANIFEST m08-manifest:mid1@2/})).toBeInTheDocument();
    expect(within(graph).getByRole('button', {name: /SOURCE_REFERENCE/})).toBeInTheDocument();
    expect(within(graph).getByText('4 nodes · 3 edges · 3/24 reads')).toBeInTheDocument();
    expect(within(graph).getByText('PARTIAL')).toBeInTheDocument();
    expect(within(graph).getByText('SOURCE_GONE')).toBeInTheDocument();
    expect(within(graph).getByText('outside catalog', {exact: false})).toBeInTheDocument();
    const request = JSON.parse(calls.find(call => call.url.endsWith('/layer3/lineage'))!.body);
    expect(request).toMatchObject({anchor_kind: 'MANIFEST', anchor_id: MANIFEST, direction: 'BOTH', depth: 2});
  });

  it('opens the quick view of a node, follows an edge to its neighbour and links to the manifest page', async () => {
    renderPage({}, '/catalog/lineage?scope=run-lineage%3Ar1');
    const graph = await screen.findByRole('region', {name: 'Lineage graph'});
    fireEvent.click(await within(graph).findByRole('button', {name: /^MANIFEST/}));
    const side = await screen.findByRole('complementary', {name: 'Node preview'});
    expect(within(side).getByRole('link', {name: /Open manifest/})).toHaveAttribute('href', '/catalog/manifests/mid1');
    fireEvent.click(within(side).getByRole('button', {name: /GOVERNED_BY_MANIFEST/}));
    expect(await within(side).findByText('semantic_key')).toBeInTheDocument();
    expect(within(side).getByText('document.topic')).toBeInTheDocument();
  });

  it('expands with next_cursor and merges the new nodes', async () => {
    const calls = renderPage({}, '/catalog/lineage?scope=run-lineage%3Ar1');
    fireEvent.click(await screen.findByRole('button', {name: /Expand further/}));
    await waitFor(() => expect(calls.filter(call => call.url.endsWith('/layer3/lineage') && call.body.includes('"cursor":"cur1"'))).toHaveLength(1));
    expect(await screen.findByText('5 nodes · 4 edges · 3/24 reads', {exact: false}, {timeout: 5000})).toBeInTheDocument();
    expect(screen.queryByRole('button', {name: /Expand further/})).not.toBeInTheDocument();
  });

  it('sends the typed anchor, direction and depth, and shows NOT_FOUND', async () => {
    const calls = renderPage({'/layer3/lineage': () => json({...TRACE, status: 'NOT_FOUND', nodes: [], edges: [], next_cursor: null, missing_links: []})});
    fireEvent.change(await screen.findByLabelText('Anchor ID'), {target: {value: 'l2-artifact:zzz@1'}});
    fireEvent.change(screen.getByLabelText('Anchor type'), {target: {value: 'ARTIFACT'}});
    fireEvent.click(screen.getByRole('radio', {name: 'Upstream'}));
    fireEvent.change(screen.getByLabelText('Depth'), {target: {value: '3'}});
    fireEvent.click(screen.getByRole('button', {name: 'Trace'}));
    expect(await screen.findByText('Anchor not found')).toBeInTheDocument();
    const request = JSON.parse(calls.filter(call => call.url.endsWith('/layer3/lineage')).at(-1)!.body);
    expect(request).toMatchObject({anchor_kind: 'ARTIFACT', anchor_id: 'l2-artifact:zzz@1', direction: 'UPSTREAM', depth: 3});
  });

  it('shows the not-configured state when lineage read is off', async () => {
    renderPage({'/layer3/lineage': () => json({code: 'LAYER3_M04_UNAVAILABLE'}, 503)}, '/catalog/lineage?scope=run-lineage%3Ar1');
    expect(await screen.findByText('Lineage read is not exposed through the gateway', {}, {timeout: 15000})).toBeInTheDocument();
  });
});

describe('lineage model', () => {
  it('lays nodes out in kind columns, merges pages and resolves default anchors and links', () => {
    const trace = TRACE as unknown as LineageTrace;
    const placed = layout(trace);
    const xOf = (id: string) => placed.nodes.find(item => item.node.public_id === id)!.x;
    expect(xOf('source:5e8d1f40-aaaa-bbbb-cccc-111122223333')).toBeLessThan(xOf('l2-artifact:art1@1'));
    expect(xOf('l2-artifact:art1@1')).toBeLessThan(xOf(MANIFEST));
    expect(xOf(MANIFEST)).toBeLessThan(xOf('l3:L3-M01:SEMANTIC_ARTIFACTS:x'));
    expect(placed.edges.map(item => [item.edge.edge_id, item.dash, item.width])).toEqual([['e1', 'none', 2.4], ['e2', '6 4', 2.4], ['e3', 'none', 1.4]]);
    expect(adjacent(trace, 'l2-artifact:art1@1').map(item => item.dir)).toEqual(['in', 'in', 'ra']);
    const merged = mergeTraces([trace, {...trace, nodes: [node('evidence:e', 'EVIDENCE')] as never, edges: [], next_cursor: null, missing_links: [], completeness: 'COMPLETE'}])!;
    expect(merged.nodes).toHaveLength(5);
    expect(merged.next_cursor).toBeNull();
    expect(merged.completeness).toBe('PARTIAL');
    expect(defaultAnchor(CATALOG as unknown as Catalog, 'run-lineage:r1')).toEqual({kind: 'MANIFEST', anchor: MANIFEST, scopeKey: 'run-lineage:r1'});
    expect(defaultAnchor(undefined, null)).toBeNull();
    expect(linksOf(node(MANIFEST, 'MANIFEST') as never)[0]!.to).toBe('/catalog/manifests/mid1');
    expect(linksOf(node('l2-artifact:a@1', 'ARTIFACT') as never)).toEqual([]);
  });
});
