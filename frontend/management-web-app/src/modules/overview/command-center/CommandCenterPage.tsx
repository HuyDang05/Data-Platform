import {useQuery, useQueryClient} from '@tanstack/react-query';
import type {ReactNode} from 'react';
import {Link} from 'react-router-dom';
import {healthChecks} from '../../../shared/api';
import {queries} from '../../../shared/api/queries';
import {useSession} from '../../../shared/api/SessionProvider';
import {statusVariant} from '../../../shared/status/statusMap';
import {Icon, type IconName} from '../../../shared/ui/Icon';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {LiveIndicator, PageHeader} from '../../../shared/ui/PageHeader';
import {StatusBadge} from '../../../shared/ui/StatusBadge';
import {
  activityRows, attentionItems, failureOf, fmt, knowledgeSummary, layer3Summary, moduleProgress,
  qualityGates, recentRuns, relativeTime, runSpark, type CardFailure,
} from './command-center.model';
import './command-center.css';
import {actionName, platformName} from '../../../shared/labels/platformLabels';

/** Short gate words: the full code does not fit beside the source name in a flow node (it stays in the tooltip). */
const GATE_SHORT: Record<string, string> = {PASS: 'Pass', REVIEW_REQUIRED: 'Review', FAIL: 'Fail', NOT_RUN: 'Not run'};

function Skeleton({height, width = '100%'}: {height: number; width?: number | string}) {
  return <div className="dp-skeleton" style={{height, width}} aria-hidden="true" />;
}

function Failure({failure, title = 'Not ready'}: {failure: CardFailure; title?: string}) {
  if (!failure) return null;
  if (failure.kind === 'forbidden') return <NotConfiguredState title="Not authorized" code={failure.code} />;
  if (failure.kind === 'error') return <NotConfiguredState title="Could not load data" code={failure.code} />;
  return <NotConfiguredState title={title} code={failure.code} />;
}

interface FlowNodeProps {
  layer: 1 | 2 | 3 | 4;
  title: string;
  to: string;
  loading: boolean;
  failure?: CardFailure;
  tone?: 'warning' | 'danger';
  children: ReactNode;
}

function FlowNode({layer, title, to, loading, failure = null, tone, children}: FlowNodeProps) {
  const off = Boolean(failure);
  return (
    <Link to={to} className={`cc-node${off ? ' cc-node--off' : ''}${tone ? ` cc-node--${tone}` : ''}`} style={{borderLeftColor: `var(--color-layer-${layer})`}}>
      <span className="cc-node__head"><span className="cc-node__title">{title}</span></span>
      {loading ? <><Skeleton height={20} width="70%" /><Skeleton height={12} width="90%" /></> : off ? <Failure failure={failure} /> : children}
    </Link>
  );
}

function Arrow({command = false, running = false}: {command?: boolean; running?: boolean}) {
  return (
    <svg width="28" height="104" aria-hidden="true" className="cc-arrow" style={{color: running ? 'var(--color-running-fg)' : 'var(--color-text-tertiary)'}}>
      <line x1="3" y1="52" x2="20" y2="52" stroke="currentColor" strokeWidth="2" strokeDasharray={running ? '5 3' : command ? '4 3' : undefined} style={running ? {animation: 'ds-dash .8s linear infinite'} : undefined} />
      <polygon points="19,46 27,52 19,58" fill="currentColor" />
    </svg>
  );
}

function Kpi({label, to, value, unit, sub, loading, failure = null, accent, children}: {label: string; to: string; value: string; unit?: string; sub?: string; loading: boolean; failure?: CardFailure; accent?: string; children?: ReactNode}) {
  return (
    <Link to={to} className="cc-kpi" style={accent ? {borderTop: `3px solid ${accent}`} : undefined}>
      <span className="cc-kpi__label">{label}</span>
      {loading ? <><Skeleton height={28} width="45%" /><Skeleton height={12} width="80%" /></> : failure ? <Failure failure={failure} /> : (
        <>
          <span className="cc-kpi__value"><span>{value}</span>{unit ? <span className="cc-kpi__unit">{unit}</span> : null}</span>
          {children}
          {sub ? <span className="cc-kpi__sub">{sub}</span> : null}
        </>
      )}
    </Link>
  );
}

