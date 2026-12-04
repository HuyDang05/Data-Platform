import {z} from 'zod';
import {apiGet, routes, type SessionIdentity} from '../../../shared/api';

const nullable = z.string().nullable().optional();
const counts = z.record(z.string(), z.number()).default({});

export const ruleSchema = z.looseObject({
  rule_id: z.string(), name: z.string().default(''), dimension: z.string().default(''), blocking: z.boolean().default(false), waiver_policy: z.string().default(''),
  weight: z.number().default(0), scope: z.string().default(''), description: z.string().default(''),
});
export type QualityRule = z.infer<typeof ruleSchema>;

export const reportRowSchema = z.looseObject({
  report_id: z.string(), run_id: z.string(), root_run_id: z.string().default(''), gate: z.string(), content_score_bp: z.number().nullable().optional(),
  mean_score_bp: z.number().nullable().optional(), manifest_id: nullable, manifest_version: z.number().nullable().optional(), completeness: nullable, reason_code: nullable,
  evaluated_at: z.string().default(''), document_gates: counts,
});
export type ReportRow = z.infer<typeof reportRowSchema>;
export const reportListSchema = z.looseObject({items: z.array(reportRowSchema).default([])});

export const documentSchema = z.looseObject({
  asset_id: z.string(), gate: z.string(), dimension_scores: z.record(z.string(), z.number()).default({}),
  by_processor: z.record(z.string(), counts).optional(), cross_source_pending: z.number().optional(), unit_kind: nullable,
});
export const reportSchema = reportRowSchema.extend({
  documents: z.array(documentSchema).default([]), rule_summary: z.record(z.string(), counts).default({}),
  thresholds: z.looseObject({fail_below_bp: z.number(), pass_from_bp: z.number()}).optional(),
  bundle: z.looseObject({id: z.string(), checksum: z.string(), rules: z.array(ruleSchema).default([])}).optional(),
});
export type QualityReportDetail = z.infer<typeof reportSchema>;

export const readinessSchema = z.looseObject({
  available: z.boolean().default(false),
  bundle: z.looseObject({bundle_id: z.string(), checksum: z.string(), rules: z.array(ruleSchema).default([]), thresholds: z.looseObject({fail_below_bp: z.number(), pass_from_bp: z.number()})}).nullable().optional(),
  items: z.array(z.looseObject({run_id: z.string(), root_run_id: z.string().default(''), source_display_name: nullable})).default([]),
});
export type QualityReadiness = z.infer<typeof readinessSchema>;
export const reviewCountSchema = z.looseObject({total: z.number().default(0), counts: counts});

const scopeOf = (session: SessionIdentity) => [session.organizationId, session.roles.join(',')] as const;
export const MAX_RUNS = 4;
export const qualityQueries = {
  reports: (session: SessionIdentity) => ({
    queryKey: ['quality', 'dashboard', 'reports', ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.qualityReports, {schema: reportListSchema, signal}),
    refetchInterval: 30_000,
  }),
  report: (session: SessionIdentity, reportId: string) => ({
    queryKey: ['quality', 'dashboard', 'report', reportId, ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.qualityReport(reportId), {schema: reportSchema, signal}),
    staleTime: 60_000,
  }),
  readiness: (session: SessionIdentity) => ({
    queryKey: ['quality', 'dashboard', 'readiness', ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.qualityReadiness, {schema: readinessSchema, signal}),
    refetchInterval: 30_000,
  }),
  openReviews: (session: SessionIdentity) => ({
    queryKey: ['quality', 'dashboard', 'open-reviews', ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.qualityReviewItems, {schema: reviewCountSchema, query: {state: 'OPEN', offset: 0, limit: 1}, signal}),
    refetchInterval: 30_000,
  }),
};

