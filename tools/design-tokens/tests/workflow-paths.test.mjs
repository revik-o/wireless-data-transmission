import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { listFontFamilies } from '../src/font-catalog.mjs';
import { listIconOutputPaths } from '../src/icons/icon-output-targets.mjs';
import { listOutputPaths, repositoryRoot } from '../src/output-targets.mjs';

const workflow = readFileSync(`${repositoryRoot}.github/workflows/design-tokens.yml`, 'utf8');
const EXTRA_REQUIRED_PATHS = [
  'design/tokens.json',
  'tools/design-tokens/package.json',
  'design/icons/send.svg',
  '.github/workflows/design-tokens.yml',
];

function readPathFilters(eventName) {
  const eventBlock = new RegExp(`^  ${eventName}:\\n([\\s\\S]*?)(?=^  [a-z_]+:|^[a-z]+:)`, 'm');
  const block = eventBlock.exec(workflow)[1];
  const pathsBlock = block.slice(block.indexOf('    paths:\n'));
  return [...pathsBlock.matchAll(/^ {6}- (\S+)$/gm)].map((match) => match[1]);
}

function toExpression(pattern) {
  const escaped = pattern.replace(/[.+^${}()|[\]\\]/g, '\\$&');
  return new RegExp(
    `^${escaped.replaceAll('**', '\u0000').replaceAll('*', '[^/]*').replaceAll('\u0000', '.*')}$`,
  );
}

function isCovered(filters, path) {
  return filters.some((filter) => toExpression(filter).test(path));
}

function listFontPaths() {
  return listFontFamilies().flatMap((entry) =>
    entry.faces.flatMap((face) => [
      `desktop/frontend/src/fonts/${face.webFile}`,
      `android/design-resources/src/main/res/font/${face.androidResource}.ttf`,
    ]),
  );
}

test('the push and pull request filters are the same list', () => {
  assert.deepEqual(readPathFilters('push'), readPathFilters('pull_request'));
});

test('the filters cover every generated file, every font file and the generator inputs', () => {
  for (const eventName of ['push', 'pull_request']) {
    const filters = readPathFilters(eventName);

    assert.ok(filters.length > 0);
    for (const path of [
      ...listOutputPaths(),
      ...listIconOutputPaths(),
      ...listFontPaths(),
      ...EXTRA_REQUIRED_PATHS,
    ]) {
      assert.ok(isCovered(filters, path), `${eventName} filters miss ${path}`);
    }
  }
});

test('the staleness step compares the whole working tree and not a typed list of paths', () => {
  assert.match(workflow, /git status --porcelain/);
  assert.doesNotMatch(workflow, /generated_paths/);
});
