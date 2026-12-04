import {z} from 'zod';
import {apiGet, routes, type SessionIdentity} from '../api';
import {POLL, POLLING_DEFAULTS} from '../api/polling';

/** `GET /connectors` as published by Layer 1 (objects stay loose: new fields never break the page). */
export const connectorSchema = z.looseObject({
  key: z.string(),
  name_en: z.string(),
  name_vi: z.string().nullable().optional(),
  provider: z.string(),
  project_scope: z.string(),
  runtime_status: z.string(),
  native_category: z.string(),
  native_capabilities: z.array(z.string()),
  accepted_data_kinds: z.array(z.string()),
  adapter_available: z.boolean(),
  config_schema_version: z.string().nullable().optional(),
  documentation_summary: z.string().optional(),
  allowed_actions: z.array(z.string()),
  disabled_reason: z.string().nullable().optional(),
});
export type Connector = z.infer<typeof connectorSchema>;

export const connectorPageSchema = z.looseObject({items: z.array(connectorSchema)});

export const sourceRowSchema = z.looseObject({
  source_id: z.string(),
  display_name: z.string(),
  connector_key: z.string(),
  lifecycle: z.string(),
});
export const sourceRowsSchema = z.looseObject({items: z.array(sourceRowSchema)});
export type SourceRow = z.infer<typeof sourceRowSchema>;

const scopeOf = (session: SessionIdentity) => [session.organizationId, session.roles.join(',')] as const;

export const connectorQueries = {
  list: (session: SessionIdentity) => ({
    queryKey: ['connectors', ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.connectors, {schema: connectorPageSchema, signal}),
    refetchInterval: POLL.static,
    ...POLLING_DEFAULTS,
  }),
  sources: (session: SessionIdentity) => ({
    queryKey: ['sources', 'for-connectors', ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.sources, {schema: sourceRowsSchema, signal}),
    refetchInterval: POLL.static,
    ...POLLING_DEFAULTS,
  }),
};

export const CATEGORY_LABELS: Record<string, string> = {
  NOSQL_DATABASE: 'NoSQL database',
  OBJECT_STORAGE: 'Object storage',
  COLLABORATIVE_FILE_STORAGE: 'Collaborative file storage',
  ENTERPRISE_DOCUMENT_STORAGE: 'Enterprise document repository',
  RELATIONAL_DATABASE: 'Relational database',
  CLOUD_DATA_WAREHOUSE: 'Cloud data warehouse',
  STREAMING_MESSAGING: 'Streams & message queues',
  SAAS_CRM: 'SaaS / CRM',
  API: 'API',
  BI_DASHBOARD: 'BI & Dashboard',
};

export const KIND_LABELS: Record<string, string> = {
  NOSQL: 'NoSQL records',
  UNSTRUCTURED_FILE: 'Unstructured files',
  STRUCTURED_TABLE: 'Structured tables',
  EVENT_STREAM: 'Event streams',
  SAAS_RECORD: 'SaaS records',
  API_PAYLOAD: 'Payload API',
  BI_METADATA: 'Metadata BI',
};

export const STATUS_LABELS: Record<string, string> = {
  AVAILABLE: 'Available',
  BETA: 'Beta',
  DISABLED: 'Disabled',
  NOT_IMPLEMENTED: 'Not implemented',
};

export const ACTION_LABELS: Record<string, string> = {
  VIEW: 'View',
  CREATE_SOURCE: 'Create source',
  VALIDATE: 'Validate',
  DISCOVER: 'Discovery',
  PUBLISH: 'Publish',
};
export const ALL_ACTIONS = ['VIEW', 'CREATE_SOURCE', 'VALIDATE', 'DISCOVER', 'PUBLISH'] as const;

export const SEGMENTS = [
  ['ALL', 'All'],
  ['AVAILABLE', 'Available'],
  ['BETA', 'Beta'],
  ['NOT_IMPLEMENTED', 'Not implemented'],
] as const;

export const NOT_USABLE_FALLBACK = 'Catalog only; the backend does not allow creating sources.';

export const displayName = (connector: Connector) => connector.name_vi || connector.name_en;
export const canCreate = (connector: Connector) => connector.allowed_actions.includes('CREATE_SOURCE');
/** Only connectors the backend marks usable are drawn as solid cards. */
export const isUsable = (connector: Connector) => ['AVAILABLE', 'BETA'].includes(connector.runtime_status);

export interface Filters {query: string; status: string; categories: readonly string[]}
export const NO_FILTERS: Filters = {query: '', status: 'ALL', categories: []};
export const isFiltered = (filters: Filters) => filters.query.trim() !== '' || filters.status !== 'ALL' || filters.categories.length > 0;

export function filterConnectors(items: readonly Connector[], filters: Filters): Connector[] {
  const query = filters.query.trim().toLowerCase();
  return items.filter(item =>
    (filters.status === 'ALL' || item.runtime_status === filters.status)
    && (filters.categories.length === 0 || filters.categories.includes(item.native_category))
    && (!query || `${item.name_en} ${item.name_vi ?? ''} ${item.provider} ${item.key} ${CATEGORY_LABELS[item.native_category] ?? ''}`.toLowerCase().includes(query)));
}

/** Two-letter monogram fallback when no brand logo ships for the connector. */
export const monogram = (connector: Connector) => displayName(connector).replace(/[^A-Za-z0-9 ]/g, '').split(/\s+/).filter(Boolean).slice(0, 2).map(part => part[0]).join('').toUpperCase() || '··';
