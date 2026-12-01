import {z} from 'zod';
import {apiGet, routes, type SessionIdentity} from '../../../shared/api';
import {cardSchema, type Card} from '../../../shared/api/entityCard';
import {blockLabel, conflictLabel, entityTypeLabel, formatValue, reasonLabel, relationLabel, roleLabel, zoneMeta} from '../../../shared/labels/entityLabels';

export {blockLabel, conflictLabel, entityTypeLabel, formatValue, reasonLabel, relationLabel, roleLabel, zoneMeta};

const nullable = z.string().nullable().optional();
const matched = z.looseObject({left_role: z.string(), right_role: z.string(), value: z.string()});

export {cardSchema, type Card};
const decision = z.looseObject({
  zone: z.string(), reason_codes: z.array(z.string()).default([]), score_bp: z.number().nullable().optional(),
  conflicts: z.array(z.looseObject({code: z.string(), severity: z.string().default('')})).default([]), matched: z.array(matched).default([]),
  blocks: z.array(z.string()).default([]), members: z.array(z.string()).optional(), other_card: cardSchema.optional(),
});
export type LinkDecision = z.infer<typeof decision>;
const member = z.looseObject({
  member_id: z.string(), entity_type: z.string(), source_display_name: nullable, asset_display_name: nullable,
  values: z.record(z.string(), z.string()).default({}), states: z.record(z.string(), z.string()).default({}), references: z.record(z.string(), z.array(z.string())).default({}),
  mention: z.looseObject({document_name: nullable, reading_order: z.number().nullable().optional(), text: nullable, value: nullable}).optional(),
});
export type Member = z.infer<typeof member>;

export const entityDetailSchema = cardSchema.extend({
  golden: z.array(z.looseObject({role: z.string(), canonical_path: nullable, value: nullable, selected_member: z.string().default(''), contributors: z.number().default(1), distinct_values: z.number().default(1), rule: nullable})).default([]),
  members: z.array(member).default([]),
  linking: z.array(decision).default([]),
  near_misses: z.array(decision).default([]),
  near_miss_total: z.number().default(0),
  relations: z.array(z.looseObject({type: z.string(), direction: z.string(), total: z.number().default(0), items: z.array(cardSchema).default([])})).default([]),
  reviews: z.array(z.looseObject({review_requirement_id: z.string(), reason_codes: z.array(z.string()).default([]), status: nullable, relation_type: nullable, candidate_kind: nullable, sides: z.array(z.looseObject({entity: cardSchema.nullable().optional()})).default([])})).default([]),
});
export type EntityDetail = z.infer<typeof entityDetailSchema>;

const artifact = z.looseObject({
  artifact_id: z.string(), kind: z.string().default(''), semantic_key: z.string().default(''), disposition: z.string().default(''), value: z.unknown().optional(),
  details: z.record(z.string(), z.string()).default({}), evidence_count: z.number().default(0), processors: z.array(z.string()).nullable().optional(), reason_codes: z.array(z.string()).default([]),
});
export type Artifact = z.infer<typeof artifact>;
const profileDocument = z.looseObject({
  asset_id: z.string(), document_name: z.string().default(''), document_type: artifact.nullable().optional(), topics: z.array(artifact).default([]), claims: z.array(artifact).default([]),
  summary: artifact.nullable().optional(), artifacts: z.number().default(0), accepted: z.number().default(0), review_required: z.number().default(0),
});
export type ProfileDocument = z.infer<typeof profileDocument>;
const mention = z.looseObject({
  asset_id: z.string(), identifier: nullable, line: z.number().nullable().optional(), text: nullable,
  via_entity: cardSchema.optional(), linked: z.array(cardSchema).optional(), direct: z.boolean().optional(),
});
export type Mention = z.infer<typeof mention>;
export const entityProfileSchema = z.looseObject({kind: z.string(), entity: cardSchema, facts: z.array(artifact).default([]), documents: z.array(profileDocument).default([]), related: z.array(z.looseObject({relation_type: z.string(), entity: cardSchema})).default([])});
export const documentProfileSchema = z.looseObject({kind: z.string(), document: profileDocument, mentions: z.array(mention).default([])});
export const searchSchema = z.looseObject({items: z.array(z.looseObject({kind: z.string(), id: z.string(), title: z.string().default(''), subtitle: nullable, entity_type: nullable})).default([]), explorer_ready: z.boolean().default(true)});
export type SearchHit = z.infer<typeof searchSchema>['items'][number];

