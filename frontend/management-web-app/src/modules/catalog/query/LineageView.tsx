import {Icon} from '../../../shared/ui/Icon';
import type {Dossier, TrailGroup} from './answer.model';
import {DossierView, type AnswerActions} from './DossierView';
import {LIFECYCLE_LABEL, PRODUCER_LABEL, PROVIDER_LABEL} from './OriginLine';
import {originKey, useOrigins, type ArtifactRef, type Origin} from './useOrigins';

type StepState = 'ok' | 'warn' | 'wait' | 'off';
interface Step {key: string; layer: string; title: string; detail: string | null; state: StepState}
const STATE_ICON: Record<StepState, 'check' | 'tri' | 'refresh' | 'minus'> = {ok: 'check', warn: 'tri', wait: 'refresh', off: 'minus'};
const COMPLETENESS: Record<string, string> = {COMPLETE: 'complete, nothing pending review', PARTIAL: 'some entries pending review (PARTIAL)'};

function steps(trail: TrailGroup, origin: Origin | undefined, sourceName: string): Step[] {
  const loading = !origin || origin.state === 'loading';
  const known = origin?.state === 'ok';
  const pending: StepState = loading ? 'wait' : 'off';
  return [
    {
      key: 'source', layer: 'Source', state: known && origin.source ? (origin.source.verified ? 'ok' : 'warn') : pending,
      title: known && origin.source ? origin.source.title ?? origin.source.assetId.slice(0, 12) : sourceName,
      detail: known && origin.source ? `${PROVIDER_LABEL[origin.source.provider ?? ''] ?? 'Source'} · ${sourceName}` : loading ? 'tracing…' : 'cannot read lineage chain (insufficient permission)',
    },
    {
      key: 'producer', layer: 'Processing', state: known && origin.producer ? 'ok' : pending,
      title: known && origin.producer ? PRODUCER_LABEL[origin.producer] ?? origin.producer : 'Processing artifact',
      detail: known && origin.supportVerified ? `${origin.supportVerified} supporting evidence` : null,
    },
    {
      key: 'manifest', layer: 'Quality', state: known && origin.manifest ? (origin.manifest.verified ? (origin.manifest.completeness === 'PARTIAL' ? 'warn' : 'ok') : 'warn') : pending,
      title: known && origin.manifest ? `Version ${origin.manifest.version ?? '?'} ${LIFECYCLE_LABEL[origin.manifest.lifecycle ?? ''] ?? ''}`.trim() : 'Manifest',
      detail: known && origin.manifest?.completeness ? COMPLETENESS[origin.manifest.completeness] ?? origin.manifest.completeness : null,
    },
    {key: 'store', layer: 'Knowledge store', state: 'ok', title: trail.storeLabel, detail: null},
    {
      key: 'answer', layer: 'Answer', state: trail.missing || trail.partial ? 'warn' : 'ok',
      title: `${trail.results.length} values`, detail: `${trail.complete}/${trail.results.length} fully traced`,
    },
  ];
}

/** Provenance first: each group of answered values with its verified chain back to Layer 1. */
export function LineageView({trails, dossier, artifacts, actions, sourceOf}: {
  trails: TrailGroup[]; dossier: Dossier | null; artifacts: readonly ArtifactRef[]; actions: AnswerActions; sourceOf: (trail: TrailGroup) => string;
}) {
  const origins = useOrigins(trails.map(trail => trail.artifact));
  return (
    <div className="kq-lin">
      <p className="kq-lin__intro">Each chain reads left to right: data flows from the source, through processing and quality review, into the knowledge store and becomes an answer. A <Icon name="check" size={11} /> marks a link verified by the lineage catalog.</p>
      {trails.map(trail => {
        const origin = origins.get(originKey(trail.artifact));
        return (
          <article key={originKey(trail.artifact)} className="kq-trail" aria-label={trail.label}>
            <header>
              <b>{trail.label}</b>
              <span className={trail.missing || trail.partial ? 'is-warn' : 'is-ok'}>{trail.complete}/{trail.results.length} complete</span>
              <span style={{flex: 1}} />
              <button type="button" className="kq-ref" title="View raw results for this chain" onClick={() => actions.reveal(trail.results[0]!)}>#{trail.results[0]! + 1}{trail.results.length > 1 ? `…#${trail.results[trail.results.length - 1]! + 1}` : ''}</button>
            </header>
            <ol className="kq-chain">
              {steps(trail, origin, sourceOf(trail)).map(step => (
                <li key={step.key} className={`kq-chain__step is-${step.state}`}>
                  <span className="kq-chain__layer">{step.layer}</span>
                  <span className="kq-chain__title"><Icon name={STATE_ICON[step.state]} size={12} />{step.title}</span>
                  {step.detail ? <span className="kq-chain__detail">{step.detail}</span> : null}
                </li>
              ))}
            </ol>
          </article>
        );
      })}
      {dossier ? (
        <details className="kq-rel__dos">
          <summary>Traced content: {dossier.typeLabel.toLowerCase()} {dossier.title}</summary>
          <DossierView dossier={dossier} actions={actions} artifacts={artifacts} compact />
        </details>
      ) : null}
    </div>
  );
}
