import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {Drawer} from 'antd';
import {useEffect, useState, type ReactNode} from 'react';
import {Link, useNavigate, useParams, useSearchParams} from 'react-router-dom';
import {apiRequest, COMMAND_ROLES, isApiError, routes} from '../../../shared/api';
import {useSession} from '../../../shared/api/SessionProvider';
import {ConnectorLogo} from '../../../shared/ui/connectors/ConnectorLogo';
import {Icon} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {PageHeader} from '../../../shared/ui/PageHeader';
import {StatusBadge} from '../../../shared/ui/StatusBadge';
import {CONNECTOR_LABELS, publication, runAcceptedSchema} from '../sourcesModel';
import {
  adapterPin, assetCounts, CONFIG_STATUS, configLines, defaultExpanded, detailQueries, diffLines, durationText, ELIGIBILITY,
  ELIGIBILITY_VARIANT, flatten, formatStamp, isActive, LIFECYCLE, MANIFEST_STATUS, pickLayer2Run, queuedSchema, relativeTime,
  RUN_STATE, sanitize, visibleTree, type Asset, type ConfigVersion, type ManifestItem, type RunItem, type SourceDetail,
} from './detailModel';
import {assetSubtitle, assetTitle, KIND_LABEL, reasonText} from '../assets/assetsModel';
import './detail.css';

const TABS = [
  ['overview', 'Tổng quan'], ['config', 'Cấu hình & phiên bản'], ['runs', 'Runs'], ['assets', 'Asset'], ['manifests', 'Manifest & bàn giao'], ['activity', 'Hoạt động'],
] as const;
type TabKey = (typeof TABS)[number][0];
const DONUT = [['ELIGIBLE', 'var(--color-success-fg)'], ['NEEDS_REVIEW', 'var(--color-review-fg)'], ['OUT_OF_SCOPE', 'var(--color-neutral-fg)']] as const;
const MAX_TREE_ROWS = 600;

function useNow(intervalMs = 1000) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), intervalMs);
    return () => clearInterval(timer);
  }, [intervalMs]);
  return now;
}

