import {useQueries, useQuery, useQueryClient} from '@tanstack/react-query';
import {useState} from 'react';
import {Link} from 'react-router-dom';
import {queries} from '../../../shared/api/queries';
import {Icon} from '../../../shared/ui/Icon';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {LiveIndicator, PageHeader} from '../../../shared/ui/PageHeader';
import {useSession} from '../../../shared/api/SessionProvider';
import {failureOf} from '../../../shared/api/failure';
import {layer3Summary} from '../../../shared/api/layer3Summary';
import {catalogQueries, fmt, GATE_TONE, groupSlices, groupTotal, history, layer3Chip, monogram, scopeName, scoreText, when} from './overview.model';
import '../../../shared/styles/controls.css';
import '../../../shared/styles/processing-runs.css';
import '../../../shared/styles/entities.css';
import '../../../shared/styles/quality.css';
import '../../../shared/styles/semantics.css';
import './overview.css';
import {Pager, usePaged} from '../../../shared/ui/Pager';
import {statusLabel} from '../../../shared/status/statusMap';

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
  const paged = usePaged(rows, 10, scopeKey);

  const kpis = catalog ? [
    {label: 'Published sources', value: fmt(catalog.totals.scopes), sub: '', tone: 'running'},
    {label: 'Published entries', value: fmt(catalog.totals.entries), sub: '', tone: 'success'},
    {label: 'Pending / omitted entries', value: fmt(catalog.totals.omissions), sub: '', tone: catalog.totals.omissions ? 'warning' : 'success'},
  ] : [];

  return (
    <div className="en cg">
      <PageHeader title="Data Catalog" description="Data that passed the quality gate and was published to the knowledge store"
        live={<LiveIndicator updatedAt={catalogQuery.dataUpdatedAt} refreshing={catalogQuery.isFetching} onRefresh={() => void client.invalidateQueries({queryKey: ['catalog-manifests']})} />}
      />
      {failure ? <section className="en-card en-pad"><NotConfiguredState title={failure.kind === 'forbidden' ? 'Not authorized to view the catalog' : failure.kind === 'error' ? 'Could not load the catalog' : 'Quality review is not enabled'} code={failure.code} /><button type="button" className="dp-btn" onClick={() => void catalogQuery.refetch()}>Retry</button></section> : null}
      {catalogQuery.isPending ? <div className="en-skel" aria-hidden="true"><div className="dp-skeleton" style={{height: 84}} /><div className="dp-skeleton" style={{height: 240}} /></div> : null}

      {catalog && scopes.length === 0 ? (
        <section className="en-card qd-empty"><Icon name="book" size={26} /><b>Nothing has been published yet</b><span>Data appears here after passing quality review.</span>
          <Link className="dp-btn dp-btn--primary" to="/pipeline/stages">Open Stage Orchestration<Icon name="arrow" size={14} /></Link></section>
      ) : null}

      {catalog && scopes.length ? (
        <>
          <div className="cg-kpis">
            {kpis.map(kpi => <div key={kpi.label} className={`en-card cg-kpi cg-kpi--${kpi.tone}`}><span>{kpi.label}</span><b>{kpi.value}</b></div>)}
            <div className={`en-card cg-kpi cg-kpi--${l3 && l3.code === 'AVAILABLE' ? 'success' : 'warning'}`}><span>Knowledge Store Sync</span>
              {l3 ? <b className="cg-badge"><Icon name={l3.code === 'AVAILABLE' ? 'check' : 'tri'} size={13} />{statusLabel(l3.code)}</b> : <b>—</b>}<i>{l3 ? `${l3.up}/${l3.total} stores active` : ''}</i></div>
          </div>

          <section aria-label="Published sources" className="cg-scopes"><span className="qd-lbl">By source</span>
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
                <article key={scope.scope_key} className="en-card cg-scope" aria-label={`Source ${name}`}>
                  <div className="cg-scope__head">
                    <span className="cg-scope__name"><span className="pr-mono-tile" aria-hidden="true">{monogram(name)}</span><b>{name}</b></span>
                    <span className="cg-scope__meta">
                      <span>Version {current?.version ?? '—'}</span>
                      {current?.completeness ? <span className={`cg-complete cg-complete--${complete ? 'ok' : 'part'}`}><span aria-hidden="true" />{complete ? 'Complete' : 'Partial'}</span> : null}
                      <span className={`cg-l3 cg-l3--${chip.tone}`}>{chip.label}</span>
                    </span>
                  </div>
                  <div className="cg-scope__groups">
                    <span className="cg-scope__tot"><b>{fmt(manifest ? total : current?.entries)}</b><span>entries</span><span style={{flex: 1}} />{manifest?.omissions?.count || current?.omissions ? <span className="cg-warn">{fmt(manifest?.omissions?.count ?? current?.omissions ?? 0)} pending / omitted entries</span> : null}</span>
                    {slices.length ? (
                      <>
                        <span className="qd-stack" role="img" aria-label={slices.map(slice => `${slice.label} ${slice.n}`).join(', ')}>{slices.map(slice => <span key={slice.kind} className="qd-seg" style={{flexGrow: slice.n, background: slice.color}} title={`${slice.label}: ${slice.n}`} />)}</span>
                        <span className="qd-legend">{slices.map(slice => <span key={slice.kind}><span className="qd-sq" style={{background: slice.color}} aria-hidden="true" />{slice.label} <b>{fmt(slice.n)}</b></span>)}</span>
                      </>
                    ) : <span className="pr-muted">{manifests[index]?.isPending ? 'Loading…' : 'Group breakdown unavailable.'}</span>}
                    {current?.report_id ? <span className="cg-report">Quality {current.gate ? <span className={`qd-gate qd-gate--${gate.tone} is-small`}><Icon name={gate.icon} size={11} />{statusLabel(current.gate)}</span> : null}{current.content_score_bp != null ? <span className="pr-muted">{scoreText(current.content_score_bp)}</span> : null}<Link to={`/quality/reports/${encodeURIComponent(current.report_id)}`}>View report</Link></span> : null}
                  </div>
                  <div className="cg-scope__actions">
                    <Link className="dp-btn dp-btn--sm" to={`/catalog/query?scope=${encodeURIComponent(scope.scope_key)}`}><Icon name="chat" size={13} />Query this source</Link>
                    {current ? <Link to={`/catalog/manifests/${encodeURIComponent(current.manifest_id)}`}>View manifest</Link> : null}
                    <Link to={`/catalog/lineage?scope=${encodeURIComponent(scope.scope_key)}`}>Lineage</Link>
                  </div>
                </article>
              );
            })}
          </section>

          <section className="en-card" aria-label="Manifest history">
            <div className="en-card__head cg-histhead"><h2>Manifest history</h2>
              <select className="sm-select" aria-label="Filter sources" value={scopeKey} onChange={event => setScopeKey(event.target.value)}><option value="">All sources</option>{scopes.map(scope => <option key={scope.scope_key} value={scope.scope_key}>{scopeName(scope)}</option>)}</select></div>
            <div className="en-scroll"><div className="cg-hist">
              <div className="cg-hrow cg-hrow--head"><span>Source</span><span>Version</span><span>Status</span><span>Completeness</span><span>Quality</span><span>Time</span></div>
              {paged.items.map(({scope, version, current}) => (
                <div key={`${scope.scope_key}-${version.manifest_id}`} className={`cg-hrow${current ? '' : ' is-old'}`}>
                  <span className="cg-ellip" title={scope.scope_key}>{scopeName(scope)}</span>
                  <Link to={`/catalog/manifests/${encodeURIComponent(version.manifest_id)}`}>v{version.version ?? '—'}</Link>
                  <span className={`cg-lc${current ? ' is-cur' : ''}`}><span aria-hidden="true" />{statusLabel(version.lifecycle ?? (current ? 'CURRENT' : '—'))}</span>
                  <span>{version.completeness ? statusLabel(version.completeness) : '—'}</span>
                  <span>{version.gate ? statusLabel(version.gate) : '—'}{version.content_score_bp != null ? ` · ${scoreText(version.content_score_bp)}` : ''}</span>
                  <span>{when(version.evaluated_at)}</span>
                </div>
              ))}
              {rows.length === 0 ? <div className="cg-empty">No matching versions</div> : null}
            </div></div>
            <Pager {...paged.pager} noun="versions" />
          </section>
        </>
      ) : null}
    </div>
  );
}
