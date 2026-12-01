import {useQueries, useQuery, useQueryClient} from '@tanstack/react-query';
import {Drawer} from 'antd';
import {useState} from 'react';
import {Link} from 'react-router-dom';
import {Icon} from '../../../shared/ui/Icon';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {LiveIndicator, PageHeader} from '../../../shared/ui/PageHeader';
import {useSession} from '../../../shared/api/SessionProvider';
import {failureOf} from '../../../shared/api/failure';
import {
  crossSourcePending, dimensionAverages, dimensionLabel, fmt, gauge, GATE_META, GATES, latestPerRun, MAX_RUNS, monogram, pct, processorTotals, qualityQueries, RULE_STATUSES, ruleMatrix, ruleTitle, ruleTotals, runName, unitsText, when,
  type QualityReportDetail, type QualityRule, type ReportRow,
} from './dashboard.model';
import '../../../shared/styles/processing-runs.css';
import '../../../shared/styles/entities.css';
import '../../../shared/styles/quality.css';
import {Pager, usePaged} from '../../../shared/ui/Pager';
import {statusLabel} from '../../../shared/status/statusMap';

const processorName = (key: string) => ({RULE: 'Rule', MODEL: 'Model', RULE_AND_MODEL: 'Rules + model', 'RULE+MODEL': 'Rules + model', 'MODEL+RULE': 'Rules + model', HUMAN: 'Reviewer'} as Record<string, string>)[key] ?? key;

function GateBadge({gate, small}: {gate: string; small?: boolean}) {
  const meta = GATE_META[gate] ?? {tone: 'neutral', glyph: 'x' as const};
  return <span className={`qd-gate qd-gate--${meta.tone}${small ? ' is-small' : ''}`} title={gate}><Icon name={meta.glyph} size={small ? 11 : 15} />{statusLabel(gate)}</span>;
}

function RulesDrawer({rules, open, onClose}: {rules: QualityRule[]; open: boolean; onClose: () => void}) {
  return (
    <Drawer open={open} onClose={onClose} size={640} destroyOnHidden title={<div className="qd-dtitle"><b>{rules.length} quality rules</b><span>bundle · read-only</span></div>}>
      <div className="qd-rules" role="dialog" aria-label="Rule list">
        {rules.map(rule => (
          <article key={rule.rule_id} className="qd-rule">
            <div className="qd-rule__head"><code>{rule.rule_id}</code><b title={rule.name}>{ruleTitle(rule)}</b>{rule.blocking ? <span className="qd-lock" title={`blocking · ${rule.waiver_policy}`}><Icon name="lock" size={12} />blocking</span> : null}</div>
            <p>{rule.description || '—'}</p>
            <div className="qd-rule__meta"><span>dimensions <b title={rule.dimension}>{dimensionLabel(rule.dimension)}</b></span><span>scopes <b>{rule.scope}</b></span><span>weight <b>{rule.weight}</b></span><span>waiver <b>{rule.waiver_policy}</b></span></div>
          </article>
        ))}
      </div>
    </Drawer>
  );
}

