import {cleanup, fireEvent, render, screen, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession} from '../../../shared/api';
import {QualityReportPage} from './QualityReportPage';
import {filterUnits, sortUnits, summaryRows, type QualityReport, type QualityUnit} from './report.model';

const RULES = [
  {rule_id: 'QR-003', name: 'EVIDENCE_RESOLVABLE', dimension: 'EVIDENCE', blocking: true, waiver_policy: 'NEVER_WAIVE', weight: 8, scope: 'ARTIFACT', description: ''},
  {rule_id: 'QR-013', name: 'CONFIDENCE', dimension: 'EVIDENCE', blocking: false, waiver_policy: 'REVIEWABLE', weight: 5, scope: 'DOCUMENT', description: ''},
];
const outcome = (id: string, status: string, over: object = {}) => ({rule_id: id, name: `Rule ${id}`, target: 'RUN', status, message: 'Thông điệp ' + id, expected: 20, valid: 15, score_bp: 7500, proof: 'f'.repeat(64), evidence_count: 3, failures: ['document.type thiếu ở 3 tài liệu'], failure_count: 5, measures: {missing: 5, by: {a: 1}}, blocking: false, waiver_policy: 'REVIEWABLE', dimension: 'EVIDENCE', ...over});
const unit = (id: string, gate: string, bp: number, over: object = {}) => ({asset_id: id, display_name: `${id}.pdf`, score_bp: bp, gate, reasons: gate === 'FAIL' ? ['BLOCKING_RULE_FAILED'] : [], failed_rules: gate === 'PASS' ? [] : ['QR-013'], dimension_scores: {EVIDENCE: 8800}, semantic: {accepted: 9, pending: 4}, chunks: 3, unit_kind: 'DOCUMENT', cross_source_pending: gate === 'FAIL' ? 2 : 0, ...over});
const REPORT = {
  report_id: 'rep1', run_id: 'run1', root_run_id: 'run1', gate: 'REVIEW_REQUIRED', policy_id: 'qr-policy-thesis@1', evaluated_at: '2026-11-24T03:41:07Z', run_score_bp: 9140, mean_score_bp: 9010, manifest_id: 'm1', manifest_version: 2, completeness: 'PARTIAL', reason_code: 'REVIEW_PENDING', reasons: [],
  documents: [unit('a', 'PASS', 9900), unit('b', 'FAIL', 6200), unit('c', 'REVIEW_REQUIRED', 9100)], run_rules: [outcome('QR-012', 'WARN')], receipt_rules: [outcome('QR-010', 'PASS', {failures: [], failure_count: 0})],
  rule_summary: {'QR-003': {PASS: 100, WARN: 8, FAIL: 3}, 'QR-013': {PASS: 99, ERROR: 2}}, manifest_stats: {assets: 120, artifacts: 612}, thresholds: {fail_below_bp: 8000, pass_from_bp: 9500},
  bundle: {id: 'qr-bundle-thesis-v1', checksum: 'c'.repeat(64), rules: RULES},
  input: {output_set_checksum: 'e'.repeat(64), documents: 120, other_assets: 0, semantic_results: 1553, embedding_sets: [{kind: 'SPARSE_BM25', embedding_set_id: 'e1', execution_kind: 'LOCAL_CPU', dimension: 0, vector_count: 391}]},
};
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(over: Record<string, () => Response> = {}) {
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input).split('?')[0] ?? '';
    const table: Record<string, () => Response> = {
      '/quality-review/reports/rep1': () => json(REPORT),
      '/quality-review/reports/rep1/documents/b': () => json({asset_id: 'b', display_name: 'b.pdf', results: [outcome('QR-003', 'FAIL', {blocking: true})]}),
      '/quality-review/readiness': () => json({available: true, items: [{run_id: 'run1', root_run_id: 'run1', source_display_name: 'Tài liệu CSKH'}]}),
      ...over,
    };
    const key = Object.keys(table).sort((a, b) => b.length - a.length).find(path => url.endsWith(path));
    return key ? table[key]!() : json({code: 'NOT_MOCKED'}, 404);
  }));
  const router = createMemoryRouter([{path: '/quality/reports/:reportId', element: <QualityReportPage />}, {path: '*', element: <p>khác</p>}], {initialEntries: ['/quality/reports/rep1']});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
}

