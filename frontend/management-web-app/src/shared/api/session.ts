/**
 * Development identity of the Control Plane (no OIDC yet).
 *
 * The gateway trusts `X-Organization-ID`, `X-Principal-ID` and `X-Roles` in development; this
 * store replaces the old hard-coded `actorHeaders` so the Settings page (G-03) can switch the
 * organization, principal and roles. Layer 4 roles are NOT taken from here: the gateway's
 * knowledge bridge uses server-configured roles.
 */

export const MANAGEMENT_ROLES = [
  'PLATFORM_ADMIN',
  'OPERATOR',
  'DATA_STEWARD',
  'APPROVER',
  'REVIEWER',
  'AUDITOR',
] as const;

export type ManagementRole = (typeof MANAGEMENT_ROLES)[number];

export interface SessionIdentity {
  organizationId: string;
  principalId: string;
  roles: readonly string[];
  /**
   * Local bearer token for a gateway in `local_token` mode (sent as `Authorization`). The gateway
   * then owns the identity: it replaces the principal and only lets `X-Roles` narrow its roles.
   */
  accessToken?: string;
}

export const DEFAULT_SESSION: SessionIdentity = Object.freeze({
  organizationId: 'thesis-org',
  principalId: 'operator',
  roles: Object.freeze(['PLATFORM_ADMIN']),
});

const STORAGE_KEY = 'dp.control-plane.session.v1';

/**
 * Roles each gateway command accepts (mirrors every `_actor(...)` check in api.py;
 * PLATFORM_ADMIN / ADMINISTRATOR always pass). Unlisted reads need no role.
 */
export const COMMAND_ROLES = {
  sourceCreate: ['OPERATOR'],
  sourceRun: ['OPERATOR'], // validate / discover, L1 run cancel / retry
  candidateAssetReview: ['APPROVER', 'DATA_STEWARD'],
  candidateDecision: ['APPROVER', 'DATA_STEWARD'], // approve / reject / request-changes / publish
  runControl: ['OPERATOR'], // L2 run retry / restart / cancel / delete, manifest process
  stageStart: ['OPERATOR'], // M05 / M06 / M07 (+ build-index) / M08 start
  m05ReviewDecision: ['OPERATOR', 'REVIEWER'],
  m08ReviewDecision: ['REVIEWER', 'DATA_STEWARD'],
  m08ReviewReconcile: ['REVIEWER', 'DATA_STEWARD', 'OPERATOR'],
  policyWrite: ['OPERATOR'], // M04 / M05 policy, assignment, promotion (not used by the new UI)
  layer3Status: ['OPERATOR', 'AUDITOR', 'DATA_STEWARD'],
  layer3Resync: ['OPERATOR'],
  layer3Lineage: ['OPERATOR', 'AUDITOR', 'DATA_STEWARD'],
  knowledgeQuery: ['OPERATOR', 'AUDITOR', 'DATA_STEWARD', 'REVIEWER'],
} as const satisfies Record<string, readonly ManagementRole[]>;

const ADMIN_ROLES = new Set(['PLATFORM_ADMIN', 'ADMINISTRATOR']);

export function hasAnyRole(session: SessionIdentity, required: readonly string[]): boolean {
  return session.roles.some(role => ADMIN_ROLES.has(role) || required.includes(role));
}

function isIdentity(value: unknown): value is SessionIdentity {
  if (!value || typeof value !== 'object') return false;
  const candidate = value as Record<string, unknown>;
  return (
    typeof candidate.organizationId === 'string' && candidate.organizationId.trim() !== ''
    && typeof candidate.principalId === 'string' && candidate.principalId.trim() !== ''
    && Array.isArray(candidate.roles) && candidate.roles.every(role => typeof role === 'string')
    && (candidate.accessToken === undefined || typeof candidate.accessToken === 'string')
  );
}

function readStored(): SessionIdentity {
  try {
    const raw = globalThis.localStorage?.getItem(STORAGE_KEY);
    if (!raw) return DEFAULT_SESSION;
    const parsed: unknown = JSON.parse(raw);
    return isIdentity(parsed) && parsed.roles.length > 0 ? parsed : DEFAULT_SESSION;
  } catch {
    return DEFAULT_SESSION;
  }
}

let current: SessionIdentity = readStored();
const listeners = new Set<() => void>();

export function getSession(): SessionIdentity {
  return current;
}

export function setSession(next: SessionIdentity): void {
  const roles = [...new Set(next.roles.map(role => role.trim()).filter(Boolean))];
  const accessToken = next.accessToken?.trim();
  current = {
    organizationId: next.organizationId.trim() || DEFAULT_SESSION.organizationId,
    principalId: next.principalId.trim() || DEFAULT_SESSION.principalId,
    roles: roles.length > 0 ? roles : DEFAULT_SESSION.roles,
    ...(accessToken ? {accessToken} : {}),
  };
  try {
    globalThis.localStorage?.setItem(STORAGE_KEY, JSON.stringify(current));
  } catch {
    // Private mode / blocked storage: the session still applies to this tab.
  }
  listeners.forEach(listener => listener());
}

export function resetSession(): void {
  setSession(DEFAULT_SESSION);
}

export function subscribeSession(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** Identity headers of one request; `roles` overrides the session roles (narrowing only). */
export function identityHeaders(roles?: readonly string[]): Record<string, string> {
  const session = getSession();
  return {
    'X-Organization-ID': session.organizationId,
    'X-Principal-ID': session.principalId,
    'X-Roles': (roles && roles.length > 0 ? roles : session.roles).join(','),
    ...(session.accessToken ? {Authorization: `Bearer ${session.accessToken}`} : {}),
  };
}
