import assert from 'node:assert/strict';
import { test } from 'node:test';
import {
  formatAndroidColor,
  formatKotlinColor,
  formatWebColor,
  parseColor,
} from '../src/color.mjs';

test('parses an opaque color with full alpha', () => {
  assert.deepEqual(parseColor('#0D0D0F'), { red: 13, green: 13, blue: 15, alpha: 255 });
});

test('parses a color whose last byte is the alpha channel', () => {
  assert.deepEqual(parseColor('#000000a8'), { red: 0, green: 0, blue: 0, alpha: 168 });
});

test('rejects text that is not a hexadecimal color', () => {
  assert.throws(() => parseColor('rgb(1, 2, 3)'), /Unsupported color value/);
  assert.throws(() => parseColor('#fff'), /Unsupported color value/);
});

test('writes the web order red, green, blue, alpha and omits full alpha', () => {
  assert.equal(formatWebColor(parseColor('#0d0d0f')), '#0d0d0f');
  assert.equal(formatWebColor(parseColor('#000000a8')), '#000000a8');
});

test('writes the Android order alpha, red, green, blue', () => {
  assert.equal(formatAndroidColor(parseColor('#0d0d0f')), '#0d0d0f');
  assert.equal(formatAndroidColor(parseColor('#000000a8')), '#a8000000');
});

test('writes a Kotlin color literal with the alpha first and always four bytes', () => {
  assert.equal(formatKotlinColor(parseColor('#0d0d0f')), 'Color(0xFF0D0D0F)');
  assert.equal(formatKotlinColor(parseColor('#000000a8')), 'Color(0xA8000000)');
});
