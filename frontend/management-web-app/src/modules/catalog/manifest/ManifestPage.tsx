import {useQuery, useQueryClient} from '@tanstack/react-query';
import {useState} from 'react';
import {Link, useParams} from 'react-router-dom';
import {Icon} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {LiveIndicator, PageHeader} from '../../../shared/ui/PageHeader';
import {queries} from '../../../shared/api/queries';
import {useSession} from '../../../shared/api/SessionProvider';
import {failureOf} from '../../../shared/api/failure';
import {assetsOf, colorOf, filterEntries, fmt, manifestQueries, projection, sankey, sealRows, shortHash, sizeText} from './manifest.model';
import '../../../shared/styles/controls.css';
import '../../../shared/styles/processing-runs.css';
import '../../../shared/styles/entities.css';
import '../../../shared/styles/quality.css';
import './manifest.css';
import {useAutoDismiss} from '../../../shared/ui/useAutoDismiss';
import {Pager, usePaged} from '../../../shared/ui/Pager';
import {platformName} from '../../../shared/labels/platformLabels';
import {statusLabel} from '../../../shared/status/statusMap';
import {GROUP_LABEL} from '../overview/overview.model';

type Tab = 'groups' | 'omission' | 'json';

function Badge({text, kind}: {text: string; kind: 'ok' | 'part'}) {
  return <span className={`mf-badge mf-badge--${kind}`}><span aria-hidden="true" />{text}</span>;
}

const OMISSION_REASON: Record<string, string> = {SEMANTIC_REVIEW_PENDING: 'Pending review', REVIEW_PENDING: 'Pending review', CROSS_SOURCE_PENDING: 'Waiting for another source', UNIT_QUALITY_FAILED: 'Failed quality checks', DEPENDENCY_QUALITY_FAILED: 'Dependency failed', REJECTED: 'Rejected'};

const reasonOf = (code: string) => OMISSION_REASON[code] ?? code.charAt(0) + code.slice(1).toLowerCase().replace(/_/g, ' ');

