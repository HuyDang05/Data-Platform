import {useQueries, useQuery, useQueryClient} from '@tanstack/react-query';
import {Drawer} from 'antd';
import {useEffect, useState} from 'react';
import {Link} from 'react-router-dom';
import {queries} from '../../../shared/api/queries';
import {useSession} from '../../../shared/api/SessionProvider';
import {Icon, type IconName} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {LiveIndicator, PageHeader} from '../../../shared/ui/PageHeader';
import {approvalQueries} from '../../sources/approvals/approvalsModel';
import {sourceListQuery} from '../../sources/sourcesModel';
import {runsQueries} from '../../sources/runs/runsModel';
import {detailQueries} from '../../pipeline/run-detail/runDetailModel';
import {processingQueries} from '../../pipeline/runs/processingRunsModel';
import {
  buildAlerts, byModule, donutGradient, EMPTY_HISTORY, groupByCode, hideAlert, isHidden, loadHistory, observe, resolvedRows, saveHistory, SEVERITY, severityCounts, topCodes,
  type AlertItem, type Severity,
} from './alertsModel';
import '../../pipeline/runs/processingRuns.css';
import './alerts.css';

type TabKey = 'open' | 'code' | 'done';
const MODULE_COLORS: Record<string, string> = {
  L1: 'oklch(0.66 0.13 250)', M01: 'oklch(0.66 0.13 220)', M02: 'oklch(0.66 0.13 200)', M03: 'oklch(0.66 0.14 160)', M04: 'oklch(0.7 0.14 110)', M05: 'oklch(0.7 0.14 70)',
  M06: 'oklch(0.68 0.16 30)', M07: 'oklch(0.66 0.16 340)', M08: 'oklch(0.64 0.15 300)', L3: 'oklch(0.6 0.04 250)', L4: 'oklch(0.55 0.12 270)', HLTH: 'oklch(0.6 0.15 20)',
};
const moduleColor = (module: string) => MODULE_COLORS[module] ?? 'var(--color-neutral-fg)';
const MAX_FAILED_RUNS = 4;
const hhmm = (ms: number) => new Date(ms).toLocaleTimeString('vi-VN', {hour: '2-digit', minute: '2-digit'});

function Sev({sev, size = 13}: {sev: Severity; size?: number}) {
  const meta = SEVERITY[sev];
  return <span className={`al-sev al-sev--${sev}${meta.dashed ? ' is-dashed' : ''}`} aria-label={meta.label} title={meta.label}><Icon name={meta.icon as IconName} size={size} /></span>;
}

