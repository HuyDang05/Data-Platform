import {useMutation, useQuery} from '@tanstack/react-query';
import {useEffect, useRef, useState, type KeyboardEvent} from 'react';
import {Link, useSearchParams} from 'react-router-dom';
import {getAccessPolicies, isApiError, runKnowledgeQuery} from '../../../shared/api';
import {queries} from '../../../shared/api/queries';
import {useSession} from '../../../shared/api/SessionProvider';
import {Icon} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {PageHeader} from '../../../shared/ui/PageHeader';
import {failureOf} from '../../../shared/api/failure';
import {
  buildRequest, clamp, DEADLINE_SECONDS, EMPTY_FORM, errorDef, isStructured, KINDS, locatorText, MAX_FILTERS, MAX_HISTORY, mergePages, OPERATORS, pinsFor, QUERY_MODES,
  responseSchema, seconds, STATUS_NOTE, STATUS_TONE, validateForm, type FilterRow, type HistoryItem, type KnowledgeResponse, type QueryForm, type QueryMode,
} from './queryModel';
import '../../../shared/styles/controls.css';
import '../../../shared/styles/processingRuns.css';
import '../../../shared/styles/entities.css';
import '../../../shared/styles/semantics.css';
import './query.css';
import {readJson, scopedKey, writeJson} from '../../../shared/preferences/localStore';
import {CLAIM_LABEL, EVIDENCE_KIND, LINEAGE_LABEL, maskLabel, profile, shortLabels, sourceCoverage, summary, warningText, type ResultGroup} from './resultView';

const clock = {perf: () => performance.now(), deadline: () => new Date(Date.now() + DEADLINE_SECONDS * 1000).toISOString(), uuid: () => crypto.randomUUID()};
const isHistory = (value: unknown): value is HistoryItem[] =>
  Array.isArray(value) && value.length <= MAX_HISTORY && value.every(item => !!item && typeof item === 'object' && QUERY_MODES.includes((item as HistoryItem).mode) && typeof (item as HistoryItem).q === 'string' && typeof (item as HistoryItem).status === 'string');
const STATUS_VI: Record<string, string> = {ANSWERED: 'Đã trả lời', PARTIAL: 'Trả lời một phần', NO_MATCH: 'Không tìm thấy', INSUFFICIENT_EVIDENCE: 'Thiếu bằng chứng', NEEDS_DISAMBIGUATION: 'Cần làm rõ'};
const GROUP_ICON: Record<ResultGroup['kind'], 'db' | 'network' | 'file' | 'merge' | 'info'> = {record: 'db', entity: 'network', chunk: 'file', path: 'merge', other: 'info'};
const GROUP_KIND: Record<ResultGroup['kind'], string> = {record: 'Bản ghi · Layer 3 Curated', entity: 'Thực thể · M05/M06', chunk: 'Tài liệu · Layer 3 Vector', path: 'Đồ thị', other: 'Khác'};
type Tab = 'res' | 'ev' | 'cit' | 'json';
interface Outcome {response: KnowledgeResponse; ms: number; asked?: string; kind?: string}
interface Failure {code: string; status: number | null; correlationId: string | null; retryAfter?: string}

