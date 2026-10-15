import {execFileSync} from 'node:child_process';
import {readFileSync, rmSync} from 'node:fs';
import {join} from 'node:path';

const output = join(process.cwd(), '.generated-schema.check.ts');
try {
  execFileSync(process.execPath, [
    'node_modules/openapi-typescript/bin/cli.js',
    '../../specs/004-l5-m01-management-gateway/contracts/openapi-management-gateway-v1.yaml',
    '-o', output,
  ], {stdio: 'inherit'});
  const committed = readFileSync('src/api/generated/schema.ts', 'utf8');
  const fresh = readFileSync(output, 'utf8');
  if (committed !== fresh) {
    throw new Error('OpenAPI-generated client types are stale; run npm run generate:api');
  }
} finally {
  rmSync(output, {force: true});
}