export const GATES = ['PASS', 'REVIEW_REQUIRED', 'FAIL'] as const;
/** M08 dimensions (`layer2/quality_review/domain`) in plain words; the code stays in the tooltip. */
export const DIMENSION_LABEL: Record<string, string> = {
  VALIDITY_SCHEMA: 'Schema validity', CONSISTENCY_REFERENTIAL: 'Referential consistency', EVIDENCE_SUPPORT: 'Evidence support', TIMELINESS: 'Validity & value domain',
  POLICY_CONFIDENCE: 'Trust & policy', COMPLETENESS: 'Completeness', LINEAGE: 'Lineage', UNIQUENESS: 'No duplicates', STRUCTURE: 'Structure', EVIDENCE: 'Evidence',
};
export const dimensionLabel = (code: string | null | undefined) => (code ? DIMENSION_LABEL[code] ?? code.toLowerCase().replace(/_/g, ' ') : '—');
/** Short titles of the 18 thesis rules (`thesis_rules.py` descriptions, abridged). */
export const RULE_TITLE: Record<string, string> = {
  'QR-001': 'Complete output, valid schema', 'QR-002': 'Input checksum matches', 'QR-003': 'Citations and evidence point to the right source', 'QR-004': 'Semantic results have primary evidence',
  'QR-005': 'Entity subjects exist and are not pending review', 'QR-006': 'Policy still effective', 'QR-007': 'No exposed email / phone number', 'QR-008': 'Content fully covered',
  'QR-009': 'Valid chunks and vectors', 'QR-010': 'Unbroken lineage chain', 'QR-011': 'No duplicate keys', 'QR-012': 'Run has complete outputs and index',
  'QR-013': 'Semantic acceptance rate', 'QR-014': 'Values within valid domain', 'QR-015': 'Review decisions applied', 'QR-016': 'Manifest contains only reviewed outputs',
  'QR-017': 'Cross-source links published', 'QR-018': 'Recomputed derived values match',
};
export const ruleTitle = (rule: {rule_id: string; name: string}) => RULE_TITLE[rule.rule_id] ?? rule.name.toLowerCase().replace(/_/g, ' ').replace(/^./, ch => ch.toUpperCase());

export const GATE_META: Record<string, {tone: string; glyph: 'check' | 'scan' | 'x'}> ={PASS: {tone: 'success', glyph: 'check'}, REVIEW_REQUIRED: {tone: 'review', glyph: 'scan'}, FAIL: {tone: 'danger', glyph: 'x'}};
export const RULE_STATUSES = [
  {key: 'PASS', label: 'Pass', color: 'var(--color-success-fg)'}, {key: 'WARN', label: 'Warning', color: 'var(--color-warning-fg)'}, {key: 'FAIL', label: 'Fail', color: 'var(--color-danger-fg)'},
  {key: 'NOT_APPLICABLE', label: 'Not applicable', color: 'var(--color-neutral-border)'},
  {key: 'ERROR', label: 'Error', color: 'repeating-linear-gradient(135deg,var(--color-danger-fg) 0 3px,var(--color-surface) 3px 6px)'},
] as const;

export const fmt = (value: number | null | undefined) => (value == null ? '—' : new Intl.NumberFormat('en-GB').format(value));
export const pct = (bp: number | null | undefined) => (bp == null ? '—' : `${(bp / 100).toFixed(2)}%`);
export const when = (iso: string) => (iso ? new Date(iso).toLocaleString('en-GB', {dateStyle: 'short', timeStyle: 'short'}) : '—');

/** Latest report of every root run, newest first. */
export function latestPerRun(rows: ReportRow[]): ReportRow[] {
  const byRun = new Map<string, ReportRow>();
  for (const row of rows) {
    const key = row.root_run_id || row.run_id;
    const seen = byRun.get(key);
    if (!seen || row.evaluated_at > seen.evaluated_at) byRun.set(key, row);
  }
  return [...byRun.values()].sort((a, b) => b.evaluated_at.localeCompare(a.evaluated_at));
}

export function runName(row: ReportRow, readiness: QualityReadiness | undefined): string {
  const item = readiness?.items.find(candidate => candidate.run_id === row.run_id || candidate.root_run_id === row.root_run_id);
  return item?.source_display_name ?? `Run ${row.run_id.slice(0, 8)}`;
}
export const monogram = (name: string) => name.split(/[\s_\-.—]+/).filter(Boolean).slice(0, 2).map(part => part[0]!.toUpperCase()).join('') || '?';