export function QueryPage() {
  const {session} = useSession();
  const [params] = useSearchParams();
  const capsQuery = useQuery(queries.knowledgeCapabilities(session));
  const catalogQuery = useQuery(queries.catalogManifests(session));
  const policyQuery = useQuery({queryKey: ['access-policies', session.organizationId, session.roles.join(',')], queryFn: ({signal}) => getAccessPolicies(signal), staleTime: 60_000});
  const caps = capsQuery.data;
  const failure = failureOf(capsQuery.error);
  const catalog = catalogQuery.data;
  const policies = (policyQuery.data?.items ?? []).filter(item => item.active);
  const purposes = [...new Set(policies.flatMap(item => item.purposes))];
  const scopeOptions = catalog?.items ?? [];

  const initialScope = params.get('scope');
  const [form, setForm] = useState<QueryForm>({...EMPTY_FORM, scopes: initialScope ? [initialScope] : []});
  const [jsonOpen, setJsonOpen] = useState(false);
  const [tab, setTab] = useState<Tab>('res');
  const [hl, setHl] = useState('');
  const [hlResult, setHlResult] = useState<number | null>(null);
  const [expanded, setExpanded] = useState<number | null>(null);
  const [fullGroups, setFullGroups] = useState<ReadonlySet<string>>(new Set());
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const [failed, setFailed] = useState<Failure | null>(null);
  const [formError, setFormError] = useState('');
  const historyKey = scopedKey('query-history.v1', session.organizationId, session.principalId);
  const [history, setHistoryState] = useState<HistoryItem[]>(() => readJson(historyKey, [], isHistory));
  const setHistory = (update: (items: HistoryItem[]) => HistoryItem[]) => setHistoryState(items => { const next = update(items); writeJson(historyKey, next); return next; });
  const [elapsed, setElapsed] = useState(0);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);
  const abort = useRef<AbortController | null>(null);
  useEffect(() => () => { if (timer.current) clearInterval(timer.current); abort.current?.abort(); }, []);
  useEffect(() => { if (hlResult !== null && tab === 'res') document.querySelector('.kq-fact.is-hl')?.scrollIntoView?.({block: 'center', behavior: 'smooth'}); }, [hlResult, tab]);

  const patch = (change: Partial<QueryForm>) => setForm(current => ({...current, ...change}));
  const setFilter = (index: number, change: Partial<FilterRow>) => patch({filters: form.filters.map((row, i) => (i === index ? {...row, ...change} : row))});
  const effectivePurpose = form.purpose || (purposes.length === 1 ? purposes[0]! : '');
  const effective = {...form, purpose: effectivePurpose};
  const {pins, missing} = pinsFor(catalog, form.scopes);
  const organizationId = caps?.principal.organization_id ?? session.organizationId;
  const previewRequest = buildRequest(effective, organizationId, pins, '<uuid>', `<now + ${DEADLINE_SECONDS}s>`);

  const stopTimer = () => { if (timer.current) { clearInterval(timer.current); timer.current = null; } };
  const send = useMutation({
    mutationFn: async (cursor: string | null) => {
      abort.current = new AbortController();
      const started = clock.perf();
      const body = buildRequest(effective, organizationId, pins, clock.uuid(), clock.deadline(), cursor);
      const {data} = await runKnowledgeQuery(body, abort.current.signal);
      return {response: responseSchema.parse(data), ms: Math.round(clock.perf() - started), cursor};
    },
    onSuccess: ({response, ms, cursor}) => {
      stopTimer(); setFailed(null);
      const asked = isStructured(form.mode) ? `${form.kind} · ${form.identifier.trim()}` : form.text.trim();
      setOutcome(current => (cursor && current ? {...current, response: mergePages(current.response, response), ms} : {response, ms, asked, kind: isStructured(form.mode) ? form.kind : undefined}));
      if (!cursor) { setTab('res'); setHl(''); setHlResult(null); setExpanded(null); setFullGroups(new Set());setHistory(items => [{mode: form.mode, q: isStructured(form.mode) ? `${form.kind} · ${form.identifier}` : form.text, status: response.status}, ...items].slice(0, MAX_HISTORY)); }
    },
    onError: error => {
      stopTimer();
      if (isApiError(error) && error.kind === 'not-configured') { setFailed({code: error.code, status: error.status, correlationId: error.correlationId}); return; }
      setFailed(isApiError(error) ? {code: error.code, status: error.status, correlationId: error.correlationId} : {code: 'NETWORK_ERROR', status: null, correlationId: null});
    },
  });

  const run = (cursor: string | null = null) => {
    if (send.isPending) return;
    const problem = validateForm(effective, missing);
    if (problem) { setFormError(problem); return; }
    setFormError(''); setFailed(null); setElapsed(0);
    if (!cursor) setOutcome(null);
    stopTimer();
    timer.current = setInterval(() => setElapsed(value => +(value + 0.2).toFixed(1)), 200);
    send.mutate(cursor);
  };
  const onTextKey = (event: KeyboardEvent<HTMLTextAreaElement>) => { if (event.key === 'Enter' && (event.metaKey || event.ctrlKey)) { event.preventDefault(); run(); } };
  const cancel = () => { abort.current?.abort(); };

  const response = outcome?.response;
  const status = response ? STATUS_TONE[response.status] ?? {tone: 'neutral', icon: 'info' as const, label: response.status} : null;
  const jump = (id: string, target: Tab) => { setHl(id); setTab(target); };
  const fail = failed ? errorDef(failed.code) : null;
  const tabs: {key: Tab; label: string; n: string | number}[] = [
    {key: 'res', label: 'Câu trả lời', n: response?.results.length ?? 0}, {key: 'ev', label: 'Bằng chứng', n: response?.evidence.length ?? 0},
    {key: 'cit', label: 'Trích dẫn', n: response?.citations.length ?? 0}, {key: 'json', label: 'JSON thô', n: '{ }'},
  ];

  return (
    <div className="en kq">
      <PageHeader overline="L5-M04 · Tra cứu qua Layer 4" title="Knowledge Query" description="Gửi truy vấn có kiểm soát vào Layer 4 — mọi kết quả đều kèm bằng chứng và quyết định policy" />
      {failure && !caps ? (
        <section className="en-card en-pad">
          <NotConfiguredState title={failure.kind === 'forbidden' ? 'Bạn không có quyền truy vấn tri thức' : failure.kind === 'error' ? 'Không tải được năng lực Layer 4' : 'Runtime Layer 4 chưa bật'} code={failure.code} />
          <span className="pr-muted">{failure.kind === 'forbidden' ? 'Cần một trong các role OPERATOR, AUDITOR, DATA_STEWARD hoặc REVIEWER.' : 'Các trang khác vẫn dùng được.'} <Link to="/catalog">Về Catalog</Link></span>
        </section>
      ) : null}
      {capsQuery.isPending ? <div className="en-skel" aria-hidden="true"><div className="dp-skeleton" style={{height: 40}} /><div className="dp-skeleton" style={{height: 420}} /></div> : null}

      {caps ? (
        <>
          <div className="kq-caps" role="list" aria-label="Năng lực L4">
            <span className="kq-caps__lbl">Năng lực L4</span>
            {Object.entries(caps.snapshot.capabilities).map(([name, value]) => {
              const state = String((value as Record<string, unknown>).state ?? '—'), maturity = String((value as Record<string, unknown>).maturity ?? '—');
              return <span key={name} role="listitem" className={`kq-cap kq-cap--${state === 'AVAILABLE' ? 'success' : state === 'DEGRADED' ? 'warning' : 'danger'}`} title="state · maturity"><Icon name={state === 'AVAILABLE' ? 'check' : state === 'DEGRADED' ? 'tri' : 'x'} size={10} />{name}<span>{state} · {maturity}</span></span>;
            })}
            <span style={{flex: 1}} /><span className="pr-muted">observed_at {new Date(caps.snapshot.observed_at).toLocaleString('vi-VN')}</span>
          </div>
          {!caps.runtime_enabled ? <div role="alert" className="pr-note pr-note--warning"><Icon name="alert" size={16} /><span>Runtime Layer 4 đang tắt trong tiến trình này; truy vấn sẽ bị từ chối.</span></div> : null}

          <div className="kq-grid">
            <div className="kq-left">
              <section className="en-card" aria-label="Truy vấn"><div className="en-card__head"><h2>Truy vấn</h2></div>
                <div className="kq-form">
                  <label><span>purpose</span>
                    {purposes.length ? (
                      <select className="sm-select" aria-label="purpose" value={effectivePurpose} onChange={event => patch({purpose: event.target.value})}><option value="">Chọn purpose…</option>{purposes.map(item => <option key={item} value={item}>{item}</option>)}</select>
                    ) : <input aria-label="purpose" value={form.purpose} placeholder="vd. CUSTOMER_SUPPORT" onChange={event => patch({purpose: event.target.value.toUpperCase()})} />}
                  </label>
                  <div><span className="kq-lbl">query_mode</span>
                    <div role="radiogroup" aria-label="query_mode" className="kq-seg">{QUERY_MODES.map(item => <button key={item} type="button" role="radio" aria-checked={form.mode === item} onClick={() => patch({mode: item as QueryMode})}>{item}</button>)}</div></div>
                  {isStructured(form.mode) ? (
                    <div className="kq-row"><label><span>kind</span><select className="sm-select" aria-label="kind" value={form.kind} onChange={event => patch({kind: event.target.value as QueryForm['kind']})}>{KINDS.map(item => <option key={item}>{item}</option>)}</select></label>
                      <label><span>identifier</span><input aria-label="identifier" value={form.identifier} onChange={event => patch({identifier: event.target.value})} /></label></div>
                  ) : <label><span>text_query</span><textarea rows={3} aria-label="text_query" value={form.text} onChange={event => patch({text: event.target.value})} onKeyDown={onTextKey} /></label>}
                  <div><span className="kq-lbl">scope_keys <i>({form.scopes.length}/16)</i></span>
                    <div className="kq-chips">{scopeOptions.map(scope => { const on = form.scopes.includes(scope.scope_key); return (
                      <button key={scope.scope_key} type="button" aria-pressed={on} className={on ? 'is-on' : undefined} onClick={() => patch({scopes: on ? form.scopes.filter(key => key !== scope.scope_key) : [...form.scopes, scope.scope_key].slice(0, 16)})}>{on ? <Icon name="check" size={11} /> : null}<span className="kq-scope"><b>{scope.source_display_name ?? 'Nguồn'}</b><i title={scope.scope_key}>{scope.scope_key.slice(0, 24)}…</i></span></button>
                    ); })}{scopeOptions.length === 0 ? <span className="pr-muted">Catalog chưa có scope nào.</span> : null}</div></div>
                  <div><div className="kq-filters__head"><span className="kq-lbl">filters</span><i>{form.filters.length} / {MAX_FILTERS}</i><span style={{flex: 1}} />
                    <button type="button" className="dp-btn dp-btn--sm" onClick={() => form.filters.length < MAX_FILTERS && patch({filters: [...form.filters, {field: '', operator: 'EQ', value: ''}]})}><Icon name="plus" size={12} />Thêm</button></div>
                    {form.filters.map((row, index) => (
                      <div key={index} className="kq-filter"><input aria-label="field" placeholder="field" value={row.field} onChange={event => setFilter(index, {field: event.target.value})} />
                        <select className="sm-select" aria-label="operator" value={row.operator} onChange={event => setFilter(index, {operator: event.target.value as FilterRow['operator']})}>{OPERATORS.map(item => <option key={item}>{item}</option>)}</select>
                        <input aria-label="value" placeholder={row.operator === 'IN' ? 'a, b, c' : 'value'} value={row.value} onChange={event => setFilter(index, {value: event.target.value})} />
                        <button type="button" className="dp-btn dp-btn--sm" aria-label="Xóa bộ lọc" onClick={() => patch({filters: form.filters.filter((_, i) => i !== index)})}><Icon name="x" size={12} /></button></div>
                    ))}</div>
                  <div><span className="kq-lbl">Snapshot</span>
                    <div role="radiogroup" aria-label="Snapshot" className="kq-seg"><button type="button" role="radio" aria-checked={!form.pinned} onClick={() => patch({pinned: false})}>CURRENT</button><button type="button" role="radio" aria-checked={form.pinned} onClick={() => patch({pinned: true})}>PINNED</button></div>
                    {form.pinned ? (
                      <div className="kq-pins">{pins.map(pin => <div key={pin.scope_key}><span>{pin.scope_key}</span><code>{pin.manifest_id.slice(0, 16)}… · v{pin.manifest_version} · {pin.manifest_checksum.slice(0, 12)}…</code></div>)}
                        {missing.map(key => <div key={key} className="kq-pins__miss"><span>{key}</span><span>chưa có manifest trên Layer 3 để ghim</span></div>)}
                        {form.scopes.length === 0 ? <span className="pr-muted">Chọn scope để xem manifest được ghim (lấy từ head Layer 3).</span> : null}</div>
                    ) : null}</div>
                  <div className="kq-row"><label><span>top_k (1–20)</span><input type="number" min={1} max={20} aria-label="top_k" value={form.topK} onChange={event => patch({topK: clamp(+event.target.value, 1, 20)})} /></label>
                    <label><span>page_size (1–100)</span><input type="number" min={1} max={100} aria-label="page_size" value={form.pageSize} onChange={event => patch({pageSize: clamp(+event.target.value, 1, 100)})} /></label></div>
                  {formError ? <span className="rv-err" role="alert">{formError}</span> : null}
                  <div className="kq-run"><button type="button" className="dp-btn dp-btn--primary" disabled={send.isPending} onClick={() => run()}><Icon name="play" size={14} />Chạy truy vấn</button><span className="pr-muted"><kbd>Ctrl/⌘ Enter</kbd> trong ô text_query</span></div>
                  <div><button type="button" className="kq-toggle" aria-expanded={jsonOpen} onClick={() => setJsonOpen(open => !open)}><Icon name="chevRight" size={13} />Xem request JSON <i>KnowledgeQueryV1</i></button>
                    {jsonOpen ? <pre className="kq-pre">{JSON.stringify(previewRequest, null, 2)}</pre> : null}</div>
                </div>
              </section>
              <section className="en-card" aria-label="Lịch sử gần đây"><div className="en-card__head"><h2>Lịch sử gần đây</h2><span>{history.length} / {MAX_HISTORY} · lưu trên trình duyệt này</span></div>
                {history.map((item, index) => (
                  <button key={index} type="button" className="kq-hist" onClick={() => patch({mode: item.mode, ...(item.mode === 'STRUCTURED' ? {} : {text: item.q})})}><span>{item.mode}</span><span>{item.q}</span><span className={item.status === 'ANSWERED' ? 'is-ok' : undefined}>{item.status}</span></button>
                ))}
                {history.length === 0 ? <div className="en-pad"><span className="pr-muted">Chưa có truy vấn nào.</span></div> : null}
              </section>
            </div>

            <section className="en-card kq-result" aria-label="Kết quả">
              {!send.isPending && !failed && !response ? <div className="kq-empty"><Icon name="search" size={24} /><b>Chưa có kết quả</b><span>Nhập truy vấn rồi bấm “Chạy truy vấn”.</span></div> : null}
              {send.isPending ? (
                <div role="status" aria-live="polite" className="kq-loading"><div className="kq-loading__head"><Icon name="refresh" size={18} /><b>Đang truy vấn…</b><span>còn {seconds(Math.max(0, DEADLINE_SECONDS - elapsed) * 1000)} s / {DEADLINE_SECONDS} s</span><span style={{flex: 1}} /><button type="button" className="dp-btn dp-btn--sm" onClick={cancel}>Hủy</button></div>
                  <div className="kq-bar"><span style={{width: `${Math.min(100, (elapsed / DEADLINE_SECONDS) * 100)}%`}} /></div>
                  <span className="pr-muted">Layer 4 không báo tiến độ từng bước; thanh trên chỉ đo thời gian đã dùng so với deadline.</span></div>
              ) : null}
              {failed && fail ? (
                failed.status === 503 && (failed.code === 'L4_RUNTIME_DISABLED' || failed.code === 'L4_RUNTIME_UNAVAILABLE') ? <div className="en-pad"><NotConfiguredState title="Runtime Layer 4 chưa bật" code={failed.code} /></div> : (
                  <div role="alert" className={`kq-err kq-err--${fail.tone}`}><div className="kq-err__head"><Icon name={fail.icon} size={26} /><span><b>{fail.title}</b><i>{failed.status ? `HTTP ${failed.status}` : 'Không kết nối được'}</i></span></div>
                    <code className="kq-err__code">{failed.code}</code><p>{fail.hint}</p>{failed.correlationId ? <span className="kq-err__cid">correlation_id <IdChip value={failed.correlationId} /></span> : null}
                    {failed.code === 'L4_ACCESS_DENIED' ? <div className="kq-err__policy"><b>Policy từ chối</b><span>purpose: {effectivePurpose || '—'} · chế độ: {form.mode}</span><Link to="/governance/policies">Xem chính sách truy cập</Link></div> : null}
                    <div><button type="button" className="dp-btn" onClick={() => run()}><Icon name="refresh" size={13} />{fail.action}</button></div></div>
                )
              ) : null}
              {response && status && !send.isPending ? (() => {
                const view = summary(response);
                const labels = shortLabels(response);
                const sourceOf = (key: string | undefined) => scopeOptions.find(scope => scope.scope_key === key)?.source_display_name ?? (key ? `${key.slice(0, 22)}…` : '—');
                const counts = [[view.fields, 'trường của bản ghi'], [view.facts, 'sự thật đã xác nhận'], [view.chunks, 'đoạn văn bản'], [view.paths, 'quan hệ'], [view.other, 'kết quả khác']] as const;
                const masked = [...view.maskedResults.entries()];
                const coverage = sourceCoverage(response);
                const card = profile(view.groups, outcome?.kind);
                const toggleFull = (key: string) => setFullGroups(current => { const next = new Set(current); if (next.has(key)) next.delete(key); else next.add(key); return next; });
                return (
                  <div className="kq-ok">
                    <div className={`kq-sum kq-sum--${status.tone}`}>
                      <div className="kq-sum__head"><span className={`kq-status kq-status--${status.tone}`} title={`status: ${response.status}`}><Icon name={status.icon} size={15} />{STATUS_VI[response.status] ?? response.status}</span>
                        <b>{outcome?.asked ? <>Kết quả cho <q>{outcome.asked}</q></> : 'Kết quả'}</b><span style={{flex: 1}} /><span className="pr-muted">{outcome?.ms} ms</span></div>
                      {STATUS_NOTE[response.status] ? <p>{STATUS_NOTE[response.status]}</p> : null}
                      <ul className="kq-sum__counts" aria-label="Tóm tắt kết quả">{counts.filter(([n]) => n > 0).map(([n, label]) => <li key={label}><b>{n}</b> {label}</li>)}
                        <li title={coverage.answered.map(sourceOf).join(', ')}>tra trên <b>{coverage.searched.length}</b> nguồn · có kết quả từ <b>{coverage.answered.length}</b>{coverage.answered.length ? ` (${coverage.answered.map(sourceOf).join(', ')})` : ''}</li></ul>
                      {response.warnings.map(code => <div key={code} className="kq-note kq-note--warning"><Icon name="tri" size={14} /><span>{warningText(code)} <code>{code}</code></span></div>)}
                      {masked.length ? <div className="kq-note"><Icon name="lock" size={14} /><span>Policy đã che dữ liệu cá nhân ở {masked.length} kết quả: {masked.map(([index, fields]) => `#${index + 1} (${maskLabel(fields)})`).join(', ')}.</span></div> : null}
                      {view.lineageGaps ? <div className="kq-note"><Icon name="info" size={14} /><span>{view.lineageGaps}/{response.results.length} kết quả chưa có chuỗi nguồn gốc đầy đủ — giới hạn đã biết vì Layer 1 chưa cung cấp tham chiếu nguồn.</span></div> : null}
                    </div>

                    {card ? (
                      <section className="kq-profile" aria-label={card.heading}>
                        <header><span className="kq-profile__t">{card.heading}</span>{card.name ? <b>{card.name}</b> : null}</header>
                        <dl>{card.items.map(item => (
                          <div key={item.key} className={item.derived ? 'is-derived' : undefined}>
                            <dt>{item.label}</dt>
                            <dd><button type="button" title={`Xem kết quả #${item.index + 1}`} onClick={() => { setTab('res'); setHlResult(item.index); }}>
                              {item.masked ? <span className="kq-lock"><Icon name="lock" size={11} />đã che</span> : null}{item.value}</button>
                              {item.derived ? <i>do hệ thống tính từ quan hệ</i> : null}</dd>
                          </div>
                        ))}</dl>
                      </section>
                    ) : null}

                    <div className="kq-cards">
                      {response.policy_decision ? (
                        <div className="kq-card"><span className="kq-card__t"><Icon name="shield" size={13} />Policy cho phép truy vấn</span>
                          <span><b>{response.policy_decision.policy_id}</b> · phiên bản {response.policy_decision.policy_version} · mục đích <b>{effectivePurpose || '—'}</b></span>
                          <details className="kq-tech"><summary>Chi tiết kỹ thuật</summary>
                            <div><span>decision_id</span><IdChip value={response.policy_decision.decision_id} head={14} tail={6} /></div>
                            <div><span>policy_checksum</span><IdChip value={response.policy_decision.policy_checksum} /></div>
                            {response.request_id ? <div><span>request_id</span><IdChip value={response.request_id} /></div> : null}
                            {response.correlation_id ? <div><span>correlation_id</span><IdChip value={response.correlation_id} /></div> : null}
                            {response.masked_fields.length ? <div><span>masked_fields</span><code>{response.masked_fields.join(', ')}</code></div> : null}
                          </details></div>
                      ) : null}
                      <div className="kq-card"><span className="kq-card__t"><Icon name="db" size={13} />Dữ liệu đã dùng (snapshot Layer 3)</span>
                        {response.snapshot_bindings.map(binding => (
                          <div key={binding.scope_key} className="kq-src"><b>{sourceOf(binding.scope_key)}</b>
                            <Link to={`/catalog/manifests/${binding.manifest_id}`}>manifest v{binding.manifest_version}</Link>
                            <span className="pr-muted">receipt <IdChip value={binding.receipt_id} /></span></div>
                        ))}</div>
                    </div>

                    <div role="tablist" aria-label="Kết quả" className="qr-tabs">{tabs.map(item => <button key={item.key} type="button" role="tab" aria-selected={tab === item.key} className={tab === item.key ? 'is-on' : undefined} onClick={() => setTab(item.key)}>{item.label}<span>{item.n}</span></button>)}</div>

                    {tab === 'res' ? (
                      <div role="tabpanel" className="kq-groups">
                        {card ? <p className="kq-groups__note">Chi tiết theo từng nguồn — mỗi dòng là một kết quả có đánh số và bằng chứng (E…).</p> : null}
                        {view.groups.map(group => {
                          const full = fullGroups.has(group.key);
                          const hidden = group.rows.filter(row => row.technical && row.index !== hlResult).length;
                          const rows = full ? group.rows : group.rows.filter(row => !row.technical || row.index === hlResult);
                          return (
                          <section key={group.key} className={`kq-group kq-group--${group.kind}`} aria-label={group.title}>
                            <header><span className="kq-group__ic"><Icon name={GROUP_ICON[group.kind]} size={15} /></span>
                              <span className="kq-group__t"><b>{group.title}</b><i>{GROUP_KIND[group.kind]}{group.subtitle ? ` · ${group.subtitle}` : ''}</i></span>
                              <span style={{flex: 1}} /><span className="kq-group__src">{sourceOf(group.scopeKey)}</span></header>
                            {rows.map(row => {
                              const open = expanded === row.index;
                              const payload = row.result.payload;
                              const lineage = LINEAGE_LABEL[String(payload.lineage_completeness ?? '')];
                              return (
                                <div key={row.index} className={`kq-fact${hlResult === row.index ? ' is-hl' : ''}`}>
                                  <span className="kq-fact__n">#{row.index + 1}</span>
                                  <span className="kq-fact__l">{row.label}</span>
                                  <span className="kq-fact__v">{row.masked.length ? <span className="kq-lock" title={`Đã che: ${maskLabel(row.masked)}`}><Icon name="lock" size={11} />đã che</span> : null}{row.value}</span>
                                  <span className="kq-fact__e">{row.result.evidence_ids.map(id => <button key={id} type="button" title={`Bằng chứng ${labels.evidence.get(id) ?? id}`} className={hl === id ? 'is-on' : undefined} onClick={() => jump(id, 'ev')}>{labels.evidence.get(id) ?? '?'}</button>)}
                                    {row.result.citation_ids.map(id => <button key={id} type="button" className={hl === id ? 'is-on' : undefined} onClick={() => jump(id, 'cit')}>{labels.citations.get(id) ?? '?'}</button>)}</span>
                                  <button type="button" className="kq-fact__more" aria-expanded={open} aria-label={`Chi tiết kỹ thuật kết quả #${row.index + 1}`} onClick={() => setExpanded(open ? null : row.index)}><Icon name="chevDown" size={13} /></button>
                                  {open ? (
                                    <div className="kq-fact__tech">
                                      <div><span>Loại</span><span>{CLAIM_LABEL[String(payload.claim_kind ?? '')] ?? String(payload.claim_kind ?? row.result.result_type)} <code>{String(payload.claim_kind ?? row.result.result_type)}</code></span></div>
                                      {payload.statement ? <div><span>Phát biểu</span><span>{String(payload.statement)}</span></div> : null}
                                      {lineage ? <div><span>Nguồn gốc</span><span>{lineage.text}{Array.isArray(payload.gap_codes) && payload.gap_codes.length ? <code> {payload.gap_codes.join(', ')}</code> : null}</span></div> : null}
                                      {payload.wording_strength ? <div><span>Mức khẳng định</span><code>{String(payload.wording_strength)}</code></div> : null}
                                      <pre className="kq-pre">{JSON.stringify(row.result, null, 2)}</pre>
                                    </div>
                                  ) : null}
                                </div>
                              );
                            })}
                            {hidden || full ? (
                              <button type="button" className="kq-group__more" aria-expanded={full} onClick={() => toggleFull(group.key)}>
                                <Icon name="chevDown" size={12} />{full ? 'Thu gọn trường kỹ thuật' : `Xem toàn bộ hồ sơ (+${hidden} trường kỹ thuật)`}</button>
                            ) : null}
                          </section>
                          );
                        })}
                        {response.results.length === 0 ? <div className="en-pad"><span className="pr-muted">Không có kết quả trong trang này.</span></div> : null}
                        <div className="kq-pager"><span>{response.results.length} kết quả{response.next_cursor ? ' · còn trang tiếp theo' : ''}</span>
                          <button type="button" className="dp-btn dp-btn--sm" disabled={!response.next_cursor || send.isPending} onClick={() => run(response.next_cursor ?? null)}>Trang kế</button></div>
                      </div>
                    ) : null}
                    {tab === 'ev' ? (
                      <div role="tabpanel" className="kq-table"><p className="kq-table__note">Mỗi bằng chứng là một artifact đã niêm phong ở Layer 3 (kiểm được bằng version + checksum). “Dùng cho” là số thứ tự kết quả dựa trên bằng chứng đó.</p>
                        <div className="kq-tr kq-tr--h"><span>Mã</span><span>Loại</span><span>Dùng cho</span><span>Artifact</span><span>Ver</span><span>Checksum</span></div>
                        {response.evidence.map(item => (
                          <div key={item.evidence_id} className={`kq-tr${hl === item.evidence_id ? ' is-hl' : ''}`}>
                            <span title={item.evidence_id}><b>{labels.evidence.get(item.evidence_id)}</b></span>
                            <span>{EVIDENCE_KIND[item.kind] ?? item.kind}</span>
                            <span className="kq-used">{(labels.usedBy.get(item.evidence_id) ?? []).map(n => <button key={n} type="button" onClick={() => { setHlResult(n - 1); setTab('res'); }}>#{n}</button>)}</span>
                            <IdChip value={item.artifact_id} /><span>v{item.artifact_version}</span><IdChip value={item.artifact_checksum} />
                          </div>
                        ))}
                        {response.evidence.length === 0 ? <div className="en-pad"><span className="pr-muted">Không có bằng chứng.</span></div> : null}</div>
                    ) : null}
                    {tab === 'cit' ? (
                      <div role="tabpanel" className="kq-table">
                        {response.citations.map(item => <div key={item.citation_id} className={`kq-tr kq-tr--cit${hl === item.citation_id ? ' is-hl' : ''}`}><span title={item.citation_id}><b>{labels.citations.get(item.citation_id)}</b></span><span>{item.locator_type}</span><span>{locatorText(item.locator_type, item.locator)}</span><span className="pr-muted">{labels.evidence.get(item.evidence_id) ?? '—'}</span></div>)}
                        {response.citations.length === 0 ? <div className="en-pad"><span className="pr-muted">Không có trích dẫn — câu trả lời này đến từ bản ghi có cấu trúc, không phải đoạn văn bản.</span></div> : null}</div>
                    ) : null}
                    {tab === 'json' ? <pre role="tabpanel" className="kq-pre">{JSON.stringify(response, null, 2)}</pre> : null}
                  </div>
                );
              })() : null}
            </section>
          </div>
        </>
      ) : null}
    </div>
  );
}
