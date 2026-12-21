import assert from 'node:assert/strict';
import { test } from 'node:test';
import {
  buildKeepAttribute,
  renderAndroidColors,
  renderAndroidDimensions,
  renderAndroidTextAppearances,
} from '../src/formats/android-resources.mjs';
import { fixtureTokens } from './fixture-tokens.mjs';

test('writes colors in the alpha first order', () => {
  const colors = renderAndroidColors(fixtureTokens);

  assert.match(colors, /<color name="color_background_canvas">#0d0d0f<\/color>/);
  assert.match(colors, /<color name="color_background_scrim">#a8000000<\/color>/);
  assert.doesNotMatch(colors, /f5f5f7/);
});

test('starts every file with the XML declaration and no comment', () => {
  for (const content of [
    renderAndroidColors(fixtureTokens),
    renderAndroidDimensions(fixtureTokens),
    renderAndroidTextAppearances(fixtureTokens, false),
  ]) {
    assert.ok(content.startsWith('<?xml version="1.0" encoding="utf-8"?>\n<resources'));
    assert.doesNotMatch(content, /<!--/);
  }
});

test('writes layout sizes in dp, text sizes in sp, durations as integers and fractions as floats', () => {
  const dimensions = renderAndroidDimensions(fixtureTokens);

  assert.match(dimensions, /<dimen name="space_8">8dp<\/dimen>/);
  assert.match(dimensions, /<dimen name="typography_title_large_font_size">20sp<\/dimen>/);
  assert.match(dimensions, /<dimen name="typography_title_large_line_height">28sp<\/dimen>/);
  assert.match(dimensions, /<integer name="motion_duration_fast">120<\/integer>/);
  assert.match(dimensions, /<integer name="motion_progress_updates_per_second">4<\/integer>/);
  assert.match(
    dimensions,
    /<item name="motion_offline_device_opacity" type="dimen" format="float">0.55<\/item>/,
  );
  assert.doesNotMatch(dimensions, /shadow/);
});

test('points a text appearance at the bundled font file for its weight through the AppCompat attribute only', () => {
  const appearances = renderAndroidTextAppearances(fixtureTokens, false);

  assert.match(appearances, /<style name="TextAppearance.Wdt.TitleLarge" parent="">/);
  assert.doesNotMatch(appearances, /android:fontFamily/);
  assert.match(appearances, /<item name="fontFamily">@font\/inter_semibold<\/item>/);
  assert.match(appearances, /<item name="fontFamily">@font\/jetbrains_mono_medium<\/item>/);
  assert.doesNotMatch(appearances, /letterSpacing/);
});

test('adds the letter spacing in em only for the API 21 variant', () => {
  const appearances = renderAndroidTextAppearances(fixtureTokens, true);

  assert.match(appearances, /<item name="android:letterSpacing">-0.01<\/item>/);
  assert.match(appearances, /<item name="android:letterSpacing">0<\/item>/);
});

test('fails for a text weight without a bundled font file', () => {
  const missingWeight = [
    {
      path: ['typography', 'odd'],
      $type: 'typography',
      $value: {
        fontFamily: ['Inter'],
        fontWeight: 300,
        fontSize: '10px',
        lineHeight: '12px',
        letterSpacing: '0px',
      },
    },
  ];

  assert.throws(
    () => renderAndroidTextAppearances(missingWeight, false),
    /No bundled font file for Inter at weight 300/,
  );
});

function readKeepPatterns(content) {
  const attribute = /tools:keep="([^"]*)"/.exec(content)[1];
  return attribute.split(',');
}

function readResourceNames(content) {
  const names = [...content.matchAll(/^ {4}<(?:color|dimen|integer|item|style) name="([^"]+)"/gm)];
  return names.map((match) => match[1]);
}

function matchesPattern(pattern, resourceName) {
  const [, , prefix] = /^@([a-z]+)\/(.*)\*$/.exec(pattern);
  return resourceName.startsWith(prefix);
}

test('keeps only the resources of its own file by exact group prefix', () => {
  assert.deepEqual(readKeepPatterns(renderAndroidColors(fixtureTokens)), ['@color/color_*']);
  assert.deepEqual(readKeepPatterns(renderAndroidTextAppearances(fixtureTokens, false)), [
    '@style/TextAppearance.Wdt.*',
  ]);
  assert.deepEqual(readKeepPatterns(renderAndroidDimensions(fixtureTokens)), [
    '@dimen/space_*',
    '@dimen/radius_*',
    '@dimen/typography_*',
    '@integer/motion_*',
    '@dimen/motion_*',
    '@dimen/icon_*',
  ]);
});

test('every keep pattern of a file matches a resource of that file, and every resource is kept', () => {
  for (const content of [
    renderAndroidColors(fixtureTokens),
    renderAndroidDimensions(fixtureTokens),
    renderAndroidTextAppearances(fixtureTokens, true),
  ]) {
    const patterns = readKeepPatterns(content);
    const names = readResourceNames(content);

    assert.ok(names.length > 0);
    for (const pattern of patterns) {
      assert.ok(
        names.some((name) => matchesPattern(pattern, name)),
        `${pattern} matches nothing`,
      );
    }
    for (const name of names) {
      assert.ok(
        patterns.some((pattern) => matchesPattern(pattern, name)),
        `${name} is not kept`,
      );
    }
    assert.doesNotMatch(content, /tools:keep="[^"]*@[a-z]+\/\*[",]/);
  }
});

test('refuses a resource that belongs to no declared group', () => {
  assert.throws(
    () => buildKeepAttribute([{ type: 'dimen', name: 'stray_value' }], ['space_']),
    /stray_value has no declared group prefix/,
  );
});
