import {useMutation, useQuery} from '@tanstack/react-query';
import {useEffect, useRef, useState, type KeyboardEvent} from 'react';
import {Link, useSearchParams} from 'react-router-dom';
import {getAccessPolicies, isApiError, runKnowledgeQuery} from '../../../shared/api';
import {queries} from '../../../shared/api/queries';
import {useSession} from '../../../shared/api/SessionProvider';
import {Icon} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {AnswerView} from './AnswerView';
import type {Kind} from './answer.model';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {PageHeader} from '../../../shared/ui/PageHeader';
import {failureOf} from '../../../shared/api/failure';
import {
  buildRequest, clamp, DEADLINE_SECONDS, EMPTY_FORM, errorDef, isStructured, KINDS, MAX_FILTERS, MAX_HISTORY, mergePages, OPERATORS, pinsFor, QUERY_MODES,
  responseSchema, seconds, validateForm, type FilterRow, type HistoryItem, type KnowledgeResponse, type QueryForm, type QueryMode,
} from './query.model';
import '../../../shared/styles/controls.css';
import '../../../shared/styles/processing-runs.css';
import '../../../shared/styles/entities.css';
import '../../../shared/styles/semantics.css';
import './query.css';
import {readJson, scopedKey, writeJson} from '../../../shared/preferences/localStore';
import {platformName} from '../../../shared/labels/platformLabels';
import {statusLabel} from '../../../shared/status/statusMap';

const clock = {perf: () => performance.now(), deadline: () => new Date(Date.now() + DEADLINE_SECONDS * 1000).toISOString(), uuid: () => crypto.randomUUID()};
const isHistory = (value: unknown): value is HistoryItem[] =>
  Array.isArray(value) && value.length <= MAX_HISTORY && value.every(item => !!item && typeof item === 'object' && QUERY_MODES.includes((item as HistoryItem).mode) && typeof (item as HistoryItem).q === 'string' && typeof (item as HistoryItem).status === 'string');
interface Outcome {response: KnowledgeResponse; ms: number; asked: string; kind?: string; mode: QueryMode; purpose: string; seq: number}
const STRUCTURED_KIND: Record<Kind, QueryForm['kind']> = {CUSTOMER: 'CUSTOMER', ORDER: 'ORDER', TICKET: 'TICKET'};
interface Failure {code: string; status: number | null; correlationId: string | null; retryAfter?: string}

