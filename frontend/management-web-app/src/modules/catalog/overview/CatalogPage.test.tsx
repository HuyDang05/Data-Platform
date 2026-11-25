import {cleanup, fireEvent, render, screen, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession} from '../../../shared/api';
import {CatalogPage} from './CatalogPage';
import {groupSlices, groupTotal, history, layer3Chip, type ManifestBreakdown} from './catalogModel';

const version = (id: string, v: number, over: object = {}) => ({manifest_id: id, version: v, lifecycle: 'PUBLISHED', completeness: 'COMPLETE', report_id: 'rep-' + id + '-0000aaaa', run_id: 'r', gate: 'PASS', content_score_bp: 9620, evaluated_at: `2026-11-2${v}T03:36:00Z`, entries: 100, omissions: 0, manifest_stats: {}, ...over});
const SCOPES = [
  {scope_key: 'run-lineage:r1', root_run_id: 'r1', source_id: 's1', source_display_name: 'Quang Huy Commerce — MongoDB', versions: [version('m3', 3), version('m2', 2, {lifecycle: 'SUPERSEDED'})], head: {manifest_id: 'm3', revision: 3}, current: version('m3', 3), layer3_head: {status: 'CURRENT', manifest_id: 'm3', manifest_version: 3}},
  {scope_key: 'run-lineage:r2', root_run_id: 'r2', source_id: 's2', source_display_name: 'Tài liệu CSKH — Google Drive', versions: [version('d2', 4, {gate: 'REVIEW_REQUIRED', completeness: 'PARTIAL', omissions: 14})], head: {manifest_id: 'd2', revision: 4}, current: version('d2', 4, {gate: 'REVIEW_REQUIRED', completeness: 'PARTIAL', omissions: 14}), layer3_head: null},
];
const CATALOG = {items: SCOPES, totals: {scopes: 2, current_manifests: 2, manifest_versions: 3, entries: 1240, omissions: 14}, layer3: 'CONNECTED'};
const MANIFEST = {manifest_id: 'm3', version: 3, lifecycle: 'PUBLISHED', completeness: 'COMPLETE', checksum: 'c'.repeat(64), head: {is_current: true}, groups: [{kind: 'NORMALIZED_RECORDS', count: 900}, {kind: 'ENTITY_RESOLUTION', count: 340}, {kind: 'CHUNK_SETS', count: 0}], omissions: {count: 0}};
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(over: Record<string, () => Response> = {}) {
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input).split('?')[0] ?? '';
    const table: Record<string, () => Response> = {
      '/catalog/manifests': () => json(CATALOG),
      '/layer3/status': () => json({capability: 'AVAILABLE', queue_depth: 0, retryable_jobs: 0, integrity_failures: 0, store_health: {a: 'UP', b: 'UP', c: 'DOWN'}, safe_error_codes: []}),
      '/quality-review/manifests/m3': () => json(MANIFEST),
      '/quality-review/manifests/d2': () => json({...MANIFEST, manifest_id: 'd2', groups: [{kind: 'NORMALIZED_TEXT', count: 120}], omissions: {count: 14}}),
      ...over,
    };
    const key = Object.keys(table).sort((a, b) => b.length - a.length).find(path => url.endsWith(path));
    return key ? table[key]!() : json({code: 'NOT_MOCKED'}, 404);
  }));
  const router = createMemoryRouter([{path: '/catalog', element: <CatalogPage />}, {path: '*', element: <p>khác</p>}], {initialEntries: ['/catalog']});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
}