export function SourceDetailPage() {
  const {sourceId = ''} = useParams();
  const {session, can} = useSession();
  const client = useQueryClient();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const now = useNow();

  const source = useQuery(detailQueries.source(session, sourceId));
  const runs = useQuery(detailQueries.runs(session));
  const manifests = useQuery(detailQueries.manifests(session, sourceId));
  const layer2 = useQuery(detailQueries.layer2Runs(session));

  const tab: TabKey = (TABS.find(([key]) => key === params.get('tab'))?.[0]) ?? 'overview';
  const setTab = (next: TabKey) => setParams(current => { const copy = new URLSearchParams(current); copy.set('tab', next); return copy; }, {replace: true});

  const [trackedRun, setTrackedRun] = useState<string | null>(null);
  const [dismissed, setDismissed] = useState<Set<string>>(new Set());
  const [drawerAsset, setDrawerAsset] = useState<Asset | null>(null);

  const sourceRuns = (runs.data?.items ?? []).filter(run => run.source_id === sourceId).sort((a, b) => b.created_at.localeCompare(a.created_at));
  const activeRun = sourceRuns.find(run => isActive(run.state));
  const liveId = trackedRun ?? activeRun?.run_id ?? null;
  const live = useQuery({...detailQueries.liveRun(session, liveId ?? ''), enabled: Boolean(liveId)});
  const liveRun = live.data ?? null;
  const busy = Boolean(activeRun) || (liveRun !== null && isActive(liveRun.state));

  const [lastSeen, setLastSeen] = useState<string | null>(null);
  if (liveRun && !isActive(liveRun.state) && lastSeen !== liveRun.run_id) {
    // Terminal state reached: refresh everything that depends on the run (render-time adjustment, then side effects below).
    setLastSeen(liveRun.run_id);
  }
  useEffect(() => {
    if (lastSeen) void client.invalidateQueries({queryKey: ['source', sourceId]});
    if (lastSeen) void client.invalidateQueries({queryKey: ['runs']});
  }, [lastSeen, client, sourceId]);

  const start = useMutation({
    mutationFn: (kind: 'validate' | 'discover') => apiRequest(routes.sourceAction(sourceId, kind), {method: 'POST', schema: runAcceptedSchema, idempotent: true}),
    onSuccess: result => { setTrackedRun(result.data.run_id); void client.invalidateQueries({queryKey: ['runs']}); },
  });
  const cancel = useMutation({
    mutationFn: (runId: string) => apiRequest(routes.layer1RunCancel(runId), {method: 'POST', schema: runAcceptedSchema.or(queuedSchema), idempotent: true}),
    onSuccess: () => { void client.invalidateQueries({queryKey: ['run']}); void client.invalidateQueries({queryKey: ['runs']}); },
  });

  if (source.isPending) return <div className="sd"><div className="dp-skeleton" style={{height: 72}} /><div className="dp-skeleton" style={{height: 320}} /></div>;
  if (source.isError || !source.data) {
    const error = isApiError(source.error) ? source.error : null;
    return (
      <div className="sd">
        <h1 className="dp-sr-only">Chi tiết nguồn dữ liệu</h1>
        <div role="alert" className="sd__panel">
          <span className="sd__panel-icon"><Icon name="alert" size={20} /></span>
          <strong>{error?.status === 404 ? 'Không tìm thấy nguồn' : 'Không tải được nguồn'}</strong>
          <code>{error?.code ?? 'SOURCE_FETCH_FAILED'}{error?.status ? ` · HTTP ${error.status}` : ''}</code>
          {error?.correlationId ? <span className="sd__muted">Correlation ID <IdChip value={error.correlationId} /></span> : null}
          <div className="sd__row"><Link className="dp-btn" to="/sources">Về danh sách nguồn</Link><button type="button" className="dp-btn dp-btn--primary" onClick={() => void source.refetch()}><Icon name="refresh" size={14} />Thử lại</button></div>
        </div>
      </div>
    );
  }

  const data = source.data;
  const connectorName = CONNECTOR_LABELS[data.connector_key] ?? data.connector_key;
  const pub = publication(data);
  const canRun = can(COMMAND_ROLES.sourceRun);
  const canValidate = canRun && data.allowed_actions.includes('VALIDATE') && !busy;
  const canDiscover = canRun && data.allowed_actions.includes('DISCOVER') && !busy;
  const versions = [...data.configuration_versions].sort((a, b) => b.version_no - a.version_no);
  const currentManifest = (manifests.data?.items ?? []).find(item => item.status === 'CURRENT') ?? null;
  const counts: Record<TabKey, number | null> = {
    overview: null, config: versions.length, runs: sourceRuns.length, assets: data.assets.length, manifests: manifests.data?.items.length ?? null, activity: data.activity.length,
  };
  const banner = liveRun && !isActive(liveRun.state) && !dismissed.has(liveRun.run_id) ? liveRun : null;

  const trigger = (kind: 'validate' | 'discover') => { setDismissed(new Set()); start.mutate(kind); };
  const runLabel = (run: RunItem) => (run.kind === 'discover' ? 'Discovery' : 'Validation');

  return (
    <div className="sd">
      <PageHeader overline="L5-M02 · Source & Connector" title={data.display_name} />
      <div className="sd__head">
        <span className="sd__logo"><ConnectorLogo connectorKey={data.connector_key} connectorName={connectorName} /></span>
        <div className="sd__id">
          <span className="sd__idline"><code>{data.source_key}</code><span aria-hidden="true">·</span><span>source_id</span><IdChip value={data.source_id} /></span>
        </div>
        <div className="sd__head-actions">
          <span className="sd__tip-wrap" title={busy ? 'Đang có run chạy' : !canRun ? 'Cần role OPERATOR' : undefined}>
            <button type="button" className="dp-btn" disabled={!canValidate || start.isPending} onClick={() => trigger('validate')}>Validate</button>
            <button type="button" className="dp-btn dp-btn--primary" disabled={!canDiscover || start.isPending} onClick={() => trigger('discover')}>Discover</button>
          </span>
        </div>
      </div>
      <div className="sd__badges">
        <Badge label="Lifecycle"><StatusBadge code={data.lifecycle} label={LIFECYCLE[data.lifecycle]} size="sm" /></Badge>
        <Badge label="Validation"><StatusBadge code={data.validation_state} label={RUN_STATE[data.validation_state]} size="sm" /></Badge>
        <Badge label="Discovery"><StatusBadge code={data.discovery_state} label={RUN_STATE[data.discovery_state]} size="sm" /></Badge>
        <Badge label="Publication"><StatusBadge code={pub.code} label={pub.label} variant={pub.variant} size="sm" /></Badge>
      </div>

      {start.isError ? <div role="alert" className="sd__banner sd__banner--danger"><Icon name="alert" size={16} /><span>Không bắt đầu được run ({isApiError(start.error) ? `${start.error.code}${start.error.status ? ` · HTTP ${start.error.status}` : ''}` : 'UNKNOWN_ERROR'}).</span></div> : null}

      {liveRun && isActive(liveRun.state) ? (
        <section aria-live="polite" className="sd__run sd__run--live">
          <span className="sd__spinner" aria-hidden="true" />
          <div className="sd__run-body">
            <span className="sd__run-title"><strong>{runLabel(liveRun)}</strong><IdChip value={liveRun.run_id} /></span>
            <span className="sd__progress-line">
              <span className="sd__bar" role="progressbar" aria-valuenow={liveRun.progress} aria-valuemin={0} aria-valuemax={100}><span style={{width: `${liveRun.progress}%`}} /></span>
              <span className="sd__mono">{liveRun.progress}%</span>
            </span>
            <span className="sd__run-meta"><span>current_step: <code>{liveRun.current_step ?? liveRun.state}</code></span><span>Đã chạy {durationText(liveRun.created_at, null, now)}</span></span>
          </div>
          {liveRun.allowed_actions.includes('CANCEL') && canRun ? <button type="button" className="dp-btn" disabled={cancel.isPending} onClick={() => cancel.mutate(liveRun.run_id)}>Hủy</button> : null}
        </section>
      ) : null}
      {banner ? (
        <section aria-live="polite" className={`sd__run sd__run--${banner.state === 'SUCCEEDED' ? 'ok' : 'bad'}`}>
          <Icon name={banner.state === 'SUCCEEDED' ? 'ok' : 'alert'} size={18} />
          <div className="sd__run-body">
            <span className="sd__run-title"><strong>{runLabel(banner)} {RUN_STATE[banner.state]?.toLowerCase() ?? banner.state}</strong><IdChip value={banner.run_id} />{banner.current_step && banner.current_step !== banner.state ? <code>{banner.current_step}</code> : null}</span>
            <span className="sd__run-meta"><span>Thời lượng {durationText(banner.created_at, banner.completed_at)}</span></span>
          </div>
          <span className="sd__row"><Link className="dp-btn dp-btn--sm" to={`/sources/runs/${banner.run_id}`}>Xem kết quả</Link><button type="button" className="dp-icon-btn dp-icon-btn--sm" aria-label="Đóng" onClick={() => setDismissed(new Set([...dismissed, banner.run_id]))}><Icon name="x" size={14} /></button></span>
        </section>
      ) : null}

      <div role="tablist" aria-label="Chi tiết nguồn" className="sd__tabs">
        {TABS.map(([key, label]) => (
          <button key={key} type="button" role="tab" aria-selected={tab === key} className={tab === key ? 'is-on' : ''} onClick={() => setTab(key)}>
            {label}{counts[key] !== null ? <span>{counts[key]}</span> : null}
          </button>
        ))}
      </div>

      {tab === 'overview' ? <Overview data={data} connectorName={connectorName} runs={sourceRuns} manifest={currentManifest} layer2={layer2.data?.items ?? []} layer2Failed={layer2.isError} now={now} /> : null}
      {tab === 'config' ? <ConfigTab versions={versions} credentialRef={data.credential_ref} /> : null}
      {tab === 'runs' ? <RunsTab runs={sourceRuns} loading={runs.isPending} failed={runs.isError} /> : null}
      {tab === 'assets' ? <AssetsTab assets={data.assets} onOpen={setDrawerAsset} /> : null}
      {tab === 'manifests' ? <ManifestsTab manifests={manifests.data?.items ?? []} loading={manifests.isPending} failed={manifests.isError} can={can(COMMAND_ROLES.runControl)} /> : null}
      {tab === 'activity' ? <ActivityTab data={data} /> : null}

      <Drawer open={drawerAsset !== null} onClose={() => setDrawerAsset(null)} size={560} destroyOnHidden title={drawerAsset ? <span className="sd__dtitle"><strong>{assetTitle(drawerAsset)}</strong><small>{drawerAsset.identity}</small></span> : null}>
        {drawerAsset ? <AssetDrawer asset={drawerAsset} onOpenFull={() => void navigate(`/sources/assets/${drawerAsset.asset_id}`)} /> : null}
      </Drawer>
    </div>
  );
}

