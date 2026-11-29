import {useQuery, useQueryClient} from '@tanstack/react-query';
import {Drawer} from 'antd';
import {useState} from 'react';
import {Link, useParams} from 'react-router-dom';
import {Icon} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {LiveIndicator, PageHeader} from '../../../shared/ui/PageHeader';
import {useSession} from '../../../shared/api/SessionProvider';
import {dimensionLabel, GATE_META, ruleTitle} from '../dashboard/qualityModel';
import {failureOf} from '../../../shared/api/failure';
import {
  filterUnits, fmt, GATE_FILTERS, measureText, pct, reportQueries, runRuleCount, semanticTotal, sortUnits, STATUS_META, SUMMARY_COLUMNS, summaryRows, unitKindLabel, unitName, when,
  type QualityReport, type QualityUnit, type RuleOutcome,
} from './reportModel';
import '../../../shared/styles/controls.css';
import '../../../shared/styles/processingRuns.css';
import '../../../shared/styles/entities.css';
import '../../../shared/styles/quality.css';
import '../../../shared/styles/semantics.css';
import './report.css';

function GateBadge({gate, small}: {gate: string; small?: boolean}) {
  const meta = GATE_META[gate] ?? {tone: 'neutral', glyph: 'x' as const};
  return <span className={`qd-gate qd-gate--${meta.tone}${small ? ' is-small' : ''}`} title="gate"><Icon name={meta.glyph} size={small ? 11 : 15} />{gate}</span>;
}

function StatusBadge({status}: {status: string}) {
  const meta = STATUS_META[status] ?? STATUS_META.ERROR!;
  return <span className={`qr-st qr-st--${meta.tone}`} title={meta.label}><Icon name={meta.icon} size={11} />{meta.label}</span>;
}

function RuleRow({outcome, open, onToggle}: {outcome: RuleOutcome; open: boolean; onToggle: () => void}) {
  const measures = Object.entries(outcome.measures);
  return (
    <div className="qr-rule">
      <div role="button" tabIndex={0} aria-expanded={open} className="qr-rule__row" onClick={onToggle} onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); onToggle(); } }}>
        <span className={`qr-chev${open ? ' is-open' : ''}`}><Icon name="chevRight" size={13} /></span><StatusBadge status={outcome.status} />
        <span className="qr-rule__name"><span><code>{outcome.rule_id}</code><b title={outcome.name}>{ruleTitle(outcome)}</b></span><span>{outcome.message || '—'}</span></span>
        <span className="qr-rule__ev">expected <b>{fmt(outcome.expected)}</b> · valid <b>{fmt(outcome.valid)}</b></span>
        <span>{pct(outcome.score_bp)}</span><span title="evidence">{outcome.evidence_count} ev</span><span title="failures">{outcome.failure_count} lỗi</span>
        <span title={outcome.blocking ? `blocking · ${outcome.waiver_policy}` : outcome.waiver_policy}>{outcome.blocking ? <Icon name="lock" size={13} /> : null}</span>
      </div>
      {open ? (
        <div className="qr-rule__body">
          <div><span className="qd-lbl">measures</span>{measures.length ? <dl className="qr-kv">{measures.map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{measureText(value)}</dd></div>)}</dl> : <span className="pr-muted">Không có</span>}
            <span className="qr-tags"><span title={outcome.dimension}>khía cạnh {dimensionLabel(outcome.dimension)}</span><span>waiver {outcome.waiver_policy || '—'}</span><span>blocking {outcome.blocking ? 'có' : 'không'}</span></span></div>
          <div><span className="qd-lbl">failures ({outcome.failure_count})</span>
            {outcome.failures.map((failure, index) => <div key={index} className="qr-fail"><Icon name="x" size={12} /><span>{failure}</span></div>)}
            {outcome.failure_count === 0 ? <span className="pr-muted">Không có failure.</span> : null}
            {outcome.failure_count > outcome.failures.length ? <span className="pr-muted">Hiển thị {outcome.failures.length}/{outcome.failure_count} failure.</span> : null}
            {outcome.proof ? <span className="qr-proof">proof <IdChip value={outcome.proof} /></span> : null}</div>
        </div>
      ) : null}
    </div>
  );
}