const scopeOf = (session: SessionIdentity) => [session.organizationId, session.roles.join(',')] as const;
export const profileQueries = {
  entity: (session: SessionIdentity, id: string) => ({queryKey: ['outputs', 'profile', 'entity', id, ...scopeOf(session)], queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.entityExplorerEntity(id), {schema: entityDetailSchema, signal}), retry: 1}),
  entityProfile: (session: SessionIdentity, id: string) => ({queryKey: ['outputs', 'profile', 'entity-m06', id, ...scopeOf(session)], queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.entityProfile(id), {schema: entityProfileSchema, signal}), retry: 1}),
  document: (session: SessionIdentity, id: string) => ({queryKey: ['outputs', 'profile', 'document', id, ...scopeOf(session)], queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.documentProfile(id), {schema: documentProfileSchema, signal}), retry: 1}),
  search: (session: SessionIdentity, q: string) => ({queryKey: ['outputs', 'profile', 'search', q, ...scopeOf(session)], queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.profileSearch, {schema: searchSchema, query: {q}, signal}), enabled: q.trim().length > 0, staleTime: 15_000}),
};

// ---- helpers ------------------------------------------------------------------------------------
/** Scalar text of an M06 artifact value ({value: x} wrapper or a bare scalar). */
export function artifactText(item: Artifact | null | undefined): string {
  if (!item) return '';
  const value = item.value;
  if (value && typeof value === 'object') {
    const inner = (value as {value?: unknown}).value;
    return inner === undefined || inner === null ? '' : String(inner);
  }
  return value === null || value === undefined ? '' : String(value);
}
export const provenanceOf = (item: Artifact) => (item.processors?.length ? item.processors.join(' + ') : 'RULE');

export interface EgoNode {id: string; title: string; type: string; direction: 'IN' | 'OUT'; label: string; x: number; y: number}
export const EGO = {width: 520, height: 300, cx: 260, cy: 150, inX: 70, outX: 450, limit: 4};
/** Entities pointing at this one on the left, entities it points at on the right. */
export function egoNodes(entity: EntityDetail): EgoNode[] {
  const pick = (direction: 'IN' | 'OUT') => entity.relations.filter(group => group.direction === direction).flatMap(group => group.items.map(item => ({item, group}))).slice(0, EGO.limit);
  const layout = (list: ReturnType<typeof pick>, direction: 'IN' | 'OUT', x: number): EgoNode[] => list.map(({item, group}, index) => ({
    id: item.entity_id, title: item.title, type: item.entity_type, direction, label: relationLabel(group.type, group.direction as 'IN' | 'OUT'), x, y: list.length === 1 ? EGO.cy : 40 + (index * (EGO.height - 80)) / (list.length - 1),
  }));
  return [...layout(pick('IN'), 'IN', EGO.inX), ...layout(pick('OUT'), 'OUT', EGO.outX)];
}

export function groupHits(hits: readonly SearchHit[]): {label: string; items: SearchHit[]}[] {
  const entities = hits.filter(hit => hit.kind === 'ENTITY');
  const documents = hits.filter(hit => hit.kind === 'DOCUMENT');
  return [{label: 'Entities', items: entities}, {label: 'Document', items: documents}].filter(group => group.items.length > 0);
}
export const hitPath = (hit: SearchHit) => (hit.kind === 'DOCUMENT' ? `/outputs/documents/${encodeURIComponent(hit.id)}` : `/outputs/entities/${encodeURIComponent(hit.id)}`);

export const DISPOSITION_LABEL: Record<string, string> = {ACCEPTED: 'Accepted', REVIEW_REQUIRED: 'Needs review', REJECTED: 'Rejected'};
/** M06 marks a reviewed result with HUMAN_REVIEW_ACCEPTED / HUMAN_REVIEW_REJECTED. */
export const decidedByPerson = (item: Artifact) => item.reason_codes.some(code => code.startsWith('HUMAN_REVIEW'));
/** Who settled it: a person, the machine, or nobody yet. */
export function statusOf(item: Artifact): {label: string; tone: 'human' | 'ACCEPTED' | 'REVIEW_REQUIRED' | 'REJECTED' | 'other'} {
  const person = decidedByPerson(item);
  if (item.disposition === 'ACCEPTED') return person ? {label: 'Accepted by reviewer', tone: 'human'} : {label: 'Accepted by model', tone: 'ACCEPTED'};
  if (item.disposition === 'REJECTED') return {label: person ? 'Rejected by reviewer' : 'Excluded', tone: 'REJECTED'};
  if (item.disposition === 'REVIEW_REQUIRED') return {label: 'Pending review', tone: 'REVIEW_REQUIRED'};
  return {label: item.disposition || '—', tone: 'other'};
}
