import {useQueries, useQuery, useQueryClient} from '@tanstack/react-query';
import {useState} from 'react';
import {Link} from 'react-router-dom';
import {Icon, type IconName} from '../../../shared/ui/Icon';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {LiveIndicator, PageHeader} from '../../../shared/ui/PageHeader';
import {useSession} from '../../../shared/api/SessionProvider';
import {failureOf} from '../../../shared/api/failure';
import {
  buildPercent, entityQueries, FACETS, fmt, monogram, NO_FILTERS, RELATION_LABEL, readyState, relationText, sizeHistogram, sortedCounts, sum, TYPE_META, TYPE_ORDER, typeLabel, ZONES,
  type EntityCard, type EntityFilters,
} from './entitiesModel';
import {reasonLabel} from '../../../shared/labels/entityLabels';
import '../../../shared/styles/processingRuns.css';
import '../../../shared/styles/entities.css';

function SourceBadges({card}: {card: EntityCard}) {
  return <span className="en-srcs">{card.sources.map((name, index) => <span key={`${name}-${index}`} title={card.assets[index] ?? undefined}><span aria-hidden="true">{monogram(name)}</span>{name}</span>)}</span>;
}

export function EntitiesPage() {
  const {session} = useSession();
  const client = useQueryClient();
  const summaryQuery = useQuery(entityQueries.summary(session));
  const summary = summaryQuery.data;
  const failure = failureOf(summaryQuery.error);
  const status = summary?.status;
  const ready = readyState(summary);
  const [filters, setFilters] = useState<EntityFilters>(NO_FILTERS);
  const [typed, setTyped] = useState('');
  const [view, setView] = useState<'cards' | 'table'>('cards');
  const [pageCount, setPageCount] = useState(1);
  const pages = useQueries({queries: Array.from({length: pageCount}, (_, index) => ({...entityQueries.page(session, filters, index * 24), enabled: ready}))});
  const items = pages.flatMap(page => page.data?.items ?? []);
  const lastPage = pages[pages.length - 1]?.data;
  const total = pages[0]?.data?.total ?? 0;
  const loadingList = pages.some(page => page.isPending);
  const change = (patch: Partial<EntityFilters>) => { setFilters({...filters, ...patch}); setPageCount(1); };

  const totalEntities = sum(summary?.entities_by_type);
  const typeCounts = summary?.entities_by_type ?? {};
  const hist = sizeHistogram(summary?.size_distribution ?? {});
  const histMax = Math.max(1, ...hist.map(bucket => bucket.total));
  const relations = sortedCounts(summary?.relations_by_type ?? {});
  const zones = Object.entries(summary?.decisions_by_zone ?? {}).filter(([, n]) => n > 0);
  const zoneTotal = zones.reduce((t, [, n]) => t + n, 0);
  const reasons = sortedCounts(summary?.decision_reasons ?? {}, 4);
  const pending = summary?.reviews_pending ?? summary?.reviews ?? 0;
  const updatedAt = summaryQuery.dataUpdatedAt;

  return (
    <div className="en">
      <PageHeader
        overline="Kết quả xử lý · L2-M05 Entity Resolution"
        title="Thực thể"
        description="Dữ liệu các nguồn đã được hợp nhất thành thực thể chuẩn và liên kết chéo nguồn."
        actions={ready && status?.built_at ? <span className="pr-muted">Xây lúc <b className="pr-mono-md">{new Date(status.built_at).toLocaleString('vi-VN')}</b></span> : undefined}
        live={<LiveIndicator updatedAt={updatedAt} refreshing={summaryQuery.isFetching || Boolean(status?.refreshing)} onRefresh={() => void client.invalidateQueries({queryKey: ['outputs', 'entities']})} />}
      />

      {failure ? <section className="en-card en-pad"><NotConfiguredState title={failure.kind === 'forbidden' ? 'Không có quyền xem thực thể' : failure.kind === 'error' ? 'Không tải được kết quả M05' : 'Entity Resolution chưa bật'} code={failure.code} /><button type="button" className="dp-btn" onClick={() => void summaryQuery.refetch()}>Thử lại</button></section> : null}
      {summaryQuery.isPending ? <div className="en-skel" aria-hidden="true"><div className="dp-skeleton" style={{height: 96}} /><div className="dp-skeleton" style={{height: 120}} /><div className="dp-skeleton" style={{height: 320}} /></div> : null}

      {status?.state === 'BUILDING' ? (
        <section role="status" aria-live="polite" className="en-build">
          <span><Icon name="refresh" size={16} className="dp-spin" />Đang dựng chỉ mục explorer — bước {status.stage || 'khởi động'} ({status.done}/{status.total}) · <b className="pr-mono-md">{status.elapsed_seconds}s</b></span>
          <span role="progressbar" aria-valuenow={buildPercent(status)} aria-valuemin={0} aria-valuemax={100} className="sg-bar__track"><span style={{width: `${buildPercent(status)}%`}} /></span>
        </section>
      ) : null}
      {status?.state === 'ERROR' ? (
        <div role="alert" className="pr-note pr-note--warning en-alert"><Icon name="alert" size={16} /><span><b>Dựng chỉ mục explorer thất bại.</b> {status.error ?? 'Lỗi không xác định'}. Thử dựng lại.</span><button type="button" className="dp-btn dp-btn--sm pr-push" onClick={() => void summaryQuery.refetch()}>Dựng lại</button></div>
      ) : null}
      {status?.state === 'IDLE' ? (
        <div role="note" className="pr-note pr-note--running"><Icon name="info" size={16} /><span><b>Chưa dựng chỉ mục explorer.</b> Chạy Entity Resolution ở Điều phối giai đoạn, rồi dựng chỉ mục để xem thực thể.</span><Link className="dp-btn dp-btn--sm pr-push" to="/pipeline/stages">Điều phối giai đoạn</Link><button type="button" className="dp-btn dp-btn--sm" onClick={() => void summaryQuery.refetch()}>Dựng chỉ mục</button></div>
      ) : null}

      {summary && ready ? (
        <>
          <section aria-label="Nguồn tham gia" className="en-card"><div className="en-card__title">Nguồn tham gia</div>
            <div className="en-sources">{summary.sources.map(source => (
              <div key={source.source_display_name} className="en-source">
                <span className="en-source__name"><span aria-hidden="true" className="pr-mono-tile">{monogram(source.source_display_name)}</span><b>{source.source_display_name}</b><i>{source.data_kind ?? ''}</i></span>
                <div className="en-source__nums"><div><b>{fmt(source.assets)}</b><span>asset</span></div><div><b>{fmt(source.records)}</b><span>bản ghi</span></div><div><b>{fmt(source.members)}</b><span>hồ sơ vào ghép</span></div></div>
              </div>
            ))}{summary.sources.length === 0 ? <p className="pr-muted en-pad">Backend chưa công bố nguồn tham gia.</p> : null}</div></section>

          <div className="en-kpis">
            <section className="en-card" aria-label="Thực thể theo loại"><div className="en-card__title">Thực thể theo loại</div>
              <div className="en-types">{TYPE_ORDER.map(type => <div key={type}><span style={{color: TYPE_META[type]!.color}}><Icon name={TYPE_META[type]!.icon as IconName} size={15} /></span><div><b>{fmt(typeCounts[type] ?? 0)}</b><span>{TYPE_META[type]!.label}</span></div></div>)}</div></section>
            <section className="en-card" aria-label="Liên kết chéo nguồn"><div className="en-card__title">Liên kết chéo nguồn</div>
              <div className="en-stat"><b>{fmt(summary.cross_source?.entities_mentioned_in_documents ?? 0)}</b><span>thực thể được nhắc trong tài liệu</span></div>
              <div className="en-stat"><b>{fmt(summary.cross_source?.documents_linked_to_records ?? 0)}</b><span>tài liệu liên kết tới bản ghi</span></div></section>
            <section className="en-card" aria-label="Review"><div className="en-card__title">Review</div>
              <div className="en-stat"><b><span className="en-dot en-dot--review" />{fmt(pending)}</b><span>chờ duyệt</span></div>
              <div className="en-stat"><b><span className="en-dot en-dot--ok" />{fmt(summary.reviews_approved ?? 0)}</b><span>đã duyệt</span></div>
              <div className="en-stat"><b><span className="en-dot en-dot--bad" />{fmt(summary.reviews_rejected ?? 0)}</b><span>đã từ chối</span></div></section>
          </div>

          <div className="en-charts">
            <section className="en-card" aria-label="Quan hệ theo loại"><div className="en-card__head"><h2>Quan hệ theo loại</h2></div>
              <div className="en-bars">{relations.map(item => <div key={item.key} className="en-bar"><span title={item.key}>{RELATION_LABEL[item.key] ?? item.key}</span><span className="sg-bar__track"><span style={{width: `${item.width}%`}} /></span><b>{fmt(item.n)}</b></div>)}{relations.length === 0 ? <p className="pr-muted">Chưa có quan hệ.</p> : null}</div></section>
            <section className="en-card" aria-label="Quyết định theo vùng"><div className="en-card__head"><h2>Quyết định theo vùng</h2></div>
              <div className="en-bars">
                <div role="img" aria-label={zones.map(([zone, n]) => `${ZONES[zone]?.label ?? zone} ${n}`).join(', ') || 'Chưa có quyết định'} className="pr-steps__bar" style={{height: 12}}>{zones.map(([zone, n]) => <span key={zone} title={`${ZONES[zone]?.label ?? zone}: ${n}`} className="pr-seg" style={{flex: `${n} 0 0`, background: ZONES[zone]?.color ?? 'var(--color-neutral-fg)'}} />)}</div>
                <div className="en-legend">{zones.map(([zone, n]) => <span key={zone}><span aria-hidden="true" style={{background: ZONES[zone]?.color}} />{ZONES[zone]?.label ?? zone} <b>{fmt(n)}</b>{zoneTotal ? ` (${Math.round(n / zoneTotal * 100)}%)` : ''}</span>)}</div>
                <span className="en-lbl" title="decision_reasons">Lý do quyết định nhiều nhất</span>
                {reasons.map(item => <div key={item.key} className="en-reason" title={item.key}><span>{reasonLabel(item.key.slice(item.key.indexOf(':') + 1))}</span><b>{fmt(item.n)}</b></div>)}
              </div></section>
            <section className="en-card" aria-label="Kích thước thực thể"><div className="en-card__head"><h2>Kích thước thực thể</h2><span>size_distribution · số member/thực thể</span></div>
              <div className="en-hist"><div className="en-hist__bars">{hist.map(bucket => (
                <div key={bucket.label} className="en-hist__col"><span>{fmt(bucket.total)}</span>
                  <div className="en-hist__stack" style={{height: `${Math.max(2, Math.round(bucket.total / histMax * 100))}px`}}>{bucket.segments.filter(segment => segment.n > 0).map(segment => <span key={segment.type} title={`${typeLabel(segment.type)}: ${fmt(segment.n)}`} style={{flex: `${segment.n} 0 0`, background: TYPE_META[segment.type]!.color}} />)}</div>
                  <i>{bucket.label}</i></div>
              ))}</div>
                <div className="en-legend">{TYPE_ORDER.map(type => <span key={type}><span aria-hidden="true" style={{background: TYPE_META[type]!.color}} />{TYPE_META[type]!.label}</span>)}</div></div></section>
          </div>

          <div className="pr-note pr-note--neutral"><Icon name="info" size={13} /><span>Chỉ liên kết tất định theo định danh tin cậy; các cặp chỉ khớp qua SĐT/email được đưa ra người duyệt thay vì tự liên kết.</span></div>

          <section aria-label="Danh sách thực thể" className="en-card">
            <div className="en-toolbar">
              <label className="pr-search"><Icon name="search" size={14} /><input value={typed} onChange={event => { setTyped(event.target.value); change({q: event.target.value.trim()}); }} placeholder="mã khách, mã đơn, email…" aria-label="Tìm thực thể" /></label>
              <div role="radiogroup" aria-label="Loại thực thể" className="pr-seg-ctl">
                <button type="button" role="radio" aria-checked={filters.type === ''} className={filters.type === '' ? 'is-on' : ''} onClick={() => change({type: ''})}>Tất cả<span>{fmt(totalEntities)}</span></button>
                {TYPE_ORDER.map(type => <button key={type} type="button" role="radio" aria-checked={filters.type === type} className={filters.type === type ? 'is-on' : ''} onClick={() => change({type})}>{TYPE_META[type]!.label}<span>{fmt(typeCounts[type] ?? 0)}</span></button>)}
              </div>
              {FACETS.map(facet => <button key={facet.value} type="button" aria-pressed={filters.facet === facet.value} className={`pr-pill${filters.facet === facet.value ? ' is-on' : ''}`} onClick={() => change({facet: filters.facet === facet.value ? '' : facet.value})}>{filters.facet === facet.value ? <Icon name="check" size={12} strokeWidth={2.5} /> : null}{facet.label}</button>)}
              <span style={{flex: 1}} />
              <div role="radiogroup" aria-label="Kiểu hiển thị" className="pr-seg-ctl">
                {([['cards', 'Thẻ'], ['table', 'Bảng']] as const).map(([key, label]) => <button key={key} type="button" role="radio" aria-checked={view === key} className={view === key ? 'is-on' : ''} onClick={() => setView(key)}>{label}</button>)}
              </div>
            </div>

            {view === 'cards' ? (
              <div className="en-cards">{items.map(card => (
                <Link key={card.entity_id} to={`/outputs/entities/${encodeURIComponent(card.entity_id)}`} aria-label={card.title} className="en-entity">
                  <span className="en-entity__top"><span className="en-entity__icon" style={{color: TYPE_META[card.entity_type]?.color}}><Icon name={(TYPE_META[card.entity_type]?.icon ?? 'pkg') as IconName} size={16} /></span>
                    <span className="en-entity__title"><b>{card.title}</b><i>{card.subtitle ?? typeLabel(card.entity_type)}</i></span>
                    {card.in_review ? <span className="en-review"><Icon name="scan" size={10} />Đang review</span> : null}</span>
                  <SourceBadges card={card} />
                  <span className="en-entity__rels">{card.relation_summary.map(rel => <span key={`${rel.type}-${rel.direction}`}>{relationText(rel.type, rel.direction)}: {fmt(rel.count)}</span>)}<span className="en-entity__meta">{card.member_count} member · v{card.version}</span></span>
                </Link>
              ))}</div>
            ) : (
              <div className="en-scroll"><div className="en-table">
                <div className="en-trow en-trow--head"><span>Loại</span><span>Thực thể</span><span>Nguồn</span><span>Member</span><span>Quan hệ</span><span>Review</span><span>Ver</span></div>
                {items.map(card => (
                  <Link key={card.entity_id} to={`/outputs/entities/${encodeURIComponent(card.entity_id)}`} className="en-trow" aria-label={card.title}>
                    <span style={{color: TYPE_META[card.entity_type]?.color}}>{typeLabel(card.entity_type)}</span><span className="en-trow__title">{card.title}</span><SourceBadges card={card} /><span className="pr-mono-md">{card.member_count}</span>
                    <span className="pr-muted">{card.relation_summary.reduce((t, rel) => t + rel.count, 0)}</span><span>{card.in_review ? 'Đang review' : '—'}</span><span className="pr-mono-md">v{card.version}</span>
                  </Link>
                ))}
              </div></div>
            )}
            {!loadingList && items.length === 0 ? <div className="pr-empty">Không có thực thể khớp bộ lọc</div> : null}
            {loadingList ? <div className="pr-empty">Đang tải thực thể…</div> : null}
            <div className="en-foot"><span>Hiển thị {fmt(items.length)} / {fmt(total)} thực thể{lastPage?.next_offset != null ? <> · <code>next_offset={lastPage.next_offset}</code></> : null}</span>
              {lastPage?.next_offset != null ? <button type="button" className="dp-btn dp-btn--sm" onClick={() => setPageCount(pageCount + 1)}>Tải thêm</button> : null}</div>
          </section>
        </>
      ) : null}
    </div>
  );
}
