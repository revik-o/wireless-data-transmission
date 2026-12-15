import { TestBed } from '@angular/core/testing';
import { InertWindowControls } from './inert-window-controls';
import { TauriWindowControls } from './tauri-window-controls';
import { windowControlsToken } from './window-controls';
import { provideWindowControls } from './window-controls-provider';

describe('provideWindowControls', () => {
  afterEach(() => {
    Reflect.deleteProperty(globalThis, 'isTauri');
  });

  test('provides inert controls outside the Tauri shell', async () => {
    TestBed.configureTestingModule({ providers: [provideWindowControls()] });
    const windowControls = TestBed.inject(windowControlsToken);

    expect(windowControls).toBeInstanceOf(InertWindowControls);
    await expect(windowControls.close()).resolves.toBeUndefined();
  });

  test('provides the Tauri window controls inside the Tauri shell', () => {
    Reflect.set(globalThis, 'isTauri', true);
    TestBed.configureTestingModule({ providers: [provideWindowControls()] });

    expect(TestBed.inject(windowControlsToken)).toBeInstanceOf(TauriWindowControls);
  });
});
