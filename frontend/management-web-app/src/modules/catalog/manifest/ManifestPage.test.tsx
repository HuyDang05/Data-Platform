import {cleanup, fireEvent, render, screen, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession} from '../../../shared/api';
import {ManifestPage} from './ManifestPage';
import {filterEntries, projection, sankey, sealRows, sizeText, type Manifest} from './manifest.model';

const entry = (lid: string, asset: string) => ({logical_id: lid, artifact_id: 'a'.repeat(32), version: 2, checksum: 'f'.repeat(64), producer_module: 'L2-M04', size: 3072, source: asset ? [{asset_id: 'as1', display_name: asset}] : []});
const MANIFEST = {
  manifest_id: 'mid-1', logical_id: 'lid-1', version: 2, lifecycle: 'PUBLISHED', completeness: 'PARTIAL', checksum: 'c'.repeat(64), scope_key: 'run-lineage:r2', root_run_id: 'r2', workflow_snapshot_id: 'snap1',
  input_root: 'i'.repeat(64), policy_root: 'p'.repeat(64), lineage_root: 'l'.repeat(64), quality_report_id: 'rep-1',
  head: {manifest_id: 'mid-1', revision: 4, is_current: true},
  groups: [
    {kind: 'NORMALIZED_TEXT', count: 120, entries: [entry('doc:CS-0412/normalized_text', 'CS-0412.pdf'), entry('doc:HD-001/normalized_text', 'HD-001.pdf')]},
    {kind: 'ENTITY_RESOLUTION', count: 22, entries: [entry('ent:1', '')]},
    {kind: 'EMBEDDING_SETS', count: 0, entries: []},
  ],
  omissions: {count: 12, by_reason: {UNSUPPORTED_MIME: 8, POLICY_EXCLUDED: 4}, items: [{group_kind: 'NORMALIZED_TEXT', target_id: 't'.repeat(32), reason_code: 'UNSUPPORTED_MIME'}]},
};
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(over: Record<string, () => Response> = {}) {
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input).split('?')[0] ?? '';
    const table: Record<string, () => Response> = {
      '/quality-review/manifests/mid-1': () => json(MANIFEST),
      '/catalog/manifests': () => json({items: [{scope_key: 'run-lineage:r2', root_run_id: 'r2', source_id: 's', source_display_name: 'Tài liệu CSKH', versions: [], head: null, current: null}], totals: {scopes: 1, current_manifests: 1, manifest_versions: 1, entries: 142, omissions: 12}, layer3: 'CONNECTED'}),
      ...over,
    };
    const key = Object.keys(table).sort((a, b) => b.length - a.length).find(path => url.endsWith(path));
    return key ? table[key]!() : json({code: 'NOT_MOCKED'}, 404);
  }));
  const router = createMemoryRouter([{path: '/catalog/manifests/:manifestId', element: <ManifestPage />}, {path: '*', element: <p>khác</p>}], {initialEntries: ['/catalog/manifests/mid-1']});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
}

beforeEach(() => { localStorage.clear(); resetSession(); sessionStorage.clear(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('[TC-UI-001][FR-15] Manifest page', () => {
  it('shows the title with the source name, head, seals with copy, and the routing diagram', async () => {
    renderPage();
    expect(await screen.findByRole('heading', {name: 'Manifest v2 · Tài liệu CSKH'})).toBeInTheDocument();
    const head = await screen.findByRole('region', {name: 'Manifest summary'});
    expect(within(head).getByText('Current version')).toBeInTheDocument();
    expect(within(head).getByText('Partial')).toBeInTheDocument();
    expect(within(head).getByRole('link', {name: 'Quality report'})).toHaveAttribute('href', '/quality/reports/rep-1');
    const seals = screen.getByRole('group', {name: 'Technical details'});
    expect(within(seals).getByRole('button', {name: 'Copy input_root'})).toBeInTheDocument();
    fireEvent.click(within(seals).getByRole('button', {name: 'Copy checksum'}));
    expect(await screen.findByText('Copied checksum')).toBeInTheDocument();
    const diagram = screen.getByRole('img', {name: 'Diagram of entries flowing into knowledge store components'});
    expect(diagram.querySelectorAll('path').length).toBe(6);
    expect(within(diagram as unknown as HTMLElement).getByText('Knowledge graph')).toBeInTheDocument();
  });

  it('opens a group, searches inside it and shows the entry details', async () => {
    renderPage();
    const groups = await screen.findByRole('region', {name: 'Manifest contents'});
    fireEvent.click(within(groups).getByRole('button', {name: /Curated documents/}));
    expect(await within(groups).findByText('CS-0412.pdf')).toBeInTheDocument();
    expect(within(groups).getAllByText('3.0 KB')).toHaveLength(2);
    expect(within(groups).getByText(/Showing 2 \/ 120/)).toBeInTheDocument();
    fireEvent.change(within(groups).getByLabelText('Search entries'), {target: {value: 'hd-001'}});
    expect(within(groups).queryByText('CS-0412.pdf')).not.toBeInTheDocument();
    expect(within(groups).getByText('HD-001.pdf')).toBeInTheDocument();
  });

  it('shows omissions by reason and the sanitized JSON projection', async () => {
    renderPage();
    fireEvent.click(await screen.findByRole('tab', {name: /Omissions/}));
    const omission = screen.getByRole('region', {name: 'Omissions'});
    expect(within(omission).getByText('Unsupported mime')).toBeInTheDocument();
    expect(within(omission).getByText('12')).toBeInTheDocument();
    expect(screen.getByRole('region', {name: 'Omission details'})).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', {name: /Raw data/}));
    const projectionBlock = screen.getByRole('region', {name: 'Raw data'});
    expect(projectionBlock.textContent).toContain('"manifest_id": "mid-1"');
    expect(projectionBlock.textContent).not.toContain('normalized_text');
  });

  it('shows the not-found state for an unknown manifest', async () => {
    renderPage({'/quality-review/manifests/mid-1': () => json({code: 'L2-M08-NOT-CONFIGURED'}, 503)});
    expect(await screen.findByText('Quality review is not enabled', {}, {timeout: 15000})).toBeInTheDocument();
  });
});

describe('manifest model', () => {
  it('routes groups to Layer 3 stores, keeps tiny groups visible and sanitizes the projection', () => {
    const manifest = MANIFEST as unknown as Manifest;
    const flow = sankey(manifest);
    expect(flow.links.map(link => link.title)).toEqual(['NORMALIZED_TEXT → L3-M01: 120', 'NORMALIZED_TEXT → L3-M04: 120', 'ENTITY_RESOLUTION → L3-M01: 22', 'ENTITY_RESOLUTION → L3-M03: 22', 'ENTITY_RESOLUTION → L3-M04: 22', 'OMISSION → NOMAT: 12']);
    expect(flow.links.at(-1)).toMatchObject({dash: '5 4'});
    expect(Math.min(...flow.links.map(link => link.w))).toBeGreaterThanOrEqual(2);
    expect(flow.nodes.filter(node => node.anchor === 'start').map(node => node.id)).toEqual(['L3-M01', 'L3-M03', 'L3-M04', 'NOMAT']);
    expect(sealRows(manifest).map(row => row.key)).toEqual(['checksum', 'input_root', 'policy_root', 'lineage_root', 'workflow_snapshot_id', 'root_run_id']);
    expect(filterEntries(manifest.groups[0]!.entries, 'cs-0412')).toHaveLength(1);
    expect(sizeText(2 * 1024 * 1024)).toBe('2.0 MB');
    expect(JSON.stringify(projection(manifest))).not.toContain('artifact_id');
  });
});
