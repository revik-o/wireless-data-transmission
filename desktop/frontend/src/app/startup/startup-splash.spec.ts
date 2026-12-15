import { TestBed } from '@angular/core/testing';
import { createSplashElements } from '../../testing/create-splash-elements';
import { StartupSplash } from './startup-splash';
import { startupSplashFadeMilliseconds } from './startup-splash-elements';

describe('StartupSplash', () => {
  let removeSplashElements: () => void;

  function stubReducedMotion(prefersReducedMotion: boolean): void {
    vi.stubGlobal('matchMedia', (query: string) => ({
      matches: prefersReducedMotion && query.includes('reduce'),
    }));
    window.matchMedia = globalThis.matchMedia;
  }

  beforeEach(() => {
    removeSplashElements = createSplashElements();
  });

  afterEach(() => {
    removeSplashElements();
    vi.unstubAllGlobals();
  });

  test('writes the status text under the product name', () => {
    TestBed.inject(StartupSplash).showStatus('Starting…');

    expect(document.getElementById('startup-splash-status')?.textContent).toBe('Starting…');
  });

  test('fades out for 150 ms and then removes the splash', async () => {
    stubReducedMotion(false);
    vi.useFakeTimers();

    const dismissal = TestBed.inject(StartupSplash).dismiss();

    expect(document.getElementById('startup-splash')?.dataset['state']).toBe('dismissing');
    await vi.advanceTimersByTimeAsync(startupSplashFadeMilliseconds - 1);
    expect(document.getElementById('startup-splash')).not.toBeNull();
    await vi.advanceTimersByTimeAsync(1);
    await dismissal;
    expect(document.getElementById('startup-splash')).toBeNull();
    vi.useRealTimers();
  });

  test('removes the splash at once when the user prefers reduced motion', async () => {
    stubReducedMotion(true);

    await TestBed.inject(StartupSplash).dismiss();

    expect(document.getElementById('startup-splash')).toBeNull();
  });

  test('does nothing when the splash is already gone', async () => {
    removeSplashElements();

    await expect(TestBed.inject(StartupSplash).dismiss()).resolves.toBeUndefined();
  });
});
