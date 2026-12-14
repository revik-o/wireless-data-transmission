import { ApplicationRef } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { BrowserFakeIpcTransport } from '../bridge/browser-fake-ipc-transport';
import { ipcCommandNames } from '../bridge/ipc-command-names';
import { ipcEventNames } from '../bridge/ipc-event-names';
import { ipcTransportToken } from '../bridge/ipc-transport-token';
import { PlaceholderScreen } from './placeholder-screen';

describe('PlaceholderScreen', () => {
  let browserFakeIpcTransport: BrowserFakeIpcTransport;

  async function render(): Promise<HTMLElement> {
    browserFakeIpcTransport = new BrowserFakeIpcTransport();
    TestBed.configureTestingModule({
      providers: [{ provide: ipcTransportToken, useValue: browserFakeIpcTransport }],
    });
    const fixture = TestBed.createComponent(PlaceholderScreen);
    await fixture.whenStable();
    return fixture.nativeElement as HTMLElement;
  }

  async function startFakeTransfer(element: HTMLElement): Promise<void> {
    (element.querySelector('button.primary-action') as HTMLButtonElement).click();
    await TestBed.inject(ApplicationRef).whenStable();
  }

  function textOf(element: HTMLElement, testIdentifier: string): string | undefined {
    return element.querySelector(`[data-testid="${testIdentifier}"]`)?.textContent.trim();
  }

  test('shows the application name as the main heading', async () => {
    const element = await render();

    expect(element.querySelector('h1')?.textContent).toBe('Wireless Data Transmission');
  });

  test('shows that no transfer exists before the first request', async () => {
    const element = await render();

    expect(textOf(element, 'transfer-state')).toBe('No transfer yet');
  });

  test('shows the state and the file count of a transfer received through the bridge', async () => {
    const element = await render();
    browserFakeIpcTransport.respondTo(ipcCommandNames.sendFiles, () => {
      browserFakeIpcTransport.publish(ipcEventNames.transferStateChanged, {
        transferIdentifier: 'transfer-one',
        state: { type: 'completed' },
      });
      return { transferIdentifier: 'transfer-one', itemCount: 1, totalBytes: 10 };
    });

    await startFakeTransfer(element);

    expect(textOf(element, 'transfer-state')).toBe('Completed');
    expect(textOf(element, 'transfer-item-count')).toBe('1 file');
  });

  test('shows an alert with the error detail when the engine rejects the request', async () => {
    const element = await render();
    browserFakeIpcTransport.respondTo(ipcCommandNames.sendFiles, () => {
      throw 'peerOffline';
    });

    await startFakeTransfer(element);

    expect(textOf(element, 'send-failure')).toContain('peerOffline');
    expect(element.querySelector('[data-testid="send-failure"]')?.getAttribute('role')).toBe(
      'alert',
    );
  });

  test('shows an alert when the transfer state updates stop arriving', async () => {
    const element = await render();

    browserFakeIpcTransport.failEvent(ipcEventNames.transferStateChanged, 'channel lost');
    await TestBed.tick();

    expect(textOf(element, 'state-stream-failure')).toContain('channel lost');
  });
});
