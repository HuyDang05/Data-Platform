import {keepPreviousData, useInfiniteQuery, useQuery} from '@tanstack/react-query';
import {Drawer} from 'antd';
import {useState} from 'react';
import {useSearchParams} from 'react-router-dom';
import {getAudit} from '../../../shared/api';
import {useSession} from '../../../shared/api/SessionProvider';
import {Icon} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {LiveIndicator, PageHeader} from '../../../shared/ui/PageHeader';
import {failureOf} from '../../../shared/api/failure';
import {
  actorOf, applyFilters, barsOf, EMPTY_FILTERS, initials, LAYERS, optionsOf, outcomeTone, PAGE_SIZE, presetOf, PRESETS, rangeText, ROW_LIMIT, shortId, SOURCE_NAME, SOURCE_STATE, toCsv, TONE_COLOR, TONE_LABEL, traceOf, verbOf, whenText,
  type AuditEvent, type Filters, type Preset,
} from './auditModel';
import '../../../shared/styles/controls.css';
import '../../../shared/styles/processingRuns.css';
import '../../../shared/styles/entities.css';
import './audit.css';
import {useAutoDismiss} from '../../../shared/ui/useAutoDismiss';

const clock = {now: () => Date.now()};
const OUT_ICON = {success: 'check', running: 'check', danger: 'x', neutral: 'minus'} as const;

function OutcomeTag({outcome}: {outcome: string | null | undefined}) {
  const tone = outcomeTone(outcome);
  return <span className={`au-out au-out--${tone}`}><Icon name={OUT_ICON[tone]} size={10} />{outcome ?? '—'}</span>;
}