function Badge({label, children}: {label: string; children: ReactNode}) {
  return <span className="sd__badge"><span>{label}</span>{children}</span>;
}

function Card({title, badge, children}: {title: string; badge?: ReactNode; children: ReactNode}) {
  return <section className="sd__card"><div className="sd__card-head"><h2>{title}</h2>{badge}</div>{children}</section>;
}

function KV({k, children, sub}: {k: string; children: ReactNode; sub?: string}) {
  return <div className="sd__kv"><span>{k}</span><span>{children}{sub ? <small>{sub}</small> : null}</span></div>;
}

function Overview({data, connectorName, runs, manifest, layer2, layer2Failed, now}: {data: SourceDetail; connectorName: string; runs: RunItem[]; manifest: ManifestItem | null; layer2: {run_id: string; state?: string | undefined; source_id?: string | null | undefined; manifest_id?: string | null | undefined}[]; layer2Failed: boolean; now: number}) {
  const {session} = useSession();
  const lastValidate = runs.find(run => run.kind === 'validate');
  const lastDiscover = runs.find(run => run.kind === 'discover');
  const counts = assetCounts(data.assets);
  const total = data.assets.length;
  const circumference = 2 * Math.PI * 36;
  const segments = DONUT.reduce<{key: string; color: string; length: number; offset: number}[]>((acc, [key, color]) => {
    const length = total ? (counts[key] ?? 0) / total * circumference : 0;
    const offset = acc.length ? acc[acc.length - 1]!.offset + acc[acc.length - 1]!.length : 0;
    return [...acc, {key, color, length, offset}];
  }, []);
  const handoff = useQuery({...detailQueries.handoff(session, manifest?.manifest_id ?? ''), enabled: Boolean(manifest)});
  const l2 = pickLayer2Run(layer2, data.source_id, manifest?.manifest_id);
  return (
    <div className="sd__grid">
      <Card title="Nhận diện">
        <KV k="source_key"><code>{data.source_key}</code></KV>
        <KV k="display_name">{data.display_name}</KV>
        <KV k="connector">{connectorName}</KV>
        <KV k="technical_owner">{data.technical_owner_id ?? '—'}</KV>
        <KV k="business_owner">{data.business_owner_id ? data.business_owner_id : <span className="sd__warn">Thiếu — chặn publish manifest</span>}</KV>
        <KV k="updated_at" sub={`· ${relativeTime(data.updated_at, now)}`}>{formatStamp(data.updated_at)}</KV>
      </Card>
      <Card title="Sức khỏe kết nối" badge={<StatusBadge code={data.validation_state} label={RUN_STATE[data.validation_state]} size="sm" />}>
        <KV k="validation_state · lần validate gần nhất" sub={lastValidate ? `· ${relativeTime(lastValidate.created_at, now)} · ${durationText(lastValidate.created_at, lastValidate.completed_at)}` : undefined}>{lastValidate ? formatStamp(lastValidate.created_at) : 'Chưa từng validate'}</KV>
        {lastValidate?.current_step && lastValidate.current_step !== lastValidate.state ? <KV k="terminal_code"><code>{lastValidate.current_step}</code></KV> : null}
      </Card>
      <Card title="Discovery gần nhất" badge={<StatusBadge code={data.discovery_state} label={RUN_STATE[data.discovery_state]} size="sm" />}>
        {total === 0 ? <p className="sd__muted">Chưa có asset nào được khám phá.</p> : (
          <div className="sd__donut-wrap">
            <span className="sd__donut" role="img" aria-label={`${total} asset`}>
              <svg viewBox="0 0 100 100" width="104" height="104" aria-hidden="true">
                <circle cx="50" cy="50" r="36" fill="none" stroke="var(--color-neutral-bg)" strokeWidth="14" />
                {segments.filter(segment => segment.length > 0).map(segment => (
                  <circle key={segment.key} cx="50" cy="50" r="36" fill="none" stroke={segment.color} strokeWidth="14" strokeDasharray={`${segment.length} ${circumference - segment.length}`} strokeDashoffset={-segment.offset} transform="rotate(-90 50 50)" />
                ))}
              </svg>
              <span className="sd__donut-label"><b>{total}</b><small>asset</small></span>
            </span>
            <div className="sd__legend">{DONUT.map(([key, color]) => <span key={key}><i style={{background: color}} aria-hidden="true" /><span>{ELIGIBILITY[key]}</span><b>{counts[key] ?? 0}</b></span>)}</div>
          </div>
        )}
        {lastDiscover ? <div className="sd__muted">Chạy lúc {formatStamp(lastDiscover.created_at)} · {durationText(lastDiscover.created_at, lastDiscover.completed_at)}</div> : null}
      </Card>
      <Card title="Bàn giao Layer 2" badge={manifest ? <StatusBadge code="CURRENT" label="Hiện hành" size="sm" /> : <StatusBadge code="NOT_PUBLISHED" label="Chưa publish" variant="neutral" size="sm" />}>
        {manifest ? (
          <>
            <KV k="manifest_version">v{manifest.manifest_version}</KV>
            <KV k="published_at" sub={`· ${relativeTime(manifest.published_at, now)}`}>{formatStamp(manifest.published_at)}</KV>
            <KV k="delivery_state">{handoff.data ? <StatusBadge code={handoff.data.delivery_state ?? handoff.data.read_reference.revocation_state} size="sm" /> : handoff.isError ? <span className="sd__muted">Không đọc được handoff{isApiError(handoff.error) ? ` (${handoff.error.code})` : ''}</span> : '…'}</KV>
            <KV k="Processing Run">{layer2Failed ? <span className="sd__muted">Layer 2 không khả dụng</span> : l2 ? <Link to={`/pipeline/runs/${l2.run_id}`}>Mở run <code>{l2.run_id.slice(0, 8)}…</code></Link> : <span className="sd__muted">Chưa có Processing Run</span>}</KV>
          </>
        ) : <p className="sd__muted">Chưa có manifest được publish cho nguồn này.</p>}
      </Card>
    </div>
  );
}

