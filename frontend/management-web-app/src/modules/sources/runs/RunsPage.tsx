import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {Drawer} from 'antd';
import {useEffect, useState} from 'react';
import {Link, useNavigate, useParams} from 'react-router-dom';
import {apiRequest, COMMAND_ROLES, isApiError, routes} from '../../../shared/api';
import {useSession} from '../../../shared/api/SessionProvider';
import {Icon} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {LiveIndicator, PageHeader} from '../../../shared/ui/PageHeader';
import {StatusBadge} from '../../../shared/ui/StatusBadge';
import {durationText} from '../detail/detailModel';
import {sourceListQuery, type SourceItem} from '../sourcesModel';
import {
  filterRuns, formatStamp, isActive, isFiltered, KIND_LABEL, medianText, NO_FILTERS, outcomeFor, phasesFor, retriedSchema, RUN_STATE,
  runStats, runsQueries, STATE_COLOR, stateCounts, timeParts, type RunFilters, type RunItem,
} from './runsModel';
import './runs.css';
import {useAutoDismiss} from '../../../shared/ui/useAutoDismiss';

type Toast = {tone: 'ok' | 'error'; text: string} | null;

export function RunsPage() {
  const {runId} = useParams();
  const navigate = useNavigate();
  const {session, can} = useSession();
  const client = useQueryClient();
  const runsQuery = useQuery(runsQueries.list(session));
  const sourcesQuery = useQuery(sourceListQuery(session));
  const candidatesQuery = useQuery(runsQueries.candidates(session));
  const [filters, setFilters] = useState<RunFilters>(NO_FILTERS);
  const [banner, setBanner] = useState(true);
  const [toast, setToast] = useState<Toast>(null);
  useAutoDismiss(toast, setToast, null);
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);

  const runs = [...(runsQuery.data?.items ?? [])].sort((a, b) => b.created_at.localeCompare(a.created_at));
  const sources = new Map<string, SourceItem>((sourcesQuery.data?.items ?? []).map(source => [source.source_id, source]));
  const visible = filterRuns(runs, filters);
  const stats = runStats(runs, now);
  const counts = stateCounts(runs);
  const selected = runs.find(run => run.run_id === runId) ?? null;
  const canControl = can(COMMAND_ROLES.sourceRun);
  const sourceName = (run: RunItem) => sources.get(run.source_id ?? '')?.source_key ?? (run.source_id ? `${run.source_id.slice(0, 8)}…` : '—');
  const sourceIds = [...new Set(runs.map(run => run.source_id).filter((value): value is string => Boolean(value)))];

  const act = useMutation({
    mutationFn: ({run, kind}: {run: RunItem; kind: 'cancel' | 'retry'}) =>
      apiRequest(kind === 'cancel' ? routes.layer1RunCancel(run.run_id) : routes.layer1RunRetry(run.run_id), {method: 'POST', schema: retriedSchema, idempotent: true}),
    onSuccess: (_result, {kind}) => {
      setToast({tone: 'ok', text: kind === 'cancel' ? 'Đã gửi lệnh hủy run.' : 'Đã gửi lệnh thử lại — run mới sẽ xuất hiện trong danh sách.'});
      void client.invalidateQueries({queryKey: ['runs']});
    },
    onError: (error, {kind}) => setToast({tone: 'error', text: `Không ${kind === 'cancel' ? 'hủy' : 'thử lại'} được run (${isApiError(error) ? `${error.code}${error.status ? ` · HTTP ${error.status}` : ''}` : 'UNKNOWN_ERROR'}).`}),
  });

  const set = (patch: Partial<RunFilters>) => setFilters(current => ({...current, ...patch}));
  const select = (props: {label: string; key: keyof RunFilters; all: string; options: [string, string][]}) => (
    <select aria-label={props.label} className="vr__select" value={filters[props.key]} onChange={event => set({[props.key]: event.target.value})}>
      <option value="">{props.all}</option>
      {props.options.map(([value, text]) => <option key={value} value={value}>{text}</option>)}
    </select>
  );
  const active = runs.some(run => isActive(run.state));

  return (
    <div className="vr">
      <PageHeader
        overline="L5-M02 · Source & Connector"
        title="Validation & Discovery"
        description="Run của Layer 1 (L1-M03) — khác với Processing Run của Layer 2"
        actions={<Link className="dp-btn" to="/sources">Xem nguồn dữ liệu</Link>}
        live={<LiveIndicator updatedAt={runsQuery.dataUpdatedAt} paused={false} refreshing={runsQuery.isFetching} onRefresh={() => void runsQuery.refetch()} />}
      />
      {banner ? (
        <div role="note" className="vr__note">
          <Icon name="info" size={16} />
          <span>Đây là run kiểm tra kết nối và khám phá asset của <b>Layer 1</b>. Processing Run (xử lý dữ liệu) của Layer 2 nằm ở <Link to="/pipeline/runs">Pipeline</Link>.</span>
          <button type="button" className="dp-icon-btn dp-icon-btn--sm" aria-label="Đóng ghi chú" onClick={() => setBanner(false)}><Icon name="x" size={14} /></button>
        </div>
      ) : null}
      {toast ? (
        <div role="status" className={`vr__toast vr__toast--${toast.tone}`}>
          <Icon name={toast.tone === 'ok' ? 'ok' : 'alert'} size={16} /><span>{toast.text}</span>
          <button type="button" className="dp-icon-btn dp-icon-btn--sm" aria-label="Đóng thông báo" onClick={() => setToast(null)}><Icon name="x" size={14} /></button>
        </div>
      ) : null}

      <section aria-label="Tổng quan run" className="vr__overview">
        <div className="vr__dist">
          <span className="vr__dist-head"><span>Phân bố theo trạng thái</span><span className="vr__faint">{runs.length} run</span></span>
          <div role="img" aria-label={counts.map(item => `${item.state} ${item.n}`).join(', ')} className="vr__segs">
            {runs.length === 0 ? <span className="vr__seg vr__seg--empty" /> : counts.filter(item => item.n > 0).map(item => <span key={item.state} className="vr__seg" title={`${item.state}: ${item.n}`} style={{flex: item.n, background: STATE_COLOR[item.state]}} />)}
          </div>
          <div className="vr__legend">{counts.map(item => <span key={item.state}><i aria-hidden="true" style={{background: STATE_COLOR[item.state]}} /><span>{item.state}</span><b>{item.n}</b></span>)}</div>
        </div>
        <div className="vr__stats">
          <div><span>{stats.running}</span><small>đang chạy</small></div>
          <div><span className={stats.failed24h > 0 ? 'is-danger' : ''}>{stats.failed24h}</span><small>thất bại 24h</small></div>
          <div><span>{medianText(stats.medianMs)}</span><small>thời lượng trung vị</small></div>
        </div>
      </section>

      <div className="vr__bar">
        {select({label: 'Loại', key: 'kind', all: 'Mọi loại', options: [['validate', 'Validation'], ['discover', 'Discovery']]})}
        {select({label: 'Trạng thái', key: 'state', all: 'Mọi trạng thái', options: Object.entries(RUN_STATE).filter(([key]) => key !== 'NOT_RUN').map(([key, text]) => [key, `${text} · ${key}`])})}
        {select({label: 'Nguồn', key: 'source', all: 'Mọi nguồn', options: sourceIds.map(id => [id, sources.get(id)?.source_key ?? `${id.slice(0, 8)}…`])})}
        <span className="vr__spacer" />
        {isFiltered(filters) ? <button type="button" className="vr__link" onClick={() => setFilters(NO_FILTERS)}>Xóa bộ lọc</button> : null}
        <span className="vr__faint">Hiển thị {visible.length}/{runs.length}</span>
      </div>

      {runsQuery.isError ? (
        <div role="alert" className="vr__panel">
          <span className="vr__panel-icon"><Icon name="alert" size={20} /></span>
          <strong>Không tải được danh sách run</strong>
          <code>{isApiError(runsQuery.error) ? `${runsQuery.error.code}${runsQuery.error.status ? ` · HTTP ${runsQuery.error.status}` : ''}` : 'RUNS_FETCH_FAILED'}</code>
          {isApiError(runsQuery.error) && runsQuery.error.correlationId ? <span className="vr__faint">Correlation ID <IdChip value={runsQuery.error.correlationId} /></span> : null}
          <button type="button" className="dp-btn dp-btn--primary" onClick={() => void runsQuery.refetch()}><Icon name="refresh" size={14} />Thử lại</button>
        </div>
      ) : (
        <section aria-label="Danh sách run" className="vr__table">
          <div className="vr__row vr__row--head"><span>Loại</span><span>Nguồn</span><span>run_id</span><span>Trạng thái</span><span>Tiến độ</span><span>Bước / mã kết thúc</span><span>Bắt đầu</span><span>Kết thúc</span><span>Thời lượng</span><span /></div>
          {runsQuery.isPending ? Array.from({length: 5}, (_, index) => <div key={index} className="vr__row vr__row--skeleton"><div className="dp-skeleton" style={{height: 12, width: '100%'}} /></div>) : null}
          {visible.map(run => {
            const start = timeParts(run.created_at);
            const end = timeParts(run.completed_at);
            const live = isActive(run.state);
            const can1 = canControl && run.allowed_actions.includes('CANCEL');
            const can2 = canControl && run.allowed_actions.includes('RETRY');
            const open = () => void navigate(`/sources/runs/${run.run_id}`);
            return (
              <div key={run.run_id} role="button" tabIndex={0} aria-label={`${KIND_LABEL[run.kind] ?? run.kind} ${sourceName(run)} — ${RUN_STATE[run.state] ?? run.state}`} className={`vr__row${live ? ' is-live' : ''}`} onClick={open} onKeyDown={event => { if (event.target === event.currentTarget && (event.key === 'Enter' || event.key === ' ')) { event.preventDefault(); open(); } }}>
                <span className="vr__kind"><Icon name={run.kind === 'discover' ? 'scan' : 'ok'} size={14} />{live ? <i className="vr__pulse" aria-hidden="true" /> : null}{KIND_LABEL[run.kind] ?? run.kind}</span>
                <span className="vr__src" title={sourceName(run)}>{sourceName(run)}</span>
                <span onClick={event => event.stopPropagation()}><IdChip value={run.run_id} /></span>
                <StatusBadge code={run.state} label={RUN_STATE[run.state]} size="sm" />
                <span className="vr__progress"><span className="vr__bar" role="progressbar" aria-valuenow={run.progress} aria-valuemin={0} aria-valuemax={100}><span style={{width: `${run.progress}%`}} /></span><span className="vr__mono">{run.progress}%</span></span>
                <span className="vr__mono vr__ellipsis" title={run.current_step ?? undefined}>{run.current_step ?? '—'}</span>
                <span className="vr__time">{start.t}<small>{start.d}</small></span>
                <span className="vr__time">{end.t}<small>{end.d}</small></span>
                <span className="vr__time">{durationText(run.created_at, run.completed_at, live ? now : undefined)}</span>
                <span className="vr__acts" onClick={event => event.stopPropagation()}>
                  {can1 ? <button type="button" className="dp-btn dp-btn--sm" disabled={act.isPending} onClick={() => act.mutate({run, kind: 'cancel'})}>Hủy</button> : null}
                  {can2 ? <button type="button" className="dp-btn dp-btn--sm" disabled={act.isPending} onClick={() => act.mutate({run, kind: 'retry'})}>Thử lại</button> : null}
                </span>
              </div>
            );
          })}
          {runsQuery.isSuccess && visible.length === 0 ? (
            <div className="vr__empty">
              <span>{runs.length === 0 ? 'Chưa có run validation hoặc discovery nào' : 'Không có run khớp bộ lọc'}</span>
              {runs.length > 0 ? <button type="button" className="dp-btn" onClick={() => setFilters(NO_FILTERS)}>Xóa bộ lọc</button> : <Link className="dp-btn" to="/sources">Mở danh sách nguồn</Link>}
            </div>
          ) : null}
        </section>
      )}
      {active ? <span className="vr__faint vr__poll">Đang có run chạy — cập nhật mỗi vài giây.</span> : null}

      <Drawer
        open={Boolean(runId)}
        onClose={() => void navigate('/sources/runs')}
        size={560}
        destroyOnHidden
        title={selected ? <span className="vr__dtitle"><strong>{KIND_LABEL[selected.kind] ?? selected.kind} · {sourceName(selected)}</strong><span className="vr__row-inline"><IdChip value={selected.run_id} /><StatusBadge code={selected.state} label={RUN_STATE[selected.state]} size="sm" /></span></span> : 'Chi tiết run'}
        footer={selected ? (
          <div className="vr__dfoot">
            <button type="button" className="dp-btn" onClick={() => void navigate('/sources/runs')}>Đóng</button>
            {canControl && selected.allowed_actions.includes('CANCEL') ? <button type="button" className="dp-btn" disabled={act.isPending} onClick={() => act.mutate({run: selected, kind: 'cancel'})}>Hủy run</button> : null}
            {canControl && selected.allowed_actions.includes('RETRY') ? <button type="button" className="dp-btn dp-btn--primary" disabled={act.isPending} onClick={() => act.mutate({run: selected, kind: 'retry'})}>Thử lại</button> : null}
          </div>
        ) : null}
      >
        {selected ? <RunDrawerBody run={selected} source={sources.get(selected.source_id ?? '') ?? null} candidateId={(candidatesQuery.data?.items ?? []).find(item => item.source_id === selected.source_id && ['READY', 'PENDING_APPROVAL'].includes(item.state ?? ''))?.candidate_id ?? null} now={now} /> : runsQuery.isPending ? <div className="dp-skeleton" style={{height: 200}} /> : (
          <div role="alert" className="vr__panel vr__panel--plain"><strong>Không tìm thấy run</strong><span className="vr__faint">Run không còn trong 100 run gần nhất hoặc không thuộc tổ chức hiện tại.</span><button type="button" className="dp-btn" onClick={() => void navigate('/sources/runs')}>Về danh sách</button></div>
        )}
      </Drawer>
    </div>
  );
}

