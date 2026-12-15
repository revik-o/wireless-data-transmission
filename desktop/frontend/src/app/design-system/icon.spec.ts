import { TestBed } from '@angular/core/testing';
import { Icon } from './icon';
import { iconPaths } from './icon-paths';

describe('Icon', () => {
  test.each(['minimize', 'maximize', 'close'] as const)(
    'draws the %s path and stays out of the accessibility tree',
    async (name) => {
      const fixture = TestBed.createComponent(Icon);
      fixture.componentRef.setInput('name', name);
      await fixture.whenStable();

      const svg = (fixture.nativeElement as HTMLElement).querySelector('svg');

      expect(svg?.getAttribute('aria-hidden')).toBe('true');
      expect(svg?.querySelector('path')?.getAttribute('d')).toBe(iconPaths[name]);
      expect(svg?.hasAttribute('style')).toBe(false);
    },
  );
});