function ConfigTab({versions, credentialRef}: {versions: ConfigVersion[]; credentialRef?: string | undefined}) {
  const [selected, setSelected] = useState<string | null>(null);
  const [diff, setDiff] = useState(false);
  const [from, setFrom] = useState<number | null>(null);
  const [to, setTo] = useState<number | null>(null);
  if (versions.length === 0) return <div className="sd__panel sd__panel--plain"><strong>Chưa có phiên bản cấu hình</strong></div>;
  const current = versions.find(version => version.config_version_id === selected) ?? versions[0]!;
  const fromVersion = versions.find(version => version.version_no === (from ?? versions[1]?.version_no ?? versions[0]!.version_no)) ?? versions[0]!;
  const toVersion = versions.find(version => version.version_no === (to ?? versions[0]!.version_no)) ?? versions[0]!;
  const result = diff ? diffLines(configLines(fromVersion), configLines(toVersion)) : null;
  return (
    <div className="sd__config">
      <Card title="Phiên bản cấu hình" badge={versions.length > 1 ? <button type="button" className="dp-btn dp-btn--sm" onClick={() => setDiff(value => !value)}>{diff ? 'Đóng so sánh' : 'So sánh 2 phiên bản'}</button> : undefined}>
        <div className="sd__timeline">
          {versions.map((version, index) => (
            <button key={version.config_version_id} type="button" aria-pressed={version.config_version_id === current.config_version_id} className={`sd__ver${version.config_version_id === current.config_version_id ? ' is-on' : ''}`} onClick={() => setSelected(version.config_version_id)}>
              <span className="sd__ver-rail"><span className="sd__ver-dot" />{index < versions.length - 1 ? <span className="sd__ver-line" /> : null}</span>
              <span className="sd__ver-body">
                <span className="sd__row"><strong>v{version.version_no}</strong><StatusBadge code={version.status} label={CONFIG_STATUS[version.status]} size="sm" /></span>
                <span className="sd__muted">{formatStamp(version.created_at)}{version.created_by ? ` · ${version.created_by}` : ''}</span>
                {version.change_summary ? <span className="sd__muted">{version.change_summary}</span> : null}
                {version.canonical_hash ? <IdChip value={version.canonical_hash} head={12} tail={4} /> : null}
              </span>
            </button>
          ))}
        </div>
      </Card>
      {!diff ? (
        <section className="sd__card sd__code-card">
          <div className="sd__card-head"><h2><code>config.v{current.version_no}.json</code></h2><span className="sd__muted">đã sanitize</span></div>
          <div className="sd__code" role="region" aria-label="Cấu hình đã sanitize">
            {configLines(current).map((line, index) => <div key={index} className="sd__code-line"><span aria-hidden="true">{index + 1}</span><code>{line}</code></div>)}
            <div className="sd__code-line"><span aria-hidden="true">·</span><span className="sd__code-ref"><code>credential_ref</code>{current.credential_ref_id ?? credentialRef ? <IdChip value={(current.credential_ref_id ?? credentialRef) as string} /> : <span className="sd__muted">—</span>}</span></div>
          </div>
          <div className="sd__foot"><Icon name="lock" size={13} />Chỉ hiển thị endpoint và scope; credential chỉ có credential_ref.</div>
        </section>
      ) : (
        <section className="sd__card sd__code-card">
          <div className="sd__card-head">
            <h2>So sánh phiên bản</h2>
            <span className="sd__row">
              <select aria-label="Từ" className="sd__select" value={fromVersion.version_no} onChange={event => setFrom(Number(event.target.value))}>{versions.map(version => <option key={version.version_no} value={version.version_no}>v{version.version_no}</option>)}</select>
              <Icon name="arrow" size={14} aria-hidden />
              <select aria-label="Đến" className="sd__select" value={toVersion.version_no} onChange={event => setTo(Number(event.target.value))}>{versions.map(version => <option key={version.version_no} value={version.version_no}>v{version.version_no}</option>)}</select>
            </span>
          </div>
          <div className="sd__diff" role="region" aria-label="So sánh cấu hình">
            {result?.rows.map((row, index) => (
              <div key={index} className="sd__diff-row">
                <div className={`sd__diff-cell sd__diff-cell--${row.left.kind}`}><span aria-hidden="true">{row.left.n || ''}</span><span aria-hidden="true">{row.left.kind === 'del' ? '−' : ''}</span><code>{row.left.text}</code></div>
                <div className={`sd__diff-cell sd__diff-cell--${row.right.kind}`}><span aria-hidden="true">{row.right.n || ''}</span><span aria-hidden="true">{row.right.kind === 'add' ? '+' : ''}</span><code>{row.right.text}</code></div>
              </div>
            ))}
          </div>
          <div className="sd__foot"><span><b className="sd__add">+</b> {result?.added ?? 0} dòng thêm</span><span><b className="sd__del">−</b> {result?.removed ?? 0} dòng bỏ</span></div>
        </section>
      )}
    </div>
  );
}

