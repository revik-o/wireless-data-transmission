import { startupSplashFadeMilliseconds } from './app/startup/startup-splash-elements';
import tokens from '../../../design/tokens.json';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const indexHtml = readFileSync(resolve('src/index.html'), 'utf8');
const stylesheet = readFileSync(resolve('src/styles.scss'), 'utf8');

function darkCanvasColor(): string {
  expect(tokens.theme.dark.background.canvas.$value).toBe('{primitive.color.gray.950}');
  return tokens.primitive.color.gray['950'].$value.toLowerCase();
}

describe('index.html', () => {
  const splashDocument = new DOMParser().parseFromString(indexHtml, 'text/html');

  test('uses the dark canvas color of the design tokens for the page and the splash', () => {
    const canvasColor = darkCanvasColor();
    const styleText = splashDocument.querySelector('style')?.textContent ?? '';

    const backgroundColors = [...styleText.matchAll(/background:\s*(#[0-9a-f]{6})/gi)].map(
      (match) => match[1]?.toLowerCase(),
    );

    expect(backgroundColors).toHaveLength(3);
    expect(new Set(backgroundColors)).toEqual(new Set([canvasColor]));
    expect(stylesheet).toContain(`--color-canvas: ${canvasColor};`);
  });

  test('declares the dark color scheme', () => {
    expect(splashDocument.querySelector('meta[name="color-scheme"]')?.getAttribute('content')).toBe(
      'dark',
    );
  });

  test('contains no style attribute, which the strict content security policy blocks', () => {
    expect(splashDocument.querySelectorAll('[style]')).toHaveLength(0);
    expect(indexHtml).not.toMatch(/\sstyle\s*=/i);
  });

  test('contains no script element and loads no remote resource', () => {
    expect(splashDocument.querySelectorAll('script')).toHaveLength(0);
    expect(indexHtml.replaceAll('http://www.w3.org/2000/svg', '')).not.toMatch(/https?:\/\//i);
  });

  test('keeps the splash and its title bar strip draggable as one deep drag region', () => {
    const strip = splashDocument.getElementById('startup-splash-title-bar');
    const body = splashDocument.getElementById('startup-splash-body');

    expect(strip?.getAttribute('data-tauri-drag-region')).toBe('deep');
    expect(body?.getAttribute('data-tauri-drag-region')).toBe('deep');
    expect(strip?.querySelectorAll('button')).toHaveLength(0);
  });

  test('puts the splash next to the application root and not inside it', () => {
    const splash = splashDocument.getElementById('startup-splash');
    const root = splashDocument.querySelector('wdt-application-root');

    expect(splash?.parentElement).toBe(splashDocument.body);
    expect(root?.parentElement).toBe(splashDocument.body);
  });

  test('gives the application root the Tauri style nonce placeholder', () => {
    expect(splashDocument.querySelector('wdt-application-root')?.getAttribute('ngCspNonce')).toBe(
      '__TAURI_STYLE_NONCE__',
    );
  });

  test('shows the product name and an empty status line for the slow start notice', () => {
    expect(splashDocument.getElementById('startup-splash-name')?.textContent).toBe(
      'Wireless Data Transmission',
    );
    expect(splashDocument.getElementById('startup-splash-status')?.textContent).toBe('');
  });

  test('gives the splash strip the height of the title bar', () => {
    const titleBarHeight = /--title-bar-height:\s*(\d+px);/.exec(stylesheet)?.[1];
    const styleText = splashDocument.querySelector('style')?.textContent ?? '';

    expect(titleBarHeight).toBeDefined();
    expect(styleText).toContain(`height: ${titleBarHeight}`);
  });

  test('fades the splash in the same time as the TypeScript constant', () => {
    expect(indexHtml).toContain(`transition: opacity ${startupSplashFadeMilliseconds}ms linear;`);
  });

  test('uses the font family of the design tokens', () => {
    const fontStack = tokens.font.family.sans.$value.join(', ');

    expect(fontStack).toBe('Inter, Roboto, sans-serif');
    expect(indexHtml).toContain(`font-family: ${fontStack};`);
    expect(stylesheet).toContain(`font-family: ${fontStack};`);
  });
});