export function AuditPage() {
  const {session} = useSession();
  const [params] = useSearchParams();
  const [preset, setPreset] = useState<Preset>('24h');
  const [anchor, setAnchor] = useState(() => clock.now());
  const [layer, setLayer] = useState(params.get('layer') ?? '');
  const [correlation, setCorrelation] = useState(params.get('correlation_id') ?? '');
  const [resource] = useState(params.get('resource') ?? '');
  const [filters, setFilters] = useState<Filters>(EMPTY_FILTERS);
  const [open, setOpen] = useState<AuditEvent | null>(null);
  const [toast, setToast] = useState('');
  useAutoDismiss(toast, setToast, '');

  const since = anchor - presetOf(preset).ms;
  const audit = useInfiniteQuery({
    queryKey: ['audit', 'explorer', session.organizationId, session.roles.join(','), layer, correlation, resource, preset, anchor],
    queryFn: ({pageParam, signal}) => getAudit({layer: layer ? [layer as 'L1'] : undefined, correlation_id: correlation || undefined, resource: resource || undefined, since: new Date(correlation ? 0 : since).toISOString(), cursor: pageParam, page_size: PAGE_SIZE}, signal),
    initialPageParam: null as string | null,
    placeholderData: keepPreviousData,
    getNextPageParam: page => page.next_cursor ?? undefined,
  });
  const failure = failureOf(audit.error);
  const events = (audit.data?.pages ?? []).flatMap(page => page.items);
  const sources = audit.data?.pages[0]?.sources ?? {};
  const horizon = correlation ? Math.min(since, ...events.map(event => Date.parse(event.timestamp)).filter(Number.isFinite)) : since;
  const visible = applyFilters(events, filters, horizon, preset, anchor);
  const rows = visible.slice(0, ROW_LIMIT);
  const bars = barsOf(applyFilters(events, {...filters, bucket: -1}, horizon, preset, anchor), preset, anchor);
  const maxBar = Math.max(1, ...bars.map(bar => bar.total));
  const picked = filters.bucket >= 0 ? bars[filters.bucket] : undefined;
  const filtered = !!(filters.actor || filters.action || filters.outcome || filters.q || filters.bucket >= 0 || layer || correlation);
  const patch = (change: Partial<Filters>) => setFilters(current => ({...current, ...change}));
  const refresh = () => { setAnchor(clock.now()); void audit.refetch(); };
  const clear = () => { setFilters(EMPTY_FILTERS); setLayer(''); setCorrelation(''); };

  const trace = useQuery({
    queryKey: ['audit', 'trace', session.organizationId, open?.correlation_id],
    queryFn: ({signal}) => getAudit({correlation_id: open!.correlation_id!, page_size: PAGE_SIZE}, signal),
    enabled: !!open?.correlation_id,
  });
  const steps = open?.correlation_id ? traceOf(trace.data?.items ?? []) : open ? traceOf([open]) : [];

  const csv = () => {
    try {
      const url = URL.createObjectURL(new Blob([toCsv(visible)], {type: 'text/csv'}));
      const link = document.createElement('a'); link.href = url; link.download = 'audit-events.csv'; link.click();
      setTimeout(() => URL.revokeObjectURL(url), 500);
    } catch { /* download blocked */ }
    setToast(`Đã xuất ${visible.length} sự kiện ra CSV`);
  };
  const select = (key: 'actor' | 'action' | 'outcome', label: string, all: string, values: string[]) => (
    <select key={key} className="sm-select" aria-label={label} value={filters[key]} onChange={event => patch({[key]: event.target.value, bucket: -1})}><option value="">{all}</option>{values.map(value => <option key={value} value={value}>{value}</option>)}</select>
  );
  const sourceList = Object.entries(sources);

  return (
    <div className="en au">
      <PageHeader overline="L5-M07 · Audit & Activity" title="Audit & Activity" description="Ai đã làm gì, khi nào, với tài nguyên nào — tra theo correlation ID xuyên layer"
        actions={<button type="button" className="dp-btn" onClick={csv} disabled={visible.length === 0}><Icon name="copy" size={14} />Xuất CSV</button>}
        live={<LiveIndicator updatedAt={audit.dataUpdatedAt} refreshing={audit.isFetching} onRefresh={refresh} />} />
      {failure ? (
        <section className="en-card en-pad"><NotConfiguredState title={failure.kind === 'forbidden' ? 'Bạn không có quyền xem audit' : failure.kind === 'error' ? 'Không tải được audit' : 'Nguồn audit chưa bật'} code={failure.code} />
          <span className="pr-muted">{failure.kind === 'forbidden' ? 'Cần một trong các role OPERATOR, AUDITOR hoặc DATA_STEWARD.' : 'Các trang khác vẫn dùng được.'}</span></section>
      ) : null}
      {audit.isPending ? <div className="en-skel" aria-hidden="true"><div className="dp-skeleton" style={{height: 64}} /><div className="dp-skeleton" style={{height: 160}} /><div className="dp-skeleton" style={{height: 320}} /></div> : null}

      {audit.data ? (
        <>
          <section className="en-card au-filters" aria-label="Bộ lọc">
            <label className="au-search"><Icon name="search" size={16} /><input aria-label="Tìm" value={filters.q} placeholder="Dán correlation ID / resource / action…" onChange={event => patch({q: event.target.value, bucket: -1})} /></label>
            <div className="au-filters__row">
              <div role="radiogroup" aria-label="Khoảng thời gian" className="au-seg">{PRESETS.map(item => <button key={item.key} type="button" role="radio" aria-checked={preset === item.key} onClick={() => { setPreset(item.key); setAnchor(clock.now()); patch({bucket: -1}); }}>{item.label}</button>)}</div>
              {select('actor', 'Actor', 'Mọi actor', optionsOf(events, actorOf))}
              {select('action', 'Action', 'Mọi action', optionsOf(events, event => verbOf(event.action)))}
              <select className="sm-select" aria-label="Layer" value={layer} onChange={event => { setLayer(event.target.value); patch({bucket: -1}); }}><option value="">Mọi layer</option>{LAYERS.map(item => <option key={item} value={item}>{item}</option>)}</select>
              {select('outcome', 'Kết quả', 'Mọi kết quả', optionsOf(events, event => event.outcome ?? '—'))}
              {filtered ? <button type="button" className="dp-btn dp-btn--sm" onClick={clear}>Xóa bộ lọc</button> : null}
            </div>
            {correlation ? <div className="au-chip">correlation_id <IdChip value={correlation} /><button type="button" aria-label="Bỏ lọc correlation_id" onClick={() => setCorrelation('')}><Icon name="x" size={12} /></button></div> : null}
          </section>

          <section className="en-card" aria-label="Biểu đồ sự kiện"><div className="en-card__head"><h2>{preset === '7d' ? 'Số sự kiện theo nửa ngày' : preset === '1h' ? 'Số sự kiện theo 5 phút' : 'Số sự kiện theo giờ'}</h2>{picked ? <span className="au-range">{rangeText(picked)}</span> : null}<span className="pr-muted">Bấm các cột để chọn khung thời gian</span></div>
            <div className="au-chart"><div className="au-bars">{bars.map(bar => (
              <button key={bar.index} type="button" aria-pressed={filters.bucket === bar.index} aria-label={`${bar.label}: ${bar.total} sự kiện`} title={`${bar.label} · ${bar.total} sự kiện · ${bar.segs.map(seg => `${seg.tone} ${seg.n}`).join(', ')}`}
                className={filters.bucket === bar.index ? 'is-on' : undefined} style={{opacity: filters.bucket >= 0 && filters.bucket !== bar.index ? 0.45 : 1}} onClick={() => patch({bucket: filters.bucket === bar.index ? -1 : bar.index})}>
                {bar.segs.map(seg => <span key={seg.tone} style={{height: `${Math.max(2, (seg.n / maxBar) * 72)}px`, background: TONE_COLOR[seg.tone]}} />)}</button>
            ))}</div>
            <div className="au-axis">{bars.map(bar => <span key={bar.index}>{bar.index % 3 === 0 ? bar.label : ''}</span>)}</div>
            <div className="au-legend">{(Object.keys(TONE_LABEL) as (keyof typeof TONE_LABEL)[]).map(tone => <span key={tone}><span aria-hidden="true" style={{background: TONE_COLOR[tone]}} />{TONE_LABEL[tone]}</span>)}</div></div></section>

          <section className="en-card" aria-label="Sự kiện">
            <div className="au-src">{sourceList.map(([key, state]) => { const info = SOURCE_STATE[state] ?? {label: state, on: false}; return <span key={key} className={info.on ? 'is-on' : undefined}><span aria-hidden="true" />{SOURCE_NAME[key] ?? key} — {info.label}</span>; })}
              <span style={{flex: 1}} /><span className="pr-muted">{rows.length} / {visible.length} sự kiện{audit.hasNextPage ? ' · còn trang chưa tải' : ''}</span></div>
            <div className="au-table" role="table" aria-label="Danh sách sự kiện"><div className="au-tr au-tr--h" role="row"><span role="columnheader">Thời điểm</span><span role="columnheader">Layer</span><span role="columnheader">Actor</span><span role="columnheader">Action</span><span role="columnheader">Tài nguyên</span><span role="columnheader">Kết quả</span><span role="columnheader">Lý do</span><span role="columnheader">Correlation ID</span></div>
              {rows.map(event => (
                <div key={event.audit_id} className="au-tr" role="row" tabIndex={0} aria-label={`${event.action} ${event.resource ?? ''}`} onClick={() => setOpen(event)} onKeyDown={key => { if (key.key === 'Enter' || key.key === ' ') { key.preventDefault(); setOpen(event); } }}>
                  <span role="cell">{whenText(event.timestamp)}</span><span role="cell" className="au-layer">{event.layer}</span>
                  <span role="cell" className="au-actor"><span aria-hidden="true">{initials(actorOf(event))}</span>{actorOf(event)}</span>
                  <span role="cell" title={event.action}>{event.action}</span>
                  <span role="cell" onClick={click => click.stopPropagation()}>{event.resource ? <IdChip value={event.resource} /> : '—'}</span>
                  <span role="cell"><OutcomeTag outcome={event.outcome} /></span><span role="cell" title={event.reason ?? ''}>{event.reason ?? '—'}</span>
                  <span role="cell">{event.correlation_id ? <button type="button" className="au-cid" title="Lọc theo correlation ID này" onClick={click => { click.stopPropagation(); setCorrelation(event.correlation_id!); patch({bucket: -1}); }}>{shortId(event.correlation_id)}</button> : '—'}</span>
                </div>
              ))}
              {visible.length === 0 ? (
                <div className="au-empty"><Icon name="search" size={22} /><b>Không có sự kiện khớp bộ lọc</b>
                  {filters.q ? <button type="button" className="dp-btn dp-btn--sm" onClick={() => { setCorrelation(filters.q.trim()); patch({q: '', bucket: -1}); }}>Tra “{filters.q.trim().slice(0, 24)}” như correlation_id trên máy chủ</button> : null}
                  {filtered ? <button type="button" className="dp-btn dp-btn--sm" onClick={clear}>Xóa bộ lọc</button> : null}</div>
              ) : null}
            </div>
            {audit.hasNextPage ? <div className="au-more"><button type="button" className="dp-btn" disabled={audit.isFetchingNextPage} onClick={() => void audit.fetchNextPage()}>{audit.isFetchingNextPage ? 'Đang tải…' : 'Tải thêm sự kiện cũ hơn'}</button></div> : null}
          </section>
        </>
      ) : null}

      <Drawer open={!!open} onClose={() => setOpen(null)} size={560} title="Correlation trace" destroyOnHidden>
        {open ? (
          <div className="au-drawer">
            <div className="au-drawer__head">{open.correlation_id ? <span>correlation_id <IdChip value={open.correlation_id} /></span> : <span className="pr-muted">Sự kiện này không mang correlation_id nên không nối được sang layer khác.</span>}
              <span className="pr-muted">{steps.length} sự kiện{steps.length ? ` · ${[...new Set(steps.map(step => step.event.layer))].join(' → ')}` : ''}</span></div>
            {trace.isPending && open.correlation_id ? <div className="dp-skeleton" style={{height: 160}} aria-hidden="true" /> : null}
            {trace.error ? <div role="alert" className="pr-note pr-note--warning"><Icon name="alert" size={16} /><span>Không tải được chuỗi correlation; hiện riêng sự kiện đã chọn.</span></div> : null}
            <ol className="au-steps">{(trace.error || !open.correlation_id ? traceOf([open]) : steps).map(({event, offset}, index, all) => {
              const tone = outcomeTone(event.outcome);
              return (
                <li key={event.audit_id}><span className="au-dot"><span className={`au-dot__d${tone === 'danger' ? ' is-sq' : ''}`} style={{background: TONE_COLOR[tone]}} />{index < all.length - 1 ? <span className="au-dot__l" /> : null}</span>
                  <div><span className="au-step__top"><span className="au-layer">{event.layer}</span><b>{event.action}</b><OutcomeTag outcome={event.outcome} /><span style={{flex: 1}} /><span className="pr-muted">{offset}</span></span>
                    <span className="pr-muted">{whenText(event.timestamp)} · {actorOf(event)}</span>
                    <div className="au-meta">{([['resource', event.resource], ['resource_kind', event.resource_kind], ['module', event.module], ['reason', event.reason], ['request_id', event.request_id], ['audit_id', event.audit_id]] as [string, string | null | undefined][]).filter(([, value]) => value).map(([key, value]) => <div key={key}><span>{key}</span><span>{value}</span></div>)}</div></div></li>
              );
            })}</ol>
            <div className="pr-muted au-foot"><Icon name="info" size={13} /> Audit không chứa payload nghiệp vụ.</div>
          </div>
        ) : null}
      </Drawer>
      {toast ? <div role="status" className="pr-toast"><Icon name="check" size={14} />{toast}<button type="button" className="dp-btn dp-btn--sm" onClick={() => setToast('')}>Đóng</button></div> : null}
    </div>
  );
}
