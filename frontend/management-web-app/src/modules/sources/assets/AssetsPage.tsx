import {useQuery} from '@tanstack/react-query';
import {Drawer} from 'antd';
import {useMemo, useState} from 'react';
import {Link, useNavigate, useParams} from 'react-router-dom';
import {isApiError} from '../../../shared/api';
import {useSession} from '../../../shared/api/SessionProvider';
import {Icon} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {LiveIndicator, PageHeader} from '../../../shared/ui/PageHeader';
import {StatusBadge} from '../../../shared/ui/StatusBadge';
import {CONNECTOR_LABELS, sourceListQuery} from '../sourcesModel';
import {
  aggregateText, ancestorsOf, assetQueries, assetSubtitle, assetTitle, buildTree, CHANGE_LABEL, countsOf, descendants, ELIG_COLOR, ELIG_ORDER, ELIGIBILITY,
  ELIGIBILITY_OPTIONS, ELIGIBILITY_VARIANT, flatten, formatBytes, formatStamp, KIND_LABEL, latestAssets, reasonText, sanitize, treeRows, visibleKeys,
  type ExplorerAsset, type Tree, type TreeEntry,
} from './assetsModel';
import './assets.css';

type DrawerTab = 'tech' | 'prov' | 'cand' | 'warn';

