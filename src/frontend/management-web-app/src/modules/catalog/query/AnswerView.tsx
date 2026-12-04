import {useState} from 'react';
import {Icon} from '../../../shared/ui/Icon';
import {
  buildDossier, documentHits, KIND_OF_TYPE, lineageCounts, lineageTrails, presentationOf, PRESENTATION, queryTerms, relationsOf, TEXT_MODE, type Kind,
} from './answer.model';
import {AuditPanel, type AuditTab} from './AuditPanel';
import {DocumentsView} from './DocumentsView';
import {DossierView, type AnswerActions} from './DossierView';
import {LineageView} from './LineageView';
import {RelationsView} from './RelationsView';
import {STATUS_NOTE, type KnowledgeResponse} from './query.model';
import {shortLabels, sourceCoverage, warningText} from './resultView';
import type {ArtifactRef} from './useOrigins';

const STATUS_VI: Record<string, string> = {ANSWERED: 'Answered', PARTIAL: 'Partially answered', NO_MATCH: 'Not found', INSUFFICIENT_EVIDENCE: 'Insufficient evidence', NEEDS_DISAMBIGUATION: 'Needs clarification'};
const STATUS_TONE: Record<string, string> = {ANSWERED: 'success', PARTIAL: 'warning', NO_MATCH: 'neutral', INSUFFICIENT_EVIDENCE: 'review', NEEDS_DISAMBIGUATION: 'review'};
const CODE = /^QH-(CUST|ORD|TKT)-[A-Z0-9-]*\d$/;
const TEXT_INDEX = 'L4_TEXT_INDEX_UNAVAILABLE_FOR_SCOPE';
const KIND_OF_PREFIX: Record<string, Kind> = {CUST: 'CUSTOMER', ORD: 'ORDER', TKT: 'TICKET'};

export interface AnswerProps {
  response: KnowledgeResponse; mode: string; asked: string; kind?: string; ms: number; purpose: string;
  sourceName: (scopeKey: string | undefined) => string;
  actions: Omit<AnswerActions, 'reveal' | 'sourceName'>;
}

