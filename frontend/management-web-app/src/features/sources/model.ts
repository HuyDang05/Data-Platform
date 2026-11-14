import {z} from 'zod';
import type {components} from '../../api/generated/schema';
import {assetSchema} from '../operations/model';

export type Source = components['schemas']['Source'];
export type SourceCreateRequest = components['schemas']['SourceCreateRequest'];
export type Run = components['schemas']['Run'];

export const sourceSchema: z.ZodType<Source> = z.object({
  source_id: z.string(), source_key: z.string(), display_name: z.string(), connector_key: z.string(),
  connector_name: z.string().optional(), lifecycle: z.string(), validation_state: z.string(),
  discovery_state: z.string(), last_run: z.string().nullable().optional(), technical_owner_id: z.string(),
  business_owner_id: z.string().nullable().optional(),
  updated_at: z.string(), credential_ref: z.string().optional(), configuration: z.record(z.string(), z.unknown()).optional(),
  configuration_versions: z.array(z.record(z.string(), z.unknown())).optional(),
  allowed_actions: z.array(z.string()), assets: z.array(assetSchema).optional(),
  activity: z.array(z.record(z.string(), z.unknown())).optional(), publication_state: z.string().optional(),
}).passthrough();

export const sourcePageSchema = z.object({items: z.array(sourceSchema), next_cursor: z.string().nullable().optional()});
export const runSchema: z.ZodType<Run> = z.object({
  run_id: z.string(), source_id: z.string(), kind: z.enum(['validate', 'discover']),
  state: z.enum(['QUEUED', 'RUNNING', 'SUCCEEDED', 'FAILED', 'CANCELLED', 'PARTIAL', 'EXPIRED']), progress: z.number(),
  current_step: z.string(), created_at: z.string(), updated_at: z.string(), completed_at: z.string().nullable().optional(),
  correlation_id: z.string(), allowed_actions: z.array(z.string()),
}).passthrough();
export const runPageSchema = z.object({items: z.array(runSchema), next_cursor: z.string().nullable().optional()});

export const sourceFormSchema = z.object({
  connector_key: z.enum(['mongodb', 'google-drive']),
  source_key: z.string().min(3).regex(/^[a-z0-9-]+$/), display_name: z.string().min(3),
  technical_owner_id: z.string().min(2), business_owner_id: z.string().min(2),
  username: z.string(), password: z.string(), auth_source: z.string(),
  srv_host: z.string(), database: z.string(), include_collections: z.string(), exclude_collections: z.string(),
  id_bson_type: z.enum(['auto', 'objectId', 'string', 'int', 'long', 'uuid']),
  service_account_json: z.string(), root_folder_ids: z.string(), shared_drive_id: z.string(),
  recursive: z.boolean(), include_mime_types: z.string(), include_shortcuts: z.boolean(),
  max_depth: z.number().int().min(1).max(100),
}).superRefine((value, context) => {
  if (value.connector_key === 'mongodb') {
    for (const field of ['username', 'password', 'auth_source', 'srv_host', 'database'] as const) {
      if (!value[field].trim()) context.addIssue({code: 'custom', path: [field], message: 'Trường này là bắt buộc'});
    }
    if (value.srv_host.includes('://') || value.srv_host.includes('@')) {
      context.addIssue({code: 'custom', path: ['srv_host'], message: 'Chỉ nhập SRV hostname, không nhập URI hoặc credential'});
    }
    return;
  }
  if (!value.service_account_json.trim()) {
    context.addIssue({code: 'custom', path: ['service_account_json'], message: 'Service Account JSON là bắt buộc'});
  } else {
    try {
      const parsed = JSON.parse(value.service_account_json) as Record<string, unknown>;
      const required = ['client_email', 'private_key', 'token_uri'] as const;
      if (parsed.type !== 'service_account' || required.some(key => {
        const item = parsed[key];
        return typeof item !== 'string' || !item.trim();
      })) throw new Error('invalid');
    } catch {
      context.addIssue({code: 'custom', path: ['service_account_json'], message: 'Service Account JSON không hợp lệ'});
    }
  }
  if (!value.root_folder_ids.split(',').some(item => item.trim())) {
    context.addIssue({code: 'custom', path: ['root_folder_ids'], message: 'Cần ít nhất một root folder ID'});
  }
});
export type SourceForm = z.infer<typeof sourceFormSchema>;