export function AssetsPage() {
  const {assetId} = useParams();
  const navigate = useNavigate();
  const {session} = useSession();
  const assetsQuery = useQuery(assetQueries.list(session));
  const sourcesQuery = useQuery(sourceListQuery(session));

  const [query, setQuery] = useState('');
  const [eligibility, setEligibility] = useState('');
  const [selected, setSelected] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<Set<string> | null>(null);

  const sources = useMemo(() => new Map((sourcesQuery.data?.items ?? []).map(source => [source.source_id, source])), [sourcesQuery.data]);
  const latest = useMemo(() => latestAssets(assetsQuery.data?.items ?? []), [assetsQuery.data]);
  const tree = useMemo(() => buildTree(latest, new Map([...sources].map(([id, source]) => [id, source.display_name || source.source_key]))), [latest, sources]);

  const keep = visibleKeys(tree, query, eligibility);
  const open = expanded ?? new Set(tree.roots);
  const rows = treeRows(tree, open, keep);
  const selectedKey = selected && tree.entries.has(selected) ? selected : tree.roots[0] ?? null;
  const current = selectedKey ? tree.entries.get(selectedKey) ?? null : null;
  const drawerEntry = [...tree.entries.values()].find(entry => entry.asset?.asset_id === assetId) ?? null;

  const scope = current ? (current.children.length > 0 || current.kind === 'source' ? descendants(tree, current.key) : [current]) : [];
  const counts = countsOf(scope);
  const total = ELIG_ORDER.reduce((sum, key) => sum + (counts[key] ?? 0), 0);
  const tableEntries = current
    ? (current.children.length > 0 ? current.children.map(key => tree.entries.get(key)!) : current.kind === 'asset' ? [current] : [])
    : [];
  const shownEntries = tableEntries.filter(entry => !keep || keep.has(entry.key));
  const leafTotal = latest.length;

  const toggle = (key: string) => setExpanded(() => { const next = new Set(open); if (next.has(key)) next.delete(key); else next.add(key); return next; });
  const pick = (entry: TreeEntry) => {
    if (entry.kind === 'asset' && entry.children.length === 0 && entry.asset) { void navigate(`/sources/assets/${entry.asset.asset_id}`); setSelected(entry.parent); return; }
    setSelected(entry.key);
    if (entry.children.length > 0 && !open.has(entry.key)) toggle(entry.key);
  };
  const failed = assetsQuery.isError;
  const crumbs = current ? [...ancestorsOf(tree, current.key).reverse(), current.key].map(key => tree.entries.get(key)!.name) : [];

  return (
    <div className="ax">
      <PageHeader
        overline="L5-M02 · Source & Connector"
        title="Asset"
        description="Cấu trúc kỹ thuật do discovery quan sát — không chứa bản ghi nghiệp vụ"
        live={<LiveIndicator updatedAt={assetsQuery.dataUpdatedAt} refreshing={assetsQuery.isFetching} onRefresh={() => void assetsQuery.refetch()} />}
      />
      {failed ? (
        <div role="alert" className="ax__panel">
          <span className="ax__panel-icon"><Icon name="alert" size={20} /></span>
          <strong>Không tải được danh sách asset</strong>
          <code>{isApiError(assetsQuery.error) ? `${assetsQuery.error.code}${assetsQuery.error.status ? ` · HTTP ${assetsQuery.error.status}` : ''}` : 'ASSETS_FETCH_FAILED'}</code>
          {isApiError(assetsQuery.error) && assetsQuery.error.correlationId ? <span className="ax__faint">Correlation ID <IdChip value={assetsQuery.error.correlationId} /></span> : null}
          <button type="button" className="dp-btn dp-btn--primary" onClick={() => void assetsQuery.refetch()}><Icon name="refresh" size={14} />Thử lại</button>
        </div>
      ) : (
        <div className="ax__split">
          <aside aria-label="Cây asset" className="ax__tree">
            <div className="ax__tree-tools">
              <label className="ax__search"><Icon name="search" size={14} /><input value={query} onChange={event => setQuery(event.target.value)} placeholder="Tìm theo tên hoặc đường dẫn…" aria-label="Tìm asset" data-filter /></label>
              <select aria-label="Eligibility" className="ax__select" value={eligibility} onChange={event => setEligibility(event.target.value)}>
                {ELIGIBILITY_OPTIONS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
            </div>
            <div role="tree" className="ax__tree-body">
              {assetsQuery.isPending ? <div style={{padding: 12}}><div className="dp-skeleton" style={{height: 14, marginBottom: 8}} /><div className="dp-skeleton" style={{height: 14, width: '70%'}} /></div> : null}
              {rows.map(({entry, depth, open: isOpen, count, mark}) => (
                <div
                  key={entry.key}
                  role="treeitem"
                  tabIndex={0}
                  aria-level={depth + 1}
                  aria-expanded={entry.children.length > 0 ? isOpen : undefined}
                  aria-selected={entry.key === selectedKey}
                  className={`ax__node${entry.key === selectedKey ? ' is-sel' : ''}`}
                  style={{paddingLeft: 8 + depth * 16}}
                  onClick={() => pick(entry)}
                  onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); pick(entry); } else if (event.key === 'ArrowRight' && entry.children.length > 0 && !isOpen) toggle(entry.key); else if (event.key === 'ArrowLeft' && isOpen) toggle(entry.key); }}
                >
                  {entry.children.length > 0 ? <button type="button" className="ax__twisty" aria-label={isOpen ? 'Thu gọn' : 'Mở rộng'} onClick={event => { event.stopPropagation(); toggle(entry.key); }}><Icon name={isOpen ? 'chevDown' : 'chevRight'} size={14} /></button> : <span className="ax__twisty" />}
                  {entry.kind === 'source' ? <span className="ax__src" aria-hidden="true">{(CONNECTOR_LABELS[sources.get(entry.sourceId)?.connector_key ?? ''] ?? '··').slice(0, 2)}</span> : <span className="ax__dot" aria-hidden="true" style={{background: entry.asset ? ELIG_COLOR[entry.asset.eligibility_state] : undefined}} />}
                  <span className="ax__name" title={entry.name}>{entry.name}</span>
                  {mark ? <span className="ax__mark" title={mark} aria-label={mark} /> : null}
                  {count !== null ? <span className="ax__count">{count}</span> : null}
                </div>
              ))}
              {assetsQuery.isSuccess && rows.length === 0 ? <div className="ax__none">{latest.length === 0 ? 'Chưa có asset — chạy Discover trên một nguồn' : 'Không có nút khớp bộ lọc'}</div> : null}
            </div>
            <div className="ax__tree-foot">Danh sách rút gọn · {leafTotal} asset của {tree.roots.length} nguồn</div>
          </aside>

          <section aria-label="Danh sách asset" className="ax__main">
            <div className="ax__summary">
              <div className="ax__crumbs">{crumbs.map((crumb, index) => <span key={`${crumb}-${index}`}>{index > 0 ? <Icon name="chevRight" size={12} /> : null}<b>{crumb}</b></span>)}</div>
              <div className="ax__stats">{ELIG_ORDER.map(key => <div key={key}><i aria-hidden="true" style={{background: ELIG_COLOR[key]}} /><b>{counts[key] ?? 0}</b><span>{ELIGIBILITY[key]}</span></div>)}</div>
              <div role="img" aria-label={ELIG_ORDER.map(key => `${ELIGIBILITY[key]} ${counts[key] ?? 0}`).join(', ')} className="ax__stack">
                {total === 0 ? <span className="ax__stack-empty" /> : ELIG_ORDER.filter(key => (counts[key] ?? 0) > 0).map(key => <span key={key} title={`${ELIGIBILITY[key]}: ${counts[key]}`} style={{flex: counts[key], background: ELIG_COLOR[key]}} />)}
              </div>
            </div>
            <div className="ax__table-wrap">
              <div className="ax__table">
                <div className="ax__row ax__row--head"><span>Tên</span><span>Loại</span><span>Trạng thái</span><span>Lý do</span><span>Sửa lần cuối</span></div>
                {shownEntries.map(entry => {
                  const asset = entry.asset;
                  const container = entry.children.length > 0;
                  const agg = container ? countsOf(descendants(tree, entry.key)) : null;
                  const openRow = () => { if (container) { setSelected(entry.key); if (!open.has(entry.key)) toggle(entry.key); } else if (asset) void navigate(`/sources/assets/${asset.asset_id}`); };
                  return (
                    <div key={entry.key} role="button" tabIndex={0} className="ax__row" onClick={openRow} onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); openRow(); } }}>
                      <span className="ax__ident"><Icon name={container ? 'pkg' : asset?.kind === 'COLLECTION' ? 'db' : 'file'} size={15} />
                        <span className="ax__ident-text"><span title={asset?.identity ?? entry.name}>{entry.name}</span>{asset && assetSubtitle(asset) ? <small>{assetSubtitle(asset)}</small> : container ? <small>{entry.children.length} mục con</small> : null}</span></span>
                      <span className="ax__kind">{KIND_LABEL[asset?.kind ?? 'SOURCE'] ?? asset?.kind}</span>
                      <span>{container && agg ? <span className="ax__agg">{aggregateText(agg)}</span> : asset ? <StatusBadge code={asset.eligibility_state} label={ELIGIBILITY[asset.eligibility_state]} variant={ELIGIBILITY_VARIANT[asset.eligibility_state]} size="sm" /> : null}</span>
                      <span className="ax__reason" title={asset?.eligibility_reason}>{reasonText(asset?.eligibility_reason)}</span>
                      <span className="ax__time">{formatStamp(modifiedAt(asset) ?? asset?.candidate_created_at)}</span>
                    </div>
                  );
                })}
                {assetsQuery.isSuccess && shownEntries.length === 0 ? <div className="ax__none ax__none--pad">Không có asset khớp bộ lọc trong nút này</div> : null}
              </div>
            </div>
          </section>
        </div>
      )}

      <Drawer
        open={Boolean(assetId)}
        onClose={() => void navigate('/sources/assets')}
        size={720}
        destroyOnHidden
        title={drawerEntry?.asset ? <span className="ax__dtitle"><strong title={drawerEntry.asset.identity}>{assetTitle(drawerEntry.asset)}</strong><span className="ax__row-inline">{KIND_LABEL[drawerEntry.asset.kind] ?? drawerEntry.asset.kind}{assetSubtitle(drawerEntry.asset) ? ` · ${assetSubtitle(drawerEntry.asset)}` : ''}<StatusBadge code={drawerEntry.asset.eligibility_state} label={ELIGIBILITY[drawerEntry.asset.eligibility_state]} variant={ELIGIBILITY_VARIANT[drawerEntry.asset.eligibility_state]} size="sm" /></span></span> : 'Chi tiết asset'}
        footer={drawerEntry?.asset ? (
          <div className="ax__dfoot">
            <button type="button" className="dp-btn" onClick={() => void navigate('/sources/assets')}>Đóng</button>
            {drawerEntry.asset.eligibility_state === 'NEEDS_REVIEW' && drawerEntry.asset.candidate_id ? <Link className="dp-btn dp-btn--primary" to={`/sources/approvals/${drawerEntry.asset.candidate_id}`}>Mở candidate để duyệt</Link> : null}
          </div>
        ) : null}
      >
        {drawerEntry?.asset ? <AssetDrawerBody asset={drawerEntry.asset} tree={tree} entry={drawerEntry} sourceName={sources.get(drawerEntry.sourceId)?.source_key ?? drawerEntry.sourceId} /> : assetsQuery.isPending ? <div className="dp-skeleton" style={{height: 160}} /> : (
          <div role="alert" className="ax__panel ax__panel--plain"><strong>Không tìm thấy asset</strong><span className="ax__faint">Asset không thuộc candidate mới nhất của nguồn hoặc không thuộc tổ chức hiện tại.</span><button type="button" className="dp-btn" onClick={() => void navigate('/sources/assets')}>Về danh sách</button></div>
        )}
      </Drawer>
    </div>
  );
}
/** The provider's own modification time (Drive `modified_at`), when discovery recorded one. */
function modifiedAt(asset: ExplorerAsset | null | undefined): string | undefined {
  const value = (asset?.technical_metadata as Record<string, unknown> | undefined)?.modified_at;
  return typeof value === 'string' ? value : undefined;
}

