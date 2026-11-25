import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {useEffect, useRef, useState} from 'react';
import {Link, useNavigate} from 'react-router-dom';
import {apiRequest, COMMAND_ROLES, isApiError, routes} from '../../shared/api';
import {useSession} from '../../shared/api/SessionProvider';
import {ConnectorLogo} from '../../features/connectors/ConnectorLogo';
import type {IconName} from '../../shared/ui/Icon';
import {Icon} from '../../shared/ui/Icon';
import {IdChip} from '../../shared/ui/IdChip';
import {LiveIndicator, PageHeader} from '../../shared/ui/PageHeader';
import {StatusBadge} from '../../shared/ui/StatusBadge';
import {
  CONNECTOR_LABELS, DISCOVERY, filterSources, isFiltered, LIFECYCLE, NO_FILTERS, publication, relativeTime,
  runAcceptedSchema, sourceKpis, sourceListQuery, VALIDATION, type SourceFilters, type SourceItem,
} from './sourcesModel';
import './sources.css';

const STEPS: {icon: IconName; title: string; description: string}[] = [
  {icon: 'plug', title: 'Chọn connector', description: 'Chọn loại nguồn từ catalog connector khả dụng.'},
  {icon: 'shield', title: 'Khai báo & xác thực', description: 'Nhập cấu hình và credential reference.'},
  {icon: 'scan', title: 'Validate & Discover', description: 'Kiểm tra kết nối, khám phá schema và asset.'},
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
      setNotice({tone: 'ok', text: `Đã gửi lệnh ${kind === 'validate' ? 'Validate' : 'Discover'} cho ${source.source_key}.`, runId: result.data.run_id});
      void client.invalidateQueries({queryKey: ['sources']});
    },
    onError: (error, {source, kind}) => {
      const detail = isApiError(error) ? `${error.code}${error.status ? ` · HTTP ${error.status}` : ''}` : 'UNKNOWN_ERROR';
      setNotice({tone: 'error', text: `Không gửi được lệnh ${kind === 'validate' ? 'Validate' : 'Discover'} cho ${source.source_key} (${detail}).`});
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
    {label: 'Tổng nguồn', value: String(kpis.total), sub: ''},
    {label: 'ACTIVE', value: String(kpis.active), sub: kpis.total ? `/ ${kpis.total}` : ''},
    {
      label: 'Validation lỗi gần nhất',
      value: kpis.latestFailed ? kpis.latestFailed.source_key : kpis.total ? 'Không có' : '—',
      sub: kpis.latestFailed ? (kpis.failedCount > 1 ? `+${kpis.failedCount - 1} nguồn khác` : '') : kpis.total ? '0 lỗi' : '',
      danger: Boolean(kpis.latestFailed),
    },
    {label: 'Đã publish manifest', value: String(kpis.published), sub: kpis.total ? `/ ${kpis.total}` : ''},
  ];

  return (
    <div className="sl">
      <PageHeader
        overline="L5-M02 · Source & Connector"
        title="Nguồn dữ liệu"
        description="Logical source đã đăng ký tại Layer 1 (L1-M01 Source Registry)"
        actions={<Link className="dp-btn dp-btn--primary" to="/sources/new"><Icon name="plus" size={14} />Tạo nguồn</Link>}
        live={<LiveIndicator updatedAt={sources.dataUpdatedAt} refreshing={sources.isFetching} onRefresh={() => void sources.refetch()} />}
      />

      {notice ? (
        <div role="status" className={`sl__notice sl__notice--${notice.tone}`}>
          <Icon name={notice.tone === 'ok' ? 'ok' : 'alert'} size={16} />
          <span>{notice.text}</span>
          {notice.runId ? <Link to={`/sources/runs/${notice.runId}`}>Theo dõi run</Link> : null}
          {notice.runId ? <IdChip value={notice.runId} /> : null}
          <button type="button" className="dp-icon-btn dp-icon-btn--sm" aria-label="Đóng thông báo" onClick={() => setNotice(null)}><Icon name="x" size={14} /></button>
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
          <input value={filters.query} onChange={event => set({query: event.target.value})} placeholder="Tìm theo source_key, tên…" aria-label="Tìm nguồn" data-filter />
        </label>
        {selectProps('Connector', 'connector', 'Mọi connector', connectors.map(key => [key, CONNECTOR_LABELS[key] ?? key]))}
        {selectProps('Lifecycle', 'lifecycle', 'Mọi lifecycle', Object.entries(LIFECYCLE).map(([key, text]) => [key, `${text} · ${key}`]))}
        {selectProps('Validation', 'validation', 'Mọi validation', Object.entries(VALIDATION).map(([key, text]) => [key, `${text} · ${key}`]))}
        {selectProps('Discovery', 'discovery', 'Mọi discovery', Object.entries(DISCOVERY).map(([key, text]) => [key, `${text} · ${key}`]))}
        {selectProps('Owner', 'owner', 'Mọi owner', owners.map(owner => [owner, owner]))}
        <span className="sl__spacer" />
        {isFiltered(filters) ? <button type="button" className="sl__link" onClick={() => setFilters(NO_FILTERS)}>Xóa bộ lọc</button> : null}
        <span className="sl__shown">Hiển thị {loading ? 0 : visible.length}/{items.length}</span>
      </div>

      {failed ? (
        <div role="alert" className="sl__panel">
          <span className="sl__panel-icon"><Icon name="alert" size={20} /></span>
          <strong>Không tải được danh sách nguồn</strong>
          <code>{isApiError(sources.error) ? `${sources.error.code}${sources.error.status ? ` · HTTP ${sources.error.status}` : ''}` : 'SOURCES_FETCH_FAILED'}</code>
          {isApiError(sources.error) && sources.error.correlationId ? <span className="sl__corr">Correlation ID <IdChip value={sources.error.correlationId} /></span> : null}
          <button type="button" className="dp-btn dp-btn--primary" onClick={() => void sources.refetch()}><Icon name="refresh" size={14} />Thử lại</button>
        </div>
      ) : null}

      {!empty && !failed && (loading || visible.length > 0) ? (
        <section aria-label="Danh sách nguồn" className="sl__table">
          <div className="sl__row sl__row--head" role="row">
            <span>Nguồn</span><span>Lifecycle</span><span>Validation</span><span>Discovery</span><span>Publication</span><span>Technical owner</span><span>Business owner</span><span>Chạy gần nhất</span><span>Cập nhật</span>
          </div>
          {loading ? Array.from({length: 5}, (_, index) => (
            <div key={index} className="sl__row sl__row--skeleton"><div className="dp-skeleton" style={{width: 24, height: 24}} /><div className="dp-skeleton" style={{width: 220, height: 12}} /><div className="dp-skeleton" style={{flex: 1, height: 12}} /></div>
          )) : visible.map(item => {
            const showActions = hovered === item.source_id || menuFor === item.source_id;
            const pub = publication(item);
            const canValidate = canRun && item.allowed_actions.includes('VALIDATE');
            const canDiscover = canRun && item.allowed_actions.includes('DISCOVER');
            const busy = run.isPending && run.variables?.source.source_id === item.source_id;
            return (
              <div
                key={item.source_id}
                className={`sl__row${showActions ? ' is-hover' : ''}`}
                role="row"
                onMouseEnter={() => setHovered(item.source_id)}
                onMouseLeave={() => setHovered(current => (current === item.source_id ? null : current))}
                onFocus={() => setHovered(item.source_id)}
                onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setHovered(null); }}
              >
                <div className="sl__name">
                  <span className="sl__logo"><ConnectorLogo connectorKey={item.connector_key} connectorName={CONNECTOR_LABELS[item.connector_key] ?? item.connector_key} /></span>
                  <span className="sl__name-text">
                    <Link to={`/sources/${item.source_id}`}>{item.display_name}</Link>
                    <small>{item.source_key}</small>
                  </span>
                </div>
                <span><StatusBadge code={item.lifecycle} label={LIFECYCLE[item.lifecycle]} size="sm" /></span>
                <span><StatusBadge code={item.validation_state} label={VALIDATION[item.validation_state]} size="sm" /></span>
                <span><StatusBadge code={item.discovery_state} label={DISCOVERY[item.discovery_state]} size="sm" /></span>
                <span><StatusBadge code={pub.code} label={pub.label} variant={pub.variant} size="sm" /></span>
                <span className="sl__cell" title={item.technical_owner_id ?? undefined}>{item.technical_owner_id ?? '—'}</span>
                <span className="sl__cell" title={item.business_owner_id ?? undefined}>{item.business_owner_id ?? '—'}</span>
                <span className="sl__time" title={item.last_run ?? undefined}>{relativeTime(item.last_run, now)}</span>
                <span className="sl__time" title={item.updated_at}>{relativeTime(item.updated_at, now)}</span>
                {showActions ? (
                  <div className="sl__actions">
                    {canValidate ? <button type="button" className="sl__act" disabled={busy} onClick={() => run.mutate({source: item, kind: 'validate'})}><Icon name="ok" size={13} />Validate</button> : null}
                    {canDiscover ? <button type="button" className="sl__act" disabled={busy} onClick={() => run.mutate({source: item, kind: 'discover'})}><Icon name="scan" size={13} />Discover</button> : null}
                    <div className="sl__menu-wrap" ref={menuFor === item.source_id ? menuRef : undefined}>
                      <button type="button" className="sl__more" aria-label="Thêm hành động" aria-haspopup="menu" aria-expanded={menuFor === item.source_id} onClick={() => setMenuFor(current => (current === item.source_id ? null : item.source_id))}><Icon name="more" size={14} /></button>
                      {menuFor === item.source_id ? (
                        <div role="menu" className="sl__menu">
                          <button type="button" role="menuitem" onClick={() => { setMenuFor(null); void navigate(`/sources/${item.source_id}`); }}><Icon name="info" size={14} />Xem chi tiết</button>
                          <button type="button" role="menuitem" onClick={() => { void copy(item.source_id); setMenuFor(null); }}><Icon name="clip" size={14} />Copy source_id</button>
                        </div>
                      ) : null}
                    </div>
                  </div>
                ) : null}
              </div>
            );
          })}
          <div className="sl__foot"><Icon name="lock" size={14} />Credential không bao giờ được hiển thị; chỉ có credential reference.{copied ? <span className="sl__copied" role="status">Đã sao chép source_id</span> : null}</div>
        </section>
      ) : null}

      {sources.isSuccess && !empty && visible.length === 0 ? (
        <div className="sl__panel sl__panel--plain">
          <strong>Không có nguồn khớp bộ lọc</strong>
          <button type="button" className="dp-btn" onClick={() => setFilters(NO_FILTERS)}>Xóa bộ lọc</button>
        </div>
      ) : null}

      {empty ? (
        <section aria-label="Chưa có nguồn" className="sl__empty">
          <div className="sl__empty-head"><h2>Chưa có nguồn dữ liệu nào</h2><p>Một nguồn mới cần đi qua ba bước trước khi dữ liệu vào được pipeline.</p></div>
          <div className="sl__steps">
            {STEPS.map((step, index) => (
              <div key={step.title} className="sl__step-wrap">
                {index > 0 ? <Icon name="arrow" size={20} className="sl__step-arrow" /> : null}
                <div className="sl__step"><span className="sl__step-n">{index + 1}</span><span className="sl__step-icon"><Icon name={step.icon} size={20} /></span><strong>{step.title}</strong><span>{step.description}</span></div>
              </div>
            ))}
          </div>
          <Link className="dp-btn dp-btn--primary" to="/sources/new"><Icon name="plus" size={14} />Tạo nguồn đầu tiên</Link>
        </section>
      ) : null}
    </div>
  );
}
