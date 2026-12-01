import {cleanup, fireEvent, render, screen, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession} from '../../../shared/api';
import {QualityPage} from './QualityPage';
import {crossSourcePending, dimensionAverages, gauge, latestPerRun, processorTotals, ruleMatrix, type QualityReportDetail, type QualityRule, type ReportRow} from './dashboard.model';

const RULES = [
  {rule_id: 'QR-001', name: 'SCHEMA_VALID', dimension: 'STRUCTURE', blocking: true, waiver_policy: 'NEVER_WAIVE', weight: 8, scope: 'ARTIFACT', description: 'Mọi artifact đúng schema.'},
  {rule_id: 'QR-013', name: 'CONFIDENCE', dimension: 'EVIDENCE', blocking: false, waiver_policy: 'REVIEWABLE', weight: 5, scope: 'DOCUMENT', description: 'Độ tin cậy đủ.'},
];
const ROW = (id: string, run: string, over: object = {}) => ({report_id: id, run_id: run, root_run_id: run, gate: 'REVIEW_REQUIRED', content_score_bp: 9140, mean_score_bp: 9010, manifest_id: 'm1', manifest_version: 2, completeness: 'PARTIAL', reason_code: 'REVIEW_PENDING', evaluated_at: '2026-11-24T03:41:00Z', document_gates: {PASS: 96, REVIEW_REQUIRED: 21, FAIL: 3}, ...over});
const DETAIL = {
  ...ROW('rep1', 'run1'), thresholds: {fail_below_bp: 8000, pass_from_bp: 9500}, bundle: {id: 'qr-bundle-thesis-v1', checksum: 'b81f2c90e4a7d351', rules: RULES},
  documents: [
    {asset_id: 'a', gate: 'PASS', unit_kind: 'DOCUMENT', dimension_scores: {EVIDENCE: 9000, STRUCTURE: 10000}, by_processor: {RULE: {ACCEPTED: 9}, 'RULE+MODEL': {REVIEW_REQUIRED: 4}}, cross_source_pending: 3},
    {asset_id: 'b', gate: 'FAIL', unit_kind: 'RECORDS', dimension_scores: {EVIDENCE: 8000}, by_processor: {RULE: {ACCEPTED: 1}}, cross_source_pending: 2},
  ],
  rule_summary: {'QR-001': {PASS: 120}, 'QR-013': {PASS: 90, WARN: 21, FAIL: 3, NOT_APPLICABLE: 6}},
};
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(over: Record<string, () => Response> = {}) {
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input).split('?')[0] ?? '';
    const table: Record<string, () => Response> = {
      '/quality-review/reports': () => json({items: [ROW('rep1', 'run1'), ROW('rep0', 'run1', {evaluated_at: '2026-11-23T03:41:00Z', gate: 'FAIL'})]}),
      '/quality-review/reports/rep1': () => json(DETAIL),
      '/quality-review/readiness': () => json({available: true, ready_runs: 0, bundle: {bundle_id: 'qr-bundle-thesis-v1', checksum: 'b81f2c90e4a7d351', rules: RULES, thresholds: {fail_below_bp: 8000, pass_from_bp: 9500}}, items: [{run_id: 'run1', root_run_id: 'run1', source_display_name: 'Tài liệu CSKH — Google Drive'}]}),
      '/quality-review/review-items': () => json({total: 332, counts: {OPEN: 332}, effects: {}, items: []}),
      ...over,
    };
    const key = Object.keys(table).sort((a, b) => b.length - a.length).find(path => url.endsWith(path));
    return key ? table[key]!() : json({code: 'NOT_MOCKED'}, 404);
  }));
  const router = createMemoryRouter([{path: '/quality', element: <QualityPage />}, {path: '*', element: <p>khác</p>}], {initialEntries: ['/quality']});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
}

