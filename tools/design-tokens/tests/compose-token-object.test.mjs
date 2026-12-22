import assert from 'node:assert/strict';
import { test } from 'node:test';
import { renderComposeTokenObject } from '../src/formats/compose-token-object.mjs';
import { fixtureTokens } from './fixture-tokens.mjs';

const source = renderComposeTokenObject(fixtureTokens);

test('declares one object in the design system package', () => {
  assert.ok(source.startsWith('package com.revik.wdt.uimodern.designsystem\n'));
  assert.match(source, /\nobject WdtDesignTokens \{\n/);
});

test('writes colors with the alpha byte first', () => {
  assert.match(source, /val backgroundCanvas = Color\(0xFF0D0D0F\)/);
  assert.match(source, /val backgroundScrim = Color\(0xA8000000\)/);
});

test('writes dimensions as dp and groups motion and icon tokens by their prefix', () => {
  assert.match(source, /object Dimensions \{[\s\S]*val space8 = 8\.dp/);
  assert.match(source, /object Motion \{[\s\S]*const val DURATION_FAST = 120/);
  assert.match(source, /val easingDecelerate = CubicBezierEasing\(0f, 0f, 0\.2f, 1f\)/);
  assert.match(source, /val pageTransitionOffset = 24\.dp/);
  assert.match(source, /const val PROGRESS_UPDATES_PER_SECOND = 4\n/);
  assert.match(source, /const val OFFLINE_DEVICE_OPACITY = 0\.55f/);
  assert.match(
    source,
    /object Icons \{[\s\S]*val size = 24\.dp[\s\S]*const val STROKE_WIDTH = 1\.75f/,
  );
});

test('builds font families from the bundled font resources', () => {
  assert.match(
    source,
    /val sans =\n\s+FontFamily\(\n\s+Font\(R\.font\.inter_regular, FontWeight\.W400\),/,
  );
  assert.match(source, /Font\(R\.font\.jetbrains_mono_medium, FontWeight\.W500\),/);
});

test('writes a text style with a negative letter spacing in parentheses', () => {
  assert.match(source, /val titleLarge =\n\s+TextStyle\(/);
  assert.match(source, /fontFamily = FontFamilies\.sans,/);
  assert.match(source, /fontWeight = FontWeight\.W600,/);
  assert.match(source, /letterSpacing = \(-0\.2\)\.sp,/);
  assert.match(source, /fontFamily = FontFamilies\.monospace,/);
});

test('leaves shadows to the desktop', () => {
  assert.doesNotMatch(source, /[Ss]hadow/);
});
