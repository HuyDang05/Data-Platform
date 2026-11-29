import {useQueries, useQuery, useQueryClient} from '@tanstack/react-query';
import {Drawer} from 'antd';
import {useState} from 'react';
import {Link} from 'react-router-dom';
import {Icon} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {LiveIndicator, PageHeader} from '../../../shared/ui/PageHeader';
import {useSession} from '../../../shared/api/SessionProvider';
import {failureOf} from '../../../shared/api/failure';
import {
  crossSourcePending, dimensionAverages, dimensionLabel, fmt, gauge, GATE_META, GATES, latestPerRun, MAX_RUNS, monogram, pct, processorTotals, qualityQueries, RULE_STATUSES, ruleMatrix, ruleTitle, ruleTotals, runName, unitsText, when,
  type QualityReportDetail, type QualityRule, type ReportRow,
} from './qualityModel';
import '../../../shared/styles/processingRuns.css';
import '../../../shared/styles/entities.css';
import '../../../shared/styles/quality.css';

function GateBadge({gate, small}: {gate: string; small?: boolean}) {
  const meta = GATE_META[gate] ?? {tone: 'neutral', glyph: 'x' as const};
  return <span className={`qd-gate qd-gate--${meta.tone}${small ? ' is-small' : ''}`} title="gate"><Icon name={meta.glyph} size={small ? 11 : 15} />{gate}</span>;
}

