import {useQueries, useQuery, useQueryClient} from '@tanstack/react-query';
import {useState} from 'react';
import {Link} from 'react-router-dom';
import {queries} from '../../../shared/api/queries';
import {Icon} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {LiveIndicator, PageHeader} from '../../../shared/ui/PageHeader';
import {useSession} from '../../../shared/api/SessionProvider';
import {failureOf} from '../../../shared/api/failure';
import {layer3Summary} from '../../../shared/api/layer3Summary';
import {catalogQueries, fmt, GATE_TONE, groupSlices, groupTotal, history, layer3Chip, monogram, scopeName, scoreText, when} from './catalogModel';
import '../../../shared/styles/controls.css';
import '../../../shared/styles/processingRuns.css';
import '../../../shared/styles/entities.css';
import '../../../shared/styles/quality.css';
import '../../../shared/styles/semantics.css';
import './catalog.css';

export function CatalogPage() {
  const {session} = useSession();
  const client = useQueryClient();
  const catalogQuery = useQuery(queries.catalogManifests(session));
  const layer3Query = useQuery(queries.layer3Status(session));
  const catalog = catalogQuery.data;
  const failure = failureOf(catalogQuery.error);
  const [scopeKey, setScopeKey] = useState('');
  const scopes = catalog?.items ?? [];
  const manifests = useQueries({queries: scopes.map(scope => ({...catalogQueries.manifest(session, scope.current?.manifest_id ?? ''), enabled: Boolean(scope.current?.manifest_id)}))});
  const l3 = layer3Summary(layer3Query.data);
  const rows = catalog ? history(catalog, scopeKey) : [];

  const kpis = catalog ? [
    {label: 'Scope đã phát hành', value: fmt(catalog.totals.scopes), sub: 'run-lineage', tone: 'running'},
    {label: 'Manifest hiện hành', value: fmt(catalog.totals.current_manifests), sub: 'head.is_current', tone: 'success'},
    {label: 'Entry tham chiếu (tổng)', value: fmt(catalog.totals.entries), sub: 'trên mọi scope', tone: 'running'},
    {label: 'Omission (tổng)', value: fmt(catalog.totals.omissions), sub: 'mục bị bỏ khỏi manifest', tone: catalog.totals.omissions ? 'warning' : 'success'},
  ] : [];

  return (
    <div className="en cg">
      <PageHeader
        overline="L5-M04 · Data Catalog & Lineage" title="Data Catalog" description="Dữ liệu đã qua quality gate M08 và được phát hành cho Layer 3"
        live={<LiveIndicator updatedAt={catalogQuery.dataUpdatedAt} refreshing={catalogQuery.isFetching} onRefresh={() => void client.invalidateQueries({queryKey: ['catalog-manifests']})} />}
      />
      {failure ? <section className="en-card en-pad"><NotConfiguredState title={failure.kind === 'forbidden' ? 'Không có quyền xem catalog' : failure.kind === 'error' ? 'Không tải được catalog' : 'Quality Review (M08) chưa bật'} code={failure.code} /><button type="button" className="dp-btn" onClick={() => void catalogQuery.refetch()}>Thử lại</button></section> : null}
      {catalogQuery.isPending ? <div className="en-skel" aria-hidden="true"><div className="dp-skeleton" style={{height: 84}} /><div className="dp-skeleton" style={{height: 240}} /></div> : null}

      {catalog && scopes.length === 0 ? (
        <section className="en-card qd-empty"><Icon name="book" size={26} /><b>Chưa có scope nào được phát hành</b><span>Catalog chỉ liệt kê dữ liệu đã qua quality gate M08. Chạy M08 ở Điều phối giai đoạn và publish manifest để scope xuất hiện ở đây.</span>
          <Link className="dp-btn dp-btn--primary" to="/pipeline/stages">Mở Điều phối giai đoạn<Icon name="arrow" size={14} /></Link></section>
      ) : null}

      {catalog && scopes.length ? (
        <>
          <div className="cg-kpis">
            {kpis.map(kpi => <div key={kpi.label} className={`en-card cg-kpi cg-kpi--${kpi.tone}`}><span>{kpi.label}</span><b>{kpi.value}</b><i>{kpi.sub}</i></div>)}
            <div className={`en-card cg-kpi cg-kpi--${l3 && l3.code === 'AVAILABLE' ? 'success' : 'warning'}`}><span>Đồng bộ Layer 3</span>
              {l3 ? <b className="cg-badge"><Icon name={l3.code === 'AVAILABLE' ? 'check' : 'tri'} size={13} />{l3.code}</b> : <b>—</b>}<i>{l3 ? `capability · store ${l3.up}/${l3.total} UP` : 'chưa đọc được trạng thái'}</i></div>
          </div>

          <section aria-label="Scope đã phát hành" className="cg-scopes"><span className="qd-lbl">Scope đã phát hành</span>
            {scopes.map((scope, index) => {
              const name = scopeName(scope);
              const current = scope.current;
              const manifest = manifests[index]?.data;
              const slices = groupSlices(manifest);
              const total = groupTotal(slices);
              const gate = GATE_TONE[current?.gate ?? ''] ?? {tone: 'neutral', icon: 'x' as const};
              const chip = layer3Chip(scope, catalog.layer3);
              const complete = current?.completeness === 'COMPLETE';
              return (
                <article key={scope.scope_key} className="en-card cg-scope" aria-label={`Scope ${name}`}>
                  <div className="cg-scope__head">
                    <span className="cg-scope__name"><span className="pr-mono-tile" aria-hidden="true">{monogram(name)}</span><b>{name}</b></span><code>{scope.scope_key}</code>
                    <span className="cg-scope__meta">
                      <span title="head.is_current">manifest {current?.version != null ? `v${current.version}` : '—'}</span>
                      {current?.lifecycle ? <span className="cg-life">{current.lifecycle}</span> : null}
                      {current?.completeness ? <span className={`cg-complete cg-complete--${complete ? 'ok' : 'part'}`}><span aria-hidden="true" />{current.completeness}</span> : null}
                      <span className={`cg-l3 cg-l3--${chip.tone}`}>{chip.label}</span>
                    </span>
                  </div>
                  <div className="cg-scope__groups">
                    <span className="cg-scope__tot"><span>Entry theo nhóm</span><b>{manifest ? `${fmt(total)} entry` : fmt(current?.entries)}</b><span style={{flex: 1}} /><span className={manifest?.omissions?.count || current?.omissions ? 'cg-warn' : 'pr-muted'}>omission {fmt(manifest?.omissions?.count ?? current?.omissions ?? 0)}</span></span>
                    {slices.length ? (
                      <>
                        <span className="qd-stack" role="img" aria-label={slices.map(slice => `${slice.label} ${slice.n}`).join(', ')}>{slices.map(slice => <span key={slice.kind} className="qd-seg" style={{flexGrow: slice.n, background: slice.color}} title={`${slice.label}: ${slice.n}`} />)}</span>
                        <span className="qd-legend">{slices.map(slice => <span key={slice.kind}><span className="qd-sq" style={{background: slice.color}} aria-hidden="true" />{slice.label} <b>{fmt(slice.n)}</b></span>)}</span>
                      </>
                    ) : <span className="pr-muted">{manifests[index]?.isPending ? 'Đang đọc manifest…' : 'Chưa đọc được phân nhóm entry của manifest.'}</span>}
                    {current?.report_id ? <span className="cg-report">Báo cáo gốc {current.gate ? <span className={`qd-gate qd-gate--${gate.tone} is-small`} title="gate"><Icon name={gate.icon} size={11} />{current.gate}</span> : null}<Link to={`/quality/reports/${encodeURIComponent(current.report_id)}`}>{current.report_id.slice(0, 8)}…{current.report_id.slice(-4)}</Link>{current.content_score_bp != null ? <span className="pr-muted">{scoreText(current.content_score_bp)}</span> : null}</span> : null}
                  </div>
                  <div className="cg-scope__actions">
                    <Link className="dp-btn dp-btn--sm" to={`/catalog/query?scope=${encodeURIComponent(scope.scope_key)}`}><Icon name="chat" size={13} />Truy vấn scope này</Link>
                    {current ? <Link to={`/catalog/manifests/${encodeURIComponent(current.manifest_id)}`}>Xem manifest</Link> : null}
                    <Link to={`/catalog/lineage?scope=${encodeURIComponent(scope.scope_key)}`}>Lineage</Link>
                  </div>
                </article>
              );
            })}
          </section>

          <section className="en-card" aria-label="Lịch sử manifest">
            <div className="en-card__head cg-histhead"><h2>Lịch sử manifest</h2>
              <select className="sm-select" aria-label="Lọc scope" value={scopeKey} onChange={event => setScopeKey(event.target.value)}><option value="">Tất cả scope</option>{scopes.map(scope => <option key={scope.scope_key} value={scope.scope_key}>{scopeName(scope)}</option>)}</select></div>
            <div className="en-scroll"><div className="cg-hist">
              <div className="cg-hrow cg-hrow--head"><span>Scope</span><span>Ver</span><span>Lifecycle</span><span>Completeness</span><span>Gate · điểm</span><span>Báo cáo</span><span>evaluated_at</span></div>
              {rows.map(({scope, version, current}) => (
                <div key={`${scope.scope_key}-${version.manifest_id}`} className={`cg-hrow${current ? '' : ' is-old'}`}>
                  <span className="cg-ellip" title={scope.scope_key}>{scopeName(scope)}</span>
                  <Link to={`/catalog/manifests/${encodeURIComponent(version.manifest_id)}`}>v{version.version ?? '—'}</Link>
                  <span className={`cg-lc${current ? ' is-cur' : ''}`}><span aria-hidden="true" />{version.lifecycle ?? (current ? 'CURRENT' : '—')}</span>
                  <span>{version.completeness ?? '—'}</span>
                  <span>{version.gate ?? '—'}{version.content_score_bp != null ? ` · ${scoreText(version.content_score_bp)}` : ''}</span>
                  {version.report_id ? <IdChip value={version.report_id} /> : <span>—</span>}
                  <span>{when(version.evaluated_at)}</span>
                </div>
              ))}
              {rows.length === 0 ? <div className="cg-empty">Không có phiên bản nào khớp</div> : null}
            </div></div>
          </section>
          <div className="cg-foot"><Icon name="info" size={13} />Danh sách được dựng từ báo cáo M08 (manifest_id); trạng thái receipt từng store xem tại <Link to="/catalog/storage">Đồng bộ Layer 3</Link>.</div>
        </>
      ) : null}
    </div>
  );
}
