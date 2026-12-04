/**
 * Words people see instead of the platform's internal codes (L1-L4, M01-M08, store and
 * capability keys). Codes stay in tooltips and the raw-JSON views for whoever needs them.
 */

/** Processing steps, keyed by their internal module code. */
export const STEP_NAME: Record<string, string> = {
  M01: 'Orchestration',
  M02: 'Record reading',
  M03: 'Document extraction',
  M04: 'Normalization',
  M05: 'Entity resolution',
  M06: 'Semantic enrichment',
  M07: 'Chunking & indexing',
  M08: 'Quality review',
};

/** Parts of the platform, keyed by layer. */
export const LAYER_NAME: Record<string, string> = {
  L1: 'Ingestion',
  L2: 'Data processing',
  L3: 'Knowledge store',
  L4: 'Knowledge Query',
  L5: 'Administration',
};

/** Stores of the knowledge store (Layer 3 modules). */
export const STORE_NAME: Record<string, string> = {
  'L3-M01': 'Curated store',
  'L3-M02': 'Vector index',
  'L3-M03': 'Knowledge graph',
  'L3-M04': 'Catalog & lineage',
};

/** Knowledge-query capabilities (Layer 4). */
export const CAPABILITY_NAME: Record<string, string> = {
  CURATED: 'Profile lookup',
  VECTOR: 'Semantic search',
  GRAPH: 'Relation graph',
  LINEAGE: 'Lineage',
  POLICY: 'Access control',
};

/** "L2-M05", "M05", "m05", "L3-M02", "L4" … → a name; unknown codes come back unchanged. */
export function platformName(code: string | null | undefined): string {
  if (!code) return '';
  const value = code.trim().toUpperCase();
  if (STORE_NAME[value]) return STORE_NAME[value];
  const step = /^(?:L2-)?(M0[1-8])$/.exec(value);
  if (step) return STEP_NAME[step[1]!]!;
  const layer = /^L([1-5])$/.exec(value);
  if (layer) return LAYER_NAME[`L${layer[1]}`]!;
  return CAPABILITY_NAME[value] ?? code;
}

/** Replace every module / layer code inside a sentence coming from the backend. */
export function humanize(text: string | null | undefined): string {
  if (!text) return '';
  return text
    .replace(/\bL3-M0[1-4]\b/g, code => STORE_NAME[code] ?? code)
    .replace(/\b(?:L2-)?(M0[1-8])\b/g, (_all, code: string) => STEP_NAME[code] ?? code)
    .replace(/\bLayer ([1-5])\b/g, (_all, n: string) => LAYER_NAME[`L${n}`] ?? `Layer ${n}`)
    .replace(/\bL([1-4])\b/g, (_all, n: string) => LAYER_NAME[`L${n}`] ?? `L${n}`);
}

/** Role codes as people read them. */
export const ROLE_NAME: Record<string, string> = {
  PLATFORM_ADMIN: 'Platform administration',
  OPERATOR: 'Operator',
  DATA_STEWARD: 'Data steward',
  APPROVER: 'Approver',
  REVIEWER: 'Reviewer',
  AUDITOR: 'Auditor',
  VIEWER: 'Viewer',
};
export const roleName = (role: string) => ROLE_NAME[role] ?? role;

/** Audit actions in plain words; the code stays in the tooltip. */
export const ACTION_NAME: Record<string, string> = {
  KNOWLEDGE_QUERY: 'Knowledge Query', REVIEW_DECISION: 'Review decision',
  REGISTER_SOURCE: 'Create source', SOURCE_CREATED: 'Create source', UPDATE_SOURCE: 'Update source', SOURCE_METADATA_UPDATED: 'Update source',
  DISABLE_SOURCE: 'Disable source', ARCHIVE_SOURCE: 'Archive source', SOURCE_ARCHIVED: 'Archive source',
  CREATE_CONFIG_VERSION: 'Create config version', CONFIG_VERSION_CREATED: 'Create config version', PUBLISH_CONFIG_VERSION: 'Apply config',
  SOURCE_PUBLISHED: 'Publish source', MANIFEST_PUBLISHED: 'Publish source',
  VALIDATION_COMPLETED: 'Connection check', VALIDATION_STARTED: 'Connection check', DISCOVERY_COMPLETED: 'Discover source', DISCOVERY_STARTED: 'Discover source',
  CANDIDATE_APPROVED: 'Approve candidate', CANDIDATE_REJECTED: 'Reject candidate', ASSET_REVIEWED: 'Classify asset',
  REPLAY: 'Rerun', REFERENCE_REVOKE_REQUESTED: 'Revoke read grant',
};
/** "REVIEW_DECISION APPROVE" → "Review decision · accept". */
export function actionName(action: string): string {
  const [verb = action, detail] = action.split(' ');
  const base = ACTION_NAME[verb] ?? verb.charAt(0) + verb.slice(1).toLowerCase().replace(/_/g, ' ');
  const tail: Record<string, string> = {APPROVE: 'accept', REJECT: 'reject'};
  return detail ? `${base} · ${tail[detail] ?? detail.toLowerCase()}` : base;
}