export function QualityPage() {
  const {session} = useSession();
  const client = useQueryClient();
  const reportsQuery = useQuery(qualityQueries.reports(session));
  const readinessQuery = useQuery(qualityQueries.readiness(session));
  const reviewQuery = useQuery(qualityQueries.openReviews(session));
  const failure = failureOf(reportsQuery.error);
  const rows = reportsQuery.data?.items ?? [];
  const latest = latestPerRun(rows).slice(0, MAX_RUNS);
  const detailQueries = useQueries({queries: latest.map(row => qualityQueries.report(session, row.report_id))});
  const details = latest.map((row, index) => ({row, name: runName(row, readinessQuery.data), report: detailQueries[index]?.data})).filter((item): item is {row: ReportRow; name: string; report: QualityReportDetail} => Boolean(item.report));
  const loading = reportsQuery.isPending || detailQueries.some(query => query.isPending);
  const bundle = readinessQuery.data?.bundle;
  const rules = bundle?.rules?.length ? bundle.rules : (details[0]?.report.bundle?.rules ?? []);
  const thresholds = bundle?.thresholds ?? details[0]?.report.thresholds ?? {fail_below_bp: 8000, pass_from_bp: 9500};
  const bundleId = bundle?.bundle_id ?? details[0]?.report.bundle?.id;
  const matrix = ruleMatrix(rules, details.map(item => ({name: item.name, report: item.report})));
  const totals = ruleTotals(matrix);
  const reports = details.map(item => item.report);
  const processors = processorTotals(reports);
  const pending = crossSourcePending(reports);
  const dimensions = details.map(item => dimensionAverages(item.report));
  const dimensionKeys = [...new Set(dimensions.flatMap(item => Object.keys(item)))];
  const open = reviewQuery.data?.counts.OPEN ?? reviewQuery.data?.total ?? 0;
  const [drawer, setDrawer] = useState(false);
  const history = usePaged([...rows].sort((a, b) => b.evaluated_at.localeCompare(a.evaluated_at)), 10);
  const nameOf = (row: (typeof rows)[number]) => details.find(item => item.row.root_run_id === row.root_run_id)?.name ?? row.run_id.slice(0, 8);

  return (
    <div className="en qd">
      <PageHeader title="Quality Dashboard" description="Quality review results for each source"
        actions={open > 0 ? <Link className="dp-btn dp-btn--sm" to="/quality/review"><Icon name="scan" size={13} />{fmt(open)} results pending review</Link> : undefined}
        live={<LiveIndicator updatedAt={reportsQuery.dataUpdatedAt} refreshing={reportsQuery.isFetching} onRefresh={() => void client.invalidateQueries({queryKey: ['quality', 'dashboard']})} />}
      />

      {failure ? <section className="en-card en-pad"><NotConfiguredState title={failure.kind === 'forbidden' ? 'Not authorized to view quality reports' : failure.kind === 'error' ? 'Could not load quality reports' : 'Quality review is not enabled'} code={failure.code} /><button type="button" className="dp-btn" onClick={() => void reportsQuery.refetch()}>Retry</button></section> : null}
      {loading && !failure ? <div className="en-skel" aria-hidden="true"><div className="dp-skeleton" style={{height: 180}} /><div className="dp-skeleton" style={{height: 420}} /></div> : null}

      {reportsQuery.isSuccess && rows.length === 0 ? (
        <section className="en-card qd-empty"><Icon name="gauge" size={26} /><b>No reports yet</b><span>Run quality review in Stage Orchestration.</span>
          <Link className="dp-btn dp-btn--primary" to="/pipeline/stages">Open Stage Orchestration<Icon name="arrow" size={14} /></Link></section>
      ) : null}

      {details.length ? (
        <>
          <div className="qd-runs">{details.map(({row, name, report}) => {
            const g = gauge(report.content_score_bp ?? 0, thresholds.fail_below_bp, thresholds.pass_from_bp);
            const tone = GATE_META[report.gate]?.tone ?? 'neutral';
            const gates = GATES.map(gate => ({gate, n: report.document_gates[gate] ?? 0})).filter(item => item.n > 0);
            return (
              <section key={row.report_id} className="en-card qd-run" aria-label={`Quality ${name}`}>
                <div className="qd-run__main">
                  <span className="qd-run__name"><span className="pr-mono-tile" aria-hidden="true">{monogram(name)}</span><b>{name}</b></span>
                  <GateBadge gate={report.gate} />
                  <div className="qd-run__meta"><span className={`qd-complete qd-complete--${report.completeness === 'COMPLETE' ? 'ok' : 'part'}`}><span aria-hidden="true" /><b>{report.completeness === 'COMPLETE' ? 'Published in full' : 'Published partially'}</b></span><span>{when(report.evaluated_at)}</span></div>
                  <span className="qd-lbl">Across {unitsText(report)}</span>
                  <span className="qd-stack">{gates.map(item => <span key={item.gate} className={`qd-seg qd-seg--${GATE_META[item.gate]!.tone}`} style={{flexGrow: item.n}} title={`${statusLabel(item.gate)}: ${item.n}`} />)}</span>
                  <span className="qd-legend">{gates.map(item => <span key={item.gate}><span className={`qd-sq qd-sq--${GATE_META[item.gate]!.tone}`} aria-hidden="true" />{statusLabel(item.gate)} <b>{fmt(item.n)}</b></span>)}</span>
                  <div className="qd-run__links"><Link to={`/quality/reports/${encodeURIComponent(report.report_id)}`}>View report</Link>{report.manifest_id ? <Link to={`/catalog/manifests/${encodeURIComponent(report.manifest_id)}`}>View manifest</Link> : null}</div>
                </div>
                <div className="qd-gauge" role="img" aria-label={`Score ${pct(report.content_score_bp)}, threshold ${g.ticks[0]!.label} and ${g.ticks[1]!.label}`}>
                  <svg viewBox="0 0 180 112" width="188" height="117" aria-hidden="true">
                    <path d="M 20 90 A 70 70 0 0 1 160 90" fill="none" stroke="var(--color-neutral-border)" strokeWidth="12" strokeLinecap="round" />
                    <path d={g.arc} fill="none" stroke={`var(--color-${tone}-fg)`} strokeWidth="12" strokeLinecap="round" />
                    {g.ticks.map(tick => <g key={tick.label}><line x1={tick.x1} y1={tick.y1} x2={tick.x2} y2={tick.y2} stroke="var(--color-text-secondary)" strokeWidth="1.5" /><text x={tick.tx} y={tick.ty} fontSize="9" textAnchor="middle" fill="var(--color-text-tertiary)">{tick.label}</text></g>)}
                  </svg>
                  <span>{pct(report.content_score_bp)}</span><span>quality score</span>
                </div>
              </section>
            );
          })}</div>

          {rules.length ? (
            <section className="en-card" aria-label="Results by rule"><div className="en-card__head"><h2>Results by rule</h2></div>
              <div className="qd-matrix__legend"><span>{RULE_STATUSES.map(status => <span key={status.key}><span className="qd-sq" style={{background: status.color}} aria-hidden="true" />{status.label} <b>{fmt(totals[status.key] ?? 0)}</b></span>)}</span><span><Icon name="lock" size={12} />Required rules</span></div>
              <div className="en-scroll"><div className="qd-matrix" role="table">
                <div className="qd-mrow qd-mrow--head" role="row" style={{gridTemplateColumns: `minmax(240px, 1.6fr) 170px 22px repeat(${details.length}, minmax(180px, 1fr))`}}><span role="columnheader">Rule</span><span role="columnheader">Dimension</span><span role="columnheader"><span className="dp-sr-only">Blocking</span></span> {details.map(item => <span role="columnheader" key={item.row.report_id}>{item.name}</span>)}</div>
                {matrix.map(row => (
                  <div key={row.rule.rule_id} className="qd-mrow" role="row" style={{gridTemplateColumns: `minmax(240px, 1.6fr) 170px 22px repeat(${details.length}, minmax(180px, 1fr))`}}>
                    <span role="cell" className="qd-mrule" title={row.rule.description || row.rule.name}><span>{ruleTitle(row.rule)}</span></span><span role="cell" className="qd-dim" title={row.rule.dimension}>{dimensionLabel(row.rule.dimension)}</span>
                    <span role="cell" title={row.rule.blocking ? 'Required rules' : undefined}>{row.rule.blocking ? <Icon name="lock" size={13} /> : null}</span>
                    {row.cells.map((cell, index) => (
                      <div key={index} role="cell" className="qd-cell" title={cell.tip} aria-label={cell.tip}>
                        <span className="qd-cell__bar">{RULE_STATUSES.filter(status => cell.counts[status.key]).map(status => <span key={status.key} style={{flexGrow: cell.counts[status.key], background: status.color}} />)}</span>
                        <span>{cell.text}</span>
                      </div>
                    ))}
                  </div>
                ))}
              </div></div></section>
          ) : null}

          <div className="qd-mid">
            {dimensionKeys.length ? (
              <section className="en-card" aria-label="Score by dimension"><div className="en-card__head"><h2>Score by dimension</h2><span>out of 100</span></div>
                <div className="qd-dims"><div className="qd-dims__legend">{details.map((item, index) => <span key={item.row.report_id}><span className={`qd-sq qd-sq--bar${index % 2}`} aria-hidden="true" />{item.name}</span>)}</div>
                  {dimensionKeys.map(key => (
                    <div key={key} className="qd-dim-row"><span title={key}>{dimensionLabel(key)}</span><div>{dimensions.map((item, index) => item[key] == null ? null : (
                      <span key={index} className="qd-dbar"><span className="sg-bar__track"><span className={`qd-fill qd-fill--${index % 2}`} style={{width: `${Math.min(100, item[key]! / 100)}%`}} /></span><span>{Math.round(item[key]! / 100)}</span></span>
                    ))}</div></div>
                  ))}</div></section>
            ) : null}
            <div className="qd-side">
              <section className="en-card" aria-label="Results by producer"><div className="en-card__head"><h2>Results produced by</h2></div>
                {processors.length ? <div className="qd-proc"><span className="qd-stack">{processors.map((item, index) => <span key={item.key} className={`qd-seg qd-seg--p${index % 3}`} style={{flexGrow: item.n}} title={`${processorName(item.key)}: ${item.n}`} />)}</span>
                  <span className="qd-legend">{processors.map((item, index) => <span key={item.key}><span className={`qd-sq qd-sq--p${index % 3}`} aria-hidden="true" />{processorName(item.key)} <b>{fmt(item.n)}</b></span>)}</span></div> : <div className="en-pad"><span className="pr-muted">No data yet</span></div>}
                </section>
              <section className="en-card qd-pend"><span>{fmt(pending)}</span><div><b>Waiting for another source</b><span className="pr-muted">Will be published at the next quality review.</span></div></section>
            </div>
          </div>
        </>
      ) : null}

      {rows.length ? (
        <div className="qd-bottom">
          <section className="en-card" aria-label="Report history"><div className="en-card__head"><h2>Review history</h2></div>
            <div className="en-scroll"><div className="qd-hist">
              <div className="qd-hrow qd-hrow--head"><span>Source</span><span>Results</span><span>Score</span><span>Version</span><span>Publishing</span><span>At</span></div>
              {history.items.map(row => (
                <Link key={row.report_id} to={`/quality/reports/${encodeURIComponent(row.report_id)}`} className="qd-hrow"><span>{nameOf(row)}</span><span><GateBadge gate={row.gate} small /></span><span>{pct(row.content_score_bp)}</span>
                  <span>{row.manifest_version != null ? `v${row.manifest_version}` : '—'}</span><span>{row.completeness ? statusLabel(row.completeness) : '—'}</span><span>{when(row.evaluated_at)}</span></Link>
              ))}
            </div></div><Pager {...history.pager} noun="reviews" /></section>
          <section className="en-card qd-bundle" aria-label="Rule set"><div className="en-card__head"><h2>Rule set</h2></div>
            <div className="qd-bundle__body">
              {bundleId ? null : <span className="pr-muted">Rule bundle unavailable</span>}
              <span>Pass from <b>{pct(thresholds.pass_from_bp)}</b> · fail below <b>{pct(thresholds.fail_below_bp)}</b></span>
              <button type="button" className="dp-btn dp-btn--sm" disabled={!rules.length} onClick={() => setDrawer(true)}>View {rules.length} rules<Icon name="arrow" size={13} /></button>
            </div></section>
        </div>
      ) : null}
      <RulesDrawer rules={rules} open={drawer} onClose={() => setDrawer(false)} />
    </div>
  );
}
