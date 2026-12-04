import {z} from 'zod';
import {apiGet, apiRequest} from './http';
import {COMMAND_ROLES, hasAnyRole, type SessionIdentity} from './session';

/**
 * Sign-in and per-role feature permissions (gateway `accounts` identity mode).
 *
 * Internal platform: accounts are provisioned by the administrator, there is no registration.
 * Features are `screen.<sidebar key>` and `action.<COMMAND_ROLES key>`; the administrator edits
 * them per role and the gateway enforces the same matrix on every command.
 */

const BASE = '/api/management/v1';

export type ActionKey = keyof typeof COMMAND_ROLES;
/** Sidebar items that are always available (not part of the matrix). */
export const ALWAYS_AVAILABLE_SCREENS = new Set(['overview', 'settings']);

export const authConfigSchema = z.looseObject({
  mode: z.string(),
  sign_in_required: z.boolean(),
  accounts_ready: z.boolean().optional(),
});
export type AuthConfig = z.infer<typeof authConfigSchema>;

export const accessProfileSchema = z.looseObject({
  username: z.string(),
  display_name: z.string(),
  role: z.string(),
  organization_id: z.string(),
  is_admin: z.boolean(),
  features: z.array(z.string()),
  revision: z.number(),
});
export type AccessProfile = z.infer<typeof accessProfileSchema>;

const loginSchema = z.looseObject({
  access_token: z.string(),
  expires_at: z.string(),
  account: accessProfileSchema,
});

export const featureSchema = z.looseObject({
  key: z.string(),
  kind: z.enum(['screen', 'action']),
  group: z.string(),
  label: z.string(),
  description: z.string(),
  default_roles: z.array(z.string()),
});
export type FeatureDefinition = z.infer<typeof featureSchema>;

export const accountSchema = z.looseObject({
  username: z.string(),
  display_name: z.string(),
  role: z.string(),
  organization_id: z.string(),
  enabled: z.boolean(),
  updated_at: z.string(),
});
export type ManagedAccount = z.infer<typeof accountSchema>;

export const accessControlSchema = z.looseObject({
  revision: z.number(),
  updated_at: z.string().nullable().optional(),
  updated_by: z.string().nullable().optional(),
  roles: z.array(z.looseObject({role: z.string(), editable: z.boolean(), features: z.array(z.string())})),
  catalog: z.array(featureSchema),
  accounts: z.array(accountSchema),
});
export type AccessControlState = z.infer<typeof accessControlSchema>;

export function getAuthConfig(signal?: AbortSignal): Promise<AuthConfig> {
  return apiGet(`${BASE}/auth/config`, {schema: authConfigSchema, anonymous: true, signal});
}

export function getAccessProfile(signal?: AbortSignal): Promise<AccessProfile> {
  return apiGet(`${BASE}/auth/me`, {schema: accessProfileSchema, signal});
}

export async function signIn(username: string, password: string) {
  return (await apiRequest(`${BASE}/auth/login`, {method: 'POST', anonymous: true, body: {username, password}, schema: loginSchema})).data;
}

export async function signOut(): Promise<void> {
  await apiRequest(`${BASE}/auth/logout`, {method: 'POST', schema: z.unknown()}).catch(() => undefined);
}

export function getAccessControl(signal?: AbortSignal): Promise<AccessControlState> {
  return apiGet(`${BASE}/access-control`, {schema: accessControlSchema, signal});
}

export async function saveRoleFeatures(roleFeatures: Record<string, string[]>, expectedRevision: number) {
  return (await apiRequest(`${BASE}/access-control/role-features`, {
    method: 'PUT', body: {role_features: roleFeatures, expected_revision: expectedRevision}, schema: accessControlSchema,
  })).data;
}

export async function updateAccount(username: string, change: {role?: string; enabled?: boolean}, expectedRevision: number) {
  return (await apiRequest(`${BASE}/access-control/accounts/${encodeURIComponent(username)}`, {
    method: 'POST', body: {...change, expected_revision: expectedRevision}, schema: accessControlSchema,
  })).data;
}

export async function resetAccountPassword(username: string, password: string) {
  return (await apiRequest(`${BASE}/access-control/accounts/${encodeURIComponent(username)}/password`, {
    method: 'POST', body: {password}, schema: accessControlSchema,
  })).data;
}

/** Commands the administrator edits per role; the others keep the gateway's fixed role check. */
const MATRIX_ACTION: Partial<Record<ActionKey, string>> = {
  sourceCreate: 'sourceCreate', sourceRun: 'sourceRun', candidateDecision: 'candidateDecision',
  candidateAssetReview: 'candidateDecision', runControl: 'runControl', stageStart: 'stageStart',
  m05ReviewDecision: 'm05ReviewDecision', m08ReviewDecision: 'm08ReviewDecision',
  m08ReviewReconcile: 'm08ReviewReconcile', layer3Resync: 'layer3Resync', knowledgeQuery: 'knowledgeQuery',
};

export function isMatrixAction(action: ActionKey): boolean {
  return action in MATRIX_ACTION;
}

/** Whether the signed-in account may run a command (dev identity: the role table). */
export function canRun(access: AccessProfile | null, session: SessionIdentity, action: ActionKey): boolean {
  if (!access) return hasAnyRole(session, COMMAND_ROLES[action]);
  if (access.is_admin) return true;
  const feature = MATRIX_ACTION[action];
  return feature ? access.features.includes(`action.${feature}`) : (COMMAND_ROLES[action] as readonly string[]).includes(access.role);
}

/** Whether a sidebar screen is unlocked (dev identity: every screen). */
export function canView(access: AccessProfile | null, screenKey: string): boolean {
  if (!access || access.is_admin || ALWAYS_AVAILABLE_SCREENS.has(screenKey)) return true;
  return access.features.includes(`screen.${screenKey}`);
}

export const LOCKED_HINT = 'Locked for your role by the platform administrator';