export function AlertsPage() {
  const {session} = useSession();
  const client = useQueryClient();
  const l2Runs = useQuery(processingQueries.list(session));
  const failed = (l2Runs.data?.items ?? []).filter(run => run.is_latest_attempt && run.state === 'FAILED').slice(0, MAX_FAILED_RUNS);
  const stepQueries = useQueries({queries: failed.map(run => detailQueries.steps(session, run.run_id, false))});
  const l1Runs = useQuery(runsQueries.list(session));
  const sources = useQuery(sourceListQuery(session));
  const health = useQuery(queries.health());
  const layer3 = useQuery(queries.layer3Status(session));
  const capabilities = useQuery(queries.layer2Capabilities(session));
  const knowledge = useQuery(queries.knowledgeCapabilities(session));
  const overview = useQuery(queries.layer2Overview(session));
  const reviews = useQuery(queries.m08OpenReviews(session));
  const candidates = useQuery(approvalQueries.list(session));
  const all = [l2Runs, l1Runs, sources, health, layer3, capabilities, knowledge, overview, reviews, candidates, ...stepQueries];

  const steps: Record<string, NonNullable<(typeof stepQueries)[number]['data']>['items']> = {};
  failed.forEach((run, index) => { steps[run.run_id] = stepQueries[index]?.data?.items ?? []; });
  const alerts = buildAlerts({
    runs: l2Runs.data?.items ?? [], steps,
    layer1Runs: l1Runs.data?.items ?? [],
    sourceNames: new Map((sources.data?.items ?? []).map(source => [source.source_id, source.display_name || source.source_key])),
    health: health.data, layer3: layer3.data, capabilities: capabilities.data?.module_statuses, knowledge: knowledge.data,
    openReviews: reviews.data ? (reviews.data.counts.OPEN ?? reviews.data.total) : 0,
    quarantinedAssets: overview.data?.quarantined_assets ?? 0,
    candidates: (candidates.data?.items ?? []).map(item => ({candidate_id: item.candidate_id, source_id: item.source_id, state: item.state, publication_blockers: item.publication_blockers})),
  });

  const [history, setHistory] = useState(loadHistory);
  const settled = all.every(query => !query.isPending);
  const stamp = Math.max(...all.map(query => query.dataUpdatedAt));
  const [seenStamp, setSeenStamp] = useState(0);
  if (settled && stamp !== seenStamp) {
    setSeenStamp(stamp);
    setHistory(observe(history, alerts, stamp));
  }
  useEffect(() => { if (history !== EMPTY_HISTORY) saveHistory(history); }, [history]);

  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 5000);
    return () => clearInterval(timer);
  }, []);
  const [tab, setTab] = useState<TabKey>('open');
  const [openGroups, setOpenGroups] = useState<ReadonlySet<string>>(new Set());
  const [selected, setSelected] = useState<string | null>(null);
  const [toast, setToast] = useState('');
  useEffect(() => {
    if (!toast) return undefined;
    const timer = setTimeout(() => setToast(''), 3000);
    return () => clearTimeout(timer);
  }, [toast]);

  const open = alerts.filter(alert => !isHidden(history, alert.id, now));
  const counts = severityCounts(open);
  const codes = topCodes(open);
  const modules = byModule(open);
  const moduleTotal = modules.reduce((sum, item) => sum + item.n, 0);
  const groups = groupByCode(open);
  const resolved = resolvedRows(history, alerts, now, hhmm);
  const current = open.find(alert => alert.id === selected) ?? null;
  const firstSeen = (alert: AlertItem) => history.seen[alert.id]?.first;
  const toggleGroup = (code: string) => setOpenGroups(currentSet => {
    const next = new Set(currentSet);
    if (next.has(code)) next.delete(code); else next.add(code);
    return next;
  });
  const kpis: {sev: Severity; label: string; sub: string}[] = [
    {sev: 'danger', label: 'Nghiêm trọng', sub: 'cảnh báo'}, {sev: 'warning', label: 'Cảnh báo', sub: 'cảnh báo'}, {sev: 'review', label: 'Chờ người xử lý', sub: 'mục chờ duyệt'}, {sev: 'neutral', label: 'Chưa cấu hình', sub: 'thành phần'},
  ];
  const maxCode = codes[0]?.n ?? 1;
  const tabs: [TabKey, string, number][] = [['open', 'Đang mở', open.length], ['code', 'Theo mã lỗi', groups.length], ['done', 'Đã xử lý', resolved.length]];

  return (
    <div className="al">
      <PageHeader
        overline="Giám sát"
        title="Cảnh báo & Lỗi"
        description="Hàng đợi lỗi có mức độ, nhóm theo mã lỗi — để biết sửa gì trước."
        live={<LiveIndicator updatedAt={stamp} refreshing={all.some(query => query.isFetching)} onRefresh={() => void client.invalidateQueries()} />}
      />
      <p className="al-source">Nguồn: runs, steps, Layer 3 status, capabilities, review, candidates. Cảnh báo được tổng hợp từ API trạng thái, không có alert store riêng; thời điểm quan sát và mục “Đã xử lý” lưu ở phía trình duyệt.</p>

      <div className="al-kpis">{kpis.map(kpi => (
        <div key={kpi.sev} className="al-kpi"><Sev sev={kpi.sev} /><div><span>{kpi.label}</span><b>{counts[kpi.sev].toLocaleString('vi-VN')}</b><i>{kpi.sub}</i></div></div>
      ))}</div>

      <div className="al-charts">
        <section className="al-card" aria-label="Mã lỗi theo số lần xuất hiện"><div className="al-card__head"><h2>Mã lỗi theo số lần xuất hiện</h2><span>Top 10 · không gồm hàng đợi review</span></div>
          <div className="al-bars">{codes.map(item => (
            <div key={item.code} className="al-bar"><span title={item.code}><b style={{color: moduleColor(item.module)}}>{item.module}</b><code>{item.code}</code></span><span className="al-bar__track"><span style={{width: `${Math.max(3, Math.round(item.n / maxCode * 100))}%`, background: moduleColor(item.module)}} /></span><span className="al-n">{item.n.toLocaleString('vi-VN')}</span></div>
          ))}{codes.length === 0 ? <p className="al-empty-sm">Không có mã lỗi nào đang mở.</p> : null}</div></section>
        <section className="al-card" aria-label="Lỗi theo module"><div className="al-card__head"><h2>Lỗi theo module</h2></div>
          <div className="al-donut">
            <div role="img" aria-label={modules.map(item => `${item.module} ${item.n}`).join(', ') || 'Không có lỗi'} className="al-donut__ring" style={{background: donutGradient(modules.map(item => ({n: item.n, color: moduleColor(item.module)})))}}><span><b>{moduleTotal.toLocaleString('vi-VN')}</b><i>lần xuất hiện</i></span></div>
            <div className="al-donut__legend">{modules.map(item => <span key={item.module}><span aria-hidden="true" style={{background: moduleColor(item.module)}} />{item.module}<b>{item.n.toLocaleString('vi-VN')}</b></span>)}</div>
          </div></section>
      </div>

      <div role="tablist" aria-label="Danh sách" className="al-tabs">{tabs.map(([key, label, n]) => <button key={key} type="button" role="tab" aria-selected={tab === key} className={tab === key ? 'is-on' : ''} onClick={() => setTab(key)}>{label}<span>{n}</span></button>)}</div>

      {tab === 'open' ? (
        <section className="al-card al-table" aria-label="Cảnh báo đang mở"><div className="al-scroll"><div className="al-min">
          <div className="al-trow al-trow--head"><span /><span>Tiêu đề</span><span>Mã</span><span>Phạm vi</span><span>Lần đầu quan sát</span><span>Quan sát gần nhất</span><span>Số lần</span><span>Hành động</span></div>
          {open.map(alert => (
            <div key={alert.id} role="button" tabIndex={0} aria-label={alert.title} className={`al-trow al-trow--row${selected === alert.id ? ' is-on' : ''}`} onClick={() => setSelected(alert.id)}
              onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); setSelected(alert.id); } }}>
              <Sev sev={alert.sev} /><span className="al-title">{alert.title}</span><code title={alert.code}>{alert.code}</code>
              <span className="al-scope"><span className="al-mod" style={{color: moduleColor(alert.module)}}>{alert.module}</span>{alert.resources.slice(0, 2).map(resource => <span key={`${resource.kind}-${resource.value}`}><i>{resource.kind}</i>{resource.chip ? <IdChip value={resource.value} /> : <span>{resource.value}</span>}</span>)}</span>
              <span>{firstSeen(alert) ? hhmm(firstSeen(alert)!) : '—'}</span><span>{hhmm(history.seen[alert.id]?.last ?? stamp)}</span><span className="al-n">{alert.count.toLocaleString('vi-VN')}</span>
              <span onClick={event => event.stopPropagation()}><Link to={alert.action.to}>{alert.action.label}<Icon name="arrow" size={12} /></Link></span>
            </div>
          ))}
          {open.length === 0 ? <div className="al-empty"><Icon name="ok" size={24} /><b>Không có cảnh báo đang mở</b><span>{all.some(query => query.isPending) ? 'Đang tải tín hiệu…' : 'Mọi tín hiệu lỗi đã hết trong lần quan sát gần nhất.'}</span></div> : null}
        </div></div></section>
      ) : null}

      {tab === 'code' ? (
        <section className="al-card" aria-label="Theo mã lỗi">
          {groups.map(group => {
            const isOpen = openGroups.has(group.code);
            return (
              <div key={group.code} className="al-group">
                <div role="button" tabIndex={0} aria-expanded={isOpen} className="al-group__head" onClick={() => toggleGroup(group.code)} onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); toggleGroup(group.code); } }}>
                  <span style={{transform: `rotate(${isOpen ? 90 : 0}deg)`, display: 'grid'}}><Icon name={'chevRight' as IconName} size={14} /></span><Sev sev={group.sev} />
                  <div><code>{group.code}</code><span>{group.message}</span></div><span className="al-mod" style={{color: moduleColor(group.module)}}>{group.module}</span><span><b>{group.n.toLocaleString('vi-VN')}</b> lần xuất hiện</span>
                </div>
                {isOpen ? <div className="al-group__body">{group.items.map(item => <div key={item.id}><span>{item.title}</span><span>{hhmm(history.seen[item.id]?.last ?? stamp)}</span></div>)}</div> : null}
              </div>
            );
          })}
          {groups.length === 0 ? <div className="al-empty"><Icon name="ok" size={24} /><b>Không có mã lỗi đang mở</b></div> : null}
        </section>
      ) : null}

      {tab === 'done' ? (
        <section className="al-card" aria-label="Đã xử lý">
          <div className="al-note"><Icon name="info" size={13} />Cảnh báo không còn xuất hiện trong lần quan sát gần nhất; được giữ 24 giờ ở phía trình duyệt rồi tự xóa.</div>
          {resolved.map(row => <div key={row.id} className="al-done"><Sev sev={row.sev} /><span className="al-title">{row.title}</span><code>{row.code}</code><span className="al-mod" style={{color: moduleColor(row.module)}}>{row.module}</span><span className="al-sub">{row.note}</span></div>)}
          {resolved.length === 0 ? <div className="al-empty"><b>Chưa có cảnh báo nào được xử lý</b><span>Cảnh báo hết xuất hiện sẽ hiện ở đây trong 24 giờ.</span></div> : null}
        </section>
      ) : null}

      <Drawer open={Boolean(current)} onClose={() => setSelected(null)} size={560} destroyOnHidden
        title={current ? <div className="al-dtitle"><Sev sev={current.sev} /><div><b>{current.title}</b><code>{current.code}</code></div></div> : null}
        footer={current ? (
          <div className="al-dfoot">
            <button type="button" className="dp-btn" onClick={() => { setHistory(hideAlert(history, current.id, now)); setSelected(null); setToast('Đã ẩn cảnh báo 1 giờ · chuyển sang “Đã xử lý”'); }}><Icon name="minus" size={14} />Ẩn cảnh báo này 1 giờ</button>
            <span style={{flex: 1}} />
            {current.correlationId ? <Link className="dp-btn" to={`/audit?correlation_id=${current.correlationId}`}>Mở Audit theo correlation ID</Link> : null}
            <Link className="dp-btn dp-btn--primary" to={current.action.to}>{current.action.label}<Icon name="arrow" size={14} /></Link>
          </div>
        ) : null}>
        {current ? (
          <div className="al-drawer" role="dialog" aria-label="Chi tiết cảnh báo">
            <div><span className="al-lbl">Mô tả</span><p>{current.description}</p></div>
            <div><span className="al-lbl">Bằng chứng</span><dl className="al-kv">{current.evidence.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl></div>
            {current.correlationId ? <div><span className="al-lbl">correlation_id</span><IdChip value={current.correlationId} /></div> : null}
            <div><span className="al-lbl">Dòng thời gian quan sát</span>
              <ol className="al-timeline">
                <li><span aria-hidden="true" /><b>Lần đầu quan sát</b><i>{firstSeen(current) ? new Date(firstSeen(current)!).toLocaleString('vi-VN') : '—'}</i></li>
                <li><span aria-hidden="true" /><b>Quan sát gần nhất</b><i>{new Date(history.seen[current.id]?.last ?? stamp).toLocaleString('vi-VN')}</i></li>
              </ol></div>
          </div>
        ) : null}
      </Drawer>
      {toast ? <div role="status" className="pr-toast"><Icon name="check" size={14} />{toast}</div> : null}
    </div>
  );
}