/** One platform part: "Data processing · 8/8 ready"; what is not ready is named in plain words. */
function PartRow({name, icon, ready, total, detail, loading}: {name: string; icon: IconName; ready: number | null; total: number | null; detail: string[]; loading: boolean}) {
  const ok = ready !== null && total !== null && ready === total;
  return (
    <div className="cc-platform__row" title={detail.length ? `Not ready: ${detail.join(', ')}` : undefined}>
      <Icon name={icon} style={{color: 'var(--color-text-tertiary)'}} /><span className="cc-platform__name">{name}</span>
      {loading ? <Skeleton height={18} width={72} /> : ready === null ? <StatusBadge code="UNKNOWN" label="Unknown" size="sm" /> : <StatusBadge code={ok ? 'UP' : 'DEGRADED'} label={`${ready}/${total} ready`} size="sm" />}
    </div>
  );
}

export function CommandCenterPage() {
  const {session, can} = useSession();
  const client = useQueryClient();
  const health = useQuery(queries.health());
  const dashboard = useQuery(queries.dashboard(session));
  const overview = useQuery(queries.layer2Overview(session));
  const capabilities = useQuery(queries.layer2Capabilities(session));
  const layer3 = useQuery(queries.layer3Status(session));
  const knowledge = useQuery(queries.knowledgeCapabilities(session));
  const catalog = useQuery(queries.catalogManifests(session));
  const reviews = useQuery(queries.m08OpenReviews(session));
  const runs = useQuery(queries.layer2Runs(session));
  const audit = useQuery(queries.recentAudit(session));
  const all = [health, dashboard, overview, capabilities, layer3, knowledge, catalog, reviews, runs, audit];

  const overviewFailure = failureOf(overview.error);
  const l3 = layer3Summary(layer3.data);
  const l4 = knowledgeSummary(knowledge.data);
  const openReviews = reviews.data ? (reviews.data.counts.OPEN ?? reviews.data.total) : undefined;
  const spark = runSpark(runs.data);
  const modules = moduleProgress(runs.data);
  const gates = qualityGates(catalog.data);
  const attention = attentionItems({
    overview: overview.data, overviewFailure, dashboard: dashboard.data, openReviews,
    health: health.data, capabilities: capabilities.data, layer3: layer3.data, knowledge: knowledge.data,
  });
  const attentionLoading = overview.isPending && dashboard.isPending && health.isPending;
  const d = dashboard.data;
  const eligible = d?.asset_summary.by_eligibility.ELIGIBLE ?? 0;
  const assetTotal = d?.asset_summary.total ?? 0;
  const running = overview.data?.running_runs ?? 0;
  const updatedAt = Math.max(...all.map(query => query.dataUpdatedAt));
  const refreshing = all.some(query => query.isFetching);
  const canCreate = can('sourceCreate');
  const latestRuns = recentRuns(runs.data, 5);
  const activity = activityRows(audit.data, 8);
  const scopeName = new Map(gates.map(gate => [gate.scope, gate.name]));
  const now = updatedAt || 0;

  return (
    <div className="cc">
      <PageHeader
        title="Overview"
        description="End-to-end view of data from source to query"
        actions={(
          <>
            <Link className="dp-btn" to="/pipeline/stages">Stage Orchestration</Link>
            <Link className="dp-btn dp-btn--primary" to="/sources/new" aria-disabled={!canCreate} title={canCreate ? undefined : 'Locked for your role by the platform administrator'}><Icon name="plus" size={14} />Create source</Link>
          </>
        )}
        live={<LiveIndicator updatedAt={updatedAt} refreshing={refreshing} onRefresh={() => void client.invalidateQueries()} />}
      />

      <section className="cc-card cc-flow" aria-label="Data flow">
        <div className="cc-flow__head"><h2>Data flow</h2><span className="cc-muted">Source → knowledge query, live</span></div>
        <div className="cc-flow__row">
          <FlowNode layer={1} title="Sources" to="/sources" loading={dashboard.isPending} failure={failureOf(dashboard.error)}>
            <span className="cc-node__big">{fmt(d?.source_summary.total)}</span>
            <span className="cc-node__line">{fmt(d?.source_summary.by_lifecycle.ACTIVE ?? 0)} active</span>
            <span className="cc-node__line">{fmt(eligible)} eligible assets</span>
          </FlowNode>
          <Arrow />
          <FlowNode layer={1} title="Publishing" to="/sources/approvals" loading={dashboard.isPending} failure={failureOf(dashboard.error)}>
            <span className="cc-node__big">{d?.manifest_summary ? fmt(d.manifest_summary.current) : '—'}</span>
            <span className="cc-node__line">current manifests</span>
            <span className="cc-node__line">{fmt(d?.approval_summary.awaiting_review ?? 0)} awaiting approval</span>
          </FlowNode>
          <Arrow command running={running > 0} />
          <FlowNode layer={2} title="Processing" to="/pipeline/runs" loading={overview.isPending} failure={overviewFailure} tone={(overview.data?.failed_runs ?? 0) > 0 ? 'danger' : undefined}>
            <span className="cc-node__big">{fmt(overview.data?.total_runs)}</span>
            <span className="cc-node__line">{running > 0 ? <span className="cc-pulse" aria-hidden="true" /> : null}{fmt(running)} running</span>
            <span className="cc-node__line">{fmt(overview.data?.failed_runs)} failed</span>
          </FlowNode>
          <Arrow running={running > 0} />
          <FlowNode layer={2} title="Quality gate" to="/quality" loading={catalog.isPending} failure={failureOf(catalog.error)} tone={gates.some(gate => gate.gate === 'FAIL') ? 'danger' : gates.some(gate => gate.gate !== 'PASS') ? 'warning' : undefined}>
            {gates.length === 0 ? <span className="cc-node__line">Not reviewed yet</span> : (
              <>
                <span className="cc-node__big">{fmt(gates.filter(gate => gate.gate === 'PASS').length)}/{fmt(gates.length)} <span className="cc-node__unit">passed</span></span>
                {gates.slice(0, 2).map(gate => (
                  <span className="cc-node__line" key={gate.scope} title={`${gate.name}: ${GATE_SHORT[gate.gate ?? 'NOT_RUN'] ?? gate.gate}`}><span className={`cc-dot cc-dot--${statusVariant(gate.gate ?? 'NOT_RUN')}`} aria-hidden="true" /><span className="cc-ellipsis">{gate.name}</span><span className="cc-node__gate">{GATE_SHORT[gate.gate ?? 'NOT_RUN'] ?? gate.gate}</span></span>
                ))}
              </>
            )}
          </FlowNode>
          <Arrow />
          <FlowNode layer={3} title="Knowledge store" to="/catalog/storage" loading={layer3.isPending} failure={failureOf(layer3.error)} tone={l3 && l3.code !== 'AVAILABLE' ? 'warning' : undefined}>
            <span className="cc-node__big">{fmt(l3?.up)}/{fmt(l3?.total)}</span>
            <span className="cc-node__line">stores up</span>
            <span className="cc-node__line">{l3?.integrity ? `${fmt(l3.integrity)} integrity errors` : 'no integrity errors'}</span>
          </FlowNode>
          <Arrow />
          <FlowNode layer={4} title="Knowledge query" to="/catalog/query" loading={knowledge.isPending} failure={failureOf(knowledge.error)} tone={l4 && (!l4.enabled || l4.missing.length) ? 'warning' : undefined}>
            <span className="cc-node__big">{l4 && !l4.enabled ? 'Off' : `${fmt(l4?.available)}/${fmt(l4?.total)}`}</span>
            <span className="cc-node__line">capabilities ready</span>
            <span className="cc-node__line">{l4?.missing.length ? `missing ${l4.missing.map(platformName).join(', ')}` : 'all modes available'}</span>
          </FlowNode>
        </div>
      </section>

      <div className="cc-kpis cc-kpis--4">
        <Kpi label="Eligible assets" to="/sources/assets" loading={dashboard.isPending} failure={failureOf(dashboard.error)} value={fmt(eligible)} unit={`/ ${fmt(assetTotal)}`} sub={assetTotal ? `${Math.round((eligible / assetTotal) * 100)}% of discovered assets` : undefined}>
          <span className="cc-bar" role="img" aria-label={`${eligible} of ${assetTotal} assets eligible`}><span style={{width: `${assetTotal ? (eligible / assetTotal) * 100 : 0}%`}} /></span>
        </Kpi>
        <Kpi label="Running now" to="/pipeline/runs" loading={overview.isPending} failure={overviewFailure} value={fmt(running)} unit="runs" sub={spark.length ? `Last ${spark.length} runs` : undefined}>
          {spark.length ? <span className="cc-spark" title={`State of the last ${spark.length} runs`}>{spark.map((bar, index) => <span key={index} className={`cc-spark__bar cc-spark__bar--${bar.variant}`} title={bar.state} />)}</span> : null}
        </Kpi>
        <Kpi label="Pending review" to="/quality/review" loading={reviews.isPending} failure={failureOf(reviews.error)} value={fmt(openReviews)} unit="results" sub="Not published until decided" accent={(openReviews ?? 0) > 0 ? 'var(--color-review-fg)' : undefined} />
        <Kpi label="Awaiting publish approval" to="/sources/approvals" loading={dashboard.isPending} failure={failureOf(dashboard.error)} value={fmt(d?.approval_summary.awaiting_review ?? 0)} unit="candidates" sub={(d?.approval_summary.approved_not_published ?? 0) > 0 ? `${fmt(d?.approval_summary.approved_not_published)} approved, not yet published` : 'Nothing waiting to publish'} />
      </div>

      <div className="cc-main">
        <div className="cc-col">
          <section className="cc-card" aria-label="Processing outputs">
            <div className="cc-card__head"><h2>Processing outputs</h2><span style={{flex: 1}} /><Link to="/pipeline">Processing overview</Link></div>
            {overview.isPending ? <div className="cc-pad"><Skeleton height={56} /><Skeleton height={16} /><Skeleton height={16} /></div> : overviewFailure ? (
              <div className="cc-pad"><Failure failure={overviewFailure} title="Data processing not ready" /></div>
            ) : (
              <>
                <div className="cc-stats">
                  {([['pkg', 'Processed assets', overview.data?.processed_assets, '/pipeline/runs'], ['db', 'Curated records', overview.data?.normalized_outputs, '/outputs/entities'], ['network', 'Entities', overview.data?.entity_outputs, '/outputs/entities'], ['clip', 'Pairs to review', overview.data?.needs_review, '/quality/review'], ['tri', 'Quarantined', overview.data?.quarantined_assets, '/monitoring/alerts']] as [IconName, string, number | undefined, string][]).map(([icon, label, value, to]) => (
                    <Link className="cc-stat" key={label} to={to}><Icon name={icon} style={{color: 'var(--color-text-tertiary)'}} /><span className="cc-stat__value">{fmt(value)}</span><span className="cc-stat__label">{label}</span></Link>
                  ))}
                </div>
                <div className="cc-modules">
                  <span className="dp-overline">Source processing by stage</span>
                  {runs.isPending ? <Skeleton height={16} /> : modules.length === 0 ? <span className="cc-muted">{runs.error ? 'Could not load runs' : 'No runs yet'}</span> : (
                    <div className="cc-modules__grid">
                      {modules.map(module => (
                        <div className="cc-module" key={module.module}>
                          <span className="cc-module__name">{platformName(module.module)}</span>
                          <span className="cc-module__bar" role="img" aria-label={`${platformName(module.module)}: ${module.succeeded} done${module.running ? `, ${module.running} running` : ''} of ${module.total}`}>
                            <span className="cc-module__ok" style={{width: `${(module.succeeded / module.total) * 100}%`}} />
                            <span className="cc-module__run" style={{width: `${(module.running / module.total) * 100}%`}} />
                          </span>
                          <span className="cc-module__txt">{fmt(module.succeeded)}/{fmt(module.total)}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </>
            )}
          </section>

          <section className="cc-card cc-grow" aria-label="Latest processing runs">
            <div className="cc-card__head"><h2>Latest processing runs</h2><span style={{flex: 1}} /><Link to="/pipeline/runs">All runs</Link></div>
            {runs.isPending ? <div className="cc-pad"><Skeleton height={20} /><Skeleton height={20} /><Skeleton height={20} /></div> : latestRuns.length === 0 ? (
              <div className="cc-pad"><span className="cc-muted">{runs.error ? 'Could not load runs' : 'No processing runs yet — publish a source to start.'}</span></div>
            ) : (
              <div className="cc-runs" role="table" aria-label="Latest processing runs">
                <div className="cc-runs__row cc-runs__row--head" role="row"><span role="columnheader">Source</span><span role="columnheader">Status</span><span role="columnheader">Steps</span><span role="columnheader">Started</span></div>
                {latestRuns.map(run => (
                  <Link className="cc-runs__row" role="row" key={run.id} to={`/pipeline/runs/${run.id}`}>
                    <span role="cell" className="cc-runs__name" title={run.name}>{run.name}</span>
                    <span role="cell"><StatusBadge code={run.state} size="sm" /></span>
                    <span role="cell" className="cc-runs__progress">
                      <span className="cc-module__bar"><span className="cc-module__ok" style={{width: `${run.total ? (run.done / run.total) * 100 : 0}%`}} /></span>
                      <span className="cc-module__txt">{fmt(run.done)}/{fmt(run.total)}</span>
                    </span>
                    <span role="cell" className="cc-muted" title={run.startedAt ?? undefined}>{run.startedAt ? relativeTime(run.startedAt, now) : '—'}</span>
                  </Link>
                ))}
              </div>
            )}
          </section>
        </div>

        <div className="cc-col">
          <section className="cc-card" aria-label="Needs attention">
            <div className="cc-card__head">
              <h2>Needs attention</h2>
              {attention.length ? <span className="cc-count">{attention.length}</span> : null}
            </div>
            {attentionLoading ? Array.from({length: 3}, (_, index) => <div className="cc-attn" key={index}><Skeleton height={28} width={28} /><div style={{flex: 1, display: 'grid', gap: 6}}><Skeleton height={12} width="50%" /><Skeleton height={10} width="70%" /></div></div>) : attention.length === 0 ? (
              <div className="cc-empty">
                <span className="cc-empty__icon"><Icon name="ok" size={20} /></span>
                <strong>Nothing needs attention</strong>
              </div>
            ) : attention.map(item => (
              <div className="cc-attn" key={item.id}>
                <span className={`cc-attn__icon dp-tone-${item.variant}`}><Icon name={item.icon} size={15} /></span>
                <div className="cc-attn__text"><strong title={item.title}>{item.title}</strong>{item.description ? <span title={item.description}>{item.description}</span> : null}</div>
                <Link className="dp-btn dp-btn--sm" to={item.to}>{item.action}</Link>
              </div>
            ))}
          </section>

          <section className="cc-card cc-grow" aria-label="Platform health">
            <div className="cc-card__head"><h2>Platform health</h2><span style={{flex: 1}} /><Link to="/monitoring/health">Details</Link></div>
            {health.isPending ? <div className="cc-pad"><Skeleton height={24} /><Skeleton height={24} /><Skeleton height={24} /></div> : (
              <div className="cc-platform">
                {health.data ? ([['operational_database', 'Database', 'db'], ['migration', 'Database schema', 'merge'], ['broker', 'Task queue', 'zap']] as [keyof ReturnType<typeof healthChecks>, string, IconName][]).map(([key, name, icon]) => {
                  const check = healthChecks(health.data)[key];
                  return (
                    <div className="cc-platform__row" key={key}>
                      <Icon name={icon} style={{color: 'var(--color-text-tertiary)'}} /><span className="cc-platform__name">{name}</span>
                      <StatusBadge code={check.status.toUpperCase()} size="sm" />
                    </div>
                  );
                }) : <div className="cc-pad"><Failure failure={failureOf(health.error)} title="Health check failed" /></div>}
                <PartRow name="Data processing" icon="workflow" ready={capabilities.data ? Object.values(capabilities.data.module_statuses).filter(item => item.worker_ready).length : null} total={capabilities.data ? Object.keys(capabilities.data.module_statuses).length : null} detail={capabilities.data ? Object.values(capabilities.data.module_statuses).filter(item => !item.worker_ready).map(item => platformName(item.module_id)) : []} loading={capabilities.isPending} />
                <PartRow name="Knowledge store" icon="pkg" ready={l3?.up ?? null} total={l3?.total ?? null} detail={l3 ? l3.stores.filter(([, state]) => state !== 'UP').map(([store]) => platformName(store)) : []} loading={layer3.isPending} />
                <PartRow name="Knowledge query" icon="sparkles" ready={l4?.available ?? null} total={l4?.total ?? null} detail={l4?.missing.map(platformName) ?? []} loading={knowledge.isPending} />
              </div>
            )}
          </section>
        </div>
      </div>

      <section className="cc-card" aria-label="Recent activity">
        <div className="cc-card__head"><h2>Recent activity</h2><span style={{flex: 1}} /><Link to="/audit">View audit log</Link></div>
        {audit.isPending ? <div className="cc-pad">{Array.from({length: 4}, (_, index) => <Skeleton key={index} height={28} />)}</div> : audit.error ? <div className="cc-pad"><Failure failure={failureOf(audit.error)} title="Audit log unavailable" /></div> : activity.length === 0 ? (
          <div className="cc-pad"><span className="cc-muted">No activity yet.</span></div>
        ) : (
          <div className="cc-activity" role="table" aria-label="Recent activity">
            <div className="cc-activity__row cc-activity__row--head" role="row"><span role="columnheader">Time</span><span role="columnheader">Action</span><span role="columnheader">Area</span><span role="columnheader">Actor</span><span role="columnheader">Target</span><span role="columnheader">Outcome</span></div>
            {activity.map(row => (
              <div className="cc-activity__row" role="row" key={row.id}>
                <time role="cell" className="cc-activity__time" dateTime={row.date} title={row.date}>{row.time}</time>
                <span role="cell" className="cc-activity__action" title={row.action}>{actionName(row.action)}</span>
                <span role="cell" className="cc-muted">{platformName(row.layer)}</span>
                <span role="cell" className="cc-activity__ellip" title={row.actor ?? undefined}>{row.actor ?? '—'}</span>
                <span role="cell" className={`cc-activity__ellip${row.resource && scopeName.has(row.resource) ? '' : ' cc-activity__mono'}`} title={row.resource ?? undefined}>{row.resource ? scopeName.get(row.resource) ?? row.resource : '—'}</span>
                <span role="cell">{row.outcome ? <StatusBadge code={row.outcome} variant={statusVariant(row.outcome === 'COMMITTED' ? 'SUCCEEDED' : row.outcome)} size="sm" /> : null}</span>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
