import assert from 'node:assert/strict';
import { test } from 'node:test';
import { findBundleViolations, packageNameOfBundleInput } from './bundle-policy.mjs';

const policy = {
  exceptions: [
    { packageName: 'caniuse-lite', license: 'CC-BY-4.0', tree: 'production' },
    { packageName: 'dev-only-tool', license: 'EPL-2.0', tree: 'development' },
  ],
};

test('the package name of a plain and a scoped input', () => {
  assert.equal(packageNameOfBundleInput('node_modules/rxjs/dist/esm/index.js'), 'rxjs');
  assert.equal(
    packageNameOfBundleInput('node_modules/@angular/core/fesm2022/core.mjs'),
    '@angular/core',
  );
});

test('the package name of a nested input is the innermost package', () => {
  assert.equal(packageNameOfBundleInput('node_modules/a/node_modules/b/lib/index.js'), 'b');
});

test('an input outside node_modules has no package name', () => {
  assert.equal(packageNameOfBundleInput('src/app/main.ts'), undefined);
});

test('an input of a production tree exception fails the bundle check', () => {
  const violations = findBundleViolations(
    ['src/main.ts', 'node_modules/caniuse-lite/data/agents.js'],
    policy,
  );
  assert.deepEqual(violations, [
    { inputPath: 'node_modules/caniuse-lite/data/agents.js', packageName: 'caniuse-lite' },
  ]);
});

test('inputs of ordinary packages and of a development tree exception pass', () => {
  const violations = findBundleViolations(
    [
      'node_modules/@angular/core/fesm2022/core.mjs',
      'node_modules/dev-only-tool/index.js',
      'src/main.ts',
    ],
    policy,
  );
  assert.deepEqual(violations, []);
});
