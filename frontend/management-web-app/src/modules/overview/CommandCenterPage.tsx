import {useQuery, useQueryClient} from '@tanstack/react-query';
import type {ReactNode} from 'react';
import {Link} from 'react-router-dom';
import {COMMAND_ROLES, healthChecks} from '../../shared/api';
import {queries} from '../../shared/api/queries';
import {useSession} from '../../shared/api/SessionProvider';
import {statusVariant} from '../../shared/status/statusMap';
import {Icon, type IconName} from '../../shared/ui/Icon';
import {IdChip} from '../../shared/ui/IdChip';
import {NotConfiguredState} from '../../shared/ui/NotConfiguredState';
import {LiveIndicator, PageHeader} from '../../shared/ui/PageHeader';
import {StatusBadge} from '../../shared/ui/StatusBadge';
import {
  activityRows, attentionItems, failureOf, fmt, knowledgeSummary, lagText, layer3Summary, moduleProgress,
  qualityGates, runSpark, type CardFailure,
} from './overviewModel';
import './overview.css';

/** Short gate words: the full code does not fit beside the source name in a flow node (it stays in the tooltip). */
const GATE_SHORT: Record<string, string> = {PASS: 'Đạt', REVIEW_REQUIRED: 'Cần duyệt', FAIL: 'Lỗi', NOT_RUN: 'Chưa chạy'};

function Skeleton({height, width = '100%'}: {height: number; width?: number | string}) {
  return <div className="dp-skeleton" style={{height, width}} aria-hidden="true" />;
}

function Failure({failure, title = 'Chưa sẵn sàng'}: {failure: CardFailure; title?: string}) {
  if (!failure) return null;
  if (failure.kind === 'forbidden') return <NotConfiguredState title="Không có quyền xem" code={failure.code} />;
  if (failure.kind === 'error') return <NotConfiguredState title="Không tải được dữ liệu" code={failure.code} />;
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
      <span className="cc-node__head"><span className="cc-node__tile" style={{background: `var(--color-layer-${layer})`}}>L{layer}</span><span className="cc-node__title">{title}</span></span>
      {loading ? <><Skeleton height={20} width="70%" /><Skeleton height={12} width="90%" /></> : off ? <Failure failure={failure} /> : children}
    </Link>
  );
}

function Arrow({command = false, running = false}: {command?: boolean; running?: boolean}) {
  return (
    <svg width="28" height="120" aria-hidden="true" className="cc-arrow" style={{color: running ? 'var(--color-running-fg)' : 'var(--color-text-tertiary)'}}>
      <line x1="3" y1="60" x2="20" y2="60" stroke="currentColor" strokeWidth="2" strokeDasharray={running ? '5 3' : command ? '4 3' : undefined} style={running ? {animation: 'ds-dash .8s linear infinite'} : undefined} />
      <polygon points="19,54 27,60 19,66" fill="currentColor" />
    </svg>
  );
}

function Kpi({label, to, value, unit, sub, loading, failure = null, accent, children}: {label: string; to: string; value: string; unit?: string; sub: string; loading: boolean; failure?: CardFailure; accent?: string; children?: ReactNode}) {
  return (
    <Link to={to} className="cc-kpi" style={accent ? {borderTop: `3px solid ${accent}`} : undefined}>
      <span className="cc-kpi__label">{label}</span>
      {loading ? <><Skeleton height={28} width="45%" /><Skeleton height={12} width="80%" /></> : failure ? <Failure failure={failure} /> : (
        <>
          <span className="cc-kpi__value"><span>{value}</span>{unit ? <span className="cc-kpi__unit">{unit}</span> : null}</span>
          {children}
          <span className="cc-kpi__sub">{sub}</span>
        </>
      )}
    </Link>
  );
}

