import { TestBed } from '@angular/core/testing';
import { LogoMark } from './logo-mark';

describe('LogoMark', () => {
  test('draws a circle and a glyph that are hidden from assistive technology', async () => {
    const fixture = TestBed.createComponent(LogoMark);
    await fixture.whenStable();

    const svg = (fixture.nativeElement as HTMLElement).querySelector('svg');

    expect(svg?.getAttribute('aria-hidden')).toBe('true');
    expect(svg?.querySelector('circle')).not.toBeNull();
    expect(svg?.querySelector('path')?.getAttribute('d')).toMatch(/^M12\.5 8L/);
  });
});