function RunsTab({runs, loading, failed}: {runs: RunItem[]; loading: boolean; failed: boolean}) {
  if (failed) return <NotConfiguredState title="Không đọc được danh sách run" code="RUNS_FETCH_FAILED" />;
  if (loading) return <div className="dp-skeleton" style={{height: 200}} />;
  if (runs.length === 0) return <div className="sd__panel sd__panel--plain"><strong>Chưa có run validation hoặc discovery</strong></div>;
  return (
    <section className="sd__table" aria-label="Runs của nguồn">
      <div className="sd__trow sd__trow--head sd__trow--runs"><span>Run</span><span>Trạng thái</span><span>Tiến độ</span><span>Bước / mã kết thúc</span><span>Tạo lúc</span><span>Hoàn tất</span><span>Thời lượng</span></div>
      {runs.map(run => (
        <Link key={run.run_id} to={`/sources/runs/${run.run_id}`} className="sd__trow sd__trow--runs sd__trow--link">
          <span className="sd__row"><span className="sd__kind">{run.kind === 'discover' ? 'Discovery' : 'Validation'}</span><IdChip value={run.run_id} /></span>
          <span><StatusBadge code={run.state} label={RUN_STATE[run.state]} size="sm" /></span>
          <span className="sd__progress-line"><span className="sd__bar" role="progressbar" aria-valuenow={run.progress} aria-valuemin={0} aria-valuemax={100}><span style={{width: `${run.progress}%`}} /></span><span className="sd__mono">{run.progress}%</span></span>
          <span className="sd__mono sd__ellipsis" title={run.current_step ?? undefined}>{run.current_step ?? '—'}</span>
          <span className="sd__time">{formatStamp(run.created_at)}</span>
          <span className="sd__time">{formatStamp(run.completed_at)}</span>
          <span className="sd__time">{durationText(run.created_at, run.completed_at)}</span>
        </Link>
      ))}
    </section>
  );
}