function RunDrawerBody({run, source, candidateId, now}: {run: RunItem; source: SourceItem | null; candidateId: string | null; now: number}) {
  const outcome = outcomeFor(run, candidateId !== null);
  const phases = phasesFor(run);
  const live = isActive(run.state);
  const queued = timeParts(run.created_at);
  const done = timeParts(run.completed_at);
  return (
    <div className="vr__drawer">
      <div className="vr__dsec">
        <span className="dp-overline">Giai đoạn</span>
        <div className="vr__phases">
          {phases.map((phase, index) => (
            <div key={phase.label} className={`vr__phase${phase.done ? ' is-done' : ''}${phase.current ? ' is-current' : ''}`}>
              <span className="vr__phase-dot">{phase.done && !phase.current ? <Icon name="check" size={12} /> : null}</span>
              <span>{phase.label}</span>
              {index < phases.length - 1 ? <span className="vr__phase-line" /> : null}
            </div>
          ))}
        </div>
      </div>
      <div className="vr__dsec">
        <span className="dp-overline">Tiến độ</span>
        <span className="vr__progress"><span className="vr__bar vr__bar--lg" role="progressbar" aria-valuenow={run.progress} aria-valuemin={0} aria-valuemax={100}><span style={{width: `${run.progress}%`}} /></span><span className="vr__mono">{run.progress}%</span></span>
        <span className="vr__faint">current_step: <code>{run.current_step ?? run.state}</code> · {live ? `đã chạy ${durationText(run.created_at, null, now)}` : `thời lượng ${durationText(run.created_at, run.completed_at)}`}</span>
      </div>
      <div role="status" className={`vr__outcome vr__outcome--${outcome.tone}`}>
        <Icon name={outcome.tone === 'success' ? 'ok' : outcome.tone === 'danger' ? 'alert' : outcome.tone === 'warning' ? 'tri' : 'info'} size={16} />
        <div>
          <strong>{outcome.title}</strong>
          {outcome.code ? <code>{outcome.code}</code> : null}
          <span>{outcome.text}</span>
          {outcome.candidateLink && candidateId ? <Link to={`/sources/approvals/${candidateId}`}>Mở Duyệt & Publish (M02-07)</Link> : null}
        </div>
      </div>
      <div className="vr__dsec">
        <span className="dp-overline">Mốc thời gian</span>
        <div className="vr__timeline">
          <div><span className="vr__dot is-done" /><span><b>Xếp hàng</b> <code>QUEUED</code></span><span className="vr__time">{queued.t} {queued.d}</span></div>
          <div><span className={`vr__dot${run.state === 'QUEUED' ? '' : ' is-done'}`} /><span><b>Bắt đầu chạy</b> <code>RUNNING</code></span><span className="vr__faint">{run.state === 'QUEUED' ? 'chưa' : 'backend không ghi mốc riêng'}</span></div>
          <div><span className={`vr__dot${live ? '' : ' is-done'}`} /><span><b>{live ? 'Kết quả' : RUN_STATE[run.state] ?? run.state}</b>{run.current_step && !live ? <> <code>{run.current_step}</code></> : null}</span><span className="vr__time">{live ? 'đang chờ' : `${done.t} ${done.d}`}</span></div>
        </div>
      </div>
      <div className="vr__dsec">
        <span className="dp-overline">Thông tin run</span>
        <div className="vr__meta">
          <div><code>run_id</code><IdChip value={run.run_id} head={12} /></div>
          {run.source_id ? <div><code>source</code><span className="vr__row-inline">{source ? <Link to={`/sources/${source.source_id}`}>{source.display_name}</Link> : null}<IdChip value={run.source_id} /></span></div> : null}
          <div><code>kind</code><span>{KIND_LABEL[run.kind] ?? run.kind}</span></div>
          {typeof run.correlation_id === 'string' ? <div><code>correlation_id</code><span className="vr__row-inline"><IdChip value={run.correlation_id} head={12} /><Link to={`/audit?correlation_id=${encodeURIComponent(run.correlation_id)}`}>Tra Audit</Link></span></div> : null}
          <div><code>created_at</code><span className="vr__mono">{formatStamp(run.created_at)}</span></div>
          <div><code>completed_at</code><span className="vr__mono">{formatStamp(run.completed_at)}</span></div>
        </div>
      </div>
    </div>
  );
}
