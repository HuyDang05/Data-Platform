import {useQuery, useQueryClient} from '@tanstack/react-query';
import {useState, type ReactNode} from 'react';
import {queries} from '../../../shared/api/queries';
import {useSession} from '../../../shared/api/SessionProvider';
import {Icon, type IconName} from '../../../shared/ui/Icon';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {LiveIndicator, PageHeader} from '../../../shared/ui/PageHeader';
import {StatusBadge} from '../../../shared/ui/StatusBadge';
import {failureOf, type CardFailure} from '../../../shared/api/failure';
import {
  appendSamples, CHECK_LABEL, checkOk, EMPTY_SAMPLES, healthQueries, INFRA, lagText, OVERALL, overallWhy, READINESS_VARIANT, sparkPoints, SPARK, STATE_LABEL,
  type Samples,
} from './health.model';
import '../../../shared/styles/processing-runs.css';
import './health.css';
import {humanize, platformName} from '../../../shared/labels/platformLabels';
import {statusLabel} from '../../../shared/status/statusMap';

function Off({failure, title}: {failure: NonNullable<CardFailure>; title: string}) {
  return <div className="hl-pad"><NotConfiguredState title={failure.kind === 'forbidden' ? 'Not authorized' : failure.kind === 'error' ? 'Could not load data' : title} code={failure.code} /></div>;
}
function Row({k, v, sub}: {k: string; v: ReactNode; sub?: string}) {
  return <div className="hl-row"><span className="hl-k">{k}</span><span className="hl-v">{v}</span>{sub ? <span className="hl-sub">{sub}</span> : null}</div>;
}
function Skeleton() {
  return <div className="hl-pad"><div className="dp-skeleton" style={{height: 16, width: '70%'}} /><div className="dp-skeleton" style={{height: 16, width: '50%', marginTop: 8}} /></div>;
}
const OVERALL_ICON: Record<string, IconName> = {success: 'ok', warning: 'tri', danger: 'alert'};

