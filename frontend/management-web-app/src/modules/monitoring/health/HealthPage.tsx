import {useQuery, useQueryClient} from '@tanstack/react-query';
import {useState, type ReactNode} from 'react';
import {queries} from '../../../shared/api/queries';
import {useSession} from '../../../shared/api/SessionProvider';
import {Icon, type IconName} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {LiveIndicator, PageHeader} from '../../../shared/ui/PageHeader';
import {StatusBadge} from '../../../shared/ui/StatusBadge';
import {failureOf, type CardFailure} from '../../../shared/api/failure';
import {
  appendSamples, CHECK_LABEL, checkOk, EMPTY_SAMPLES, healthQueries, INFRA, lagText, MATURITY_DOT, OVERALL, overallWhy, READINESS_VARIANT, sparkPoints, SPARK, STATE_LABEL,
  type Samples,
} from './healthModel';
import '../../../shared/styles/processingRuns.css';
import './health.css';

function Off({failure, title}: {failure: NonNullable<CardFailure>; title: string}) {
  return <div className="hl-pad"><NotConfiguredState title={failure.kind === 'forbidden' ? 'Không có quyền xem' : failure.kind === 'error' ? 'Không tải được dữ liệu' : title} code={failure.code} /></div>;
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
        overline="Giám sát"
        title="Sức khỏe hệ thống"
        description="Thành phần nào đang sẵn sàng, thành phần nào không, và vì sao."
        live={<LiveIndicator updatedAt={Math.max(...all.map(query => query.dataUpdatedAt))} refreshing={all.some(query => query.isFetching)} onRefresh={() => void client.invalidateQueries()} />}
      />

      <section role="status" aria-label="Trạng thái tổng" className={`hl-overall hl-overall--${overall?.tone ?? 'neutral'}`}>
        {data && overall ? (
          <>
            <span className="hl-overall__icon"><Icon name={OVERALL_ICON[overall.tone] ?? 'ok'} size={26} /></span>
            <div className="hl-overall__text"><b>{overall.label}</b><span>{overallWhy(data)}</span></div>
            <div className="hl-overall__meta">
              <span>observed_at <b>{new Date(data.observed_at).toLocaleString('vi-VN')}</b></span>
              <span>correlation_id <IdChip value={data.correlation_id} /></span>
              <span>v{data.application.version ?? '?'} · {data.application.source_revision.slice(0, 7)}</span>
            </div>
          </>
        ) : fails.health ? <Off failure={fails.health} title="Không đọc được /health" /> : <Skeleton />}
      </section>

      <section aria-label="Hạ tầng"><h2 className="hl-h">Hạ tầng</h2>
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
                      <svg width={SPARK.width} height={SPARK.height} viewBox={`0 0 ${SPARK.width} ${SPARK.height}`} role="img" aria-label={`${values.length} lần đo gần nhất của ${item.title}`}>
                        <polyline points={spark.points} fill="none" stroke={tone} strokeWidth="1.8" strokeLinejoin="round" strokeLinecap="round" />
                        {spark.last ? <circle cx={spark.last.x} cy={spark.last.y} r="3" fill={tone} /> : null}
                      </svg></div>
                    {item.key === 'migration' && data ? <div className="hl-heads"><span className="hl-sub" title="supported_migration_heads">Migration head được hỗ trợ</span><div>{data.application.supported_migration_heads.map(head => <span key={head} className="pr-chip">{head}</span>)}</div></div> : null}
                    {check.error_code ? <span className="hl-err">{check.error_code}</span> : null}
                    <span className="hl-sub">{values.length} lần đo gần nhất · lưu phía client</span>
                  </div>
                ) : fails.health ? <Off failure={fails.health} title="Chưa có dữ liệu" /> : <Skeleton />}
              </div>
            );
          })}
        </div>
        <div role="note" className="pr-note pr-note--running"><Icon name="info" size={16} /><span>Health API không kiểm tra worker thực thi (<code>worker_execution_checked = false</code>); trạng thái worker bên dưới lấy từ runtime readiness của từng module.</span></div>
      </section>

      <section aria-label="Layer 2 runtime"><h2 className="hl-h">Layer 2 runtime</h2>
        <div className="hl-card">
          {fails.l2 ? <Off failure={fails.l2} title="Layer 2 runtime chưa bật" /> : capabilities.isPending ? <Skeleton /> : (
            <div className="hl-mods">
              {modules.map(([id, module]) => (
                <div key={id} className="hl-mod">
                  <span className="hl-mod__name"><b>{id.replace(/^L2-/, '')}</b><span>{module.display_name ?? id}</span></span>
                  <StatusBadge code={module.runtime_status} label={STATE_LABEL[module.runtime_status] ?? module.runtime_status} size="sm" />
                  <span className="hl-mod__flags"><span title="configured"><i>Đã cấu hình</i><b>{module.configured ? 'Có' : 'Không'}</b></span><span title="worker_ready"><i>Worker sẵn sàng</i><b>{module.worker_ready ? 'Có' : 'Không'}</b></span></span>
                  {module.blocking_reason || module.required_action ? (
                    <div className="hl-block">
                      <span><i>blocking_reason</i><br />{module.blocking_reason ?? '—'}</span>
                      <span><i>required_action</i><br />{module.required_action ?? '—'}</span>
                    </div>
                  ) : null}
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      <section aria-label="Lưu trữ và mã hóa Layer 2"><div className="hl-h2"><h2>Lưu trữ &amp; mã hóa Layer 2</h2><span className="hl-sub">platform-health</span></div>
        <div className="hl-card">
          {fails.store ? <Off failure={fails.store} title="Publication runtime chưa bật" /> : !p ? <Skeleton /> : (
            <div className="hl-grid4">
              <Row k="Database" v={<StatusBadge code={READINESS_VARIANT(p.database_readiness)} label={p.database_readiness} size="sm" />} />
              <Row k="Artifact store" v={<StatusBadge code={READINESS_VARIANT(p.artifact_store_readiness)} label={p.artifact_store_readiness} size="sm" />} />
              <Row k="Mã hóa" v={<span className="pr-mono-md">{p.encryption?.mode ?? '—'}</span>} sub={p.encryption?.key_version ? `key ${p.encryption.key_version}` : undefined} />
              <Row k="M05 index" v={<StatusBadge code={READINESS_VARIANT(p.m05_index_status)} label={p.m05_index_status} size="sm" />} />
              <Row k="Worker recovery" v={<StatusBadge code={READINESS_VARIANT(p.worker_recovery_status)} label={p.worker_recovery_status} size="sm" />} />
              <Row k="Contract" v={<StatusBadge code={READINESS_VARIANT(p.contract_status)} label={p.contract_status} size="sm" />} />
              <Row k="Layer 3 handoff" v={<StatusBadge code={READINESS_VARIANT(p.layer3_handoff_status)} label={p.layer3_handoff_status} size="sm" />} sub={p.final_publication_blockers.length ? `Chặn bởi ${p.final_publication_blockers.join(', ')}` : undefined} />
              <Row k="Outbox" v={<span className="pr-mono-md">{p.outbox_depth}</span>} sub={p.oldest_pending_publication ? `cũ nhất ${new Date(p.oldest_pending_publication).toLocaleString('vi-VN')}` : undefined} />
              <Row k="Artifact cách ly" v={<span className="pr-mono-md">{p.quarantined_artifacts}</span>} />
              <Row k="Reconciliation" v={p.reconciliation_anomalies.length ? <span className="hl-err">{p.reconciliation_anomalies.length} anomaly</span> : <span>Không có</span>} />
            </div>
          )}
        </div>
      </section>

      <div className="hl-grid2">
        <section aria-label="Layer 3" className="hl-card">
          <div className="hl-card__head"><h2>Layer 3</h2>{l3 ? <StatusBadge code={l3.capability} label={STATE_LABEL[l3.capability] ?? l3.capability} size="sm" /> : null}</div>
          {fails.l3 ? <Off failure={fails.l3} title="Layer 3 chưa bật" /> : !l3 ? <Skeleton /> : (
            <div className="hl-l3">
              <div><span className="hl-sub" title="store_health">Tình trạng các store</span><div className="hl-stores">{Object.entries(l3.store_health).map(([store, state]) => <div key={store}><span className="pr-mono-md">{store}</span><StatusBadge code={state} size="sm" /></div>)}</div></div>
              <div className="hl-grid4">
                <Row k="queue_depth" v={<span className="pr-mono-md">{l3.queue_depth}</span>} />
                <Row k="retryable_jobs" v={<span className="pr-mono-md">{l3.retryable_jobs}</span>} />
                <Row k="integrity_failures" v={l3.integrity_failures ? <StatusBadge code="FAILED" label={String(l3.integrity_failures)} size="sm" /> : <span className="pr-mono-md">0</span>} />
                <Row k="publish → receipt" v={<span className="pr-mono-md">{lagText(l3.publish_to_receipt_lag_ms)}</span>} />
                <Row k="publish → current" v={<span className="pr-mono-md">{lagText(l3.publish_to_current_lag_ms)}</span>} />
              </div>
              <div><span className="hl-sub" title="safe_error_codes">Mã lỗi gần đây</span><div className="hl-chips">{l3.safe_error_codes.length ? l3.safe_error_codes.map(code => <span key={code} className="pr-chip">{code}</span>) : <span className="pr-dash">Không có</span>}</div></div>
            </div>
          )}
        </section>
        <section aria-label="Layer 4" className="hl-card">
          <div className="hl-card__head"><h2>Layer 4</h2>{knowledge.data ? <span className="hl-sub">{knowledge.data.runtime_enabled ? `${availableCaps}/${caps.length} năng lực khả dụng` : 'runtime tắt'}</span> : null}</div>
          {fails.l4 ? <Off failure={fails.l4} title="Layer 4 chưa bật" /> : !knowledge.data ? <Skeleton /> : (
            <div>
              {caps.map(([name, cap]) => {
                const maturity = String(cap.maturity ?? '');
                const checkpoint = cap.checkpoint_ref ? String(cap.checkpoint_ref) : '';
                return (
                  <div key={name} className="hl-cap">
                    <span className="hl-cap__top"><b>{name}</b><StatusBadge code={String(cap.state)} label={STATE_LABEL[String(cap.state)] ?? String(cap.state)} size="sm" />
                      {maturity ? <span className="hl-maturity"><span aria-hidden="true" className={`hl-dot hl-dot--${MATURITY_DOT[maturity] ?? 'neutral'}`} />{maturity}</span> : null}
                      <span style={{flex: 1}} />{cap.contract_version ? <span className="hl-sub">contract {String(cap.contract_version)}</span> : null}</span>
                    <span className="hl-cap__bottom">{checkpoint ? <span>checkpoint_ref <IdChip value={checkpoint} /></span> : null}{cap.reason_code && cap.state !== 'AVAILABLE' ? <span className="hl-sub">reason_code {String(cap.reason_code)}</span> : null}</span>
                  </div>
                );
              })}
              {caps.length === 0 ? <p className="hl-pad hl-sub">Backend chưa công bố năng lực nào.</p> : null}
            </div>
          )}
        </section>
      </div>

      <section aria-label="Mô hình và quota"><h2 className="hl-h">Mô hình &amp; quota</h2>
        <div className="hl-grid2">
          <div className="hl-card">
            <div className="hl-card__head"><h2>Gemini (M06)</h2></div>
            {fails.gemini ? <Off failure={fails.gemini} title="M06 chưa được bật" /> : !semantic.data ? <Skeleton /> : !model ? <p className="hl-pad hl-sub">Backend không công bố cấu hình mô hình.</p> : (
              <div className="hl-grid2c">
                <Row k="Trạng thái" v={<StatusBadge code={model.status === 'CONFIGURED' ? 'AVAILABLE' : 'NOT_CONFIGURED'} label={model.status} size="sm" />} sub={model.status === 'CONFIGURED' ? undefined : 'M06 chạy RULE_ONLY (không dùng mô hình)'} />
                <Row k="Chế độ" v={<span className="pr-mono-md">{model.mode}</span>} />
                <Row k="Model" v={<span className="pr-mono-md">{model.model ?? '—'}</span>} sub={model.provider ?? undefined} />
                <Row k="Hạn mức" v={<span className="pr-mono-md">{model.requests_per_minute ?? '—'} lượt/phút</span>} sub={`tối đa ${model.daily_request_limit ?? '—'} lượt/ngày · ${model.max_calls_per_step ?? '—'} lượt/bước`} />
              </div>
            )}
          </div>
          <div className="hl-card">
            <div className="hl-card__head"><h2>M07 dense model</h2></div>
            {fails.dense ? <Off failure={fails.dense} title="M07 chưa được bật" /> : !chunking.data ? <Skeleton /> : !dense ? <p className="hl-pad hl-sub">Profile dense chưa được cấu hình.</p> : (
              <div>
                <div className="hl-grid2c">
                  <Row k="Trạng thái" v={<StatusBadge code={dense.ready ? 'AVAILABLE' : 'NOT_CONFIGURED'} label={dense.ready ? 'ready' : 'chưa sẵn sàng'} size="sm" />} />
                  <Row k="Model" v={<span className="pr-mono-md">{dense.model_id ?? '—'}</span>} sub={dense.dimension ? `dimension ${dense.dimension}` : undefined} />
                  <Row k="Thiết bị" v={<span className="pr-mono-md">{dense.device ?? '—'} · {dense.dtype ?? '—'}</span>} />
                  <Row k="Đã nạp" v={<span className="pr-mono-md">{String(dense.loaded ?? false)}</span>} />
                </div>
                {!dense.ready ? <div role="note" className="pr-note pr-note--warning hl-warn"><Icon name="tri" size={14} /><span>{dense.reason ?? 'Model chưa được nạp vào tiến trình worker'}; chỉ chạy được chỉ mục BM25.</span></div> : null}
              </div>
            )}
          </div>
        </div>
      </section>
    </div>
  );
}
