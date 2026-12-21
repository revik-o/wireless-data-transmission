import assert from 'node:assert/strict';
import { test } from 'node:test';
import { findSourceViolations } from './lock-source-policy.mjs';

const registryEntry = {
  version: '1.0.0',
  resolved: 'https://registry.npmjs.org/a/-/a-1.0.0.tgz',
  integrity: 'sha512-abc',
};

function lockfileOf(packages) {
  return { packages: { '': { name: 'root' }, ...packages } };
}

test('registry packages with an integrity value pass', () => {
  assert.deepEqual(findSourceViolations(lockfileOf({ 'node_modules/a': registryEntry })), []);
});

test('a git source fails', () => {
  const lockfile = lockfileOf({
    'node_modules/a': { ...registryEntry, resolved: 'git+ssh://git@github.com/owner/a.git#abc' },
  });
  assert.equal(findSourceViolations(lockfile)[0].lockPath, 'node_modules/a');
});

test('a tarball URL outside the registry fails', () => {
  const lockfile = lockfileOf({
    'node_modules/a': { ...registryEntry, resolved: 'https://example.org/a-1.0.0.tgz' },
  });
  assert.equal(findSourceViolations(lockfile).length, 1);
});

test('a look-alike registry host fails', () => {
  const lockfile = lockfileOf({
    'node_modules/a': {
      ...registryEntry,
      resolved: 'https://registry.npmjs.org.evil.example/a.tgz',
    },
  });
  assert.equal(findSourceViolations(lockfile).length, 1);
});

test('a missing resolved value and a missing integrity value fail', () => {
  const lockfile = lockfileOf({
    'node_modules/a': { version: '1.0.0', integrity: 'sha512-abc' },
    'node_modules/b': { ...registryEntry, integrity: undefined },
  });
  assert.deepEqual(
    findSourceViolations(lockfile).map((violation) => violation.lockPath),
    ['node_modules/a', 'node_modules/b'],
  );
});

test('links, workspace members and bundled packages are handled explicitly', () => {
  const lockfile = lockfileOf({
    'node_modules/linked': { resolved: 'packages/linked', link: true },
    'packages/linked': { version: '1.0.0' },
    'node_modules/a/node_modules/bundled': { version: '1.0.0', inBundle: true },
  });
  assert.deepEqual(findSourceViolations(lockfile), []);
});