function AssetsTab({assets, onOpen}: {assets: Asset[]; onOpen: (asset: Asset) => void}) {
  const [expanded, setExpanded] = useState<Set<string> | null>(null);
  if (assets.length === 0) return <div className="sd__panel sd__panel--plain"><strong>Chưa có asset — chạy Discover để khám phá cấu trúc nguồn</strong></div>;
  const open = expanded ?? defaultExpanded(assets);
  const rows = visibleTree(assets, open);
  const shown = rows.slice(0, MAX_TREE_ROWS);
  const counts = assetCounts(assets);
  const toggle = (identity: string) => setExpanded(() => { const next = new Set(open); if (next.has(identity)) next.delete(identity); else next.add(identity); return next; });
  const kinds = [...new Set(assets.filter(asset => !assets.some(other => other.identity === asset.parent)).map(asset => asset.kind))];
  return (
    <section className="sd__card sd__tree">
      <div className="sd__card-head"><h2>Cây asset · {kinds.join(' / ') || 'asset'}</h2><span className="sd__legend sd__legend--inline">{DONUT.map(([key, color]) => <span key={key}><i style={{background: color}} aria-hidden="true" />{ELIGIBILITY[key]} {counts[key] ?? 0}</span>)}</span></div>
      <div role="tree" aria-label="Cây asset">
        {shown.map(({asset, depth, children, open: isOpen}) => (
          <div key={asset.asset_id} role="treeitem" aria-expanded={children > 0 ? isOpen : undefined} aria-level={depth + 1} tabIndex={0} className="sd__node" style={{paddingLeft: 12 + depth * 20}} onClick={() => onOpen(asset)} onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); onOpen(asset); } else if (event.key === 'ArrowRight' && children > 0 && !isOpen) toggle(asset.identity); else if (event.key === 'ArrowLeft' && isOpen) toggle(asset.identity); }}>
            {children > 0 ? <button type="button" className="sd__twisty" aria-label={isOpen ? 'Thu gọn' : 'Mở rộng'} onClick={event => { event.stopPropagation(); toggle(asset.identity); }}><Icon name={isOpen ? 'chevDown' : 'chevRight'} size={14} /></button> : <span className="sd__twisty" />}
            <span className="sd__kind">{KIND_LABEL[asset.kind] ?? asset.kind}</span>
            <span className="sd__node-name" title={asset.identity}>{assetTitle(asset)}</span>
            <span className="sd__node-meta">{children > 0 ? `${children} mục con` : assetSubtitle(asset)}</span>
            <StatusBadge code={asset.eligibility_state} label={ELIGIBILITY[asset.eligibility_state]} variant={ELIGIBILITY_VARIANT[asset.eligibility_state]} size="sm" />
          </div>
        ))}
      </div>
      <div className="sd__foot">Hiển thị {shown.length} / {assets.length} asset · bấm một dòng để xem chi tiết{rows.length > shown.length ? ` · còn ${rows.length - shown.length} dòng nữa, thu gọn bớt nhánh` : ''}</div>
    </section>
  );
}

