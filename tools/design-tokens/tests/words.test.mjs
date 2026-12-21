import assert from 'node:assert/strict';
import { test } from 'node:test';
import {
  splitIntoWords,
  splitPathIntoWords,
  toCamelCase,
  toKebabCase,
  toPascalCase,
  toSnakeCase,
} from '../src/words.mjs';

test('splits camel case segments into lower case words', () => {
  assert.deepEqual(splitIntoWords('doubleExtraLarge'), ['double', 'extra', 'large']);
  assert.deepEqual(splitIntoWords('onPrimary'), ['on', 'primary']);
});

test('keeps a numeric segment as one word and splits letters from digits', () => {
  assert.deepEqual(splitIntoWords('8'), ['8']);
  assert.deepEqual(splitIntoWords('space8'), ['space', '8']);
});

test('joins the words of a whole path', () => {
  assert.deepEqual(splitPathIntoWords(['motion', 'pageTransitionOffset']), [
    'motion',
    'page',
    'transition',
    'offset',
  ]);
});

test('formats words in each naming style', () => {
  const words = ['screen', 'padding', 'phone'];

  assert.equal(toKebabCase(words), 'screen-padding-phone');
  assert.equal(toSnakeCase(words), 'screen_padding_phone');
  assert.equal(toPascalCase(words), 'ScreenPaddingPhone');
  assert.equal(toCamelCase(words), 'screenPaddingPhone');
  assert.equal(toCamelCase(['space', '8']), 'space8');
});
