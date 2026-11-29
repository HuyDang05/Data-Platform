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
import {assetsOf, colorOf, filterEntries, fmt, manifestQueries, projection, sankey, sealRows, shortHash, sizeText} from './manifestModel';
import '../../../shared/styles/controls.css';
import '../../../shared/styles/processingRuns.css';
import '../../../shared/styles/entities.css';
import '../../../shared/styles/quality.css';
import './manifest.css';
import {useAutoDismiss} from '../../../shared/ui/useAutoDismiss';

type Tab = 'groups' | 'omission' | 'json';

function Badge({text, kind}: {text: string; kind: 'ok' | 'part'}) {
  return <span className={`mf-badge mf-badge--${kind}`}><span aria-hidden="true" />{text}</span>;
}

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
    setToast(`Đã sao chép ${key}`);
  };
  const flow = manifest ? sankey(manifest) : null;
  const json = manifest ? JSON.stringify(projection(manifest), null, 2) : '';
  const tabs: [Tab, string, string | number][] = manifest ? [['groups', 'Nhóm entry', manifest.groups.length], ['omission', 'Omission', manifest.omissions.count], ['json', 'JSON', '{ }']] : [];

  return (
    <div className="en mf">
      <PageHeader
        overline="L5-M04 · Data Catalog & Lineage" title={manifest ? `Manifest v${manifest.version} · ${name}` : 'Chi tiết manifest'}
        live={<LiveIndicator updatedAt={manifestQuery.dataUpdatedAt} refreshing={manifestQuery.isFetching} onRefresh={() => void client.invalidateQueries({queryKey: ['catalog']})} />}
      />
      {failure ? <section className="en-card en-pad"><NotConfiguredState title={failure.kind === 'forbidden' ? 'Không có quyền xem manifest' : failure.kind === 'error' ? 'Không tải được manifest' : 'Quality Review (M08) chưa bật'} code={failure.code} /><Link className="dp-btn" to="/catalog">Về Data Catalog</Link></section> : null}
      {manifestQuery.isPending ? <div className="en-skel" aria-hidden="true"><div className="dp-skeleton" style={{height: 70}} /><div className="dp-skeleton" style={{height: 220}} /><div className="dp-skeleton" style={{height: 260}} /></div> : null}

      {manifest && flow ? (
        <>
          <section className="en-card mf-head" aria-label="Tóm tắt manifest">
            <span className="mf-id">manifest_id <IdChip value={manifest.manifest_id} /></span><span className="mf-id">logical_id <IdChip value={manifest.logical_id} /></span><span style={{flex: 1}} />
            {manifest.lifecycle ? <Badge text={manifest.lifecycle} kind={manifest.head?.is_current ? 'ok' : 'part'} /> : null}
            {manifest.completeness ? <Badge text={manifest.completeness} kind={manifest.completeness === 'COMPLETE' ? 'ok' : 'part'} /> : null}
            {manifest.head ? <span className="mf-head__rev" title="head">head rev {manifest.head.revision}{manifest.head.is_current ? ' · is_current' : ' · không phải head'}</span> : null}
          </section>

          <section className="en-card" aria-label="Niêm phong"><div className="en-card__title">Niêm phong</div>
            <div className="mf-seals">{sealRows(manifest).map(row => (
              <div key={row.key}><span>{row.key}</span><span><span title={row.value}>{shortHash(row.value)}</span>
                <button type="button" aria-label={`Sao chép ${row.key}`} title="Sao chép" onClick={() => copy(row.key, row.value)}><Icon name="copy" size={13} /></button></span></div>
            ))}</div>
            {manifest.quality_report_id ? <div className="mf-report">quality_report_id <Link to={`/quality/reports/${encodeURIComponent(manifest.quality_report_id)}`}>{shortHash(manifest.quality_report_id)}</Link></div> : null}
          </section>

          <section className="en-card" aria-label="Định tuyến sang Layer 3"><div className="en-card__head"><h2>Định tuyến sang Layer 3</h2><span>Độ rộng dải = số entry · nhánh xám = omission, không materialize</span></div>
            {flow.nodes.length ? (
              <div className="en-scroll mf-sankey"><svg role="img" aria-label="Sơ đồ định tuyến entry sang các store Layer 3" width="980" height={flow.height} viewBox={`0 0 980 ${flow.height}`}>
                {flow.links.map((link, index) => <path key={index} d={link.d} fill="none" stroke={link.color} strokeOpacity={link.opacity} strokeWidth={link.w} strokeDasharray={link.dash}><title>{link.title}</title></path>)}
                {flow.nodes.map(node => (
                  <g key={`${node.anchor}-${node.id}`}><rect x={node.x} y={node.y} width={14} height={node.h} rx={2} fill={node.color} />
                    <text x={node.tx} y={node.ty} textAnchor={node.anchor} fontSize={12} fontFamily="var(--font-mono)" fontWeight={600} fill="var(--color-text)">{node.label}</text>
                    <text x={node.tx} y={node.ty2} textAnchor={node.anchor} fontSize={10.5} fontFamily="var(--font-mono)" fill="var(--color-text-secondary)">{node.sub}</text></g>
                ))}
              </svg></div>
            ) : <div className="en-pad"><span className="pr-muted">Manifest không có entry nào để định tuyến.</span></div>}
          </section>

          <div role="tablist" aria-label="Manifest" className="qr-tabs">{tabs.map(([key, label, n]) => <button key={key} type="button" role="tab" aria-selected={tab === key} onClick={() => setTab(key)}>{label}<span>{n}</span></button>)}</div>

          {tab === 'groups' ? (
            <section className="en-card" aria-label="Nhóm entry">
              <div className="en-toolbar"><label className="pr-search"><Icon name="search" size={14} /><input aria-label="Tìm entry" placeholder="Tìm logical_id, tên asset…" value={q} onChange={event => setQ(event.target.value)} /></label><span style={{flex: 1}} /><span className="pr-muted">Tìm trong nhóm đang mở</span></div>
              {manifest.groups.map(group => {
                const isOpen = Boolean(open[group.kind]);
                const rows = filterEntries(group.entries, q);
                return (
                  <div key={group.kind} className="mf-group">
                    <div role="button" tabIndex={0} aria-expanded={isOpen} className="mf-group__head" onClick={() => setOpen({...open, [group.kind]: !isOpen})}
                      onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); setOpen({...open, [group.kind]: !isOpen}); } }}>
                      <span className={`mf-chev${isOpen ? ' is-open' : ''}`}><Icon name="chevRight" size={14} /></span><span className="qd-sq" style={{background: colorOf(group.kind)}} aria-hidden="true" /><b>{group.kind}</b><span style={{flex: 1}} /><b>{fmt(group.count)}</b><span className="pr-muted">entry</span>
                    </div>
                    {isOpen ? (
                      <div className="en-scroll"><div className="mf-entries">
                        <div className="mf-erow mf-erow--head"><span>logical_id</span><span>artifact_id</span><span>Ver</span><span>Checksum</span><span>Module</span><span>Size</span><span>Asset</span></div>
                        {rows.map(entry => (
                          <div key={`${entry.logical_id}-${entry.artifact_id}`} className="mf-erow">
                            <span className="mf-ellip" title={entry.logical_id}>{entry.logical_id}</span><IdChip value={entry.artifact_id} /><span>v{entry.version}</span>{entry.checksum ? <IdChip value={entry.checksum} /> : <span>—</span>}
                            <span>{entry.producer_module || '—'}</span><span>{sizeText(entry.size)}</span><span className="mf-ellip" title={assetsOf(entry)}>{assetsOf(entry)}</span>
                          </div>
                        ))}
                        {rows.length === 0 ? <div className="mf-empty">Không có entry khớp</div> : null}
                        <div className="mf-erow__foot">Hiển thị {rows.length} / {fmt(group.count)}{group.entries.length < group.count ? ' (backend chỉ trả tối đa 50 entry mỗi nhóm)' : ''}</div>
                      </div></div>
                    ) : null}
                  </div>
                );
              })}
              {manifest.groups.length === 0 ? <div className="mf-empty">Manifest chưa có nhóm entry nào</div> : null}
            </section>
          ) : null}

          {tab === 'omission' ? (
            <div className="mf-om">
              <section className="en-card" aria-label="Omission"><div className="en-card__head"><h2>Omission</h2></div>
                <div className="mf-om__sum"><b>{fmt(manifest.omissions.count)}</b><span>entry không được materialize sang Layer 3</span></div>
                <div className="mf-om__reasons"><span className="qd-lbl">Theo lý do</span>{Object.entries(manifest.omissions.by_reason).map(([key, n]) => (
                  <div key={key}><span>{key}</span><span className="sg-bar__track"><span style={{width: `${Math.round(n / Math.max(1, manifest.omissions.count) * 100)}%`}} /></span><b>{n}</b></div>
                ))}{manifest.omissions.count === 0 ? <span className="pr-muted">Không có omission.</span> : null}</div>
              </section>
              {manifest.omissions.items.length ? (
                <section className="en-card" aria-label="Chi tiết omission"><div className="en-scroll"><div className="mf-omrows">
                  <div className="mf-orow mf-orow--head"><span>Nhóm</span><span>Đối tượng</span><span>Lý do</span></div>
                  {manifest.omissions.items.map((item, index) => <div key={`${item.target_id}-${index}`} className="mf-orow"><span>{item.group_kind}</span><IdChip value={item.target_id} /><span>{item.reason_code}</span></div>)}
                  {manifest.omissions.count > manifest.omissions.items.length ? <div className="mf-erow__foot">Hiển thị {manifest.omissions.items.length} / {fmt(manifest.omissions.count)} (backend giới hạn 100 dòng)</div> : null}
                </div></div></section>
              ) : null}
            </div>
          ) : null}

          {tab === 'json' ? (
            <section className="en-card" aria-label="Projection"><div className="mf-jhead"><b>Projection</b><span className="pr-muted">đã sanitize · không có credential hay dữ liệu gốc</span><span style={{flex: 1}} />
              <button type="button" className="dp-btn dp-btn--sm" onClick={() => copy('JSON', json)}><Icon name="copy" size={13} />Sao chép JSON</button></div><pre className="mf-json">{json}</pre></section>
          ) : null}

          <div role="note" className="pr-note pr-note--running"><Icon name="info" size={18} /><span>Layer 3 chỉ giữ tham chiếu + checksum; dữ liệu gốc vẫn ở nguồn và bản niêm phong Layer 2.</span></div>
        </>
      ) : null}
      {toast ? <div role="status" className="pr-toast"><Icon name="check" size={14} />{toast}<button type="button" className="dp-btn dp-btn--sm" onClick={() => setToast('')}>Đóng</button></div> : null}
    </div>
  );
}