beforeEach(() => { localStorage.clear(); resetSession(); sessionStorage.clear(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('[TC-UI-001][FR-15] Quality report page', () => {
  it('shows the header, input, manifest stats and units sorted worst first, filterable by gate', async () => {
    renderPage();
    expect(await screen.findByRole('heading', {name: 'Quality report · Tài liệu CSKH'})).toBeInTheDocument();
    const head = screen.getByRole('region', {name: 'Report summary'});
    expect(within(head).getByText('91.40%')).toBeInTheDocument();
    expect(within(head).getByRole('link', {name: /Manifest v2/})).toHaveAttribute('href', '/catalog/manifests/m1');
    expect(within(head).getByRole('link', {name: /Run →/})).toHaveAttribute('href', '/pipeline/runs/run1');
    expect(within(screen.getByRole('region', {name: 'Evaluated inputs'})).getByText('1,553')).toBeInTheDocument();
    expect(within(screen.getByRole('region', {name: 'Manifest stats'})).getByText('612')).toBeInTheDocument();
    const units = screen.getByRole('region', {name: 'Units'});
    const rows = within(units).getAllByRole('button');
    expect(rows[0]).toHaveTextContent('b.pdf');
    fireEvent.change(within(units).getByLabelText('Filter gate'), {target: {value: 'PASS'}});
    expect(within(units).getAllByRole('button')).toHaveLength(1);
    expect(within(units).getByText(/Showing 1 \/ 3 units/)).toBeInTheDocument();
  });

  it('opens the unit drawer with dimension scores and an expandable rule', async () => {
    renderPage();
    const units = await screen.findByRole('region', {name: 'Units'});
    fireEvent.click(within(units).getByRole('button', {name: /b\.pdf/}));
    const drawer = await screen.findByRole('dialog', {name: 'Rule results for unit'});
    expect(within(drawer).getByText('Score by dimension')).toBeInTheDocument();
    fireEvent.click(await within(drawer).findByRole('button', {name: /QR-003/}));
    expect(within(drawer).getByText('Failures (5)')).toBeInTheDocument();
    expect(within(drawer).getByText('document.type thiếu ở 3 tài liệu')).toBeInTheDocument();
  });

  it('shows run rules and the rule summary tabs', async () => {
    renderPage();
    fireEvent.click(await screen.findByRole('tab', {name: /Run-level rules/}));
    fireEvent.click(within(screen.getByRole('region', {name: 'Run-level rules'})).getByRole('button', {name: /QR-012/}));
    expect(screen.getByText('Showing 1/5 failures.')).toBeInTheDocument();
    expect(within(screen.getByRole('region', {name: 'Receipt-level rules'})).getByText('Thông điệp QR-010')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', {name: /Rule summary/}));
    const summary = screen.getByRole('region', {name: 'Rule summary'});
    expect(within(summary).getByText('Citations and evidence point to the right source')).toBeInTheDocument();
    expect(within(summary).getByText('100')).toBeInTheDocument();
  });

  it('shows the not-found state for an unknown report', async () => {
    renderPage({'/quality-review/reports/rep1': () => json({code: 'L2-M08-NOT-CONFIGURED'}, 503)});
    expect(await screen.findByText('Quality review is not enabled', {}, {timeout: 15000})).toBeInTheDocument();
  });
});

describe('report model', () => {
  it('sorts worst first, filters by gate and builds summary rows', () => {
    const report = REPORT as unknown as QualityReport;
    expect(sortUnits(report.documents).map(u => u.asset_id)).toEqual(['b', 'c', 'a']);
    expect(filterUnits(report.documents as QualityUnit[], 'FAIL')).toHaveLength(1);
    const rows = summaryRows(report);
    expect(rows[0]!.counts).toEqual([100, 8, 3, 0, 0]);
    expect(rows[1]!.segs.map(seg => seg.status)).toEqual(['PASS', 'ERROR']);
  });
});