function Cell({label, ok, title}: {label: string; ok: boolean; title: string}) {
  return <span className={`cc-cell${ok ? ' cc-cell--ok' : ''}`} title={title}><span aria-hidden="true" className="cc-cell__dot" />{label}</span>;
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
  const lag = lagText(l3?.lagMs ?? null);
  const updatedAt = Math.max(...all.map(query => query.dataUpdatedAt));
  const refreshing = all.some(query => query.isFetching);
  const canCreate = can(COMMAND_ROLES.sourceCreate);

  return (
    <div className="cc">
      <PageHeader
        overline="L5 · Control Plane"
        title="Tổng quan hệ thống"
        description="Trạng thái hợp nhất của Layer 1–4 do Control Plane quan sát"
        actions={(
          <>
            <Link className="dp-btn" to="/pipeline/stages">Mở điều phối giai đoạn</Link>
            <Link className="dp-btn dp-btn--primary" to="/sources/new" aria-disabled={!canCreate} title={canCreate ? undefined : 'Cần role OPERATOR'}><Icon name="plus" size={14} />Tạo nguồn</Link>
          </>
        )}
        live={<LiveIndicator updatedAt={updatedAt} refreshing={refreshing} onRefresh={() => void client.invalidateQueries()} />}
      />

      <section className="cc-card cc-flow" aria-label="Bản đồ luồng dữ liệu">
        <div className="cc-flow__head">
          <h2>Bản đồ luồng dữ liệu</h2>
          <span className="cc-legend">
            <span><svg width="24" height="8" aria-hidden="true"><line x1="0" y1="4" x2="24" y2="4" stroke="currentColor" strokeWidth="2" /></svg>Nét liền = dữ liệu</span>
            <span><svg width="24" height="8" aria-hidden="true"><line x1="0" y1="4" x2="24" y2="4" stroke="currentColor" strokeWidth="2" strokeDasharray="4 3" /></svg>nét đứt = lệnh quản trị</span>
          </span>
        </div>
        <div className="cc-flow__row">
          <FlowNode layer={1} title="Nguồn" to="/sources" loading={dashboard.isPending} failure={failureOf(dashboard.error)}>
            <span className="cc-node__big">{fmt(d?.source_summary.total)} nguồn</span>
            <span className="cc-node__line">{fmt(d?.source_summary.by_lifecycle.ACTIVE ?? 0)} ACTIVE</span>
            <span className="cc-node__line" title={`Connector ${fmt(d?.available_connector_count)}/${fmt(d?.connector_count)} khả dụng`}>{fmt(d?.available_connector_count)}/{fmt(d?.connector_count)} connector</span>
          </FlowNode>
          <Arrow />
          <FlowNode layer={1} title="Manifest" to="/sources/approvals" loading={dashboard.isPending} failure={failureOf(dashboard.error)}>
            <span className="cc-node__big">{d?.manifest_summary ? `${fmt(d.manifest_summary.current)} manifest` : '—'}</span>
            <span className="cc-node__line">đã publish (CURRENT)</span>
            <span className="cc-node__line">{fmt(d?.approval_summary.awaiting_review ?? 0)} chờ duyệt</span>
          </FlowNode>
          <Arrow command running={running > 0} />
          <FlowNode layer={2} title="Xử lý" to="/pipeline/runs" loading={overview.isPending} failure={overviewFailure}>
            <span className="cc-node__big">{fmt(overview.data?.total_runs)} run hiện hành</span>
            <span className="cc-node__line">{running > 0 ? <span className="cc-pulse" aria-hidden="true" /> : null}{fmt(running)} đang chạy</span>
            <span className="cc-node__line">{fmt(overview.data?.failed_runs)} lỗi</span>
          </FlowNode>
          <Arrow running={running > 0} />
          <FlowNode layer={2} title="Quality gate" to="/quality" loading={catalog.isPending} failure={failureOf(catalog.error)} tone={gates.some(gate => gate.gate === 'FAIL') ? 'danger' : gates.some(gate => gate.gate !== 'PASS') ? 'warning' : undefined}>
            {gates.length === 0 ? <span className="cc-node__line">Chưa có báo cáo M08</span> : gates.slice(0, 3).map(gate => (
              <span className="cc-node__line cc-node__line--badge" key={gate.scope}><span className="cc-ellipsis" title={gate.name}>{gate.name}</span><span title={gate.gate ?? 'NOT_RUN'}><StatusBadge code={gate.gate ?? 'NOT_RUN'} label={GATE_SHORT[gate.gate ?? 'NOT_RUN'] ?? gate.gate ?? 'NOT_RUN'} size="sm" /></span></span>
            ))}
          </FlowNode>
          <Arrow />
          <FlowNode layer={3} title="Lưu trữ" to="/catalog/storage" loading={layer3.isPending} failure={failureOf(layer3.error)} tone={l3 && l3.code !== 'AVAILABLE' ? 'warning' : undefined}>
            <span className="cc-node__badge"><StatusBadge code={l3?.code} label={l3?.code} size="sm" /></span>
            <span className="cc-node__line">store {fmt(l3?.up)}/{fmt(l3?.total)} UP</span>
            <span className="cc-node__line" title={lag ? undefined : 'L3-M04 chưa đo độ trễ publish → current'}>lag {lag ? `${lag} s` : '—'}</span>
          </FlowNode>
          <Arrow />
          <FlowNode layer={4} title="Truy xuất" to="/catalog/query" loading={knowledge.isPending} failure={failureOf(knowledge.error)} tone={l4 && (!l4.enabled || l4.missing.length) ? 'warning' : undefined}>
            <span className="cc-node__big">{fmt(l4?.available)}/{fmt(l4?.total)}</span>
            <span className="cc-node__line">năng lực AVAILABLE</span>
            <span className="cc-node__line">{l4 && !l4.enabled ? 'runtime tắt' : l4?.missing.length ? `thiếu ${l4.missing.join(', ')}` : 'đủ năng lực'}</span>
          </FlowNode>
        </div>
      </section>

      <div className="cc-kpis">
        <Kpi label="Nguồn dữ liệu" to="/sources" loading={dashboard.isPending} failure={failureOf(dashboard.error)} value={fmt(d?.source_summary.total)} sub={`ACTIVE ${fmt(d?.source_summary.by_lifecycle.ACTIVE ?? 0)} · DRAFT ${fmt(d?.source_summary.by_lifecycle.DRAFT ?? 0)}`} />
        <Kpi label="Asset đủ điều kiện" to="/sources/assets" loading={dashboard.isPending} failure={failureOf(dashboard.error)} value={fmt(eligible)} unit={`/${fmt(assetTotal)}`} sub="ELIGIBLE / tổng">
          <span className="cc-bar" role="img" aria-label={`${eligible} trên ${assetTotal} asset đủ điều kiện`}><span style={{width: `${assetTotal ? (eligible / assetTotal) * 100 : 0}%`}} /></span>
        </Kpi>
        <Kpi label="Chờ phê duyệt phạm vi" to="/sources/approvals" loading={dashboard.isPending} failure={failureOf(dashboard.error)} value={fmt(d?.approval_summary.awaiting_review ?? 0)} sub={(d?.approval_summary.approved_not_published ?? 0) > 0 ? `${fmt(d?.approval_summary.approved_not_published)} đã duyệt chưa publish` : 'Không có yêu cầu'} />
        <Kpi label="Run Layer 2" to="/pipeline/runs" loading={overview.isPending} failure={overviewFailure} value={fmt(running)} unit="đang chạy" sub={`${fmt(overview.data?.failed_runs)} lỗi`}>
          {spark.length ? <span className="cc-spark" title={`Trạng thái ${spark.length} run hiện hành gần nhất`}>{spark.map((bar, index) => <span key={index} className={`cc-spark__bar cc-spark__bar--${bar.variant}`} title={bar.state} />)}</span> : null}
        </Kpi>
        <Kpi label="Chờ người duyệt" to="/quality/review" loading={reviews.isPending} failure={failureOf(reviews.error)} value={fmt(openReviews)} sub="M08 · M05 xem tại Review Workspace" accent={(openReviews ?? 0) > 0 ? 'var(--color-review-fg)' : undefined} />
        <Kpi label="Độ trễ L3" to="/catalog/storage" loading={layer3.isPending} failure={failureOf(layer3.error)} value={lag ?? '—'} unit={lag ? 's' : undefined} sub={lag ? 'publish → current' : 'publish → current · L3-M04 chưa đo'} />
      </div>

      <div className="cc-row cc-row--8-4">
        <section className="cc-card" aria-label="Cần chú ý">
          <div className="cc-card__head">
            <h2>Cần chú ý</h2>
            {attention.length ? <span className="cc-count">{attention.length}</span> : null}
            <span style={{flex: 1}} />
            <span className="cc-muted">Lỗi → cảnh báo → chờ người duyệt</span>
          </div>
          {attentionLoading ? Array.from({length: 5}, (_, index) => <div className="cc-attn" key={index}><Skeleton height={28} width={28} /><div style={{flex: 1, display: 'grid', gap: 6}}><Skeleton height={12} width="50%" /><Skeleton height={10} width="70%" /></div></div>) : attention.length === 0 ? (
            <div className="cc-empty">
              <span className="cc-empty__icon"><Icon name="ok" size={20} /></span>
              <strong>Không có việc cần xử lý</strong>
              <span>Mọi lớp đang ổn định và không có mục chờ người duyệt.</span>
            </div>
          ) : attention.map(item => (
            <div className="cc-attn" key={item.id}>
              <span className={`cc-attn__icon dp-tone-${item.variant}`}><Icon name={item.icon} size={15} /></span>
              <div className="cc-attn__text"><strong>{item.title}</strong><span>{item.description}</span></div>
              {item.code ? <span className="cc-code" title={item.code}>{item.code}</span> : null}
              <Link className="dp-btn dp-btn--sm" to={item.to}>{item.action}</Link>
            </div>
          ))}
        </section>

        <section className="cc-card" aria-label="Sức khỏe nền tảng">
          <div className="cc-card__head"><h2>Sức khỏe nền tảng</h2><span style={{flex: 1}} /><Link to="/monitoring/health">Chi tiết sức khỏe</Link></div>
          {health.isPending ? <div className="cc-pad"><Skeleton height={24} /><Skeleton height={24} /><Skeleton height={24} /></div> : (
            <div className="cc-platform">
              {health.data ? ([['operational_database', 'PostgreSQL', 'db'], ['migration', 'Migration', 'merge'], ['broker', 'Broker Redis', 'zap']] as [keyof ReturnType<typeof healthChecks>, string, IconName][]).map(([key, name, icon]) => {
                const check = healthChecks(health.data)[key];
                return (
                  <div className="cc-platform__row" key={key}>
                    <Icon name={icon} style={{color: 'var(--color-text-tertiary)'}} /><span className="cc-platform__name">{name}</span>
                    <StatusBadge code={check.status.toUpperCase()} label={check.status} size="sm" />
                    <span className="cc-ms">{check.duration_ms} ms</span>
                  </div>
                );
              }) : <div className="cc-pad"><Failure failure={failureOf(health.error)} title="Health API không phản hồi" /></div>}
            </div>
          )}
          <div className="cc-grids">
            <div className="cc-grid">
              <span className="cc-grid__title"><span>Layer 2 · worker_ready</span><span>{capabilities.data ? `${Object.values(capabilities.data.module_statuses).filter(item => item.worker_ready).length}/${Object.keys(capabilities.data.module_statuses).length}` : '—'}</span></span>
              {capabilities.data ? (
                <div className="cc-cells" style={{gridTemplateColumns: `repeat(${Object.keys(capabilities.data.module_statuses).length}, minmax(0, 1fr))`}}>
                  {Object.values(capabilities.data.module_statuses).sort((left, right) => left.module_id.localeCompare(right.module_id)).map(item => (
                    <Cell key={item.module_id} label={item.module_id.replace('L2-', '')} ok={Boolean(item.worker_ready)} title={`${item.module_id} · ${item.runtime_status}${item.blocking_reason ? ` · ${item.blocking_reason}` : ''}`} />
                  ))}
                </div>
              ) : capabilities.isPending ? <Skeleton height={28} /> : <Failure failure={failureOf(capabilities.error)} />}
            </div>
            <div className="cc-grid">
              <span className="cc-grid__title"><span>Layer 3</span><span>{l3 ? `${l3.up}/${l3.total}` : '—'}</span></span>
              {l3 ? <div className="cc-cells" style={{gridTemplateColumns: `repeat(${Math.max(1, l3.total)}, minmax(0, 1fr))`}}>{l3.stores.map(([store, state]) => <Cell key={store} label={store} ok={state === 'UP'} title={`${store} · ${state}`} />)}</div> : layer3.isPending ? <Skeleton height={28} /> : <Failure failure={failureOf(layer3.error)} />}
            </div>
            <div className="cc-grid">
              <span className="cc-grid__title"><span>Layer 4</span><span>{l4 ? `${l4.available}/${l4.total}` : '—'}</span></span>
              {l4 ? <div className="cc-cells cc-cells--small" style={{gridTemplateColumns: `repeat(${Math.max(1, l4.total)}, minmax(0, 1fr))`}}>{l4.entries.map(([name, value]) => <Cell key={name} label={name} ok={value.state === 'AVAILABLE'} title={`${name} · ${String(value.state)} · ${String(value.maturity ?? '')}`} />)}</div> : knowledge.isPending ? <Skeleton height={28} /> : <Failure failure={failureOf(knowledge.error)} />}
            </div>
          </div>
        </section>
      </div>

      <div className="cc-row cc-row--7-5">
        <section className="cc-card" aria-label="Kết quả đầu ra">
          <div className="cc-card__head"><h2>Kết quả đầu ra</h2><span className="cc-muted">tổng trên các run thành công hiện hành</span></div>
          {overview.isPending ? <div className="cc-pad"><Skeleton height={56} /><Skeleton height={16} /><Skeleton height={16} /></div> : overviewFailure ? (
            <div className="cc-pad"><Failure failure={overviewFailure} title="Layer 2 chưa sẵn sàng" /></div>
          ) : (
            <>
              <div className="cc-stats">
                {([['pkg', 'Asset đã xử lý', overview.data?.processed_assets], ['db', 'Output chuẩn hóa', overview.data?.normalized_outputs], ['network', 'Output thực thể', overview.data?.entity_outputs], ['clip', 'Chờ review', overview.data?.needs_review], ['tri', 'Cách ly', overview.data?.quarantined_assets]] as [IconName, string, number | undefined][]).map(([icon, label, value]) => (
                  <div className="cc-stat" key={label}><Icon name={icon} style={{color: 'var(--color-text-tertiary)'}} /><span className="cc-stat__value">{fmt(value)}</span><span className="cc-stat__label">{label}</span></div>
                ))}
              </div>
              <div className="cc-modules">
                <span className="dp-overline">Tiến độ theo module</span>
                {runs.isPending ? <Skeleton height={16} /> : modules.length === 0 ? <span className="cc-muted">{runs.error ? 'Không tải được danh sách run' : 'Chưa có run hiện hành'}</span> : modules.map(module => (
                  <div className="cc-module" key={module.module}>
                    <span className="cc-module__name">{module.module}</span>
                    <span className="cc-module__bar" role="img" aria-label={`${module.module}: ${module.succeeded} succeeded${module.running ? `, ${module.running} đang chạy` : ''} trên ${module.total}`}>
                      <span className="cc-module__ok" style={{width: `${(module.succeeded / module.total) * 100}%`}} />
                      <span className="cc-module__run" style={{width: `${(module.running / module.total) * 100}%`}} />
                    </span>
                    <span className="cc-module__txt">{fmt(module.succeeded)}/{fmt(module.total)}</span>
                  </div>
                ))}
                <span className="cc-legend cc-legend--left"><span><i className="cc-swatch cc-swatch--ok" />Succeeded</span><span><i className="cc-swatch cc-swatch--run" />Đang chạy</span><span><i className="cc-swatch" />Còn lại</span></span>
              </div>
            </>
          )}
        </section>

        <section className="cc-card" aria-label="Hoạt động gần đây">
          <div className="cc-card__head"><h2>Hoạt động gần đây</h2><span style={{flex: 1}} /><Link to="/audit">Mở Audit</Link></div>
          {audit.isPending ? <div className="cc-pad">{Array.from({length: 6}, (_, index) => <Skeleton key={index} height={40} />)}</div> : audit.error ? <div className="cc-pad"><Failure failure={failureOf(audit.error)} title="Audit chưa khả dụng" /></div> : (
            <div className="cc-activity">
              {activityRows(audit.data).length === 0 ? <span className="cc-muted" style={{padding: '12px 0'}}>Chưa có sự kiện audit.</span> : activityRows(audit.data).map(row => (
                <div className="cc-activity__row" key={row.id}>
                  <time className="cc-activity__time" dateTime={row.date} title={row.date}>{row.time}</time>
                  <div className="cc-activity__body">
                    <span className="cc-activity__line"><span className="cc-activity__action">{row.action}</span>{row.outcome ? <StatusBadge code={row.outcome} label={row.outcome} variant={statusVariant(row.outcome === 'COMMITTED' ? 'SUCCEEDED' : row.outcome)} size="sm" /> : null}</span>
                    <span className="cc-activity__meta"><span className="cc-layer">{row.layer}</span>{row.resource ? <IdChip value={row.resource} /> : null}{row.correlation ? <span>corr {row.correlation.slice(0, 4)}…{row.correlation.slice(-4)}</span> : null}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
