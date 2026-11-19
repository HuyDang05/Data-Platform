import {describe, expect, it} from 'vitest';
import {navigationItems, selectedNavigationKey} from './navigation';

describe('production navigation capabilities', () => {
  it('enables only routes backed by the canonical production gateway', () => {
    expect(navigationItems.filter((item) => item.path).map((item) => item.key)).toEqual([
      'layer2-overview', 'layer2-runs', 'layer2-entities', 'layer2-m06', 'layer2-m07', 'layer2-m08', 'layer2-normalization', 'layer2-m04-outputs', 'layer2-entity-resolution', 'layer2-platform-health',
      'layer2-semantics', 'layer2-chunks', 'layer2-reviews', 'layer2-publication',
      'dashboard', 'connectors', 'sources', 'assets', 'runs', 'approvals', 'audit',
    ]);
    for (const key of ['settings']) {
      const item = navigationItems.find((candidate) => candidate.key === key);
      expect(item?.path).toBeUndefined();
      expect(item?.disabledReason).toBeTruthy();
    }
  });

  it.each([
    ['/layer2', 'layer2-overview'],
    ['/layer2/runs', 'layer2-runs'],
    ['/layer2/runs/run-123', 'layer2-runs'],
    ['/layer2/entities', 'layer2-entities'],
    ['/layer2/entities/entity-123', 'layer2-entities'],
    ['/layer2/m07', 'layer2-m07'],
    ['/layer2/m08', 'layer2-m08'],
    ['/layer2/normalization', 'layer2-normalization'],
    ['/layer2/m04-outputs', 'layer2-m04-outputs'],
    ['/layer2/entity-resolution', 'layer2-entity-resolution'],
    ['/layer2/platform-health', 'layer2-platform-health'],
    ['/layer2/semantics', 'layer2-semantics'],
    ['/layer2/chunks', 'layer2-chunks'],
    ['/layer2/reviews', 'layer2-reviews'],
    ['/layer2/reviews/task-123', 'layer2-reviews'],
    ['/layer2/publication', 'layer2-publication'],
  ])('selects the most specific navigation item for %s', (pathname, expectedKey) => {
    expect(selectedNavigationKey(pathname)).toBe(expectedKey);
  });

  it('does not select a partial route prefix', () => {
    expect(selectedNavigationKey('/layer20')).toBeUndefined();
  });
});
