import eslint from '@eslint/js';
import fs from 'node:fs';
import path from 'node:path';
import globals from 'globals';
import hooks from 'eslint-plugin-react-hooks';
import refresh from 'eslint-plugin-react-refresh';
import tseslint from 'typescript-eslint';

/**
 * README rule 9: a module under src/modules/<m> never imports another module (nor the legacy
 * src/features). Cross-module needs live in src/shared; navigation uses route constants.
 * Relative specifiers are matched by depth: modules/<m>/File -> '../<other>', modules/<m>/<sub>/File -> '../../<other>'.
 */
const moduleNames = fs.readdirSync(path.join(import.meta.dirname, 'src/modules'), {withFileTypes: true}).filter(entry => entry.isDirectory()).map(entry => entry.name);
const isolation = moduleNames.flatMap(name => {
  const others = moduleNames.filter(other => other !== name);
  const message = `Module "${name}" must not import another module; move shared code to src/shared (README rule 9).`;
  return [1, 2, 3].map(depth => ({
    files: [`src/modules/${name}/${'*/'.repeat(depth - 1)}*.{ts,tsx}`],
    rules: {
      'no-restricted-imports': ['error', {
        patterns: [
          {group: others.flatMap(other => [`${'../'.repeat(depth)}${other}`, `${'../'.repeat(depth)}${other}/**`]), message},
          {group: ['**/features', '**/features/**'], message: 'Modules must not import the legacy src/features code; move shared code to src/shared.'},
        ],
      }],
    },
  }));
});

export default tseslint.config(
  {ignores: ['dist', 'node_modules', 'playwright-report', 'test-results', 'src/api/generated']},
  eslint.configs.recommended,
  {files: ['scripts/**/*.mjs'], languageOptions: {globals: globals.node}},
  ...tseslint.configs.recommended,
  {
    files: ['**/*.{ts,tsx}'],
    languageOptions: {
      ecmaVersion: 2022,
      globals: {...globals.browser, ...globals.node},
      parserOptions: {tsconfigRootDir: import.meta.dirname},
    },
    plugins: {'react-hooks': hooks, 'react-refresh': refresh},
    rules: {
      ...hooks.configs.recommended.rules,
      ...refresh.configs.vite.rules,
      'react-refresh/only-export-components': 'off',
      'react-hooks/incompatible-library': 'off',
    },
  },
  ...isolation,
);
