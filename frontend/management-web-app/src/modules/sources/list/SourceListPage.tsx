import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {useEffect, useRef, useState} from 'react';
import {Link, useNavigate} from 'react-router-dom';
import {apiRequest, COMMAND_ROLES, isApiError, routes} from '../../../shared/api';
import {useSession} from '../../../shared/api/SessionProvider';
import {ConnectorLogo} from '../../../shared/ui/connectors/ConnectorLogo';
import type {IconName} from '../../../shared/ui/Icon';
import {Icon} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {LiveIndicator, PageHeader} from '../../../shared/ui/PageHeader';
import {StatusBadge} from '../../../shared/ui/StatusBadge';
import {
  CONNECTOR_LABELS, DISCOVERY, filterSources, isFiltered, LIFECYCLE, NO_FILTERS, publication, relativeTime,
  runAcceptedSchema, sourceKpis, sourceListQuery, VALIDATION, type SourceFilters, type SourceItem,
} from './list.model';
import './list.css';
import {Pager, usePaged} from '../../../shared/ui/Pager';

const STEPS: {icon: IconName; title: string; description: string}[] = [
  {icon: 'plug', title: 'Choose connector', description: 'Select the type of source to connect.'},
  {icon: 'shield', title: 'Configure & authenticate', description: 'Enter configuration and credentials.'},
  {icon: 'scan', title: 'Validation & Discovery', description: 'Check the connection and discover data in the source.'},
];

type Kind = 'validate' | 'discover';
interface Notice {tone: 'ok' | 'error'; text: string; runId?: string}

