import assert from 'node:assert/strict';
import { test } from 'node:test';
import { findViolations, isExpressionAllowed, packageNameOf } from './license-policy.mjs';

const policy = {
  shippedLicenses: ['MIT', 'Apache-2.0', 'BSD-3-Clause'],
  buildAndTestExtraLicenses: ['CC-BY-4.0', 'EPL-2.0'],
  exceptions: [{ packageName: 'tslib', license: '0BSD', tree: 'production' }],
};

function lockfileOf(packages) {
  return { packages: { '': { name: 'root' }, ...packages } };
}

test('a single allowed license passes and an unknown one fails', () => {
  assert.equal(isExpressionAllowed('MIT', policy.shippedLicenses), true);
  assert.equal(isExpressionAllowed('GPL-3.0-only', policy.shippedLicenses), false);
});

test('an OR expression needs one allowed alternative', () => {
  assert.equal(isExpressionAllowed('GPL-3.0-only OR MIT', policy.shippedLicenses), true);
  assert.equal(isExpressionAllowed('GPL-3.0-only OR LGPL-3.0-only', policy.shippedLicenses), false);
});

test('an AND expression needs every operand allowed', () => {
  assert.equal(isExpressionAllowed('(Apache-2.0 AND BSD-3-Clause)', policy.shippedLicenses), true);
  assert.equal(isExpressionAllowed('(Apache-2.0 AND GPL-2.0-only)', policy.shippedLicenses), false);
});

test('a WITH exception is matched as one license name', () => {
  const allowed = ['GPL-2.0-only WITH Classpath-exception-2.0'];
  assert.equal(isExpressionAllowed('GPL-2.0-only WITH Classpath-exception-2.0', allowed), true);
  assert.equal(isExpressionAllowed('GPL-2.0-only', allowed), false);
});

test('a malformed expression is rejected', () => {
  assert.throws(() => isExpressionAllowed('MIT OR', policy.shippedLicenses));
  assert.throws(() => isExpressionAllowed('(MIT', policy.shippedLicenses));
});

test('the package name is the part after the last node_modules segment', () => {
  assert.equal(packageNameOf('node_modules/@angular/core'), '@angular/core');
  assert.equal(packageNameOf('node_modules/a/node_modules/b'), 'b');
});

test('a license allowed only for the build and test tree fails in the production tree', () => {
  const lockfile = lockfileOf({
    'node_modules/data-package': { version: '1.0.0', license: 'CC-BY-4.0' },
  });
  const violations = findViolations(lockfile, policy);
  assert.deepEqual(violations, [
    { packageName: 'data-package', version: '1.0.0', tree: 'production', license: 'CC-BY-4.0' },
  ]);
});

test('the same license passes in the development tree', () => {
  const lockfile = lockfileOf({
    'node_modules/data-package': { version: '1.0.0', license: 'CC-BY-4.0', dev: true },
  });
  assert.deepEqual(findViolations(lockfile, policy), []);
});

test('a forbidden license fails in both trees', () => {
  const lockfile = lockfileOf({
    'node_modules/copyleft-production': { version: '1.0.0', license: 'GPL-3.0-only' },
    'node_modules/copyleft-development': { version: '2.0.0', license: 'AGPL-3.0-only', dev: true },
  });
  const trees = findViolations(lockfile, policy).map((violation) => violation.tree);
  assert.deepEqual(trees, ['production', 'development']);
});

test('a package without a declared license fails', () => {
  const lockfile = lockfileOf({ 'node_modules/unlicensed': { version: '1.0.0' } });
  assert.equal(findViolations(lockfile, policy)[0].license, 'none declared');
});

test('an exception of the production tree does not cover the development tree', () => {
  const lockfile = lockfileOf({
    'node_modules/tslib': { version: '2.9.1', license: '0BSD', dev: true },
  });
  assert.equal(findViolations(lockfile, policy).length, 1);
});

test('an exception names the package, the license and the tree', () => {
  const accepted = lockfileOf({ 'node_modules/tslib': { version: '2.9.1', license: '0BSD' } });
  const otherLicense = lockfileOf({
    'node_modules/tslib': { version: '2.9.1', license: 'GPL-2.0-only' },
  });
  const otherPackage = lockfileOf({
    'node_modules/another': { version: '1.0.0', license: '0BSD' },
  });
  assert.deepEqual(findViolations(accepted, policy), []);
  assert.equal(findViolations(otherLicense, policy).length, 1);
  assert.equal(findViolations(otherPackage, policy).length, 1);
});
