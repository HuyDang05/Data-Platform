import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {describe, expect, it} from 'vitest';

describe('frontend foundation', () => {
  it('pins dependencies and keeps the legacy rollback target', () => {
    const packageJson = JSON.parse(readFileSync(resolve('package.json'), 'utf8')) as {dependencies: Record<string, string>; devDependencies: Record<string, string>};
    expect(Object.values({...packageJson.dependencies, ...packageJson.devDependencies}).every((version) => /^\d+\.\d+\.\d+$/.test(version))).toBe(true);
    expect(readFileSync(resolve('../management-console/index.html'), 'utf8')).toContain('<!doctype html>');
  });
});
