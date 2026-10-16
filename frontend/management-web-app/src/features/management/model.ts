import {z} from 'zod';
import type {components} from '../../api/generated/schema';

export type DashboardSummary = components['schemas']['DashboardSummary'];
export type ConnectorDefinition = components['schemas']['ConnectorDefinition'];
export type ConnectorPage = components['schemas']['ConnectorPage'];

const availabilitySchema = z.object({status: z.enum(['AVAILABLE', 'UNAVAILABLE'])}).passthrough();

export const dashboardSchema: z.ZodType<DashboardSummary> = z.object({
  connector_count: z.number().int().nonnegative(),
  available_connector_count: z.number().int().nonnegative(),
  source_summary: availabilitySchema,
  run_summary: availabilitySchema,
  asset_summary: availabilitySchema.optional(),
  approval_summary: availabilitySchema.optional(),
  platform_health: availabilitySchema.optional(),
  recent_activity: z.array(z.record(z.string(), z.unknown())).optional(),
});

export const connectorSchema: z.ZodType<ConnectorDefinition> = z.object({
  key: z.string().min(1),
  name_en: z.string().min(1),
  name_vi: z.string().nullable().optional(),
  provider: z.string().min(1),
  project_scope: z.enum(['THESIS_CORE', 'CATALOG_ONLY']),
  runtime_status: z.enum(['AVAILABLE', 'BETA', 'DISABLED', 'NOT_IMPLEMENTED']),
  native_category: z.enum([
    'NOSQL_DATABASE', 'OBJECT_STORAGE', 'COLLABORATIVE_FILE_STORAGE',
    'ENTERPRISE_DOCUMENT_STORAGE', 'RELATIONAL_DATABASE', 'CLOUD_DATA_WAREHOUSE',
    'STREAMING_MESSAGING', 'SAAS_CRM', 'API', 'BI_DASHBOARD',
  ]),
  native_capabilities: z.array(z.string()),
  accepted_data_kinds: z.array(z.enum(['NOSQL', 'UNSTRUCTURED_FILE'])),
  adapter_available: z.boolean(),
  config_schema_version: z.string().nullable().optional(),
  icon_ref: z.string().startsWith('connector:'),
  documentation_summary: z.string(),
  allowed_actions: z.array(z.enum(['VIEW', 'CREATE_SOURCE', 'VALIDATE', 'DISCOVER', 'PUBLISH'])),
  disabled_reason: z.string().nullable().optional(),
});

export const connectorPageSchema: z.ZodType<ConnectorPage> = z.object({
  items: z.array(connectorSchema),
  next_cursor: z.string().nullable().optional(),
});

export type CatalogFilters = {
  category?: string;
  scope?: string;
  dataKind?: string;
  status?: string;
  provider?: string;
};

export const emptyFilters: CatalogFilters = {};

export function filterConnectors(items: ConnectorDefinition[], filters: CatalogFilters) {
  return items.filter((item) =>
    (!filters.category || item.native_category === filters.category)
    && (!filters.scope || item.project_scope === filters.scope)
    && (!filters.dataKind || item.accepted_data_kinds.includes(filters.dataKind as 'NOSQL' | 'UNSTRUCTURED_FILE'))
    && (!filters.status || item.runtime_status === filters.status)
    && (!filters.provider || item.provider === filters.provider));
}

export const labels = {
  scope: {THESIS_CORE: 'Phạm vi khóa luận', CATALOG_ONLY: 'Chỉ danh mục'},
  status: {AVAILABLE: 'Sẵn sàng', BETA: 'Beta · đang khóa', DISABLED: 'Đã tắt', NOT_IMPLEMENTED: 'Chưa triển khai'},
  kind: {NOSQL: 'NoSQL', UNSTRUCTURED_FILE: 'Tệp phi cấu trúc'},
  category: {
    NOSQL_DATABASE: 'Cơ sở dữ liệu NoSQL', OBJECT_STORAGE: 'Lưu trữ đối tượng',
    COLLABORATIVE_FILE_STORAGE: 'Kho tệp cộng tác',
    ENTERPRISE_DOCUMENT_STORAGE: 'Kho tài liệu doanh nghiệp',
    RELATIONAL_DATABASE: 'Cơ sở dữ liệu quan hệ', CLOUD_DATA_WAREHOUSE: 'Kho dữ liệu đám mây',
    STREAMING_MESSAGING: 'Luồng sự kiện', SAAS_CRM: 'CRM SaaS', API: 'API',
    BI_DASHBOARD: 'BI / Dashboard',
  },
} as const;

export function canCreateSource(connector: ConnectorDefinition) {
  return connector.allowed_actions.includes('CREATE_SOURCE');
}