function UnitDrawer({report, unit, onClose}: {report: QualityReport; unit: QualityUnit | null; onClose: () => void}) {
  const {session} = useSession();
  const query = useQuery({...reportQueries.unit(session, report.report_id, unit?.asset_id ?? ''), enabled: Boolean(unit)});
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  const dims = Object.entries(unit?.dimension_scores ?? {});
  return (
    <Drawer open={Boolean(unit)} onClose={onClose} size={720} destroyOnHidden
      title={unit ? <div className="qd-dtitle"><span>Kết quả rule của đơn vị</span><b>{unitName(unit)}</b><span className="qr-dsub"><GateBadge gate={unit.gate} small /><b>{pct(unit.score_bp)}</b></span></div> : null}>
      {unit ? (
        <div className="qr-drawer" role="dialog" aria-label="Kết quả rule của đơn vị">
          {dims.length ? <div><span className="qd-lbl">Điểm theo khía cạnh</span>{dims.map(([key, value]) => <div key={key} className="qr-dim"><span title={key}>{dimensionLabel(key)}</span><span className="sg-bar__track"><span style={{width: `${Math.min(100, value / 100)}%`}} /></span><b>{Math.round(value / 100)}</b></div>)}</div> : null}
          {query.isPending ? <div className="dp-skeleton" style={{height: 160}} /> : null}
          {query.error ? <NotConfiguredState title="Không tải được kết quả rule" code={failureOf(query.error)?.code ?? 'ERROR'} /> : null}
          {query.data ? <div>{query.data.results.map(outcome => <RuleRow key={outcome.rule_id} outcome={outcome} open={Boolean(expanded[outcome.rule_id])} onToggle={() => setExpanded({...expanded, [outcome.rule_id]: !expanded[outcome.rule_id]})} />)}
            {query.data.results.length === 0 ? <span className="pr-muted">Không có kết quả rule cho đơn vị này.</span> : null}</div> : null}
        </div>
      ) : null}
    </Drawer>
  );
}

type Tab = 'units' | 'run' | 'sum';

