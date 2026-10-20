import {z} from 'zod';
import type {components} from '../../api/generated/schema';

export type Source = components['schemas']['Source'];
export type SourceCreateRequest = components['schemas']['SourceCreateRequest'];
export type Run = components['schemas']['Run'];

export const sourceSchema: z.ZodType<Source> = z.object({
  source_id: z.string(), source_key: z.string(), display_name: z.string(), connector_key: z.string(),
  connector_name: z.string().optional(), lifecycle: z.string(), validation_state: z.string(),
  discovery_state: z.string(), last_run: z.string().nullable().optional(), technical_owner_id: z.string(),
  updated_at: z.string(), credential_ref: z.string().optional(), configuration: z.record(z.string(), z.unknown()).optional(),
  configuration_versions: z.array(z.record(z.string(), z.unknown())).optional(),
  allowed_actions: z.array(z.string()), assets: z.array(z.record(z.string(), z.unknown())).optional(),
  activity: z.array(z.record(z.string(), z.unknown())).optional(), publication_state: z.string().optional(),
}).passthrough();

export const sourcePageSchema = z.object({items: z.array(sourceSchema), next_cursor: z.string().nullable().optional()});
export const runSchema: z.ZodType<Run> = z.object({
  run_id: z.string(), source_id: z.string(), kind: z.enum(['validate', 'discover']),
  state: z.enum(['QUEUED', 'RUNNING', 'SUCCEEDED', 'FAILED', 'CANCELLED']), progress: z.number(),
  current_step: z.string(), created_at: z.string(), updated_at: z.string(), completed_at: z.string().nullable().optional(),
  correlation_id: z.string(), allowed_actions: z.array(z.string()),
}).passthrough();
export const runPageSchema = z.object({items: z.array(runSchema), next_cursor: z.string().nullable().optional()});

export const sourceFormSchema = z.object({
  connector_key: z.literal('mongodb'),
  source_key: z.string().min(3).regex(/^[a-z0-9-]+$/), display_name: z.string().min(3),
  username: z.string().min(1), password: z.string().min(1), auth_source: z.string().min(1),
  technical_owner_id: z.string().min(2),
  srv_host: z.string().min(1).refine(value => !value.includes('://') && !value.includes('@'), 'Chỉ nhập SRV hostname, không nhập URI hoặc credential'),
  database: z.string().min(1), include_collections: z.string().optional(), exclude_collections: z.string().optional(),
});
export type SourceForm = z.infer<typeof sourceFormSchema>;
