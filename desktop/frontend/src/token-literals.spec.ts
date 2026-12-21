import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const HEXADECIMAL_COLOR = /#[0-9a-f]{6}(?:[0-9a-f]{2})?\b/gi;
const CUSTOM_PROPERTY = /--([a-z0-9-]+):\s*([^;]+);/g;

const indexHtml = readFileSync(resolve('src/index.html'), 'utf8');
const generatedTokens = readFileSync(resolve('src/design-tokens.scss'), 'utf8');
const stylesheet = readFileSync(resolve('src/styles.scss'), 'utf8');

const namedColorExceptions: Record<string, string> = {
  '#191919': 'plate of the owner launcher icon',
  '#ffffff': 'glyph of the owner launcher icon and the text on the hovered close button',
  '#cc3333': 'hover color of the close button, a primitive that no theme token uses',
};

function readCustomProperties(source: string): Map<string, string> {
  return new Map(
    [...source.matchAll(CUSTOM_PROPERTY)].map((match) => [match[1] ?? '', (match[2] ?? '').trim()]),
  );
}

function readColors(source: string): string[] {
  return [...source.matchAll(HEXADECIMAL_COLOR)].map((match) => match[0].toLowerCase());
}

function readRuleDeclarations(styleText: string, selector: string): string {
  const rule = new RegExp(`${selector}\\s*\\{([^}]*)\\}`).exec(styleText);
  return rule?.[1] ?? '';
}

const tokenProperties = readCustomProperties(generatedTokens);
const tokenColors = new Set(
  [...tokenProperties.entries()]
    .filter(([name]) => name.startsWith('color-'))
    .map(([, value]) => value),
);
const splashStyleText =
  new DOMParser().parseFromString(indexHtml, 'text/html').querySelector('style')?.textContent ?? '';

function tokenColor(name: string): string {
  const value = tokenProperties.get(name);
  expect(value).toBeDefined();
  return value ?? '';
}

describe('literal colors outside the generated token file', () => {
  test('every color of the splash is a design token or a named exception', () => {
    const splashColors = new Set(readColors(indexHtml));

    expect(splashColors.size).toBeGreaterThan(0);
    for (const color of splashColors) {
      expect(tokenColors.has(color) || color in namedColorExceptions).toBe(true);
    }
  });

  test('the splash draws the canvas, the primary text and the secondary text of the tokens', () => {
    const splashRule = readRuleDeclarations(splashStyleText, '#startup-splash');
    const statusRule = readRuleDeclarations(splashStyleText, '#startup-splash-status');
    const titleBarRule = readRuleDeclarations(splashStyleText, '#startup-splash-title-bar');

    expect(splashRule).toContain(`background: ${tokenColor('color-background-canvas')};`);
    expect(splashRule).toContain(`color: ${tokenColor('color-text-primary')};`);
    expect(titleBarRule).toContain(`background: ${tokenColor('color-background-canvas')};`);
    expect(statusRule).toContain(`color: ${tokenColor('color-text-secondary')};`);
  });

  test('the owner launcher icon colors on the splash are named exceptions', () => {
    const plate = /<rect[^>]*fill="(#[0-9a-f]{6})"/i.exec(indexHtml)?.[1];
    const glyph = /<g[^>]*fill="(#[0-9a-f]{6})"/i.exec(indexHtml)?.[1];

    expect(plate).toBeDefined();
    expect(glyph).toBeDefined();
    expect(namedColorExceptions[plate ?? '']).toBeDefined();
    expect(namedColorExceptions[glyph ?? '']).toBeDefined();
  });

  test('styles.scss copies no token value: its colors are named exceptions', () => {
    const stylesheetColors = readColors(stylesheet);

    expect(stylesheetColors.length).toBeGreaterThan(0);
    for (const color of stylesheetColors) {
      expect(color in namedColorExceptions).toBe(true);
    }
    expect(stylesheet).toContain('--color-logo: #ffffff;');
    expect(stylesheet).toContain('--color-text-strong: #ffffff;');
    expect(stylesheet).toContain('--color-danger-strong: #cc3333;');
  });

  test('every named exception is still used', () => {
    const usedColors = new Set([...readColors(indexHtml), ...readColors(stylesheet)]);

    for (const color of Object.keys(namedColorExceptions)) {
      expect(usedColors.has(color)).toBe(true);
    }
  });
});
