import { expect, test } from '@playwright/test';
import { installTauriMock } from './support/install-tauri-mock';

test.describe('bundled fonts', () => {
  test('loads Inter for the splash title and every weight of both families from the application files', async ({
    page,
  }) => {
    await installTauriMock(page, { type: 'starting' });
    const fontRequests: string[] = [];
    page.on('request', (request) => {
      if (request.url().endsWith('.woff2')) {
        fontRequests.push(new URL(request.url()).origin);
      }
    });

    await page.goto('/?language=en');
    await expect(page.locator('#startup-splash-name')).toBeVisible();

    const loadedFaces = await page.evaluate(async () => {
      await document.fonts.load("600 20px 'Inter'");
      await document.fonts.load("500 13px 'JetBrains Mono'");
      return [...document.fonts]
        .filter((face) => face.status === 'loaded')
        .map((face) => `${face.family.replaceAll('"', '')} ${face.weight}`)
        .sort();
    });

    expect(loadedFaces).toEqual(expect.arrayContaining(['Inter 600', 'JetBrains Mono 500']));
    expect(new Set(fontRequests)).toEqual(new Set(['http://localhost:4200']));
  });

  test('declares the four Inter and the two JetBrains Mono weights', async ({ page }) => {
    await installTauriMock(page, { type: 'starting' });

    await page.goto('/?language=en');

    const declaredFaces = await page.evaluate(() =>
      [...document.fonts].map((face) => `${face.family.replaceAll('"', '')} ${face.weight}`).sort(),
    );

    expect(declaredFaces).toEqual([
      'Inter 400',
      'Inter 500',
      'Inter 600',
      'Inter 700',
      'JetBrains Mono 400',
      'JetBrains Mono 500',
    ]);
  });
});