export function QualityReportPage() {
  const {reportId = ''} = useParams();
  const {session} = useSession();
  const client = useQueryClient();
  const reportQuery = useQuery(reportQueries.report(session, reportId));
  const readinessQuery = useQuery(reportQueries.readiness(session));
  const report = reportQuery.data;
  const failure = failureOf(reportQuery.error);
  const [tab, setTab] = useState<Tab>('units');
  const [gate, setGate] = useState('');
  const [picked, setPicked] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  const toggle = (key: string) => setExpanded({...expanded, [key]: !expanded[key]});
  const units = report ? sortUnits(filterUnits(report.documents, gate)) : [];
  const picking = report?.documents.find(unit => unit.asset_id === picked) ?? null;
  const named = report ? readinessQuery.data?.items.find(item => item.run_id === report.run_id || item.root_run_id === report.root_run_id) : undefined;
  const name = report ? (named?.source_display_name ?? `Run ${report.run_id.slice(0, 8)}`) : '';
  const fail = report?.thresholds?.fail_below_bp ?? 8000;
  const pass = report?.thresholds?.pass_from_bp ?? 9500;
  const tabs: [Tab, string, number][] = report ? [['units', 'Đơn vị', report.documents.length], ['run', 'Rule cấp run', runRuleCount(report)], ['sum', 'Tổng hợp rule', report.bundle?.rules.length ?? Object.keys(report.rule_summary).length]] : [];

  return (
    <div className="en qr">
      <PageHeader
        overline="L5-M05 · Data Quality & Review" title={report ? `Báo cáo chất lượng · ${name}` : 'Báo cáo chất lượng'} description={report ? undefined : 'Kết quả chấm chi tiết của một báo cáo M08.'}
        live={<LiveIndicator updatedAt={reportQuery.dataUpdatedAt} refreshing={reportQuery.isFetching} onRefresh={() => void client.invalidateQueries({queryKey: ['quality', 'report']})} />}
      />
      {failure ? <section className="en-card en-pad"><NotConfiguredState title={failure.kind === 'forbidden' ? 'Không có quyền xem báo cáo' : failure.kind === 'error' ? 'Không tải được báo cáo' : 'Quality Review (M08) chưa bật'} code={failure.code} /><Link className="dp-btn" to="/quality">Về Quality Dashboard</Link></section> : null}
      {reportQuery.isPending ? <div className="en-skel" aria-hidden="true"><div className="dp-skeleton" style={{height: 90}} /><div className="dp-skeleton" style={{height: 420}} /></div> : null}

      {report ? (
        <>
          <section className="en-card qr-head" aria-label="Tóm tắt báo cáo">
            <div className="qr-head__top"><span className="qr-head__id">Mã báo cáo <IdChip value={report.report_id} /></span><GateBadge gate={report.gate} /></div>
            <div className="qr-head__meta">
              <span title="run_score_bp">Điểm run <b>{pct(report.run_score_bp)}</b></span><span title="mean_score_bp">Điểm TB đơn vị <b>{pct(report.mean_score_bp)}</b></span><span title="evaluated_at">Chấm lúc <b>{when(report.evaluated_at)}</b></span>
              {report.policy_id ? <span title="policy_id">Policy <b>{report.policy_id}</b></span> : null}{report.reason_code ? <span title="reason_code">Lý do <b>{report.reason_code}</b></span> : null}
              <span style={{flex: 1}} />
              {report.manifest_id ? <Link to={`/catalog/manifests/${encodeURIComponent(report.manifest_id)}`}>Manifest{report.manifest_version != null ? ` v${report.manifest_version}` : ''} →</Link> : null}
              <Link to={`/pipeline/runs/${encodeURIComponent(report.run_id)}`}>Run →</Link>
            </div>
          </section>

          {report.input ? (
            <section className="en-card" aria-label="Đầu vào đã chấm"><div className="en-card__title">Đầu vào đã chấm · input</div>
              <div className="qr-input">
                {report.input.output_set_checksum ? <div><span title="output_set_checksum">Checksum bộ output</span><IdChip value={report.input.output_set_checksum} /></div> : null}
                <div className="qr-input__nums">{([['documents', report.input.documents], ['other_assets', report.input.other_assets], ['record_collections', report.input.record_collections], ['records', report.input.records], ['semantic_results', report.input.semantic_results]] as [string, number | undefined][]).filter(([, v]) => v != null).map(([key, value]) => <div key={key}><b>{fmt(value)}</b><span>{key}</span></div>)}</div>
                {report.input.embedding_sets.length ? <div className="qr-input__sets">{report.input.embedding_sets.map(set => <div key={set.embedding_set_id}><b>{set.kind}</b><span>{set.execution_kind}</span><span>dim {set.dimension || '—'} · {fmt(set.vector_count)} vector</span></div>)}</div> : null}
              </div></section>
          ) : null}
          {Object.keys(report.manifest_stats).length ? (
            <section className="en-card" aria-label="Manifest stats"><div className="en-card__title">Manifest · manifest_stats</div>
              <div className="qr-stats">{Object.entries(report.manifest_stats).map(([key, value]) => <span key={key}><b>{fmt(value)}</b><span>{key}</span></span>)}</div></section>
          ) : null}

          <div role="tablist" aria-label="Báo cáo" className="qr-tabs">{tabs.map(([key, label, n]) => <button key={key} type="button" role="tab" aria-selected={tab === key} onClick={() => setTab(key)}>{label}<span>{n}</span></button>)}</div>

          {tab === 'units' ? (
            <section className="en-card" aria-label="Đơn vị">
              <div className="en-toolbar"><select className="sm-select" aria-label="Lọc gate" value={gate} onChange={event => setGate(event.target.value)}>{GATE_FILTERS.map(value => <option key={value} value={value}>{value || 'Mọi gate'}</option>)}</select>
                <span style={{flex: 1}} /><span className="pr-muted">Hiển thị {units.length} / {report.documents.length} đơn vị</span></div>
              <div className="en-scroll"><div className="qr-units">
                <div className="qr-urow qr-urow--head"><span>Đơn vị</span><span>Loại</span><span>Gate</span><span>Điểm</span><span>Rule không đạt</span><span>Lý do</span><span>Chunk</span><span>Semantic</span><span>Chờ chéo</span></div>
                {units.map(unit => (
                  <div key={unit.asset_id} role="button" tabIndex={0} className="qr-urow" onClick={() => setPicked(unit.asset_id)} onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); setPicked(unit.asset_id); } }}>
                    <span className="qr-ellip" title={unitName(unit)}>{unitName(unit)}</span><span className="qr-mono">{unitKindLabel(unit)}</span><span><GateBadge gate={unit.gate} small /></span>
                    <span className="qr-score" title={`score_bp ${unit.score_bp} · vạch tại ${fail / 100}% và ${pass / 100}%`}><span className="qr-score__track"><span style={{width: `${Math.min(100, unit.score_bp / 100)}%`}} className={`qr-score__fill qr-score__fill--${GATE_META[unit.gate]?.tone ?? 'neutral'}`} /><span aria-hidden="true" style={{left: `${fail / 100}%`}} /><span aria-hidden="true" style={{left: `${pass / 100}%`}} /></span><span>{pct(unit.score_bp)}</span></span>
                    <span className="qr-fr">{unit.failed_rules.map(rule => <span key={rule}>{rule}</span>)}</span>
                    <span className="qr-mono qr-wrap" title={unit.reasons.join(', ')}>{unit.reasons.join(', ') || '—'}</span><span>{fmt(unit.chunks)}</span><span>{fmt(semanticTotal(unit))}</span><span className={unit.cross_source_pending ? 'qr-warn' : undefined}>{fmt(unit.cross_source_pending ?? 0)}</span>
                  </div>
                ))}
                {units.length === 0 ? <div className="qr-empty">Không có đơn vị nào khớp</div> : null}
              </div></div></section>
          ) : null}

          {tab === 'run' ? (
            <div className="qr-runrules">
              <section className="en-card" aria-label="Rule cấp run"><div className="en-card__title">Rule cấp run</div>
                {report.run_rules.map(outcome => <RuleRow key={outcome.rule_id} outcome={outcome} open={Boolean(expanded[`run:${outcome.rule_id}`])} onToggle={() => toggle(`run:${outcome.rule_id}`)} />)}
                {report.run_rules.length === 0 ? <div className="qr-empty">Không có rule cấp run</div> : null}</section>
              <section className="en-card" aria-label="Rule cấp biên nhận"><div className="en-card__title">Rule cấp biên nhận</div>
                {report.receipt_rules.map(outcome => <RuleRow key={outcome.rule_id} outcome={outcome} open={Boolean(expanded[`rc:${outcome.rule_id}`])} onToggle={() => toggle(`rc:${outcome.rule_id}`)} />)}
                {report.receipt_rules.length === 0 ? <div className="qr-empty">Không có rule biên nhận</div> : null}</section>
            </div>
          ) : null}

          {tab === 'sum' ? (
            <section className="en-card" aria-label="Tổng hợp rule"><div className="en-scroll"><div className="qr-sum">
              <div className="qr-srow qr-srow--head"><span>Rule</span><span>Khía cạnh</span>{SUMMARY_COLUMNS.map(status => <span key={status}>{STATUS_META[status]!.label}</span>)}<span /></div>
              {summaryRows(report).map(row => (
                <div key={row.rule.rule_id} className="qr-srow"><span className="qr-sname" title={row.rule.description || row.rule.name}><code>{row.rule.rule_id}</code><span>{ruleTitle(row.rule)}</span></span><span className="qr-dimname" title={row.rule.dimension}>{dimensionLabel(row.rule.dimension)}</span>
                  {row.counts.map((n, index) => <span key={index} className={n ? `qr-n qr-n--${STATUS_META[SUMMARY_COLUMNS[index]!]!.tone}` : 'qr-n qr-n--zero'}>{n}</span>)}
                  <span className="qd-cell__bar">{row.segs.map(seg => <span key={seg.status} style={{flexGrow: seg.n, background: STATUS_META[seg.status]!.color}} />)}</span></div>
              ))}
              {summaryRows(report).length === 0 ? <div className="qr-empty">Báo cáo không kèm bundle rule</div> : null}
            </div></div></section>
          ) : null}

          <div role="note" className="pr-note pr-note--running"><Icon name="info" size={18} /><span>Quyết định duyệt mới chỉ được phát hành khi chạy lại M08 — manifest phiên bản kế tiếp.</span><Link className="dp-btn dp-btn--sm pr-push" to="/pipeline/stages">Chạy lại M08<Icon name="arrow" size={13} /></Link></div>
          <UnitDrawer report={report} unit={picking} onClose={() => setPicked(null)} />
        </>
      ) : null}
    </div>
  );
}
