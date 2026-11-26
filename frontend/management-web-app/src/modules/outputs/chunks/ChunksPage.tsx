import {keepPreviousData, useQuery, useQueryClient} from '@tanstack/react-query';
import {useRef, useState} from 'react';
import {Link} from 'react-router-dom';
import {Icon} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {LiveIndicator, PageHeader} from '../../../shared/ui/PageHeader';
import {useSession} from '../../../shared/api/SessionProvider';
import {failureOf} from '../../../shared/api/failure';
import {
  chunkQueries, dateText, DOC_LIMIT, fmt, highlight, histogram, MODES, percentBp, rangeOf, ROLE_GLYPH, ROLE_LABEL, scoreText, setOf, usableModes,
  type Chunk, type ChunkedDocument, type ChunksSummary, type SearchHit, type SearchMode,
} from './chunksModel';
import '../../../shared/styles/processingRuns.css';
import '../../../shared/styles/entities.css';
import './chunks.css';
import {useAutoDismiss} from '../../../shared/ui/useAutoDismiss';

function SetCard({title, set, reason, rows}: {title: string; set: ReturnType<typeof setOf>; reason?: string | null; rows: [string, string][]}) {
  return (
    <section className="en-card ck-set" aria-label={title}>
      <div className="ck-set__head"><b>{title}</b><span className={`ck-stored${set ? ' is-on' : ''}`}><span aria-hidden="true" />{set ? 'stored · đã lưu' : 'stored · chưa lưu'}</span></div>
      {rows.map(([key, value]) => <div key={key} className="ck-set__row"><span>{key}</span><b>{value}</b></div>)}
      {!set && reason ? <div className="ck-set__warn"><Icon name="tri" size={13} />{reason}</div> : null}
    </section>
  );
}

function ChunkCard({chunk}: {chunk: Chunk}) {
  const under = chunk.under_min_reason;
  return (
    <article className={`ck-chunk${chunk.oversized || under ? ' is-warn' : ''}`} aria-label={`Chunk ${chunk.ordinal}`}>
      <div className="ck-chunk__head">
        <b>#{chunk.ordinal} · {fmt(chunk.token_count)} token · dòng {rangeOf(chunk.line_range)}</b>
        {chunk.oversized ? <span className="ck-flag"><Icon name="tri" size={10} />oversized</span> : null}
        {under ? <span className="ck-flag">under_min · {under}</span> : null}
        <span style={{flex: 1}} />
        {chunk.section_path.length ? <span className="ck-crumb">{chunk.section_path.join(' › ')}</span> : null}
      </div>
      {chunk.header ? <div className="ck-ctx"><span>context ›</span> {chunk.header}</div> : null}
      <div className="ck-lines">
        {(chunk.lines?.length ? chunk.lines : [{line_number: chunk.line_range?.[0] ?? 0, role: 'PRIMARY', text: chunk.text, masked: 0}]).map((line, index) => (
          <div key={`${line.line_number}-${index}`} className={`ck-line ck-line--${line.role.toLowerCase()}`}>
            <span title={ROLE_LABEL[line.role] ?? line.role}>{ROLE_GLYPH[line.role] ?? '?'}</span><span>{line.line_number}</span><span>{line.text}</span>
          </div>
        ))}
      </div>
      {chunk.stats ? <div className="ck-cov"><span>citation coverage <b>{percentBp(chunk.stats.citation_coverage_bp)}%</b></span><span>source coverage <b>{percentBp(chunk.stats.source_coverage_bp)}%</b></span></div> : null}
    </article>
  );
}

