import { readFileSync, readdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { TestBed } from '@angular/core/testing';
import { Icon } from './icon';
import { IconName, iconPaths } from './icon-paths';

const designIconDirectory = resolve('../../design/icons');
const designIconNames = readdirSync(designIconDirectory)
  .filter((fileName) => fileName.endsWith('.svg'))
  .map((fileName) => fileName.slice(0, -'.svg'.length))
  .sort();

function readDesignPathData(iconName: string): string {
  const svg = readFileSync(resolve(designIconDirectory, `${iconName}.svg`), 'utf8');
  return /<path d="([^"]+)"/.exec(svg)?.[1] ?? '';
}

const designStroke = {
  fill: 'none',
  stroke: 'currentcolor',
  strokeLinecap: 'round',
  strokeLinejoin: 'round',
};

function readStroke(svg: SVGSVGElement | null) {
  const style = getComputedStyle(svg as Element);
  return {
    fill: style.fill,
    stroke: style.stroke,
    strokeLinecap: style.strokeLinecap,
    strokeLinejoin: style.strokeLinejoin,
  };
}

async function renderIcon(name: IconName): Promise<SVGSVGElement | null> {
  const fixture = TestBed.createComponent(Icon);
  fixture.componentRef.setInput('name', name);
  await fixture.whenStable();
  return (fixture.nativeElement as HTMLElement).querySelector('svg');
}

describe('Icon', () => {
  test('the icon set holds all 75 design icons and nothing else', () => {
    expect(designIconNames).toHaveLength(75);
    expect(Object.keys(iconPaths).sort()).toEqual(designIconNames);
  });

  test.each(designIconNames)(
    'draws the %s icon with the design path and the design stroke',
    async (name) => {
      const svg = await renderIcon(name as IconName);

      expect(svg?.querySelector('path')?.getAttribute('d')).toBe(readDesignPathData(name));
      expect(svg?.getAttribute('viewBox')).toBe('0 0 24 24');
      expect(readStroke(svg)).toEqual(designStroke);
    },
  );

  test('stays out of the accessibility tree and carries no inline style', async () => {
    const svg = await renderIcon('send');

    expect(svg?.getAttribute('aria-hidden')).toBe('true');
    expect(svg?.getAttribute('focusable')).toBe('false');
    expect(svg?.hasAttribute('style')).toBe(false);
  });

  test('the title bar icons are the minus, square and close icons of the set', () => {
    expect(iconPaths.minus).toBe('M5 13H19');
    expect(iconPaths.square).toContain('M7 6.5H17');
    expect(iconPaths.close).toBe('M6 7L12 13M12 13L18 19M12 13L18 7M12 13L6 19');
  });
});
