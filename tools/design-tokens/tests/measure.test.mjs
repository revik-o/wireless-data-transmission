import assert from 'node:assert/strict';
import { test } from 'node:test';
import { formatKotlinFloat, formatKotlinScaledNumber, parseMeasure } from '../src/measure.mjs';

test('parses pixels and milliseconds with sign and fraction', () => {
  assert.equal(parseMeasure('24px', 'px'), 24);
  assert.equal(parseMeasure('-0.42px', 'px'), -0.42);
  assert.equal(parseMeasure('120ms', 'ms'), 120);
});

test('rejects a value in another unit', () => {
  assert.throws(() => parseMeasure('1rem', 'px'), /Expected a value in px/);
  assert.throws(() => parseMeasure('120ms', 'px'), /Expected a value in px/);
});

test('writes a negative Kotlin scaled number inside parentheses', () => {
  assert.equal(formatKotlinScaledNumber(20, 'sp'), '20.sp');
  assert.equal(formatKotlinScaledNumber(-0.2, 'sp'), '(-0.2).sp');
});

test('writes Kotlin floats with the f suffix', () => {
  assert.equal(formatKotlinFloat(0), '0f');
  assert.equal(formatKotlinFloat(0.2), '0.2f');
});
