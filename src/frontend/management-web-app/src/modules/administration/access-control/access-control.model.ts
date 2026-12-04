import type {AccessControlState, FeatureDefinition} from '../../../shared/api/access';

export type RoleFeatures = Record<string, string[]>;

export interface FeatureSection {
  title: string;
  kind: 'screen' | 'action';
  groups: {group: string; features: FeatureDefinition[]}[];
}

/** Screens first, then commands, each grouped like the sidebar. */
export function sections(catalog: readonly FeatureDefinition[]): FeatureSection[] {
  return (['screen', 'action'] as const).map(kind => {
    const groups: {group: string; features: FeatureDefinition[]}[] = [];
    for (const feature of catalog.filter(item => item.kind === kind)) {
      const existing = groups.find(item => item.group === feature.group);
      if (existing) existing.features.push(feature);
      else groups.push({group: feature.group, features: [feature]});
    }
    return {title: kind === 'screen' ? 'Screens' : 'Commands', kind, groups};
  });
}

export function editableRoles(state: AccessControlState): string[] {
  return state.roles.filter(item => item.editable).map(item => item.role);
}

export function serverMatrix(state: AccessControlState): RoleFeatures {
  return Object.fromEntries(state.roles.filter(item => item.editable).map(item => [item.role, [...item.features].sort()]));
}

export function defaultMatrix(state: AccessControlState): RoleFeatures {
  return Object.fromEntries(editableRoles(state).map(role => [
    role,
    state.catalog.filter(feature => feature.default_roles.includes(role)).map(feature => feature.key).sort(),
  ]));
}

export function toggle(matrix: RoleFeatures, role: string, key: string): RoleFeatures {
  const current = matrix[role] ?? [];
  const next = current.includes(key) ? current.filter(item => item !== key) : [...current, key].sort();
  return {...matrix, [role]: next};
}

/** Grant or revoke a whole row (one feature for every editable role). */
export function setRow(matrix: RoleFeatures, roles: readonly string[], key: string, on: boolean): RoleFeatures {
  return Object.fromEntries(Object.entries(matrix).map(([role, features]) => [
    role,
    !roles.includes(role) ? features : on ? [...new Set([...features, key])].sort() : features.filter(item => item !== key),
  ]));
}

/** Number of (role, feature) cells that differ between two matrices. */
export function changeCount(left: RoleFeatures, right: RoleFeatures): number {
  let count = 0;
  for (const role of new Set([...Object.keys(left), ...Object.keys(right)])) {
    const a = new Set(left[role] ?? []);
    const b = new Set(right[role] ?? []);
    for (const key of a) if (!b.has(key)) count += 1;
    for (const key of b) if (!a.has(key)) count += 1;
  }
  return count;
}

/** Changed roles only, as the gateway expects them. */
export function changedRoles(draft: RoleFeatures, saved: RoleFeatures): RoleFeatures {
  return Object.fromEntries(Object.entries(draft).filter(([role, features]) => changeCount({[role]: features}, {[role]: saved[role] ?? []}) > 0));
}

export function generatePassword(): string {
  const alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789';
  const values = new Uint32Array(12);
  globalThis.crypto.getRandomValues(values);
  const body = Array.from(values, value => alphabet[value % alphabet.length]).join('');
  return `${body.slice(0, 4)}-${body.slice(4, 8)}-${body.slice(8)}`;
}
