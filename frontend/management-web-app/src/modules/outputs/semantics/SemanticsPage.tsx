import {keepPreviousData, useQuery, useQueryClient} from '@tanstack/react-query';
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
  artifactKindLabel, DISP_CLASS, DISP_LABEL, DISPOSITIONS, donutGradient, fmt, heatmap, isFiltered, isObject, isRuleOnly, KIND_ORDER, NO_FILTERS, PAGE_SIZE, processorsOf, rangeText, scoreText,
  readableValue, semanticKeyLabel, semanticQueries, subjectText, TIER_LABEL, tierSlices, timeText, topKeys, valueText, type ArtifactFilters, type SemanticArtifact,
} from './semanticsModel';
import '../../../shared/styles/controls.css';
import '../../../shared/styles/processingRuns.css';
import '../../../shared/styles/entities.css';
import '../../../shared/styles/semantics.css';

function Disp({value}: {value: string}) {
  return <span className={`sm-disp sm-disp--${DISP_CLASS[value] ?? 'neutral'}`} title={value}><span aria-hidden="true" />{DISP_LABEL[value] ?? value}</span>;
}

function EvidenceRows({artifact}: {artifact: SemanticArtifact}) {
  return <>{artifact.evidence.map((item, index) => (
    <div key={`${item.object_id}-${index}`} className="sm-ev">
      <span>{item.owner ?? '—'}</span><span>{item.kind ?? '—'}</span>{item.object_id ? <IdChip value={item.object_id} /> : <span>—</span>}
      <span style={{flex: 1}} /><span className={item.support_role === 'CONTRADICTING' ? 'sm-ev--bad' : undefined}>{item.support_role ?? '—'}</span>
    </div>
  ))}</>;
}

function ArtifactDrawer({artifact, onClose}: {artifact: SemanticArtifact | null; onClose: () => void}) {
  const object = artifact && isObject(artifact.value) && !(Object.keys(artifact.value).length === 1 && 'value' in artifact.value && !isObject(artifact.value.value));
  const details: [string, string][] = artifact ? [
    ['semantic_key', artifact.semantic_key], ['score_bp', artifact.score_bp == null ? '—' : String(artifact.score_bp)], ['processors', processorsOf(artifact).join(' + ')],
    ['calibration_state', artifact.calibration_state ?? '—'], ['version', `v${artifact.version}`], ['created_at', artifact.created_at ? new Date(artifact.created_at).toLocaleString('vi-VN') : '—'],
    ...Object.entries(artifact.details).map(([key, value]) => [key, typeof value === 'string' ? value : JSON.stringify(value)] as [string, string]),
  ] : [];
  return (
    <Drawer open={Boolean(artifact)} onClose={onClose} size={560} destroyOnHidden
      title={artifact ? <div className="sm-dtitle"><span>{artifactKindLabel(artifact.kind)}</span><b>{semanticKeyLabel(artifact.semantic_key)}</b><span className="sm-dsub"><Disp value={artifact.disposition} />chủ thể <code>{subjectText(artifact)}</code><code>{artifact.semantic_key}</code></span></div> : null}>
      {artifact ? (
        <div className="sm-drawer" role="dialog" aria-label="Chi tiết kết quả">
          <div><span className="sm-lbl">Giá trị</span><div className="sm-text">{readableValue(artifact.semantic_key, artifact.value)}</div>
            {object ? <details className="sm-raw"><summary>Giá trị gốc (JSON)</summary><pre>{JSON.stringify(artifact.value, null, 2)}</pre></details> : null}</div>
          <div><span className="sm-lbl">Chi tiết</span><dl className="sm-kv">{details.map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}</dl></div>
          {artifact.linked_entity?.object_id ? <div><span className="sm-lbl">linked_entity</span><Link to={`/outputs/entities/${encodeURIComponent(artifact.linked_entity.object_id)}`}>{artifact.linked_entity.label ?? artifact.linked_entity.object_id}</Link></div> : null}
          <div><span className="sm-lbl">reason_codes</span><div className="sm-chips">{artifact.reason_codes.length ? artifact.reason_codes.map(code => <span key={code}>{code}</span>) : <span className="pr-muted">Không có</span>}</div></div>
          <div><span className="sm-lbl">Evidence ({artifact.evidence_count})</span>{artifact.evidence.length ? <EvidenceRows artifact={artifact} /> : <span className="pr-muted">Không có evidence kèm theo</span>}</div>
        </div>
      ) : null}
    </Drawer>
  );
}

