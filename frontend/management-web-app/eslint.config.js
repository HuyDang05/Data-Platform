import eslint from '@eslint/js';
import globals from 'globals';
import hooks from 'eslint-plugin-react-hooks';
import refresh from 'eslint-plugin-react-refresh';
import tseslint from 'typescript-eslint';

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
);
