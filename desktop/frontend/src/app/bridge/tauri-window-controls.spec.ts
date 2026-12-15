import { TestBed } from '@angular/core/testing';
import { clearMocks, mockIPC, mockWindows } from '@tauri-apps/api/mocks';
import { TauriWindowControls } from './tauri-window-controls';

describe('TauriWindowControls', () => {
  const invokedCommands: string[] = [];

  beforeEach(() => {
    invokedCommands.length = 0;
    mockWindows('main');
    mockIPC((commandName) => {
      invokedCommands.push(commandName);
    });
  });

  afterEach(() => {
    clearMocks();
  });

  test('minimize, maximize and close go to the window plugin of the current window', async () => {
    const tauriWindowControls = TestBed.inject(TauriWindowControls);

    await tauriWindowControls.minimize();
    await tauriWindowControls.toggleMaximize();
    await tauriWindowControls.close();

    expect(invokedCommands).toEqual([
      'plugin:window|minimize',
      'plugin:window|toggle_maximize',
      'plugin:window|close',
    ]);
  });
});