function RulesDrawer({rules, open, onClose}: {rules: QualityRule[]; open: boolean; onClose: () => void}) {
  return (
    <Drawer open={open} onClose={onClose} size={640} destroyOnHidden title={<div className="qd-dtitle"><b>{rules.length} rule chất lượng</b><span>bundle · chỉ đọc</span></div>}>
      <div className="qd-rules" role="dialog" aria-label="Danh sách rule">
        {rules.map(rule => (
          <article key={rule.rule_id} className="qd-rule">
            <div className="qd-rule__head"><code>{rule.rule_id}</code><b title={rule.name}>{ruleTitle(rule)}</b>{rule.blocking ? <span className="qd-lock" title={`blocking · ${rule.waiver_policy}`}><Icon name="lock" size={12} />blocking</span> : null}</div>
            <p>{rule.description || '—'}</p>
            <div className="qd-rule__meta"><span>khía cạnh <b title={rule.dimension}>{dimensionLabel(rule.dimension)}</b></span><span>scope <b>{rule.scope}</b></span><span>weight <b>{rule.weight}</b></span><span>waiver <b>{rule.waiver_policy}</b></span></div>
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
  const bundleChecksum = bundle?.checksum ?? details[0]?.report.bundle?.checksum;
  const matrix = ruleMatrix(rules, details.map(item => ({name: item.name, report: item.report})));
  const totals = ruleTotals(matrix);
  const reports = details.map(item => item.report);
  const processors = processorTotals(reports);
  const processorSum = processors.reduce((t, item) => t + item.n, 0);
  const pending = crossSourcePending(reports);
  const dimensions = details.map(item => dimensionAverages(item.report));
  const dimensionKeys = [...new Set(dimensions.flatMap(item => Object.keys(item)))];
  const open = reviewQuery.data?.counts.OPEN ?? reviewQuery.data?.total ?? 0;
  const [drawer, setDrawer] = useState(false);

  return (
    <div className="en qd">
      <PageHeader
        overline="L5-M05 · Data Quality & Review" title="Quality Dashboard" description="Kết quả chấm các rule chất lượng của M08 theo từng run đã đánh giá."
        actions={open > 0 ? <Link className="dp-btn dp-btn--sm" to="/quality/review"><Icon name="scan" size={13} />{fmt(open)} kết quả chờ duyệt</Link> : undefined}
        live={<LiveIndicator updatedAt={reportsQuery.dataUpdatedAt} refreshing={reportsQuery.isFetching} onRefresh={() => void client.invalidateQueries({queryKey: ['quality', 'dashboard']})} />}
      />

      {failure ? <section className="en-card en-pad"><NotConfiguredState title={failure.kind === 'forbidden' ? 'Không có quyền xem báo cáo chất lượng' : failure.kind === 'error' ? 'Không tải được báo cáo chất lượng' : 'Quality Review (M08) chưa bật'} code={failure.code} /><button type="button" className="dp-btn" onClick={() => void reportsQuery.refetch()}>Thử lại</button></section> : null}
      {loading && !failure ? <div className="en-skel" aria-hidden="true"><div className="dp-skeleton" style={{height: 180}} /><div className="dp-skeleton" style={{height: 420}} /></div> : null}

      {reportsQuery.isSuccess && rows.length === 0 ? (
        <section className="en-card qd-empty"><Icon name="gauge" size={26} /><b>Chưa có báo cáo</b><span>Chưa có run nào được chấm. Mở cổng M08 tại Điều phối giai đoạn để chạy kiểm định chất lượng.</span>
          <Link className="dp-btn dp-btn--primary" to="/pipeline/stages">Mở Điều phối giai đoạn<Icon name="arrow" size={14} /></Link></section>
      ) : null}

      {details.length ? (
        <>
          <div className="qd-runs">{details.map(({row, name, report}) => {
            const g = gauge(report.content_score_bp ?? 0, thresholds.fail_below_bp, thresholds.pass_from_bp);
            const tone = GATE_META[report.gate]?.tone ?? 'neutral';
            const gates = GATES.map(gate => ({gate, n: report.document_gates[gate] ?? 0})).filter(item => item.n > 0);
            return (
              <section key={row.report_id} className="en-card qd-run" aria-label={`Run ${name}`}>
                <div className="qd-run__main">
                  <span className="qd-run__name"><span className="pr-mono-tile" aria-hidden="true">{monogram(name)}</span><b>{name}</b></span>
                  <GateBadge gate={report.gate} />
                  <div className="qd-run__meta"><span title="mean_score_bp">điểm TB <b>{pct(report.mean_score_bp)}</b></span><span className={`qd-complete qd-complete--${report.completeness === 'COMPLETE' ? 'ok' : 'part'}`}><span aria-hidden="true" /><b>{report.completeness ?? '—'}</b></span>{report.manifest_version != null ? <span>manifest <b>v{report.manifest_version}</b></span> : null}<span>{when(report.evaluated_at)}</span></div>
                  <span className="qd-lbl" title="document_gates">Kết quả theo đơn vị · {unitsText(report)}</span>
                  <span className="qd-stack">{gates.map(item => <span key={item.gate} className={`qd-seg qd-seg--${GATE_META[item.gate]!.tone}`} style={{flexGrow: item.n}} title={`${item.gate}: ${item.n}`} />)}</span>
                  <span className="qd-legend">{gates.map(item => <span key={item.gate}><span className={`qd-sq qd-sq--${GATE_META[item.gate]!.tone}`} aria-hidden="true" />{item.gate} <b>{fmt(item.n)}</b></span>)}</span>
                  <div className="qd-run__links"><Link to={`/quality/reports/${encodeURIComponent(report.report_id)}`}>Xem báo cáo</Link>{report.manifest_id ? <Link to={`/catalog/manifests/${encodeURIComponent(report.manifest_id)}`}>Xem manifest</Link> : null}</div>
                </div>
                <div className="qd-gauge" role="img" aria-label={`content_score ${pct(report.content_score_bp)}, ngưỡng ${g.ticks[0]!.label} và ${g.ticks[1]!.label}`}>
                  <svg viewBox="0 0 180 112" width="188" height="117" aria-hidden="true">
                    <path d="M 20 90 A 70 70 0 0 1 160 90" fill="none" stroke="var(--color-neutral-border)" strokeWidth="12" strokeLinecap="round" />
                    <path d={g.arc} fill="none" stroke={`var(--color-${tone}-fg)`} strokeWidth="12" strokeLinecap="round" />
                    {g.ticks.map(tick => <g key={tick.label}><line x1={tick.x1} y1={tick.y1} x2={tick.x2} y2={tick.y2} stroke="var(--color-text-secondary)" strokeWidth="1.5" /><text x={tick.tx} y={tick.ty} fontSize="9" textAnchor="middle" fill="var(--color-text-tertiary)">{tick.label}</text></g>)}
                  </svg>
                  <span>{pct(report.content_score_bp)}</span><span title={`content_score_bp ${fmt(report.content_score_bp)}`}>điểm nội dung</span>
                </div>
              </section>
            );
          })}</div>

          {rules.length ? (
            <section className="en-card" aria-label="Ma trận rule"><div className="en-card__head"><h2>Ma trận rule</h2><span>{rules.length} rule × {details.length} run · rê chuột vào ô để xem số đơn vị theo trạng thái</span></div>
              <div className="qd-matrix__legend"><span>{RULE_STATUSES.map(status => <span key={status.key}><span className="qd-sq" style={{background: status.color}} aria-hidden="true" />{status.label} <b>{fmt(totals[status.key] ?? 0)}</b></span>)}</span><span><Icon name="lock" size={12} />rule blocking / never-waive</span></div>
              <div className="en-scroll"><div className="qd-matrix" role="table">
                <div className="qd-mrow qd-mrow--head" role="row" style={{gridTemplateColumns: `minmax(240px, 1.6fr) 170px 22px repeat(${details.length}, minmax(180px, 1fr))`}}><span role="columnheader">Rule</span><span role="columnheader">Khía cạnh</span><span role="columnheader"><span className="dp-sr-only">Chặn</span></span> {details.map(item => <span role="columnheader" key={item.row.report_id}>{item.name}</span>)}</div>
                {matrix.map(row => (
                  <div key={row.rule.rule_id} className="qd-mrow" role="row" style={{gridTemplateColumns: `minmax(240px, 1.6fr) 170px 22px repeat(${details.length}, minmax(180px, 1fr))`}}>
                    <span role="cell" className="qd-mrule" title={row.rule.description || row.rule.name}><span>{ruleTitle(row.rule)}</span><code>{row.rule.rule_id} · {row.rule.name}</code></span><span role="cell" className="qd-dim" title={row.rule.dimension}>{dimensionLabel(row.rule.dimension)}</span>
                    <span role="cell" title={row.rule.blocking ? `blocking · ${row.rule.waiver_policy}` : row.rule.waiver_policy}>{row.rule.blocking ? <Icon name="lock" size={13} /> : null}</span>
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
              <section className="en-card" aria-label="Điểm theo khía cạnh"><div className="en-card__head"><h2>Điểm theo khía cạnh</h2><span>điểm trung bình · thang 100</span></div>
                <div className="qd-dims"><div className="qd-dims__legend">{details.map((item, index) => <span key={item.row.report_id}><span className={`qd-sq qd-sq--bar${index % 2}`} aria-hidden="true" />{item.name}</span>)}</div>
                  {dimensionKeys.map(key => (
                    <div key={key} className="qd-dim-row"><span title={key}>{dimensionLabel(key)}</span><div>{dimensions.map((item, index) => item[key] == null ? null : (
                      <span key={index} className="qd-dbar"><span className="sg-bar__track"><span className={`qd-fill qd-fill--${index % 2}`} style={{width: `${Math.min(100, item[key]! / 100)}%`}} /></span><span>{Math.round(item[key]! / 100)}</span></span>
                    ))}</div></div>
                  ))}</div></section>
            ) : null}
            <div className="qd-side">
              <section className="en-card" aria-label="Kết quả theo nguồn xử lý"><div className="en-card__head"><h2>Kết quả theo nguồn xử lý</h2><span>rule / model</span></div>
                {processors.length ? <div className="qd-proc"><span className="qd-stack">{processors.map((item, index) => <span key={item.key} className={`qd-seg qd-seg--p${index % 3}`} style={{flexGrow: item.n}} title={`${item.key}: ${item.n}`} />)}</span>
                  <span className="qd-legend">{processors.map((item, index) => <span key={item.key}><span className={`qd-sq qd-sq--p${index % 3}`} aria-hidden="true" />{item.key} <b>{fmt(item.n)}</b></span>)}</span></div> : <div className="en-pad"><span className="pr-muted">Chưa có kết quả M06 nào được chấm</span></div>}
                {processorSum ? <span className="qd-note">Tổng {fmt(processorSum)} kết quả</span> : null}</section>
              <section className="en-card qd-pend"><span>{fmt(pending)}</span><div><b title="cross_source_pending">Chờ liên kết chéo nguồn</b><span className="pr-muted">Kết quả cần run của nguồn còn lại được publish trước.</span></div></section>
            </div>
          </div>
        </>
      ) : null}

      {rows.length ? (
        <div className="qd-bottom">
          <section className="en-card" aria-label="Lịch sử báo cáo"><div className="en-card__head"><h2>Lịch sử báo cáo</h2><span>reports</span></div>
            <div className="en-scroll"><div className="qd-hist">
              <div className="qd-hrow qd-hrow--head"><span>report_id</span><span>Run</span><span>Gate</span><span>Điểm</span><span>Manifest</span><span>Completeness</span><span>reason_code</span><span>Lúc</span></div>
              {[...rows].sort((a, b) => b.evaluated_at.localeCompare(a.evaluated_at)).slice(0, 30).map(row => (
                <div key={row.report_id} className="qd-hrow"><IdChip value={row.report_id} /><IdChip value={row.run_id} /><span><GateBadge gate={row.gate} small /></span><span>{pct(row.content_score_bp)}</span>
                  <span>{row.manifest_version != null ? `v${row.manifest_version}` : '—'}</span><span>{row.completeness ?? '—'}</span><span className="qd-mono">{row.reason_code ?? '—'}</span><span>{when(row.evaluated_at)}</span></div>
              ))}
            </div></div></section>
          <section className="en-card qd-bundle" aria-label="Bundle"><div className="en-card__head"><h2>Bundle</h2></div>
            <div className="qd-bundle__body">
              {bundleId ? <span>bundle_id <b>{bundleId}</b></span> : <span className="pr-muted">Chưa đọc được bundle</span>}
              {bundleChecksum ? <span>checksum <IdChip value={bundleChecksum} /></span> : null}
              <span>Ngưỡng: <code>fail_below {pct(thresholds.fail_below_bp)}</code> · <code>pass_from {pct(thresholds.pass_from_bp)}</code></span>
              <button type="button" className="dp-btn dp-btn--sm" disabled={!rules.length} onClick={() => setDrawer(true)}>Xem {rules.length} rule<Icon name="arrow" size={13} /></button>
            </div></section>
        </div>
      ) : null}
      <RulesDrawer rules={rules} open={drawer} onClose={() => setDrawer(false)} />
    </div>
  );
}
