import {Icon} from '../../../shared/ui/Icon';
import type {Origin} from './useOrigins';

export const PROVIDER_LABEL: Record<string, string> = {'mongodb-metadata': 'MongoDB', 'google-drive-metadata': 'Google Drive', 'postgresql-metadata': 'PostgreSQL'};
export const PRODUCER_LABEL: Record<string, string> = {
  'L2-M04': 'Normalization', 'L2-M05': 'Entity resolution', 'L2-M06': 'Semantic enrichment', 'L2-M07': 'Chunking', 'L2-M03': 'Document extraction',
};
export const LIFECYCLE_LABEL: Record<string, string> = {PUBLISHED: 'published', SUPERSEDED: 'superseded', REVOKED: 'revoked'};

/** One line: "MongoDB · channel_customers → Chuẩn hóa bản ghi · M04 → Manifest M08 v1 đã phát hành". */
export function OriginLine({origin}: {origin: Origin | undefined}) {
  if (!origin || origin.state === 'unavailable') return null;
  if (origin.state === 'loading') return <p className="kq-origin is-loading"><Icon name="refresh" size={12} />Tracing origin…</p>;
  return (
    <p className="kq-origin">
      <Icon name="branch" size={12} /><span>Origin</span>
      {origin.source ? <b title={origin.source.assetId}>{PROVIDER_LABEL[origin.source.provider ?? ''] ?? origin.source.provider ?? 'Source'} · {origin.source.title ?? origin.source.assetId.slice(0, 10)}</b> : null}
      {origin.producer ? <><i>→</i><span>{PRODUCER_LABEL[origin.producer] ?? origin.producer}</span></> : null}
      {origin.manifest ? <><i>→</i><span>Manifest v{origin.manifest.version ?? '?'} {LIFECYCLE_LABEL[origin.manifest.lifecycle ?? ''] ?? ''}</span></> : null}
      {origin.source?.verified && origin.manifest?.verified ? <span className="kq-origin__ok"><Icon name="check" size={11} />verified</span> : null}
    </p>
  );
}
