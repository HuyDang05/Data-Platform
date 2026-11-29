import {cleanup, fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession} from '../../../shared/api';
import {SemanticsPage} from './SemanticsPage';
import {donutGradient, heatmap, tierSlices, topKeys, valueText, type SemanticSummary} from './semanticsModel';

const SUMMARY = {
  artifacts: 1553, by_kind: {SEMANTIC_METADATA: 200, ENTITY_MENTION: 508, ENRICHMENT_VALUE: 400}, by_disposition: {ACCEPTED: 1180, REVIEW_REQUIRED: 332, REJECTED: 41},
  by_kind_disposition: {'SEMANTIC_METADATA:ACCEPTED': 180, 'ENTITY_MENTION:ACCEPTED': 330, 'ENTITY_MENTION:REVIEW_REQUIRED': 150, 'ENRICHMENT_VALUE:REJECTED': 4},
  by_semantic_key: {'document.mention': 410, 'document.type': 120, 'ticket.first_response_sla': 38}, by_tier: {CORROBORATED: 640, RULE_ONLY: 330, HEURISTIC: 110},
  model: {status: 'CONFIGURED', model: 'gemini-2.5-flash', mode: 'SINGLE_AGENT'},
  policy: {object_id: 'm06-policy-thesis', version: 2, checksum: 'b81f2c90e4a7d35160c8a9f2e7b14d03', rule_pack: 'thesis-semantic-rules@5', topics: ['đổi trả'], claims: ['sla_breach'], document_types: ['HOP_DONG'], first_response_sla: {first_response_sla: 30}},
};
const item = (id: string, over: object = {}) => ({
  artifact_id: id, version: 1, kind: 'ENRICHMENT_VALUE', semantic_key: 'ticket.first_response_sla', disposition: 'ACCEPTED', reason_codes: ['RULE_MATCH_EXACT'], score_bp: 8200, calibration_state: 'CALIBRATED',
  subject: {object_id: 'tk-3115', label: 'TK-3115'}, value: {met: false, minutes: 42, threshold_minutes: 30}, processors: ['RULE'], details: {tier: 'DETERMINISTIC'},
  evidence: [{owner: 'L2-M04', kind: 'NORMALIZED_FIELD', object_id: 'abcdef0123456789abcdef', support_role: 'PRIMARY'}], evidence_count: 1, created_at: '2026-11-24T10:12:00Z', ...over,
});
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(over: Record<string, (url: string) => Response> = {}) {
  const urls: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
    const full = String(input);
    const url = full.split('?')[0] ?? '';
    urls.push(full);
    const table: Record<string, (url: string) => Response> = {
      '/semantic-enrichment/summary': () => json(SUMMARY),
      '/semantic-enrichment/artifacts': () => json({items: [item('a1'), item('a2', {disposition: 'REVIEW_REQUIRED', kind: 'ENTITY_MENTION', semantic_key: 'document.mention', value: {value: 'KH-004812'}, processors: ['RULE', 'MODEL']})], total: 1553, next_offset: 50}),
      ...over,
    };
    const key = Object.keys(table).find(path => url.endsWith(path));
    return key ? table[key]!(full) : json({code: 'NOT_MOCKED'}, 404);
  }));
  const router = createMemoryRouter([{path: '/outputs/semantics', element: <SemanticsPage />}, {path: '*', element: <p>khác</p>}], {initialEntries: ['/outputs/semantics']});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
  return urls;
}

