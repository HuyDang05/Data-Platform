import {useQueries, useQuery} from '@tanstack/react-query';
import {useState} from 'react';
import {Link, useSearchParams} from 'react-router-dom';
import {traceLineage, type LineageTrace} from '../../../shared/api';
import {Icon} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {PageHeader} from '../../../shared/ui/PageHeader';
import {queries} from '../../../shared/api/queries';
import {useSession} from '../../../shared/api/SessionProvider';
import {failureOf} from '../../../shared/api/failure';
import {
  adjacent, ANCHOR_KINDS, COMPLETENESS_TONE, defaultAnchor, DIRECTIONS, KIND_COLOR, layerOf, layout, linksOf, MAX_DEPTH, mergeTraces, NODE_H, NODE_W, shortId, STATE_TONE, STATUS_TEXT,
  type Direction, type TraceParams,
} from './lineageModel';
import '../../../shared/styles/controls.css';
import '../../../shared/styles/processingRuns.css';
import '../../../shared/styles/entities.css';
import '../../../shared/styles/quality.css';
import './lineage.css';

const ZOOMS = [0.5, 0.65, 0.8, 1, 1.25, 1.5];

export function LineagePage() {
  const {session} = useSession();
  const [search] = useSearchParams();
  const catalogQuery = useQuery(queries.catalogManifests(session));
  const fallback = defaultAnchor(catalogQuery.data, search.get('scope'));
  const urlAnchor = search.get('anchor');
  const [form, setForm] = useState<Partial<TraceParams>>({});
  const [submitted, setSubmitted] = useState<TraceParams | null>(null);
  const [cursors, setCursors] = useState<string[]>([]);
  const [picked, setPicked] = useState<string | null>(null);
  const [zoom, setZoom] = useState(3);

  const kind = form.kind ?? (search.get('kind') as TraceParams['kind'] | null) ?? fallback?.kind ?? 'MANIFEST';
  const anchor = form.anchor ?? urlAnchor ?? fallback?.anchor ?? '';
  const direction = form.direction ?? 'BOTH';
  const depth = form.depth ?? 2;
  const active: TraceParams | null = submitted ?? (anchor ? {kind, anchor, direction, depth} : null);
  const pageCursors: (string | null)[] = [null, ...cursors];
  const pages = useQueries({queries: pageCursors.map(cursor => ({
    queryKey: ['catalog', 'lineage', session.organizationId, session.roles.join(','), active, cursor],
    queryFn: ({signal}: {signal: AbortSignal}) => traceLineage({anchor_kind: active!.kind, anchor_id: active!.anchor, direction: active!.direction, depth: active!.depth, cursor}, signal),
    enabled: Boolean(active), staleTime: 30_000, retry: false,
  }))});
  const firstFailure = failureOf(pages[0]?.error);
  const loading = Boolean(active) && pages.some(page => page.isFetching && !page.data);
  const trace: LineageTrace | undefined = mergeTraces(pages.flatMap(page => (page.data ? [page.data] : [])));
  const placed = trace && trace.status === 'OK' ? layout(trace) : null;
  const selected = trace?.nodes.find(node => node.public_id === picked) ?? null;
  const scale = ZOOMS[zoom]!;

  const run = () => { if (!anchor.trim()) return; setSubmitted({kind, anchor: anchor.trim(), direction, depth}); setCursors([]); setPicked(null); };
  const fit = () => {
    if (!placed) return;
    let index = 0;
    ZOOMS.forEach((value, at) => { if (placed.width * value <= 1000) index = at; });
    setZoom(index);
  };
  const seg = <T extends string>(items: readonly {value: T; label: string}[], value: T, onPick: (next: T) => void, label: string) => (
    <div role="radiogroup" aria-label={label} className="pr-seg-ctl">{items.map(item => <button key={item.value} type="button" role="radio" aria-checked={item.value === value} className={item.value === value ? 'is-on' : undefined} onClick={() => onPick(item.value)}>{item.label}</button>)}</div>
  );

  return (
    <div className="en ln">
      <PageHeader overline="L5-M04 · Data Catalog & Lineage" title="Lineage" description="Truy vết nguồn gốc và hậu duệ của một đối tượng qua Layer 3 M04 (chỉ đọc, giới hạn số node)." />

      <section className="en-card ln-form" aria-label="Điều kiện truy vết">
        <label><span>Neo (anchor_kind)</span><select className="sm-select" aria-label="anchor_kind" value={kind} onChange={event => setForm({...form, kind: event.target.value as TraceParams['kind']})}>{ANCHOR_KINDS.map(item => <option key={item} value={item}>{item}</option>)}</select></label>
        <label className="ln-form__anchor"><span>anchor_id</span><input aria-label="anchor_id" value={anchor} placeholder="m08-manifest:<id>@<version> · l2-artifact:<id>@<v> · source:<id>" onChange={event => setForm({...form, anchor: event.target.value})} onKeyDown={event => { if (event.key === 'Enter') run(); }} /></label>
        <div><span>Hướng</span>{seg(DIRECTIONS, direction, next => setForm({...form, direction: next as Direction}), 'Hướng')}</div>
        <label><span>Độ sâu (depth): {depth} bước</span><input type="range" min={1} max={MAX_DEPTH} step={1} value={depth} aria-label="Độ sâu" onChange={event => setForm({...form, depth: Number(event.target.value)})} /></label>
        <button type="button" className="dp-btn dp-btn--primary" disabled={!anchor.trim() || loading} onClick={run}><Icon name="search" size={14} />Truy vết</button>
      </section>

      {firstFailure ? <section className="en-card en-pad"><NotConfiguredState title={firstFailure.kind === 'forbidden' ? 'Không đủ quyền đọc lineage' : firstFailure.kind === 'error' ? 'Không truy vết được lineage' : 'Lineage read chưa được mở qua gateway'} code={firstFailure.code} />
        <span className="pr-muted">Các trang Catalog và Manifest vẫn dùng được.</span></section> : null}
      {!active && !catalogQuery.isPending && !firstFailure ? <section className="en-card en-pad"><b>Chưa có neo để truy vết</b><span className="pr-muted">Nhập anchor_id (ví dụ id manifest dạng <code>m08-manifest:&lt;id&gt;@&lt;version&gt;</code>) hoặc mở từ Data Catalog.</span><Link className="dp-btn" to="/catalog">Về Data Catalog</Link></section> : null}

      {active && !firstFailure ? (
        <div className="ln-main">
          <section className="en-card ln-canvas" aria-label="Đồ thị lineage">
            <div className="ln-bar">
              <span className="pr-muted">Trái → phải: nguồn → dẫn xuất · cạnh <code>from_id</code> dẫn xuất từ <code>to_id</code></span><span style={{flex: 1}} />
              <button type="button" className="dp-btn dp-btn--sm" aria-label="Thu nhỏ" disabled={zoom === 0} onClick={() => setZoom(zoom - 1)}><Icon name="minus" size={13} /></button>
              <span className="ln-zoom">{Math.round(scale * 100)}%</span>
              <button type="button" className="dp-btn dp-btn--sm" aria-label="Phóng to" disabled={zoom === ZOOMS.length - 1} onClick={() => setZoom(zoom + 1)}><Icon name="plus" size={13} /></button>
              <button type="button" className="dp-btn dp-btn--sm" onClick={fit}>Vừa khung</button>
              {trace?.next_cursor ? <button type="button" className="dp-btn dp-btn--sm" onClick={() => setCursors([...cursors, trace.next_cursor!])}><Icon name="plus" size={13} />Mở rộng thêm</button> : null}
            </div>
            <div className="ln-scroll">
              {loading ? <div role="status" aria-live="polite" className="ln-loading"><Icon name="refresh" size={18} className="dp-spin" /><span>Đang truy vết lineage… (tối đa 500 node)</span></div> : null}
              {trace && trace.status === 'NOT_FOUND' ? <div className="ln-empty"><Icon name="search" size={22} /><b>Không tìm thấy neo</b><span>Không có đối tượng <code>{active.kind}</code> nào khớp <code>{shortId(active.anchor)}</code> (status NOT_FOUND).</span></div> : null}
              {trace && trace.status !== 'OK' && trace.status !== 'NOT_FOUND' ? <div className="ln-empty"><Icon name="alert" size={22} /><b>{STATUS_TEXT[trace.status] ?? trace.status}</b></div> : null}
              {placed ? (
                <div className="ln-graph" style={{width: placed.width * scale, height: placed.height * scale}}>
                  <div style={{width: placed.width, height: placed.height, transform: `scale(${scale})`, transformOrigin: '0 0', position: 'relative'}}>
                    <svg width={placed.width} height={placed.height} aria-hidden="true">
                      {placed.edges.map(item => (
                        <g key={item.edge.edge_id} className={`ln-edge ln-edge--${item.tone}`}><path d={item.d} fill="none" stroke="currentColor" strokeWidth={item.width} strokeDasharray={item.dash}><title>{`${item.edge.kind} · ${item.edge.state}${item.edge.required ? ' · required' : ''}${item.edge.missing_reason ? ` · ${item.edge.missing_reason}` : ''}`}</title></path>
                          <polygon points={item.arrow} fill="currentColor" /><text x={item.lx} y={item.ly} textAnchor="middle" fontSize={10} fill="var(--color-text-tertiary)" fontFamily="var(--font-mono)">{item.edge.kind}</text></g>
                      ))}
                    </svg>
                    {placed.nodes.map(({node, x, y}) => (
                      <button key={node.public_id} type="button" className={`ln-node${node.public_id === picked ? ' is-sel' : ''}${node.public_id === active.anchor ? ' is-anchor' : ''}`} style={{left: x, top: y, width: NODE_W, height: NODE_H}}
                        aria-pressed={node.public_id === picked} aria-label={`${node.kind} ${node.public_id}`} onClick={() => setPicked(node.public_id)}>
                        <span className="ln-node__bar" style={{background: KIND_COLOR[node.kind] ?? KIND_COLOR.UNKNOWN}} aria-hidden="true" />
                        <span className="ln-node__top"><b>{node.kind}</b>{node.state ? <span className={`ln-state ln-state--${STATE_TONE[node.state] ?? 'neutral'}`} title="state">{node.state}</span> : null}</span>
                        <span className="ln-node__id" title={node.public_id}>{shortId(node.public_id)}</span>
                        <span className="ln-node__meta">{node.version != null ? `v${node.version} · ` : ''}{layerOf(node)}{node.catalogued ? '' : ' · ngoài catalog'}</span>
                      </button>
                    ))}
                  </div>
                </div>
              ) : null}
            </div>
            {trace ? (
              <div className="ln-foot">
                <span className={`ln-pill ln-pill--${trace.status === 'OK' ? 'success' : 'warning'}`} title="status">{trace.status}</span>
                <span className={`ln-pill ln-pill--${COMPLETENESS_TONE[trace.completeness] ?? 'neutral'}`}>{trace.completeness}</span>
                <span>{trace.nodes.length} node · {trace.edges.length} cạnh · {trace.budget.calls}/{trace.budget.max_calls} lượt đọc</span>
                {trace.budget.exhausted ? <span className="ln-pill ln-pill--warning">đã chạm giới hạn node/lượt đọc</span> : null}
                <span className="ln-missing">{trace.missing_links.map(link => <span key={link}><Icon name="alert" size={10} />{link}</span>)}</span>
              </div>
            ) : null}
          </section>

          {selected && trace ? (
            <aside className="en-card ln-side" aria-label="Xem nhanh node">
              <div className="ln-side__head"><span className="ln-node__bar" style={{background: KIND_COLOR[selected.kind] ?? KIND_COLOR.UNKNOWN}} aria-hidden="true" /><div><span>{selected.kind}</span><b title={selected.public_id}>{shortId(selected.public_id)}</b></div>
                <button type="button" className="dp-btn dp-btn--sm" aria-label="Đóng" onClick={() => setPicked(null)}><Icon name="x" size={14} /></button></div>
              <div className="ln-side__body">
                <dl className="ln-kv">
                  <div><dt>public_id</dt><dd><IdChip value={selected.public_id} /></dd></div>
                  <div><dt>version</dt><dd>{selected.version != null ? `v${selected.version}` : '—'}</dd></div>
                  <div><dt>state</dt><dd>{selected.state ?? '—'}</dd></div>
                  <div><dt>catalogued</dt><dd>{selected.catalogued ? 'có' : 'không (đầu mút ngoài catalog)'}</dd></div>
                  {selected.checksum ? <div><dt>checksum</dt><dd><IdChip value={selected.checksum} /></dd></div> : null}
                </dl>
                <div><span className="qd-lbl">safe_metadata</span>{Object.keys(selected.safe_metadata).length ? <dl className="ln-kv">{Object.entries(selected.safe_metadata).map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{typeof value === 'object' ? JSON.stringify(value) : String(value)}</dd></div>)}</dl> : <span className="pr-muted">Không có</span>}</div>
                {(() => {
                  const edges = adjacent(trace, selected.public_id);
                  return <div><span className="qd-lbl">Cạnh vào ({edges.filter(edge => edge.dir === 'vào').length}) · ra ({edges.filter(edge => edge.dir === 'ra').length})</span>
                    {edges.map((edge, index) => <button key={`${edge.otherId}-${index}`} type="button" className="ln-adj" onClick={() => setPicked(edge.otherId)}><span>{edge.dir}</span><span>{edge.kind}</span><span title={edge.otherId}>{shortId(edge.otherId)}</span></button>)}
                    {edges.length === 0 ? <span className="pr-muted">Không có cạnh nào trong đồ thị đã tải.</span> : null}</div>;
                })()}
                <div className="ln-links">{linksOf(selected).map(link => <Link key={link.to} to={link.to}>{link.label}<Icon name="arrow" size={12} /></Link>)}</div>
              </div>
            </aside>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
