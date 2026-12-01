import {useEffect, useRef, useState} from 'react';
import {Icon} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {locatorText, type KnowledgeResponse} from './query.model';
import {CLAIM_LABEL, EVIDENCE_KIND, LINEAGE_LABEL, maskLabel, summary, type shortLabels} from './resultView';

export type AuditTab = 'res' | 'ev' | 'cit' | 'json';

/**
 * Everything behind the answer, for an auditor: the numbered raw results, the sealed evidence,
 * citations, policy/snapshot identifiers and the JSON. Closed by default; `#n` links open it.
 */
export function AuditPanel({response, labels, open, onOpen, tab, onTab, highlighted, onHighlight, purpose, sourceName}: {
  response: KnowledgeResponse; labels: ReturnType<typeof shortLabels>; open: boolean; onOpen: (open: boolean) => void; tab: AuditTab; onTab: (tab: AuditTab) => void;
  highlighted: number | null; onHighlight: (index: number | null) => void; purpose: string; sourceName: (scopeKey: string | undefined) => string;
}) {
  const [hl, setHl] = useState('');
  const [expanded, setExpanded] = useState<number | null>(null);
  const ref = useRef<HTMLDetailsElement>(null);
  const view = summary(response);
  useEffect(() => {
    if (!open || highlighted === null) return;
    ref.current?.scrollIntoView?.({block: 'start', behavior: 'smooth'});
    document.querySelector('.kq-fact.is-hl')?.scrollIntoView?.({block: 'center', behavior: 'smooth'});
  }, [open, highlighted, tab]);
  const jump = (id: string, target: AuditTab) => { setHl(id); onTab(target); };
  const tabs: {key: AuditTab; label: string; n: string | number}[] = [
    {key: 'res', label: 'Raw results', n: response.results.length}, {key: 'ev', label: 'Evidence', n: response.evidence.length},
    {key: 'cit', label: 'Citations', n: response.citations.length}, {key: 'json', label: 'Raw JSON', n: '{ }'},
  ];
  const rows = view.groups.flatMap(group => group.rows.map(row => ({row, group}))).sort((a, b) => a.row.index - b.row.index);
  return (
    <details ref={ref} className="kq-audit" open={open} onToggle={event => onOpen((event.currentTarget as HTMLDetailsElement).open)}>
      <summary>
        <Icon name="shield" size={14} /><b>Verification & raw data</b>
        <span>{response.results.length} results · {response.evidence.length} sealed evidence · {response.citations.length} citations</span>
      </summary>
      {open ? (
        <div className="kq-audit__body">
          <div className="kq-audit__ids">
            {response.policy_decision ? <span><Icon name="shield" size={12} />Policy <b>{response.policy_decision.policy_id}</b> v{response.policy_decision.policy_version} · purpose <b>{purpose || '—'}</b></span> : null}
            {response.snapshot_bindings.map(binding => <span key={binding.scope_key}><Icon name="db" size={12} /><b>{sourceName(binding.scope_key)}</b> · version {binding.manifest_version}</span>)}
            {response.correlation_id ? <span>Request ID <IdChip value={response.correlation_id} /></span> : null}
          </div>
          <div role="tablist" aria-label="Verification" className="qr-tabs">{tabs.map(item => <button key={item.key} type="button" role="tab" aria-selected={tab === item.key} className={tab === item.key ? 'is-on' : undefined} onClick={() => onTab(item.key)}>{item.label}<span>{item.n}</span></button>)}</div>
          {tab === 'res' ? (
            <div role="tabpanel" className="kq-group">
              {rows.map(({row, group}) => {
                const payload = row.result.payload;
                const lineage = LINEAGE_LABEL[String(payload.lineage_completeness ?? '')];
                const isOpen = expanded === row.index;
                return (
                  <div key={row.index} className={`kq-fact${highlighted === row.index ? ' is-hl' : ''}`}>
                    <span className="kq-fact__n">#{row.index + 1}</span>
                    <span className="kq-fact__l" title={group.title}>{row.label}</span>
                    <span className="kq-fact__v">{row.masked.length ? <span className="kq-lock" title={`Masked: ${maskLabel(row.masked)}`}><Icon name="lock" size={11} />masked</span> : null}{row.value}</span>
                    <span className="kq-fact__e">{row.result.evidence_ids.map(id => <button key={id} type="button" title={`Evidence ${labels.evidence.get(id) ?? id}`} className={hl === id ? 'is-on' : undefined} onClick={() => jump(id, 'ev')}>{labels.evidence.get(id) ?? '?'}</button>)}
                      {row.result.citation_ids.slice(0, 3).map(id => <button key={id} type="button" className={hl === id ? 'is-on' : undefined} onClick={() => jump(id, 'cit')}>{labels.citations.get(id) ?? '?'}</button>)}
                      {row.result.citation_ids.length > 3 ? <i>+{row.result.citation_ids.length - 3}</i> : null}</span>
                    <button type="button" className="kq-fact__more" aria-expanded={isOpen} aria-label={`Technical details for result #${row.index + 1}`} onClick={() => setExpanded(isOpen ? null : row.index)}><Icon name="chevDown" size={13} /></button>
                    {isOpen ? (
                      <div className="kq-fact__tech">
                        <div><span>Kind</span><span>{CLAIM_LABEL[String(payload.claim_kind ?? '')] ?? String(payload.claim_kind ?? row.result.result_type)} <code>{String(payload.claim_kind ?? row.result.result_type)}</code></span></div>
                        {lineage ? <div><span>Origin</span><span>{lineage.text}{Array.isArray(payload.gap_codes) && payload.gap_codes.length ? <code> {payload.gap_codes.join(', ')}</code> : null}</span></div> : null}
                        <pre className="kq-pre">{JSON.stringify(row.result, null, 2)}</pre>
                      </div>
                    ) : null}
                  </div>
                );
              })}
              {response.next_cursor ? <p className="kq-audit__more">More results available.</p> : null}
            </div>
          ) : null}
          {tab === 'ev' ? (
            <div role="tabpanel" className="kq-table"><p className="kq-table__note">Each evidence item is a sealed artifact in the knowledge store (verifiable by version + checksum). “Used by” lists the result numbers that rely on it.</p>
              <div className="kq-tr kq-tr--h"><span>Key</span><span>Kind</span><span>Used by</span><span>Artifact</span><span>Ver</span><span>Checksum</span></div>
              {response.evidence.map(item => (
                <div key={item.evidence_id} className={`kq-tr${hl === item.evidence_id ? ' is-hl' : ''}`}>
                  <span title={item.evidence_id}><b>{labels.evidence.get(item.evidence_id)}</b></span>
                  <span>{EVIDENCE_KIND[item.kind] ?? item.kind}</span>
                  <span className="kq-used">{(labels.usedBy.get(item.evidence_id) ?? []).slice(0, 8).map(n => <button key={n} type="button" onClick={() => { onHighlight(n - 1); onTab('res'); }}>#{n}</button>)}{(labels.usedBy.get(item.evidence_id) ?? []).length > 8 ? <i>+{(labels.usedBy.get(item.evidence_id) ?? []).length - 8}</i> : null}</span>
                  <IdChip value={item.artifact_id} /><span>v{item.artifact_version}</span><IdChip value={item.artifact_checksum} />
                </div>
              ))}
              {response.evidence.length === 0 ? <div className="en-pad"><span className="pr-muted">No evidence.</span></div> : null}</div>
          ) : null}
          {tab === 'cit' ? (
            <div role="tabpanel" className="kq-table">
              {response.citations.map(item => <div key={item.citation_id} className={`kq-tr kq-tr--cit${hl === item.citation_id ? ' is-hl' : ''}`}><span title={item.citation_id}><b>{labels.citations.get(item.citation_id)}</b></span><span>{item.locator_type}</span><span>{locatorText(item.locator_type, item.locator)}</span><span className="pr-muted">{labels.evidence.get(item.evidence_id) ?? '—'}</span></div>)}
              {response.citations.length === 0 ? <div className="en-pad"><span className="pr-muted">No citations — this answer comes from structured records, not text chunks.</span></div> : null}</div>
          ) : null}
          {tab === 'json' ? <pre role="tabpanel" className="kq-pre">{JSON.stringify(response, null, 2)}</pre> : null}
        </div>
      ) : null}
    </details>
  );
}
