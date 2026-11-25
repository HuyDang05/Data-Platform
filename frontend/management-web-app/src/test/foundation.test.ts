import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {describe, expect, it} from 'vitest';

describe('frontend foundation', () => {
  it('pins dependencies', () => {
    const packageJson = JSON.parse(readFileSync(resolve('package.json'), 'utf8')) as {dependencies: Record<string, string>; devDependencies: Record<string, string>};
    expect(Object.values({...packageJson.dependencies, ...packageJson.devDependencies}).every((version) => /^\d+\.\d+\.\d+$/.test(version))).toBe(true);
  });

  it('uses current Ant Design props and declares a favicon', () => {
    const files = [
      'src/app/shell/AppShell.tsx',
      'src/components/AsyncState.tsx',
      'src/features/dashboard/DashboardPage.tsx',
      'src/features/operations/OperationalPages.tsx',
      'src/features/sources/RunStatusPanel.tsx',
      'src/modules/sources/wizard/SourceNewPage.tsx',
      'src/modules/sources/detail/SourceDetailPage.tsx',
      'src/modules/sources/SourceListPage.tsx',
    ].map((path) => readFileSync(resolve(path), 'utf8')).join('\n');
    expect(files).not.toMatch(/<Space[^>]*\bdirection=/);
    expect(files).not.toMatch(/<Alert[^>]*\bmessage=/);
    expect(files).not.toMatch(/<Drawer[^>]*\bwidth=/);
    expect(readFileSync(resolve('index.html'), 'utf8')).toContain('href="/favicon.svg"');
    expect(readFileSync(resolve('public/favicon.svg'), 'utf8')).toContain('<svg');
  });
});