export function SemanticsPage() {
  const {session} = useSession();
  const client = useQueryClient();
  const summaryQuery = useQuery(semanticQueries.summary(session));
  const summary = summaryQuery.data;
  const failure = failureOf(summaryQuery.error);
  const [filters, setFilters] = useState<ArtifactFilters>(NO_FILTERS);
  const [typed, setTyped] = useState('');
  const [offset, setOffset] = useState(0);
  const [selected, setSelected] = useState<SemanticArtifact | null>(null);
  const pageQuery = useQuery({...semanticQueries.page(session, filters, offset), enabled: Boolean(summary), placeholderData: keepPreviousData});
  const rows = pageQuery.data?.items ?? [];
  const total = pageQuery.data?.total ?? 0;
  const pageFailure = failureOf(pageQuery.error);
  const change = (patch: Partial<ArtifactFilters>) => { setFilters({...filters, ...patch}); setOffset(0); };
  const clear = () => { setFilters(NO_FILTERS); setTyped(''); setOffset(0); };

  const by = summary?.by_disposition ?? {};
  const kpis = summary ? [
    {label: 'Tổng kết quả', n: summary.artifacts, cls: 'running'}, ...DISPOSITIONS.filter(d => d !== 'SUPERSEDED').map(d => ({label: DISP_LABEL[d] ?? d, n: by[d] ?? 0, cls: DISP_CLASS[d]!})),
  ] : [];
  const heat = summary ? heatmap(summary) : [];
  const keys = summary ? topKeys(summary) : [];
  const tiers = summary ? tierSlices(summary) : [];
  const tierTotal = tiers.reduce((t, s) => t + s.n, 0);
  const keyOptions = summary ? Object.keys(summary.by_semantic_key).sort() : [];
  const policy = summary?.policy;
  const sla = Object.entries(policy?.first_response_sla ?? {});

  return (
    <div className="en sm">
      <PageHeader
        overline="Kết quả xử lý · L2-M06 Semantic Enrichment" title="Ngữ nghĩa" description="Kết quả làm giàu ngữ nghĩa theo loại, mức duyệt và bằng chứng."
        live={<LiveIndicator updatedAt={summaryQuery.dataUpdatedAt} refreshing={summaryQuery.isFetching} onRefresh={() => void client.invalidateQueries({queryKey: ['outputs', 'semantics']})} />}
      />

      {failure ? <section className="en-card en-pad"><NotConfiguredState title={failure.kind === 'forbidden' ? 'Không có quyền xem kết quả ngữ nghĩa' : failure.kind === 'error' ? 'Không tải được kết quả M06' : 'Semantic Enrichment chưa bật'} code={failure.code} /><button type="button" className="dp-btn" onClick={() => void summaryQuery.refetch()}>Thử lại</button></section> : null}
      {summaryQuery.isPending ? <div className="en-skel" aria-hidden="true"><div className="dp-skeleton" style={{height: 72}} /><div className="dp-skeleton" style={{height: 240}} /><div className="dp-skeleton" style={{height: 360}} /></div> : null}

      {summary ? (
        <>
          {isRuleOnly(summary)
            ? <div role="note" className="pr-note pr-note--running"><Icon name="info" size={16} /><span><b>Chỉ rule (<code>RULE_ONLY</code>)</b> — chưa có khóa Gemini nên không có kết quả <code>MODEL_ONLY</code>.</span></div>
            : <div role="note" className="pr-note pr-note--running"><Icon name="sparkles" size={16} /><span><b>Rule + {summary.model?.model ?? 'model'} (<code>{summary.model?.mode ?? 'SINGLE_AGENT'}</code>)</b> — quy tắc cho kết quả tất định, model hỗ trợ phần còn lại; kết quả chỉ do model tạo đều cần người duyệt.</span></div>}

          {summary.artifacts === 0 ? <section className="en-card en-pad"><b>Chưa có kết quả ngữ nghĩa</b><span className="pr-muted">Chạy Semantic Enrichment ở Điều phối giai đoạn để có kết quả.</span><Link className="dp-btn dp-btn--sm" to="/pipeline/stages">Điều phối giai đoạn</Link></section> : null}

          <div className="sm-kpis">{kpis.map(kpi => <div key={kpi.label} className="en-card sm-kpi"><span className={`sm-dot sm-dot--${kpi.cls}`} aria-hidden="true" /><div><span>{kpi.label}</span><b>{fmt(kpi.n)}</b></div></div>)}</div>

          <div className="sm-charts">
            <section className="en-card" aria-label="Loại × Trạng thái duyệt"><div className="en-card__head"><h2>Loại × Trạng thái duyệt</h2></div>
              <div className="sm-heat" role="table">
                <div className="sm-heat__row" role="row"><span role="columnheader"><span className="dp-sr-only">Loại</span></span>{DISPOSITIONS.map(d => <span key={d} role="columnheader" title={d}>{DISP_LABEL[d]}</span>)}</div>
                {heat.map(row => (
                  <div key={row.kind} className="sm-heat__row" role="row"><span role="rowheader" title={row.kind}>{artifactKindLabel(row.kind)}</span>{row.cells.map(cell => (
                    <span key={cell.disposition} role="cell" title={`${artifactKindLabel(row.kind)} · ${DISP_LABEL[cell.disposition] ?? cell.disposition}: ${cell.n}`} className={cell.pct > 44 ? 'is-strong' : undefined}
                      style={cell.n ? {background: `color-mix(in oklab,var(--color-${DISP_CLASS[cell.disposition]}-fg) ${cell.pct}%,var(--color-surface))`} : undefined}>{fmt(cell.n)}</span>
                  ))}</div>
                ))}
              </div></section>
            <section className="en-card" aria-label="Theo loại thông tin"><div className="en-card__head"><h2>Theo loại thông tin</h2><span>12 loại nhiều nhất</span></div>
              <div className="en-bars">{keys.map(item => <div key={item.key} className="en-bar"><span title={item.key} className="sm-ellip">{semanticKeyLabel(item.key)}</span><span className="sg-bar__track"><span style={{width: `${item.width}%`}} /></span><b>{fmt(item.n)}</b></div>)}</div></section>
            {tiers.length ? (
              <section className="en-card" aria-label="Theo tier bằng chứng"><div className="en-card__head"><h2>Theo tier bằng chứng</h2></div>
                <div className="sm-tier">
                  <div className="sm-donut" role="img" aria-label={tiers.map(t => `${TIER_LABEL[t.tier] ?? t.tier} ${t.n}`).join(', ')} style={{background: donutGradient(tiers)}}><span><b>{fmt(tierTotal)}</b><span>kết quả</span></span></div>
                  <div className="en-legend sm-legend">{tiers.map(t => <span key={t.tier}><span aria-hidden="true" style={{background: t.color}} /><span title={t.tier}>{TIER_LABEL[t.tier] ?? t.tier}</span><b>{fmt(t.n)}</b></span>)}</div>
                </div></section>
            ) : null}
          </div>

          <section className="en-card" aria-label="Policy M06"><div className="en-card__head"><h2>Policy M06</h2></div>
            {policy ? (
              <div className="sm-policy">
                <div className="sm-policy__meta"><span>object_id@version <b>{policy.object_id}@{policy.version}</b></span><span>checksum <IdChip value={policy.checksum} /></span>{policy.rule_pack ? <span>rule_pack <b>{policy.rule_pack}</b></span> : null}
                  {sla.map(([key, minutes]) => <div key={key} className="sm-sla"><Icon name="gauge" size={15} /><span>Ngưỡng <code>{key}</code>: <b>{minutes} phút</b> — quá ngưỡng là KHÔNG ĐẠT</span></div>)}</div>
                <div className="sm-policy__chips">{([['topics', policy.topics], ['claims', policy.claims], ['document_types', policy.document_types]] as const).filter(([, items]) => items.length).map(([name, items]) => <div key={name}><span className="sm-lbl">{name}</span><div className="sm-chips">{items.map(item => <span key={item}>{item}</span>)}</div></div>)}</div>
              </div>
            ) : <div className="en-pad"><span className="pr-muted">Chưa có policy M06 được phê duyệt.</span></div>}
          </section>

          <section className="en-card" aria-label="Kết quả">
            <div className="en-toolbar">
              <select className="sm-select" aria-label="Loại" value={filters.kind} onChange={event => change({kind: event.target.value})}><option value="">Mọi loại</option>{KIND_ORDER.map(kind => <option key={kind} value={kind}>{artifactKindLabel(kind)}</option>)}</select>
              <select className="sm-select" aria-label="Disposition" value={filters.disposition} onChange={event => change({disposition: event.target.value})}><option value="">Mọi trạng thái duyệt</option>{DISPOSITIONS.map(d => <option key={d} value={d}>{DISP_LABEL[d]}</option>)}</select>
              <select className="sm-select" aria-label="semantic_key" value={filters.key} onChange={event => change({key: event.target.value})}><option value="">Mọi loại thông tin</option>{keyOptions.map(key => <option key={key} value={key}>{semanticKeyLabel(key)}</option>)}</select>
              <label className="pr-search"><Icon name="search" size={14} /><input aria-label="Tìm chủ thể" placeholder="Mã chủ thể, vd. QH-TKT-0000552 (Enter)" value={typed} onChange={event => setTyped(event.target.value)}
                onKeyDown={event => { if (event.key === 'Enter') change({subject: typed.trim()}); }} onBlur={() => { if (typed.trim() !== filters.subject) change({subject: typed.trim()}); }} /></label>
              {isFiltered(filters) ? <button type="button" className="dp-btn dp-btn--sm" onClick={clear}>Xóa bộ lọc</button> : null}
            </div>
            {pageFailure ? <div className="en-pad"><NotConfiguredState title="Không tải được danh sách kết quả" code={pageFailure.code} /></div> : null}
            <div className="en-scroll"><div className="sm-table">
              <div className="sm-row sm-row--head"><span>Thông tin</span><span>Chủ thể</span><span>Giá trị</span><span>Trạng thái</span><span>Điểm</span><span>Xử lý bởi</span><span>Bằng chứng</span><span>Tạo lúc</span></div>
              {rows.map(row => (
                <div key={row.artifact_id} role="button" tabIndex={0} className={`sm-row${selected?.artifact_id === row.artifact_id ? ' is-on' : ''}`} onClick={() => setSelected(row)}
                  onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); setSelected(row); } }}>
                  <span className="sm-what"><b title={row.semantic_key}>{semanticKeyLabel(row.semantic_key)}</b><i>{artifactKindLabel(row.kind)}</i></span><span className="sm-mono" title={subjectText(row)}>{subjectText(row)}</span>
                  <span className="sm-val" title={valueText(row.value)}>{readableValue(row.semantic_key, row.value)}</span><Disp value={row.disposition} /><span>{scoreText(row.score_bp)}</span>
                  <span className="sm-procs">{processorsOf(row).map(p => <span key={p} className={p === 'MODEL' ? 'is-model' : undefined}>{p}</span>)}</span>
                  <span>{row.evidence_count}</span><span>{timeText(row.created_at)}</span>
                </div>
              ))}
              {!pageQuery.isPending && rows.length === 0 ? <div className="sm-empty">Không có kết quả khớp bộ lọc</div> : null}
            </div></div>
            <div className="en-foot"><span>{rangeText(offset, rows.length, total)}</span>
              <span className="sm-pager"><button type="button" className="dp-btn dp-btn--sm" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}>Trước</button>
                <button type="button" className="dp-btn dp-btn--sm" disabled={offset + PAGE_SIZE >= total} onClick={() => setOffset(offset + PAGE_SIZE)}>Sau</button></span></div>
          </section>
        </>
      ) : null}
      <ArtifactDrawer artifact={selected} onClose={() => setSelected(null)} />
    </div>
  );
}