beforeEach(() => { localStorage.clear(); resetSession(); sessionStorage.clear(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('Data catalog page', () => {
  it('shows KPIs, Layer 3 state, a scope card per source with entry groups and links', async () => {
    renderPage();
    expect(await screen.findByRole('heading', {name: 'Data Catalog'})).toBeInTheDocument();
    expect(await screen.findByText('1.240')).toBeInTheDocument();
    expect(await screen.findByText('DEGRADED')).toBeInTheDocument();
    expect(screen.getByText(/store 2\/3 UP/)).toBeInTheDocument();
    const mongo = await screen.findByRole('article', {name: 'Scope Quang Huy Commerce — MongoDB'});
    expect(await within(mongo).findByText('1.240 entry')).toBeInTheDocument();
    expect(within(mongo).getByText('Bản ghi chuẩn hóa')).toBeInTheDocument();
    expect(within(mongo).queryByText('Chunk')).not.toBeInTheDocument();
    expect(within(mongo).getByRole('link', {name: 'Xem manifest'})).toHaveAttribute('href', '/catalog/manifests/m3');
    expect(within(mongo).getByRole('link', {name: 'Lineage'})).toHaveAttribute('href', '/catalog/lineage?scope=run-lineage%3Ar1');
    expect(within(mongo).getByRole('link', {name: 'Truy vấn scope này'})).toHaveAttribute('href', '/catalog/query?scope=run-lineage%3Ar1');
    expect(within(mongo).getByText(/Layer 3 · CURRENT · v3/)).toBeInTheDocument();
    const drive = screen.getByRole('article', {name: 'Scope Tài liệu CSKH — Google Drive'});
    expect(within(drive).getByText('Layer 3: chưa có head')).toBeInTheDocument();
    expect(within(drive).getByText('REVIEW_REQUIRED')).toBeInTheDocument();
  });

  it('lists every manifest version and filters the history by scope', async () => {
    renderPage();
    const history = await screen.findByRole('region', {name: 'Lịch sử manifest'});
    expect(within(history).getAllByRole('link', {name: /^v\d/})).toHaveLength(3);
    fireEvent.change(within(history).getByLabelText('Lọc scope'), {target: {value: 'run-lineage:r2'}});
    expect(within(history).getAllByRole('link', {name: /^v\d/})).toHaveLength(1);
    expect(within(history).getByText('PARTIAL')).toBeInTheDocument();
  });

  it('shows the empty state when no scope has been published', async () => {
    renderPage({'/catalog/manifests': () => json({items: [], totals: {scopes: 0, current_manifests: 0, manifest_versions: 0, entries: 0, omissions: 0}, layer3: 'NOT_CONFIGURED'})});
    expect(await screen.findByText('Chưa có scope nào được phát hành')).toBeInTheDocument();
    expect(screen.getByRole('link', {name: /Mở Điều phối giai đoạn/})).toHaveAttribute('href', '/pipeline/stages');
  });

  it('shows the not-configured state when M08 is off', async () => {
    renderPage({'/catalog/manifests': () => json({code: 'L2-M08-NOT-CONFIGURED'}, 503)});
    expect(await screen.findByText('Quality Review (M08) chưa bật', {}, {timeout: 15000})).toBeInTheDocument();
  });
});

describe('catalog model', () => {
  it('flattens history newest first, slices groups and describes the Layer 3 head', () => {
    const catalog = CATALOG as never;
    expect(history(catalog, '').map(row => row.version.manifest_id)).toEqual(['d2', 'm3', 'm2']);
    expect(history(catalog, 'run-lineage:r1').map(row => row.current)).toEqual([true, false]);
    const slices = groupSlices(MANIFEST as unknown as ManifestBreakdown);
    expect(slices.map(slice => slice.kind)).toEqual(['NORMALIZED_RECORDS', 'ENTITY_RESOLUTION']);
    expect(groupTotal(slices)).toBe(1240);
    expect(layer3Chip(SCOPES[0] as never, 'CONNECTED')).toEqual({label: 'Layer 3 · CURRENT · v3', tone: 'success'});
    expect(layer3Chip(SCOPES[0] as never, 'FORBIDDEN').tone).toBe('neutral');
    expect(layer3Chip({...SCOPES[0], layer3_head: {status: 'CURRENT', manifest_id: 'old', manifest_version: 2}} as never, 'CONNECTED').label).toContain('lệch L2');
  });
});
