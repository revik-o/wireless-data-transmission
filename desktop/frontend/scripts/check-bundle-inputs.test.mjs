import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';

const scriptPath = new URL('./check-bundle-inputs.mjs', import.meta.url).pathname;

function runCheck(outputDirectory, policyPath) {
  return spawnSync(process.execPath, [scriptPath, outputDirectory, policyPath], {
    encoding: 'utf8',
  });
}

function fixture(inputPaths) {
  const directory = mkdtempSync(join(tmpdir(), 'bundle-inputs-'));
  const policyPath = join(directory, 'policy.json');
  writeFileSync(
    policyPath,
    JSON.stringify({
      exceptions: [{ packageName: 'caniuse-lite', license: 'CC-BY-4.0', tree: 'production' }],
    }),
  );
  if (inputPaths !== undefined) {
    const inputs = Object.fromEntries(inputPaths.map((inputPath) => [inputPath, {}]));
    writeFileSync(join(directory, 'browser-stats.json'), JSON.stringify({ inputs, outputs: {} }));
  }
  return { directory, policyPath };
}

test('a missing statistics file fails with exit code 1', () => {
  const { directory, policyPath } = fixture(undefined);
  const result = runCheck(directory, policyPath);
  assert.equal(result.status, 1);
  assert.match(result.stderr, /stats-json/);
});

test('a bundle input inside a production tree exception fails with exit code 1', () => {
  const { directory, policyPath } = fixture(['node_modules/caniuse-lite/data/agents.js']);
  const result = runCheck(directory, policyPath);
  assert.equal(result.status, 1);
  assert.match(result.stderr, /caniuse-lite/);
});

test('a clean bundle passes with exit code 0', () => {
  const { directory, policyPath } = fixture(['node_modules/@angular/core/fesm2022/core.mjs']);
  assert.equal(runCheck(directory, policyPath).status, 0);
});