export interface Gauge {arc: string; ticks: {x1: number; y1: number; x2: number; y2: number; tx: number; ty: number; label: string}[]}
/** Half-circle gauge: arc up to `bp`, tick marks at the fail / pass thresholds. */
export function gauge(bp: number, failBp = 8000, passBp = 9500): Gauge {
  const cx = 90, cy = 90, radius = 70;
  const theta = Math.PI * (1 - Math.max(0, Math.min(1, bp / 10000)));
  const x = cx + radius * Math.cos(theta), y = cy - radius * Math.sin(theta);
  const ticks = [failBp, passBp].map(value => {
    const angle = Math.PI * (1 - value / 10000), cos = Math.cos(angle), sin = Math.sin(angle);
    return {x1: cx + 60 * cos, y1: cy - 60 * sin, x2: cx + 80 * cos, y2: cy - 80 * sin, tx: cx + 96 * cos, ty: cy - 96 * sin + 3, label: `${Math.round(value / 100)}%`};
  });
  return {arc: `M 20 90 A 70 70 0 0 1 ${x.toFixed(2)} ${y.toFixed(2)}`, ticks};
}

export interface MatrixRow {rule: QualityRule; cells: {counts: Record<string, number>; total: number; text: string; tip: string}[]}
export function ruleMatrix(rules: QualityRule[], details: {name: string; report: QualityReportDetail}[]): MatrixRow[] {
  return rules.map(rule => ({rule, cells: details.map(({name, report}) => {
    const summary = report.rule_summary[rule.rule_id] ?? {};
    const total = Object.values(summary).reduce((t, n) => t + n, 0);
    const text = RULE_STATUSES.filter(status => summary[status.key]).map(status => `${status.label} ${summary[status.key]}`).join(' · ');
    const tip = `${rule.rule_id} ${rule.name} · ${name}: ${RULE_STATUSES.map(status => `${status.label} ${summary[status.key] ?? 0}`).join(', ')}`;
    return {counts: summary, total, text: text || '—', tip};
  })}));
}
export function ruleTotals(matrix: MatrixRow[]): Record<string, number> {
  const totals: Record<string, number> = {};
  for (const row of matrix) for (const cell of row.cells) for (const [key, n] of Object.entries(cell.counts)) totals[key] = (totals[key] ?? 0) + n;
  return totals;
}

/** Average of every document's dimension score, per dimension (basis points). */
export function dimensionAverages(report: QualityReportDetail): Record<string, number> {
  const sums: Record<string, {total: number; n: number}> = {};
  for (const document of report.documents) for (const [dimension, value] of Object.entries(document.dimension_scores)) {
    const entry = sums[dimension] ?? {total: 0, n: 0};
    entry.total += value; entry.n += 1; sums[dimension] = entry;
  }
  return Object.fromEntries(Object.entries(sums).map(([dimension, entry]) => [dimension, Math.round(entry.total / entry.n)]));
}

/** Results by producer (RULE / MODEL / RULE+MODEL), summed over every document of every run. */
export function processorTotals(reports: QualityReportDetail[]): {key: string; n: number}[] {
  const totals: Record<string, number> = {};
  for (const report of reports) for (const document of report.documents) for (const [key, byDisposition] of Object.entries(document.by_processor ?? {})) {
    totals[key] = (totals[key] ?? 0) + Object.values(byDisposition).reduce((t, n) => t + n, 0);
  }
  return Object.entries(totals).filter(([, n]) => n > 0).sort((a, b) => b[1] - a[1]).map(([key, n]) => ({key, n}));
}
export const crossSourcePending = (reports: QualityReportDetail[]) => reports.reduce((t, report) => t + report.documents.reduce((s, document) => s + (document.cross_source_pending ?? 0), 0), 0);
export const unitsText = (report: QualityReportDetail) => {
  const records = report.documents.filter(document => document.unit_kind === 'RECORDS').length;
  const docs = report.documents.length - records;
  return [docs ? `${fmt(docs)} documents` : '', records ? `${fmt(records)} collection` : ''].filter(Boolean).join(' · ') || '—';
};
