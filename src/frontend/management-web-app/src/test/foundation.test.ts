import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {describe, expect, it} from 'vitest';

describe('[TC-UI-001][FR-15] frontend foundation', () => {
  it('pins dependencies', () => {
    const packageJson = JSON.parse(readFileSync(resolve('package.json'), 'utf8')) as {dependencies: Record<string, string>; devDependencies: Record<string, string>};
    expect(Object.values({...packageJson.dependencies, ...packageJson.devDependencies}).every((version) => /^\d+\.\d+\.\d+$/.test(version))).toBe(true);
  });

  it('uses current Ant Design props and declares a favicon', () => {
    const files = [
      'src/app/shell/AppShell.tsx',
      'src/modules/sources/connectors/ConnectorCatalogPage.tsx',
      'src/modules/sources/wizard/SourceNewPage.tsx',
      'src/modules/sources/detail/SourceDetailPage.tsx',
      'src/modules/sources/list/SourceListPage.tsx',
    ].map((path) => readFileSync(resolve(path), 'utf8')).join('\n');
    expect(files).not.toMatch(/<Space[^>]*\bdirection=/);
    expect(files).not.toMatch(/<Alert[^>]*\bmessage=/);
    expect(files).not.toMatch(/<Drawer[^>]*\bwidth=/);
    expect(readFileSync(resolve('index.html'), 'utf8')).toContain('href="/favicon.svg"');
    expect(readFileSync(resolve('public/favicon.svg'), 'utf8')).toContain('<svg');
  });
});
