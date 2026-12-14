import { TestBed } from '@angular/core/testing';
import { BrowserFakeIpcTransport } from './browser-fake-ipc-transport';
import { provideIpcTransport } from './ipc-transport-provider';
import { ipcTransportToken } from './ipc-transport-token';
import { TauriIpcTransport } from './tauri-ipc-transport';

describe('provideIpcTransport', () => {
  afterEach(() => {
    Reflect.deleteProperty(globalThis, 'isTauri');
  });

  test('provides the browser fake outside the Tauri shell', () => {
    TestBed.configureTestingModule({ providers: [provideIpcTransport()] });

    expect(TestBed.inject(ipcTransportToken)).toBeInstanceOf(BrowserFakeIpcTransport);
  });

  test('provides the Tauri transport inside the Tauri shell', () => {
    Reflect.set(globalThis, 'isTauri', true);
    TestBed.configureTestingModule({ providers: [provideIpcTransport()] });

    expect(TestBed.inject(ipcTransportToken)).toBeInstanceOf(TauriIpcTransport);
  });

  test('the browser fake answers send_files so the placeholder screen works without Tauri', async () => {
    TestBed.configureTestingModule({ providers: [provideIpcTransport()] });

    const summary = await TestBed.inject(ipcTransportToken).invoke<{ itemCount: number }>(
      'send_files',
      { request: { peerFingerprint: 'peer', filePaths: ['/a'] } },
    );

    expect(summary.itemCount).toBe(1);
  });
});
