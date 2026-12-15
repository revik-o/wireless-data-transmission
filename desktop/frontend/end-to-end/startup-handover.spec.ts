import { expect, test } from '@playwright/test';
import {
  emitReadiness,
  installTauriMock,
  recordedCalls,
  recordedMarks,
} from './support/install-tauri-mock';

const canvasColor = 'rgb(13, 13, 15)';

test.describe('startup handover with a mocked Tauri backend', () => {
  test('shows the dark splash with the product name and the real title bar while starting', async ({
    page,
  }) => {
    await installTauriMock(page, { type: 'starting' });

    await page.goto('/?language=en');

    const splash = page.locator('#startup-splash');
    await expect(splash).toBeVisible();
    await expect(page.locator('#startup-splash-name')).toHaveText('Wireless Data Transmission');
    await expect(splash).toHaveCSS('background-color', canvasColor);
    await expect(page.locator('body')).toHaveCSS('background-color', canvasColor);
    await expect(page.locator('wdt-title-bar header')).toBeVisible();
    await expect(page.locator('wdt-placeholder-screen')).toHaveCount(0);
    await expect(page.locator('#startup-splash-title-bar')).toHaveAttribute(
      'data-tauri-drag-region',
      'deep',
    );
    await expect(page.locator('wdt-title-bar header')).toHaveAttribute(
      'data-tauri-drag-region',
      'deep',
    );
  });

  test('the title bar buttons work before the backend is ready', async ({ page }) => {
    await installTauriMock(page, { type: 'starting' });
    await page.goto('/?language=en');

    await page.getByRole('button', { name: 'Minimize' }).click();
    await page.getByRole('button', { name: 'Maximize' }).click();
    await page.getByRole('button', { name: 'Close window' }).click();

    const commands = (await recordedCalls(page)).map((call) => call.command);
    expect(commands).toEqual(
      expect.arrayContaining([
        'plugin:window|minimize',
        'plugin:window|toggle_maximize',
        'plugin:window|close',
      ]),
    );
    await expect(page.locator('#startup-splash')).toBeVisible();
  });

  test('the splash stays until ready, then fades out and the first screen is interactive', async ({
    page,
  }) => {
    await installTauriMock(page, { type: 'starting' });
    await page.goto('/?language=en');
    await expect(page.locator('#startup-splash')).toBeVisible();

    await emitReadiness(page, { type: 'ready' });

    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Wireless Data Transmission');
    await expect(page.locator('#startup-splash')).toHaveCount(0);
    await expect.poll(() => recordedMarks(page)).toContain('mainInterfaceInteractive');
  });

  test('the splash goes through a dismissing state before it is removed', async ({ page }) => {
    await installTauriMock(page, { type: 'starting' });
    await page.goto('/?language=en');
    await page.evaluate(() => {
      const splash = document.getElementById('startup-splash');
      const states: string[] = [];
      new MutationObserver(() => states.push(splash?.dataset['state'] ?? '')).observe(
        splash as Element,
        { attributes: true, attributeFilter: ['data-state'] },
      );
      Reflect.set(window, '__splashStates', states);
    });

    await emitReadiness(page, { type: 'ready' });
    await expect(page.locator('#startup-splash')).toHaveCount(0);

    const states = await page.evaluate(() => Reflect.get(window, '__splashStates') as string[]);
    expect(states).toEqual(['dismissing']);
  });

  test('reports the startup marks and the first contentful paint to Rust', async ({ page }) => {
    await installTauriMock(page, { type: 'ready' });

    await page.goto('/?language=en');
    await expect(page.locator('#startup-splash')).toHaveCount(0);

    await expect
      .poll(() => recordedMarks(page))
      .toEqual([
        'translationsLoaded',
        'titleBarRendered',
        'applicationBootstrapped',
        'mainInterfaceInteractive',
      ]);
    const paintCall = (await recordedCalls(page)).find(
      (call) => call.command === 'report_first_contentful_paint',
    );
    expect(paintCall?.argument?.['report']).toEqual({
      paintStartTimeMicroseconds: expect.any(Number),
      reportedAtMicroseconds: expect.any(Number),
    });
  });

  test('shows Starting… after three seconds while the backend is still starting', async ({
    page,
  }) => {
    await installTauriMock(page, { type: 'starting' });
    await page.goto('/?language=en');
    const status = page.locator('#startup-splash-status');

    await expect(status).toHaveText('');
    await expect(status).toHaveText('Starting…', { timeout: 6_000 });
  });

  test('shows the failure view with the error code and a working close action', async ({
    page,
  }) => {
    await installTauriMock(page, { type: 'starting' });
    await page.goto('/?language=en');

    await emitReadiness(page, { type: 'failed', errorCode: 'nodeStartFailed' });

    await expect(page.getByRole('heading', { level: 1 })).toHaveText(
      'The application could not start',
    );
    await expect(page.getByTestId('startup-failure-code')).toHaveText('nodeStartFailed');
    await expect(page.locator('#startup-splash')).toHaveCount(0);
    await page.getByRole('button', { name: 'Close', exact: true }).click();
    expect((await recordedCalls(page)).map((call) => call.command)).toContain(
      'plugin:window|close',
    );
  });

  test('shows the failure view at once when the backend is already failed at load', async ({
    page,
  }) => {
    await installTauriMock(page, { type: 'failed', errorCode: 'nodeStartFailed' });

    await page.goto('/?language=uk');

    await expect(page.getByRole('heading', { level: 1 })).toHaveText(
      'Не вдалося запустити застосунок',
    );
    await expect(page.getByRole('button', { name: 'Закрити', exact: true })).toBeVisible();
  });
});

test.describe('a failed bootstrap', () => {
  test('reports the failure to Rust exactly once and never reports a bootstrap', async ({
    page,
  }) => {
    await installTauriMock(page, { type: 'ready' });
    let localeChunkFound = false;
    await page.route('**/chunk-*.js', async (route) => {
      const response = await route.fetch();
      const body = await response.text();
      if (body.includes('src/locale/messages.uk.json')) {
        localeChunkFound = true;
        await route.abort();
      } else {
        await route.fulfill({ response, body });
      }
    });

    await page.goto('/?language=uk');

    await expect
      .poll(() => localeChunkFound, {
        message:
          'No locale chunk containing src/locale/messages.uk.json was found; the chunking or locale matcher may have changed',
      })
      .toBe(true);
    await expect
      .poll(async () =>
        (await recordedCalls(page)).filter(
          (call) => call.command === 'report_frontend_startup_failure',
        ),
      )
      .toHaveLength(1);
    expect(await recordedMarks(page)).not.toContain('applicationBootstrapped');
    expect(await recordedMarks(page)).not.toContain('translationsLoaded');
  });
});

test.describe('the application in a plain browser', () => {
  test('the dev fake reports ready, so the splash is removed and the first screen shows', async ({
    page,
  }) => {
    await page.goto('/?language=en');

    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Wireless Data Transmission');
    await expect(page.locator('#startup-splash')).toHaveCount(0);
  });
});
