import { expect, test } from '@playwright/test';
import { installTauriMock } from './support/install-tauri-mock';

const windowButtons = [
  { name: 'Minimize', pathData: 'M5 13H19' },
  {
    name: 'Maximize',
    pathData:
      'M7 6.5H17C17.828 6.5 18.5 7.17 18.5 8V18C18.5 18.83 17.828 19.5 17 19.5H7C6.172 19.5 5.5 18.83 5.5 18V8C5.5 7.17 6.172 6.5 7 6.5Z',
  },
  { name: 'Close window', pathData: 'M6 7L12 13M12 13L18 19M12 13L18 7M12 13L6 19' },
] as const;

for (const windowButton of windowButtons) {
  test(`the ${windowButton.name} button draws its icon with the design stroke`, async ({
    page,
  }) => {
    await installTauriMock(page, { type: 'starting' });
    await page.goto('/');

    const svg = page.getByRole('button', { name: windowButton.name }).locator('svg');

    await expect(svg.locator('path')).toHaveAttribute('d', windowButton.pathData);
    await expect(svg).toHaveCSS('stroke-width', '1.75px');
    await expect(svg).toHaveCSS('stroke-linecap', 'round');
    await expect(svg).toHaveCSS('stroke-linejoin', 'round');
    await expect(svg).toHaveCSS('fill', 'none');
  });
}