function SearchHitRow({hit, mode, max}: {hit: SearchHit; mode: string; max: {lex: number; den: number}}) {
  const width = (value: number | null | undefined, top: number) => (value == null || !top ? 0 : Math.max(2, Math.round(value / top * 100)));
  return (
    <div className="ck-hit">
      <span className="ck-hit__rank">{hit.rank}</span>
      <div className="ck-hit__body">
        <span className="ck-hit__name"><b>{hit.display_name ?? hit.chunk_id}</b><span>dòng {rangeOf(hit.line_range)}</span></span>
        <span className="ck-hit__text">{highlight(hit.text ?? '', hit.matched_terms).map((part, index) => part.hit ? <mark key={index}>{part.t}</mark> : <span key={index}>{part.t}</span>)}</span>
        <span className="ck-hit__terms"><span>matched_terms</span>{hit.matched_terms.length ? hit.matched_terms.map(term => <code key={term}>{term}</code>) : <code>—</code>}</span>
      </div>
      <div className="ck-hit__score">
        <span><b>{scoreText(hit.score)}</b><i>score</i></span>
        <span><i>lex</i><span className="sg-bar__track"><span style={{width: `${width(mode === 'DENSE' ? null : hit.lexical_score, max.lex)}%`}} /></span><em>{mode === 'DENSE' ? '—' : scoreText(hit.lexical_score)}</em></span>
        <span><i>dense</i><span className="sg-bar__track"><span style={{width: `${width(mode === 'LEXICAL' ? null : hit.dense_score, max.den)}%`}} /></span><em>{mode === 'LEXICAL' ? '—' : scoreText(hit.dense_score)}</em></span>
      </div>
    </div>
  );
}

function Kpis({summary}: {summary: ChunksSummary}) {
  const items = [
    {v: summary.documents, k: 'documents', l: 'Tài liệu', tone: 'running'}, {v: summary.chunks, k: 'chunks', l: 'Chunk', tone: 'running'}, {v: summary.tokens, k: 'tokens', l: 'Token', tone: 'running'},
    {v: summary.excluded, k: 'excluded', l: 'Dòng bị loại', tone: 'neutral'}, {v: summary.under_min, k: 'under_min', l: 'Chunk dưới min', tone: 'warning'},
    {v: summary.masked, k: 'masked', l: 'Chunk có che PII', tone: 'review'}, {v: summary.with_context, k: 'with_context', l: 'Có header ngữ cảnh', tone: 'success'},
  ];
  return <div className="ck-kpis">{items.map(item => <div key={item.k} className={`en-card ck-kpi ck-kpi--${item.tone}`}><b>{fmt(item.v)}</b><code>{item.k}</code><span>{item.l}</span></div>)}</div>;
}