beforeEach(() => { localStorage.clear(); resetSession(); sessionStorage.clear(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('[TC-UI-001][FR-15] Quality dashboard', () => {
  it('shows the latest report per run with gate, gauge, matrix, dimensions and processors', async () => {
    renderPage();
    expect(await screen.findByRole('heading', {name: 'Quality Dashboard'})).toBeInTheDocument();
    const run = await screen.findByRole('region', {name: 'Quality Tài liệu CSKH — Google Drive'});
    expect(within(run).getAllByText(/Needs review/).length).toBeGreaterThan(0);
    expect(within(run).getAllByText('91.40%').length).toBeGreaterThan(0);
    expect(within(run).getByRole('img', {name: /Score 91.40%/})).toBeInTheDocument();
    expect(within(run).getByRole('link', {name: 'View report'})).toHaveAttribute('href', '/quality/reports/rep1');
    expect(within(run).getByRole('link', {name: 'View manifest'})).toHaveAttribute('href', '/catalog/manifests/m1');
    const matrix = screen.getByRole('region', {name: 'Results by rule'});
    expect(within(matrix).getByLabelText(/QR-013 CONFIDENCE · Tài liệu CSKH — Google Drive: Pass 90, Warning 21, Fail 3, Not applicable 6, Error 0/)).toBeInTheDocument();
    expect(within(screen.getByRole('region', {name: 'Score by dimension'})).getByText('Evidence')).toBeInTheDocument();
    expect(within(screen.getByRole('region', {name: 'Results by producer'})).getByText('Rules + model')).toBeInTheDocument();
    expect(screen.getByRole('link', {name: /332 results pending review/})).toHaveAttribute('href', '/quality/review');
    expect(screen.getAllByRole('region', {name: /^Quality /})).toHaveLength(1);
  });

  it('lists the report history and opens the rules drawer from the bundle card', async () => {
    renderPage();
    const history = await screen.findByRole('region', {name: 'Report history'});
    expect(within(history).getByText('Fail')).toBeInTheDocument();
    fireEvent.click(await screen.findByRole('button', {name: /View 2 rules/}));
    const drawer = await screen.findByRole('dialog', {name: 'Rule list'});
    expect(within(drawer).getByText('Complete output, valid schema')).toBeInTheDocument();
    expect(within(drawer).getByText('blocking')).toBeInTheDocument();
  });

  it('shows the empty state when no run has been scored', async () => {
    renderPage({'/quality-review/reports': () => json({items: []})});
    expect(await screen.findByText('No reports yet')).toBeInTheDocument();
    expect(screen.getByRole('link', {name: /Open Stage Orchestration/})).toHaveAttribute('href', '/pipeline/stages');
  });

  it('shows the not-configured state when M08 is off', async () => {
    renderPage({'/quality-review/reports': () => json({code: 'L2-M08-NOT-CONFIGURED'}, 503)});
    expect(await screen.findByText('Quality review is not enabled', {}, {timeout: 15000})).toBeInTheDocument();
  });
});

describe('quality model', () => {
  it('keeps the newest report per run and derives gauge, matrix, averages and totals', () => {
    const rows = [ROW('old', 'r1', {evaluated_at: '2026-11-01T00:00:00Z'}), ROW('new', 'r1'), ROW('other', 'r2', {evaluated_at: '2026-11-25T00:00:00Z'})] as unknown as ReportRow[];
    expect(latestPerRun(rows).map(row => row.report_id)).toEqual(['other', 'new']);
    expect(gauge(10000).arc).toBe('M 20 90 A 70 70 0 0 1 160.00 90.00');
    expect(gauge(5000).ticks.map(tick => tick.label)).toEqual(['80%', '95%']);
    const detail = DETAIL as unknown as QualityReportDetail;
    const matrix = ruleMatrix(RULES as unknown as QualityRule[], [{name: 'X', report: detail}]);
    expect(matrix[1]!.cells[0]).toMatchObject({total: 120, text: 'Pass 90 · Warning 21 · Fail 3 · Not applicable 6'});
    expect(dimensionAverages(detail)).toEqual({EVIDENCE: 8500, STRUCTURE: 10000});
    expect(processorTotals([detail])).toEqual([{key: 'RULE', n: 10}, {key: 'RULE+MODEL', n: 4}]);
    expect(crossSourcePending([detail])).toBe(5);
  });
});
