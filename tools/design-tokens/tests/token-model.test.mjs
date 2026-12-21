import assert from 'node:assert/strict';
import { test } from 'node:test';
import { buildTokenModel, selectTokens } from '../src/token-model.mjs';
import { fixtureTokens } from './fixture-tokens.mjs';

const model = buildTokenModel(fixtureTokens);

test('drops primitives and the light theme', () => {
  const colorNames = selectTokens(model, 'color').map((token) => token.words.join('-'));

  assert.deepEqual(colorNames, [
    'color-background-canvas',
    'color-background-scrim',
    'color-status-information-soft',
  ]);
});

test('names dimensions without their group prefix', () => {
  const dimensionNames = selectTokens(model, 'dimension').map((token) => token.words.join('-'));

  assert.deepEqual(dimensionNames, [
    'space-8',
    'radius-extra-small',
    'motion-page-transition-offset',
    'icon-size',
  ]);
});

test('reads typography with its primary family and numeric measures', () => {
  const [titleLarge] = selectTokens(model, 'typography');

  assert.deepEqual(titleLarge.words, ['typography', 'title', 'large']);
  assert.equal(titleLarge.style.primaryFamily, 'Inter');
  assert.equal(titleLarge.style.letterSpacing, -0.2);
});

test('rejects a token type that no format knows', () => {
  assert.throws(
    () => buildTokenModel([{ path: ['x'], $type: 'gradient', $value: [] }]),
    /Unsupported token type gradient at x/,
  );
});
