import {z} from 'zod';
import type {components} from '../../api/generated/schema';

export type Asset = components['schemas']['Asset'];
export type Candidate = components['schemas']['Candidate'];

export const assetSchema: z.ZodType<Asset> = z.object({
  asset_id: z.string(), source_id: z.string(), kind: z.enum(['DATABASE','COLLECTION','INDEX','DRIVE','ROOT','FOLDER','FILE']), identity: z.string(), parent: z.string().nullable().optional(), hierarchy: z.array(z.record(z.string(), z.unknown())),
  technical_metadata: z.record(z.string(), z.unknown()), eligibility_state: z.enum(['ELIGIBLE', 'NEEDS_REVIEW', 'OUT_OF_SCOPE']),
  eligibility_reason: z.string(), fact_origin: z.enum(['DISCOVERED', 'INFERRED', 'USER_CONFIRMED', 'REJECTED', 'MISSING']), provenance: z.record(z.string(), z.unknown()),
  publishable_asset: z.boolean().optional(), candidate_id: z.string(), candidate_checksum: z.string(), candidate_version: z.enum(['INITIAL','NO_CHANGE','CONFIG_ONLY','NON_BREAKING','BREAKING']), candidate_created_at: z.string(), policy_version: z.string(), candidate_provenance: z.record(z.string(), z.unknown()).optional(),
}).passthrough();
export const assetPageSchema = z.object({items: z.array(assetSchema), next_cursor: z.string().nullable().optional()});
export const candidateSchema: z.ZodType<Candidate> = z.object({
  candidate_id: z.string(), source_id: z.string(), state: z.string(), assets: z.array(assetSchema),
  expected_manifest_version: z.number(), decision_version: z.number().default(0), publication_gate: z.string(),
  publication_blockers: z.array(z.string()).default([]),
  allowed_actions: z.array(z.string()).default([]),
}).passthrough();
export const candidateSummarySchema = z.object({
  candidate_id: z.string(), source_id: z.string(), state: z.string(),
  expected_manifest_version: z.number(), decision_version: z.number().default(0),
  publication_gate: z.string(), publication_blockers: z.array(z.string()).default([]),
}).passthrough();
export const candidatePageSchema = z.object({items: z.array(candidateSummarySchema), next_cursor: z.string().nullable().optional()});
export const genericPageSchema = z.object({items: z.array(z.record(z.string(), z.unknown())), next_cursor: z.string().nullable().optional()});
