import { expect, test } from '@playwright/test';
import { emitReadiness, installTauriMock } from './support/install-tauri-mock';

const languages = ['en', 'ru', 'uk'] as const;
const screenshotDirectory = 'test-results/startup-screenshots';

for (const language of languages) {
  test.describe(`startup screenshots in ${language}`, () => {
    test('splash', async ({ page }) => {
      await installTauriMock(page, { type: 'starting' });
      await page.goto(`/?language=${language}`);
      await expect(page.locator('wdt-title-bar header')).toBeVisible();

      await page.screenshot({ path: `${screenshotDirectory}/splash-${language}.png` });
    });

    test('slow start line', async ({ page }) => {
      await installTauriMock(page, { type: 'starting' });
      await page.goto(`/?language=${language}`);

      await expect(page.locator('#startup-splash-status')).not.toHaveText('', { timeout: 6_000 });

      await page.screenshot({ path: `${screenshotDirectory}/slow-start-${language}.png` });
    });

    test('failure view', async ({ page }) => {
      await installTauriMock(page, { type: 'starting' });
      await page.goto(`/?language=${language}`);
      await emitReadiness(page, { type: 'failed', errorCode: 'nodeStartFailed' });
      await expect(page.getByTestId('startup-failure-code')).toBeVisible();
      await expect(page.locator('#startup-splash')).toHaveCount(0);

      await page.screenshot({ path: `${screenshotDirectory}/failure-${language}.png` });
    });
  });
}
