import {z} from 'zod';

/** Entity card (M05 explorer): shared by the entity explorer, the 360 profile and the review workspace. */
export const cardSchema = z.looseObject({
  entity_id: z.string(), entity_type: z.string(), title: z.string().default(''), subtitle: z.string().nullable().optional(), member_count: z.number().default(1),
  sources: z.array(z.string()).default([]), assets: z.array(z.string()).default([]), in_review: z.boolean().default(false), version: z.number().default(1),
});
export type Card = z.infer<typeof cardSchema>;