export function ChunksPage() {
  const {session} = useSession();
  const client = useQueryClient();
  const summaryQuery = useQuery(chunkQueries.summary(session));
  const summary = summaryQuery.data;
  const failure = failureOf(summaryQuery.error);

  const [docTyped, setDocTyped] = useState('');
  const [docQuery, setDocQuery] = useState('');
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const docsQuery = useQuery({...chunkQueries.documents(session, docQuery), enabled: Boolean(summary), placeholderData: keepPreviousData});
  const docs: ChunkedDocument[] = docsQuery.data?.items ?? [];
  const [picked, setPicked] = useState('');
  const current = docs.find(doc => doc.chunk_set_id === picked) ?? docs[0];
  const setQuery = useQuery({...chunkQueries.chunkSet(session, current?.chunk_set_id ?? ''), enabled: Boolean(current)});
  const detail = setQuery.data;
  const labels = detail?.labels ?? current?.labels;

  const [typed, setTyped] = useState('');
  const [mode, setMode] = useState<SearchMode>('LEXICAL');
  const [submitted, setSubmitted] = useState<{q: string; mode: SearchMode} | null>(null);
  const searchQuery = useQuery({...chunkQueries.search(session, submitted?.q ?? '', submitted?.mode ?? 'LEXICAL'), enabled: Boolean(submitted)});
  const result = searchQuery.data;
  const available = usableModes(summary, result);
  const [toast, setToast] = useState('');
  useAutoDismiss(toast, setToast, '');
  const run = () => { if (typed.trim()) setSubmitted({q: typed.trim(), mode}); };
  const pickMode = (next: SearchMode) => {
    if (!available[next]) { setToast('DENSE/HYBRID không khả dụng — profile dense chưa sẵn sàng'); return; }
    setMode(next);
    if (submitted) setSubmitted({q: submitted.q, mode: next});
  };

  const hist = summary ? histogram(summary.chunks_per_document) : [];
  const histMax = Math.max(1, ...hist.map(bucket => bucket.n));
  const lexical = summary ? setOf(summary, 'SPARSE_BM25') : undefined;
  const dense = summary ? setOf(summary, 'DENSE_FLOAT32_L2') : undefined;
  const maxima = {lex: Math.max(0, ...(result?.hits ?? []).map(hit => hit.lexical_score ?? 0)), den: Math.max(0, ...(result?.hits ?? []).map(hit => hit.dense_score ?? 0))};
  const denseOff = !available.DENSE;
  const searchReason = result?.reason_message ?? (denseOff && summary ? (summary.profiles?.dense?.reason ?? 'Profile dense chưa sẵn sàng.') : null);

  return (
    <div className="en ck">
      <PageHeader
        overline="Kết quả xử lý · L2-M07 Chunking & Embedding" title="Chunks & Tìm kiếm" description="Chunk của tài liệu, chỉ mục embedding và tìm kiếm minh họa. Vector số không bao giờ được hiển thị."
        live={<LiveIndicator updatedAt={summaryQuery.dataUpdatedAt} refreshing={summaryQuery.isFetching} onRefresh={() => void client.invalidateQueries({queryKey: ['outputs', 'chunks']})} />}
      />

      {failure ? <section className="en-card en-pad"><NotConfiguredState title={failure.kind === 'forbidden' ? 'Không có quyền xem chunk' : failure.kind === 'error' ? 'Không tải được kết quả M07' : 'Chunking & Embedding chưa bật'} code={failure.code} /><button type="button" className="dp-btn" onClick={() => void summaryQuery.refetch()}>Thử lại</button></section> : null}
      {summaryQuery.isPending ? <div className="en-skel" aria-hidden="true"><div className="dp-skeleton" style={{height: 84}} /><div className="dp-skeleton" style={{height: 200}} /><div className="dp-skeleton" style={{height: 420}} /></div> : null}

      {summary ? (
        <>
          <Kpis summary={summary} />
          {summary.documents === 0 ? <section className="en-card en-pad"><b>Chưa có chunk</b><span className="pr-muted">Chạy Chunking & Embedding ở Điều phối giai đoạn để có chunk set.</span><Link className="dp-btn dp-btn--sm" to="/pipeline/stages">Điều phối giai đoạn</Link></section> : null}

          <div className="ck-top">
            <section className="en-card" aria-label="Số chunk / tài liệu"><div className="en-card__head"><h2>Số chunk / tài liệu</h2><span>chunks_per_document</span></div>
              <div className="ck-hist"><div className="ck-hist__bars">{hist.map(bucket => <div key={bucket.label} className="ck-hist__col"><span>{fmt(bucket.n)}</span><span style={{height: `${Math.round(bucket.n / histMax * 120)}px`}} /></div>)}</div>
                <div className="ck-hist__axis">{hist.map(bucket => <span key={bucket.label}>{bucket.label}</span>)}</div>
                <span className="pr-muted">Trục dưới = số chunk của một tài liệu · cột = số tài liệu.</span></div></section>
            <div className="ck-sets">
              <SetCard title="A · Lexical BM25 — SPARSE_BM25" set={lexical} reason={summary.profiles?.lexical?.ready === false ? 'Chỉ mục lexical chưa dựng.' : 'Chưa dựng chỉ mục lexical; chạy M07 hoặc dựng chỉ mục.'}
                rows={[['set_kind', 'SPARSE_BM25'], ['vector_count', fmt(lexical?.vector_count)], ['terms', fmt(lexical?.terms)], ['sealed_at', dateText(lexical?.sealed_at)]]} />
              <SetCard title="B · Dense — DENSE_FLOAT32_L2" set={dense} reason={summary.profiles?.dense?.reason ?? 'Profile dense chưa sẵn sàng.'}
                rows={[['set_kind', 'DENSE_FLOAT32_L2'], ['dimension', dense ? fmt(dense.dimension) : summary.profiles?.dense?.dimension ? fmt(summary.profiles.dense.dimension) : '—'], ['vector_count', fmt(dense?.vector_count)], ['profile_fingerprint', dense?.profile_fingerprint ?? '—'], ['sealed_at', dateText(dense?.sealed_at)]]} />
            </div>
          </div>

          <div className="ck-browser">
            <aside className="en-card ck-docs" aria-label="Danh sách tài liệu">
              <label className="pr-search"><Icon name="search" size={14} /><input aria-label="Tìm tài liệu" placeholder="Tìm tài liệu theo tên…" value={docTyped}
                onChange={event => { const value = event.target.value; setDocTyped(value); clearTimeout(timer.current); timer.current = setTimeout(() => setDocQuery(value.trim()), 250); }} /></label>
              <div className="ck-docs__list">
                {docs.map(doc => (
                  <div key={doc.chunk_set_id} role="button" tabIndex={0} aria-pressed={doc.chunk_set_id === current?.chunk_set_id} className={`ck-doc${doc.chunk_set_id === current?.chunk_set_id ? ' is-on' : ''}`}
                    onClick={() => setPicked(doc.chunk_set_id)} onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); setPicked(doc.chunk_set_id); } }}>
                    <span className="ck-doc__name"><b title={doc.display_name}>{doc.display_name}</b><i>{doc.labels?.document_type ?? '—'}</i></span>
                    <span className="ck-doc__nums"><span><b>{doc.chunks}</b> chunk</span><span>{fmt(doc.tokens)} token</span><span>{doc.excluded} excl</span></span>
                  </div>
                ))}
                {docsQuery.isSuccess && docs.length === 0 ? <div className="ck-empty">Không có tài liệu khớp</div> : null}
              </div>
              <div className="en-foot">Hiển thị {docs.length} / {fmt(docsQuery.data?.total)} tài liệu{(docsQuery.data?.total ?? 0) > DOC_LIMIT ? ` (tối đa ${DOC_LIMIT})` : ''}</div>
            </aside>

            <section className="en-card ck-set-detail" aria-label="Chunk set">
              {current ? (
                <>
                  <div className="ck-sethead">
                    <div className="ck-sethead__top"><h2>{detail?.display_name ?? current.display_name}</h2><span className="pr-muted">chunk_set_id</span><IdChip value={current.chunk_set_id} /><span className="ck-mode">{detail?.input_mode ?? current.input_mode ?? '—'}</span></div>
                    <div className="ck-labels">{([['document_type', labels?.document_type ? [labels.document_type] : []], ['topics', labels?.topics ?? []], ['claims', labels?.claims ?? []], ['policies', labels?.policies ?? []]] as [string, string[]][]).filter(([, items]) => items.length).map(([key, items]) => <div key={key}><span>{key}</span>{items.map(item => <span key={item}>{item}</span>)}</div>)}</div>
                    <div className="ck-roles">{Object.entries(ROLE_GLYPH).map(([role, glyph]) => <span key={role}><span aria-hidden="true" className={`ck-role ck-role--${role.toLowerCase()}`}>{glyph}</span>{role}</span>)}</div>
                  </div>
                  {setQuery.isPending ? <div className="en-pad"><div className="dp-skeleton" style={{height: 160, width: '100%'}} /></div> : null}
                  {setQuery.error ? <div className="en-pad"><NotConfiguredState title="Không tải được chunk set" code={failureOf(setQuery.error)?.code ?? 'ERROR'} /></div> : null}
                  {detail ? (
                    <div className="ck-chunks">
                      {detail.chunks.map(chunk => <ChunkCard key={chunk.chunk_id} chunk={chunk} />)}
                      <div className="ck-excl"><div>Exclusions ({detail.exclusions.length})</div>
                        <div className="ck-excl__row ck-excl__row--head"><span>line_number</span><span>reason_code</span><span>character_count</span></div>
                        {detail.exclusions.map((item, index) => <div key={`${item.line_number}-${index}`} className="ck-excl__row"><span>{item.line_number}</span><span>{item.reason_code}</span><span>{item.character_count}</span></div>)}
                        {detail.exclusions.length === 0 ? <div className="ck-empty">Không có dòng bị loại</div> : null}
                      </div>
                    </div>
                  ) : null}
                </>
              ) : <div className="ck-empty">{docsQuery.isPending ? 'Đang tải…' : 'Chưa có chunk set nào'}</div>}
            </section>
          </div>

          <section className="en-card" aria-label="Tìm kiếm minh họa">
            <div className="ck-search">
              <div className="en-card__head" style={{padding: 0}}><h2>Tìm kiếm minh họa</h2><span>chỉ đọc · không hiển thị vector</span></div>
              <div className="ck-search__bar">
                <label className="pr-search ck-q"><Icon name="search" size={15} /><input aria-label="Câu truy vấn" placeholder="Nhập câu truy vấn, ví dụ: đổi trả lỗi nguồn điện" value={typed} onChange={event => setTyped(event.target.value)} onKeyDown={event => { if (event.key === 'Enter') run(); }} /></label>
                <div role="radiogroup" aria-label="Chế độ tìm" className="pr-seg-ctl">{MODES.map(item => (
                  <button key={item} type="button" role="radio" aria-checked={mode === item && available[item]} aria-disabled={!available[item]} className={mode === item && available[item] ? 'is-on' : undefined}
                    title={available[item] ? '' : 'Profile dense chưa sẵn sàng'} onClick={() => pickMode(item)}>{!available[item] ? <Icon name="lock" size={11} /> : null}{item}</button>
                ))}</div>
                <button type="button" className="dp-btn dp-btn--primary" disabled={!typed.trim()} onClick={run}><Icon name="search" size={14} />Tìm</button>
              </div>
              {searchReason ? <span className="ck-reason"><Icon name="tri" size={13} />{searchReason}</span> : null}
            </div>
            {searchQuery.isFetching ? <div role="status" aria-live="polite" className="ck-loading"><span><Icon name="refresh" size={15} className="dp-spin" />Đang tính điểm trên {fmt(summary.chunks)} chunk…</span>{[1, 2, 3].map(i => <div key={i} className="dp-skeleton" style={{height: 56}} />)}</div> : null}
            {searchQuery.error ? <div className="en-pad"><NotConfiguredState title="Không tìm kiếm được" code={failureOf(searchQuery.error)?.code ?? 'ERROR'} /></div> : null}
            {result && !searchQuery.isFetching ? (
              <div className="ck-results">
                <div className="ck-results__head"><span>{result.hits.length} kết quả · <code>{result.mode}</code></span>
                  {result.unknown_terms.length ? <><span className="ck-unknown">unknown_terms</span>{result.unknown_terms.map(term => <code key={term} title="Không có trong từ vựng của chỉ mục">{term}</code>)}</> : null}</div>
                {result.hits.map(hit => <SearchHitRow key={hit.chunk_id} hit={hit} mode={result.mode} max={maxima} />)}
                {result.hits.length === 0 ? <div className="ck-empty">Không có chunk nào khớp truy vấn</div> : null}
              </div>
            ) : null}
          </section>
        </>
      ) : null}
      {toast ? <div role="status" className="pr-toast"><Icon name="info" size={14} />{toast}<button type="button" className="dp-btn dp-btn--sm" onClick={() => setToast('')}>Đóng</button></div> : null}
    </div>
  );
}