function AssetDrawer({asset, onOpenFull}: {asset: Asset; onOpenFull: () => void}) {
  const meta = flatten(asset.technical_metadata);
  const provenance = flatten(sanitize(asset.provenance));
  return (
    <div className="sd__drawer">
      <div className="sd__dsec">
        <span className="dp-overline">Eligibility</span>
        <StatusBadge code={asset.eligibility_state} label={ELIGIBILITY[asset.eligibility_state]} variant={ELIGIBILITY_VARIANT[asset.eligibility_state]} size="sm" />
        <span className="sd__muted" title={asset.eligibility_reason ?? undefined}>{reasonText(asset.eligibility_reason) || 'Chưa có lý do.'}</span>
      </div>
      <div className="sd__table sd__table--plain">
        <KV k="kind">{asset.kind}</KV>
        <KV k="identity"><code className="sd__wrap">{asset.identity}</code></KV>
        <KV k="fact_origin">{asset.fact_origin ?? '—'}</KV>
        {asset.candidate_id ? <KV k="candidate_id"><IdChip value={asset.candidate_id} /></KV> : null}
        {asset.candidate_checksum ? <KV k="candidate_checksum"><IdChip value={asset.candidate_checksum} head={12} tail={4} /></KV> : null}
        {asset.policy_version ? <KV k="policy_version"><code>{asset.policy_version}</code></KV> : null}
      </div>
      {meta.length > 0 ? <div className="sd__dsec"><span className="dp-overline">Metadata kỹ thuật</span><div className="sd__table sd__table--plain">{meta.map(item => <KV key={item.k} k={item.k}><code className="sd__wrap">{item.v}</code></KV>)}</div></div> : null}
      {provenance.length > 0 ? <div className="sd__dsec"><span className="dp-overline">Provenance</span><div className="sd__table sd__table--plain">{provenance.map(item => <KV key={item.k} k={item.k}><code className="sd__wrap">{item.v}</code></KV>)}</div></div> : null}
      <button type="button" className="dp-btn" onClick={onOpenFull}>Mở trong Asset Explorer</button>
    </div>
  );
}

function ManifestsTab({manifests, loading, failed, can}: {manifests: ManifestItem[]; loading: boolean; failed: boolean; can: boolean}) {
  const [open, setOpen] = useState<string | null>(null);
  if (failed) return <NotConfiguredState title="Không đọc được manifest" code="MANIFESTS_FETCH_FAILED" />;
  if (loading) return <div className="dp-skeleton" style={{height: 160}} />;
  if (manifests.length === 0) return <div className="sd__panel sd__panel--plain"><strong>Chưa có manifest được publish</strong></div>;
  return (
    <section className="sd__table" aria-label="Manifest của nguồn">
      <div className="sd__trow sd__trow--head sd__trow--manifest"><span /><span>Phiên bản</span><span>Trạng thái</span><span>Publish lúc</span><span>Asset trong manifest</span><span>Integrity checksum</span><span>Adapter pin</span></div>
      {manifests.map(manifest => (
        <div key={manifest.manifest_id} className="sd__mrow">
          <div role="button" tabIndex={0} aria-expanded={open === manifest.manifest_id} className="sd__trow sd__trow--manifest sd__trow--link" onClick={() => setOpen(open === manifest.manifest_id ? null : manifest.manifest_id)} onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); setOpen(open === manifest.manifest_id ? null : manifest.manifest_id); } }}>
            <Icon name={open === manifest.manifest_id ? 'chevDown' : 'chevRight'} size={14} />
            <span className="sd__mono">v{manifest.manifest_version}</span>
            <span><StatusBadge code={manifest.status} label={MANIFEST_STATUS[manifest.status]} size="sm" /></span>
            <span className="sd__time">{formatStamp(manifest.published_at)}</span>
            <span className="sd__mono">{manifest.assets.length}</span>
            <IdChip value={manifest.checksum} head={12} tail={4} />
            <span className="sd__mono">{adapterPin(manifest.adapter)}</span>
          </div>
          {open === manifest.manifest_id ? <HandoffPanel manifest={manifest} can={can} /> : null}
        </div>
      ))}
    </section>
  );
}