/** The governed answer, shaped by the mode that produced it, with its audit trail folded below. */
export function AnswerView({response, mode, asked, kind, ms, purpose, sourceName, actions: base}: AnswerProps) {
  const [auditOpen, setAuditOpen] = useState(false);
  const [tab, setTab] = useState<AuditTab>('res');
  const [highlighted, setHighlighted] = useState<number | null>(null);
  const reveal = (index: number) => { setTab('res'); setHighlighted(index); setAuditOpen(true); };
  const actions: AnswerActions = {...base, reveal, sourceName};
  const presentation = presentationOf(mode, response);
  const identity = presentation === 'documents' ? {...PRESENTATION.documents, ...(TEXT_MODE[mode] ?? {})} : PRESENTATION[presentation];
  const labels = shortLabels(response);
  const hasFacts = response.results.some(result => result.result_type === 'FACT');
  const dossier = hasFacts ? buildDossier(response, kind) : null;
  const byEvidence = new Map(response.evidence.map(item => [item.evidence_id, item]));
  // Artifacts of the curated source records behind the dossier (its origin lines).
  const recordArtifacts: ArtifactRef[] = [...new Map(response.results.filter(result => String(result.payload.predicate ?? '').startsWith('/'))
    .flatMap(result => result.evidence_ids.map(id => byEvidence.get(id)).filter(item => item?.kind === 'CURATED'))
    .map(item => [`${item!.artifact_id}@${item!.artifact_version}`, {id: item!.artifact_id, version: item!.artifact_version}])).values()];
  const relations = presentation === 'graph' ? relationsOf(response) : null;
  const groups = presentation === 'documents' ? documentHits(response, mode) : [];
  const trails = presentation === 'lineage' ? lineageTrails(response) : [];
  const counts = lineageCounts(response, presentation === 'graph' ? 'PATH' : presentation === 'documents' ? 'CHUNK' : undefined);
  const lineageChip = presentation === 'documents' ? `${counts.toFile}/${counts.total} chunks traced to the source file${counts.toFile > counts.complete ? ' (no page number)' : ''}`
    : presentation === 'graph' ? `${counts.complete}/${counts.total} relations backed by source evidence` : `${counts.complete}/${counts.total} traced to origin`;
  const lineageOk = (presentation === 'documents' ? counts.toFile : counts.complete) === counts.total;
  const terms = queryTerms(asked);
  const coverage = sourceCoverage(response);
  const quiet = coverage.searched.filter(key => !coverage.answered.includes(key));
  const masked = new Set(response.masked_fields.map(pointer => /^\/results\/(\d+)\//.exec(pointer)?.[1]).filter(Boolean)).size;
  const hitCount = groups.reduce((total, group) => total + group.hits.length, 0);
  const sentence = presentation === 'dossier' ? dossier?.sentence
    : presentation === 'graph' ? relations?.sentence || dossier?.sentence
    : presentation === 'documents' ? `${hitCount} ${hitCount === 1 ? 'chunk' : 'chunks'} in ${groups.length} ${groups.length === 1 ? 'document' : 'documents'} best matching “${asked}”, ranked by ${mode === 'LEXICAL' ? 'keyword overlap' : mode === 'DENSE' ? 'semantic similarity' : 'keywords and meaning'}.`
    : presentation === 'lineage' ? `${counts.complete}/${counts.total} values in this answer trace end-to-end to the source, via ${trails.length} verified artifacts.${dossier ? ` Content: ${dossier.typeLabel.toLowerCase()} ${dossier.title}.` : ''}`
    : null;
  const code = CODE.exec(asked.split(' · ').pop()?.trim() ?? '');
  const subjectKind: Kind | null = (kind && KIND_OF_TYPE[kind]) || (code ? KIND_OF_PREFIX[code[1]!]! : null);
  const subjectCode = asked.split(' · ').pop()?.trim() ?? asked;
  const tone = STATUS_TONE[response.status] ?? 'neutral';
  // The only gap of a text search over a record source: explained once, specifically.
  const textOnlyGap = response.status === 'PARTIAL' && response.warnings.length > 0 && response.warnings.every(code => code === TEXT_INDEX);

  return (
    <div className={`kq-ans kq-ans--${identity.tone}`}>
      <header className="kq-ans__head">
        <div className="kq-ans__bar">
          <span className="kq-ans__mode"><Icon name={identity.icon} size={15} />{identity.title}<i>{mode}</i></span>
          <span className={`kq-status kq-status--${tone}`} title={`status: ${response.status}`}>{STATUS_VI[response.status] ?? response.status}</span>
          <span style={{flex: 1}} />
          <span className="kq-ans__ms">{ms} ms</span>
        </div>
        <p className="kq-ans__ask">{asked}</p>
        {sentence ? <p className="kq-ans__lead">{sentence}</p> : null}
        {identity.what ? <p className="kq-ans__what">{identity.what}</p> : null}
        <ul className="kq-trust" aria-label="Confidence">
          {response.policy_decision ? <li><Icon name="shield" size={12} />Policy v{response.policy_decision.policy_version} allowed · {purpose || '—'}</li> : null}
          {counts.total ? <li className={lineageOk ? 'is-ok' : undefined}><Icon name="branch" size={12} />{lineageChip}</li> : null}
          {masked ? <li><Icon name="lock" size={12} />Personal data masked in {masked} {masked === 1 ? 'result' : 'results'}</li> : null}
          <li title={coverage.searched.map(sourceName).join(', ')}><Icon name="db" size={12} />{coverage.answered.length ? `From ${coverage.answered.map(sourceName).join(', ')}` : 'No source returned results'}{quiet.length ? ` · ${quiet.length} other sources returned nothing` : ''}</li>
        </ul>
        {response.status !== 'ANSWERED' && STATUS_NOTE[response.status] && presentation !== 'empty' && !textOnlyGap ? <p className="kq-note"><Icon name="info" size={14} /><span>{STATUS_NOTE[response.status]}</span></p> : null}
        {response.warnings.filter(code => presentation !== 'empty' || !code.startsWith('L4_IDENTITY')).map(code => (
          <p key={code} className={`kq-note${code === TEXT_INDEX ? '' : ' kq-note--warning'}`}><Icon name={code === TEXT_INDEX ? 'info' : 'tri'} size={14} />
            <span>{code === TEXT_INDEX && quiet.length ? `${quiet.map(sourceName).join(', ')} is a record source (key lookup), with no text index — search only runs on ${coverage.answered.map(sourceName).join(', ') || 'document sources'}. Hence the status is “partially answered”.` : warningText(code)} <code>{code}</code></span></p>
        ))}
      </header>

      {presentation === 'empty' ? (
        <div className="kq-none">
          <Icon name="search" size={26} />
          <b>{response.status === 'NEEDS_DISAMBIGUATION' ? 'Clarify the subject' : `Nothing found for “${asked}”`}</b>
          <p>{response.warnings.map(warningText)[0] ?? STATUS_NOTE[response.status] ?? 'Knowledge query returned no results.'}</p>
          <div className="kq-none__act">
            {mode !== 'HYBRID' ? <button type="button" className="dp-btn dp-btn--sm" onClick={() => base.switchMode('HYBRID', subjectKind, subjectCode)}><Icon name="file" size={13} />Search “{subjectCode}” in documents</button> : null}
            {subjectKind && mode !== 'STRUCTURED' ? <button type="button" className="dp-btn dp-btn--sm" onClick={() => base.explore(subjectKind, subjectCode)}><Icon name="user" size={13} />Look up profile by key</button> : null}
          </div>
        </div>
      ) : null}
      {presentation === 'dossier' && dossier ? <DossierView dossier={dossier} actions={actions} artifacts={recordArtifacts} /> : null}
      {presentation === 'graph' && relations ? <RelationsView anchor={relations.anchor} groups={relations.groups} dossier={dossier} artifacts={recordArtifacts} actions={actions} /> : null}
      {presentation === 'documents' ? <DocumentsView groups={groups} mode={mode} terms={terms} actions={actions} /> : null}
      {presentation === 'lineage' ? (
        <LineageView trails={trails} dossier={dossier} artifacts={recordArtifacts} actions={actions}
          sourceOf={trail => sourceName(response.results[trail.results[0]!]?.scope_key)} />
      ) : null}

      {response.results.length || response.evidence.length ? (
        <AuditPanel response={response} labels={labels} open={auditOpen} onOpen={setAuditOpen} tab={tab} onTab={setTab}
          highlighted={highlighted} onHighlight={setHighlighted} purpose={purpose} sourceName={sourceName} />
      ) : null}
    </div>
  );
}
