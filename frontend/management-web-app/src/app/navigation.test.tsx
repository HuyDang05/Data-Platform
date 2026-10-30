import {describe, expect, it} from 'vitest';
import {navigationItems} from './navigation';

describe('production navigation capabilities', () => {
  it('enables only routes backed by the canonical production gateway', () => {
    expect(navigationItems.filter((item) => item.path).map((item) => item.key)).toEqual([
      'layer2-overview', 'layer2-runs', 'layer2-entities',
      'dashboard', 'connectors', 'sources', 'assets', 'runs', 'approvals', 'audit',
    ]);
    for (const key of ['settings']) {
      const item = navigationItems.find((candidate) => candidate.key === key);
      expect(item?.path).toBeUndefined();
      expect(item?.disabledReason).toBeTruthy();
    }
  });
});