function HandoffPanel({manifest, can}: {manifest: ManifestItem; can: boolean}) {
  const {session} = useSession();
  const client = useQueryClient();
  const handoff = useQuery(detailQueries.handoff(session, manifest.manifest_id));
  const process = useMutation({
    mutationFn: () => apiRequest(routes.layer2ProcessManifest(manifest.manifest_id), {method: 'POST', schema: queuedSchema, idempotent: true}),
    onSuccess: () => { void client.invalidateQueries({queryKey: ['layer2-runs']}); },
  });
  return (
    <div className="sd__handoff">
      <span className="dp-overline">Bàn giao (handoff)</span>
      {handoff.isPending ? <div className="dp-skeleton" style={{height: 90}} /> : null}
      {handoff.isError ? <div role="alert" className="sd__banner sd__banner--danger"><Icon name="alert" size={16} /><span>Không đọc được handoff{isApiError(handoff.error) ? ` (${handoff.error.code}${handoff.error.status ? ` · HTTP ${handoff.error.status}` : ''})` : ''}. Read reference có thể đã hết hạn hoặc nguồn bị vô hiệu.</span></div> : null}
      {handoff.data ? (
        <div className="sd__table sd__table--plain">
          <KV k="read_reference"><IdChip value={handoff.data.read_reference.reference_id} /></KV>
          <KV k="audience"><code>{handoff.data.read_reference.audience}</code></KV>
          <KV k="delivery_state"><StatusBadge code={handoff.data.delivery_state ?? handoff.data.read_reference.revocation_state} size="sm" /></KV>
          <KV k="revocation_state">{handoff.data.read_reference.revocation_state ?? '—'}</KV>
          <KV k="expires_at">{formatStamp(handoff.data.read_reference.expires_at)}</KV>
          <KV k="eligible_assets">{handoff.data.eligible_assets.length}</KV>
          <KV k="provenance">{handoff.data.config_reference ? <span className="sd__row">config <IdChip value={handoff.data.config_reference} /></span> : '—'}</KV>
        </div>
      ) : null}
      {manifest.status === 'CURRENT' ? (
        <div className="sd__row">
          <button type="button" className="dp-btn dp-btn--sm" disabled={!can || process.isPending} title={can ? undefined : 'Cần role OPERATOR'} onClick={() => process.mutate()}>Xếp hàng xử lý Layer 2</button>
          {process.isSuccess ? <span className="sd__ok" role="status">Đã xếp hàng — theo dõi ở Processing Runs.</span> : null}
          {process.isError ? <span className="sd__warn" role="alert">Không xếp hàng được ({isApiError(process.error) ? process.error.code : 'UNKNOWN_ERROR'}).</span> : null}
        </div>
      ) : null}
    </div>
  );
}

function ActivityTab({data}: {data: SourceDetail}) {
  const items = [...data.activity].sort((a, b) => b.occurred_at.localeCompare(a.occurred_at));
  if (items.length === 0) return <div className="sd__panel sd__panel--plain"><strong>Chưa có hoạt động nào được ghi</strong></div>;
  return (
    <section className="sd__card">
      <div className="sd__card-head"><h2>Hoạt động của nguồn</h2><Link to={`/audit?resource=${encodeURIComponent(data.source_id)}`}>Mở Audit</Link></div>
      <div className="sd__activity">
        {items.map((item, index) => (
          <div key={item.event_id ?? index} className="sd__act">
            <span className="sd__time">{formatStamp(item.occurred_at)}</span>
            <span className="sd__ver-rail"><span className="sd__ver-dot" />{index < items.length - 1 ? <span className="sd__ver-line" /> : null}</span>
            <div className="sd__act-body">
              <span className="sd__row"><strong className="sd__mono">{item.action}</strong>{item.result ? <StatusBadge code={item.result} size="sm" /> : null}</span>
              <span className="sd__muted">{item.principal_id ?? '—'}{item.reason ? ` · ${item.reason}` : ''}{item.correlation_id ? <> · <code>corr {item.correlation_id.slice(0, 8)}</code></> : null}</span>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