beforeEach(() => { localStorage.clear(); resetSession(); sessionStorage.clear(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('Semantics page', () => {
  it('shows the model banner, KPIs, heatmap, keys, tiers and policy from the summary', async () => {
    renderPage();
    expect(await screen.findByRole('heading', {name: 'Ngữ nghĩa'})).toBeInTheDocument();
    expect(await screen.findByText(/Rule \+ gemini-2.5-flash/)).toBeInTheDocument();
    expect(screen.getByText('1.553')).toBeInTheDocument();
    expect(screen.getByText('1.180')).toBeInTheDocument();
    expect(screen.getByRole('img', {name: /Rule \+ model khớp 640/})).toBeInTheDocument();
    const policy = screen.getByRole('region', {name: 'Policy M06'});
    expect(within(policy).getByText('m06-policy-thesis@2')).toBeInTheDocument();
    expect(within(policy).getByText('30 phút')).toBeInTheDocument();
    const keys = screen.getByRole('region', {name: 'Theo loại thông tin'});
    expect(within(keys).getByText('Nhắc đến')).toBeInTheDocument();
    expect(within(keys).getByText('SLA phản hồi đầu')).toBeInTheDocument();
  });

  it('says RULE_ONLY when no model is configured and hides the tier chart without tiers', async () => {
    renderPage({'/semantic-enrichment/summary': () => json({...SUMMARY, model: {status: 'DISABLED'}, by_tier: undefined})});
    expect(await screen.findByText(/Chỉ rule/)).toBeInTheDocument();
    expect(screen.queryByRole('region', {name: 'Theo tier bằng chứng'})).not.toBeInTheDocument();
  });

  it('filters server-side, pages by 50 and opens the detail drawer with evidence', async () => {
    const urls = renderPage();
    const grid = await screen.findByRole('region', {name: 'Kết quả'});
    expect(await within(grid).findByText(/1–2 \/ 1\.553/)).toBeInTheDocument();
    fireEvent.change(within(grid).getByLabelText('Disposition'), {target: {value: 'REVIEW_REQUIRED'}});
    await waitFor(() => expect(urls.some(url => url.includes('disposition=REVIEW_REQUIRED') && url.includes('limit=50') && url.includes('offset=0'))).toBe(true));
    fireEvent.click(within(grid).getByRole('button', {name: 'Sau'}));
    await waitFor(() => expect(urls.some(url => url.includes('offset=50'))).toBe(true));
    const row = await within(grid).findByRole('button', {name: /SLA phản hồi đầu/});
    expect(within(row).getByText(/phản hồi sau/)).toBeInTheDocument();
    fireEvent.click(row);
    const drawer = await screen.findByRole('dialog', {name: 'Chi tiết kết quả'});
    expect(within(drawer).getByText(/"threshold_minutes": 30/)).toBeInTheDocument();
    expect(within(drawer).getByText('RULE_MATCH_EXACT')).toBeInTheDocument();
    expect(within(drawer).getByText('PRIMARY')).toBeInTheDocument();
  });

  it('applies the subject filter on Enter and clears all filters', async () => {
    const urls = renderPage();
    const grid = await screen.findByRole('region', {name: 'Kết quả'});
    const box = within(grid).getByLabelText('Tìm chủ thể');
    fireEvent.change(box, {target: {value: 'tk-3115'}});
    fireEvent.keyDown(box, {key: 'Enter'});
    await waitFor(() => expect(urls.some(url => url.includes('subject=tk-3115'))).toBe(true));
    fireEvent.click(within(grid).getByRole('button', {name: 'Xóa bộ lọc'}));
    expect(within(grid).queryByRole('button', {name: 'Xóa bộ lọc'})).not.toBeInTheDocument();
  });

  it('shows the not-configured state when M06 is off', async () => {
    renderPage({'/semantic-enrichment/summary': () => json({code: 'L2-M06-NOT-CONFIGURED'}, 503)});
    expect(await screen.findByText('Semantic Enrichment chưa bật', {}, {timeout: 15000})).toBeInTheDocument();
  });
});

describe('semantics model', () => {
  it('derives heatmap shading, top keys, tier slices, donut and value text', () => {
    const summary = SUMMARY as unknown as SemanticSummary;
    const rows = heatmap(summary);
    expect(rows.map(row => row.kind)).toEqual(['SEMANTIC_METADATA', 'ENRICHMENT_VALUE', 'ENTITY_MENTION']);
    expect(rows[2]!.cells[0]).toMatchObject({n: 330, pct: 70});
    expect(rows[2]!.cells[3]).toMatchObject({n: 0, pct: 0});
    expect(topKeys(summary)[0]).toMatchObject({key: 'document.mention', width: 100});
    expect(tierSlices(summary).map(s => s.tier)).toEqual(['CORROBORATED', 'RULE_ONLY', 'HEURISTIC']);
    expect(donutGradient([])).toBe('var(--color-neutral-bg)');
    expect(donutGradient(tierSlices(summary))).toContain('conic-gradient');
    expect(valueText({value: 'x'})).toBe('x');
    expect(valueText({a: 1})).toBe('{"a":1}');
    expect(valueText(null)).toBe('—');
  });
});
