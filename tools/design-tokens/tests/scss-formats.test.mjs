import assert from 'node:assert/strict';
import { test } from 'node:test';
import { renderScssCustomProperties } from '../src/formats/scss-custom-properties.mjs';
import { renderScssFontFaces } from '../src/formats/scss-font-faces.mjs';
import { fixtureTokens } from './fixture-tokens.mjs';

const stylesheet = renderScssCustomProperties(fixtureTokens);

test('declares every property inside one root rule', () => {
  assert.ok(stylesheet.startsWith(':root {\n'));
  assert.ok(stylesheet.endsWith('}\n'));
});

test('writes dark theme colors with web alpha order and skips the light theme', () => {
  assert.match(stylesheet, /--color-background-canvas: #0d0d0f;/);
  assert.match(stylesheet, /--color-background-scrim: #000000a8;/);
  assert.match(stylesheet, /--color-status-information-soft: #12213a;/);
  assert.doesNotMatch(stylesheet, /#f5f5f7/);
  assert.doesNotMatch(stylesheet, /primitive/);
});

test('writes dimensions in pixels and font families with quoted names that contain spaces', () => {
  assert.match(stylesheet, /--space-8: 8px;/);
  assert.match(stylesheet, /--radius-extra-small: 4px;/);
  assert.match(stylesheet, /--font-family-sans: Inter, Roboto, sans-serif;/);
  assert.match(stylesheet, /--font-family-monospace: 'JetBrains Mono', monospace;/);
});

test('splits a text style into five properties', () => {
  assert.match(stylesheet, /--typography-title-large-font-family: Inter, Roboto, sans-serif;/);
  assert.match(stylesheet, /--typography-title-large-font-weight: 600;/);
  assert.match(stylesheet, /--typography-title-large-font-size: 20px;/);
  assert.match(stylesheet, /--typography-title-large-line-height: 28px;/);
  assert.match(stylesheet, /--typography-title-large-letter-spacing: -0.2px;/);
});

test('writes layered shadows, durations, easing curves and plain numbers', () => {
  assert.match(
    stylesheet,
    /--shadow-popover: 0px 8px 24px -4px #00000059, 0px 1px 3px 0px #00000040;/,
  );
  assert.match(stylesheet, /--motion-duration-fast: 120ms;/);
  assert.match(stylesheet, /--motion-easing-decelerate: cubic-bezier\(0, 0, 0.2, 1\);/);
  assert.match(stylesheet, /--motion-progress-updates-per-second: 4;/);
  assert.match(stylesheet, /--icon-stroke-width: 1.75;/);
});

test('declares one font face for every bundled file, loaded from the local fonts folder', () => {
  const fontFaces = renderScssFontFaces();

  assert.equal(fontFaces.match(/@font-face/g).length, 6);
  assert.match(fontFaces, /url\('\.\/fonts\/Inter-SemiBold\.woff2'\) format\('woff2'\)/);
  assert.match(fontFaces, /font-family: 'JetBrains Mono';/);
  assert.doesNotMatch(fontFaces, /https?:/);
  assert.equal(fontFaces.match(/font-display: swap;/g).length, 6);
  assert.doesNotMatch(fontFaces, /font-display: block/);
});
