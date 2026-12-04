import {keepPreviousData, useQuery, useQueryClient} from '@tanstack/react-query';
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
} from './entities.model';
import {reasonLabel} from '../../../shared/labels/entityLabels';
import '../../../shared/styles/processing-runs.css';
import '../../../shared/styles/entities.css';
import {Pager} from '../../../shared/ui/Pager';

function SourceBadges({card}: {card: EntityCard}) {
  return <span className="en-srcs">{card.sources.map((name, index) => <span key={`${name}-${index}`} title={card.assets[index] ?? undefined}><span aria-hidden="true">{monogram(name)}</span>{name}</span>)}</span>;
}

const ENTITY_PAGE = 24;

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
  const [page, setPage] = useState(1);
  const listQuery = useQuery({...entityQueries.page(session, filters, (page - 1) * ENTITY_PAGE), enabled: ready, placeholderData: keepPreviousData});
  const items = listQuery.data?.items ?? [];
  const total = listQuery.data?.total ?? 0;
  const loadingList = listQuery.isPending && ready;
  const change = (patch: Partial<EntityFilters>) => { setFilters({...filters, ...patch}); setPage(1); };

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
        title="Entities"
        description="Source data resolved into canonical entities and linked across sources."
        live={<LiveIndicator updatedAt={updatedAt} refreshing={summaryQuery.isFetching || Boolean(status?.refreshing)} onRefresh={() => void client.invalidateQueries({queryKey: ['outputs', 'entities']})} />}
      />

      {failure ? <section className="en-card en-pad"><NotConfiguredState title={failure.kind === 'forbidden' ? 'Not authorized to view entities' : failure.kind === 'error' ? 'Could not load entity resolution results' : 'Entity resolution is not enabled'} code={failure.code} /><button type="button" className="dp-btn" onClick={() => void summaryQuery.refetch()}>Retry</button></section> : null}
      {summaryQuery.isPending ? <div className="en-skel" aria-hidden="true"><div className="dp-skeleton" style={{height: 96}} /><div className="dp-skeleton" style={{height: 120}} /><div className="dp-skeleton" style={{height: 320}} /></div> : null}

      {status?.state === 'BUILDING' ? (
        <section role="status" aria-live="polite" className="en-build">
          <span><Icon name="refresh" size={16} className="dp-spin" />Preparing entity data ({status.done}/{status.total})…</span>
          <span role="progressbar" aria-valuenow={buildPercent(status)} aria-valuemin={0} aria-valuemax={100} className="sg-bar__track"><span style={{width: `${buildPercent(status)}%`}} /></span>
        </section>
      ) : null}
      {status?.state === 'ERROR' ? (
        <div role="alert" className="pr-note pr-note--warning en-alert"><Icon name="alert" size={16} /><span><b>Preparing entity data failed.</b>{status.error ? <> Code <code>{status.error}</code>.</> : null}</span><button type="button" className="dp-btn dp-btn--sm pr-push" onClick={() => void summaryQuery.refetch()}>Retry</button></div>
      ) : null}
      {status?.state === 'IDLE' ? (
        <div role="note" className="pr-note pr-note--running"><Icon name="info" size={16} /><span><b>No entity data yet.</b> Run entity resolution in Stage Orchestration.</span><Link className="dp-btn dp-btn--sm pr-push" to="/pipeline/stages">Stage Orchestration</Link><button type="button" className="dp-btn dp-btn--sm" onClick={() => void summaryQuery.refetch()}>Load data</button></div>
      ) : null}

      {summary && ready ? (
        <>
          <section aria-label="Contributing sources" className="en-card"><div className="en-card__title">Contributing sources</div>
            <div className="en-sources">{summary.sources.map(source => (
              <div key={source.source_display_name} className="en-source">
                <span className="en-source__name"><span aria-hidden="true" className="pr-mono-tile">{monogram(source.source_display_name)}</span><b>{source.source_display_name}</b></span>
                <div className="en-source__nums"><div><b>{fmt(source.assets)}</b><span>assets</span></div><div><b>{fmt(source.records)}</b><span>records</span></div><div><b>{fmt(source.members)}</b><span>candidate records</span></div></div>
              </div>
            ))}{summary.sources.length === 0 ? <p className="pr-muted en-pad">No sources yet.</p> : null}</div></section>

          <div className="en-kpis">
            <section className="en-card" aria-label="Entities by type"><div className="en-card__title">Entities by type</div>
              <div className="en-types">{TYPE_ORDER.map(type => <div key={type}><span style={{color: TYPE_META[type]!.color}}><Icon name={TYPE_META[type]!.icon as IconName} size={15} /></span><div><b>{fmt(typeCounts[type] ?? 0)}</b><span>{TYPE_META[type]!.label}</span></div></div>)}</div></section>
            <section className="en-card" aria-label="Cross-source links"><div className="en-card__title">Cross-source links</div>
              <div className="en-stat"><b>{fmt(summary.cross_source?.entities_mentioned_in_documents ?? 0)}</b><span>entities mentioned in documents</span></div>
              <div className="en-stat"><b>{fmt(summary.cross_source?.documents_linked_to_records ?? 0)}</b><span>documents linked to records</span></div></section>
            <section className="en-card" aria-label="Review"><div className="en-card__title">Review</div>
              <div className="en-stat"><b><span className="en-dot en-dot--review" />{fmt(pending)}</b><span>pending</span></div>
              <div className="en-stat"><b><span className="en-dot en-dot--ok" />{fmt(summary.reviews_approved ?? 0)}</b><span>approved</span></div>
              <div className="en-stat"><b><span className="en-dot en-dot--bad" />{fmt(summary.reviews_rejected ?? 0)}</b><span>rejected</span></div></section>
          </div>

          <div className="en-charts">
            <section className="en-card" aria-label="Relations by type"><div className="en-card__head"><h2>Relations by type</h2></div>
              <div className="en-bars">{relations.map(item => <div key={item.key} className="en-bar"><span title={item.key}>{RELATION_LABEL[item.key] ?? item.key}</span><span className="sg-bar__track"><span style={{width: `${item.width}%`}} /></span><b>{fmt(item.n)}</b></div>)}{relations.length === 0 ? <p className="pr-muted">No relations yet.</p> : null}</div></section>
            <section className="en-card" aria-label="Decisions by zone"><div className="en-card__head"><h2>Decisions by zone</h2></div>
              <div className="en-bars">
                <div role="img" aria-label={zones.map(([zone, n]) => `${ZONES[zone]?.label ?? zone} ${n}`).join(', ') || 'No decisions yet'} className="pr-steps__bar" style={{height: 12}}>{zones.map(([zone, n]) => <span key={zone} title={`${ZONES[zone]?.label ?? zone}: ${n}`} className="pr-seg" style={{flex: `${n} 0 0`, background: ZONES[zone]?.color ?? 'var(--color-neutral-fg)'}} />)}</div>
                <div className="en-legend">{zones.map(([zone, n]) => <span key={zone}><span aria-hidden="true" style={{background: ZONES[zone]?.color}} />{ZONES[zone]?.label ?? zone} <b>{fmt(n)}</b>{zoneTotal ? ` (${Math.round(n / zoneTotal * 100)}%)` : ''}</span>)}</div>
                <span className="en-lbl">Top reasons</span>
                {reasons.map(item => <div key={item.key} className="en-reason" title={item.key}><span>{reasonLabel(item.key.slice(item.key.indexOf(':') + 1))}</span><b>{fmt(item.n)}</b></div>)}
              </div></section>
            <section className="en-card" aria-label="Entity size"><div className="en-card__head"><h2>Records per entity</h2></div>
              <div className="en-hist"><div className="en-hist__bars">{hist.map(bucket => (
                <div key={bucket.label} className="en-hist__col"><span>{fmt(bucket.total)}</span>
                  <div className="en-hist__stack" style={{height: `${Math.max(2, Math.round(bucket.total / histMax * 100))}px`}}>{bucket.segments.filter(segment => segment.n > 0).map(segment => <span key={segment.type} title={`${typeLabel(segment.type)}: ${fmt(segment.n)}`} style={{flex: `${segment.n} 0 0`, background: TYPE_META[segment.type]!.color}} />)}</div>
                  <i>{bucket.label}</i></div>
              ))}</div>
                <div className="en-legend">{TYPE_ORDER.map(type => <span key={type}><span aria-hidden="true" style={{background: TYPE_META[type]!.color}} />{TYPE_META[type]!.label}</span>)}</div></div></section>
          </div>


          <section aria-label="Entities" className="en-card">
            <div className="en-toolbar">
              <label className="pr-search"><Icon name="search" size={14} /><input value={typed} onChange={event => { setTyped(event.target.value); change({q: event.target.value.trim()}); }} placeholder="customer ID, order ID, email…" aria-label="Search entities" /></label>
              <div role="radiogroup" aria-label="Entity type" className="pr-seg-ctl">
                <button type="button" role="radio" aria-checked={filters.type === ''} className={filters.type === '' ? 'is-on' : ''} onClick={() => change({type: ''})}>All<span>{fmt(totalEntities)}</span></button>
                {TYPE_ORDER.map(type => <button key={type} type="button" role="radio" aria-checked={filters.type === type} className={filters.type === type ? 'is-on' : ''} onClick={() => change({type})}>{TYPE_META[type]!.label}<span>{fmt(typeCounts[type] ?? 0)}</span></button>)}
              </div>
              {FACETS.map(facet => <button key={facet.value} type="button" aria-pressed={filters.facet === facet.value} className={`pr-pill${filters.facet === facet.value ? ' is-on' : ''}`} onClick={() => change({facet: filters.facet === facet.value ? '' : facet.value})}>{filters.facet === facet.value ? <Icon name="check" size={12} strokeWidth={2.5} /> : null}{facet.label}</button>)}
              <span style={{flex: 1}} />
              <div role="radiogroup" aria-label="View" className="pr-seg-ctl">
                {([['cards', 'Card'], ['table', 'Table']] as const).map(([key, label]) => <button key={key} type="button" role="radio" aria-checked={view === key} className={view === key ? 'is-on' : ''} onClick={() => setView(key)}>{label}</button>)}
              </div>
            </div>

            {view === 'cards' ? (
              <div className="en-cards">{items.map(card => (
                <Link key={card.entity_id} to={`/outputs/entities/${encodeURIComponent(card.entity_id)}`} aria-label={card.title} className="en-entity">
                  <span className="en-entity__top"><span className="en-entity__icon" style={{color: TYPE_META[card.entity_type]?.color}}><Icon name={(TYPE_META[card.entity_type]?.icon ?? 'pkg') as IconName} size={16} /></span>
                    <span className="en-entity__title"><b>{card.title}</b><i>{card.subtitle ?? typeLabel(card.entity_type)}</i></span>
                    {card.in_review ? <span className="en-review"><Icon name="scan" size={10} />In review</span> : null}</span>
                  <SourceBadges card={card} />
                  <span className="en-entity__rels">{card.relation_summary.map(rel => <span key={`${rel.type}-${rel.direction}`}>{relationText(rel.type, rel.direction)}: {fmt(rel.count)}</span>)}<span className="en-entity__meta">{card.member_count} records</span></span>
                </Link>
              ))}</div>
            ) : (
              <div className="en-scroll"><div className="en-table">
                <div className="en-trow en-trow--head"><span>Kind</span><span>Entities</span><span>Source</span><span>Profile</span><span>Graph</span><span>Review</span></div>
                {items.map(card => (
                  <Link key={card.entity_id} to={`/outputs/entities/${encodeURIComponent(card.entity_id)}`} className="en-trow" aria-label={card.title}>
                    <span style={{color: TYPE_META[card.entity_type]?.color}}>{typeLabel(card.entity_type)}</span><span className="en-trow__title">{card.title}</span><SourceBadges card={card} /><span className="pr-mono-md">{card.member_count}</span>
                    <span className="pr-muted">{card.relation_summary.reduce((t, rel) => t + rel.count, 0)}</span><span>{card.in_review ? 'In review' : '—'}</span>
                  </Link>
                ))}
              </div></div>
            )}
            {!loadingList && items.length === 0 ? <div className="pr-empty">No entities match the filters</div> : null}
            {loadingList ? <div className="pr-empty">Loading entities…</div> : null}
            <Pager page={page} pageSize={ENTITY_PAGE} total={total} onPage={setPage} noun="entities" />
          </section>
        </>
      ) : null}
    </div>
  );
}