export function SourceListPage() {
  const {session, can} = useSession();
  const client = useQueryClient();
  const navigate = useNavigate();
  const sources = useQuery(sourceListQuery(session));
  const [filters, setFilters] = useState<SourceFilters>(NO_FILTERS);
  const [menuFor, setMenuFor] = useState<string | null>(null);
  const [hovered, setHovered] = useState<string | null>(null);
  const [copied, setCopied] = useState<string | null>(null);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [now, setNow] = useState(() => Date.now());
  const menuRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 30_000);
    return () => clearInterval(timer);
  }, []);
  useEffect(() => {
    if (!menuFor) return undefined;
    const close = (event: MouseEvent) => { if (!menuRef.current?.contains(event.target as Node)) setMenuFor(null); };
    const escape = (event: KeyboardEvent) => { if (event.key === 'Escape') setMenuFor(null); };
    document.addEventListener('mousedown', close);
    document.addEventListener('keydown', escape);
    return () => { document.removeEventListener('mousedown', close); document.removeEventListener('keydown', escape); };
  }, [menuFor]);

  const run = useMutation({
    mutationFn: ({source, kind}: {source: SourceItem; kind: Kind}) =>
      apiRequest(routes.sourceAction(source.source_id, kind), {method: 'POST', schema: runAcceptedSchema, idempotent: true}),
    onSuccess: (result, {source, kind}) => {
      setNotice({tone: 'ok', text: `${kind === 'validate' ? 'Validation' : 'Discovery'} started for ${source.display_name}.`, runId: result.data.run_id});
      void client.invalidateQueries({queryKey: ['sources']});
    },
    onError: (error, {source, kind}) => {
      const detail = isApiError(error) ? `${error.code}${error.status ? ` · HTTP ${error.status}` : ''}` : 'UNKNOWN_ERROR';
      setNotice({tone: 'error', text: `Could not send the command ${kind === 'validate' ? 'validation' : 'discovery'} cho ${source.display_name} (${detail}).`});
    },
  });

  const items = sources.data?.items ?? [];
  const visible = filterSources(items, filters);
  const kpis = sourceKpis(items);
  const owners = [...new Set(items.flatMap(item => [item.technical_owner_id, item.business_owner_id]).filter((value): value is string => Boolean(value)))].sort();
  const connectors = [...new Set(items.map(item => item.connector_key))].sort();
  const loading = sources.isPending;
  const failed = sources.isError;
  const empty = sources.isSuccess && items.length === 0;
  const canRun = can(COMMAND_ROLES.sourceRun);
  const paged = usePaged(visible, 20, JSON.stringify(filters));

  const copy = async (id: string) => {
    try { await navigator.clipboard?.writeText(id); setCopied(id); setTimeout(() => setCopied(null), 1400); } catch { /* clipboard blocked */ }
  };
  const set = (patch: Partial<SourceFilters>) => setFilters(current => ({...current, ...patch}));
  const selectProps = (label: string, key: keyof SourceFilters, allLabel: string, options: [string, string][]) => (
    <select aria-label={label} className="sl__select" value={filters[key]} onChange={event => set({[key]: event.target.value})}>
      <option value="">{allLabel}</option>
      {options.map(([value, text]) => <option key={value} value={value}>{text}</option>)}
    </select>
  );

  const kpiCards: {label: string; value: string; sub: string; danger?: boolean}[] = [
    {label: 'Total sources', value: String(kpis.total), sub: ''},
    {label: 'Active', value: String(kpis.active), sub: kpis.total ? `/ ${kpis.total}` : ''},
    {
      label: 'Failing validation',
      value: kpis.total ? String(kpis.failedCount) : '—',
      sub: kpis.latestFailed ? `latest: ${kpis.latestFailed.display_name}` : kpis.total ? 'all connections healthy' : '',
      danger: Boolean(kpis.latestFailed),
    },
    {label: 'Published', value: String(kpis.published), sub: kpis.total ? `/ ${kpis.total}` : ''},
  ];

  return (
    <div className="sl">
      <PageHeader
        title="Sources"
        description="Data sources connected to the platform"
        actions={<Link className="dp-btn dp-btn--primary" to="/sources/new"><Icon name="plus" size={14} />Create source</Link>}
        live={<LiveIndicator updatedAt={sources.dataUpdatedAt} refreshing={sources.isFetching} onRefresh={() => void sources.refetch()} />}
      />

      {notice ? (
        <div role="status" className={`sl__notice sl__notice--${notice.tone}`}>
          <Icon name={notice.tone === 'ok' ? 'ok' : 'alert'} size={16} />
          <span>{notice.text}</span>
          {notice.runId ? <Link to={`/sources/runs/${notice.runId}`}>Track progress</Link> : null}
          <button type="button" className="dp-icon-btn dp-icon-btn--sm" aria-label="Dismiss notice" onClick={() => setNotice(null)}><Icon name="x" size={14} /></button>
        </div>
      ) : null}

      <div className="sl__kpis">
        {kpiCards.map(card => (
          <div key={card.label} className="sl__kpi">
            <span className="sl__kpi-label">{card.label}</span>
            {loading ? <span className="dp-skeleton" style={{height: 22, width: 56}} /> : (
              <span className="sl__kpi-value"><b className={card.danger ? 'is-danger' : ''} title={card.value}>{failed ? '—' : card.value}</b><small>{failed ? '' : card.sub}</small></span>
            )}
          </div>
        ))}
      </div>

      <div className={`sl__bar${loading || failed || empty ? ' is-off' : ''}`}>
        <label className="sl__search">
          <Icon name="search" size={14} />
          <input value={filters.query} onChange={event => set({query: event.target.value})} placeholder="Search by source name…" aria-label="Search sources" data-filter />
        </label>
        {selectProps('Connector', 'connector', 'All connectors', connectors.map(key => [key, CONNECTOR_LABELS[key] ?? key]))}
        {selectProps('Status', 'lifecycle', 'All statuses', Object.entries(LIFECYCLE))}
        {selectProps('Validation', 'validation', 'All validation results', Object.entries(VALIDATION))}
        {selectProps('Discovery', 'discovery', 'All discovery results', Object.entries(DISCOVERY))}
        {selectProps('Owner', 'owner', 'All owners', owners.map(owner => [owner, owner]))}
        <span className="sl__spacer" />
        {isFiltered(filters) ? <button type="button" className="sl__link" onClick={() => setFilters(NO_FILTERS)}>Clear filters</button> : null}
      </div>

      {failed ? (
        <div role="alert" className="sl__panel">
          <span className="sl__panel-icon"><Icon name="alert" size={20} /></span>
          <strong>Could not load sources</strong>
          <code>{isApiError(sources.error) ? `${sources.error.code}${sources.error.status ? ` · HTTP ${sources.error.status}` : ''}` : 'SOURCES_FETCH_FAILED'}</code>
          {isApiError(sources.error) && sources.error.correlationId ? <span className="sl__corr">Request ID <IdChip value={sources.error.correlationId} /></span> : null}
          <button type="button" className="dp-btn dp-btn--primary" onClick={() => void sources.refetch()}><Icon name="refresh" size={14} />Retry</button>
        </div>
      ) : null}

      {!empty && !failed && (loading || visible.length > 0) ? (
        <section aria-label="Source list" className="sl__table">
          <div className="sl__row sl__row--head">
            <span>Source</span><span>Status</span><span>Validation</span><span>Discovery</span><span>Publishing</span><span>Owner</span><span>Last run</span>
          </div>
          {loading ? Array.from({length: 5}, (_, index) => (
            <div key={index} className="sl__row sl__row--skeleton"><div className="dp-skeleton" style={{width: 24, height: 24}} /><div className="dp-skeleton" style={{width: 220, height: 12}} /><div className="dp-skeleton" style={{flex: 1, height: 12}} /></div>
          )) : paged.items.map(item => {
            const showActions = hovered === item.source_id || menuFor === item.source_id;
            const pub = publication(item);
            const canValidate = canRun && item.allowed_actions.includes('VALIDATE');
            const canDiscover = canRun && item.allowed_actions.includes('DISCOVER');
            const busy = run.isPending && run.variables?.source.source_id === item.source_id;
            return (
              <div
                key={item.source_id}
                className={`sl__row${showActions ? ' is-hover' : ''}`}
                onMouseEnter={() => setHovered(item.source_id)}
                onMouseLeave={() => setHovered(current => (current === item.source_id ? null : current))}
                onFocus={() => setHovered(item.source_id)}
                onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setHovered(null); }}
              >
                <div className="sl__name">
                  <span className="sl__logo"><ConnectorLogo connectorKey={item.connector_key} connectorName={CONNECTOR_LABELS[item.connector_key] ?? item.connector_key} /></span>
                  <span className="sl__name-text">
                    <Link to={`/sources/${item.source_id}`}>{item.display_name}</Link>
                  </span>
                </div>
                <span><StatusBadge code={item.lifecycle} label={LIFECYCLE[item.lifecycle]} size="sm" /></span>
                <span><StatusBadge code={item.validation_state} label={VALIDATION[item.validation_state]} size="sm" /></span>
                <span><StatusBadge code={item.discovery_state} label={DISCOVERY[item.discovery_state]} size="sm" /></span>
                <span><StatusBadge code={pub.code} label={pub.label} variant={pub.variant} size="sm" /></span>
                <span className="sl__cell" title={item.technical_owner_id ?? undefined}>{item.technical_owner_id ?? '—'}</span>
                <span className="sl__time" title={item.last_run ?? undefined}>{relativeTime(item.last_run, now)}</span>
                {showActions ? (
                  <div className="sl__actions">
                    {canValidate ? <button type="button" className="sl__act" disabled={busy} onClick={() => run.mutate({source: item, kind: 'validate'})}><Icon name="ok" size={13} />Validate</button> : null}
                    {canDiscover ? <button type="button" className="sl__act" disabled={busy} onClick={() => run.mutate({source: item, kind: 'discover'})}><Icon name="scan" size={13} />Discovery</button> : null}
                    <div className="sl__menu-wrap" ref={menuFor === item.source_id ? menuRef : undefined}>
                      <button type="button" className="sl__more" aria-label="More actions" aria-haspopup="menu" aria-expanded={menuFor === item.source_id} onClick={() => setMenuFor(current => (current === item.source_id ? null : item.source_id))}><Icon name="more" size={14} /></button>
                      {menuFor === item.source_id ? (
                        <div role="menu" className="sl__menu">
                          <button type="button" role="menuitem" onClick={() => { setMenuFor(null); void navigate(`/sources/${item.source_id}`); }}><Icon name="info" size={14} />View details</button>
                          <button type="button" role="menuitem" onClick={() => { void copy(item.source_id); setMenuFor(null); }}><Icon name="clip" size={14} />Copy source ID</button>
                        </div>
                      ) : null}
                    </div>
                  </div>
                ) : null}
              </div>
            );
          })}
          <Pager {...paged.pager} noun="sources" />
          {copied ? <div className="sl__foot"><span className="sl__copied" role="status">Source ID copied</span></div> : null}
        </section>
      ) : null}

      {sources.isSuccess && !empty && visible.length === 0 ? (
        <div className="sl__panel sl__panel--plain">
          <strong>No sources match the filters</strong>
          <button type="button" className="dp-btn" onClick={() => setFilters(NO_FILTERS)}>Clear filters</button>
        </div>
      ) : null}

      {empty ? (
        <section aria-label="No sources yet" className="sl__empty">
          <div className="sl__empty-head"><h2>No data sources yet</h2><p>A new source goes through three steps before its data can enter the pipeline.</p></div>
          <div className="sl__steps">
            {STEPS.map((step, index) => (
              <div key={step.title} className="sl__step-wrap">
                {index > 0 ? <Icon name="arrow" size={20} className="sl__step-arrow" /> : null}
                <div className="sl__step"><span className="sl__step-n">{index + 1}</span><span className="sl__step-icon"><Icon name={step.icon} size={20} /></span><strong>{step.title}</strong><span>{step.description}</span></div>
              </div>
            ))}
          </div>
          <Link className="dp-btn dp-btn--primary" to="/sources/new"><Icon name="plus" size={14} />Create your first source</Link>
        </section>
      ) : null}
    </div>
  );
}