export function HealthPage() {
  const {session} = useSession();
  const client = useQueryClient();
  const health = useQuery(queries.health());
  const capabilities = useQuery(queries.layer2Capabilities(session));
  const platform = useQuery(healthQueries.platform(session));
  const layer3 = useQuery(queries.layer3Status(session));
  const knowledge = useQuery(queries.knowledgeCapabilities(session));
  const semantic = useQuery(healthQueries.semantic(session));
  const chunking = useQuery(healthQueries.chunking(session));

  // Measurement history lives only in this browser tab (the health API keeps no history).
  const [samples, setSamples] = useState<Samples>(EMPTY_SAMPLES);
  const [seen, setSeen] = useState(0);
  if (health.data && health.dataUpdatedAt !== seen) {
    setSeen(health.dataUpdatedAt);
    setSamples(appendSamples(samples, health.data));
  }

  const all = [health, capabilities, platform, layer3, knowledge, semantic, chunking];
  const data = health.data;
  const overall = data ? OVERALL[data.status] : null;
  const modules = Object.entries(capabilities.data?.module_statuses ?? {}).sort(([a], [b]) => a.localeCompare(b));
  const l3 = layer3.data;
  const caps = Object.entries(knowledge.data?.snapshot.capabilities ?? {});
  const availableCaps = caps.filter(([, value]) => value.state === 'AVAILABLE').length;
  const model = semantic.data?.model;
  const dense = chunking.data?.profiles?.dense;
  const p = platform.data;
  const fails = {
    health: failureOf(health.error), l2: failureOf(capabilities.error), store: failureOf(platform.error), l3: failureOf(layer3.error), l4: failureOf(knowledge.error),
    gemini: failureOf(semantic.error), dense: failureOf(chunking.error),
  };

  return (
    <div className="hl">
      <PageHeader
        title="System Health"
        description="Which components are ready and which need attention"
        live={<LiveIndicator updatedAt={Math.max(...all.map(query => query.dataUpdatedAt))} refreshing={all.some(query => query.isFetching)} onRefresh={() => void client.invalidateQueries()} />}
      />

      <section role="status" aria-label="Overall status" className={`hl-overall hl-overall--${overall?.tone ?? 'neutral'}`}>
        {data && overall ? (
          <>
            <span className="hl-overall__icon"><Icon name={OVERALL_ICON[overall.tone] ?? 'ok'} size={26} /></span>
            <div className="hl-overall__text"><b>{overall.label}</b><span>{overallWhy(data)}</span></div>
            <div className="hl-overall__meta"><span>Checked at <b>{new Date(data.observed_at).toLocaleTimeString('en-GB')}</b></span></div>
          </>
        ) : fails.health ? <Off failure={fails.health} title="Health check failed" /> : <Skeleton />}
      </section>

      <section aria-label="Infrastructure"><h2 className="hl-h">Infrastructure</h2>
        <div className="hl-grid3">
          {INFRA.map(item => {
            const check = data?.checks[item.key];
            const values = samples[item.key];
            const spark = sparkPoints(values);
            const tone = check && checkOk(check) ? 'var(--color-success-fg)' : 'var(--color-danger-fg)';
            return (
              <div key={item.key} className="hl-card">
                <div className="hl-card__head"><Icon name={item.icon as IconName} size={16} /><b>{item.title}</b>{check ? <StatusBadge code={check.status} label={CHECK_LABEL[check.status] ?? check.status} size="sm" /> : null}</div>
                {check ? (
                  <div className="hl-infra">
                    <div className="hl-infra__top"><span className="hl-ms"><b>{Math.round(check.duration_ms)}</b>ms</span>
                      <svg width={SPARK.width} height={SPARK.height} viewBox={`0 0 ${SPARK.width} ${SPARK.height}`} role="img" aria-label={`Response time ${values.length} latest`}>
                        <polyline points={spark.points} fill="none" stroke={tone} strokeWidth="1.8" strokeLinejoin="round" strokeLinecap="round" />
                        {spark.last ? <circle cx={spark.last.x} cy={spark.last.y} r="3" fill={tone} /> : null}
                      </svg></div>
                    {check.error_code ? <span className="hl-err">{check.error_code}</span> : null}
                  </div>
                ) : fails.health ? <Off failure={fails.health} title="No data yet" /> : <Skeleton />}
              </div>
            );
          })}
        </div>
      </section>

      <section aria-label="Processing stages"><h2 className="hl-h">Processing stages</h2>
        <div className="hl-card">
          {fails.l2 ? <Off failure={fails.l2} title="Data processing is not enabled" /> : capabilities.isPending ? <Skeleton /> : (
            <div className="hl-mods">
              {modules.map(([id, module]) => {
                const ready = Boolean(module.worker_ready);
                return (
                  <div key={id} className="hl-mod">
                    <span className="hl-mod__name"><span>{platformName(id)}</span></span>
                    <StatusBadge code={ready ? 'READY' : module.runtime_status} label={ready ? 'Ready' : STATE_LABEL[module.runtime_status] ?? statusLabel(module.runtime_status)} size="sm" />
                    {!ready && (module.blocking_reason || module.required_action) ? (
                      <div className="hl-block">
                        {module.blocking_reason ? <span>{humanize(module.blocking_reason)}</span> : null}
                        {module.required_action ? <span><i>To do:</i> {humanize(module.required_action)}</span> : null}
                      </div>
                    ) : null}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </section>

      <div className="hl-grid2">
        <section aria-label="Knowledge store" className="hl-card">
          <div className="hl-card__head"><h2>Knowledge store</h2>{l3 ? <StatusBadge code={l3.capability} label={STATE_LABEL[l3.capability] ?? statusLabel(l3.capability)} size="sm" /> : null}</div>
          {fails.l3 ? <Off failure={fails.l3} title="Knowledge store is not enabled" /> : !l3 ? <Skeleton /> : (
            <div className="hl-l3">
              <div className="hl-stores">{Object.entries(l3.store_health).map(([store, state]) => <div key={store}><span>{platformName(store)}</span><StatusBadge code={state} size="sm" /></div>)}</div>
              <div className="hl-grid4">
                <Row k="Pending jobs" v={<span className="pr-mono-md">{l3.queue_depth}</span>} />
                <Row k="Retry wait" v={<span className="pr-mono-md">{l3.retryable_jobs}</span>} />
                <Row k="Integrity errors" v={l3.integrity_failures ? <StatusBadge code="FAILED" label={String(l3.integrity_failures)} size="sm" /> : <span className="pr-mono-md">0</span>} />
                <Row k="Sync lag" v={<span className="pr-mono-md">{lagText(l3.publish_to_current_lag_ms)}</span>} />
              </div>
              {l3.safe_error_codes.length ? <div className="hl-chips">{l3.safe_error_codes.map(code => <span key={code} className="pr-chip">{code}</span>)}</div> : null}
            </div>
          )}
        </section>
        <section aria-label="Knowledge Query" className="hl-card">
          <div className="hl-card__head"><h2>Knowledge Query</h2>{knowledge.data ? <StatusBadge code={knowledge.data.runtime_enabled && availableCaps === caps.length ? 'AVAILABLE' : knowledge.data.runtime_enabled ? 'PARTIAL' : 'DISABLED'} label={knowledge.data.runtime_enabled ? `${availableCaps}/${caps.length} ready` : 'Off'} size="sm" /> : null}</div>
          {fails.l4 ? <Off failure={fails.l4} title="Knowledge query is not enabled" /> : !knowledge.data ? <Skeleton /> : (
            <div>
              {caps.map(([name, cap]) => (
                <div key={name} className="hl-cap">
                  <span className="hl-cap__top"><b>{platformName(name)}</b><span style={{flex: 1}} /><StatusBadge code={String(cap.state)} label={STATE_LABEL[String(cap.state)] ?? statusLabel(String(cap.state))} size="sm" /></span>
                  {cap.reason_code && cap.state !== 'AVAILABLE' ? <span className="hl-cap__bottom"><span className="hl-sub">{String(cap.reason_code)}</span></span> : null}
                </div>
              ))}
              {caps.length === 0 ? <p className="hl-pad hl-sub">No data.</p> : null}
            </div>
          )}
        </section>
      </div>

      <section aria-label="AI models"><h2 className="hl-h">AI models</h2>
        <div className="hl-grid2">
          <div className="hl-card">
            <div className="hl-card__head"><h2>Document understanding</h2>{model ? <StatusBadge code={model.status === 'CONFIGURED' ? 'AVAILABLE' : 'NOT_CONFIGURED'} label={model.status === 'CONFIGURED' ? 'In use' : 'Not configured'} size="sm" /> : null}</div>
            {fails.gemini ? <Off failure={fails.gemini} title="Semantic enrichment is not enabled" /> : !semantic.data ? <Skeleton /> : !model ? <p className="hl-pad hl-sub">No data.</p> : (
              <div className="hl-grid2c">
                <Row k="Model" v={<span className="pr-mono-md">{model.model ?? '—'}</span>} sub={model.provider ?? undefined} />
                <Row k="Quota" v={<span className="pr-mono-md">{model.requests_per_minute ?? '—'} requests/min</span>} sub={model.daily_request_limit ? `max ${model.daily_request_limit} requests/day` : undefined} />
                {model.status !== 'CONFIGURED' ? <Row k="Impact" v="Rules only, no model-based understanding" /> : null}
              </div>
            )}
          </div>
          <div className="hl-card">
            <div className="hl-card__head"><h2>Semantic search</h2>{dense ? <StatusBadge code={dense.ready ? 'AVAILABLE' : 'NOT_CONFIGURED'} label={dense.ready ? 'Ready' : 'Not ready'} size="sm" /> : null}</div>
            {fails.dense ? <Off failure={fails.dense} title="Chunking is not enabled" /> : !chunking.data ? <Skeleton /> : !dense ? <p className="hl-pad hl-sub">No model configured.</p> : (
              <div>
                <div className="hl-grid2c">
                  <Row k="Model" v={<span className="pr-mono-md">{dense.model_id ?? '—'}</span>} />
                  <Row k="Device" v={<span className="pr-mono-md">{dense.device ?? '—'}</span>} />
                </div>
                {!dense.ready ? <div role="note" className="pr-note pr-note--warning hl-warn"><Icon name="tri" size={14} /><span>Model not loaded — keyword search only.</span></div> : null}
              </div>
            )}
          </div>
        </div>
      </section>

      <details className="hl-tech">
        <summary>Technical details</summary>
        <div className="hl-card">
          {fails.store ? <Off failure={fails.store} title="No data yet" /> : !p ? <Skeleton /> : (
            <div className="hl-grid4">
              <Row k="Processing database" v={<StatusBadge code={READINESS_VARIANT(p.database_readiness)} label={statusLabel(p.database_readiness)} size="sm" />} />
              <Row k="Artifact object store" v={<StatusBadge code={READINESS_VARIANT(p.artifact_store_readiness)} label={statusLabel(p.artifact_store_readiness)} size="sm" />} />
              <Row k="Encryption" v={<span className="pr-mono-md">{p.encryption?.mode ?? '—'}</span>} />
              <Row k="Link index" v={<StatusBadge code={READINESS_VARIANT(p.m05_index_status)} label={statusLabel(p.m05_index_status)} size="sm" />} />
              <Row k="Workflow recovery" v={<StatusBadge code={READINESS_VARIANT(p.worker_recovery_status)} label={statusLabel(p.worker_recovery_status)} size="sm" />} />
              <Row k="Knowledge store handoff" v={<StatusBadge code={READINESS_VARIANT(p.layer3_handoff_status)} label={statusLabel(p.layer3_handoff_status)} size="sm" />} />
              <Row k="Outbox events" v={<span className="pr-mono-md">{p.outbox_depth}</span>} />
              <Row k="Quarantined artifacts" v={<span className="pr-mono-md">{p.quarantined_artifacts}</span>} />
            </div>
          )}
          {data ? <p className="hl-sub hl-pad">Version {data.application.version ?? '?'} · {data.application.source_revision.slice(0, 7)} · schema {data.application.supported_migration_heads.join(', ')}</p> : null}
        </div>
      </details>
    </div>
  );
}
