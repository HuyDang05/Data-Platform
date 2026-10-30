import {z} from 'zod';

export const layer2RunSchema = z.object({
  run_id: z.string(), root_run_id: z.string(), replay_of_run_id: z.string().nullable(),
  correlation_id: z.string(), state: z.string(), completion_label: z.string().nullable(),
  revision: z.number(), source_id: z.string().nullable(), manifest_id: z.string().nullable(),
  manifest_version: z.number().nullable(), policy_id: z.string().nullable(),
  policy_version: z.string().nullable(), deadline_at: z.string(),
  step_counts: z.record(z.string(), z.number()), current_modules: z.array(z.string()),
  asset_count: z.number(), normalized_outputs: z.number(), entity_outputs: z.number(),
  needs_review: z.number(),
}).passthrough();

export const layer2PageSchema = z.object({items: z.array(layer2RunSchema), next_cursor: z.string().nullable().optional()});
export const layer2OverviewSchema = z.object({
  total_runs: z.number(), running_runs: z.number(), failed_runs: z.number(),
  completed_m01_m05_runs: z.number(), normalized_outputs: z.number(),
  entity_outputs: z.number(), needs_review: z.number(),
  runtime: z.record(z.string(), z.string()), completion_label: z.string(),
});
export const genericLayer2PageSchema = z.object({items: z.array(z.record(z.string(), z.unknown())), next_cursor: z.string().nullable().optional()});

export type Layer2Run = z.infer<typeof layer2RunSchema>;
