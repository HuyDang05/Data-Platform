import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {describe, expect, it} from 'vitest';

describe('frontend foundation', () => {
  it('pins dependencies and keeps the legacy rollback target', () => {
    const packageJson = JSON.parse(readFileSync(resolve('package.json'), 'utf8')) as {dependencies: Record<string, string>; devDependencies: Record<string, string>};
    expect(Object.values({...packageJson.dependencies, ...packageJson.devDependencies}).every((version) => /^\d+\.\d+\.\d+$/.test(version))).toBe(true);
    expect(readFileSync(resolve('../management-console/index.html'), 'utf8')).toContain('<!doctype html>');
  });

  it('uses current Ant Design props and declares a favicon', () => {
    const files = [
      'src/app/AppShell.tsx',
      'src/components/AsyncState.tsx',
      'src/features/dashboard/DashboardPage.tsx',
      'src/features/operations/OperationalPages.tsx',
      'src/features/sources/RunStatusPanel.tsx',
      'src/features/sources/SourceCreatePage.tsx',
      'src/features/sources/SourceDetailPage.tsx',
      'src/features/sources/SourceListPage.tsx',
    ].map((path) => readFileSync(resolve(path), 'utf8')).join('\n');
    expect(files).not.toMatch(/<Space[^>]*\bdirection=/);
    expect(files).not.toMatch(/<Alert[^>]*\bmessage=/);
    expect(files).not.toMatch(/<Drawer[^>]*\bwidth=/);
    expect(readFileSync(resolve('index.html'), 'utf8')).toContain('href="/favicon.svg"');
    expect(readFileSync(resolve('public/favicon.svg'), 'utf8')).toContain('<svg');
  });
});
