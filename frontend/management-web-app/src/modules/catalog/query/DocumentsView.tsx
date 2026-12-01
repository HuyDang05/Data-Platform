import {useState} from 'react';
import {Icon} from '../../../shared/ui/Icon';
import {highlight, snippet, type DocumentGroup, type DocumentHit, type Segment} from './answer.model';
import {CodeChip, type AnswerActions} from './DossierView';
import {PROVIDER_LABEL} from './OriginLine';
import {originKey, useOrigins} from './useOrigins';

const Marked = ({segments}: {segments: Segment[]}) => <>{segments.map((part, i) => (part.hit ? <mark key={i}>{part.text}</mark> : <span key={i}>{part.text}</span>))}</>;
const fmt = (value: number, digits: number) => new Intl.NumberFormat('en-GB', {maximumFractionDigits: digits, minimumFractionDigits: digits}).format(value);

/** How this passage was ranked, in the words of the mode that ranked it. */
function Ranking({hit, mode}: {hit: DocumentHit; mode: string}) {
  const bar = <span className="kq-meter" role="img" aria-label={`Relevance ${Math.round(hit.relevance * 100)}% of top result`}><span style={{width: `${Math.max(6, hit.relevance * 100)}%`}} /></span>;
  if (mode === 'LEXICAL' && hit.lexical) return <div className="kq-rank">{bar}<span>Keyword score (BM25) <b>{fmt(hit.lexical.score, 2)}</b></span></div>;
  if (mode === 'DENSE' && hit.dense) return <div className="kq-rank">{bar}<span>Semantic similarity <b>{fmt(hit.dense.score, 3)}</b></span></div>;
  return (
    <div className="kq-rank">{bar}
      <span className="kq-fuse" title="RRF: reciprocal rank fusion of both rankings">
        {hit.lexical ? <i>Keyword <b>#{hit.lexical.rank}</b></i> : <i className="is-off">Keyword —</i>}
        <span>+</span>
        {hit.dense ? <i>Semantic <b>#{hit.dense.rank}</b></i> : <i className="is-off">Semantic —</i>}
        <span>→</span><i className="is-out">Fused rank <b>#{hit.fused?.rank ?? hit.rank}</b></i>
      </span>
    </div>
  );
}

function Hit({hit, mode, terms, actions}: {hit: DocumentHit; mode: string; terms: string[]; actions: AnswerActions}) {
  const [full, setFull] = useState(false);
  const cut = snippet(hit.text, terms);
  const shown = full ? hit.text : cut.text;
  const openable = hit.codes.filter(code => code.kind), others = hit.codes.filter(code => !code.kind);
  return (
    <div className="kq-hit">
      <Ranking hit={hit} mode={mode} />
      <p className="kq-hit__text"><Marked segments={highlight(shown, mode === 'DENSE' ? [] : terms)} />{full && hit.truncated ? ' …' : ''}</p>
      <div className="kq-hit__foot">
        {cut.cut || hit.truncated ? <button type="button" className="kq-link" aria-expanded={full} onClick={() => setFull(value => !value)}>{full ? 'Collapse' : 'Show full chunk'}</button> : null}
        <button type="button" className="kq-ref" title="View raw result and citation" onClick={() => actions.reveal(hit.index)}>#{hit.index + 1}</button>
        {hit.pageUnknown ? <span className="kq-hit__note" title="SOURCE_PAGE_LOCATOR_UNAVAILABLE">page number in source file not located</span> : null}
      </div>
      {hit.codes.length ? (
        <div className="kq-hit__codes">
          <span>Mentions</span>
          {openable.map(code => <CodeChip key={code.code} code={code} onOpen={actions.explore} />)}
          {others.map(code => <CodeChip key={code.code} code={code} />)}
        </div>
      ) : null}
    </div>
  );
}

/** Ranked passages grouped by document; each document named by its source file when lineage allows. */
export function DocumentsView({groups, mode, terms, actions}: {groups: DocumentGroup[]; mode: string; terms: string[]; actions: AnswerActions}) {
  const origins = useOrigins(groups.map(group => group.artifact).filter((item): item is NonNullable<typeof item> => !!item));
  return (
    <div className="kq-docs">
      {mode !== 'DENSE' && terms.length ? <p className="kq-docs__terms">Matched keywords: {terms.map(term => <mark key={term}>{term}</mark>)}</p> : null}
      {groups.map((group, position) => {
        const origin = group.artifact ? origins.get(originKey(group.artifact)) : undefined;
        const file = origin?.source?.title;
        return (
          <article key={group.documentId} className="kq-doc" aria-label={file ?? group.typeLabel}>
            <header>
              <span className="kq-doc__rank">{position + 1}</span>
              <span className="kq-doc__ic"><Icon name="file" size={16} /></span>
              <span className="kq-doc__t">
                <b title={file ?? undefined}>{file ?? group.typeLabel}</b>
                <i>
                  {file ? <span className="kq-pill">{group.typeLabel}</span> : null}
                  {origin?.source ? <span>{PROVIDER_LABEL[origin.source.provider ?? ''] ?? 'Source'}{origin.source.detail ? ` · ${origin.source.detail}` : ''}</span> : null}
                  {origin?.state === 'loading' ? <span>resolving file name…</span> : null}
                  {origin?.manifest ? <span>manifest v{origin.manifest.version}</span> : null}
                  {group.hits.length > 1 ? <span>{group.hits.length} matching chunks</span> : null}
                </i>
              </span>
              <span className="kq-doc__src">{actions.sourceName(group.hits[0]?.scopeKey)}</span>
            </header>
            {group.hits.map(hit => <Hit key={hit.index} hit={hit} mode={mode} terms={terms} actions={actions} />)}
          </article>
        );
      })}
    </div>
  );
}