export function ManifestPage() {
  const {manifestId = ''} = useParams();
  const {session} = useSession();
  const client = useQueryClient();
  const manifestQuery = useQuery(manifestQueries.manifest(session, manifestId));
  const catalogQuery = useQuery(queries.catalogManifests(session));
  const manifest = manifestQuery.data;
  const failure = failureOf(manifestQuery.error);
  const [tab, setTab] = useState<Tab>('groups');
  const [open, setOpen] = useState<Record<string, boolean>>({});
  const [q, setQ] = useState('');
  const [toast, setToast] = useState('');
  useAutoDismiss(toast, setToast, '');
  const scope = catalogQuery.data?.items.find(item => item.scope_key === manifest?.scope_key);
  const name = scope?.source_display_name ?? manifest?.scope_key ?? '';
  const copy = (key: string, value: string) => {
    try { void navigator.clipboard?.writeText(value); } catch { /* clipboard may be blocked */ }
    setToast(`Copied ${key}`);
  };
  const flow = manifest ? sankey(manifest) : null;
  const pagedOmissions = usePaged(manifest?.omissions.items ?? [], 20);
  const json = manifest ? JSON.stringify(projection(manifest), null, 2) : '';
  const tabs: [Tab, string, string | number][] = manifest ? [['groups', 'Contents', manifest.groups.length], ['omission', 'Omissions', manifest.omissions.count], ['json', 'Raw data', '']] : [];

  return (
    <div className="en mf">
      <PageHeader title={manifest ? `Manifest v${manifest.version} · ${name}` : 'Manifest details'}
        live={<LiveIndicator updatedAt={manifestQuery.dataUpdatedAt} refreshing={manifestQuery.isFetching} onRefresh={() => void client.invalidateQueries({queryKey: ['catalog']})} />}
      />
      {failure ? <section className="en-card en-pad"><NotConfiguredState title={failure.kind === 'forbidden' ? 'Not authorized to view manifest' : failure.kind === 'error' ? 'Could not load manifest' : 'Quality review is not enabled'} code={failure.code} /><Link className="dp-btn" to="/catalog">Back to Data Catalog</Link></section> : null}
      {manifestQuery.isPending ? <div className="en-skel" aria-hidden="true"><div className="dp-skeleton" style={{height: 70}} /><div className="dp-skeleton" style={{height: 220}} /><div className="dp-skeleton" style={{height: 260}} /></div> : null}

      {manifest && flow ? (
        <>
          <section className="en-card mf-head" aria-label="Manifest summary">
            <span className="mf-id">{manifest.head?.is_current ? 'Current version' : 'Superseded version'}</span><span style={{flex: 1}} />
            {manifest.lifecycle ? <Badge text={statusLabel(manifest.lifecycle)} kind={manifest.head?.is_current ? 'ok' : 'part'} /> : null}
            {manifest.completeness ? <Badge text={statusLabel(manifest.completeness)} kind={manifest.completeness === 'COMPLETE' ? 'ok' : 'part'} /> : null}
            {manifest.quality_report_id ? <Link to={`/quality/reports/${encodeURIComponent(manifest.quality_report_id)}`}>Quality report</Link> : null}
          </section>

          <details className="en-card mf-tech" aria-label="Technical details"><summary className="en-card__title">Technical details</summary>
            <div className="mf-seals">{sealRows(manifest).map(row => (
              <div key={row.key}><span>{row.key}</span><span><span title={row.value}>{shortHash(row.value)}</span>
                <button type="button" aria-label={`Copy ${row.key}`} title="Copy" onClick={() => copy(row.key, row.value)}><Icon name="copy" size={13} /></button></span></div>
            ))}</div>
          </details>

          <section className="en-card" aria-label="Routing to knowledge store"><div className="en-card__head"><h2>Routing to knowledge store</h2></div>
            {flow.nodes.length ? (
              <div className="en-scroll mf-sankey"><svg role="img" aria-label="Diagram of entries flowing into knowledge store components" width="980" height={flow.height} viewBox={`0 0 980 ${flow.height}`}>
                {flow.links.map((link, index) => <path key={index} d={link.d} fill="none" stroke={link.color} strokeOpacity={link.opacity} strokeWidth={link.w} strokeDasharray={link.dash}><title>{link.title}</title></path>)}
                {flow.nodes.map(node => (
                  <g key={`${node.anchor}-${node.id}`}><rect x={node.x} y={node.y} width={14} height={node.h} rx={2} fill={node.color} />
                    <text x={node.tx} y={node.ty} textAnchor={node.anchor} fontSize={12} fontFamily="var(--font-sans)" fontWeight={600} fill="var(--color-text)">{node.label}</text>
                    <text x={node.tx} y={node.ty2} textAnchor={node.anchor} fontSize={10.5} fontFamily="var(--font-sans)" fill="var(--color-text-secondary)">{node.sub}</text></g>
                ))}
              </svg></div>
            ) : <div className="en-pad"><span className="pr-muted">This manifest has no entries to route.</span></div>}
          </section>

          <div role="tablist" aria-label="Manifest" className="qr-tabs">{tabs.map(([key, label, n]) => <button key={key} type="button" role="tab" aria-selected={tab === key} onClick={() => setTab(key)}>{label}<span>{n}</span></button>)}</div>

          {tab === 'groups' ? (
            <section className="en-card" aria-label="Manifest contents">
              <div className="en-toolbar"><label className="pr-search"><Icon name="search" size={14} /><input aria-label="Search entries" placeholder="Search by asset name…" value={q} onChange={event => setQ(event.target.value)} /></label></div>
              {manifest.groups.map(group => {
                const isOpen = Boolean(open[group.kind]);
                const rows = filterEntries(group.entries, q);
                return (
                  <div key={group.kind} className="mf-group">
                    <div role="button" tabIndex={0} aria-expanded={isOpen} className="mf-group__head" onClick={() => setOpen({...open, [group.kind]: !isOpen})}
                      onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); setOpen({...open, [group.kind]: !isOpen}); } }}>
                      <span className={`mf-chev${isOpen ? ' is-open' : ''}`}><Icon name="chevRight" size={14} /></span><span className="qd-sq" style={{background: colorOf(group.kind)}} aria-hidden="true" /><b title={group.kind}>{GROUP_LABEL[group.kind] ?? group.kind}</b><span style={{flex: 1}} /><b>{fmt(group.count)}</b><span className="pr-muted">entries</span>
                    </div>
                    {isOpen ? (
                      <div className="en-scroll"><div className="mf-entries">
                        <div className="mf-erow mf-erow--head"><span>Asset</span><span>Produced by</span><span>Version</span><span>Size</span><span>Artifact ID</span></div>
                        {rows.map(entry => (
                          <div key={`${entry.logical_id}-${entry.artifact_id}`} className="mf-erow">
                            <span className="mf-ellip" title={entry.logical_id}>{assetsOf(entry)}</span><span>{platformName(entry.producer_module) || '—'}</span><span>v{entry.version}</span><span>{sizeText(entry.size)}</span><IdChip value={entry.artifact_id} />
                          </div>
                        ))}
                        {rows.length === 0 ? <div className="mf-empty">No matching entries</div> : null}
                        {group.entries.length < group.count ? <div className="mf-erow__foot">Showing {rows.length} / {fmt(group.count)} first entries</div> : null}
                      </div></div>
                    ) : null}
                  </div>
                );
              })}
              {manifest.groups.length === 0 ? <div className="mf-empty">This manifest has no entry groups</div> : null}
            </section>
          ) : null}

          {tab === 'omission' ? (
            <div className="mf-om">
              <section className="en-card" aria-label="Omissions"><div className="en-card__head"><h2>Omissions</h2></div>
                <div className="mf-om__sum"><b>{fmt(manifest.omissions.count)}</b><span>entries not materialized to the knowledge store (usually pending review)</span></div>
                <div className="mf-om__reasons"><span className="qd-lbl">By reason</span>{Object.entries(manifest.omissions.by_reason).map(([key, n]) => (
                  <div key={key}><span title={key}>{reasonOf(key)}</span><span className="sg-bar__track"><span style={{width: `${Math.round(n / Math.max(1, manifest.omissions.count) * 100)}%`}} /></span><b>{n}</b></div>
                ))}{manifest.omissions.count === 0 ? <span className="pr-muted">No omissions.</span> : null}</div>
              </section>
              {manifest.omissions.items.length ? (
                <section className="en-card" aria-label="Omission details"><div className="en-scroll"><div className="mf-omrows">
                  <div className="mf-orow mf-orow--head"><span>Group</span><span>Target</span><span>Reason</span></div>
                  {pagedOmissions.items.map((item, index) => <div key={`${item.target_id}-${index}`} className="mf-orow"><span>{GROUP_LABEL[item.group_kind] ?? item.group_kind}</span><IdChip value={item.target_id} /><span title={item.reason_code}>{reasonOf(item.reason_code)}</span></div>)}
                </div></div><Pager {...pagedOmissions.pager} noun="entries" /></section>
              ) : null}
            </div>
          ) : null}

          {tab === 'json' ? (
            <section className="en-card" aria-label="Raw data"><div className="mf-jhead"><b>Manifest projection (raw)</b><span style={{flex: 1}} />
              <button type="button" className="dp-btn dp-btn--sm" onClick={() => copy('JSON', json)}><Icon name="copy" size={13} />Copy JSON</button></div><pre className="mf-json">{json}</pre></section>
          ) : null}

        </>
      ) : null}
      {toast ? <div role="status" className="pr-toast"><Icon name="check" size={14} />{toast}<button type="button" className="dp-btn dp-btn--sm" onClick={() => setToast('')}>Close</button></div> : null}
    </div>
  );
}