function KV({k, children}: {k: string; children: React.ReactNode}) {
  return <div className="ax__kv"><code>{k}</code><span>{children}</span></div>;
}

function AssetDrawerBody({asset, entry, tree, sourceName}: {asset: ExplorerAsset; entry: TreeEntry; tree: Tree; sourceName: string}) {
  const [tab, setTab] = useState<DrawerTab>('tech');
  const tech = flatten(asset.technical_metadata);
  const prov = flatten(sanitize(asset.provenance));
  const notes: string[] = [...(asset.warnings ?? [])];
  if (asset.eligibility_state !== 'ELIGIBLE' && asset.eligibility_reason) notes.unshift(`${asset.eligibility_state}: ${asset.eligibility_reason}`);
  const path = [...ancestorsOf(tree, entry.key).reverse(), entry.key].map(key => tree.entries.get(key)!.name);
  const tabs: [DrawerTab, string, number | null][] = [['tech', 'Kỹ thuật', null], ['prov', 'Provenance', null], ['cand', 'Candidate', null], ['warn', 'Cảnh báo', notes.length || null]];
  const m = (asset.technical_metadata ?? {}) as Record<string, unknown>;
  return (
    <div className="ax__drawer">
      <dl className="ax__facts">
        <div><dt>Nguồn</dt><dd>{sourceName}</dd></div>
        <div><dt>Vị trí</dt><dd>{typeof m.path === 'string' ? m.path : path.join(' › ')}</dd></div>
        <div><dt>Trạng thái</dt><dd><StatusBadge code={asset.eligibility_state} label={ELIGIBILITY[asset.eligibility_state]} variant={ELIGIBILITY_VARIANT[asset.eligibility_state]} size="sm" /> {reasonText(asset.eligibility_reason)}</dd></div>
        {typeof m.size === 'number' ? <div><dt>Kích thước</dt><dd>{formatBytes(m.size)}</dd></div> : null}
        {modifiedAt(asset) ? <div><dt>Sửa lần cuối</dt><dd>{formatStamp(modifiedAt(asset))}</dd></div> : null}
        <div><dt>Phát hiện lúc</dt><dd>{formatStamp(asset.candidate_created_at)} · {asset.fact_origin === 'INFERRED' ? 'suy ra từ mẫu' : 'quan sát trực tiếp'}</dd></div>
      </dl>
      <div role="tablist" aria-label="Chi tiết asset" className="ax__tabs">
        {tabs.map(([key, label, n]) => <button key={key} type="button" role="tab" aria-selected={tab === key} className={tab === key ? 'is-on' : ''} onClick={() => setTab(key)}>{label}{n ? <span>{n}</span> : null}</button>)}
      </div>
      {tab === 'tech' ? (
        <div className="ax__kvs">
          <KV k="identity"><code className="ax__wrap">{asset.identity}</code></KV>
          <KV k="source">{sourceName}</KV>
          <KV k="path">{path.join(' › ')}</KV>
          <KV k="fact_origin">{asset.fact_origin ?? '—'}</KV>
          {tech.length === 0 ? <KV k="technical_metadata"><span className="ax__faint">Không có thuộc tính kỹ thuật.</span></KV> : tech.map(item => <KV key={item.k} k={item.k}><code className="ax__wrap">{item.v}</code></KV>)}
        </div>
      ) : null}
      {tab === 'prov' ? (
        <div className="ax__kvs">
          {asset.policy_version ? <KV k="policy_version"><code>{asset.policy_version}</code></KV> : null}
          {prov.length === 0 ? <KV k="provenance"><span className="ax__faint">Backend không trả provenance cho asset này.</span></KV> : prov.map(item => <KV key={item.k} k={item.k}>{/(_id|_ref)$/.test(item.k) && item.v.length >= 16 ? <IdChip value={item.v} head={12} tail={4} /> : <code className="ax__wrap">{item.v}</code>}</KV>)}
        </div>
      ) : null}
      {tab === 'cand' ? (
        asset.candidate_id ? (
          <div className="ax__kvs">
            <KV k="candidate_id"><IdChip value={asset.candidate_id} head={12} tail={4} /></KV>
            {asset.candidate_checksum ? <KV k="candidate_checksum"><IdChip value={asset.candidate_checksum} head={12} tail={4} /></KV> : null}
            {asset.candidate_version ? <KV k="candidate_version">{CHANGE_LABEL[asset.candidate_version] ?? asset.candidate_version} <code>{asset.candidate_version}</code></KV> : null}
            <KV k="candidate_created_at">{formatStamp(asset.candidate_created_at)}</KV>
          </div>
        ) : <div className="ax__none ax__none--pad"><b>Không có candidate.</b><br />Asset này không được tạo candidate để bàn giao.</div>
      ) : null}
      {tab === 'warn' ? (
        notes.length === 0 ? <div className="ax__none ax__none--pad">Không có cảnh báo cho asset này.</div> : (
          <div className="ax__notes">{notes.map(note => <div key={note} role="note" className="ax__note"><Icon name="tri" size={16} /><span>{note}</span></div>)}</div>
        )
      ) : null}
    </div>
  );
}
