import { TestBed } from '@angular/core/testing';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { LogoMark } from './logo-mark';

const logoSource = readFileSync(resolve('src/assets/wdt-logo.svg'), 'utf8');

describe('LogoMark', () => {
  test('draws the glyph of the owner logo and hides it from assistive technology', async () => {
    const fixture = TestBed.createComponent(LogoMark);
    await fixture.whenStable();

    const svg = (fixture.nativeElement as HTMLElement).querySelector('svg');
    const glyph = svg?.querySelector('path')?.getAttribute('d');

    expect(svg?.getAttribute('aria-hidden')).toBe('true');
    expect(svg?.querySelector('circle')).toBeNull();
    expect(glyph).toMatch(/^M72\.9,27l-16\.7,2\.9/);
    expect(logoSource).toContain(`d="${glyph}"`);
    expect(svg?.getAttribute('viewBox')).toBe(/viewBox="([^"]+)"/.exec(logoSource)?.[1]);
  });
});
