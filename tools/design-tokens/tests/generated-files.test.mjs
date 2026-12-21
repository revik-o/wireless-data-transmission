import assert from 'node:assert/strict';
import { existsSync, mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { extname, join } from 'node:path';
import { after, before, test } from 'node:test';
import { listFontFamilies } from '../src/font-catalog.mjs';
import { generateDesignTokens } from '../src/generate-design-tokens.mjs';
import { listOutputPaths, repositoryRoot } from '../src/output-targets.mjs';

const COMMENT_MARKERS_BY_EXTENSION = {
  '.xml': [/<!--/],
  '.kt': [/\/\*/, /\/\//],
  '.scss': [/\/\*/, /\/\//],
};
const FONT_DIRECTORIES = {
  web: 'desktop/frontend/src/fonts/',
  android: 'android/design-fonts/src/main/res/font/',
};

let scratchRoot;

before(async () => {
  scratchRoot = `${mkdtempSync(join(tmpdir(), 'wdt-design-tokens-'))}/`;
  await generateDesignTokens(scratchRoot);
});

after(() => {
  rmSync(scratchRoot, { recursive: true, force: true });
});

test('the committed outputs equal a fresh generation byte for byte', () => {
  for (const outputPath of listOutputPaths()) {
    const committed = readFileSync(`${repositoryRoot}${outputPath}`);
    const generated = readFileSync(`${scratchRoot}${outputPath}`);

    assert.ok(committed.equals(generated), `${outputPath} is stale: run npm run generate`);
  }
});

test('no output carries a comment or a header', () => {
  for (const outputPath of listOutputPaths()) {
    const content = readFileSync(`${scratchRoot}${outputPath}`, 'utf8');

    for (const marker of COMMENT_MARKERS_BY_EXTENSION[extname(outputPath)]) {
      assert.doesNotMatch(content, marker, `${outputPath} contains ${marker}`);
    }
    assert.doesNotMatch(content, /auto-generated|Do not edit/i);
  }
});

test('every bundled font file exists in the web folder and in the shared Android font module', () => {
  for (const entry of listFontFamilies()) {
    for (const face of entry.faces) {
      assert.ok(
        existsSync(`${repositoryRoot}${FONT_DIRECTORIES.web}${face.webFile}`),
        face.webFile,
      );
      assert.ok(
        existsSync(`${repositoryRoot}${FONT_DIRECTORIES.android}${face.androidResource}.ttf`),
        face.androidResource,
      );
    }
  }
});

test('the generator reads only the dark theme', () => {
  const colors = readFileSync(
    `${scratchRoot}android/ui-legacy/src/main/res/values/design_tokens_colors.xml`,
    'utf8',
  );

  assert.match(colors, /<color name="color_background_canvas">#0d0d0f<\/color>/);
  assert.doesNotMatch(colors, /f5f5f7<\/color>\s*<color name="color_background_surface/);
});
