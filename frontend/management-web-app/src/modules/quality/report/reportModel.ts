import {z} from 'zod';
import {apiGet, routes, type SessionIdentity} from '../../../shared/api';
import {readinessSchema, ruleSchema} from '../dashboard/qualityModel';

const nullable = z.string().nullable().optional();

export const outcomeSchema = z.looseObject({
  rule_id: z.string(), name: z.string().default(''), target: z.string().default(''), status: z.string(), message: z.string().default(''),
  expected: z.number().nullable().optional(), valid: z.number().nullable().optional(), score_bp: z.number().nullable().optional(), proof: nullable,
  evidence_count: z.number().default(0), failures: z.array(z.string()).default([]), failure_count: z.number().default(0),
  measures: z.record(z.string(), z.unknown()).default({}), blocking: z.boolean().default(false), waiver_policy: z.string().default(''), dimension: z.string().default(''),
});
export type RuleOutcome = z.infer<typeof outcomeSchema>;

export const unitSchema = z.looseObject({
  asset_id: z.string(), display_name: nullable, score_bp: z.number().default(0), gate: z.string(), reasons: z.array(z.string()).default([]),
  failed_rules: z.array(z.string()).default([]), dimension_scores: z.record(z.string(), z.number()).default({}), semantic: z.record(z.string(), z.unknown()).default({}),
  chunks: z.number().default(0), unit_kind: nullable, records: z.number().optional(), semantic_results: z.number().optional(), cross_source_pending: z.number().optional(),
});
export type QualityUnit = z.infer<typeof unitSchema>;

export const reportSchema = z.looseObject({
  report_id: z.string(), run_id: z.string(), root_run_id: z.string().default(''), gate: z.string(), policy_id: nullable, evaluated_at: z.string().default(''),
  run_score_bp: z.number().nullable().optional(), mean_score_bp: z.number().nullable().optional(), manifest_id: nullable, manifest_version: z.number().nullable().optional(),
  completeness: nullable, reason_code: nullable, reasons: z.array(z.string()).default([]),
  documents: z.array(unitSchema).default([]), run_rules: z.array(outcomeSchema).default([]), receipt_rules: z.array(outcomeSchema).default([]),
  rule_summary: z.record(z.string(), z.record(z.string(), z.number())).default({}), manifest_stats: z.record(z.string(), z.number()).default({}),
  thresholds: z.looseObject({fail_below_bp: z.number(), pass_from_bp: z.number()}).optional(),
  bundle: z.looseObject({id: z.string(), checksum: z.string(), rules: z.array(ruleSchema).default([])}).optional(),
  input: z.looseObject({
    output_set_checksum: nullable, documents: z.number().default(0), other_assets: z.number().default(0), record_collections: z.number().optional(), records: z.number().optional(), semantic_results: z.number().optional(),
    embedding_sets: z.array(z.looseObject({kind: z.string(), embedding_set_id: z.string(), execution_kind: z.string().default(''), dimension: z.number().default(0), vector_count: z.number().default(0)})).default([]),
  }).optional(),
});
export type QualityReport = z.infer<typeof reportSchema>;
export const documentResultsSchema = z.looseObject({asset_id: z.string(), display_name: nullable, results: z.array(outcomeSchema).default([])});

const scopeOf = (session: SessionIdentity) => [session.organizationId, session.roles.join(',')] as const;
export const reportQueries = {
  report: (session: SessionIdentity, reportId: string) => ({
    queryKey: ['quality', 'report', reportId, ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.qualityReport(reportId), {schema: reportSchema, signal}),
    staleTime: 60_000,
  }),
  readiness: (session: SessionIdentity) => ({
    queryKey: ['quality', 'report', 'readiness', ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.qualityReadiness, {schema: readinessSchema, signal}),
    staleTime: 60_000,
  }),
  unit: (session: SessionIdentity, reportId: string, assetId: string) => ({
    queryKey: ['quality', 'report', reportId, 'unit', assetId, ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.qualityDocument(reportId, assetId), {schema: documentResultsSchema, signal}),
    staleTime: 60_000,
  }),
};

export const STATUS_META: Record<string, {tone: string; icon: 'check' | 'tri' | 'x' | 'minus' | 'alert'; label: string; color: string}> = {
  PASS: {tone: 'success', icon: 'check', label: 'PASS', color: 'var(--color-success-fg)'},
  WARN: {tone: 'warning', icon: 'tri', label: 'WARN', color: 'var(--color-warning-fg)'},
  FAIL: {tone: 'danger', icon: 'x', label: 'FAIL', color: 'var(--color-danger-fg)'},
  NOT_APPLICABLE: {tone: 'neutral', icon: 'minus', label: 'N/A', color: 'var(--color-neutral-border)'},
  ERROR: {tone: 'danger', icon: 'alert', label: 'ERROR', color: 'repeating-linear-gradient(135deg,var(--color-danger-fg) 0 3px,var(--color-surface) 3px 6px)'},
};
export const SUMMARY_COLUMNS = ['PASS', 'WARN', 'FAIL', 'NOT_APPLICABLE', 'ERROR'] as const;
export const GATE_FILTERS = ['', 'PASS', 'REVIEW_REQUIRED', 'FAIL'] as const;

export const fmt = (value: number | null | undefined) => (value == null ? '—' : new Intl.NumberFormat('vi-VN').format(value));
export const pct = (bp: number | null | undefined) => (bp == null ? '—' : `${(bp / 100).toFixed(2).replace('.', ',')}%`);
export const when = (iso: string) => (iso ? new Date(iso).toLocaleString('vi-VN') : '—');
export const measureText = (value: unknown): string => (typeof value === 'object' && value !== null ? JSON.stringify(value) : String(value));
export const unitName = (unit: QualityUnit) => unit.display_name ?? unit.asset_id;
export const unitKindLabel = (unit: QualityUnit) => (unit.unit_kind === 'RECORDS' ? 'RECORDS' : 'DOCUMENT');
export const semanticTotal = (unit: QualityUnit) => unit.semantic_results ?? Object.values(unit.semantic).reduce<number>((total, n) => total + (typeof n === 'number' ? n : 0), 0);

export const filterUnits = (units: QualityUnit[], gate: string) => units.filter(unit => !gate || unit.gate === gate);
export const sortUnits = (units: QualityUnit[]) => [...units].sort((a, b) => a.score_bp - b.score_bp || unitName(a).localeCompare(unitName(b)));

export interface SummaryRow {rule: z.infer<typeof ruleSchema>; counts: number[]; segs: {status: string; n: number}[]}
export function summaryRows(report: QualityReport): SummaryRow[] {
  const rules = report.bundle?.rules ?? [];
  return rules.map(rule => {
    const by = report.rule_summary[rule.rule_id] ?? {};
    const counts = SUMMARY_COLUMNS.map(status => by[status] ?? 0);
    return {rule, counts, segs: SUMMARY_COLUMNS.map((status, index) => ({status, n: counts[index]!})).filter(item => item.n > 0)};
  });
}
export const runRuleCount = (report: QualityReport) => report.run_rules.length + report.receipt_rules.length;