const MODE_NAME: Record<string, string> = {AUTO: 'Auto', STRUCTURED: 'Profile', LEXICAL: 'Keyword', DENSE: 'Semantic', HYBRID: 'Hybrid', GRAPH: 'Graph', LINEAGE: 'Lineage'};
const KIND_NAME: Record<string, string> = {CUSTOMER: 'Customer', ORDER: 'Order', TICKET: 'Ticket', ENTITY: 'Entities', ARTIFACT: 'Processing artifact'};
const PURPOSE_NAME: Record<string, string> = {CUSTOMER_SUPPORT: 'Customer support', COMPLAINT_HANDLING: 'Complaint handling', ANALYTICS: 'Analytics'};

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

  const patch = (change: Partial<QueryForm>) => setForm(current => ({...current, ...change}));
  const setFilter = (index: number, change: Partial<FilterRow>) => patch({filters: form.filters.map((row, i) => (i === index ? {...row, ...change} : row))});
  const effectivePurpose = form.purpose || (purposes.length === 1 ? purposes[0]! : '');
  const effective = {...form, purpose: effectivePurpose};
  const {pins, missing} = pinsFor(catalog, form.scopes);
  const organizationId = caps?.principal.organization_id ?? session.organizationId;
  const previewRequest = buildRequest(effective, organizationId, pins, '<uuid>', `<now + ${DEADLINE_SECONDS}s>`);

  const stopTimer = () => { if (timer.current) { clearInterval(timer.current); timer.current = null; } };
  const send = useMutation({
    mutationFn: async ({cursor, query}: {cursor: string | null; query: QueryForm}) => {
      abort.current = new AbortController();
      const started = clock.perf();
      const body = buildRequest(query, organizationId, pins, clock.uuid(), clock.deadline(), cursor);
      const {data} = await runKnowledgeQuery(body, abort.current.signal);
      return {response: responseSchema.parse(data), ms: Math.round(clock.perf() - started), cursor, query};
    },
    onSuccess: ({response, ms, cursor, query}) => {
      stopTimer(); setFailed(null);
      const asked = isStructured(query.mode) ? `${query.kind} · ${query.identifier.trim()}` : query.text.trim();
      setOutcome(current => (cursor && current ? {...current, response: mergePages(current.response, response), ms}
        : {response, ms, asked, kind: isStructured(query.mode) ? query.kind : undefined, mode: query.mode, purpose: query.purpose, seq: (current?.seq ?? 0) + 1}));
      if (!cursor) setHistory(items => [{mode: query.mode, q: asked, status: response.status}, ...items].slice(0, MAX_HISTORY));
    },
    onError: error => {
      stopTimer();
      if (isApiError(error) && error.kind === 'not-configured') { setFailed({code: error.code, status: error.status, correlationId: error.correlationId}); return; }
      setFailed(isApiError(error) ? {code: error.code, status: error.status, correlationId: error.correlationId} : {code: 'NETWORK_ERROR', status: null, correlationId: null});
    },
  });

  const run = (cursor: string | null = null, override?: Partial<QueryForm>) => {
    if (send.isPending) return;
    const query: QueryForm = cursor && outcome ? {...effective, mode: outcome.mode} : {...effective, ...override};
    const problem = validateForm(query, missing);
    if (problem) { setFormError(problem); return; }
    if (override) setForm(current => ({...current, ...override}));
    setFormError(''); setFailed(null); setElapsed(0);
    // A new question replaces the previous answer: a failure must never sit above an old result.
    if (!cursor) setOutcome(null);
    stopTimer();
    timer.current = setInterval(() => setElapsed(value => +(value + 0.2).toFixed(1)), 200);
    send.mutate({cursor, query});
  };
  /** Follow a business code to its dossier, keeping purpose, scopes and snapshot. */
  const explore = (kind: Kind, code: string) => run(null, {mode: 'STRUCTURED', kind: STRUCTURED_KIND[kind], identifier: code});
  /** The same subject in another mode (relation map, provenance, documents). */
  const switchMode = (mode: 'GRAPH' | 'LINEAGE' | 'STRUCTURED' | 'HYBRID', kind: Kind | null, code: string) =>
    run(null, mode === 'STRUCTURED' && kind ? {mode, kind: STRUCTURED_KIND[kind], identifier: code} : {mode, text: code});
  const sourceOf = (key: string | undefined) => scopeOptions.find(scope => scope.scope_key === key)?.source_display_name ?? (key ? `${key.slice(0, 22)}…` : '—');
  const onTextKey = (event: KeyboardEvent<HTMLTextAreaElement>) => { if (event.key === 'Enter' && (event.metaKey || event.ctrlKey)) { event.preventDefault(); run(); } };
  const cancel = () => { abort.current?.abort(); };

  const response = outcome?.response;
  const fail = failed ? errorDef(failed.code) : null;

  return (
    <div className="en kq">
      <PageHeader title="Knowledge Query" description="Governed queries against the knowledge store — every result carries evidence and a policy decision" />
      {failure && !caps ? (
        <section className="en-card en-pad">
          <NotConfiguredState title={failure.kind === 'forbidden' ? 'You are not authorized to run knowledge queries' : failure.kind === 'error' ? 'Could not load query capabilities' : 'Knowledge query runtime is disabled'} code={failure.code} />
          <span className="pr-muted">{failure.kind === 'forbidden' ? 'Requires one of the OPERATOR, AUDITOR, DATA_STEWARD or REVIEWER roles.' : 'Other pages remain available.'} <Link to="/catalog">Back to Catalog</Link></span>
        </section>
      ) : null}
      {capsQuery.isPending ? <div className="en-skel" aria-hidden="true"><div className="dp-skeleton" style={{height: 40}} /><div className="dp-skeleton" style={{height: 420}} /></div> : null}

      {caps ? (
        <>
          <div className="kq-caps" role="list" aria-label="Query capabilities">
            <span className="kq-caps__lbl">Query capabilities</span>
            {Object.entries(caps.snapshot.capabilities).map(([name, value]) => {
              const state = String((value as Record<string, unknown>).state ?? '—'), maturity = String((value as Record<string, unknown>).maturity ?? '—');
              return <span key={name} role="listitem" className={`kq-cap kq-cap--${state === 'AVAILABLE' ? 'success' : state === 'DEGRADED' ? 'warning' : 'danger'}`} title={`${name}: ${state} · ${maturity}`}><Icon name={state === 'AVAILABLE' ? 'check' : state === 'DEGRADED' ? 'tri' : 'x'} size={10} />{platformName(name)}{state !== 'AVAILABLE' ? <span>{statusLabel(state)}</span> : null}</span>;
            })}
            <span style={{flex: 1}} /><span className="pr-muted">Checked {new Date(caps.snapshot.observed_at).toLocaleString('en-GB')}</span>
          </div>
          {!caps.runtime_enabled ? <div role="alert" className="pr-note pr-note--warning"><Icon name="alert" size={16} /><span>The knowledge query runtime is disabled in this process; queries will be rejected.</span></div> : null}

          <div className="kq-grid">
            <div className="kq-left">
              <section className="en-card" aria-label="Query"><div className="en-card__head"><h2>Query</h2></div>
                <div className="kq-form">
                  <label><span>Purpose</span>
                    {purposes.length ? (
                      <select className="sm-select" aria-label="Purpose" value={effectivePurpose} onChange={event => patch({purpose: event.target.value})}><option value="">Select purpose…</option>{purposes.map(item => <option key={item} value={item}>{PURPOSE_NAME[item] ?? item}</option>)}</select>
                    ) : <input aria-label="Purpose" value={form.purpose} placeholder="e.g. CUSTOMER_SUPPORT" onChange={event => patch({purpose: event.target.value.toUpperCase()})} />}
                  </label>
                  <div><span className="kq-lbl">Query mode</span>
                    <div role="radiogroup" aria-label="Query mode" className="kq-seg">{QUERY_MODES.map(item => <button key={item} type="button" role="radio" title={item} aria-checked={form.mode === item} onClick={() => patch({mode: item as QueryMode})}>{MODE_NAME[item] ?? item}</button>)}</div></div>
                  {isStructured(form.mode) ? (
                    <div className="kq-row"><label><span>Kind</span><select className="sm-select" aria-label="Kind" value={form.kind} onChange={event => patch({kind: event.target.value as QueryForm['kind']})}>{KINDS.map(item => <option key={item} value={item}>{KIND_NAME[item] ?? item}</option>)}</select></label>
                      <label><span>Key</span><input aria-label="Key" placeholder="e.g. QH-CUST-000046" value={form.identifier} onChange={event => patch({identifier: event.target.value})} /></label></div>
                  ) : <label><span>Question</span><textarea rows={3} aria-label="Question" value={form.text} onChange={event => patch({text: event.target.value})} onKeyDown={onTextKey} /></label>}
                  <div><span className="kq-lbl">Sources</span>
                    <div className="kq-chips">{scopeOptions.map(scope => { const on = form.scopes.includes(scope.scope_key); return (
                      <button key={scope.scope_key} type="button" aria-pressed={on} className={on ? 'is-on' : undefined} onClick={() => patch({scopes: on ? form.scopes.filter(key => key !== scope.scope_key) : [...form.scopes, scope.scope_key].slice(0, 16)})}>{on ? <Icon name="check" size={11} /> : null}<span className="kq-scope"><b>{scope.source_display_name ?? 'Source'}</b><i title={scope.scope_key}>{scope.scope_key.slice(0, 24)}…</i></span></button>
                    ); })}{scopeOptions.length === 0 ? <span className="pr-muted">The catalog has no scopes yet.</span> : null}</div></div>
                  <div><div className="kq-filters__head"><span className="kq-lbl">Filters</span><i>{form.filters.length} / {MAX_FILTERS}</i><span style={{flex: 1}} />
                    <button type="button" className="dp-btn dp-btn--sm" onClick={() => form.filters.length < MAX_FILTERS && patch({filters: [...form.filters, {field: '', operator: 'EQ', value: ''}]})}><Icon name="plus" size={12} />Add</button></div>
                    {form.filters.map((row, index) => (
                      <div key={index} className="kq-filter"><input aria-label="field" placeholder="field" value={row.field} onChange={event => setFilter(index, {field: event.target.value})} />
                        <select className="sm-select" aria-label="operator" value={row.operator} onChange={event => setFilter(index, {operator: event.target.value as FilterRow['operator']})}>{OPERATORS.map(item => <option key={item}>{item}</option>)}</select>
                        <input aria-label="value" placeholder={row.operator === 'IN' ? 'a, b, c' : 'value'} value={row.value} onChange={event => setFilter(index, {value: event.target.value})} />
                        <button type="button" className="dp-btn dp-btn--sm" aria-label="Clear filters" onClick={() => patch({filters: form.filters.filter((_, i) => i !== index)})}><Icon name="x" size={12} /></button></div>
                    ))}</div>
                  <div><span className="kq-lbl">Snapshot</span>
                    <div role="radiogroup" aria-label="Snapshot" className="kq-seg"><button type="button" role="radio" aria-checked={!form.pinned} onClick={() => patch({pinned: false})}>CURRENT</button><button type="button" role="radio" aria-checked={form.pinned} onClick={() => patch({pinned: true})}>PINNED</button></div>
                    {form.pinned ? (
                      <div className="kq-pins">{pins.map(pin => <div key={pin.scope_key}><span>{pin.scope_key}</span><code>{pin.manifest_id.slice(0, 16)}… · v{pin.manifest_version} · {pin.manifest_checksum.slice(0, 12)}…</code></div>)}
                        {missing.map(key => <div key={key} className="kq-pins__miss"><span>{key}</span><span>no manifest in the knowledge store to pin</span></div>)}
                        {form.scopes.length === 0 ? <span className="pr-muted">Select scopes to see the pinned manifest (from the knowledge store head).</span> : null}</div>
                    ) : null}</div>
                  <div className="kq-row"><label><span>top_k (1–20)</span><input type="number" min={1} max={20} aria-label="top_k" value={form.topK} onChange={event => patch({topK: clamp(+event.target.value, 1, 20)})} /></label>
                    <label><span>page_size (1–100)</span><input type="number" min={1} max={100} aria-label="page_size" value={form.pageSize} onChange={event => patch({pageSize: clamp(+event.target.value, 1, 100)})} /></label></div>
                  {formError ? <span className="rv-err" role="alert">{formError}</span> : null}
                  <div className="kq-run"><button type="button" className="dp-btn dp-btn--primary" disabled={send.isPending} onClick={() => run()}><Icon name="play" size={14} />Run query</button><span className="pr-muted"><kbd>Ctrl/⌘ Enter</kbd> in the question box</span></div>
                  <div><button type="button" className="kq-toggle" aria-expanded={jsonOpen} onClick={() => setJsonOpen(open => !open)}><Icon name="chevRight" size={13} />View request JSON <i>KnowledgeQueryV1</i></button>
                    {jsonOpen ? <pre className="kq-pre">{JSON.stringify(previewRequest, null, 2)}</pre> : null}</div>
                </div>
              </section>
              <section className="en-card" aria-label="Recent queries"><div className="en-card__head"><h2>Recent queries</h2><span>{history.length} / {MAX_HISTORY} · stored in this browser</span></div>
                {history.map((item, index) => (
                  <button key={index} type="button" className="kq-hist" onClick={() => { const [kind, identifier] = item.q.split(' · '); patch({mode: item.mode, ...(item.mode === 'STRUCTURED' ? (identifier && (KINDS as readonly string[]).includes(kind!) ? {kind: kind as QueryForm['kind'], identifier} : {}) : {text: item.q})}); }}><span>{item.mode}</span><span>{item.q}</span><span className={item.status === 'ANSWERED' ? 'is-ok' : undefined}>{item.status}</span></button>
                ))}
                {history.length === 0 ? <div className="en-pad"><span className="pr-muted">No queries yet.</span></div> : null}
              </section>
            </div>

            <section className="en-card kq-result" aria-label="Results">
              {!send.isPending && !failed && !response ? <div className="kq-empty"><Icon name="search" size={24} /><b>No results yet</b><span>Enter a query and press “Run query”.</span></div> : null}
              {send.isPending ? (
                <div role="status" aria-live="polite" className="kq-loading"><div className="kq-loading__head"><Icon name="refresh" size={18} /><b>Querying…</b><span>remaining {seconds(Math.max(0, DEADLINE_SECONDS - elapsed) * 1000)} s / {DEADLINE_SECONDS} s</span><span style={{flex: 1}} /><button type="button" className="dp-btn dp-btn--sm" onClick={cancel}>Cancel</button></div>
                  <div className="kq-bar"><span style={{width: `${Math.min(100, (elapsed / DEADLINE_SECONDS) * 100)}%`}} /></div>
                  <span className="pr-muted">Knowledge query does not report step progress; the bar only measures elapsed time against the deadline.</span></div>
              ) : null}
              {failed && fail ? (
                failed.status === 503 && (failed.code === 'L4_RUNTIME_DISABLED' || failed.code === 'L4_RUNTIME_UNAVAILABLE') ? <div className="en-pad"><NotConfiguredState title="Knowledge query is not enabled" code={failed.code} /></div> : (
                  <div role="alert" className={`kq-err kq-err--${fail.tone}`}><div className="kq-err__head"><Icon name={fail.icon} size={26} /><span><b>{fail.title}</b><i>{failed.status ? `HTTP ${failed.status}` : 'Connection failed'}</i></span></div>
                    <code className="kq-err__code">{failed.code}</code><p>{fail.hint}</p>{failed.correlationId ? <span className="kq-err__cid">Request ID <IdChip value={failed.correlationId} /></span> : null}
                    {failed.code === 'L4_ACCESS_DENIED' ? <div className="kq-err__policy"><b>Denied by policy</b><span>Purpose: {PURPOSE_NAME[effectivePurpose] ?? (effectivePurpose || '—')} · mode: {MODE_NAME[form.mode] ?? form.mode}</span><Link to="/governance/policies">View access policy</Link></div> : null}
                    <div><button type="button" className="dp-btn" onClick={() => run()}><Icon name="refresh" size={13} />{fail.action}</button></div></div>
                )
              ) : null}
              {response && outcome && !send.isPending ? (
                <div className="kq-ok">
                  <AnswerView key={outcome.seq} response={response} mode={outcome.mode} asked={outcome.asked} kind={outcome.kind} ms={outcome.ms} purpose={outcome.purpose}
                    sourceName={sourceOf} actions={{explore, switchMode}} />
                  {response.next_cursor ? (
                    <div className="kq-pager"><span>{response.results.length} results · more available</span>
                      <button type="button" className="dp-btn dp-btn--sm" disabled={send.isPending} onClick={() => run(response.next_cursor ?? null)}>Next page</button></div>
                  ) : null}
                </div>
              ) : null}
            </section>
          </div>
        </>
      ) : null}
    </div>
  );
}
